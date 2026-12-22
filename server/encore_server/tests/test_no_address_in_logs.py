"""REQ-NFR-30: Encore never keeps a visitor's, phone's or public address - and never writes one to its log either, because Docker keeps the log.

The rate limiter may hold an address in memory (a few entries, dropped by a restart), but a log line lasts: the two refusals in `routes/common.py` wrote
`counted against address ...`, and uvicorn writes `<addr>:<port> - "WebSocket /encore/live" [accepted]` at INFO for every live connection, even with its
access log off. What a Host needs from a refusal is the name that was tried and, if the server knows it, the visibility CLASS of the way it came
(`own`, `other`, `unknown`) - never the address itself.

`203.0.113.7` is a documentation address (RFC 5737): nobody's real address.
"""

from __future__ import annotations

import logging
import threading
import time
from pathlib import Path
from typing import Any

import httpx
import pytest
import uvicorn
from fastapi import FastAPI, Response
from fastapi.testclient import TestClient
from websockets.sync.client import connect

from encore_server.__main__ import configure_logging
from encore_server.api import create_app
from encore_server.config import Settings
from tests.conftest import FakeVerifier

#: A documentation address: the caller's address in these tests, which must appear in no log record.
VISITOR = "203.0.113.7"
#: The connection comes from a private proxy of ours (Docker's gateway), so X-Forwarded-For is believed.
PROXY = ("10.0.0.2", 50000)


def settings_of(tmp_path: Path) -> Settings:
    return Settings(data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://music.invalid", youtube=False)


def test_a_refused_login_at_the_encore_api_door_names_no_address(
    tmp_path: Path, verifier: FakeVerifier, caplog: pytest.LogCaptureFixture
) -> None:
    """`GET /me` with a music-server login: the wrong token is refused by `check_music_login` (routes/common.py)."""
    with caplog.at_level(logging.DEBUG), TestClient(create_app(settings_of(tmp_path), verifier=verifier), client=PROXY) as client:
        answer = client.get(
            "/encore/api/v1/me",
            params={"u": "sam", "t": "f" * 32, "s": "salt1234"},
            headers={"X-Forwarded-For": VISITOR},
        )

    assert answer.status_code == 401
    assert "name 'sam'" in caplog.text, "the Host still learns which name was refused"
    assert VISITOR not in caplog.text, "the caller's address reached the log"
    assert "started (port " in caplog.text and "Encore server stopped" in caplog.text, (
        "uvicorn's lines are quiet, so the server says it"
    )


def refusing_music_server() -> FastAPI:
    """The music server's measured wrong-login answer: small, sized, json, code 40 - what the home door counts."""
    app = FastAPI()

    @app.get("/rest/ping.view")
    def ping() -> Response:
        return Response(
            b'{"subsonic-response":{"status":"failed","version":"1.16.1","error":{"code":40,"message":"Wrong username or password"}}}',
            media_type="application/json",
        )

    return app


def test_a_refused_login_at_the_home_door_names_no_address(
    tmp_path: Path, verifier: FakeVerifier, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A wrong Subsonic login passed to the music server and refused by it: `HomeLoginGuard.settle` counts it (routes/common.py).

    Whether a request counts as home or internet is tested elsewhere (`test_public_edge`, `test_home_subsonic_guard`); this asks only what the HOME door
    writes when it counts a refusal, and a public address would send the call to the internet door instead, so the classification is pinned to home here.
    """
    monkeypatch.setattr("encore_server.api.is_public_request", lambda request: False)
    upstream = httpx.AsyncClient(transport=httpx.ASGITransport(app=refusing_music_server()), timeout=5)
    app = create_app(settings_of(tmp_path), verifier=verifier, gateway_client=upstream)
    with caplog.at_level(logging.DEBUG), TestClient(app, client=PROXY) as client:
        answer = client.get(
            "/rest/ping.view",
            params={"u": "sam", "p": "not-it", "f": "json"},
            headers={"X-Forwarded-For": VISITOR},
        )

    assert answer.status_code == 200, "the music server's own refusal is passed on"
    assert "name 'sam'" in caplog.text, "the Host still learns which name was refused"
    assert VISITOR not in caplog.text, "the caller's address reached the log"


def test_uvicorns_handshake_line_can_no_longer_name_the_caller(caplog: pytest.LogCaptureFixture) -> None:
    """uvicorn's websocket protocol writes the caller's address on `uvicorn.error` at INFO (its access log is off, this is not the access log):
    `configure_logging` is the one place that decides which loggers are quiet, so it must keep that logger above INFO."""
    configure_logging("INFO")
    with caplog.at_level(logging.INFO):
        logging.getLogger("uvicorn.error").info('%s - "WebSocket %s" [accepted]', f"{VISITOR}:5555", "/encore/live")

    assert VISITOR not in caplog.text


def test_a_real_uvicorn_writes_no_address_for_a_live_connection(caplog: pytest.LogCaptureFixture) -> None:
    """The line above is uvicorn's own, not a copy of it: a real uvicorn accepts a websocket and the log is read.
    (Loopback is the caller here; what matters is whether the protocol writes the caller at all.)"""

    async def app(scope: Any, receive: Any, send: Any) -> None:
        if scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.accept"})
            await send({"type": "websocket.close"})
        elif scope["type"] == "lifespan":
            while True:
                message = await receive()
                if message["type"] == "lifespan.startup":
                    await send({"type": "lifespan.startup.complete"})
                elif message["type"] == "lifespan.shutdown":
                    await send({"type": "lifespan.shutdown.complete"})
                    return

    configure_logging("INFO")
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=0, log_config=None, access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    with caplog.at_level(logging.INFO):
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started and time.monotonic() < deadline:
                time.sleep(0.02)
            assert server.started, "the test server did not start"
            port = server.servers[0].sockets[0].getsockname()[1]
            with connect(f"ws://127.0.0.1:{port}/encore/live"):
                pass
        finally:
            server.should_exit = True
            thread.join(timeout=5)

    assert not [record for record in caplog.records if "WebSocket" in record.getMessage()]
