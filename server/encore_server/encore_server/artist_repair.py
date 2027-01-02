"""Owner-run repair of songs imported before the artist rule (N-26 slice 5).

Songs imported from YouTube before `imports/uploads.py` kept the video uploader as the artist, and titles kept decorations such as
"with Lyrics", so lyrics were looked up under the wrong names. New imports already read "Artist - Song" correctly.

`artist_basis` NULL does **not** mean "old YouTube upload": a phone, the library scanner and rows from before the column have it too.
A row is a candidate only with positive proof of an upload:

* a video id, and no ISRC, no Deezer id, and no library file;
* the stored artist appears in neither side of the title;
* the right side is not a version suffix (`mentions_version`, remaster, radio edit, movement numbers);
* re-reading the title and channel with `read_upload` says the artist comes from the title.

This never runs at start-up. `encore artist-repair` lists old -> new names (the default). `--apply` writes. `--undo` puts the names back.

**What apply writes, and nothing else**, in one transaction after a copy of the database:

* `artist_title_repair`: the row as it was and the cached lyrics row when that cache said there were no lyrics;
* `song_ref`: `title`, `artists`, `norm_key`, `artist_basis` (`title`) and `uploader`. The ref id stays, so likes, playlist entries
  and plays stay attached;
* `lyrics`: the cached "no lyrics" answer of a changed song is dropped;
* the files feed, when the song has a file.

Undo restores those columns, touches the files feed the same way, restores a dropped "no lyrics" row only when no lyrics have been
found since, and then refuses to run again. Apply after undo is refused too. Files on disk are not retagged or moved.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from . import library, refs, repair_copy
from .artist_basis import TITLE
from .db import Database
from .ids import now_ms
from .imports.uploads import Reading, _name_key, _names, _split, clean_title, read_upload
from .textnorm import VERSION_WORDS, fold, mentions_version, version_signature, words

log = logging.getLogger("encore_server.artist_repair")

_BACKUP_LABEL = "before-artist-title-repair"
BACKUP_USED_SETTING = "artist_repair_backup_used"
BACKUP_PENDING_SETTING = "artist_repair_backup_pending"
STATE_SETTING = "artist_repair_state"
STATE_APPLIED = "applied"
STATE_UNDONE = "undone"

_SUFFIX_EXTRA = re.compile(r"\b(?:remaster(?:ed)?|radio(?:\s+edit)?|edit|version|op|no|nr|movement)\b\.?", re.IGNORECASE)
_YEAR = re.compile(r"\b(?:19|20)\d{2}\b")
_NUMBER = re.compile(r"\b\d+\b")
_MOVEMENT = re.compile(r"\b(?:op|no|nr)\.?\s*\d+", re.IGNORECASE)


@dataclass
class Change:
    ref: str
    old_artist: str
    old_title: str
    new_artist: str
    new_title: str


@dataclass
class Report:
    ran: bool = False
    failed: bool = False
    changed: int = 0
    backup: Path | None = None
    refused: str | None = None


def _channel_of(row: sqlite3.Row) -> str:
    """The channel to re-read with: the stored uploader, or the stored artist of a row made before the uploader was kept."""
    uploader = (row["uploader"] or "").strip()
    if uploader:
        return uploader
    return refs.lead_artist(row["artists"])


def _reading_of(row: sqlite3.Row) -> Reading:
    return read_upload(str(row["title"]), _channel_of(row))


def is_version_suffix(side: str) -> bool:
    """Is this side of a title only a version mark ("Remastered 2011", "Live", "Radio Edit", "Op. 9 No. 2")?"""
    text = fold(clean_title(side))
    if not text:
        return False
    if not (mentions_version(text) or _SUFFIX_EXTRA.search(text) or _YEAR.search(text) or _MOVEMENT.search(text)):
        return False
    stripped = text
    for word in VERSION_WORDS:
        stripped = re.sub(rf"\b{re.escape(word)}\b", " ", stripped)
    stripped = _SUFFIX_EXTRA.sub(" ", stripped)
    stripped = _YEAR.sub(" ", stripped)
    stripped = _NUMBER.sub(" ", stripped)
    leftover = [word for word in words(stripped) if word not in {"a", "the", "of", "and"}]
    return not leftover


#: A right side that begins with a live take, a remaster or another version mark is not a song title and not an artist.
_RECORDING_START = re.compile(
    r"^(?:live|cover|karaoke|instrumental|remix|acoustic|demo|remaster(?:ed)?|radio(?:\s+edit)?)\b",
    re.IGNORECASE,
)
_VENUE = re.compile(r"\b(?:at|in)\s+\S+", re.IGNORECASE)


def is_recording_suffix(side: str) -> bool:
    """Is this side a live take, a dated show, a named venue or another version mark, rather than a song or an artist?"""
    if is_version_suffix(side):
        return True
    text = fold(clean_title(side))
    if not text:
        return False
    if _RECORDING_START.search(text):
        return True
    return bool(_YEAR.search(text) and (mentions_version(text) or _VENUE.search(text)))


#: Words that decorate an upload of the same recording; they are not a live take, a venue or a date.
_LABEL_MARKS = frozenset({"with", "lyrics", "lyric", "video", "official", "audio", "hd", "hq", "4k"})


def recording_marks(title: str) -> frozenset[str]:
    """What a title says about which recording it is: live, a venue, a date, a remaster."""
    marks = set(version_signature(title)) | mentions_version(title)
    marks.update(re.findall(r"\b(?:19|20)\d{2}\b", title or ""))
    return frozenset(mark for mark in marks if mark not in _LABEL_MARKS)


def keeps_recording_identity(stored_title: str, new_title: str) -> bool:
    """A live take, a dated show or a named venue stays that recording: its marks are not stripped to the plain song title."""
    marks = recording_marks(stored_title)
    if not marks:
        return True
    kept = recording_marks(new_title)
    folded = fold(new_title)
    return all(mark in kept or mark in folded for mark in marks)


def _has_library_file(conn: sqlite3.Connection, ref_id: str) -> bool:
    return conn.execute("SELECT 1 FROM song_file WHERE ref = ? AND source = 'library' LIMIT 1", (ref_id,)).fetchone() is not None


def _upload_proof(conn: sqlite3.Connection, row: sqlite3.Row) -> bool:
    """Positive proof this stored row is an old YouTube upload, not a phone, catalogue or library song."""
    if not row["ytm_video_id"] or row["isrc"] or row["deezer_id"]:
        return False
    if _has_library_file(conn, row["id"]):
        return False
    sides = _split(str(row["title"]))
    if sides is None:
        return False
    left, right = sides
    stored = _name_key(refs.lead_artist(row["artists"]))
    if stored and (stored in _names(left) or stored in _names(right)):
        return False
    return not is_recording_suffix(right)


def plan(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    """The stored songs apply would rewrite."""
    chosen: list[sqlite3.Row] = []
    for row in conn.execute("SELECT * FROM song_ref WHERE artist_basis IS NULL"):
        if not _upload_proof(conn, row):
            continue
        reading = _reading_of(row)
        if reading.basis != TITLE or not reading.artist or not reading.title:
            continue
        if not keeps_recording_identity(str(row["title"]), reading.title):
            continue
        artists = json.dumps([reading.artist], ensure_ascii=False)
        key = refs.norm_key(reading.artist, reading.title)
        if (row["title"], row["artists"], row["norm_key"]) == (reading.title, artists, key):
            continue
        chosen.append(row)
    return chosen


def preview(conn: sqlite3.Connection) -> list[Change]:
    """Old -> new names, writing nothing."""
    changes: list[Change] = []
    for row in plan(conn):
        reading = _reading_of(row)
        changes.append(
            Change(
                ref=str(row["id"]),
                old_artist=refs.lead_artist(row["artists"]),
                old_title=str(row["title"]),
                new_artist=reading.artist,
                new_title=reading.title,
            )
        )
    return changes


def state_of(conn: sqlite3.Connection) -> str | None:
    row = conn.execute("SELECT value FROM setting WHERE key = ?", (STATE_SETTING,)).fetchone()
    return None if row is None else str(row["value"])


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


def _touch_song(conn: sqlite3.Connection, ref_id: str) -> None:
    library.touch_ref_holders(conn, ref_id)
    if conn.execute("SELECT 1 FROM song_file WHERE ref = ?", (ref_id,)).fetchone() is not None:
        refs.touch_file(conn, ref_id)


def apply(db: Database) -> Report:
    """Rewrites the planned songs. Refused after a previous apply or undo."""
    report = Report()
    try:
        with db.read() as conn:
            state = state_of(conn)
            if state == STATE_UNDONE:
                report.refused = "This repair was undone and is not run again."
                return report
            if state == STATE_APPLIED:
                report.refused = "This repair has already been applied."
                return report
            rows = plan(conn)
        if not rows:
            return report
        report.backup = _copy_for_this_repair(db)
        with db.tx() as conn:
            repair_copy.require_copy(report.backup)
            if state_of(conn) is not None:
                report.refused = "This repair has already been applied or undone."
                return report
            report.changed = _apply(conn, plan(conn))
            conn.execute("INSERT OR REPLACE INTO setting (key, value) VALUES (?, ?)", (STATE_SETTING, STATE_APPLIED))
            repair_copy.mark_used(conn, pending_key=BACKUP_PENDING_SETTING, used_key=BACKUP_USED_SETTING, copy=report.backup)
        report.ran = True
        log.info("artist title repair: %d songs rewritten", report.changed)
    except repair_copy.CopyMissing as missing:
        report = Report(failed=True)
        log.error(
            "artist title repair REFUSED and changed nothing: the copy of the database it was to rely on (%s) is not there",
            missing,
        )
    except Exception:  # noqa: BLE001 - the command reports the failure; the transaction rolled back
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
        if not keeps_recording_identity(str(row["title"]), reading.title):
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
        _touch_song(conn, row["id"])
        changed += 1
    return changed


def undo(db: Database) -> Report:
    """Puts rewritten songs back. Lyrics found since the repair stay. A second undo is refused."""
    report = Report()
    with db.read() as conn:
        state = state_of(conn)
        pending = conn.execute("SELECT 1 FROM artist_title_repair LIMIT 1").fetchone()
    if state == STATE_UNDONE:
        report.refused = "This repair was already undone."
        return report
    if state != STATE_APPLIED or pending is None:
        report.refused = "There is nothing to undo."
        return report
    with db.tx() as conn:
        if state_of(conn) != STATE_APPLIED:
            report.refused = "This repair was already undone."
            return report
        for old in conn.execute("SELECT * FROM artist_title_repair").fetchall():
            conn.execute(
                "UPDATE song_ref SET title = ?, artists = ?, norm_key = ?, artist_basis = ?, uploader = ? WHERE id = ?",
                (old["title"], old["artists"], old["norm_key"], old["artist_basis"], old["uploader"], old["ref"]),
            )
            if old["lyrics_kind"] is not None:
                current = conn.execute("SELECT kind FROM lyrics WHERE ref = ?", (old["ref"],)).fetchone()
                if current is None:
                    conn.execute(
                        "INSERT INTO lyrics (ref, kind, body, source, fetched_at, retry_at, misses) VALUES (?,?,?,?,?,?,?)",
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
            _touch_song(conn, old["ref"])
            report.changed += 1
        conn.execute("DELETE FROM artist_title_repair")
        conn.execute("INSERT OR REPLACE INTO setting (key, value) VALUES (?, ?)", (STATE_SETTING, STATE_UNDONE))
    report.ran = True
    return report


def command_lines(db: Database, *, apply_now: bool = False, undo_now: bool = False) -> tuple[int, list[str]]:
    """The owner's command: list by default, write only when asked."""
    if apply_now and undo_now:
        return 2, ["Use one of --apply or --undo."]
    if undo_now:
        report = undo(db)
        if report.refused:
            return 1, [report.refused]
        if report.failed:
            return 1, ["The undo changed nothing."]
        return 0, [f"Put back {report.changed} song(s)."]
    with db.read() as conn:
        changes = preview(conn)
        state = state_of(conn)
    lines = [f"{c.old_artist} / {c.old_title}  ->  {c.new_artist} / {c.new_title}" for c in changes]
    if not apply_now:
        if state == STATE_UNDONE:
            lines.append("This repair was undone and is not run again.")
        elif state == STATE_APPLIED:
            lines.append("This repair has already been applied.")
        elif not lines:
            lines.append("No stored upload would change.")
        else:
            lines.append(f"{len(changes)} song(s) would change. Nothing was written. Apply with --apply.")
        return 0, lines
    report = apply(db)
    if report.refused:
        return 1, [report.refused]
    if report.failed:
        return 1, ["The repair changed nothing."]
    return 0, [f"Rewrote {report.changed} song(s)."]
