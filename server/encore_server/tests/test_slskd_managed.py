"""Encore's own slskd (docs/35 "Runs"): the yes that comes first, the settings file that switches it on and off, and what the page is told.

slskd itself is replaced by `slskd_fake.py`; the real program is proved in `e2e/slskd_e2e.sh` (CI), with no route to Soulseek.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

import httpx
import pytest

from encore_server.addons.lossless import ACCEPT_LABEL, ADDON
from encore_server.errors import ApiError
from encore_server.host_settings import HostSettings, addon_key
from encore_server.lossless import managed
from encore_server.lossless.service import RUN_KEY, RUN_NAME, RUN_PASSWORD, Lossless
from encore_server.lossless.slskd import Slskd
from encore_server.ops import addon as ops_addon
from tests.test_lossless import Rig

VERSION = ADDON.risk_text_version


class Own:
    """A server with Encore's own slskd beside it: the shared folder, and a sign of life when [there]."""

    def __init__(self, tmp_path: Path, *, there: bool = True) -> None:
        self.rig = Rig(tmp_path, connect=False, on=False)
        self.folder = tmp_path / "slskd"
        self.folder.mkdir()
        self.signed_in = True
        self.watching = True  # slskd still tries to sign in
        self.answering = True
        self.service = self.make()
        if there:
            self.alive()

    def alive(self) -> None:
        sign = self.folder / managed.ALIVE_NAME
        sign.write_text("idle\n")
        os.utime(sign, (self.rig.clock.now, self.rig.clock.now))

    def make(self) -> Lossless:
        def answer(request: httpx.Request) -> httpx.Response:
            if not self.answering:
                raise httpx.ConnectError("nothing there")
            assert request.url.host == "slskd" and request.url.port == 5030, "Encore's own slskd is asked, at its own address"
            assert request.headers["X-API-Key"] == HostSettings(self.rig.db).get(RUN_KEY)
            return httpx.Response(
                200,
                json={
                    "server": {"isConnected": self.signed_in, "isLoggedIn": self.signed_in, "isTransitioning": False},
                    "connectionWatchdog": {"isEnabled": self.watching and not self.signed_in},
                    "shares": {"scanning": False, "scanPending": False},
                },
            )

        return Lossless(
            self.rig.db,
            self.rig.music,
            None,
            self.rig.navidrome,  # type: ignore[arg-type]
            slskd_factory=lambda address, key: Slskd(address, key, client=httpx.Client(transport=httpx.MockTransport(answer))),
            clock=self.rig.clock,
            slskd_dir=self.folder,
        )

    def setup(self, **over: Any) -> None:
        said: dict[str, Any] = {"risk_version": VERSION, "name": None, "password": None, "share": "nothing", "by": "p_owner"}
        said.update(over)
        self.service.setup(**said)

    def written(self) -> dict[str, Any]:
        return json.loads((self.folder / managed.CONFIG_NAME).read_text(encoding="utf-8"))


@pytest.fixture()
def own(tmp_path: Path) -> Own:
    return Own(tmp_path)


def test_nothing_is_written_saved_or_switched_on_without_the_yes(own: Own) -> None:
    for wrong in (None, VERSION - 1, True, "2"):
        with pytest.raises(ApiError) as refused:
            own.setup(risk_version=wrong)
        assert refused.value.details and refused.value.details["acceptLabel"] == ACCEPT_LABEL
        assert "18 or older" in refused.value.details["riskText"]
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists() and HostSettings(own.rig.db).get(RUN_NAME) is None
    assert own.service.mode() == "off" and ACCEPT_LABEL == "I have read this and I take responsibility"
    # and the add-on's own switch refuses it too, even with an account saved
    HostSettings(own.rig.db).put_many({RUN_NAME: "somebody", RUN_PASSWORD: "secret", RUN_KEY: "k" * 40}, "x")
    with pytest.raises(ApiError, match="Read the warning"):
        ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "runs", by="p_owner")


def test_the_yes_is_recorded_with_who_when_and_which_words(own: Own) -> None:
    before = int(time.time() * 1000)
    own.setup()
    stored = json.loads(HostSettings(own.rig.db).get("accepted.lossless") or "{}")
    assert stored["by"] == "p_owner" and stored["version"] == VERSION and before <= stored["at"] <= time.time() * 1000 + 1000


def test_changed_words_stop_everything_until_they_are_accepted_again(own: Own) -> None:
    own.setup()
    assert (own.folder / managed.CONFIG_NAME).exists() and own.service.on()
    HostSettings(own.rig.db).accept("lossless", VERSION - 1, "p_owner")  # what was accepted is older than what is shown now
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists(), "slskd is stopped"
    assert not own.service.on() and own.service.blocker() == "Read the warning and accept it first."
    assert own.service.connection().state == "accept"
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "runs", by="p_owner", risk_text_version=VERSION)
    own.service.reconcile()
    assert own.service.on() and (own.folder / managed.CONFIG_NAME).exists()


def test_an_account_is_made_once_and_used_again(own: Own) -> None:
    own.setup()
    first = own.service.account()
    assert first["made"] is True and 1 <= len(first["name"]) <= 30 and len(first["password"]) >= 16
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "off", by="p_owner")
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()
    own.setup()
    assert own.service.account() == first, "off and on again signs in as the same account"
    own.setup(name="Their Name", password='p"a#s: s')
    assert own.service.account() == {"name": "Their Name", "password": 'p"a#s: s', "made": False}
    assert own.written()["soulseek"] == {"username": "Their Name", "password": 'p"a#s: s'}, "quotes and # arrive as typed"
    own.setup()
    assert own.service.account()["made"] is True and own.service.account()["name"] != "Their Name"


