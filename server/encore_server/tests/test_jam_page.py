"""The page a Jam link opens in a browser (P4-02, "The lobby: a share link and a QR code").

The promises that matter on a public page whose address holds a code: it looks nothing up (so nothing can be guessed against it and a chat app's preview uses up nothing),
it says nothing about any Jam, it leaks the code to no log, cache or referrer, and it never reaches the music server.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from encore_server import jam_page, jam_store, join_page
from tests.conftest import FakeVerifier
from tests.test_accounts import V1, Rig
from tests.test_api import sign_in
from tests.test_join_page import RecordingMusicServer, make_rig

KEY = "abcdefghij234567klmnopqrst"
NEVER_MADE = "ZZZZZ-ZZZZZ"


def link(code: str, key: str | None = KEY) -> str:
    return f"/encore/jam/{code}" + ("" if key is None else f"?id={key}")


@pytest.fixture()
def music() -> RecordingMusicServer:
    return RecordingMusicServer()


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier, music: RecordingMusicServer) -> Iterator[Rig]:
    yield from make_rig(tmp_path, verifier, music, server_name="Our music")


def begin(rig: Rig) -> tuple[dict[str, str], dict[str, Any]]:
    phone = sign_in(rig.client, device="Phone")
    made = rig.client.post(f"{V1}/jams", headers=phone, json={"plays": True, "ready": True})
    assert made.status_code == 201, made.text
    return phone, made.json()


def test_the_page_says_what_the_link_is_and_how_to_open_it_in_encore(rig: Rig) -> None:
    code = jam_store.new_code()

    answer = rig.client.get(link(code))

    assert answer.status_code == 200
    assert answer.headers["content-type"].startswith("text/html")
    body = answer.text
    assert "A Jam on Our music" in body
    assert f"intent://testserver/encore/jam/{code}?id={KEY}#Intent;scheme=http;package=app.encore.player;end" in body
    assert f"http://testserver/encore/jam/{code}?id={KEY}" in body, "the whole link, to copy and paste in the app"
    assert "you need an account on Our music" in body
    assert "cannot tell whether the Jam is still on" in body


def test_the_server_says_it_has_the_page(rig: Rig) -> None:
    assert "jam-link" in rig.client.get(f"{V1}/info").json()["features"]


def test_a_live_an_ended_and_a_never_made_code_get_the_very_same_page(
    rig: Rig, tmp_path: Path, verifier: FakeVerifier, music: RecordingMusicServer
) -> None:
    phone, made = begin(rig)
    code = made["code"]
    live = rig.client.get(link(code))
    assert rig.client.delete(f"{V1}/jams/{made['jam']['id']}/me", headers=phone).status_code == 200, (
        "the host leaves: the Jam is over"
    )
    ended = rig.client.get(link(code))
    others = make_rig(tmp_path / "other", verifier, music, server_name="Our music")
    never = next(others).client.get(link(code))
    others.close()

    assert live.status_code == ended.status_code == never.status_code == 200
    assert live.content == ended.content == never.content
    # And on one server a code that was never made differs by nothing but itself.
    assert rig.client.get(link(NEVER_MADE)).content == live.content.replace(code.encode(), NEVER_MADE.encode())


def test_the_page_is_answered_without_the_database_being_asked(rig: Rig, monkeypatch: pytest.MonkeyPatch) -> None:
    def asked(*_: Any, **__: Any) -> Any:
        raise AssertionError("the Jam page asked the database")

    db = rig.client.app.state.services.db  # type: ignore[attr-defined]
    monkeypatch.setattr(db, "read", asked)
    monkeypatch.setattr(db, "tx", asked)

    assert rig.client.get(link(NEVER_MADE)).status_code == 200


def test_the_page_says_nothing_about_the_jam(rig: Rig) -> None:
    _, made = begin(rig)

    body = rig.client.get(link(made["code"])).text

    host = made["jam"]["members"][0]["name"]
    assert host and host not in body and "Phone" not in body and made["jam"]["id"] not in body


@pytest.mark.parametrize(
    "address",
    [
        link("ZZZZZ-ZZZZZ", None),
        link("ZZZZZ-ZZZZZ", ""),
        link("ZZZZZ-ZZZZZ", KEY[:-1]),
        link("ZZZZZ-ZZZZZ", KEY + "a"),
        link("ZZZZZ-ZZZZZ", KEY.upper()),
        link("ZZZZZ-ZZZZZ", KEY + "%0A"),
        link("ZZZZZ-ZZZZZ", "%22%3E%3Cscript%3E"),
        link("ZZZZZZZZZZ"),
        link("ZZZZZ-ZZZZ"),
        link("ZZZZZ-ZZZZZZ"),
        link("ZZZZ0-ZZZZZ"),
        link("ZZZZZ-ZZZZZ%0A"),
        link("ZZZZZ-ZZZZ%E2%84%AA"),  # the Kelvin sign: "ignore case" without ASCII takes it for a K
        link("%3Cb%3E-ZZZZZ"),
    ],
)
def test_anything_but_a_whole_jam_link_gets_one_page_that_names_nothing(rig: Rig, address: str) -> None:
    answer = rig.client.get(address)

    assert answer.status_code == 404
    assert answer.text == jam_page.NOT_A_LINK_PAGE
    assert "Our music" not in answer.text
    for name, value in join_page.HEADERS.items():
        assert answer.headers[name] == value


def test_a_code_in_small_letters_is_a_whole_link_too(rig: Rig) -> None:
    assert rig.client.get(link("abcde-fghjk")).status_code == 200


def test_an_address_below_the_page_is_ours_to_say_not_found(rig: Rig, music: RecordingMusicServer) -> None:
    for address in ("/encore/jam", "/encore/jam/", f"/encore/jam/{NEVER_MADE}/more"):
        assert rig.client.get(address).status_code == 404, address
    assert music.asked == []


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_the_answers_carry_the_headers_that_keep_the_code_from_leaking(rig: Rig, method: str) -> None:
    answer = rig.client.request(method, link(NEVER_MADE))

    assert answer.status_code == 200
    for name, value in join_page.HEADERS.items():
        assert answer.headers[name] == value


def test_the_page_loads_and_runs_nothing_and_never_reaches_the_music_server(rig: Rig, music: RecordingMusicServer) -> None:
    body = rig.client.get(link(NEVER_MADE)).text

    assert not re.search(r"<(script|img|iframe|link|object|embed|form|audio|video)\b", body, re.I)
    assert music.asked == []


def test_behind_a_tunnel_the_link_is_written_with_the_scheme_the_visitor_used(rig: Rig) -> None:
    body = rig.client.get(link(NEVER_MADE), headers={"x-forwarded-proto": "https", "host": "music.example.net"}).text

    assert f"https://music.example.net/encore/jam/{NEVER_MADE}?id={KEY}" in body
    assert "scheme=https;package=app.encore.player" in body


def test_a_visitor_is_never_slowed_because_others_asked(rig: Rig) -> None:
    """No limit of its own: it looks nothing up, and where every visitor looks like one address a limit would be everybody's."""
    assert {rig.client.get(link(NEVER_MADE)).status_code for _ in range(60)} == {200}


