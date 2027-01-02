"""The admin pages' own JavaScript, run in a real browser against a real server (P3-06 slices 1 and 2): the sign-in, the frame, the People page.

What a Python test cannot see is what the browser does with the page: that the scripts load under the policy, that the words come out as the drawings say, that a
dialog opens with Cancel first, that the token stays in `sessionStorage` and nowhere else. This runs the pages in a headless Chromium-family browser (Chrome, Edge, Brave,
Chromium; `ENCORE_BROWSER` names one) and skips when there is none. The server is the real application on a free port, with the test verifier in place of the music
server's login.
"""

from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import uvicorn

from encore_server import refs
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.helper import HelperAnswer
from encore_server.host_settings import HostSettings
from tests.conftest import FakeVerifier
from tests.devtools import Browser, find_browser
from tests.slskd_fake import KEY, FakeSlskd, served
from tests.test_accounts import FakeAdmin
from tests.test_lossless import FakeNavidrome, fake_fingerprint, flac_bytes
from tests.test_own_music_server import TheirServer, library

EXECUTABLE = find_browser()
pytestmark = pytest.mark.skipif(
    EXECUTABLE is None, reason="needs a Chromium-family browser (Chrome, Edge, Brave); ENCORE_BROWSER names one"
)

HOME = {"X-Forwarded-For": "192.168.1.9"}


class FakeHelper:
    """The helper as the pages meet it: what it answers is set by the test, and it remembers what it was asked."""

    def __init__(self) -> None:
        self.calls: list[str] = []
        self.answers: dict[str, HelperAnswer] = {}
        self.present = True

    def available(self) -> bool:
        return self.present

    def state(self) -> str:
        return "ready" if self.present else "missing"

    def call(self, action: str) -> HelperAnswer:
        self.calls.append(action)
        return self.answers.get(action, HelperAnswer(done="ok"))


class Server:
    def __init__(self, base: str, verifier: FakeVerifier, admin: FakeAdmin) -> None:
        self.base = base
        self.verifier = verifier
        self.admin = admin

    def api(self, method: str, path: str, body: dict[str, Any] | None = None, token: str | None = None) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base}/encore/api/v1{path}",
            data=None if body is None else json.dumps(body).encode(),
            method=method,
            headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {}), **HOME},
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as answer:
                return dict(json.loads(answer.read() or b"{}"))
        except urllib.error.HTTPError as error:
            return {"HTTP": error.code, **json.loads(error.read() or b"{}")}

    def sign_in(self, user: str) -> str:
        return str(
            self.api(
                "POST", "/auth/login", {"username": user, "password": f"pw-{user}", "deviceName": user, "deviceKind": "phone"}
            )["deviceToken"]
        )


@pytest.fixture(scope="module")
def server(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Server]:
    tmp = tmp_path_factory.mktemp("admin-browser")
    verifier = FakeVerifier()
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp / "data",
        music_dir=tmp / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
    )
    helper = FakeHelper()
    app = create_app(settings, verifier=verifier, navidrome_admin=admin, helper=helper)  # type: ignore[arg-type]
    config = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning")
    running = uvicorn.Server(config)
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    port = running.servers[0].sockets[0].getsockname()[1]
    try:
        made = Server(f"http://127.0.0.1:{port}", verifier, admin)
        made.helper = helper  # type: ignore[attr-defined]
        yield made
    finally:
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)


def sign_in_page(browser: Browser, server: Server, user: str, password: str) -> None:
    browser.go(f"{server.base}/encore/admin")
    browser.wait("document.getElementById('user')")
    browser.js(
        f"document.getElementById('user').value = {json.dumps(user)}; document.getElementById('password').value = {json.dumps(password)}; document.querySelector('form').requestSubmit();"
    )


