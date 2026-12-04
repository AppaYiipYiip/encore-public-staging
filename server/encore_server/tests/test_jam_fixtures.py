"""One contract for the Jam (P4-02 slice 4a): REAL answers and live frames of the real server, saved where the app's tests read them. When they
change, this test fails until the file is written again (`ENCORE_WRITE_FIXTURES=1 pytest tests/test_jam_fixtures.py`) and the app is changed
to read them. Ids, times and the code differ from run to run and are replaced by fixed ones, in the order they first appear."""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from encore_server import jam
from tests.conftest import resolve, song
from tests.test_api import V1, sign_in
from tests.test_jam_live import database, ear, ident
from tests.test_jam_routes import REMOTE, SPEAKER, current, join, press, start

FIXTURE = Path(__file__).resolve().parents[3] / "app" / "test" / "fixtures" / "server" / "jam.json"
#: A fixed time for every time the server says.
THEN = 1_700_000_000_000
_ID = re.compile(r"^(jm|pn|dv|sr)_[0-9A-Z]{26}$")
_CODE = re.compile(r"^[0-9A-Z]{5}-[0-9A-Z]{5}$")


def fixed(value: Any, names: dict[str, str], server_id: str, key: str = "") -> Any:
    if isinstance(value, dict):
        return {k: fixed(v, names, server_id, k) for k, v in value.items()}
    if isinstance(value, list):
        return [fixed(v, names, server_id, key) for v in value]
    if key in ("serverMs", "serverTime"):
        return THEN
    if key == "posMs" and value != 1_000:
        return 2_000  # a position taken while it played: it differs by the milliseconds of the run
    if isinstance(value, str):
        if value == server_id:
            return "server-here"
        if _ID.match(value):
            prefix = value[:2]
            return names.setdefault(value, f"{prefix}_{sum(1 for n in names.values() if n.startswith(prefix)) + 1:026d}")
        if _CODE.match(value):
            return "ABCDE-FGHJK"
    return value


def stored(client: TestClient, jm: str) -> dict[str, Any]:
    with database(client).read() as conn:
        return json.loads(conn.execute("SELECT state FROM jam WHERE id = ?", (jm,)).fetchone()["state"])  # type: ignore[no-any-return]


def shown(client: TestClient, jm: str) -> dict[str, Any]:
    """A snapshot with the server's own answer to "who sounds", for the app's derivation of the same."""
    state = stored(client, jm)
    return {"jam": jam.snapshot(state), "sounding": [device["id"] for device in jam.sounding(state)]}


#: The commands the app builds, written by the app's own test (`jam_server_test.dart`): the other half of the contract.
APP_COMMANDS = FIXTURE.with_name("jam-app-commands.json")


def test_every_command_the_app_builds_is_one_the_rules_take() -> None:
    commands = json.loads(APP_COMMANDS.read_text(encoding="utf-8"))
    assert {c["op"] for c in commands} == set(jam._COMMANDS) - {"setVolume"}, "volume is not built in the app yet"

    def here(name: str) -> dict[str, str]:
        return {"server": "home", "id": name}

    def device(name: str) -> dict[str, Any]:
        return {"device": here(name), "name": name, "plays": True, "ready": True}

    songs = [(f"sr_{n}", {"title": str(n), "durationMs": 200_000}) for n in range(1, 5)]
    made = jam.new("jm_x", here("pn_host"), "host", device("dv_host"), now_ms=0, songs=songs, index=1)
    state = jam.join(made.state, here("pn_friend"), "friend", device("dv_friend"), now_ms=0).state
    for command in commands:
        sent = command if command["op"] != "add" else {**command, "song": {"title": "added", "durationMs": 1_000}}
        outcome = jam.apply(state, here("pn_host"), here("dv_host"), sent, base_rev=state["rev"], now_ms=1_000)
        assert outcome.refused is None, (command, outcome.refused)


