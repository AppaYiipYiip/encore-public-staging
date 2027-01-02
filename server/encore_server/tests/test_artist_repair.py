"""N-26 slice 5: the owner lists, applies and undoes the repair of old YouTube uploads."""

from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from encore_server import artist_repair, library, refs
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.ids import new_id, now_ms
from tests.conftest import FakeVerifier


def _store(db: Database, title: str, artist: str, **ids: object) -> str:
    item: dict[str, object] = {"title": title, "artists": [artist], "durationMs": 180000, **ids}
    with db.tx() as conn:
        return str(refs.resolve(conn, item)["id"])


def _row(db: Database, ref: str) -> dict[str, object]:
    with db.read() as conn:
        row = conn.execute("SELECT title, artists, artist_basis, uploader FROM song_ref WHERE id = ?", (ref,)).fetchone()
        return {
            "title": row["title"],
            "artists": json.loads(row["artists"]),
            "artist_basis": row["artist_basis"],
            "uploader": row["uploader"],
        }


def _restart(db: Database, tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "music", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=FakeVerifier(), db=db)):
        pass


def test_the_default_lists_old_and_new_names_and_writes_nothing(db: Database) -> None:
    ref = _store(db, "River Band - Night Song with Lyrics", "Fan Channel", videoId="videoid0001")

    code, lines = artist_repair.command_lines(db)

    assert code == 0
    assert any("Fan Channel / River Band - Night Song with Lyrics  ->  River Band / Night Song" in line for line in lines)
    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["artist_basis"] is None


def test_apply_rewrites_an_upload_whose_title_names_the_performer_and_keeps_what_people_attached(db: Database) -> None:
    ref = _store(db, "River Band - Night Song with Lyrics", "Fan Channel", videoId="videoid0001")
    untouched = _store(db, "Night Song with Lyrics", "Fan Channel", videoId="videoid0002")
    with db.tx() as conn:
        person = str(library.ensure_person(conn, "mira")["id"])
        library.set_item(conn, person, "like", ref)
        playlist = new_id("pl")
        library.create_playlist(conn, person, playlist, "Evening")
        library.add_entries(conn, person, playlist, [{"ref": ref}])
        library.record_play(
            conn, person, play_id="play-repair-1", ref=ref, at=now_ms(), ms_played=180000, device=None, context=None
        )
        conn.execute(
            "INSERT INTO lyrics (ref, kind, body, source, fetched_at, retry_at, misses) VALUES (?, 'none', NULL, 'lrclib', 1, 2, 1)",
            (ref,),
        )

    report = artist_repair.apply(db)

    assert report.changed == 1
    assert _row(db, ref) == {
        "title": "Night Song",
        "artists": ["River Band"],
        "artist_basis": "title",
        "uploader": "Fan Channel",
    }
    assert _row(db, untouched)["title"] == "Night Song with Lyrics"
    assert _row(db, untouched)["artists"] == ["Fan Channel"]
    with db.read() as conn:
        assert conn.execute("SELECT target FROM library_item WHERE kind = 'like' AND target = ?", (ref,)).fetchone()
        assert conn.execute("SELECT ref FROM playlist_entry WHERE ref = ?", (ref,)).fetchone()
        assert conn.execute("SELECT ref FROM play_event WHERE ref = ?", (ref,)).fetchone()
        assert conn.execute("SELECT 1 FROM lyrics WHERE ref = ?", (ref,)).fetchone() is None


def test_a_catalogue_song_is_left_alone(db: Database) -> None:
    ref = _store(db, "Night Song - Remastered 2011", "River Band", deezerId="111")

    assert artist_repair.apply(db).changed == 0
    assert _row(db, ref)["artists"] == ["River Band"]
    assert _row(db, ref)["title"] == "Night Song - Remastered 2011"


def test_a_file_song_is_left_alone(db: Database) -> None:
    ref = _store(db, "River Band - Night Song", "Fan Channel", videoId="videoid0004")
    with db.tx() as conn:
        refs.attach_file(
            conn,
            ref,
            navidrome_song_id="nd-lib-1",
            path="River Band/Night Song.opus",
            codec="opus",
            bitrate_kbps=128,
            source="library",
        )

    assert artist_repair.apply(db).changed == 0
    assert _row(db, ref)["artists"] == ["Fan Channel"]


def test_an_unbracketed_live_suffix_is_not_taken_for_an_artist_and_a_song(db: Database) -> None:
    ref = _store(db, "Night Song - Live at the Hall, 12 March 2011", "Fan Channel", videoId="videoid0010")

    assert artist_repair.apply(db).changed == 0
    assert _row(db, ref) == {
        "title": "Night Song - Live at the Hall, 12 March 2011",
        "artists": ["Fan Channel"],
        "artist_basis": None,
        "uploader": None,
    }


