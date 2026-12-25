"""Which folder may be shared as slskd's download folder (P4-04).

Encore reads everything below it and copies into the music library what it finds there, so it must be slskd's downloads and nothing more: not the whole disk, not a
folder of the system, not the music folder or a folder around it, and not the server's own data (its keys are there). The `encore soulseek downloads` command
refuses these on the computer (`holds_more_than_downloads` in `deploy/encore`); this is the same rule in the server, because a folder can be shared without it.
"""

from __future__ import annotations

import os
import posixpath
from pathlib import Path, PurePosixPath

#: Nothing below these is ever a download folder ...
SYSTEM_TREES = ("/etc", "/proc", "/sys", "/dev", "/boot", "/bin", "/sbin", "/lib", "/lib32", "/lib64", "/libx32", "/usr", "/run")
#: ... except here: removable disks, and memory that is used as a folder.
ORDINARY_BELOW = ("/run/media", "/dev/shm")
#: These are refused as themselves only: folders below them are ordinary (`/var/lib/slskd/downloads`, `/srv/slskd`).
SYSTEM_ITSELF = ("/", "/var", "/var/lib", "/home", "/root", "/opt", "/srv", "/mnt", "/media", "/tmp")  # noqa: S108
#: How much of a folder is looked through for the music folder mounted somewhere inside it.
LOOK_AT = 2000


def _is_below(folder: PurePosixPath, parent: str) -> bool:
    return PurePosixPath(parent) in folder.parents


def is_system_folder(path: str) -> bool:
    folder = PurePosixPath("/" + posixpath.normpath(path).lstrip("/"))
    if str(folder) in SYSTEM_ITSELF:
        return True
    if any(_is_below(folder, ordinary) for ordinary in ORDINARY_BELOW):
        return False
    return any(str(folder) == tree or _is_below(folder, tree) for tree in SYSTEM_TREES)


def _same(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _holds_it_inside(folder: Path, sought: Path) -> bool:
    """Whether [sought] appears up to two folders down (a folder around the music folder, shared: the mount shows the music inside it)."""
    waiting, seen = [(folder, 1)], 0
    while waiting and seen < LOOK_AT:
        here, depth = waiting.pop()
        try:
            entries = list(os.scandir(here))
        except OSError:
            continue
        for entry in entries:
            seen += 1
            if seen > LOOK_AT:
                break
            if entry.is_dir(follow_symlinks=False):
                if _same(Path(entry.path), sought):
                    return True
                if depth < 2:
                    waiting.append((Path(entry.path), depth + 1))
    return False


def holds_more_than_downloads(
    folder: Path, *, music: Path, data: Path | None, host_folder: str = "", host_music: str = ""
) -> bool:
    """[folder] is the download folder as this server sees it. [host_folder] and [host_music] are the two folders' places on the computer, when the server runs in a
    container and was told them: inside it every shared folder has the same name."""
    real = folder.resolve()
    if real == Path(real.anchor) or (real.anchor == "/" and is_system_folder(real.as_posix())):
        return True
    if (real / "etc").is_dir() and ((real / "proc").is_dir() or (real / "usr").is_dir()):  # a whole system disk, shared
        return True
    for private in (music, data):
        if private is None:
            continue
        kept = private.resolve()
        if kept == real or real in kept.parents or _same(real, private):
            return True
    if data is not None and data.resolve() in real.parents:
        return True
    if _holds_it_inside(real, music):
        return True
    if host_folder:
        if is_system_folder(host_folder):
            return True
        if host_music:
            shared = PurePosixPath(posixpath.normpath(host_folder))
            theirs = PurePosixPath(posixpath.normpath(host_music))
            if shared == theirs or shared in theirs.parents:
                return True
    return False
