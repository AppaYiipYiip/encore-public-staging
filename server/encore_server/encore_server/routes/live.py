"""The live channel: one websocket per device (docs/17 section 5)."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import time
from collections import deque
from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from .. import jam_live, jam_store, library
from ..auth import DEVICE_STATE, hash_token, signed_out
from ..errors import ApiError
from ..ids import now_ms
from ..live import END, Connection, Shared
from ..music_names import music_account_locked
from .common import Services

log = logging.getLogger("encore_server.api")


# ------------------------------------------------------------------------------------------------ the live channel

PING_EVERY_S = 25.0
#: What a device may send in a minute (a speaker of a Jam measures the clock five times at the start and then every ten seconds): one that
#: sends more is closed. The largest frame the server reads at all, and the longest message it looks into.
MESSAGES_PER_MINUTE = 60
LARGEST_FRAME = 16 * 1024
LONGEST_MESSAGE = 200
#: The close code for a device that talks too much.
TOO_MUCH = 4429


async def live(websocket: WebSocket) -> None:
    """`/encore/live`: the first message is `{"type": "auth", "token": "ed_..."}` (a device token); then the server sends events. The one
    thing a device says afterwards is `{"type": "jam.clock", "t0": ...}`, answered with the server's time."""
    svc: Services = websocket.app.state.services
    assert svc.identity is not None
    place = jam_store.Place(svc.identity.server_id, svc.stream_key)
    await websocket.accept()
    try:
        first = await asyncio.wait_for(websocket.receive_json(), timeout=10)
        token = first.get("token") if isinstance(first, dict) and first.get("type") == "auth" else None
        if not isinstance(token, str):
            await websocket.close(code=4401, reason="device-unknown")
            return
        with svc.db.read() as conn:
            row = conn.execute(
                f"SELECT d.id AS device, d.person AS person, p.navidrome_user AS user, {DEVICE_STATE}"  # noqa: S608 - a constant
                " FROM device d JOIN person p ON p.id = d.person WHERE d.token_hash = ?",
                (hash_token(token),),
            ).fetchone()
            # A lock is the ACCOUNT's: a database from before the case rule may hold a second row of it (docs/32 AC-22).
            locked = row is not None and music_account_locked(conn, row["user"])
            cursor = library.latest_cursor(conn, row["person"]) if row else 0
        # The reason tells a newer app what the close code alone cannot: its key was ended (keep it: never sign in by
        # yourself) or this server never heard of it (a restored backup: sign in again once is what the app did before).
        if row is None:
            await websocket.close(code=4401, reason="device-unknown")
            return
        why = signed_out(row, now_ms())
        if why is None and locked:
            why = "revoked"  # the account is locked: the same answer a revoked device gets, never which row
        if why is not None:
            await websocket.close(code=4401, reason={"revoked": "device-revoked", "expired": "device-expired"}[why])
            return
    except (TimeoutError, ValueError, WebSocketDisconnect):
        await websocket.close(code=4400)
        return

    # Registered BEFORE the Jam is read below, so that no change falls between the reading and the listening.
    connection = svc.hub.attach(row["person"], row["device"])
    sending = asyncio.Lock()  # two tasks send: the events, and the answers to the clock

    async def send(frame: dict[str, Any]) -> None:
        async with sending:
            if isinstance(frame, Shared):
                await websocket.send_text(frame.text())
            else:
                await websocket.send_json(frame)

    async def answer_clock(t0: float) -> None:
        # Not through the queue: an answer that waits behind events, or is dropped with them, spoils the measurement.
        async with sending:
            if not connection.ended:
                await websocket.send_json({"type": "jam.clock", "t0": t0, "serverMs": now_ms()})

    closed: asyncio.Task[None] | None = None
    waiting: asyncio.Task[dict[str, Any]] | None = None
    try:
        await send({"type": "hello", "serverTime": now_ms(), "cursor": str(cursor)})
        # The device's side is listened to as well as the queue: a phone that goes away, and uvicorn's own "this connection is ending" when the
        # server is asked to stop, arrive as a disconnect message, and the handler must end THEN, not at the next ping (B-129: a stop with one
        # phone connected waited for the 25 s ping, past Docker's 10 s grace, and ended in SIGKILL; a device that had gone stayed on the hub as
        # "listening").
        closed = asyncio.create_task(_listen(websocket, svc, place, connection, answer_clock))
        try:
            owed = await asyncio.to_thread(jam_live.at_hello, svc.db, svc.hub, place, row["person"], row["device"])
        except ApiError:
            connection.ended = True  # signed out since the channel was opened
            owed = None
        except Exception:  # noqa: BLE001 - the channel carries more than Jams
            log.exception("could not read a connected device's Jam")
            owed = None
        if owed is not None and not connection.ended:
            await send(owed)
        while True:
            if connection.ended:
                async with sending:
                    # signed out, revoked, locked or removed (AUDIT B5): the same reason the first check gives, so a newer app
                    # never takes an ended device for one it may sign in again by itself
                    await websocket.close(
                        code=connection.close_code,
                        reason="device-revoked" if connection.close_code == 4401 else None,
                    )
                return
            if waiting is None:
                waiting = asyncio.create_task(connection.queue.get())
            await asyncio.wait({waiting, closed}, timeout=PING_EVERY_S, return_when=asyncio.FIRST_COMPLETED)
            if closed.done():
                return  # an event that came with it is not lost: the device asks for what it missed by its cursor when it connects again
            if waiting.done():
                event = svc.hub.resolve(connection, waiting.result())
                waiting = None
            else:
                event = {"type": "ping", "serverTime": now_ms()}
            if connection.ended or event is END:
                connection.ended = True
                continue
            if event is not None:
                await send(event)
    except WebSocketDisconnect:
        pass
    finally:
        if closed is not None:
            closed.cancel()
        if waiting is not None:
            waiting.cancel()
        svc.hub.detach(connection)


