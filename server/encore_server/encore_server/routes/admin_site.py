"""The admin site: its pages, its files and the first admin route (docs/36 section 2; `15` section 4).

Everything here answers **404 to a public request** (the same answer an unknown route of ours gets), is registered before the music server's catch-all, and lives under
`/encore/` (the namespace the gateway keeps for Encore). Two short addresses, `/admin` and `/setup`, are explicit redirects so that what a Host is told to type works.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from .. import web
from ..auth import WEB_SESSION_IDLE_MS, WEB_SESSION_LIFETIME_MS, Principal
from ..errors import ApiError
from .common import API_PREFIX, _ok, get_principal, refuse_public, require_owner, services

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


def _private(payload: dict[str, Any]) -> JSONResponse:
    """An owner-only answer: no browser or cache between may keep it (it holds the owner's own facts, a folder or an address)."""
    answer = _ok(payload)
    answer.headers["Cache-Control"] = "no-store"
    return answer


@router.get("/admin/session")
def admin_session(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    """Who the admin page is signed in as, and how long this browser stays signed in. Owner only. A device that is not a browser (a phone that signed in to the
    page by a pairing, later) has no end: `session` says so."""
    require_owner(p)
    session: dict[str, Any] = {"kind": "device", "idleMs": None, "expiresAt": None}
    with services(request).db.read() as conn:
        row = (
            conn.execute(
                "SELECT kind, created_at, last_seen FROM device WHERE id = ? AND person = ?", (p.device_id, p.person_id)
            ).fetchone()
            if p.device_id
            else None
        )
        person = conn.execute("SELECT display_name FROM person WHERE id = ?", (p.person_id,)).fetchone()
    if row is not None and row["kind"] == "web":
        seen = row["last_seen"] if row["last_seen"] is not None else row["created_at"]
        session = {
            "kind": "browser",
            "idleMs": WEB_SESSION_IDLE_MS,
            "expiresAt": min(row["created_at"] + WEB_SESSION_LIFETIME_MS, seen + WEB_SESSION_IDLE_MS),
        }
    return _private(
        {
            "person": {"id": p.person_id, "name": person["display_name"] if person else p.navidrome_user, "role": p.role},
            "session": session,
        }
    )


def in_container() -> bool:
    """Whether this server runs in a container (Docker writes `/.dockerenv`). Its music folder is then the path INSIDE the
    container, mounted from a folder on the computer: the two must never be shown as the same place."""
    return Path("/.dockerenv").exists()


@router.get("/admin/start")
def admin_start(request: Request, _: None = Depends(refuse_public), p: Principal = Depends(get_principal)) -> JSONResponse:
    """The "What now" page's facts after the owner's account is made: the phone app's address (the owner's `ENCORE_APP_URL`, empty
    when there is none) and the music folder with how many songs the music server's scanner found. Owner only, home only."""
    require_owner(p)
    svc = services(request)
    music = svc.music
    status = music.scan_status(quiet=True) if music is not None and music.configured else None
    raw = status.get("count") if status else None
    try:
        songs = int(raw) if raw is not None else None
    except (TypeError, ValueError):
        songs = None
    return _private(
        {
            "appUrl": svc.settings.app_url,
            "music": {
                "folder": str(svc.settings.music_dir),
                "insideContainer": in_container(),
                "songs": songs,
                "scanning": bool(status.get("scanning")) if status is not None else None,
            },
        }
    )


def admin_page(request: Request) -> Response:
    """`GET /encore/admin`: the page of the admin site. It holds no data: everything it shows it asks the admin routes for, signed in."""
    refuse_public(request)
    body = web.page("admin")
    assert body is not None
    return HTMLResponse(body if request.method != "HEAD" else b"", headers=web.PAGE_HEADERS)


def web_file(path: str, request: Request) -> Response:
    """`GET /encore/web/{path}`: a script, a stylesheet or a font of the site (a path that is not one is the same 404 as any unknown route)."""
    refuse_public(request)
    found = web.asset(path)
    if found is None:
        raise ApiError("not_found")
    body, kind = found
    return Response(content=body if request.method != "HEAD" else b"", media_type=kind, headers=web.ASSET_HEADERS)


def short_admin(request: Request) -> Response:
    """`GET /admin`: the address a Host types. To the page, which is the same for a public request as any unknown path: 404."""
    refuse_public(request)
    return RedirectResponse("/encore/admin", status_code=302, headers={"Cache-Control": "no-store"})
