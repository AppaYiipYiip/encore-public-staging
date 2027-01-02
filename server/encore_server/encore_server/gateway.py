"""The gateway (docs/04 section 2): one address for everything. `/encore/*` is this server's own API; every other path goes on to the music
server (Navidrome) unchanged - the Subsonic API, covers, streams of kept files, its web page for people who like to tinker. The phone and
the public tunnel therefore need one address, not two.

Bytes are passed on as they arrive and `Range` is passed through, so a kept song starts at once and can be jumped in. Navidrome checks its
own logins; nothing is added or removed here except what a proxy must (the hop-by-hop headers, the address of the music server).
"""

from __future__ import annotations

import logging
import posixpath
import re
import threading
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any, Protocol
from urllib.parse import parse_qsl, unquote, urlencode

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response, StreamingResponse
from starlette.concurrency import run_in_threadpool

from . import owner_setup, subsonic_guard
from .errors import ApiError
from .request_id import of as request_id_of

log = logging.getLogger("encore_server.gateway")

#: Headers that describe one hop, not the message (RFC 9110 section 7.6.1), plus the ones the proxy sets itself.
_HOP = frozenset(
    {
        "connection",
        "keep-alive",
        "proxy-authenticate",
        "proxy-authorization",
        "te",
        "trailer",
        "transfer-encoding",
        "upgrade",
        "host",
    }
)
_CHUNK = 64 * 1024

#: The Subsonic calls passed on to a music server of the person's own (P3-11): the ones that only read. Encore changes nothing there,
#: so nothing that does is passed on, for anybody; nor who is listening to what there (`getNowPlaying`) or its accounts (`getUsers`).
_OWN_SERVER_CALLS = frozenset(
    [
        "ping",
        "getLicense",
        "getOpenSubsonicExtensions",
        "tokenInfo",
        "getMusicFolders",
        "getIndexes",
        "getMusicDirectory",
        "getGenres",
        "getArtists",
        "getArtist",
        "getAlbum",
        "getSong",
        "getVideos",
        "getArtistInfo",
        "getArtistInfo2",
        "getAlbumInfo",
        "getAlbumInfo2",
        "getSimilarSongs",
        "getSimilarSongs2",
        "getTopSongs",
        "getAlbumList",
        "getAlbumList2",
        "getRandomSongs",
        "getSongsByGenre",
        "getStarred",
        "getStarred2",
        "search2",
        "search3",
        "getPlaylists",
        "getPlaylist",
        "stream",
        "download",
        "getCoverArt",
        "getLyrics",
        "getLyricsBySongId",
        "getAvatar",
        "getScanStatus",
        "getUser",
        "getPlayQueue",
        "getBookmarks",
    ]
)

#: What of a request reaches a music server of the person's own (P3-11): what a Subsonic app needs, nothing that names who is asking.
_OWN_SERVER_HEADERS = frozenset(
    {
        "accept",
        "accept-encoding",
        "accept-language",
        "content-type",
        "range",
        "if-range",
        "if-none-match",
        "if-modified-since",
        "user-agent",
    }
)


def resolved(path: str) -> str:
    """The path as the music server's own router will read it: every percent-escape decoded as often as it changes (an address written twice-encoded), backslashes as slashes,
    dot segments and doubled slashes resolved, a trailing slash dropped; case is kept. **What the gateway decides on, and what it passes on for the Subsonic API**: the upstream
    URL builder resolves `/rest/%2e%2e/app/` to `/app/`, so a decision made on how the path STARTS would let the music server's shut doors be opened through `/rest/`."""
    text = path
    for _ in range(4):
        decoded = unquote(text)
        if decoded == text:
            break
        text = decoded
    # normpath keeps a doubled leading slash ("//x" stays "//x"), so every leading slash goes first
    return posixpath.normpath("/" + text.replace("\\", "/").lstrip("/"))


#: A Subsonic address as the gateway passes it on: `/rest` and plain names under it. Anything else that resolves under `/rest` (an escaped `?` or `#`, a space, a control character) is
#: not a name the music server's API has, and is not passed on: decoded text put back into an address could change what the address means.
_SUBSONIC = re.compile(r"/rest(?:/[A-Za-z0-9._~-]+)*")


def _not_found(request: Request, *, vary_accept: bool = False) -> JSONResponse:
    """The one answer for every address the gateway will not pass on, whichever rule refused it: an unknown route of ours, the first-account address, a shut door.
    [vary_accept] marks the answer at "/", whose neighbour (the redirect to a page) depends on the Accept header: a shared cache must not give a browser what
    an API client got."""
    headers = {"Vary": "Accept"} if vary_accept else None
    return JSONResponse(ApiError("not_found").body(request_id_of(request)), status_code=404, headers=headers)


