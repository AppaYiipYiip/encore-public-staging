"""What a browser reads from the music server (P6-02): it keeps no password, only its device key (docs/36 section 2), so the few reads the app needs are asked here,
with the server's own music login.

The rules proved: only a signed-in device gets an answer and an expired browser gets none; the music server never sees the person's or the caller's login; only the
listed reads pass, with only their own parameters; nothing personal of the server's account comes back; and a music server that refuses this server is "busy", never
"sign in again".
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.navidrome import NavidromeClient
from encore_server.navidrome_admin import NavidromeAdmin
from encore_server.routes import music as music_routes
from tests.conftest import FakeVerifier

V1 = "/encore/api/v1"
DAY_MS = 24 * 3600 * 1000


class Music:
    """A music server that answers every read with what it is told to, and remembers what it was asked."""

    def __init__(self) -> None:
        self.asked: list[httpx.Request] = []
        self.answer: dict[str, Any] = {"status": "ok"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.asked.append(request)
        return httpx.Response(200, json={"subsonic-response": self.answer})


@pytest.fixture()
def music() -> Music:
    return Music()


class Accounts:
    """The music server's own account API: two libraries, and who may use which."""

    def __init__(self) -> None:
        self.may: dict[str, list[int]] = {"nina": [1, 2], "mia": [1], "marwa": []}
        self.admins = {"marwa"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/auth/login":
            return httpx.Response(200, json={"token": "house-token"})
        if request.url.path == "/api/library":
            return httpx.Response(200, json=[{"id": 1}, {"id": 2}])
        assert request.url.path == "/api/user", request.url.path
        return httpx.Response(
            200,
            json=[
                {"id": name, "userName": name, "isAdmin": name in self.admins, "libraries": [{"id": n} for n in libraries]}
                for name, libraries in self.may.items()
            ],
        )


@pytest.fixture()
def accounts() -> Accounts:
    return Accounts()


@pytest.fixture()
def rig(tmp_path: Path, music: Music, accounts: Accounts) -> Iterator[TestClient]:
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://music.invalid",
        youtube=False,
        workers=False,
        scan_every_min=0,
    )
    own = NavidromeClient(
        "http://music.invalid", "house", "house-password", client=httpx.Client(transport=httpx.MockTransport(music))
    )
    admin = NavidromeAdmin(
        "http://music.invalid", "house", "house-password", client=httpx.Client(transport=httpx.MockTransport(accounts))
    )
    with TestClient(create_app(settings, verifier=FakeVerifier(), navidrome=own, navidrome_admin=admin)) as client:
        yield client


def _browser(rig: TestClient, user: str = "nina") -> dict[str, str]:
    answer = rig.post(
        f"{V1}/auth/login", json={"username": user, "password": f"pw-{user}", "deviceName": "Web browser", "deviceKind": "web"}
    )
    assert answer.status_code == 200, answer.text
    return {"Authorization": f"Bearer {answer.json()['deviceToken']}"}


def test_a_listed_read_is_asked_with_the_server_own_login(rig: TestClient, music: Music) -> None:
    music.answer = {"status": "ok", "artists": {"index": []}}
    answer = rig.get(f"{V1}/music/getArtists", headers=_browser(rig))
    assert answer.status_code == 200 and answer.json()["subsonic-response"]["artists"] == {"index": []}
    (asked,) = music.asked
    assert asked.url.path == "/rest/getArtists.view" and asked.url.params["u"] == "house"
    assert "authorization" not in asked.headers, "the device key stays here"


def test_a_login_the_caller_sends_and_a_parameter_not_listed_are_dropped(rig: TestClient, music: Music) -> None:
    sent = {"u": "someone", "t": "t" * 32, "s": "salt1234", "p": "secret", "size": "20", "offset": "40", "musicFolderId": "2"}
    assert rig.get(f"{V1}/music/getAlbumList2", params=sent, headers=_browser(rig)).status_code == 200
    params = music.asked[0].url.params
    assert params["u"] == "house" and params["t"] != "t" * 32 and "p" not in params and "musicFolderId" not in params
    assert params["size"] == "20" and params["offset"] == "40"


