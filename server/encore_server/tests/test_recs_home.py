"""The "Made for you" shelves (`GET recs/home`, `recs/pool`, `recs/feedback`): invented people, artists and catalogue answers.

What these hold: the shelves are made from the person's OWN plays and likes and from nobody else's; each song once, few of one artist, each with a reason;
a "no" (a song, an artist, a block) counts at once and can be undone; the pass asks the catalogue quietly and keeps the old shelves when it cannot; with
the catalogue off nothing leaves the server and there are still shelves; with YouTube off only songs the server has are offered.
"""

from __future__ import annotations

import json
import time
import tracemalloc
from collections import Counter
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import rec_feedback, refs, taste
from encore_server.api import create_app
from encore_server.catalogue import Cache, Catalogue
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.deezer import DeezerClient, Gate
from encore_server.rec_worker import SuggestionWorker
from tests.conftest import FakeVerifier, creds

V1 = "/encore/api/v1"
DAY = 86_400_000
HOUR = 3_600_000

#: Invented artists. 1 and 4 are the ones listened to; 2 and 3 are like 1; 5 is like 4.
ARTISTS = {1: "Nora Vale", 2: "The Lanterns", 3: "Quiet Harbor", 4: "Paper Moth", 5: "Cedar Line"}
LIKE_THEM = {1: (2, 3), 4: (5,), 2: (1,), 3: (1,), 5: (4,)}


def row(ident: int, who: int, title: str, explicit: bool = False) -> dict[str, Any]:
    return {
        "explicit_lyrics": explicit,
        "id": ident,
        "title": title,
        "duration": 200,
        "artist": {"id": who, "name": ARTISTS[who]},
        "album": {"id": ident, "title": f"{title} EP"},
    }


def radio_of(who: int) -> list[dict[str, Any]]:
    """An artist's radio: eight of their own songs and eight of each artist like them."""
    out = []
    for artist in (who, *LIKE_THEM[who]):
        out.extend(row(artist * 100 + n, artist, f"{ARTISTS[artist]} Air {n}") for n in range(8))
    return out


def day(ago: int) -> str:
    return time.strftime("%Y-%m-%d", time.gmtime(time.time() - ago * 86400))


class FakeDeezer:
    def __init__(self) -> None:
        self.requests: list[str] = []
        self.down = False
        self.radio: Callable[[int], list[dict[str, Any]]] | None = None
        #: whole answers by path, for what a test needs that the artists above do not give
        self.extra: dict[str, Any] = {}
        #: extra rows at the head of an artist's best-known songs
        self.best: dict[int, list[dict[str, Any]]] = {}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append(path)
        if self.down:
            return httpx.Response(503)
        if path in self.extra:
            return httpx.Response(200, json=self.extra[path])
        if path == "/search/artist":
            wanted = request.url.params["q"]
            hits = [{"id": i, "name": n, "nb_fan": 100} for i, n in ARTISTS.items() if n == wanted]
            return httpx.Response(200, json={"data": hits})
        parts = path.strip("/").split("/")
        if parts[0] == "artist" and int(parts[1]) in ARTISTS:
            who = int(parts[1])
            if len(parts) == 2:
                return httpx.Response(200, json={"id": who, "name": ARTISTS[who]})
            if parts[2] == "radio":
                return httpx.Response(200, json={"data": (self.radio or radio_of)(who)})
            if parts[2] == "top":
                best = [row(who * 100 + 50 + n, who, f"{ARTISTS[who]} Best {n}") for n in range(8)]
                return httpx.Response(200, json={"data": [*self.best.get(who, []), *best]})
            if parts[2] == "albums":
                albums = [
                    {"id": who * 1000 + 1, "title": f"{ARTISTS[who]} Fresh", "release_date": day(3), "record_type": "album"},
                    {"id": who * 1000 + 2, "title": f"{ARTISTS[who]} Old", "release_date": day(400), "record_type": "album"},
                    {"id": who * 1000 + 3, "title": f"{ARTISTS[who]} Soon", "release_date": day(-9), "record_type": "single"},
                ]
                return httpx.Response(200, json={"data": albums})
        return httpx.Response(200, json={"error": {"code": 800}})


