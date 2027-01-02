"""Your own music server (P3-11, REQ-INS-08): connected at the first run, used, and never changed.

The music server here is a fake that records every request it gets, so "nothing was written to it" is a list that can be read: a
`GET`, or the sign-in call, and nothing else. The real Navidrome proof is `tests/integration/test_own_server.py`.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import netaddr, own_server
from encore_server.api import create_app
from encore_server.auth import subsonic_token
from encore_server.config import Settings
from encore_server.navidrome_admin import NavidromeAdmin, ReadOnlyMusicServer
from tests.conftest import creds

V1 = "/encore/api/v1"
CODE = "7KQ-4MZ"
PROXY = ("10.0.0.2", 50000)
HOME = {"X-Forwarded-For": "192.168.1.20"}
PASSWORDS = {"alex": "pw-alex", "sam": "pw-sam", "kim": "pw-kim", "max": "pw-max"}
ADMINS = {"alex", "max"}


class TheirServer:
    """A household's Navidrome: four accounts, `alex` and `max` its administrators, one song."""

    def __init__(self) -> None:
        self.passwords = dict(PASSWORDS)
        self.requests: list[tuple[str, str]] = []
        self.kind = "navidrome"
        self.version = "0.64.2 (abc)"
        self.songs = [{"id": "s1", "path": "Made Up Band/First/01.mp3", "size": 5}]

    def handler(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        self.requests.append((request.method, path))
        if path == "/auth/login":
            body = json.loads(request.content)
            name = body["username"]
            if self.passwords.get(name) != body["password"]:
                return httpx.Response(401, json={"error": "no"})
            return httpx.Response(200, json={"token": "t", "username": name, "name": name.title(), "isAdmin": name in ADMINS})
        if path.startswith("/rest/"):
            query = dict(request.url.params)
            name = query.get("u", "")
            good = name in self.passwords and query.get("t") == subsonic_token(self.passwords[name], query.get("s", ""))
            answer: dict[str, Any] = {"status": "ok" if good else "failed", "type": self.kind, "serverVersion": self.version}
            if not good:
                answer["error"] = {"code": 40, "message": "Wrong username or password"}
            elif path == "/rest/getScanStatus.view":
                answer["scanStatus"] = {"scanning": False, "count": len(self.songs)}
            return httpx.Response(200, json={"subsonic-response": answer})
        if path == "/api/library":
            return httpx.Response(200, json=[{"id": 1}])
        if path == "/api/song":
            return httpx.Response(200, json=self.songs)
        if path == "/api/user":
            return httpx.Response(
                200,
                json=[{"id": name, "userName": name, "name": name.title(), "isAdmin": name in ADMINS} for name in self.passwords],
            )
        return httpx.Response(404)

    def client(self) -> httpx.Client:
        return httpx.Client(transport=httpx.MockTransport(self.handler))

    def writes(self) -> list[tuple[str, str]]:
        return [(m, p) for m, p in self.requests if m != "GET" and p != "/auth/login"]


def library(tmp_path: Path) -> Path:
    music = tmp_path / "music"
    (music / "Made Up Band" / "First").mkdir(parents=True)
    (music / "Made Up Band" / "First" / "01.mp3").write_bytes(b"12345")
    (music / "Encore").mkdir()
    return music


def check(theirs: TheirServer, music: Path, user: str = "alex", password: str = "pw-alex") -> own_server.Report:
    report, _ = own_server.check("music.lan:4533", user, password, music, client=theirs.client(), container=False)
    return report


def test_the_check_reads_and_never_writes(tmp_path: Path) -> None:
    theirs = TheirServer()
    music = library(tmp_path)
    before = sorted((p.relative_to(music).as_posix(), p.stat().st_mtime_ns) for p in music.rglob("*"))
    report = check(theirs, music)
    assert (report.url, report.user, report.songs, report.warnings) == ("http://music.lan:4533", "alex", 1, ())
    assert theirs.writes() == []
    assert sorted((p.relative_to(music).as_posix(), p.stat().st_mtime_ns) for p in music.rglob("*")) == before


@pytest.mark.parametrize(
    ("change", "says"),
    [
        (lambda t: None, "did not accept that name and password"),
        (lambda t: setattr(t, "kind", "something-else"), "Navidrome music server only"),
        (lambda t: setattr(t, "version", "0.52.5"), "needs 0.55 or newer"),
        (lambda t: setattr(t, "songs", [{"id": "s1", "path": "Elsewhere/01.mp3", "size": 5}]), "same folder"),
    ],
)
def test_what_cannot_be_used_is_refused_in_words(tmp_path: Path, change: Any, says: str) -> None:
    theirs = TheirServer()
    change(theirs)
    password = "wrong" if "accept" in says else "pw-alex"
    with pytest.raises(own_server.OwnServerError, match=says):
        check(theirs, library(tmp_path), password=password)
    assert theirs.writes() == []


def test_only_an_administrator_of_theirs_connects_it(tmp_path: Path) -> None:
    with pytest.raises(own_server.OwnServerError, match="not an administrator"):
        check(TheirServer(), library(tmp_path), user="sam", password="pw-sam")


def test_the_account_api_of_their_server_is_read_only() -> None:
    theirs = TheirServer()
    admin = NavidromeAdmin("http://music.lan", "alex", "pw-alex", client=theirs.client(), read_only=True)
    for write in (lambda: admin.create_user("new", "New", "password1"), lambda: admin.set_password("sam", "password1")):
        with pytest.raises(ReadOnlyMusicServer):
            write()
    with pytest.raises(ReadOnlyMusicServer):
        admin.delete_user("sam")
    assert admin.give_libraries(["sam"]) == 0
    assert theirs.writes() == []


HOSTS = json.loads(
    (Path(__file__).resolve().parents[3] / "app" / "test" / "fixtures" / "server" / "private-hosts.json").read_text("utf-8")
)


def test_plain_http_goes_only_where_the_app_allows_it() -> None:
    """ADR-032, one table for both suites (the app's `isPrivateHost`)."""
    for row in HOSTS:
        assert netaddr.is_private_host(row["host"]) is row["private"], row["host"]


@pytest.mark.parametrize(
    ("typed", "used"),
    [
        ("192.168.1.10:4533", "http://192.168.1.10:4533"),
        ("nas:4533", "http://nas:4533"),
        ("http://100.64.0.5:4533/", "http://100.64.0.5:4533"),
        ("[fd12::5]:4533", "http://[fd12::5]:4533"),
        ("music.example.com", "https://music.example.com"),
        ("https://music.example.com/nd/", "https://music.example.com/nd"),
        ("8.8.8.8:4533", "https://8.8.8.8:4533"),
    ],
)
def test_an_address_without_a_scheme_is_http_only_on_a_private_network(typed: str, used: str) -> None:
    assert own_server.clean_address(typed, container=False) == used


@pytest.mark.parametrize("typed", ["http://music.example.com", "http://8.8.8.8:4533", "http://134744072", "http://0x08080808"])
def test_a_password_never_goes_over_plain_http_to_the_internet(tmp_path: Path, typed: str) -> None:
    theirs = TheirServer()
    with pytest.raises(own_server.OwnServerError):
        own_server.check(typed, "alex", "pw-alex", library(tmp_path), client=theirs.client(), container=False)
    assert theirs.requests == [], "nothing was sent"


# ---------------------------------------------------------------------------------------------------------------- the whole way through


class Verifier:
    def __init__(self, theirs: TheirServer) -> None:
        self.theirs = theirs

    def verify(self, user: str, token: str, salt: str) -> bool:
        password = self.theirs.passwords.get(user)
        return password is not None and subsonic_token(password, salt) == token

    def is_admin(self, user: str, token: str, salt: str) -> bool:
        return user == "alex"


@pytest.fixture()
def connected(tmp_path: Path) -> Iterator[tuple[TestClient, TheirServer, Settings, list[str]]]:
    """An install connected to their server at the first run, then started again as the server does itself; the list is what
    reached their server through the gateway."""
    theirs = TheirServer()
    music = library(tmp_path)
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=music,
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        setup_code=CODE,
        workers=False,
    )
    restarts: list[bool] = []
    first = create_app(settings, verifier=Verifier(theirs))
    first.state.restart = lambda: restarts.append(True)
    with TestClient(first, client=PROXY) as client:
        first.state.services.own_server_client = theirs.client()
        answer = client.post(
            f"{V1}/setup/music-server",
            json={"address": "music.lan:4533", "username": "alex", "password": "pw-alex"},
            headers={**HOME, "X-Setup-Code": CODE},
        )
        assert answer.status_code == 201, answer.text
        assert answer.json()["person"]["role"] == "owner" and restarts == [True]
        owner = answer.json()["deviceToken"]
        again = client.post(f"{V1}/setup/music-server", json={}, headers={**HOME, "X-Setup-Code": CODE})
        assert again.status_code == 404, "once there is an owner the first run is closed"
    assert (settings.data_dir / own_server.MARKER).is_file()

    passed: list[str] = []

    async def upstream(request: httpx.Request) -> httpx.Response:
        passed.append(f"{request.url.host} {request.url.path} {sorted(request.headers)}")
        headers = {"content-type": "application/json"}
        return httpx.Response(200, headers=headers, stream=httpx.ByteStream(b'{"subsonic-response":{"status":"ok"}}'))

    admin = NavidromeAdmin("http://music.lan:4533", "alex", "pw-alex", client=theirs.client(), read_only=True)
    app = create_app(
        settings,
        verifier=Verifier(theirs),
        navidrome_admin=admin,
        gateway_client=httpx.AsyncClient(transport=httpx.MockTransport(upstream)),
    )
    with TestClient(app, client=PROXY) as client:
        client.headers.update(HOME)
        client.owner = {"Authorization": f"Bearer {owner}"}  # type: ignore[attr-defined]
        yield client, theirs, app.state.services.settings, passed


