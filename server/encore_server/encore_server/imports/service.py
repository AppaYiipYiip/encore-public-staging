"""Imports (docs/tasks P2-04): a pasted link or a file of songs becomes a playlist of song refs in the time it takes to read the list.

The request does only what is quick: read the list, give every song a ref (the video the source named is attached when it *is* the song),
make the playlist, remember the import. Finding each song's upload (`match`, priority 3) and keeping a copy (`keep`, priority 4) are
background work, fair-shared with everybody else's. The counts a person sees come from the `import` rows and nowhere else.
"""

from __future__ import annotations

import importlib.util
import logging
import sqlite3
from collections.abc import Callable
from typing import Any, Protocol

from .. import library, refs
from ..artist_basis import UNKNOWN
from ..db import Database
from ..errors import ApiError
from ..ids import is_id, new_id, now_ms
from ..keeper.triggers import want_kept
from ..live import Hub
from ..notifications import Notifications
from ..scheduler import Retry, Scheduler, WorkItem
from ..sources.youtube.errors import DownloadError
from ..sources.youtube.source import Wanted, wanted_from_ref
from ..textnorm import UNKNOWN_ARTIST
from .readers import Playlist, PlaylistError, Track, read_playlist, ytdlp_reader, ytmusic_reader

log = logging.getLogger("encore_server.imports")

#: A file of songs the app parsed is cut here (a person's whole history can be long; the link readers have their own limit).
MAX_SONGS = 10_000
_SOURCES = ("youtube", "spotify", "file")
#: What a phone shows of an import (the `import.progress` event's own fields): what is compared to know whether there is anything to say.
PROGRESS_KEYS = ("state", "total", "matched", "unmatched", "pending", "kept")
#: An import is followed for this long after it was made (a day: the app's own word for 'recent'); older ones are history.
FOLLOW_MS = 24 * 3_600_000
_REST = {"blocked": 900.0, "timeout": 300.0, "slow": 300.0, "search_failed": 300.0}


def counts_of(conn: sqlite3.Connection, import_id: str) -> dict[str, int]:
    """What an import's songs add up to, counted from its entries: `total`, `matched`, `unmatched`, `pending` and `kept` (songs with a copy on the music
    server). The ONE place that counts them: a person's import record reads it while the import has its entries, and the purge of an old import
    (`tombstone_purge`) stores the same numbers before it removes them."""
    counts = {
        r["state"]: r["n"]
        for r in conn.execute("SELECT state, COUNT(*) AS n FROM import_entry WHERE import = ? GROUP BY state", (import_id,))
    }
    kept = conn.execute(
        "SELECT COUNT(*) FROM import_entry e WHERE e.import = ? AND EXISTS"
        " (SELECT 1 FROM song_file f WHERE f.ref = e.ref AND f.navidrome_song_id IS NOT NULL)",
        (import_id,),
    ).fetchone()[0]
    return {
        "total": sum(counts.values()),
        "matched": counts.get("matched", 0),
        "unmatched": counts.get("not_found", 0),
        "pending": counts.get("pending", 0),
        "kept": int(kept),
    }


class Finder(Protocol):
    def find(self, wanted: Wanted) -> str | None: ...

    def resting_for(self) -> float: ...


def _song_of(track: Track) -> dict[str, Any]:
    """A track the readers found, described the way `refs.resolve` wants it. **The video the playlist points at is attached to the song, whatever
    kind of upload it is** (P1-05: "imported playlists play the same video they came with"): the song plays from it at once, no job is queued to
    look for it, and nothing is searched at YouTube at import. Until 6 Nov 2026 only YouTube's own "Topic" audio was attached; any other video
    was kept aside and the server SEARCHED for a better upload first (a 288-song playlist made about 50 background look-ups in five minutes, and a
    tap on a song not yet matched searched at tap time). Looking for a better upload is a separate matter, done only when a song is kept."""
    return {
        "title": track.title,
        # A song nobody names (an official video with an empty credit, a Spotify track with no artist) is kept under the placeholder the keeper's folders
        # already use, and plays from its own video: a ref needs an artist, and one such song must not refuse the whole import ("A song needs a title and
        # an artist"). The reader still says `artist_basis = "unknown"`; N-26 slice 2 keeps that fact on the ref.
        "artists": list(track.artists) or ([track.artist] if track.artist else [UNKNOWN_ARTIST]),
        "album": track.album,
        "durationMs": track.duration_s * 1000 if track.duration_s else None,
        "videoId": track.video_id,
        # A fallback picture, kept apart from the real cover so that the cover finder still looks for one (P1-26).
        "thumbnailUrl": track.thumbnail,
    }


