"""Artists reported as making music with AI: what is marked, who says so, and what one person has switched off (docs/17 "Reported as AI").

**By the catalogue's artist number, never by name.** Many names are shared, and a label on a real person is the fault this must not have. A missing
label means only that there is no report: it never means that people made the music.

**Three voices, the nearest wins:** the person's own answer, then the server owner's, then the list shipped with the server (`data/ai_artists.json`,
docs/20 section 9 says how an artist gets on it). "Not AI" from either of the first two takes the label off, and a newer list does not put it back.

**Where the number comes from.** The catalogue's answers carry it. A song this server holds (a ref) has names and, at best, the catalogue's SONG
number (`song_ref.deezer_id`), so the artist of each such song is asked once, quietly (`SongArtistWorker`), and kept in `catalogue_song_artist`.

**That song number is only a claim.** A phone names it when it describes a song, and it lands on a held song matched by its name, so it can be wrong,
or put there on purpose. So is the LENGTH on a ref: a phone fills a missing one. The artist counts only when the catalogue's song of that number is the
held song: the same lead artist, title and version, and the length of the server's OWN copy of the song, read from the file, within 2 s. A song with
no catalogue number, no readable file or no such agreement carries no label.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import library
from . import refs as song_refs
from .artist_finder import LENGTH_TOLERANCE_MS
from .catalogue import Catalogue
from .db import Database
from .deezer import Budget, BudgetSpent, LookupUnavailable, NotInCatalogue
from .ids import new_id, now_ms
from .keeper.tagging import file_length_ms
from .place import trusted_file
from .recs import artist_fold
from .refs import lead_artist
from .textnorm import is_unknown_artist, title_key, version_signature

log = logging.getLogger("encore_server.ai_artists")

LIST_FILE = Path(__file__).parent / "data" / "ai_artists.json"

VERDICTS = ("ai", "not_ai")
#: More than anybody means; a client in a loop must not fill the database.
MAX_OVERRIDES = 2000
#: A song number that failed this many times while the catalogue answered about others is left alone until the server starts again.
STRIKES = 3


@dataclass(frozen=True)
class Report:
    #: who says so: `list` (shipped with the server), `server` (its owner) or `you`
    source: str
    #: a page that shows it, or None for a person's own word
    evidence: str | None
    date: str

    def public(self) -> dict[str, str | None]:
        return {"source": self.source, "evidence": self.evidence, "date": self.date}


@dataclass(frozen=True)
class Listed:
    version: int
    updated: str
    credit: str
    artists: Mapping[str, Report]


def load(path: Path) -> Listed:
    """The shipped list. A file that is not there or cannot be read marks nobody, and says so loudly: a server that silently labels nothing looks like
    one that has nothing to label."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        artists = {str(row["deezerId"]): Report("list", str(row["evidence"]), str(row["date"])) for row in data["artists"]}
        return Listed(int(data["version"]), str(data["updated"]), str(data["credit"]), artists)
    except (OSError, ValueError, KeyError, TypeError) as error:
        log.error("the list of artists reported as AI cannot be read (%s): no artist is marked from it", error)
        return Listed(0, "", "", {})


@lru_cache(maxsize=1)
def listed() -> Listed:
    return load(LIST_FILE)


def _day(at_ms: int) -> str:
    import time

    return time.strftime("%Y-%m-%d", time.gmtime(at_ms / 1000))


def marked(conn: sqlite3.Connection, person: str) -> dict[str, Report]:
    """`{catalogue artist number: who says it is AI}` as [person] is to see it now."""
    found = dict(listed().artists)
    rows = conn.execute(
        # the owner's word first, so that the person's own, applied after it, wins
        "SELECT person, artist, verdict, at FROM ai_override WHERE person IS NULL OR person = ? ORDER BY person IS NOT NULL",
        (person,),
    )
    for row in rows:
        if row["verdict"] == "not_ai":
            found.pop(row["artist"], None)
        else:
            found[row["artist"]] = Report("server" if row["person"] is None else "you", None, _day(row["at"]))
    return found


