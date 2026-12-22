"""Imports (docs/tasks P2-04): a link or a file of songs is a playlist in seconds; matching and keeping go on in the background; the counts
come from the server's import record only; Stop cancels only what nobody else wants."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.ids import new_id
from encore_server.imports.readers import Playlist, PlaylistError, Track
from encore_server.scanner import link_library
from encore_server.sources.youtube.errors import DownloadError
from encore_server.sources.youtube.source import Wanted
from tests.conftest import FakeVerifier, creds
from tests.test_keep_triggers import Configured
from tests.test_keeper import FakeSource, fake_ffmpeg
from tests.test_scanner import FakeLibrary, entry

V1 = "/encore/api/v1"
LINK = "https://music.youtube.com/playlist?list=PLabcdefghijkl"


class FakeYoutube(FakeSource):
    """A source that finds songs by name: those in `missing` are not on YouTube, `blocked` makes every look-up fail."""

    def __init__(self) -> None:
        super().__init__()
        self.looked_up: list[str] = []
        self.missing: set[str] = set()
        self.blocked = False
        self.search_down = False

    def find(self, wanted: Wanted) -> str | None:
        self.looked_up.append(wanted.title)
        if self.blocked:
            raise DownloadError("blocked")
        if self.search_down:
            raise DownloadError("search_failed")
        return None if wanted.title in self.missing else f"vid{len(self.looked_up):08d}"[:11]


def tracks(count: int, *, official: bool = False, prefix: str = "Song") -> tuple[Track, ...]:
    return tuple(
        Track(
            title=f"{prefix} {n}",
            artist="Artist",
            album="Album",
            duration_s=180 + n,
            artists=("Artist",),
            video_id=f"v{n:010d}" if official else None,
            official=official,
        )
        for n in range(1, count + 1)
    )


class Rig:
    def __init__(self, client: TestClient, source: FakeYoutube) -> None:
        self.client = client
        self.source = source
        self.svc = client.app.state.services  # type: ignore[attr-defined]
        self.events: list[tuple[str, dict[str, Any]]] = []
        self.svc.hub.publish = lambda person, event, **kw: self.events.append((person, event))
        self.playlist = Playlist("Road trip", "youtube", "playlist", tracks(5), False)
        self.svc.imports._read = self._read

    def _read(self, url: str) -> Playlist:
        if self.failure is not None:
            raise self.failure
        return self.playlist

    failure: PlaylistError | None = None

    def post(self, user: str, body: dict[str, Any]) -> Any:
        return self.client.post(f"{V1}/imports", params=creds(user), json=body)

    def get(self, user: str, route: str) -> Any:
        response = self.client.get(f"{V1}{route}", params=creds(user))
        assert response.status_code == 200, response.text
        return response.json()

    def imported(self, user: str = "marwa", **body: Any) -> dict[str, Any]:
        response = self.post(user, {"url": LINK, **body})
        assert response.status_code == 201, response.text
        return response.json()  # type: ignore[no-any-return]

    def drain(self) -> int:
        return self.svc.scheduler.drain()


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier, monkeypatch: pytest.MonkeyPatch) -> Iterator[Rig]:
    music = tmp_path / "music"
    music.mkdir()
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=music,
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        workers=False,
        min_free_gb=0.0,
        scan_every_min=0,
    )
    monkeypatch.setattr("encore_server.keeper.keeper.run_command", fake_ffmpeg)
    monkeypatch.setattr(
        "encore_server.keeper.keeper.fetch_cover", lambda url: None
    )  # a kept song's picture is not fetched from the real picture host
    source = FakeYoutube()
    with TestClient(create_app(settings, verifier=verifier, youtube=source, navidrome=Configured(music))) as client:  # type: ignore[arg-type]
        yield Rig(client, source)


def test_the_playlist_exists_at_once_with_every_song_in_order(rig: Rig) -> None:
    made = rig.imported()

    assert made["import"]["total"] == 5 and made["import"]["pending"] == 5 and made["import"]["state"] == "running"
    playlist = made["playlist"]
    assert playlist["name"] == "Road trip"
    assert [e["ref"] for e in playlist["entries"]] == [r["id"] for r in made["refs"]]
    assert [r["title"] for r in made["refs"]] == [f"Song {n}" for n in range(1, 6)]
    changes = rig.get("marwa", "/library/changes?since=0")
    assert [p["id"] for p in changes["playlists"]] == [made["playlistId"]] and len(changes["entries"]) == 5


def test_making_an_import_asks_the_library_link_to_run_now(rig: Rig) -> None:
    """F-B22: the refs of a new import may match files the library already has; the link is asked to run now (one flag,
    so a burst of imports is one pass) instead of at its next look."""
    from types import SimpleNamespace

    pokes: list[int] = []
    rig.svc.linker = SimpleNamespace(poke=lambda: pokes.append(1))

    rig.imported()

    assert pokes == [1]


def test_a_song_of_the_playlist_shows_the_thumbnail_of_its_video_until_a_real_cover_is_found(rig: Rig) -> None:
    """P1-26: a song no catalogue has a cover for is not a letter tile: the thumbnail its source gave it stands in."""
    thumb = "https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"
    rig.playlist = Playlist(
        "Mix",
        "youtube",
        "playlist",
        (
            Track("With picture", "Artist", video_id="abcdefghijk", thumbnail=thumb),
            Track("Without thumbnail", "Artist", video_id="bcdefghijkl"),
            Track("Without anything", "Artist"),
        ),
        False,
    )

    made = rig.imported()

    covers = {r["title"]: r["coverUrl"] for r in made["refs"]}
    assert covers == {
        "With picture": thumb,
        "Without thumbnail": "https://i.ytimg.com/vi/bcdefghijkl/mqdefault.jpg",  # the video's own, the last resort
        "Without anything": None,
    }


def test_a_song_the_playlist_names_as_the_original_upload_is_not_searched_for(rig: Rig) -> None:
    rig.playlist = Playlist("Albums", "youtube", "playlist", tracks(3, official=True), False)

    made = rig.imported()

    assert made["import"]["matched"] == 3 and made["import"]["state"] == "done"
    assert all(r["videoId"] for r in made["refs"])
    assert rig.drain() == 3  # only the keeps; nothing to match
    assert rig.source.looked_up == []


def test_matching_finds_each_song_and_the_counts_come_from_the_import(rig: Rig) -> None:
    rig.source.missing = {"Song 2", "Song 4"}
    made = rig.imported()
    import_id = made["import"]["id"]

    rig.svc.scheduler.drain("background")

    record = rig.get("marwa", f"/imports/{import_id}")["import"]
    assert (record["total"], record["matched"], record["unmatched"], record["pending"], record["state"]) == (5, 3, 2, 0, "done")
    states = {e["position"]: e["state"] for e in rig.get("marwa", f"/imports/{import_id}/entries")["entries"]}
    assert [states[i] for i in range(5)] == ["matched", "not_found", "matched", "not_found", "matched"]


def test_a_song_the_playlist_points_at_plays_from_that_video_whatever_the_upload_and_is_never_searched_for(rig: Rig) -> None:
    """P1-05: "imported playlists play the same video they came with". Until 6 Nov 2026 only YouTube's own Topic audio was used as it came; for any
    other upload (a music video, a user's upload: most of a real playlist) the server SEARCHED first and used the playlist's video only when the
    search found nothing: importing a 288-song playlist made about 50 look-ups in five minutes, and a tap on a song not yet matched searched at tap time."""
    rig.playlist = Playlist(
        "Uploads",
        "youtube",
        "playlist",
        (
            Track("Song 1", "Artist", video_id="abcdefghijk", official=False),
            Track("Song 2", "Artist", video_id="bcdefghijkl", official=False),
        ),
        False,
    )

    made = rig.imported()

    # At once: nothing pending, so the songs play from their own videos the moment the playlist exists.
    assert (made["import"]["matched"], made["import"]["pending"], made["import"]["state"]) == (2, 0, "done")
    assert [r["videoId"] for r in made["refs"]] == ["abcdefghijk", "bcdefghijkl"]
    rig.drain()
    assert rig.source.looked_up == [], "no search at all: not at import, not later"
    with rig.svc.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) AS n FROM work_item WHERE kind = 'match'").fetchone()["n"] == 0


def test_a_song_with_no_artist_at_all_is_imported_under_a_placeholder_and_does_not_fail_the_import(rig: Rig) -> None:
    """N-26: the recorded official video `Akudama` (YouTube Music, 14 Nov 2026) has an EMPTY `artists` and no separator in its title: nothing names an
    artist. A ref needs one, and the whole import used to be refused ("A song needs a title and an artist") for the one song. It is kept, under the
    placeholder the keeper's folders already use, and plays from its own video."""
    rig.playlist = Playlist(
        "Mix",
        "youtube",
        "playlist",
        (Track("Akudama", "", video_id="3ENMe1rlA0M"), Track("Song", "Artist", artists=("Artist",), video_id="abcdefghijk")),
        False,
    )

    made = rig.imported()

    assert [(r["title"], r["artists"], r["videoId"]) for r in made["refs"]] == [
        ("Akudama", ["Unknown Artist"], "3ENMe1rlA0M"),
        ("Song", ["Artist"], "abcdefghijk"),
    ]
    assert made["import"]["total"] == 2


def test_two_songs_nobody_names_with_one_title_and_one_length_stay_two_refs_and_each_plays_its_own_video(rig: Rig) -> None:
    """N-26 review: "Unknown Artist" is a placeholder, not a name. Two different videos with no artist, the same title ("Intro") and lengths a second
    apart used to share one `norm_key`: `refs.find` returned the first ref for the second video, and the second song's entry, like and keep landed on the
    first song's audio for good. A description that has only the placeholder is found by its ids and by nothing else."""
    rig.playlist = Playlist(
        "Mix",
        "youtube",
        "playlist",
        (
            Track("Intro", "", duration_s=100, video_id="aaaaaaaaaaa"),
            Track("Intro", "", duration_s=101, video_id="bbbbbbbbbbb"),
            Track("Intro", "", duration_s=102, video_id="ccccccccccc"),
        ),
        False,
    )

    made = rig.imported()

    assert [r["videoId"] for r in made["refs"]] == ["aaaaaaaaaaa", "bbbbbbbbbbb", "ccccccccccc"]
    assert len({r["id"] for r in made["refs"]}) == 3
    assert all(r["artists"] == ["Unknown Artist"] for r in made["refs"])


def test_importing_the_same_nameless_songs_again_finds_each_by_its_own_video(rig: Rig) -> None:
    """The placeholder carries no identity, but the video id does: the same link imported twice (or a second person's) finds the same refs."""
    rig.playlist = Playlist(
        "Mix",
        "youtube",
        "playlist",
        (Track("Intro", "", duration_s=100, video_id="aaaaaaaaaaa"), Track("Intro", "", duration_s=101, video_id="bbbbbbbbbbb")),
        False,
    )

    first = rig.imported()
    again = rig.imported()

    assert [r["id"] for r in again["refs"]] == [r["id"] for r in first["refs"]]
    assert len({r["id"] for r in first["refs"]}) == 2


def facts_by_title(rig: Rig) -> dict[str, tuple[object, object]]:
    with rig.svc.db.read() as conn:
        return {
            r["title"]: (r["artist_basis"], r["uploader"])
            for r in conn.execute("SELECT title, artist_basis, uploader FROM song_ref")
        }


def test_a_link_import_keeps_how_each_artist_was_decided_and_who_uploaded_the_video(rig: Rig) -> None:
    """N-26 slice 2, through the real path (`ImportService._song_of` and its facts -> `refs.resolve`)."""
    rig.playlist = Playlist(
        "Mix",
        "youtube",
        "playlist",
        (
            Track(
                "Heartbeat (Live on KEXP)",
                "Nneka",
                artists=("Nneka",),
                video_id="IY2WwzI_86k",
                artist_basis="title",
                uploader="KEXP",
            ),
            Track("Windowpane", "Opeth", artists=("Opeth",), video_id="bbbbbbbbbbb", artist_basis="channel", uploader="Opeth"),
            Track(
                "Akudama", "", video_id="3ENMe1rlA0M"
            ),  # nobody names it: the track says nothing, the placeholder says `unknown`
            Track(
                "Bismillah", "Tinariwen", artists=("Tinariwen",), video_id="phSYyQ1xGKw", official=True
            ),  # the default: declared
            Track("From Spotify", "Some Band", artists=("Some Band",)),  # a description with no video
            Track(
                "Full Performance (Live on KEXP)", "Foals", artists=("Foals",), artist_basis="title", uploader="KEXP"
            ),  # a removed upload: no video
        ),
        False,
    )

    rig.imported()

    assert facts_by_title(rig) == {
        "Heartbeat (Live on KEXP)": ("title", "KEXP"),
        "Windowpane": ("channel", "Opeth"),
        "Akudama": ("unknown", None),
        "Bismillah": ("declared", None),
        "From Spotify": ("declared", None),
        "Full Performance (Live on KEXP)": ("title", "KEXP"),
    }


def test_a_file_import_and_a_phone_that_name_a_basis_or_an_uploader_are_not_believed(rig: Rig) -> None:
    """The facts are the importer's reading of a link; a client cannot mark itself `declared` or name an uploader (`parse_item` is shared with phones)."""
    song = {
        "title": "T",
        "artists": ["A"],
        "videoId": "aaaaaaaaaaa",
        "artistBasis": "declared",
        "artist_basis": "declared",
        "uploader": "X",
    }
    made = rig.post("marwa", {"name": "From a file", "source": "file", "songs": [song]})
    assert made.status_code == 201, made.text
    resolved = rig.client.post(
        f"{V1}/refs/resolve", params=creds("marwa"), json={"songs": [{**song, "title": "T2", "videoId": "bbbbbbbbbbb"}]}
    )
    assert resolved.status_code == 200, resolved.text

    assert facts_by_title(rig) == {"T": (None, None), "T2": (None, None)}


def test_a_song_the_library_already_has_is_matched_with_it_and_never_looked_up(rig: Rig) -> None:
    """REQ-IMP-03: importing a list of songs the Host already owns marked them "not found" (and tapping them failed), while the same songs
    played from the library: the matching asked only YouTube. The library is asked first; the finder is only for songs it lacks."""
    link_library(rig.svc.db, FakeLibrary([entry(1)]))  # Song 1, Artist, 181 s, file nd-1
    rig.source.missing = {"Song 1"}
    rig.playlist = Playlist(
        "Road trip", "youtube", "playlist", (Track("Song 1", "Artist", album="Album", duration_s=193),), False
    )  # the listing is 12 s off the file (N-11)

    made = rig.imported()
    rig.svc.scheduler.drain("background")

    record = rig.get("marwa", f"/imports/{made['import']['id']}")["import"]
    assert (record["matched"], record["unmatched"], record["kept"]) == (1, 0, 1)
    assert rig.source.looked_up == [], "the library has the song: YouTube is not asked"
    with rig.svc.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) AS n FROM song_ref").fetchone()["n"] == 1, "one song, not two"


