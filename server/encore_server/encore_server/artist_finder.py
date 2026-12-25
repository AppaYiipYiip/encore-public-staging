"""Pictures for the artists the music server found none for (N-15).

**Why they have none** (proved on a real server, audit B-123): the music server's only keyless source of an artist's picture is the catalogue's
search *by name*, and it takes the answer only when the catalogue's name is the same name. "Bob Marley" is listed there as "Bob Marley & The
Wailers", "Jay-Z" as "JAY Z", "Goo Goo Dolls" as "The Goo Goo Dolls", and a namesake with the very same spelling and no picture of its own
outranks the real artist. About one artist in ten has no picture, famous ones included, and the music server remembers that for good.

**What this does.** An artist is known by one of its own songs, not by its name: the catalogue is asked about a song the server holds ("Bob Marley",
"Could You Be Loved"), a hit counts only when its title is that song and its artist is the artist (or leads the credit: "Bob Marley & The
Wailers"; a band named after its leader, "The Nora Vale Experience", may be credited to "Nora Vale" alone, which counts only when two of its songs are as long as the leader's recordings, because a tribute act carries the same kind of name), and the picture of *that* artist is written as `artist.jpg` in the artist's own folder (the one the keeper keeps its albums in) inside the server's own `Encore/` folder, which is
the music server's second source of an artist picture. So a Host's own upload or picture file still wins, every player of the music server sees it, it
survives a rebuild of the music server's database, and no phone changes: the picture arrives as the artist's `coverArt` through the ordinary
pictures route. The Host's own music folders are never written to; an artist whose songs live there is left to the music server (not covered, see
docs/11 ADR-R46).

**Which artists.** Only those the music server lists with no `coverArt`: it leaves the field out only after every one of its own sources has answered
"none" (an artist it is still resolving carries an id), so the list is made of settled misses, not of pictures on their way.

**Pace.** Part of the hourly errands, at most 20 artists a pass, three songs at most per artist, a pause between look-ups; a miss is remembered for a
week (a miss of older matching rules is asked again at once), a failed attempt is retried at the next pass (its remembered address first, then the catalogue again if that address fails), and one that keeps failing less and less often, down to a few times a day, a written picture
is fetched again when its file is gone, and a catalogue that could not be asked ends the pass and is not remembered as a miss. A scan of the music server that is running (the cover finder,
which runs just before, asks for one whenever it found a picture) is waited for, up to a minute, so the pass is not lost for an hour (B-127).
"""

from __future__ import annotations

import logging
import os
import re
import sqlite3
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx

from .artist_basis import is_performer
from .db import Database
from .deezer import PLACEHOLDER_ARTIST_PICTURE, LookupUnavailable, search_tracks
from .ids import now_ms
from .keeper.covers import cover_url_ok, fetch_cover
from .keeper.keeper import KEPT_FOLDER
from .keeper.placement import artist_folder, inside
from .textnorm import artist_key, artist_parts, is_unknown_artist, title_key

log = logging.getLogger("encore_server.artist_finder")

#: How long an artist nothing was found for is left alone.
RETRY_AFTER_MS = 7 * 24 * 3600 * 1000
_HOUR_MS = 3600 * 1000
#: The longest wait after a failed download or write, however often it failed: a few tries a day.
FAILED_WAIT_CAP_H = 8
#: How far a catalogue recording's length (whole seconds) may be from the server's own file and still be that recording.
LENGTH_TOLERANCE_MS = 2000
#: How many different songs must be the leader's own recordings before a group gets the leader's picture.
LEADER_SONGS = 2
#: How many of an artist's own songs are tried before giving up on it.
SONGS_PER_ARTIST = 3
#: The picture's file name in the artist's folder: the first of the music server's own names for it (`artist.*`).
PICTURE_FILE = "artist.jpg"
#: What the music server takes for a picture file (its own `IsImageFile`): anything else named `artist.*` is not one.
IMAGE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".webp", ".gif"})

#: The matching rules a miss was decided by, kept in the row's `source`: a miss of older rules is asked about again, so better matching reaches an
#: existing server without waiting out the week.
RULES = "rules-2"

