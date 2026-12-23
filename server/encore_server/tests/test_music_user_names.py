"""One music-server account is one person, whatever the case of its name (the audit's case-of-the-name hole).

The rule pinned here is the music server's own, measured on a real Navidrome 0.64.2 (22 Dec 2026, the image of
`tests/integration`): it folds ASCII letters only. `nina`, `Nina` and `NINA` are one account (it refuses to make a
second one), while `josé` and `JOSÉ` are two accounts, each signed in only by its own spelling, and so are
`straße`/`STRAßE` against `STRASSE`, `σ` against `Σ`, and the Kelvin sign against `k`. A wider fold would take two
real people for one; the exact text keeps the hole.

Every test of a hole asserts the fixed behaviour and was seen red on `main` before the change (the pull request has
the output); the `josé`/`JOSÉ` test is the counterpart that fails if a later change folds too much.
"""

from __future__ import annotations

import itertools
import json
import re
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import Future, ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from encore_server import jam_store, library
from encore_server.accounts import hash_code
from encore_server.api import create_app
from encore_server.auth import issue_device, subsonic_token
from encore_server.config import Settings
from encore_server.errors import ApiError
from encore_server.music_names import music_account_locked, music_user_key
from tests.conftest import creds
from tests.test_accounts import FakeAdmin
from tests.test_route_table import flat

V1 = "/encore/api/v1"
AWAY = "https://away.example"
#: What makes a request public here: it arrives by the away address (the host name the internet reaches the server by).
#: The address of the connection is the test client's own name, which is not a public address.
PUBLIC = {"host": "away.example"}

_ASCII = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


class MusicServerAsMeasured:
    """The music server's login as the measurement describes it: ASCII case is one account, everything else is exact.

    It holds `josé` and `JOSÉ` as two accounts with two passwords, as a real 0.64.2 does.
    """

    def __init__(self) -> None:
        self.passwords = {"marwa": "pw-marwa", "nina": "pw-nina", "bob": "pw-bob", "josé": "pw-josé", "JOSÉ": "pw-JOSÉ"}
        self.admins = {"marwa"}
        self.checks = 0

    @staticmethod
    def account(user: str) -> str:
        return user.translate(_ASCII)

    def verify(self, user: str, token: str, salt: str) -> bool:
        self.checks += 1
        password = self.passwords.get(self.account(user))
        return password is not None and subsonic_token(password, salt) == token

    def is_admin(self, user: str, token: str, salt: str) -> bool:
        return self.account(user) in self.admins


def settings_for(tmp_path: Path, *, away: bool = False) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "m",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        away_url=AWAY if away else "",
    )


@pytest.fixture()
def music() -> MusicServerAsMeasured:
    return MusicServerAsMeasured()


@pytest.fixture()
def client(tmp_path: Path, music: MusicServerAsMeasured) -> Iterator[TestClient]:
    with TestClient(create_app(settings_for(tmp_path), verifier=music, navidrome_admin=FakeAdmin(music))) as made:  # type: ignore[arg-type]
        yield made


def sign_in(client: TestClient, user: str, password: str) -> httpx.Response:
    return client.post(f"{V1}/auth/login", json={"username": user, "password": password, "deviceName": "phone"})


def lock(client: TestClient, person_id: str) -> None:
    answer = client.patch(f"{V1}/people/{person_id}", params=creds("marwa", "pw-marwa"), json={"locked": True})
    assert answer.status_code == 200, answer.text


def people_named(client: TestClient, name: str) -> list[dict[str, object]]:
    items = client.get(f"{V1}/people", params=creds("marwa", "pw-marwa")).json()["items"]
    return [p for p in items if music_user_key(str(p["username"])) == music_user_key(name)]


# --------------------------------------------------------------------------------------------- the rule itself


def test_the_music_servers_case_rule_is_ascii_only() -> None:
    """Measured, not guessed: A-Z fold; É, ß/ẞ, Σ/σ and the Kelvin sign do not."""
    assert music_user_key("Nina") == music_user_key("nina") == "nina"
    assert music_user_key("José") == music_user_key("josé"), "J is an ASCII letter"
    assert music_user_key("JOSÉ") != music_user_key("josé"), "É is not folded to é by the music server"
    assert music_user_key("STRAßE") == music_user_key("straße")
    assert music_user_key("STRASSE") != music_user_key("straße")
    assert music_user_key("Σ") != music_user_key("σ")
    assert music_user_key("\u212a") != music_user_key("k"), "the Kelvin sign is not k"
    assert music_user_key("nina ") != music_user_key("nina"), "the music server does not trim"


# --------------------------------------------------------------------------------------------- the hole, at the doors


