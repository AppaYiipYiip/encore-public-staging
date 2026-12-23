"""What a Jam says on the live channel, and the watch that ends the ones nobody uses (docs/tasks/P4-full-feature-set.md "Slice 2a and 2b").

The store decides who must be told what (`jam_store.frames`), from the writes it made; this module sends it, always after the commit, whichever
path wrote: a press, a join, somebody signing out, playing alone, the idle watch. Like every live event a frame makes things faster, never
correct: a client that missed one asks `GET jams/current`.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Any

from . import jam_store
from .auth import DEVICE_STATE, signed_out
from .db import Database
from .errors import ApiError
from .ids import now_ms
from .live import Hub, Shared
from .music_names import music_account_locked

log = logging.getLogger("encore_server.jam")


def tell(hub: Hub, told: jam_store.Told) -> None:
    """Sends what a transaction collected. First the channel of whoever was found signed out is closed, so that they are sent nothing more
    (a command-line tool or a browser's time limit closes no channel by itself); then each Jam's newest state to its attached devices and its
    end to every device of whoever it is over for, except the one that asked; then each one-device lease that a Jam device took, announced as
    any other takeover."""
    for person, device in told.signed_out:
        hub.end(person, device=device)
    shared: dict[int, Shared] = {}
    for person, to, frame in jam_store.frames(told):  # `to` None: every device of the person but the one that asked
        if frame["type"] == "jam.state":  # large, and the same for everybody: encoded once, here, off the loop
            made = shared.get(id(frame))
            if made is None:
                made = shared[id(frame)] = Shared(frame)
                made.text()
            frame = made
        if to is None:
            hub.publish(person, frame, except_device=told.actor)
        else:
            hub.publish(person, frame, only_device=to)
    for person, device, previous, state in told.claims:
        hub.publish(person, {"type": "playback.changed", "state": state}, except_device=device)
        if previous is not None:
            hub.publish(
                person, {"type": "device.takeover", "by": device, "name": state["activeDeviceName"]}, only_device=previous
            )


def at_hello(db: Database, hub: Hub, place: jam_store.Place, person: str, device: str) -> dict[str, Any] | None:
    """The `jam.state` a device that has just connected is owed, or `None`. Reading writes nothing unless somebody has to be taken out.
    Raises [ApiError] when the device is not signed in any more."""
    with db.read() as conn:
        state, stale = jam_store.look(conn, place, person, device)
    if stale:
        with db.tx() as conn:
            state, told = jam_store.current(conn, place, person, device)
        tell(hub, told)
    return None if state is None else jam_store.frame_for(place, state, person, device)


def signed_out_on_the_channel(db: Database, hub: Hub, place: jam_store.Place, person: str, device: str) -> bool:
    """A clock message: is the device still signed in (the channel was only checked when it opened)? When it is not, it leaves its Jam, and
    the answer says that the channel must close."""
    with db.read() as conn:
        row = conn.execute(
            f"SELECT p.navidrome_user AS user, {DEVICE_STATE} FROM device d JOIN person p ON p.id = d.person WHERE d.id = ? AND d.person = ?",  # noqa: S608 - a constant
            (device, person),
        ).fetchone()
        # A lock is the ACCOUNT's (docs/32 AC-22): a second row for the same music-server account may hold it.
        locked = row is not None and music_account_locked(conn, row["user"])
    if signed_out(row, now_ms()) is None and not locked:
        return False
    with db.tx() as conn:
        told = jam_store.reconcile_person(conn, place, person)
    tell(hub, told)
    return True


class JamWatch:
    """Every minute: the Jams not noted as used for an hour are looked into. One that plays on a connected speaker is noted as used; one
    unused for six hours ends. Nothing is written for any other."""

    def __init__(
        self, db: Database, hub: Hub, place: jam_store.Place, *, interval_s: float = 60.0, clock: Callable[[], int] = now_ms
    ) -> None:
        self._db = db
        self._hub = hub
        self._place = place
        self._interval = interval_s
        self._clock = clock
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def tick(self) -> None:
        now = self._clock()
        with self._db.read() as conn:
            quiet = jam_store.quiet(conn, now)
        for jam_id in quiet:
            if self._stop.is_set():
                return
            try:
                with (
                    self._db.read() as conn
                ):  # most quiet Jams need nothing: a pause of two hours must not take the write lock each minute
                    if not jam_store.wants_writing(conn, self._place, jam_id, self._hub.connected, now):
                        continue
                with self._db.tx() as conn:
                    told = jam_store.look_into(conn, self._place, jam_id, self._hub.connected, now)
                tell(self._hub, told)
            except ApiError:
                continue  # it ended in the meantime
            except Exception:  # noqa: BLE001 - one Jam must not stop the others
                log.exception("could not look into a quiet Jam")

    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, name="jam-watch", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 5.0) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=timeout)
            self._thread = None

    def _loop(self) -> None:
        while not self._stop.wait(self._interval):
            try:
                self.tick()
            except Exception:  # noqa: BLE001 - the watch must keep running
                log.exception("the Jam watch failed")
