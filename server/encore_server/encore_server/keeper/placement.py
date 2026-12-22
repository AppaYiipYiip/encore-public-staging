"""Where a kept song goes: `<music>/Encore/Artist/Album/NN - Title.opus` (disc prefix `DD-TT -` for multi-disc releases).

One shared folder: a song is kept once for everybody (docs/04 section 3). Folder names that already exist are reused (ignoring case
and punctuation) so a kept song joins the album that is there instead of starting a second one.
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..textnorm import (
    UNKNOWN_ARTIST,
    fold,
    is_placeholder_album,
    norm_title,
    safe_path_part,
    title_key,
    version_signature,
    words,
)
from .tagging import album_artist_of, file_disc, file_length_ms, file_track

#: The folder of the songs that have no album. It is also what the planner falls back to for an album whose name cleans to nothing (`.`, `..`, `...`), so a folder with this
#: name is SHARED by unrelated songs, whatever the album text said.
SINGLES = "Singles"

AUDIO_SUFFIXES = {".opus", ".ogg", ".m4a", ".mp3", ".flac", ".aac", ".wav"}

#: How far two lengths of the SAME recording may be apart, in milliseconds: the server's one tolerance for "the same recording" by length (`refs.DURATION_TOLERANCE_MS`
#: is this number; it is defined here because the keeper must not import `refs`, which imports the keeper). 3 s: MEASURED on 24 Nov 2026 over 672 songs and their kept
#: files against the catalogue, with no better edge in the data (the reasoning and the numbers are at `album_finder.TOLERANCE_MS`, which reads it through `refs`).
DURATION_TOLERANCE_MS = 3000


@dataclass(frozen=True)
class Placement:
    folder: Path
    filename: str

    @property
    def path(self) -> Path:
        return self.folder / self.filename


def _folder_key(name: str) -> str:
    """A folder name as its letters and digits in any alphabet, joined (P2-25: it was `a-z0-9`, so every Arabic or Russian artist folder was `''`, and a folder
    that was there was never joined). The same fold as the keys, so a folder written with other marks or another case is the same folder."""
    return "".join(words(norm_title(name) or fold(name)))


def is_shared_folder(folder: Path) -> bool:
    """Whether [folder] is the shared `Singles` folder (the fold of its NAME, so `singles` and `Singles.` are it too: the planner joins them). Decided on the folder a file was
    PLACED in, never on the album text: an album titled Singles, or one that cleans to nothing, is filed there as well."""
    return _folder_key(folder.name) == _folder_key(SINGLES)


def _existing_child(parent: Path, wanted: str) -> Path | None:
    """The sub-folder of [parent] that is the same name as [wanted] apart from
    case and punctuation, if there is one."""
    if not parent.is_dir():
        return None
    key = _folder_key(wanted)
    if not key:
        return None
    try:
        children = sorted(c for c in parent.iterdir() if c.is_dir())
    except OSError:
        return None
    for child in children:
        if child.name.lower() == wanted.lower():
            return child
    for child in children:
        if _folder_key(child.name) == key:
            return child
    return None


def artist_folder(kept_root: Path, artist: str) -> Path | None:
    """The folder under [kept_root] (the server's own `Encore/` folder) that the keeper puts [artist]'s albums in, if it exists yet: the very one
    [plan_placement] chooses, so what finds an artist's folder and what makes it can never disagree."""
    name = safe_path_part(artist, UNKNOWN_ARTIST)
    folder = _existing_child(kept_root, name) or (kept_root / name)
    return folder if folder.is_dir() else None


def track_filename(title: str, *, track: int | None, disc: int | None, total_discs: int | None, suffix: str) -> str:
    name = safe_path_part(title, "Track")
    if track is not None and track > 0:
        prefix = f"{disc:02d}-{track:02d} - " if disc is not None and (total_discs or 1) > 1 else f"{track:02d} - "
        name = prefix + name
    return name + suffix


def plan_placement(
    music_dir: Path,
    *,
    artist: str,
    album: str | None,
    title: str,
    track: int | None = None,
    disc: int | None = None,
    total_discs: int | None = None,
    suffix: str = ".opus",
) -> Placement:
    """Where the file goes. Nothing is created here."""
    artist_name = safe_path_part(artist, UNKNOWN_ARTIST)
    artist_dir = _existing_child(music_dir, artist_name) or (music_dir / artist_name)
    album_name = safe_path_part(album or SINGLES, SINGLES)
    album_dir = _existing_child(artist_dir, album_name) or (artist_dir / album_name)
    return Placement(
        album_dir,
        track_filename(title, track=track, disc=disc, total_discs=total_discs, suffix=suffix),
    )


def plan_for_ref(root: Path, ref: dict[str, Any], suffix: str = ".opus") -> Placement:
    """Where the file of a song goes, planned from the song's ref (the API's shape: `artists`, `albumArtist`, `album`, `title`, `trackNo`, `discNo`). THE one function the keeper,
    the dry run of the new keeps (N-34 slice 3: what a keep would be filed under) and the repair of the files already kept (slice 5) plan with. Nothing is created here.
    **The music server's placeholder (`[Unknown Album]`) is no album**: it is never made a folder (`textnorm.is_placeholder_album`, the same definition the tags use): that folder IS the
    bucket N-34 empties, and a song put in it once and in `Singles` the next time was saved twice (audit B-110's own example)."""
    album = ref.get("album")
    return plan_placement(
        root,
        artist=album_artist_of(ref),
        album=None if is_placeholder_album(album) else album,
        title=ref["title"],
        track=ref.get("trackNo"),
        disc=ref.get("discNo"),
        suffix=suffix,
    )


#: The numbers the keeper writes in front of a title (`track_filename`): `NN - ` or, on a multi-disc release, `DD-TT - `. The track is the last one.
_TRACK_PREFIX = re.compile(r"^(?:(\d{1,2})-)?(\d{1,2})\s*-\s*")


def _numbers_in_name(stem: str) -> tuple[int | None, int | None, str]:
    """The disc and track number in a kept file's name (the keeper's own rule) and the name without the prefix. A name that does not start
    with one has neither: `2024 - Song` and `99 Problems` are not numbers, and a title the Host put there is read as it is."""
    match = _TRACK_PREFIX.match(stem)
    if match is None:
        return None, None, stem
    disc = int(match.group(1)) if match.group(1) else 0
    track = int(match.group(2))
    return (disc if disc > 0 else None), (track if track > 0 else None), stem[match.end() :]


def find_existing(
    placement: Placement,
    title: str,
    *,
    duration_ms: int | None = None,
    track: int | None = None,
    disc: int | None = None,
    skip: Callable[[Path], bool] | None = None,
    length_of: Callable[[Path], int | None] = file_length_ms,
    track_of: Callable[[Path], int | None] = file_track,
    disc_of: Callable[[Path], int | None] = file_disc,
) -> Path | None:
    """A file for the same song already in the target folder (any format). A file for which [skip] says yes is not the song's to take: the keeper skips the files another
    song holds (N-34 slice 3, audit B-110: two refs of one song were handed one file).

    **Two songs of one title are told apart** (audit F-B09) by [duration_ms] (within [DURATION_TOLERANCE_MS]), by [track] and by [disc]: each is compared only when it is
    known on BOTH sides, so a file whose length cannot be read, a Host's file with no track tag and a song whose listing has no length are still found by title and version
    as before (never a reason to fetch a second copy). A number in the file's tags, else the one in its name, is the file's."""
    folder = placement.folder
    if not folder.is_dir():
        return None
    # Compared as the file system has it: "Weird Fishes / Arpeggi" is the file "Weird Fishes - Arpeggi", whose part after the dash
    # would otherwise read as a version ("live", "remix") of a different song.
    name = safe_path_part(title, "Track")
    want = title_key(
        name
    )  # the key, not the bare words: a title in any alphabet is found, one that folds to nothing is still itself
    if not want:
        return None
    want_version = version_signature(name)
    want_length = duration_ms if isinstance(duration_ms, int) and duration_ms > 0 else None
    want_track = track if isinstance(track, int) and track > 0 else None
    want_disc = disc if isinstance(disc, int) and disc > 0 else None
    try:
        files = sorted(folder.iterdir())
    except OSError:
        return None
    for f in files:
        if f.suffix.lower() not in AUDIO_SUFFIXES or not f.is_file():
            continue
        disc_in_name, track_in_name, stem = _numbers_in_name(f.stem)
        if title_key(stem) != want or version_signature(stem) != want_version:
            continue
        # The cheap refusals before `skip`, which RESERVES the file: a file this song's length, track or disc rules out must not be claimed.
        if want_track is not None:
            there = track_of(f)
            there = track_in_name if there is None else there
            if there is not None and there != want_track:
                continue
        if want_disc is not None:
            there = disc_of(f)
            there = disc_in_name if there is None else there
            if there is not None and there != want_disc:
                continue
        if want_length is not None:
            there = length_of(f)
            if there is not None and abs(there - want_length) > DURATION_TOLERANCE_MS:
                continue
        if skip is not None and skip(f):
            continue
        return f
    return None


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path
    for n in range(2, 100):
        candidate = path.with_name(f"{path.stem} ({n}){path.suffix}")
        if not candidate.exists():
            return candidate
    raise FileExistsError(str(path))


def free_gb(path: Path) -> float:
    """Free space of the volume [path] is on. A folder that does not exist
    yet (the first song of a new library) is measured through its nearest
    existing parent."""
    probe = path
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    return shutil.disk_usage(probe).free / 1e9


def inside(root: Path, candidate: Path) -> bool:
    """`candidate` is [root] or below it (after resolving links and dots)."""
    try:
        candidate.resolve().relative_to(root.resolve())
        return True
    except (ValueError, OSError):
        return False


def place_file(src: Path, placement: Placement, music_dir: Path) -> Path:
    """Moves [src] into the library. Refuses to write outside [music_dir]."""
    target = unique_path(placement.path)
    if not inside(music_dir, target):
        raise ValueError("target is outside the library")
    target.parent.mkdir(parents=True, exist_ok=True)
    # Same file system -> rename; otherwise copy then remove, and never leave
    # a half-written file where the scanner could pick it up.
    tmp = target.with_name("." + target.name + ".part")
    shutil.copyfile(src, tmp)
    os.replace(tmp, target)
    with contextlib.suppress(OSError):
        src.unlink()
    return target
