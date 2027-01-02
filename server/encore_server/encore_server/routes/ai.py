"""What people answer about artists reported as AI (docs/17 "Reported as AI"). The flag itself travels inside the other answers."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import ai_artists
from ..auth import Principal
from ..errors import ApiError
from .catalogue import _catalogue_id
from .common import API_PREFIX, _ok, get_principal, json_body, require_owner, services

router = APIRouter(prefix=API_PREFIX)

SCOPES = ("me", "server")


def _whose(p: Principal, scope: object) -> str | None:
    """Whose answer: the person's own, or (the owner only) the whole server's."""
    if scope not in SCOPES:
        raise ApiError("validation", "scope is me or server.")
    if scope == "server":
        require_owner(p)
        return None
    return p.person_id


@router.get("/ai/artists")
def answers(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    """`{items: [{artistId, name, verdict, scope, at}], noAiMusic, credit}`: the person's own answers and the server-wide ones, whether they have
    "No AI music" on (`PATCH me`), and the credit the shipped list asks to be shown with it."""
    with services(request).db.read() as conn:
        return _ok(
            {
                "items": ai_artists.overrides(conn, p.person_id),
                "noAiMusic": ai_artists.switched_off(conn, p.person_id),
                "credit": ai_artists.listed().credit,
            }
        )


@router.put("/ai/artists/{artist_id}")
def answer(
    artist_id: str, request: Request, p: Principal = Depends(get_principal), body: dict[str, Any] = Depends(json_body)
) -> JSONResponse:
    """`{verdict: ai|not_ai, scope?: me|server, name?}`: "this is AI" or "this is not AI", by the artist's catalogue number. Answers `{item}`."""
    ident = _catalogue_id(artist_id)
    verdict, name = body.get("verdict"), body.get("name")
    if not isinstance(verdict, str) or verdict not in ai_artists.VERDICTS:
        raise ApiError("validation", "verdict is ai or not_ai.")
    if name is not None and (not isinstance(name, str) or not 0 < len(name) <= 300):
        raise ApiError("validation", "name is a text of at most 300 characters.")
    whose = _whose(p, body.get("scope", "me"))
    with services(request).db.tx() as conn:
        try:
            item = ai_artists.answer(conn, whose, ident, verdict, name)
        except OverflowError:
            raise ApiError("validation", "That list is full. Take something off it first.") from None
        ai_artists.touch_songs(conn, [ident])
    return _ok({"item": item})


@router.delete("/ai/artists/{artist_id}")
def forget(artist_id: str, request: Request, scope: str = "me", p: Principal = Depends(get_principal)) -> JSONResponse:
    """Takes an answer back: the next voice counts again (the server's, then the shipped list)."""
    ident = _catalogue_id(artist_id)
    whose = _whose(p, scope)
    with services(request).db.tx() as conn:
        ai_artists.forget(conn, whose, ident)
        ai_artists.touch_songs(conn, [ident])
    return _ok()
