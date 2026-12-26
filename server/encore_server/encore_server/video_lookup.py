"""What an import knows about a song's video (`video_repair` explains why it can be missing from the song)."""

from __future__ import annotations

import sqlite3


def saved_video(conn: sqlite3.Connection, ref_id: str) -> str | None:
    """The video an import saved beside this song's entry (the newest import's), or `None`."""
    row = conn.execute(
        "SELECT e.video AS video FROM import_entry e JOIN import i ON i.id = e.import"
        " WHERE e.ref = ? AND e.video IS NOT NULL ORDER BY i.created_at DESC LIMIT 1",
        (ref_id,),
    ).fetchone()
    return None if row is None else str(row["video"])


def playlist_video_was_gone(conn: sqlite3.Connection, ref_id: str) -> bool:
    """Whether this song came from a YouTube link whose entry had no video to save (it was already gone when the playlist was read)."""
    return (
        conn.execute(
            "SELECT 1 FROM import_entry e JOIN import i ON i.id = e.import"
            " WHERE e.ref = ? AND i.source = 'youtube' AND i.url IS NOT NULL AND e.video IS NULL LIMIT 1",
            (ref_id,),
        ).fetchone()
        is not None
    )