def test_an_import_song_credited_with_a_featured_artist_finds_the_librarys(rig: Rig) -> None:
    """A file is tagged with its main artist ("Artist"), a list may say "Artist feat. Guest": one song, so the library's copy is found."""
    link_library(rig.svc.db, FakeLibrary([entry(1)]))
    rig.source.missing = {"Song 1"}
    rig.playlist = Playlist("Road trip", "youtube", "playlist", (Track("Song 1", "Artist feat. Guest"),), False)

    made = rig.imported()
    rig.svc.scheduler.drain("background")

    record = rig.get("marwa", f"/imports/{made['import']['id']}")["import"]
    assert (record["matched"], record["unmatched"]) == (1, 0)
    assert rig.source.looked_up == []


def _library_ref(rig: Rig, nd: str) -> str:
    with rig.svc.db.read() as conn:
        return str(conn.execute("SELECT ref FROM song_file WHERE navidrome_song_id = ?", (nd,)).fetchone()["ref"])


def test_of_two_library_files_the_closest_length_is_taken(rig: Rig) -> None:
    """Two recordings of one title in the library: the listing is closer to one, and that one is the answer."""
    link_library(rig.svc.db, FakeLibrary([entry(1, title="Twin", duration=180), entry(2, title="Twin", duration=200)]))
    rig.playlist = Playlist("Road trip", "youtube", "playlist", (Track("Twin", "Artist", duration_s=195),), False)

    made = rig.imported()

    assert made["refs"][0]["id"] == _library_ref(rig, "nd-2")


