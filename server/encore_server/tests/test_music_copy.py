"""The copy of the music files (N-05): it only ever copies, so what these hold is what it must never do to a person's files."""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from encore_server import music_copy
from encore_server.music_copy import MARKER, PART, CopyError, copy_tree


def put(path: Path, text: str, at: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    os.utime(path, (at, at))


def test_a_newer_file_in_the_copy_survives_and_nothing_there_is_deleted(tmp_path: Path) -> None:
    source, target = tmp_path / "music", tmp_path / "copy"
    put(source / "a" / "song.mp3", "old", 1_000_000)
    put(source / "a" / "new.mp3", "new song", 1_000_000)
    put(target / "a" / "song.mp3", "edited in the copy", 2_000_000)
    put(target / "gone-from-source.mp3", "still here", 1_000_000)
    result = copy_tree(source, target)
    assert (result.copied, result.kept_newer, result.failed) == (1, 1, 0)
    assert (target / "a" / "song.mp3").read_text(encoding="utf-8") == "edited in the copy"
    assert (target / "a" / "new.mp3").read_text(encoding="utf-8") == "new song"
    assert (target / "gone-from-source.mp3").exists()


def test_a_cut_run_is_repaired_and_a_changed_song_is_copied_again(tmp_path: Path) -> None:
    source, target = tmp_path / "music", tmp_path / "copy"
    put(source / "song.mp3", "the whole song", 1_000_000)
    put(target / PART, "half", 3_000_000)
    assert copy_tree(source, target).copied == 1 and not (target / PART).exists()
    assert copy_tree(source, target).unchanged == 1
    put(source / "song.mp3", "new tags", 1_500_000)
    assert copy_tree(source, target).copied == 1
    assert (target / "song.mp3").read_text(encoding="utf-8") == "new tags"


def test_a_disk_that_is_not_there_is_not_copied_into(tmp_path: Path) -> None:
    source, target = tmp_path / "music", tmp_path / "empty-mount-point"
    put(source / "song.mp3", "song", 1_000_000)
    target.mkdir()
    with pytest.raises(CopyError):
        copy_tree(source, target, need_marker=True)
    assert list(target.iterdir()) == []
    (target / MARKER).write_text("", encoding="utf-8")
    assert copy_tree(source, target, need_marker=True).copied == 1


def test_a_file_that_cannot_be_copied_is_named_and_the_rest_is_copied(tmp_path: Path) -> None:
    source, target = tmp_path / "music", tmp_path / "copy"
    put(source / "blocked.mp3", "song", 1_000_000)
    put(source / "fine.mp3", "song", 1_000_000)
    (target / "blocked.mp3").mkdir(parents=True)
    result = copy_tree(source, target)
    assert (result.copied, result.failed, result.names) == (1, 1, ["blocked.mp3"])


def test_a_file_that_did_not_reach_the_disk_is_not_reported_as_copied(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source, target = tmp_path / "music", tmp_path / "copy"
    put(source / "song.mp3", "song", 1_000_000)

    def refuse(_: int) -> None:
        raise OSError(errno.EIO, "the disk did not take it")

    monkeypatch.setattr(os, "fsync", refuse)
    result = copy_tree(source, target)
    assert (result.copied, result.failed) == (0, 1)
    assert not (target / "song.mp3").exists() and not (target / PART).exists()


def test_two_names_that_differ_only_in_capitals_do_not_overwrite_each_other(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The copy's disk (exFAT, NTFS, FAT) takes them for one file. The test machine's does not, so the disk's answer is made up here."""
    source, target = tmp_path / "music", tmp_path / "copy"
    put(source / "Song.mp3", "one song", 1_000_000)
    put(source / "song.mp3", "another song", 1_000_000)
    monkeypatch.setattr(music_copy, "_folds_case", lambda _: True, raising=False)
    result = copy_tree(source, target)
    assert (result.copied, result.failed, result.names) == (1, 1, ["song.mp3"])
    assert (target / "Song.mp3").read_text(encoding="utf-8") == "one song"
