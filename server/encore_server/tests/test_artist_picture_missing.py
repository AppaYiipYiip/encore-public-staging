"""Ways an artist the music server has no picture for stays without one (W1-artist-picture-missing): a failed
download or write of a picture the catalogue named is remembered as a miss for a week, a picture that
disappeared is not brought back before the window ends, and a remembered address that fails for good
hides the catalogue for ever.
"""

from __future__ import annotations

from pathlib import Path

from tests.test_artist_finder import JPEG, OTHER, PICTURE, Catalogue, Clock, database, finder, kept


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

    assert (music / "Encore" / "Ada Lune" / "artist.jpg").exists(), (
        "a dead address must not hide the catalogue's new one"
    )
