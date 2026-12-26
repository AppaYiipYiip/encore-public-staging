"""A song of a YouTube playlist is fetched from the playlist's own video, also when the song lost it on the way: an import made before the video was
attached to the song, a keep that ran before the match, an old import whose song list was cleaned away. Then the failed songs are tried again."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from encore_server.imports.readers import Playlist, PlaylistError, Track, read_playlist
from encore_server.keeper.keeper import GIVE_UP
from encore_server.sources.youtube.errors import DownloadError
from encore_server.sources.youtube.source import Wanted
from tests import test_imports
from tests.test_imports import V1, Rig, creds

rig = test_imports.rig  # the fixture

VIDEOS = ("aaaaaaaaaa1", "aaaaaaaaaa2", "aaaaaaaaaa3")
NAMES = ("Paper Lantern", "Slow Orchard", "Tin Harbour")


def playlist(*videos: str | None) -> Playlist:
    tracks = tuple(
        Track(title=name, artist="The Invented", artists=("The Invented",), duration_s=200 + 10 * n, video_id=video)
        for n, (name, video) in enumerate(zip(NAMES, videos, strict=False))
    )
    return Playlist("Evening", "youtube", "playlist", tracks, False)


def only_by_video(rig: Rig) -> None:
    """A YouTube where a search by title finds nothing: a song is only had from its video."""
    fetch = rig.source.download

    def download(wanted: Wanted, stem: Path, *, max_bytes: int) -> Path:
        if wanted.video_id is None:
            rig.source.asked.append(wanted)
            raise DownloadError("not_found")
        return fetch(wanted, stem, max_bytes=max_bytes)

    rig.source.download = download  # type: ignore[method-assign]
    rig.source.missing = set(NAMES)


def sql(rig: Rig, statement: str, *args: Any) -> list[Any]:
    with rig.svc.db.tx() as conn:
        return conn.execute(statement, args).fetchall()


def videos_of(rig: Rig) -> list[str | None]:
    return [r["ytm_video_id"] for r in sql(rig, "SELECT ytm_video_id FROM song_ref ORDER BY duration_ms")]


def progress(rig: Rig, playlist_id: str) -> dict[str, Any]:
    response = rig.client.post(
        f"{V1}/keep/progress", params=creds("marwa"), json={"groups": [{"kind": "playlist", "id": playlist_id}]}
    )
    assert response.status_code == 200, response.text
    return response.json()["groups"][0]  # type: ignore[no-any-return]


def old_import(rig: Rig) -> dict[str, Any]:
    """As a server before 6 Nov 2026 left it: the video is beside the song's entry, not on the song."""
    rig.playlist = playlist(*VIDEOS)
    made = rig.imported()
    sql(rig, "UPDATE song_ref SET ytm_video_id = NULL")
    return made


def failed_as_not_found(rig: Rig) -> None:
    sql(rig, "UPDATE work_item SET state = 'failed', error = ? WHERE kind = 'keep'", GIVE_UP["not_found"])


def test_a_keep_uses_the_video_the_import_saved_instead_of_searching_by_title(rig: Rig) -> None:
    only_by_video(rig)
    made = old_import(rig)

    rig.drain()

    assert progress(rig, made["playlistId"])["ready"] == 3
    assert [w.video_id for w in rig.source.asked] == list(VIDEOS)
    assert videos_of(rig) == list(VIDEOS)


def test_songs_that_already_failed_get_their_video_back_and_are_tried_again(rig: Rig) -> None:
    only_by_video(rig)
    made = old_import(rig)
    failed_as_not_found(rig)

    rig.svc.video_repair.run_once()
    rig.drain()

    assert progress(rig, made["playlistId"])["ready"] == 3


def test_a_keep_that_searched_a_moment_before_the_video_was_attached_is_tried_again(rig: Rig) -> None:
    rig.playlist = playlist(*VIDEOS)
    made = rig.imported()
    failed_as_not_found(rig)

    rig.svc.video_repair.run_once()

    assert progress(rig, made["playlistId"])["queued"] == 3


def test_matching_takes_the_playlists_video_before_searching_by_name(rig: Rig) -> None:
    made = old_import(rig)
    sql(rig, "UPDATE import SET state = 'running'")
    sql(rig, "UPDATE import_entry SET state = 'pending'")
    for ref in made["refs"]:
        rig.svc.scheduler.submit("match", ref["id"], None)

    rig.drain()

    assert videos_of(rig) == list(VIDEOS)
    assert rig.source.looked_up == []


def test_an_old_import_without_its_song_list_reads_its_link_again_once(rig: Rig) -> None:
    only_by_video(rig)
    made = old_import(rig)
    failed_as_not_found(rig)
    sql(rig, "DELETE FROM import_entry")
    reads: list[str] = []
    rig.svc.video_repair.read = lambda url: reads.append(url) or rig.playlist

    rig.svc.video_repair.run_once()
    rig.svc.video_repair.run_once()
    rig.drain()

    assert len(reads) == 1
    assert progress(rig, made["playlistId"])["ready"] == 3


