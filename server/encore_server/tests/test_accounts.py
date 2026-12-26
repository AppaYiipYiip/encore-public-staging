"""People (docs/21): invitations, joining, the owner's list, resets, wrong passwords."""

from __future__ import annotations

import asyncio
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server.accounts import Accounts, Limiter, hash_code, new_code
from encore_server.api import create_app
from encore_server.auth import hash_token
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.errors import ApiError
from encore_server.navidrome_admin import NameTaken
from tests.conftest import FakeVerifier, creds, says

V1 = "/encore/api/v1"


class FakeAdmin:
    """The music server's account API: knows who exists, and gives a new account's password to the music server's login check."""

    configured = True

    def __init__(self, verifier: FakeVerifier) -> None:
        self.verifier = verifier
        self.created: list[str] = []
        self.deleted: list[str] = []
        self.passwords: list[tuple[str, str]] = []
        self.fail_after_create: Exception | None = None

    def create_user(self, username: str, display_name: str, password: str) -> str:
        if username in self.verifier.passwords:
            raise NameTaken(username)
        self.verifier.passwords[username] = password
        self.created.append(username)
        return f"nd-{username}"

    def set_password(self, username: str, password: str) -> None:
        self.verifier.passwords[username] = password
        self.passwords.append((username, password))

    def delete_user(self, username: str) -> None:
        self.verifier.passwords.pop(username, None)
        self.deleted.append(username)


class Rig:
    def __init__(self, client: TestClient, verifier: FakeVerifier, admin: FakeAdmin) -> None:
        self.client = client
        self.verifier = verifier
        self.admin = admin

    def invite(self, user: str = "marwa", **body: Any) -> dict[str, Any]:
        response = self.client.post(f"{V1}/invites", params=creds(user), json=body)
        assert response.status_code == 201, response.text
        return response.json()["invite"]  # type: ignore[no-any-return]

    def join(self, code: str, username: str = "sara", password: str = "correct horse", **extra: Any) -> Any:
        return self.client.post(f"{V1}/auth/join", json={"code": code, "username": username, "password": password, **extra})

    def bearer(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    def person_of(self, user: str) -> dict[str, Any]:
        people = self.client.get(f"{V1}/people", params=creds("marwa")).json()["items"]
        return next(p for p in people if p["username"] == user)  # type: ignore[no-any-return]


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[Rig]:
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=admin)) as client:  # type: ignore[arg-type]
        # marwa is the first person and so the owner; nina is a member.
        client.get(f"{V1}/me", params=creds("marwa"))
        client.get(f"{V1}/me", params=creds("nina"))
        yield Rig(client, verifier, admin)


# ------------------------------------------------------------------------------------------------ invitations


def test_the_owner_makes_an_invitation_and_the_code_is_shown_once(rig: Rig) -> None:
    """IV-1: an open invitation shows its code once (afterwards only a hash is kept), lasts 7 days and is listed as open."""
    invite = rig.invite(note="for Sara")

    assert len(invite["code"]) == 14 and invite["code"].count("-") == 2
    listed = rig.client.get(f"{V1}/invites", params=creds("marwa")).json()["items"]
    assert [(i["note"], i["state"]) for i in listed] == [("for Sara", "open")]
    assert "code" not in listed[0], "the code is kept as a hash"
    assert invite["expiresAt"] - invite["createdAt"] == 7 * 24 * 3600 * 1000


def test_a_member_cannot_make_invitations_or_see_people(rig: Rig) -> None:
    assert rig.client.post(f"{V1}/invites", params=creds("nina"), json={}).status_code == 403
    assert rig.client.get(f"{V1}/invites", params=creds("nina")).status_code == 403
    assert rig.client.get(f"{V1}/people", params=creds("nina")).status_code == 403


def test_the_join_screen_can_say_who_invited_before_a_name_is_chosen(rig: Rig) -> None:
    """IV-2: a checked invitation says who invited, before a name is chosen; a code nobody made is not found."""
    code = rig.invite()["code"]

    checked = rig.client.get(f"{V1}/invites/check", params={"code": code})

    assert checked.status_code == 200 and checked.json()["invitedBy"] == "marwa"
    assert rig.client.get(f"{V1}/invites/check", params={"code": "AAAA-BBBB-CCCC"}).status_code == 404


def test_joining_makes_the_account_the_person_and_a_device_and_uses_the_invitation_up(rig: Rig) -> None:
    """AC-2, AC-20, IV-3: joining makes the account, the person and a device; the person is active; the invitation is used up."""
    code = rig.invite()["code"]

    joined = rig.join(code, displayName="Sara K")

    assert joined.status_code == 201
    body = joined.json()
    assert body["person"]["name"] == "Sara K" and body["person"]["role"] == "member"
    me = rig.client.get(f"{V1}/me", headers=rig.bearer(body["deviceToken"]))
    assert me.status_code == 200 and me.json()["username"] == "sara"
    assert rig.admin.created == ["sara"]
    assert rig.person_of("sara")["invitedBy"] == "marwa"
    assert rig.client.get(f"{V1}/invites", params=creds("marwa")).json()["items"][0]["usedBy"] == "Sara K"
    assert rig.join(code, username="sara2").status_code == 404, "one person, one invitation"


def test_the_code_is_the_same_typed_in_any_case_with_or_without_dashes(rig: Rig) -> None:
    """IV-6: a code typed in any case, with dashes or spaces or without, is the same code."""
    code = rig.invite()["code"]

    assert hash_code(code) == hash_code(code.lower()) == hash_code(code.replace("-", " "))
    assert rig.join(code.lower().replace("-", "")).status_code == 201


def test_an_invitation_never_makes_an_owner(rig: Rig) -> None:
    """AC-3: an invitation never grants admin: asking for an owner still makes a member."""
    made = rig.invite(role="owner")
    assert made["role"] == "member"

    assert rig.join(made["code"], username="alex").json()["person"]["role"] == "member"


