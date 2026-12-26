"""The pass that keeps everybody's suggestion shelves (`shelves.py`), one person at a time, quietly (docs/20 section 4, REQ-REC-20, 21).

A person is due when they have no shelves yet, when theirs are 20 hours old (so a server that slept through the night catches up on waking), or
when they have played 20 songs since. When the catalogue cannot be asked, the shelves a person has are KEPT and the pass comes back in an hour
(a catalogue that could not be asked is never an empty answer: B-124).
"""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable

from . import shelves
from .catalogue import Catalogue
from .db import Database
from .ids import now_ms

log = logging.getLogger("encore_server.rec_worker")

HOUR_MS = 3_600_000
FRESH_MS = 20 * HOUR_MS
NEW_PLAYS = 20
#: Shelves older than this are replaced even by ones made without the catalogue's full answer.
KEEP_MS = 72 * HOUR_MS


class _Stopped(Exception):
    """The server is stopping: what was half made is made again at the next start."""


class SuggestionWorker:
    def __init__(
        self,
        db: Database,
        catalogue: Catalogue | None,
        *,
        youtube: bool,
        clock: Callable[[], int] = now_ms,
        pause_s: float = 1.0,
        first_s: float = 30.0,
        gap_s: float = 5.0,
        idle_s: float = 300.0,
    ) -> None:
        self._db = db
        self._catalogue = catalogue
        self._youtube = youtube
        self._clock = clock
        self._pause_s = pause_s
        self._first, self._gap, self._idle = first_s, gap_s, idle_s
        self._stop = threading.Event()
        self._wake = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------------ the thread

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="suggestions", daemon=True)
        self._thread.start()

    def ask_to_stop(self) -> None:
        """Tells the loop to end and does not wait: what was half made is made again at the next start."""
        self._stop.set()
        self._wake.set()

    def stop(self, timeout: float = 5.0) -> None:
        """Ends the loop and waits for it: it asks the catalogue and writes the database, which are closed after."""
        self.ask_to_stop()
        if self._thread is not None:
            self._thread.join(timeout)

    def wake(self) -> None:
        """Somebody asked for shelves that are not there yet."""
        self._wake.set()

    def _loop(self) -> None:
        self._wake.wait(self._first)
        while not self._stop.is_set():
            self._wake.clear()
            person = None
            try:
                person = self.due()
                if person is not None:
                    self.make(person)
            except Exception:  # noqa: BLE001 - a locked database is not the end of the worker
                log.exception("the suggestions pass failed")
            if person is None:
                self._wake.wait(self._idle)
            else:
                self._stop.wait(self._gap)

    def _pause(self) -> None:
        if self._stop.wait(self._pause_s):
            raise _Stopped

    # ------------------------------------------------------------------ one person

    def due(self) -> str | None:
        """The next person to make shelves for (one who has none first, then the longest waiting), or `None`."""
        now = self._clock()
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT p.id AS person, b.built_at AS built_at, b.plays_seen AS plays_seen, b.retry_at AS retry_at,"
                " json_extract(b.body, '$.state') AS state,"
                " (SELECT COUNT(*) FROM play_event e WHERE e.person = p.id) AS plays"
                " FROM person p LEFT JOIN rec_build b ON b.person = p.id WHERE p.locked = 0 ORDER BY b.built_at, p.id"
            ).fetchall()
        for row in rows:
            if row["built_at"] is None:
                return str(row["person"])
            age = now - row["built_at"]
            if row["retry_at"] is not None:
                if now >= row["retry_at"]:
                    return str(row["person"])
            elif (
                age >= FRESH_MS
                or (age >= HOUR_MS and row["plays"] - row["plays_seen"] >= NEW_PLAYS)
                or (age >= HOUR_MS and row["state"] == "new")  # somebody who is just starting out changes quickly
            ):
                return str(row["person"])
        return None

    def make(self, person: str) -> None:
        now = self._clock()
        source = None
        if self._catalogue is not None and self._catalogue.enabled:
            source = shelves.Source(self._catalogue, self._pause)
        try:
            built = shelves.build(self._db.read, person, now=now, source=source, youtube=self._youtube)
        except _Stopped:
            return
        except Exception:  # noqa: BLE001 - one person's trouble must not stop everybody's, or come round again at once
            if self._stop.is_set():
                return  # the server is stopping and took something away from under the pass: no fault of this person's shelves
            log.exception("suggestions for %s could not be made", person)
            self._defer(person, now)
            return
        if not built.complete:
            with self._db.read() as conn:
                old = conn.execute(
                    "SELECT built_at, json_extract(body, '$.state') AS state FROM rec_build WHERE person = ?", (person,)
                ).fetchone()
            if old is not None and old["state"] == "ready" and now - old["built_at"] < KEEP_MS:
                self._defer(person, now)
                return
        self._save(person, now, built)

    def _save(self, person: str, now: int, built: shelves.Built) -> None:
        with self._db.tx() as conn:
            if conn.execute("SELECT 1 FROM person WHERE id = ?", (person,)).fetchone() is None:
                return  # removed while their shelves were being made
            conn.execute(
                "INSERT INTO rec_build (person, built_at, plays_seen, retry_at, body) VALUES (?,?,?,?,?)"
                " ON CONFLICT(person) DO UPDATE SET built_at=excluded.built_at, plays_seen=excluded.plays_seen,"
                " retry_at=excluded.retry_at, body=excluded.body",
                (
                    person,
                    now,
                    built.plays,
                    None if built.complete else now + HOUR_MS,
                    json.dumps(built.body, separators=(",", ":")),
                ),
            )

    def _defer(self, person: str, now: int) -> None:
        """Not now: what the person has stays (with its date), and the pass comes back in an hour."""
        with self._db.tx() as conn:
            if conn.execute("SELECT 1 FROM person WHERE id = ?", (person,)).fetchone() is None:
                return
            conn.execute(
                "INSERT INTO rec_build (person, built_at, retry_at) VALUES (?,?,?)"
                " ON CONFLICT(person) DO UPDATE SET retry_at=excluded.retry_at",
                (person, now, now + HOUR_MS),
            )
