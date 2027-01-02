"""The Jam over HTTP (P4-02 slice 2a): who may do what, what is stored, the one-device lease, and who is out the moment they are signed out."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server import jam_store
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.db import Database
from encore_server.errors import ApiError
from encore_server.routes import jam as jam_routes
from encore_server.setup_code import ALPHABET
from tests.conftest import FakeVerifier, creds, resolve, song
from tests.test_accounts import FakeAdmin
from tests.test_api import V1, sign_in

SPEAKER = {"plays": True, "ready": True}
REMOTE = {"plays": False, "ready": True}
CODE = re.compile(rf"^[{ALPHABET}]{{5}}-[{ALPHABET}]{{5}}$")


def two_songs(client: TestClient) -> list[str]:
    return [resolve(client, "marwa", song(f"Song {i}"))[0]["id"] for i in range(2)]


def start(client: TestClient, headers: dict[str, str], said: dict[str, Any] = SPEAKER, **extra: Any) -> dict[str, Any]:
    response = client.post(f"{V1}/jams", headers=headers, json={**said, **extra})
    assert response.status_code == 201, response.text
    return response.json()  # type: ignore[no-any-return]


def join(client: TestClient, headers: dict[str, str], code: str, said: dict[str, Any] = SPEAKER) -> Any:
    return client.post(f"{V1}/jams/join", headers=headers, json={"code": code, **said})


def press(
    client: TestClient, headers: dict[str, str], jm: str, base: int, op: str, key: str = "op-00000001", **params: Any
) -> Any:
    body = {"operationId": key, "baseRev": base, "command": {"op": op, **params}}
    return client.post(f"{V1}/jams/{jm}/commands", headers=headers, json=body)


def current(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    response = client.get(f"{V1}/jams/current", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()  # type: ignore[no-any-return]


def names(jam_: dict[str, Any]) -> list[str]:
    return [m["name"] for m in jam_["members"]]


def said(response: Any) -> tuple[int, str, str]:
    error = response.json()["error"]
    return response.status_code, error["code"], error["message"]


def devices(client: TestClient, headers: dict[str, str]) -> dict[str, str]:
    return {d["name"]: d["id"] for d in client.get(f"{V1}/me/devices", headers=headers).json()["items"]}


def test_a_jam_begins_with_what_the_device_shows_and_the_server_describes_the_songs(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    refs = two_songs(client)
    made = start(client, phone, start={"refs": refs, "index": 1, "posMs": 5_000, "playing": True})
    assert CODE.match(made["code"]) and made["attached"] is True and isinstance(made["serverTime"], int)
    state = made["jam"]
    assert [e["song"]["title"] for e in state["queue"]] == ["Song 0", "Song 1"]
    assert (state["index"], state["playing"], state["anchor"]["posMs"]) == (1, True, 5_000)
    assert state["members"][0]["devices"][0]["name"] == "Phone"
    assert "nextEntry" not in state and "removed" not in state

    here = client.app.state.services.identity.server_id  # type: ignore[attr-defined]
    lying = {"title": "Something else entirely", "durationMs": 1, "origin": {"server": "another", "ref": "sr_other"}}
    added = press(client, phone, state["id"], state["rev"], "add", ref=refs[0], at="end", song=lying).json()["jam"]
    assert added["queue"][-1]["song"]["title"] == "Song 0", "a client names a ref; it never describes the song"
    assert [e["song"]["origin"] for e in added["queue"]] == [{"server": here, "ref": e["ref"]} for e in added["queue"]]
    unknown = press(client, phone, state["id"], added["rev"], "add", key="op-00000002", ref="sr_" + "0" * 26, at="end")
    assert unknown.status_code == 404


def test_a_friend_joins_with_the_code_however_it_is_typed(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    answer = join(client, hers, made["code"].replace("-", "").lower())
    assert answer.status_code == 200, answer.text
    assert answer.json()["attached"] is True and len(answer.json()["jam"]["members"]) == 2
    assert current(client, hers)["jam"]["id"] == made["jam"]["id"]


def test_every_answer_says_who_is_asking(client: TestClient) -> None:
    """A person's device that is not attached must find its person in the Jam, to say where it is ("Your Jam is on <device>")."""
    phone, hers, spare = (
        sign_in(client, device="Phone"),
        sign_in(client, "nina", "Her phone"),
        sign_in(client, "nina", "Her tablet"),
    )
    made = start(client, phone)
    join(client, hers, made["code"])
    elsewhere = current(client, spare)
    nina = client.get(f"{V1}/me", headers=spare).json()["id"]
    assert elsewhere["attached"] is False and elsewhere["you"]["id"] == nina
    assert [m["name"] for m in elsewhere["jam"]["members"] if m["person"] == elsewhere["you"]] == ["nina"]
    assert made["you"] == made["jam"]["members"][0]["person"]