@pytest.mark.parametrize(
    ("username", "password", "status"),
    [
        ("ab", "correct horse", 400),
        ("Sara Smith", "correct horse", 400),
        ("-sara", "correct horse", 400),
        ("admin", "correct horse", 409),
        ("sara", "short", 400),
        ("sara", "sara", 400),
    ],
)
def test_a_bad_name_or_password_is_refused_before_anything_is_made(rig: Rig, username: str, password: str, status: int) -> None:
    code = rig.invite()["code"]

    assert rig.join(code, username=username, password=password).status_code == status

    assert rig.admin.created == []
    assert rig.join(code).status_code == 201, "the invitation is still good"


def test_a_name_that_is_taken_is_refused_and_the_invitation_is_not_used_up(rig: Rig) -> None:
    code = rig.invite()["code"]

    taken = rig.join(code, username="nina")

    assert taken.status_code == 409 and "already taken" in taken.json()["error"]["message"]
    assert rig.join(code, username="sara").status_code == 201


def test_an_expired_or_revoked_invitation_does_not_work(rig: Rig) -> None:
    """IV-4: an expired or a revoked invitation does not work, and the owner's list says which it is."""
    expired = rig.invite()
    revoked = rig.invite()
    from encore_server.ids import now_ms

    with rig.client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE invite SET expires_at = ? WHERE id = ?", (now_ms() - 1, expired["id"]))
    assert rig.client.delete(f"{V1}/invites/{revoked['id']}", params=creds("marwa")).json()["revoked"] is True

    assert rig.join(expired["code"]).status_code == 404
    assert rig.join(revoked["code"]).status_code == 404
    states = {i["id"]: i["state"] for i in rig.client.get(f"{V1}/invites", params=creds("marwa")).json()["items"]}
    assert states == {expired["id"]: "expired", revoked["id"]: "revoked"}


def test_a_failure_after_the_music_server_made_the_account_leaves_nobody_half_made(rig: Rig) -> None:
    """IV-5: an invitation lost to another phone mid-join ends as not valid, and the account just made is deleted again."""
    code = rig.invite()["code"]
    accounts: Accounts = rig.client.app.state.services.accounts  # type: ignore[attr-defined]
    original = rig.admin.create_user

    def create_then_lose_the_invitation(username: str, display_name: str, password: str) -> str:
        made = original(username, display_name, password)
        with accounts._db.tx() as conn:
            conn.execute("UPDATE invite SET revoked_at = 1 WHERE code_hash = ?", (hash_code(code),))
        return made

    rig.admin.create_user = create_then_lose_the_invitation  # type: ignore[method-assign]

    assert rig.join(code).status_code == 404
    assert rig.admin.deleted == ["sara"] and "sara" not in rig.verifier.passwords


def test_joining_is_rate_limited_per_address(rig: Rig) -> None:
    statuses = [rig.join("AAAA-BBBB-CCCC").status_code for _ in range(12)]

    assert statuses[:10] == [404] * 10 and statuses[10] == 429
    limited = rig.join("AAAA-BBBB-CCCC").json()["error"]
    assert limited["code"] == "rate_limited" and limited["retryAfterMs"] > 0


# ------------------------------------------------------------------------------------------------ the owner's list


def test_the_owner_sees_names_roles_and_counts_and_nothing_else(rig: Rig) -> None:
    """DV-1: the owner's list shows names, roles, device counts and last seen, and never what anybody plays."""
    people = rig.client.get(f"{V1}/people", params=creds("marwa")).json()["items"]

    assert [(p["username"], p["role"], p["locked"]) for p in people] == [("marwa", "owner", False), ("nina", "member", False)]
    assert set(people[0]) == {
        "id",
        "username",
        "name",
        "role",
        "locked",
        "explicitOk",
        "devices",
        "lastSeen",
        "invitedBy",
        "createdAt",
    }


def test_a_request_marks_the_device_as_seen_at_most_once_a_minute(rig: Rig) -> None:
    """DV-1: each request from a device marks it as seen, but not more than once a minute; the owner's list shows the latest."""
    from encore_server.ids import now_ms

    login = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina", "deviceName": "Pixel"})
    headers = rig.bearer(login.json()["deviceToken"])
    with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        device, signed_in_at, initial_peer_class = conn.execute(
            "SELECT id, last_seen, last_seen_peer_class FROM device WHERE token_hash = ?",
            (hash_token(login.json()["deviceToken"]),),
        ).fetchone()
    assert initial_peer_class in ("own", "other", "unknown"), "signing in records how the device reached the server"

    def set_last_seen(value: int) -> None:
        with rig.client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
            conn.execute("UPDATE device SET last_seen = ? WHERE id = ?", (value, device))

    def last_seen() -> int:
        return rig.client.get(f"{V1}/me/devices", headers=headers).json()["items"][0]["lastSeen"]  # type: ignore[no-any-return]

    def peer_class() -> str | None:
        with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
            return conn.execute("SELECT last_seen_peer_class FROM device WHERE id = ?", (device,)).fetchone()[0]

    assert rig.client.get(f"{V1}/me", headers=headers).status_code == 200
    assert last_seen() == signed_in_at, "a request right after signing in writes nothing"

    ten_minutes_ago = now_ms() - 10 * 60_000
    set_last_seen(ten_minutes_ago)
    assert rig.client.get(f"{V1}/me", headers=headers).status_code == 200
    marked = last_seen()
    assert marked > ten_minutes_ago + 9 * 60_000, "a request after a long silence marks the device as seen now"
    assert peer_class() in ("own", "other", "unknown"), "the same write records only a peer class, never the address"

    half_a_minute_ago = now_ms() - 30_000
    set_last_seen(half_a_minute_ago)
    assert rig.client.get(f"{V1}/me", headers=headers).status_code == 200
    assert last_seen() == half_a_minute_ago, "a request less than a minute after the last mark writes nothing"

    set_last_seen(now_ms() - 61_000)
    assert rig.client.get(f"{V1}/me", headers=headers).status_code == 200
    assert last_seen() > now_ms() - 30_000, "a request more than a minute after the last mark marks the device again"
    assert rig.person_of("nina")["lastSeen"] == last_seen(), "the owner's list shows when the person was last here"


