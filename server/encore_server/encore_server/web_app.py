"""The app in a browser (P6-02, D-55): the Flutter app built for the web, served by this server so that a visitor installs nothing.

Not the admin site and not kept like it: the admin (docs/36 section 2) is home-only, while the player is reached from outside too, so nothing here refuses a public
request. Everything it loads comes from this server: the built engine (`flutter build web --no-web-resources-cdn`) and the fonts for letters the app's own font lacks,
which the engine would otherwise ask Google for and which this server fetches once instead (`FallbackFonts`).

Because anybody may ask, nothing here costs more the more people ask: files are sent from the disk in pieces (the engine is about 7 MB, and a slow reader must not
hold that much memory), and the outside host is asked by a few requests at a time, for a bounded time, and left alone while it fails.

The policy is the admin's plus what the built app cannot do without: `'wasm-unsafe-eval'` (the engine and the database are WebAssembly), `'unsafe-inline'` styles (the
engine styles its own elements), `blob:` for decoded pictures, and workers of this origin (the database runs in one). No script from anywhere else and no inline script.
"""

from __future__ import annotations

import gzip
import hashlib
import logging
import os
import re
import shutil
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

#: What a person reads who opens the player on a server that was made without it.
NO_BUILD_PAGE = (
    "<!DOCTYPE html><html lang='en'><meta charset='utf-8'><meta name='viewport' content='width=device-width'><title>Encore</title>"
    "<p>This server does not have the browser app. Use the Encore app, or ask whoever runs the server to update it.</p>"
)
NO_BUILD_HEADERS = {**HEADERS, "Content-Security-Policy": "default-src 'none'", "Cache-Control": "no-store"}

#: Not worth squeezing again.
_ALREADY_SMALL = {".png", ".woff2"}


@dataclass(frozen=True)
class Served:
    path: Path
    kind: str
    etag: str
    gzipped: bool


class WebApp:
    """The files of one build. A compressed copy is made on the disk when first asked for and replaced when the file changes."""

    def __init__(self, folder: Path | None, copies: Path) -> None:
        self.folder = (folder or PACKAGED_DIR).resolve()
        self.copies = copies
        self._lock = threading.Lock()

    def built(self) -> bool:
        return (self.folder / "index.html").is_file()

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
        if gzip_ok and suffix not in _ALREADY_SMALL and stat.st_size >= 1024:
            squeezed = self._squeezed(target, path, tag)
            if squeezed is not None:
                return Served(squeezed, kind, f'"{tag}-gz"', True)
        return Served(target, kind, f'"{tag}"', False)

    def _squeezed(self, target: Path, name: str, tag: str) -> Path | None:
        """The compressed copy of `target`, made now if there is none of this version; None when the disk will not take it (the plain file is sent then)."""
        which = hashlib.sha256(name.encode()).hexdigest()[:24]
        copy = self.copies / f"{which}-{tag}.gz"
        with self._lock:
            if copy.is_file():
                return copy
            part = self.copies / f".{copy.name}.{os.getpid()}.part"
            try:
                self.copies.mkdir(parents=True, exist_ok=True)
                with (
                    target.open("rb") as source,
                    part.open("wb") as raw,
                    gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=6, mtime=0) as out,
                ):
                    shutil.copyfileobj(source, out, 1 << 20)
                part.replace(copy)
                for older in self.copies.glob(f"{which}-*.gz"):
                    if older != copy:
                        older.unlink(missing_ok=True)
            except OSError as error:
                log.warning("a compressed copy for the browser app could not be written: %s", error)
                part.unlink(missing_ok=True)
                return copy if copy.is_file() else None
            return copy


#: What the engine may ask for: a file of the Noto families or Roboto, as Google's font host names them.
FONT_PATH = re.compile(r"^(roboto|noto[a-z0-9]{0,60})/v[0-9]{1,3}/[A-Za-z0-9_-]{1,200}(\.[0-9]{1,3})?\.(ttf|otf|woff2)$")
_FONT_HOST = "https://fonts.gstatic.com/s/"
_FONT_FILE_LIMIT = 16 * 1024 * 1024
_FONT_FOLDER_LIMIT = 256 * 1024 * 1024
#: The names as the built script lists them (the engine's own list of the fonts it can ask for).
_LISTED_FONT = re.compile(r"(?:roboto|noto[a-z0-9]{0,60})/v[0-9]{1,3}/[A-Za-z0-9_.-]{1,200}\.(?:ttf|otf|woff2)")
#: How long a name the host does not have, or a host that fails, is left alone.
_AGAIN_AFTER_S = 60.0
#: How long one fetch may take in all. The client's own limits are per read, so a host that drips would hold its turn for ever.
_FONT_DEADLINE_S = 20.0
_TURNS = 4


