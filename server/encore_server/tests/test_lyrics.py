"""Lyrics on the server (REQ-PLR-15, docs/23 section 3, docs/11 ADR-R38): the phone stops asking LRCLIB itself, so a web or any other client
gets the same words, the person's address and what they play stay off a third party's logs, and one place remembers a miss sensibly (AUDIT F22:
the phone remembered "no lyrics" for a whole day even for a song that came out an hour ago).

LRCLIB is never really asked: a test gives the service a fake transport and counts what it was asked.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import refs
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.errors import ApiError
from encore_server.lyrics import (
    MAX_RESPONSE_BYTES,
    PLAIN_LOOK_AGAIN_S,
    USER_AGENT,
    LyricsBusy,
    LyricsService,
    parse_lrc,
)
from tests.conftest import FakeVerifier, creds, resolve, song

V1 = "/encore/api/v1"

SYNCED = "[ar:Radiohead]\n[00:12.50]First line\n[00:20.5][01:05.25]Chorus line\n[00:30.000]\n[00:41]Last line"
PLAIN = "[ar:Someone]\nLine one\nLine two\n\n\nLine three\n\n"
TAG_SHEET = "Artist: Pink Floyd\nAlbum: The Dark Side of the Moon\nTitle: Any Colour You Like"


class FakeLrclib:
    """What LRCLIB would answer: `exact` for /get (None = 404), `found` for /search; every question is written down."""

    def __init__(self) -> None:
        self.exact: dict[str, Any] | None = None
        self.found: list[dict[str, Any]] = []
        self.down: int | None = None  # an HTTP status to fail with, or None
        self.huge = False  # an answer past the size bound
        self.calls: list[tuple[str, dict[str, str]]] = []
        self.headers: list[httpx.Headers] = []
        self.gate: threading.Event | None = None
        self.entered = threading.Event()

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append((request.url.path, dict(request.url.params)))
        self.headers.append(request.headers)
        self.entered.set()
        if self.gate is not None:
            self.gate.wait(5)
        if self.down is not None:
            return httpx.Response(self.down, text="down")
        if self.huge:
            # Valid JSON that would be lyrics if it were not far past the bound.
            return httpx.Response(200, json={"plainLyrics": "x" * (MAX_RESPONSE_BYTES + 1), "duration": 318})
        if request.url.path.endswith("/get"):
            return (
                httpx.Response(404, json={"message": "not found"}) if self.exact is None else httpx.Response(200, json=self.exact)
            )
        return httpx.Response(200, json=self.found)

    @property
    def paths(self) -> list[str]:
        return [path.rsplit("/", 1)[-1] for path, _ in self.calls]

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handle), base_url="https://lrclib.net/api")


class Rig:
    def __init__(self, client: TestClient, lrclib: FakeLrclib, clock: list[float], service: LyricsService) -> None:
        self.client, self.lrclib, self.clock, self.service = client, lrclib, clock, service

    def ref(self, **extra: object) -> str:
        return str(resolve(self.client, "marwa", song(**extra))[0]["id"])  # type: ignore[arg-type]

    def ask(self, ref_id: str, user: str = "marwa", **params: str) -> httpx.Response:
        return self.client.get(f"{V1}/refs/{ref_id}/lyrics", params={**creds(user), **params})


def make_settings(tmp_path: Path, **more: object) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "m",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        **more,  # type: ignore[arg-type]
    )


@pytest.fixture()
def rig(tmp_path: Path) -> Iterator[Rig]:
    lrclib = FakeLrclib()
    clock = [1_000_000.0]
    app = create_app(make_settings(tmp_path), verifier=FakeVerifier(), lyrics_client=lrclib.client())
    with TestClient(app) as client:
        service = LyricsService(app.state.services.db, lrclib.client(), clock=lambda: clock[0])
        app.state.services.lyrics = service
        client.get(f"{V1}/me", params=creds("marwa"))  # the first person is the owner
        yield Rig(client, lrclib, clock, service)


# ------------------------------------------------------------------------------------------------ reading the words


def test_synced_lyrics_become_timed_lines_in_order_with_every_stamp_of_a_line() -> None:
    kind, body = parse_lrc(SYNCED)

    assert kind == "synced"
    assert body == [
        {"ms": 12500, "text": "First line"},
        {"ms": 20500, "text": "Chorus line"},
        {"ms": 30000, "text": ""},
        {"ms": 41000, "text": "Last line"},
        {"ms": 65250, "text": "Chorus line"},
    ]


@pytest.mark.parametrize(
    ("stamp", "ms"), [("[00:01.5]", 1500), ("[00:01.50]", 1500), ("[00:01.500]", 1500), ("[00:01.25]", 1250), ("[00:01]", 1000)]
)
def test_the_fraction_of_a_second_is_read_as_a_fraction(stamp: str, ms: int) -> None:
    assert parse_lrc(f"{stamp}la")[1] == [{"ms": ms, "text": "la"}]


def test_plain_lyrics_keep_their_stanzas_and_lose_their_header_tags() -> None:
    kind, body = parse_lrc(PLAIN)

    assert kind == "plain"
    assert body == "Line one\nLine two\n\nLine three"


def test_a_sheet_of_the_songs_own_details_is_no_lyrics() -> None:
    """R1-3: the catalogue holds "Artist / Album / Title" as the lyrics of an instrumental; the player says so instead of showing a poem."""
    assert parse_lrc(TAG_SHEET)[0] == "none"
    assert parse_lrc("")[0] == "none"


# ------------------------------------------------------------------------------------------------ asking LRCLIB


def test_the_exact_answer_is_used_and_lrclib_is_told_only_what_it_needs(rig: Rig) -> None:
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "plainLyrics": "x", "duration": 318}
    ref = rig.ref()

    answer = rig.ask(ref)

    assert answer.status_code == 200
    body = answer.json()
    assert body["kind"] == "synced" and body["source"] == "lrclib" and body["lines"][0] == {"ms": 12500, "text": "First line"}
    assert "serverTime" in body
    assert rig.lrclib.paths == ["get"]
    assert rig.lrclib.calls[0][1] == {
        "track_name": "Weird Fishes / Arpeggi",
        "artist_name": "Radiohead",
        "album_name": "In Rainbows",
        "duration": "318",
    }, "artist, title, album and length - never a person, an address or a ref id"


def test_a_plain_exact_answer_is_upgraded_when_a_synced_one_of_the_same_length_exists(rig: Rig) -> None:
    rig.lrclib.exact = {"plainLyrics": PLAIN, "duration": 318}
    rig.lrclib.found = [{"syncedLyrics": SYNCED, "duration": 319}, {"plainLyrics": PLAIN, "duration": 318}]

    body = rig.ask(rig.ref()).json()

    assert rig.lrclib.paths == ["get", "search"]
    assert body["kind"] == "synced"


def test_nothing_about_the_person_or_the_install_leaves_with_the_question(rig: Rig) -> None:
    """Privacy: the software's own name in the User-Agent, and no login, cookie or ref id."""
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    ref = rig.ref()

    rig.ask(ref)

    headers = rig.lrclib.headers[0]
    assert headers["user-agent"] == USER_AGENT
    assert "authorization" not in headers and "cookie" not in headers
    assert not any(ref in value for value in headers.values())