def test_locking_a_person_signs_their_devices_out_and_unlocking_lets_them_back(rig: Rig) -> None:
    token = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]
    nina = rig.person_of("nina")["id"]

    locked = rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True})

    assert locked.status_code == 200 and locked.json()["person"]["locked"] is True
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(token)).status_code == 401
    refused = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"})
    assert refused.status_code == 403 and "locked" in refused.json()["error"]["message"]

    rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": False})
    assert rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).status_code == 200


def test_the_last_owner_cannot_be_demoted_locked_or_removed_and_nobody_locks_themselves(rig: Rig) -> None:
    """AC-27: the last owner cannot be demoted, locked or removed, and nobody locks themselves out."""
    marwa = rig.person_of("marwa")["id"]

    assert rig.client.patch(f"{V1}/people/{marwa}", params=creds("marwa"), json={"role": "member"}).status_code == 409
    assert rig.client.patch(f"{V1}/people/{marwa}", params=creds("marwa"), json={"locked": True}).status_code == 409
    assert rig.client.delete(f"{V1}/people/{marwa}", params=creds("marwa")).status_code == 409

    code = rig.invite()["code"]
    alex = rig.join(code, username="alex").json()["person"]["id"]
    assert rig.client.patch(f"{V1}/people/{alex}", params=creds("marwa"), json={"role": "owner"}).status_code == 200
    assert rig.client.patch(f"{V1}/people/{marwa}", params=creds("marwa"), json={"role": "member"}).status_code == 200
    assert rig.client.patch(f"{V1}/people/{alex}", params=creds("marwa"), json={"role": "member"}).status_code == 403, (
        "marwa is a member now and may not change anybody"
    )


def test_removing_a_person_removes_their_account_and_everything_they_had(rig: Rig) -> None:
    """AC-26: removing a person deletes their account, library, history and devices."""
    nina = rig.person_of("nina")["id"]
    rig.client.post(f"{V1}/playlists", params=creds("nina"), json={"id": "pl_" + "1" * 26, "name": "Mine"})

    removed = rig.client.delete(f"{V1}/people/{nina}", params=creds("marwa"))

    assert removed.status_code == 200 and rig.admin.deleted == ["nina"]
    assert [p["username"] for p in rig.client.get(f"{V1}/people", params=creds("marwa")).json()["items"]] == ["marwa"]
    with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        assert conn.execute("SELECT COUNT(*) FROM playlist").fetchone()[0] == 0


# ------------------------------------------------------------------------------------------------ passwords


def test_a_forgotten_password_is_reset_with_a_link_the_owner_sends(rig: Rig) -> None:
    """AC-6, AC-24: an owner's reset link sets a new password, signs the old devices out, gives one new device to a caller that asks, and works once."""
    old_token = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]
    nina = rig.person_of("nina")["id"]
    reset = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa"))
    assert reset.status_code == 201
    code = reset.json()["reset"]["code"]

    done = rig.client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one", "deviceName": "Nina's phone"})

    assert done.status_code == 200
    assert rig.admin.passwords == [("nina", "a brand new one")]
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(old_token)).status_code == 401, "the old devices are signed out"
    assert done.json()["device"]["name"] == "Nina's phone"
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(done.json()["deviceToken"])).status_code == 200
    assert rig.client.post(f"{V1}/auth/reset", json={"code": code, "password": "another one here"}).status_code == 400, "one use"


def test_a_reset_link_makes_no_device_unless_the_caller_asks(rig: Rig) -> None:
    """AC-6, AC-24: a link used by a page signs every old device out and makes none; a caller that asks for a device gets one."""
    old_token = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]
    nina = rig.person_of("nina")["id"]
    first = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]

    page = rig.client.post(f"{V1}/auth/reset", json={"code": first, "password": "a brand new one"})

    assert page.status_code == 200
    assert "deviceToken" not in page.json() and "device" not in page.json(), "the page asks for no device"
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(old_token)).status_code == 401, (
        "the old devices are signed out even when no new one is made"
    )
    with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        assert conn.execute("SELECT COUNT(*) FROM device WHERE person = ? AND revoked_at IS NULL", (nina,)).fetchone()[0] == 0

    second = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]
    phone = rig.client.post(
        f"{V1}/auth/reset", json={"code": second, "password": "another new one", "deviceName": "Nina's phone"}
    )
    assert phone.status_code == 200 and phone.json()["device"]["name"] == "Nina's phone"
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(phone.json()["deviceToken"])).status_code == 200


def test_locking_a_person_ends_their_open_reset_link_and_the_link_never_unlocks(rig: Rig) -> None:
    """AC-6, AC-22, AC-24: a lock ends the open link; a link is refused for a locked account and never lifts the lock."""
    nina = rig.person_of("nina")["id"]
    code = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]
    assert rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True}).status_code == 200

    refused = rig.client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one"})
    dead = rig.client.post(f"{V1}/auth/reset", json={"code": "AAAA-BBBB-CCCC", "password": "a brand new one"})

    assert refused.status_code == dead.status_code == 400
    assert says(refused.json()) == says(dead.json()), "a locked account's link gets the one refusal of any dead link"
    assert rig.admin.passwords == [], "no password was changed"
    assert rig.person_of("nina")["locked"] is True, "a link never unlocks"

    rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": False})
    assert rig.client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one"}).status_code == 400, (
        "the link ended when the account was locked"
    )


def test_creating_a_reset_link_for_a_locked_person_is_refused(rig: Rig) -> None:
    """AC-6, AC-22: no link is made for a locked person (the menu does not offer it either)."""
    nina = rig.person_of("nina")["id"]
    rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True})

    refused = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa"))

    assert refused.status_code == 409
    with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        assert conn.execute("SELECT COUNT(*) FROM reset_code WHERE person = ? AND used_at IS NULL", (nina,)).fetchone()[0] == 0


def test_a_reset_link_expires_and_a_new_one_cancels_the_old(rig: Rig) -> None:
    """AC-24: a reset link expires, and a newer link cancels the older one."""
    nina = rig.person_of("nina")["id"]
    first = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]
    second = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]

    assert rig.client.post(f"{V1}/auth/reset", json={"code": first, "password": "a brand new one"}).status_code == 400
    from encore_server.ids import now_ms

    with rig.client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE reset_code SET expires_at = ?", (now_ms() - 1,))
    assert rig.client.post(f"{V1}/auth/reset", json={"code": second, "password": "a brand new one"}).status_code == 400


