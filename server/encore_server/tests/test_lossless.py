"""Higher-quality songs through the Host's own slskd (P4-04, the "Yours" state), against a fake slskd (`slskd_fake.py`) and a fake music server.

The check of the sound itself needs ffmpeg and is proved in `integration/test_lossless.py`; here it is replaced, so that what is around it is tested: what is chosen,
where the copy goes, that nothing is ever overwritten, what the Host is told, who may ask, and that the key is in no answer.
"""

from __future__ import annotations

import io
import json
import logging
import os
import random
import socket
import sqlite3
import struct
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import refs
from encore_server.addons.lossless import ACCEPT_LABEL, ADDON
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.host_settings import HostSettings, addon_key
from encore_server.lossless import deliver, service, sound
from encore_server.lossless.service import ADDRESS_KEY, SECRET_KEY, Lossless, candidates, find_download
from encore_server.lossless.slskd import Slskd
from encore_server.lossless.verify import Refused, Wanted, check_same_song, read_stream_info
from encore_server.ops import cli
from encore_server.routes.admin_storage import _try_again
from encore_server.storage import SONG_MB_KEY, read_limits
from tests.conftest import FakeVerifier, says
from tests.slskd_fake import KEY, FakeSlskd

V1 = "/encore/api/v1"
HOME = {"X-Forwarded-For": "192.168.1.20"}
STRANGER = {"X-Forwarded-For": "203.0.113.9"}
PROXY = ("10.0.0.2", 50000)
ADDRESS = "http://slskd.invalid:5030"
#: what a page sends with the button "I have read this and I take responsibility"
YES = {"riskTextVersion": ADDON.risk_text_version}

TITLE, ARTIST, ALBUM, LENGTH_S = "Paper Lanterns", "The Quiet Rivers", "Night Ferry", 215
REMOTE = "@@ab\\Music\\The Quiet Rivers\\Night Ferry\\03 - The Quiet Rivers - Paper Lanterns.flac"


def flac_bytes(*, seconds: int = LENGTH_S, marker: int = 1) -> bytes:
    """The smallest thing that is a FLAC to a program that reads only its header: STREAMINFO and no sound."""
    rate, samples = 44100, 44100 * seconds
    packed = (rate << 44) | (1 << 41) | (15 << 36) | samples
    info = struct.pack(">HH", 4096, 4096) + bytes(6) + packed.to_bytes(8, "big") + bytes([marker]) * 16
    return b"fLaC" + bytes([0x80, 0, 0, len(info)]) + info


class FakeNavidrome:
    """The music server: it lists the files of the Encore folder once it has scanned."""

    configured = True

    def __init__(self, music: Path) -> None:
        self.music = music
        self.listed: dict[str, Path] = {}
        self.scans = 0
        self.lists_new_files = True

    def start_scan(self) -> bool:
        self.scans += 1
        if self.lists_new_files:
            for path in sorted((self.music / "Encore").rglob("*.flac")):
                if not path.name.startswith(".") and path not in self.listed.values():
                    self.listed[f"nd-new-{len(self.listed) + 1}"] = path
        return True

    def scanning(self) -> bool:
        return False

    def search_songs(self, query: str) -> list[dict[str, Any]]:
        return [{"id": i, "suffix": "flac", "size": p.stat().st_size} for i, p in self.listed.items() if p.exists()]

    def get_song(self, song_id: str) -> dict[str, Any]:
        return {"id": song_id, "suffix": "flac", "bitRate": 900, "size": self.listed[song_id].stat().st_size}

    def cover(self, cover_id: str) -> None:
        return None


class Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


def fake_fingerprint(path: Path, *, flac: bool = False) -> list[int]:
    """Stands in for ffmpeg listening to a file (the real one is proved in `integration/test_lossless.py`): every file sounds the same."""
    return [(n * 2654435761) % 2**32 for n in range(200)]


class Rig:
    def __init__(self, tmp_path: Path, *, connect: bool = True, on: bool = True, real: bool = False) -> None:
        #: [real]: ffmpeg judges and listens to the files; else both are stood in for.
        self.real = real
        self.music = tmp_path / "music"
        self.downloads = tmp_path / "downloads"
        (self.music / "Encore").mkdir(parents=True)
        self.downloads.mkdir()
        self.db = Database(tmp_path / "data" / "encore.db")
        self.db.migrate()
        self.slskd = FakeSlskd(self.downloads)
        self.navidrome = FakeNavidrome(self.music)
        self.clock = Clock()
        self.checked: list[Path] = []
        self.refuse_check: list[str] = []
        self.service = self.make()
        self.ref = self.add_song(TITLE, ARTIST, "nd-old-1")
        if connect:
            self.service.connect(ADDRESS, KEY, by="command", risk_version=ADDON.risk_text_version)
        if on:
            HostSettings(self.db).put(addon_key("lossless"), "yours", "command")

    def make(self) -> Lossless:
        def check(part: Path, wanted: Wanted) -> None:
            self.checked.append(part)
            if self.refuse_check:
                raise Refused(self.refuse_check.pop(0))

        made = Lossless(
            self.db,
            self.music,
            self.downloads,
            self.navidrome,  # type: ignore[arg-type]
            slskd_factory=self.slskd.client,
            clock=self.clock,
            **({} if self.real else {"check_file": check}),  # type: ignore[arg-type]
            min_free_gb=0.0,
        )
        if not self.real:
            made._fingerprint = fake_fingerprint  # noqa: SLF001 - ffmpeg's place
        return made

    def add_song(self, title: str, artist: str, navidrome_id: str, *, suffix: str = "mp3", rate: int = 128) -> str:
        with self.db.tx() as conn:
            ref = refs.resolve(
                conn, {"title": title, "artists": [artist], "album": ALBUM, "durationMs": LENGTH_S * 1000, "trackNo": 3}
            )
            refs.attach_file(
                conn,
                ref["id"],
                navidrome_song_id=navidrome_id,
                path=f"{artist}/{title}.{suffix}",
                codec=suffix,
                bitrate_kbps=rate,
                meta={"suffix": suffix, "bitRate": rate},
            )
            conn.execute("UPDATE song_file SET path_real = 1 WHERE ref = ?", (ref["id"],))
        original = self.music / artist / f"{title}.{suffix}"
        original.parent.mkdir(parents=True, exist_ok=True)
        if not original.exists():
            original.write_bytes(b"the person's own copy")
        return str(ref["id"])

    def run(self, steps: int = 12) -> dict[str, Any]:
        for _ in range(steps):
            self.service.step()
            self.clock.now += 3
        return self.request()

    def request(self) -> dict[str, Any]:
        return self.service.requests()[0]

    def library_flacs(self) -> list[Path]:
        return sorted(p for p in self.music.rglob("*") if p.suffix == ".flac")


