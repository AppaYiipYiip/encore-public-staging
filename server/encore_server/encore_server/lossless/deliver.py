"""Putting the checked copy into the library, where the music server finds it (P4-04).

**Nothing that is already there is ever overwritten, moved or deleted.** The server can write only in `Encore/`, its own folder (the rest of the person's music is
mounted read-only), and the copy goes where the keeper files songs: `Encore/<artist>/<album>/NN - Title.flac`, a name made from what the LIBRARY says about the song,
never from the name a stranger gave the file.

The steps are made so that stopping at any one leaves nothing half made in the library:

1. the downloaded file is **copied** (slskd's own file stays where it is) to a hidden name in the destination folder, which the music server ignores;
2. that copy, not the download, is checked (`verify.py`), so nothing can change under the check;
3. it gets the library's own tags, so that the music server files it as this very song;
4. it is flushed to the disk and published by making a second name for it with `link`, which **fails** when something is already there, instead of replacing
   it. A disk without hard links (some network shares) moves it instead, with a rename that fails in the same way. So a song appears under its name whole or not
   at all. A disk that can do neither gets nothing.
"""

from __future__ import annotations

import contextlib
import ctypes
import errno
import filecmp
import logging
import os
import secrets
import shutil
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ..keeper.placement import inside, plan_for_ref
from ..keeper.tagging import Tags, tags_of
from ..storage import PLACING
from .album_tags import NAMES
from .verify import MAX_BYTES, Refused

log = logging.getLogger("encore_server.lossless")

#: The start of the hidden name a copy has while it is made. The music server ignores names that start with a dot.
PART_PREFIX = ".encore-lossless-"
#: The share of the music disk that must stay free, besides the size of the copy.
MAX_SAME_NAME = 50


class LibraryProblem(Refused):
    """What is wrong is on this computer (the folder, the disk, a right to read), not with the file: asking another person would not help."""


def copy_in(source: Path, folder: Path) -> Path:
    """Copies [source] (a plain file, not a link) to a new hidden file in [folder] and returns it. It only ever creates."""
    part = folder / f"{PART_PREFIX}{secrets.token_hex(8)}.flac"
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        descriptor = os.open(source, flags)
    except OSError:
        raise LibraryProblem("Encore may not read the file slskd downloaded. Check who may read its download folder.") from None
    with os.fdopen(descriptor, "rb") as incoming:
        about = os.fstat(incoming.fileno())
        if not stat.S_ISREG(about.st_mode) or not 0 < about.st_size <= MAX_BYTES:
            raise Refused("The download is not an ordinary music file.")
        with part.open("xb") as out:
            try:
                left = about.st_size
                while left > 0:
                    chunk = incoming.read(min(left, 1 << 20))
                    if not chunk:
                        raise Refused("The downloaded file changed while it was being copied.")
                    out.write(chunk)
                    left -= len(chunk)
                out.flush()
                os.fsync(out.fileno())
            except BaseException:
                out.close()
                part.unlink(missing_ok=True)
                raise
    return part


def _drop_leftovers(folder: Path) -> None:
    """Hidden copies a run that was stopped in the middle left behind. Only Encore makes files of this name, and only one copy is made at a time."""
    for entry in folder.glob(f"{PART_PREFIX}*.flac"):
        if entry.is_file() and not entry.is_symlink():
            with contextlib.suppress(OSError):
                entry.unlink()


def set_tags(part: Path, tags: Tags, cover: bytes | None, album: dict[str, list[str]] | None = None) -> None:
    """Replaces what the stranger's file said about itself with what the library says about the song. The sound is not touched.

    [album] is the original file's own artist and album tags (`album_tags.py`). When there are any, they are the whole of what the copy says about its artists
    and its album: one the original lacks is left out too, so that the music server files the copy on the very same album."""
    from mutagen.flac import FLAC, Picture

    try:
        audio = FLAC(str(part))  # type: ignore[no-untyped-call, unused-ignore]
        audio.delete()  # type: ignore[no-untyped-call, unused-ignore]
        audio.clear_pictures()  # type: ignore[no-untyped-call, unused-ignore]
        values: dict[str, list[str]] = {
            "title": [tags.title],
            "artist": [tags.artist],
            "albumartist": [tags.album_artist or tags.artist],
        }
        if len(tags.artists) > 1:
            values["artists"] = list(tags.artists)
        for name, value in (
            ("album", tags.album),
            ("tracknumber", tags.track),
            ("discnumber", tags.disc),
            ("date", tags.year),
            ("isrc", tags.isrc),
            ("musicbrainz_trackid", tags.mbid),
        ):
            if value:
                values[name] = [str(value)]
        if album:
            values = {name: listed for name, listed in values.items() if name not in NAMES} | album
        for name, listed in values.items():
            audio[name] = listed
        if cover:
            picture = Picture()  # type: ignore[no-untyped-call, unused-ignore]
            picture.type = 3
            picture.mime = "image/png" if cover.startswith(b"\x89PNG") else "image/jpeg"
            picture.data = cover
            audio.add_picture(picture)  # type: ignore[no-untyped-call, unused-ignore]
        audio.save()  # type: ignore[no-untyped-call, unused-ignore]
    except Exception:  # noqa: BLE001 - a file mutagen cannot write is not put in the library
        log.info("the tags of a lossless copy could not be written", exc_info=True)
        raise Refused("The file's tags could not be written, so it was not added.") from None