def test_a_lock_holds_when_the_name_is_typed_in_another_case(client: TestClient, music: MusicServerAsMeasured) -> None:
    assert sign_in(client, "marwa", "pw-marwa").status_code == 200  # the first person is the owner
    nina = sign_in(client, "nina", "pw-nina").json()["person"]
    lock(client, nina["id"])

    for spelling in ("nina", "Nina", "NINA"):
        answer = sign_in(client, spelling, "pw-nina")
        assert answer.status_code == 403, (spelling, answer.text)
        assert "locked" in answer.text
        # The reason, so a newer app need not compare the English sentence.
        assert answer.json()["error"]["details"] == {"reason": "account_locked"}, (spelling, answer.text)

    # The music-server door (u, t, s) is the same lock.
    for spelling in ("nina", "Nina"):
        answer = client.get(f"{V1}/me", params=creds(spelling, "pw-nina"))
        assert answer.status_code == 403, spelling
        assert answer.json()["error"]["details"] == {"reason": "account_locked"}, (spelling, answer.text)

    # A lock is answered BEFORE the password is looked at: a wrong one gets the same refusal, never a 401.
    wrong = sign_in(client, "nina", "not-the-password")
    assert wrong.status_code == 403, wrong.text
    assert wrong.json()["error"]["details"] == {"reason": "account_locked"}, wrong.text

    assert [p["username"] for p in people_named(client, "nina")] == ["nina"], "no second person row"


def test_a_changed_case_never_makes_a_locked_person_an_owner_again(client: TestClient, music: MusicServerAsMeasured) -> None:
    music.admins.add("nina")  # the music server's own administrator list
    sign_in(client, "marwa", "pw-marwa")
    nina = sign_in(client, "nina", "pw-nina").json()["person"]
    assert nina["role"] == "owner"
    lock(client, nina["id"])

    answer = sign_in(client, "Nina", "pw-nina")

    assert answer.status_code == 403, answer.text
    rows = people_named(client, "nina")
    assert len(rows) == 1 and rows[0]["locked"] is True and rows[0]["role"] == "owner", "one row, still locked"


def test_a_wrong_password_under_another_case_is_counted_on_the_persons_row(
    client: TestClient, music: MusicServerAsMeasured
) -> None:
    sign_in(client, "marwa", "pw-marwa")
    sign_in(client, "nina", "pw-nina")

    assert sign_in(client, "Nina", "not-the-password").status_code == 401

    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        counted = conn.execute("SELECT failed_logins FROM person WHERE navidrome_user = 'nina'").fetchone()[0]
    assert counted == 1, "a wrong password for another case counts on the one account"


class RemembersGood(MusicServerAsMeasured):
    """The real verifier's memory of a login it accepted a moment ago (`known_good`): such a login skips `_refuse_locked`."""

    def known_good(self, user: str, token: str, salt: str) -> bool:
        return True


def test_a_remembered_good_login_does_not_step_over_a_lock_on_another_row(tmp_path: Path) -> None:
    """`check_music_login` returns early for a login the music server accepted a moment ago; the lock must still be read."""
    music = RemembersGood()
    with TestClient(create_app(settings_for(tmp_path), verifier=music)) as client:  # type: ignore[arg-type]
        add_row(client, "pn_" + "9" * 26, "nina", "member", 1_000)
        add_row(client, "pn_" + "A" * 26, "Nina", "member", 2_000)
        set_locked(client, "Nina", True)

        answer = client.get(f"{V1}/me", params=creds("nina", "pw-nina"))

        assert answer.status_code == 403, answer.text