def test_the_sign_in_the_people_page_an_invitation_a_lock_and_a_removal_in_a_real_browser(server: Server) -> None:
    assert EXECUTABLE is not None
    with Browser(EXECUTABLE) as browser:
        # -- the sign-in: a sentence for a wrong password, then the frame
        browser.go(f"{server.base}/encore/admin")
        browser.wait("document.getElementById('user')")
        assert "Use the account you made" in browser.text()
        browser.wait("document.querySelector('.login h1').innerText === 'Sign in to Our music'")
        browser.go(f"{server.base}/encore/admin")
        browser.wait("document.getElementById('user')")
        assert "Forgot your password?" in browser.text(".login") and "sudo" not in browser.text(".login"), (
            "the command is folded away until it is asked for"
        )
        browser.js("document.querySelector('.login details').open = true")
        assert "sudo encore reset-password YOURUSERNAME" in browser.text(".login"), (
            "a person who cannot sign in is told where to go"
        )
        sign_in_page(browser, server, "marwa", "not-the-password")
        browser.wait("document.querySelector('.error') && document.querySelector('.error').innerText.length > 0")
        assert "was not accepted" in browser.text(".error")
        browser.js("document.getElementById('password').value = 'pw-marwa'; document.querySelector('form').requestSubmit();")
        browser.wait("document.querySelector('.arail')")
        assert (
            "People" in browser.text(".arail")
            and "Signed in as marwa" in browser.text(".arail")
            and "Our music" in browser.text(".arail")
        )
        # the token is in this tab's sessionStorage and nowhere else
        assert browser.js("sessionStorage.getItem('encore.admin.token') !== null") is True
        assert browser.js("localStorage.length") == 0 and browser.js("document.cookie") == ""

        # -- the owner alone: one sentence and the one button
        # -- Home is the first page: a sentence, no invented "all good" for what only the computer knows, counts and never titles
        browser.wait("document.querySelector('.hrow')")
        assert browser.text(".amain h1") == "Home" and "Everything is working." in browser.text(".ahead")
        home = browser.text(".hlist")
        assert "None reported yet" in home and "Counts only, never titles." in home
        assert "1 person" in home and "Not set up" in home and "used" in home and " free." in home
        assert "Version " in browser.text(".amain")
        # a part of Encore that is fine has nothing for anybody to do, so it has no tile
        assert "Buttons on these pages" not in home and "Sign-in protection" not in home
        assert browser.js("document.querySelector('.arail [aria-current=page]').innerText") == "Home"
        # -- People: the rail switches, the address names the page
        browser.click(".arail button", "People")
        browser.wait("document.querySelector('.ptab .card')")
        assert (
            browser.js("location.hash") == "#/people"
            and browser.js("document.querySelector('.arail [aria-current=page]').innerText") == "People"
        )
        assert "Nobody else yet." in browser.text(".ptab") and "Invite someone with a link" in browser.text(".ptab")
        assert "marwa" in browser.text(".ptab") and "Owner" in browser.text(".ptab") and "You" in browser.text(".ptab")

        # -- the menu says what a lock does, where the button is
        server.sign_in("nina")
        browser.go(f"{server.base}/encore/admin?menu=1#/people")
        browser.wait("document.querySelectorAll('.pt-r').length === 2")
        browser.js("document.querySelectorAll('.pt-r')[1].querySelector('.ibtn').click()")
        assert "Signs them out everywhere" in browser.text(".pt-r:last-child .menu")
        browser.click(".pt-r:last-child .menu button", "New password link")
        browser.wait("document.querySelector('dialog .linkfield')")
        reset = browser.js("document.querySelector('dialog .linkfield').value")
        assert reset.startswith(f"{server.base}/encore/reset/"), reset
        browser.click("dialog button", "Done")
        browser.wait("!document.querySelector('dialog')")

        # -- two more people; one is locked by the owner
        server.sign_in("nina")
        server.sign_in("mia")
        owner = server.sign_in("marwa")
        mia = next(p["id"] for p in server.api("GET", "/people", token=owner)["items"] if p["username"] == "mia")
        assert server.api("PATCH", f"/people/{mia}", {"locked": True}, token=owner)["person"]["locked"] is True
        browser.go(
            f"{server.base}/encore/admin?again=1#/people"
        )  # a different address: a navigation that only adds a fragment would not reload the page
        browser.wait("document.querySelectorAll('.pt-r').length === 3")
        assert "mia's account is locked." in browser.text(".ptab") and "Unlock mia" in browser.text(".ptab")
        assert "Locked" in browser.text(".ptab") and "never what anybody plays" in browser.text(".amain")
        browser.click("button", "Unlock mia")
        browser.wait("!document.querySelector('.ptab [role=note]')")  # the banner goes
        assert not any(p["locked"] for p in server.api("GET", "/people", token=owner)["items"])

        # -- an invitation: the link is shown once, and waits in the list until it is used or cancelled
        browser.click(".ahead button", "Invite someone")
        browser.wait("document.getElementById('invite-for')")
        browser.js("document.getElementById('invite-for').value = 'Sara'")
        browser.click("dialog button", "Make the invitation")
        browser.wait("document.querySelector('dialog .linkfield')")
        dialog = browser.text("dialog")
        assert "Invitation made for Sara." in dialog and "the code is shown only once" in dialog and "Valid for 7 days" in dialog
        link = browser.js("document.querySelector('dialog .linkfield').value")
        assert link.startswith(f"{server.base}/encore/join/") and "?id=" in link, link
        browser.click("dialog button", "Done")
        browser.wait("!document.querySelector('dialog')")
        browser.wait(
            "document.querySelector('h2') && [...document.querySelectorAll('h2')].some(h => h.innerText === 'Waiting to join')"
        )
        assert "Invitation for Sara" in browser.text(".amain")
        browser.click("button", "Cancel the invitation")
        browser.wait("![...document.querySelectorAll('h2')].some(h => h.innerText === 'Waiting to join')")

        # -- a removal asks first, Cancel is first and has the focus, and only Remove removes
        browser.js("document.querySelectorAll('.pt-r')[1].querySelector('.ibtn').click()")
        browser.click(".menu button", "Remove nina")
        browser.wait("document.querySelector('dialog')")
        sheet = browser.text("dialog")
        assert "Remove nina?" in sheet and "The music files stay." in sheet and "This cannot be undone." in sheet
        assert browser.js("document.activeElement.innerText") == "Cancel"
        browser.click("dialog button", "Cancel")
        browser.wait("!document.querySelector('dialog')")
        assert "nina" in browser.text(".ptab") and server.admin.deleted == []
        browser.js("document.querySelectorAll('.pt-r')[1].querySelector('.ibtn').click()")
        browser.click(".menu button", "Remove nina")
        browser.wait("document.querySelector('dialog')")
        browser.click("dialog button", "Remove")
        browser.wait("!document.querySelector('dialog')")
        browser.wait("!document.querySelector('.ptab').innerText.includes('nina')")
        assert server.admin.deleted == ["nina"]

        # -- sign out forgets the token
        browser.click(".arail button", "Sign out")
        browser.wait("document.getElementById('user')")
        assert browser.js("sessionStorage.getItem('encore.admin.token')") is None

        # -- nothing the policy forbids happened, and nothing was thrown
        bad = [
            line
            for line in browser.logs
            if "Content Security Policy" in line
            or "Refused to" in line
            or line.startswith("[exception]")
            or "[console.error]" in line
        ]
        assert bad == [], bad
        unexpected = [line for line in browser.logs if line.startswith("[error]") and "401" not in line]
        assert unexpected == [], unexpected


