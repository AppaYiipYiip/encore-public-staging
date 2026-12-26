"""`python -m encore_server music-copy`: the music files copied to another folder (roadmap N-05, REQ-HST-05) and back again on a new computer (P3-08).

    python -m encore_server music-copy --from /music --to /place --need-marker

**It only copies.** Nothing is ever deleted, in either folder, and a file at the destination that is NEWER than the one it would be replaced by is left alone. A file is written under a
temporary name and renamed when it is whole, with the original's time on it, so a run that was cut (a pulled disk, a power cut) leaves no half file that looks finished: the next run
copies it again. Links are not followed: what they point at may be anywhere on the computer.

`--need-marker` refuses a destination without the file `encore music-backup to FOLDER` wrote into it: a disk that is not plugged in leaves an empty folder behind, and copying a whole
library into that would fill the system disk.
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import os
import shutil
import stat
import sys
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TextIO

MARKER = ".encore-backup-place"
PART = ".encore-copy.part"
#: FAT and exFAT (most USB disks) keep a file's time only to the nearest two seconds.
SAME_TIME_S = 2.0


class CopyError(Exception):
    """The copy cannot be made. The message is a sentence for the Host."""


@dataclass
class Result:
    copied: int = 0
    bytes: int = 0
    unchanged: int = 0
    kept_newer: int = 0
    links: int = 0
    failed: int = 0

    def line(self) -> str:
        return (
            f"copied={self.copied} bytes={self.bytes} unchanged={self.unchanged} "
            f"kept-newer={self.kept_newer} links={self.links} failed={self.failed}"
        )


def _files(source: Path, result: Result) -> Iterator[tuple[Path, os.stat_result]]:
    def unreadable(_: OSError) -> None:
        result.failed += 1

    for folder, folders, names in os.walk(source, onerror=unreadable, followlinks=False):
        for name in list(folders):
            if os.path.islink(os.path.join(folder, name)):
                result.links += 1
        for name in names:
            if name in (PART, MARKER):
                continue
            path = Path(folder, name)
            try:
                info = path.lstat()
            except OSError:
                result.failed += 1
                continue
            if stat.S_ISREG(info.st_mode):
                yield path, info
            elif stat.S_ISLNK(info.st_mode):
                result.links += 1


def _wanted(source: os.stat_result, target: Path, result: Result) -> bool:
    try:
        there = target.lstat()
    except FileNotFoundError:
        return True
    if not stat.S_ISREG(there.st_mode):
        result.failed += 1
        return False
    if there.st_mtime > source.st_mtime + SAME_TIME_S:
        result.kept_newer += 1
        return False
    if source.st_mtime > there.st_mtime + SAME_TIME_S or source.st_size != there.st_size:
        return True
    result.unchanged += 1
    return False


def copy_tree(source: Path, target: Path, *, need_marker: bool = False) -> Result:
    if not source.is_dir():
        raise CopyError(f"There is no folder {source} to copy from.")
    if need_marker and not (target / MARKER).is_file():
        raise CopyError(
            "The folder for the copy is not there (is the disk plugged in?). Pick it again with:  sudo encore music-backup to FOLDER"
        )
    result = Result()
    todo: list[tuple[Path, Path, os.stat_result]] = []
    for path, info in _files(source, result):
        there = target / path.relative_to(source)
        try:
            if _wanted(info, there, result):
                todo.append((path, there, info))
        except OSError:
            result.failed += 1
    target.mkdir(parents=True, exist_ok=True)
    needed = sum(info.st_size for _, _, info in todo)
    free = shutil.disk_usage(target).free
    if needed > free:
        raise CopyError(
            f"Not enough room: the copy needs {needed / 1e9:.1f} GB and the folder has {free / 1e9:.1f} GB free. Nothing was copied."
        )
    for path, there, info in todo:
        part = there.parent / PART
        try:
            there.parent.mkdir(parents=True, exist_ok=True)
            part.unlink(missing_ok=True)
            shutil.copyfile(path, part, follow_symlinks=False)
            os.utime(part, ns=(info.st_atime_ns, info.st_mtime_ns))
            os.replace(part, there)
        except OSError as error:
            with contextlib.suppress(OSError):
                part.unlink(missing_ok=True)
            if error.errno == errno.ENOSPC:
                raise CopyError(
                    "The disk for the copy is full. What was copied is kept; free some room and run it again."
                ) from error
            result.failed += 1
            continue
        result.copied += 1
        result.bytes += info.st_size
    return result


def command(argv: list[str], *, out: TextIO | None = None, err: TextIO | None = None) -> int:
    out = out or sys.stdout
    err = err or sys.stderr
    parser = argparse.ArgumentParser(prog="encore_server music-copy", add_help=False)
    parser.add_argument("--from", dest="source", type=Path, required=True)
    parser.add_argument("--to", dest="target", type=Path, required=True)
    parser.add_argument("--need-marker", action="store_true")
    try:
        args = parser.parse_args(argv)
    except SystemExit:
        print("music-copy: use --from FOLDER --to FOLDER [--need-marker]", file=err)
        return 2
    try:
        result = copy_tree(args.source, args.target, need_marker=args.need_marker)
    except CopyError as error:
        print(f"music-copy: {error}", file=err)
        return 1
    except OSError as error:
        print(f"music-copy: The folder for the copy could not be written ({type(error).__name__}).", file=err)
        return 1
    print(result.line(), file=out)
    return 0
