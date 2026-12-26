"""The Storage page's count and the Host's limits (P3-13): what is counted, that nothing past a limit is kept and nothing is removed, and who may ask."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from encore_server import refs, storage
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.host_settings import HostSettings
from encore_server.keeper.keeper import GIVE_UP, STORAGE_FULL, KeepSettings
from encore_server.lossless.deliver import LibraryProblem, add_to_library
from encore_server.routes.admin_storage import _try_again
from encore_server.scheduler import Retry, Scheduler
from encore_server.storage import LIMIT_KEY, Limits
from tests.conftest import FakeVerifier
from tests.test_admin_site import PROXY, STRANGER, V1, bearer, sign_in
from tests.test_keeper import Rig


def put(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)


@pytest.fixture()
def rig_keep(tmp_path: Path, db: Database) -> Rig:
    return Rig(tmp_path, db)


def test_the_count_sorts_the_files_and_keeps_the_old_one_when_the_disk_is_gone(tmp_path: Path) -> None:
    music, data = tmp_path / "music", tmp_path / "data"
    put(music / "A" / "one.flac", 100)
    put(music / "A" / "two.MP3", 20)
    put(music / "A" / "three.ogg", 7)
    put(music / "A" / "scan.pdf", 999)
    put(music / "Encore" / "B" / "four.opus", 30)
    put(music / "Encore" / "B" / "cover.jpg", 5)
    put(data / "encore.db", 40)
    found = storage.count(music, data, music / "Encore")
    assert found is not None
    assert found["parts"] == {"flac": 100, "opus": 30, "mp3": 20, "music": 7}
    assert (found["encore"], found["kept"]) == (45, 35)
    assert storage.count(tmp_path / "unplugged", data, tmp_path / "unplugged" / "Encore") is None


@pytest.fixture()
def rig(tmp_path: Path) -> Iterator[TestClient]:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "music", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=FakeVerifier()), client=PROXY) as client:
        put(tmp_path / "music" / "Encore" / "kept.opus", 50)
        yield client


def test_only_the_owner_at_home_reads_or_changes_the_limits(rig: TestClient) -> None:
    owner = sign_in(rig)
    member = sign_in(rig, "nina")
    assert rig.get(f"{V1}/admin/storage", headers=bearer(member)).status_code == 403
    assert rig.put(f"{V1}/admin/storage", headers=bearer(member), json={"storageGb": 1}).status_code == 403
    assert rig.get(f"{V1}/admin/storage", headers={**bearer(owner), **STRANGER}).status_code == 404
    for wrong in ({"storageGb": 0}, {"storageGb": True}, {"maxSongMb": 1.5}, {}):
        assert rig.put(f"{V1}/admin/storage", headers=bearer(owner), json=wrong).status_code == 400, wrong

    answer = rig.put(f"{V1}/admin/storage", headers=bearer(owner), json={"storageGb": 0.00000001, "maxSongMb": 400})
    assert answer.status_code == 200, answer.text
    assert answer.json()["limits"] == {"storageGb": 0.00000001, "maxSongMb": 400, "maxSongMinutes": 150}
    rig.app.state.services.storage.wait()  # type: ignore[attr-defined]
    after = rig.get(f"{V1}/admin/storage", headers=bearer(owner)).json()
    assert after["keptBytes"] == 50 and after["state"] == "full"  # below what is used: full, and nothing removed
    assert {p["id"] for p in after["parts"]} == {"flac", "opus", "mp3", "music", "encore", "rest", "free"}
    assert (rig.app.state.services.settings.music_dir / "Encore" / "kept.opus").exists()  # type: ignore[attr-defined]
    assert rig.put(f"{V1}/admin/storage", headers=bearer(owner), json={"storageGb": None}).json()["state"] == "ok"


def test_no_song_is_kept_past_the_storage_limit_and_it_is_not_fetched_again(rig_keep: Rig) -> None:
    keeper, root = rig_keep.keeper, rig_keep.music / "Encore"
    put(root / "old.opus", 50)
    room = {"bytes": 40}
    keeper._settings = KeepSettings(music_dir=rig_keep.music, min_free_gb=0, limits=lambda: Limits(room["bytes"], 250, 150))
    ref = rig_keep.make_ref(durationMs=None)

    with pytest.raises(Retry) as caught:  # already full: nothing is fetched
        rig_keep.keep(ref)
    assert caught.value.reason == STORAGE_FULL and caught.value.after_s == 1800 and rig_keep.source.asked == []

    room["bytes"] = 52  # room by the guess, not for the real file: fetched once, not kept, and not fetched again
    for _ in range(2):
        with pytest.raises(Retry):
            rig_keep.keep(ref)
    assert len(rig_keep.source.asked) == 1
    assert [p.name for p in root.rglob("*.*")] == ["old.opus"]

    room["bytes"] = 10_000_000
    rig_keep.keep(ref)
    assert rig_keep.ref(ref)["file"] and (root / "old.opus").exists()


def test_a_higher_quality_file_is_not_written_when_there_is_no_room(tmp_path: Path) -> None:
    def full(_: int) -> None:
        raise LibraryProblem("full")

    put(tmp_path / "download.flac", 10)
    ref = {"title": "Song", "artists": ["Band"], "album": None, "artistBasis": None}
    music = tmp_path / "music"
    music.mkdir()
    with pytest.raises(LibraryProblem):
        add_to_library(
            tmp_path / "download.flac", ref, music_dir=music, kept_root=music / "Encore", check=lambda _: None, room=full
        )
    assert list(music.rglob("*")) == []


def test_home_warns_by_itself_and_a_raised_limit_is_no_longer_full(rig: TestClient) -> None:
    owner = sign_in(rig)
    services = rig.app.state.services  # type: ignore[attr-defined]
    HostSettings(services.db).put(LIMIT_KEY, "0.00000001", "test")  # no Storage page was opened: nothing is counted yet

    def needs() -> list[str]:
        return [n["id"] for n in rig.get(f"{V1}/admin/health", headers=bearer(owner)).json()["needsYou"]]

    needs()
    services.storage.wait()
    assert "storage" in needs()

    scheduler = Scheduler(services.db, {"keep": lambda _: None})
    services.scheduler = scheduler
    with services.db.tx() as conn:
        ref = refs.resolve(conn, {"title": "Song", "artists": ["Band"]})["id"]
    scheduler.submit("keep", ref, None)
    with services.db.tx() as conn:
        conn.execute("UPDATE work_item SET error = ?", (STORAGE_FULL,))
    answer = rig.put(f"{V1}/admin/storage", headers=bearer(owner), json={"storageGb": 100})
    assert answer.json()["state"] == "ok"


def test_a_raised_limit_asks_again_for_the_songs_it_had_refused(rig_keep: Rig, db: Database) -> None:
    ref = rig_keep.make_ref()
    scheduler = Scheduler(db, {"keep": lambda _: None})
    scheduler.submit("keep", ref, None)
    with db.tx() as conn:
        conn.execute("UPDATE work_item SET state = 'failed', error = ?", (GIVE_UP["too_big"],))
    services = SimpleNamespace(db=db, scheduler=scheduler, lossless=None)
    _try_again(services, Limits(None, 250, 150), Limits(None, 400, 150))  # type: ignore[arg-type]
    state = scheduler.state_of("keep", ref)
    assert state is not None and state["state"] == "queued"
