"""The app in a browser (P6-02): what is served of a build, its policy, who reaches it, and the fonts fetched for it.

The build here is made of a few small files with the names `flutter build web` uses; the rules proved: the page and files carry the player's policy, a changed file is a
new ETag and an unchanged one a 304, big files travel compressed, nothing outside the build folder is served, the player answers to a stranger while the admin site does
not, and a font is asked of the one font host only for a name of the engine's shape, then kept.
"""

from __future__ import annotations

import gzip
import os
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import web_app
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.routes import media
from tests.conftest import FakeVerifier, creds, says

PROXY = ("::1", 50000)  # the connection comes from a proxy of ours, so X-Forwarded-For says who is asking
STRANGER = {"X-Forwarded-For": "2001:db8::9"}  # a visitor from the internet (a documentation address)
HOME = {"X-Forwarded-For": "fd00::20"}  # a visitor on the home network (a private address)
#: A font of the engine's list, as the built script names it.
LISTED = "notosanssc/v37/k3kCo84MPvpLmixcA63oeAL7Iqp5IZJF9bmaG9_F.117.woff2"
SCRIPT = b"function main(){return 1}\n" * 200 + f'f("{LISTED}");f("notosans/v1/missing.woff2");\n'.encode()


@pytest.fixture()
def build(tmp_path: Path) -> Path:
    folder = tmp_path / "build"
    (folder / "canvaskit").mkdir(parents=True)
    (folder / "index.html").write_bytes(b"<!DOCTYPE html><base href='/encore/play/'>")
    (folder / "main.dart.js").write_bytes(SCRIPT)
    (folder / "canvaskit" / "canvaskit.wasm").write_bytes(b"\0asm" + b"\x01" * 2000)
    (folder / ".last_build_id").write_bytes(b"secret")
    (tmp_path / "outside.txt").write_bytes(b"not part of the build")
    return folder


@pytest.fixture()
def rig(tmp_path: Path, build: Path) -> Iterator[TestClient]:
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        web_app_dir=build,
    )
    with TestClient(create_app(settings, verifier=FakeVerifier()), client=PROXY) as client:
        yield client


def test_the_page_is_served_with_the_player_policy_to_home_and_stranger(rig: TestClient) -> None:
    for who in (HOME, STRANGER):
        answer = rig.get("/encore/play/", headers=who)
        assert answer.status_code == 200 and answer.headers["content-type"].startswith("text/html")
        assert answer.headers["content-security-policy"] == web_app.CSP
    assert "script-src 'self' 'wasm-unsafe-eval';" in web_app.CSP, "no script from anywhere else, no inline script"
    assert rig.get("/encore/admin", headers=STRANGER).status_code == 404, "the admin site did not become reachable from outside"


@pytest.mark.parametrize("path", ["/play", "/encore/play"])
def test_the_short_addresses_go_to_the_page(rig: TestClient, path: str) -> None:
    answer = rig.get(path, headers=HOME, follow_redirects=False)
    assert answer.status_code == 302 and answer.headers["location"] == "/encore/play/"


def test_a_file_travels_compressed_and_is_asked_about_again(rig: TestClient, build: Path) -> None:
    first = rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "gzip"})
    assert first.headers["content-encoding"] == "gzip" and first.content == SCRIPT  # the client unpacks it
    assert first.headers["content-type"].startswith("text/javascript") and first.headers["cache-control"] == "no-cache"
    tag = first.headers["etag"]
    again = rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "gzip", "If-None-Match": tag})
    assert again.status_code == 304 and again.content == b""
    (build / "main.dart.js").write_bytes(SCRIPT + b"// newer\n")
    newer = rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "gzip", "If-None-Match": tag})
    assert newer.status_code == 200 and newer.content.endswith(b"// newer\n")
    plain = rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "identity"})
    assert "content-encoding" not in plain.headers
    wasm = rig.get("/encore/play/canvaskit/canvaskit.wasm", headers=HOME)
    assert wasm.headers["content-type"] == "application/wasm", "a browser only streams WebAssembly of this type"


@pytest.mark.parametrize(
    "path",
    ["..%2foutside.txt", "%2e%2e/outside.txt", "..\\outside.txt", ".last_build_id", "nothing.js", "canvaskit", "C:/x"],
)
def test_nothing_outside_the_build_is_served(rig: TestClient, path: str) -> None:
    unknown = rig.get("/encore/nothing-here", headers=HOME)
    answer = rig.get(f"/encore/play/{path}", headers=HOME)
    assert answer.status_code == 404 and says(answer.json()) == says(unknown.json())