def test_the_server_starts_again_on_their_music_server(connected: tuple[TestClient, TheirServer, Settings, list[str]]) -> None:
    _, theirs, settings, _ = connected
    assert settings.own_music_server and settings.navidrome_url == "http://music.lan:4533"
    assert settings.navidrome_admin_user == "alex" and not settings.music_web_page
    assert theirs.writes() == []


def test_their_other_accounts_are_not_encore_accounts_until_invited(
    connected: tuple[TestClient, TheirServer, Settings, list[str]],
) -> None:
    client, theirs, _, passed = connected
    sign_in = client.post(f"{V1}/auth/login", json={"username": "sam", "password": "pw-sam"})
    assert sign_in.status_code == 403 and "invitation" in sign_in.json()["error"]["message"]
    assert client.get(f"{V1}/me", params=creds("sam")).status_code == 403
    refused = client.get("/rest/getAlbumList2.view", params={**creds("sam"), "f": "json"})
    assert refused.json()["subsonic-response"]["error"]["code"] == 40
    assert (
        client.get("/rest/ping.view", params={"jwt": "anything", "f": "json"}).json()["subsonic-response"]["status"] == "failed"
    )
    assert passed == [], "none of it reached their server"

    invite = client.post(f"{V1}/invites", json={}, headers=client.owner).json()["invite"]  # type: ignore[attr-defined]
    wrong = client.post(f"{V1}/auth/join", json={"code": invite["code"], "username": "sam", "password": "guess"})
    assert wrong.status_code == 400 and "account there" in wrong.json()["error"]["message"]
    joined = client.post(f"{V1}/auth/join", json={"code": invite["code"], "username": "sam", "password": "pw-sam"})
    assert joined.status_code == 201, joined.text
    assert joined.json()["person"]["role"] == "member"
    assert client.post(f"{V1}/auth/login", json={"username": "sam", "password": "pw-sam"}).status_code == 200
    served = client.get("/rest/getAlbumList2.view", params={**creds("sam"), "f": "json"}, headers={"Remote-User": "alex"})
    assert served.status_code == 200 and len(passed) == 1
    assert passed[0].startswith("music.lan /rest/getAlbumList2.view") and "remote-user" not in passed[0]
    assert theirs.writes() == []


