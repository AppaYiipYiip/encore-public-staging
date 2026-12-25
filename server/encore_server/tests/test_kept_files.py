"""A phone needs only its device and a signed address: a kept song and a cover come from the music server through the Encore server's own account
(docs/tasks P2-20, docs/11 ADR-R40 prerequisite). The person's music-server login is never needed and never forwarded."""

from __future__ import annotations

import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from encore_server import refs
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.navidrome import NavidromeClient
from tests.conftest import FakeVerifier, creds, resolve, song
from tests.test_stream_route import DATA, Source

V1 = "/encore/api/v1"
AUDIO = bytes(range(256)) * 400  # 100 kB of "mp3"
PICTURE = b"\xff\xd8\xff\xe0 pretend this is a jpeg " * 20
PLACEHOLDER = b"RIFF\x00\x00\x00\x00WEBP the music server's made-up picture" * 20


ERROR_PAGE = b"<html>bad gateway</html>"
ODD_PICTURES = {
    "al-proxied": (200, {"content-type": "image/jpeg", "cache-control": "no-store"}, PICTURE),
    "al-502": (502, {"content-type": "text/html", "cache-control": "no-store"}, ERROR_PAGE),
    "al-404": (404, {"content-type": "text/html", "cache-control": "no-store"}, ERROR_PAGE),
    "al-503-picture": (503, {"content-type": "image/webp", "cache-control": "no-store"}, PLACEHOLDER),
    "al-page": (200, {"content-type": "text/html", "cache-control": "no-store"}, ERROR_PAGE),
    "al-empty": (200, {"content-type": "image/jpeg"}, b""),
}


def streamed(data: bytes) -> Iterator[bytes]:
    """The body as a real response has it: a stream read once, in pieces (a bytes body would arrive already read)."""
    return iter([data[i : i + 8192] for i in range(0, len(data), 8192)])


class MusicServer:
    """What the music server does for the Encore server's own account: streams, pictures, and the text answers it gives for things it does not have."""

    def __init__(self) -> None:
        self.requests: list[httpx.Request] = []
        self.has_song = True
        self.made_up_headers = {"cache-control": "no-store"}

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        query = dict(request.url.params)
        if query.get("u") != "admin":
            return httpx.Response(200, headers={"content-type": "text/xml"}, content=b"<subsonic-response status='failed'/>")
        if request.url.path.endswith("/stream.view"):
            if not self.has_song or query.get("id") != "nd-42":
                return httpx.Response(200, headers={"content-type": "text/xml"}, content=b"<subsonic-response status='failed'/>")
            wanted = request.headers.get("range")
            if wanted and wanted.startswith("bytes="):
                start, _, end = wanted[6:].partition("-")
                first, last = int(start), int(end) if end else len(AUDIO) - 1
                return httpx.Response(
                    206,
                    headers={
                        "content-type": "audio/mpeg",
                        "content-range": f"bytes {first}-{last}/{len(AUDIO)}",
                        "accept-ranges": "bytes",
                    },
                    content=streamed(AUDIO[first : last + 1]),
                )
            return httpx.Response(200, headers={"content-type": "audio/mpeg", "accept-ranges": "bytes"}, content=streamed(AUDIO))
        if request.url.path.endswith("/getCoverArt.view"):
            if query.get("id") == "al-1":
                return httpx.Response(200, headers={"content-type": "image/jpeg"}, content=PICTURE)
            asked = query.get("id")
            # The made-up picture: what it gives for an album it has no art for, and when asked for nothing.
            if asked in (None, "al-2"):
                return httpx.Response(200, headers={"content-type": "image/webp", **self.made_up_headers}, content=PLACEHOLDER)
            if asked in ODD_PICTURES:
                status, headers, content = ODD_PICTURES[asked]
                return httpx.Response(status, headers=headers, content=content)
            if asked == "al-gone":
                raise httpx.ConnectError("refused", request=request)
            code = 70 if asked == "al-9" else 0
            failed = {"subsonic-response": {"status": "failed", "error": {"code": code, "message": "x"}}}
            return httpx.Response(200, json=failed)
        return httpx.Response(404)


@pytest.fixture()
def rig(tmp_path: Path, verifier: FakeVerifier):  # type: ignore[no-untyped-def]
    music = MusicServer()
    source = Source(tmp_path / "work")
    navidrome = NavidromeClient(
        "http://navidrome.test", "admin", "admin-password", client=httpx.Client(transport=httpx.MockTransport(music))
    )
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "music", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, youtube=source, navidrome=navidrome)) as client:  # type: ignore[arg-type]
        yield client, source, music