class Rig:
    def __init__(self, client: TestClient, upstream: FakeDeezer) -> None:
        self.client = client
        self.upstream = upstream
        self.services = client.app.state.services  # type: ignore[attr-defined]
        self.db: Database = self.services.db
        self.worker = self.services.suggestions
        if self.worker is not None:
            self.worker._pause_s = 0.0
        self.ahead = 0
        if self.worker is not None:
            self.worker._clock = lambda: int(time.time() * 1000) + self.ahead
        self.plays = 0

    def person(self, user: str = "marwa") -> str:
        assert self.client.get(f"{V1}/me", params=creds(user)).status_code == 200
        with self.db.read() as conn:
            return str(conn.execute("SELECT id FROM person WHERE navidrome_user = ?", (user,)).fetchone()["id"])

    def add(
        self,
        title: str,
        who: str,
        *,
        kept: bool = True,
        source: str = "library",
        explicit: bool = False,
        genre: str | None = None,
    ) -> str:
        with self.db.tx() as conn:
            told = {"title": title, "artists": [who], "durationMs": 200_000, "explicit": explicit}
            ref = str(refs.resolve(conn, told)["id"])
            if kept:
                conn.execute(
                    "INSERT OR IGNORE INTO song_file (id, ref, navidrome_song_id, path, codec, source, preferred, added_at, meta)"
                    " VALUES (?, ?, ?, ?, 'opus', ?, 1, 1, ?)",
                    (
                        f"sf_{ref}",
                        ref,
                        f"nd_{ref}",
                        f"{title}.opus",
                        source,
                        json.dumps({"genre": genre}) if genre else None,
                    ),
                )
        return ref

    def play(
        self, ref: str, user: str = "marwa", *, times: int = 1, ago_days: float = 1, ms: int = 200_000, context: str = ""
    ) -> None:
        person = self.person(user)
        at = int(time.time() * 1000 - ago_days * DAY)
        with self.db.tx() as conn:
            for n in range(times):
                self.plays += 1
                conn.execute(
                    "INSERT INTO play_event (id, person, ref, at, ms_played, context) VALUES (?,?,?,?,?,?)",
                    (f"p{self.plays}", person, ref, at + n * 1000, ms, context or None),
                )

    def like(self, ref: str, user: str = "marwa") -> None:
        answer = self.client.put(f"{V1}/likes/{ref}", params=creds(user), json={})
        assert answer.status_code == 200, answer.text

    def build(self, user: str = "marwa") -> None:
        self.worker.make(self.person(user))

    def get(self, what: str, user: str = "marwa") -> dict[str, Any]:
        answer = self.client.get(f"{V1}/recs/{what}", params=creds(user))
        assert answer.status_code == 200, answer.text
        return answer.json()  # type: ignore[no-any-return]

    def say_no(self, body: dict[str, Any], user: str = "marwa") -> httpx.Response:
        return self.client.post(f"{V1}/recs/feedback", params=creds(user), json=body)

    def listener(self, user: str = "marwa") -> list[str]:
        """Someone who plays Nora Vale a lot and Paper Moth somewhat."""
        songs = [self.add(f"Nora Shelf {n}", "Nora Vale") for n in range(12)]
        songs += [self.add(f"Moth Shelf {n}", "Paper Moth") for n in range(8)]
        for ref in songs[:9]:
            self.play(ref, user, times=3, ago_days=2)
        for ref in songs[12:17]:
            self.play(ref, user, times=2, ago_days=5)
        self.like(songs[0], user)
        return songs


class Source:
    """A stand-in for YouTube: only that it is there matters to the suggestions."""


def make(tmp_path: Path, verifier: FakeVerifier, *, youtube: bool = True, **settings: Any) -> Iterator[Rig]:
    upstream = FakeDeezer()
    data = tmp_path / "data"
    on = settings.get("catalogue", True)
    gate = Gate(rate=1000, burst=1000, background_gap_s=0.0, enabled=on)
    catalogue = Catalogue(
        DeezerClient(gate, httpx.Client(transport=httpx.MockTransport(upstream))),
        Cache(data / "catalogue-cache.db") if on else None,
    )
    config = Settings(
        data_dir=data,
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        workers=False,
        **settings,
    )
    source: Any = Source() if youtube else None
    with TestClient(create_app(config, verifier=verifier, catalogue=catalogue, youtube=source)) as client:
        yield Rig(client, upstream)


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[Rig]:
    yield from make(tmp_path, verifier)


def shelf(body: dict[str, Any], ident: str) -> list[dict[str, Any]]:
    for one in body["shelves"]:
        if one["id"] == ident:
            return one["items"]  # type: ignore[no-any-return]
    return []