# ---------------------------------------------------------------------------------------------------------------------- the first run (slice 5a)


@pytest.fixture()
def fresh_server(tmp_path: Path) -> Iterator[Server]:
    """A server that has nobody yet and a setup code, as a Host's is after the installer; the music server's account maker is the test one."""
    verifier = FakeVerifier()
    admin = FakeAdmin(verifier)
    calls: list[dict[str, Any]] = []

    def make_account(settings: Settings, owner: dict[str, Any]) -> Any:
        calls.append(owner)
        verifier.passwords[owner["username"]] = owner["password"]
        verifier.admins.add(owner["username"])

    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
        setup_code="7KQ-4MZ",
    )
    app = create_app(settings, verifier=verifier, navidrome_admin=admin, make_owner_account=make_account)  # type: ignore[arg-type]
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    port = running.servers[0].sockets[0].getsockname()[1]
    server = Server(f"http://127.0.0.1:{port}", verifier, admin)
    server.calls = calls  # type: ignore[attr-defined]
    try:
        yield server
    finally:
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)


def fill(browser: Browser, **values: str) -> None:
    for element, value in values.items():
        browser.js(f"document.getElementById({json.dumps(element)}).value = {json.dumps(value)};")


def test_the_first_run_page_makes_the_owner_and_lands_signed_in(fresh_server: Server) -> None:
    server = fresh_server
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        # a link with a wrong code asks for the right one, in words, and the code is not left in the address bar
        browser.go(f"{server.base}/encore/setup?code=AAA-AAA")
        browser.wait("document.getElementById('code')")
        assert browser.js("location.search") == "" and "setup code is not right" in browser.text(".login")
        # the right one, typed the way a person types it
        fill(browser, code="7kq 4mz")
        browser.js("document.querySelector('form').requestSubmit();")
        browser.wait("document.getElementById('user')")
        assert "Welcome to Encore" in browser.text(".login") and "Our music" in browser.text(".login")
        # the two passwords differ: told so, nothing made
        fill(browser, name="Riley", user="riley", password="correct horse", again="correct horsf")
        browser.js("document.querySelector('form').requestSubmit();")
        browser.wait("document.querySelector('.error').textContent.length > 0")
        assert "not the same" in browser.text(".error") and server.calls == []  # type: ignore[attr-defined]
        # a name that is not allowed is refused by the server in words
        fill(browser, user="ri", password="correct horse", again="correct horse")
        browser.js("document.querySelector('form').requestSubmit();")
        browser.wait("document.querySelector('.error').textContent.length > 0")
        assert server.calls == []  # type: ignore[attr-defined]
        # a good one: the owner is made and the Host lands on Home, signed in
        fill(browser, user="riley")
        browser.js("document.querySelector('form').requestSubmit();")
        # the recovery key is shown once, with the way to use it; the Host cannot go on until they say they saved it
        browser.wait("document.getElementById('key')")
        shown = browser.text("#key")
        assert re.fullmatch(r"[2-9A-HJ-KM-NP-Z]{4}(-[2-9A-HJ-KM-NP-Z]{4}){4}", shown), shown
        assert "Encore keeps no copy" in browser.text(".login") and "sudo" not in browser.text(".login")
        browser.js("document.querySelector('.login details').open = true")
        assert "sudo encore reset-password riley" in browser.text(".login")
        assert browser.js("document.querySelector('button.primary').disabled") is True
        browser.js("document.getElementById('saved').click();")
        assert browser.js("document.querySelector('button.primary').disabled") is False
        browser.js("document.querySelector('button.primary').click();")
        # what the server should do, as cards: two pages and a page to check
        first_run_cards(browser, server)
        # signed in on Home: the address for the app, how to add music, no invented download and nothing about one
        browser.wait("document.querySelector('#connect') && document.querySelector('.hrow')")
        assert browser.text(".amain h1") == "Home"
        first = browser.text(".amain")
        assert server.base in first and "only works on the computer that runs Encore" in first
        assert "download" not in first and "What now" not in browser.text(".arail")
        assert "Put your music files" in first, "the page says what to do, not only what is"
        # at phone width nothing scrolls sideways: the address breaks anywhere instead of pushing the page out
        browser.call("Emulation.setDeviceMetricsOverride", width=390, height=800, deviceScaleFactor=1, mobile=True)
        browser.wait("document.querySelector('.keybox.addr')")
        assert browser.js("document.documentElement.scrollWidth <= window.innerWidth") is True, browser.js(
            "document.documentElement.scrollWidth + ' > ' + window.innerWidth"
        )
        browser.call("Emulation.clearDeviceMetricsOverride")
        assert "Everything is working." in browser.text(".ahead") or "need" in browser.text(".ahead")
        assert [c["username"] for c in server.calls] == ["riley"]  # type: ignore[attr-defined]
        assert browser.js("sessionStorage.getItem('encore.admin.token') !== null") is True
        assert "Riley" in browser.text(".srv"), "signed in as the name given"
        # the page is closed for ever: it sends the Host to the admin pages
        browser.go(f"{server.base}/encore/setup")
        browser.wait("document.querySelector('.amain') || document.getElementById('user')")
        assert browser.js("location.pathname") == "/encore/admin"