def test_removing_a_person_and_passwords_leave_their_server_alone(
    connected: tuple[TestClient, TheirServer, Settings, list[str]],
) -> None:
    client, theirs, _, _ = connected
    as_owner = client.owner  # type: ignore[attr-defined]
    invite = client.post(f"{V1}/invites", json={}, headers=as_owner).json()["invite"]
    joined = client.post(f"{V1}/auth/join", json={"code": invite["code"], "username": "kim", "password": "pw-kim"}).json()
    person = joined["person"]["id"]
    people = client.get(f"{V1}/people", headers=as_owner).json()
    assert people["ownMusicServer"] is True
    reset = client.post(f"{V1}/people/{person}/reset", headers=as_owner)
    assert reset.status_code == 409 and "your own music server" in reset.json()["error"]["message"]
    assert client.delete(f"{V1}/people/{person}", headers=as_owner).status_code == 200
    assert client.post(f"{V1}/auth/login", json={"username": "kim", "password": "pw-kim"}).status_code == 403
    assert theirs.writes() == [] and "kim" in theirs.passwords


def test_a_server_with_people_is_not_moved_to_another_music_server(
    connected: tuple[TestClient, TheirServer, Settings, list[str]], tmp_path: Path
) -> None:
    _, theirs, settings, _ = connected
    out, err = _Text(), _Text()
    asked = _Text(json.dumps({"url": "other.lan", "username": "alex", "password": "pw-alex"}))
    assert own_server.command(["use"], asked, out, err, settings=settings, client=theirs.client) == 2
    assert "already has people" in err.text