def publish(part: Path, wanted: Path) -> Path:
    """Gives [part] its final name without ever replacing anything: the name itself, or `name (2)` and so on. Returns it; [part] is gone.

    A name that already holds these very bytes is used as it is (a run that was stopped just after publishing does not make a second copy)."""
    with part.open(
        "rb+"
    ) as handle:  # the tags were written into it after the copy: all of it is on the disk before it has a name people see
        os.fsync(handle.fileno())
    for number in range(1, MAX_SAME_NAME + 1):
        target = wanted if number == 1 else wanted.with_name(f"{wanted.stem} ({number}){wanted.suffix}")
        try:
            _name(part, target)
        except FileExistsError:
            with contextlib.suppress(OSError):
                if target.is_file() and not target.is_symlink() and filecmp.cmp(part, target, shallow=False):
                    part.unlink(missing_ok=True)
                    return target
            continue
        part.unlink(missing_ok=True)
        return target
    raise LibraryProblem("The library already has too many files with that name.")


def _name(part: Path, target: Path) -> None:
    """Makes the whole of [part] appear as [target] in one step; raises `FileExistsError` when anything is already there."""
    try:
        os.link(part, target)
        return
    except FileExistsError:
        raise
    except OSError as error:
        log.info("this disk has no hard links (%s): the copy is moved to its name instead", error.strerror)
    try:
        _rename_new(part, target)
    except FileExistsError:
        raise
    except OSError as error:
        log.warning("the music disk cannot name a file without risk to another: %s", error.strerror)
        raise LibraryProblem("The disk your music is on cannot add a file safely, so nothing was added.") from None


#: `renameat2`: "relative to the folder the program is in", and "never replace".
_AT_FDCWD, _RENAME_NOREPLACE = -100, 1


def _rename_new(part: Path, target: Path) -> None:
    """A rename that refuses to replace. Plain `rename` on Linux replaces silently, so it is `renameat2` with its flag; Windows' own rename already refuses."""
    if os.name == "nt":
        os.rename(part, target)
        return
    renameat2 = getattr(ctypes.CDLL(None, use_errno=True), "renameat2", None)
    if renameat2 is None:
        raise OSError(errno.ENOSYS, os.strerror(errno.ENOSYS))
    if renameat2(_AT_FDCWD, os.fsencode(part), _AT_FDCWD, os.fsencode(target), _RENAME_NOREPLACE) != 0:
        code = ctypes.get_errno()
        raise OSError(code, os.strerror(code), str(target))  # EEXIST comes out as FileExistsError


def add_to_library(
    source: Path,
    ref: dict[str, Any],
    *,
    music_dir: Path,
    kept_root: Path,
    check: Callable[[Path], object],
    cover: bytes | None = None,
    album: dict[str, list[str]] | None = None,
    min_free_gb: float = 0.0,
    room: Callable[[int], None] | None = None,
) -> Path:
    """The whole way in. [check] raises [Refused] for a file that must not be added; [ref] is the song as `refs.get_ref(..., facts=True)` gives it."""
    placement = plan_for_ref(kept_root, ref, ".flac")
    try:
        size = source.stat().st_size
    except OSError:
        raise LibraryProblem("Encore may not read the file slskd downloaded. Check who may read its download folder.") from None
    if not inside(music_dir, placement.path):
        raise LibraryProblem("That song's folder leads outside the music folder, so nothing was written.")
    try:
        PLACING.acquire()  # from "is there room?" until the file is in place: no keep takes the same last room meanwhile
        if room is not None:
            room(size)
        placement.folder.mkdir(parents=True, exist_ok=True)
        if not inside(music_dir, placement.folder):
            raise LibraryProblem("That song's folder leads outside the music folder, so nothing was written.")
        if shutil.disk_usage(placement.folder).free - size < min_free_gb * 1e9:
            raise LibraryProblem("There is not enough free space on the disk that holds your music.")
        _drop_leftovers(placement.folder)
        part = copy_in(source, placement.folder)
        try:
            check(part)
            set_tags(part, tags_of(ref), cover, album)
            return publish(part, placement.path)
        finally:
            part.unlink(missing_ok=True)  # already gone after a publish: what remains is a copy that was not wanted
    except OSError as error:
        log.info("a lossless copy could not be written: %s", error.strerror)
        raise LibraryProblem("Encore could not write into its folder in your music folder.") from None
    finally:
        PLACING.release()