def _accepts_html(request: Request) -> bool:
    """Does the Accept header explicitly name text/html (a browser asking for a page)? No Accept, `*/*` or any other type is not a yes: only an explicit range counts,
    whatever it weighs (a browser's list carries text/html among others), unless its weight is 0 (`text/html;q=0` is a refusal, not a yes)."""
    for wanted in request.headers.get("accept", "").split(","):
        media, *params = wanted.split(";")
        if media.strip().lower() != "text/html":
            continue
        weight = 1.0
        for param in params:
            name, _, value = param.partition("=")
            if name.strip().lower() == "q":
                try:
                    weight = float(value)
                except ValueError:
                    weight = 0.0
        if weight > 0:
            return True
    return False


def _first_page(request: Request) -> RedirectResponse:
    """Where a browser that typed only the address goes: the first page it can use. `/encore/setup` while the owner can still be made there (the very test the setup page
    makes), else the admin site's page."""
    services = getattr(request.app.state, "services", None)
    target = "/encore/setup" if services is not None and owner_setup.is_open(services) else "/encore/admin"
    return RedirectResponse(target, status_code=302, headers={"Cache-Control": "no-store"})


def is_first_account_request(path: str) -> bool:
    """Is this the music server's "make the first administrator" address (`/auth/createAdmin`), however it is written? A music server with no accounts hands its first one to
    whoever asks, so the gateway **never passes that address on, to anybody, from any network** (a second layer: the install makes the administrator before it ever lets the
    server be reached, and Encore's own calls to the music server go to its internal address, never through here). The path is decoded as often as it changes (an address
    written twice-encoded), its dots and doubled slashes resolved, and compared without regard to case or a trailing slash, so no spelling of it gets by."""
    return resolved(path).lower().rstrip("/") == "/auth/createadmin"


def _forward(headers: httpx.Headers | dict[str, str] | object) -> dict[str, str]:
    items = headers.items() if hasattr(headers, "items") else []
    return {k: v for k, v in items if k.lower() not in _HOP and k.lower() != "content-length"}


#: The methods whose answer is not read for its body (measured on 0.64.2: a HEAD and an OPTIONS say in their headers what a GET says, a wrong login being 194 bytes of json and every right
#: answer another length): a call that carries a login with one of them is judged by a ping of the same login instead (`judge_head`, P3-34 slice 2c).
_NO_BODY_METHODS = ("HEAD", "OPTIONS")

#: The methods whose body a music server reads a login from (Go's `ParseForm`: a POST, a PUT, a PATCH; a DELETE's body is passed on but never read).
_FORM_METHODS = ("POST", "PUT", "PATCH")

Pairs = list[tuple[str, str]]


async def read_subsonic_call(request: Request) -> tuple[Pairs, Pairs | None, bool]:
    """What a call to the Subsonic API says, read the way the music server reads it (P3-34 slice 2b review): the address's pairs IN ORDER, the form body's pairs in order (only an
    `application/x-www-form-urlencoded` body of a POST, PUT or PATCH is a form: it is what the music server parses), and whether this server CAN read the call at all (a multipart body is
    not read here, so a login could hide in it: not readable). The one reader for both doors, so what is judged is what the music server will be asked."""
    query = parse_qsl(request.url.query, keep_blank_values=True)
    if request.method not in _FORM_METHODS:
        return query, None, True
    kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if kind == "application/x-www-form-urlencoded":
        return query, parse_qsl((await request.body()).decode("utf-8", "replace"), keep_blank_values=True), True
    return query, None, not kind.startswith("multipart/")


def _ambiguous_answer(query: Pairs) -> Response:
    """The refusal of a call whose login the music server and this server could read differently: a Subsonic answer with code 10, in the format the app asked for."""
    fmt, callback = subsonic_guard.format_of(dict(query))
    body, kind = subsonic_guard.refusal_body(fmt, callback, "Send your name and your password once, in one place.", code=10)
    return Response(body, status_code=400, headers={"Content-Type": kind, "Cache-Control": "no-store"})