def test_a_lock_that_lands_before_the_device_is_made_says_why(
    tmp_path: Path, music: MusicServerAsMeasured, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The sign-in's second lock check, inside its write: a lock that lands after the first check must refuse with
    the reason too, and leave no new device behind."""
    with TestClient(create_app(settings_for(tmp_path), verifier=music)) as client:  # type: ignore[arg-type]
        sign_in(client, "marwa", "pw-marwa")
        sign_in(client, "nina", "pw-nina")
        real = library.ensure_person

        def locked_before_making(conn: Any, user: str, **kw: Any) -> Any:
            conn.execute("UPDATE person SET locked = 1 WHERE navidrome_user = ?", (user,))
            return real(conn, user, **kw)

        monkeypatch.setattr(library, "ensure_person", locked_before_making)

        answer = sign_in(client, "nina", "pw-nina")

        assert answer.status_code == 403, answer.text
        assert answer.json()["error"]["details"] == {"reason": "account_locked"}, answer.text
        with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
            devices = conn.execute("SELECT COUNT(*) FROM device").fetchone()[0]
        assert devices == 2, "the refused sign-in left no new device"


# --------------------------------------------------------------------------------------------- the public and home Subsonic doors


def subsonic_app(tmp_path: Path, music: MusicServerAsMeasured, asked: list[str]) -> TestClient:
    def music_answer(_: httpx.Request) -> httpx.Response:
        asked.append("asked")
        return httpx.Response(
            200, headers={"content-type": "application/json"}, stream=httpx.ByteStream(b'{"subsonic-response":{"status":"ok"}}')
        )

    upstream = httpx.AsyncClient(transport=httpx.MockTransport(music_answer))
    return TestClient(create_app(settings_for(tmp_path, away=True), verifier=music, gateway_client=upstream))


def test_the_public_subsonic_door_holds_the_lock_for_another_case(tmp_path: Path, music: MusicServerAsMeasured) -> None:
    asked: list[str] = []
    with subsonic_app(tmp_path, music, asked) as client:
        sign_in(client, "marwa", "pw-marwa")
        nina = sign_in(client, "nina", "pw-nina").json()["person"]
        lock(client, nina["id"])

        for spelling in ("nina", "Nina"):
            answer = client.get("/rest/ping.view", params=creds(spelling, "pw-nina"), headers=PUBLIC)
            assert answer.status_code == 403, (spelling, answer.text)
            # The public door answers in the API's own error envelope, so it carries the reason.
            assert answer.json()["error"]["details"] == {"reason": "account_locked"}, (spelling, answer.text)

    assert asked == [], "a locked account never reaches the music server"


def test_the_home_subsonic_door_holds_the_lock_too_and_leaves_a_non_encore_user_alone(
    tmp_path: Path, music: MusicServerAsMeasured
) -> None:
    asked: list[str] = []
    with subsonic_app(tmp_path, music, asked) as client:
        sign_in(client, "marwa", "pw-marwa")
        nina = sign_in(client, "nina", "pw-nina").json()["person"]
        lock(client, nina["id"])

        for spelling in ("nina", "Nina"):
            answer = client.get("/rest/ping.view", params=creds(spelling, "pw-nina"))
            assert answer.status_code == 403, (spelling, answer.text)
            assert b"locked" in answer.content
            # The home door answers in the Subsonic shape, which has no `details`: the app can only read
            # this server's own code-0 refusal and its sentence there, never a reason.
            assert b'code="0"' in answer.content and b"details" not in answer.content, (spelling, answer.text)

        # The same at home in JSON: the Subsonic shape has no details in either format.
        as_json = client.get("/rest/ping.view", params={**creds("nina", "pw-nina"), "f": "json"})
        assert as_json.status_code == 403, as_json.text
        error = json.loads(as_json.content)["subsonic-response"]["error"]
        assert set(error) == {"code", "message"} and error["code"] == 0 and "locked" in error["message"], as_json.text

        # A music-server account that is no Encore person is passed on exactly as before.
        stranger = client.get("/rest/ping.view", params={"u": "guest-of-the-house", "p": "x"})
        assert stranger.status_code == 200

    assert len(asked) == 1, "only the non-Encore user reached the music server"


def test_the_home_subsonic_door_holds_the_lock_for_a_jwt_login_too(tmp_path: Path, music: MusicServerAsMeasured) -> None:
    """`jwt` is the music server's own signed-in token, and it reads it as a credential: the guard must read it as a login too."""
    asked: list[str] = []
    with subsonic_app(tmp_path, music, asked) as client:
        sign_in(client, "marwa", "pw-marwa")
        nina = sign_in(client, "nina", "pw-nina").json()["person"]
        lock(client, nina["id"])

        answer = client.get("/rest/ping.view", params={"u": "Nina", "jwt": "a-token", "v": "1.16.1", "c": "app"})
        assert answer.status_code == 403, answer.text
        assert b"locked" in answer.content

        guest = client.get("/rest/ping.view", params={"u": "guest-of-the-house", "jwt": "a-token"})
        assert guest.status_code == 200, "a music-server user who is no Encore person is untouched"

    assert len(asked) == 1, "only the non-Encore user reached the music server"


def test_the_home_subsonic_door_holds_the_lock_for_an_api_key_login_too(tmp_path: Path, music: MusicServerAsMeasured) -> None:
    """A call that names `u` is that person's call, whatever secret it carries: the lock holds for an API key too.

    An API key ALONE names nobody (this music server takes none), so such a client is still passed on untouched."""
    asked: list[str] = []
    with subsonic_app(tmp_path, music, asked) as client:
        sign_in(client, "marwa", "pw-marwa")
        nina = sign_in(client, "nina", "pw-nina").json()["person"]
        lock(client, nina["id"])

        answer = client.get("/rest/ping.view", params={"u": "Nina", "apiKey": "ndk-abc", "v": "1.16.1", "c": "app"})
        assert answer.status_code == 403, answer.text
        assert b"locked" in answer.content

        only_key = client.get("/rest/ping.view", params={"apiKey": "ndk-abc"})
        assert only_key.status_code == 200, "a client that sends only an API key names nobody and is left alone"

    assert len(asked) == 1, "only the call that names nobody reached the music server"


# --------------------------------------------------------------------------------------------- two rows for one account


def add_row(client: TestClient, person_id: str, user: str, role: str, created: int) -> None:
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, user, user, role, created),
        )


