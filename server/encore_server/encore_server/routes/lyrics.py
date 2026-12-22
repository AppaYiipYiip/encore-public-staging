"""Lyrics of a song through this server: `GET refs/{sr}/lyrics` (REQ-PLR-15, docs/17 section 3, docs/23 section 3).

The client names one song ref; the outside question is made from this server's own record of it (never from anything the client typed), one
outside request is made per song however many people ask, and the answer is kept. A Host who switched the add-on off gets no outside request
at all: the route refuses in a sentence and the app, which is not told the feature then, does not ask.
"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from .. import refs
from ..auth import Principal
from ..errors import ApiError
from ..lyrics import LyricsBusy, LyricsService
from .common import API_PREFIX, _ok, get_principal, limiter_of, services

router = APIRouter(prefix=API_PREFIX)

#: One person may cause this many outside lyrics looks a minute (a remembered answer costs none, and a call that waited for another's none
#: either): what one person flipping through songs cannot use the whole server's.
LYRICS_PER_MINUTE = 12


def _lyrics_of(request: Request) -> LyricsService:
    """The lyrics service; or, on a server whose Host switched the add-on off, the answer an app that asked anyway gets (the feature is not
    listed then, so an app does not ask)."""
    lyrics = services(request).lyrics
    if lyrics is None:
        raise ApiError("not_found", "This server's lyrics are switched off.", details={"reason": "lyrics_off"})
    return lyrics


def _lyrics_charge(request: Request, p: Principal) -> Callable[[], None]:
    """Called once for every outside look made for this person's call (never for a remembered answer, never for a call that joined another's)."""
    limiter = limiter_of(request)

    def charge() -> None:
        wait = limiter.allow(f"lyrics:{p.person_id}", LYRICS_PER_MINUTE, 60.0)
        if wait is not None:
            raise ApiError("rate_limited", "That is a lot of lyrics at once. Try again in a moment.", retry_after_ms=wait)

    return charge


@router.get("/refs/{ref_id}/lyrics")
def lyrics(
    ref_id: str,
    request: Request,
    refresh: bool = Query(False),
    p: Principal = Depends(get_principal),
) -> JSONResponse:
    """The words of a song, the same for every client: `kind` is `synced` (`lines` of `{ms, text}`), `plain` (`text`), `instrumental` or `none`
    (then `retryAfterMs` says when the server will look again). `refresh=true` is "Try again": passed on to the service at most once a minute per
    song. The service being away is a 502 `source_unreachable` and is not remembered as "no lyrics" (docs/17 section 3)."""
    service = _lyrics_of(request)
    with services(request).db.read() as conn:
        ref = refs.get_ref(conn, ref_id)
    try:
        answer = service.get(ref, refresh=refresh, charge=_lyrics_charge(request, p))
    except LyricsBusy as busy:
        # Not now, in one sentence and one round trip: the caller is a worker thread of the whole server, and waiting is what a
        # hanging outside service must never make many of them do.
        raise ApiError(
            "source_busy",
            "The lyrics service is busy. Try again in a moment.",
            retry_after_ms=busy.retry_after_ms,
        ) from None
    return _ok(answer)
