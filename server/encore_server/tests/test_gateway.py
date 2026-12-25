"""The gateway: one address. `/encore/*` is ours, everything else is passed on to the music server unchanged, with Range, as it arrives."""

from __future__ import annotations

import ipaddress
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi import FastAPI, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.netaddr import OwnNetwork
from tests.conftest import FakeVerifier, creds

AUDIO = bytes(range(256)) * 400


def made_up_address(*octets: int) -> str:
    """A test address written as numbers: no real network is meant, and the privacy rule keeps an address out of the source."""
    return str(ipaddress.ip_address(bytes(octets)))


def music_server() -> FastAPI:
    """Stands in for Navidrome: the pieces of its surface the app uses."""
    app = FastAPI()
    seen: list[dict[str, str]] = []
    app.state.seen = seen

    @app.get("/")
    def own_page() -> HTMLResponse:
        """The music server's own web page, which a visitor the Host let in reaches through the gateway."""
        seen.append({"path": "/"})
        return HTMLResponse("<h1>the music server's own page</h1>")

    @app.get("/rest/ping.view")
    def ping(request: Request) -> dict[str, object]:
        seen.append(dict(request.headers) | {"query": request.url.query})
        return {"subsonic-response": {"status": "ok", "version": "1.16.1"}}

    @app.api_route("/rest/stream.view", methods=["GET", "HEAD"])
    def stream(request: Request) -> Response:
        header = request.headers.get("range")
        match = re.fullmatch(r"bytes=(\d+)-(\d*)", header or "")
        if not match:
            return Response(AUDIO, media_type="audio/ogg", headers={"Accept-Ranges": "bytes"})
        start = int(match.group(1))
        end = int(match.group(2)) if match.group(2) else len(AUDIO) - 1
        return Response(
            AUDIO[start : end + 1],
            status_code=206,
            media_type="audio/ogg",
            headers={"Content-Range": f"bytes {start}-{end}/{len(AUDIO)}", "Accept-Ranges": "bytes"},
        )

    app.state.first_account_calls = []

    @app.api_route("/auth/createAdmin", methods=["GET", "POST"])
    async def create_admin(request: Request) -> dict[str, str]:
        """The music server's "make the first administrator" call, which a server with no account at all grants to whoever asks."""
        app.state.first_account_calls.append(request.url.path)
        return {"token": "a stranger is now the administrator"}

    @app.post("/auth/login")
    def sign_in() -> dict[str, str]:
        return {"token": "t"}

    @app.post("/api/user/echo")
    async def echo(request: Request) -> dict[str, object]:
        return {"got": (await request.body()).decode(), "type": request.headers.get("content-type")}

    @app.post("/rest/echo.view")
    async def rest_echo(request: Request) -> dict[str, object]:
        return {"got": (await request.body()).decode(), "type": request.headers.get("content-type")}

    @app.get("/rest/gone.view")
    def gone() -> Response:
        return Response("nope", status_code=404)

    return app


@contextmanager
def open_rig(tmp_path: Path, verifier: FakeVerifier, **settings: Any) -> Iterator[tuple[TestClient, FastAPI]]:
    """The app in front of the stand-in music server; [settings] are the Settings fields a test wants different."""
    upstream = music_server()
    config = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://music.test", youtube=False, **settings
    )
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=upstream), timeout=5)
    with TestClient(create_app(config, verifier=verifier, gateway_client=client)) as test_client:
        yield test_client, upstream


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier) -> Iterator[tuple[TestClient, FastAPI]]:
    with open_rig(tmp_path, verifier) as pair:
        yield pair


def test_a_subsonic_call_reaches_the_music_server_with_its_query_untouched(rig: tuple[TestClient, FastAPI]) -> None:
    client, upstream = rig

    response = client.get("/rest/ping.view?u=marwa&t=abc&s=def&v=1.16.1&c=encore&f=json")

    assert response.status_code == 200 and response.json()["subsonic-response"]["status"] == "ok"
    assert upstream.state.seen[0]["query"] == "u=marwa&t=abc&s=def&v=1.16.1&c=encore&f=json"
    assert upstream.state.seen[0]["x-forwarded-proto"] == "http"


