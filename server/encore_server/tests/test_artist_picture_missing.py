"""Ways an artist the music server has no picture for stays without one (W1-artist-picture-missing): a failed
download or write of a picture the catalogue named is remembered as a miss for a week, and a picture that
disappeared is not brought back before the window ends.
"""

from __future__ import annotations

from pathlib import Path

from tests.test_artist_finder import JPEG, PICTURE, Catalogue, Clock, database, finder, kept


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
