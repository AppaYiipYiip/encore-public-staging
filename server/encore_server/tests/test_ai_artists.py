"""Artists reported as AI (docs/17 "Reported as AI"): invented artists and catalogue answers, and an invented list.

What these hold: the flag is by the catalogue's artist NUMBER (a namesake is never marked), nothing is said where there is no report, the person's own
answer beats the owner's and the owner's beats the list, "No AI music" takes the reported artists out of radio, mixes and the pool the moment it is
read and gives them back when it is switched off, and the list the server ships is in the package and holds numbers, links and dates only.
"""

from __future__ import annotations

import fnmatch
import json
import re
import tomllib
import wave
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from encore_server import ai_artists
from encore_server.ai_artists import Listed, Report, SongArtistWorker
from tests.conftest import FakeVerifier, creds
from tests.test_recs_home import V1, Rig, day, make, named, radio_of, row, said_on, shelf, songs_of

LINK = "https://www.youtube.com/watch?v=aaaaaaaaaaa"
#: The Lanterns of the catalogue (2) are on the list. Number 9 is somebody else of the very same name.
REPORTED, NAMESAKE = "2", "9"
FLAG = {"source": "list", "evidence": LINK, "date": "2026-01-01"}


def a_list(*ids: str, version: int = 1) -> Listed:
    return Listed(version, "2026-01-01", "Invented list, CC BY 4.0", {i: Report("list", LINK, "2026-01-01") for i in ids})


@pytest.fixture(autouse=True)
def reported(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_artists, "listed", lambda: a_list(REPORTED))


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[Rig]:
    yield from make(tmp_path, verifier)


def namesake_track(ident: int, title: str) -> dict[str, Any]:
    return {**row(ident, 2, title), "artist": {"id": int(NAMESAKE), "name": "The Lanterns"}}


def switch(rig: Rig, on: bool, user: str = "marwa") -> None:
    answer = rig.client.patch(f"{V1}/me", params=creds(user), json={"noAiMusic": on})
    assert answer.status_code == 200 and answer.json()["noAiMusic"] is on, answer.text


def get(rig: Rig, path: str, user: str = "marwa", **params: Any) -> dict[str, Any]:
    answer = rig.client.get(f"{V1}/{path}", params={**creds(user), **params})
    assert answer.status_code == 200, answer.text
    return answer.json()  # type: ignore[no-any-return]


def say(rig: Rig, artist: str, verdict: str, user: str = "marwa", scope: str = "me") -> int:
    body = {"verdict": verdict, "scope": scope, "name": "shown only"}
    return rig.client.put(f"{V1}/ai/artists/{artist}", params=creds(user), json=body).status_code


def by(item: dict[str, Any]) -> str:
    """The catalogue number of the first artist of a catalogue song; "" for a song the server holds."""
    return str(item["track"]["artists"][0]["id"]) if "track" in item else ""


def with_namesake_on_the_radio(rig: Rig) -> None:
    """Each of The Lanterns' songs on a radio is followed by one of their namesake's (shelves count "few of one artist" by name)."""

    def radio(who: int) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for one in radio_of(who):
            out.append(one)
            if str(one["artist"]["id"]) == REPORTED:
                out.append(namesake_track(one["id"] + 700, f"Namesake {one['title']}"))
        return out

    rig.upstream.radio = radio


def search_answers(rig: Rig) -> None:
    album = {"id": 20, "title": "Glass", "artist": {"id": 2, "name": "The Lanterns"}}
    other = {"id": 90, "title": "Wood", "artist": {"id": 9, "name": "The Lanterns"}}
    rig.upstream.extra.update(
        {
            "/search/artist": {
                "data": [
                    {"id": 2, "name": "The Lanterns", "nb_fan": 100, "nb_album": 1},
                    {"id": 9, "name": "The Lanterns", "nb_fan": 5, "nb_album": 1},
                ]
            },
            "/search/track": {"data": [row(200, 2, "Glass Song"), namesake_track(900, "Wood Song")]},
            "/search/album": {"data": [album, other]},
            "/album/20": album,
            "/album/20/tracks": {"data": [row(200, 2, "Glass Song")]},
        }
    )


# ------------------------------------------------------------------------------------------------ the flag


