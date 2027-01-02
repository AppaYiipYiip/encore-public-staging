"""People: invitations, joining, accounts, passwords, notifications, and the page an invitation link opens (docs/17 section 2, docs/32, W-05)."""

from __future__ import annotations

import logging
import re
import secrets
from typing import Any
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response

from .. import (
    jam_store,
    library,
)
from .. import join_page as join_pages
from .. import reset_page as reset_pages
from ..accounts import LoginGuard
from ..auth import (
    Principal,
    forget_credentials,
    subsonic_token,
)
from ..config import clean_url
from ..errors import ApiError
from ..ids import now_ms
from ..jam_live import tell
from ..migration import SubsonicUser, bring_over_once
from ..music_names import music_user_key, people_of_music_user
from ..notifications import DEFAULT_PAGE, MAX_PAGE
from .common import (
    API_PREFIX,
    _changed,
    _ok,
    accounts_of,
    check_music_login,
    client_address,
    get_principal,
    json_body,
    limiter_of,
    notifications_of,
    optional_body,
    require_owner,
    services,
)
from .jam import place_of
from .session import _sign_in, me

log = logging.getLogger("encore_server.api")

router = APIRouter(prefix=API_PREFIX)


# ------------------------------------------------------------------------------------------------ people


@router.get("/invites/check")
def check_invite(request: Request, code: str = "") -> JSONResponse:
    """What the join screen shows for a code before a name is chosen (no sign-in: the code is the key)."""
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 20, 60)
    return _ok(accounts_of(request).check_invite(code))


@router.get("/notifications")
def list_notifications(
    request: Request, since: str = "0", limit: int = DEFAULT_PAGE, p: Principal = Depends(get_principal)
) -> JSONResponse:
    """The bell: the person's news, newest first (docs/tasks P2-15). `since` is the cursor the last answer gave."""
    cursor = library.cursor_number(since)
    if not 1 <= limit <= MAX_PAGE:
        raise ApiError("validation", f"Ask for between 1 and {MAX_PAGE} items.")
    return _ok(notifications_of(request).list(p.person_id, since=cursor, limit=limit))


