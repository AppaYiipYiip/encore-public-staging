"""The app in a browser (P6-02, D-55): the Flutter app built for the web, served by this server so that a visitor installs nothing.

Not the admin site and not kept like it: the admin (docs/36 section 2) is home-only, while the player is reached from outside too, so nothing here refuses a public
request. Everything it loads comes from this server: the built engine (`flutter build web --no-web-resources-cdn`) and the fonts for letters the app's own font lacks,
which the engine would otherwise ask Google for and which this server fetches once instead (`FallbackFonts`).

The policy is the admin's plus what the built app cannot do without: `'wasm-unsafe-eval'` (the engine and the database are WebAssembly), `'unsafe-inline'` styles (the
engine styles its own elements), `blob:` for decoded pictures, and workers of this origin (the database runs in one). No script from anywhere else and no inline script.
"""

from __future__ import annotations

import gzip
import logging
import os
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import httpx

log = logging.getLogger("encore_server.web_app")

#: Where the build is put when no other folder is named (`ENCORE_WEB_APP_DIR`).
PACKAGED_DIR = Path(__file__).resolve().parent / "web_app"

CSP = (
    "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
    "font-src 'self' data:; connect-src 'self'; media-src 'self' blob:; worker-src 'self' blob:; manifest-src 'self'; "
    "base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)

#: Sent with every page and file of the player. The build's file names do not change between versions, so a browser asks every time and is answered 304.
HEADERS = {
    "Content-Security-Policy": CSP,
    "Referrer-Policy": "no-referrer",
    "X-Content-Type-Options": "nosniff",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
    "Cache-Control": "no-cache",
}

TYPES = {
    ".html": "text/html; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".json": "application/json",
    ".wasm": "application/wasm",
    ".png": "image/png",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".woff2": "font/woff2",
}

#: Not worth squeezing again.
_ALREADY_SMALL = {".png", ".woff2"}


@dataclass(frozen=True)
class Served:
    body: bytes
    kind: str
    etag: str
    gzipped: bool


class WebApp:
    """The files of one build. Compressed copies are made when first asked for and kept while the file does not change."""

    def __init__(self, folder: Path | None) -> None:
        self.folder = (folder or PACKAGED_DIR).resolve()
        self._squeezed: dict[Path, tuple[str, bytes]] = {}
        self._lock = threading.Lock()

    def file(self, path: str, *, gzip_ok: bool) -> Served | None:
        """The file at `path` of the build, or None: no build, no such file, a hidden name or a name that would leave the folder."""
        parts = path.split("/")
        if any(not part or part.startswith(".") or "\\" in part or ":" in part or "\0" in part for part in parts):
            return None
        target = self.folder.joinpath(*parts).resolve()
        if not target.is_relative_to(self.folder) or not target.is_file():
            return None
        stat = target.stat()
        tag = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
        suffix = target.suffix.lower()
        kind = TYPES.get(suffix, "application/octet-stream")
        if not gzip_ok or suffix in _ALREADY_SMALL or stat.st_size < 1024:
            return Served(target.read_bytes(), kind, f'"{tag}"', False)
        with self._lock:
            kept = self._squeezed.get(target)
            if kept is None or kept[0] != tag:
                kept = (tag, gzip.compress(target.read_bytes(), compresslevel=6, mtime=0))
                self._squeezed[target] = kept
        return Served(kept[1], kind, f'"{tag}-gz"', True)


#: What the engine may ask for: a file of the Noto families or Roboto, as Google's font host names them.
FONT_PATH = re.compile(r"^(roboto|noto[a-z0-9]{0,60})/v[0-9]{1,3}/[A-Za-z0-9_-]{1,200}(\.[0-9]{1,3})?\.(ttf|otf|woff2)$")
_FONT_HOST = "https://fonts.gstatic.com/s/"
_FONT_FILE_LIMIT = 16 * 1024 * 1024
_FONT_FOLDER_LIMIT = 256 * 1024 * 1024
#: The names as the built script lists them (the engine's own list of the fonts it can ask for).
_LISTED_FONT = re.compile(r"(?:roboto|noto[a-z0-9]{0,60})/v[0-9]{1,3}/[A-Za-z0-9_.-]{1,200}\.(?:ttf|otf|woff2)")
#: How long a font that could not be had is not asked for again, and how long a request waits for its turn to ask.
_AGAIN_AFTER_S = 60.0
_TURN_WAIT_S = 10.0


class FallbackFonts:
    """The fonts the engine needs for letters Figtree does not have (Chinese, Arabic, emoji): fetched once by the server, kept in its data folder, so a browser never
    speaks to Google. The address is public, so only the names the served build itself lists are ever asked for, only from that one host, bounded in size."""

    def __init__(self, folder: Path, build: Path, client: httpx.Client | None = None) -> None:
        self.folder = folder
        self._script = build / "main.dart.js"
        self._http = client or httpx.Client(timeout=httpx.Timeout(20.0, connect=5.0), follow_redirects=False)
        self._turns = threading.BoundedSemaphore(4)
        self._lock = threading.Lock()
        self._listed: tuple[str, frozenset[str]] | None = None
        self._failed: dict[str, float] = {}

    def _names(self) -> frozenset[str]:
        """The font names of the build being served, read again when the build changes."""
        try:
            stat = self._script.stat()
            tag = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
            with self._lock:
                if self._listed is None or self._listed[0] != tag:
                    text = self._script.read_text(encoding="utf-8", errors="replace")
                    self._listed = (tag, frozenset(_LISTED_FONT.findall(text)))
                return self._listed[1]
        except OSError:
            return frozenset()

    def get(self, path: str) -> bytes | None:
        if FONT_PATH.fullmatch(path) is None or path not in self._names():
            return None
        kept = self.folder / path.replace("/", "__")
        if kept.is_file():
            return kept.read_bytes()
        failed = self._failed.get(path)
        if failed is not None and time.monotonic() - failed < _AGAIN_AFTER_S:
            return None
        if not self._turns.acquire(timeout=_TURN_WAIT_S):
            return None
        try:
            answer = self._http.get(_FONT_HOST + path)
        except httpx.HTTPError as error:
            log.info("a font for the browser app could not be fetched: %s", type(error).__name__)
            self._failed[path] = time.monotonic()
            return None
        finally:
            self._turns.release()
        body = answer.content
        if answer.status_code != 200 or len(body) > _FONT_FILE_LIMIT:
            self._failed[path] = time.monotonic()
            return None
        self._keep(kept, body)
        return body

    def _keep(self, target: Path, body: bytes) -> None:
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            if sum(f.stat().st_size for f in self.folder.iterdir() if f.is_file()) + len(body) > _FONT_FOLDER_LIMIT:
                return
            part = target.with_name(f"{target.name}.{os.getpid()}.{threading.get_ident()}.part")
            part.write_bytes(body)
            part.replace(target)
        except OSError as error:
            log.warning("a font for the browser app could not be kept: %s", error)