def test_a_server_name_and_a_host_are_escaped_and_without_a_usable_host_no_link_is_offered() -> None:
    page = jam_page.link_page(server_name='<script>alert("x")</script>', code=NEVER_MADE, key=KEY, origin=None)

    assert "<script>" not in page and "&lt;script&gt;" in page
    assert "intent://" not in page and "http://" not in page
    assert "Copy the link you were sent" in page


@pytest.mark.parametrize("failing", [False, True], ids=["answered", "failed"])
def test_no_log_line_holds_the_code_or_the_address(
    rig: Rig, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch, failing: bool
) -> None:
    if failing:

        def broken(**_: Any) -> str:
            raise RuntimeError("the page broke")

        monkeypatch.setattr(jam_page, "link_page", broken)
    caplog.set_level(logging.DEBUG)
    caplog.clear()

    if failing:
        with pytest.raises(RuntimeError):
            rig.client.get(link(NEVER_MADE))
    else:
        assert rig.client.get(link(NEVER_MADE)).status_code == 200

    # The test's own HTTP client writes the address it asked; the server must not.
    written = [r for r in caplog.records if not r.name.startswith(("httpx", "httpcore"))]
    said = "\n".join(logging.Formatter().format(r) for r in written)
    assert "route=/encore/jam/{code}" in said, "the request was written down, by the route's own pattern"
    assert NEVER_MADE not in said and KEY not in said