def test_without_an_exact_answer_the_search_takes_the_synced_entry_nearest_in_length_and_skips_other_versions(
    rig: Rig,
) -> None:
    rig.lrclib.found = [
        {"syncedLyrics": "[00:01.00]live", "duration": 358},  # a live cut: 40 s off
        {"syncedLyrics": "[00:01.00]near", "duration": 321},
        {"syncedLyrics": "[00:01.00]nearest", "duration": 318},
        {"plainLyrics": "plain only", "duration": 318},
    ]

    body = rig.ask(rig.ref()).json()

    assert rig.lrclib.paths == ["get", "search"]
    assert body["kind"] == "synced" and body["lines"] == [{"ms": 1000, "text": "nearest"}]


def test_an_entry_of_another_length_is_not_this_song(rig: Rig) -> None:
    """A live cut, a remix, a different song with the same title: wrong words are worse than no words."""
    rig.lrclib.found = [{"syncedLyrics": "[00:01.00]live", "duration": 358}, {"plainLyrics": "remix", "duration": 280}]

    assert rig.ask(rig.ref()).json()["kind"] == "none"


def test_only_a_plain_entry_of_the_right_length_gives_plain_lyrics(rig: Rig) -> None:
    rig.lrclib.found = [{"plainLyrics": "wrong version", "duration": 400}, {"plainLyrics": PLAIN, "duration": 320}]

    body = rig.ask(rig.ref()).json()

    assert body["kind"] == "plain" and body["text"] == "Line one\nLine two\n\nLine three"