def test_nothing_personal_of_the_server_account_comes_back(rig: TestClient, music: Music) -> None:
    song = {
        "id": "s1",
        "title": "A song",
        "starred": "2026-01-01T00:00:00Z",
        "userRating": 5,
        "playCount": 9,
        "played": "2026-01-02T00:00:00Z",
    }
    music.answer = {"status": "ok", "album": {"id": "a1", "starred": "x", "playCount": 3, "song": [song]}}
    answer = rig.get(f"{V1}/music/getAlbum", params={"id": "a1"}, headers=_browser(rig))
    assert answer.json()["subsonic-response"]["album"] == {"id": "a1", "song": [{"id": "s1", "title": "A song"}]}
    assert not any(word in json.dumps(answer.json()) for word in ("starred", "userRating", "playCount", "played"))


@pytest.mark.parametrize(
    "call",
    ["getUser", "scrobble", "star", "getStarred2", "getPlaylists", "startScan", "stream", "download", "getCoverArt", "nothing"],
)
def test_only_the_listed_reads_pass(rig: TestClient, music: Music, call: str) -> None:
    assert rig.get(f"{V1}/music/{call}", headers=_browser(rig)).status_code == 404
    assert music.asked == []


@pytest.mark.parametrize("kind", ["recent", "frequent", "starred", "highest"])
def test_the_album_lists_that_belong_to_a_person_are_refused(rig: TestClient, music: Music, kind: str) -> None:
    assert rig.get(f"{V1}/music/getAlbumList2", params={"type": kind}, headers=_browser(rig)).status_code == 400
    assert music.asked == []


def test_only_a_signed_in_device_gets_an_answer_and_an_expired_browser_none(rig: TestClient, music: Music) -> None:
    assert rig.get(f"{V1}/music/ping").status_code == 401
    browser = _browser(rig)
    with rig.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        conn.execute("UPDATE device SET created_at = created_at - ?, last_seen = last_seen - ?", (8 * DAY_MS, 8 * DAY_MS))
    answer = rig.get(f"{V1}/music/ping", headers=browser)
    assert answer.status_code == 401 and answer.json()["error"]["details"]["reason"] == "device-expired"
    assert music.asked == []


@pytest.mark.parametrize("code", [40, 41, 44, 50])
def test_a_music_server_that_refuses_this_server_is_busy_not_signed_out(rig: TestClient, music: Music, code: int) -> None:
    music.answer = {"status": "failed", "error": {"code": code, "message": "Wrong username or password"}}
    assert rig.get(f"{V1}/music/ping", headers=_browser(rig)).status_code == 503


def test_what_the_music_server_says_about_the_thing_asked_passes(rig: TestClient, music: Music) -> None:
    music.answer = {"status": "failed", "error": {"code": 70, "message": "Library not found or empty"}}
    answer = rig.get(f"{V1}/music/getArtists", headers=_browser(rig))
    assert answer.status_code == 200 and answer.json()["subsonic-response"]["error"]["code"] == 70


def test_a_server_without_a_music_login_says_busy(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "music", navidrome_url="http://music.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=FakeVerifier())) as client:
        assert client.get(f"{V1}/music/ping", headers=_browser(client)).status_code == 503


@pytest.mark.parametrize("call", sorted(music_routes.CALLS))
def test_a_person_kept_out_of_a_library_is_refused_every_call(rig: TestClient, music: Music, call: str) -> None:
    """The route asks as the server's administrator, who sees every library: somebody who may use only some of them gets nothing through it."""
    answer = rig.get(f"{V1}/music/{call}", params={"id": "x"}, headers=_browser(rig, "mia"))
    assert answer.status_code == 403, answer.text
    assert music.asked == []


def test_the_music_server_administrator_and_whoever_has_every_library_are_answered(rig: TestClient) -> None:
    for user in ("marwa", "nina"):
        assert rig.get(f"{V1}/music/ping", headers=_browser(rig, user)).status_code == 200, user


def test_a_person_the_music_server_does_not_list_is_refused(rig: TestClient, music: Music, accounts: Accounts) -> None:
    browser = _browser(rig)
    del accounts.may["nina"]
    assert rig.get(f"{V1}/music/ping", headers=browser).status_code == 403
    assert music.asked == []