def switched_off(conn: sqlite3.Connection, person: str) -> bool:
    """Has [person] switched "No AI music" on?"""
    row = conn.execute("SELECT no_ai_music FROM person WHERE id = ?", (person,)).fetchone()
    return row is not None and bool(row["no_ai_music"])


def refs_of(conn: sqlite3.Connection, artists: Iterable[str]) -> set[str]:
    """The songs this server holds that are by one of these catalogue artists, as far as it knows."""
    wanted = list(artists)
    found: set[str] = set()
    for start in range(0, len(wanted), 400):
        chunk = wanted[start : start + 400]
        marks = ",".join("?" * len(chunk))
        rows = conn.execute(
            "SELECT r.id FROM catalogue_song_artist c JOIN song_ref r ON r.id = c.ref AND r.deezer_id = c.deezer_song_id"  # noqa: S608 - only marks
            f" WHERE c.deezer_artist_id IN ({marks})",
            chunk,
        )
        found.update(row["id"] for row in rows)
    return found


# ------------------------------------------------------------------------------------------------ the flag in an answer


def annotate(conn: sqlite3.Connection, person: str, answer: Any) -> Any:
    """Puts `ai: {source, evidence, date}` on every artist, album and song of [answer] that is by a marked artist, and nothing on anything else.
    [answer] is changed and returned; it must be the caller's own copy (never a cached one). Flagged things are never taken out here."""
    reports = marked(conn, person)
    if reports:
        _walk(conn, reports, answer)
    return answer


def _walk(conn: sqlite3.Connection, reports: Mapping[str, Report], node: Any) -> None:
    if isinstance(node, list):
        for one in node:
            _walk(conn, reports, one)
    elif isinstance(node, dict):
        report = _report_of(conn, reports, node)
        if report is not None:
            node["ai"] = report.public()
        for key, value in node.items():
            if key not in ("description", "ai"):  # a song's description is what the app sends back, not something drawn
                _walk(conn, reports, value)


def _report_of(conn: sqlite3.Connection, reports: Mapping[str, Report], node: dict[str, Any]) -> Report | None:
    if "albumCount" in node and "fans" in node:  # an artist, in the catalogue's shape
        return reports.get(str(node.get("id")))
    artists = node.get("artists")
    # A song or an album by its OWN fields: a search or genre answer also has a list called `artists`, and is neither.
    if "title" not in node or not isinstance(artists, list):
        return None
    if "durationMs" in node and "deezerId" in node:  # a song this server holds
        row = conn.execute(
            "SELECT deezer_artist_id FROM catalogue_song_artist WHERE ref = ? AND deezer_song_id = ?",
            (node.get("id"), node["deezerId"]),
        ).fetchone()
        return reports.get(row["deezer_artist_id"]) if row is not None else None
    if "durationMs" in node or "recordType" in node:  # a catalogue song or album: its credits
        return next((reports[str(a["id"])] for a in artists if isinstance(a, dict) and str(a.get("id")) in reports), None)
    return None


# ------------------------------------------------------------------------------------------------ what people answer


def _entry(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "artistId": row["artist"],
        "name": row["name"],
        "verdict": row["verdict"],
        "scope": "server" if row["person"] is None else "me",
        "at": row["at"],
    }


def overrides(conn: sqlite3.Connection, person: str) -> list[dict[str, Any]]:
    """The person's own answers and the server-wide ones; nobody else's."""
    rows = conn.execute(
        "SELECT * FROM ai_override WHERE person IS NULL OR person = ? ORDER BY at DESC, id DESC", (person,)
    ).fetchall()
    return [_entry(row) for row in rows]