def test_two_library_files_equally_close_are_no_answer_and_youtube_is_asked(rig: Rig) -> None:
    """A listing 10 s from two different recordings is no evidence for either: a wrong permanent link is worse than one more download,
    so neither is taken and the finder is asked (as for a song the library does not have)."""
    link_library(rig.svc.db, FakeLibrary([entry(1, title="Twin", duration=180), entry(2, title="Twin", duration=200)]))
    rig.playlist = Playlist("Road trip", "youtube", "playlist", (Track("Twin", "Artist", duration_s=190),), False)

    made = rig.imported()
    rig.svc.scheduler.drain("background")

    assert made["refs"][0]["id"] not in (_library_ref(rig, "nd-1"), _library_ref(rig, "nd-2"))
    assert rig.source.looked_up == ["Twin"]


def test_a_playlist_without_videos_is_still_matched_by_name(rig: Rig) -> None:
    """A list that came from Spotify (or a file) has no video to use: those songs are looked up with the strict match, as before."""
    made = rig.imported()  # the default five tracks have no video id

    assert made["import"]["pending"] == 5
    rig.svc.scheduler.drain("background")
    assert sorted(rig.source.looked_up) == [f"Song {n}" for n in range(1, 6)]


def test_the_kept_count_grows_as_the_background_keeps(rig: Rig) -> None:
    made = rig.imported()
    import_id = made["import"]["id"]
    assert rig.get("marwa", f"/imports/{import_id}")["import"]["kept"] == 0

    rig.drain()

    record = rig.get("marwa", f"/imports/{import_id}")["import"]
    assert record["kept"] == 5 and record["state"] == "done"