def test_an_instrumental_is_said_to_be_one(rig: Rig) -> None:
    rig.lrclib.exact = {"instrumental": True, "syncedLyrics": None, "plainLyrics": None, "duration": 318}

    assert rig.ask(rig.ref()).json()["kind"] == "instrumental"


def test_a_tag_sheet_from_lrclib_is_no_lyrics(rig: Rig) -> None:
    rig.lrclib.exact = {"plainLyrics": TAG_SHEET, "duration": 318}

    assert rig.ask(rig.ref()).json()["kind"] == "none"


# ------------------------------------------------------------------------------------------------ remembering (F22)


def test_an_answer_is_asked_for_once_and_then_remembered(rig: Rig) -> None:
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    ref = rig.ref()

    first, second = rig.ask(ref).json(), rig.ask(ref).json()

    assert rig.lrclib.paths == ["get"], "the second question never reached LRCLIB"
    assert first["lines"] == second["lines"]


def test_a_miss_is_remembered_for_an_hour_then_longer_each_time_never_more_than_a_week(rig: Rig) -> None:
    ref = rig.ref()
    pauses = [3600, 6 * 3600, 24 * 3600, 7 * 24 * 3600, 7 * 24 * 3600]
    for pause in pauses:
        before = len(rig.lrclib.calls)
        assert rig.ask(ref).json()["kind"] == "none"
        asked = len(rig.lrclib.calls) - before
        assert asked == 2, "a fresh look is the exact question and the search"
        rig.clock[0] += pause - 60
        assert rig.ask(ref).json()["kind"] == "none"
        assert len(rig.lrclib.calls) - before == asked, f"{pause} s later (minus a minute) LRCLIB is still not asked"
        rig.clock[0] += 61


def test_a_song_that_gets_lyrics_after_a_miss_is_found_when_the_pause_is_over(rig: Rig) -> None:
    """The F22 case: a release is a day old, LRCLIB has no entry at first. The phone waited a whole day; the server asks again within the hour."""
    ref = rig.ref()
    assert rig.ask(ref).json()["kind"] == "none"
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    rig.clock[0] += 3601

    assert rig.ask(ref).json()["kind"] == "synced"


def test_a_person_can_ask_again_at_once_but_not_more_than_once_a_minute(rig: Rig) -> None:
    ref = rig.ref()
    rig.ask(ref)
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}

    too_soon = rig.ask(ref, refresh="true").json()
    rig.clock[0] += 61
    after_a_minute = rig.ask(ref, refresh="true").json()

    assert too_soon["kind"] == "none", "asking again straight away is not passed on to LRCLIB"
    assert after_a_minute["kind"] == "synced", "after a minute 'Try again' does ask, whatever the pause says"


