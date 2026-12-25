"""RS1-albumcover: for a music server whose made-up picture is not one of the known files, it is learned by asking for no id."""

from __future__ import annotations

import threading
import time

import httpx
import pytest

from encore_server import navidrome
from encore_server.navidrome import NavidromeClient, NoPicture

MADE_UP = b"RIFF another server's made-up picture" * 4


def picture(content: bytes) -> httpx.Response:
    return httpx.Response(200, headers={"content-type": "image/webp"}, content=content)


def client_of(reference) -> tuple[NavidromeClient, list[str]]:  # type: ignore[no-untyped-def]
    """A client whose music server answers a cover by id with the made-up picture and a cover with no id with [reference]."""
    asked: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.params.get("id"):
            return picture(MADE_UP)
        asked.append("reference")
        return reference()  # type: ignore[no-any-return]

    transport = httpx.Client(transport=httpx.MockTransport(answer))
    return NavidromeClient("http://music.test", "admin", "x", client=transport), asked


def refused(client: NavidromeClient) -> bool:
    try:
        client.cover("al-2", 256)
    except NoPicture:
        return True
    return False


def unreachable() -> httpx.Response:
    raise httpx.ConnectError("refused")


@pytest.mark.parametrize(
    "bad",
    [
        lambda: httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html>sign in</html>"),
        lambda: httpx.Response(200, headers={"content-type": "image/jpeg"}, content=b""),
        lambda: httpx.Response(502),
        unreachable,
    ],
    ids=["a page", "an empty picture", "a 502", "no answer"],
)
def test_only_a_picture_is_remembered_as_the_reference_and_it_is_not_asked_for_every_cover(monkeypatch, bad) -> None:  # type: ignore[no-untyped-def]
    now = [1000.0]
    monkeypatch.setattr(navidrome, "monotonic", lambda: now[0], raising=False)
    answers = [bad]
    client, asked = client_of(lambda: answers[0]())

    assert not refused(client) and not refused(client) and not refused(client)
    assert len(asked) == 1, "a reference that could not be had was asked for again with the very next cover"

    answers[0] = lambda: picture(MADE_UP)
    now[0] += 3600
    assert refused(client), "what came back instead of a picture was remembered for good"


def test_covers_asked_at_the_same_time_ask_for_the_reference_once() -> None:
    def slow() -> httpx.Response:
        time.sleep(0.2)
        return picture(MADE_UP)

    client, asked = client_of(slow)
    start = threading.Barrier(6)
    results: list[bool] = []

    def one() -> None:
        start.wait()
        results.append(refused(client))

    threads = [threading.Thread(target=one) for _ in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert results == [True] * 6
    assert len(asked) == 1