@router.post("/notifications/read")
def read_notifications(
    request: Request, body: dict[str, Any] = Depends(optional_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    """Marks the news read, all of it or up to an id (`upTo`); safe to repeat."""
    up_to = body.get("upTo")
    if up_to is not None and (not isinstance(up_to, int) or isinstance(up_to, bool) or up_to < 0):
        raise ApiError("validation", "`upTo` is the id of an item.")
    return _ok({"unread": notifications_of(request).mark_read(p.person_id, up_to)})


@router.post("/invites")
def create_invite(
    request: Request, body: dict[str, Any] = Depends(optional_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    require_owner(p)
    return _ok({"invite": accounts_of(request).create_invite(p.person_id, role=body.get("role"), note=body.get("note"))}, 201)


@router.get("/invites")
def list_invites(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _ok({"items": accounts_of(request).list_invites()})


@router.delete("/invites/{invite_id}")
def revoke_invite(invite_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _ok({"revoked": accounts_of(request).revoke_invite(invite_id)})


@router.post("/auth/join")
def join(request: Request, body: dict[str, Any] = Depends(json_body)) -> JSONResponse:
    """The invited person's first sign-in: a name and a password of their own, an account on the music server, a device token back."""
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 10, 60)
    name = body.get("deviceName") if isinstance(body.get("deviceName"), str) else "Phone"
    version = body.get("appVersion") if isinstance(body.get("appVersion"), str) else None
    asked_kind = body.get("deviceKind")
    kind = asked_kind if isinstance(asked_kind, str) else "phone"
    code = str(body.get("code", ""))
    accounts = accounts_of(request)
    try:
        made = accounts.join(
            code, body.get("username"), body.get("password"), body.get("displayName"), str(name), version, device_kind=kind
        )
    except ApiError as error:
        # The answer to a join can be lost on the way (B15): the account was made and the invitation used. The same name asking again within a
        # few minutes is a sign-in, which still needs the password; anything else, and a wrong password, is the same answer as any dead code.
        if error.code != "not_found" or accounts.rejoin_person(code, body.get("username")) is None:
            raise
        try:
            return _sign_in(request, body, status=201)
        except ApiError as refused:
            if refused.code == "rate_limited":
                raise
            raise error from None
    return _ok(made, 201)


@router.get("/people")
def list_people(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _ok({"items": accounts_of(request).people()})


@router.patch("/people/{person_id}")
def update_person(
    person_id: str, request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    require_owner(p)
    return _ok({"person": accounts_of(request).update_person(p.person_id, person_id, body)})


@router.delete("/people/{person_id}")
def remove_person(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    accounts_of(request).remove_person(p.person_id, person_id)
    return _ok()


@router.post("/people/{person_id}/reset")
def start_reset(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    require_owner(p)
    return _ok({"reset": accounts_of(request).create_reset(person_id)}, 201)


@router.post("/auth/reset")
def reset_password(request: Request, body: dict[str, Any] = Depends(json_body)) -> JSONResponse:
    """A forgotten password: the one-hour link the owner sent, and a new password. It signs the old devices out; a device is
    made only when the caller names one (`deviceName`), so a page that opens the link makes none."""
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 10, 60)
    asked = body.get("deviceName")
    name = asked.strip() if isinstance(asked, str) and asked.strip() else None
    version = body.get("appVersion") if isinstance(body.get("appVersion"), str) else None
    return _ok(accounts_of(request).reset_password(str(body.get("code", "")), body.get("password"), name, version))


@router.post("/me/password")
def change_password(
    request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    """A new password for the person signed in: the old one is checked first, and the other devices are signed out."""
    old = body.get("oldPassword")
    if not isinstance(old, str) or not old:
        raise ApiError("validation", "Enter your current password.")
    address = client_address(request)
    guard = LoginGuard(limiter_of(request))
    salt = secrets.token_hex(6)
    token = subsonic_token(old, salt)
    with guard.begin(p.navidrome_user, address, token, salt):  # a slot while the music server is asked (P3-34 slice 2d)
        if not services(request).verifier.verify(p.navidrome_user, token, salt):
            guard.failed(p.navidrome_user, address)
            accounts_of(request).failed_login(p.navidrome_user)
            raise ApiError("unauthorized", "The current password was not accepted.")
    svc = services(request)
    accounts_of(request).change_password(p.navidrome_user, body.get("newPassword"))
    heard = []
    with svc.db.tx() as conn:
        # Every row of the music-server account: a database from before the case rule may hold two, and the other
        # row's devices are the same person's other phones.
        account = [other["id"] for other in people_of_music_user(conn, p.navidrome_user)] or [p.person_id]
        for other in account:
            conn.execute(
                "UPDATE device SET revoked_at = ? WHERE person = ? AND id IS NOT ? AND revoked_at IS NULL",
                (now_ms(), other, p.device_id),
            )
            heard.append(jam_store.reconcile_person(conn, place_of(request), other))
    # The old password's remembered yes is forgotten, and the other devices' live connections are closed (AUDIT B4, B5).
    forget_credentials(svc.verifier, p.navidrome_user)
    for other in account:
        svc.hub.end(other, except_device=p.device_id)
    for told in heard:
        tell(svc.hub, told)
    return _ok()


@router.patch("/me")
def update_me(request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)) -> JSONResponse:
    sets: list[str] = []
    values: list[Any] = []
    if "name" in body:
        shown = library.person_name(str(body["name"]), "")
        if not shown:
            raise ApiError("validation", "A name cannot be empty.")
        sets.append("display_name = ?")
        values.append(shown)
    if "explicitOk" in body:
        if not isinstance(body["explicitOk"], bool):
            raise ApiError("validation", "explicitOk is true or false.")
        sets.append("explicit_ok = ?")
        values.append(1 if body["explicitOk"] else 0)
    if "noAiMusic" in body:
        if not isinstance(body["noAiMusic"], bool):
            raise ApiError("validation", "noAiMusic is true or false.")
        sets.append("no_ai_music = ?")
        values.append(1 if body["noAiMusic"] else 0)
    if sets:
        with services(request).db.tx() as conn:
            conn.execute(f"UPDATE person SET {', '.join(sets)} WHERE id = ?", (*values, p.person_id))  # noqa: S608 - column names are fixed above
    return me(request, p)


@router.post("/migrate/navidrome")
def migrate_navidrome(
    request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    """Brings the person's likes, saved albums, followed artists and playlists over from the music server, asked as them with the sign-in the
    phone sends in the body (`u`, `t`, `s`). Done once per person: asked again (every browser sign-in, a second phone) it brings nothing."""
    svc = services(request)
    user, token, salt = str(body.get("u", "")), str(body.get("t", "")), str(body.get("s", ""))
    if music_user_key(user) != music_user_key(p.navidrome_user):
        raise ApiError("unauthorized", "The music server did not accept that login.")
    check_music_login(request, user, token, salt)  # the one check, so that wrong passwords are counted and slowed here too
    make = svc.music_as or (lambda u, t, s: SubsonicUser(svc.settings.navidrome_url, u, t, s))
    report = bring_over_once(svc.db, p.person_id, p.navidrome_user, make(user, token, salt))
    with svc.db.read() as conn:
        _changed(svc, p, library.latest_cursor(conn, p.person_id))
    return _ok({"report": report})


def short_join() -> Response:
    """`GET /join`: the address a person types. To the page where the code is typed."""
    return RedirectResponse("/encore/join", status_code=302, headers={"Cache-Control": "no-store"})


def code_page() -> Response:
    """`GET /encore/join`: one field for the code."""
    return HTMLResponse(join_pages.entry_page(), headers=join_pages.FORM_HEADERS)


def _open_typed_code(request: Request, typed: str) -> Response:
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 10, 60)
    code = re.sub(r"[^A-Za-z0-9]", "", typed).upper()
    if _join_live(request, code) is None:
        return HTMLResponse(join_pages.entry_page(refused=True), status_code=404, headers=join_pages.FORM_HEADERS)
    # with this server's own key, so that "Open in Encore" on the page it leads to has the app check it
    identity = services(request).identity
    key = "" if identity is None else f"?id={identity.server_id}"
    return RedirectResponse(f"/encore/join/{code}{key}", status_code=303, headers=join_pages.HEADERS)


async def code_page_send(request: Request) -> Response:
    """The code typed: on to its invitation's page, or the one answer for every code that lets nobody in."""
    body = await request.body()
    text = body.decode("utf-8", "replace") if len(body) <= 8192 else ""
    typed = parse_qs(text, keep_blank_values=True).get("code", [""])[0]
    return await run_in_threadpool(_open_typed_code, request, typed)


def join_page(code: str, request: Request, key: str | None = Query(None, alias="id"), home: str | None = Query(None)) -> Response:
    """`GET /encore/join/{code}`: what a person sees who taps an invitation link on a phone that opens it in the browser (docs/design W-05, D-39).
    Public, so it is built to leak nothing: a live invitation gets one page, and every other code (used, expired, revoked, unknown, malformed) gets one
    identical page with one status. It shares the invitation check's rate limit."""
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 20, 60)
    svc = services(request)
    dead = HTMLResponse(join_pages.DEAD_PAGE, status_code=404, headers=join_pages.HEADERS)
    if svc.accounts is None or not join_pages.CODE_SHAPE.match(code):
        return dead
    try:
        invite = svc.accounts.check_invite(code)
    except ApiError:
        return dead
    origin = join_pages.public_origin(request.headers.get("host"), request.headers.get("x-forwarded-proto"), request.url.scheme)
    page = join_pages.valid_page(
        server_name=svc.settings.server_name,
        invited_by=invite.get("invitedBy"),
        code=code,
        origin=origin,
        key=key,
        expires_at_ms=invite.get("expiresAt"),
        app_url=svc.settings.app_url,
        android=join_pages.on_android(request.headers.get("user-agent")),
        home=_own_home(request, home),
    )
    return HTMLResponse(page, headers=join_pages.VALID_HEADERS)


def _own_home(request: Request, asked: str | None) -> str | None:
    """A link's `home=` is written back into the page only when it is this server's own home address: nothing else a visitor typed is."""
    own = services(request).settings.home_url
    return own if own and asked and clean_url(asked) == own else None


def _join_live(request: Request, code: str) -> dict[str, Any] | None:
    accounts = services(request).accounts
    if accounts is None or not join_pages.CODE_SHAPE.match(code):
        return None
    try:
        return accounts.check_invite(code)
    except ApiError:
        return None


def _join_dead() -> Response:
    return HTMLResponse(join_pages.DEAD_PAGE, status_code=404, headers=join_pages.HEADERS)


def _join_form(
    request: Request,
    code: str,
    key: str | None,
    problem: str | None = None,
    username: str = "",
    status: int = 200,
    home: str | None = None,
) -> Response:
    invite = _join_live(request, code)
    if invite is None:
        return _join_dead()
    svc = services(request)
    origin = join_pages.public_origin(request.headers.get("host"), request.headers.get("x-forwarded-proto"), request.url.scheme)
    page = join_pages.valid_page(
        server_name=svc.settings.server_name,
        invited_by=invite.get("invitedBy"),
        code=code,
        origin=origin,
        key=key,
        expires_at_ms=invite.get("expiresAt"),
        app_url=svc.settings.app_url,
        android=join_pages.on_android(request.headers.get("user-agent")),
        problem=problem,
        username=username,
        home=_own_home(request, home),
    )
    return HTMLResponse(page, status_code=status, headers=join_pages.VALID_HEADERS)


def _join_from_form(
    code: str, request: Request, username: str, password: str, again: str, key: str | None, home: str | None
) -> Response:
    try:
        limiter_of(request).refuse(f"join-address:{client_address(request)}", 10, 60)
        if _join_live(request, code) is None:
            return _join_dead()
        if password != again:
            return _join_form(request, code, key, "The two passwords are not the same. Type them again.", username, 400, home)
        made = accounts_of(request).join(code, username, password, username, "Browser", None, device_kind="web")
    except ApiError as error:
        if error.code == "rate_limited":
            raise
        if error.code == "not_found" or _join_live(request, code) is None:
            return _join_dead()
        return _join_form(request, code, key, error.message, username, error.status, home)
    play = bool(request.app.state.web_app.built())
    page = join_pages.done_page(
        server_name=services(request).settings.server_name,
        username=str(made["person"]["username"]),
        token=str(made["deviceToken"]),
        device_id=str(made["device"]["id"]),
        play=play,
    )
    return HTMLResponse(page, headers=join_pages.DONE_HEADERS)


async def join_page_send(
    code: str, request: Request, key: str | None = Query(None, alias="id"), home: str | None = Query(None)
) -> Response:
    """The invitation page's own form: the same join as `POST auth/join`, under the same limit, answered as a page. A browser device is made."""
    body = await request.body()
    text = body.decode("utf-8", "replace") if len(body) <= 8192 else ""
    fields = parse_qs(text, keep_blank_values=True)
    username, password, again = (fields.get(name, [""])[0] for name in ("username", "password", "again"))
    return await run_in_threadpool(_join_from_form, code, request, username, password, again, key, home)


def _reset_live(request: Request, code: str) -> bool:
    accounts = services(request).accounts
    return accounts is not None and bool(join_pages.CODE_SHAPE.match(code)) and accounts.reset_link_live(code)


def _reset_dead() -> Response:
    return HTMLResponse(reset_pages.DEAD_PAGE, status_code=404, headers=reset_pages.HEADERS)


def _reset_form(request: Request, problem: str | None = None, status: int = 200) -> Response:
    page = reset_pages.form_page(services(request).settings.server_name, problem)
    return HTMLResponse(page, status_code=status, headers=reset_pages.HEADERS)


def reset_link_page(code: str, request: Request) -> Response:
    """`GET /encore/reset/{code}`: the page of a password link (docs/design W-10, `reset_page.py`). Looking spends nothing."""
    limiter_of(request).refuse(f"join-address:{client_address(request)}", 20, 60)
    return _reset_form(request) if _reset_live(request, code) else _reset_dead()


def _reset_from_form(code: str, request: Request, password: str, again: str) -> Response:
    try:
        limiter_of(request).refuse(f"join-address:{client_address(request)}", 10, 60)
        if not _reset_live(request, code):
            return _reset_dead()
        if password != again:
            return _reset_form(request, "The two passwords are not the same. Type them again.", 400)
        accounts_of(request).reset_password(code, password, None, None)
    except ApiError as error:
        # A refused password leaves the link live; anything else that ended it meanwhile gets the dead page.
        if error.code == "validation" and not _reset_live(request, code):
            return _reset_dead()
        return _reset_form(request, error.message, error.status)
    return HTMLResponse(reset_pages.DONE_PAGE, headers=reset_pages.HEADERS)


async def reset_link_send(code: str, request: Request) -> Response:
    """The page's own form: the same reset as `POST auth/reset`, under the same limit, answered as a page. No device is made: the person signs in in the app."""
    body = await request.body()
    # Public: two passwords fit in far less than this, and a huge form is not worth parsing.
    text = body.decode("utf-8", "replace") if len(body) <= 8192 else ""
    fields = parse_qs(text, keep_blank_values=True)
    password, again = (fields.get(name, [""])[0] for name in ("password", "again"))
    return await run_in_threadpool(_reset_from_form, code, request, password, again)
