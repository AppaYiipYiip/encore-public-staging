"""One photo per artist, settled by the server, kept, and told to the phones."""

from __future__ import annotations

import io
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from encore_server.artist_photos import NONE_AFTER_MS, PAGE, WAITING_AFTER_MS, ArtistPhotos, ArtistPhotoWorker
from encore_server.db import Database
from encore_server.deezer import LookupUnavailable
from encore_server.scanner import LibraryLinker
from tests.conftest import creds
from tests.test_artist_finder import OTHER, PICTURE, Clock, database, track
from tests.test_artist_finder import kept as _kept
from tests.test_scanner import FakeLibrary, entry

#: Seconds: the server's own file and the catalogue's recording in these tests, unless a test says otherwise.
LENGTH = 200


def kept(db: Database, music: Path, artist: str, title: str) -> None:
    _kept(db, music, artist, title)
    with db.tx() as conn:
        conn.execute("UPDATE song_ref SET duration_ms = ? WHERE title = ?", (LENGTH * 1000, title))


def jpeg(side: int = 1000) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (side, side), (200, 40, 40)).save(out, "JPEG")
    return out.getvalue()


class Music:
    def __init__(self, *artists: tuple[str, str]) -> None:
        self.listed: list[tuple[str, str]] | None = list(artists)

    def artists(self) -> list[tuple[str, str]] | None:
        return self.listed


def hit(title: str, artist: str, ident: int, picture: str = PICTURE) -> dict[str, Any]:
    found = track(title, artist, picture)
    found["artist"]["id"] = ident
    found["duration"] = LENGTH
    return found


class Search:
    def __init__(self, answers: dict[str, list[dict[str, Any]]] | None = None) -> None:
        self.answers = answers or {}
        self.asked: list[tuple[str, str]] = []
        self.down = False

    def __call__(self, artist: str, title: str) -> list[dict[str, Any]]:
        if self.down:
            raise LookupUnavailable("down")
        self.asked.append((artist, title))
        return self.answers.get(title, [])


def photos(tmp_path: Path, db: Database, music: Music, search: Search, clock: Clock | None = None, **extra: Any) -> ArtistPhotos:
    extra.setdefault("fetch", lambda url: jpeg())
    return ArtistPhotos(db, music, tmp_path / "data" / "artist-photos", search=search, pause_s=0, clock=clock or Clock(), **extra)


def told(the: ArtistPhotos, since: int = 0) -> dict[str, tuple[str, str | None]]:
    return {item["artistId"]: (item["state"], item["photo"]) for item in the.changes(since)["items"]}


def test_an_artist_whose_songs_prove_one_catalogue_artist_gets_its_photo_with_no_folder_of_the_servers(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    # Nothing writable under Encore/: the Host's own songs.
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    the.run_once()

    state, photo = told(the)["ar-1"]
    assert state == "photo" and photo is not None and photo.startswith("ap_")


@pytest.mark.parametrize("length", [LENGTH + 60, None])
def test_one_title_alone_with_another_length_does_not_prove_a_face(tmp_path: Path, length: int | None) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")  # the catalogue knows nothing of it
    stranger = {**hit("Harbour Lights", "Nora Vale", 7), "duration": length}
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), Search({"Harbour Lights": [stranger]}))

    the.run_once()

    assert told(the).get("ar-1", ("waiting", None)) == ("waiting", None)


def test_two_songs_that_agree_prove_the_artist_whatever_their_lengths(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")
    search = Search(
        {title: [{**hit(title, "Nora Vale", 7), "duration": LENGTH + 60}] for title in ("Harbour Lights", "Paper Boats")}
    )
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    the.run_once()

    assert told(the)["ar-1"][0] == "photo"


def test_an_artist_listed_before_their_songs_are_linked_is_settled_as_soon_as_they_are(tmp_path: Path) -> None:
    db = database(tmp_path)
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)
    worker = ArtistPhotoWorker(the, first_s=0, idle_s=3600)
    worker.start()
    try:
        time.sleep(0.3)  # its first pass: no song yet
        kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
        worker.wake()  # what the library link does when it has linked songs
        for _ in range(100):
            if told(the):
                break
            time.sleep(0.05)
    finally:
        worker.stop()

    assert told(the)["ar-1"][0] == "photo"


def test_the_library_link_says_when_it_has_linked_songs(tmp_path: Path) -> None:
    said: list[str] = []
    library = FakeLibrary([])
    linker = LibraryLinker(database(tmp_path), library, after=lambda: said.append("linked"))

    linker.link_now()
    assert said == [], "a music server with no song has linked nothing"
    library.songs_ = [entry(1, title="Harbour Lights", artist="Nora Vale")]
    linker.link_now()

    assert said == ["linked"]


