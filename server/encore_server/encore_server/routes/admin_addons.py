"""The add-ons: list them, change one's state (docs/35, docs/36 section 4). Owner only, a 404 to a public request, and the operation is `ops/addon.py` (the `encore addon`
command is the other door onto it)."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from starlette.background import BackgroundTask

from ..addons import AddOn
from ..addons.model import RUNS
from ..auth import Principal
from ..errors import ApiError
from ..ops import addon as ops_addon
from .common import API_PREFIX, _ok, get_principal, json_body, refuse_public, require_owner, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


def running_by(request: Request) -> ops_addon.Running:
    settings = services(request).settings
    return lambda addon: addon.running(settings)


@router.get("/admin/addons")
def list_addons(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _ok(_listing(request))


def _listing(request: Request) -> dict[str, Any]:
    svc = services(request)
    return {
        "items": ops_addon.list_addons(svc.db, running_by(request), svc.settings.data_dir),
        "selfRestart": getattr(request.app.state, "restart", None) is not None,
        "restartHow": "sudo encore restart",
    }


@router.post("/admin/addons/choose")
def choose_addons(
    request: Request,
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    """The cards: stores several switches together, then restarts the server by itself when something is waiting for it (it reads these when it starts). Where it
    cannot restart itself, `restartNeeded` stays on the items and `restartHow` says what to type."""
    require_owner(p)
    states, versions = body.get("states"), body.get("riskTextVersions", {})
    if not isinstance(states, dict) or not isinstance(versions, dict):
        raise ApiError("validation", "Send the switches as states.")
    ops_addon.choose(services(request).db, running_by(request), states, by=p.person_id, risk_text_versions=versions)
    log.info("add-ons chosen by %s: %s", p.person_id, ", ".join(f"{k}={v}" for k, v in states.items()) or "no change")
    listing = _listing(request)
    restart = getattr(request.app.state, "restart", None)
    restarting = restart is not None and any(i["restartNeeded"] for i in listing["items"])
    answer = _ok({**listing, "restarting": restarting})
    if restart is not None and restarting:
        answer.background = BackgroundTask(restart)  # after the answer is sent
    return answer


@router.put("/admin/addons/{addon_id}")
def put_addon(
    addon_id: str,
    request: Request,
    # The guards in this order: a public request gets the 404 of an unknown route before the body is read (and before
    # it is told to sign in); only a signed-in owner meets a 400 for a body that is not JSON.
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    require_owner(p)
    svc = services(request)
    if addon_id == "lossless" and body.get("state") == RUNS and svc.lossless is not None:
        svc.lossless.bring_program(body.get("riskTextVersion"), by=p.person_id)
    item = ops_addon.set_state(
        svc.db,
        running_by(request),
        addon_id,
        body.get("state"),
        by=p.person_id,
        risk_text_version=body.get("riskTextVersion"),
        address=body.get("address"),
        path=body.get("path"),
        data_dir=svc.settings.data_dir,
    )
    log.info("add-on %s chosen as %s by %s", addon_id, item["state"], p.person_id)
    return _ok({"addon": item})


__all__: list[str] = ["AddOn", "router"]