def _facts_of(track: Track) -> dict[str, str | None]:
    """How the reader decided the artist of [track] and who uploaded its video, as the keyword arguments of `refs.resolve` (N-26 slice 2). A song nobody
    names is filed under the placeholder, so its basis is `unknown` whatever the reader said: the fact must agree with the artist the ref gets."""
    named = bool(track.artists or track.artist)
    return {"artist_basis": track.artist_basis if named else UNKNOWN, "uploader": track.uploader}


def default_reader() -> Callable[[str], Playlist]:
    """Reads playlist links the way this machine can: YouTube Music's own interface when `ytmusicapi` is installed, `yt-dlp` as the fallback."""
    ytmusic = ytmusic_reader() if importlib.util.find_spec("ytmusicapi") is not None else None
    ytdlp = ytdlp_reader() if importlib.util.find_spec("yt_dlp") is not None else None
    if ytmusic is None and ytdlp is None:
        log.warning("neither ytmusicapi nor yt-dlp is installed: YouTube playlist links cannot be read")

    def read(url: str) -> Playlist:
        return read_playlist(url, ytmusic=ytmusic, ytdlp=ytdlp)

    return read


def _picture(body: dict[str, Any]) -> str | None:
    """A file import may name a picture for its playlist (an https address on a host the readers allow)."""
    from .readers import _cover_ok

    return _cover_ok(body.get("cover"))


