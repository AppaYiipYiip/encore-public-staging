"""Higher-quality songs on the real things (P4-04): real ffmpeg judging real files, and one song end to end into a real music server.

slskd is the fake one (`tests/slskd_fake.py`); no test ever reaches a real one. What the unit tests replace, the check of the sound and the music server, is real here.
"""

from __future__ import annotations

import secrets
import shutil
from pathlib import Path

import pytest

from encore_server import refs
from encore_server.addons.lossless import ADDON
from encore_server.host_settings import HostSettings, addon_key
from encore_server.lossless.verify import Refused, Wanted, verify
from encore_server.scanner import link_library
from tests.integration.conftest import MUSIC, Rig, ffmpeg, scan_and_wait
from tests.slskd_fake import KEY, FakeSlskd
from tests.test_lossless import Rig as SongRig

pytestmark = [pytest.mark.integration, pytest.mark.skipif(shutil.which("ffprobe") is None, reason="needs ffmpeg")]

SECONDS = 6
TITLE, ARTIST = "Paper Lanterns", "The Quiet Rivers"
WANTED = Wanted(TITLE, (ARTIST,), SECONDS * 1000)


def sound(path: Path, *, seconds: int = SECONDS, hertz: int = 440, **tags: str) -> Path:
    """A real file with real tags; the codec follows the ending."""
    path.parent.mkdir(parents=True, exist_ok=True)
    codec = {".flac": "flac", ".mp3": "libmp3lame"}[path.suffix]
    meta = [arg for key, value in tags.items() for arg in ("-metadata", f"{key}={value}")]
    ffmpeg("-f", "lavfi", "-i", f"sine=frequency={hertz}:duration={seconds}", "-c:a", codec, *meta, str(path))
    return path


def good(path: Path, **more: str) -> Path:
    return sound(path, **{"title": TITLE, "artist": ARTIST, **more})


# ------------------------------------------------------------------------------------------------ the check of the sound


@pytest.mark.parametrize("bits", ["s16", "s32"])
def test_a_whole_flac_of_the_song_is_taken(tmp_path: Path, bits: str) -> None:
    path = tmp_path / "a.flac"
    ffmpeg(
        "-f", "lavfi", "-i", f"sine=frequency=440:duration={SECONDS}", "-sample_fmt", bits, "-c:a", "flac",
        "-metadata", f"title={TITLE}", "-metadata", f"artist={ARTIST}", str(path),
    )  # fmt: skip
    assert verify(path, WANTED).duration_ms == SECONDS * 1000


def test_an_mp3_renamed_to_flac_is_refused(tmp_path: Path) -> None:
    mp3 = sound(tmp_path / "a.mp3", title=TITLE, artist=ARTIST)
    renamed = tmp_path / "a.flac"
    renamed.write_bytes(mp3.read_bytes())
    with pytest.raises(Refused, match="not a FLAC"):
        verify(renamed, WANTED)