def answer(conn: sqlite3.Connection, person: str | None, artist: str, verdict: str, name: str | None) -> dict[str, Any]:
    """Keeps "AI" or "not AI" for an artist: [person]'s, or with no person the whole server's. [name] is only for showing the list back."""
    found = conn.execute("SELECT id FROM ai_override WHERE person IS ? AND artist = ?", (person, artist)).fetchone()
    if found is None:
        count = conn.execute("SELECT COUNT(*) AS n FROM ai_override WHERE person IS ?", (person,)).fetchone()["n"]
        if count >= MAX_OVERRIDES:
            raise OverflowError
        conn.execute(
            "INSERT INTO ai_override (id, person, artist, verdict, name, at) VALUES (?,?,?,?,?,?)",
            (new_id("ai"), person, artist, verdict, name, now_ms()),
        )
    else:
        conn.execute(
            "UPDATE ai_override SET verdict = ?, name = COALESCE(?, name), at = ? WHERE id = ?",
            (verdict, name, now_ms(), found["id"]),
        )
    return _entry(conn.execute("SELECT * FROM ai_override WHERE person IS ? AND artist = ?", (person, artist)).fetchone())


def forget(conn: sqlite3.Connection, person: str | None, artist: str) -> None:
    conn.execute("DELETE FROM ai_override WHERE person IS ? AND artist = ?", (person, artist))


# ------------------------------------------------------------------------------------------------ telling phones a label changed

#: The artists of the shipped list as phones were last told them (`setting`).
_ANNOUNCED = "ai.announced"


def touch_songs(conn: sqlite3.Connection, artists: Iterable[str]) -> None:
    """A phone keeps the label with the song's row and learns it only from the feeds, so a label that appears or goes must move them."""
    for ref in sorted(refs_of(conn, artists)):
        song_refs.touch_file(conn, ref)
        library.touch_ref_holders(conn, ref)


def announce_list(conn: sqlite3.Connection) -> None:
    """At start-up: a newer shipped list moves the feeds for the songs of the artists it added or dropped. The first time, every labelled song is
    told again: a phone that has just learned to keep the label has already read past it."""
    now = set(listed().artists)
    row = conn.execute("SELECT value FROM setting WHERE key = ?", (_ANNOUNCED,)).fetchone()
    if row is None:
        changed = now | {r["artist"] for r in conn.execute("SELECT artist FROM ai_override")}
    else:
        changed = now ^ set(json.loads(row["value"]))
    if changed:
        touch_songs(conn, changed)
    conn.execute("INSERT OR REPLACE INTO setting (key, value) VALUES (?, ?)", (_ANNOUNCED, json.dumps(sorted(now))))


# ------------------------------------------------------------------------------------------------ which artist a held song is by


def _artist_of(ref: sqlite3.Row, length_ms: int, song: Mapping[str, Any]) -> str:
    """The catalogue's artist of the held song [ref], or "" when its catalogue [song] does not show that it IS this song. [length_ms] is the length
    of the server's own file: never the ref's, which may be what a phone said."""
    lead = lead_artist(ref["artists"])
    if is_unknown_artist(lead) or not song["artists"]:
        return ""
    credit = song["artists"][0]
    same = (
        artist_fold(lead) != ""
        and artist_fold(credit["name"]) == artist_fold(lead)
        and title_key(ref["title"]) != ""
        and title_key(song["title"]) == title_key(ref["title"])
        and version_signature(song["title"]) == version_signature(ref["title"])
        and song["durationMs"] is not None
        and abs(song["durationMs"] - length_ms) <= LENGTH_TOLERANCE_MS
    )
    return str(credit["id"]) if same else ""


