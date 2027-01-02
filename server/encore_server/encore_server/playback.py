"""Playback state and the one device that plays (docs/13, docs/17 section 3, ADR-R9, task P2-09).

Per person: what is playing, where, the queue, and which device holds the lease to play. A write carries the `rev` the writer last saw
(optimistic concurrency): an old `rev` gets `conflict` with the current state, so two devices never silently overwrite each other.
**A write never moves the lease; only a claim does, and the newest start wins.** A claim says how long ago the person started this listening, so
a device that resumes by itself (after a phone call) or comes back from offline cannot take the music from one on which somebody pressed Play
since. The device that loses the lease is told to stop.
"""

from __future__ import annotations

import json
import sqlite3
from typing import Any

from . import refs
from .errors import ApiError
from .ids import is_id, now_ms

MAX_QUEUE = 2000
_REPEAT = {"off", "all", "one"}
#: A claim never dates a start further back than this (a client clock that jumped must not produce nonsense).
_MAX_START_AGE_MS = 365 * 24 * 3600 * 1000
# The holder counts only while its device is signed in: a revoked or removed one is nobody.
_SELECT = (
    "SELECT s.*, d.id AS holder_id, d.name AS holder_name FROM playback_state s"
    " LEFT JOIN device d ON d.id = s.active_device AND d.person = s.person AND d.revoked_at IS NULL WHERE s.person = ?"
)


def _json(row: sqlite3.Row | None) -> dict[str, Any]:
    if row is None:
        return {
            "ref": None,
            "positionMs": 0,
            "queue": [],
            "index": 0,
            "context": None,
            "shuffle": False,
            "repeat": "off",
            "playing": False,
            "activeDevice": None,
            "activeDeviceName": None,
            "activeSince": 0,
            "rev": 0,
            "updatedAt": 0,
        }
    return {
        "ref": row["ref"],
        "positionMs": row["position_ms"],
        "queue": json.loads(row["queue"]),
        "index": row["idx"],
        "context": row["context"],
        "shuffle": bool(row["shuffle"]),
        "repeat": row["repeat"],
        "playing": bool(row["playing"]),
        "activeDevice": row["holder_id"],
        "activeDeviceName": row["holder_name"],
        "activeSince": row["active_since"] if row["holder_id"] is not None else 0,
        "rev": row["rev"],
        "updatedAt": row["updated_at"],
    }


def get_state(conn: sqlite3.Connection, person: str) -> dict[str, Any]:
    return _json(conn.execute(_SELECT, (person,)).fetchone())


def put_state(conn: sqlite3.Connection, person: str, body: dict[str, Any], device: str | None) -> dict[str, Any]:
    """Writes the state and returns it. It never moves the lease (only [claim] does)."""
    current = get_state(conn, person)
    rev = body.get("rev")
    if isinstance(rev, bool) or not isinstance(rev, int):
        raise ApiError("validation", "Say which revision of the playback state this is based on (rev).")
    if rev != current["rev"]:
        raise ApiError("conflict", details={"state": current, "serverTime": now_ms()})

    ref = body.get("ref")
    if ref is not None and not is_id(ref, "sr"):
        raise ApiError("validation", "The song must be a song ref.")
    queue = body.get("queue", current["queue"])
    if not isinstance(queue, list) or len(queue) > MAX_QUEUE or not all(is_id(item, "sr") for item in queue):
        raise ApiError("validation", f"The queue is a list of up to {MAX_QUEUE} song refs.")
    position = body.get("positionMs", current["positionMs"])
    index = body.get("index", current["index"])
    repeat = body.get("repeat", current["repeat"])
    if (
        isinstance(position, bool)
        or not isinstance(position, int)
        or position < 0
        or isinstance(index, bool)
        or not isinstance(index, int)
        or index < 0
        or repeat not in _REPEAT
    ):
        raise ApiError("validation", "The position, the index or the repeat mode is not valid.")
    # A device that still names a song merged into another (N-11) writes the survivor: the queue keeps its length and its places (the index of the
    # song playing must not shift), and the saved state never holds an id that is gone.
    canon = refs.canonical_many(conn, [*queue, *([ref] if ref is not None else [])])
    queue = [canon[item] for item in queue]
    ref = canon[ref] if ref is not None else None
    # Only the holder can say it is playing: a write that arrives late, or from a client that never claimed, marks nothing as playing.
    playing = bool(body.get("playing", False)) and device is not None and device == current["activeDevice"]
    context = body.get("context")
    if context is not None and (not isinstance(context, str) or len(context) > 200):
        raise ApiError("validation", "The context is a short text.")

    conn.execute(
        "INSERT INTO playback_state (person, ref, position_ms, queue, idx, context, shuffle, repeat, playing, rev, updated_at, shareable)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(person) DO UPDATE SET ref=excluded.ref, position_ms=excluded.position_ms,"
        " queue=excluded.queue, idx=excluded.idx, context=excluded.context, shuffle=excluded.shuffle, repeat=excluded.repeat,"
        " playing=excluded.playing, rev=excluded.rev, updated_at=excluded.updated_at, shareable=excluded.shareable",
        (
            person,
            ref,
            position,
            json.dumps(queue),
            index,
            context,
            1 if body.get("shuffle") else 0,
            repeat,
            1 if playing else 0,
            current["rev"] + 1,
            now_ms(),
            # Friends may see what plays only when the device says it is not in private listening: saying nothing is not a yes (friends.py).
            1 if body.get("private") is False else 0,
        ),
    )
    return get_state(conn, person)


def claim(
    conn: sqlite3.Connection, person: str, device: str, started_ago_ms: object = 0
) -> tuple[dict[str, Any], str | None, bool]:
    """This device asks to be the one that plays, for a listening the person started [started_ago_ms] ago. Refused when the holder's listening
    was started later. Returns the state, the device that has just lost the lease (or `None`) and whether this device holds it now. The place in
    the song, `playing` and `updatedAt` stay as the last write left them: the claim's answer says where the other device was."""
    if isinstance(started_ago_ms, bool) or not isinstance(started_ago_ms, int) or started_ago_ms < 0:
        raise ApiError("validation", "startedAgoMs is the number of milliseconds since the person started this listening.")
    # With the music server's login the device is only a header: a signed-out phone, or somebody else's id, must not stop the one that plays.
    mine = conn.execute("SELECT 1 FROM device WHERE id = ? AND person = ? AND revoked_at IS NULL", (device, person)).fetchone()
    if mine is None:
        raise ApiError("validation", "Only a signed-in device can take over playback.")
    started = now_ms() - min(started_ago_ms, _MAX_START_AGE_MS)
    current = get_state(conn, person)
    holder = current["activeDevice"]
    if holder == device:
        if started <= current["activeSince"]:
            return current, None, True
    elif holder is not None and current["activeSince"] > started:
        return current, None, False
    conn.execute(
        "INSERT INTO playback_state (person, active_device, active_since, rev, updated_at) VALUES (?,?,?,1,0)"
        " ON CONFLICT(person) DO UPDATE SET active_device=excluded.active_device, active_since=excluded.active_since, rev=playback_state.rev + 1,"
        # The new device has said nothing about private listening yet.
        " shareable=CASE WHEN playback_state.active_device IS excluded.active_device THEN playback_state.shareable ELSE 0 END",
        (person, device, started),
    )
    return get_state(conn, person), holder if holder != device else None, True