def first_run_cards(browser: Browser, server: Server) -> None:
    browser.wait("document.querySelector('.pcard')")
    assert "Where your songs come from" in browser.text("h1") and "Real albums" in browser.text(".cards")
    # Soulseek's card is off until its own questions are answered; this server has no program for it, so the card offers connecting the Host's own
    assert browser.js("document.querySelector('[data-addon=lossless]').getAttribute('aria-checked')") == "false"
    browser.click("[data-addon=lossless]")
    browser.wait("document.querySelector('dialog')")
    assert "I already run my own" in browser.text("dialog")
    browser.click("dialog button", "Cancel")
    # the catalogue is no choice any more: no card; Real albums stands on its own
    assert browser.js("document.querySelector('[data-addon=catalogue]')") is None
    browser.click("[data-addon=album-pass]")
    browser.click("[data-addon=lyrics]")
    for width in (390, 1280):
        browser.call("Emulation.setDeviceMetricsOverride", width=width, height=800, deviceScaleFactor=1, mobile=width < 500)
        assert browser.js("document.documentElement.scrollWidth <= window.innerWidth") is True
    browser.call("Emulation.clearDeviceMetricsOverride")
    browser.click(".wfoot button", "Continue")
    browser.wait("document.querySelector('[data-addon=backups]')")
    assert browser.js("document.querySelector('[data-addon=backups]').getAttribute('role')") is None, "not a switch"
    # a tap alone never turns a risk on
    browser.js("document.querySelector('details').open = true")
    browser.click("[data-addon=music-web-page]")
    browser.wait("document.querySelector('dialog')")
    browser.click("dialog button", "Cancel")
    assert browser.js("document.querySelector('[data-addon=music-web-page]').getAttribute('aria-checked')") == "false"
    browser.click(".wfoot button", "Continue")
    browser.wait("document.querySelector('.sum')")
    assert "Lyrics from the internet" in browser.text(".sum") and "restarts" in browser.text("#restart-note")
    browser.click(".wfoot button", "Continue")
    # this test server cannot restart itself: it says what to type, and the choice is stored
    browser.wait("document.querySelector('.keybox.addr') && document.body.innerText.includes('sudo encore restart')")
    token = browser.js("sessionStorage.getItem('encore.admin.token')")
    states = {i["id"]: i["state"] for i in server.api("GET", "/admin/addons", token=token)["items"]}
    assert (states["album-pass"], states["lyrics"], states["music-web-page"]) == ("off",) * 3
    browser.click(".wfoot button", "Continue")


# ---------------------------------------------------------------------------------------------------------------------- Backups and Away from home (slice 6b)


def test_the_backups_page_lists_makes_and_never_offers_a_restore_button(server: Server) -> None:
    helper = server.helper  # type: ignore[attr-defined]
    helper.present = True
    helper.calls.clear()
    now = int(time.time())
    helper.answers["backup.list"] = HelperAnswer(
        items=[
            ["computer", "encore-backup-1.tar.gz.age", "14000000", str(now - 3600), "locked"],
            ["admin", "encore-backup-2.tar.gz.age", "15000000", str(now - 60), "locked"],
            ["computer", "encore-backup-0.tar.gz", "9000000", str(now - 90000), "plain"],
        ],
        done="ok",
    )
    helper.answers["backup.make"] = HelperAnswer(done="A backup was made.")
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Backups")
        browser.wait("document.querySelectorAll('[data-backup]').length === 3")
        page = browser.text(".amain")
        assert "Backups" in page and page.count("Locked") == 2 and "Not locked" in page
        assert "made from this page" in page and "made by the computer" in page and "15 MB" in page
        assert "never with a button" in page and "sudo" not in page
        browser.js("document.querySelectorAll('.amain details').forEach((d) => (d.open = true))")
        assert "sudo encore restore FILE" in browser.text(".amain"), "restore is a command"
        assert browser.js("[...document.querySelectorAll('button')].some((b) => /restore/i.test(b.innerText))") is False
        assert browser.js("location.hash") == "#/backups"
        browser.js("document.getElementById('make-backup').click();")
        browser.wait("document.querySelector('[role=status]').textContent === 'A backup was made.'")
        assert helper.calls.count("backup.make") == 1
        # a refusal in the helper's own words
        helper.answers["backup.make"] = HelperAnswer(
            failed="A backup was made a moment ago from the admin pages. Wait ten minutes, or make one at the computer: sudo encore backup"
        )
        browser.js("document.getElementById('make-backup').click();")
        browser.wait("document.querySelector('.error').textContent.indexOf('Wait ten minutes') >= 0")
        # without the helper: how to get it, and no button to press
        helper.present = False
        browser.click(".arail button", "Home")
        browser.wait("document.querySelector('.hrow')")
        browser.click(".arail button", "Backups")
        browser.wait("document.querySelector('.card.need')")
        assert "cannot make or list backups yet" in browser.text(".amain")
        browser.js("document.querySelectorAll('.amain details').forEach((d) => (d.open = true))")
        assert "sudo encore helper install" in browser.text(".amain")
        assert browser.js("document.getElementById('make-backup').offsetParent === null") is True
    helper.present = True


