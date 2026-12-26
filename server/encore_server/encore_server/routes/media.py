"""The bytes: a picture from the music server and the audio of a song, behind signed addresses (docs/17 section 3)."""

from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from typing import Any
from urllib.parse import urlparse

from fastapi import Request
from fastapi.responses import JSONResponse, Response, StreamingResponse
from starlette.concurrency import iterate_in_threadpool, run_in_threadpool

from .. import (
    refs,
)
from ..artist_photos import PREFIX as PHOTO_PREFIX
from ..auth import (
    COVER_PASS_SCOPE,
    person_may_listen,
    valid_stream_signature,
)
from ..errors import ApiError
from ..keeper.covers import fetch_cover
from ..navidrome import CoverUnavailable, NoPicture
from ..sources.youtube.errors import DownloadError
from ..sources.youtube.source import wanted_from_ref
from ..sources.youtube.stream import StreamError
from .common import _COVER_ID, services

log = logging.getLogger("encore_server.api")


def cover(cover_id: str, request: Request) -> Response:
    """`GET /encore/cover/{id}`: a picture from the music server, behind a signed address."""
    svc = services(request)
    query = request.query_params
    secret = svc.stream_key
    try:
        expires = int(query.get("e", "0"))
        size = int(query["size"]) if query.get("size") else None
    except ValueError:
        raise ApiError("validation", "That address is not right.") from None
    person, sig = query.get("p", ""), query.get("sig", "")
    with svc.db.read() as conn:
        still_here = person_may_listen(conn, person)
    if (
        not still_here
        or not _COVER_ID.match(cover_id)
        or not (
            valid_stream_signature(secret, person, f"cover:{cover_id}", expires, sig)
            or valid_stream_signature(secret, person, COVER_PASS_SCOPE, expires, sig)
        )
    ):
        raise ApiError("unauthorized", "This picture address has expired. Ask the app for it again.")
    if size is not None and not 16 <= size <= 2000:
        raise ApiError("validation", "A picture is asked for between 16 and 2000 pixels.")
    if cover_id.startswith(PHOTO_PREFIX):
        # An artist's photo the server keeps itself. A lost file is no "there is no picture": it is fetched again.
        photo = svc.artist_photos.picture(cover_id, size) if svc.artist_photos is not None else None
        if photo is None:
            raise ApiError("not_found", "There is no such picture.")
        return Response(
            content=photo[0] if request.method != "HEAD" else b"",
            media_type=photo[1],
            headers={"Cache-Control": "private, max-age=86400"},
        )
    try:
        found = svc.music.cover(cover_id, size) if svc.music is not None and svc.music.configured else None
    except NoPicture:
        # Marked with a header of Encore's own (a proxy adds general ones), so a phone can drop a placeholder it kept.
        none = ApiError("not_found", "There is no such picture.")
        headers = {"X-Encore-Picture": "none", "Cache-Control": "no-store"}
        return JSONResponse(none.body(), status_code=none.status, headers=headers)
    except CoverUnavailable:
        raise ApiError("server_busy", "The music server did not give this picture. Try again in a moment.") from None
    if found is None:
        raise ApiError("not_found", "There is no such picture.")
    content, kind = found
    return Response(
        content=content if request.method != "HEAD" else b"", media_type=kind, headers={"Cache-Control": "private, max-age=86400"}
    )


class Turns:
    """A few outside fetches at once. The others wait without holding a worker thread, and past [waiting] of them the answer is "busy" at once: a slow
    picture host must not take the threads every other request needs."""

    def __init__(self, at_once: int, waiting: int) -> None:
        self._turns = asyncio.Semaphore(at_once)
        self._room = at_once + waiting
        self._held = 0

    async def run[T](self, work: Callable[[], T]) -> T:
        if self._held >= self._room:
            raise ApiError("server_busy", retry_after_ms=1000)
        self._held += 1
        try:
            async with self._turns:
                return await run_in_threadpool(work)
        finally:
            self._held -= 1