class AttemptHolder:
    """Owns a worker-created in-flight attempt while the asynchronous request owns its lifetime.

    The holder exists before the worker is awaited. If the request is cancelled while that worker reserves a login slot, `close` runs first;
    the worker's later `put` releases the slot at once instead of leaving it reserved forever. `release` is deliberately duck-typed so the
    home-door wrapper can represent either a slot or an immediate refusal.
    """

    def __init__(self) -> None:
        self._attempt: Any = None
        self._closed = False
        self._lock = threading.Lock()

    def put(self, attempt: Any) -> None:
        with self._lock:
            if self._attempt is not None:
                raise RuntimeError("a home login attempt was put twice")
            if not self._closed:
                self._attempt = attempt
                return
        attempt.release()

    def close(self) -> None:
        with self._lock:
            self._closed = True
            attempt, self._attempt = self._attempt, None
        if attempt is not None:
            attempt.release()


class HomeGuard(Protocol):
    """What the gateway asks of the guard at the home door (P3-34 slice 2b): a refusal to answer with instead of passing the call on, and the outcome once the music server has answered. See
    `routes.common.HomeLoginGuard`."""

    def begin(self, request: Request, login: Any, holder: AttemptHolder) -> Any: ...

    def settle(self, request: Request, login: Any, *, refused: bool) -> None: ...