def test_without_a_build_there_is_no_browser_app(tmp_path: Path) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        web_app_dir=tmp_path / "nowhere",
    )
    with TestClient(create_app(settings, verifier=FakeVerifier()), client=PROXY) as client:
        assert client.get("/encore/play/", headers=HOME).status_code == 404


def _fonts(rig: TestClient, folder: Path, asked: list[str]) -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url))
        return httpx.Response(404) if "missing" in str(request.url) else httpx.Response(200, content=b"wOF2font")

    build = rig.app.state.web_app.folder
    rig.app.state.fallback_fonts = web_app.FallbackFonts(folder, build, httpx.Client(transport=httpx.MockTransport(answer)))


def test_a_font_is_asked_of_the_font_host_once_and_then_kept(rig: TestClient, tmp_path: Path) -> None:
    asked: list[str] = []
    _fonts(rig, tmp_path / "fonts", asked)
    path = LISTED
    for _ in range(2):
        answer = rig.get(f"/encore/play/fallback-fonts/{path}", headers=HOME)
        assert answer.status_code == 200 and answer.content == b"wOF2font" and answer.headers["content-type"] == "font/woff2"
    assert asked == [f"https://fonts.gstatic.com/s/{path}"]


@pytest.mark.parametrize(
    "path",
    ["inter/v1/abc.woff2", "notosans/v1/../../x.woff2", "notosans/v1/abc.js", "notosans/abc.woff2", "notosans/v1/a%3Fb.woff2"],
)
def test_only_the_engine_font_names_are_asked_for(rig: TestClient, tmp_path: Path, path: str) -> None:
    asked: list[str] = []
    _fonts(rig, tmp_path / "fonts", asked)
    assert rig.get(f"/encore/play/fallback-fonts/{path}", headers=HOME).status_code == 404
    assert asked == []


def test_a_font_the_host_does_not_have_is_a_404(rig: TestClient, tmp_path: Path) -> None:
    _fonts(rig, tmp_path / "fonts", [])
    assert rig.get("/encore/play/fallback-fonts/notosans/v1/missing.woff2", headers=HOME).status_code == 404


JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32


def _ticket(client: TestClient) -> dict[str, str]:
    answer = client.get("/encore/api/v1/covers/pass", params=creds("nina"))
    assert answer.status_code == 200, answer.text
    return answer.json()["pass"]  # type: ignore[no-any-return]