def test_a_plain_answer_is_looked_at_again_after_two_weeks_for_a_synced_one(rig: Rig) -> None:
    rig.lrclib.exact = {"plainLyrics": PLAIN, "duration": 318}
    ref = rig.ref()
    assert rig.ask(ref).json()["kind"] == "plain"
    calls = len(rig.lrclib.calls)

    rig.clock[0] += 13 * 24 * 3600
    assert rig.ask(ref).json()["kind"] == "plain" and len(rig.lrclib.calls) == calls

    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    rig.clock[0] += 2 * 24 * 3600
    assert rig.ask(ref).json()["kind"] == "synced"


# ------------------------------------------------------------------------------------------------ when LRCLIB is not there


@pytest.mark.parametrize("status", [500, 503, 429])
def test_when_lrclib_is_down_the_answer_says_so_and_nothing_is_remembered(rig: Rig, status: int) -> None:
    rig.lrclib.down = status
    ref = rig.ref()

    failed = rig.ask(ref)
    rig.lrclib.down = None
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    recovered = rig.ask(ref)

    assert failed.status_code == 502 and failed.json()["error"]["code"] == "source_unreachable"
    assert failed.json()["error"]["retryable"] is True
    assert "did not answer" in failed.json()["error"]["message"], "its own sentence, not the default one that names YouTube"
    assert recovered.json()["kind"] == "synced", "a failed look is not a miss: it is asked again at once"