def test_progress_is_pushed_to_the_persons_devices(rig: Rig) -> None:
    rig.imported()

    rig.svc.scheduler.drain("background")

    progress = [e for person, e in rig.events if e["type"] == "import.progress"]
    assert progress and progress[-1]["matched"] == 5 and progress[-1]["state"] == "done"
    assert any(e["type"] == "library.changed" for _, e in rig.events)


def test_the_progress_event_has_the_flat_shape_the_contract_names(rig: Rig) -> None:
    """docs/17 section 4: the app reads `importId` and the five counts straight off the event (P2-29), so the shape is pinned, not described."""
    import_id = rig.imported()["import"]["id"]

    rig.svc.scheduler.drain("background")

    event = [e for _, e in rig.events if e["type"] == "import.progress"][-1]
    assert set(event) == {"type", "importId", "state", "total", "matched", "unmatched", "pending", "kept"}
    assert event["importId"] == import_id
    assert all(isinstance(event[key], int) for key in ("total", "matched", "unmatched", "pending", "kept"))


def test_a_retried_request_is_the_same_import(rig: Rig) -> None:
    body = {"id": new_id("im"), "playlistId": new_id("pl")}

    first = rig.imported(**body)
    again = rig.imported(**body)

    assert again["import"]["id"] == first["import"]["id"] and again["playlistId"] == first["playlistId"]
    assert len(rig.get("marwa", "/playlists")["items"]) == 1