def test_a_reset_refusal_does_not_reveal_whether_the_link_is_live(rig: Rig) -> None:
    """AC-6: a stranger cannot test a reset link with a bad password; the real person still gets one sentence telling them what to do."""
    nina = rig.person_of("nina")["id"]
    live = rig.client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]

    live_refusal = rig.client.post(f"{V1}/auth/reset", json={"code": live, "password": "short"})
    dead_refusal = rig.client.post(f"{V1}/auth/reset", json={"code": "not-a-real-code", "password": "short"})

    assert live_refusal.status_code == dead_refusal.status_code == 400
    assert says(live_refusal.json()) == says(dead_refusal.json())
    assert rig.client.post(f"{V1}/auth/reset", json={"code": live, "password": "a brand new one"}).status_code == 200


def test_only_one_thread_can_redeem_a_reset_code(tmp_path: Path) -> None:
    """AC-24: two real threads race one code; only the conditional database claim reaches the music server."""

    class RacingAdmin:
        configured = True

        def __init__(self) -> None:
            self.entered = threading.Event()
            self.second_entered = threading.Event()
            self.release = threading.Event()
            self._lock = threading.Lock()
            self.passwords: list[tuple[str, str]] = []

        def set_password(self, username: str, password: str) -> None:
            with self._lock:
                self.passwords.append((username, password))
                (self.entered if len(self.passwords) == 1 else self.second_entered).set()
            assert self.release.wait(5), "the test must release the music server call"

    db = Database(tmp_path / "race.db")
    db.migrate()
    person_id = "pn_" + "1" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, "nina", "Nina", "member", 0),
        )
    admin = RacingAdmin()
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    code = accounts.create_reset(person_id)["code"]
    results: list[object] = []

    def redeem(password: str) -> None:
        try:
            results.append(accounts.reset_password(code, password, "Phone", None))
        except BaseException as error:
            results.append(error)

    first = threading.Thread(target=redeem, args=("first new password",))
    second = threading.Thread(target=redeem, args=("second new password",))
    first.start()
    assert admin.entered.wait(5), "the first request reached the music server"
    second.start()
    try:
        assert not admin.second_entered.wait(1), (
            "the second request must not reach the music server while the first holds the code"
        )
    finally:
        admin.release.set()
    first.join(5)
    second.join(5)

    assert not first.is_alive() and not second.is_alive()
    assert len(admin.passwords) == 1
    assert sum(isinstance(result, dict) for result in results) == 1
    assert sum(isinstance(result, ApiError) and result.code == "validation" for result in results) == 1


def test_a_failed_or_cancelled_reset_releases_only_its_own_claim(tmp_path: Path) -> None:
    """AC-24: failures and cancellation do not strand a reset code."""

    class FailingAdmin:
        configured = True

        def set_password(self, username: str, password: str) -> None:
            raise ApiError("server_busy", "The music server is not answering.")

    db = Database(tmp_path / "claims.db")
    db.migrate()
    person_id = "pn_" + "2" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, "nina-lopez", "Nina", "member", 0),
        )
    failing = Accounts(db, FailingAdmin())  # type: ignore[arg-type]
    first = failing.create_reset(person_id)["code"]
    with pytest.raises(ApiError, match="Try the same link again") as stopped:
        failing.reset_password(first, "a brand new password", "Phone", None)
    assert stopped.value.code == "server_busy", "a music server that fails is not a bad link"
    working = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    assert working.reset_password(first, "a brand new password", "Phone", None) is not None, (
        "a failed upstream change releases the code"
    )

    class CancelledAdmin:
        configured = True

        def set_password(self, username: str, password: str) -> None:
            raise asyncio.CancelledError()

    cancelled = Accounts(db, CancelledAdmin())  # type: ignore[arg-type]
    second = cancelled.create_reset(person_id)["code"]
    with pytest.raises(asyncio.CancelledError):
        cancelled.reset_password(second, "another new password", "Phone", None)
    after_cancellation = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    assert after_cancellation.reset_password(second, "another new password", "Phone", None) is not None, (
        "cancellation releases the code"
    )


def test_an_owner_replacing_a_link_while_a_reset_fails_never_revives_the_old_link(tmp_path: Path) -> None:
    """AC-24: the owner can ask for a replacement while the music server is failing; only the new link remains usable."""

    class BlockingFailure:
        configured = True

        def __init__(self) -> None:
            self.entered = threading.Event()
            self.release = threading.Event()

        def set_password(self, username: str, password: str) -> None:
            self.entered.set()
            assert self.release.wait(5), "the test must release the music server call"
            raise ApiError("server_busy", "The music server is not answering.")

    db = Database(tmp_path / "replacement.db")
    db.migrate()
    person_id = "pn_" + "4" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, "nina", "Nina", "member", 0),
        )
    admin = BlockingFailure()
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    old = accounts.create_reset(person_id)["code"]
    reset_result: list[object] = []
    replacement: list[str] = []

    def reset() -> None:
        try:
            accounts.reset_password(old, "a brand new password", "Phone", None)
        except ApiError as error:
            reset_result.append(error)

    def replace() -> None:
        replacement.append(accounts.create_reset(person_id)["code"])

    reset_thread = threading.Thread(target=reset)
    reset_thread.start()
    assert admin.entered.wait(5), "the reset holds its claim while the music server call is in flight"
    owner_thread = threading.Thread(target=replace)
    owner_thread.start()
    admin.release.set()
    reset_thread.join(5)
    owner_thread.join(5)

    assert not reset_thread.is_alive() and not owner_thread.is_alive()
    assert len(reset_result) == len(replacement) == 1
    with pytest.raises(ApiError, match="reset link or new password"):
        accounts.reset_password(old, "a third new password", "Phone", None)
    working = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    assert working.reset_password(replacement[0], "a third new password", "Phone", None) is not None


