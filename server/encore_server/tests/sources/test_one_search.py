"""Several asking for a new song at the same moment make one search at YouTube (B-155)."""

from __future__ import annotations

import threading
import time
from concurrent.futures import Future
from pathlib import Path
from typing import Any

import pytest

from encore_server.sources.youtube import source as source_module
from encore_server.sources.youtube.errors import DownloadError
from encore_server.sources.youtube.source import Wanted, YoutubeSource


class SlowSearch:
    """A search that answers only when told to, and counts how often it was asked."""

    def __init__(self, fail: bool = False) -> None:
        self.asked: list[str] = []
        self.answer = threading.Event()
        self.fail = fail

    def resolve_ranked(self, want: Any) -> list[Any]:
        self.asked.append(want.title)
        assert self.answer.wait(5)
        if self.fail:
            raise DownloadError("search_failed", "not answering")
        return []


def song(ref: str, title: str, replaces: str | None = None) -> Wanted:
    return Wanted(ref_id=ref, artist="A", title=title, album=None, duration_s=200, video_id=None, replaces=replaces)


class Watched(Future):  # type: ignore[type-arg]
    """The source's future, telling the test that somebody has come to wait for another one's search."""

    waiting: list[None] = []

    def result(self, timeout: float | None = None) -> Any:
        self.waiting.append(None)
        return super().result(timeout)


@pytest.fixture(autouse=True)
def watched(monkeypatch: pytest.MonkeyPatch) -> None:
    Watched.waiting = []
    monkeypatch.setattr(source_module, "Future", Watched)


def at_once(youtube: YoutubeSource, resolver: SlowSearch, wanted: list[Wanted]) -> list[object]:
    """Every one of [wanted] asks while the first search is still under way; what each got."""
    got: list[object] = [None] * len(wanted)

    def ask(n: int) -> None:
        try:
            got[n] = youtube._candidates(wanted[n])  # noqa: SLF001 - the one door every play, prepare and keep goes through
        except DownloadError as error:
            got[n] = error.code

    threads = [threading.Thread(target=ask, args=(n,)) for n in range(len(wanted))]
    for thread in threads:
        thread.start()
    # No search may answer before every one of them is either searching or waiting for the one that is: a late thread would search for itself and
    # the test would fail by chance on a loaded machine.
    until = time.monotonic() + 4
    while len(resolver.asked) + len(Watched.waiting) < len(wanted):
        assert time.monotonic() < until, (resolver.asked, len(Watched.waiting))
        time.sleep(0.001)
    resolver.answer.set()
    for thread in threads:
        thread.join(5)
    return got


def source(tmp_path: Path, resolver: SlowSearch) -> YoutubeSource:
    return YoutubeSource(tmp_path, resolver=resolver, extractor=object())  # type: ignore[arg-type]


def test_four_asking_for_one_new_song_make_one_search(tmp_path: Path) -> None:
    resolver = SlowSearch()
    youtube = source(tmp_path, resolver)

    got = at_once(youtube, resolver, [song("sr_1", "One")] * 4)

    assert resolver.asked == ["One"] and got == [[], [], [], []]


def test_a_search_that_fails_fails_for_all_of_them_and_is_made_again_later(tmp_path: Path) -> None:
    resolver = SlowSearch(fail=True)
    youtube = source(tmp_path, resolver)

    got = at_once(youtube, resolver, [song("sr_1", "One")] * 3)
    assert resolver.asked == ["One"] and got == ["search_failed"] * 3

    resolver.fail = False
    assert youtube._candidates(song("sr_1", "One")) == []  # noqa: SLF001
    assert resolver.asked == ["One", "One"]


@pytest.mark.parametrize(
    "other",
    [song("sr_2", "Two"), song("sr_1", "One again", replaces="goneUpload1")],
    ids=["another song", "a search for another upload"],
)
def test_another_search_is_not_held_back(tmp_path: Path, other: Wanted) -> None:
    resolver = SlowSearch()
    youtube = source(tmp_path, resolver)

    at_once(youtube, resolver, [song("sr_1", "One"), other])

    assert sorted(resolver.asked) == sorted(["One", other.title])