def kept_ref(client: TestClient) -> str:
    ref = str(resolve(client, "marwa", song())[0]["id"])
    with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
        refs.attach_file(conn, ref, navidrome_song_id="nd-42", path=None, codec="mp3", bitrate_kbps=192)
    return ref


def address(client: TestClient, ref: str, user: str = "marwa") -> str:
    response = client.get(f"{V1}/refs/{ref}/stream-url", params=creds(user))
    assert response.status_code == 200, response.text
    return str(response.json()["url"])


def test_a_kept_song_comes_from_the_music_server_as_the_servers_own_account(rig) -> None:  # type: ignore[no-untyped-def]
    client, source, music = rig
    url = address(client, kept_ref(client))

    response = client.get(url)

    assert response.status_code == 200 and response.content == AUDIO
    assert response.headers["content-type"] == "audio/mpeg" and response.headers["accept-ranges"] == "bytes"
    assert source.asked == [], "YouTube is not asked for a song the server keeps"
    asked = next(r.url.params for r in music.requests if "id" in r.url.params)
    assert asked["u"] == "admin" and asked["id"] == "nd-42"
    assert not {"p", "e", "sig"} & set(asked), "the person's signed address is not passed on"
    assert "marwa" not in str(music.requests[-1].url), "nothing of the person's login reaches the music server"