async def picture(request: Request) -> Response:
    """`GET /encore/picture?u=`: a picture that lives outside (a catalogue's cover, a video's thumbnail), fetched by this server for a browser, whose page loads
    nothing from anywhere else (ADR-R38). Behind the cover ticket, and only the picture hosts the keeper already trusts, so it is no way to make the server
    fetch an address of a person's choosing."""
    svc = services(request)
    query = request.query_params
    try:
        expires = int(query.get("e", "0"))
        size = int(query["size"]) if query.get("size") else None
    except ValueError:
        raise ApiError("validation", "That address is not right.") from None
    if size is not None and not 16 <= size <= 2000:
        raise ApiError("validation", "A picture is asked for between 16 and 2000 pixels.")
    person, sig, url = query.get("p", ""), query.get("sig", ""), query.get("u", "")

    def may_listen() -> bool:
        with svc.db.read() as conn:
            return person_may_listen(conn, person)

    if not await run_in_threadpool(may_listen) or not valid_stream_signature(
        svc.stream_key, person, COVER_PASS_SCOPE, expires, sig
    ):
        raise ApiError("unauthorized", "This picture address has expired. Ask the app for it again.")
    content = await request.app.state.picture_turns.run(lambda: fetch_picture(url, size)) if len(url) <= 2000 else None
    kind = image_kind(content) if content is not None else None
    if content is None or kind is None:
        raise ApiError("not_found", "There is no such picture.")
    return Response(
        content=content if request.method != "HEAD" else b"",
        media_type=kind,
        headers={
            "Cache-Control": "private, max-age=604800",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'none'",
        },
    )


#: How the picture hosts write the size into an address: `/1000x1000-000000-80-0-0.jpg` (Deezer), `=s1200` or `=w544-h544-l90-rj` (Google).
_PATH_SIZE = re.compile(r"/[0-9]{2,4}x[0-9]{2,4}(?=-)")
_TAIL_SIZE = re.compile(r"=[swh][0-9]{2,4}[A-Za-z0-9-]*$")


def at_size(url: str, size: int | None) -> str:
    """The same picture at [size] pixels, where the host's addresses say the size; else the address as it is. A list asks for hundreds of small
    pictures: at full size each took seconds and they held up the song behind them."""
    if size is None:
        return url
    host = (urlparse(url).hostname or "").lower()
    if host.endswith(".dzcdn.net") or host == "dzcdn.net":
        return _PATH_SIZE.sub(f"/{size}x{size}", url, count=1)
    if host.endswith((".googleusercontent.com", ".ggpht.com")):
        return _TAIL_SIZE.sub(f"=s{size}", url)
    return url


#: A video's thumbnail in one of YouTube's small shapes: `mqdefault` (320x180) leaves a 180 px square after the app's crop.
_VIDEO_PICTURE = re.compile(
    r"https://i\.ytimg\.com/vi/([A-Za-z0-9_-]{11})/(?:default|mqdefault|hqdefault|sddefault|hq720)\.jpg(?:\?.*)?"
)


def picture_addresses(url: str, size: int | None) -> list[str]:
    """The addresses to ask for the picture at [url], best first. A big ask of a video's thumbnail tries the 1280x720 ones, which not every video has (YouTube
    answers 404, and `fetch_cover` takes nothing from that), and ends with the address itself. Never `sddefault`: it has black bars."""
    video = _VIDEO_PICTURE.fullmatch(url) if size is not None and size > 320 else None
    if video is None:
        return [at_size(url, size)]
    base = f"https://i.ytimg.com/vi/{video.group(1)}"
    return [f"{base}/maxresdefault.jpg", f"{base}/hq720.jpg", url]


def fetch_picture(url: str, size: int | None) -> bytes | None:
    return next((content for address in picture_addresses(url, size) if (content := fetch_cover(address)) is not None), None)


def image_kind(content: bytes) -> str | None:
    """The picture's type by its first bytes; anything else (a page, a script) is not passed on."""
    if content.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return "image/webp"
    return None


_UNAVAILABLE_REASON = {"not_found": "not_found", "unavailable": "removed", "age_restricted": "age_restricted"}


