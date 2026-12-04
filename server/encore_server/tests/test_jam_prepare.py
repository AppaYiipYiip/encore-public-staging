"""The Jam's next songs are made ready by the server when the queue changes (B-157): the phones ask only when they load a song."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.conftest import resolve, song
from tests.test_api import sign_in
from tests.test_jam_routes import press, start


class Asked:
    """The scheduler as the Jam's routes see it: what was asked to be made ready, in order."""

    def __init__(self, handles: bool = True, fails: bool = False) -> None:
        self.refs: list[str] = []
        self._handles, self._fails = handles, fails

    def handles(self, kind: str) -> bool:
        return self._handles and kind == "prepare"

    def submit(self, kind: str, ref: str, person: str | None, *, conn: Any = None) -> str:
        assert kind == "prepare" and person
        if self._fails:
            raise RuntimeError("the queue is broken")
        self.refs.append(ref)
        return "wk"

    def take(self) -> list[str]:
        taken, self.refs = self.refs, []
        return taken


@pytest.fixture()
def queue(client: TestClient) -> Iterator[Asked]:
    services = client.app.state.services  # type: ignore[attr-defined]
    kept, asked = services.scheduler, Asked()
    services.scheduler = asked
    yield asked
    services.scheduler = kept


def songs(client: TestClient, count: int) -> list[str]:
    return [str(resolve(client, "marwa", song(f"Song {i}"))[0]["id"]) for i in range(count)]


class Jam:
    def __init__(self, client: TestClient, refs: list[str], index: int = 0) -> None:
        self.client, self.phone, self.presses = client, sign_in(client, device="Phone"), 0
        made = start(client, self.phone, start={"refs": refs, "index": index, "posMs": 0, "playing": True})
        self.state = made["jam"]

    def press(self, op: str, **params: Any) -> None:
        self.presses += 1
        answer = press(self.client, self.phone, self.state["id"], self.state["rev"], op, key=f"op-{self.presses:08d}", **params)
        assert answer.status_code == 200, answer.text
        self.state = answer.json()["jam"]

    def entry(self) -> int:
        return int(self.state["queue"][self.state["index"]]["entry"])


def test_a_jam_begins_with_its_next_two_songs_asked_for(client: TestClient, queue: Asked) -> None:
    refs = songs(client, 5)
    Jam(client, refs, index=1)

    assert queue.take() == refs[2:4]


def test_a_song_added_to_play_next_is_asked_for_at_once_and_only_it(client: TestClient, queue: Asked) -> None:
    refs = songs(client, 4)
    jam = Jam(client, refs[:3])
    queue.take()

    jam.press("add", ref=refs[3], at="next")

    assert queue.take() == [refs[3]]


def test_only_what_has_just_become_next_is_asked_for(client: TestClient, queue: Asked) -> None:
    refs = songs(client, 6)
    jam = Jam(client, refs[:5])
    queue.take()

    jam.press("add", ref=refs[5], at="end")
    jam.press("pause")
    jam.press("seek", entry=jam.entry(), posMs=3_000)
    jam.press("play")
    assert queue.take() == [], "nothing that follows has changed"

    jam.press("next", entry=jam.entry())
    assert queue.take() == [refs[3]], "the second song after the new one"


def test_repeat_follows_the_queue_round_and_one_song_repeating_asks_for_nothing(client: TestClient, queue: Asked) -> None:
    refs = songs(client, 4)
    jam = Jam(client, refs, index=3)
    assert queue.take() == []

    jam.press("setRepeat", mode="all")
    assert queue.take() == refs[:2]

    jam.press("setRepeat", mode="one")
    jam.press("next", entry=jam.entry())
    assert queue.take() == []


@pytest.mark.parametrize(
    "scheduler", [Asked(handles=False), Asked(fails=True)], ids=["nobody makes songs ready", "the queue fails"]
)
def test_a_press_never_fails_for_it(client: TestClient, queue: Asked, scheduler: Asked) -> None:
    refs = songs(client, 3)
    jam = Jam(client, refs[:1])
    client.app.state.services.scheduler = scheduler  # type: ignore[attr-defined]

    jam.press("add", ref=refs[1], at="next")

    assert [e["ref"] for e in jam.state["queue"]] == refs[:2] and scheduler.refs == []
