"""A person's name is the one the music server holds, not their login (audit B-53).

The owner types a name at setup and the music server keeps it, but the Encore `person` row used to be made with the login
as its display name: a friend's first screen said "admin invited you", and the People list showed logins. Proved here:
a new person takes the music server's name (both doors, the sign-in and the Subsonic-style request), the invitation
names the inviter by it, a music server that cannot be asked never fails a sign-in, and the one-time repair of rows
made before this fix runs once, leaves a chosen name alone, and tries again after the music server was down.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from encore_server.accounts import Accounts
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.navidrome_admin import AdminUnavailable
from tests.conftest import FakeVerifier, creds

V1 = "/encore/api/v1"

#: The marker the one-time repair leaves, pinned: a rename would make an install that already repaired run it again.
REPAIRED = "person_names_repaired"


class NameAdmin:
    """The music server's account API as this fix uses it: the name each account holds, and a switch for a server that is down."""

    configured = True

    def __init__(self, names: dict[str, str]) -> None:
        self.names = names
        self.down = False
        self.asked = 0

    def find(self, username: str) -> dict[str, Any] | None:
        self.asked += 1
        if self.down:
            raise AdminUnavailable("The music server is not answering.")
        name = self.names.get(username.lower())
        return {"userName": username, "name": name} if name is not None else None

    def users(self) -> list[dict[str, Any]]:
        self.asked += 1
        if self.down:
            raise AdminUnavailable("The music server is not answering.")
        return [{"userName": user, "name": name} for user, name in self.names.items()]


class LockWatchAdmin(NameAdmin):
    """The account API, looking whether anybody could write to the database at the moment it is asked."""

    def __init__(self, names: dict[str, str], db_path: Path) -> None:
        super().__init__(names)
        self.db_path = db_path
        self.find_lock_free: bool | None = None
        self.users_lock_free: bool | None = None

    def _lock_is_free(self) -> bool:
        conn = sqlite3.connect(self.db_path, timeout=0.2, isolation_level=None)
        try:
            conn.execute("BEGIN IMMEDIATE")
            conn.execute("ROLLBACK")
            return True
        except sqlite3.OperationalError:
            return False
        finally:
            conn.close()

    def find(self, username: str) -> dict[str, Any] | None:
        self.find_lock_free = self._lock_is_free()
        return super().find(username)

    def users(self) -> list[dict[str, Any]]:
        self.users_lock_free = self._lock_is_free()
        return super().users()


def app_for(tmp_path: Path, verifier: FakeVerifier, admin: NameAdmin) -> Any:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    return create_app(settings, verifier=verifier, navidrome_admin=admin)  # type: ignore[arg-type]


def make_person(db: Database, person_id: str, user: str, display_name: str) -> None:
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,'member',0)",
            (person_id, user, display_name),
        )


def names_in(db: Database) -> dict[str, str]:
    with db.read() as conn:
        return {r["navidrome_user"]: r["display_name"] for r in conn.execute("SELECT navidrome_user, display_name FROM person")}


def marker_set(db: Database) -> bool:
    with db.read() as conn:
        return conn.execute("SELECT 1 FROM setting WHERE key = ?", (REPAIRED,)).fetchone() is not None


# ------------------------------------------------------------------------------------------------ a new person


def test_a_new_person_gets_the_name_the_music_server_holds_when_signing_in(tmp_path: Path) -> None:
    verifier = FakeVerifier()
    admin = NameAdmin({"marwa": "  Alex   Stone "})

    with TestClient(app_for(tmp_path, verifier, admin)) as client:
        answer = client.post(f"{V1}/auth/login", json={"username": "marwa", "password": "pw-marwa", "deviceName": "Pixel"})

        assert answer.status_code == 200, answer.text
        assert answer.json()["person"]["name"] == "Alex Stone"
        me = client.get(f"{V1}/me", headers={"Authorization": f"Bearer {answer.json()['deviceToken']}"})
        assert me.json()["name"] == "Alex Stone"


def test_a_new_person_gets_it_when_a_legacy_app_signs_in(tmp_path: Path) -> None:
    """The Subsonic-style login (`u`, `t`, `s`) is the other door that makes a person row (`get_principal`)."""
    verifier = FakeVerifier()
    admin = NameAdmin({"nina": "Nina Lopez"})

    with TestClient(app_for(tmp_path, verifier, admin)) as client:
        assert client.get(f"{V1}/me", params=creds("nina")).status_code == 200

        people = client.get(f"{V1}/people", params=creds("nina")).json()["items"]
        assert [p["name"] for p in people] == ["Nina Lopez"]


def test_an_invitation_names_the_inviter_by_the_name_the_music_server_holds(tmp_path: Path) -> None:
    verifier = FakeVerifier()
    admin = NameAdmin({"marwa": "Alex Stone"})

    with TestClient(app_for(tmp_path, verifier, admin)) as client:
        assert client.get(f"{V1}/me", params=creds("marwa")).status_code == 200
        code = client.post(f"{V1}/invites", params=creds("marwa"), json={}).json()["invite"]["code"]

        checked = client.get(f"{V1}/invites/check", params={"code": code})

        assert checked.json()["invitedBy"] == "Alex Stone"