def test_a_name_that_breaks_the_look_up_does_not_hold_up_the_others(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Oren Pike", "Paper Boats")

    def search(artist: str, title: str) -> list[dict[str, Any]]:
        if artist == "Nora Vale":
            raise ValueError("an answer nobody can read")
        return [hit("Paper Boats", "Oren Pike", 9)]

    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale"), ("ar-2", "Oren Pike")), search)  # type: ignore[arg-type]

    the.run_once()

    assert told(the)["ar-2"][0] == "photo"


def test_two_artists_of_one_name_get_no_photo(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")
    search = Search(
        {
            "Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)],
            "Paper Boats": [hit("Paper Boats", "Nora Vale", 8, OTHER)],
        }
    )
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    the.run_once()

    assert told(the)["ar-1"] == ("none", None)


def test_a_namesake_listed_for_the_same_song_without_a_picture_gives_no_photo(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    empty = "https://cdn-images.dzcdn.net/images/artist//1000x1000.jpg"
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7, empty), hit("Harbour Lights", "Nora Vale", 8)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    the.run_once()

    assert told(the)["ar-1"] == ("none", None)


def test_a_catalogue_that_cannot_be_asked_leaves_the_artist_unsettled(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]})
    search.down = True
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    assert the.run_once().unavailable
    assert told(the) == {}
    search.down = False
    the.run_once()
    assert told(the)["ar-1"][0] == "photo"


def test_a_name_the_catalogue_always_fails_on_does_not_hold_up_the_others(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Oren Pike", "Paper Boats")

    def search(artist: str, title: str) -> list[dict[str, Any]]:
        if artist == "Nora Vale":
            raise LookupUnavailable("this one always fails")
        return [hit("Paper Boats", "Oren Pike", 9)]

    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale"), ("ar-2", "Oren Pike")), search)  # type: ignore[arg-type]

    the.run_once()
    the.run_once()

    assert told(the)["ar-2"][0] == "photo"


def test_a_settled_photo_stands_when_the_catalogue_is_away(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)
    the.run_once()
    before = told(the)["ar-1"]
    assert before[1] is not None
    (tmp_path / "data" / "artist-photos" / before[1]).unlink()
    search.down = True

    the.run_once()

    assert told(the)["ar-1"] == before


def test_a_song_credited_with_a_group_does_not_make_the_artist_two_artists(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")
    search = Search(
        {
            "Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)],
            "Paper Boats": [hit("Paper Boats", "Nora Vale & The Lanterns", 8, OTHER)],
        }
    )
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)

    the.run_once()

    assert told(the)["ar-1"][0] == "photo"


def test_songs_that_prove_nobody_are_not_told_as_no_photo(tmp_path: Path) -> None:
    db, clock = database(tmp_path), Clock()
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    search = Search()
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search, clock)

    the.run_once()
    the.run_once()

    assert told(the) == {}, "the phone keeps its own look-up"
    assert len(search.asked) == 1, "and the server does not ask again soon"


def test_an_outage_leaves_an_answer_of_older_rules_and_an_old_none_still_due(tmp_path: Path) -> None:
    db, clock = database(tmp_path), Clock()
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")
    namesakes = {
        "Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)],
        "Paper Boats": [hit("Paper Boats", "Nora Vale", 8, OTHER)],
    }
    search = Search(namesakes)
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search, clock)
    the.run_once()
    for stale in ("expired", "old rules"):
        if stale == "expired":
            clock.now += NONE_AFTER_MS
        else:
            with db.tx() as conn:
                conn.execute("UPDATE artist_photo SET rules = 'older'")
        search.down = True
        the.run_once()
        search.down = False
        before = len(search.asked)
        the.run_once()
        assert len(search.asked) > before, stale


def test_a_photo_whose_file_is_lost_and_cannot_be_fetched_is_not_taken_from_the_phones(tmp_path: Path) -> None:
    db, clock = database(tmp_path), Clock()
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    answers = [jpeg(), None, jpeg()]
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search, clock, fetch=lambda url: answers.pop(0))
    the.run_once()
    before = told(the)["ar-1"]
    assert before[1] is not None
    (tmp_path / "data" / "artist-photos" / before[1]).unlink()

    the.run_once()
    the.run_once()
    assert told(the)["ar-1"] == before
    assert len(search.asked) == 2, "not asked again at once"
    clock.now += WAITING_AFTER_MS
    the.run_once()
    assert the.picture(before[1], 256) is not None


def test_a_stopping_server_settles_nothing_half_asked(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    kept(db, tmp_path / "music", "Nora Vale", "Paper Boats")
    asked: list[str] = []

    def search(artist: str, title: str) -> list[dict[str, Any]]:
        asked.append(title)
        the.stop.set()
        return [hit(title, "Nora Vale", 7)]

    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search)  # type: ignore[arg-type]

    the.run_once()

    assert len(asked) == 1 and told(the) == {}


def test_stopping_the_worker_waits_for_its_thread(tmp_path: Path) -> None:
    started, release = threading.Event(), threading.Event()

    class Slow(Music):
        def artists(self) -> list[tuple[str, str]] | None:
            started.set()
            release.wait(5)
            return []

    worker = ArtistPhotoWorker(photos(tmp_path, database(tmp_path), Slow(), Search()), first_s=0)
    worker.start()
    assert started.wait(5)
    threading.Timer(0.2, release.set).start()

    worker.stop(timeout=5)

    assert release.is_set() and not any(t.name == "artist-photos" for t in threading.enumerate())


