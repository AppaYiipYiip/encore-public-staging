"""Artists reported as making music with AI: what is marked, who says so, and what one person has switched off (docs/17 "Reported as AI").

**By the catalogue's artist number, never by name.** Many names are shared, and a label on a real person is the fault this must not have. A missing
label means only that there is no report: it never means that people made the music.

**Three voices, the nearest wins:** the person's own answer, then the server owner's, then the list shipped with the server (`data/ai_artists.json`,
docs/20 section 8 says how an artist gets on it). "Not AI" from either of the first two takes the label off, and a newer list does not put it back.

**Where the number comes from.** The catalogue's answers carry it. A song this server holds (a ref) has names and, at best, the catalogue's SONG
number (`song_ref.deezer_id`), so the artist of each such song is asked once, quietly (`SongArtistWorker`), and kept in `catalogue_song_artist`.
A song with no catalogue number carries no label.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import threading
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from .catalogue import Catalogue
from .db import Database
from .deezer import Budget, BudgetSpent, LookupUnavailable, NotInCatalogue
from .ids import new_id, now_ms

log = logging.getLogger("encore_server.ai_artists")

LIST_FILE = Path(__file__).parent / "data" / "ai_artists.json"

VERDICTS = ("ai", "not_ai")
#: More than anybody means; a client in a loop must not fill the database.
MAX_OVERRIDES = 2000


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
            "SELECT r.id FROM catalogue_song_artist c JOIN song_ref r ON r.deezer_id = c.deezer_song_id"  # noqa: S608 - only marks are formatted in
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
    if not isinstance(artists, list):
        return None
    if artists and isinstance(artists[0], dict):  # a catalogue song or album: its credits
        return next((reports[str(a.get("id"))] for a in artists if str(a.get("id")) in reports), None)
    if node.get("deezerId") is not None:  # a song this server holds
        row = conn.execute(
            "SELECT deezer_artist_id FROM catalogue_song_artist WHERE deezer_song_id = ?", (str(node["deezerId"]),)
        ).fetchone()
        return reports.get(row["deezer_artist_id"]) if row is not None else None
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


# ------------------------------------------------------------------------------------------------ which artist a held song is by


class SongArtistWorker:
    """Asks the catalogue, one song at a time and behind everybody, which artist each held song with a catalogue number is by. Newest songs first:
    the one somebody has just played is the one that matters. Nothing is asked while nobody is marked at all."""

    def __init__(
        self,
        db: Database,
        catalogue: Catalogue,
        *,
        first_s: float = 45.0,
        pause_s: float = 2.0,
        idle_s: float = 300.0,
        batch: int = 100,
    ) -> None:
        self._db = db
        self._catalogue = catalogue
        self._first, self._pause, self._idle, self._batch = first_s, pause_s, idle_s, batch
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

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
            songs = [
                row["deezer_id"]
                for row in conn.execute(
                    "SELECT r.deezer_id FROM song_ref r WHERE r.deezer_id IS NOT NULL AND NOT EXISTS"
                    " (SELECT 1 FROM catalogue_song_artist c WHERE c.deezer_song_id = r.deezer_id) ORDER BY r.created_at DESC, r.id LIMIT ?",
                    (self._batch,),
                )
            ]
        budget = Budget(len(songs))
        for index, song in enumerate(songs):
            if index and self._stop.wait(self._pause):
                return False
            try:
                artist = self._catalogue.pass_song_artist(song, budget=budget, wait_s=20.0) if song.isdigit() else None
            except (NotInCatalogue, BudgetSpent):
                artist = None
            except LookupUnavailable:
                return False  # not an answer: asked again later
            with self._db.tx() as conn:
                # '' is an answer too: the catalogue does not know the song, and it is not asked about again
                conn.execute(
                    "INSERT OR IGNORE INTO catalogue_song_artist (deezer_song_id, deezer_artist_id, at) VALUES (?,?,?)",
                    (song, artist or "", now_ms()),
                )
        return len(songs) == self._batch