class HeldAdmin(FakeAdmin):
    """The music server's account API with a password change the test can hold in the middle."""

    def __init__(self, verifier: FakeVerifier) -> None:
        super().__init__(verifier)
        self.entered = threading.Event()
        self.release = threading.Event()

    def set_password(self, username: str, password: str) -> None:
        self.entered.set()
        assert self.release.wait(10), "the test must let the password change go on"
        super().set_password(username, password)


def test_a_lock_does_not_take_a_reset_link_whose_password_change_is_under_way(tmp_path: Path, verifier: FakeVerifier) -> None:
    """A lock and a reset of one account exclude each other, and the lock waits only a bounded time.

    A lock landing between the reset's claim and its finish kept the lock but left the link's new password live after
    the unlock. Now the lock waits for the reset (at most a moment): here the reset is held open past that wait, so the
    lock answers `server_busy` and changes nothing, and the link finishes as a live one."""
    admin = HeldAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=admin)) as client:  # type: ignore[arg-type]
        client.get(f"{V1}/me", params=creds("marwa"))
        client.get(f"{V1}/me", params=creds("nina"))
        nina = next(p for p in client.get(f"{V1}/people", params=creds("marwa")).json()["items"] if p["username"] == "nina")
        code = client.post(f"{V1}/people/{nina['id']}/reset", params=creds("marwa")).json()["reset"]["code"]
        made: list[Any] = []
        locked: list[Any] = []

        def redeem() -> None:
            made.append(client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new one"}))

        def lock() -> None:
            locked.append(client.patch(f"{V1}/people/{nina['id']}", params=creds("marwa"), json={"locked": True}))

        resetting = threading.Thread(target=redeem)
        resetting.start()
        assert admin.entered.wait(10), "the reset never reached the password change"
        locking = threading.Thread(target=lock)
        locking.start()
        locking.join(5)  # the bounded wait is over: it answered, it is not waiting for ever
        admin.release.set()
        resetting.join(10)

        assert not resetting.is_alive() and not locking.is_alive()
        assert made[0].status_code == 200, "the reset finished as a live link, never as a dead one"
        assert locked[0].status_code == 503, "the lock gave up instead of landing between the claim and the finish"
        assert locked[0].json()["error"]["code"] == "server_busy"
        assert client.patch(f"{V1}/people/{nina['id']}", params=creds("marwa"), json={"locked": True}).status_code == 200, (
            "the owner locks once the reset is done"
        )


def test_a_lock_gives_up_instead_of_taking_a_reset_link_whose_password_change_is_under_way(tmp_path: Path) -> None:
    """A lock and a reset of one account exclude each other, bounded.

    While the reset is changing the music-server password the lock answers `server_busy` and changes nothing; the
    reset then finishes as a live link. Before, the lock landed between the claim and the finish: it kept the lock,
    the reset answered like a dead link, and the new password was live after the unlock anyway."""
    ended: list[tuple[str, str | None]] = []

    class SlowAdmin:
        configured = True

        def __init__(self) -> None:
            self.entered = threading.Event()
            self.release = threading.Event()

        def set_password(self, username: str, password: str) -> None:
            self.entered.set()
            assert self.release.wait(10), "the test must let the password change go on"

    db = Database(tmp_path / "lock-during-reset.db")
    db.migrate()
    owner, nina = "pn_" + "1" * 26, "pn_" + "2" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (owner, "marwa", "Marwa", "owner", 0),
        )
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (nina, "nina", "Nina", "member", 1),
        )
    admin = SlowAdmin()
    accounts = Accounts(db, admin, on_ended=lambda person_id, user: ended.append((person_id, user)))  # type: ignore[arg-type]
    code = accounts.create_reset(nina)["code"]
    results: list[object] = []

    def redeem() -> None:
        try:
            results.append(accounts.reset_password(code, "a brand new one", "Phone", None))
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            results.append(error)

    thread = threading.Thread(target=redeem)
    thread.start()
    assert admin.entered.wait(5), "the reset never reached the password change"
    with pytest.raises(ApiError) as busy:
        accounts.update_person(owner, nina, {"locked": True})
    assert busy.value.code == "server_busy", "the lock neither waits without bound nor lands mid-change"
    admin.release.set()
    thread.join(10)

    assert not thread.is_alive()
    assert len(results) == 1 and isinstance(results[0], dict), "the link finished as a live one"
    with db.read() as conn:
        locked = conn.execute("SELECT locked FROM person WHERE id = ?", (nina,)).fetchone()[0]
        live = conn.execute("SELECT COUNT(*) FROM device WHERE person = ? AND revoked_at IS NULL", (nina,)).fetchone()[0]
    assert (locked, live) == (0, 1), "the refused lock changed nothing; the reset's own device is there"
    assert (nina, "nina") in ended, "the reset's own ending ran"


class HeldDeleteAdmin:
    """The music server's account API with one account's deletion the test can hold in the middle."""

    configured = True

    def __init__(self, held: str) -> None:
        self.held = held
        self.entered = threading.Event()
        self.release = threading.Event()
        self.deleted: list[str] = []

    def delete_user(self, username: str) -> None:
        if username == self.held:
            self.entered.set()
            assert self.release.wait(10), "the test must let the removal go on"
        self.deleted.append(username)


def test_a_removal_gives_up_instead_of_waiting_without_bound_on_another(tmp_path: Path) -> None:
    """The people lock is taken with a bound: a removal stuck at the music server cannot hold the owner's next request for ever."""
    db = Database(tmp_path / "removal-bound.db")
    db.migrate()
    owner, nina, sara = ("pn_" + "1" * 26), ("pn_" + "2" * 26), ("pn_" + "3" * 26)
    with db.tx() as conn:
        for number, (person_id, user, role) in enumerate(
            ((owner, "marwa", "owner"), (nina, "nina", "member"), (sara, "sara", "member"))
        ):
            conn.execute(
                "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
                (person_id, user, user, role, number),
            )
    admin = HeldDeleteAdmin("nina")
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    first_result: list[object] = []
    second_result: list[object] = []

    def remove(person_id: str, result: list[object]) -> None:
        try:
            accounts.remove_person(owner, person_id)
            result.append(None)
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            result.append(error)

    first = threading.Thread(target=remove, args=(nina, first_result))
    first.start()
    assert admin.entered.wait(5), "the first removal reached the music server"
    second = threading.Thread(target=remove, args=(sara, second_result))
    second.start()
    second.join(5)
    still_waiting = second.is_alive()
    admin.release.set()
    second.join(5)
    first.join(5)

    assert not still_waiting, "the second removal must not wait without bound for the first"
    assert second_result and isinstance(second_result[0], ApiError) and second_result[0].code == "server_busy"
    assert first_result == [None], "the first removal finished"