def test_an_artist_with_no_song_known_yet_or_a_picture_that_did_not_download_is_asked_again_later(tmp_path: Path) -> None:
    db, clock = database(tmp_path), Clock()
    kept(db, tmp_path / "music", "Oren Pike", "Paper Boats")
    search = Search({"Paper Boats": [hit("Paper Boats", "Oren Pike", 9)], "Night Bus": [hit("Night Bus", "Nora Vale", 7)]})
    answers = iter([None, jpeg(), jpeg()])
    the = photos(
        tmp_path, db, Music(("ar-1", "Nora Vale"), ("ar-2", "Oren Pike")), search, clock, fetch=lambda url: next(answers)
    )

    the.run_once()
    assert told(the) == {}, "neither is a settled 'no photo'"
    the.run_once()
    assert len(search.asked) == 1, "not asked again at once"

    kept(db, tmp_path / "music", "Nora Vale", "Night Bus")
    clock.now += WAITING_AFTER_MS
    the.run_once()
    assert {state for state, _ in told(the).values()} == {"photo"}


def test_a_settled_answer_stands_and_only_a_change_is_told_again(tmp_path: Path) -> None:
    db, clock = database(tmp_path), Clock()
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    search = Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7), hit("Harbour Lights", "Nora Vale", 8)]})
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), search, clock)

    the.run_once()
    assert told(the)["ar-1"] == ("none", None)
    cursor = the.changes(0)["cursor"]
    the.run_once()
    assert len(search.asked) == 1
    clock.now += NONE_AFTER_MS
    the.run_once()
    assert len(search.asked) == 2
    assert the.changes(cursor)["items"] == [], "the same answer is not news"

    search.answers["Harbour Lights"] = [hit("Harbour Lights", "Nora Vale", 7)]
    clock.now += NONE_AFTER_MS
    the.run_once()
    assert told(the, cursor)["ar-1"][0] == "photo"


def test_a_lost_picture_file_is_fetched_again(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]}))
    the.run_once()
    photo = told(the)["ar-1"][1]
    assert photo is not None
    (tmp_path / "data" / "artist-photos" / photo).unlink()

    the.run_once()

    assert the.picture(photo, 256) is not None


def test_the_changes_come_in_pages_and_a_cursor_ahead_of_the_database_starts_over(tmp_path: Path) -> None:
    db = database(tmp_path)
    the = photos(tmp_path, db, Music(), Search())
    for n in range(PAGE + 1):
        the._remember(f"ar-{n}", f"Name {n}", "none")

    first = the.changes(0)
    assert len(first["items"]) == PAGE and first["more"]
    second = the.changes(first["cursor"])
    assert [item["artistId"] for item in second["items"]] == [f"ar-{PAGE}"] and not second["more"]
    assert the.changes(second["cursor"] + 5) == {"items": [], "cursor": 0, "more": True, "reset": True}


def test_the_picture_is_served_no_larger_than_asked(tmp_path: Path) -> None:
    db = database(tmp_path)
    kept(db, tmp_path / "music", "Nora Vale", "Harbour Lights")
    the = photos(tmp_path, db, Music(("ar-1", "Nora Vale")), Search({"Harbour Lights": [hit("Harbour Lights", "Nora Vale", 7)]}))
    the.run_once()
    photo = told(the)["ar-1"][1]
    assert photo is not None

    found = the.picture(photo, 256)

    assert found is not None
    assert Image.open(io.BytesIO(found[0])).size == (256, 256)
    assert the.picture("ap_" + "0" * 24, 256) is None


def test_the_phone_gets_the_list_and_the_picture_through_the_cover_address(client: TestClient, tmp_path: Path) -> None:
    services = client.app.state.services  # type: ignore[attr-defined]
    the = ArtistPhotos(services.db, Music(), tmp_path / "kept-photos", search=Search(), pause_s=0)
    services.artist_photos = the
    (tmp_path / "kept-photos").mkdir()
    (tmp_path / "kept-photos" / "ap_abc").write_bytes(jpeg())
    the._remember("ar-1", "Nora Vale", "photo", "ap_abc")

    assert client.get("/encore/api/v1/artist-photos").status_code == 401
    listed = client.get("/encore/api/v1/artist-photos", params=creds("marwa"))
    assert listed.json()["items"] == [{"artistId": "ar-1", "state": "photo", "photo": "ap_abc"}]
    assert "artist-photos" in client.get("/encore/api/v1/info").json()["features"]

    address = client.get("/encore/api/v1/covers/pass", params=creds("marwa")).json()["pass"]
    query = {key: address[key] for key in ("p", "e", "sig")}
    got = client.get("/encore/cover/ap_abc", params={**query, "size": "256"})
    assert got.status_code == 200
    assert Image.open(io.BytesIO(got.content)).size == (256, 256)
    lost = client.get("/encore/cover/ap_gone", params=query)
    assert lost.status_code == 404 and "x-encore-picture" not in lost.headers