@pytest.fixture()
def rig(tmp_path: Path) -> Rig:
    return Rig(tmp_path)


# ------------------------------------------------------------------------------------------------ one song, end to end


def test_one_song_is_found_downloaded_checked_added_and_becomes_the_songs_file(rig: Rig) -> None:
    rig.slskd.shares("peer-one", REMOTE, flac_bytes(), length=LENGTH_S)
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run()
    assert done["state"] == "done", done
    placed = rig.music / "Encore" / "From Soulseek" / ARTIST / ALBUM / f"03 - {TITLE}.flac"
    assert rig.library_flacs() == [placed]
    assert rig.checked and rig.checked[0].parent == placed.parent and rig.checked[0].name.startswith(".")
    assert (rig.downloads / "Night Ferry").iterdir(), "slskd's own file is left where it is"
    with rig.db.read() as conn:
        ref = refs.get_ref(conn, rig.ref)
        rows = {r["source"]: r for r in conn.execute("SELECT * FROM song_file WHERE ref = ?", (rig.ref,))}
    assert ref["file"]["navidromeSongId"] == "nd-new-1" and ref["file"]["codec"] == "flac", "phones are given the lossless file"
    assert rows["quality"]["preferred"] == 1 and rows["library"]["preferred"] == 0
    assert (
        rows["quality"]["path"] == f"Encore/From Soulseek/{ARTIST}/{ALBUM}/03 - {TITLE}.flac"
        and rows["quality"]["path_real"] == 1
    )
    assert rows["library"]["navidrome_song_id"] == "nd-old-1", "the old file is still in the library, untouched"
    assert rig.slskd.deleted_searches, "the search Encore made is taken away again"
    assert rig.slskd.cancelled == []


def test_the_copy_carries_the_librarys_own_tags_not_the_strangers(rig: Rig) -> None:
    from mutagen.flac import FLAC

    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    tags = FLAC(rig.library_flacs()[0])
    assert tags["title"] == [TITLE] and tags["artist"] == [ARTIST] and tags["album"] == [ALBUM] and tags["tracknumber"] == ["3"]


def mp3_with_album_tags(path: Path) -> None:
    """An MP3 as far as a tag reader is concerned: a few empty frames with the tags that say which album it is on."""
    from mutagen.id3 import ID3, TALB, TDRC, TPE2, TRCK, TXXX

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((b"\xff\xfb\x90\x00" + bytes(413)) * 8)
    tags = ID3()
    for frame in (
        TALB(encoding=3, text=[ALBUM]),
        TPE2(encoding=3, text=["Various Friends"]),
        TDRC(encoding=3, text=["2019"]),
        TRCK(encoding=3, text=["3/12"]),
        TXXX(encoding=3, desc="MusicBrainz Album Id", text=["0f0f0f0f-0000-4000-8000-000000000001"]),
        TXXX(encoding=3, desc="releasedate", text=["2019-05-02"]),
        TXXX(encoding=3, desc="albumversion", text=["Deluxe"]),
    ):
        tags.add(frame)
    tags.save(path)


@pytest.mark.parametrize("where", ["checked place", "asked of the music server"])
def test_the_copy_carries_what_says_which_album_the_original_is_on(rig: Rig, where: str) -> None:
    from mutagen.flac import FLAC

    original = rig.music / ARTIST / f"{TITLE}.mp3"
    mp3_with_album_tags(original)
    before = original.read_bytes()
    if where == "checked place":
        with rig.db.tx() as conn:
            conn.execute("UPDATE song_file SET path_real = 1 WHERE ref = ?", (rig.ref,))
    else:

        class Places:
            configured = True

            def song_places(self, ids: list[str]) -> dict[str, str]:
                return {"nd-old-1": f"{ARTIST}/{TITLE}.mp3"}

        with rig.db.tx() as conn:
            conn.execute("UPDATE song_file SET path = 'built/from/tags.mp3', path_real = 0 WHERE ref = ?", (rig.ref,))
        rig.service._places = Places()  # noqa: SLF001
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    tags = FLAC(next(p for p in rig.library_flacs()))
    assert tags["musicbrainz_albumid"] == ["0f0f0f0f-0000-4000-8000-000000000001"]
    assert tags["releasedate"] == ["2019-05-02"] and tags["albumversion"] == ["Deluxe"] and tags["date"] == ["2019"]
    assert tags["albumartist"] == ["Various Friends"] and tags["tracknumber"] == ["3"] and tags["tracktotal"] == ["12"]
    assert tags["title"] == [TITLE] and original.read_bytes() == before


def test_asking_twice_starts_one_download_and_a_restart_carries_on(rig: Rig) -> None:
    rig.slskd.auto = False
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(4)
    assert rig.request()["state"] == "downloading"
    rig.service.want(rig.ref, by="pn_owner")
    assert [r for r in rig.slskd.requests if r[0] == "POST" and "transfers" in r[1]] == [
        ("POST", "/api/v0/transfers/downloads/peer-one")
    ]
    rig.service = rig.make()  # the server restarted
    rig.slskd.finish("peer-one", REMOTE)
    assert rig.run()["state"] == "done"
    assert len(rig.slskd.searches) == 1


def test_an_existing_file_is_never_replaced_the_copy_gets_another_name(rig: Rig) -> None:
    there = rig.music / "Encore" / "From Soulseek" / ARTIST / ALBUM / f"03 - {TITLE}.flac"
    there.parent.mkdir(parents=True)
    there.write_bytes(b"the person's own file")
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    assert there.read_bytes() == b"the person's own file"
    assert there.with_name(f"03 - {TITLE} (2).flac") in rig.library_flacs()