def set_locked(client: TestClient, user: str, locked: bool) -> None:
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE person SET locked = ? WHERE navidrome_user = ?", (1 if locked else 0, user))


def test_two_rows_of_one_account_are_locked_together_and_a_sign_in_lands_on_the_oldest(
    client: TestClient, music: MusicServerAsMeasured
) -> None:
    """A database from before the rule may hold `nina` and `Nina` (a sign-in that did not find its row made the second)."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "1" * 26, "pn_" + "2" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "owner", 2_000)  # the role the hole gave it when the music server listed the account as admin

    set_locked(client, "Nina", True)
    for spelling in ("nina", "Nina", "NINA"):
        assert sign_in(client, spelling, "pw-nina").status_code == 403, (spelling, "a lock on either row holds")
    set_locked(client, "nina", True)
    set_locked(client, "Nina", False)
    assert sign_in(client, "Nina", "pw-nina").status_code == 403, "and the other way round"

    set_locked(client, "nina", False)
    answer = sign_in(client, "NINA", "pw-nina")
    assert answer.status_code == 200, answer.text
    assert answer.json()["person"]["id"] == oldest, "the oldest row is the person (its library, and not the bug-made role)"
    assert len(people_named(client, "nina")) == 2, "nothing is deleted or merged"


def test_a_device_of_the_other_row_stops_when_the_account_is_locked(client: TestClient, music: MusicServerAsMeasured) -> None:
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "3" * 26, "pn_" + "4" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        _, token = issue_device(conn, later, "phone")  # a device of the second row, signed in before the lock

    lock(client, oldest)

    assert client.get(f"{V1}/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401, (
        "the account's lock ends every row's devices"
    )


def test_unlocking_one_row_unlocks_the_account(client: TestClient, music: MusicServerAsMeasured) -> None:
    """The owner sees two rows and unlocks one: the lock is the account's, so it must be gone from both."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "B" * 26, "pn_" + "C" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    lock(client, oldest)
    assert sign_in(client, "nina", "pw-nina").status_code == 403

    answer = client.patch(f"{V1}/people/{later}", params=creds("marwa", "pw-marwa"), json={"locked": False})

    assert answer.status_code == 200, answer.text
    assert sign_in(client, "nina", "pw-nina").status_code == 200, "both rows are unlocked"


def test_removing_one_row_deletes_only_it_and_locks_the_other(client: TestClient, music: MusicServerAsMeasured) -> None:
    """Root's ruling: a removal never deletes a library the owner did not see; the other row is locked instead."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "D" * 26, "pn_" + "E" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        _, token = issue_device(conn, oldest, "phone")

    answer = client.delete(f"{V1}/people/{later}", params=creds("marwa", "pw-marwa"))

    assert answer.status_code == 200, answer.text
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        left = [
            (r["navidrome_user"], r["locked"])
            for r in conn.execute("SELECT navidrome_user, locked FROM person WHERE navidrome_user IN ('nina', 'Nina')")
        ]
    assert left == [("nina", 1)], "the chosen row is gone, the other is kept and locked"
    assert client.get(f"{V1}/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401, "its device ended"


def test_a_removal_that_keeps_a_row_keeps_the_music_account_it_signs_in_with(
    client: TestClient, music: MusicServerAsMeasured
) -> None:
    """The kept row is locked, not deleted: its music-server account must stay too.

    Deleted with the chosen row, the kept row can never sign in again once it is unlocked - while the
    last-owner rule counts it as an owner a sign-in can reach (docs/32 AC-23, AC-26)."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "H" * 26, "pn_" + "K" * 26
    add_row(client, oldest, "bob", "owner", 1_000)
    add_row(client, later, "Bob", "member", 2_000)

    assert client.delete(f"{V1}/people/{oldest}", params=creds("marwa", "pw-marwa")).status_code == 200
    unlocked = client.patch(f"{V1}/people/{later}", params=creds("marwa", "pw-marwa"), json={"locked": False})

    assert unlocked.status_code == 200, unlocked.text
    assert sign_in(client, "bob", "pw-bob").status_code == 200, "the kept row is one a sign-in can reach"