def test_the_settings_share_nothing_replace_the_web_sign_in_and_hold_the_key(own: Own) -> None:
    own.setup()
    settings = own.written()
    assert settings["shares"]["directories"] == []
    sign_in = settings["web"]["authentication"]
    assert sign_in["username"] != "slskd" and sign_in["password"] != "slskd" and len(sign_in["password"]) >= 24
    assert sign_in["api_keys"]["encore"] == {
        "key": HostSettings(own.rig.db).get(RUN_KEY),
        "role": "readwrite",
        "cidr": "0.0.0.0/0,::/0",
    }
    assert settings["directories"] == {"downloads": "/app/downloads", "incomplete": "/app/incomplete"}
    assert settings["web"]["https"]["disabled"] is True and settings["flags"]["no_version_check"] is True
    assert (own.folder / "downloads").is_dir() and (own.folder / "incomplete").is_dir()
    if os.name == "posix":
        assert (own.folder / managed.CONFIG_NAME).stat().st_mode & 0o777 == 0o600
    own.setup(share="library")
    shares = own.written()["shares"]
    assert shares["directories"] == ["/music"] and any("encore-lossless" in f for f in shares["filters"])


def test_the_same_choice_again_leaves_the_file_as_it_is(own: Own) -> None:
    own.setup()
    path = own.folder / managed.CONFIG_NAME
    os.utime(path, (1, 1))
    own.service.reconcile()
    assert path.stat().st_mtime == 1, "a rewrite would start slskd again"


def test_setup_says_in_words_when_the_program_is_not_here(tmp_path: Path) -> None:
    own = Own(tmp_path, there=False)
    with pytest.raises(ApiError, match="sudo encore update"):
        own.setup()
    status = own.service.status()["run"]
    assert status["available"] is False and "sudo encore update" in status["unavailable"]
    old = Lossless(own.rig.db, own.rig.music, None, own.rig.navidrome)  # type: ignore[arg-type]
    with pytest.raises(ApiError, match="Connect your own slskd instead"):
        old.setup(risk_version=VERSION, name=None, password=None, share="nothing", by="x")
    assert HostSettings(own.rig.db).get(RUN_NAME) is None
    own.alive()
    own.rig.clock.now += managed.ALIVE_S + 1
    with pytest.raises(ApiError, match="not running"):
        own.setup()  # a sign of life that is old is none


@pytest.mark.parametrize(
    "bad",
    [
        {"share": "everything"},
        {"share": None},
        {"name": "only a name"},
        {"password": "only a password"},
        {"name": " padded ", "password": "x"},
        {"name": "x" * 31, "password": "x"},
        {"name": "né", "password": "x"},
        {"name": "fine", "password": ""},
        {"name": "fine", "password": "line\nbreak"},
    ],
)
def test_what_cannot_be_is_refused_and_nothing_is_saved(own: Own, bad: dict[str, Any]) -> None:
    with pytest.raises(ApiError):
        own.setup(**bad)
    assert HostSettings(own.rig.db).get(RUN_NAME) is None and own.service.mode() == "off"


def test_the_connection_says_starting_connected_or_refused(own: Own) -> None:
    own.setup()
    own.answering = False
    assert own.service.connection().state == "starting"
    own.answering, own.signed_in = True, False
    assert own.service.connection().state == "starting", "it still tries: the server cannot be reached"
    own.watching = False
    refused = own.service.connection()
    assert refused.state == "refused" and "did not accept" in refused.words
    own.signed_in = True
    assert own.service.connection() == own.service.connection() and own.service.connection().state == "connected"


def test_switching_off_with_the_command_is_followed_by_the_server(own: Own) -> None:
    own.setup()
    HostSettings(own.rig.db).put(addon_key("lossless"), "off", "command")  # what `encore addon lossless off` stores
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()


def test_neither_the_password_nor_the_key_is_in_the_status(own: Own) -> None:
    own.setup()
    stored = HostSettings(own.rig.db)
    said = json.dumps(own.service.status())
    assert stored.get(RUN_PASSWORD) not in said and stored.get(RUN_KEY) not in said  # type: ignore[operator]
    assert own.service.status()["mode"] == "runs" and own.service.status()["run"]["name"] == stored.get(RUN_NAME)


def test_the_own_slskd_of_a_person_is_kept_while_encores_runs(own: Own) -> None:
    own.service.connect("http://theirs.invalid:5030", "their-key-0000000000", by="x", risk_version=VERSION)
    own.setup()
    assert own.service.status()["address"] == "http://theirs.invalid:5030" and own.service.status()["keySet"] is True
    assert own.service._stored()[0] == managed.ADDRESS  # noqa: SLF001
    ops_addon.set_state(own.rig.db, lambda _: "off", "lossless", "yours", by="x", risk_text_version=VERSION)
    assert own.service._stored() == ("http://theirs.invalid:5030", "their-key-0000000000")  # noqa: SLF001
    own.service.reconcile()
    assert not (own.folder / managed.CONFIG_NAME).exists()