def songs_of(body: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for one in body["shelves"]:
        if one["kind"] == "songs":
            out.extend(one["items"])
        elif one["kind"] == "mixes":
            out.extend(item for mix in one["items"] for item in mix["items"])
    return out


def named(item: dict[str, Any]) -> tuple[str, str]:
    song = item.get("ref") or item["track"]
    who = song["artists"][0]
    return (who if isinstance(who, str) else who["name"]), song["title"]


def test_shelves_are_made_from_what_the_person_plays_and_each_song_says_why(rig: Rig) -> None:
    rig.listener()
    before = rig.get("home")
    assert before["state"] == "waiting" and before["shelves"] == [], "nothing is made while somebody waits"
    assert rig.upstream.requests == []
    refs_before = _count(rig, "song_ref")

    rig.build()
    body = rig.get("home")
    assert body["state"] == "ready" and body["madeFrom"] == "catalogue" and body["builtAt"]
    assert [s["id"] for s in body["shelves"]][0] == "made-for-you"
    mixes = shelf(body, "made-for-you")
    assert mixes and mixes[0]["title"] == "Made for you 1" and "Nora Vale" in mixes[0]["subtitle"]
    first = mixes[0]["items"]
    assert any("track" in i for i in first) and any("ref" in i for i in first), "old favourites and new songs"
    everything = songs_of(body)
    assert all(i["reason"] for i in everything)
    titles = [named(i) for i in songs_of({"shelves": [s for s in body["shelves"] if s["id"] != "moods"]})]
    assert len(titles) == len(set(titles)), "no song on two shelves, apart from a mood playlist"
    for mix in mixes:
        # four of an artist in a mix, more only when the mix has too few artists to fill it otherwise (three here: ten each)
        by_artist = Counter(named(i)[0] for i in mix["items"])
        assert max(by_artist.values()) <= max(4, -(-30 // len(by_artist)))
    for one in body["shelves"]:
        if one["kind"] == "songs":
            assert max(Counter(named(i)[0] for i in one["items"]).values()) <= 2, one["id"]
    releases = shelf(body, "new-releases")
    assert releases and all(r["album"]["title"].endswith("Fresh") for r in releases), "the last four weeks only"
    assert all("explicit" not in i["track"] for i in everything if "track" in i)
    assert _count(rig, "song_ref") == refs_before, "a catalogue song makes no ref until it is queued (B-126)"
    pool = rig.get("pool")["items"]
    heard = {f"Nora Shelf {n}" for n in range(9)} | {f"Moth Shelf {n}" for n in range(5)}
    assert pool and not heard & {named(i)[1] for i in pool}, "the pool holds new songs only"
    assert len(rig.upstream.requests) <= 100


def _count(rig: Rig, table: str) -> int:
    with rig.db.read() as conn:
        return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])  # noqa: S608 - a test's own name


def test_a_mix_is_about_two_fifths_new_to_the_person(rig: Rig) -> None:
    songs = [rig.add(f"Nora Shelf {n}", "Nora Vale") for n in range(30)]
    songs += [rig.add(f"Lantern Shelf {n}", "The Lanterns") for n in range(30)]
    songs += [rig.add(f"Harbor Shelf {n}", "Quiet Harbor") for n in range(30)]
    songs += [rig.add(f"Moth Shelf {n}", "Paper Moth") for n in range(30)]
    songs += [rig.add(f"Cedar Shelf {n}", "Cedar Line") for n in range(30)]
    for ref in songs[::2]:
        rig.play(ref, times=1)
    rig.build()
    mix = shelf(rig.get("home"), "made-for-you")[0]["items"]
    fresh = [i for i in mix if i["reason"].startswith(("Because", "New to", "In your library"))]
    assert len(mix) >= 12 and 0.3 <= len(fresh) / len(mix) <= 0.5, (len(fresh), len(mix))
    artists = [named(i)[0] for i in mix]
    assert sum(a == b for a, b in zip(artists, artists[1:], strict=False)) <= 2, "no artist in blocks"


def test_a_song_only_ever_skipped_is_neither_a_favourite_nor_new(rig: Rig) -> None:
    for n in range(4):
        rig.play(rig.add(f"Nora Shelf {n}", "Nora Vale"), times=3)
    skipped = rig.add("Passed Over", "Nora Vale")
    rig.play(skipped, ms=5_000)
    rig.build()
    assert "Passed Over" not in [named(i)[1] for i in songs_of(rig.get("home"))]
    assert "Passed Over" not in [named(i)[1] for i in rig.get("pool")["items"]]


def test_another_persons_listening_changes_nothing_of_mine(rig: Rig) -> None:
    rig.listener("marwa")
    rig.build("marwa")
    mine = rig.get("home")["shelves"]
    cedar = [rig.add(f"Cedar Private {n}", "Cedar Line", source="youtube") for n in range(8)]
    for ref in cedar:
        rig.play(ref, "nina", times=9)
        rig.like(ref, "nina")
    rig.build("marwa")
    again = rig.get("home")["shelves"]
    assert [named(i) for i in songs_of({"shelves": again})] == [named(i) for i in songs_of({"shelves": mine})]
    assert not [i for i in songs_of({"shelves": again}) if named(i)[1].startswith("Cedar Private")]
    assert rig.get("home", "nina")["state"] == "waiting"
    rig.build("nina")
    theirs = songs_of(rig.get("home", "nina"))
    assert theirs and not [i for i in theirs if named(i)[1].startswith("Nora Shelf")], "nor mine of theirs"


def test_a_no_counts_at_once_can_be_undone_and_is_only_that_persons(rig: Rig) -> None:
    rig.listener("marwa")
    rig.listener("nina")
    rig.build("marwa")
    rig.build("nina")
    before = rig.get("home")
    nina_before = rig.get("home", "nina")["shelves"]

    one = named(next(i for i in songs_of(before) if "track" in i and named(i)[0] == "The Lanterns"))
    said = rig.say_no({"kind": "song", "artist": one[0], "title": one[1]})
    assert said.status_code == 200, said.text
    after = rig.get("home")
    assert one not in [named(i) for i in songs_of(after)]
    assert any(named(i)[0] == "The Lanterns" for i in songs_of(after)), "the artist's other songs stay"
    assert one not in [named(i) for i in rig.get("pool")["items"]]
    assert rig.say_no({"kind": "song", "artist": one[0], "title": one[1]}).json()["item"]["id"] == said.json()["item"]["id"]

    blocked = rig.say_no({"kind": "block", "artist": "nora vale"}).json()["item"]
    gone = rig.get("home")
    assert not [i for i in songs_of(gone) if named(i)[0] == "Nora Vale"]
    assert not [i for i in rig.get("pool")["items"] if named(i)[0] == "Nora Vale"]
    assert not [r for r in shelf(gone, "new-releases") if r["album"]["artists"][0]["name"] == "Nora Vale"]
    assert all("Nora Vale" not in m["subtitle"] for m in shelf(gone, "made-for-you"))
    assert rig.get("home", "nina")["shelves"] == nina_before, "nobody else's"
    listed = rig.get("feedback")["items"]
    assert {(i["kind"], i["artist"]) for i in listed} == {("block", "nora vale"), ("song", "The Lanterns")}

    # somebody else cannot take it off my list
    rig.client.delete(f"{V1}/recs/feedback/{blocked['id']}", params=creds("nina"))
    assert len(rig.get("feedback")["items"]) == 2
    for item in listed:
        assert rig.client.delete(f"{V1}/recs/feedback/{item['id']}", params=creds("marwa")).status_code == 200
    assert rig.get("home")["shelves"] == before["shelves"], "undo brings back what was there"


def test_the_next_pass_learns_from_a_block_and_the_radio_leaves_it_out(rig: Rig) -> None:
    songs = rig.listener()
    assert rig.say_no({"kind": "artist", "ref": songs[12]}).json()["item"]["artist"] == "Paper Moth"
    rig.upstream.requests.clear()
    rig.build()
    assert "/artist/4/radio" not in rig.upstream.requests, "an artist they said no to is not asked about"
    assert not [i for i in songs_of(rig.get("home")) if named(i)[0] == "Paper Moth"]

    def radio() -> list[tuple[str, str]]:
        answer = rig.client.get(f"{V1}/recs/radio", params={**creds("marwa"), "seed": songs[1]})
        assert answer.status_code == 200, answer.text
        return [named(i) for i in answer.json()["items"]]

    assert "The Lanterns" in {who for who, _ in radio()}
    rig.say_no({"kind": "block", "artist": "The Lanterns"})
    found = radio()
    assert found and "The Lanterns" not in {who for who, _ in found}
    song = found[0]
    rig.say_no({"kind": "song", "artist": song[0], "title": song[1]})
    assert song not in radio()


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"kind": "like", "artist": "Nora Vale"},
        {"kind": "artist"},
        {"kind": "artist", "artist": "  "},
        {"kind": "artist", "artist": "Unknown Artist"},
        {"kind": "song", "artist": "Nora Vale"},
        {"kind": "block", "ref": 7},
        {"kind": ["song"], "artist": "Nora Vale"},
    ],
)
def test_a_no_that_says_nothing_is_refused(rig: Rig, body: dict[str, Any]) -> None:
    assert rig.say_no(body).status_code == 400
    assert rig.get("feedback")["items"] == []


