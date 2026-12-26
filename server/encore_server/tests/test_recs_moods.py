"""Mood playlists on Home (`GET recs/home` shelf `moods`): invented people, artists and genre tags.

What these hold: playlists are named so a person understands them, made from that person's listening and library first; a blocked
artist is left out; "No AI music" leaves reported artists out; too little classified music shows fewer playlists, not a random mix.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from encore_server import ai_artists
from tests.conftest import FakeVerifier
from tests.test_ai_artists import REPORTED, a_list, switch
from tests.test_recs_home import Rig, make, named, shelf


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[Rig]:
    yield from make(tmp_path, verifier)


def moods_of(body: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    return {mix["title"]: mix["items"] for mix in shelf(body, "moods")}


def fill_calm(rig: Rig, *, lanterns: bool = False) -> list[str]:
    """Enough Jazz songs, by several invented artists, for a Calm playlist."""
    songs = [rig.add(f"Vale Calm {n}", "Nora Vale", genre="Jazz") for n in range(4)]
    songs += [rig.add(f"Harbor Calm {n}", "Quiet Harbor", genre="Jazz") for n in range(4)]
    songs += [rig.add(f"Moth Calm {n}", "Paper Moth", genre="Jazz") for n in range(4)]
    if lanterns:
        songs += [rig.add(f"Lantern Calm {n}", "The Lanterns", genre="Jazz") for n in range(4)]
    for ref in songs:
        rig.play(ref, times=2)
        rig.like(ref)
    return songs


def test_mood_playlists_come_from_the_persons_library_and_leave_a_block_out(rig: Rig) -> None:
    fill_calm(rig)
    # Energetic has too few songs: that playlist must not appear, and Calm must not be filled with these.
    for n in range(2):
        rig.play(rig.add(f"Vale Loud {n}", "Nora Vale", genre="Metal"), times=2)
    rig.build()
    found = moods_of(rig.get("home"))
    assert "Calm" in found and "Energetic" not in found and "Sad" not in found
    calm = found["Calm"]
    assert len(calm) >= 5
    assert all("ref" in item for item in calm), "library songs first: these songs are all on the server"
    assert {named(i)[0] for i in calm} <= {"Nora Vale", "Quiet Harbor", "Paper Moth"}
    assert all(named(i)[1].startswith(("Vale Calm", "Harbor Calm", "Moth Calm")) for i in calm)

    rig.say_no({"kind": "block", "artist": "Nora Vale"})
    after = moods_of(rig.get("home"))
    assert "Calm" in after
    assert not [i for i in after["Calm"] if named(i)[0] == "Nora Vale"]


def test_too_little_classified_music_shows_no_mood_playlist(rig: Rig) -> None:
    songs = [rig.add(f"Vale Calm {n}", "Nora Vale", genre="Jazz") for n in range(3)]
    for ref in songs:
        rig.play(ref, times=3)
    rig.listener()
    rig.build()
    assert shelf(rig.get("home"), "moods") == []


def test_no_ai_music_leaves_reported_artists_out_of_mood_playlists(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_artists, "listed", lambda: a_list(REPORTED))
    songs = fill_calm(rig, lanterns=True)
    # Held songs are hidden only when the server can tie them to the reported catalogue artist, as on the other shelves.
    with rig.db.tx() as conn:
        for n, ref in enumerate(songs[-4:]):
            song_id = str(2100 + n)
            conn.execute("UPDATE song_ref SET deezer_id = ? WHERE id = ?", (song_id, ref))
            conn.execute(
                "INSERT INTO catalogue_song_artist (ref, deezer_song_id, deezer_artist_id, at) VALUES (?,?,?,1)",
                (ref, song_id, REPORTED),
            )
    rig.build()
    before = moods_of(rig.get("home"))
    assert "Calm" in before
    assert any(named(i)[0] == "The Lanterns" for i in before["Calm"])
    switch(rig, True)
    after = moods_of(rig.get("home"))
    assert "Calm" in after
    assert not [i for i in after["Calm"] if named(i)[0] == "The Lanterns"]
    switch(rig, False)
    assert any(named(i)[0] == "The Lanterns" for i in moods_of(rig.get("home"))["Calm"])