def test_the_jams_answers_and_frames_are_the_saved_fixture_the_apps_tests_read(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    tablet = sign_in(client, device="Tablet")
    hers = sign_in(client, "nina", "Nina's phone")
    refs = [
        resolve(client, "marwa", song(title, artist))[0]["id"]
        for title, artist in (("Time", "Pink Floyd"), ("Get Lucky", "Daft Punk"))
    ]
    added = resolve(client, "nina", song("Kifak Inta", "Fairouz"))[0]["id"]

    answers: dict[str, Any] = {}
    answers["nothing"] = current(client, phone)
    made = start(client, phone, start={"refs": refs, "index": 0, "posMs": 1_000, "playing": False})
    answers["started"] = made
    jm = made["jam"]["id"]
    answers["attachedAsRemote"] = client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).json()
    frames: list[dict[str, Any]] = []
    snapshots: list[dict[str, Any]] = []
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        answers["joined"] = join(client, hers, made["code"], SPEAKER).json()
        friend.socket.send_json({"type": "jam.clock", "t0": 12345.5})
        while (frame := friend.socket.receive_json())["type"] != "jam.clock":
            pass
        frames.append(frame)
        press(client, hers, jm, 99, "add", key="op-fixture-01", ref=added, at="next")
        press(client, phone, jm, 99, "play", key="op-fixture-02")
        frames.extend(friend.heard()[-1:])
        snapshots.append(shown(client, jm))  # everyone: two speakers and a remote
        client.put(f"{V1}/jams/{jm}/me", headers=hers, json={"ready": False})
        snapshots.append(shown(client, jm))  # a device that cannot start sound without a tap
        client.put(f"{V1}/jams/{jm}/me", headers=hers, json={"ready": True, "can": {"nudge": False, "volume": False}})
        room = current(client, phone)["jam"]["members"][1]["devices"][0]["device"]
        press(client, phone, jm, 999, "output", key="op-fixture-03", output={"mode": "one", "device": room})
        snapshots.append(shown(client, jm))  # one room: the friend's phone only
        answers["latePress"] = press(client, hers, jm, 1, "pause", key="op-fixture-04").json()
        answers["onlyTheHost"] = press(client, hers, jm, 999, "end", key="op-fixture-05").json()
        answers["badCode"] = join(client, sign_in(client, "mia", "Mia's phone"), "AAAAA-AAAAA").json()
        friend.heard()
        press(client, phone, jm, 999, "kick", key="op-fixture-06", person=ident(current(client, phone)["jam"], 1))
        frames.extend(friend.heard())
        answers["ended"] = press(client, phone, jm, 999, "end", key="op-fixture-07").json()
        frames.extend(f for f in host.heard() if f["type"] == "jam.ended")

    server_id = client.app.state.services.identity.server_id  # type: ignore[attr-defined]
    names: dict[str, str] = {}
    body = fixed({"answers": answers, "frames": frames, "snapshots": snapshots}, names, server_id)
    for error in ("onlyTheHost", "badCode"):
        body["answers"][error]["error"].pop("requestId", None)
    for snapshot in body["snapshots"]:  # where the server says the song is, five seconds after the anchor
        at = THEN + 5_000
        snapshot["later"] = {"at": at, "posMs": jam.position_ms(snapshot["jam"], at)}
    text = json.dumps(body, indent=1, ensure_ascii=False) + "\n"

    if os.environ.get("ENCORE_WRITE_FIXTURES") == "1":
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(text, encoding="utf-8", newline="\n")

    assert FIXTURE.is_file(), "run with ENCORE_WRITE_FIXTURES=1 once to write it"
    assert json.loads(FIXTURE.read_text(encoding="utf-8")) == body
    kinds = [f["type"] for f in body["frames"]]
    assert kinds[0] == "jam.clock" and "jam.state" in kinds and kinds.count("jam.ended") == 1, kinds
    assert [len(s["sounding"]) for s in body["snapshots"]] == [2, 1, 1]
