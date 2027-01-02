"""Friends on this server (docs/17 "Friends", feature `friends`): the rules are `friends.py`'s, this is who is told."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import friends
from ..auth import Principal
from ..errors import ApiError
from ..host_settings import HostSettings
from .common import API_PREFIX, _ok, get_principal, json_body, limiter_of, notifications_of, require_owner, services

router = APIRouter(prefix=API_PREFIX)

#: The app opens the Friends page from a piece of news of kind `friend`.
ROUTE = "/friends"


def _changed(request: Request, *people: str) -> None:
    """Their devices read the list again (a phone keeps its own copy)."""
    for person in people:
        services(request).hub.publish(person, {"type": "friends.changed"})


def _told(request: Request, me: str, other: str, done: friends.Done) -> JSONResponse:
    """After the commit: the news of a new request or a new friendship, and the word to both sides' devices."""
    if done.tell and done.link is not None and done.state in ("sent", "friend"):
        with services(request).db.read() as conn:
            name = conn.execute("SELECT display_name FROM person WHERE id = ?", (me,)).fetchone()["display_name"]
        title = f"{name} wants to be your friend" if done.state == "sent" else f"{name} accepted your friend request"
        key = friends.notice_key(done.link) + ("" if done.state == "sent" else ":yes")
        notifications_of(request).tell(other, "friend", title, route=ROUTE, dedupe=key)
    _changed(request, me, *([other] if done.tell else []))
    return _ok({"state": done.state})


@router.get("/friends")
def list_friends(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok(friends.view(conn, p.person_id))


@router.get("/friends/people")
def people_here(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok({"items": friends.directory(conn, p.person_id)})


@router.get("/friends/blocked")
def blocked_people(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok({"items": friends.blocked_list(conn, p.person_id)})


@router.put("/friends/settings")
def change_settings(
    request: Request, body: dict[str, Any] = Depends(json_body), p: Principal = Depends(get_principal)
) -> JSONResponse:
    """`findable` and `showListening` are the person's own; `directory` is the Host's switch for everybody."""
    findable, shown, directory = body.get("findable"), body.get("showListening"), body.get("directory")
    if findable is not None and not isinstance(findable, bool):
        raise ApiError("validation", "findable is true or false.")
    if shown is not None and shown not in friends.SHOW_LISTENING:
        raise ApiError("validation", "showListening is `me` or `friends`.")
    if directory is not None:
        require_owner(p)
        if not isinstance(directory, bool):
            raise ApiError("validation", "directory is true or false.")
    svc = services(request)
    with svc.db.tx() as conn:
        friends.set_own(conn, p.person_id, findable, shown)
    if directory is not None:
        HostSettings(svc.db).put(friends.DIRECTORY_KEY, "on" if directory else "off", p.person_id)
    with svc.db.read() as conn:
        # What my friends see of me may have changed with it.
        _changed(request, p.person_id, *friends.friends_of(conn, p.person_id))
        return _ok(friends.view(conn, p.person_id))


def _pace(request: Request, me: str, other: str) -> None:
    """Asking and withdrawing in a loop would fill somebody's bell."""
    limiter_of(request).refuse(f"friend-ask:{me}", 30, 3600)
    limiter_of(request).refuse(f"friend-ask:{me}:{other}", 5, 3600)


@router.post("/friends/{person_id}")
def ask_friend(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    _pace(request, p.person_id, person_id)
    with services(request).db.tx() as conn:
        done = friends.ask(conn, p.person_id, person_id)
    return _told(request, p.person_id, person_id, done)


@router.post("/friends/{person_id}/accept")
def accept_friend(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        done = friends.accept(conn, p.person_id, person_id)
    return _told(request, p.person_id, person_id, done)


@router.delete("/friends/{person_id}")
def end_friendship(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        done = friends.end(conn, p.person_id, person_id)
    return _told(request, p.person_id, person_id, done)


@router.put("/friends/{person_id}/block")
def block_person(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        done = friends.block(conn, p.person_id, person_id)
    return _told(request, p.person_id, person_id, done)


@router.delete("/friends/{person_id}/block")
def unblock_person(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        friends.unblock(conn, p.person_id, person_id)
    _changed(request, p.person_id)
    return _ok({})


@router.post("/friends/{person_id}/report")
def report_person(person_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    limiter_of(request).refuse(f"friend-report:{p.person_id}", 5, 3600)
    with services(request).db.read() as conn:
        owners, mine, theirs = friends.report(conn, p.person_id, person_id)
    for owner in owners:
        # One report of one person by one person, however often it is pressed.
        notifications_of(request).tell(owner, "friend", f"{mine} reported {theirs}", dedupe=f"report:{p.person_id}:{person_id}")
    return _ok({})
