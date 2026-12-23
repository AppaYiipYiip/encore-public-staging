"""The names of the music server's accounts, matched the way the music server matches them (docs/21 section 4).

The one rule of this module is [music_user_key]. A person is looked up by a music-server name through it, never by
`=` on the text and never by `str.lower()`/`casefold()`: the music server folds ASCII letters only, so a wider fold
would take two real accounts for one person.
"""

from __future__ import annotations

import sqlite3

#: The letters the music server folds when it compares two user names: A to Z, and nothing else. Measured on a real
#: Navidrome 0.64.2 (22 Dec 2026, the image of the integration tests): it refused a second account differing only in
#: ASCII case (`Nina` beside `nina`), and it kept `josé` and `JOSÉ`, `straße` and `STRAßE` (but not `STRASSE`),
#: Greek `σ` and `Σ`, Cyrillic `мария` and `МАРИЯ`, `øya` and `ØYA`, and the Kelvin sign and `k` apart, each
#: signed in only by its own spelling. That is SQLite's NOCASE collation.
_ASCII_FOLD = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz")


def music_user_key(name: str) -> str:
    """The name of a music-server account as the MUSIC SERVER compares it: ASCII letters folded, every other character
    kept exactly. THE one rule for that comparison (see the module's text)."""
    return name.translate(_ASCII_FOLD)


def people_of_music_user(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    """Every person row that is the music-server account [name] (see [music_user_key]), oldest first.

    There can be more than one: a database from before this rule was kept may hold two rows that differ only in
    case, because a sign-in that did not find its row made a second one. Nothing is merged or deleted here; the
    callers decide what a lock and a sign-in mean then.
    """
    wanted = music_user_key(name)
    return [
        row
        for row in conn.execute("SELECT * FROM person ORDER BY created_at, id")
        if music_user_key(str(row["navidrome_user"])) == wanted
    ]


def person_of_music_user(conn: sqlite3.Connection, name: str) -> sqlite3.Row | None:
    """The one person row a sign-in as [name] uses: the OLDEST row of the account, whatever the spelling.

    Why the oldest: the music server has one account for all spellings that differ only in ASCII case, and when a
    database holds two rows for it, the later one was made by the sign-in that did not find the first (an empty
    library, and an owner's role if the music server listed the account as an administrator). The first row is the
    original person, with their library. Picking it for every spelling also means one account always lands on one
    row. The other row is not removed: its signed-in devices keep working (unless locked) and an owner removes it
    in the People list.
    """
    rows = people_of_music_user(conn, name)
    return rows[0] if rows else None


def music_account_locked(conn: sqlite3.Connection, name: str) -> bool:
    """Is the music-server account [name] locked? A lock belongs to the ACCOUNT, not to one spelling of it: a lock
    on any row of it holds for every spelling (and for both doors)."""
    wanted = music_user_key(name)
    return any(
        bool(row["locked"])
        for row in conn.execute("SELECT navidrome_user, locked FROM person")
        if music_user_key(str(row["navidrome_user"])) == wanted
    )