def test_a_lrclib_that_does_not_answer_in_time_is_a_failed_look_not_a_miss(rig: Rig) -> None:
    def never(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("too slow", request=request)

    service = LyricsService(
        rig.service._db, httpx.Client(transport=httpx.MockTransport(never), base_url="https://lrclib.net/api")
    )  # noqa: SLF001
    rig.client.app.state.services.lyrics = service  # type: ignore[attr-defined]

    assert rig.ask(rig.ref()).status_code == 502


def test_an_answer_too_large_to_be_lyrics_is_a_failed_look_not_a_miss(rig: Rig) -> None:
    """A broken or hostile service cannot fill this server's memory, and its giant answer is never kept as "no lyrics"."""
    ref = rig.ref()
    rig.lrclib.huge = True

    failed = rig.ask(ref)

    assert failed.status_code == 502
    rig.lrclib.huge = False
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    assert rig.ask(ref).json()["kind"] == "synced", "nothing was remembered"


class _Drip(httpx.SyncByteStream):
    """An answer that arrives a piece at a time, each piece inside the read timeout: only a total deadline ends it."""

    def __init__(self, pieces: int, pause: float) -> None:
        self.pieces, self.pause = pieces, pause

    def __iter__(self) -> Iterator[bytes]:
        for _ in range(self.pieces):
            time.sleep(self.pause)
            yield b" "

    def close(self) -> None:
        pass


class _DripTransport(httpx.BaseTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, stream=_Drip(30, 0.1))  # three seconds in all


def test_a_dripping_answer_cannot_hold_a_look_past_the_deadline(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The deadline is for the WHOLE look, not for each read: a service that sends one byte every so often is given up on."""
    monkeypatch.setattr("encore_server.lyrics.DEADLINE_S", 0.5)
    service = LyricsService(
        rig.service._db,
        httpx.Client(transport=_DripTransport(), base_url="https://lrclib.net/api"),  # noqa: SLF001
    )
    rig.client.app.state.services.lyrics = service  # type: ignore[attr-defined]

    started = time.monotonic()
    answer = rig.ask(rig.ref())
    elapsed = time.monotonic() - started

    assert answer.status_code == 502
    assert elapsed < 2.0, "one total deadline ends the look; without it the drip is read for all three seconds"


# ------------------------------------------------------------------------------------------------ many at once


def test_two_people_asking_for_the_same_new_song_cause_one_question_to_lrclib(rig: Rig) -> None:
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    rig.lrclib.gate = threading.Event()
    ref_id = rig.ref()
    with rig.service._db.read() as conn:  # noqa: SLF001
        ref = refs.get_ref(conn, ref_id)
    answers: list[dict[str, Any]] = []

    def ask() -> None:
        answers.append(rig.service.get(ref))

    threads = [threading.Thread(target=ask) for _ in range(2)]
    threads[0].start()
    assert rig.lrclib.entered.wait(5), "the first question is on its way"
    threads[1].start()
    # Only when the second person is registered as waiting for this very song is LRCLIB allowed to answer; a moment is then left for a
    # server without the one-question rule to (wrongly) send a second question, so the second person cannot have arrived after the answer.
    deadline = time.monotonic() + 5
    while rig.service._inflight.get(ref_id, [None, 0])[1] < 2 and time.monotonic() < deadline:  # noqa: SLF001
        time.sleep(0.01)
    assert rig.service._inflight.get(ref_id, [None, 0])[1] == 2, "the second person is waiting for the same song"  # noqa: SLF001
    time.sleep(0.3)
    rig.lrclib.gate.set()
    for thread in threads:
        thread.join(5)

    assert len(answers) == 2 and answers[0]["kind"] == answers[1]["kind"] == "synced"
    assert rig.lrclib.paths == ["get"], "the second person waited for the first one's answer"


def test_a_hanging_service_holds_only_a_few_looks_and_the_rest_try_later(rig: Rig) -> None:
    """The route runs on the server's worker threads: a service that never answers must not take one thread per person."""
    rig.lrclib.gate = threading.Event()
    refs = [rig.ref(title=f"Song {i}") for i in range(8)]
    answers: dict[str, int] = {}

    def ask(ref_id: str) -> None:
        answers[ref_id] = rig.ask(ref_id).status_code

    threads = [threading.Thread(target=ask, args=(ref,)) for ref in refs]
    for thread in threads:
        thread.start()
    assert rig.lrclib.entered.wait(5), "the first question is on its way"
    time.sleep(0.5)  # every other caller has had its chance to enter
    entered = len(rig.lrclib.calls)
    rig.lrclib.gate.set()
    for thread in threads:
        thread.join(15)

    assert entered <= 2, "no more outside looks than the bound, however many people ask"
    assert list(answers.values()).count(503) >= 5, "the rest is told to try later at once, not left waiting"


def test_a_waiter_that_gives_up_as_the_look_ends_gives_the_songs_place_back(rig: Rig) -> None:
    """The narrow moment: the wait runs out just after the look finished. A place that is not given back is lost until the server restarts,
    and two of them would make every new look "busy"."""
    service = rig.service
    lead = service._single_flight("sr_1")  # noqa: SLF001
    assert lead.__enter__() == "lead"
    slot = service._inflight["sr_1"]  # noqa: SLF001
    real = slot[0]

    class GivesUpAsTheLookEnds:
        def acquire(self, timeout: float = -1) -> bool:
            lead.__exit__(None, None, None)
            return False

        def release(self) -> None:
            real.release()

    slot[0] = GivesUpAsTheLookEnds()
    with pytest.raises(LyricsBusy), service._single_flight("sr_1"):  # noqa: SLF001
        pass

    assert service._inflight == {} and service._looks == 0 and service._waiting == 0  # noqa: SLF001


@pytest.mark.parametrize("why", ["resting", "over the limit"])
def test_words_on_record_are_given_when_a_newer_look_cannot_be_made(rig: Rig, why: str) -> None:
    rig.lrclib.exact = {"plainLyrics": PLAIN, "duration": 318}
    ref_id = rig.ref()
    assert rig.ask(ref_id).json()["kind"] == "plain"
    rig.clock[0] += PLAIN_LOOK_AGAIN_S + 1  # due again: the server would look for a synced copy
    with rig.service._db.read() as conn:  # noqa: SLF001
        ref = refs.get_ref(conn, ref_id)
    charge = None
    if why == "resting":
        rig.service._rest_until = rig.clock[0] + 60  # noqa: SLF001
    else:

        def charge() -> None:
            raise ApiError("rate_limited", "That is a lot of lyrics at once.", retry_after_ms=5000)

    asked = len(rig.lrclib.calls)

    answer = rig.service.get(ref, charge=charge)

    assert answer["kind"] == "plain" and answer["text"], "the words the server already holds are never withheld"
    assert len(rig.lrclib.calls) == asked


def test_a_busy_answer_says_when_to_come_back(rig: Rig) -> None:
    """A phone fetching the lyrics of its downloads puts the song back only when it is told how long to wait."""
    rig.service._looks = 2  # noqa: SLF001

    refused = rig.ask(rig.ref())

    assert refused.status_code == 503 and refused.json()["error"]["retryAfterMs"] > 0


def test_other_requests_answer_while_many_lyrics_calls_hang(rig: Rig) -> None:
    """A hanging lyrics service must not stall the whole server: the calls that may not be served are refused at once."""
    rig.lrclib.gate = threading.Event()
    ref_id = rig.ref()
    threads = [threading.Thread(target=lambda: rig.ask(ref_id)) for _ in range(50)]
    for thread in threads:
        thread.start()
    time.sleep(0.5)  # let them pile up on the one song
    release = threading.Timer(3.0, rig.lrclib.gate.set)  # so a server without the bound still finishes
    release.start()
    started = time.monotonic()
    info = rig.client.get(f"{V1}/info")
    elapsed = time.monotonic() - started
    rig.lrclib.gate.set()
    for thread in threads:
        thread.join(15)
    release.cancel()

    assert info.status_code == 200
    assert elapsed < 2.0, f"another route answered after {elapsed:.1f} s: the hanging looks occupy the pool"


# ------------------------------------------------------------------------------------------------ the limits


def test_one_person_cannot_cause_endless_outside_looks(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    """The same in-memory limiter as the catalogue: one person's outside looks a minute. A remembered answer costs none, and a refused look
    asks LRCLIB nothing."""
    monkeypatch.setattr("encore_server.routes.lyrics.LYRICS_PER_MINUTE", 2)
    first, second = rig.ref(title="First song"), rig.ref(title="Second song")
    assert rig.ask(first).json()["kind"] == "none"
    assert rig.ask(second).json()["kind"] == "none"
    calls = len(rig.lrclib.calls)

    refused = rig.ask(rig.ref(title="Third song"))

    assert refused.status_code == 429 and refused.json()["error"]["code"] == "rate_limited"
    assert refused.json()["error"]["retryAfterMs"] is not None
    assert len(rig.lrclib.calls) == calls, "the refused look asked LRCLIB nothing"
    assert rig.ask(first).status_code == 200, "a remembered answer is still served"


def test_after_three_failed_looks_the_service_rests(rig: Rig) -> None:
    """Like the catalogue's breaker: a service that keeps failing is left alone for a while, and the answer says how long."""
    rig.lrclib.down = 500
    for i in range(3):
        assert rig.ask(rig.ref(title=f"Failing song {i}")).status_code == 502
    calls = len(rig.lrclib.calls)

    resting = rig.ask(rig.ref(title="One more"))

    assert resting.status_code == 503 and resting.json()["error"]["code"] == "source_busy"
    assert (resting.json()["error"]["retryAfterMs"] or 0) > 0
    assert len(rig.lrclib.calls) == calls, "a resting service is not asked"
    rig.clock[0] += 61
    rig.lrclib.down = None
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    assert rig.ask(rig.ref(title="One more")).json()["kind"] == "synced", "the rest ends and the service is tried again"


def test_a_song_merged_away_asks_for_the_survivor(rig: Rig) -> None:
    """A phone may still name the id of a song that was merged into another (N-11): the route follows the merge like every ref route."""
    survivor = rig.ref(title="The Song")
    merged_away = rig.ref(title="Another Song")
    rig.lrclib.exact = {"syncedLyrics": SYNCED, "duration": 318}
    assert rig.ask(survivor).json()["kind"] == "synced"
    with rig.service._db.tx() as conn:  # noqa: SLF001
        conn.execute("INSERT INTO ref_merge (old_id, into_id, at) VALUES (?, ?, ?)", (merged_away, survivor, 1))
    calls = len(rig.lrclib.calls)

    answer = rig.ask(merged_away)

    assert answer.status_code == 200 and answer.json()["kind"] == "synced"
    assert len(rig.lrclib.calls) == calls, "the survivor's answer is used, nothing is asked again"
    with rig.service._db.read() as conn:  # noqa: SLF001
        rows = [r["ref"] for r in conn.execute("SELECT ref FROM lyrics")]
    assert rows == [survivor], "no answer is kept under the id that no longer exists"


# ------------------------------------------------------------------------------------------------ the switch


def test_the_lyrics_switch_reaches_the_container_and_the_settings() -> None:
    """`ENCORE_LYRICS` is read like the other Host switches, and the compose file passes it in: without that line a Host's
    ENCORE_LYRICS=0 in .env would do nothing in Docker."""
    assert Settings.from_env({"ENCORE_LYRICS": "0"}).lyrics is False
    assert Settings.from_env({"ENCORE_LYRICS": "1"}).lyrics is True
    compose = (Path(__file__).resolve().parents[1] / "deploy" / "compose.yaml").read_text(encoding="utf-8")
    assert "ENCORE_LYRICS: ${ENCORE_LYRICS:-1}" in compose


def test_the_feature_is_listed_when_the_add_on_is_on(rig: Rig) -> None:
    assert "lyrics" in rig.client.get(f"{V1}/info").json()["features"]


def test_switched_off_no_request_leaves_the_house_and_the_app_is_not_offered_it(tmp_path: Path) -> None:
    lrclib = FakeLrclib()
    app = create_app(make_settings(tmp_path, lyrics=False), verifier=FakeVerifier(), lyrics_client=lrclib.client())
    with TestClient(app) as client:
        assert "lyrics" not in client.get(f"{V1}/info").json()["features"]
        ref = resolve(client, "marwa", song())[0]["id"]

        answer = client.get(f"{V1}/refs/{ref}/lyrics", params=creds("marwa"))

        assert answer.status_code == 404
        assert answer.json()["error"]["details"]["reason"] == "lyrics_off"
        assert lrclib.calls == [], "the Host switched it off: nothing is asked outside"

        again = client.get(f"{V1}/refs/{ref}/lyrics", params={**creds("marwa"), "refresh": "true"})

        assert again.status_code == 404 and again.json()["error"]["details"]["reason"] == "lyrics_off"
        assert lrclib.calls == [], "not even 'Try again' opens a request on a server with the add-on off"


# ------------------------------------------------------------------------------------------------ who may ask


def test_no_login_no_lyrics(rig: Rig) -> None:
    ref = rig.ref()

    assert rig.client.get(f"{V1}/refs/{ref}/lyrics").status_code == 401
    assert rig.lrclib.calls == []


def test_a_song_the_server_does_not_know_is_not_found_and_not_asked_about(rig: Rig) -> None:
    answer = rig.ask("sr_doesnotexist0000000000")

    assert answer.status_code == 404 and answer.json()["error"]["code"] == "not_found", "our answer, not a missing route"
    assert rig.lrclib.calls == []


def test_a_locked_person_gets_nothing(rig: Rig) -> None:
    ref = rig.ref()
    rig.client.get(f"{V1}/me", params=creds("nina"))
    nina = next(p for p in rig.client.get(f"{V1}/people", params=creds("marwa")).json()["items"] if p["username"] == "nina")["id"]
    assert rig.client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True}).status_code == 200

    assert rig.ask(ref, user="nina").status_code == 403
    assert rig.lrclib.calls == []
