"""The request body limit (AUDIT B9): a declared length over the limit is refused at once, and a length too long to be a
number is refused as too big, never raised as a 500 by the middleware (the same unguarded parsing as F-B21)."""

from __future__ import annotations

import asyncio
from typing import Any


def through(headers: list[tuple[bytes, bytes]]) -> tuple[list[dict[str, Any]], int]:
    """One request through the middleware: what it sent, and how many times the app was reached."""
    from encore_server.bodylimit import BodyLimit

    reached = 0
    sent: list[dict[str, Any]] = []

    async def app(scope: Any, receive: Any, send: Any) -> None:
        nonlocal reached
        reached += 1

    async def receive() -> dict[str, Any]:
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message: dict[str, Any]) -> None:
        sent.append(message)

    scope = {"type": "http", "path": "/encore/api/v1/info", "headers": headers}
    asyncio.run(BodyLimit(app)(scope, receive, send))
    return sent, reached


def test_a_content_length_of_thousands_of_digits_is_refused_as_too_big() -> None:
    sent, reached = through([(b"content-length", b"9" * 5000)])

    assert reached == 0, "the app is never asked to read it"
    assert sent[0]["status"] == 413


def test_a_length_over_the_limit_is_refused_and_one_under_it_is_passed_on() -> None:
    from encore_server.bodylimit import API_LIMIT

    refused, not_reached = through([(b"content-length", str(API_LIMIT + 1).encode())])
    small, reached = through([(b"content-length", b"10")])

    assert refused[0]["status"] == 413 and not_reached == 0
    assert small == [] and reached == 1