def test_a_lock_ends_a_reset_link_of_any_row_and_no_link_is_made(client: TestClient, music: MusicServerAsMeasured) -> None:
    """A lock is the account's: it ends the open link of every row, and no row of a locked account gets a new one."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "Y" * 26, "pn_" + "Z" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    made = client.post(f"{V1}/people/{oldest}/reset", params=creds("marwa", "pw-marwa"))
    assert made.status_code == 201, made.text
    code = made.json()["reset"]["code"]

    lock(client, later)

    assert client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one"}).status_code == 400
    assert client.post(f"{V1}/people/{oldest}/reset", params=creds("marwa", "pw-marwa")).status_code == 409


def test_a_new_reset_link_cancels_the_open_link_of_every_row(client: TestClient) -> None:
    """AC-24: a new link cancels an old one - and one music-server account is one person, so for every row of it."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "2" * 26, "pn_" + "3" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    first = client.post(f"{V1}/people/{oldest}/reset", params=creds("marwa", "pw-marwa")).json()["reset"]["code"]
    second = client.post(f"{V1}/people/{later}/reset", params=creds("marwa", "pw-marwa")).json()["reset"]["code"]

    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        open_rows = conn.execute("SELECT COUNT(*) FROM reset_code WHERE used_at IS NULL").fetchone()[0]
    older = client.post(f"{V1}/auth/reset", json={"code": first, "password": "a brand new one"})

    assert open_rows == 1, "the new link of the other row must cancel the old one"
    assert older.status_code == 400
    assert client.post(f"{V1}/auth/reset", json={"code": second, "password": "a brand new one"}).status_code == 200


def test_a_removal_that_locks_the_other_row_ends_its_reset_link(client: TestClient, music: MusicServerAsMeasured) -> None:
    """The row a removal keeps is locked, so its open link ends and no new one is made."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "W" * 26, "pn_" + "X" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    code = client.post(f"{V1}/people/{oldest}/reset", params=creds("marwa", "pw-marwa")).json()["reset"]["code"]

    assert client.delete(f"{V1}/people/{later}", params=creds("marwa", "pw-marwa")).status_code == 200

    assert client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one"}).status_code == 400
    assert client.post(f"{V1}/people/{oldest}/reset", params=creds("marwa", "pw-marwa")).status_code == 409


def test_a_removal_does_not_take_over_the_other_rows_own_lock(client: TestClient, music: MusicServerAsMeasured) -> None:
    """The row a removal keeps may already be locked by itself: it keeps that marker, so the account's unlock leaves it."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "S" * 26, "pn_" + "T" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    set_locked(client, "Nina", True)

    assert client.delete(f"{V1}/people/{oldest}", params=creds("marwa", "pw-marwa")).status_code == 200

    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        row = conn.execute("SELECT locked, locked_by_account FROM person WHERE id = ?", (later,)).fetchone()
    assert (row["locked"], row["locked_by_account"]) == (1, 0)


