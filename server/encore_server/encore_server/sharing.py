"""Letting people of this server into a playlist (N-56, docs/17 "Playlists two people add to").

The way in is a link the maker sends themself, as on Spotify: it works for 7 days, for as many people as it reaches, and only for somebody
who already has an account on this server. Only the code's hash is stored. Who is in, and what being in allows, is `library.py`'s.
"""

from __future__ import annotations

import sqlite3
from typing import Any

from . import library
from .accounts import hash_code, new_code
from .errors import ApiError
from .ids import now_ms

INVITE_TTL_MS = 7 * 24 * 3600 * 1000

#: Live links one playlist holds. A link that still works is never ended to make room: at this many, a new one is refused in words.
MAX_LIVE_INVITES = 100


def create_invite(conn: sqlite3.Connection, person: str, playlist_id: str) -> dict[str, Any]:
    """A new link for the maker's own playlist: `{code, expiresAt}`. The code is shown this once."""
    library._own_playlist(conn, person, playlist_id)
    now = now_ms()
    conn.execute(
        "DELETE FROM playlist_invite WHERE playlist = ? AND (expires_at <= ? OR revoked_at IS NOT NULL)", (playlist_id, now)
    )
    live = conn.execute("SELECT COUNT(*) AS n FROM playlist_invite WHERE playlist = ?", (playlist_id,)).fetchone()["n"]
    if live >= MAX_LIVE_INVITES:
        raise ApiError(
            "conflict", "This playlist has too many links that still work. Turn off the links you sent, then make a new one."
        )
    code = new_code()
    expires = now + INVITE_TTL_MS
    conn.execute(
        "INSERT INTO playlist_invite (code_hash, playlist, created_at, expires_at) VALUES (?,?,?,?)",
        (hash_code(code), playlist_id, now, expires),
    )
    return {"code": code, "expiresAt": expires}


def withdraw_invites(conn: sqlite3.Connection, person: str, playlist_id: str) -> int:
    """Ends every link of the maker's playlist; how many were still working."""
    library._own_playlist(conn, person, playlist_id)
    now = now_ms()
    return conn.execute(
        "UPDATE playlist_invite SET revoked_at = ? WHERE playlist = ? AND revoked_at IS NULL AND expires_at > ?",
        (now, playlist_id, now),
    ).rowcount


def join(conn: sqlite3.Connection, person: str, code: str) -> tuple[sqlite3.Row, bool]:
    """The playlist the link [code] leads to, and whether [person] got into it just now (`False`: they were in it, or made it). Every dead
    link (expired, withdrawn, never made, its playlist deleted) gets one answer."""
    row = conn.execute(
        "SELECT p.* FROM playlist_invite i JOIN playlist p ON p.id = i.playlist"
        " WHERE i.code_hash = ? AND i.revoked_at IS NULL AND i.expires_at > ? AND p.deleted_at IS NULL",
        (hash_code(code), now_ms()),
    ).fetchone()
    if row is None:
        raise ApiError("not_found", "That invitation does not work (any more). Ask for a new link.")
    joined = library.add_member(conn, row["id"], person)
    return conn.execute("SELECT * FROM playlist WHERE id = ?", (row["id"],)).fetchone(), joined
