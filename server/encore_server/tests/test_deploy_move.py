"""`encore music-backup` and `encore move` (N-05, P3-08): the real script and the real copier, with the stand-in for `docker` of tests/test_deploy_flow.py."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from encore_server.backup import new_key
from tests.test_deploy_flow import KEY_A, KEY_B, Install, marker_of, msys
from tests.test_deploy_scripts import BASH
from tests.test_helper_session import TOKEN, Rig

pytestmark = pytest.mark.skipif(BASH is None, reason="needs bash")


def test_a_packed_server_moves_with_its_music_and_its_own_settings_but_not_the_old_computers(tmp_path: Path) -> None:
    public, secret = new_key()
    old = Install(tmp_path, KEY_A, "old")
    new = Install(tmp_path, KEY_B, "new")
    old_music, new_music, disk = tmp_path / "music-old", tmp_path / "music-new", tmp_path / "disk"
    for folder in (old_music, new_music, disk):
        folder.mkdir()
    (old_music / "song.mp3").write_bytes(b"invented song")
    old.put_setting("ENCORE_MUSIC_DIR", msys(old_music))
    old.put_setting("ENCORE_SERVER_NAME", "Attic")
    old.put_setting("ENCORE_AWAY_URL", "https://old.example.test")
    new.put_setting("ENCORE_MUSIC_DIR", msys(new_music))
    new.put_setting("ENCORE_SERVER_NAME", "Fresh")
    new.put_setting("ENCORE_PORT", "4600")
    old.lock_with(public)

    packed = old.encore("move", "pack", msys(disk))
    assert packed.returncode == 0, packed.stdout + packed.stderr
    assert (disk / "Music" / "song.mp3").read_bytes() == b"invented song"
    assert len(list((disk / "Backup").glob("encore-backup-*.tar.gz.age"))) == 1

    key_file = tmp_path / "key.txt"
    key_file.write_text(secret + "\n", encoding="utf-8")
    moved = new.encore("move", "restore", msys(disk), "--yes", "--key-file", msys(key_file))
    assert moved.returncode == 0, moved.stdout + moved.stderr
    assert (new_music / "song.mp3").read_bytes() == b"invented song"
    assert marker_of(new.root / "data" / "encore.db") == "encore-old"
    assert new.setting("ENCORE_SERVER_NAME") == "Attic"
    assert new.setting("ENCORE_PORT") == "4600" and new.setting("ENCORE_MUSIC_DIR") == msys(new_music)
    assert new.setting("ENCORE_AWAY_URL") is None
    calls = new.calls()
    assert calls.index("tool:--from") < next(
        i for i, c in enumerate(calls) if c.startswith("docker:compose") and c.endswith(" stop")
    )


def test_a_server_whose_backups_are_not_locked_is_not_packed_and_a_place_inside_the_music_is_refused(tmp_path: Path) -> None:
    install = Install(tmp_path, KEY_A, "open")
    music, disk = tmp_path / "music", tmp_path / "disk"
    inside = music / "copies"
    for folder in (inside, disk):
        folder.mkdir(parents=True)
    install.put_setting("ENCORE_MUSIC_DIR", msys(music))
    assert install.encore("move", "pack", msys(disk)).returncode != 0
    assert list(disk.iterdir()) == []
    assert install.encore("music-backup", "to", msys(inside)).returncode != 0
    assert list(inside.iterdir()) == []


def test_a_page_can_start_the_copy_only_into_the_place_picked_at_the_computer(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    music, disk = tmp_path / "music", tmp_path / "disk"
    music.mkdir()
    disk.mkdir()
    rig.install.put_setting("ENCORE_MUSIC_DIR", msys(music))
    assert "failed: " in rig.ask(f"{TOKEN} music.copy\n").stdout
    assert rig.run_log.read_text(encoding="utf-8") == ""
    assert rig.install.encore("music-backup", "to", msys(disk)).returncode == 0
    assert "done: " in rig.ask(f"{TOKEN} music.copy\n").stdout
    assert rig.run_log.read_text(encoding="utf-8").split()[-1] == "music-backup"


def test_packs_asked_for_by_a_page_never_touch_the_computers_own_backups_and_one_bad_file_does_not_stop_them(
    tmp_path: Path,
) -> None:
    public, _ = new_key()
    install = Install(tmp_path, KEY_A, "page")
    music, disk = tmp_path / "music", tmp_path / "disk"
    music.mkdir()
    (disk / "Music" / "blocked.mp3").mkdir(parents=True)
    (music / "blocked.mp3").write_bytes(b"invented song")
    install.put_setting("ENCORE_MUSIC_DIR", msys(music))
    install.lock_with(public)
    assert install.encore("backup", "--quiet").returncode == 0
    before = sorted(install.backups.glob("encore-backup-*"))
    packed = install.encore("move", "pack", msys(disk), "--from-page")
    assert packed.returncode != 0 and "could not copy: blocked.mp3" in packed.stdout
    assert sorted(install.backups.glob("encore-backup-*")) == before
    assert len(list((disk / "Backup").glob("encore-backup-*.age"))) == 1


def test_a_move_restores_the_backup_made_last_by_its_name_not_by_the_files_time(tmp_path: Path) -> None:
    public, secret = new_key()
    old = Install(tmp_path, KEY_A, "old")
    new = Install(tmp_path, KEY_B, "new")
    disk, new_music = tmp_path / "disk", tmp_path / "music-new"
    disk.mkdir()
    new_music.mkdir()
    old.lock_with(public)
    new.put_setting("ENCORE_MUSIC_DIR", msys(new_music))
    assert old.encore("move", "pack", msys(disk), "--without-music").returncode == 0
    # an older pack whose file got a later time (copied again, or a clock that was wrong)
    stale = disk / "Backup" / "encore-backup-20000101-000000.tar.gz.age"
    stale.write_bytes(b"an older pack")
    later = time.time() + 3600
    os.utime(stale, (later, later))
    key_file = tmp_path / "key.txt"
    key_file.write_text(secret + "\n", encoding="utf-8")
    moved = new.encore("move", "restore", msys(disk), "--yes", "--key-file", msys(key_file))
    assert moved.returncode == 0, moved.stdout + moved.stderr
    assert marker_of(new.root / "data" / "encore.db") == "encore-old"