class ImportService:
    def __init__(
        self,
        db: Database,
        hub: Hub,
        finder: Finder | None,
        *,
        read: Callable[[str], Playlist] | None = None,
        notifications: Notifications | None = None,
    ) -> None:
        self._db = db
        self._hub = hub
        self._notifications = notifications
        self._scheduler: Scheduler | None = None
        self._finder = finder
        self._read = read if read is not None else default_reader()
        #: What each person's phones were last TOLD of each import (`import.progress`, by anybody: the matching, Stop, the watch of stored songs): the watch pushes only what differs.
        self._shown: dict[tuple[str, str], tuple[Any, ...]] = {}

    def read_link(self, url: str) -> Playlist:
        return self._read(url)

    def use(self, scheduler: Scheduler | None) -> None:
        """The scheduler that runs this service's matching (made after the service, because it needs the service's handler)."""
        self._scheduler = scheduler

    # ------------------------------------------------------------------ the request

    def create(self, person: str, body: dict[str, Any]) -> dict[str, Any]:
        import_id = body.get("id")
        if import_id is not None and not is_id(import_id, "im"):
            raise ApiError("validation", "An import id looks like im_ followed by 26 characters.")
        liked = body.get("liked") is True
        playlist_id = None if liked else body.get("playlistId") or new_id("pl")
        if playlist_id is not None and not is_id(playlist_id, "pl"):
            raise ApiError("validation", "A playlist id looks like pl_ followed by 26 characters.")
        if import_id is not None:
            with self._db.read() as conn:
                again = self._record(conn, person, str(import_id))
            if again is not None:
                return {"import": again, "playlistId": again["playlistId"]}

        source, url, name, songs, extra, truncated, cover, facts = self._what(body)
        import_id = import_id or new_id("im")
        with self._db.tx() as conn:
            made = self._made(conn, songs, facts)
            now = now_ms()
            if liked:
                # Every song is liked and no playlist is made; the first of the list is the newest like, so Liked Songs reads the way the list did.
                for position, ref in enumerate(made):
                    library.set_item(conn, person, "like", ref["id"], at=now - position * 1000)
            else:
                assert playlist_id is not None
                library.create_playlist(conn, person, playlist_id, name, cover)
                for start in range(0, len(made), library.MAX_ENTRIES_PER_CALL):
                    chunk = made[start : start + library.MAX_ENTRIES_PER_CALL]
                    library.add_entries(conn, person, playlist_id, [{"ref": r["id"]} for r in chunk])
            conn.execute(
                "INSERT INTO import (id, person, source, url, name, playlist, truncated, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (import_id, person, source, url, name, playlist_id, 1 if truncated else 0, now, now),
            )
            for position, (ref, raw) in enumerate(zip(made, extra, strict=True)):
                state = self._first_state(ref)
                conn.execute(
                    "INSERT INTO import_entry (import, position, ref, state, video) VALUES (?,?,?,?,?)",
                    (import_id, position, ref["id"], state, raw),
                )
            pending = [
                row["ref"]
                for row in conn.execute(
                    "SELECT DISTINCT ref FROM import_entry WHERE import = ? AND state = 'pending'", (import_id,)
                )
            ]
            for ref_id in pending:
                if self._scheduler is not None and self._finder is not None:
                    self._scheduler.submit("match", ref_id, person, conn=conn)
            if self._finder is None:
                conn.execute("UPDATE import_entry SET state = 'not_found' WHERE import = ? AND state = 'pending'", (import_id,))
            want_kept(self._scheduler, conn, person, [r["id"] for r in made])
            self._settle(conn, str(import_id))
            record = self._record(conn, person, str(import_id))
            playlist = (
                None
                if playlist_id is None
                else library.playlist_json(
                    conn,
                    conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone(),
                    person,
                    with_entries=True,
                )
            )
            cursor = library.latest_cursor(conn, person)
        self._hub.publish(person, {"type": "library.changed", "cursor": str(cursor)})
        return {"import": record, "playlistId": playlist_id, "playlist": playlist, "refs": made, "cursor": str(cursor)}

    @staticmethod
    def _made(conn: sqlite3.Connection, songs: list[dict[str, Any]], facts: list[dict[str, str | None]]) -> list[dict[str, Any]]:
        """Each song's ref, the person's own library first (REQ-IMP-03): a song the music server already has a file of IS that song, however far
        the list's length is from the file's, so it must not become a second ref that YouTube is then asked about and that can only fail. The
        list still describes the song for everything else (its video, album, picture): the library's own title, artist and length are only
        what finds it."""
        made: list[dict[str, Any]] = []
        for song, fact in zip(songs, facts, strict=True):
            copy = refs.library_copy(conn, refs.parse_item(song))
            if copy is not None:
                known = refs.get_ref(conn, copy["id"])
                song = {**song, "title": known["title"], "artists": known["artists"], "durationMs": known["durationMs"]}
            made.append(refs.resolve(conn, song, **fact))
        return made

    def _what(
        self, body: dict[str, Any]
    ) -> tuple[str, str | None, str, list[dict[str, Any]], list[str | None], bool, str | None, list[dict[str, str | None]]]:
        """(source, url, name, the songs, each song's own video if any, cut, the picture the source gave the list, each song's facts: how its artist was
        decided and who uploaded its video, for `refs.resolve`). **Only a link has facts**: the importer read the title. A list of songs a phone sends
        (a file import) has none: it is a client's description, and a client cannot mark itself."""
        url = body.get("url")
        songs = body.get("songs")
        if isinstance(url, str) and url.strip():
            try:
                playlist = self._read(url.strip())
            except PlaylistError as error:
                code = {"unreachable": "source_unreachable", "not_found": "not_found"}.get(error.code, "validation")
                raise ApiError(code, error.message, details={"reason": error.code}) from error
            name = str(body.get("name") or playlist.name).strip() or playlist.name
            return (
                playlist.source,
                url.strip(),
                name,
                [_song_of(t) for t in playlist.tracks],
                [t.video_id for t in playlist.tracks],
                playlist.truncated,
                playlist.cover_url,
                [_facts_of(t) for t in playlist.tracks],
            )
        if isinstance(songs, list) and songs:
            name = str(body.get("name") or "").strip()
            if not name:
                raise ApiError("validation", "A playlist needs a name.")
            source = body.get("source") if body.get("source") in _SOURCES else "file"
            parsed = [refs.parse_item(s) for s in songs[:MAX_SONGS]]
            described = [
                {
                    "title": p["title"],
                    "artists": p["artists"],
                    "album": p["album"],
                    "albumArtist": p["album_artist"],
                    "year": p["year"],
                    "durationMs": p["duration_ms"],
                    "isrc": p["isrc"],
                    "videoId": p["ytm_video_id"],
                    "coverUrl": p["cover_url"],
                }
                for p in parsed
            ]
            return (
                str(source),
                None,
                name,
                described,
                [None] * len(described),
                len(songs) > MAX_SONGS,
                _picture(body),
                [{} for _ in described],
            )
        raise ApiError("validation", "Send a link (url) or a list of songs (name and songs).")

    @staticmethod
    def _first_state(ref: dict[str, Any]) -> str:
        """A song that already has a copy, or an upload to play it from, needs no matching."""
        return "matched" if ref.get("videoId") or (ref.get("file") or {}).get("navidromeSongId") else "pending"

    # ------------------------------------------------------------------ looking at it

    def get(self, person: str, import_id: str) -> dict[str, Any]:
        with self._db.read() as conn:
            record = self._record(conn, person, import_id)
        if record is None:
            raise ApiError("not_found", "That import does not exist (any more).")
        return record

    def listing(self, person: str) -> list[dict[str, Any]]:
        with self._db.read() as conn:
            ids = [
                r["id"]
                for r in conn.execute("SELECT id FROM import WHERE person = ? ORDER BY created_at DESC LIMIT 50", (person,))
            ]
            return [r for r in (self._record(conn, person, i) for i in ids) if r is not None]

    def following(self, person: str, *, now: int | None = None) -> list[dict[str, Any]]:
        """The imports of this person that can still change under the phone's eyes: made in the last [FOLLOW_MS], their songs not purged, and running, or
        with a matched song that no copy is kept of yet, or with numbers the phone was not told yet. (An import whose last songs the keeper gave up on stays here for
        the day: a recount costs a few small queries and happens only when the feed of file changes moved.)"""
        since = (now_ms() if now is None else now) - FOLLOW_MS
        with self._db.read() as conn:
            ids = [
                r["id"]
                for r in conn.execute(
                    "SELECT id FROM import WHERE person = ? AND created_at >= ? AND entries_purged_at IS NULL ORDER BY created_at DESC LIMIT 50",
                    (person, since),
                )
            ]
            records = [r for r in (self._record(conn, person, i) for i in ids) if r is not None]
        return [r for r in records if r["state"] == "running" or r["kept"] < r["matched"] or self._owes(person, r)]

    def _owes(self, person: str, record: dict[str, Any]) -> bool:
        """An import that is over, but whose last numbers the phone was not told yet (the last song was stored a moment ago): once more, then it is no longer followed."""
        shown = self._shown.get((person, record["id"]))
        return shown is not None and shown != tuple(record[key] for key in PROGRESS_KEYS)

    def entries(self, person: str, import_id: str) -> list[dict[str, Any]]:
        """Each song of the import and where it stands (the app's "Not found" rows and its "Find it" search come from here)."""
        with self._db.read() as conn:
            if self._record(conn, person, import_id) is None:
                raise ApiError("not_found", "That import does not exist (any more).")
            return [
                {"position": r["position"], "ref": r["ref"], "state": r["state"]}
                for r in conn.execute(
                    "SELECT position, ref, state FROM import_entry WHERE import = ? ORDER BY position", (import_id,)
                )
            ]

    @staticmethod
    def _record(conn: sqlite3.Connection, person: str, import_id: str) -> dict[str, Any] | None:
        row = conn.execute("SELECT * FROM import WHERE id = ? AND person = ?", (import_id, person)).fetchone()
        if row is None:
            return None
        if row["entries_purged_at"] is not None:
            # An old import's songs were purged (`tombstone_purge`), after its counts were stored: the page shows counts, not songs.
            counts = {key: int(row[f"final_{key}"] or 0) for key in ("total", "matched", "unmatched", "pending", "kept")}
        else:
            counts = counts_of(conn, import_id)
        return {
            "id": row["id"],
            "source": row["source"],
            "name": row["name"],
            "state": row["state"],
            "playlistId": row["playlist"],
            **counts,
            "truncated": bool(row["truncated"]),
            "createdAt": row["created_at"],
        }

    # ------------------------------------------------------------------ Stop

    def stop(self, person: str, import_id: str) -> dict[str, Any]:
        with self._db.tx() as conn:
            row = conn.execute("SELECT state FROM import WHERE id = ? AND person = ?", (import_id, person)).fetchone()
            if row is None:
                raise ApiError("not_found", "That import does not exist (any more).")
            refs_of = [r["ref"] for r in conn.execute("SELECT DISTINCT ref FROM import_entry WHERE import = ?", (import_id,))]
            if row["state"] == "running":
                conn.execute("UPDATE import SET state = 'stopped', updated_at = ? WHERE id = ?", (now_ms(), import_id))
        if self._scheduler is not None:
            self._scheduler.cancel_refs(person, refs_of, kinds=("match", "keep"))
        record = self.get(person, import_id)
        self._publish(person, record)
        return record

    # ------------------------------------------------------------------ the background work

    def match(self, item: WorkItem) -> None:
        """Finds the upload of one song for everybody who imported it. The song stays playable by name whatever this finds."""
        if self._finder is None:
            return
        resting = self._finder.resting_for()
        if resting > 0:
            raise Retry("YouTube is being given a rest", after_s=resting)
        with self._db.read() as conn:
            ref = refs.get_ref(conn, item.ref)
            rows = conn.execute(
                "SELECT e.import AS import, e.position AS position, e.video AS video FROM import_entry e JOIN import i ON i.id = e.import"
                " WHERE e.ref = ? AND e.state = 'pending' AND i.state = 'running'",
                (item.ref,),
            ).fetchall()
        if not rows:
            return
        video = ref.get("videoId")
        if video is None and not (ref.get("file") or {}).get("navidromeSongId"):
            # The playlist's own video comes before a search by name.
            video = next((r["video"] for r in rows if r["video"]), None)
            if video is not None:
                with self._db.tx() as conn:
                    refs.remember_video(conn, item.ref, str(video))
        if video is None and not (ref.get("file") or {}).get("navidromeSongId"):
            try:
                video = self._finder.find(wanted_from_ref(ref))
            except DownloadError as error:
                if error.code in _REST:
                    raise Retry(
                        f"YouTube is not answering ({error.code})", after_s=max(_REST[error.code], self._finder.resting_for())
                    ) from error
                video = None
        found = video is not None or bool((ref.get("file") or {}).get("navidromeSongId"))
        persons: dict[str, str] = {}
        with self._db.tx() as conn:
            for row in rows:
                conn.execute(
                    "UPDATE import_entry SET state = ? WHERE import = ? AND position = ? AND state = 'pending'",
                    ("matched" if found else "not_found", row["import"], row["position"]),
                )
                persons[row["import"]] = conn.execute("SELECT person FROM import WHERE id = ?", (row["import"],)).fetchone()[
                    "person"
                ]
            for import_id in persons:
                self._settle(conn, import_id)
        for import_id, person in persons.items():
            record = self.get(person, import_id)
            self._publish(person, record)
            if record["state"] == "done":
                self._announce(person, record)

    def _announce(self, person: str, record: dict[str, Any]) -> None:
        """An import that finished in the background is told in the bell, once. (One that was done at once was watched, and says nothing.)"""
        if self._notifications is None:
            return
        self._notifications.tell(
            person,
            "import_done",
            "Your import is ready",
            body=f"{record['name']}: {record['matched']} of {record['total']} songs",
            route="/settings/import",
            dedupe=f"import:{record['id']}",
        )

    @staticmethod
    def _settle(conn: sqlite3.Connection, import_id: str) -> None:
        """An import is done when no song of it waits to be matched."""
        waiting = conn.execute(
            "SELECT 1 FROM import_entry WHERE import = ? AND state = 'pending' LIMIT 1", (import_id,)
        ).fetchone()
        if waiting is None:
            conn.execute(
                "UPDATE import SET state = 'done', updated_at = ? WHERE id = ? AND state = 'running'", (now_ms(), import_id)
            )

    def publish_if_changed(self, person: str, record: dict[str, Any]) -> bool:
        """Tells the person's devices this import's numbers when they are not what they were last told (or were never told: a server that restarted in the middle of an
        import). `True` when it did. Safe to call as often as the caller likes: an import that did not change says nothing."""
        shown = tuple(record[key] for key in PROGRESS_KEYS)
        if self._shown.get((person, record["id"])) == shown:
            return False
        self._publish(person, record)
        return True

    def _publish(self, person: str, record: dict[str, Any]) -> None:
        self._shown[(person, record["id"])] = tuple(record[key] for key in PROGRESS_KEYS)
        self._hub.publish(
            person,
            {
                "type": "import.progress",
                "importId": record["id"],
                "state": record["state"],
                **{k: record[k] for k in ("total", "matched", "unmatched", "pending", "kept")},
            },
        )