#: "Nora Vale Band", "The Nora Vale Experience": the last word says it is a group around a person.
_ENSEMBLE = re.compile(r"\s+(?:experience|band|trio|quartet|quintet|sextet|orchestra)$", re.IGNORECASE)
#: "Nora Vale and the Lanterns", "Nora Vale & His Orchestra".
_BACKING = re.compile(r"\s+(?:&|and)\s+(?:the|his|her)\s+.+$", re.IGNORECASE)

_JPEG = b"\xff\xd8\xff"
_PNG = b"\x89PNG\r\n\x1a\n"


class Music(Protocol):
    """What the finder asks of the music server."""

    def artists_without_picture(self) -> list[tuple[str, str]] | None: ...

    def scanning(self) -> bool | None: ...


@dataclass(frozen=True)
class LeaderPicture:
    """The picture of the person a group is named after: one song's worth of proof, not yet enough (see [LEADER_SONGS])."""

    url: str


class ArtistLookup(Protocol):
    def __call__(self, artist: str, title: str, album: str | None, duration_ms: int | None = None) -> str | LeaderPicture | None:
        """The address of the artist's picture, or `None` (no hit proves who the artist is). Raises [LookupUnavailable] when it could not be asked."""
        ...


@dataclass(frozen=True)
class ArtistPicture:
    url: str
    source_id: str
    #: The picture of the person the group is named after, not of the name itself.
    leader: bool = False


def _key(name: str) -> str:
    """A name as it is compared: its letters and digits in any alphabet (`textnorm.fold`), no case, no leading "the". A blank name is the empty key, which is
    never equal to anything (the caller refuses it); a name of only symbols (`!!!`) is itself (P2-25: before, every name outside ASCII was empty)."""
    folded = artist_key(name)
    return folded[4:] if folded.startswith("the ") else folded


def _leader(artist: str) -> str:
    """The person [artist] is a group around, as compared, or empty. Two words at least: what is left of "The Lantern Band" says nothing."""
    rest = _BACKING.sub("", artist)
    if rest == artist:
        rest = _ENSEMBLE.sub("", artist)
    key = _key(rest)
    return key if rest != artist and len(key.split()) >= 2 else ""


def _same_length(hit: dict[str, Any], duration_ms: int | None) -> bool:
    seconds = hit.get("duration")
    return duration_ms is not None and isinstance(seconds, int) and abs(seconds * 1000 - duration_ms) <= LENGTH_TOLERANCE_MS


def pick_artist_picture(
    hits: list[dict[str, Any]], *, artist: str, title: str, duration_ms: int | None = None
) -> ArtistPicture | None:
    """The picture of the artist who made the song [title], among the catalogue's [hits] for it; `None` when no hit proves it.

    A hit counts when its title is the song's, and its artist is [artist] (the same name), or [artist] is the lead name of its credit ("Bob Marley"
    in "Bob Marley & The Wailers"; the second name of a credit is somebody else's picture), or the credit is the person [artist] is named after
    (see [_leader]). The same name wins over a lead name and that over a leader, whatever the order.

    A leader needs more than the name: the recording must be as long as the server's own file [duration_ms] (a tribute act's is its own), and the
    catalogue must not list this song under [artist]'s own name (with or without a picture).
    A picture of nobody (the grey silhouette) is dropped before choosing, so a namesake with a real picture is found behind one without."""
    want_title, want_artist, leader = title_key(title), _key(artist), _leader(artist)
    if not want_title or not want_artist:
        return None
    best: tuple[int, ArtistPicture] | None = None
    own_name_listed = any(
        title_key(str(hit.get("title", ""))) == want_title
        and isinstance(hit.get("artist"), dict)
        and _key(str(hit["artist"].get("name", ""))) == want_artist
        for hit in hits
    )
    for hit in hits:
        credited = hit.get("artist")
        if not isinstance(credited, dict) or title_key(str(hit.get("title", ""))) != want_title:
            continue
        name = str(credited.get("name", ""))
        parts = artist_parts(name)
        if _key(name) == want_artist:
            rank = 2
        elif parts and _key(parts[0]) == want_artist:
            rank = 1
        elif leader and not own_name_listed and _key(name) == leader and _same_length(hit, duration_ms):
            rank = 0
        else:
            continue
        picture = credited.get("picture_xl") or credited.get("picture_big")
        if not isinstance(picture, str) or PLACEHOLDER_ARTIST_PICTURE in picture or not cover_url_ok(picture):
            continue
        if best is None or rank > best[0]:
            best = (rank, ArtistPicture(picture, str(credited.get("id", "")), leader=rank == 0))
    return best[1] if best else None