def test_every_code_that_lets_nobody_in_answers_the_same(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    jm = made["jam"]["id"]
    wrong = said(join(client, hers, "AAAAA-AAAAA"))
    assert wrong[0] == 404 and wrong[2] == jam_store.NO_SUCH_CODE

    closed = press(client, phone, jm, 99, "closed", closed=True).json()["jam"]
    assert said(join(client, hers, made["code"])) == wrong, "closed to newcomers"
    press(client, phone, jm, closed["rev"], "closed", key="op-00000002", closed=False)

    inside = join(client, hers, made["code"]).json()["jam"]
    nina = inside["members"][1]["person"]
    press(client, phone, jm, inside["rev"], "kick", key="op-00000003", person=nina)
    assert said(join(client, hers, made["code"])) == wrong, "removed"
    assert current(client, hers)["jam"] is None

    other = sign_in(client, "nina", "Another")
    assert client.delete(f"{V1}/jams/{jm}/me", headers=phone).status_code == 200, "the host leaves"
    assert said(join(client, other, made["code"])) == wrong, "ended"
    assert said(join(client, other, 12345)) == wrong, "not even a code"  # type: ignore[arg-type]


def test_a_person_is_in_one_jam_at_most(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    mine = start(client, phone)
    again = client.post(f"{V1}/jams", headers=phone, json=SPEAKER)
    assert again.status_code == 409 and again.json()["error"]["details"]["jam"] == mine["jam"]["id"]
    start(client, hers, start={"refs": two_songs(client)[:1]})  # one with a song is never given up
    both = join(client, hers, mine["code"])
    assert both.status_code == 409


@pytest.mark.parametrize(
    "method, path",
    [
        ("post", "/jams"),
        ("post", "/jams/join"),
        ("get", "/jams/current"),
        ("post", "/jams/{jm}/invites"),
        ("post", "/jams/{jm}/invites/accept"),
        ("post", "/jams/{jm}/invites/decline"),
        ("post", "/jams/{jm}/me"),
        ("put", "/jams/{jm}/me"),
        ("delete", "/jams/{jm}/me"),
        ("post", "/jams/{jm}/commands"),
    ],
)
def test_only_a_device_token_opens_a_jam_call(client: TestClient, method: str, path: str) -> None:
    """The music server's login with somebody's device id in a header is not a device."""
    phone = sign_in(client, device="Phone")
    made = start(client, phone)
    headers = {"X-Encore-Device": devices(client, phone)["Phone"]}
    extra: dict[str, Any] = {} if method in ("get", "delete") else {"json": {**SPEAKER, "code": made["code"]}}
    response = client.request(
        method.upper(), V1 + path.format(jm=made["jam"]["id"]), params=creds("marwa"), headers=headers, **extra
    )
    assert response.status_code == 401, response.text
    assert current(client, phone)["jam"]["rev"] == made["jam"]["rev"]


def test_a_jam_answers_nothing_to_somebody_who_is_not_in_it(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    jm = start(client, phone)["jam"]["id"]
    for response in (
        press(client, hers, jm, 99, "pause"),
        client.post(f"{V1}/jams/{jm}/me", headers=hers, json=SPEAKER),
        client.put(f"{V1}/jams/{jm}/me", headers=hers, json={"plays": True}),
        client.delete(f"{V1}/jams/{jm}/me", headers=hers),
    ):
        assert response.status_code == 403 and "jam" not in response.json(), response.text
    assert press(client, hers, "jm_" + "0" * 26, 1, "pause").status_code == 404
    hers_now = current(client, hers)
    assert (hers_now["jam"], hers_now["attached"]) == (None, False)


def test_a_command_sent_twice_does_one_thing(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    refs = two_songs(client)
    state = start(client, phone)["jam"]
    first = press(client, phone, state["id"], state["rev"], "add", ref=refs[0], at="end").json()["jam"]
    again = press(client, phone, state["id"], state["rev"], "add", ref=refs[0], at="end")
    assert again.status_code == 200 and again.json()["jam"]["rev"] == first["rev"] and len(again.json()["jam"]["queue"]) == 1
    other = press(client, phone, state["id"], state["rev"], "add", ref=refs[1], at="end")
    assert other.status_code == 400 and len(current(client, phone)["jam"]["queue"]) == 1
    for broken in ({"operationId": "short", "baseRev": 1, "command": {"op": "play"}}, {"baseRev": 1, "command": {"op": "play"}}):
        assert client.post(f"{V1}/jams/{state['id']}/commands", headers=phone, json=broken).status_code == 400


def test_a_press_made_before_the_latest_change_changes_nothing(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    state = start(client, phone, start={"refs": two_songs(client), "playing": True})["jam"]
    moved = press(client, phone, state["id"], state["rev"], "next", entry=1).json()["jam"]
    late = press(client, phone, state["id"], state["rev"], "pause", key="op-00000002")
    assert late.status_code == 200 and late.json()["jam"]["playing"] is True and late.json()["jam"]["rev"] == moved["rev"]


def test_a_new_code_replaces_the_old_one(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    fresh = press(client, phone, made["jam"]["id"], made["jam"]["rev"], "newCode").json()["code"]
    assert CODE.match(fresh) and fresh != made["code"]
    assert join(client, hers, made["code"]).status_code == 404
    assert join(client, hers, fresh).status_code == 200


def test_the_code_is_stored_only_under_the_servers_secret(client: TestClient) -> None:
    code = start(client, sign_in(client, device="Phone"))["code"]
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        row = conn.execute("SELECT state, code_hash FROM jam").fetchone()
    bare = code.replace("-", "")
    assert bare not in row["state"] and code not in row["state"]
    assert row["code_hash"] not in (bare, hashlib.sha256(bare.encode()).hexdigest()) and len(row["code_hash"]) == 64


def test_join_tries_are_limited(client: TestClient) -> None:
    hers = sign_in(client, "nina", "Her phone")
    answers = [join(client, hers, "AAAAA-AAAAA").status_code for _ in range(11)]
    assert answers[:10] == [404] * 10 and answers[10] == 429


def test_a_device_that_sounds_in_a_jam_takes_the_lease_and_playing_alone_takes_it_back(client: TestClient) -> None:
    """P2-09 and P4-02: the same person is never heard from two devices."""
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    ids = devices(client, phone)
    assert client.post(f"{V1}/playback/claim", headers=phone).json()["claimed"] is True
    token = phone["Authorization"].split()[1]
    with client.websocket_connect("/encore/live") as socket:
        socket.send_json({"type": "auth", "token": token})
        assert socket.receive_json()["type"] == "hello"
        made = start(client, tablet, start={"refs": two_songs(client)})
        seen = {event["type"]: event for event in (socket.receive_json(), socket.receive_json())}
    assert seen["device.takeover"] == {"type": "device.takeover", "by": ids["Tablet"], "name": "Tablet"}
    assert client.get(f"{V1}/playback", headers=phone).json()["state"]["activeDevice"] == ids["Tablet"]

    assert client.post(f"{V1}/playback/claim", headers=phone).json()["claimed"] is True
    jam_now = current(client, tablet)["jam"]
    assert [d["plays"] for d in jam_now["members"][0]["devices"]] == [False], (
        "the speaker in the Jam stops sounding, and stays as a remote"
    )
    assert jam_now["rev"] > made["jam"]["rev"]

    back = client.put(f"{V1}/jams/{made['jam']['id']}/me", headers=tablet, json={"plays": True})
    assert back.status_code == 200
    assert client.get(f"{V1}/playback", headers=phone).json()["state"]["activeDevice"] == ids["Tablet"]


def test_a_remote_takes_no_lease(client: TestClient) -> None:
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    client.post(f"{V1}/playback/claim", headers=phone)
    start(client, tablet, REMOTE)
    assert client.get(f"{V1}/playback", headers=phone).json()["state"]["activeDevice"] == devices(client, phone)["Phone"]


def test_somebody_signed_out_leaves_the_jam_at_once(client: TestClient) -> None:
    phone, spare = sign_in(client, device="Phone"), sign_in(client, device="Spare")
    hers = sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    join(client, hers, made["code"])
    assert client.post(f"{V1}/auth/logout", headers=hers).status_code == 200
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        state = json.loads(conn.execute("SELECT state FROM jam").fetchone()["state"])
        assert conn.execute("SELECT COUNT(*) FROM jam_member").fetchone()[0] == 1
    assert len(state["members"]) == 1, "gone without anybody having to ask"
    gone = client.delete(f"{V1}/me/devices/{devices(client, spare)['Phone']}", headers=spare)
    assert gone.status_code == 200
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        assert conn.execute("SELECT COUNT(*) FROM jam").fetchone()[0] == 0, "ended without anybody asking, and nothing of it kept"
    assert current(client, spare)["jam"] is None, "the host's device was revoked: the Jam ended"
    assert join(client, sign_in(client, "nina", "Again"), made["code"]).status_code == 404


def test_a_locked_person_is_taken_out(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    join(client, hers, made["code"])
    nina = next(p for p in client.get(f"{V1}/people", params=creds("marwa")).json()["items"] if p["username"] == "nina")["id"]
    assert client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True}).status_code == 200
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        state = json.loads(conn.execute("SELECT state FROM jam").fetchone()["state"])
    assert len(state["members"]) == 1


def test_a_device_signed_out_by_a_command_line_tool_is_caught_at_the_next_call(client: TestClient) -> None:
    """`encore reset-password` runs in another process: no hook of this server hears it."""
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    join(client, hers, made["code"])
    database: Database = client.app.state.services.db  # type: ignore[attr-defined]
    with database.tx() as conn:
        conn.execute("UPDATE device SET revoked_at = 1 WHERE name = 'Her phone'")
    assert names(current(client, phone)["jam"]) == [names(made["jam"])[0]]
    assert join(client, hers, made["code"]).status_code == 401


def test_a_new_password_takes_the_other_devices_out(tmp_path: Path, verifier: FakeVerifier) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=FakeAdmin(verifier))) as client:  # type: ignore[arg-type]
        host, other = sign_in(client, "nina", "Her phone"), sign_in(client, "nina", "Her tablet")
        start(client, other)
        changed = client.post(
            f"{V1}/me/password", headers=host, json={"oldPassword": "pw-nina", "newPassword": "a quite new one"}
        )
        assert changed.status_code == 200, changed.text
        with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
            assert conn.execute("SELECT COUNT(*) FROM jam").fetchone()[0] == 0


def test_the_store_itself_refuses_a_device_that_is_signed_out(client: TestClient) -> None:
    """The second layer: the check made inside the transaction, for a device revoked between the sign-in of a request and its change."""
    phone = sign_in(client, device="Phone")
    jm = start(client, phone)["jam"]["id"]
    services = client.app.state.services  # type: ignore[attr-defined]
    place = jam_store.Place(services.identity.server_id, services.stream_key)
    with services.db.tx() as conn:
        row = conn.execute("SELECT id, person FROM device WHERE name = 'Phone'").fetchone()
        conn.execute("UPDATE device SET revoked_at = 1 WHERE id = ?", (row["id"],))
    body = {"operationId": "op-00000001", "baseRev": 99, "command": {"op": "pause"}}
    for call in (
        lambda conn: jam_store.command(conn, place, jm, row["person"], row["id"], body),
        lambda conn: jam_store.current(conn, place, row["person"], row["id"]),
        lambda conn: jam_store.create(conn, place, row["person"], row["id"], SPEAKER),
    ):
        with pytest.raises(ApiError) as refused, services.db.tx() as conn:
            call(conn)
        assert refused.value.code == "unauthorized"


def test_an_ended_jam_leaves_nothing_behind(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    made = start(client, phone)
    press(client, phone, made["jam"]["id"], made["jam"]["rev"], "setRepeat", mode="all")
    assert client.delete(f"{V1}/jams/{made['jam']['id']}/me", headers=phone).status_code == 200
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        assert [
            conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in ("jam", "jam_member", "jam_operation")
        ] == [0, 0, 0]


def test_only_the_newest_commands_of_a_jam_are_remembered(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jam_store, "MAX_OPERATIONS", 3)
    phone = sign_in(client, device="Phone")
    state = start(client, phone)["jam"]
    for n in range(1, 8):
        assert press(client, phone, state["id"], 1, "pause", key=f"op-0000000{n}").status_code == 200
    with client.app.state.services.db.read() as conn:  # type: ignore[attr-defined]
        kept = [row[0] for row in conn.execute("SELECT operation_id FROM jam_operation ORDER BY rowid")]
    assert kept == ["op-00000005", "op-00000006", "op-00000007"]


def test_a_person_changes_a_jam_only_so_fast(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(jam_routes, "CHANGES_PER_PERSON", 3)
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    jm = start(client, phone)["jam"]["id"]  # starting one counts too: it can name 500 songs
    answers = [press(client, phone, jm, 1, "pause", key=f"op-0000000{n}").status_code for n in range(1, 4)]
    assert answers == [200, 200, 429]
    assert client.put(f"{V1}/jams/{jm}/me", headers=phone, json={"plays": False}).status_code == 429
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 429, "however many devices"
    assert client.post(f"{V1}/jams", headers=phone, json=SPEAKER).status_code == 429


def test_signing_out_nothing_looks_at_no_jam(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """A revoke that revokes nothing, or one of a person in no Jam, must not read Jams while the database is held."""
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    start(client, phone)
    looked: list[str] = []
    real = jam_store._reconciled
    monkeypatch.setattr(
        jam_store, "_reconciled", lambda conn, place, state: (looked.append(state["id"]), real(conn, place, state))[1]
    )
    assert client.delete(f"{V1}/me/devices/dv_{'0' * 26}", headers=phone).status_code == 200
    assert client.post(f"{V1}/auth/logout", headers=hers).status_code == 200
    assert looked == []


@pytest.mark.parametrize("code", ["\\ud800\\ud800\\ud800", "ABCDE-\\u00c9\\u00c9\\u00c9\\u00c9\\u00c9", "x" * 200, ""])
def test_a_code_that_is_no_code_is_answered_like_any_wrong_one(client: TestClient, code: str) -> None:
    hers = sign_in(client, "nina", "Her phone")
    body = '{"code": "' + code + '", "plays": true, "ready": true}'
    response = client.post(f"{V1}/jams/join", headers={**hers, "Content-Type": "application/json"}, content=body.encode())
    assert said(response) == (404, "not_found", jam_store.NO_SUCH_CODE)


def test_being_in_a_jam_does_not_tell_a_closed_code_from_a_wrong_one(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    mine = start(client, phone)
    press(client, phone, mine["jam"]["id"], mine["jam"]["rev"], "closed", closed=True)
    start(client, hers)
    assert said(join(client, hers, mine["code"])) == said(join(client, hers, "AAAAA-AAAAA"))


@pytest.fixture
def with_admin(tmp_path: Path, verifier: FakeVerifier) -> Iterator[TestClient]:
    """A server that can change a password at its music server."""
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier, navidrome_admin=FakeAdmin(verifier))) as client:  # type: ignore[arg-type]
        yield client


def hear(client: TestClient, headers: dict[str, str], act: Callable[[], None]) -> list[dict[str, Any]]:
    """What this device is told while [act] runs. Read up to a marker sent afterwards, so that a missing message fails instead of waiting."""
    person = client.get(f"{V1}/me", headers=headers).json()["id"]
    heard: list[dict[str, Any]] = []
    with client.websocket_connect("/encore/live") as socket:
        socket.send_json({"type": "auth", "token": headers["Authorization"].split()[1]})
        assert socket.receive_json()["type"] == "hello"
        act()
        client.app.state.services.hub.publish(person, {"type": "test.end"})  # type: ignore[attr-defined]
        while (event := socket.receive_json())["type"] != "test.end":
            heard.append(event)
    return heard


def takeovers(heard: list[dict[str, Any]]) -> list[str]:
    return [event["by"] for event in heard if event["type"] == "device.takeover"]


def holder(client: TestClient, headers: dict[str, str]) -> str:
    return client.get(f"{V1}/playback", headers=headers).json()["state"]["activeDevice"]  # type: ignore[no-any-return]


def one_room(client: TestClient, jm: str, by: dict[str, str], member: int) -> None:
    """The host makes the first device of the [member]th person the only one that sounds."""
    device = current(client, by)["jam"]["members"][member]["devices"][0]["device"]
    made = press(client, by, jm, 99, "output", key="op-one-room", output={"mode": "one", "device": device})
    assert made.status_code == 200 and made.json()["jam"]["output"]["mode"] == "one", made.text


@pytest.mark.parametrize(
    "how",
    [
        "the host plays alone on the tablet",
        "the room's device is revoked",
        "the room's device signs out",
        "the host changes their password on the tablet",
        "a tool signs the room's device out",
    ],
)
def test_whoever_becomes_a_speaker_takes_their_lease(with_admin: TestClient, how: str) -> None:
    """The host's Jam sounds in one room (the host's phone). A friend plays alone on their phone and joins on their tablet, which the one room
    leaves silent. The room goes without anybody asking for the friend's tablet to sound: it is a speaker again, so it takes the friend's
    lease and the phone is told."""
    client = with_admin
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    hers, her_tablet = sign_in(client, "nina", "Her phone"), sign_in(client, "nina", "Her tablet")
    made = start(client, phone, start={"refs": two_songs(client)})  # an empty Jam takes nobody's lease
    jm = made["jam"]["id"]
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 200
    one_room(client, jm, phone, 0)
    mine, theirs = devices(client, phone), devices(client, hers)
    assert client.post(f"{V1}/playback/claim", headers=hers).json()["claimed"] is True
    assert join(client, her_tablet, made["code"]).status_code == 200
    assert holder(client, hers) == theirs["Her phone"], "silent in the one room: no claim"

    def the_room_goes() -> None:
        if how == "the host plays alone on the tablet":
            assert client.post(f"{V1}/playback/claim", headers=tablet).json()["claimed"] is True
        elif how == "the room's device is revoked":
            assert client.delete(f"{V1}/me/devices/{mine['Phone']}", headers=tablet).status_code == 200
        elif how == "the room's device signs out":
            assert client.post(f"{V1}/auth/logout", headers=phone).status_code == 200
        elif how == "the host changes their password on the tablet":
            body = {"oldPassword": "pw-marwa", "newPassword": "a quite new one"}
            assert client.post(f"{V1}/me/password", headers=tablet, json=body).status_code == 200
        else:  # a command-line tool in another process: found when somebody asks for the Jam
            with client.app.state.services.db.tx() as conn:  # type: ignore[attr-defined]
                conn.execute("UPDATE device SET revoked_at = 1 WHERE id = ?", (mine["Phone"],))
            assert current(client, tablet)["jam"]["output"] == {"mode": "everyone"}

    heard = hear(client, hers, the_room_goes)
    assert takeovers(heard) == [theirs["Her tablet"]]
    assert holder(client, hers) == theirs["Her tablet"]


def test_a_locked_persons_room_hands_the_speakers_their_lease(client: TestClient) -> None:
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    hers = sign_in(client, "nina", "Her phone")
    made = start(client, phone, REMOTE, start={"refs": two_songs(client)})
    jm = made["jam"]["id"]
    assert join(client, hers, made["code"]).status_code == 200
    one_room(client, jm, phone, 1)
    assert client.post(f"{V1}/playback/claim", headers=phone).json()["claimed"] is True
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=SPEAKER).status_code == 200
    mine = devices(client, phone)
    assert holder(client, phone) == mine["Phone"], "the tablet is silent in the one room"
    nina = next(p for p in client.get(f"{V1}/people", params=creds("marwa")).json()["items"] if p["username"] == "nina")["id"]

    def lock() -> None:
        assert client.patch(f"{V1}/people/{nina}", params=creds("marwa"), json={"locked": True}).status_code == 200

    heard = hear(client, phone, lock)
    assert takeovers(heard) == [mine["Tablet"]]
    assert holder(client, phone) == mine["Tablet"]


def test_looking_at_a_jam_writes_nothing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    phone = sign_in(client, device="Phone")
    made = start(client, phone)
    current(client, phone)

    def no_writing() -> None:
        raise AssertionError("reading the Jam took the write lock")

    monkeypatch.setattr(client.app.state.services.db, "tx", no_writing)  # type: ignore[attr-defined]
    assert current(client, phone)["jam"]["id"] == made["jam"]["id"]


def test_a_jam_survives_a_restart(tmp_path: Path, verifier: FakeVerifier) -> None:
    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    with TestClient(create_app(settings, verifier=verifier)) as client:
        phone = sign_in(client, device="Phone")
        made = start(client, phone)
    with TestClient(create_app(settings, verifier=verifier)) as client:
        assert current(client, phone)["jam"]["id"] == made["jam"]["id"]
        assert join(client, sign_in(client, "nina", "Her phone"), made["code"]).status_code == 200


# ------------------------------------------------------------------------------------------------ one person, two devices


def test_an_empty_jam_takes_nobodys_lease(client: TestClient) -> None:
    """Opening the Jam page starts one: it must not stop what the person's other device is playing."""
    phone, tablet, laptop = (sign_in(client, device=name) for name in ("Phone", "Tablet", "Laptop"))
    hers, her_tablet = sign_in(client, "nina", "Her phone"), sign_in(client, "nina", "Her tablet")
    ids, theirs = devices(client, phone), devices(client, hers)
    assert client.post(f"{V1}/playback/claim", headers=tablet).json()["claimed"] is True
    assert client.post(f"{V1}/playback/claim", headers=hers).json()["claimed"] is True

    made = start(client, phone)
    jm = made["jam"]["id"]
    assert holder(client, phone) == ids["Tablet"], "the start"
    assert client.post(f"{V1}/jams/{jm}/me", headers=laptop, json=SPEAKER).status_code == 200
    assert holder(client, phone) == ids["Tablet"], "a second device stepping in"
    assert client.put(f"{V1}/jams/{jm}/me", headers=phone, json={"plays": True}).status_code == 200
    assert holder(client, phone) == ids["Tablet"], "switching it on"
    assert join(client, her_tablet, made["code"]).status_code == 200
    assert holder(client, hers) == theirs["Her phone"], "a friend coming into an empty Jam"

    # The first song is what takes over.
    now = current(client, phone)["jam"]
    added = press(client, phone, jm, now["rev"], "add", ref=two_songs(client)[0], at="end", queued=True)
    assert added.status_code == 200, added.text
    assert holder(client, phone) == ids["Phone"]
    assert holder(client, hers) == theirs["Her tablet"]


def test_a_friends_code_gives_up_your_own_empty_jam_on_every_device(client: TestClient) -> None:
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    hers = sign_in(client, "nina", "Her phone")
    own = start(client, phone)
    assert client.post(f"{V1}/jams/{own['jam']['id']}/me", headers=tablet, json=SPEAKER).status_code == 200
    theirs = start(client, hers)
    assert join(client, phone, "AAAAA-AAAAA").status_code == 404
    assert current(client, phone)["jam"]["id"] == own["jam"]["id"], "a wrong code costs nothing"

    heard: list[dict[str, Any]] = hear(client, tablet, lambda: join(client, phone, theirs["code"]))
    assert [(e["id"], e["type"]) for e in heard if e["type"] == "jam.ended"] == [(own["jam"]["id"], "jam.ended")]
    for device in (phone, tablet):
        assert current(client, device)["jam"]["id"] == theirs["jam"]["id"]
    assert len(current(client, hers)["jam"]["members"]) == 2
    assert join(client, sign_in(client, "nina", "Her tablet"), own["code"]).status_code == 404, "the empty one is over"


def test_a_jam_with_a_song_or_a_friend_is_never_given_up_for_a_code(client: TestClient) -> None:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    theirs = start(client, hers)
    own = start(client, phone, start={"refs": two_songs(client)[:1]})
    assert join(client, phone, theirs["code"]).status_code == 409
    assert current(client, phone)["jam"]["id"] == own["jam"]["id"]


def test_adding_to_your_own_empty_jam_makes_this_device_the_one_that_plays(client: TestClient) -> None:
    """The phone was turned into a remote by playing on the tablet; a song added from the phone must be heard there."""
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    ids = devices(client, phone)
    jm = start(client, phone)["jam"]["id"]
    assert client.post(f"{V1}/playback/claim", headers=tablet).json()["claimed"] is True
    now = current(client, phone)["jam"]
    assert [d["plays"] for d in now["members"][0]["devices"]] == [False], "a remote"

    added = press(client, phone, jm, now["rev"], "add", ref=two_songs(client)[0], at="end", queued=True)
    assert added.status_code == 200, added.text
    assert [d["plays"] for d in added.json()["jam"]["members"][0]["devices"]] == [True]
    assert holder(client, phone) == ids["Phone"]


def test_a_new_code_is_seen_by_every_device(client: TestClient) -> None:
    """A device still showing the old code must be able to tell that it is dead."""
    phone = sign_in(client, device="Phone")
    made = start(client, phone)
    assert made["jam"].get("codeRev", 0) == 0
    fresh = press(client, phone, made["jam"]["id"], made["jam"]["rev"], "newCode").json()
    assert fresh["jam"]["codeRev"] == 1 and fresh["jam"]["rev"] > made["jam"]["rev"]
