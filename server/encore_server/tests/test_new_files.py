"""P3-35: new music is told to every connected app, and a quiet music server is asked to look."""

from __future__ import annotations

import asyncio

from encore_server.db import Database
from encore_server.live import Hub
from encore_server.scanner import LibraryLinker, link_library
from tests.test_scanner import FakeLibrary, WatchedLibrary, entry, files, wait_until


def test_a_pass_that_adds_a_library_file_counts_it_and_a_second_pass_counts_none(db: Database) -> None:
    first = link_library(db, FakeLibrary([entry(1)]))
    again = link_library(db, FakeLibrary([entry(1), entry(2)]))
    quiet = link_library(db, FakeLibrary([entry(1), entry(2)]))

    assert first.new_files == 1
    assert again.new_files == 1
    assert quiet.new_files == 0
    assert len(files(db)) == 2


def test_every_connected_person_hears_when_the_link_adds_files(db: Database) -> None:
    told: list[int] = []
    lib = WatchedLibrary([entry(1)])
    linker = LibraryLinker(
        db,
        lib,
        scan_status=lib.scan_status,
        first_after_s=0.0,
        every_s=3600.0,
        watch_s=0.02,
        busy_s=0.02,
        min_gap_s=0.0,
        on_new_files=told.append,
    )
    linker.start()
    try:
        assert wait_until(lambda: len(files(db)) == 1)
        assert wait_until(lambda: told == [1])
        told.clear()

        lib.a_scan_ends_with([entry(1), entry(2)])
        assert wait_until(lambda: len(files(db)) == 2)
        assert wait_until(lambda: told == [1]), "the new file is told once"

        told.clear()
        lib.a_scan_ends_with([entry(1), entry(2)])
        assert not wait_until(lambda: bool(told), 0.3), "a scan that added nothing tells nobody"
    finally:
        linker.stop()


def test_a_music_server_that_has_not_scanned_for_minutes_is_asked_for_a_quick_scan(db: Database) -> None:
    asked: list[bool] = []
    lib = WatchedLibrary([entry(1)])
    lib.status = {"scanning": False, "count": 1, "lastScan": "2020-01-01T00:00:00Z"}
    linker = LibraryLinker(
        db,
        lib,
        scan_status=lib.scan_status,
        start_scan=lambda: asked.append(False) or True,
        first_after_s=0.0,
        every_s=3600.0,
        watch_s=0.02,
        busy_s=0.02,
        min_gap_s=0.0,
        idle_scan_s=0.05,
        wall_clock=lambda: 1_800_000_000.0,
    )
    linker.start()
    try:
        assert wait_until(lambda: len(asked) >= 1), "a stale lastScan asks the music server to look"
        assert asked[0] is False, "the ask is a quick scan, never a full one"
        n = len(asked)
        assert not wait_until(lambda: len(asked) > n, 0.03), "it does not ask again on every look"
    finally:
        linker.stop()


def test_publish_all_reaches_two_people() -> None:
    async def run() -> None:
        hub = Hub()
        a = hub.attach("ann", "phone-a")
        b = hub.attach("bob", "phone-b")
        hub.publish_all({"type": "files.changed", "cursor": "4"})
        await asyncio.sleep(0)
        assert a.queue.get_nowait()["type"] == "files.changed"
        assert b.queue.get_nowait()["type"] == "files.changed"

    asyncio.run(run())