def test_a_reported_artist_is_flagged_wherever_the_catalogue_names_them_and_a_namesake_never(rig: Rig) -> None:
    search_answers(rig)
    found = get(rig, "catalogue/search", q="lanterns")
    for kind in ("artists", "albums", "tracks"):
        flagged, other = found[kind]
        assert flagged["ai"] == FLAG, kind
        assert "ai" not in other, f"{kind}: no report means no key, and never `false`"
    assert "ai" not in found["tracks"][0]["description"], "what the app sends back is not marked"
    assert "ai" not in found, "the answer holds a list of artists; it is not a song of theirs"
    rig.upstream.extra.update(
        {
            "/chart/132/artists": rig.upstream.extra["/search/artist"],
            "/chart/132/tracks": rig.upstream.extra["/search/track"],
            "/chart/132/albums": rig.upstream.extra["/search/album"],
        }
    )
    genre = get(rig, "catalogue/genres/132")
    assert "ai" not in genre and [genre[kind][0]["ai"] for kind in ("artists", "albums", "tracks")] == [FLAG] * 3

    page = get(rig, "catalogue/artists/2", parts="popular,releases")
    assert page["artist"]["ai"] == FLAG and all(t["ai"] == FLAG for t in page["popular"])
    assert page["releases"] and all(a["ai"] == FLAG for a in page["releases"])
    album = get(rig, "catalogue/albums/20")
    assert album["album"]["ai"] == FLAG and album["tracks"][0]["ai"] == FLAG
    # the switch does not take anything out of search or of an artist's page: the app folds it
    switch(rig, True)
    assert get(rig, "catalogue/search", q="lanterns") | {"serverTime": 0} == found | {"serverTime": 0}
    assert get(rig, "catalogue/artists/2", parts="popular")["popular"]


def test_with_no_ai_music_on_radio_mixes_and_pool_leave_the_reported_artist_out_and_keep_the_namesake(rig: Rig) -> None:
    with_namesake_on_the_radio(rig)
    songs = rig.listener()
    rig.build()

    def seen() -> dict[str, set[str]]:
        radio = get(rig, "recs/radio", seed=songs[1])["items"]
        return {
            "home": {by(i) for i in songs_of(rig.get("home"))},
            "pool": {by(i) for i in rig.get("pool")["items"]},
            "radio": {by(i) for i in radio},
        }

    before = seen()
    for where, ids in before.items():
        assert {REPORTED, NAMESAKE} <= ids, (where, ids)
    home = rig.get("home")
    assert any((i.get("track") or i["ref"]).get("ai") == FLAG for i in songs_of(home)), "flagged on the song, with the switch off"

    switch(rig, True)
    for where, ids in seen().items():
        assert REPORTED not in ids and NAMESAKE in ids, (where, ids)
    assert not [i for i in songs_of(rig.get("home")) if "ai" in (i.get("track") or i["ref"])]
    switch(rig, False)
    assert seen()["home"] == before["home"] and seen()["pool"] == before["pool"], "it is applied when read"

    # the next pass, made with the switch on, gives them back too when it is switched off
    switch(rig, True)
    rig.build()
    switch(rig, False)
    assert REPORTED in {by(i) for i in songs_of(rig.get("home"))}


def held(rig: Rig, title: str, song_number: int, artist_number: str) -> str:
    """A song this server has, with the catalogue's SONG number; the catalogue says whose it is."""
    ref = rig.add(title, "The Lanterns")
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET deezer_id = ? WHERE id = ?", (str(song_number), ref))
    give_file(rig, ref)
    rig.upstream.extra[f"/track/{song_number}"] = catalogue_song(song_number, title, artist_number)
    return ref


def give_file(rig: Rig, ref: str, seconds: int = 200) -> None:
    """The server's own copy of a song: a real (silent) sound file in the music folder, at a checked place."""
    folder = Path(rig.services.settings.music_dir)
    folder.mkdir(parents=True, exist_ok=True)
    with wave.open(str(folder / f"{ref}.wav"), "wb") as sound:
        sound.setnchannels(1)
        sound.setsampwidth(1)
        sound.setframerate(100)
        sound.writeframes(b"\x80" * (seconds * 100))
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_file SET path = ?, path_real = 1 WHERE ref = ?", (f"{ref}.wav", ref))
        if not conn.execute("SELECT 1 FROM song_file WHERE ref = ?", (ref,)).fetchone():
            conn.execute(
                "INSERT INTO song_file (id, ref, path, path_real, source, preferred, added_at) VALUES (?, ?, ?, 1, 'library', 1, 1)",
                (f"sf_{ref}", ref, f"{ref}.wav"),
            )


