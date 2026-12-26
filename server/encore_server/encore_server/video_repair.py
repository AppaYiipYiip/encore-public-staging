"""Songs of a YouTube playlist that lost the playlist's video, and songs wrongly called removed: put right, and tried again.

A song comes with a video (`song_ref.ytm_video_id`) and is fetched from it. It can be without one though the playlist had it: an import made before
6 Nov 2026 saved a video that was not YouTube's own audio upload only beside the import's entry (`import_entry.video`), and searched by title
first; and an old import's entries are cleaned away after 60 days (`tombstone_purge`), leaving only the playlist's link. A song without a video is
searched by name, which is where "No upload of this song was found on YouTube" came from.

[VideoRepair.run_once] is an hourly errand, safe to run for ever:

1. **From what is stored** (no request): a song with no video and no file takes the video its import saved.
2. **From the playlist's link** (one link a run, never while YouTube is being given a rest): for imports whose songs still have no video. A link
   is read once; one nobody answered is asked again, after twice as long each time and at least once a week, and is never given up. Only an answer
   that the playlist is gone ends it. It only fills an EMPTY video, on a song already in that playlist, and makes no song.
3. **Once per server**: songs called removed are asked again (yt-dlp's rate-limit answer was read as "removed" until this version).

A keep that failed is queued again when its song has got what it lacked, if somebody still has the song (not from a deleted playlist). A person's
Stop stays a Stop: only FAILED keeps are queued again.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections.abc import Callable

from . import refs
from .db import Database
from .imports.readers import Playlist, PlaylistError, Track
from .keeper.keeper import GIVE_UP
from .keeper.triggers import want_kept
from .scheduler import HELD, Scheduler
from .video_lookup import saved_video

log = logging.getLogger("encore_server.video_repair")

#: `setting` keys: the one-time second try of the songs called removed, and what was done about each import's link.
ASKED_AGAIN = "video_repair:removed_asked_again"
LINK_KEY = "video_repair:link:"
#: An unanswered link waits this long, twice as long after each further try, and never longer than [LONGEST_WAIT_S].
FIRST_WAIT_S = 3600.0
LONGEST_WAIT_S = 7 * 24 * 3600.0
#: The answers after which a link is not asked again.
_FINAL = ("not_found", "unsupported", "unreadable")

#: The latest keep of a song, when it failed.
_FAILED_KEEP = (
    "SELECT id, error FROM work_item WHERE kind = 'keep' AND ref = ? AND state = 'failed'"
    " AND NOT EXISTS (SELECT 1 FROM work_item w WHERE w.kind = 'keep' AND w.ref = work_item.ref AND w.created_at > work_item.created_at)"
    " ORDER BY rowid DESC LIMIT 1"
)
_NO_FILE = "NOT EXISTS (SELECT 1 FROM song_file f WHERE f.ref = r.id AND f.navidrome_song_id IS NOT NULL)"


class VideoRepair:
    def __init__(
        self,
        db: Database,
        scheduler: Scheduler,
        read: Callable[[str], Playlist],
        resting_for: Callable[[], float] = lambda: 0.0,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._db = db
        self._scheduler = scheduler
        self.read = read
        self._resting_for = resting_for
        self.clock = clock

    def run_once(self) -> None:
        self._ask_removed_again()
        self._from_the_imports()
        self._from_one_link()

    def _retry(self, conn: sqlite3.Connection, ref_id: str, errors: tuple[str, ...]) -> None:
        """Queues the failed keep of [ref_id] again for the people who asked for it, if it failed with one of [errors]."""
        failed = conn.execute(_FAILED_KEEP, (ref_id,)).fetchone()
        if failed is None or failed["error"] not in errors:
            return
        if conn.execute(f"SELECT 1 WHERE ? IN ({HELD})", (ref_id,)).fetchone() is None:  # noqa: S608 - a constant
            return
        refs.clear_missing(conn, ref_id)
        for row in conn.execute("SELECT person FROM work_item_person WHERE item = ?", (failed["id"],)).fetchall():
            want_kept(self._scheduler, conn, row["person"], [ref_id])

    def _ask_removed_again(self) -> None:
        with self._db.tx() as conn:
            if conn.execute("SELECT 1 FROM setting WHERE key = ?", (ASKED_AGAIN,)).fetchone() is not None:
                return
            for row in conn.execute("SELECT id FROM song_ref WHERE missing_reason = 'removed'").fetchall():
                refs.clear_missing(conn, row["id"])
            failed = conn.execute(
                "SELECT DISTINCT ref FROM work_item WHERE kind = 'keep' AND state = 'failed' AND error = ?",
                (GIVE_UP["unavailable"],),
            ).fetchall()
            for row in failed:
                self._retry(conn, row["ref"], (GIVE_UP["unavailable"],))
            conn.execute("INSERT INTO setting (key, value) VALUES (?, ?)", (ASKED_AGAIN, str(len(failed))))

    def _from_the_imports(self) -> None:
        never_found = (GIVE_UP["not_found"],)
        with self._db.tx() as conn:
            empty = conn.execute(
                f"SELECT DISTINCT r.id AS id FROM song_ref r JOIN import_entry e ON e.ref = r.id"  # noqa: S608 - a constant
                f" WHERE r.ytm_video_id IS NULL AND e.video IS NOT NULL AND {_NO_FILE}"
            ).fetchall()
            for row in empty:
                video = saved_video(conn, row["id"])
                if video is not None:
                    # A video another song owns is not taken; the keeper still fetches this song from it, so it is tried again either way.
                    refs.remember_video(conn, row["id"], video)
                    self._retry(conn, row["id"], never_found)
            # A keep that searched by name a moment before the match attached the video: it has one now and is still failed.
            late = conn.execute(
                f"SELECT DISTINCT r.id AS id FROM song_ref r JOIN work_item w ON w.ref = r.id"  # noqa: S608 - a constant
                f" WHERE w.kind = 'keep' AND w.state = 'failed' AND w.error = ? AND r.ytm_video_id IS NOT NULL AND {_NO_FILE}",
                never_found,
            ).fetchall()
            for row in late:
                self._retry(conn, row["id"], never_found)

    # ------------------------------------------------------------------ the link

    def _lacking(self, conn: sqlite3.Connection, record: sqlite3.Row) -> list[sqlite3.Row]:
        """The songs of one import with no video, no file and no saved video: those only the link can help."""
        if (
            record["entries_purged_at"] is None
            and conn.execute("SELECT 1 FROM import_entry WHERE import = ? LIMIT 1", (record["id"],)).fetchone()
        ):
            of = "SELECT ref FROM import_entry WHERE import = ? AND video IS NULL"
            key = record["id"]
        elif record["playlist"] is not None:
            of = "SELECT ref FROM playlist_entry WHERE playlist = ? AND deleted_at IS NULL"
            key = record["playlist"]
        else:
            of = "SELECT target FROM library_item WHERE person = ? AND kind = 'like'"
            key = record["person"]
        return conn.execute(
            f"SELECT r.* FROM song_ref r WHERE r.id IN ({of}) AND r.ytm_video_id IS NULL AND {_NO_FILE}"  # noqa: S608 - constants
            " AND NOT EXISTS (SELECT 1 FROM import_entry e WHERE e.ref = r.id AND e.video IS NOT NULL)",
            (key,),
        ).fetchall()

    def _next_link(self) -> tuple[sqlite3.Row, int] | None:
        with self._db.read() as conn:
            done = {
                row["key"][len(LINK_KEY) :]: row["value"]
                for row in conn.execute("SELECT key, value FROM setting WHERE key LIKE ?", (LINK_KEY + "%",))
            }
            waiting: list[tuple[int, sqlite3.Row]] = []
            for record in conn.execute(
                "SELECT i.* FROM import i LEFT JOIN playlist p ON p.id = i.playlist"
                " WHERE i.source = 'youtube' AND i.url IS NOT NULL AND (i.playlist IS NULL OR p.deleted_at IS NULL)"
                " ORDER BY i.created_at"
            ).fetchall():
                mark = done.get(record["id"], "")
                if mark == "read":
                    continue
                tries, _, due = mark.partition("@")
                if (due and float(due) > self.clock()) or not self._lacking(conn, record):
                    continue
                waiting.append((int(tries or 0), record))
        if not waiting:
            return None
        tried_before, record = min(waiting, key=lambda w: w[0])
        return record, tried_before

    def _from_one_link(self) -> None:
        if self._resting_for() > 0:
            return
        found = self._next_link()
        if found is None:
            return
        record, tried = found
        try:
            playlist = self.read(record["url"])
        except PlaylistError as error:
            wait = min(FIRST_WAIT_S * 2 ** min(tried, 30), LONGEST_WAIT_S)
            mark = "read" if error.code in _FINAL else f"{tried + 1}@{self.clock() + wait}"
            log.info("the playlist of import %s could not be read again (%s)", record["id"], error.code)
            playlist = None
        else:
            mark = "read"
        with self._db.tx() as conn:
            if playlist is not None:
                self._attach(conn, record, playlist)
            conn.execute("INSERT OR REPLACE INTO setting (key, value) VALUES (?, ?)", (LINK_KEY + record["id"], mark))

    def _attach(self, conn: sqlite3.Connection, record: sqlite3.Row, playlist: Playlist) -> None:
        songs = self._lacking(conn, record)
        tracks = [t for t in playlist.tracks if t.video_id]
        attached = 0
        for song in songs:
            video = _video_for(song, tracks)
            if video is not None and refs.remember_video(conn, song["id"], video):
                attached += 1
                self._retry(conn, song["id"], (GIVE_UP["not_found"], GIVE_UP["gone_in_playlist"]))
        log.info("import %s: %d of %d songs without a video got one from the playlist's link", record["id"], attached, len(songs))


def _title_of(title: str) -> str:
    return refs.norm_key("x", title)


def _video_for(song: sqlite3.Row, tracks: list[Track]) -> str | None:
    """The video of the one track that is this song, or `None` when none is, or when two different videos could be. By artist and title first; then,
    for a song filed under another name than the playlist is read with today (a channel, before N-26), by title with a length that agrees."""
    length = song["duration_ms"]

    def near(track: Track) -> bool:
        return length is None or track.duration_s is None or abs(length - track.duration_s * 1000) <= refs.DURATION_TOLERANCE_MS

    named = {
        t.video_id
        for t in tracks
        if near(t) and any(a and refs.norm_key(a, t.title) == song["norm_key"] for a in (t.artist, t.uploader))
    }
    if not named and length is not None:
        title = _title_of(song["title"])
        named = {t.video_id for t in tracks if t.duration_s is not None and near(t) and _title_of(t.title) == title}
    return named.pop() if len(named) == 1 else None
