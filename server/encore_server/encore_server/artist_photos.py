"""One photo per artist, settled once by the server, kept, and sent to the phones with the artists.

Before this the app looked an artist's photo up when its page or search row was opened: a catalogue search and then the picture from another
site, so the artist's first letter stood there while it did.

**Who the artist is** is proved by the artist's own songs, as for [artist_finder]: a catalogue recording of that song credited to that name.
Unlike there, **every** song asked about has to agree: when the catalogue lists two artists of this very name for them, there is no telling
which face is right, and the artist is settled with **no photo**. A credit that only starts with the name ("X & The Band") counts only when
no song is credited to the name itself.

**Settled or not.** `none` is a fact ("no photo"). Songs that prove nobody are `unproven`: nothing is said to the phones, which keep their
own look-up. Anything that only means "not now" (the catalogue could not be asked, no song of the artist is known yet, the picture did not
download) leaves the artist unsettled and it is asked again. `none` and `unproven` are looked at again after a month, and at once when
these rules change.

**The picture** is kept as a file under the server's data folder, never in the Host's music folders, and served through the cover route under its
own id (`ap_<hash>`), so a phone caches it like a cover and a changed picture gets a new id. A lost file (a restored backup) is fetched again.

**Pace.** A worker of its own at the catalogue's *background* turns (a person waiting goes first), with a pause between look-ups.
"""

from __future__ import annotations

import hashlib
import io
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

from PIL import Image

from .artist_basis import is_performer
from .artist_finder import LEADER_SONGS, SONGS_PER_ARTIST, _is_picture, _key, _own_songs, pick_artist_picture
from .db import Database
from .deezer import LookupUnavailable, search_tracks
from .ids import now_ms
from .keeper.covers import fetch_cover
from .textnorm import is_unknown_artist, title_key

log = logging.getLogger("encore_server.artist_photos")

PREFIX = "ap_"
#: The matching rules an answer was decided by: an answer of older rules is asked about again.
RULES = "photo-1"
_HOUR_MS = 3600 * 1000
#: How long an unsettled artist is left alone before it is asked about again.
WAITING_AFTER_MS = 6 * _HOUR_MS
#: How long a settled "no photo", or songs that proved nobody, stand.
NONE_AFTER_MS = 30 * 24 * _HOUR_MS
#: The most entries one answer of [changes] carries.
PAGE = 500


class Music(Protocol):
    def artists(self) -> list[tuple[str, str]] | None: ...


Search = Callable[[str, str], list[dict[str, Any]]]


@dataclass
class PhotoReport:
    asked: int = 0
    #: There are more artists due than this pass took.
    more: bool = False
    #: The catalogue or the music server could not be asked.
    unavailable: bool = False


def _same_name_ids(hits: list[dict[str, Any]], artist: str, title: str) -> set[str]:
    """The catalogue artists of exactly this name that the catalogue lists this song under: two of them are namesakes."""
    want_title, want_artist = title_key(title), _key(artist)
    found: set[str] = set()
    for hit in hits:
        credited = hit.get("artist")
        if (
            isinstance(credited, dict)
            and title_key(str(hit.get("title", ""))) == want_title
            and _key(str(credited.get("name", ""))) == want_artist
            and credited.get("id")
        ):
            found.add(str(credited["id"]))
    return found


def _told(state: str) -> str:
    """What the phones are told of a state: `unproven` is to them as unsettled."""
    return "waiting" if state == "unproven" else state