def catalogue_song(number: int, title: str, artist_number: str = REPORTED, *, seconds: int = 200) -> dict[str, Any]:
    return {"id": number, "title": title, "duration": seconds, "artist": {"id": int(artist_number), "name": "The Lanterns"}}


def worker(rig: Rig) -> SongArtistWorker:
    return SongArtistWorker(rig.db, rig.services.catalogue, Path(rig.services.settings.music_dir), pause_s=0.0)


def ids_of(items: list[dict[str, Any]]) -> set[str]:
    return {i["ref"]["id"] for i in items if "ref" in i}


def test_a_held_song_of_a_reported_artist_is_marked_and_leaves_the_shelves_with_the_switch(rig: Rig) -> None:
    rig.listener()
    theirs = [held(rig, f"Lantern Held {n}", 2000 + n, REPORTED) for n in range(2)]
    other = held(rig, "Other Lantern", 9000, NAMESAKE)
    for ref in (*theirs, other):
        rig.play(ref, times=3, ago_days=200)  # for Rediscover
    rig.build()
    assert "ai" not in get(rig, f"refs/{theirs[0]}"), "not known yet: nothing is said"

    assert worker(rig).run_once() is False
    assert get(rig, f"refs/{theirs[0]}")["ai"] == FLAG
    assert "ai" not in get(rig, f"refs/{other}")
    looked = rig.client.post(f"{V1}/refs/lookup", params=creds("marwa"), json={"ids": [theirs[0], other]}).json()["items"]
    assert [i.get("ai") for i in looked] == [FLAG, None]

    offered = ids_of(songs_of(rig.get("home")))
    assert {*theirs, other} <= offered
    switch(rig, True)
    left = ids_of(songs_of(rig.get("home")))
    assert not left & set(theirs) and other in left
    switch(rig, False)
    assert ids_of(songs_of(rig.get("home"))) == offered

    files = get(rig, "library/files")
    marked = {r["id"]: r.get("ai") for r in files["refs"]}
    assert marked[theirs[0]] == FLAG
    assert marked[other] is None


