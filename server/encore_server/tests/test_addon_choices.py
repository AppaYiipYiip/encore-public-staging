"""The add-on cards: several switches chosen together, and the server starting over by itself so that they are what it does (docs/35; `POST /admin/addons/choose`).

The last test is the fault and its cure with a real server process: a stored choice used to wait for somebody to restart the server by hand.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import zipfile
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server import host_settings
from tests.test_addons import HOME, PROXY, V1, items, make_app, token


@pytest.fixture()
def rig(tmp_path: Path) -> Iterator[TestClient]:
    _, app = make_app(tmp_path)
    with TestClient(app, client=PROXY) as client:
        yield client


def choose(client: TestClient, headers: dict[str, str], states: dict[str, str], **more: Any) -> Any:
    return client.post(f"{V1}/admin/addons/choose", json={"states": states, **more}, headers=headers)


def test_every_add_on_offered_as_a_card_says_so_and_what_is_not_built_is_not(rig: TestClient) -> None:
    found = items(rig, token(rig, "marwa"))
    cards = {i: a["card"] for i, a in found.items() if a["card"]}
    assert set(cards) == {
        "youtube",
        "lossless",
        "catalogue",
        "album-pass",
        "lyrics",
        "away",
        "backups",
        "recommendations",
        "music-web-page",
    }
    assert cards["album-pass"]["page"] == cards["catalogue"]["page"] == 1
    assert [i for i, c in cards.items() if c["folded"]] == ["music-web-page"]


def test_switching_off_what_others_need_switches_them_off_with_it(rig: TestClient) -> None:
    owner = token(rig, "marwa")
    done = choose(rig, owner, {"catalogue": "off"})
    assert done.status_code == 200, done.text
    found = {i["id"]: i for i in done.json()["items"]}
    assert [found[i]["state"] for i in ("catalogue", "album-pass")] == ["off"] * 2
    assert found["recommendations"]["state"] == "runs", "the shelves can do without the catalogue"
    assert done.json()["selfRestart"] is False and done.json()["restarting"] is False, "no server process here to restart"
    assert found["catalogue"]["restartNeeded"] is True


def test_nothing_is_stored_when_one_of_the_switches_cannot_be(rig: TestClient) -> None:
    owner = token(rig, "marwa")
    for states in (
        {"lyrics": "off", "away": "runs"},
        {"lyrics": "off", "federation": "runs"},
        {"lyrics": "off", "music-web-page": "runs"},  # a risk nobody was shown
        {"lyrics": "off", "nothing": "off"},
        {"lyrics": "yours"},
    ):
        refused = choose(rig, owner, states)
        assert refused.status_code in (400, 404, 409, 422), (states, refused.text)
        assert items(rig, owner)["lyrics"]["state"] == "runs", states
    choose(rig, owner, {"catalogue": "off"})
    refused = choose(rig, owner, {"album-pass": "runs"}, riskTextVersions={"album-pass": 1})
    assert refused.status_code == 409 and "Pictures, search and artist pages" in refused.text


def test_a_risk_is_switched_on_only_with_the_words_that_were_shown(rig: TestClient) -> None:
    owner = token(rig, "marwa")
    done = choose(rig, owner, {"music-web-page": "runs"}, riskTextVersions={"music-web-page": 1})
    assert done.status_code == 200, done.text
    assert {i["id"]: i["state"] for i in done.json()["items"]}["music-web-page"] == "runs"


def test_only_the_owner_at_home_chooses(rig: TestClient) -> None:
    token(rig, "marwa")
    assert choose(rig, token(rig, "nina"), {"lyrics": "off"}).status_code == 403
    assert choose(rig, {"X-Forwarded-For": "203.0.113.9"}, {"lyrics": "off"}).status_code == 404


def test_what_was_chosen_is_what_the_server_does_after_it_starts_again_whatever_env_says(tmp_path: Path) -> None:
    def started(**env: Any) -> Any:
        return make_app(tmp_path, **env)[1]

    # .env says on, the Host says off
    app = started()
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        assert app.state.services.lyrics is not None and app.state.services.settings.recommendations
        choose(client, owner, {"catalogue": "off", "lyrics": "off"})
    for _ in range(2):  # and it survives a second start
        app = started()
        with TestClient(app, client=PROXY) as client:
            svc = app.state.services
            features = client.get(f"{V1}/info", headers=HOME).json()["features"]
            assert not {"catalogue", "lyrics", "radio"} & set(features)
            assert svc.lyrics is None and not svc.catalogue.enabled and not svc.settings.album_pass
            assert not any(i["restartNeeded"] for i in items(client, token(client, "marwa")).values())
    # .env says off, the Host says on
    app = started(lyrics=False, catalogue=False, recommendations=False, album_pass=False)
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        choose(
            client,
            owner,
            {"catalogue": "runs", "lyrics": "runs", "recommendations": "runs", "album-pass": "runs", "youtube": "runs"},
            riskTextVersions={"album-pass": 1},
        )
    app = started(lyrics=False, catalogue=False, recommendations=False, album_pass=False)
    with TestClient(app, client=PROXY) as client:
        features = client.get(f"{V1}/info", headers=HOME).json()["features"]
        assert {"catalogue", "lyrics", "radio"} <= set(features)
        assert app.state.services.settings.album_pass and app.state.services.settings.youtube


def test_youtube_chosen_off_leaves_the_server_no_way_to_fetch(tmp_path: Path) -> None:
    def started() -> Any:
        settings = make_app(tmp_path)[0]
        from dataclasses import replace

        from encore_server.api import create_app
        from tests.conftest import FakeVerifier

        return create_app(replace(settings, youtube=True, auto_tools=False, workers=False), verifier=FakeVerifier())

    with TestClient(started(), client=PROXY) as client:
        assert client.app.state.services.youtube is not None  # type: ignore[attr-defined]
        choose(client, token(client, "marwa"), {"youtube": "off"})
    with TestClient(started(), client=PROXY) as client:
        svc = client.app.state.services  # type: ignore[attr-defined]
        assert svc.youtube is None and svc.keeper is None and svc.tools is None


def test_backups_are_what_the_computer_said_and_unknown_until_it_has(tmp_path: Path) -> None:
    settings, app = make_app(tmp_path)
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        assert items(client, owner)["backups"]["state"] is None
        for said, state in ((True, "runs"), (False, "off")):
            (settings.data_dir / "host-status.json").write_text(
                json.dumps({"writtenAt": int(time.time() * 1000), "nightlyBackup": said}), encoding="utf-8"
            )
            assert items(client, owner)["backups"]["state"] == state


def test_what_this_server_cannot_do_says_why_and_cannot_be_switched_on(rig: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    owner = token(rig, "marwa")
    assert items(rig, owner)["youtube"]["cannot"] is None
    monkeypatch.setattr("importlib.util.find_spec", lambda name: None)
    assert "without the parts" in items(rig, owner)["youtube"]["cannot"]
    refused = choose(rig, owner, {"youtube": "runs"})
    assert refused.status_code == 409 and "without the parts" in refused.text


# ---------------------------------------------------------------------------------------------------------------------- a real server process

START = """
import functools, sys
from encore_server import __main__ as entry
from tests.conftest import FakeVerifier
entry.create_app = functools.partial(entry.create_app, verifier=FakeVerifier())
entry.main([])
"""


@pytest.mark.skipif(
    sys.platform == "win32", reason="Windows ends the process and starts another for an exec; the server runs on Linux"
)
@pytest.mark.parametrize("fetched", [False, True], ids=["the image's yt-dlp", "a fetched yt-dlp"])
def test_a_real_server_starts_over_by_itself_and_does_what_was_chosen(tmp_path: Path, fetched: bool) -> None:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = {
        **os.environ,
        "ENCORE_DATA_DIR": str(tmp_path / "data"),
        "ENCORE_MUSIC_DIR": str(tmp_path / "music"),
        "ENCORE_NAVIDROME_URL": "http://navidrome.invalid",
        "ENCORE_HOST": "127.0.0.1",
        "ENCORE_PORT": str(port),
        "ENCORE_YOUTUBE": "0",
        "ENCORE_AUTO_TOOLS": "0",
    }
    env.pop("ENCORE_LYRICS", None)
    env.pop("PYTHONPATH", None)
    wheel = None
    if fetched:
        # as an install that fetched a newer copy: the updater's switches on, its workers off (nothing is asked of the internet)
        env.update({"ENCORE_YOUTUBE": "1", "ENCORE_AUTO_TOOLS": "1", "ENCORE_WORKERS": "0"})
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])
        wheel = fetched_copy(tmp_path / "data")

    def call(method: str, path: str, body: dict[str, Any] | None = None, token: str = "") -> dict[str, Any]:
        headers = {"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})}
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(f"http://127.0.0.1:{port}{V1}{path}", data=data, method=method, headers=headers)
        with urllib.request.urlopen(request, timeout=10) as answer:
            return dict(json.loads(answer.read()))

    def features_until(done: Any) -> list[str]:
        deadline = time.monotonic() + 40
        found: list[str] | None = None
        while time.monotonic() < deadline:
            try:
                found = call("GET", "/info")["features"]
                if done(found):
                    return found
            except OSError:
                pass
            assert server.poll() is None, "the server process ended"
            time.sleep(0.2)
        raise AssertionError(f"the server never got there: {found}")

    server = subprocess.Popen(  # noqa: S603
        [sys.executable, "-c", START], env=env, cwd=Path(__file__).resolve().parents[1]
    )
    try:
        assert "lyrics" in features_until(lambda f: True)
        login = {"username": "marwa", "password": "pw-marwa", "deviceName": "browser", "deviceKind": "web"}
        owner = call("POST", "/auth/login", login)["deviceToken"]
        # the fault: a choice that is only stored changes nothing
        call("PUT", "/admin/addons/lyrics", {"state": "off"}, owner)
        time.sleep(2)
        assert "lyrics" in call("GET", "/info")["features"]
        answer = call("POST", "/admin/addons/choose", {"states": {"lyrics": "off"}}, owner)
        assert answer["restarting"] is True
        assert "lyrics" not in features_until(lambda f: "lyrics" not in f)
        assert server.poll() is None, "the same process, started over"
        if wheel is not None:
            assert wheel.is_file(), "the copy it runs is not deleted from under it"
            assert call("GET", "/admin/addons", token=owner)["items"], "and the server still answers about its add-ons"
    finally:
        server.kill()
        server.wait(timeout=10)
    with host_settings.Database(tmp_path / "data" / "encore.db").read() as conn:
        assert conn.execute("SELECT value FROM host_setting WHERE key = 'boot.lyrics'").fetchone()["value"] == "off"


# ---------------------------------------------------------------------------------------------------------------------- nobody's choice is made for them


def stored(app: Any) -> dict[str, str]:
    return host_settings.HostSettings(app.state.services.db).addon_states()


def test_saving_with_nothing_changed_stores_nothing_that_nobody_chose(tmp_path: Path) -> None:
    """`.env` has the pictures off; Real albums needs them. Nothing the Host did not change may be stored, or they stay off when `.env` is
    turned back on."""
    app = make_app(tmp_path, catalogue=False)[1]
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        assert choose(client, owner, {}).status_code == 200
        assert stored(app) == {}
        assert choose(client, owner, {"lyrics": "off"}).status_code == 200
        assert stored(app) == {"lyrics": "off"}


@pytest.mark.parametrize("door", ["the cards", "one switch"])
def test_pictures_switched_on_later_do_not_start_real_albums_without_its_warning(tmp_path: Path, door: str) -> None:
    app = make_app(tmp_path, catalogue=False)[1]
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        if door == "the cards":
            answer = choose(client, owner, {"catalogue": "runs"})
        else:
            answer = client.put(f"{V1}/admin/addons/catalogue", json={"state": "runs"}, headers=owner)
        assert answer.status_code == 200, answer.text
    again = make_app(tmp_path, catalogue=False)[1]
    with TestClient(again, client=PROXY) as client:
        settings = client.app.state.services.settings  # type: ignore[attr-defined]
        assert settings.catalogue and not settings.album_pass, "nothing is written into a file before its warning was accepted"


def test_pictures_switched_on_with_the_warning_accepted_keep_real_albums(tmp_path: Path) -> None:
    app = make_app(tmp_path, catalogue=False)[1]
    with TestClient(app, client=PROXY) as client:
        owner = token(client, "marwa")
        done = choose(client, owner, {"catalogue": "runs", "album-pass": "runs"}, riskTextVersions={"album-pass": 1})
        assert done.status_code == 200, done.text
    again = make_app(tmp_path, catalogue=False)[1]
    with TestClient(again, client=PROXY) as client:
        assert client.app.state.services.settings.album_pass  # type: ignore[attr-defined]


# ---------------------------------------------------------------------------------------------------------------------- a fetched yt-dlp and the restart


def fetched_copy(data: Path, version: str = "2999.1.1") -> Path:
    """What the server keeps after it fetched a newer yt-dlp (docs/11 ADR-R39): a wheel with its metadata, and the pointer to it."""
    wheel = data / "tools" / "yt-dlp" / "wheels" / f"yt_dlp-{version}-py3-none-any.whl"
    wheel.parent.mkdir(parents=True)
    with zipfile.ZipFile(wheel, "w") as archive:
        archive.writestr("yt_dlp/__init__.py", "MARK = 1\n")
        archive.writestr("yt_dlp/version.py", f"__version__ = {version!r}\n")
        archive.writestr(f"yt_dlp-{version}.dist-info/METADATA", f"Metadata-Version: 2.1\nName: yt-dlp\nVersion: {version}\n")
    pointer = {"version": version, "wheel": wheel.name, "sha256": hashlib.sha256(wheel.read_bytes()).hexdigest()}
    (wheel.parent.parent / "current.json").write_text(json.dumps(pointer), encoding="utf-8")
    return wheel