def test_unlocking_the_account_does_not_unlock_a_row_locked_by_itself(client: TestClient, music: MusicServerAsMeasured) -> None:
    """Root's ruling 4: a row locked for its own reason keeps its lock when the account is unlocked."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "N" * 26, "pn_" + "P" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    lock(client, oldest)  # the account's lock: both rows, marked as such
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE person SET locked_by_account = 0 WHERE navidrome_user = 'Nina'")  # its own lock

    client.patch(f"{V1}/people/{oldest}", params=creds("marwa", "pw-marwa"), json={"locked": False})

    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        rows = {
            r["navidrome_user"]: r["locked"]
            for r in conn.execute("SELECT navidrome_user, locked FROM person WHERE navidrome_user IN ('nina', 'Nina')")
        }
    assert rows == {"nina": 0, "Nina": 1}
    assert sign_in(client, "nina", "pw-nina").status_code == 403, "the account is still locked by the other row"


def test_unlocking_a_row_ends_a_link_a_lock_from_before_the_upgrade_left_open(client: TestClient) -> None:
    """An upgraded database can hold a locked row with an open link (the old code made links for locked people):
    unlocking must not let that link come back."""
    sign_in(client, "marwa", "pw-marwa")
    nina = "pn_" + "7" * 26
    add_row(client, nina, "nina", "member", 1_000)
    set_locked(client, "nina", True)  # an old lock: no account marker, as an upgraded database has it
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute(
            "INSERT INTO reset_code (id, person, code_hash, created_at, expires_at) VALUES (?,?,?,?,?)",
            ("rc_" + nina[-8:], nina, hash_code("OLD-OLD-OLD-O"), 1, 10**15),
        )

    unlocked = client.patch(f"{V1}/people/{nina}", params=creds("marwa", "pw-marwa"), json={"locked": False})
    used = client.post(f"{V1}/auth/reset", json={"code": "OLD-OLD-OLD-O", "password": "a brand new one"})

    assert unlocked.status_code == 200, unlocked.text
    assert used.status_code == 400, "the link that was open when the account was locked still works after an unlock"


def usable_owner(client: TestClient) -> bool:
    """Is there an owner ACCOUNT that a sign-in could still use (not locked under any spelling)?"""
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        owners = conn.execute("SELECT navidrome_user FROM person WHERE role = 'owner'").fetchall()
        return any(not music_account_locked(conn, row["navidrome_user"]) for row in owners)


LAST_OWNER = "A server needs at least one owner who is not locked out."


@pytest.mark.parametrize("order", list(itertools.permutations(("lock", "demote", "remove"))))
def test_the_last_owner_is_never_locked_out_in_any_order(
    client: TestClient, music: MusicServerAsMeasured, order: tuple[str, str, str]
) -> None:
    """Root's ruling 3: lock one spelling, demote the other, remove one - the account keeps a usable owner.

    The lock's answer is the last-owner refusal itself (its exact sentence), not the self-lock one: a change that
    drops that rule answers the self-lock sentence instead and fails here."""
    oldest, later = "pn_" + "Q" * 26, "pn_" + "R" * 26
    add_row(client, oldest, "bob", "owner", 1_000)
    add_row(client, later, "Bob", "owner", 2_000)
    for action in order:
        if action == "lock":
            refused = client.patch(f"{V1}/people/{oldest}", params=creds("bob", "pw-bob"), json={"locked": True})
            assert refused.status_code == 409, (order, refused.text)
            assert refused.json()["error"]["message"] == LAST_OWNER, (order, refused.text)
        elif action == "demote":
            assert client.patch(f"{V1}/people/{later}", params=creds("bob", "pw-bob"), json={"role": "member"}).status_code == 200
        else:
            assert client.delete(f"{V1}/people/{later}", params=creds("bob", "pw-bob")).status_code == 409
        assert usable_owner(client), (order, action)


def test_two_requests_at_once_never_lock_out_the_last_owner(client: TestClient, music: MusicServerAsMeasured) -> None:
    """Root's ruling 3, the two requests at the same time: the write lock makes them one after the other, and the second sees the first.

    The lock is refused by the last-owner rule with its own sentence, whichever request ran first."""
    oldest, later = "pn_" + "S" * 26, "pn_" + "T" * 26
    add_row(client, oldest, "bob", "owner", 1_000)
    add_row(client, later, "Bob", "owner", 2_000)

    def lock_it() -> tuple[int, str]:
        answer = client.patch(f"{V1}/people/{oldest}", params=creds("bob", "pw-bob"), json={"locked": True})
        return answer.status_code, answer.json().get("error", {}).get("message", "")

    def demote_it() -> tuple[int, str]:
        answer = client.patch(f"{V1}/people/{later}", params=creds("bob", "pw-bob"), json={"role": "member"})
        return answer.status_code, answer.json().get("error", {}).get("message", "")

    with ThreadPoolExecutor(2) as pool:
        answers = sorted(pool.map(lambda call: call(), (lock_it, demote_it)))

    assert answers == [(200, ""), (409, LAST_OWNER)], answers
    assert usable_owner(client)


def pause_the_first_delete(client: TestClient) -> tuple[Callable[[str], None], threading.Event, threading.Event]:
    """Hold the first music-server delete inside the call, so that a second request can be tried while it waits.

    Returns the real call, and the events that say it was entered and may go on."""
    admin = client.app.state.services.accounts._admin  # type: ignore[attr-defined]
    real = admin.delete_user
    entered, release = threading.Event(), threading.Event()
    calls = {"n": 0}
    guard = threading.Lock()

    def paused(username: str) -> None:
        with guard:
            calls["n"] += 1
            first = calls["n"] == 1
        if first:
            entered.set()
            assert release.wait(30), "the test must let the removal go on"
        real(username)

    admin.delete_user = paused
    return real, entered, release


def finished_within(request: Future[Any], seconds: float = 5.0) -> bool:
    """Did [request] finish within [seconds]? With the people lock it waits behind the paused removal, so it does not."""
    try:
        request.result(timeout=seconds)
    except FutureTimeout:
        return False
    return True


def test_a_lock_gives_up_when_a_removal_is_stuck_at_the_music_server(client: TestClient) -> None:
    """A removal holds the people lock while it asks the music server. A lock behind it must not wait without bound:
    it gives up after a bounded wait with server_busy, and the last owner is still kept."""
    owner, other = "pn_" + "5" * 26, "pn_" + "6" * 26
    add_row(client, owner, "bob", "owner", 1_000)
    add_row(client, other, "nina", "owner", 2_000)
    real, entered, release = pause_the_first_delete(client)
    try:
        with ThreadPoolExecutor(2) as pool:
            removing = pool.submit(lambda: client.delete(f"{V1}/people/{other}", params=creds("bob", "pw-bob")))
            assert entered.wait(30), "the removal never reached the music server"
            locking = pool.submit(
                lambda: client.patch(f"{V1}/people/{owner}", params=creds("nina", "pw-nina"), json={"locked": True})
            )
            answered = finished_within(locking)
            release.set()
            removed = removing.result(30)
            locked = locking.result(30)
    finally:
        client.app.state.services.accounts._admin.delete_user = real  # type: ignore[attr-defined]

    assert answered, "the lock request waited without bound for the removal's music-server call"
    assert locked.status_code == 503, locked.text
    assert locked.json()["error"]["code"] == "server_busy"
    assert removed.status_code == 200, removed.text
    assert usable_owner(client), "a removal and a lock at once left no owner who can sign in"


def test_two_owners_removing_each_other_at_once_keep_one_owner(client: TestClient) -> None:
    """Each removal is valid alone, and together they would delete both owners: one at a time. The second removal is
    refused - with the bounded wait it gives up (`server_busy`) instead of waiting for ever - and never deletes the last owner."""
    first, second = "pn_" + "7" * 26, "pn_" + "8" * 26
    add_row(client, first, "bob", "owner", 1_000)
    add_row(client, second, "nina", "owner", 2_000)
    add_row(client, "pn_" + "9" * 26, "josé", "member", 3_000)  # so a sign-in cannot make the server "first" again
    real, entered, release = pause_the_first_delete(client)
    try:
        with ThreadPoolExecutor(2) as pool:
            removing = pool.submit(lambda: client.delete(f"{V1}/people/{second}", params=creds("bob", "pw-bob")))
            assert entered.wait(30), "the removal never reached the music server"
            removing_too = pool.submit(lambda: client.delete(f"{V1}/people/{first}", params=creds("nina", "pw-nina")))
            # While the first removal waits at the music server, the second waits behind it - bounded, not for ever.
            finished_within(removing_too)
            release.set()
            removed = removing.result(30)
            refused = removing_too.result(30)
    finally:
        client.app.state.services.accounts._admin.delete_user = real  # type: ignore[attr-defined]

    assert removed.status_code == 200, removed.text
    assert refused.status_code == 503, refused.text
    assert refused.json()["error"]["code"] == "server_busy", "the second removal gave up instead of waiting without bound"
    assert usable_owner(client), "two removals at once left no owner who can sign in"
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        owners = {row["navidrome_user"] for row in conn.execute("SELECT navidrome_user FROM person WHERE role = 'owner'")}
    assert owners == {"bob"}, "only the first removal happened"


def test_a_later_account_lock_does_not_take_over_a_rows_own_lock(client: TestClient) -> None:
    """A row already locked by itself keeps locked_by_account = 0 when the account is locked, so the account's unlock leaves its lock."""
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "A" * 26, "pn_" + "B" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    set_locked(client, "Nina", True)  # its own lock, as a database from before the fix keeps it: locked_by_account is 0

    lock(client, oldest)  # the account's lock covers both rows
    answer = client.patch(f"{V1}/people/{oldest}", params=creds("marwa", "pw-marwa"), json={"locked": False})

    assert answer.status_code == 200, answer.text
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        rows = {
            r["navidrome_user"]: (r["locked"], r["locked_by_account"])
            for r in conn.execute(
                "SELECT navidrome_user, locked, locked_by_account FROM person WHERE navidrome_user IN ('nina', 'Nina')"
            )
        }
    assert rows == {"nina": (0, 0), "Nina": (1, 0)}, "the account's unlock took the row's own lock"
    assert sign_in(client, "nina", "pw-nina").status_code == 403, "the account is still locked by the other row"