def test_reading_the_link_again_never_replaces_a_video_and_makes_no_new_song(rig: Rig) -> None:
    rig.playlist = playlist(*VIDEOS)
    rig.imported()
    sql(rig, "UPDATE song_ref SET ytm_video_id = NULL WHERE ytm_video_id != ?", VIDEOS[0])
    sql(rig, "DELETE FROM import_entry")
    changed = Playlist(
        "Evening",
        "youtube",
        "playlist",
        (
            replace(rig.playlist.tracks[0], video_id="bbbbbbbbbb1"),
            rig.playlist.tracks[1],
            replace(rig.playlist.tracks[2], title="Somebody Else's Song", video_id="bbbbbbbbbb3"),
        ),
        False,
    )
    rig.svc.video_repair.read = lambda url: changed

    rig.svc.video_repair.run_once()

    assert videos_of(rig) == [VIDEOS[0], VIDEOS[1], None]
    assert len(sql(rig, "SELECT id FROM song_ref")) == 3


def test_a_song_filed_under_its_channel_is_still_found_by_title_and_length(rig: Rig) -> None:
    rig.playlist = playlist(VIDEOS[0])
    rig.imported()
    sql(
        rig,
        "UPDATE song_ref SET ytm_video_id = NULL, artists = ?, norm_key = ?",
        '["Some Channel"]',
        "some channel|paper lantern|",
    )
    sql(rig, "DELETE FROM import_entry")

    rig.svc.video_repair.run_once()

    assert videos_of(rig) == [VIDEOS[0]]


def test_one_link_at_a_time_none_while_youtube_rests_and_an_unanswered_one_later(rig: Rig) -> None:
    for n in range(2):
        rig.playlist = Playlist(
            "Evening", "youtube", "playlist", (Track(f"Lone {n}", "The Invented", duration_s=100 + 40 * n),), False
        )
        rig.imported()
    sql(rig, "DELETE FROM import_entry")
    reads: list[str] = []

    def unanswered(url: str) -> Playlist:
        reads.append(url)
        raise PlaylistError("unreachable", "no answer")

    rig.svc.video_repair.read = unanswered
    rig.source.resting = 60.0
    rig.svc.video_repair.run_once()
    assert reads == []

    rig.source.resting = 0.0
    now = [1_000_000.0]
    rig.svc.video_repair.clock = lambda: now[0]
    for _ in range(20):
        rig.svc.video_repair.run_once()
    assert len(reads) == 2, "one per run, and a link nobody answered waits"
    # Never given up: after a long while each is asked again, at least once a week.
    for _week in range(1, 12):
        now[0] += 8 * 24 * 3600
        rig.svc.video_repair.run_once()
        rig.svc.video_repair.run_once()
    assert len(reads) == 2 + 22


@pytest.mark.parametrize(
    ("said", "code"),
    [
        ("ERROR: unable to download: HTTP Error 503: Service Unavailable", "unreachable"),
        ("ERROR: [youtube:tab] PLx: Requested content is not available, try again later", "unreachable"),
        ("ERROR: [youtube:tab] PLx: YouTube said: The playlist does not exist.", "not_found"),
        ("ERROR: [youtube:tab] PLx: This playlist is private", "not_found"),
    ],
)
def test_only_a_playlist_that_is_really_gone_is_called_that(said: str, code: str) -> None:
    def ytdlp(url: str) -> dict[str, Any]:
        raise RuntimeError(said)

    with pytest.raises(PlaylistError) as error:
        read_playlist("https://www.youtube.com/playlist?list=PL0123456789", ytdlp=ytdlp)

    assert error.value.code == code


def test_songs_of_a_deleted_playlist_are_not_downloaded_after_all(rig: Rig) -> None:
    only_by_video(rig)
    old_import(rig)
    failed_as_not_found(rig)
    sql(rig, "UPDATE playlist SET deleted_at = 1")

    rig.svc.video_repair.run_once()

    assert sql(rig, "SELECT COUNT(*) FROM work_item WHERE kind = 'keep' AND state = 'queued'")[0][0] == 0


def test_a_playlist_video_that_is_gone_is_said_as_that(rig: Rig) -> None:
    only_by_video(rig)
    rig.playlist = playlist(None)
    made = rig.imported()

    rig.drain()

    failure = progress(rig, made["playlistId"])["failures"][0]
    assert failure["short"] == "The playlist's video is gone"
    assert failure["retry"] is False


def test_songs_once_called_removed_are_asked_again_one_time(rig: Rig) -> None:
    rig.playlist = playlist(*VIDEOS)
    made = rig.imported()
    sql(rig, "UPDATE work_item SET state = 'failed', error = ? WHERE kind = 'keep'", GIVE_UP["unavailable"])
    sql(rig, "UPDATE song_ref SET missing_reason = 'removed', missing_at = 1, missing_tried_at = 1, missing_rev = 2")

    rig.svc.video_repair.run_once()

    assert sql(rig, "SELECT COUNT(*) FROM song_ref WHERE missing_reason IS NOT NULL")[0][0] == 0
    assert progress(rig, made["playlistId"])["queued"] == 3
    sql(rig, "UPDATE work_item SET state = 'failed', error = ? WHERE kind = 'keep'", GIVE_UP["unavailable"])
    rig.svc.video_repair.run_once()
    assert progress(rig, made["playlistId"])["failed"] == 3, "once, not at every run"