def test_a_label_that_changes_reaches_the_files_feed_again(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    rig.listener()
    theirs = held(rig, "Lantern Held", 2000, REPORTED)
    worker(rig).run_once()

    def since(cursor: str) -> list[tuple[str, Any]]:
        return [(r["id"], r.get("ai")) for r in get(rig, "library/files", since=cursor)["refs"]]

    cursor = get(rig, "library/files")["cursor"]
    assert since(cursor) == []
    answer = rig.client.put(f"{V1}/ai/artists/{REPORTED}", params=creds("marwa"), json={"verdict": "not_ai"})
    assert answer.status_code == 200, answer.text
    assert since(cursor) == [(theirs, None)], "a phone must hear that the label went"

    assert rig.client.delete(f"{V1}/ai/artists/{REPORTED}", params=creds("marwa")).status_code == 200
    cursor = get(rig, "library/files")["cursor"]
    monkeypatch.setattr(ai_artists, "listed", lambda: a_list(version=2))  # the next server drops the artist
    with rig.db.tx() as conn:
        ai_artists.announce_list(conn)
    assert since(cursor) == [(theirs, None)]


def test_what_was_chosen_because_of_a_reported_artist_goes_with_them(rig: Rig) -> None:
    rig.listener()
    theirs = [held(rig, f"Lantern Held {n}", 2000 + n, REPORTED) for n in range(6)]
    for ref in theirs:
        rig.play(ref, times=6, ago_days=0.5)
    worker(rig).run_once()
    rig.build()
    before = rig.get("home")
    assert "Because you play The Lanterns" in said_on(before, rig.get("pool")["items"])
    switch(rig, True)
    assert "The Lanterns" not in said_on(rig.get("home"), rig.get("pool")["items"])
    assert songs_of(rig.get("home"))


def test_new_releases_and_a_song_that_names_them_among_others_go_too(rig: Rig) -> None:
    featured = row(470, 4, "Moth Featuring")
    featured["contributors"] = [{"id": 4, "name": "Paper Moth"}, {"id": int(REPORTED), "name": "The Lanterns"}]
    rig.upstream.best[4] = [featured]
    rig.listener()
    for n in range(6):
        rig.play(held(rig, f"Lantern Held {n}", 2000 + n, REPORTED), times=4)
    worker(rig).run_once()
    rig.build()

    def releases() -> set[str]:
        return {r["album"]["artists"][0]["id"] for r in shelf(rig.get("home"), "new-releases")}

    def titles() -> set[str]:
        return {named(i)[1] for i in [*songs_of(rig.get("home")), *rig.get("pool")["items"]]}

    assert REPORTED in releases() and "Moth Featuring" in titles()
    switch(rig, True)
    assert REPORTED not in releases() and releases() and "Moth Featuring" not in titles()
    assert all("creditIds" not in i["track"] for i in songs_of(rig.get("home")) if "track" in i)


def test_a_song_number_a_phone_names_marks_nothing_unless_the_catalogue_song_is_that_song(rig: Rig) -> None:
    """A phone names a song's catalogue number itself, and it is put on a held song by its name: a member could put a reported artist's number on a
    real person's song, for everybody."""
    claims = {
        # number: (the held song's title, artist and length; the catalogue's title for that number)
        2100: ("Real Song", "Real Singer", 200_000, "Real Song"),
        2101: ("Another Title", "The Lanterns", 200_000, "Glass"),
        2102: ("Long One", "The Lanterns", 260_000, "Long One"),
        2103: ("No Length", "The Lanterns", None, "No Length"),
        2104: ("Truly Theirs", "The Lanterns", 201_000, "Truly Theirs"),
    }
    sent = []
    for number, (title, artist, length, theirs) in claims.items():
        rig.upstream.extra[f"/track/{number}"] = catalogue_song(number, theirs)
        sent.append({"title": title, "artists": [artist], "deezerId": str(number), **({"durationMs": length} if length else {})})
    made = rig.client.post(f"{V1}/refs/resolve", params=creds("nina"), json={"songs": sent}).json()["items"]
    for ref in made:
        if ref["title"] != "No Length":  # that one the server has no file of
            give_file(rig, ref["id"], seconds=claims[int(ref["deezerId"])][2] // 1000)
    worker(rig).run_once()
    seen = rig.client.post(f"{V1}/refs/lookup", params=creds("marwa"), json={"ids": [r["id"] for r in made]}).json()["items"]
    assert {r["title"]: r.get("ai") for r in seen} == {
        "Real Song": None,
        "Another Title": None,
        "Long One": None,
        "No Length": None,
        "Truly Theirs": FLAG,
    }


def test_a_length_a_phone_gave_is_no_evidence(rig: Rig) -> None:
    """A held song with no length takes one, and a song number, from a namesake's description: the check must not compare the catalogue with itself."""
    real = rig.add("Glass", "The Lanterns")
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET duration_ms = NULL WHERE id = ?", (real,))
    give_file(rig, real, seconds=260)
    rig.upstream.extra["/track/2100"] = catalogue_song(2100, "Glass")
    theirs = {"title": "Glass", "artists": ["The Lanterns"], "durationMs": 200_000, "deezerId": "2100"}
    for _ in range(2):
        made = rig.client.post(f"{V1}/refs/resolve", params=creds("nina"), json={"songs": [theirs]}).json()["items"]
        assert made[0]["id"] == real and made[0]["durationMs"] == 200_000, "the description is taken, as it is for any song"
    worker(rig).run_once()
    assert "ai" not in get(rig, f"refs/{real}")


# ------------------------------------------------------------------------------------------------ who wins, and whose business it is


def flags(rig: Rig, user: str) -> dict[str, str]:
    search_answers(rig)
    return {a["id"]: a["ai"]["source"] for a in get(rig, "catalogue/search", user, q="lanterns")["artists"] if "ai" in a}


def test_the_persons_answer_beats_the_owners_and_the_owners_beats_the_list(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    assert flags(rig, "marwa") == flags(rig, "nina") == {REPORTED: "list"}

    assert say(rig, REPORTED, "not_ai", "nina") == 200
    assert flags(rig, "nina") == {} and flags(rig, "marwa") == {REPORTED: "list"}

    assert say(rig, NAMESAKE, "ai", "nina", scope="server") == 403, "only the owner answers for everybody"
    assert say(rig, NAMESAKE, "ai", scope="server") == 200
    assert flags(rig, "nina") == {NAMESAKE: "server"}
    assert say(rig, NAMESAKE, "not_ai", "nina") == 200
    assert flags(rig, "nina") == {} and flags(rig, "marwa") == {REPORTED: "list", NAMESAKE: "server"}

    assert say(rig, REPORTED, "not_ai", scope="server") == 200
    assert say(rig, REPORTED, "not_ai", scope="server") == 200, "said twice is said once"
    # a newer list does not undo anybody's "not AI"
    monkeypatch.setattr(ai_artists, "listed", lambda: a_list(REPORTED, version=2))
    assert REPORTED not in flags(rig, "marwa")
    assert say(rig, REPORTED, "ai") == 200
    assert flags(rig, "marwa")[REPORTED] == "you"

    mine = get(rig, "ai/artists", "nina")
    assert mine["noAiMusic"] is False and mine["credit"].startswith("Invented list")
    assert sorted((i["artistId"], i["scope"], i["verdict"]) for i in mine["items"]) == [
        (REPORTED, "me", "not_ai"),
        (REPORTED, "server", "not_ai"),
        (NAMESAKE, "me", "not_ai"),
        (NAMESAKE, "server", "ai"),
    ], "their own and the server's, never somebody else's"

    assert rig.client.delete(f"{V1}/ai/artists/{REPORTED}", params=creds("nina")).status_code == 200
    assert rig.client.delete(f"{V1}/ai/artists/{REPORTED}", params={**creds("nina"), "scope": "server"}).status_code == 403


def test_one_persons_switch_is_theirs_alone_and_off_to_begin_with(rig: Rig) -> None:
    assert get(rig, "me", "nina")["noAiMusic"] is False
    switch(rig, True, "nina")
    assert get(rig, "me", "marwa")["noAiMusic"] is False
    people = get(rig, "people", "marwa")
    assert "noAiMusic" not in json.dumps(people) and "no_ai" not in json.dumps(people)
    assert rig.client.patch(f"{V1}/me", params=creds("nina"), json={"noAiMusic": "yes"}).status_code == 400


# ------------------------------------------------------------------------------------------------ which artist a held song is by


def test_song_artists_are_asked_once_and_never_while_nobody_is_marked(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    held(rig, "Lantern Held", 2000, REPORTED)
    unknown = rig.add("No Such Song", "The Lanterns")
    give_file(rig, unknown)
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET deezer_id = '4040' WHERE id = ?", (unknown,))
    monkeypatch.setattr(ai_artists, "listed", lambda: a_list())
    worker(rig).run_once()
    assert rig.upstream.requests == []

    monkeypatch.setattr(ai_artists, "listed", lambda: a_list(REPORTED))
    rig.upstream.down = True
    assert worker(rig).run_once() is False
    assert rig.upstream.requests, "it was asked"
    with rig.db.read() as conn:
        assert conn.execute("SELECT COUNT(*) FROM catalogue_song_artist").fetchone()[0] == 0, "could not ask is no answer"


def test_song_artists_are_kept_and_not_asked_again(rig: Rig) -> None:
    held(rig, "Lantern Held", 2000, REPORTED)
    unknown = rig.add("No Such Song", "The Lanterns")
    give_file(rig, unknown)
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET deezer_id = '4040' WHERE id = ?", (unknown,))
    worker(rig).run_once()
    rig.upstream.requests.clear()
    worker(rig).run_once()
    assert rig.upstream.requests == []
    with rig.db.read() as conn:
        rows = dict(conn.execute("SELECT deezer_song_id, deezer_artist_id FROM catalogue_song_artist").fetchall())
    assert rows == {"2000": REPORTED, "4040": ""}


def test_a_song_number_the_catalogue_keeps_refusing_does_not_stop_the_others(rig: Rig) -> None:
    held(rig, "Lantern Held", 2000, REPORTED)
    bad = held(rig, "Bad Number", 7000, REPORTED)
    # an error answer that is no sign the catalogue is unwell: it rests nobody, and it comes every time
    rig.upstream.extra["/track/7000"] = {"error": {"code": 500, "message": "no"}}
    odd = rig.add("Odd Number", "The Lanterns")
    give_file(rig, odd)
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET deezer_id = ?, created_at = created_at + 2000 WHERE id = ?", ("\u0661\u0662", odd))
        conn.execute("UPDATE song_ref SET created_at = created_at + 1000 WHERE id = ?", (bad,))
    asking = worker(rig)

    def known() -> set[str]:
        with rig.db.read() as conn:
            return {r[0] for r in conn.execute("SELECT deezer_song_id FROM catalogue_song_artist WHERE deezer_artist_id != ''")}

    for _ in range(2):
        asking.run_once()
    assert known() == {"2000"}, "the newest song is bad; the older one is still asked about"
    for n in range(4):
        held(rig, f"Later {n}", 3000 + n, REPORTED)
        for _ in range(2):
            asking.run_once()
    assert known() == {"2000", "3000", "3001", "3002", "3003"}
    rig.upstream.requests.clear()
    asking.run_once()
    assert "/track/7000" not in rig.upstream.requests, "it is left alone once it has failed enough while others answered"
    assert not [path for path in rig.upstream.requests if "%" in path or not path.isascii()]


def test_a_number_that_failed_once_is_reached_again_past_one_that_always_fails(rig: Rig) -> None:
    held(rig, "Lantern Held", 2000, REPORTED)
    bad = held(rig, "Bad Number", 7000, REPORTED)
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_ref SET created_at = created_at + 1000 WHERE id = ?", (bad,))  # the newer of the two
    good_answer = rig.upstream.extra["/track/2000"]
    for number in (2000, 7000):
        rig.upstream.extra[f"/track/{number}"] = {"error": {"code": 500, "message": "no"}}
    asking = worker(rig)
    for _ in range(2):
        asking.run_once()  # both have failed now
    rig.upstream.extra["/track/2000"] = good_answer  # and one of them only for a moment
    for _ in range(3):
        asking.run_once()
    with rig.db.read() as conn:
        known = [r[0] for r in conn.execute("SELECT deezer_song_id FROM catalogue_song_artist")]
    assert known == ["2000"]


# ------------------------------------------------------------------------------------------------ the list the server ships


def test_the_shipped_list_holds_numbers_links_and_dates_and_nothing_else() -> None:
    data = json.loads(ai_artists.LIST_FILE.read_text(encoding="utf-8"))
    assert set(data) == {"version", "updated", "credit", "artists"}
    assert "Soul Over AI" in data["credit"] and "https://creativecommons.org/licenses/by/4.0/" in data["credit"]
    ids = [row["deezerId"] for row in data["artists"]]
    assert ids and len(ids) == len(set(ids))
    for one in data["artists"]:
        assert set(one) == {"deezerId", "evidence", "date"}, "no names"
        assert re.fullmatch(r"[0-9]{1,15}", one["deezerId"])
        assert int(one["deezerId"]) >= 270_000_000, (
            "an older page may be an older act's (docs/20 section 9): a person looks first"
        )
        assert re.fullmatch(r"https://www\.youtube\.com/watch\?v=[A-Za-z0-9_-]{11}", one["evidence"])
        assert re.fullmatch(r"\d{4}-\d\d-\d\d", one["date"]) and one["date"] <= day(0)
    assert len(ai_artists.load(ai_artists.LIST_FILE).artists) == len(ids)


def test_the_list_is_part_of_the_installed_package() -> None:
    """A file the worktree has and the package does not would pass every other test and ship a server that labels nothing."""
    root = Path(ai_artists.__file__).parent
    packaged = tomllib.loads((root.parent / "pyproject.toml").read_text(encoding="utf-8"))
    patterns = packaged["tool"]["setuptools"]["package-data"]["encore_server"]
    assert any(fnmatch.fnmatch(ai_artists.LIST_FILE.relative_to(root).as_posix(), pattern) for pattern in patterns)
    assert "ai_artists" in (root.parent / "Dockerfile").read_text(encoding="utf-8"), "the image build checks it"
