"""Song radio (docs/17 `GET recs/radio`, docs/20 section 7)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from .. import recs, refs
from ..auth import Principal
from ..errors import ApiError
from .catalogue import _catalogue_call, _catalogue_charge, _catalogue_of
from .common import API_PREFIX, get_principal, services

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
            items = recs.page(conn, p.person_id, song, songs, first=page == 0)
        return {"items": items, "next": page + 1 if more else None}

    return _catalogue_call(catalogue, work)
