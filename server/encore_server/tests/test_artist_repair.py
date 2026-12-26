"""N-26 slice 5: stored songs imported before the artist rule are re-read, and only a title that names the performer is rewritten."""

from __future__ import annotations

import json

from encore_server import artist_repair, library, refs
from encore_server.db import Database
from encore_server.ids import new_id, now_ms


def _old_import(db: Database, title: str, artist: str, video: str) -> str:
    with db.tx() as conn:
        return str(refs.resolve(conn, {"title": title, "artists": [artist], "durationMs": 180000, "videoId": video})["id"])


def _row(db: Database, ref: str) -> dict[str, object]:
    with db.read() as conn:
        row = conn.execute("SELECT title, artists, artist_basis, uploader FROM song_ref WHERE id = ?", (ref,)).fetchone()
        return {
            "title": row["title"],
            "artists": json.loads(row["artists"]),
            "artist_basis": row["artist_basis"],
            "uploader": row["uploader"],
        }


def test_a_stored_upload_whose_title_names_the_performer_is_rewritten_and_keeps_what_people_attached(db: Database) -> None:
    ref = _old_import(db, "River Band - Night Song with Lyrics", "Fan Channel", "videoid0001")
    untouched = _old_import(db, "Night Song with Lyrics", "Fan Channel", "videoid0002")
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

    report = artist_repair.repair(db)

    assert report.changed == 1
    assert _row(db, ref) == {
        "title": "Night Song",
        "artists": ["River Band"],
        "artist_basis": "title",
        "uploader": "Fan Channel",
    }
    assert _row(db, untouched)["title"] == "Night Song with Lyrics"
    assert _row(db, untouched)["artists"] == ["Fan Channel"]
    assert _row(db, untouched)["artist_basis"] is None
    with db.read() as conn:
        assert conn.execute("SELECT target FROM library_item WHERE kind = 'like' AND target = ?", (ref,)).fetchone()
        assert conn.execute("SELECT ref FROM playlist_entry WHERE ref = ?", (ref,)).fetchone()
        assert conn.execute("SELECT ref FROM play_event WHERE ref = ?", (ref,)).fetchone()
        assert conn.execute("SELECT 1 FROM lyrics WHERE ref = ?", (ref,)).fetchone() is None
        saved = conn.execute("SELECT title, artists FROM artist_title_repair WHERE ref = ?", (ref,)).fetchone()
        assert saved["title"] == "River Band - Night Song with Lyrics"
        assert json.loads(saved["artists"]) == ["Fan Channel"]

    artist_repair.undo(db)
    assert _row(db, ref)["title"] == "River Band - Night Song with Lyrics"
    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["artist_basis"] is None
    with db.read() as conn:
        assert conn.execute("SELECT kind FROM lyrics WHERE ref = ?", (ref,)).fetchone()["kind"] == "none"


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

    assert artist_repair.repair(db).changed == 0
    assert _row(db, ref)["artists"] == ["Fan Channel"]
    assert _row(db, ref)["artist_basis"] == "channel"