class FontsBusy(Exception):
    """This font cannot be had right now (every turn is taken, or the host is failing). Ask again shortly."""


class FallbackFonts:
    """The fonts the engine needs for letters Figtree does not have (Chinese, Arabic, emoji): fetched once by the server, kept in its data folder, so a browser never
    speaks to Google. The address is public, so only the names the served build itself lists are ever asked for, only from that one host, bounded in size and time,
    by four requests at most: the fifth is told at once to come back (the engine does, a second later), so no worker waits."""

    def __init__(self, folder: Path, build: Path, client: httpx.Client | None = None) -> None:
        self.folder = folder
        self._script = build / "main.dart.js"
        self._http = client or httpx.Client(timeout=httpx.Timeout(10.0, connect=5.0), follow_redirects=False)
        self._turns = threading.BoundedSemaphore(_TURNS)
        self._lock = threading.Lock()
        self._listed: tuple[str, frozenset[str]] | None = None
        self._missing: dict[str, float] = {}
        self._host_failed: float | None = None

    def _names(self) -> frozenset[str]:
        """The font names of the build being served, read again when the build changes."""
        try:
            stat = self._script.stat()
            tag = f"{stat.st_mtime_ns:x}-{stat.st_size:x}"
            with self._lock:
                if self._listed is None or self._listed[0] != tag:
                    with self._script.open(encoding="utf-8", errors="replace") as script:
                        self._listed = (tag, frozenset(_LISTED_FONT.findall(script.read())))
                return self._listed[1]
        except OSError:
            return frozenset()

    def get(self, path: str) -> Path | None:
        """The kept file of this font, fetched now if need be; None when there is no such font; [FontsBusy] when it cannot be had just now."""
        if FONT_PATH.fullmatch(path) is None or path not in self._names():
            return None
        kept = self.folder / path.replace("/", "__")
        if kept.is_file():
            return kept
        now = time.monotonic()
        if now - self._missing.get(path, -_AGAIN_AFTER_S) < _AGAIN_AFTER_S:
            return None
        if self._host_failed is not None and now - self._host_failed < _AGAIN_AFTER_S:
            raise FontsBusy
        if not self._turns.acquire(blocking=False):
            raise FontsBusy
        try:
            return self._fetch(path, kept)
        finally:
            self._turns.release()

    def _fetch(self, path: str, kept: Path) -> Path | None:
        part = kept.with_name(f".{kept.name}.{os.getpid()}.{threading.get_ident()}.part")
        end = time.monotonic() + _FONT_DEADLINE_S
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            held = sum(f.stat().st_size for f in self.folder.iterdir() if f.is_file() and f.suffix != ".part")
            with self._http.stream("GET", _FONT_HOST + path) as answer:
                if answer.status_code == 429 or answer.status_code >= 500:
                    raise self._host_is_failing(f"it answered {answer.status_code}")
                size = 0
                if answer.status_code == 200:
                    with part.open("wb") as out:
                        for piece in answer.iter_bytes():
                            size += len(piece)
                            if time.monotonic() > end:
                                raise self._host_is_failing("it was too slow")
                            if size > _FONT_FILE_LIMIT or held + size > _FONT_FOLDER_LIMIT:
                                break
                            out.write(piece)
                if answer.status_code != 200 or size > _FONT_FILE_LIMIT or held + size > _FONT_FOLDER_LIMIT:
                    self._missing[path] = time.monotonic()
                    return None
            part.replace(kept)
            return kept
        except httpx.HTTPError as error:
            raise self._host_is_failing(type(error).__name__) from None
        except OSError as error:
            log.warning("a font for the browser app could not be kept: %s", error)
            return None
        finally:
            part.unlink(missing_ok=True)

    def _host_is_failing(self, why: str) -> FontsBusy:
        log.info("the font host is left alone for a while: %s", why)
        self._host_failed = time.monotonic()
        return FontsBusy()
