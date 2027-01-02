"""Which catalogue artist a library artist is (P2-12 slice 3, N-14): one question, decided on the server, remembered for everybody.

The catalogue is answered from overrides on the recorded fake, and the music server is a small fake of `getArtist`. Made-up names only.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.catalogue import Cache, Catalogue
from encore_server.config import Settings
from encore_server.deezer import DeezerClient, Gate
from encore_server.navidrome import NavidromeClient
from tests.catalogue_fakes import RecordedDeezer
from tests.conftest import FakeVerifier, creds

V1 = "/encore/api/v1"


class Rig:
    def __init__(self, client: TestClient, upstream: RecordedDeezer, library: dict[str, Any]) -> None:
        self.client = client
        self.upstream = upstream
        self.library = library

    def page(self, ident: str = "ar-1", **params: str) -> httpx.Response:
        return self.client.get(f"{V1}/catalogue/artist", params={**creds("nina"), "libraryArtistId": ident, **params})

    def stored(self) -> list[tuple[str, str | None, str]]:
        with self.client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
            return [tuple(r) for r in conn.execute("SELECT artist_id, catalogue_id, basis FROM artist_catalogue")]

    def catalogue_knows(self, *artists: tuple[str, int, list[str]]) -> None:
        """Artists named "The Made Ups": (id, fans, release titles)."""
        rows = [{"id": int(i), "name": "The Made Ups", "nb_fan": fans, "nb_album": len(titles)} for i, fans, titles in artists]
        self.upstream.overrides["/search/artist"] = (200, {"data": rows})
        for row, (ident, _, titles) in zip(rows, artists, strict=True):
            releases = [
                {"id": int(ident) * 100 + n, "title": t, "record_type": "album", "release_date": "2020-01-01"}
                for n, t in enumerate(titles)
            ]
            self.upstream.overrides[f"/artist/{ident}"] = (200, row)
            self.upstream.overrides[f"/artist/{ident}/albums"] = (200, {"data": releases})
            self.upstream.overrides[f"/artist/{ident}/top"] = (200, {"data": []})


@pytest.fixture()
def rig(tmp_path: Path) -> Iterator[Rig]:
    library: dict[str, Any] = {"ar-1": {"name": "The Made Ups", "albums": ["Second Room"]}}

    def music_server(request: httpx.Request) -> httpx.Response:
        if library.get("away"):
            raise httpx.ConnectError("away")
        found = library.get(request.url.params.get("id", ""))
        if found is None:
            answer: dict[str, Any] = {"status": "failed", "error": {"code": 70, "message": "Artist not found"}}
        else:
            albums = [{"id": f"al-{n}", "name": a} for n, a in enumerate(found["albums"])]
            answer = {"status": "ok", "artist": {"id": "ar-1", "name": found["name"], "album": albums}}
        return httpx.Response(200, json={"subsonic-response": answer})

    upstream = RecordedDeezer()
    gate = Gate(rate=1000, burst=1000, background_gap_s=0.0)
    catalogue = Catalogue(
        DeezerClient(gate, httpx.Client(transport=upstream.transport())), Cache(tmp_path / "data" / "catalogue-cache.db")
    )
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://music.invalid",
        youtube=False,
        workers=False,
    )
    music = NavidromeClient(
        "http://music.invalid", "admin", "pw", client=httpx.Client(transport=httpx.MockTransport(music_server))
    )
    app = create_app(settings, verifier=FakeVerifier(), catalogue=catalogue, navidrome=music)
    with TestClient(app) as client:
        yield Rig(client, upstream, library)


def test_the_namesake_whose_releases_the_library_has_is_the_one_and_it_is_remembered(rig: Rig) -> None:
    rig.catalogue_knows(("11", 9000, ["Other Things"]), ("22", 30, ["First Room", "Second Room"]))
    answer = rig.page(name="Somebody Else")
    assert answer.status_code == 200, answer.text
    assert answer.json()["identity"] == {"basis": "overlap", "catalogueId": "22"}
    assert answer.json()["artist"]["id"] == "22" and len(answer.json()["releases"]) == 2
    assert rig.stored() == [("ar-1", "22", "overlap")]
    searches = rig.upstream.count("/search")
    rig.library["away"] = True  # remembered: the music server need not even answer
    assert rig.page().json()["identity"]["catalogueId"] == "22"
    assert rig.upstream.count("/search") == searches


def test_with_nothing_to_tell_them_apart_the_best_known_is_a_marked_guess_looked_at_again_when_the_library_changes(
    rig: Rig,
) -> None:
    rig.catalogue_knows(("11", 9000, ["Other Things"]), ("22", 30, ["First Room"]))
    assert rig.page().json()["identity"] == {"basis": "fans", "catalogueId": "11"}
    rig.library["ar-1"]["albums"] = ["First Room"]
    assert rig.page().json()["identity"] == {"basis": "overlap", "catalogueId": "22"}


def test_the_name_comes_from_the_music_server_never_from_the_phone(rig: Rig) -> None:
    rig.catalogue_knows(("11", 9000, ["Second Room"]))
    assert rig.page(name="Quite Another Band").json()["identity"]["basis"] == "only"
    asked = [r.url.params.get("q") for r in rig.upstream.requests if r.url.path == "/search/artist"]
    assert asked == ["The Made Ups"]
    missing = rig.page("ar-9", name="The Made Ups")
    assert missing.status_code == 404 and rig.stored() == [("ar-1", "11", "only")]


def test_a_catalogue_that_cannot_be_asked_stores_nothing_and_none_found_is_remembered(rig: Rig) -> None:
    rig.upstream.overrides["/search/artist"] = httpx.ConnectTimeout("down")
    busy = rig.page()
    assert busy.status_code == 503 and busy.json()["error"]["code"] == "source_busy" and rig.stored() == []
    rig.upstream.overrides["/search/artist"] = (200, {"data": []})
    rig.library["ar-1"]["name"] = "Nobody Knows Them"
    none = rig.page()
    assert none.status_code == 404 and none.json()["error"]["details"]["reason"] == "not_in_catalogue"
    assert rig.stored() == [("ar-1", None, "none")]
    assert "catalogue-library-artist" in rig.client.get(f"{V1}/info").json()["features"]


def test_namesakes_that_match_the_library_equally_are_not_told_apart_and_nothing_is_remembered(rig: Rig) -> None:
    rig.library["ar-1"]["albums"] = ["Greatest Hits"]
    rig.catalogue_knows(("11", 9000, ["Greatest Hits"]), ("22", 30, ["Greatest Hits", "First Room"]))
    assert rig.page().json()["identity"]["basis"] == "fans", "a guess: no face, never called a match"
    assert rig.stored() == []
    rig.library["ar-1"]["albums"] = ["Greatest Hits", "First Room"]  # now one of them matches better
    assert rig.page().json()["identity"] == {"basis": "overlap", "catalogueId": "22"}
    assert rig.stored() == [("ar-1", "22", "overlap")]


def test_a_namesake_that_could_not_be_asked_leaves_the_match_undecided(rig: Rig) -> None:
    rig.catalogue_knows(("11", 9000, ["Second Room"]), ("22", 30, ["Second Room"]))
    rig.upstream.overrides["/artist/22/albums"] = httpx.ConnectTimeout("down")
    assert rig.page().status_code == 503
    assert rig.stored() == []