def _stream_error(error: StreamError, youtube: Any = None) -> ApiError:
    if error.code in _UNAVAILABLE_REASON:
        return ApiError("song_unavailable", error.message, details={"reason": _UNAVAILABLE_REASON[error.code]})
    if error.code == "blocked":
        left = youtube.resting_for() if youtube is not None and hasattr(youtube, "resting_for") else 0
        return ApiError("source_busy", error.message, retry_after_ms=int(left * 1000) or None)
    if error.code == "slow":
        return ApiError("upstream_timeout", error.message)
    return ApiError("source_unreachable", error.message)


def stream(ref_id: str, request: Request) -> StreamingResponse:
    """`GET /encore/stream/{ref}`: the song's audio from YouTube, passed on as it arrives, with Range (docs/04 section 4)."""
    svc = services(request)
    query = request.query_params
    with svc.db.read() as conn:
        secret = svc.stream_key
        person = query.get("p", "")
        try:
            expires = int(query.get("e", "0"))
        except ValueError:
            expires = 0
        if not valid_stream_signature(secret, person, ref_id, expires, query.get("sig", "")) or not person_may_listen(
            conn, person
        ):
            raise ApiError("unauthorized", "This song address has expired. Ask the app to play it again.")
        ref = refs.get_ref(conn, ref_id)
    # The server decides where the audio comes from: its own copy when it keeps one (as its own account at the music server, `Range` and all),
    # YouTube otherwise. The phone asks for the same address either way (docs/tasks P2-20).
    kept = (ref.get("file") or {}).get("navidromeSongId")
    if kept and svc.music is not None and svc.music.configured:
        began = time.monotonic()
        own = svc.music.open_stream(
            str(kept),
            request.headers.get("range"),
            max_bit_rate=_bit_rate(query.get("maxBitRate")),
            fmt=_audio_format(query.get("format")),
            estimate_length=_flag(query.get("estimateContentLength")),
        )
        if own is not None:
            # No song and no address: the walk sets this beside the phone's `first-sound` line.
            log.info("stream of a kept file: the music server answered after %.2f s", time.monotonic() - began)
            return _pass_on(own, request)
    if svc.youtube is None:
        raise ApiError("source_unreachable", "This server cannot fetch songs from YouTube.")
    try:
        upstream = svc.youtube.open(wanted_from_ref(ref), request.headers.get("range"))
    except StreamError as error:
        raise _stream_error(error, svc.youtube) from error
    except DownloadError as error:
        raise _stream_error(StreamError(error.code), svc.youtube) from error
    return _pass_on(upstream, request)


def _pass_on(upstream: Any, request: Request) -> StreamingResponse:
    headers = {**upstream.headers, "Cache-Control": "no-store"}
    body = iterate_in_threadpool(upstream.body) if request.method != "HEAD" else iter(())
    if request.method == "HEAD":
        upstream.close()
    return StreamingResponse(
        body, status_code=upstream.status, headers=headers, media_type=headers.pop("Content-Type", None), background=None
    )


_BIT_RATES = frozenset({0, 32, 48, 64, 96, 112, 128, 160, 192, 224, 256, 320})
_FORMATS = frozenset({"mp3", "opus", "aac", "raw"})


def _bit_rate(value: str | None) -> int | None:
    """The quality cap a phone asks for (the setting for its network): one of the usual rates, or an error in words."""
    if value is None or value == "":
        return None
    # ASCII digits, and short: a superscript is `isdigit()` and `int()` refuses it, and thousands of digits are refused
    # by `int()` itself (the same unguarded parsing as F-B21, after the signature check).
    if not value.isascii() or not value.isdigit() or len(value) > 6 or int(value) not in _BIT_RATES:
        raise ApiError("validation", "That is not a quality this server offers.")
    return int(value) or None


def _flag(value: str | None) -> bool:
    """A download asking for the length of a transcoded song up front (so its progress can be shown): `true`, or nothing."""
    if value is None or value == "":
        return False
    if value != "true":
        raise ApiError("validation", "That is not something this server understands.")
    return True


def _audio_format(value: str | None) -> str | None:
    if value is None or value == "":
        return None
    if value not in _FORMATS:
        raise ApiError("validation", "That is not an audio format this server offers.")
    return None if value == "raw" else value