def test_a_list_of_songs_from_a_file_is_an_import_too(rig: Rig) -> None:
    songs = [{"title": f"File song {n}", "artists": ["Someone"], "album": "Export", "durationMs": 200000 + n} for n in range(3)]

    response = rig.post("marwa", {"name": "From Spotify export", "source": "file", "songs": songs})

    assert response.status_code == 201
    made = response.json()
    assert made["import"]["source"] == "file" and made["import"]["total"] == 3
    assert [e["ref"] for e in made["playlist"]["entries"]] == [r["id"] for r in made["refs"]]


def test_a_list_can_be_liked_instead_of_made_a_playlist_and_keeps_its_order(rig: Rig) -> None:
    songs = [{"title": f"Liked {n}", "artists": ["Someone"], "durationMs": 200000 + n} for n in range(3)]

    response = rig.post("marwa", {"name": "Liked from Spotify", "source": "file", "songs": songs, "liked": True})

    assert response.status_code == 201
    made = response.json()
    assert made["playlistId"] is None and made["playlist"] is None
    assert made["import"]["total"] == 3 and made["import"]["playlistId"] is None
    assert rig.get("marwa", "/playlists")["items"] == []
    changes = rig.get("marwa", "/library/changes?since=0")
    by_ref = {like["ref"]: like["at"] for like in changes["likes"]}
    titles = {r["id"]: r["title"] for r in made["refs"]}
    newest_first = [titles[ref] for ref, _ in sorted(by_ref.items(), key=lambda kv: -kv[1])]
    assert newest_first == ["Liked 0", "Liked 1", "Liked 2"], "the first song of the list is the newest like"