class HeldPasswordAdmin:
    """The music server's account API with a password change the test can hold in the middle."""

    configured = True

    def __init__(self) -> None:
        self.entered = threading.Event()
        self.release = threading.Event()

    def set_password(self, username: str, password: str) -> None:
        self.entered.set()
        assert self.release.wait(10), "the test must let the password change go on"


def test_making_a_reset_gives_up_instead_of_waiting_without_bound_on_one(tmp_path: Path) -> None:
    """A link is made under the account's reset lock, bounded: a reset changing the password cannot hold the owner for ever."""
    db = Database(tmp_path / "reset-bound.db")
    db.migrate()
    person_id = "pn_" + "4" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, "nina", "Nina", "member", 0),
        )
    admin = HeldPasswordAdmin()
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    code = accounts.create_reset(person_id)["code"]
    reset_result: list[object] = []
    replacement_result: list[object] = []

    def redeem() -> None:
        try:
            reset_result.append(accounts.reset_password(code, "a brand new one", "Phone", None))
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            reset_result.append(error)

    def replace() -> None:
        try:
            replacement_result.append(accounts.create_reset(person_id))
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            replacement_result.append(error)

    reset_thread = threading.Thread(target=redeem)
    reset_thread.start()
    assert admin.entered.wait(5), "the reset reached the password change"
    replacement = threading.Thread(target=replace)
    replacement.start()
    replacement.join(5)
    still_waiting = replacement.is_alive()
    admin.release.set()
    replacement.join(5)
    reset_thread.join(10)

    assert not still_waiting, "the owner's link must not wait without bound for the reset"
    assert replacement_result and isinstance(replacement_result[0], ApiError) and replacement_result[0].code == "server_busy"
    assert isinstance(reset_result[0], dict), "the reset finished as a live link"


def test_a_removal_does_not_end_a_kept_rows_link_while_its_password_changes(tmp_path: Path) -> None:
    """A removal takes the account's reset lock too: it cannot end a kept row's link while that reset is changing the
    music-server password (which kept the lock but left the new password live after an unlock)."""
    db = Database(tmp_path / "removal-during-reset.db")
    db.migrate()
    owner, kept, chosen = ("pn_" + "5" * 26), ("pn_" + "6" * 26), ("pn_" + "7" * 26)
    with db.tx() as conn:
        for number, (person_id, user, shown, role) in enumerate(
            ((owner, "marwa", "Marwa", "owner"), (kept, "nina", "Nina", "member"), (chosen, "Nina", "Nina B", "member"))
        ):
            conn.execute(
                "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
                (person_id, user, shown, role, number),
            )
    admin = HeldPasswordAdmin()
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    code = accounts.create_reset(kept)["code"]
    reset_result: list[object] = []
    removal_result: list[object] = []

    def redeem() -> None:
        try:
            reset_result.append(accounts.reset_password(code, "a brand new one", None, None))
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            reset_result.append(error)

    def remove() -> None:
        try:
            accounts.remove_person(owner, chosen)
            removal_result.append(None)
        except BaseException as error:  # noqa: BLE001 - the test records whatever the request answered
            removal_result.append(error)

    reset_thread = threading.Thread(target=redeem)
    reset_thread.start()
    assert admin.entered.wait(5), "the reset reached the password change"
    removal_thread = threading.Thread(target=remove)
    removal_thread.start()
    removal_thread.join(5)
    admin.release.set()
    removal_thread.join(5)
    reset_thread.join(10)

    assert not removal_thread.is_alive() and not reset_thread.is_alive()
    assert isinstance(removal_result[0], ApiError) and removal_result[0].code == "server_busy", (
        "the removal gave up instead of ending the link while its password was changing"
    )
    assert isinstance(reset_result[0], dict), "the reset finished as a live link"
    with db.read() as conn:
        row = conn.execute("SELECT locked FROM person WHERE id = ?", (kept,)).fetchone()
    assert row is not None and row["locked"] == 0, "the refused removal changed nothing"


def test_only_owner_counts_an_owner_row_only_when_a_sign_in_can_reach_it(tmp_path: Path) -> None:
    """A sign-in lands on the OLDEST row of an account: a later owner row is no owner anyone can sign in as, so a lock
    (of the account) on the oldest row of one account must not lean on it, and a removal must not either."""
    db = Database(tmp_path / "reachable-owner.db")
    db.migrate()
    only, oldest, later = "pn_" + "A" * 26, "pn_" + "B" * 26, "pn_" + "C" * 26
    with db.tx() as conn:
        for person_id, user, role, created in (
            (only, "alice", "owner", 0),
            (oldest, "bob", "member", 1),
            (later, "Bob", "owner", 2),
        ):
            conn.execute(
                "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
                (person_id, user, user, role, created),
            )
    accounts = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]

    with pytest.raises(ApiError) as locked:
        accounts.update_person(oldest, only, {"locked": True})
    with pytest.raises(ApiError) as removed:
        accounts.remove_person(oldest, only)

    assert (locked.value.code, removed.value.code) == ("conflict", "conflict")
    with db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM person WHERE role = 'owner'").fetchone()[0] == 2, "nothing was changed"