def test_a_changed_password_is_said_and_taken_once_it_works(
    connected: tuple[TestClient, TheirServer, Settings, list[str]],
) -> None:
    _, theirs, settings, _ = connected
    theirs.passwords["alex"] = "a-new-one"
    out, err = _Text(), _Text()
    assert own_server.command(["status"], _Text(), out, err, settings=settings, client=theirs.client) == 0
    assert "health=password-changed" in out.text and "a-new-one" not in out.text and "pw-alex" not in out.text
    wrong = _Text(json.dumps({"password": "not it"}))
    assert own_server.command(["password"], wrong, out, err, settings=settings, client=theirs.client) == 2
    right = _Text(json.dumps({"password": "a-new-one"}))
    assert own_server.command(["password"], right, out, err, settings=settings, client=theirs.client) == 0
    out = _Text()
    own_server.command(["status"], _Text(), out, err, settings=settings, client=theirs.client)
    assert "health=ok" in out.text


class _Text:
    """Standard input or output of the command, as much of it as the command uses."""

    def __init__(self, text: str = "") -> None:
        self.text = text

    def read(self) -> str:
        return self.text

    def write(self, more: str) -> None:
        self.text += more


def test_an_invitation_is_for_an_ordinary_account_not_an_administrator_of_theirs(
    connected: tuple[TestClient, TheirServer, Settings, list[str]],
) -> None:
    client, _, _, _ = connected
    invite = client.post(f"{V1}/invites", json={}, headers=client.owner).json()["invite"]  # type: ignore[attr-defined]
    refused = client.post(f"{V1}/auth/join", json={"code": invite["code"], "username": "max", "password": "pw-max"})
    assert refused.status_code == 400 and "administrator" in refused.json()["error"]["message"]
    assert client.post(f"{V1}/auth/login", json={"username": "max", "password": "pw-max"}).status_code == 403
    joined = client.post(f"{V1}/auth/join", json={"code": invite["code"], "username": "sam", "password": "pw-sam"})
    assert joined.status_code == 201, "and the invitation still works for an ordinary account"


def test_only_reading_calls_reach_a_connected_server(
    connected: tuple[TestClient, TheirServer, Settings, list[str]],
) -> None:
    """Even for the owner, whose account is an administrator there."""
    client, _, _, passed = connected
    owner = {**creds("alex"), "f": "json"}
    for method in ("createUser", "updateUser", "deleteUser", "changePassword", "getUsers", "startScan", "createShare", "star",
                   "createPlaylist", "getNowPlaying", "somethingNew"):  # fmt: skip
        for path in (f"/rest/{method}", f"/rest/{method}.view"):
            refused = client.get(path, params=owner)
            assert refused.json()["subsonic-response"]["error"]["code"] == 50, path
        assert client.post(f"/rest/{method}.view", data=owner).json()["subsonic-response"]["error"]["code"] == 50
    assert passed == []
    for method in ("ping", "getAlbumList2", "getPlaylists", "search3", "getScanStatus", "getUser"):
        assert client.get(f"/rest/{method}.view", params=owner).json()["subsonic-response"]["status"] == "ok", method
    assert len(passed) == 6
