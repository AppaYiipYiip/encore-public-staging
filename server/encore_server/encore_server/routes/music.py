"""The few reads of the music server a browser needs (P6-02). A browser keeps only its device key (docs/36 section 2), and the music server knows only its own
logins, so these are asked here, as the server's own account. `/rest` stays what it was: the phones and the music apps use their own logins there.

Because the account that asks is not the person's, only reads of the library itself pass (never a person's lists, ratings or account), each with its own
parameters, and what that account has starred or played is taken out of the answer. It sees every music library, so somebody the music server keeps out of one
is refused every call ([LibraryAccess]).
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from ..auth import Principal
from ..errors import ApiError
from ..navidrome_admin import NavidromeAdmin
from .common import API_PREFIX, get_principal, services

router = APIRouter(prefix=API_PREFIX)

#: The calls, and the parameters each one is passed. Anything else (a login, a music folder, a parameter nobody listed) is dropped.
CALLS: dict[str, tuple[str, ...]] = {
    "ping": (),
    "getOpenSubsonicExtensions": (),
    "getScanStatus": (),
    "getArtists": (),
    "getArtist": ("id",),
    "getAlbum": ("id",),
    "getSong": ("id",),
    "getAlbumList2": ("type", "size", "offset"),
    "search3": ("query", "artistCount", "artistOffset", "albumCount", "albumOffset", "songCount", "songOffset"),
    "getLyricsBySongId": ("id",),
}
#: The album lists that are the library's own; `recent`, `frequent`, `highest` and `starred` belong to whoever asks, which here is not the person.
ALBUM_LISTS = frozenset({"alphabeticalByName", "alphabeticalByArtist", "newest", "random"})
#: What the music server says about the account that asked.
PERSONAL = frozenset({"starred", "userRating", "playCount", "played", "bookmarkPosition"})


class LibraryAccess:
    """Whether a person may use every library of the music server (its own account list says; its administrators may). Remembered for half a minute: a
    screen asks several reads at once. Anything unclear is "no"."""

    def __init__(self, admin: NavidromeAdmin, *, ttl_s: float = 30.0, clock: Callable[[], float] = time.monotonic) -> None:
        self._admin = admin
        self._ttl_s = ttl_s
        self._clock = clock
        self._kept: dict[str, tuple[float, bool]] = {}

    def everything(self, user: str) -> bool:
        now = self._clock()
        kept = self._kept.get(user)
        if kept is not None and now - kept[0] < self._ttl_s:
            return kept[1]
        libraries = set(self._admin.libraries())
        account = self._admin.find(user)
        theirs = (account or {}).get("libraries") or []
        may = {int(one["id"]) for one in theirs if isinstance(one, dict) and "id" in one}
        whole = account is not None and (bool(account.get("isAdmin")) or bool(libraries) and libraries <= may)
        self._kept[user] = (now, whole)
        return whole


def _without_personal(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _without_personal(item) for key, item in value.items() if key not in PERSONAL}
    if isinstance(value, list):
        return [_without_personal(item) for item in value]
    return value


@router.get("/music/{call}")
def music_read(call: str, request: Request, p: Principal = Depends(get_principal)) -> JSONResponse:
    """`GET /music/{call}`: the music server's `subsonic-response` for one of [CALLS]."""
    if call not in CALLS:
        raise ApiError("not_found")
    asked = {name: value[:200] for name, value in request.query_params.items() if name in CALLS[call]}
    if call == "getAlbumList2" and asked.get("type", "alphabeticalByName") not in ALBUM_LISTS:
        raise ApiError("validation", "That list of albums belongs to a person's own account.")
    music = services(request).music
    answer = None
    if music is not None and music.configured:
        # Asked before anything is read, a look-up by id included.
        if not request.app.state.library_access.everything(p.navidrome_user):
            raise ApiError(
                "forbidden", "This account does not see every music library, so the browser cannot browse the music server."
            )
        answer = music.ask(call, asked)
    if answer is None:
        # Not a 401: this server's own login being refused is no reason to sign the person out.
        raise ApiError("server_busy", "The music server did not answer. Try again in a moment.")
    return JSONResponse({"subsonic-response": _without_personal(answer)}, headers={"Cache-Control": "no-store"})
