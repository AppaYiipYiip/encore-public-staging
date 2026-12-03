"""The one playback state a person's devices share, and taking it over (docs/17 section 5)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import (
    jam_store,
    playback,
)
from ..auth import (
    Principal,
)
from ..errors import ApiError
from ..jam_live import tell
from .common import API_PREFIX, _ok, get_principal, json_body, optional_body, services
from .jam import place_of

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


# ------------------------------------------------------------------------------------------------ playback


@router.get("/playback")
def get_playback(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok({"state": playback.get_state(conn, p.person_id)})


@router.put("/playback")
def put_playback(
    request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    svc = services(request)
    with svc.db.tx() as conn:
        state = playback.put_state(conn, p.person_id, body, p.device_id)
    svc.hub.publish(p.person_id, {"type": "playback.changed", "state": state}, except_device=p.device_id)
    return _ok({"state": state})


@router.post("/playback/claim")
def claim_playback(
    request: Request, body: dict[str, Any] = Depends(optional_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    """This device asks to be the one that plays (`startedAgoMs`: since when the person has wanted that; 0, a press made now)."""
    if p.device_id is None:
        raise ApiError("validation", "Only a signed-in device can take over playback.")
    svc = services(request)
    told = jam_store.Told()
    with svc.db.tx() as conn:
        state, previous, claimed = playback.claim(conn, p.person_id, p.device_id, body.get("startedAgoMs", 0))
        if claimed:  # playing alone here: the person's other device stops being a speaker of a Jam (P4-02)
            told = jam_store.claimed_alone(conn, place_of(request), p.person_id, p.device_id)
    if claimed:
        svc.hub.publish(p.person_id, {"type": "playback.changed", "state": state}, except_device=p.device_id)
    if previous is not None:
        taken = {"type": "device.takeover", "by": p.device_id, "name": state["activeDeviceName"]}
        svc.hub.publish(p.person_id, taken, only_device=previous)
    tell(svc.hub, told)
    return _ok({"state": state, "claimed": claimed})
