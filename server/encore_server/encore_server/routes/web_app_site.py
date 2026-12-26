"""The browser app's addresses (P6-02): its page and files under `/encore/play/`, the fonts it falls back to, and the short address a person types.

Unlike the admin site these answer on the away address too (the player is reached from outside), so nothing here refuses a public request. They are registered before
the music server's catch-all, like the admin's.
"""

from __future__ import annotations

from fastapi import Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response

from .. import web_app
from ..errors import ApiError


def _no_build() -> Response:
    return HTMLResponse(web_app.NO_BUILD_PAGE, status_code=404, headers=web_app.NO_BUILD_HEADERS)


def _serve(request: Request, path: str) -> Response:
    gzip_ok = "gzip" in request.headers.get("accept-encoding", "").lower()
    found = request.app.state.web_app.file(path, gzip_ok=gzip_ok)
    if found is None:
        raise ApiError("not_found")
    headers = {**web_app.HEADERS, "ETag": found.etag, "Vary": "Accept-Encoding"}
    if request.headers.get("if-none-match") == found.etag:
        return Response(status_code=304, headers=headers)
    if found.gzipped:
        headers["Content-Encoding"] = "gzip"
    # Sent from the disk in pieces (HEAD and ranges included): a slow reader holds a piece, not the file.
    return FileResponse(found.path, headers=headers, media_type=found.kind)


def app_page(request: Request) -> Response:
    """`GET /encore/play/`: the app's page. It holds no data: the app asks for a sign-in."""
    return _serve(request, "index.html") if request.app.state.web_app.built() else _no_build()


def app_file(path: str, request: Request) -> Response:
    """`GET /encore/play/{path}`: a file of the build (anything else is the same 404 as any unknown route)."""
    return _serve(request, path) if path else app_page(request)


def fallback_font(path: str, request: Request) -> Response:
    """`GET /encore/play/fallback-fonts/{path}`: a font for letters the app's own font lacks, asked of Google by this server, never by the browser."""
    try:
        kept = request.app.state.fallback_fonts.get(path)
    except web_app.FontsBusy:
        raise ApiError("server_busy", retry_after_ms=1000) from None
    if kept is None:
        raise ApiError("not_found")
    kind = web_app.TYPES.get("." + path.rsplit(".", 1)[-1], "application/octet-stream")
    headers = {**web_app.HEADERS, "Cache-Control": "public, max-age=2592000, immutable"}
    return FileResponse(kept, headers=headers, media_type=kind)


def short_play(request: Request) -> Response:
    """`GET /play` and `GET /encore/play`: the short addresses a person types. To the page, whose files are relative to the slash."""
    if not request.app.state.web_app.built():
        return _no_build()
    return RedirectResponse("/encore/play/", status_code=302, headers={"Cache-Control": "no-store"})
