"""Bringing a person's likes and playlists over from the music server."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.auth import subsonic_token
from encore_server.config import Settings
from encore_server.errors import ApiError
from tests.conftest import FakeVerifier, creds

V1 = "/encore/api/v1"


def song(n: int, **extra: Any) -> dict[str, Any]:
    return {
        "id": f"nd-{n}",
        "title": f"Song {n}",
        "artist": "Artist",
        "album": "Album",
        "duration": 180 + n,
        "suffix": "flac",
        "path": f"Artist/Album/{n}.flac",
        "albumId": "al-1",
        "artistId": "ar-1",
        "coverArt": "al-1",
        **extra,
    }


class FakeMusic:
    """The music server as one person sees it."""

    def __init__(self) -> None:
        self.starred: dict[str, list[dict[str, Any]]] = {"song": [], "album": [], "artist": []}
        self.playlists: list[dict[str, Any]] = []
        self.entries: dict[str, list[dict[str, Any]]] = {}
        self.refuse = False
        self.asked: list[str] = []

    def call(self, method: str, **params: Any) -> dict[str, Any]:
        self.asked.append(method)
        if self.refuse:
            raise ApiError("unauthorized", "no")
        if method == "getStarred2":
            return {"starred2": self.starred}
        if method == "getPlaylists":
            return {"playlists": {"playlist": self.playlists}}
        if method == "getPlaylist":
            return {"playlist": {"id": params["id"], "entry": self.entries.get(params["id"], [])}}
        raise AssertionError(method)


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[tuple[TestClient, FakeMusic]]:
    music = FakeMusic()
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    app = create_app(settings, verifier=verifier)
    app.state.services.music_as = lambda user, token, salt: music
    with TestClient(app) as client:
        yield client, music


def login(user: str = "marwa") -> dict[str, str]:
    salt = "salt1234"
    return {"u": user, "t": subsonic_token(f"pw-{user}", salt), "s": salt}


def migrate(client: TestClient, user: str = "marwa", **body: Any) -> Any:
    return client.post(f"{V1}/migrate/navidrome", params=creds(user), json={**login(user), **body})


def changes(client: TestClient, user: str = "marwa") -> dict[str, Any]:
    return client.get(f"{V1}/library/changes", params={**creds(user), "since": "0"}).json()  # type: ignore[no-any-return]


def test_likes_keep_the_time_they_were_given_and_every_song_gets_a_ref_with_its_file(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z"), song(2, starred="2026-01-15T08:30:00Z")]

    report = migrate(client).json()["report"]

    assert report["likes"] == 2 and report["unmatched"] == 0
    likes = changes(client)["likes"]
    assert sorted(like["at"] for like in likes) == [1740823200000, 1768465800000]
    refs = {r["title"]: r for r in changes(client)["refs"]}
    assert refs["Song 1"]["file"]["navidromeSongId"] == "nd-1" and refs["Song 1"]["file"]["meta"]["albumId"] == "al-1"


def test_saved_albums_and_followed_artists_come_over_by_the_music_servers_ids(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["album"] = [{"id": "al-9", "starred": "2025-01-01T00:00:00Z"}]
    music.starred["artist"] = [{"id": "ar-4", "starred": "2025-01-02T00:00:00Z"}]

    report = migrate(client).json()["report"]

    assert (report["albums"], report["artists"]) == (1, 1)
    body = changes(client)
    assert [a["id"] for a in body["savedAlbums"]] == ["al-9"] and [a["id"] for a in body["follows"]] == ["ar-4"]


def test_a_playlist_comes_with_its_songs_in_order_and_only_the_persons_own_are_taken(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.playlists = [
        {"id": "p1", "name": "Road trip", "owner": "marwa", "created": "2025-02-02T00:00:00Z"},
        {"id": "p2", "name": "Sara's", "owner": "sara"},
        {"id": "p3", "name": "Made for me", "owner": "marwa", "readonly": True},
    ]
    music.entries = {"p1": [song(3), song(1), song(2)]}

    report = migrate(client).json()["report"]

    assert (report["playlists"], report["entries"]) == (1, 3)
    playlist = changes(client)["playlists"][0]
    assert playlist["name"] == "Road trip" and playlist["sourceId"] == "nd:p1"
    pl = client.get(f"{V1}/playlists/{playlist['id']}", params=creds("marwa")).json()
    titles = {r["id"]: r["title"] for r in changes(client)["refs"]}
    assert [titles[e["ref"]] for e in pl["entries"]] == ["Song 3", "Song 1", "Song 2"]


def test_running_it_again_or_from_a_second_phone_makes_nothing_twice(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]
    music.playlists = [{"id": "p1", "name": "Mix", "owner": "marwa"}]
    music.entries = {"p1": [song(1), song(2)]}
    migrate(client)

    again = migrate(client).json()["report"]

    assert again == {"likes": 0, "albums": 0, "artists": 0, "playlists": 0, "entries": 0, "unmatched": 0}
    body = changes(client)
    assert len(body["playlists"]) == 1 and len(body["likes"]) == 1 and len(body["entries"]) == 2


def test_a_playlist_the_person_deleted_stays_deleted_when_it_is_brought_over_again_even_after_its_songs_were_purged(
    rig: tuple[TestClient, FakeMusic],
) -> None:
    """N-31. A deleted playlist's songs are purged after 90 days (`tombstone_purge`) and its row is kept: the row is what tells a second 'bring over my
    library' that this source playlist was already brought over (and deleted). Once its songs are gone the playlist looks 'empty', and without a rule of its
    own the bring-over would try to fill the DELETED playlist, which refuses (`not_found`) and stops the whole bring-over for that person."""
    client, music = rig
    music.playlists = [{"id": "p1", "name": "Mix", "owner": "marwa"}, {"id": "p2", "name": "Second", "owner": "marwa"}]
    music.entries = {"p1": [song(1), song(2)], "p2": [song(3)]}
    migrate(client)
    first = next(p for p in changes(client)["playlists"] if p["sourceId"] == "nd:p1")
    assert client.delete(f"{V1}/playlists/{first['id']}", params=creds("marwa")).status_code == 200
    db = client.app.state.services.db  # type: ignore[attr-defined]
    with db.tx() as conn:  # what the purge does 90 days later
        conn.execute("DELETE FROM playlist_entry WHERE playlist = ?", (first["id"],))

    again = migrate(client)

    assert again.status_code == 200, again.text
    assert again.json()["report"] == {"likes": 0, "albums": 0, "artists": 0, "playlists": 0, "entries": 0, "unmatched": 0}
    with db.read() as conn:
        rows = conn.execute("SELECT id, deleted_at FROM playlist WHERE source_id = 'nd:p1'").fetchall()
        assert conn.execute("SELECT COUNT(*) FROM playlist_entry WHERE playlist = ?", (first["id"],)).fetchone()[0] == 0
    assert [r["id"] for r in rows] == [first["id"]] and rows[0]["deleted_at"] is not None, (
        "one playlist, still deleted, nothing brought back"
    )


def test_a_song_the_scanner_already_linked_is_not_made_again(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    from encore_server import refs

    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        ref = refs.resolve(conn, {"title": "Song 1", "artists": ["Artist"], "durationMs": 181000})["id"]
        refs.attach_file(conn, ref, navidrome_song_id="nd-1", path="x", codec="flac", bitrate_kbps=900, source="library")
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]

    migrate(client)

    assert [r["id"] for r in changes(client)["refs"]] == [ref]


def test_a_song_the_keeper_saved_is_the_ref_the_keeper_saved_it_for_whatever_its_tags_say(
    rig: tuple[TestClient, FakeMusic],
) -> None:
    client, music = rig
    from encore_server import refs

    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        ref = refs.resolve(conn, {"title": "Song 1", "artists": ["Artist", "Guest"], "durationMs": 400000})[
            "id"
        ]  # the tags say 181 s
        refs.attach_file(
            conn,
            ref,
            navidrome_song_id="nd-1",
            path="Encore/Artist/Singles/Song 1.flac",
            codec="flac",
            bitrate_kbps=900,
            source="youtube",
        )
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]

    migrate(client)

    assert [r["id"] for r in changes(client)["refs"]] == [ref]


def test_a_song_without_a_title_is_counted_as_unmatched_not_lost_silently(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["song"] = [{"id": "nd-9", "title": "", "artist": "A", "starred": "2025-03-01T10:00:00Z"}, song(1)]

    report = migrate(client).json()["report"]

    assert (report["likes"], report["unmatched"]) == (1, 1)


def test_one_persons_library_is_not_anothers(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]
    migrate(client)

    assert changes(client, "nina")["likes"] == []


def test_it_needs_the_persons_own_music_server_login(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig

    wrong_person = client.post(f"{V1}/migrate/navidrome", params=creds("marwa"), json=login("nina"))
    bad_token = client.post(f"{V1}/migrate/navidrome", params=creds("marwa"), json={**login("marwa"), "t": "0" * 32})

    assert wrong_person.status_code == 401 and bad_token.status_code == 401
    assert music.asked == []


def test_wrong_logins_here_are_slowed_like_at_every_other_door(rig: tuple[TestClient, FakeMusic]) -> None:
    client, _ = rig

    answers = [
        client.post(f"{V1}/migrate/navidrome", params=creds("marwa"), json={**login("marwa"), "t": f"{i:032x}"}).status_code
        for i in range(8)
    ]

    assert answers[:5] == [401] * 5 and answers[-1] == 429


def test_a_music_server_that_refuses_is_reported_and_nothing_is_half_written(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.refuse = True

    assert migrate(client).status_code == 401
    assert changes(client)["likes"] == []


def test_what_a_person_removed_does_not_come_back_on_the_next_sign_in(rig: tuple[TestClient, FakeMusic]) -> None:
    """A browser signs in often, and each sign-in asks for the person's library to be brought over: it is brought once. The music server's stars stay when a
    person removes something here, so a second run would put it back."""
    client, music = rig
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]
    music.starred["album"] = [{"id": "al-9", "starred": "2025-01-01T00:00:00Z"}]
    music.starred["artist"] = [{"id": "ar-4", "starred": "2025-01-02T00:00:00Z"}]
    migrate(client)
    ref = changes(client)["likes"][0]["ref"]
    for path in (f"likes/{ref}", "saved-albums/al-9", "follows/ar-4"):
        assert client.delete(f"{V1}/{path}", params=creds("marwa")).status_code == 200, path

    again = migrate(client)

    assert again.status_code == 200 and again.json()["report"]["likes"] == 0, again.text
    body = changes(client)
    assert [like for like in body["likes"] if not like.get("removed")] == []
    assert [a for a in body["savedAlbums"] if not a.get("removed")] == []
    assert [a for a in body["follows"] if not a.get("removed")] == []


def test_a_library_brought_over_before_this_was_remembered_is_not_brought_again(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    assert client.put(f"{V1}/follows/ar-7", params=creds("marwa")).status_code == 200  # the person already has a library here
    music.starred["artist"] = [{"id": "ar-4", "starred": "2025-01-02T00:00:00Z"}]

    migrate(client)

    assert [a["id"] for a in changes(client)["follows"]] == ["ar-7"] and music.asked == []


def test_a_bring_over_that_stopped_half_way_is_finished_by_the_next(rig: tuple[TestClient, FakeMusic]) -> None:
    client, music = rig
    music.starred["song"] = [song(1, starred="2025-03-01T10:00:00Z")]
    music.playlists = [{"id": "p1", "name": "Mix", "owner": "marwa"}]
    music.entries = {"p1": [song(2)]}
    whole = music.call

    def stops_at_the_playlists(method: str, **params: Any) -> dict[str, Any]:
        if method == "getPlaylists":
            raise ApiError("server_busy", "stopped")
        return whole(method, **params)

    music.call = stops_at_the_playlists  # type: ignore[method-assign]
    assert migrate(client).status_code == 503
    music.call = whole  # type: ignore[method-assign]

    assert migrate(client).json()["report"]["playlists"] == 1