def test_a_file_import_needs_a_name_and_a_list_needs_a_link_or_songs(rig: Rig) -> None:
    assert rig.post("marwa", {"songs": [{"title": "T", "artists": ["A"]}]}).status_code == 400
    assert rig.post("marwa", {}).status_code == 400
    assert rig.post("marwa", {"name": "x", "songs": [{"title": "", "artists": []}]}).status_code == 400


@pytest.mark.parametrize(
    ("code", "status", "error"),
    [
        ("unsupported", 400, "validation"),
        ("empty", 400, "validation"),
        ("not_found", 404, "not_found"),
        ("unreachable", 502, "source_unreachable"),
    ],
)
def test_a_link_that_cannot_be_read_says_why_in_words(rig: Rig, code: str, status: int, error: str) -> None:
    rig.failure = PlaylistError(code, "A sentence for the person.")

    response = rig.post("marwa", {"url": LINK})

    assert response.status_code == status
    body = response.json()["error"]
    assert body["code"] == error and body["message"] == "A sentence for the person." and body["details"]["reason"] == code
    assert rig.get("marwa", "/playlists")["items"] == []


def test_two_people_importing_the_same_songs_cause_one_look_up_each(rig: Rig) -> None:
    rig.imported("marwa")
    rig.imported("nina")

    rig.svc.scheduler.drain("background")

    assert sorted(rig.source.looked_up) == [f"Song {n}" for n in range(1, 6)]
    for user in ("marwa", "nina"):
        assert rig.get(user, "/imports")["imports"][0]["matched"] == 5