def test_a_file_that_appears_between_the_check_and_the_write_is_not_replaced(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    part = tmp_path / ".encore-lossless-x.flac"
    part.write_bytes(b"new")
    target = tmp_path / "song.flac"
    real = os.link

    def late(src: Any, dst: Any) -> None:
        if Path(dst) == target:
            target.write_bytes(b"old")
        real(src, dst)

    monkeypatch.setattr(os, "link", late)
    placed = deliver.publish(part, target)
    assert target.read_bytes() == b"old" and placed == tmp_path / "song (2).flac" and placed.read_bytes() == b"new"


def test_a_disk_without_hard_links_still_never_replaces(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def none(src: Any, dst: Any) -> None:
        raise PermissionError(1, "not supported")

    monkeypatch.setattr(os, "link", none)
    target = tmp_path / "song.flac"
    target.write_bytes(b"old")
    part = tmp_path / ".encore-lossless-x.flac"
    part.write_bytes(b"new")
    placed = deliver.publish(part, target)
    assert target.read_bytes() == b"old" and placed.read_bytes() == b"new" and not part.exists()


def test_a_half_copy_left_by_a_hard_stop_is_removed_and_nothing_else(rig: Rig) -> None:
    folder = rig.music / "Encore" / "From Soulseek" / ARTIST / ALBUM
    folder.mkdir(parents=True)
    leftover = folder / ".encore-lossless-0123456789abcdef.flac"
    leftover.write_bytes(b"half")
    others = [folder / "05 - Another.flac", folder / ".hidden.flac"]
    for other in others:
        other.write_bytes(b"theirs")
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    assert not leftover.exists() and all(other.read_bytes() == b"theirs" for other in others)


def test_what_the_original_does_not_say_the_copy_does_not_say(rig: Rig) -> None:
    from mutagen.flac import FLAC
    from mutagen.id3 import ID3, TALB, TPE1

    original = rig.music / ARTIST / f"{TITLE}.mp3"
    original.parent.mkdir(parents=True, exist_ok=True)
    original.write_bytes((b"\xff\xfb\x90\x00" + bytes(413)) * 8)
    tags = ID3()
    tags.add(TPE1(encoding=3, text=[f"{ARTIST} feat. Guest"]))
    tags.add(TALB(encoding=3, text=[ALBUM]))
    tags.save(original)
    with rig.db.tx() as conn:
        conn.execute("UPDATE song_file SET path_real = 1 WHERE ref = ?", (rig.ref,))
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    copy = FLAC(rig.library_flacs()[0])
    assert copy["artist"] == [f"{ARTIST} feat. Guest"] and copy["album"] == [ALBUM]
    assert not {"albumartist", "tracknumber", "date", "artists"} & set(copy.keys())


def test_a_refused_file_is_not_added_and_the_next_person_is_asked(rig: Rig) -> None:
    rig.slskd.shares("peer-one", REMOTE, flac_bytes(marker=1))
    rig.slskd.shares("peer-two", REMOTE, flac_bytes(marker=2), uploadSpeed=1)
    rig.refuse_check = ["It is another recording (the length differs)."]
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    assert len(rig.library_flacs()) == 1 and rig.library_flacs()[0].read_bytes().count(bytes([2]) * 16) == 1
    assert not list(rig.music.rglob(".encore-lossless-*")), "nothing half made is left"


def test_when_every_copy_is_refused_the_reason_is_said_and_nothing_is_added(rig: Rig) -> None:
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.refuse_check = ["It is not a FLAC file, whatever its name says."]
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run()
    assert done["state"] == "failed" and "not a FLAC file" in done["words"]
    assert rig.library_flacs() == [] and not list(rig.music.rglob(".encore-lossless-*"))


@pytest.mark.parametrize(
    "outcome",
    ["failed transfer", "refused request"],
)
def test_a_person_who_does_not_send_it_is_passed_over(rig: Rig, outcome: str) -> None:
    rig.slskd.shares("peer-one", REMOTE, None if outcome == "failed transfer" else flac_bytes())
    rig.slskd.shares("peer-two", REMOTE, flac_bytes(), uploadSpeed=1)
    if outcome == "refused request":
        rig.slskd.refuse.add("peer-one")
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"


def test_nobody_has_it_and_a_busy_slskd_is_waited_for(rig: Rig) -> None:
    rig.slskd.busy = True
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run(3)["state"] == "queued" and "busy" in rig.request()["words"]
    rig.slskd.busy = False
    done = rig.run()
    assert done["state"] == "failed" and done["words"].startswith("Nobody online has this")


def test_a_key_that_may_only_read_fails_at_once_and_says_what_to_change(rig: Rig) -> None:
    rig.slskd.read_only = True
    assert rig.service.connection().words == "Connected"
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run(2)
    assert done["state"] == "failed" and "readwrite" in done["words"]


def test_a_key_that_may_search_but_not_ask_for_files_fails_too(rig: Rig) -> None:
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.slskd.shares("peer-two", REMOTE, flac_bytes(), uploadSpeed=1)
    real = rig.slskd._enqueue  # noqa: SLF001
    rig.slskd._enqueue = lambda user, body: httpx.Response(403)  # type: ignore[method-assign]  # noqa: SLF001
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run(4)
    assert done["state"] == "failed" and "readwrite" in done["words"], done
    rig.slskd._enqueue = real  # type: ignore[method-assign]  # noqa: SLF001


def test_an_slskd_that_stays_busy_does_not_hold_the_line_for_ever(rig: Rig) -> None:
    rig.slskd.busy = True
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(2)
    rig.clock.now += service.BUSY_S + 1
    done = rig.run(2)
    assert done["state"] == "failed" and "stayed busy" in done["words"]


def test_an_address_that_never_answers_is_said_within_the_pages_patience(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """A real socket that accepts and then says nothing: the page stops waiting after 10 s, so the answer must come well before."""
    with socket.socket() as silent:
        silent.bind(("127.0.0.1", 0))
        silent.listen(5)
        rig.service.connect(f"http://127.0.0.1:{silent.getsockname()[1]}", KEY, by="x")
        rig.service._slskd = Slskd  # noqa: SLF001 - the real client, against the silent socket
        began = time.monotonic()
        status = rig.service.status()
        took = time.monotonic() - began
    assert took < 8, took
    assert status["connection"]["ok"] is False and "does not answer" in status["connection"]["words"]


def test_a_search_that_does_not_end_is_stopped_and_then_given_up(rig: Rig) -> None:
    rig.slskd.search_done = False
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(3)
    assert rig.request()["state"] == "searching"
    rig.clock.now += 45
    rig.service.step()
    assert rig.slskd.search_done, "told to stop"
    assert rig.run()["state"] == "failed"


def test_a_download_that_stops_moving_is_given_up_and_cancelled(rig: Rig) -> None:
    rig.slskd.auto = False
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(4)
    rig.clock.now += service.STALL_S + 1
    done = rig.run(2)
    assert done["state"] == "failed" and rig.slskd.cancelled, done


def test_the_persons_own_download_of_the_same_file_is_watched_but_never_cancelled(rig: Rig) -> None:
    rig.slskd.auto = False
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.slskd.client(ADDRESS, KEY).enqueue("peer-one", REMOTE, len(flac_bytes()))  # the person's own
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(4)
    HostSettings(rig.db).put(addon_key("lossless"), "off", "command")
    assert rig.run(2)["state"] == "failed"
    assert rig.slskd.cancelled == []


def test_switching_it_off_cancels_what_encore_asked_for(rig: Rig) -> None:
    rig.slskd.auto = False
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(4)
    HostSettings(rig.db).put(addon_key("lossless"), "off", "command")
    done = rig.run(2)
    assert done["state"] == "failed" and "switched off" in done["words"] and len(rig.slskd.cancelled) == 1


def test_a_finished_download_that_is_not_in_the_folder_is_said_so(rig: Rig) -> None:
    rig.slskd.downloads = None
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.run(5)
    assert rig.request()["state"] == "checking", "it may still be moving there"
    rig.clock.now += service.MOVE_S + 1
    done = rig.run(2)
    assert done["state"] == "failed" and "not in the folder" in done["words"]


def test_a_copy_the_music_server_does_not_list_is_said_and_asked_again_without_a_new_download(rig: Rig) -> None:
    rig.navidrome.lists_new_files = False
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.run()
    assert rig.request()["state"] == "adding"
    rig.clock.now += service.ADD_S + 1
    done = rig.run(2)
    assert done["state"] == "failed" and "has not listed it" in done["words"] and len(rig.library_flacs()) == 1
    rig.navidrome.lists_new_files = True
    searches = len(rig.slskd.searches)
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done" and len(rig.slskd.searches) == searches and len(rig.library_flacs()) == 1


# ------------------------------------------------------------------------------------------------ a stranger's names


def test_a_strangers_path_never_names_a_file_outside_the_download_folder(tmp_path: Path) -> None:
    folder = tmp_path / "downloads"
    folder.mkdir()
    secret = tmp_path / "secret.flac"
    secret.write_bytes(b"12345")
    for name in (str(secret), "..\\..\\secret.flac", "../secret.flac", "a/b/../../../secret.flac"):
        assert find_download(folder, name, 5) is None, name
    try:
        (folder / "secret.flac").symlink_to(secret)
    except OSError:
        pytest.skip("this computer cannot make links")
    assert find_download(folder, "secret.flac", 5) is None, "a link is not followed"


def test_the_download_is_found_under_the_names_slskd_gives_it(tmp_path: Path) -> None:
    (tmp_path / "Night Ferry").mkdir()
    saved = tmp_path / "Night Ferry" / "Who_s There__638712.flac"
    saved.write_bytes(b"123")
    assert find_download(tmp_path, "x\\Night Ferry\\Who?s There?.flac", 3) == saved
    assert find_download(tmp_path, "x\\Night Ferry\\Who?s There?.flac", 4) is None
    assert find_download(tmp_path, "x\\Another Song.flac", 3) is None


def test_the_names_a_stranger_sends_never_decide_where_the_copy_goes(rig: Rig) -> None:
    rig.slskd.shares("peer-one", "..\\..\\..\\The Quiet Rivers\\..\\Paper Lanterns.flac", flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    assert rig.run()["state"] == "done"
    assert rig.library_flacs() == [rig.music / "Encore" / "From Soulseek" / ARTIST / ALBUM / f"03 - {TITLE}.flac"]


def test_a_folder_of_the_song_that_leads_out_of_the_music_folder_is_refused(rig: Rig, tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (rig.music / "Encore" / "From Soulseek").mkdir()
    try:
        (rig.music / "Encore" / "From Soulseek" / ARTIST).symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this computer cannot make links")
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run()
    assert done["state"] == "failed" and "outside" in done["words"] and not list(outside.rglob("*.flac"))


# ------------------------------------------------------------------------------------------------ what is chosen, counted and accepted


def answer(user: str, name: str, **extra: Any) -> dict[str, Any]:
    file = {"filename": name, "size": 100, **{k: v for k, v in extra.items() if k in ("length", "isLocked")}}
    return {"username": user, "files": [file], **{k: v for k, v in extra.items() if k not in ("length", "isLocked")}}


def test_only_a_flac_of_that_song_and_artist_is_asked_for_and_the_best_source_first() -> None:
    ref = {"title": TITLE, "artists": [ARTIST], "album": ALBUM, "durationMs": LENGTH_S * 1000}
    good = f"m\\{ARTIST}\\{TITLE}.flac"
    found = candidates(
        [
            answer("mp3", f"m\\{ARTIST}\\{TITLE}.mp3"),
            answer("other-artist", f"m\\Somebody Else\\{TITLE}.flac"),
            answer("live", f"m\\{ARTIST}\\{TITLE} (Live).flac"),
            answer("long", good, length=LENGTH_S + 40),
            answer("slow", good, hasFreeUploadSlot=False, queueLength=9),
            answer("quick", good, hasFreeUploadSlot=True, uploadSpeed=900, length=LENGTH_S),
            answer("free", good, hasFreeUploadSlot=True, uploadSpeed=5),
            answer("locked", good, isLocked=True),
        ],
        ref,
    )
    assert [c["username"] for c in found] == ["quick", "free", "slow"]


def test_the_counts_say_lossless_not_lossless_and_cannot_tell(rig: Rig) -> None:
    rig.add_song("Two", "Band", "nd-2", suffix="flac", rate=900)
    rig.add_song("Three", "Band", "nd-3", suffix="m4a", rate=800)
    rig.add_song("Four", "Band", "nd-4", suffix="m4a", rate=256)
    assert rig.service.counts() == {"lossless": 1, "other": 2, "unknown": 1, "total": 4}


def test_only_a_library_song_without_a_lossless_copy_can_be_found_and_asked_for(rig: Rig) -> None:
    lossless = rig.add_song("Glass Harbour", ARTIST, "nd-2", suffix="flac", rate=900)
    assert [s["ref"] for s in rig.service.find_songs("quiet rivers")] == [rig.ref]
    assert [s["ref"] for s in rig.service.find_songs("PAPER lanterns")] == [rig.ref]
    assert rig.service.find_songs("%") == []
    with pytest.raises(Exception, match="already has a lossless copy"):
        rig.service.want(lossless, by="x")


def test_a_song_with_no_title_or_artist_tag_is_never_taken() -> None:
    wanted = Wanted(TITLE, (ARTIST,), LENGTH_S * 1000)
    good = {"title": TITLE, "artist": ARTIST}
    check_same_song(wanted, good, LENGTH_S * 1000 + 1500)
    check_same_song(wanted, {"title": f"{TITLE} (Remastered 2011)", "artist": f"{ARTIST}, Guest"}, LENGTH_S * 1000)
    for tags, length, words in (
        ({"title": TITLE}, LENGTH_S * 1000, "which song and artist"),
        ({"artist": ARTIST}, LENGTH_S * 1000, "which song and artist"),
        ({"title": "Another", "artist": ARTIST}, LENGTH_S * 1000, "title differs"),
        ({"title": f"{TITLE} (Live)", "artist": ARTIST}, LENGTH_S * 1000, "title differs"),
        ({"title": TITLE, "artist": "Loud Mountains"}, LENGTH_S * 1000, "another artist"),
        (good, LENGTH_S * 1000 + 3500, "length differs"),
    ):
        with pytest.raises(Refused, match=words):
            check_same_song(wanted, tags, length)
    with pytest.raises(Refused, match="how long"):
        check_same_song(Wanted(TITLE, (ARTIST,), None), good, LENGTH_S * 1000)


def test_the_header_of_a_flac_is_read_and_anything_else_is_refused(tmp_path: Path) -> None:
    file = tmp_path / "a.flac"
    file.write_bytes(flac_bytes(seconds=2))
    assert read_stream_info(file).duration_ms == 2000 and read_stream_info(file).bits == 16
    for content in (b"ID3\x03\x00\x00\x00\x00\x00\x00rubbish", b"\xff\xfb\x90\x00" * 100, b"fLaC"):
        file.write_bytes(content)
        with pytest.raises(Refused, match="not a FLAC"):
            read_stream_info(file)


# ------------------------------------------------------------------------------------------------ connecting, the key, who may


def test_the_reasons_it_is_not_connected_are_plain(rig: Rig) -> None:
    assert rig.service.connection().words == "Connected"
    rig.slskd.logged_in = False
    assert "not signed in" in rig.service.connection().words
    rig.service.connect(ADDRESS, "wrong-key-0000000000000", by="x")
    assert "did not accept the key" in rig.service.connection().words


def test_a_saved_key_is_never_sent_to_another_address(rig: Rig) -> None:
    with pytest.raises(Exception, match="never sent to a different address"):
        rig.service.connect("http://elsewhere.invalid:5030", "", by="x")
    rig.service.connect(ADDRESS, "", by="x")  # the same address keeps it
    assert HostSettings(rig.db).get(SECRET_KEY) == KEY
    for bad in ("ftp://x", "http://user:pass@host", "http://host/?q=1", "", "javascript:alert(1)", None):
        with pytest.raises(Exception, match="address"):
            rig.service.connect(bad, KEY, by="x")
    for bad in ("short", "has a space 000000000", "line\r\nbreak-000000"):
        with pytest.raises(Exception, match="not an slskd key"):
            rig.service.connect(ADDRESS, bad, by="x")


def test_nothing_is_asked_of_soulseek_while_it_is_off(tmp_path: Path) -> None:
    rig = Rig(tmp_path, on=False)
    with pytest.raises(Exception, match="Turn on"):
        rig.service.want(rig.ref, by="x")
    assert rig.service.step() is False and not rig.slskd.searches


def test_without_the_download_folder_or_a_writable_library_it_says_why_and_asks_nothing(tmp_path: Path) -> None:
    rig = Rig(tmp_path)
    rig.service._downloads = None  # noqa: SLF001 - the folder was never shared
    rig.service.want(rig.ref, by="x")
    done = rig.run(3)
    assert done["state"] == "failed" and "download folder" in done["words"] and not rig.slskd.searches
    rig.service._downloads = rig.downloads  # noqa: SLF001
    rig.service._music = tmp_path / "not-there"  # noqa: SLF001
    assert not rig.service.library_folder().ok


def make_app(tmp_path: Path, slskd: FakeSlskd, monkeypatch: pytest.MonkeyPatch) -> tuple[Settings, Any]:
    monkeypatch.setattr(service, "Slskd", slskd.client)
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        slskd_downloads=tmp_path / "downloads",
    )
    return settings, create_app(settings, verifier=FakeVerifier())


def token(client: TestClient, user: str) -> dict[str, str]:
    answer_ = client.post(
        f"{V1}/auth/login",
        json={"username": user, "password": f"pw-{user}", "deviceName": "browser", "deviceKind": "web"},
        headers=HOME,
    )
    return {"Authorization": f"Bearer {answer_.json()['deviceToken']}", **HOME}


@pytest.fixture()
def web(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[TestClient, Settings, FakeSlskd]]:
    slskd = FakeSlskd()
    settings, app = make_app(tmp_path, slskd, monkeypatch)
    with TestClient(app, client=PROXY) as client:
        yield client, settings, slskd


ROUTES: list[tuple[str, str, dict[str, Any] | None]] = [
    ("GET", "/admin/soulseek", None),
    ("POST", "/admin/soulseek/connect", {"address": ADDRESS, "key": KEY, **YES}),
    ("POST", "/admin/soulseek/setup", {"share": "nothing", **YES}),
    ("GET", "/admin/soulseek/account", None),
    ("GET", "/admin/soulseek/songs?q=a", None),
    ("POST", "/admin/soulseek/get", {"ref": "sr_x"}),
]


@pytest.mark.parametrize(("method", "path", "body"), ROUTES)
def test_owner_only_and_the_internet_gets_the_unknown_route(
    web: tuple[TestClient, Settings, FakeSlskd], method: str, path: str, body: dict[str, Any] | None
) -> None:
    client, _, _ = web
    owner = token(client, "marwa")
    member = token(client, "nina")
    assert client.request(method, V1 + path, json=body, headers=member).status_code == 403
    assert client.request(method, V1 + path, json=body, headers=HOME).status_code == 401
    unknown = client.get(f"{V1}/nothing-here", headers=STRANGER)
    for headers in (STRANGER, {**owner, **STRANGER}):
        got = client.request(method, V1 + path, json=body, headers=headers)
        assert got.status_code == 404 and says(got.json()) == says(unknown.json())


def test_the_key_is_in_no_answer_log_or_add_on_list(
    web: tuple[TestClient, Settings, FakeSlskd], caplog: pytest.LogCaptureFixture
) -> None:
    client, settings, _ = web
    owner = token(client, "marwa")
    caplog.set_level(logging.DEBUG, logger="encore_server")
    said = [
        client.post(f"{V1}/admin/soulseek/connect", json={"address": ADDRESS, "key": KEY, **YES}, headers=owner).text,
        client.get(f"{V1}/admin/soulseek", headers=owner).text,
        client.get(f"{V1}/admin/addons", headers=owner).text,
        caplog.text,
    ]
    for argv in (["soulseek"], ["soulseek", "status"], ["addon", "list", "--json"]):
        out, err = io.StringIO(), io.StringIO()
        cli.command(argv, settings=settings, out=out, err=err)
        said += [out.getvalue(), err.getvalue()]
    assert not any(KEY in text for text in said)
    assert json.loads(said[1])["keySet"] is True


def test_the_cards_path_stores_the_address_and_key_and_sets_yours(
    web: tuple[TestClient, Settings, FakeSlskd],
) -> None:
    """What the setup cards do for a Host who already runs slskd: save the address and key, then Yours. Made-up address only."""
    client, _, _ = web
    owner = token(client, "marwa")
    address = "http://slskd.example:5030"
    key = "made-up-slskd-key-0001"
    saved = client.post(f"{V1}/admin/soulseek/connect", json={"address": address, "key": key, **YES}, headers=owner)
    assert saved.status_code == 200 and saved.json()["keySet"] is True and saved.json()["address"] == address
    assert key not in saved.text
    on = client.put(f"{V1}/admin/addons/lossless", json={"state": "yours", **YES}, headers=owner)
    assert on.status_code == 200 and on.json()["addon"]["state"] == "yours"
    status = client.get(f"{V1}/admin/soulseek", headers=owner).json()
    assert status["mode"] == "yours" and status["address"] == address and status["keySet"] is True
    stored = HostSettings(client.app.state.services.db).get_many(ADDRESS_KEY, SECRET_KEY)  # type: ignore[attr-defined]
    assert stored[ADDRESS_KEY] == address and stored[SECRET_KEY] == key
    assert client.put(f"{V1}/admin/addons/lossless", json={"state": "off"}, headers=owner).status_code == 200


def test_a_checked_connect_saves_nothing_that_slskd_does_not_take(web: tuple[TestClient, Settings, FakeSlskd]) -> None:
    """The setup card's save. Encore's own program runs here: the address and key typed must be what is asked, and a wrong one changes nothing."""
    client, _, _ = web
    owner = token(client, "marwa")
    store = HostSettings(client.app.state.services.db)  # type: ignore[attr-defined]
    store.put("addon.lossless", "runs", "test")

    def send(key: str) -> Any:
        body = {"address": ADDRESS, "key": key, "check": True, **YES}
        return client.post(f"{V1}/admin/soulseek/connect", json=body, headers=owner)

    wrong = send("a-wrong-made-up-key")
    assert wrong.status_code == 400 and "did not accept the key" in wrong.text
    assert store.get(ADDRESS_KEY) is None and store.get(SECRET_KEY) is None and store.addon_states()["lossless"] == "runs"
    assert send(KEY).status_code == 200
    assert send("a-wrong-made-up-key").status_code == 400
    assert store.get(SECRET_KEY) == KEY, "a working key is not replaced by one that does not work"


def test_connect_and_use_ends_on_the_hosts_own_even_after_runs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    settings, app = make_app(tmp_path, FakeSlskd(), monkeypatch)

    def run(stdin: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        argv = ["soulseek", "connect", ADDRESS, "--use", "--risk-version", str(ADDON.risk_text_version)]
        code = cli.command(argv, settings=settings, out=out, err=err, stdin=io.StringIO(stdin + "\n"))
        return code, out.getvalue() + err.getvalue()

    with TestClient(app, client=PROXY):
        store = HostSettings(app.state.services.db)
        store.put("last.lossless", "runs", "test")  # switched off after Encore ran it
        code, said = run("a-wrong-made-up-key")
        assert code == 1 and "did not accept the key" in said
        assert store.get(ADDRESS_KEY) is None and store.addon_states().get("lossless") != "yours"
        code, said = run(KEY)
        assert code == 0 and store.addon_states()["lossless"] == "yours", said


def test_it_cannot_be_switched_on_before_it_is_connected_and_the_warning_accepted(
    web: tuple[TestClient, Settings, FakeSlskd],
) -> None:
    client, _, _ = web
    owner = token(client, "marwa")
    route = f"{V1}/admin/addons/lossless"
    early = client.put(route, json={"state": "yours", **YES}, headers=owner)
    assert early.status_code == 409 and "Connect your slskd first" in early.json()["error"]["message"]
    connect = f"{V1}/admin/soulseek/connect"
    unaccepted = client.post(connect, json={"address": ADDRESS, "key": KEY}, headers=owner)
    assert unaccepted.status_code == 400 and unaccepted.json()["error"]["details"]["acceptLabel"] == ACCEPT_LABEL
    assert HostSettings(client.app.state.services.db).get(ADDRESS_KEY) is None, "nothing is saved without the yes"  # type: ignore[attr-defined]
    assert client.post(connect, json={"address": ADDRESS, "key": KEY, **YES}, headers=owner).status_code == 200
    assert client.put(route, json={"state": "off"}, headers=owner).status_code == 200
    unread = client.put(route, json={"state": "yours"}, headers=owner)
    assert unread.status_code == 400 and unread.json()["error"]["details"]["riskText"].startswith("Soulseek is a network")
    assert client.get(f"{V1}/admin/soulseek", headers=owner).json()["on"] is False
    on = client.put(route, json={"state": "yours", **YES}, headers=owner)
    assert on.status_code == 200 and on.json()["addon"]["restartNeeded"] is False and on.json()["addon"]["running"] == "yours"
    assert client.get(f"{V1}/admin/soulseek", headers=owner).json()["on"] is True
    assert client.put(route, json={"state": "off"}, headers=owner).status_code == 200


def test_the_command_does_the_same_as_the_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    slskd = FakeSlskd()
    settings, app = make_app(tmp_path, slskd, monkeypatch)
    (tmp_path / "downloads").mkdir()

    def run(*argv: str, stdin: str = "") -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        code = cli.command(["soulseek", *argv], settings=settings, out=out, err=err, stdin=io.StringIO(stdin))
        return code, out.getvalue(), err.getvalue()

    with TestClient(app, client=PROXY):
        version = str(ADDON.risk_text_version)
        assert run("on", "--risk-version", version)[0] == 1, "not connected yet"
        code, _, err = run("connect", ADDRESS, stdin=KEY + "\n")
        assert code == 1 and "accept it first" in err
        code, out, _ = run("connect", ADDRESS, "--risk-version", version, stdin=KEY + "\n")
        assert code == 0 and "Connected" in out
        assert HostSettings(app.state.services.db).get(ADDRESS_KEY) == ADDRESS
        code, out, _ = run("warning")
        assert out.splitlines()[:3] == [f"version={version}", "accepted=1", f"label={ACCEPT_LABEL}"] and "18 or older" in out
        code, _, err = run("on")
        assert code == 1 and "Read the warning" in err
        assert run("on", "--risk-version", version)[0] == 0
        assert "Higher-quality songs: on" in run("status")[1]
        code, out, _ = run("find", "nothing")
        assert code == 0 and "No song" in out
        assert run("off")[0] == 0 and "off" in run()[1]
        assert run("bogus")[0] == 2


# ------------------------------------------------------------------------------------------------ the second review (PR 331)


@pytest.mark.parametrize(
    "which", ["the music folder", "a folder that holds the music", "the whole disk", "the server's own data"]
)
def test_a_download_folder_that_holds_more_than_downloads_is_refused(rig: Rig, tmp_path: Path, which: str) -> None:
    folder = {
        "the music folder": rig.music,
        "a folder that holds the music": tmp_path,
        "the whole disk": Path(rig.music.anchor),
        "the server's own data": tmp_path / "data",
    }[which]
    rig.service._downloads = folder  # noqa: SLF001 - what ENCORE_SLSKD_DOWNLOADS can name without the command
    rig.service._data_dir = tmp_path / "data"  # noqa: SLF001
    assert rig.service.downloads_folder().ok is False, which
    assert rig.service.blocker() is not None


@pytest.mark.parametrize(
    ("shared", "music"),
    [("/", "/srv/music"), ("/etc", "/srv/music"), ("/srv/music", "/srv/music"), ("/srv", "/srv/music"), ("/srv/", "/srv/music/")],
)
def test_the_computers_folder_that_was_shared_is_judged_too(rig: Rig, shared: str, music: str) -> None:
    """Inside the container every shared folder is `/slskd-downloads`: the override also says which folder of the computer it is."""
    rig.service._host_downloads, rig.service._host_music = shared, music  # noqa: SLF001
    assert rig.service.downloads_folder().ok is False, shared
    rig.service._host_downloads = "/var/lib/slskd/downloads"  # noqa: SLF001
    assert rig.service.downloads_folder().ok is True


def test_a_file_by_somebody_else_is_refused_even_when_the_album_is_by_the_right_artist() -> None:
    wanted = Wanted(TITLE, (ARTIST,), LENGTH_S * 1000)
    with pytest.raises(Refused, match="another artist"):
        check_same_song(wanted, {"title": TITLE, "artist": "Loud Mountains", "album_artist": ARTIST}, LENGTH_S * 1000)
    check_same_song(wanted, {"title": TITLE, "album_artist": ARTIST}, LENGTH_S * 1000)  # no artist at all: the album's counts


#: Run on its own: a disk without hard links, and the power goes while the copy is being written.
POWER_CUT = """
import os, shutil, sys
from pathlib import Path
from encore_server.lossless import deliver

def no_links(*a, **k):
    raise PermissionError(1, "not supported")

def cut(source, target, *a):
    target.write(source.read(5))
    target.flush()
    os._exit(9)

os.link = no_links
shutil.copyfileobj = cut
deliver.publish(Path(sys.argv[1]), Path(sys.argv[2]))
"""


def test_a_power_cut_on_a_disk_without_hard_links_leaves_no_cut_off_song(tmp_path: Path) -> None:
    part, target = tmp_path / ".encore-lossless-x.flac", tmp_path / "song.flac"
    part.write_bytes(b"the whole song")
    subprocess.run(
        [sys.executable, "-c", POWER_CUT, str(part), str(target)], cwd=Path(__file__).parent.parent, check=False, timeout=60
    )
    assert not target.exists() or target.read_bytes() == b"the whole song"


def test_half_copies_left_anywhere_are_removed_when_the_worker_starts(rig: Rig) -> None:
    leftover = rig.music / "Encore" / "Somebody" / "Somewhere" / ".encore-lossless-0123456789abcdef.flac"
    keep = leftover.with_name("01 - A Song.flac")
    leftover.parent.mkdir(parents=True)
    leftover.write_bytes(b"half")
    keep.write_bytes(b"theirs")
    worker = service.LosslessWorker(rig.service, busy_s=0.05, idle_s=0.05)
    worker.start()
    deadline = time.monotonic() + 5
    while leftover.exists() and time.monotonic() < deadline:
        time.sleep(0.05)
    worker.ask_to_stop()
    assert not leftover.exists() and keep.read_bytes() == b"theirs"


def test_the_address_and_the_key_are_saved_together_or_not_at_all(rig: Rig) -> None:
    with rig.db.tx() as conn:
        conn.execute(
            "CREATE TRIGGER stop BEFORE UPDATE ON host_setting WHEN NEW.key = 'lossless.key' BEGIN SELECT RAISE(ABORT, 'stopped'); END"
        )
    with pytest.raises(sqlite3.DatabaseError):
        rig.service.connect("http://elsewhere.invalid:5030", "another-key-000000000000", by="x")
    assert HostSettings(rig.db).get(ADDRESS_KEY) == ADDRESS, "the old key must never stand beside a new address"


def test_a_short_wrong_stretch_is_not_hidden_by_the_songs_average() -> None:
    """Twenty seconds of something else at the end of a three minute song: little over the whole, half the bits there."""
    noise = random.Random(7)
    own = [noise.getrandbits(32) for _ in range(1500)]
    other = own[:-160] + [noise.getrandbits(32) for _ in range(160)]
    whole, worst = sound.difference(own, other)
    assert whole <= sound.MAX_DIFFERENCE and worst > sound.MAX_WINDOW_DIFFERENCE, (whole, worst)
    assert sound.same_sound(own, list(own)) and not sound.same_sound(own, other)


def test_a_slskd_that_is_not_signed_in_keeps_the_people_and_counts_no_refusal(rig: Rig) -> None:
    """After a restart or a sign-in elsewhere slskd cannot ask anybody. That is nobody's refusal: the request waits, and goes on once it is signed in."""
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.slskd.shares("peer-two", REMOTE, flac_bytes())
    rig.service.want(rig.ref, by="pn_owner")
    rig.service.step()  # the search is made
    rig.slskd.logged_in = False
    done = rig.run(4)
    assert done["state"] == "downloading" and "not signed in" in done["words"], done
    assert rig.service.activity()["refusals"] == 0 and rig.slskd.transfers == {}, "nobody was asked"
    rig.clock.now += 20 * 60  # longer than a person is waited for: the wait was not theirs
    assert rig.run(1)["state"] == "downloading"
    rig.slskd.logged_in = True
    done = rig.run(6)
    assert done["state"] == "done", done
    assert rig.service.activity()["refusals"] == 0


def test_a_person_who_cannot_be_asked_is_not_a_refusal(rig: Rig) -> None:
    """Gone offline, or slskd would not take the request: the next person is asked, and nothing is said about sharing."""
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.slskd.refuse.add("peer-one")
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run(8)
    assert done["state"] == "failed" and "would not send this" not in done["words"] and not done["changeShare"], done
    assert rig.service.activity()["refusals"] == 0


def test_a_person_who_says_no_is_counted(rig: Rig) -> None:
    rig.slskd.shares("peer-one", REMOTE, flac_bytes())
    rig.slskd.rejects.add("peer-one")
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run(8)
    assert done["state"] == "failed" and done["words"].startswith("1 person would not send this.")
    assert rig.service.activity()["refusals"] == 1


def test_a_song_limit_nobody_chose_does_not_refuse_a_lossless_file_and_a_chosen_one_is_asked_before_downloading(
    rig: Rig, tmp_path: Path
) -> None:
    settings = Settings(data_dir=tmp_path / "data", music_dir=rig.music, navidrome_url="http://navidrome.invalid", max_file_mb=1)
    rig.service._limits = lambda: read_limits(rig.db, settings)  # noqa: SLF001
    big = flac_bytes() + bytes(2 * 1024 * 1024)
    rig.slskd.shares("peer-one", REMOTE, big, length=LENGTH_S)

    HostSettings(rig.db).put(SONG_MB_KEY, "1", "test")
    rig.service.want(rig.ref, by="pn_owner")
    refused = rig.run()
    assert refused["state"] == "failed" and "biggest song" in refused["words"], refused
    assert list(rig.downloads.rglob("*.flac")) == [], "nothing was downloaded"

    before = read_limits(rig.db, settings)
    HostSettings(rig.db).put(SONG_MB_KEY, "5", "test")
    _try_again(SimpleNamespace(db=rig.db, scheduler=None, lossless=rig.service), before, read_limits(rig.db, settings))  # type: ignore[arg-type]
    rig.run()
    rig.clock.now += 10 * 60  # the same search is not made twice within ten minutes
    again = rig.run()
    assert again["state"] == "done", again["words"]


def test_with_no_song_limit_chosen_a_lossless_file_over_the_keepers_default_is_added(rig: Rig, tmp_path: Path) -> None:
    settings = Settings(data_dir=tmp_path / "data", music_dir=rig.music, navidrome_url="http://navidrome.invalid", max_file_mb=1)
    rig.service._limits = lambda: read_limits(rig.db, settings)  # noqa: SLF001
    rig.slskd.shares("peer-one", REMOTE, flac_bytes() + bytes(2 * 1024 * 1024), length=LENGTH_S)
    rig.service.want(rig.ref, by="pn_owner")
    done = rig.run()
    assert done["state"] == "done", done