def test_only_owner_does_not_count_an_owner_whose_account_is_locked_by_a_sibling_row(tmp_path: Path) -> None:
    """A sign-in is refused while ANY row of an account is locked: an unlocked owner row beside a locked sibling is
    no owner anyone can reach, so locking the only other owner must be refused."""
    db = Database(tmp_path / "sibling-lock.db")
    db.migrate()
    only, oldest, later = "pn_" + "D" * 26, "pn_" + "E" * 26, "pn_" + "F" * 26
    with db.tx() as conn:
        for person_id, user, role, created, locked in (
            (only, "alice", "owner", 0, 0),
            (oldest, "bob", "owner", 1, 0),
            (later, "Bob", "member", 2, 1),
        ):
            conn.execute(
                "INSERT INTO person (id, navidrome_user, display_name, role, created_at, locked) VALUES (?,?,?,?,?,?)",
                (person_id, user, user, role, created, locked),
            )
    accounts = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]

    with pytest.raises(ApiError) as locked:
        accounts.update_person(oldest, only, {"locked": True})

    assert locked.value.code == "conflict"
    with db.read() as conn:
        assert conn.execute("SELECT locked FROM person WHERE id = ?", (only,)).fetchone()[0] == 0, "nothing was changed"


def test_the_server_start_gives_back_an_unfinished_reset_claim(tmp_path: Path, verifier: FakeVerifier) -> None:
    """AC-24: the start of the server itself frees it (not only the method, which something must call)."""
    admin = FakeAdmin(verifier)
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=admin)) as client:  # type: ignore[arg-type]
        client.get(f"{V1}/me", params=creds("marwa"))
        client.get(f"{V1}/me", params=creds("nina"))
        nina = Rig(client, verifier, admin).person_of("nina")["id"]
        code = client.post(f"{V1}/people/{nina}/reset", params=creds("marwa")).json()["reset"]["code"]
    with Database(settings.db_path).tx() as conn:
        conn.execute("UPDATE reset_code SET claim_token = 'interrupted' WHERE person = ?", (nina,))

    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=admin)) as client:  # type: ignore[arg-type]
        answer = client.post(f"{V1}/auth/reset", json={"code": code, "password": "a brand new password"})
        assert answer.status_code == 200, answer.text


def test_a_restarted_server_releases_an_unfinished_reset_claim(tmp_path: Path) -> None:
    """AC-24: a process dying after the claim does not leave the person with a permanently dead reset link."""

    db = Database(tmp_path / "restart.db")
    db.migrate()
    person_id = "pn_" + "3" * 26
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
            (person_id, "nina", "Nina", "member", 0),
        )
    original = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    code = original.create_reset(person_id)["code"]
    with db.tx() as conn:
        conn.execute("UPDATE reset_code SET claim_token = 'interrupted' WHERE person = ?", (person_id,))

    beside = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    with pytest.raises(ApiError, match="reset link or new password"):
        beside.reset_password(
            code, "a brand new password", "Phone", None
        )  # building the class beside a running server frees nothing

    after_restart = Accounts(db, FakeAdmin(FakeVerifier()))  # type: ignore[arg-type]
    after_restart.release_abandoned_reset_claims()

    assert after_restart.reset_password(code, "a brand new password", "Phone", None) is not None


def test_changing_your_own_password_needs_the_old_one_and_signs_the_other_devices_out(rig: Rig) -> None:
    """AC-25: changing your own password needs the old one and signs the other devices out."""
    here = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]
    elsewhere = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]

    wrong = rig.client.post(
        f"{V1}/me/password", headers=rig.bearer(here), json={"oldPassword": "nope", "newPassword": "a brand new one"}
    )
    right = rig.client.post(
        f"{V1}/me/password", headers=rig.bearer(here), json={"oldPassword": "pw-nina", "newPassword": "a brand new one"}
    )

    assert wrong.status_code == 401 and right.status_code == 200
    assert rig.admin.passwords == [("nina", "a brand new one")]
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(here)).status_code == 200
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(elsewhere)).status_code == 401


def test_a_person_can_change_their_name_and_the_explicit_setting(rig: Rig) -> None:
    changed = rig.client.patch(f"{V1}/me", params=creds("nina"), json={"name": "  Nina   B ", "explicitOk": False})

    assert changed.status_code == 200
    assert (changed.json()["name"], changed.json()["explicitOk"]) == ("Nina B", False)
    assert rig.client.patch(f"{V1}/me", params=creds("nina"), json={"name": "  "}).status_code == 400


# ------------------------------------------------------------------------------------------------ wrong passwords


def test_five_tries_a_minute_for_one_name_and_then_a_wait_that_says_how_long(rig: Rig) -> None:
    """CN-26: five wrong tries a minute for one name, then a wait that says how long."""
    attempts = [rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "wrong"}) for _ in range(7)]

    assert [a.status_code for a in attempts] == [401] * 5 + [429] * 2
    assert attempts[5].json()["error"]["retryAfterMs"] > 0


def test_wrong_passwords_never_lock_an_account_or_sign_out_its_phones(rig: Rig) -> None:
    """AC-21: AUDIT B2: twenty wrong guesses used to lock the account and sign out every device, which let a stranger lock the only owner out of his own
    server. Wrong passwords are slowed (see test_public_edge), never punished; a lock is only an owner's own act."""
    accounts: Accounts = rig.client.app.state.services.accounts  # type: ignore[attr-defined]
    token = rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).json()["deviceToken"]

    for _ in range(60):
        accounts.failed_login("nina")

    assert rig.person_of("nina")["locked"] is False
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(token)).status_code == 200, "her phone is still signed in"
    assert rig.client.post(f"{V1}/auth/login", json={"username": "nina", "password": "pw-nina"}).status_code == 200


def test_a_name_nobody_has_is_not_counted_or_locked(rig: Rig) -> None:
    """AC-21: a name nobody has is neither counted nor locked."""
    accounts: Accounts = rig.client.app.state.services.accounts  # type: ignore[attr-defined]

    for _ in range(25):
        accounts.failed_login("nobody")

    assert [p["username"] for p in rig.client.get(f"{V1}/people", params=creds("marwa")).json()["items"]] == ["marwa", "nina"]


def test_a_server_that_cannot_make_accounts_says_so_instead_of_failing(tmp_path: Path, verifier: FakeVerifier) -> None:
    """IV-7: a server whose music server cannot make accounts says so in a sentence instead of failing."""
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier)) as client:
        client.get(f"{V1}/me", params=creds("marwa"))
        code = client.post(f"{V1}/invites", params=creds("marwa"), json={}).json()["invite"]["code"]

        joined = client.post(f"{V1}/auth/join", json={"code": code, "username": "sara", "password": "correct horse"})

    assert joined.status_code == 503 and "not set up" in joined.json()["error"]["message"]


