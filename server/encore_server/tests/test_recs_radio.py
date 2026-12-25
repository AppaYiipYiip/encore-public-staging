"""Song radio (`GET recs/radio`, recs.py): on invented catalogue answers, served by a transport that counts what is asked.

What these hold: the songs are more like the seed and each comes once, never two of one artist in a row and never many of one artist; songs the server
has are mixed in as refs and a catalogue song makes no ref (B-126); a second ask costs no outside request; a namesake's radio is never given; a
catalogue that cannot be asked is told apart from one that knows nothing; and switched off, the feature is not listed.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import host_settings, refs
from encore_server.api import create_app
from encore_server.catalogue import Cache, Catalogue
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.deezer import DeezerClient, Gate
from tests.conftest import FakeVerifier, creds

V1 = "/encore/api/v1"

#: Invented artists. 1 is the seed's; 2 and 3 are like it.
ARTISTS = {1: "Nora Vale", 2: "The Lanterns", 3: "Quiet Harbor", 4: "Paper Moth"}


def artist(ident: int, fans: int = 100, name: str | None = None) -> dict[str, Any]:
    return {"id": ident, "name": name or ARTISTS[ident], "nb_fan": fans}


def song(ident: int, who: int, title: str, explicit: bool = False) -> dict[str, Any]:
    return {
        "explicit_lyrics": explicit,
        "id": ident,
        "title": title,
        "duration": 200,
        "artist": {"id": who, "name": ARTISTS[who]},
        "album": {"id": ident, "title": f"{title} EP"},
    }


class FakeDeezer:
    def __init__(self) -> None:
        self.requests: list[str] = []
        self.down = False
        self.search = [artist(7, fans=5_000_000, name="Nora Valentine"), artist(1)]
        self.radios: dict[int, list[dict[str, Any]]] = {
            1: [
                song(11, 1, "Seed Song"),  # the seed itself: never offered again
                song(12, 1, "Harbour Lights"),
                song(13, 1, "Second Wind"),
                song(14, 1, "Third Rail"),
                song(15, 1, "Fourth Wall"),
                song(21, 2, "Glass Orchard"),
                song(22, 2, "Glass Orchard"),  # the same song on another release
                song(31, 3, "Low Tide"),
                song(32, 3, "Salt Road"),
            ],
            2: [song(23, 2, "Northern Stair"), song(33, 3, "Low Tide")],
            3: [song(34, 3, "Amber Coast")],
        }

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(path)
        if self.down:
            return httpx.Response(503)
        if path == "/search/artist":
            return httpx.Response(200, json={"data": self.search})
        if path == "/artist/1/related":
            return httpx.Response(200, json={"data": [artist(2), artist(3)]})
        for ident, songs in self.radios.items():
            if path == f"/artist/{ident}/radio":
                return httpx.Response(200, json={"data": songs})
        return httpx.Response(200, json={"error": {"code": 800}})


class Rig:
    def __init__(self, client: TestClient, upstream: FakeDeezer, data: Path) -> None:
        self.client = client
        self.upstream = upstream
        self.db: Database = client.app.state.services.db  # type: ignore[attr-defined]

    def add(self, title: str, who: str, *, kept: bool = False, source: str = "library", explicit: bool = False) -> str:
        with self.db.tx() as conn:
            song_as_told = {"title": title, "artists": [who], "durationMs": 200_000, "explicit": explicit}
            ref = refs.resolve(conn, song_as_told)["id"]
            if kept:
                conn.execute(
                    "INSERT INTO song_file (id, ref, navidrome_song_id, path, codec, source, preferred, added_at)"
                    " VALUES (?, ?, ?, ?, 'opus', ?, 1, 1)",
                    (f"sf_{ref}", ref, f"nd_{ref}", f"{title}.opus", source),
                )
        return ref  # type: ignore[no-any-return]

    def radio(self, seed: str, page: int = 0, user: str = "marwa") -> httpx.Response:
        return self.client.get(f"{V1}/recs/radio", params={**creds(user), "seed": seed, "page": page})

    def refs_made(self) -> int:
        with self.db.read() as conn:
            return int(conn.execute("SELECT COUNT(*) FROM song_ref").fetchone()[0])


def make(tmp_path: Path, verifier: FakeVerifier, **settings: Any) -> Iterator[Rig]:
    upstream = FakeDeezer()
    data = tmp_path / "data"
    on = settings.get("catalogue", True)
    gate = Gate(rate=1000, burst=1000, background_gap_s=0.0, enabled=on)
    catalogue = Catalogue(
        DeezerClient(gate, httpx.Client(transport=httpx.MockTransport(upstream))),
        Cache(data / "catalogue-cache.db") if on else None,
    )
    config = Settings(
        data_dir=data, music_dir=tmp_path / "music", navidrome_url="http://navidrome.invalid", youtube=False, **settings
    )
    with TestClient(create_app(config, verifier=verifier, catalogue=catalogue)) as client:
        yield Rig(client, upstream, data)


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[Rig]:
    yield from make(tmp_path, verifier)


def names(body: dict[str, Any]) -> list[tuple[str, str]]:
    out = []
    for item in body["items"]:
        row = item.get("ref") or item["track"]
        who = row["artists"][0]
        out.append((who if isinstance(who, str) else who["name"], row["title"]))
    return out


def test_a_radio_is_more_like_the_seed_each_song_once_and_not_all_one_artist(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    made = rig.refs_made()
    answer = rig.radio(seed)
    assert answer.status_code == 200, answer.text
    body = answer.json()
    found = names(body)
    assert body["next"] == 1
    titles = [title for _, title in found]
    assert "Seed Song" not in titles, "the seed is already playing"
    assert len(titles) == len(set(titles)), "no song twice"
    artists = [who for who, _ in found]
    assert {"Nora Vale", "The Lanterns", "Quiet Harbor"} == set(artists)
    assert artists.count("Nora Vale") <= 3, "the seed's artist does not fill the page"
    assert all(a != b for a, b in zip(artists, artists[1:], strict=False)), artists
    assert rig.refs_made() == made, "a catalogue song makes no ref until the app is about to queue it (B-126)"
    assert body["items"][0]["track"]["description"]["deezerId"], "the app can resolve it"
    # The namesake with more followers was not taken for the artist.
    assert "/artist/7/radio" not in rig.upstream.requests


def test_songs_the_server_has_are_mixed_in_as_refs_and_only_what_the_person_may_see(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    mine = rig.add("Shelf Copy", "Quiet Harbor", kept=True)
    also = rig.add("Harbour Lights", "Nora Vale", kept=True)  # the catalogue lists it too
    private = rig.add("Somebody Elses Find", "Quiet Harbor", kept=True, source="youtube")
    body = rig.radio(seed).json()
    ids = [item["ref"]["id"] for item in body["items"] if "ref" in item]
    assert set(ids) == {mine, also}
    assert private not in ids, "another person's own save is not theirs to hear about"
    assert [t for _, t in names(body)].count("Harbour Lights") == 1
    assert any("track" in item for item in body["items"]), "both kinds: what the server has and what it can get"


def test_the_next_pages_are_the_radios_of_the_artists_like_it_and_then_it_ends(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    one = rig.radio(seed, page=1).json()
    two = rig.radio(seed, page=2).json()
    three = rig.radio(seed, page=3).json()
    assert [t for _, t in names(one)] == ["Northern Stair", "Low Tide"] and one["next"] == 2
    assert [t for _, t in names(two)] == ["Amber Coast"] and two["next"] is None
    assert three == {**three, "items": [], "next": None}


def test_asking_again_costs_the_catalogue_nothing(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    assert rig.radio(seed).status_code == 200
    assert rig.upstream.requests == ["/search/artist", "/artist/1/radio"], "two requests make a radio"
    assert rig.radio(seed).status_code == 200
    assert len(rig.upstream.requests) == 2


def test_a_catalogue_that_cannot_be_asked_says_busy_and_an_unknown_artist_says_no_radio(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    stranger = rig.add("Home Tape", "Somebody Nobody Lists")
    nameless = rig.add("Track 01", "Unknown Artist")
    answer = rig.radio(stranger)
    assert answer.status_code == 404 and answer.json()["error"]["details"]["reason"] == "not_in_catalogue", answer.text
    assert rig.radio(nameless).json()["error"]["details"]["reason"] == "no_radio"
    assert rig.radio("sr_nothing").status_code == 404
    rig.upstream.down = True
    answer = rig.radio(seed)
    assert answer.status_code == 503 and answer.json()["error"]["code"] == "source_busy", answer.text


def test_a_radio_needs_a_sign_in(rig: Rig) -> None:
    assert rig.client.get(f"{V1}/recs/radio", params={"seed": "sr_x"}).status_code == 401
    assert rig.upstream.requests == []


def test_the_feature_word_follows_both_switches(tmp_path: Path, verifier: FakeVerifier) -> None:
    for number, settings in enumerate(({}, {"recommendations": False}, {"catalogue": False})):
        for rig in make(tmp_path / str(number), verifier, **settings):
            listed = "radio" in rig.client.get(f"{V1}/info").json()["features"]
            assert listed is (not settings), settings
            if settings:
                seed = rig.add("Seed Song", "Nora Vale")
                assert rig.radio(seed).status_code == 404
                assert rig.upstream.requests == []


def test_the_hosts_choice_takes_the_radio_away_at_the_next_start(tmp_path: Path, verifier: FakeVerifier) -> None:
    for rig in make(tmp_path, verifier):
        host_settings.HostSettings(rig.db).put("addon.recommendations", "off", "command")
    for rig in make(tmp_path, verifier):
        assert "radio" not in rig.client.get(f"{V1}/info").json()["features"]


def test_with_explicit_songs_switched_off_none_is_offered_from_either_side(rig: Rig) -> None:
    seed = rig.add("Seed Song", "Nora Vale")
    rig.upstream.radios[1] = [
        song(51, 1, "Night Shift"),  # listed clean; the server's copy is explicit
        song(52, 4, "Open Letter", explicit=True),  # listed explicit; the server's copy is not marked
        song(53, 3, "Loud Words", explicit=True),
        song(54, 2, "Old Stream"),  # listed clean; the server knows it (no file) as explicit
        song(55, 3, "Clean Air"),
    ]
    rig.add("Rough Cut", "The Lanterns", kept=True, explicit=True)
    rig.add("Night Shift", "Nora Vale", kept=True, explicit=True)
    rig.add("Open Letter", "Paper Moth", kept=True)
    rig.add("Old Stream", "The Lanterns", explicit=True)
    for user, allowed in (("marwa", False), ("nina", True)):
        changed = rig.client.patch(f"{V1}/me", params=creds(user), json={"explicitOk": allowed})
        assert changed.status_code == 200, changed.text

    clean = rig.radio(seed).json()
    assert [title for _, title in names(clean)] == ["Clean Air"]
    asked = len(rig.upstream.requests)

    every = rig.radio(seed, user="nina").json()
    assert {title for _, title in names(every)} == {
        "Rough Cut",
        "Night Shift",
        "Open Letter",
        "Loud Words",
        "Old Stream",
        "Clean Air",
    }
    assert len(rig.upstream.requests) == asked, "one cached page serves both: it is filtered for each person"
    assert all("explicit" not in item["track"] for item in every["items"] if "track" in item), "the catalogue's shape"