def deezer_artist_picture(
    artist: str, title: str, album: str | None, duration_ms: int | None = None, *, client: httpx.Client | None = None
) -> str | LeaderPicture | None:
    """The address of [artist]'s picture, known by its song [title]; `None` when the catalogue's answer does not prove who the artist is. Raises
    [LookupUnavailable] when the catalogue could not be asked."""
    found = pick_artist_picture(search_tracks(artist, title, client=client), artist=artist, title=title, duration_ms=duration_ms)
    if found is None:
        return None
    return LeaderPicture(found.url) if found.leader else found.url


@dataclass
class ArtistReport:
    looked: int = 0
    found: int = 0
    complete: bool = True


class ArtistFinder:
    def __init__(
        self,
        db: Database,
        music: Music,
        lookup: ArtistLookup | None = None,
        *,
        music_dir: Path | None,
        fetch: Callable[[str | None], bytes | None] = fetch_cover,
        after: Callable[[], object] | None = None,
        per_pass: int = 20,
        pause_s: float = 1.0,
        scan_wait_s: float = 60.0,
        scan_poll_s: float = 2.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], int] = now_ms,
    ) -> None:
        self._db = db
        self._music = music
        # Looked up when the finder is made, not when this module is loaded, so a test can put its own in (B27).
        self._lookup: ArtistLookup = lookup if lookup is not None else deezer_artist_picture
        self._root = music_dir
        self._fetch = fetch
        self._after = after
        self._per_pass = per_pass
        self._pause = pause_s
        self._scan_wait = scan_wait_s
        self._scan_poll = max(0.1, scan_poll_s)
        self._sleep = sleep
        self._clock = clock

    # ------------------------------------------------------------------ one pass

    def _music_server_settled(self) -> bool:
        """Whether the music server's pictures are settled: it says it is not scanning. A scan that is running is waited for, up to [scan_wait_s]: the
        cover finder runs just before this pass and asks for a scan whenever it found a picture, so without the wait the pass found "scanning" at
        every start after such a find and left every artist alone for an hour (B-127). A music server that cannot say is not waited for, and one
        that is still scanning after the wait (a very large library) is left alone until the next errand."""
        waited = 0.0
        while True:
            state = self._music.scanning()
            if state is False:
                return True
            if state is None or waited >= self._scan_wait:
                if state:
                    log.info("the music server is still scanning after %.0f s; the artist pass waits for the next errand", waited)
                return False
            self._sleep(self._scan_poll)
            waited += self._scan_poll

    def run_once(self) -> ArtistReport:
        report = ArtistReport()
        if self._root is None or not self._music_server_settled():
            return report  # no folder of the server's own to write to, or the music server is busy (or silent): its pictures are not settled
        listed = self._music.artists_without_picture()
        if listed is None:
            return report
        now = self._clock()
        due = self._due(listed, now)
        failures = self._failures()
        wrote = False
        for artist_id, name, source_url in due:
            if report.looked >= self._per_pass:
                report.complete = False
                break
            folder, songs = self._own_songs(name)
            if folder is None or self._has_picture_file(folder):
                continue  # nowhere the server may write, or a picture of the Host's own there: nothing is asked of the catalogue
            report.looked += 1
            url = source_url  # the address a failed attempt already had: tried again before the catalogue is asked
            tried_url = url
            remembered = url is not None
            if url is None:
                try:
                    url = self._ask(name, songs)
                except LookupUnavailable as error:
                    log.info("the catalogue could not be asked (%s); the pass stops, nothing is remembered", error)
                    report.looked -= 1
                    report.complete = False
                    break
            data = self._fetch(url) if url else None
            written = data is not None and self._write(folder, data)
            if not written and remembered and (data is None or not _is_picture(data)):
                # The remembered address did not give a picture. It is only a hint, not the catalogue's answer: ask the
                # catalogue again in this same pass, so an address that fails for good cannot keep the artist
                # from its picture for ever (every pass would fetch the dead address and never ask).
                try:
                    url = self._ask(name, songs)
                except LookupUnavailable as error:
                    log.info("the catalogue could not be asked (%s); the pass stops, nothing is remembered", error)
                    report.complete = False
                    break
            # outcome 'none' with an address means "the catalogue named a picture and it was not written", not "no picture exists".
            # Failures of one and the same address add up and space its retries out; a new address starts again.
            count = 0 if written or not url else 1 + (failures.get(artist_id, 0) if url == tried_url else 0)
            self._remember(artist_id, name, now, "found" if written else "none", url, count)
            self._sleep(self._pause)
            if written:
                wrote = True
                report.found += 1
                log.info("a picture for the artist %s was written into its folder", name)
        if wrote and self._after is not None:
            try:
                self._after()  # the music server learns of the new picture now, not at its next scan
            except Exception:  # noqa: BLE001 - it scans on its own schedule anyway
                log.info("could not ask the music server to scan", exc_info=True)
        return report

    def _due(self, listed: list[tuple[str, str]], now: int) -> list[tuple[str, str, str | None]]:
        """The listed artists to look for now, with the address already known for each, if any: those not asked about within the window, the ones
        asked about longest ago (never: first) at the front, so a pass that stops at its limit goes on with others at the next.

        A row is a settled miss only when the catalogue answered nothing (`source_url` is None). A failed fetch or write keeps
        its address and is retried, at the next pass the first time and then less often ([_wait_after]); a written picture is looked
        at again because its file may be gone."""
        with self._db.read() as conn:
            rows = {
                row["artist_id"]: (row["tried_at"], row["source_url"], row["source"])
                for row in conn.execute("SELECT artist_id, tried_at, source, source_url FROM artist_picture").fetchall()
            }
        due = [
            (artist_id, name, rows[artist_id][1] if artist_id in rows else None)
            for artist_id, name in listed
            if (artist_id not in rows or _is_due(*rows[artist_id], now)) and not is_unknown_artist(name)
        ]
        due.sort(key=lambda item: rows[item[0]][0] if item[0] in rows else 0)
        return due

    def _failures(self) -> dict[str, int]:
        with self._db.read() as conn:
            return {
                row["artist_id"]: _failure_count(row["source"])
                for row in conn.execute("SELECT artist_id, source FROM artist_picture").fetchall()
            }

    def _ask(self, name: str, songs: list[tuple[str, str | None, int | None]]) -> str | None:
        led: dict[str, set[str]] = {}  # the leader's pictures offered so far, and by which songs ("X" and "X (Live)" are one)
        for index, (title, album, duration_ms) in enumerate(songs):
            if index:
                self._sleep(self._pause)
            answer = self._lookup(name, title, album, duration_ms)
            if isinstance(answer, LeaderPicture):
                songs_for_it = led.setdefault(answer.url, set())
                songs_for_it.add(title_key(title))
                if len(songs_for_it) >= LEADER_SONGS:
                    return answer.url
            elif answer:
                return answer
        return None

    def _remember(self, artist_id: str, name: str, now: int, outcome: str, url: str | None, failures: int = 0) -> None:
        source = RULES if not url else f"deezer:{failures}" if failures else "deezer"
        with self._db.tx() as conn:
            conn.execute(
                "INSERT INTO artist_picture (artist_id, name, tried_at, outcome, source, source_url) VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(artist_id) DO UPDATE SET name = excluded.name, tried_at = excluded.tried_at, outcome = excluded.outcome,"
                " source = excluded.source, source_url = excluded.source_url",
                (artist_id, name, now, outcome, source, url),
            )

    # ------------------------------------------------------------------ what the server holds of an artist

    def _own_songs(self, name: str) -> tuple[Path | None, list[tuple[str, str | None, int | None]]]:
        """The folder of the server's own that is this artist's (`Encore/<artist>`) and a few of the artist's songs the server holds, or no folder.

        The folder is the one the keeper itself puts the artist's albums in ([artist_folder], the keeper's own rule), and it must be a real folder
        directly inside `Encore/`: a picture can then never land in `Encore/` itself or above it, where the music server would use it for every
        artist that has none. The paths the server has stored for its files are not used: for a file found by a library scan the music server's own
        `path` is made up from the tags, not the real one (found by the integration test)."""
        assert self._root is not None
        kept = self._root / KEPT_FOLDER
        folder = artist_folder(kept, name)
        if (
            folder is None
            or not inside(kept, folder)
            or folder.resolve().parent != kept.resolve()
            or not os.access(folder, os.W_OK)
        ):
            return None, []
        with self._db.read() as conn:
            rows = _own_songs(conn, name)
        # N-26: a name is an artist when ONE of its songs is a performer's (declared, title, or no facts: as before). A name whose songs are ALL a channel's
        # or nobody's is not asked about, and the songs it is asked about with are the performer's own: a channel's "song" is a whole video title.
        rows = [row for row in rows if is_performer(row["basis"])]
        songs: list[tuple[str, str | None, int | None]] = []
        seen: set[str] = set()
        for row in rows:
            if row["title"] not in seen and len(songs) < SONGS_PER_ARTIST:
                seen.add(row["title"])
                songs.append((str(row["title"]), row["album"], row["duration_ms"]))
        return (folder, songs) if songs else (None, [])

    @staticmethod
    def _has_picture_file(folder: Path) -> bool:
        """An `artist.<picture>` already there (the Host's own, or ours from before): left as it is, whatever its case or type. Only what the music
        server itself takes for a picture counts: our own half-written `artist.jpg.part` (a pass killed between writing and renaming) or an
        `artist.nfo` of some other tool must not hide the artist from the finder for ever."""
        try:
            return any(
                child.is_file() and child.name.lower().startswith("artist.") and child.suffix.lower() in IMAGE_SUFFIXES
                for child in folder.iterdir()
            )
        except OSError:
            return True

    @staticmethod
    def _write(folder: Path, data: bytes) -> bool:
        """The picture, whole or not at all (the music server must never see half a file): only a JPEG or a PNG, written aside and then renamed."""
        if not _is_picture(data):
            return False
        aside = folder / (PICTURE_FILE + ".part")
        try:
            aside.write_bytes(data)
            os.replace(aside, folder / PICTURE_FILE)
        except OSError as error:
            log.info("could not write the picture into %s: %s", folder.name, type(error).__name__)
            aside.unlink(missing_ok=True)
            return False
        return True