def test_range_is_passed_on_so_a_kept_song_can_be_jumped_in(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig
    url = address(client, kept_ref(client))

    response = client.get(url, headers={"Range": "bytes=1000-1999"})

    assert response.status_code == 206 and response.content == AUDIO[1000:2000]
    assert response.headers["content-range"] == f"bytes 1000-1999/{len(AUDIO)}"


def test_the_quality_a_phone_asks_for_is_passed_on_and_checked(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, music = rig
    url = address(client, kept_ref(client))

    assert client.get(url + "&maxBitRate=128&format=mp3").status_code == 200
    asked = next(r.url.params for r in music.requests if "id" in r.url.params)
    assert asked["maxBitRate"] == "128" and asked["format"] == "mp3"

    assert client.get(url + "&maxBitRate=99999").status_code == 400
    # Not a number for int(): thousands of digits, and a superscript that isdigit() accepts (the same unguarded parsing as F-B21).
    assert client.get(url + "&maxBitRate=" + "9" * 5000).status_code == 400
    assert client.get(url + "&maxBitRate=%C2%B2").status_code == 400
    assert client.get(url + "&format=exe").status_code == 400
    assert client.get(url + "&maxBitRate=0&format=raw").status_code == 200
    assert "maxBitRate" not in music.requests[-1].url.params and "format" not in music.requests[-1].url.params


def test_a_song_the_music_server_has_lost_is_played_from_youtube_instead(rig) -> None:  # type: ignore[no-untyped-def]
    client, source, music = rig
    music.has_song = False
    url = address(client, kept_ref(client))

    response = client.get(url)

    assert response.status_code == 200 and response.content == DATA
    assert len(source.asked) == 1


def test_an_address_that_was_changed_or_has_expired_is_refused(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, music = rig
    url = address(client, kept_ref(client))

    assert client.get(url.replace("sig=", "sig=0")).status_code == 401
    assert client.get(url.replace("&e=", "&e=1")).status_code == 401
    assert not any(r.url.path.endswith("/stream.view") for r in music.requests)


def test_a_cover_has_a_signed_address_and_comes_from_the_music_server(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, music = rig
    answer = client.get(f"{V1}/covers/al-1/url", params={**creds("marwa"), "size": 300})
    assert answer.status_code == 200, answer.text
    url = answer.json()["url"]

    response = client.get(url)

    assert response.status_code == 200 and response.content == PICTURE
    assert response.headers["content-type"] == "image/jpeg" and "max-age" in response.headers["cache-control"]
    asked = next(r.url.params for r in music.requests if "id" in r.url.params)
    assert asked["id"] == "al-1" and asked["size"] == "300" and asked["u"] == "admin"


def test_the_music_servers_made_up_picture_is_not_passed_on_as_a_real_one(rig) -> None:  # type: ignore[no-untyped-def]
    """RS1-albumcover: an owned album with no art showed the music server's placeholder disc, cached for a day.

    The music server marks that picture `no-store`; the app refuses exactly that marker (cover_file_service.dart), but this
    route rewrote the header to a day's cache, so the disc was kept and drawn as if it were the album's cover."""
    client, _source, _music = rig
    url = client.get(f"{V1}/covers/al-2/url", params=creds("marwa")).json()["url"]

    response = client.get(url)

    assert response.status_code == 404, (
        f"the made-up picture was served as a real one ({response.status_code}, {response.headers.get('cache-control')!r})"
    )
    # The mark a phone needs to drop a placeholder it kept.
    assert response.headers.get("x-encore-picture") == "none"


def cover_answer(client: TestClient, cover_id: str):  # type: ignore[no-untyped-def]
    return client.get(client.get(f"{V1}/covers/{cover_id}/url", params=creds("marwa")).json()["url"])


def test_the_made_up_picture_is_known_by_its_bytes_whatever_a_proxy_does_to_the_headers(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, music = rig
    music.made_up_headers = {"cache-control": "public, max-age=3600", "etag": '"proxy"'}

    assert cover_answer(client, "al-2").headers.get("x-encore-picture") == "none"


def test_real_art_marked_no_store_is_real_art(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig

    response = cover_answer(client, "al-proxied")

    assert response.status_code == 200 and response.content == PICTURE


@pytest.mark.parametrize("cover_id", ["al-502", "al-404", "al-503-picture", "al-page", "al-empty", "al-failed", "al-gone"])
def test_an_error_answer_is_an_error_and_neither_a_picture_nor_no_picture(rig, cover_id: str) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig

    response = cover_answer(client, cover_id)

    assert response.status_code == 503
    assert "x-encore-picture" not in response.headers


def test_an_id_the_music_server_does_not_know_is_not_found_without_the_mark(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig

    response = cover_answer(client, "al-9")

    assert response.status_code == 404 and "x-encore-picture" not in response.headers


def test_covers_are_refused_without_the_signature_and_for_ids_that_are_not_ids(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig
    url = client.get(f"{V1}/covers/al-1/url", params=creds("marwa")).json()["url"]

    assert client.get(url.replace("sig=", "sig=0")).status_code == 401
    assert client.get("/encore/cover/al-1").status_code in (400, 401)
    assert client.get(f"{V1}/covers/../etc/url", params=creds("marwa")).status_code == 404
    assert client.get(f"{V1}/covers/al-1/url", params={**creds("marwa"), "size": 5}).status_code == 400
    assert client.get(client.get(f"{V1}/covers/al-9/url", params=creds("marwa")).json()["url"]).status_code == 404


def test_one_cover_pass_opens_any_picture_for_a_week_and_nothing_else(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig
    answer = client.get(f"{V1}/covers/pass", params=creds("marwa"))
    assert answer.status_code == 200, answer.text
    body = answer.json()
    ticket = body["pass"]
    assert set(ticket) == {"p", "e", "sig"}
    week_s = 7 * 24 * 3600
    assert week_s - 60 <= int(ticket["e"]) - time.time() <= week_s + 60
    assert body["expiresAt"] == int(ticket["e"]) * 1000

    # The same pass opens every picture, at any size, with no further round trip to the server.
    for cover_id, size in (("al-1", 300), ("al-1", 64)):
        response = client.get(f"/encore/cover/{cover_id}", params={**ticket, "size": size})
        assert response.status_code == 200 and response.content == PICTURE

    # A pass is for pictures: it is not the address of a song, and a changed or an old one is refused.
    ref = kept_ref(client)
    assert client.get(f"/encore/stream/{ref}", params=ticket).status_code == 401
    assert client.get("/encore/cover/al-1", params={**ticket, "sig": "0" * 32}).status_code == 401
    assert client.get("/encore/cover/al-1", params={**ticket, "e": "1"}).status_code == 401
    assert client.get("/encore/cover/al-1", params={**ticket, "p": "someone-else"}).status_code == 401
    assert client.get("/encore/cover/al-1", params={"size": 300}).status_code in (400, 401)


def test_a_cover_signature_that_is_not_ascii_is_refused_like_a_wrong_one(rig) -> None:  # type: ignore[no-untyped-def]
    """F-B21: the same unguarded `compare_digest` is on the cover address: a non-ASCII `sig` is a 401, not a 500."""
    client, _source, _music = rig
    ticket = client.get(f"{V1}/covers/pass", params=creds("marwa")).json()["pass"]

    response = client.get("/encore/cover/al-1", params={**ticket, "sig": "ü" * 32})

    assert response.status_code == 401


def test_a_cover_pass_needs_a_signed_in_device(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, _music = rig

    assert client.get(f"{V1}/covers/pass").status_code == 401


def test_a_download_can_ask_for_the_length_of_a_transcoded_song(rig) -> None:  # type: ignore[no-untyped-def]
    client, _source, music = rig
    url = address(client, kept_ref(client))

    assert client.get(url + "&maxBitRate=128&format=mp3&estimateContentLength=true").status_code == 200
    assert music.requests[-1].url.params["estimateContentLength"] == "true"

    assert client.get(url).status_code == 200
    assert "estimateContentLength" not in music.requests[-1].url.params
    assert client.get(url + "&estimateContentLength=maybe").status_code == 400
