"""Higher-quality songs for the admin page (P4-04, docs/35 "Yours"): how things stand, slskd's address and key, finding a song and asking for its lossless copy.

Owner only, a 404 to a public request. **No answer holds a key**, and only `admin/soulseek/account` holds the Soulseek password of Encore's own slskd, when the
owner asks to see it. Switching it on and off is the add-on's own route (`PUT admin/addons/lossless`, with the warning); `admin/soulseek/setup` sets up "runs".
The `encore soulseek` command is the other door onto the same service (`ops/soulseek.py`).
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from ..auth import Principal
from ..errors import ApiError
from ..lossless.service import Lossless
from .common import API_PREFIX, _ok, get_principal, json_body, refuse_public, require_owner, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


def _service(request: Request) -> Lossless:
    found = services(request).lossless
    if found is None:
        raise ApiError("conflict", "This server cannot get higher-quality songs.")
    return found


def _private(payload: dict[str, Any]) -> JSONResponse:
    answer = _ok(payload)
    answer.headers["Cache-Control"] = "no-store"
    return answer


@router.get("/admin/soulseek")
def soulseek_status(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _private(_service(request).status())


@router.post("/admin/soulseek/connect")
def soulseek_connect(
    request: Request,
    # the guards first: a public request gets the 404 of an unknown route before the body is read
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    require_owner(p)
    service = _service(request)
    service.connect(
        body.get("address"),
        body.get("key"),
        by=p.person_id,
        risk_version=body.get("riskTextVersion"),
        check=body.get("check") is True,
    )
    log.info("slskd's address and key were saved by %s", p.person_id)
    return _private(service.status())


@router.post("/admin/soulseek/setup")
def soulseek_setup(
    request: Request,
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    """Turns "runs" on: Encore runs slskd itself (docs/35). The body says which warning the owner accepted, the account (or neither: one is made) and the sharing."""
    require_owner(p)
    service = _service(request)
    service.setup(
        risk_version=body.get("riskTextVersion"),
        name=body.get("name"),
        password=body.get("password"),
        share=body.get("share"),
        folder=body.get("folder"),
        by=p.person_id,
    )
    log.info("the Soulseek program was set up and switched on by %s", p.person_id)
    return _private(service.status())


@router.post("/admin/soulseek/share")
def soulseek_share(
    request: Request,
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    """Changes what Encore's own slskd shares, leaving the account as it is."""
    require_owner(p)
    service = _service(request)
    service.change_share(body.get("share"), body.get("folder"), by=p.person_id)
    log.info("what is shared on Soulseek was changed by %s", p.person_id)
    return _private(service.status())


@router.post("/admin/soulseek/reconnect")
def soulseek_reconnect(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    service = _service(request)
    service.reconnect(by=p.person_id)
    return _private(service.status())


@router.get("/admin/soulseek/folders")
def soulseek_folders(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    """The folders of the music folder that can be shared."""
    require_owner(p)
    return _private({"folders": _service(request).folders()})


@router.get("/admin/soulseek/account")
def soulseek_account(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    """The Soulseek name and password of Encore's own slskd, for the owner who asks to see them."""
    require_owner(p)
    return _private(_service(request).account())


@router.get("/admin/soulseek/songs")
def soulseek_songs(
    request: Request, q: str = Query("", max_length=200), _: None = Depends(refuse_public), p: Principal = Depends(get_principal)
) -> JSONResponse:
    require_owner(p)
    return _private({"items": _service(request).find_songs(q)})


@router.post("/admin/soulseek/get")
def soulseek_get(
    request: Request,
    _: None = Depends(refuse_public),
    p: Principal = Depends(get_principal),
    body: dict[str, Any] = Depends(json_body),
) -> JSONResponse:
    require_owner(p)
    return _private({"request": _service(request).want(body.get("ref"), by=p.person_id)})
