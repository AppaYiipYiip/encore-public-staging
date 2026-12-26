"""Suggestions (docs/17 section 3, docs/20): song radio, the "Made for you" shelves and what a person said no to."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import rec_feedback, recs, refs, shelves
from ..auth import Principal
from ..errors import ApiError
from .catalogue import _catalogue_call, _catalogue_charge, _catalogue_of
from .common import API_PREFIX, _ok, flagged, get_principal, json_body, services

router = APIRouter(prefix=API_PREFIX)

#: A radio goes through the pages of the artists like the seed's (at most this many of them exist).
MAX_PAGE = 100


@router.get("/recs/radio")
def radio(request: Request, seed: str = "", page: int = 0, p: Principal = Depends(get_principal)) -> JSONResponse:
    """`{items: [{ref} | {track}], next: page | null}`: songs like the song [seed] (a ref id). The seed itself is not among them."""
    svc = services(request)
    if not svc.settings.recommendations:
        raise ApiError("not_found", "Song radio is switched off on this server.", details={"reason": "radio_off"})
    catalogue = _catalogue_of(request)
    if not 1 <= len(seed) <= 64 or not 0 <= page <= MAX_PAGE:
        raise ApiError("validation", "Name the song to start from, and a page from 0.")
    with svc.db.read() as conn:
        song = refs.get_ref(conn, seed)
    names = recs.seed_artists(song)
    if not names:
        raise ApiError("not_found", "There is no radio for this song: its artist is not known.", details={"reason": "no_radio"})

    def work() -> dict[str, object]:
        songs, more = catalogue.radio(
            names,
            song.get("deezerId"),
            page,
            matches=lambda name: recs.same_artist(names, name),
            charge=_catalogue_charge(request, p),
        )
        with svc.db.read() as conn:
            items = recs.page(conn, p.person_id, song, songs, first=page == 0, hidden=rec_feedback.hidden_for(conn, p.person_id))
        return flagged(request, p, {"items": items, "next": page + 1 if more else None})

    return _catalogue_call(catalogue, work)


# ------------------------------------------------------------------------------------------------ "Made for you" (P4-01)

WAITING = "Your first mixes are being made. Come back in a few minutes."
NEW = "Play or like a few songs and Encore will start suggesting more of what you like."
JUST_STARTING = "Just starting out: the more you listen, the better this gets."
FROM_LIBRARY = "Made from your library."


def _stored(request: Request, person: str) -> tuple[dict[str, Any] | None, int | None]:
    """The person's shelves as they were made, and when; `(None, None)` while none have been (the pass is told to come)."""
    svc = services(request)
    if not svc.settings.recommendations:
        raise ApiError("not_found", "Suggestions are switched off on this server.", details={"reason": "recs_off"})
    with svc.db.read() as conn:
        row = conn.execute("SELECT built_at, body FROM rec_build WHERE person = ?", (person,)).fetchone()
    if row is None or row["body"] is None:
        if svc.suggestions is not None:
            svc.suggestions.wake()
        return None, None
    return json.loads(row["body"]), row["built_at"]


@router.get("/recs/home")
def home(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    """`{state: waiting|new|ready, message, builtAt, madeFrom, shelves: [{id, kind: mixes|songs|releases, title, items}]}`. A read: nothing is asked
    of anybody outside."""
    body, built_at = _stored(request, p.person_id)
    if body is None:
        return _ok({"state": "waiting", "message": WAITING, "builtAt": None, "madeFrom": None, "shelves": []})
    svc = services(request)
    with svc.db.read() as conn:
        found = shelves.view(conn, p.person_id, body, youtube=svc.youtube is not None)
        plays = conn.execute("SELECT COUNT(*) AS n FROM play_event WHERE person = ?", (p.person_id,)).fetchone()["n"]
    message = ""
    if body["state"] == "new":
        message = NEW
    elif plays < shelves.FEW_PLAYS:
        message = JUST_STARTING
    elif body["madeFrom"] == "library":
        message = FROM_LIBRARY
    return _ok(
        flagged(
            request,
            p,
            {"state": body["state"], "message": message, "builtAt": built_at, "madeFrom": body["madeFrom"], "shelves": found},
        )
    )


@router.get("/recs/pool")
def pool(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    """`{items: [{ref, reason} | {track, reason}], builtAt}`: songs new to the person, for mixing into what is playing (Smart Shuffle)."""
    body, built_at = _stored(request, p.person_id)
    if body is None:
        return _ok({"items": [], "builtAt": None})
    svc = services(request)
    with svc.db.read() as conn:
        items = shelves.view_pool(conn, p.person_id, body, youtube=svc.youtube is not None)
    return _ok(flagged(request, p, {"items": items, "builtAt": built_at}))


# What a person said no to is theirs whether or not suggestions are switched on: a block also tells the app what to skip.


@router.get("/recs/feedback")
def said_no(request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.read() as conn:
        return _ok({"items": rec_feedback.entries(conn, p.person_id)})


@router.post("/recs/feedback")
def say_no(request: Request, p: Principal = Depends(get_principal), body: dict[str, Any] = Depends(json_body)) -> JSONResponse:
    """`{kind: song|artist|block, ref}` or `{kind, artist, title?}`. Answers `{item}`; saying it twice gives the first one back."""
    with services(request).db.tx() as conn:
        item = rec_feedback.add(conn, p.person_id, body)
    return _ok({"item": item})


@router.delete("/recs/feedback/{entry_id}")
def undo_no(entry_id: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    with services(request).db.tx() as conn:
        rec_feedback.remove(conn, p.person_id, entry_id[:64])
    return _ok()