def test_the_away_page_never_offers_to_set_tailscale_up_and_only_flips_a_set_up_one(server: Server) -> None:
    helper = server.helper  # type: ignore[attr-defined]
    helper.present = True
    helper.calls.clear()
    helper.answers["away.status"] = HelperAnswer(results={"tailscale": "signedout"}, done="ok")
    helper.answers["away.on"] = HelperAnswer(done="The away address is on.")
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Away from home")
        browser.wait("document.querySelector('.card.need')")
        page = browser.text(".amain")
        assert "Tailscale says this computer is signed out" in page and "never from a page" in page
        browser.js("document.querySelectorAll('.amain details').forEach((d) => (d.open = true))")
        assert "sudo encore funnel on" in browser.text(".amain")
        assert browser.js("!!document.getElementById('away-on') || !!document.getElementById('away-off')") is False
        assert "away.on" not in helper.calls
        # a Tailscale that is set up: one button
        helper.answers["away.status"] = HelperAnswer(results={"tailscale": "ready"}, done="ok")
        browser.click(".arail button", "Home")
        browser.wait("document.querySelector('.hrow')")
        browser.click(".arail button", "Away from home")
        browser.wait("document.getElementById('away-on')")
        assert browser.js("document.body.textContent.includes('sudo encore funnel on')"), "the command is there while it is off"
        browser.js("document.getElementById('away-on').click();")
        browser.wait("document.querySelector('[role=status]').textContent.indexOf('The away address is on.') === 0")
        assert "The server restarts" in browser.text("[role=status]") and helper.calls.count("away.on") == 1


# ---------------------------------------------------------------------------------------------------------------------- Home when the server is off


@pytest.fixture()
def stoppable_server(tmp_path: Path) -> Iterator[tuple[Server, uvicorn.Server, threading.Thread]]:
    """A server of its own that a test may stop: a real offline Home needs the server to really go away, and the shared one must keep serving."""
    verifier = FakeVerifier()
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
    )
    app = create_app(settings, verifier=verifier, navidrome_admin=admin)  # type: ignore[arg-type]
    running = uvicorn.Server(uvicorn.Config(app, host="localhost", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    port = running.servers[0].sockets[0].getsockname()[1]
    try:
        yield Server(f"http://localhost:{port}", verifier, admin), running, thread
    finally:
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)


def test_home_never_says_all_is_well_after_a_failed_check(
    stoppable_server: tuple[Server, uvicorn.Server, threading.Thread],
) -> None:
    """H1: when the server goes away the summary says the check failed, the last answer is marked stale and its green turns grey - not left as a happy picture."""
    server, running, thread = stoppable_server
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.hrow')")
        assert "Everything is working." in browser.text(".ahead")
        green = browser.js("getComputedStyle(document.querySelector('.hlist .ok > .badge')).color")
        assert browser.js("document.querySelector('.hlist').classList.contains('stale')") is False

        running.should_exit = True
        thread.join(timeout=15)
        assert not thread.is_alive(), "the server is really gone"
        browser.js("document.dispatchEvent(new Event('visibilitychange'))")

        browser.wait("document.getElementById('summary').innerText.includes('did not answer')")
        assert "Check that it is on" in browser.text(".error")
        assert browser.js("document.querySelector('.hlist').classList.contains('stale')") is True
        grey = browser.js("getComputedStyle(document.querySelector('.hlist .ok > .badge')).color")
        assert grey != green, "a green picture is not left green by a failed check"


def test_a_late_failure_of_an_old_load_does_not_paint_over_a_newer_answer(server: Server) -> None:
    """H2: a refresh and a visibility change overlap; the older load fails after the newer one answered - the page keeps the newer answer."""
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.hrow')")
        browser.js("""
            window.__realFetch = window.fetch;
            let first = true;
            window.fetch = (url, opts) => {
              if (String(url).includes('/admin/health') && first) {
                first = false;
                return new Promise((resolve, reject) => setTimeout(() => reject(new TypeError('failed')), 1500));
              }
              return window.__realFetch(url, opts);
            };
            document.dispatchEvent(new Event('visibilitychange'));  // the older load: it fails late
            document.dispatchEvent(new Event('visibilitychange'));  // the newer load: it answers
        """)
        browser.pump(2.5)
        assert "did not answer" not in browser.text("#summary"), browser.text("#summary")
        assert browser.js("document.querySelector('.hlist').classList.contains('stale')") is False


# ---------------------------------------------------------------------------------------------------------------------- Higher-quality songs


@pytest.fixture()
def quality_server(tmp_path: Path) -> Iterator[tuple[Server, Any]]:
    """A server of its own with one library song, a stand-in for slskd and none of the background threads."""
    downloads = tmp_path / "downloads"
    downloads.mkdir()
    (tmp_path / "music" / "Encore").mkdir(parents=True)
    verifier = FakeVerifier()
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
        workers=False,
        min_free_gb=0.0,
        slskd_downloads=downloads,
    )
    app = create_app(settings, verifier=verifier, navidrome_admin=admin)  # type: ignore[arg-type]
    lossless = app.state.services.lossless
    slskd = FakeSlskd(downloads)
    lossless._slskd, lossless._navidrome = slskd.client, FakeNavidrome(tmp_path / "music")  # noqa: SLF001 - the stand-ins
    lossless._check_file = lambda part, wanted: None  # noqa: SLF001 - the real check needs ffmpeg (tests/integration)
    lossless._fingerprint = fake_fingerprint  # noqa: SLF001
    (tmp_path / "music" / "a.mp3").write_bytes(b"the person's own copy")
    with app.state.services.db.tx() as conn:
        ref = refs.resolve(conn, {"title": "Paper Lanterns", "artists": ["The Quiet Rivers"], "durationMs": 215000})
        refs.attach_file(
            conn, ref["id"], navidrome_song_id="nd-1", path="a.mp3", codec="mp3", bitrate_kbps=128, meta={"suffix": "mp3"}
        )
        conn.execute("UPDATE song_file SET path_real = 1")
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    port = running.servers[0].sockets[0].getsockname()[1]
    slskd.shares("peer-one", "m\\The Quiet Rivers\\Paper Lanterns.flac", flac_bytes())
    try:
        yield Server(f"http://127.0.0.1:{port}", verifier, admin), lossless
    finally:
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)