# ------------------------------------------------------------------------------------------------ the pieces


def test_codes_are_easy_to_read_out_and_to_type() -> None:
    codes = {new_code() for _ in range(200)}

    assert len(codes) == 200
    for code in codes:
        assert len(code) == 14 and not set(code) & set("01OIL")


def test_the_limiter_forgets_after_its_window_and_says_how_long_to_wait() -> None:
    now = [100.0]
    limiter = Limiter(lambda: now[0])

    assert [limiter.allow("k", 2, 60) for _ in range(2)] == [None, None]
    wait = limiter.allow("k", 2, 60)
    assert wait is not None and 59_000 < wait <= 60_001
    now[0] += 61
    assert limiter.allow("k", 2, 60) is None
    with pytest.raises(ApiError):
        for _ in range(3):
            limiter.refuse("other", 2, 60)


def test_the_database_has_the_new_tables(tmp_path: Path) -> None:
    db = Database(tmp_path / "e.db")
    db.migrate()
    with db.read() as conn:
        names = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"invite", "reset_code"} <= names
    assert time.time() > 0


def test_the_owner_hears_in_the_bell_that_an_invitation_was_used(rig: Rig) -> None:
    invite = rig.invite(note="for Sara")
    assert rig.join(invite["code"], username="sara", displayName="Sara").status_code == 201

    owner = rig.client.get(f"{V1}/notifications", params=creds("marwa")).json()
    assert [(i["kind"], i["title"], i["body"], i["read"]) for i in owner["items"]] == [
        ("invite_used", "Sara joined My music server", "With the invitation you made.", False)
    ]
    assert owner["unread"] == 1
    assert rig.client.get(f"{V1}/notifications", params=creds("nina")).json()["items"] == [], "only the one who made it"


def test_a_refused_join_tells_nobody(rig: Rig) -> None:
    assert rig.join("AAAA-BBBB-CCCC", username="sara").status_code in (400, 401, 404, 409, 410)

    assert rig.client.get(f"{V1}/notifications", params=creds("marwa")).json()["items"] == []


def test_a_bell_that_cannot_ring_does_not_fail_the_join(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any, **kwargs: Any) -> bool:
        raise RuntimeError("database is locked")

    monkeypatch.setattr(rig.client.app.state.services.notifications, "push", broken)  # type: ignore[attr-defined]
    invite = rig.invite()

    joined = rig.join(invite["code"], username="sara")

    assert joined.status_code == 201, "the friend is in; only the owner's news was lost"
    assert rig.person_of("sara")["username"] == "sara"


# ------------------------------------------------------------------------------------------------ B15: a join whose answer was lost


def _devices_of(rig: Rig, user: str) -> int:
    with rig.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM device d JOIN person p ON p.id = d.person WHERE p.navidrome_user = ?", (user,)
        ).fetchone()
    return int(row["n"])


def test_a_join_whose_answer_was_lost_signs_in_when_asked_again_with_the_same_name_and_password(rig: Rig) -> None:
    """B15: the answer to a join can be lost (a phone on a train): the account was made and the invitation used, so the retry said "not valid
    any more" to a person who had just joined, and the account existed with nobody holding a device for it."""
    code = rig.invite()["code"]
    first = rig.join(code, displayName="Sara K")
    assert first.status_code == 201  # ... and this answer never reached the phone

    again = rig.join(code, displayName="Sara K")

    assert again.status_code == 201, again.text
    body = again.json()
    assert body["deviceToken"] != first.json()["deviceToken"], "a device of its own: the first token never arrived"
    assert body["person"]["name"] == "Sara K" and body["person"]["id"] == first.json()["person"]["id"]
    assert rig.client.get(f"{V1}/me", headers=rig.bearer(body["deviceToken"])).status_code == 200
    assert rig.admin.created == ["sara"], "no second account on the music server"
    assert len([p for p in rig.client.get(f"{V1}/people", params=creds("marwa")).json()["items"] if p["username"] == "sara"]) == 1


def test_asking_again_still_needs_the_password_and_the_same_name(rig: Rig) -> None:
    code = rig.invite()["code"]
    assert rig.join(code).status_code == 201
    devices = _devices_of(rig, "sara")

    wrong_password = rig.join(code, password="not what she chose")
    other_name = rig.join(code, username="sara2")

    assert wrong_password.status_code == 404 and other_name.status_code == 404, (
        "the same answer as any dead code: nothing is confirmed"
    )
    assert says(wrong_password.json()) == says(other_name.json())
    assert _devices_of(rig, "sara") == devices, "nobody got a device"
    assert "sara2" not in rig.verifier.passwords, "and no second account"


def test_asking_again_late_is_a_dead_code_like_any_used_one(rig: Rig) -> None:
    from encore_server.ids import now_ms

    code = rig.invite()["code"]
    assert rig.join(code).status_code == 201
    with rig.client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE invite SET used_at = ?", (now_ms() - 11 * 60 * 1000,))

    assert rig.join(code).status_code == 404, "ten minutes is for a lost answer; later she signs in with her name and password"


def test_a_revoked_or_unused_invitation_is_not_a_way_in_by_asking_again(rig: Rig) -> None:
    unused = rig.invite()["code"]
    revoked = rig.invite()
    rig.client.delete(f"{V1}/invites/{revoked['id']}", params=creds("marwa"))

    assert rig.join(revoked["code"]).status_code == 404
    assert rig.verifier.passwords.get("sara") is None
    assert rig.client.get(f"{V1}/invites/check", params={"code": unused}).status_code == 200


def test_wrong_passwords_on_the_second_ask_are_counted_like_any_wrong_password(rig: Rig) -> None:
    """A used code is not a free way to guess a password: the same slowing as the sign-in applies."""
    code = rig.invite()["code"]
    assert rig.join(code).status_code == 201

    answers = [rig.join(code, password=f"a long wrong password {n}").status_code for n in range(8)]

    assert answers[:5] == [404] * 5
    assert 429 in answers[5:], "after five wrong ones for one name from one address it is slowed, as a sign-in is"
