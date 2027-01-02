"""The live channel (docs/17 section 4): one websocket per running app; events make things faster, never correct.

Events (server to app) are `library.changed {cursor}`, `files.changed` (to every connected device, when the server has new files: P3-35), `playback.changed {state}`, `device.takeover {by, name}`, `keep.progress {groups, youtube, serverTime}` (to the one device that
watches, `keep_watch.py`), `import.progress {importId, state, total, matched, unmatched, pending, kept}` (when a song is matched, when an import is stopped and when a song of it is stored: `imports/watch.py`, N-43), to the devices attached to a Jam `jam.state {state}`, and to every device of a person a Jam is over for `jam.ended {id, why}` (`jam_live.py`). A Jam's state is whole, so only the newest one waits for a device that is slow.
Writes happen in worker threads and the sockets live on the event loop, so [Hub.publish] is safe to call from any thread.
"""

from __future__ import annotations

import asyncio
import json
import threading
import time
from collections.abc import Callable
from typing import Any

#: What the hub puts in a connection's queue to tell its socket to close (never sent to the app).
END: dict[str, Any] = {"type": "_end"}
#: In a queue: "the newest `jam.state` of this Jam goes here" (never sent to the app).
_LATEST = "_latest"


def encode(frame: dict[str, Any]) -> str:
    """A frame as it goes over the socket (as `WebSocket.send_json` writes it)."""
    return json.dumps(frame, separators=(",", ":"), ensure_ascii=False)


class Shared(dict[str, Any]):
    """A frame that goes to many connections: encoded once, by whoever asks first (the thread that publishes it, so that the loop which serves
    every socket does not encode a large state once for each). It must not be changed after it is made."""

    _text: str | None = None

    def text(self) -> str:
        if self._text is None:
            self._text = encode(self)
        return self._text


class Connection:
    def __init__(self, person: str, device: str | None) -> None:
        self.person = person
        self.device = device
        self.ended = False
        self.close_code = 4401
        self.queue: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
        #: The newest `jam.state` not yet sent, by Jam: it replaces an older one instead of waiting behind it.
        self.latest: dict[str, dict[str, Any]] = {}


class Hub:
    def __init__(self) -> None:
        self._connections: dict[str, set[Connection]] = {}
        self._lock = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def attach(self, person: str, device: str | None) -> Connection:
        """Called from the websocket handler (on the loop)."""
        self._loop = asyncio.get_running_loop()
        connection = Connection(person, device)
        with self._lock:
            self._connections.setdefault(person, set()).add(connection)
        return connection

    def detach(self, connection: Connection) -> None:
        with self._lock:
            members = self._connections.get(connection.person)
            if members is not None:
                members.discard(connection)
                if not members:
                    del self._connections[connection.person]

    def end(self, person: str, *, device: str | None = None, except_device: str | None = None) -> None:
        """Closes the live connections of a person (or of one of their devices, or of all but one) that was signed out, revoked, locked or removed: a
        connection is checked only when it opens, so without this it went on receiving everything (AUDIT B5). Safe from any thread."""
        loop = self._loop
        if loop is None:
            return
        with self._lock:
            targets = [
                c
                for c in self._connections.get(person, ())
                if (device is None or c.device == device) and (except_device is None or c.device != except_device)
            ]
        for connection in targets:
            connection.ended = True
            loop.call_soon_threadsafe(self._offer, connection, END)

    def connected(self, person: str, device: str) -> bool:
        """Is this device listening right now?"""
        with self._lock:
            return any(c.device == device and not c.ended for c in self._connections.get(person, ()))

    def persons(self) -> list[str]:
        """The people with at least one listening device right now (a watch that works only for people who can hear it asks this first)."""
        with self._lock:
            return [person for person, members in self._connections.items() if members]

    def count(self, person: str | None = None) -> int:
        with self._lock:
            if person is not None:
                return len(self._connections.get(person, ()))
            return sum(len(m) for m in self._connections.values())

    def publish(
        self, person: str, event: dict[str, Any], *, except_device: str | None = None, only_device: str | None = None
    ) -> None:
        """Tells a person's connected devices. [except_device] is the one that caused it (it knows); [only_device] sends to one."""
        loop = self._loop
        if loop is None:
            return
        with self._lock:
            targets = [
                c
                for c in self._connections.get(person, ())
                if (except_device is None or c.device != except_device) and (only_device is None or c.device == only_device)
            ]
        for connection in targets:
            loop.call_soon_threadsafe(self._offer, connection, event)

    def publish_all(self, event: dict[str, Any]) -> None:
        """Tells every connected device, whoever they belong to. Used when the library itself grew (`files.changed`): every listener may see the new songs."""
        loop = self._loop
        if loop is None:
            return
        frame = event if isinstance(event, Shared) else Shared(event)
        with self._lock:
            targets = [c for members in self._connections.values() for c in members if not c.ended]
        for connection in targets:
            loop.call_soon_threadsafe(self._offer, connection, frame)

    def close(self, connection: Connection, code: int) -> None:
        """Closes one connection with this code. Called on the loop."""
        connection.close_code = code
        connection.ended = True
        self._offer(connection, END)

    @staticmethod
    def resolve(connection: Connection, event: dict[str, Any]) -> dict[str, Any] | None:
        """What to send for something taken out of the queue; `None` when it is not wanted any more."""
        if event.get("type") == _LATEST:
            return connection.latest.pop(event["jam"], None)
        return event

    @staticmethod
    def _offer(connection: Connection, event: dict[str, Any]) -> None:
        if event.get("type") == "jam.ended":
            connection.latest.pop(event["id"], None)  # nothing more of it is sent
        elif event.get("type") == "jam.state":
            jam_id = event["state"]["id"]
            held = connection.latest.get(jam_id)
            if held is not None:
                if event["state"]["rev"] >= held["state"]["rev"]:  # two threads may publish out of order
                    connection.latest[jam_id] = event
                return
            connection.latest[jam_id] = event
            event = {"type": _LATEST, "jam": jam_id}
        try:
            connection.queue.put_nowait(event)
        except asyncio.QueueFull:
            # A client that cannot keep up gets a hint to ask again instead of a backlog: events are never needed for correctness.
            try:
                dropped = connection.queue.get_nowait()
                for lost in (dropped, event):
                    if lost.get("type") == _LATEST:
                        connection.latest.pop(lost["jam"], None)  # its place in the queue is gone
                connection.queue.put_nowait({"type": "resync"})
            except (asyncio.QueueEmpty, asyncio.QueueFull):
                pass


class NewFilesBell:
    """Tells every connected app that the server has new files, at most once every [every_s] so an import of many songs is one burst, not one event a song."""

    def __init__(self, hub: Hub, *, every_s: float = 15.0, clock: Callable[[], float] = time.monotonic) -> None:
        self._hub = hub
        self._every = max(0.001, every_s)
        self._clock = clock
        self._lock = threading.Lock()
        self._last = 0.0
        self._timer: threading.Timer | None = None

    def ring(self) -> None:
        fire = False
        with self._lock:
            now = self._clock()
            wait = self._every - (now - self._last) if self._last else 0.0
            if wait <= 0:
                self._last = now
                fire = True
            elif self._timer is None:
                self._timer = threading.Timer(wait, self._flush)
                self._timer.daemon = True
                self._timer.start()
        if fire:
            self._hub.publish_all(Shared({"type": "files.changed"}))

    def _flush(self) -> None:
        with self._lock:
            self._timer = None
            self._last = self._clock()
        self._hub.publish_all(Shared({"type": "files.changed"}))