def test_higher_quality_is_connected_warned_about_switched_on_and_one_song_is_fetched(
    quality_server: tuple[Server, Any],
) -> None:
    server, lossless = quality_server
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Higher quality")
        browser.wait("document.querySelector('[data-card=library]')")
        assert "0 of 1 songs are lossless" in browser.text("[data-card=library]")
        assert browser.js("!!document.getElementById('turn-on')") is False, "nothing to switch on before it is connected"
        browser.js("document.querySelector('[data-card=slskd]').open = true;")
        browser.js(
            "document.getElementById('slskd-address').value = 'http://192.168.1.10:5030';"
            f"document.getElementById('slskd-key').value = {json.dumps(KEY)};"
            "document.querySelector('[data-card=slskd] form').requestSubmit();"
        )
        # nothing is connected before the warning: it is shown first, with the two buttons
        browser.wait("document.querySelector('dialog.sheet')")
        assert "against the law" in browser.text("dialog.sheet") and "18 or older" in browser.text("dialog.sheet")
        assert lossless.configured() is False and lossless.accepted() is False
        browser.click("dialog.sheet button", "I have read this and I take responsibility")
        browser.wait("document.getElementById('turn-on')")
        assert "Connected" in browser.text(".amain") and browser.js("document.getElementById('slskd-key').value") == ""
        assert KEY not in browser.js("document.body.innerHTML")
        assert browser.js("document.querySelector('[data-card=get]').hidden") is True, "no song can be asked for while it is off"
        browser.js("document.getElementById('turn-on').click()")
        browser.wait("document.querySelector('dialog.sheet')")
        assert lossless.on() is False, "nothing is switched on until the button under the warning is pressed"
        browser.click("dialog.sheet button", "I have read this and I take responsibility")
        browser.wait("!document.querySelector('[data-card=get]').hidden")
        browser.js(
            "document.getElementById('song-search').value = 'quiet';"
            "document.getElementById('song-search').closest('form').requestSubmit();"
        )
        browser.click(".pick button", "Get lossless copy")
        browser.wait("document.querySelector('[data-card=asked] [data-state=queued]')")
        for _ in range(8):
            lossless.step()
        browser.wait("document.querySelector('[data-card=asked] [data-state=done]')", 15)  # the page asks again by itself
        assert "1 of 1 songs are lossless" in browser.text("[data-card=library]")
        # the download folder stops being there: the card that says On says why no song can be asked for, and what to type
        lossless._downloads = None  # noqa: SLF001
        browser.click(".arail button", "Home")
        browser.click(".arail button", "Higher quality")
        browser.wait("document.querySelector('[data-card=switch] .warnwords')")
        assert "download folder" in browser.text("[data-card=switch]")
        assert browser.js("document.querySelector('[data-card=get]').hidden") is True
        browser.click("button", "Turn off")
        browser.wait("document.getElementById('turn-on')")


