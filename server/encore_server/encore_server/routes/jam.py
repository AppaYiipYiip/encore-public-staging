"""The Jam's HTTP calls (docs/tasks/P4-full-feature-set.md "P4-02 · The contract" and "Slice 2a and 2b"; docs/17). What the others in a Jam hear of
a call goes over the live channel (`jam_live.py`)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response

from .. import jam, jam_page, jam_store, join_page, prepare
from ..auth import Principal, bearer_token
from ..errors import ApiError
from ..jam_live import tell
from ..notifications import JAM_INVITE
from .common import (
    API_PREFIX,
    _ok,
    client_address,
    get_principal,
    json_body,
    limiter_of,
    notifications_of,
    require_owner,
    services,
)

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)

#: Tries at a join code, per minute: for one device, for one address (kept in memory only, P3-34) and for the whole server.
JOIN_TRIES_PER_DEVICE = 10
JOIN_TRIES_PER_ADDRESS = 30
JOIN_TRIES_PER_SERVER = 200
#: Changes one person can make to a Jam in a minute, from however many devices (each rewrites its state and is sent to everybody in it).
CHANGES_PER_PERSON = 240


def jam_device(request: Request) -> Principal:
    """A Jam is for signed-in devices: the music server's login with a device named in a header proves nothing about the device."""
    if bearer_token(request.headers.get("authorization")) is None:
        raise ApiError("unauthorized", "A Jam needs this device to be signed in as a device.")
    return get_principal(request)


def place_of(request: Request) -> jam_store.Place:
    svc = services(request)
    assert svc.identity is not None
    return jam_store.Place(svc.identity.server_id, svc.stream_key)


def _answer(
    place: jam_store.Place, state: dict[str, Any] | None, p: Principal, *, code: str | None = None, status: int = 200
) -> JSONResponse:
    """The Jam as it is (or none), who is asking (a device that is not attached has no other way to find its person in it), and whether this
    device is attached."""
    device = _device(p)
    attached = state is not None and any(d["device"] == place.ident(device) for m in state["members"] for d in m["devices"])
    payload: dict[str, Any] = {
        "jam": None if state is None else jam.snapshot(state),
        "attached": attached,
        "you": place.ident(p.person_id),
    }
    if code is not None:
        payload["code"] = code
    return _ok(payload, status=status)


def _within_pace(request: Request, p: Principal) -> None:
    limiter_of(request).refuse(f"jam-change:{p.person_id}", CHANGES_PER_PERSON, 60)


def _make_ready(request: Request, p: Principal, told: jam_store.Told) -> None:
    """The songs a call has just made the Jam's next ones are asked to be made ready (B-157): the phones ask only when they load a song, so one
    added while a song plays waited until its own turn. The server holds the queue, so this serves any client. A nicety: a press never fails for it."""
    svc = services(request)
    if not told.coming or svc.scheduler is None or not svc.scheduler.handles("prepare"):
        return
    try:
        with svc.db.tx() as conn:
            prepare.ask(svc.scheduler, conn, told.coming, p.person_id)
    except Exception:  # noqa: BLE001 - the press is done and answered whatever happens here
        log.exception("could not ask for the Jam's next songs to be made ready")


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
    _make_ready(request, p, told)
    return _answer(place, state, p, code=code, status=201)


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
    return _answer(place, state, p)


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
    return _answer(place, state, p)


@router.post("/jams/{jam_id}/invites")
def invite_to_jam(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    """Asks a person of this server into the Jam: they find it in What's new. Owner only, as the list of people is."""
    require_owner(p)
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        invited, inviter, told = jam_store.invite(conn, place, jam_id, p.person_id, _device(p), body.get("person"))
    tell(services(request).hub, told)
    # after the commit; a second invitation to the same Jam makes no second card
    notifications_of(request).tell(invited, "jam", f"{inviter} invited you to a Jam", dedupe=f"{JAM_INVITE}{jam_id}")
    return _ok({"invited": True})


@router.post("/jams/{jam_id}/invites/accept")
def accept_jam_invite(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.accept(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, p)


@router.post("/jams/{jam_id}/invites/decline")
def decline_jam_invite(jam_id: str, request: Request, p: Principal = Depends(jam_device)) -> JSONResponse:
    _within_pace(request, p)
    with services(request).db.tx() as conn:
        declined = jam_store.decline(conn, jam_id, p.person_id, _device(p))
    if declined is not None:
        inviter, name = declined
        services(request).hub.publish(inviter, {"type": "jam.declined", "id": jam_id, "name": name})
    return _ok({})


@router.post("/jams/{jam_id}/me")
def attach_to_jam(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.attach(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, p)


@router.put("/jams/{jam_id}/me")
def change_in_jam(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.change(conn, place, jam_id, p.person_id, _device(p), body)
    tell(services(request).hub, told)
    return _answer(place, state, p)


@router.delete("/jams/{jam_id}/me")
def leave_jam(jam_id: str, request: Request, everywhere: bool = Query(False), p: Principal = Depends(jam_device)) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        state, told = jam_store.detach(conn, place, jam_id, p.person_id, _device(p), everywhere=everywhere)
    tell(services(request).hub, told)
    # Somebody who has left is shown nothing more of it.
    still_in = jam.member(state, place.ident(p.person_id)) is not None and not state["ended"]
    return _answer(place, state if still_in else None, p)


@router.post("/jams/{jam_id}/commands")
def jam_command(
    jam_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(jam_device)
) -> JSONResponse:
    _within_pace(request, p)
    place = place_of(request)
    with services(request).db.tx() as conn:
        hub = services(request).hub
        state, code, told = jam_store.command(conn, place, jam_id, p.person_id, _device(p), body, hub.connected)
    tell(services(request).hub, told)
    _make_ready(request, p, told)
    return _answer(place, state, p, code=code)


def link_page(code: str, request: Request, key: str | None = Query(None, alias="id")) -> Response:
    """`GET /encore/jam/{code}`: what a browser shows for a Jam's link. Public. It reads nothing about any Jam (`jam_page.py`), so it has no limit of its own.
    The link's key must be this server's own, which `/info` tells anybody: a link made on another server is not a Jam here, and the page must not say it is."""
    svc = services(request)
    ours = None if svc.identity is None else svc.identity.server_id
    if ours is None or key != ours or not jam_page.CODE_SHAPE.fullmatch(code):
        return HTMLResponse(jam_page.NOT_A_LINK_PAGE, status_code=404, headers=join_page.HEADERS)
    origin = join_page.public_origin(request.headers.get("host"), request.headers.get("x-forwarded-proto"), request.url.scheme)
    page = jam_page.link_page(server_name=svc.settings.server_name, code=code, key=ours, origin=origin)
    return HTMLResponse(page, headers=join_page.HEADERS)