def mount(
    app: FastAPI,
    upstream: str,
    *,
    client: httpx.AsyncClient | None = None,
    public: Callable[[Request], bool] | None = None,
    authorize_public: Callable[[Request, Any], Awaitable[None]] | None = None,
    web_page_open: Callable[[Request], bool] | None = None,
    home_guard: HomeGuard | None = None,
    member: Callable[[str], bool] | None = None,
) -> None:
    """Adds the catch-all route that passes everything not handled by this server to [upstream]. Call it after every other route.

    **The music server's own web page, its sign-in and its `/api` are shut by default, for everybody** (P3-34, audit B-56): they answer the 404 of an unknown route of ours, unless
    [web_page_open] says the visitor may (the Host switched the page on and the server can PROVE the visitor is at home: a private address is not proof where Docker hides the
    visitor's address). Without [web_page_open] they are always shut. Everything else a client of the music server asks for is the Subsonic API (`/rest/...`), which is all the
    app and the Subsonic apps people already use ask for. Before, they were passed to anything that looked private: through a port forward to a Docker Desktop host they would
    have put a second, unguarded front door on the internet (AUDIT B12, B-56).

    The Subsonic API that is left is guarded as well (AUDIT B12b): [authorize_public] is awaited for such a request, with the login the call carries, before anything is passed on,
    and raises an `ApiError` to refuse it. BOTH doors decide the login from one reader (`read_subsonic_call`: the address and the form body, never a header, a repeated name or a second kind of
    secret refused): what the guard judges is what the music server will check. Without it the music server would be the only door where wrong passwords are not slowed (measured:
    40 wrong sign-ins in 0.6 s, none refused). A request from the home network is not asked to sign in that way (the apps that send `p=` must keep working), but with [home_guard] its wrong
    logins are COUNTED from the music server's own answer and a guesser is refused before the call is passed on (P3-34 slice 2b): only a small, sized json or xml answer is ever read
    (`subsonic_guard`); a song, a picture or a large list streams untouched.

    A browser that types only the bare address ("/", an explicit text/html Accept) from a visitor the admin pages accept, while the music server's web page is shut for them, is sent
    (302, no-store) to the first page it can use: `/encore/setup` while no owner exists, else `/encore/admin`. Every other request keeps exactly the answer it had: no Accept, `*/*`,
    another type, another method or path, a public visitor, a Subsonic client, and "/" for a visitor the music server's page is open to.

    **A music server of the person's own** (P3-11) has accounts Encore did not make: [member] says whether a name is a person of this server, and a call naming
    anybody else is answered here as a wrong password, never passed on. Only calls that read are passed on to it. A token of that server's own (`jwt`, `apiKey`) is not passed on, and only the headers
    a Subsonic app needs reach it (a server set to trust a signed-in name in a header must never get one from a visitor).
    """
    base = upstream.rstrip("/")
    http = client or httpx.AsyncClient(timeout=httpx.Timeout(30.0, connect=5.0), follow_redirects=False)

    async def judge_head(request: Request, login: Any, query: Pairs) -> None:
        """A HEAD carries no body, so the gateway cannot read what the music server says about its login, and a HEAD says the same thing in its HEADERS (measured, 0.64.2: a wrong login is always
        `application/json` of 194 bytes, 168 with gzip; every right answer differs in type or length): a guesser who sent only HEADs could tell a right password from a wrong one without ever being
        counted. So a HEAD that carries a login is judged by a GET `ping` of the SAME login (the very values the HEAD carried), through the same guard, before the HEAD is passed on (P3-34 slice 2c).
        It costs one tiny call, and a HEAD with a login is rare. A music server that does not answer the ping leaves the HEAD to be answered (or not) as it would have been."""
        assert home_guard is not None
        params = [(name, value) for name, value in query if name in ("u", "p", "t", "s", "jwt", "apiKey")]
        url = f"{base}/rest/ping.view?" + urlencode([*params, ("v", "1.16.1"), ("c", "encore-gateway"), ("f", "json")])
        headers = {"accept-encoding": "identity", "x-forwarded-for": request.client.host if request.client else ""}
        try:
            answer = await http.send(http.build_request("GET", url, headers=headers), stream=True)
        except httpx.HTTPError as error:
            log.info("the music server did not answer the ping that judges a HEAD: %s", type(error).__name__)
            return
        try:
            mode = subsonic_guard.how_to_read(
                answer.status_code,
                answer.headers.get("content-type", ""),
                answer.headers.get("content-length"),
                "chunked" in answer.headers.get("transfer-encoding", "").lower(),
                answer.headers.get("content-encoding", "identity").strip().lower() not in ("", "identity"),
            )
            verdict = "unknown"
            if mode == "read":
                verdict = subsonic_guard.judge(b"".join([piece async for piece in answer.aiter_raw(_CHUNK)]))
            elif mode == "accepted":
                verdict = "accepted"
            if verdict != "unknown":
                await run_in_threadpool(home_guard.settle, request, login, refused=verdict == "refused")
        finally:
            await answer.aclose()

    @app.api_route("/{path:path}", methods=["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"], include_in_schema=False)
    async def pass_on(path: str, request: Request) -> Response:
        if path.startswith("encore/") or path == "encore":
            # An unknown route of our own is ours to say "not found" about, not Navidrome's.
            return _not_found(request)
        if is_first_account_request(path):
            return _not_found(request)
        where = resolved(path)
        login = None  # the login a Subsonic call carries at the home door, when the guard counts it (P3-34 slice 2b)
        attempt: Any = None  # the slot that check holds while the music server answers (slice 2d)
        holder: AttemptHolder | None = None
        if where == "/rest" or where.startswith("/rest/"):
            if not _SUBSONIC.fullmatch(where):
                return _not_found(request)
            query, form, readable = await read_subsonic_call(request)
            if not readable or subsonic_guard.is_ambiguous(query, form):
                return _ambiguous_answer(query)
            carried = subsonic_guard.read_login(query, form)
            if member is not None:
                pairs = [*query, *(form or [])]
                names = {value for name, value in pairs if name == "u" and value}
                other = any(name in ("jwt", "apiKey") for name, _ in pairs)
                if other or not all([await run_in_threadpool(member, value) for value in names]):
                    fmt, callback = subsonic_guard.format_of(dict(pairs))
                    content, kind = subsonic_guard.refusal_body(fmt, callback, "Wrong username or password", code=40)
                    return Response(content, headers={"Content-Type": kind, "Cache-Control": "no-store"})
                if where.removeprefix("/rest/").removesuffix(".view") not in _OWN_SERVER_CALLS:
                    fmt, callback = subsonic_guard.format_of(dict(pairs))
                    content, kind = subsonic_guard.refusal_body(
                        fmt, callback, "Do this in your music server itself: Encore changes nothing there.", code=50
                    )
                    return Response(content, headers={"Content-Type": kind, "Cache-Control": "no-store"})
            from_the_internet = public is not None and public(request)
            if from_the_internet and authorize_public is not None:
                await authorize_public(request, carried)  # raises ApiError: the app's handler answers in the usual envelope
            path = where[1:]  # what was judged is what the music server is asked
            if home_guard is not None and not from_the_internet and carried is not None:
                login = carried
                # In a worker thread, not on the event loop: the first accepted login and an hourly renewal are written to the database, and a busy database must not stall every other call.
                holder = AttemptHolder()
                try:
                    attempt = await run_in_threadpool(home_guard.begin, request, login, holder)
                except BaseException:
                    holder.close()
                    raise
                if attempt.refusal is not None:
                    status, headers, content = attempt.refusal
                    holder.close()
                    return Response(content, status_code=status, headers=headers)
        elif web_page_open is None or not web_page_open(request):
            # The bare address, typed in a browser: it is not a page of the music server (shut for this visitor) and not an API address, so a person who only
            # typed it would get the 404 of an unknown route. They are sent to the first page they can use instead - only a browser (an explicit text/html
            # Accept on exactly "/"), only from a visitor the admin pages accept (the same public test as `refuse_public`), and only while the music server's own
            # page is shut for them: with it open, "/" is that page, exactly as before.
            if (
                request.url.path == "/"
                and request.method in ("GET", "HEAD")
                and _accepts_html(request)
                and (public is None or not public(request))
            ):
                return _first_page(request)
            return _not_found(request, vary_accept=request.url.path == "/")
        try:
            if attempt is not None and request.method in _NO_BODY_METHODS:
                await judge_head(request, login, query)
            url = f"{base}/{path}" + (f"?{request.url.query}" if request.url.query else "")
            headers = _forward(request.headers)
            if member is not None:
                headers = {name: value for name, value in headers.items() if name.lower() in _OWN_SERVER_HEADERS}
            # httpx would ask for gzip when the phone did not; the phone's own choice is what the music server must see. EXCEPT a call whose login is being counted: the music server compresses its
            # answers for a client that asks (measured, 0.64.2: a wrong-login answer of 168 bytes, gzip), and a refusal that cannot be read must not be mistaken for a login that passed. Those calls are
            # answered uncompressed (a list at home is a few kilobytes more on a local network; a song is not affected, it is never compressed).
            if login is not None:
                headers["accept-encoding"] = "identity"
            else:
                headers.setdefault("accept-encoding", "identity")
            headers["x-forwarded-for"] = request.client.host if request.client else ""
            headers["x-forwarded-proto"] = request.url.scheme
            # The request's id goes to the music server too (it logs it as its `requestId`): what the phone sent when it was a plain id, else the one this server made (P1-19).
            if (rid := request_id_of(request)) is not None:
                headers["x-request-id"] = rid
            body = await request.body() if request.method in ("POST", "PUT", "PATCH", "DELETE") else None
            try:
                built = http.build_request(request.method, url, headers=headers, content=body)
                answer = await http.send(built, stream=True)
            except httpx.HTTPError as error:
                log.info("the music server did not answer %s %s: %s", request.method, path, type(error).__name__)
                return JSONResponse(
                    ApiError("server_busy", "The music server is not answering. Try again in a moment.").body(), status_code=503
                )

            async def chunks() -> AsyncIterator[bytes]:
                try:
                    async for piece in answer.aiter_raw(_CHUNK):
                        yield piece
                except (
                    httpx.HTTPError
                ) as error:  # the music server went away half-way: the client sees a short body and asks again
                    log.info("the music server stopped sending %s: %s", path, type(error).__name__)
                finally:
                    await answer.aclose()

            out = _forward(answer.headers)
            # The body is passed on as it came (still compressed if it was), so its length and encoding headers stay true.
            for keep in ("content-length", "content-encoding"):
                if keep in answer.headers:
                    out[keep] = answer.headers[keep]
            if (
                login is not None and home_guard is not None and request.method not in _NO_BODY_METHODS
            ):  # those were judged by their ping above
                # What the music server said about the login, decided on EVIDENCE (`subsonic_guard.how_to_read`): only a small, sized, uncompressed json or xml answer is read (a wrong login is always
                # exactly that, measured) and is a refusal, an acceptance (an ok, or an error that can only come after the login passed) or nothing we can tell; a song, a picture or a list far larger
                # than any refusal is an acceptance and streams untouched below. Anything else (compressed, chunked, an unknown type, a code 10) is neither counted nor remembered.
                encoding = answer.headers.get("content-encoding", "identity").strip().lower()
                mode = subsonic_guard.how_to_read(
                    answer.status_code,
                    answer.headers.get("content-type", ""),
                    answer.headers.get("content-length"),
                    "chunked" in answer.headers.get("transfer-encoding", "").lower(),
                    encoding not in ("", "identity"),
                )
                if mode == "read":
                    content = b"".join([piece async for piece in answer.aiter_raw(_CHUNK)])
                    await answer.aclose()
                    verdict = subsonic_guard.judge(content)
                    if verdict != "unknown":
                        await run_in_threadpool(home_guard.settle, request, login, refused=verdict == "refused")
                    return Response(content, status_code=answer.status_code, headers=out)
                if mode == "accepted":
                    await run_in_threadpool(home_guard.settle, request, login, refused=False)
            if request.method == "HEAD":
                await answer.aclose()
                return Response(status_code=answer.status_code, headers=out)
            return StreamingResponse(chunks(), status_code=answer.status_code, headers=out)
        finally:
            if holder is not None:
                holder.close()