@pytest.fixture()
def own_server(tmp_path: Path) -> Iterator[tuple[Server, Any, Path]]:
    """A server whose install has Encore's own slskd: the folder they share, the program's sign of life, and a stand-in for the program."""
    own = tmp_path / "slskd"
    own.mkdir()
    (tmp_path / "music" / "Encore").mkdir(parents=True)
    (tmp_path / "music" / "My recordings").mkdir()
    verifier = FakeVerifier()
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
        workers=False,
        slskd_dir=own,
    )
    app = create_app(settings, verifier=verifier, navidrome_admin=admin)  # type: ignore[arg-type]
    lossless = app.state.services.lossless
    slskd = FakeSlskd()
    lossless._slskd = lambda address, key: slskd.client(address, KEY)  # noqa: SLF001 - the stand-in knows one key, Encore makes its own
    stop = threading.Event()

    def sign_of_life() -> None:
        while True:
            (own / "encore-alive").write_text("idle\n")
            if stop.wait(1):
                return

    beating = threading.Thread(target=sign_of_life, daemon=True)
    beating.start()
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    port = running.servers[0].sockets[0].getsockname()[1]
    try:
        yield Server(f"http://127.0.0.1:{port}", verifier, admin), lossless, own
    finally:
        stop.set()
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)
        beating.join(timeout=5)


def test_songs_from_soulseek_are_turned_on_by_tap_read_and_yes(own_server: tuple[Server, Any, Path]) -> None:
    server, lossless, own = own_server
    config = own / "encore-slskd.yml"
    accept = "[...document.querySelectorAll('dialog.sheet button')].at(-1)"
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Higher quality")
        browser.wait("document.getElementById('turn-on-runs')")
        browser.js("document.getElementById('turn-on-runs').click()")
        browser.wait("document.querySelector('dialog.sheet')")
        read = browser.text("dialog.sheet")
        assert "18 or older" in read and "against the law" in read and "robots" in read and "Router port" in read
        assert browser.js("document.querySelector('dialog.sheet input[name=share]:checked').value") == "nothing"
        assert browser.js(f"{accept}.innerText") == "I have read this and I take responsibility"
        assert lossless.mode() == "off" and not config.exists()
        browser.js(f"{accept}.click()")
        browser.wait("document.querySelector('[data-card=switch]').innerText.includes('You are sharing nothing')")
        browser.wait("document.querySelector('.amain').innerText.includes('Connected')")
        assert config.exists() and lossless.accepted()
        password = lossless.account()["password"]
        assert password not in browser.js("document.body.innerHTML")
        browser.click("[data-card=switch] button", "Show the password")
        browser.wait(f"document.querySelector('[data-card=switch]').innerText.includes({json.dumps(password)})")
        # another answer to what is shared: one folder, picked from a list
        browser.js("document.getElementById('change-share').click()")
        browser.wait("document.querySelector('dialog.sheet input[value=folder]')")
        browser.js("document.querySelector('dialog.sheet input[value=folder]').click()")
        browser.js(
            "const list = document.getElementById('share-folder'); list.value = 'My recordings';"
            "list.dispatchEvent(new Event('change', { bubbles: true }));"
        )
        browser.click("dialog.sheet button", "Save")
        browser.wait("document.querySelector('[data-card=switch]').innerText.includes('You share the folder My recordings')")
        assert "/music/My recordings" in config.read_text(encoding="utf-8")
        browser.click("[data-card=switch] button", "Turn off")
        browser.wait("document.getElementById('turn-on-runs')")
        lossless.reconcile()  # the server's worker does it within seconds; it is off in this test
        assert not config.exists()


def test_skip_takes_back_what_was_switched_on_that_page(server: Server) -> None:
    """Switching lyrics off and then skipping the page is not a "no": they are still on, and so is Suggestions on the next page."""
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Features")
        browser.wait("document.querySelector('[data-addon=lyrics]')")
        browser.click("[data-addon=lyrics]")
        assert browser.js("document.querySelector('[data-addon=lyrics]').getAttribute('aria-checked')") == "false"
        browser.click(".wfoot button", "Skip")
        browser.wait("document.querySelector('[data-addon=backups]')")
        assert browser.js("document.querySelector('[data-addon=recommendations]').getAttribute('aria-checked')") == "true"
        browser.click(".wfoot button", "Back")
        browser.wait("document.querySelector('[data-addon=lyrics]')")
        assert browser.js("document.querySelector('[data-addon=lyrics]').getAttribute('aria-checked')") == "true"


def test_the_soulseek_card_asks_its_own_questions_and_switches_it_on_and_off(own_server: tuple[Server, Any, Path]) -> None:
    server, lossless, own = own_server
    card = "document.querySelector('[data-addon=lossless]')"
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Features")
        browser.wait(card)
        browser.js(f"{card}.click()")
        browser.wait("document.querySelector('dialog.sheet input[name=way]')")
        browser.js("document.querySelector('dialog.sheet input[value=runs]').click()")
        browser.click("dialog.sheet button", "Continue")
        browser.wait("document.querySelector('dialog.sheet input[name=share]')")
        browser.js("document.querySelector('dialog.sheet input[value=nothing]').click()")
        browser.click("dialog.sheet button", "I have read this and I take responsibility")
        browser.wait(f"{card}.getAttribute('aria-checked') === 'true'")
        assert lossless.mode() == "runs" and (own / "encore-slskd.yml").exists()
        browser.js(f"{card}.click()")
        browser.click(".wfoot button", "Continue")
        browser.click(".wfoot button", "Continue")
        browser.wait("document.querySelector('.sum')")
        browser.click(".wfoot button", "Save")
        browser.wait("document.body.innerText.includes('Saved.')")
        assert lossless.mode() == "off"


