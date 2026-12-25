"""Ways an artist the music server has no picture for stays without one (W1-artist-picture-missing): a failed
download or write of a picture the catalogue named is remembered as a miss for a week, a picture that
disappeared is not brought back before the window ends, and a remembered address that fails for good
hides the catalogue for ever.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from encore_server.artist_finder import LeaderPicture, pick_artist_picture
from tests.test_artist_finder import EMPTY, JPEG, OTHER, PICTURE, Catalogue, Clock, database, finder, kept, track

HOUR = 3600 * 1000


def test_a_picture_that_could_not_be_fetched_is_asked_again_at_the_next_pass(tmp_path: Path) -> None:
    """A failed download of a picture the catalogue named is not the catalogue saying the artist has none: it must not silence the artist for a week."""
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ines Vale", "Harbour Lights")
    catalogue = Catalogue({"Ines Vale": PICTURE})
    answers = iter([None, JPEG])
    the = finder(db, music, [("ar-1", "Ines Vale")], catalogue, clock, fetch=lambda url: next(answers))

    the.run_once()
    the.run_once()

    assert (music / "Encore" / "Ines Vale" / "artist.jpg").exists(), (
        "the second pass tried again after a failed fetch; now the artist waits a week"
    )


def test_a_picture_that_could_not_be_written_is_not_a_miss_for_a_week(tmp_path: Path) -> None:
    """Something that is not a picture is not written, but it is not the catalogue's "none" either: the next pass must try again."""
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Oren Pike", "Paper Boats")
    catalogue = Catalogue({"Oren Pike": PICTURE})
    answers = iter([b"<html>not a picture</html>", JPEG])
    the = finder(db, music, [("ar-1", "Oren Pike")], catalogue, clock, fetch=lambda url: next(answers))

    the.run_once()
    the.run_once()

    assert (music / "Encore" / "Oren Pike" / "artist.jpg").exists(), (
        "the second pass tried again after a write that failed; now the artist waits a week"
    )


def test_a_picture_that_disappeared_is_brought_back_before_a_week(tmp_path: Path) -> None:
    """A picture the host or a clean-up removed leaves the artist without one again; the remembered address must be fetched again, not after a week."""
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Tomas Reed", "Night Bus")
    catalogue = Catalogue({"Tomas Reed": PICTURE})
    the = finder(db, music, [("ar-1", "Tomas Reed")], catalogue, clock)
    the.run_once()
    (music / "Encore" / "Tomas Reed" / "artist.jpg").unlink()

    the.run_once()

    assert (music / "Encore" / "Tomas Reed" / "artist.jpg").exists(), (
        "the artist stays without a picture for a week after one was found"
    )


def test_an_address_that_fails_for_good_does_not_hide_the_catalogue(tmp_path: Path) -> None:
    """The remembered address never fetches; it is a hint, not the catalogue's answer, so the catalogue is asked again."""
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    catalogue = Catalogue({"Ada Lune": PICTURE})
    the = finder(db, music, [("ar-1", "Ada Lune")], catalogue, clock, fetch=lambda url: None)

    the.run_once()
    the.run_once()

    assert len(catalogue.asked) == 2, "the catalogue is asked again after its address failed"


def test_a_dead_address_does_not_hide_a_new_one_the_catalogue_gives(tmp_path: Path) -> None:
    """The dead address is retried, the catalogue names another picture, and the next pass writes it."""
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    catalogue = Catalogue({"Ada Lune": OTHER})
    the = finder(
        db,
        music,
        [("ar-1", "Ada Lune")],
        catalogue,
        clock,
        fetch=lambda url: None if url == OTHER else JPEG,
    )

    the.run_once()
    catalogue.answers["Ada Lune"] = PICTURE
    the.run_once()
    the.run_once()

    assert (music / "Encore" / "Ada Lune" / "artist.jpg").exists(), "a dead address must not hide the catalogue's new one"


def recording(credited: str, picture: str = PICTURE, seconds: int = 200) -> dict[str, Any]:
    return track("Paper Boats", credited, picture) | {"duration": seconds}


@pytest.mark.parametrize(
    ("artist", "credited", "expected"),
    [
        # A band named after its leader, which the catalogue credits to the leader alone.
        ("The Nora Vale Experience", "Nora Vale", PICTURE),
        ("Nora Vale Band", "Nora Vale", PICTURE),
        ("Nora Vale and the Lanterns", "Nora Vale", PICTURE),
        ("Nora Vale & His Orchestra", "Nora Vale", PICTURE),
        # One word left over is too little to say who it is.
        ("The Lantern Band", "Lantern", None),
        ("Marlo and the Tides", "Marlo", None),
        # A list of people is still not one of them.
        ("Nora Vale, Oren Pike", "Nora Vale", None),
    ],
)
def test_a_band_named_after_its_leader_is_offered_the_leaders_picture(artist: str, credited: str, expected: str | None) -> None:
    found = pick_artist_picture([recording(credited)], artist=artist, title="Paper Boats", duration_ms=200_400)

    assert (found.url if found else None) == expected
    assert found is None or found.leader