def test_an_outside_picture_comes_through_this_server_behind_the_picture_ticket(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[str] = []

    def fetched(url: str) -> bytes | None:
        asked.append(url)
        return b"<html>not a picture</html>" if "page" in url else JPEG

    ticket = _ticket(client)
    monkeypatch.setattr(media, "fetch_cover", fetched)
    wanted = "https://cdn-images.dzcdn.net/images/cover/abc/500x500.jpg"
    answer = client.get("/encore/picture", params={**ticket, "u": wanted})
    assert answer.status_code == 200 and answer.content == JPEG and answer.headers["content-type"] == "image/jpeg"
    assert asked == [wanted]
    assert client.get("/encore/picture", params={**ticket, "sig": "0" * 64, "u": wanted}).status_code == 401
    assert client.get("/encore/picture", params={"u": wanted}).status_code == 401
    assert client.get("/encore/picture", params={**ticket, "u": "https://cdn-images.dzcdn.net/page"}).status_code == 404


@pytest.mark.parametrize(
    "url",
    ["http://cdn-images.dzcdn.net/a.jpg", "https://example.com/a.jpg", "https://127.0.0.1/a.jpg", "file:///etc/passwd", ""],
)
def test_the_picture_route_is_no_way_to_fetch_any_address(client: TestClient, monkeypatch: pytest.MonkeyPatch, url: str) -> None:
    def no_request(*_: object, **__: object) -> object:
        raise AssertionError("an address that is not a picture host must never be asked")

    monkeypatch.setattr(httpx, "stream", no_request)
    ticket = _ticket(client)
    assert client.get("/encore/picture", params={**ticket, "u": url}).status_code == 404


@pytest.mark.parametrize(
    ("url", "asked"),
    [
        (
            "https://cdn-images.dzcdn.net/images/cover/ab/1000x1000-000000-80-0-0.jpg",
            "https://cdn-images.dzcdn.net/images/cover/ab/256x256-000000-80-0-0.jpg",
        ),
        ("https://yt3.googleusercontent.com/abc=s1200", "https://yt3.googleusercontent.com/abc=s256"),
        ("https://lh3.googleusercontent.com/abc=w544-h544-l90-rj", "https://lh3.googleusercontent.com/abc=s256"),
        ("https://i.ytimg.com/vi/abc/mqdefault.jpg", "https://i.ytimg.com/vi/abc/mqdefault.jpg"),
        ("https://dzcdn.net.example.com/1000x1000-a.jpg", "https://dzcdn.net.example.com/1000x1000-a.jpg"),
    ],
)
def test_a_picture_is_asked_at_the_size_on_screen(url: str, asked: str) -> None:
    assert media.at_size(url, 256) == asked
    assert media.at_size(url, None) == url


def test_a_stranger_cannot_make_the_server_ask_for_a_font_the_build_does_not_name(rig: TestClient, tmp_path: Path) -> None:
    asked: list[str] = []
    _fonts(rig, tmp_path / "fonts", asked)
    made_up = ("notosans/v1/madeup.woff2", "roboto/v99/x.woff2", LISTED.replace(".117.", ".118."))
    for name in made_up:
        assert rig.get(f"/encore/play/fallback-fonts/{name}", headers=STRANGER).status_code == 404
    assert asked == []


def test_a_font_that_could_not_be_had_is_not_asked_for_again_at_once(rig: TestClient, tmp_path: Path) -> None:
    asked: list[str] = []
    _fonts(rig, tmp_path / "fonts", asked)
    for _ in range(3):
        assert rig.get("/encore/play/fallback-fonts/notosans/v1/missing.woff2", headers=HOME).status_code == 404
    assert len(asked) == 1


# ---------------------------------------------------------------------------------------------------------- memory, outside hosts, no build


def _never_whole(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reading a file whole is what made every slow reader of the engine cost its size in memory."""

    def whole(self: Path) -> bytes:
        raise AssertionError(f"{self.name} was read whole into memory")

    monkeypatch.setattr(Path, "read_bytes", whole)


@pytest.mark.parametrize("encoding", ["identity", "gzip"])
def test_a_big_file_is_sent_from_disk(rig: TestClient, build: Path, monkeypatch: pytest.MonkeyPatch, encoding: str) -> None:
    big = b"\0asm" + os.urandom(300_000)
    (build / "canvaskit" / "canvaskit.wasm").write_bytes(big)
    _never_whole(monkeypatch)
    answer = rig.get("/encore/play/canvaskit/canvaskit.wasm", headers={**HOME, "Accept-Encoding": encoding})
    assert answer.status_code == 200 and answer.content == big and answer.headers["content-type"] == "application/wasm"


def test_the_compressed_copy_lies_on_disk_and_only_the_newest(rig: TestClient, build: Path, tmp_path: Path) -> None:
    copies = tmp_path / "data" / "web_gz"
    rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "gzip"})
    (first,) = copies.glob("*.gz")
    (build / "main.dart.js").write_bytes(SCRIPT + b"// newer\n")
    answer = rig.get("/encore/play/main.dart.js", headers={**HOME, "Accept-Encoding": "gzip"})
    assert answer.content.endswith(b"// newer\n")
    (second,) = copies.glob("*.gz")
    assert second != first and gzip.decompress(second.read_bytes()) == answer.content


def test_a_kept_font_is_sent_from_disk(rig: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    _fonts(rig, tmp_path / "fonts", [])
    assert rig.get(f"/encore/play/fallback-fonts/{LISTED}", headers=HOME).content == b"wOF2font"
    _never_whole(monkeypatch)
    assert rig.get(f"/encore/play/fallback-fonts/{LISTED}", headers=HOME).content == b"wOF2font"


MANY = [f"notosans/v1/part{n}.woff2" for n in range(8)]


def _host(rig: TestClient, build: Path, folder: Path, answer: Callable[[httpx.Request], httpx.Response]) -> list[str]:
    (build / "main.dart.js").write_bytes("".join(f'f("{name}");' for name in MANY).encode())
    asked: list[str] = []

    def heard(request: httpx.Request) -> httpx.Response:
        asked.append(str(request.url).split("/s/")[1])
        return answer(request)

    rig.app.state.fallback_fonts = web_app.FallbackFonts(folder, build, httpx.Client(transport=httpx.MockTransport(heard)))
    return asked


def _font(rig: TestClient, name: str) -> httpx.Response:
    return rig.get(f"/encore/play/fallback-fonts/{name}", headers=STRANGER)


def test_a_request_is_refused_at_once_while_every_turn_is_taken(rig: TestClient, build: Path, tmp_path: Path) -> None:
    release = threading.Event()

    def slow(_: httpx.Request) -> httpx.Response:
        release.wait(30)
        return httpx.Response(200, content=b"wOF2font")

    asked = _host(rig, build, tmp_path / "fonts", slow)
    with ThreadPoolExecutor(4) as pool:
        taken = [pool.submit(_font, rig, name) for name in MANY[:4]]
        _until(lambda: len(asked) == 4)
        began = time.monotonic()
        fifth = _font(rig, MANY[4])
        waited = time.monotonic() - began
        release.set()
        assert [f.result().status_code for f in taken] == [200] * 4
    assert fifth.status_code == 503 and waited < 3, (fifth.status_code, waited)
    assert asked == MANY[:4] or sorted(asked) == MANY[:4]


@pytest.mark.parametrize("failure", ["unreachable", "too many", "broken"])
def test_a_host_that_fails_is_left_alone_for_a_while_for_every_name(
    rig: TestClient, build: Path, tmp_path: Path, failure: str
) -> None:
    def failing(request: httpx.Request) -> httpx.Response:
        if failure == "unreachable":
            raise httpx.ConnectTimeout("blocked", request=request)
        return httpx.Response(429 if failure == "too many" else 502)

    asked = _host(rig, build, tmp_path / "fonts", failing)
    assert [_font(rig, name).status_code for name in MANY[:3]] == [503] * 3
    assert asked == MANY[:1]


def test_a_name_the_host_does_not_have_is_left_alone_but_not_the_others(rig: TestClient, build: Path, tmp_path: Path) -> None:
    asked = _host(
        rig, build, tmp_path / "fonts", lambda r: httpx.Response(404 if "part0" in str(r.url) else 200, content=b"wOF2font")
    )
    assert _font(rig, MANY[0]).status_code == 404 and _font(rig, MANY[0]).status_code == 404
    assert _font(rig, MANY[1]).status_code == 200
    assert asked == MANY[:2]


def test_a_host_that_drips_does_not_hold_a_turn(
    rig: TestClient, build: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(web_app, "_FONT_DEADLINE_S", 0.3, raising=False)

    def drip() -> Iterator[bytes]:
        for _ in range(40):
            time.sleep(0.05)
            yield b"x"

    _host(rig, build, tmp_path / "fonts", lambda _: httpx.Response(200, content=drip()))
    began = time.monotonic()
    assert _font(rig, MANY[0]).status_code == 503
    assert time.monotonic() - began < 1.5
    assert not list((tmp_path / "fonts").glob("*"))


def test_only_a_few_pictures_are_fetched_at_once(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    release, lock = threading.Event(), threading.Lock()
    running, most = 0, 0

    def fetched(_: str) -> bytes:
        nonlocal running, most
        with lock:
            running += 1
            most = max(most, running)
        release.wait(30)
        with lock:
            running -= 1
        return JPEG

    ticket = _ticket(client)
    monkeypatch.setattr(media, "fetch_cover", fetched)
    wanted = "https://cdn-images.dzcdn.net/images/cover/abc/500x500-a.jpg"
    with ThreadPoolExecutor(20) as pool:
        asked = [pool.submit(client.get, "/encore/picture", params={**ticket, "u": wanted}) for _ in range(20)]
        _until(lambda: running >= 8)
        time.sleep(0.5)
        release.set()
        assert [f.result().status_code for f in asked] == [200] * 20, "the others waited their turn, none was refused"
    assert most == 8, most


@pytest.mark.parametrize("path", ["/play", "/encore/play", "/encore/play/"])
def test_a_server_without_the_browser_app_says_so_in_words(tmp_path: Path, path: str) -> None:
    settings = Settings(
        data_dir=tmp_path / "data",
        music_dir=tmp_path / "music",
        navidrome_url="http://navidrome.invalid",
        youtube=False,
        web_app_dir=tmp_path / "nowhere",
    )
    with TestClient(create_app(settings, verifier=FakeVerifier()), client=PROXY) as client:
        answer = client.get(path, headers=HOME)
        assert answer.status_code == 404 and answer.headers["content-type"].startswith("text/html")
        assert "does not have the browser app" in answer.text


def _until(done: Callable[[], bool], seconds: float = 20.0) -> None:
    end = time.monotonic() + seconds
    while not done():
        assert time.monotonic() < end, "it never got there"
        time.sleep(0.02)


def test_a_big_ask_of_a_video_picture_tries_the_sharp_one_and_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    small = "https://i.ytimg.com/vi/abcdefghijk/mqdefault.jpg"
    asked: list[str] = []

    def fetch(address: str) -> bytes | None:
        asked.append(address.rsplit("/", 1)[1])
        return b"picture" if address == small else None  # a video without a 1280x720 one

    monkeypatch.setattr(media, "fetch_cover", fetch)
    assert media.fetch_picture(small, 768) == b"picture"
    assert asked == ["maxresdefault.jpg", "hq720.jpg", "mqdefault.jpg"]
    asked.clear()
    assert media.fetch_picture(small, 256) == b"picture"
    assert asked == ["mqdefault.jpg"]