def test_a_cut_off_flac_is_refused(tmp_path: Path) -> None:
    whole = good(tmp_path / "a.flac").read_bytes()
    cut = tmp_path / "cut.flac"
    for length in (len(whole) // 2, len(whole) - 100):
        cut.write_bytes(whole[:length])
        with pytest.raises(Refused, match="damaged|read as FLAC"):
            verify(cut, WANTED)


def test_a_damaged_flac_is_refused(tmp_path: Path) -> None:
    data = bytearray(good(tmp_path / "a.flac").read_bytes())
    middle = len(data) // 2
    data[middle : middle + 200] = bytes(200)
    broken = tmp_path / "broken.flac"
    broken.write_bytes(bytes(data))
    with pytest.raises(Refused, match="damaged"):
        verify(broken, WANTED)


@pytest.mark.parametrize(
    ("tags", "seconds", "words"),
    [
        ({"title": "Another Song", "artist": ARTIST}, SECONDS, "title differs"),
        ({"title": f"{TITLE} (Remix)", "artist": ARTIST}, SECONDS, "title differs"),
        ({"title": TITLE, "artist": "Loud Mountains"}, SECONDS, "another artist"),
        ({"artist": ARTIST}, SECONDS, "which song and artist"),
        ({"title": TITLE, "artist": ARTIST}, SECONDS + 8, "length differs"),
    ],
)
def test_a_flac_of_something_else_is_refused(tmp_path: Path, tags: dict[str, str], seconds: int, words: str) -> None:
    path = sound(tmp_path / "a.flac", seconds=seconds, **tags)
    with pytest.raises(Refused, match=words):
        verify(path, WANTED)


# ------------------------------------------------------------------------------------------------ one song, into a real music server


# The music server tells albums apart by a MusicBrainz id when there is one, and by album artist, name, version and release date when there is not. Both are tried: the
# id alone would hide a copy that had lost the others. The third has two artists and no album artist at all: the music server then makes one from the track's own.
@pytest.mark.parametrize(
    ("with_id", "guest"),
    [(True, ""), (False, ""), (False, " feat. Guest")],
    ids=["with-id", "without-id", "two-artists-no-album-artist"],
)
def test_a_lossless_copy_is_added_beside_the_original_and_the_music_server_lists_it(
    rig: Rig, tmp_path: Path, with_id: bool, guest: str
) -> None:
    artist = f"The Quiet Rivers {secrets.token_hex(3)}"
    original = MUSIC / artist / "Night Ferry" / "03 - Paper Lanterns.mp3"
    # The tags that make an album's identity in the music server: a copy that lost any of them would be filed as a second album of the same name.
    tags = {"title": TITLE, "artist": artist + guest, "album": "Night Ferry", "track": "3/12", "date": "2019"}
    tags |= {"releasedate": "2019-05-02", "originaldate": "2018", "albumversion": "Deluxe"}
    if not guest:
        tags["album_artist"] = artist
    if with_id:
        tags["musicbrainz_albumid"] = "0f0f0f0f-0000-4000-8000-000000000001"
    tune(original, 1, seconds=30, **tags)
    before = original.read_bytes()
    scan_and_wait(rig.svc.music)
    assert link_library(rig.svc.db, rig.svc.music).complete
    with rig.svc.db.read() as conn:
        ref_id = conn.execute("SELECT id FROM song_ref WHERE title = ? AND artists LIKE ?", (TITLE, f"%{artist}%")).fetchone()[
            "id"
        ]
        old_id = refs.get_ref(conn, ref_id)["file"]["navidromeSongId"]
    was = rig.svc.music.get_song(old_id)

    downloads = tmp_path / "downloads"
    downloads.mkdir()
    slskd = FakeSlskd(downloads)
    peer = tune(tmp_path / "peer.flac", 1, seconds=30, artist=artist, album="Some Other Release")
    slskd.shares("peer-one", f"m\\{artist}\\{TITLE}.flac", peer.read_bytes())
    lossless = rig.svc.lossless
    lossless._slskd, lossless._downloads = slskd.client, downloads  # noqa: SLF001 - the fake in slskd's place
    lossless.connect("http://slskd.invalid:5030", KEY, by="command", risk_version=ADDON.risk_text_version)
    HostSettings(rig.svc.db).put(addon_key("lossless"), "yours", "command")

    lossless.want(ref_id, by="command")
    for _ in range(60):
        lossless.step()
        state = lossless.requests()[0]
        if state["state"] in ("done", "failed"):
            break
        scan_and_wait(rig.svc.music)
    assert state["state"] == "done", state

    placed = [path for path in (MUSIC / "Encore" / "From Soulseek").rglob("*.flac") if artist in str(path)]
    assert len(placed) == 1 and original.read_bytes() == before, "added beside, the original untouched"
    with rig.svc.db.read() as conn:
        ref = refs.get_ref(conn, ref_id)
        rows = conn.execute("SELECT COUNT(*) AS n FROM song_ref WHERE artists LIKE ?", (f"%{artist}%",)).fetchone()["n"]
    assert ref["file"]["codec"] == "flac" and ref["file"]["meta"]["suffix"] == "flac"
    listed = rig.svc.music.get_song(ref["file"]["navidromeSongId"])
    assert listed["title"] == TITLE and listed["artist"] == was["artist"]
    # (the music server writes the version after the name, so the copy is compared with what it shows for the original)
    assert listed["album"] == was["album"] and listed["albumId"] == was["albumId"], "on the very same album, not a second one"
    assert rows == 1, "the copy is the same song to the server, not a second one"
    assert not list((MUSIC / "Encore").rglob(".encore-lossless-*"))


# ------------------------------------------------------------------------------------------------ the sound itself


def tune(path: Path, seed: int, *, seconds: int, switch: int | None = None, **tags: str) -> Path:
    """A file with a tune in it: a new note every half second, picked by [seed]. From [switch] seconds on, another tune."""

    def notes(n: int) -> str:
        step = f"mod(floor(abs(sin(floor(t*2)*12.9898+{n})*43758.5453)),24)"
        low = f"mod(floor(abs(sin(floor(t*2)*78.233+{n})*12345.6789)),12)"
        return f"0.4*sin(2*PI*220*pow(2,{step}/12)*t)+0.2*sin(2*PI*440*pow(2,{step}/12)*t)+0.3*sin(2*PI*110*pow(2,{low}/12)*t)"

    wave = notes(seed) if switch is None else f"if(lt(t,{switch}),{notes(seed)},{notes(seed + 40)})"
    codec = {".flac": "flac", ".mp3": "libmp3lame", ".opus": "libopus", ".m4a": "aac"}[path.suffix]
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = [arg for key, value in {"title": TITLE, "artist": ARTIST, **tags}.items() for arg in ("-metadata", f"{key}={value}")]
    ffmpeg("-f", "lavfi", "-i", f"aevalsrc='{wave}':d={seconds}:s=44100", "-c:a", codec, *meta, str(path))
    return path


@pytest.mark.parametrize("peer", ["the same song", "another tune with the right tags", "right for half the song"])
def test_only_a_copy_that_sounds_like_the_persons_own_is_added(tmp_path: Path, peer: str) -> None:
    rig = SongRig(tmp_path, real=True)
    length = 215  # the rig's song
    own = rig.music / ARTIST / f"{TITLE}.mp3"
    own.unlink()
    tune(own, 1, seconds=length)
    sent = tune(
        tmp_path / "peer.flac",
        2 if peer == "another tune with the right tags" else 1,
        seconds=length,
        switch=length // 2 if peer == "right for half the song" else None,
    )
    rig.slskd.shares("peer-one", f"m\\{ARTIST}\\{TITLE}.flac", sent.read_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run()
    with rig.db.read() as conn:
        preferred = refs.get_ref(conn, rig.ref)["file"]["navidromeSongId"]
    if peer == "the same song":
        assert done["state"] == "done" and preferred == "nd-new-1", done
    else:
        assert done["state"] == "failed" and "sound" in done["words"], done
        assert preferred == "nd-old-1" and rig.library_flacs() == [], "the person's own copy stays in use"