async def _listen(
    websocket: WebSocket,
    svc: Services,
    place: jam_store.Place,
    connection: Connection,
    answer_clock: Callable[[float], Awaitable[None]],
) -> None:
    """Reads what the device sends until its side closes the socket or the connection ends. Every message counts against the pace; the only one
    that means anything is `jam.clock`. It is answered at once (the answer carries one time of the server, so whatever it waited for would
    spoil every measurement); whether the device is still signed in is checked beside the reading, one check at a time."""
    heard: deque[float] = deque()
    checking: asyncio.Task[None] | None = None
    try:
        while True:
            message = await websocket.receive()
            if message["type"] == "websocket.disconnect":
                return
            if connection.ended:
                continue
            now = time.monotonic()
            heard.append(now)
            while now - heard[0] > 60:
                heard.popleft()
            if len(heard) > MESSAGES_PER_MINUTE:
                svc.hub.close(connection, TOO_MUCH)
                continue
            t0 = _clock_asked(message.get("text"))
            if t0 is None:
                continue
            await answer_clock(t0)
            if checking is None or checking.done():
                checking = asyncio.create_task(_check_still_signed_in(svc, place, connection))
    except (RuntimeError, WebSocketDisconnect):
        return  # the socket is already closed
    finally:
        if checking is not None:
            checking.cancel()


async def _check_still_signed_in(svc: Services, place: jam_store.Place, connection: Connection) -> None:
    """A channel is only checked when it opens: a device that has been signed out since leaves its Jam and the channel closes."""
    if connection.device is None:
        return
    try:
        over = await asyncio.to_thread(
            jam_live.signed_out_on_the_channel, svc.db, svc.hub, place, connection.person, connection.device
        )
    except Exception:  # noqa: BLE001 - a busy database must not end the channel; the next message asks again
        log.exception("could not check a device on the live channel")
        return
    if over:
        svc.hub.close(connection, 4401)


def _clock_asked(text: str | None) -> float | None:
    """The `t0` of a `jam.clock` message, or `None` for anything else."""
    if text is None or len(text) > LONGEST_MESSAGE:
        return None
    try:
        said = json.loads(text)
    except (ValueError, RecursionError):
        return None
    if not isinstance(said, dict) or said.get("type") != "jam.clock":
        return None
    t0 = said.get("t0")
    if isinstance(t0, bool) or not isinstance(t0, (int, float)) or not math.isfinite(t0):
        return None
    return t0