class ArtistPhotos:
    def __init__(
        self,
        db: Database,
        music: Music,
        folder: Path,
        *,
        search: Search | None = None,
        fetch: Callable[[str | None], bytes | None] = fetch_cover,
        pause_s: float = 1.0,
        stop: threading.Event | None = None,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._db = db
        self._music = music
        self._folder = folder
        self._search: Search = search if search is not None else search_tracks
        self._fetch = fetch
        self._pause = pause_s
        self.stop = stop or threading.Event()
        self._clock = clock
        #: Artists the catalogue could not be asked about: they wait behind everybody else, so that one name it always fails on holds up nobody.
        self._failed: set[str] = set()
        #: Kept photos whose lost file could not be fetched again, and when to try.
        self._later: dict[str, int] = {}

    # ------------------------------------------------------------------ settling

    def run_once(self, limit: int = 50) -> PhotoReport:
        report = PhotoReport()
        listed = self._music.artists()
        if listed is None:
            report.unavailable = True
            return report
        due = self._due(listed)
        for index, (artist_id, name) in enumerate(due):
            if index >= limit or self.stop.is_set():
                report.more = True
                break
            try:
                self._settle(artist_id, name)
            except LookupUnavailable as error:
                log.info("the catalogue could not be asked (%s); the artist photos wait", error)
                self._failed.add(artist_id)  # nothing is written: what was due stays due
                report.unavailable = True
                break
            self._failed.discard(artist_id)
            report.asked += 1
        return report

    def _due(self, listed: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Never asked first, then the longest ago."""
        now = self._clock()
        with self._db.read() as conn:
            rows = {row["artist_id"]: row for row in conn.execute("SELECT * FROM artist_photo").fetchall()}
        due: list[tuple[int, str, str]] = []
        for artist_id, name in listed:
            if is_unknown_artist(name):
                continue
            row = rows.get(artist_id)
            if row is None:
                due.append((0, artist_id, name))
            elif row["name"] != name or row["rules"] != RULES:
                due.append((row["tried_at"], artist_id, name))
            elif row["state"] == "waiting":
                if now - row["tried_at"] >= WAITING_AFTER_MS:
                    due.append((row["tried_at"], artist_id, name))
            elif row["state"] in ("none", "unproven"):
                if now - row["tried_at"] >= NONE_AFTER_MS:
                    due.append((row["tried_at"], artist_id, name))
            elif not (self._folder / str(row["photo_id"])).is_file() and now >= self._later.get(artist_id, 0):
                due.append((row["tried_at"], artist_id, name))
        due.sort(key=lambda item: (item[1] in self._failed, item[0]))
        return [(artist_id, name) for _, artist_id, name in due]

    def _settle(self, artist_id: str, name: str) -> None:
        with self._db.read() as conn:
            rows = _own_songs(conn, name)
        if not rows:
            self._remember(artist_id, name, "waiting")  # no song of theirs is known yet: nothing to prove it with
            return
        songs: list[tuple[str, int | None]] = []
        seen: set[str] = set()
        for row in rows:
            title = str(row["title"])
            # A channel's "song" is a whole video title and its name is nobody's (N-26).
            if is_performer(row["basis"]) and title_key(title) not in seen and len(songs) < SONGS_PER_ARTIST:
                seen.add(title_key(title))
                songs.append((title, row["duration_ms"]))
        proof = self._prove(name, songs)
        if proof is None:
            return  # the server is stopping: nothing half asked is written
        state, url = proof
        if url is None:
            self._remember(artist_id, name, state)
            return
        data = self._fetch(url)
        if data is None or not _is_picture(data):
            self._not_kept(artist_id, name)
            return
        photo_id = PREFIX + hashlib.sha256(data).hexdigest()[:24]
        try:
            self._folder.mkdir(parents=True, exist_ok=True)
            aside = self._folder / (photo_id + ".part")
            aside.write_bytes(data)
            os.replace(aside, self._folder / photo_id)
        except OSError as error:
            log.warning("an artist photo could not be written: %s", type(error).__name__)
            self._not_kept(artist_id, name)
            return
        self._remember(artist_id, name, "photo", photo_id)

    def _not_kept(self, artist_id: str, name: str) -> None:
        """The proved picture could not be had. A photo the phones already have is not taken from them for that."""
        with self._db.read() as conn:
            old = conn.execute("SELECT name, state, rules FROM artist_photo WHERE artist_id = ?", (artist_id,)).fetchone()
        if old is not None and (old["name"], old["state"], old["rules"]) == (name, "photo", RULES):
            self._later[artist_id] = self._clock() + WAITING_AFTER_MS
            return
        self._remember(artist_id, name, "waiting")

    def _prove(self, name: str, songs: list[tuple[str, int | None]]) -> tuple[str, str | None] | None:
        """What the songs say of [name]: `("photo", address)`, `("none", None)`, `("unproven", None)`, or `None` when told to stop."""
        named: set[str] = set()  # catalogue artists of exactly this name
        urls: dict[str, str] = {}  # by catalogue artist: those a song proves
        led: dict[str, int] = {}  # a group named after its leader needs [LEADER_SONGS] songs
        for index, (title, duration_ms) in enumerate(songs):
            if index:
                self.stop.wait(self._pause)
            if self.stop.is_set():
                return None
            hits = self._search(name, title)
            named |= _same_name_ids(hits, name, title)
            found = pick_artist_picture(hits, artist=name, title=title, duration_ms=duration_ms)
            if found is None:
                continue
            if found.leader:
                led[found.url] = led.get(found.url, 0) + 1
            else:
                urls[found.source_id] = found.url
        self.stop.wait(self._pause)
        if named:
            # The name itself is listed: only that artist's picture will do, and two of the name cannot be told apart.
            url = urls.get(next(iter(named))) if len(named) == 1 else None
            return ("photo", url) if url else ("none", None)
        proved = list(urls.values()) or [url for url, count in led.items() if count >= LEADER_SONGS]
        if len(proved) == 1:
            return "photo", proved[0]
        return ("none" if proved else "unproven"), None

    def _remember(self, artist_id: str, name: str, state: str, photo_id: str | None = None) -> None:
        now = self._clock()
        with self._db.tx() as conn:
            old = conn.execute("SELECT state, photo_id, rev FROM artist_photo WHERE artist_id = ?", (artist_id,)).fetchone()
            rev = old["rev"] if old else 0
            # A phone hears of a change of what it shows; "asked again, same answer" is none, and so is a first "nothing to tell".
            before = (_told(old["state"]), old["photo_id"]) if old else ("waiting", None)
            if before != (_told(state), photo_id):
                rev = conn.execute("SELECT COALESCE(MAX(rev), 0) + 1 FROM artist_photo").fetchone()[0]
            conn.execute(
                "INSERT INTO artist_photo (artist_id, name, state, photo_id, rules, tried_at, rev) VALUES (?, ?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(artist_id) DO UPDATE SET name = excluded.name, state = excluded.state, photo_id = excluded.photo_id,"
                " rules = excluded.rules, tried_at = excluded.tried_at, rev = excluded.rev",
                (artist_id, name, state, photo_id, RULES, now, rev),
            )

    # ------------------------------------------------------------------ telling and serving

    def changes(self, since: int) -> dict[str, Any]:
        """What changed after [since], oldest first. `reset`: the phone's cursor is ahead of this database (a restored backup): it starts over."""
        with self._db.read() as conn:
            top = conn.execute("SELECT COALESCE(MAX(rev), 0) FROM artist_photo").fetchone()[0]
            if since > top:
                return {"items": [], "cursor": 0, "more": True, "reset": True}
            rows = conn.execute(
                "SELECT artist_id, state, photo_id, rev FROM artist_photo WHERE rev > ? ORDER BY rev LIMIT ?", (since, PAGE + 1)
            ).fetchall()
        page = rows[:PAGE]
        return {
            "items": [{"artistId": row["artist_id"], "state": _told(row["state"]), "photo": row["photo_id"]} for row in page],
            "cursor": page[-1]["rev"] if page else since,
            "more": len(rows) > PAGE,
            "reset": False,
        }

    def picture(self, photo_id: str, size: int | None) -> tuple[bytes, str] | None:
        """The kept picture, no larger than [size] pixels a side, or `None` when this server does not hold it."""
        try:
            data = (self._folder / photo_id).read_bytes()
        except OSError:
            return None
        kind = "image/png" if data.startswith(b"\x89PNG") else "image/jpeg"
        if size is None:
            return data, kind
        try:
            with Image.open(io.BytesIO(data), formats=("JPEG", "PNG")) as image:
                if max(image.size) <= size:
                    return data, kind
                small = image.convert("RGB")
                small.thumbnail((size, size), Image.Resampling.LANCZOS)
                out = io.BytesIO()
                small.save(out, "JPEG", quality=85)
        except (OSError, ValueError, Image.DecompressionBombError):
            return None
        return out.getvalue(), "image/jpeg"


class ArtistPhotoWorker:
    """Settles the artists in the background while there are any due."""

    def __init__(self, photos: ArtistPhotos, *, first_s: float = 60.0, busy_s: float = 2.0, idle_s: float = 600.0) -> None:
        self._photos = photos
        self._first = first_s
        self._busy = busy_s
        self._idle = idle_s
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="artist-photos", daemon=True)
        self._thread.start()

    def ask_to_stop(self) -> None:
        self._photos.stop.set()

    def stop(self, timeout: float = 5.0) -> None:
        """Ends the loop and waits for it: it asks the catalogue and writes the database, which are closed after."""
        self.ask_to_stop()
        if self._thread is not None:
            self._thread.join(timeout)

    def _loop(self) -> None:
        wait = self._first
        while not self._photos.stop.wait(wait):
            try:
                report = self._photos.run_once()
            except Exception:  # noqa: BLE001 - a locked database is not the end of the worker
                log.exception("settling artist photos failed")
                wait = self._idle
                continue
            wait = self._busy if report.more and not report.unavailable else self._idle