def test_a_music_server_that_is_down_still_lets_the_person_sign_in(tmp_path: Path) -> None:
    verifier = FakeVerifier()
    admin = NameAdmin({"marwa": "Marwa"})
    admin.down = True

    with TestClient(app_for(tmp_path, verifier, admin)) as client:
        answer = client.post(f"{V1}/auth/login", json={"username": "marwa", "password": "pw-marwa"})
        legacy = client.get(f"{V1}/me", params=creds("nina"))

        assert answer.status_code == 200, answer.text
        assert answer.json()["person"]["name"] == "marwa", "the login, exactly as before"
        assert legacy.status_code == 200


def test_the_name_is_asked_outside_the_write_lock(tmp_path: Path) -> None:
    """B-18: the lookup may take seconds; no write transaction may be open while it is asked."""
    verifier = FakeVerifier()
    admin = LockWatchAdmin({"nina": "Nina Lopez"}, tmp_path / "data" / "encore.db")

    with TestClient(app_for(tmp_path, verifier, admin)) as client:
        assert client.get(f"{V1}/me", params=creds("nina")).status_code == 200

    assert admin.find_lock_free is True, "the music server was asked for the name while the database was locked for writing"


def test_the_repair_asks_the_music_server_outside_the_write_lock(db: Database) -> None:
    admin = LockWatchAdmin({"owner1": "Audit Owner"}, db.path)
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")

    assert Accounts(db, admin).repair_names_once() == 1  # type: ignore[arg-type]

    assert admin.users_lock_free is True, "the repair asked the music server while the database was locked for writing"


# ------------------------------------------------------------------------------------------------ the one-time repair


def test_the_repair_gives_a_login_named_row_the_music_servers_name_and_leaves_a_chosen_one(db: Database) -> None:
    admin = NameAdmin({"owner1": "Audit Owner", "nina": "Nina Lopez"})
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")
    make_person(db, "pn_" + "2" * 26, "nina", "Nina chose this")
    accounts = Accounts(db, admin)  # type: ignore[arg-type]

    assert accounts.repair_names_once() == 1

    assert names_in(db) == {"owner1": "Audit Owner", "nina": "Nina chose this"}


def test_the_repair_leaves_an_invited_person_who_chose_their_login_as_name(db: Database) -> None:
    """Joining gave both sides the same name, so a login shown for an invited person is their own later choice."""
    admin = NameAdmin({"owner1": "Audit Owner", "nina": "Nina Lopez"})
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")
    make_person(db, "pn_" + "2" * 26, "nina", "nina")
    with db.tx() as conn:
        conn.execute("UPDATE person SET invited_by = ? WHERE navidrome_user = 'nina'", ("pn_" + "1" * 26,))

    assert Accounts(db, admin).repair_names_once() == 1  # type: ignore[arg-type]

    assert names_in(db) == {"owner1": "Audit Owner", "nina": "nina"}


def test_the_repaired_name_is_cleaned_and_cut_like_every_other(db: Database) -> None:
    long_name = "  Nina   " + "L" * 80
    admin = NameAdmin({"nina": long_name})
    make_person(db, "pn_" + "1" * 26, "nina", "nina")
    accounts = Accounts(db, admin)  # type: ignore[arg-type]

    assert accounts.repair_names_once() == 1

    assert names_in(db)["nina"] == ("Nina " + "L" * 80)[:60]


def test_the_repair_runs_once(db: Database) -> None:
    admin = NameAdmin({"owner1": "Audit Owner"})
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")
    accounts = Accounts(db, admin)  # type: ignore[arg-type]
    assert accounts.repair_names_once() == 1
    asked = admin.asked
    make_person(db, "pn_" + "2" * 26, "nina", "nina")
    admin.names["nina"] = "Nina Lopez"

    assert accounts.repair_names_once() == 0

    assert admin.asked == asked, "the music server is not asked again"
    assert names_in(db)["nina"] == "nina", "and nothing is repaired a second time"
    assert marker_set(db)


def test_an_empty_answer_from_the_music_server_is_not_taken_as_repaired(db: Database) -> None:
    """A music server with people on it lists at least their accounts: an empty list is a failed answer, not "nothing to repair"."""
    admin = NameAdmin({})
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")
    accounts = Accounts(db, admin)  # type: ignore[arg-type]

    assert accounts.repair_names_once() == 0
    assert not marker_set(db), "an empty answer marked the repair done for ever"

    admin.names["owner1"] = "Audit Owner"
    assert accounts.repair_names_once() == 1
    assert names_in(db)["owner1"] == "Audit Owner"


def test_the_repair_waits_for_the_music_server_and_tries_again_later(db: Database) -> None:
    admin = NameAdmin({"owner1": "Audit Owner"})
    make_person(db, "pn_" + "1" * 26, "owner1", "owner1")
    admin.down = True
    accounts = Accounts(db, admin)  # type: ignore[arg-type]

    assert accounts.repair_names_once() == 0
    assert not marker_set(db), "a music server that could not be asked is asked again"
    assert names_in(db)["owner1"] == "owner1"

    admin.down = False
    assert accounts.repair_names_once() == 1

    assert names_in(db)["owner1"] == "Audit Owner"
    assert marker_set(db)