@pytest.mark.parametrize("duration_ms", [None, 188_000, 214_000])
def test_a_recording_of_another_length_is_not_the_leaders(duration_ms: int | None) -> None:
    """A tribute act plays the leader's song: its recording is its own, and so is its length."""
    hits = [recording("Nora Vale")]

    assert pick_artist_picture(hits, artist="The Nora Vale Experience", title="Paper Boats", duration_ms=duration_ms) is None


def test_a_group_the_catalogue_knows_by_its_own_name_never_gets_the_leaders_picture() -> None:
    hits = [recording("Nora Vale"), recording("The Nora Vale Experience", EMPTY)]

    assert pick_artist_picture(hits, artist="The Nora Vale Experience", title="Paper Boats", duration_ms=200_000) is None


def test_the_bands_own_picture_beats_its_leaders() -> None:
    hits = [recording("Nora Vale", OTHER), recording("The Nora Vale Experience", PICTURE)]

    found = pick_artist_picture(hits, artist="The Nora Vale Experience", title="Paper Boats", duration_ms=200_000)

    assert found is not None and found.url == PICTURE and not found.leader


@pytest.mark.parametrize(
    ("songs", "written"),
    [(["Paper Boats"], False), (["Paper Boats", "Paper Boats (Live)"], False), (["Paper Boats", "Slow Tide"], True)],
)
def test_one_song_is_not_enough_to_give_a_group_its_leaders_picture(tmp_path: Path, songs: list[str], written: bool) -> None:
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    for title in songs:
        kept(db, music, "The Nora Vale Experience", title)
    the = finder(
        db,
        music,
        [("ar-1", "The Nora Vale Experience")],
        Catalogue({"The Nora Vale Experience": LeaderPicture(PICTURE)}),
        clock,
    )

    the.run_once()

    assert (music / "Encore" / "The Nora Vale Experience" / "artist.jpg").exists() is written


def test_an_address_that_stays_dead_is_tried_a_few_times_a_day_and_leaves_room_for_others(tmp_path: Path) -> None:
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    catalogue = Catalogue({"Ada Lune": PICTURE})
    fetched: list[str] = []
    the = finder(db, music, [("ar-1", "Ada Lune")], catalogue, clock, fetch=lambda url: fetched.append(url))

    for _ in range(24):
        the.run_once()
        clock.advance(HOUR)
    first_day = len(fetched)
    fetched.clear()
    for _ in range(24):
        the.run_once()
        clock.advance(HOUR)

    assert first_day <= 6 and 1 <= len(fetched) <= 3, (first_day, len(fetched))


def test_a_short_outage_of_the_picture_host_is_over_the_same_day(tmp_path: Path) -> None:
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    down = [True]
    the = finder(
        db, music, [("ar-1", "Ada Lune")], Catalogue({"Ada Lune": PICTURE}), clock, fetch=lambda url: None if down[0] else JPEG
    )

    for hour in range(12):
        down[0] = hour < 3
        the.run_once()
        clock.advance(HOUR)

    assert (music / "Encore" / "Ada Lune" / "artist.jpg").exists()


def test_a_miss_of_the_older_rules_is_asked_again_without_waiting_a_week(tmp_path: Path) -> None:
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    with db.tx() as conn:
        conn.execute(
            "INSERT INTO artist_picture (artist_id, name, tried_at, outcome, source, source_url)"
            " VALUES ('ar-1', 'Ada Lune', ?, 'none', NULL, NULL)",
            (clock.now,),
        )
    catalogue = Catalogue({"Ada Lune": None})
    the = finder(db, music, [("ar-1", "Ada Lune")], catalogue, clock)

    the.run_once()
    the.run_once()

    assert len(catalogue.asked) == 1, "asked once under the new rules, then left alone for the week"


def test_a_remembered_address_that_serves_no_picture_does_not_hide_the_catalogue(tmp_path: Path) -> None:
    db, music, clock = database(tmp_path), tmp_path / "music", Clock()
    kept(db, music, "Ada Lune", "Slow Tide")
    catalogue = Catalogue({"Ada Lune": OTHER})
    the = finder(
        db, music, [("ar-1", "Ada Lune")], catalogue, clock, fetch=lambda url: b"<html>gone</html>" if url == OTHER else JPEG
    )

    the.run_once()
    catalogue.answers["Ada Lune"] = PICTURE
    the.run_once()
    the.run_once()

    assert (music / "Encore" / "Ada Lune" / "artist.jpg").exists()