def test_stop_cancels_what_only_this_person_wanted_and_leaves_the_rest(rig: Rig) -> None:
    rig.playlist = Playlist("Shared", "youtube", "playlist", tracks(4), False)
    mine = rig.imported("marwa")
    rig.playlist = Playlist("Overlap", "youtube", "playlist", tracks(2), False)  # Song 1 and Song 2 again
    rig.imported("nina")

    stopped = rig.client.post(f"{V1}/imports/{mine['import']['id']}/stop", params=creds("marwa")).json()["import"]
    rig.svc.scheduler.drain()

    assert stopped["state"] == "stopped"
    assert sorted(rig.source.looked_up) == ["Song 1", "Song 2"], "only the songs nina also wants were still looked up"
    nina = rig.get("nina", "/imports")["imports"][0]
    assert nina["matched"] == 2 and nina["state"] == "done"
    assert rig.get("marwa", f"/imports/{mine['import']['id']}")["import"]["state"] == "stopped"


def test_when_youtube_pushes_back_the_import_waits_and_carries_on_later(rig: Rig) -> None:
    rig.source.blocked = True
    made = rig.imported()

    rig.svc.scheduler.drain("background")

    record = rig.get("marwa", f"/imports/{made['import']['id']}")["import"]
    assert record["state"] == "running" and record["pending"] == 5, "no song is called missing because YouTube said not now"
    assert rig.svc.scheduler.counts()["match"]["queued"] == 5


def test_when_the_search_itself_fails_no_song_is_called_missing_and_the_import_waits(rig: Rig) -> None:
    """B-122: a failed search used to come out as `unavailable`, so every song of the playlist was settled as "not found" for good."""
    rig.source.search_down = True
    made = rig.imported()

    rig.svc.scheduler.drain("background")

    record = rig.get("marwa", f"/imports/{made['import']['id']}")["import"]
    assert record["state"] == "running" and record["pending"] == 5 and record["unmatched"] == 0
    assert rig.svc.scheduler.counts()["match"]["queued"] == 5


def test_a_server_that_cannot_fetch_songs_says_not_found_at_once_instead_of_waiting_for_ever(
    tmp_path: Path, verifier: FakeVerifier
) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier)) as client:
        client.app.state.services.imports._read = lambda url: Playlist("P", "youtube", "playlist", tracks(2), False)  # type: ignore[attr-defined]

        made = client.post(f"{V1}/imports", params=creds("marwa"), json={"url": LINK}).json()

    assert made["import"]["unmatched"] == 2 and made["import"]["state"] == "done"


def test_a_big_import_is_quick(rig: Rig) -> None:
    rig.playlist = Playlist("Everything", "youtube", "playlist", tracks(1200), False)

    started = time.time()
    made = rig.imported()

    assert made["import"]["total"] == 1200 and len(made["playlist"]["entries"]) == 1200
    assert time.time() - started < 6, "the request only reads, resolves and records; the rest is background"


def test_somebody_elses_import_is_not_found(rig: Rig) -> None:
    made = rig.imported("marwa")

    response = rig.client.get(f"{V1}/imports/{made['import']['id']}", params=creds("nina"))

    assert response.status_code == 404


def test_the_default_reader_uses_what_the_machine_has(monkeypatch: pytest.MonkeyPatch) -> None:
    from encore_server.imports import service

    seen: dict[str, Any] = {}

    def fake_read(url: str, **kwargs: Any) -> Playlist:
        seen.update(kwargs)
        return Playlist("P", "youtube", "playlist", tracks(1), False)

    monkeypatch.setattr(service, "read_playlist", fake_read)
    monkeypatch.setattr(service.importlib.util, "find_spec", lambda name: object())

    service.default_reader()(LINK)

    assert seen["ytmusic"] is not None and seen["ytdlp"] is not None


def test_the_playlist_gets_the_picture_its_source_gave_it_at_once(rig: Rig) -> None:
    rig.playlist = Playlist("Road trip", "youtube", "playlist", tracks(2), False, cover_url="https://i.ytimg.com/vi/abc/hq.jpg")

    made = rig.imported()

    assert made["playlist"]["cover"] == "https://i.ytimg.com/vi/abc/hq.jpg"
    changes = rig.get("marwa", "/library/changes?since=0")
    assert changes["playlists"][0]["cover"] == "https://i.ytimg.com/vi/abc/hq.jpg"