def test_a_kept_song_is_passed_on_whole_with_its_headers(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig

    response = client.get("/rest/stream.view?id=nd-1")

    assert response.content == AUDIO
    assert response.headers["content-type"] == "audio/ogg" and response.headers["accept-ranges"] == "bytes"


def test_a_jump_inside_a_song_is_a_range_request_all_the_way(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig

    response = client.get("/rest/stream.view?id=nd-1", headers={"Range": "bytes=1000-1999"})

    assert response.status_code == 206 and response.content == AUDIO[1000:2000]
    assert response.headers["content-range"] == f"bytes 1000-1999/{len(AUDIO)}"


def test_a_head_request_has_headers_and_no_body(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig

    response = client.head("/rest/stream.view?id=nd-1")

    assert response.status_code == 200 and response.content == b""


def test_a_post_body_and_its_type_arrive(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig

    response = client.post("/rest/echo.view", content='{"a": 1}', headers={"content-type": "application/json"})

    assert response.json() == {"got": '{"a": 1}', "type": "application/json"}


def test_what_the_music_server_refuses_is_refused_the_same_way(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig
    assert client.get("/rest/gone.view").status_code == 404


def test_our_own_routes_are_not_passed_on_and_an_unknown_one_of_ours_is_ours_to_refuse(rig: tuple[TestClient, FastAPI]) -> None:
    client, upstream = rig

    assert client.get("/encore/api/v1/info").json()["apiVersion"]
    unknown = client.get("/encore/api/v1/nothing-here")

    assert unknown.status_code == 404 and unknown.json()["error"]["code"] == "not_found"
    assert upstream.state.seen == []


def test_a_music_server_that_is_down_is_a_sentence_not_a_crash(tmp_path: Path, verifier: FakeVerifier) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    settings = Settings(data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://music.test", youtube=False)
    client = httpx.AsyncClient(transport=httpx.MockTransport(refuse))
    with TestClient(create_app(settings, verifier=verifier, gateway_client=client)) as test_client:
        response = test_client.get("/rest/ping.view")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "server_busy" and "not answering" in response.json()["error"]["message"]


def test_the_phones_own_choice_of_compression_is_what_the_music_server_sees(rig: tuple[TestClient, FastAPI]) -> None:
    client, upstream = rig

    client.get("/rest/ping.view", headers={"accept-encoding": "br"})

    assert upstream.state.seen[0]["accept-encoding"] == "br"


# ---------------------------------------------------------------------------------------------------------------------- the first-account address (the browser door)

SPELLINGS = [
    "/auth/createAdmin",
    "/auth/createAdmin/",
    "/auth/createadmin",
    "/AUTH/CREATEADMIN",
    "//auth//createAdmin",
    "/x/../auth/createAdmin",
    "/./auth/createAdmin",
    "/auth/%63reateAdmin",
    "/auth%2FcreateAdmin",
    "/auth/%2563reateAdmin",
    "/auth/createAdmin?x=1",
]


@pytest.mark.parametrize("path", SPELLINGS)
def test_the_first_account_address_is_never_passed_on_to_anybody(rig: tuple[TestClient, FastAPI], path: str) -> None:
    """A music server with no account at all gives its first administrator to whoever asks: the install makes that account before the server is reachable, and the gateway
    refuses the address as well, from the home network and from the internet, in whatever spelling (a second layer that stays correct)."""
    client, upstream = rig
    public = TestClient(client.app, client=("203.0.113.9", 4000))
    for who in (client, public):
        for method in ("post", "get"):
            # an absolute address: a relative one that starts with two slashes is read by the client as a host name
            answer = getattr(who, method)(
                f"http://testserver{path}",
                **({"json": {"username": "mallory", "password": "x" * 12}} if method == "post" else {}),
            )
            assert answer.status_code == 404 and answer.json()["error"]["code"] == "not_found", (path, method)
    assert upstream.state.first_account_calls == [], "nothing ever reached the music server"


def test_the_refusal_does_not_touch_the_addresses_around_it(rig: tuple[TestClient, FastAPI]) -> None:
    """The matcher refuses that one address in any spelling and nothing else (the music server's other doors are shut by default now, P3-34, so this is asked of the matcher)."""
    from encore_server.gateway import is_first_account_request

    for neighbour in (
        "auth/login",
        "auth/createAdminX",
        "auth/createAdmins",
        "xauth/createAdmin",
        "auth/createAdmin/x",
        "api/user",
        "rest/ping.view",
        "",
    ):
        assert is_first_account_request(neighbour) is False, neighbour
    client, _ = rig
    assert client.get("/rest/ping.view").status_code == 200


# ---------------------------------------------------------------------------------------------------------------------- the bare address (the browser door)

#: A browser's Accept, as Chrome sends it. The one thing about a request that may lead "/" to the first page.
BROWSER = "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8"
RID = "test-request-1"
SETUP_CODE = "7KQ-4MZ"

#: What the bare address answered before it led a browser to the first page (measured on the code before the change), with the request id the test
#: sends so the body and its length are fixed: every request that is not a browser asking for a page keeps exactly this.
TODAY = (
    404,
    {"content-length": "154", "content-type": "application/json", "x-request-id": RID},
    b'{"error":{"code":"not_found","message":"That does not exist (any more).","retryable":false,"retryAfterMs":null,"details":{},"requestId":"test-request-1"}}',
)

#: The same answer at "/", where the answer next to it (the redirect to a page) depends on Accept: it says so, so a cache keeps the two apart.
TODAY_AT_ROOT = (TODAY[0], {**TODAY[1], "vary": "Accept"}, TODAY[2])


@pytest.mark.parametrize(
    ("method", "path", "headers"),
    [
        ("GET", "/", {}),  # no Accept at all
        ("GET", "/", {"Accept": "*/*"}),
        ("GET", "/", {"Accept": "application/json"}),
        ("GET", "/", {"Accept": "text/*"}),
        ("GET", "/", {"Accept": "application/xhtml+xml"}),
        ("GET", "/", {"Accept": "text/htmlfoo, garbage"}),
        ("GET", "/", {"Accept": "text/html;q=0"}),  # an explicit range, but it refuses html
        ("GET", "/", {"Accept": "text/html; q=0.000"}),
        ("HEAD", "/", {}),
        ("POST", "/", {"Accept": BROWSER}),
        ("OPTIONS", "/", {"Accept": BROWSER}),
        ("GET", "/x", {"Accept": BROWSER}),
        ("GET", "/encore/nothing", {"Accept": BROWSER}),
    ],
)
def test_everything_but_a_browser_at_the_bare_address_gets_today_s_answer(
    rig: tuple[TestClient, FastAPI], method: str, path: str, headers: dict[str, str]
) -> None:
    client, upstream = rig

    answer = client.request(method, path, headers={"X-Request-Id": RID, **headers}, follow_redirects=False)

    expected = TODAY_AT_ROOT if path == "/" else TODAY
    expected_body = b"" if method == "HEAD" else expected[2]
    assert (answer.status_code, dict(answer.headers), answer.content) == (expected[0], expected[1], expected_body)
    assert upstream.state.seen == [], "nothing reached the music server: its own page is shut for this visitor"


def test_a_browser_that_weighs_html_low_still_reaches_a_page(rig: tuple[TestClient, FastAPI]) -> None:
    """Only a weight of 0 is a refusal; a browser's list may rank html below other types."""
    client, _ = rig

    answer = client.get("/", headers={"Accept": "text/html;q=0.2, application/json"}, follow_redirects=False)

    assert answer.status_code == 302 and answer.headers["location"] == "/encore/admin"


def test_a_subsonic_call_is_never_sent_to_a_page(rig: tuple[TestClient, FastAPI]) -> None:
    client, upstream = rig

    answer = client.get("/rest/ping.view", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.status_code == 200 and answer.json()["subsonic-response"]["status"] == "ok"
    assert upstream.state.seen, "it was passed on, not answered with a redirect"


def test_a_browser_at_the_bare_address_goes_to_the_admin_page_when_the_owner_exists(
    rig: tuple[TestClient, FastAPI],
) -> None:
    client, upstream = rig

    answer = client.get("/", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.status_code == 302
    assert answer.headers["location"] == "/encore/admin"
    assert answer.headers["cache-control"] == "no-store"
    assert answer.content == b""
    assert upstream.state.seen == []


def test_a_browser_at_the_bare_address_goes_to_the_setup_page_while_the_owner_can_be_made(
    tmp_path: Path, verifier: FakeVerifier
) -> None:
    with open_rig(tmp_path, verifier, setup_code=SETUP_CODE) as (client, upstream):
        answer = client.get("/", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.status_code == 302
    assert answer.headers["location"] == "/encore/setup"
    assert answer.headers["cache-control"] == "no-store"
    assert upstream.state.seen == []


def test_once_a_person_exists_the_setup_page_is_not_offered_even_with_the_code_left(
    tmp_path: Path, verifier: FakeVerifier
) -> None:
    with open_rig(tmp_path, verifier, setup_code=SETUP_CODE) as (client, _):
        assert client.get("/encore/api/v1/me", params=creds("nina")).status_code == 200
        answer = client.get("/", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.headers["location"] == "/encore/admin"


def test_a_head_from_a_browser_is_redirected_too_with_no_body(rig: tuple[TestClient, FastAPI]) -> None:
    client, _ = rig

    answer = client.head("/", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.status_code == 302
    assert answer.headers["location"] == "/encore/admin"
    assert answer.content == b""


def test_a_browser_from_the_internet_is_not_led_to_the_admin_pages(tmp_path: Path, verifier: FakeVerifier) -> None:
    with open_rig(tmp_path, verifier, setup_code=SETUP_CODE) as (client, _):
        public = TestClient(client.app, client=(made_up_address(203, 0, 113, 9), 4000))
        answer = public.get("/", headers={"Accept": BROWSER, "X-Request-Id": RID}, follow_redirects=False)

    assert (answer.status_code, dict(answer.headers), answer.content) == TODAY_AT_ROOT


def test_a_visitor_the_music_servers_page_is_open_to_gets_that_page_as_before(tmp_path: Path, verifier: FakeVerifier) -> None:
    with open_rig(tmp_path, verifier, music_web_page=True) as (client, upstream):
        # The server must be able to PROVE the visitor is at home: a home-network address that is not one of its own.
        client.app.state.services.own_network = OwnNetwork(  # type: ignore[attr-defined]
            gateways=frozenset({ipaddress.ip_address(made_up_address(192, 168, 1, 1))}),
            addresses=frozenset({ipaddress.ip_address(made_up_address(192, 168, 1, 2))}),
        )
        home = TestClient(client.app, client=(made_up_address(192, 168, 1, 20), 4000))
        answer = home.get("/", headers={"Accept": BROWSER}, follow_redirects=False)

    assert answer.status_code == 200
    assert answer.text == "<h1>the music server's own page</h1>"
    assert upstream.state.seen == [{"path": "/"}]
