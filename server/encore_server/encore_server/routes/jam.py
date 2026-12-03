"""The Jam's HTTP calls (docs/tasks/P4-full-feature-set.md "P4-02 · The contract" and "Slice 2a and 2b"; docs/17). The live channel and the `jam`
feature come with slice 2b: until then no client is told a Jam exists."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import jam, jam_store
from ..auth import Principal, bearer_token
from ..errors import ApiError
from ..live import Hub
from .common import API_PREFIX, _ok, client_address, get_principal, json_body, limiter_of, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)

#: Tries at a join code, per minute: for one device, for one address (kept in memory only, P3-34) and for the whole server.
JOIN_TRIES_PER_DEVICE = 10
JOIN_TRIES_PER_ADDRESS = 30
JOIN_TRIES_PER_SERVER = 200
#: Changes one device can make to a Jam in a minute (each rewrites its state and is sent to everybody in it).
CHANGES_PER_DEVICE = 240


def jam_device(request: Request) -> Principal:
    """A Jam is for signed-in devices: the music server's login with a device named in a header proves nothing about the device."""
    if bearer_token(request.headers.get("authorization")) is None:
        raise ApiError("unauthorized", "A Jam needs this device to be signed in as a device.")
    return get_principal(request)


def place_of(request: Request) -> jam_store.Place:
    svc = services(request)
    assert svc.identity is not None
    return jam_store.Place(svc.identity.server_id, svc.stream_key)


def tell(hub: Hub, told: jam_store.Told) -> None:
    """After the commit: a device that took a person's one-device lease for a Jam is announced as any other takeover."""
    for person, device, previous, state in told.claims:
        hub.publish(person, {"type": "playback.changed", "state": state}, except_device=device)
        if previous is not None:
            hub.publish(
                person, {"type": "device.takeover", "by": device, "name": state["activeDeviceName"]}, only_device=previous
            )


def _answer(
    place: jam_store.Place, state: dict[str, Any] | None, device: str, *, code: str | None = None, status: int = 200
) -> JSONResponse:
    attached = state is not None and any(d["device"] == place.ident(device) for m in state["members"] for d in m["devices"])
    payload: dict[str, Any] = {"jam": None if state is None else jam.snapshot(state), "attached": attached}
    if code is not None:
        payload["code"] = code
    return _ok(payload, status=status)


def _within_pace(request: Request, p: Principal) -> None:
    limiter_of(request).refuse(f"jam-change:{_device(p)}", CHANGES_PER_DEVICE, 60)


def _device(p: Principal) -> str:
    assert p.device_id is not None  # jam_device lets only a device token through
    return p.device_id


@router.post("/jams")
def create_jam(request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, code, told = jam_store.create(conn, place, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, _device(p), code=code, status=201)


@router.post("/jams/join")
def join_jam(request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)) -> JSONResponse:
    limiter = limiter_of(request)
    limiter.refuse(f"jam-code-device:{_device(p)}", JOIN_TRIES_PER_DEVICE, 60)
    limiter.refuse(f"jam-code-address:{client_address(request)}", JOIN_TRIES_PER_ADDRESS, 60)
    limiter.refuse("jam-code-server", JOIN_TRIES_PER_SERVER, 60)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.join(conn, place, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, _device(p))


@router.get("/jams/current")
def current_jam(request: Request, p: Principal = Depends(jam_device)) -> JSONResponse:
    place = place_of(request)
    svc = services(request)
    with svc.db.read() as conn:  # every client asks after a reconnect: reads must not queue behind writers (B-10)
        state, stale = jam_store.look(conn, place, p.person_id, _device(p))
    if stale:  # somebody in it may not be any more (a command-line tool signed them out): take them out, then answer
        with svc.db.tx() as conn:
            state, told = jam_store.current(conn, place, p.person_id, _device(p))
        tell(svc.hub, told)
    return _answer(place, state, _device(p))


@router.post("/jams/{jam_id}/me")
def attach_to_jam(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.attach(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, _device(p))


@router.put("/jams/{jam_id}/me")
def change_in_jam(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.change(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, _device(p))


@router.delete("/jams/{jam_id}/me")
def leave_jam(jam_id: str, request: Request, p: Principal = Depends(jam_device)) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.detach(conn, place, jam_id, p.person_id, _device(p))
    tell(services(request).hub, told)
    # Somebody who has left is shown nothing more of it.
    still_in = jam.member(state, place.ident(p.person_id)) is not None and not state["ended"]
    return _answer(place, state if still_in else None, _device(p))


@router.post("/jams/{jam_id}/commands")
def jam_command(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, code, told = jam_store.command(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, _device(p), code=code)