class SongArtistWorker:
    """Asks the catalogue, one song at a time and behind everybody, which artist each held song with a catalogue number is by. Newest songs first:
    the one somebody has just played is the one that matters. Nothing is asked while nobody is marked at all."""

    def __init__(
        self,
        db: Database,
        catalogue: Catalogue,
        music_dir: Path,
        *,
        first_s: float = 45.0,
        pause_s: float = 2.0,
        idle_s: float = 300.0,
        batch: int = 100,
    ) -> None:
        self._db = db
        self._catalogue = catalogue
        self._music = music_dir
        self._first, self._pause, self._idle, self._batch = first_s, pause_s, idle_s, batch
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        #: How many questions were answered; per failing song number (the one that failed longest ago first), that count at its last failure; and its
        #: failures with answers in between.
        self._answered = 0
        self._failed: dict[str, int] = {}
        self._strikes: dict[str, int] = {}

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="song-artists", daemon=True)
        self._thread.start()

    def ask_to_stop(self) -> None:
        self._stop.set()

    def stop(self, timeout: float = 5.0) -> None:
        self.ask_to_stop()
        if self._thread is not None:
            self._thread.join(timeout)

    def _loop(self) -> None:
        wait = self._first
        while not self._stop.wait(wait):
            try:
                more = self.run_once()
            except Exception:  # noqa: BLE001 - a locked database is not the end of the worker
                log.exception("asking which artist a song is by failed")
                more = False
            wait = self._pause if more else self._idle

    def run_once(self) -> bool:
        """One batch. True when there is more to ask and the catalogue answered."""
        if not self._catalogue.enabled:
            return False
        with self._db.read() as conn:
            if not listed().artists and conn.execute("SELECT 1 FROM ai_override WHERE verdict = 'ai' LIMIT 1").fetchone() is None:
                return False
            left_alone = {song for song, strikes in self._strikes.items() if strikes >= STRIKES}
            rows = [
                row
                for row in conn.execute(
                    # only a song the server has a file of, at a checked place: without one there is nothing of its own to compare
                    "SELECT r.id, r.deezer_id, r.title, r.artists, f.id AS file, f.path FROM song_ref r JOIN song_file f ON f.id ="
                    " (SELECT id FROM song_file WHERE ref = r.id AND path_real = 1 AND path IS NOT NULL AND missing_since IS NULL"
                    " ORDER BY preferred DESC, added_at DESC, id LIMIT 1) WHERE r.deezer_id IS NOT NULL AND NOT EXISTS"
                    " (SELECT 1 FROM catalogue_song_artist c WHERE c.ref = r.id AND c.deezer_song_id = r.deezer_id)"
                    " ORDER BY r.created_at DESC, r.id LIMIT ?",
                    (self._batch + len(left_alone),),
                )
                if row["deezer_id"] not in left_alone
            ][: self._batch]
        # One that failed waits behind all the others, and of those that failed the latest one last: a number that always fails must not stand in
        # front of one that failed once.
        turn = {number: at for at, number in enumerate(self._failed, 1)}
        rows.sort(key=lambda row: turn.get(str(row["deezer_id"]), 0))
        budget = Budget(len(rows))
        for index, row in enumerate(rows):
            if index and self._stop.wait(self._pause):
                return False
            number = str(row["deezer_id"])
            artist = ""
            # ASCII digits only, as the cover finder asks (the number goes into an address)
            if re.fullmatch(r"[0-9]{1,20}", number):
                path = trusted_file(self._db, self._music, str(row["file"]), str(row["path"]))
                length = file_length_ms(path) if path is not None else None
                if length is None:
                    self._strikes[number] = (
                        STRIKES  # not readable just now: nothing is remembered, and it is left until a restart
                    )
                    continue
                try:
                    song = self._catalogue.pass_song(number, budget=budget, wait_s=20.0)
                    artist = _artist_of(row, length, song) if song is not None else ""
                    self._answered += 1
                except NotInCatalogue:
                    self._answered += 1
                except BudgetSpent:
                    return False
                except LookupUnavailable:
                    # not an answer. It counts against this number only if others were answered since it last failed
                    if number in self._failed and self._answered > self._failed[number]:
                        self._strikes[number] = self._strikes.get(number, 0) + 1
                    self._failed.pop(number, None)
                    self._failed[number] = self._answered
                    return False
                self._failed.pop(number, None)
            with self._db.tx() as conn:
                # '' is an answer too: not shown to be this song's artist, or no such song there; it is not asked about again
                conn.execute(
                    "INSERT OR REPLACE INTO catalogue_song_artist (ref, deezer_song_id, deezer_artist_id, at) VALUES (?,?,?,?)",
                    (row["id"], number, artist, now_ms()),
                )
                # The files feed is how a phone learns a held song: a label found later must move that cursor, or lists keep the old row.
                if artist:
                    song_refs.touch_file(conn, str(row["id"]))
                    library.touch_ref_holders(conn, str(row["id"]))
        return len(rows) == self._batch