def test_with_the_catalogue_off_nothing_is_asked_and_there_are_still_shelves(tmp_path: Path, verifier: FakeVerifier) -> None:
    for rig in make(tmp_path, verifier, catalogue=False):
        rig.listener()
        old = [rig.add(f"Long Ago {n}", "Paper Moth") for n in range(4)]
        for ref in old:
            rig.play(ref, times=4, ago_days=200)
        rig.build()
        body = rig.get("home")
        assert rig.upstream.requests == []
        assert body["state"] == "ready" and body["madeFrom"] == "library"
        ids = {s["id"] for s in body["shelves"]}
        assert {"made-for-you", "rediscover"} <= ids, ids
        assert all("ref" in i for i in songs_of(body))
        assert {i["ref"]["id"] for i in shelf(body, "rediscover")} <= set(old)


def test_with_youtube_off_only_songs_the_server_has_are_offered(tmp_path: Path, verifier: FakeVerifier) -> None:
    for rig in make(tmp_path, verifier, youtube=False):
        rig.listener()
        lantern = [rig.add(f"Lantern Shelf {n}", "The Lanterns") for n in range(5)]
        streamed = rig.add("Only Streamed", "Nora Vale", kept=False)
        rig.play(streamed, times=5)
        rig.build()
        body = rig.get("home")
        everything = songs_of(body)
        assert everything and all("ref" in i and i["ref"]["file"] for i in everything)
        assert streamed not in {i["ref"]["id"] for i in everything}
        assert {i["ref"]["id"] for i in everything} & set(lantern), "the catalogue still says who is alike"
        assert shelf(body, "new-releases") == []