def _failure_count(source: str | None) -> int:
    _, _, count = (source or "").partition(":")
    return int(count) if count.isdigit() else 0


def _wait_after(failures: int) -> int:
    """How long after its [failures]th failure in a row an address is left alone. Half an hour under 2, 4 and 8 hours, so an hourly pass lands on those."""
    if failures < 2:
        return 0
    return min(2 ** (failures - 1), FAILED_WAIT_CAP_H) * _HOUR_MS - _HOUR_MS // 2


def _is_due(tried_at: int, source_url: str | None, source: str | None, now: int) -> bool:
    if source_url is None:
        return source != RULES or now - tried_at >= RETRY_AFTER_MS
    return now - tried_at >= _wait_after(_failure_count(source))


def _is_picture(data: bytes) -> bool:
    return data.startswith(_JPEG) or data.startswith(_PNG)


def _own_songs(conn: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
    """The songs the server holds a file of whose lead artist, or album artist when they say one, is [name]: the songs the music server files under
    this artist (the keeper tags the album artist, and an artist is listed with albums only as an album artist)."""
    return conn.execute(
        "SELECT r.title AS title, r.album AS album, r.artist_basis AS basis, r.duration_ms AS duration_ms FROM song_ref r"
        " WHERE EXISTS (SELECT 1 FROM song_file f WHERE f.ref = r.id)"
        " AND COALESCE(NULLIF(r.album_artist, ''), json_extract(r.artists, '$[0]')) = ?"
        " ORDER BY r.id",
        (name,),
    ).fetchall()