def test_the_live_channel_of_a_second_row_is_closed_when_the_account_is_locked(
    client: TestClient, music: MusicServerAsMeasured
) -> None:
    sign_in(client, "marwa", "pw-marwa")
    oldest, later = "pn_" + "F" * 26, "pn_" + "G" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        _, token = issue_device(conn, oldest, "phone")
    set_locked(client, "Nina", True)

    with client.websocket_connect("/encore/live") as socket:
        socket.send_json({"type": "auth", "token": token})
        with pytest.raises(WebSocketDisconnect) as gone:
            socket.receive_json()

    assert (gone.value.code, gone.value.reason) == (4401, "device-revoked")


def test_a_jam_device_of_a_second_row_is_refused_when_the_account_is_locked(
    client: TestClient, music: MusicServerAsMeasured
) -> None:
    oldest, later = "pn_" + "H" * 26, "pn_" + "J" * 26
    add_row(client, oldest, "nina", "member", 1_000)
    add_row(client, later, "Nina", "member", 2_000)
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        device, _ = issue_device(conn, oldest, "phone")
    set_locked(client, "Nina", True)

    with client.app.state.services.db.read() as conn, pytest.raises(ApiError) as refused:  # type: ignore[attr-defined]
        jam_store._device_row(conn, oldest, device)  # noqa: SLF001 - the gate every Jam call goes through

    assert refused.value.code == "unauthorized"