def test_when_the_catalogue_cannot_be_asked_the_shelves_are_kept(rig: Rig) -> None:
    rig.listener()
    rig.build()
    before = rig.get("home")
    rig.upstream.down = True
    rig.services.catalogue.cache = None  # or what was asked before would still answer
    rig.ahead = 21 * HOUR
    person = rig.person()
    assert rig.worker.due() == person
    rig.upstream.requests.clear()
    rig.build()
    assert len(rig.upstream.requests) == 1, "after the first no, nothing more is asked"
    after = rig.get("home")
    assert after["shelves"] == before["shelves"] and after["builtAt"] == before["builtAt"]
    assert rig.worker.due() is None, "and not again at once"
    rig.ahead += HOUR + 1000
    assert rig.worker.due() == person


def test_a_first_pass_without_the_catalogue_gives_what_the_library_can_and_comes_back(rig: Rig) -> None:
    rig.listener()
    rig.upstream.down = True
    rig.build()
    body = rig.get("home")
    assert body["state"] == "ready" and body["madeFrom"] == "library" and songs_of(body)
    assert rig.worker.due() is None
    rig.ahead = HOUR + 1000
    assert rig.worker.due() == rig.person()


def built(rig: Rig, person: str) -> bool:
    with rig.db.read() as conn:
        found = conn.execute("SELECT body FROM rec_build WHERE person = ?", (person,)).fetchone()
    return found is not None and found["body"] is not None


def soon(what: Callable[[], bool], seconds: float = 20.0) -> bool:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if what():
            return True
        time.sleep(0.02)
    return what()


def test_the_pass_runs_by_itself_and_a_first_look_wakes_it(rig: Rig) -> None:
    rig.listener("marwa")
    me = rig.person("marwa")
    worker = SuggestionWorker(rig.db, rig.services.catalogue, youtube=True, pause_s=0.0, first_s=0.01, gap_s=0.01, idle_s=600.0)
    worker.start()
    try:
        assert soon(lambda: built(rig, me)), "nobody called make()"
        time.sleep(0.2)  # nobody is due: it sleeps for ten minutes now
        other = rig.person("nina")
        worker.wake()
        assert soon(lambda: built(rig, other))
    finally:
        worker.stop()


def test_a_stop_in_the_middle_of_a_pass_is_quick_and_saves_nothing(rig: Rig) -> None:
    rig.listener()
    person = rig.person()
    worker = SuggestionWorker(rig.db, rig.services.catalogue, youtube=True, pause_s=600.0, first_s=0.01)
    worker.start()
    assert soon(lambda: bool(rig.upstream.requests)), "the pass has begun and is pausing after its first request"
    began = time.monotonic()
    worker.stop(timeout=10.0)
    assert time.monotonic() - began < 3.0
    assert not built(rig, person)


def test_a_song_the_catalogue_calls_explicit_is_out_also_as_the_servers_unmarked_copy(rig: Rig) -> None:
    def with_a_rough_one(who: int) -> list[dict[str, Any]]:
        rows = radio_of(who)
        return [row(901, 1, "Rough Cut", explicit=True), *rows] if who == 1 else rows

    rig.upstream.radio = with_a_rough_one
    for n in range(3):
        rig.play(rig.add(f"Nora Shelf {n}", "Nora Vale"), times=3)
    rig.play(rig.add("Rough Cut", "Nora Vale"), times=9)  # the server's copy is not marked
    rig.build()

    def shown() -> set[str]:
        return {named(i)[1] for i in [*songs_of(rig.get("home")), *rig.get("pool")["items"]]}

    assert "Rough Cut" in shown()
    assert rig.client.patch(f"{V1}/me", params=creds("marwa"), json={"explicitOk": False}).status_code == 200
    assert "Rough Cut" not in shown(), "at once, from the stored shelves"
    rig.build()
    assert "Rough Cut" not in shown(), "and by the next pass"


def test_a_block_holds_whatever_the_stored_key_says(rig: Rig) -> None:
    rig.listener()
    rig.build()
    rig.say_no({"kind": "block", "artist": "Nora Vale"})
    one = named(next(i for i in songs_of(rig.get("home")) if "track" in i))
    rig.say_no({"kind": "song", "artist": one[0], "title": one[1]})
    with rig.db.tx() as conn:
        conn.execute("UPDATE rec_hidden SET key = 'folded another way ' || id")
    body = rig.get("home")
    assert not [i for i in songs_of(body) if named(i)[0] == "Nora Vale"]
    assert one not in [named(i) for i in songs_of(body)]