def test_real_albums_already_on_shows_its_warning_on_its_card(own_server: tuple[Server, Any, Path]) -> None:
    server, lossless, _ = own_server
    store = HostSettings(lossless._db)  # noqa: SLF001
    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Features")
        browser.wait("document.querySelector('[data-addon=album-pass]')")
        assert browser.js("document.querySelector('[data-addon=album-pass]').getAttribute('aria-checked')") == "true"
        assert "written into the file on your disk" in browser.text("[data-unread=album-pass]")
        assert store.accepted_version("album-pass") is None
        browser.click("[data-unread=album-pass] button", "Keep it on")
        assert browser.js("document.querySelector('[data-unread=album-pass]')") is None
        browser.click(".wfoot button", "Continue")
        browser.click(".wfoot button", "Continue")
        browser.wait("document.querySelector('.sum')")
        browser.click(".wfoot button", "Save")
        browser.wait("document.body.innerText.includes('Saved.')")
        assert store.accepted_version("album-pass") == 1
        browser.wait("document.querySelector('[data-addon=album-pass]')")
        assert browser.js("document.querySelector('[data-unread=album-pass]')") is None, "accepted: not shown again"


@pytest.fixture()
def their_slskd() -> Iterator[str]:
    """The Host's own slskd, played by the fake. Yields its address."""
    with served(FakeSlskd()) as address:
        yield address


def test_connecting_your_own_slskd_from_the_card(server: Server, their_slskd: str) -> None:
    """This test server has no Soulseek program, so the card goes straight to the Host's own. A wrong key is said and leaves it off."""
    token = server.sign_in("marwa")
    card = "document.querySelector('[data-addon=lossless]')"

    def send(key: str) -> None:
        browser.js(
            f"document.getElementById('slskd-own-address').value = {json.dumps(their_slskd)};"
            f"document.getElementById('slskd-own-key').value = {json.dumps(key)};"
            "document.getElementById('slskd-own-key').dispatchEvent(new Event('input', { bubbles: true }));"
        )
        browser.click("dialog.sheet button", "I have read this and I take responsibility")

    with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
        sign_in_page(browser, server, "marwa", "pw-marwa")
        browser.wait("document.querySelector('.arail')")
        browser.click(".arail button", "Features")
        browser.wait(card)
        browser.click("[data-yours=lossless]")
        browser.wait("document.getElementById('slskd-own-key')")
        send("a-wrong-made-up-key")
        browser.wait("document.querySelector('dialog.sheet .error').textContent.includes('did not accept the key')")
        assert browser.js(f"{card}.getAttribute('aria-checked')") == "false"
        send(KEY)
        # no download folder is shared with this server: the step that is left is said
        browser.wait("document.body.textContent.includes('encore soulseek downloads')")
        browser.wait(f"{card}.getAttribute('aria-checked') === 'true'")
        assert KEY not in browser.js("document.body.innerHTML")
    status = server.api("GET", "/admin/soulseek", token=token)
    assert status["address"] == their_slskd and status["keySet"] is True and status["mode"] == "yours"
    assert KEY not in json.dumps(status)
    server.api("PUT", "/admin/addons/lossless", {"state": "off"}, token=token)


def test_the_first_run_page_connects_a_music_server_the_host_already_runs(tmp_path: Path) -> None:
    """P3-11: the button on the first-run page, its words when it is refused, and where it ends."""
    theirs = TheirServer()
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=library(tmp_path),
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        server_name="Our music",
        setup_code="7KQ-4MZ",
    )
    app = create_app(settings, verifier=FakeVerifier())
    running = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning"))
    thread = threading.Thread(target=running.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 15
    while not running.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert running.started, "the test server did not start"
    app.state.services.own_server_client = theirs.client()
    base = f"http://127.0.0.1:{running.servers[0].sockets[0].getsockname()[1]}"
    try:
        with Browser(EXECUTABLE) as browser:  # type: ignore[arg-type]
            browser.go(f"{base}/encore/setup?code=7KQ-4MZ")
            browser.wait("document.getElementById('again')")
            browser.js("document.querySelector('details').open = true; document.querySelector('details button').click();")
            browser.wait("document.getElementById('address')")
            assert "changes no account, playlist or file" in browser.text(".login")
            fill(browser, address="music.example:4533", user="alex", password="not it")
            browser.js("document.querySelector('form').requestSubmit();")
            browser.wait("document.querySelector('.error').textContent.length > 0")
            assert "did not accept that name and password" in browser.text(".error")
            fill(browser, password="pw-alex")
            browser.js("document.querySelector('form').requestSubmit();")
            browser.wait(
                "document.querySelector('.login h1') && document.querySelector('.login h1').textContent.includes('connected')"
            )
            assert "It holds 1 song." in browser.text(".login")
            assert browser.js("sessionStorage.getItem('encore.admin.token') !== null") is True
            browser.js("document.querySelector('button.primary').click();")
            browser.wait("document.querySelector('.wizard')")
        assert theirs.writes() == []
    finally:
        running.should_exit = True
        running.force_exit = True
        thread.join(timeout=5)