def test_a_version_suffix_is_not_taken_for_a_song_title(db: Database) -> None:
    ref = _store(db, "Night Song - Remastered 2011", "River Band", videoId="videoid0005")

    assert artist_repair.apply(db).changed == 0
    assert _row(db, ref) == {
        "title": "Night Song - Remastered 2011",
        "artists": ["River Band"],
        "artist_basis": None,
        "uploader": None,
    }


def test_a_restart_after_apply_does_not_run_the_repair_again(db: Database, tmp_path: Path) -> None:
    ref = _store(db, "River Band - Night Song", "Fan Channel", videoId="videoid0006")
    assert artist_repair.apply(db).changed == 1

    _restart(db, tmp_path)

    assert _row(db, ref)["artists"] == ["River Band"]
    assert artist_repair.apply(db).refused


def test_undo_restores_names_keeps_lyrics_found_since_and_is_not_redone(db: Database, tmp_path: Path) -> None:
    ref = _store(db, "River Band - Night Song", "Fan Channel", videoId="videoid0007")
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO lyrics (ref, kind, body, source, fetched_at, retry_at, misses) VALUES (?, 'none', NULL, 'lrclib', 1, 2, 1)",
            (ref,),
        )
        refs.attach_file(
            conn, ref, navidrome_song_id="nd-yt-1", path="Encore/Fan/Night.opus", codec="opus", bitrate_kbps=128, source="youtube"
        )
        before = conn.execute("SELECT MAX(seq) AS n FROM file_log").fetchone()["n"] or 0
    assert artist_repair.apply(db).changed == 1
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO lyrics (ref, kind, body, source, fetched_at, retry_at, misses) VALUES (?, 'plain', 'words', 'lrclib', 3, NULL, 0)",
            (ref,),
        )

    report = artist_repair.undo(db)

    assert report.changed == 1
    assert _row(db, ref)["title"] == "River Band - Night Song"
    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["artist_basis"] is None
    with db.read() as conn:
        assert conn.execute("SELECT kind FROM lyrics WHERE ref = ?", (ref,)).fetchone()["kind"] == "plain"
        assert (conn.execute("SELECT MAX(seq) AS n FROM file_log").fetchone()["n"] or 0) > before
    assert artist_repair.undo(db).refused
    assert artist_repair.apply(db).refused

    _restart(db, tmp_path)

    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["title"] == "River Band - Night Song"


def test_a_lyric_video_may_be_renamed_and_a_live_upload_keeps_its_recording(db: Database) -> None:
    studio = _store(db, "River Band - Night Song (Lyric Video)", "Fan Channel", videoId="videoid0008")
    live = _store(
        db,
        "River Band - Night Song (Live at the Hall, 12 March 2011)",
        "Fan Channel",
        videoId="videoid0009",
    )
    with db.read() as conn:
        studio_video = conn.execute("SELECT ytm_video_id FROM song_ref WHERE id = ?", (studio,)).fetchone()["ytm_video_id"]
        live_video = conn.execute("SELECT ytm_video_id FROM song_ref WHERE id = ?", (live,)).fetchone()["ytm_video_id"]

    code, lines = artist_repair.command_lines(db)

    assert code == 0
    assert any("River Band / Night Song" in line and "Lyric Video" in line for line in lines)
    assert not any(line.endswith("River Band / Night Song") and "Live at the Hall" in line for line in lines)

    artist_repair.apply(db)

    assert _row(db, studio)["artists"] == ["River Band"]
    assert _row(db, studio)["title"] == "Night Song"
    assert _row(db, live)["title"] != "Night Song"
    assert "Live at the Hall" in str(_row(db, live)["title"])
    assert "2011" in str(_row(db, live)["title"])
    with db.read() as conn:
        assert (
            conn.execute("SELECT ytm_video_id FROM song_ref WHERE id = ?", (studio,)).fetchone()["ytm_video_id"] == studio_video
        )
        assert conn.execute("SELECT ytm_video_id FROM song_ref WHERE id = ?", (live,)).fetchone()["ytm_video_id"] == live_video
        assert conn.execute("SELECT COUNT(*) AS n FROM song_ref WHERE id IN (?, ?)", (studio, live)).fetchone()["n"] == 2
        assert conn.execute("SELECT 1 FROM ref_merge WHERE old_id IN (?, ?)", (studio, live)).fetchone() is None


def test_a_song_that_already_has_an_artist_basis_is_left_alone(db: Database) -> None:
    with db.tx() as conn:
        ref = str(
            refs.resolve(
                conn,
                {
                    "title": "River Band - Night Song",
                    "artists": ["Fan Channel"],
                    "durationMs": 180000,
                    "videoId": "videoid0003",
                },
                artist_basis="channel",
                uploader="Fan Channel",
            )["id"]
        )

    assert artist_repair.apply(db).changed == 0
    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["artist_basis"] == "channel"