def test_a_followed_artist_counts_by_the_name_that_goes_with_its_id(rig: Rig) -> None:
    for n in range(3):
        rig.play(rig.add(f"Nora Shelf {n}", "Nora Vale"), times=3)
    person = rig.person()
    with rig.db.tx() as conn:
        # as the music server's stars come over: its own artist id, which the artist photos give a name
        conn.execute(
            "INSERT INTO library_item (person, kind, target, at) VALUES (?, 'follow_artist', 'nd-artist-7', ?)",
            (person, int(time.time() * 1000)),
        )
        conn.execute(
            "INSERT INTO artist_photo (artist_id, name, state, rules, tried_at)"
            " VALUES ('nd-artist-7', 'Cedar Line', 'none', 't', 1)"
        )
    rig.build()
    assert "/artist/5/radio" in rig.upstream.requests
    assert "Cedar Line" in {r["album"]["artists"][0]["name"] for r in shelf(rig.get("home"), "new-releases")}


def test_who_is_due_for_a_new_pass(rig: Rig) -> None:
    songs = rig.listener()
    person = rig.person()
    assert rig.worker.due() == person, "one with no shelves yet"
    rig.build()
    assert rig.worker.due() is None
    rig.ahead = 2 * HOUR
    assert rig.worker.due() is None
    rig.play(songs[10], times=20)
    assert rig.worker.due() == person, "twenty new plays"
    rig.build()
    rig.ahead += 20 * HOUR
    assert rig.worker.due() == person, "a day old, also after a night switched off"
    with rig.db.tx() as conn:
        conn.execute("UPDATE person SET locked = 1 WHERE id = ?", (person,))
    assert rig.worker.due() is None