def test_demoting_one_row_of_a_two_row_owner_account_is_allowed_but_locking_it_is_not(client: TestClient) -> None:
    """A demotion leaves the other row an owner who can sign in; a lock holds for both, so it would leave nobody."""
    oldest, later = "pn_" + "K" * 26, "pn_" + "M" * 26
    add_row(client, oldest, "bob", "owner", 1_000)
    add_row(client, later, "Bob", "owner", 2_000)

    locked = client.patch(f"{V1}/people/{later}", params=creds("bob", "pw-bob"), json={"locked": True})

    assert locked.status_code == 409, locked.text
    demoted = client.patch(f"{V1}/people/{later}", params=creds("bob", "pw-bob"), json={"role": "member"})
    assert demoted.status_code == 200, demoted.text


def test_demoting_the_oldest_row_of_a_two_row_owner_account_is_refused(client: TestClient) -> None:
    """A sign-in lands on the OLDEST row: demoting it would leave the other owner row with no way in."""
    oldest, later = "pn_" + "4" * 26, "pn_" + "5" * 26
    add_row(client, oldest, "bob", "owner", 1_000)
    add_row(client, later, "Bob", "owner", 2_000)

    refused = client.patch(f"{V1}/people/{oldest}", params=creds("bob", "pw-bob"), json={"role": "member"})

    assert refused.status_code == 409, refused.text
    assert sign_in(client, "bob", "pw-bob").json()["person"]["role"] == "owner", "the reachable owner is still one"


# --------------------------------------------------------------------------------------------- the counterpart: never too wide


def test_two_accounts_that_differ_by_a_non_ascii_letters_case_are_two_people(
    tmp_path: Path, music: MusicServerAsMeasured
) -> None:
    """A `lower()`/`casefold()` match would hold `JOSÉ` by the lock of `josé`; the music server keeps them apart."""
    asked: list[str] = []
    with subsonic_app(tmp_path, music, asked) as client:
        add_row(client, "pn_" + "5" * 26, "josé", "member", 1_000)
        add_row(client, "pn_" + "6" * 26, "JOSÉ", "member", 2_000)
        set_locked(client, "josé", True)

        assert client.get("/rest/ping.view", params={"u": "JOSÉ", "p": "x"}).status_code == 200
        assert client.get("/rest/ping.view", params={"u": "josé", "p": "x"}).status_code == 403


# --------------------------------------------------------------------------------------------- the admin routes read no body first


def test_every_admin_route_answers_a_public_request_with_a_body_it_cannot_read_as_an_unknown_route(
    tmp_path: Path, music: MusicServerAsMeasured
) -> None:
    """The guards run in parameter order: `refuse_public` must come before anything that parses the body, or a public
    request can tell a real admin route (400) from an unknown one (404). Swept over the assembled app."""
    with TestClient(create_app(settings_for(tmp_path, away=True), verifier=music)) as client:  # type: ignore[arg-type]
        admin = [
            (prefix + route.path, sorted(getattr(route, "methods", None) or []))
            for prefix, route in flat(client.app.routes)  # type: ignore[arg-type]
            if (prefix + route.path).startswith(f"{V1}/admin/")
        ]
        assert len(admin) >= 10, "the admin routes are found"
        for path, methods in admin:
            address = re.sub(r"\{[^}]+\}", "x", path)
            for method in methods:
                answer = client.request(
                    method,
                    address,
                    headers={**PUBLIC, "content-type": "application/json"},
                    content=b"not json",
                )
                assert answer.status_code == 404, (method, path, answer.status_code, answer.text[:120])
