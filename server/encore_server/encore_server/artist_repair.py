"""One-time repair of songs imported before the artist rule (N-26 slice 5).

Songs imported from YouTube before `imports/uploads.py` kept the video uploader as the artist, and titles kept decorations such as
"with Lyrics", so lyrics were looked up under the wrong names. New imports already read "Artist - Song" correctly. This repair
re-reads a stored song that still has no `artist_basis`, with that same rule, and changes the row ONLY when the artist comes from
the title.

**What it writes, and nothing else**, in one transaction after a copy of the database:

* `artist_title_repair`: the row as it was (`title`, `artists`, `norm_key`, `artist_basis`, `uploader`) and the cached lyrics row
  when that cache said there were no lyrics;
* `song_ref`: `title`, `artists`, `norm_key`, `artist_basis` (`title`) and `uploader` (filled from the channel used for the reading
  when the column was empty). The ref id stays, so likes, playlist entries and plays stay attached;
* `lyrics`: the cached "no lyrics" answer of a changed song is dropped, so the next ask uses the new names.

A song whose title names nobody is left as it is. A song that already has an `artist_basis` is left as it is. Files on disk are
not retagged or moved. `undo` puts every rewritten row back from `artist_title_repair`.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from . import library, refs, repair_copy
from .artist_basis import TITLE
from .db import Database
from .ids import now_ms
from .imports.uploads import Reading, read_upload

log = logging.getLogger("encore_server.artist_repair")

_BACKUP_LABEL = "before-artist-title-repair"
BACKUP_USED_SETTING = "artist_repair_backup_used"
BACKUP_PENDING_SETTING = "artist_repair_backup_pending"


@dataclass
class Report:
    ran: bool = False
    failed: bool = False
    changed: int = 0
    backup: Path | None = None


def _channel_of(row: sqlite3.Row) -> str:
    """The channel to re-read with: the stored uploader, or the stored artist of a row made before the uploader was kept."""
    uploader = (row["uploader"] or "").strip()
    if uploader:
        return uploader
    return refs.lead_artist(row["artists"])


def _reading_of(row: sqlite3.Row) -> Reading:
    return read_upload(str(row["title"]), _channel_of(row))


def plan(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """The stored songs this repair would rewrite: no `artist_basis`, and the title names the performer."""
    chosen: list[sqlite3.Row] = []
    for row in conn.execute("SELECT * FROM song_ref WHERE artist_basis IS NULL"):
        reading = _reading_of(row)
        if reading.basis != TITLE or not reading.artist or not reading.title:
            continue
        artists = json.dumps([reading.artist], ensure_ascii=False)
        key = refs.norm_key(reading.artist, reading.title)
        if (row["title"], row["artists"], row["norm_key"]) == (reading.title, artists, key):
            continue
        chosen.append(row)
    return chosen


def _copy_for_this_repair(db: Database) -> Path:
    return repair_copy.copy_for_repair(
        db,
        label=_BACKUP_LABEL,
        pending_key=BACKUP_PENDING_SETTING,
        used_key=BACKUP_USED_SETTING,
        log=log,
        what="artist title repair",
        noun="repair",
    )


def repair(db: Database) -> Report:
    """Rewrites stored songs whose title names the performer; returns, never raises. The server still has to start."""
    report = Report()
    try:
        with db.read() as conn:
            rows = plan(conn)
        if not rows:
            return report
        report.backup = _copy_for_this_repair(db)
        with db.tx() as conn:
            repair_copy.require_copy(report.backup)
            report.changed = _apply(conn, plan(conn))
            repair_copy.mark_used(conn, pending_key=BACKUP_PENDING_SETTING, used_key=BACKUP_USED_SETTING, copy=report.backup)
        report.ran = True
        log.info("artist title repair: %d songs rewritten", report.changed)
    except repair_copy.CopyMissing as missing:
        report = Report(failed=True)
        log.error(
            "artist title repair REFUSED and changed nothing: the copy of the database it was to rely on (%s) is not there",
            missing,
        )
    except Exception:  # noqa: BLE001 - the server must start whatever happens here
        report = Report(failed=True, backup=report.backup)
        log.exception("artist title repair FAILED and changed nothing")
    return report


def _apply(conn: sqlite3.Connection, rows: list[sqlite3.Row]) -> int:
    at = now_ms()
    changed = 0
    for row in rows:
        reading = _reading_of(row)
        if reading.basis != TITLE or not reading.artist or not reading.title:
            continue
        artists = json.dumps([reading.artist], ensure_ascii=False)
        key = refs.norm_key(reading.artist, reading.title)
        lyrics = conn.execute("SELECT * FROM lyrics WHERE ref = ?", (row["id"],)).fetchone()
        drop_miss = lyrics is not None and lyrics["kind"] == "none"
        conn.execute(
            "INSERT OR REPLACE INTO artist_title_repair (ref, title, artists, norm_key, artist_basis, uploader,"
            " lyrics_kind, lyrics_body, lyrics_source, lyrics_fetched_at, lyrics_retry_at, lyrics_misses, at)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                row["id"],
                row["title"],
                row["artists"],
                row["norm_key"],
                row["artist_basis"],
                row["uploader"],
                lyrics["kind"] if drop_miss else None,
                lyrics["body"] if drop_miss else None,
                lyrics["source"] if drop_miss else None,
                lyrics["fetched_at"] if drop_miss else None,
                lyrics["retry_at"] if drop_miss else None,
                lyrics["misses"] if drop_miss else None,
                at,
            ),
        )
        uploader = row["uploader"] or _channel_of(row) or None
        conn.execute(
            "UPDATE song_ref SET title = ?, artists = ?, norm_key = ?, artist_basis = ?, uploader = ? WHERE id = ?",
            (reading.title, artists, key, TITLE, uploader, row["id"]),
        )
        if drop_miss:
            conn.execute("DELETE FROM lyrics WHERE ref = ? AND kind = 'none'", (row["id"],))
        library.touch_ref_holders(conn, row["id"])
        if conn.execute("SELECT 1 FROM song_file WHERE ref = ?", (row["id"],)).fetchone() is not None:
            refs.touch_file(conn, row["id"])
        changed += 1
    return changed


def undo(db: Database) -> int:
    """Puts every rewritten song back from `artist_title_repair`. Returns how many rows were restored."""
    restored = 0
    with db.tx() as conn:
        for old in conn.execute("SELECT * FROM artist_title_repair").fetchall():
            conn.execute(
                "UPDATE song_ref SET title = ?, artists = ?, norm_key = ?, artist_basis = ?, uploader = ? WHERE id = ?",
                (old["title"], old["artists"], old["norm_key"], old["artist_basis"], old["uploader"], old["ref"]),
            )
            if old["lyrics_kind"] is not None:
                conn.execute(
                    "INSERT OR REPLACE INTO lyrics (ref, kind, body, source, fetched_at, retry_at, misses)"
                    " VALUES (?,?,?,?,?,?,?)",
                    (
                        old["ref"],
                        old["lyrics_kind"],
                        old["lyrics_body"],
                        old["lyrics_source"],
                        old["lyrics_fetched_at"],
                        old["lyrics_retry_at"],
                        old["lyrics_misses"] or 0,
                    ),
                )
            library.touch_ref_holders(conn, old["ref"])
            restored += 1
        conn.execute("DELETE FROM artist_title_repair")
    return restored