def test_the_pass_waits_behind_everybody_at_the_catalogue(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[str] = []
    real = DeezerClient.get

    def get(self: DeezerClient, path: str, params: Any = None, **kwargs: Any) -> Any:
        asked.append(kwargs.get("priority", "interactive"))
        return real(self, path, params, **kwargs)

    monkeypatch.setattr(DeezerClient, "get", get)
    rig.listener()
    rig.build()
    assert asked and set(asked) == {"background"}


def test_explicit_songs_and_songs_gone_since_the_pass_are_left_out(rig: Rig) -> None:
    for n in range(3):
        rig.play(rig.add(f"Nora Shelf {n}", "Nora Vale"), times=3)
    rough = rig.add("Rough Cut", "Nora Vale", explicit=True)
    rig.play(rough, times=9)
    rig.build()
    assert rough in {i["ref"]["id"] for i in songs_of(rig.get("home")) if "ref" in i}
    assert rig.client.patch(f"{V1}/me", params=creds("marwa"), json={"explicitOk": False}).status_code == 200
    assert rough not in {i["ref"]["id"] for i in songs_of(rig.get("home")) if "ref" in i}

    # a song merged into another since the pass is the survivor; one that is gone is not there
    shown = [i["ref"]["id"] for i in songs_of(rig.get("home")) if "ref" in i]
    merged, gone = shown[0], shown[1]
    survivor = rig.add("Kept Copy", "Nora Vale")
    with rig.db.tx() as conn:
        body = conn.execute("SELECT body FROM rec_build").fetchone()["body"]
        body = body.replace(gone, "sr_00000000000000000000000000")
        conn.execute("UPDATE rec_build SET body = ?", (body,))
        conn.execute("INSERT INTO ref_merge (old_id, into_id, at) VALUES (?, ?, 1)", (merged, survivor))
    now = [i["ref"]["id"] for i in songs_of(rig.get("home")) if "ref" in i]
    assert survivor in now and merged not in now and gone not in now


def test_a_person_with_nothing_yet_is_offered_the_servers_own_music_and_nothing_private(rig: Rig) -> None:
    for n in range(6):
        rig.add(f"House Record {n}", ARTISTS[1 + n % 5])
    private = rig.add("Somebody Elses Find", "Cedar Line", source="youtube")
    rig.build()
    body = rig.get("home")
    assert body["state"] == "new" and body["message"].startswith("Play or like")
    start = shelf(body, "start")
    assert start and private not in {i["ref"]["id"] for i in start}
    assert rig.upstream.requests == []


def test_switched_off_there_are_no_shelves_and_a_block_still_works(tmp_path: Path, verifier: FakeVerifier) -> None:
    for rig in make(tmp_path, verifier, recommendations=False):
        assert rig.worker is None
        features = rig.client.get(f"{V1}/info").json()["features"]
        assert "recs" not in features
        answer = rig.client.get(f"{V1}/recs/home", params=creds("marwa"))
        assert answer.status_code == 404 and answer.json()["error"]["details"]["reason"] == "recs_off"
        assert rig.say_no({"kind": "block", "artist": "Nora Vale"}).status_code == 200


def test_the_feature_is_listed_with_or_without_the_catalogue(tmp_path: Path, verifier: FakeVerifier) -> None:
    for number, on in enumerate((True, False)):
        for rig in make(tmp_path / str(number), verifier, catalogue=on):
            assert "recs" in rig.client.get(f"{V1}/info").json()["features"]


def test_the_suggestions_need_a_sign_in(rig: Rig) -> None:
    for path in ("home", "pool", "feedback"):
        assert rig.client.get(f"{V1}/recs/{path}").status_code == 401
    assert rig.client.post(f"{V1}/recs/feedback", json={"kind": "artist", "artist": "Nora Vale"}).status_code == 401


def test_a_removed_person_leaves_nothing_behind(rig: Rig) -> None:
    rig.listener()
    rig.build()
    rig.say_no({"kind": "block", "artist": "Cedar Line"})
    person = rig.person()
    with rig.db.tx() as conn:
        conn.execute("DELETE FROM person WHERE id = ?", (person,))
    assert _count(rig, "rec_build") == 0 and _count(rig, "rec_hidden") == 0
    rig.worker.make(person)  # a pass that was under way when they were removed
    assert _count(rig, "rec_build") == 0


def test_the_stored_shelves_hold_no_name_of_another_person(rig: Rig) -> None:
    rig.listener()
    rig.build()
    with rig.db.read() as conn:
        stored = json.loads(conn.execute("SELECT body FROM rec_build").fetchone()["body"])
    assert "nina" not in json.dumps(stored)


# ------------------------------------------------------------------------------------------- what a second check found


def said_on(body: dict[str, Any], pool: list[dict[str, Any]]) -> str:
    """Every word of a title or a reason the person can read."""
    words = [s["title"] for s in body["shelves"]] + [i["reason"] for i in [*songs_of(body), *pool]]
    words += [r["reason"] for r in shelf(body, "new-releases")]
    words += [m[k] for m in shelf(body, "made-for-you") for k in ("title", "subtitle")]
    return " | ".join(words)


def test_a_blocked_artist_is_out_also_under_the_combined_credit_their_songs_came_in_with(rig: Rig) -> None:
    """The catalogue knows the first name of "Nora Vale & Harbor", and what it released is labelled with the whole credit."""
    for n in range(6):
        rig.play(rig.add(f"Duet Shelf {n}", "Nora Vale & Harbor"), times=3)
    rig.build()
    before = rig.get("home")
    assert [r["album"]["artists"][0]["name"] for r in shelf(before, "new-releases")] == ["Nora Vale & Harbor"]
    assert "Because you play Nora Vale & Harbor" in said_on(before, rig.get("pool")["items"])

    assert rig.say_no({"kind": "block", "artist": "Nora Vale"}).status_code == 200
    after = rig.get("home")
    assert shelf(after, "new-releases") == []
    assert "Because you play Nora Vale" not in said_on(after, rig.get("pool")["items"])
    # the songs the person has under the combined credit stay: one name is never cut up
    assert any(named(i)[1].startswith("Duet Shelf") for i in songs_of(after))


@pytest.mark.parametrize("kind", ["block", "artist"])
def test_after_a_no_to_an_artist_nothing_says_it_was_chosen_because_of_them(rig: Rig, kind: str) -> None:
    rig.listener()
    rig.build()
    before = rig.get("home")
    assert "Because you play Nora Vale" in said_on(before, rig.get("pool")["items"])

    said = rig.say_no({"kind": kind, "artist": "Nora Vale"}).json()["item"]
    after = rig.get("home")
    assert "Nora Vale" not in said_on(after, rig.get("pool")["items"])
    assert songs_of(after), "what was chosen for other reasons stays"
    rig.client.delete(f"{V1}/recs/feedback/{said['id']}", params=creds("marwa"))
    assert rig.get("home")["shelves"] == before["shelves"]


def test_not_for_me_works_on_a_song_whose_artist_is_not_known_and_hides_that_song_only(rig: Rig) -> None:
    rig.listener()
    # songs nobody names: two were played and then left alone for months, and a third has the first one's title
    one, two = rig.add("Track 01", "Unknown Artist"), rig.add("Track 02", "Unknown Artist")
    twin = rig.add("Track 01", "Unknown Artist")
    assert twin != one
    for ref in (one, two):
        rig.play(ref, times=3, ago_days=200)
    rig.build()

    def offered() -> list[str]:
        return sorted(i["ref"]["id"] for i in shelf(rig.get("home"), "rediscover"))

    assert offered() == sorted([one, two]), "they are offered"
    said = rig.say_no({"kind": "song", "ref": one})
    assert said.status_code == 200, said.text
    assert offered() == [two]
    with rig.db.read() as conn:
        hidden = rec_feedback.hidden_for(conn, rig.person())
        assert not hidden.song(["Unknown Artist"], "Track 01", twin), "another song with the same title stays"
    assert rig.say_no({"kind": "song", "ref": one}).json()["item"]["id"] == said.json()["item"]["id"]
    # the song it was is merged into another one: the no goes with it
    merged = rig.add("Track 03", "Unknown Artist")
    with rig.db.tx() as conn:
        conn.execute("INSERT INTO ref_merge (old_id, into_id, at) VALUES (?, ?, 1)", (one, merged))
    with rig.db.read() as conn:
        assert rec_feedback.hidden_for(conn, rig.person()).song(["Unknown Artist"], "Track 03", merged)
    # nobody can be hidden by the name that says "nobody", and a name and a title do not say which song is meant
    for body in (
        {"kind": "artist", "ref": two},
        {"kind": "block", "ref": two},
        {"kind": "song", "artist": "Unknown Artist", "title": "Track 01"},
    ):
        assert rig.say_no(body).status_code == 400, body
    rig.client.delete(f"{V1}/recs/feedback/{said.json()['item']['id']}", params=creds("marwa"))
    with rig.db.read() as conn:
        assert not rec_feedback.hidden_for(conn, rig.person()).song(["Unknown Artist"], "Track 03", merged)


def test_a_block_covers_a_song_that_credits_the_artist_among_others(rig: Rig) -> None:
    """Credits the server holds as separate names are matched one by one. A single name with a comma or an "&" in it stays one name."""
    rig.listener()
    shared = rig.add("Shared Night", "Paper Moth")
    band = rig.add("Band Night", "Paper Moth")
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET artists = ? WHERE id = ?", (json.dumps(["Paper Moth", "Cedar Line"]), shared))
        conn.execute("UPDATE song_ref SET artists = ? WHERE id = ?", (json.dumps(["Harbor, Line & Sons"]), band))
    with rig.db.read() as conn:
        hidden = rec_feedback.Hidden(artists={"cedar line", "harbor"})
        assert hidden.song(refs.get_ref(conn, shared)["artists"], "Shared Night")
        assert not hidden.song(refs.get_ref(conn, band)["artists"], "Band Night"), "a name is never cut up"

    # the catalogue's best-known songs of an artist name everybody on each song
    featured = row(470, 4, "Moth Featuring")
    featured["contributors"] = [{"id": 4, "name": "Paper Moth"}, {"id": 5, "name": "Cedar Line"}]
    rig.upstream.best[4] = [featured]
    rig.build()

    def titles() -> set[str]:
        return {named(i)[1] for i in [*songs_of(rig.get("home")), *rig.get("pool")["items"]]}

    assert "Moth Featuring" in titles()
    rig.say_no({"kind": "block", "artist": "Cedar Line"})
    assert "Moth Featuring" not in titles()
    assert all(
        "contributors" not in i["track"] and "credits" not in i["track"] for i in songs_of(rig.get("home")) if "track" in i
    )
    rig.build()
    assert "Moth Featuring" not in titles()


def test_a_long_sitting_costs_memory_by_the_play_not_by_the_pair_of_artists(rig: Rig) -> None:
    """1,500 artists heard in one sitting are over a million pairs, and a big history has many such sittings."""
    person = rig.person()
    now = int(time.time() * 1000)
    with rig.db.tx() as conn:
        for n in range(1500):
            ref = str(
                refs.resolve(conn, {"title": f"Song {n}", "artists": [f"Invented Artist {n}"], "durationMs": 200_000})["id"]
            )
            conn.execute(
                "INSERT INTO play_event (id, person, ref, at, ms_played, context) VALUES (?,?,?,?,200000,NULL)",
                (f"long{n}", person, ref, now - 1500 * 1000 + n * 1000),
            )
    with rig.db.read() as conn:
        tracemalloc.start()
        try:
            mine = taste.profile(conn, person, now, rec_feedback.Hidden())
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
    assert len(mine.artists) == 1500
    assert peak < 20_000_000, f"{peak / 1_000_000:.0f} MB"


def test_artists_heard_in_one_sitting_more_than_once_share_a_mix(tmp_path: Path, verifier: FakeVerifier) -> None:
    for rig in make(tmp_path, verifier, catalogue=False):
        songs = {who: [rig.add(f"{who} Shelf {n}", who) for n in range(14)] for who in ("Nora Vale", "Paper Moth", "Cedar Line")}
        for ago in (10, 5):  # two evenings with the first two
            for ref in [*songs["Nora Vale"][:6], *songs["Paper Moth"][:6]]:
                rig.play(ref, ago_days=ago)
        for ref in songs["Cedar Line"][:6]:
            rig.play(ref, ago_days=2)
        rig.build()
        subtitles = [m["subtitle"] for m in shelf(rig.get("home"), "made-for-you")]
        assert any("Nora Vale" in s and "Paper Moth" in s for s in subtitles), subtitles
        assert not any("Cedar Line" in s and ("Nora Vale" in s or "Paper Moth" in s) for s in subtitles), subtitles
