"""The server's disk, for the Storage page, and the Host's limits on what Encore keeps (P3-13, REQ-HST-13).

**Counting.** A big library has a hundred thousand files, so no request ever walks it: [Meter] counts on a thread of its own, only when somebody looks
and the last count is old, rests between batches, and stores the totals in the data folder so that a restart shows them at once. A folder that cannot
be read keeps the last count: an unplugged disk is not an empty library.

**Limits.** The storage limit is about what Encore itself keeps (`<music>/Encore/`), never the Host's own music; the biggest-song limits are about one
fetched song. Neither deletes anything: past a limit, nothing MORE is kept.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .config import Settings
from .db import Database
from .host_settings import HostSettings
from .ids import now_ms

log = logging.getLogger("encore_server.storage")

LIMIT_KEY = "storage.limit_gb"
SONG_MB_KEY = "storage.max_song_mb"
SONG_MINUTES_KEY = "storage.max_song_minutes"

#: Held by whoever writes a kept song, from the question "is there room?" until the file is in place, so that two writers never both take the last room.
PLACING = threading.RLock()

#: When the page says "nearly full": this share of the storage limit is used.
NEARLY = 0.9

_AUDIO = {".flac": "flac", ".opus": "opus", ".mp3": "mp3"}
_OTHER_AUDIO = {
    ".ogg",
    ".oga",
    ".m4a",
    ".m4b",
    ".aac",
    ".wav",
    ".aif",
    ".aiff",
    ".alac",
    ".wma",
    ".ape",
    ".wv",
    ".dsf",
    ".dff",
    ".mka",
}
#: The counted parts in the order the bar draws them. Podcasts and audiobooks become rows of their own here.
MUSIC_PARTS = (("flac", "FLAC"), ("opus", "Opus"), ("mp3", "MP3"), ("music", "Other music"))

_STALE_MS = 10 * 60 * 1000
_REST_EVERY = 500
_REST_S = 0.01


@dataclass(frozen=True)
class Limits:
    #: The room Encore may use for the songs it keeps, in bytes; `None`: no limit but the disk's free-space floor.
    max_kept_bytes: int | None
    max_song_mb: int
    max_song_minutes: int
    #: The Host stored a biggest song. A lossless file is many times a fetched song, so the default above does not apply to it.
    song_chosen: bool = False


def read_limits(db: Database, settings: Settings) -> Limits:
    """The Host's stored choice, else the environment's, read each time it is asked (a change needs no restart). A stored limit of 0 means "no limit"."""
    stored = HostSettings(db).get_many(LIMIT_KEY, SONG_MB_KEY, SONG_MINUTES_KEY)

    def number(key: str, fallback: float) -> float:
        try:
            return float(stored[key])
        except (KeyError, ValueError):
            return fallback

    gb = number(LIMIT_KEY, settings.max_kept_gb)
    return Limits(
        max_kept_bytes=int(gb * 1_000_000_000) if gb > 0 else None,
        max_song_mb=int(number(SONG_MB_KEY, settings.max_file_mb)),
        max_song_minutes=int(number(SONG_MINUTES_KEY, settings.max_song_minutes)),
        song_chosen=SONG_MB_KEY in stored,
    )


def _files(root: Path, skip: Path | None = None) -> Iterator[tuple[os.DirEntry[str], os.stat_result, int]]:
    """Every file under [root] with its stat and the disk (`st_dev`) of its folder. Links are not followed; a folder that cannot be read is left out."""
    skipped = os.path.realpath(skip) if skip is not None else None
    folders = [str(root)]
    seen = 0
    while folders:
        folder = folders.pop()
        try:
            device = os.stat(folder).st_dev
            with os.scandir(folder) as entries:
                listed = list(entries)
        except OSError:
            continue
        for entry in listed:
            seen += 1
            if seen % _REST_EVERY == 0:
                time.sleep(_REST_S)
            try:
                if entry.is_dir(follow_symlinks=False):
                    if skipped is None or os.path.realpath(entry.path) != skipped:
                        folders.append(entry.path)
                elif entry.is_file(follow_symlinks=False):
                    yield entry, entry.stat(follow_symlinks=False), device
            except OSError:
                continue


def folder_bytes(root: Path) -> int:
    """How much the files under [root] weigh now (0 for a folder that is not there)."""
    return sum(about.st_size for _, about, _ in _files(root))


def _device(path: Path) -> int | None:
    try:
        return os.stat(path).st_dev
    except OSError:
        return None


def count(music_dir: Path, data_dir: Path, kept_root: Path) -> dict[str, Any] | None:
    """One full count, or `None` when the music folder cannot be listed (the last count is then kept)."""
    try:
        with os.scandir(music_dir):
            pass
    except OSError:
        return None
    disk = _device(music_dir)
    parts = {name: 0 for name, _ in MUSIC_PARTS}
    encore = kept = on_disk = 0
    kept_prefix = str(kept_root) + os.sep
    for entry, about, device in _files(music_dir, skip=data_dir):
        ours = entry.path.startswith(kept_prefix)
        suffix = os.path.splitext(entry.name)[1].lower()
        part = _AUDIO.get(suffix) or ("music" if suffix in _OTHER_AUDIO else None)
        if ours:
            kept += about.st_size
        if part is not None:
            parts[part] += about.st_size
        elif ours:
            encore += about.st_size  # the folder pictures Encore wrote
        else:
            continue  # the Host's own pictures, videos and papers: part of "other files on this disk"
        if device == disk:
            on_disk += about.st_size
    data_same_disk = _device(data_dir) == disk
    data = folder_bytes(data_dir)
    return {
        "parts": parts,
        "encore": encore + data,
        "kept": kept,
        "onDisk": on_disk + (data if data_same_disk else 0),
        "countedAt": now_ms(),
    }


class Meter:
    """The last count, and the thread that makes the next one. One count runs at a time."""

    FILE = "storage-count.json"

    def __init__(self, music_dir: Path, data_dir: Path, kept_root: Path) -> None:
        self._music, self._data, self._kept = music_dir, data_dir, kept_root
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._last = self._load()

    def _load(self) -> dict[str, Any] | None:
        try:
            stored = json.loads((self._data / self.FILE).read_text(encoding="utf-8"))
            return stored if {"parts", "encore", "kept", "onDisk", "countedAt"} <= stored.keys() else None
        except (OSError, ValueError, AttributeError):
            return None

    @property
    def last(self) -> dict[str, Any] | None:
        return self._last

    def counting(self) -> bool:
        thread = self._thread
        return thread is not None and thread.is_alive()

    def refresh_if_old(self, older_than_ms: int = _STALE_MS) -> None:
        with self._lock:
            if self.counting() or (self._last is not None and now_ms() - self._last["countedAt"] < older_than_ms):
                return
            self._thread = threading.Thread(target=self._count, name="storage-count", daemon=True)
            self._thread.start()

    def wait(self, timeout: float = 30.0) -> None:
        thread = self._thread
        if thread is not None:
            thread.join(timeout)

    def _count(self) -> None:
        try:
            found = count(self._music, self._data, self._kept)
            if found is None:
                log.warning("the music folder could not be read, so the storage count was not renewed")
                return
            self._last = found
            temporary = self._data / (self.FILE + ".tmp")
            temporary.write_text(json.dumps(found), encoding="utf-8")
            os.replace(temporary, self._data / self.FILE)
        except OSError as error:
            log.warning("the storage count was not saved: %s", error.strerror)

    def report(self) -> dict[str, Any]:
        """What the page draws: the parts, then what else is on the disk that holds the music, then the free room. Cheap; never walks."""
        try:
            usage = shutil.disk_usage(self._music)
            disk: dict[str, int] | None = {"totalBytes": usage.total, "freeBytes": usage.free}
        except OSError:
            disk = None
        last = self._last
        parts: list[dict[str, Any]] = []
        if last is not None:
            parts = [{"id": name, "label": label, "bytes": last["parts"].get(name, 0)} for name, label in MUSIC_PARTS]
            parts.append({"id": "encore", "label": "Encore itself", "bytes": last["encore"]})
            if disk is not None:
                rest = max(0, disk["totalBytes"] - disk["freeBytes"] - last["onDisk"])
                parts.append({"id": "rest", "label": "Other files on this disk", "bytes": rest})
        if disk is not None:
            parts.append({"id": "free", "label": "Free", "bytes": disk["freeBytes"]})
        return {
            "parts": parts,
            "disk": disk,
            "keptBytes": last["kept"] if last else None,
            "countedAt": last["countedAt"] if last else None,
            "counting": self.counting(),
        }
