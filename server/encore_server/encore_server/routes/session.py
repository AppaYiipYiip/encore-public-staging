"""Signing in and out, who I am, and my devices (docs/17 section 2, docs/32)."""

from __future__ import annotations

import logging
import secrets
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import (
    jam_store,
    library,
)
from ..accounts import LoginGuard
from ..auth import (
    Principal,
    issue_device,
    subsonic_credentials,
    subsonic_token,
)
from ..errors import ApiError
from ..ids import now_ms
from ..jam_live import tell
from ..music_names import music_account_locked, person_of_music_user
from .common import (
    API_PREFIX,
    LOCKED,
    LOCKED_REASON,
    NOT_INVITED,
    _ok,
    _refuse_locked,
    accounts_of,
    client_address,
    get_principal,
    json_body,
    limiter_of,
    music_name,
    peer_class_of,
    services,
)
from .jam import place_of

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)

#: The longest name the music server's login check takes (`auth.subsonic_credentials`).
MAX_LOGIN_NAME = 64


@router.post("/auth/login")
def login(request: Request, body: dict[str, Any] = Depends(json_body)) -> JSONResponse:
    """Signs in with the music server's login, once: the password is turned into a Subsonic token, checked, and dropped. The app keeps
    the device token it gets back instead. Wrong passwords are slowed (five a minute for one name from one address, thirty for one address)
    and never lock anybody: a lock is only the owner's own act (AUDIT B2)."""
    return _sign_in(request, body)


def _sign_in(request: Request, body: dict[str, Any], *, status: int = 200) -> JSONResponse:
    """The sign-in itself, also what a join asked again after a lost answer comes to (B15): the music server's login is checked, wrong ones are
    slowed per name and address, and a device comes back."""
    svc = services(request)
    user = body.get("username")
    password = body.get("password")
    if not isinstance(user, str) or not isinstance(password, str) or not user or not password:
        raise ApiError("validation", "Enter your username and password.")
    # No account has a name this long, and the guess limits keep every name that was tried: refused before one can be stored.
    if len(user) > MAX_LOGIN_NAME:
        raise ApiError("unauthorized", "The username or the password was not accepted.")
    address = client_address(request)
    guard = LoginGuard(limiter_of(request))
    salt = secrets.token_hex(6)
    token = subsonic_token(password, salt)
    with guard.begin(user, address, token, salt):  # a slot while the music server is asked (P3-34 slice 2d)
        _refuse_locked(svc, user)
        if subsonic_credentials({"u": user, "t": token, "s": salt}, {}) is None or not svc.verifier.verify(user, token, salt):
            guard.failed(user, address)
            accounts_of(request).failed_login(user)
            raise ApiError("unauthorized", "The username or the password was not accepted.")
    name = body.get("deviceName") if isinstance(body.get("deviceName"), str) else "Phone"
    kind = body.get("deviceKind") if isinstance(body.get("deviceKind"), str) else "phone"
    version = body.get("appVersion") if isinstance(body.get("appVersion"), str) else None
    seen_as = peer_class_of(request)
    # The music server is asked OUTSIDE the write transaction below: a slow answer must not hold the write lock (B-18). Both answers are
    # only needed when this sign-in is about to make the person; `ensure_person` looks again inside its own transaction.
    with svc.db.read() as conn:
        # The music server's own account name rule: another case of the same name is the same person, so no second row is
        # made and a music-server administrator is not asked about again (which was how a locked person came back as an owner).
        existing = person_of_music_user(conn, user)
    if existing is None and svc.settings.own_music_server:
        raise ApiError("forbidden", NOT_INVITED)
    admin = existing is None and svc.verifier.is_admin(user, token, salt)
    shown = music_name(svc, user) if existing is None else None
    with svc.db.tx() as conn:
        person = library.ensure_person(conn, user, admin=admin, display_name=shown)
        # Any row of the account, not only the one chosen: a lock is the account's (and checked here again, inside the
        # write, so a lock made a moment ago cannot leave a new device behind).
        if music_account_locked(conn, user):
            raise ApiError("forbidden", LOCKED, details={"reason": LOCKED_REASON})
        conn.execute("UPDATE person SET failed_logins = 0 WHERE id = ?", (person["id"],))
        device_id, device_token = issue_device(conn, person["id"], str(name), str(kind), version, peer_class=seen_as)
        return _ok(
            {
                "deviceToken": device_token,
                "device": {"id": device_id, "name": str(name)},
                "person": {"id": person["id"], "name": person["display_name"], "role": person["role"]},
            },
            status,
        )


@router.post("/auth/logout")
def logout(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    if p.device_id is not None:
        told = jam_store.Told()
        with services(request).db.tx() as conn:
            # The device id may come from a header sent with the music server's login: it only counts when it is this person's own device.
            done = conn.execute(
                "UPDATE device SET revoked_at = ? WHERE id = ? AND person = ? AND revoked_at IS NULL",
                (now_ms(), p.device_id, p.person_id),
            )
            if done.rowcount:
                told = jam_store.reconcile_person(conn, place_of(request), p.person_id)
        services(request).hub.end(p.person_id, device=p.device_id)
        tell(services(request).hub, told)
    return _ok()


@router.get("/me")
def me(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        row = conn.execute("SELECT * FROM person WHERE id = ?", (p.person_id,)).fetchone()
        return _ok(
            {
                "id": row["id"],
                "name": row["display_name"],
                "username": row["navidrome_user"],
                "role": row["role"],
                "explicitOk": bool(row["explicit_ok"]),
                "noAiMusic": bool(row["no_ai_music"]),
                "federationOk": bool(row["federation_ok"]),
            }
        )


@router.get("/me/devices")
def devices(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        rows = conn.execute(
            "SELECT id, name, kind, app_version, created_at, last_seen FROM device WHERE person = ? AND revoked_at IS NULL ORDER BY created_at",
            (p.person_id,),
        )
        return _ok(
            {
                "items": [
                    {
                        "id": r["id"],
                        "name": r["name"],
                        "kind": r["kind"],
                        "appVersion": r["app_version"],
                        "createdAt": r["created_at"],
                        "lastSeen": r["last_seen"],
                        "thisDevice": r["id"] == p.device_id,
                    }
                    for r in rows
                ]
            }
        )


@router.delete("/me/devices/{device_id}")
def revoke_device(device_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    told = jam_store.Told()
    with services(request).db.tx() as conn:
        done = conn.execute(
            "UPDATE device SET revoked_at = ? WHERE id = ? AND person = ? AND revoked_at IS NULL",
            (now_ms(), device_id, p.person_id),
        )
        if done.rowcount:
            told = jam_store.reconcile_person(conn, place_of(request), p.person_id)
    services(request).hub.end(p.person_id, device=device_id)  # its live connection closes too (AUDIT B5)
    tell(services(request).hub, told)
    return _ok()