def test_a_file_import_may_name_a_picture_only_on_a_host_the_readers_allow(rig: Rig) -> None:
    songs = [{"title": "T", "artists": ["A"]}]

    good = rig.post("marwa", {"name": "Good", "songs": songs, "cover": "https://i.scdn.co/image/x"}).json()
    bad = rig.post("marwa", {"name": "Bad", "songs": songs, "cover": "https://evil.example/x.jpg"}).json()
    insecure = rig.post("marwa", {"name": "Plain", "songs": songs, "cover": "http://i.scdn.co/image/x"}).json()

    assert good["playlist"]["cover"] == "https://i.scdn.co/image/x"
    assert bad["playlist"]["cover"] is None and insecure["playlist"]["cover"] is None


def test_an_import_that_finishes_in_the_background_is_told_in_the_bell_once(rig: Rig) -> None:
    rig.source.missing = {"Song 2"}
    made = rig.imported()
    assert rig.get("marwa", "/notifications")["items"] == [], "it is still running: nothing to tell yet"

    rig.svc.scheduler.drain("background")

    items = rig.get("marwa", "/notifications")["items"]
    assert [(i["kind"], i["title"], i["body"], i["route"]) for i in items] == [
        ("import_done", "Your import is ready", "Road trip: 4 of 5 songs", "/settings/import")
    ]

    rig.svc.scheduler.drain("background")
    assert len(rig.get("marwa", "/notifications")["items"]) == 1, "told once, however often the server settles it"
    assert made["import"]["id"]


def test_an_import_that_was_done_at_once_says_nothing_in_the_bell(rig: Rig) -> None:
    rig.playlist = Playlist("Albums", "youtube", "playlist", tracks(3, official=True), False)

    made = rig.imported()

    assert made["import"]["state"] == "done"
    assert rig.get("marwa", "/notifications")["items"] == [], "the person watched it finish"


def test_a_stopped_import_is_not_announced(rig: Rig) -> None:
    made = rig.imported()
    rig.client.post(f"{V1}/imports/{made['import']['id']}/stop", params=creds("marwa"))

    rig.svc.scheduler.drain("background")

    assert rig.get("marwa", "/notifications")["items"] == []


def test_a_bell_that_cannot_ring_does_not_fail_the_matching(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    def broken(*args: Any, **kwargs: Any) -> bool:
        raise RuntimeError("database is locked")

    monkeypatch.setattr(rig.svc.notifications, "push", broken)
    made = rig.imported()

    rig.svc.scheduler.drain("background")

    assert rig.get("marwa", f"/imports/{made['import']['id']}")["import"]["state"] == "done"


def test_an_entry_removed_while_the_songs_are_still_being_saved_is_not_put_back(rig: Rig) -> None:
    """CF-36: a person edits an imported playlist while the server is still saving its songs: their removes stay removes."""
    made = rig.imported()
    playlist, gone = made["playlistId"], made["playlist"]["entries"][2]
    removal = rig.client.request(
        "DELETE", f"{V1}/playlists/{playlist}/entries", params=creds("marwa"), json={"entryIds": [gone["id"]]}
    )
    assert removal.status_code == 200 and removal.json()["removed"] == [gone["id"]]

    rig.drain()  # the background now matches and saves the songs, the removed one included, and finishes the import

    assert rig.get("marwa", f"/imports/{made['import']['id']}")["import"]["state"] == "done"
    entries = rig.get("marwa", f"/playlists/{playlist}")["entries"]
    assert gone["id"] not in [e["id"] for e in entries] and len(entries) == 4, "the song the person removed was not put back"
    changes = rig.get("marwa", "/library/changes?since=0")
    assert any(e["id"] == gone["id"] and e["deleted"] for e in changes["entries"]), (
        "and the removal is still sent to every device"
    )
