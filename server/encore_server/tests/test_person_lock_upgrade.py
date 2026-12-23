"""Migration 0031: a database made before the account lock marker upgrades with nothing lost.

Root's ruling 5 (22 Dec 2026): existing installs may already hold two rows for one music-server account;
an update deletes nothing and derives nothing. This test makes such a database at step 30, upgrades it and
checks every old row byte for byte.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

from encore_server.db import Database
from encore_server.music_names import music_account_locked

BEFORE = "before-0031"
AFTER = "after-0031"


def _up_to_30() -> list[tuple[int, str, str]]:
    """Exactly the steps a database made before the account lock marker has (the newest is 0030)."""
    return [step for step in Database._migrations() if step[0] <= 30]


def test_a_database_made_before_0031_upgrades_and_keeps_every_row(tmp_path: Path) -> None:
    db = Database(tmp_path / "encore.db")
    db.migrate(version=BEFORE, migrations=_up_to_30())
    with db.tx() as conn:
        # Two rows of one music-server account, as the case hole made them; the older one is locked.
        # A device and an open reset link hang on each.
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at, locked) VALUES (?,?,?,?,?,?)",
            ("pn_" + "1" * 26, "nina", "Nina", "member", 1000, 1),
        )
        conn.execute(
            "INSERT INTO person (id, navidrome_user, display_name, role, created_at, locked) VALUES (?,?,?,?,?,?)",
            ("pn_" + "2" * 26, "Nina", "Nina", "owner", 2000, 0),
        )
        for number, person in enumerate(("pn_" + "1" * 26, "pn_" + "2" * 26)):
            conn.execute(
                "INSERT INTO device (id, person, name, token_hash, created_at) VALUES (?,?,?,?,?)",
                (f"dv_{number:026d}", person, "phone", f"hash{number}", 1000),
            )
            conn.execute(
                "INSERT INTO reset_code (id, person, code_hash, created_at, expires_at) VALUES (?,?,?,?,?)",
                (f"rc_{number:026d}", person, f"code{number}", 1000, 9_999_999_999_999),
            )

    with db.read() as conn:
        before = {
            table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1")]  # noqa: S608 - a constant
            for table in ("person", "device", "reset_code")
        }

    assert db.migrate(version=AFTER) == [number for number, _, _ in Database._migrations() if number > 30], "every step after 30"

    with db.read() as conn:
        after = {
            table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY 1")]  # noqa: S608 - a constant
            for table in ("person", "device", "reset_code")
        }
        columns = {c["name"]: c for c in conn.execute("PRAGMA table_info(person)")}
        still_locked = music_account_locked(conn, "NINA")
    for table in ("device", "reset_code"):
        assert after[table] == before[table], f"the migration changed no {table} row"
    width = len(before["person"][0])
    assert [row[:width] for row in after["person"]] == before["person"], "every old column is byte for byte what it was"
    assert [row[width] for row in after["person"]] == [0, 0], "an old lock stays the row's own: the migration derives nothing"
    assert columns["locked_by_account"]["notnull"] == 1 and columns["locked_by_account"]["dflt_value"] == "0"
    assert still_locked, "the old lock on one row still holds for every spelling after the upgrade"
    assert db.migrate() == [], "a second start does nothing"

    backups = list((tmp_path / "backups").glob(f"encore-{AFTER}-*.db"))
    assert len(backups) == 1
    copy = sqlite3.connect(backups[0])
    try:
        names = {row[1] for row in copy.execute("PRAGMA table_info(person)")}
        assert "locked_by_account" not in names and copy.execute("SELECT COUNT(*) FROM person").fetchone()[0] == 2, (
            "the copy is from before"
        )
    finally:
        copy.close()
