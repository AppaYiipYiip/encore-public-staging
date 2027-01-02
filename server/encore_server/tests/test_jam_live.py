"""The Jam on the live channel (P4-02 slice 2b): who hears what, the clock, who is closed, the six idle hours, and a slow device."""

from __future__ import annotations

import asyncio
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest
from fastapi import WebSocket
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from encore_server import jam_live, jam_store, live
from encore_server.api import create_app
from encore_server.config import Settings
from encore_server.errors import ApiError
from encore_server.ids import now_ms
from encore_server.jam_live import JamWatch
from encore_server.live import Hub
from encore_server.routes import live as live_routes
from tests.conftest import FakeVerifier, creds
from tests.test_api import V1, sign_in
from tests.test_jam_routes import REMOTE, SPEAKER, current, devices, join, press, start, two_songs

HOUR = 3600 * 1000


class Ear:
    """One device listening on the live channel."""

    def __init__(self, client: TestClient, socket: Any, person: str, device: str) -> None:
        self.client, self.socket, self.person, self.device = client, socket, person, device
        self._marks = 0

    def heard(self) -> list[dict[str, Any]]:
        """Everything of a Jam this device has been sent since the last look. Read up to a marker sent to it now, so that a missing frame
        fails instead of waiting for ever."""
        self._marks += 1
        hub: Hub = self.client.app.state.services.hub  # type: ignore[attr-defined]
        hub.publish(self.person, {"type": "test.mark", "n": self._marks}, only_device=self.device)
        found: list[dict[str, Any]] = []
        while True:
            frame = self.socket.receive_json()
            if frame["type"] == "test.mark" and frame["n"] == self._marks:
                return found
            if frame["type"].startswith("jam."):
                found.append(frame)

    def closed_by_now(self) -> tuple[int, list[dict[str, Any]]]:
        """After a call that has returned: the channel closes before a marker sent now arrives. Fails, without waiting, when it stays open."""
        hub: Hub = self.client.app.state.services.hub  # type: ignore[attr-defined]
        hub.publish(self.person, {"type": "test.mark", "n": -1}, only_device=self.device)
        before: list[dict[str, Any]] = []
        with pytest.raises(WebSocketDisconnect) as closed:
            while True:
                frame = self.socket.receive_json()
                if frame["type"] == "test.mark":
                    pytest.fail(f"the channel stayed open; it had been sent {before}")
                before.append(frame)
        return closed.value.code, before

    def next_jam(self, at_most: int = 10) -> dict[str, Any]:
        """The next frame of a Jam, for one sent beside what the test did (not inside a call that has returned): it waits for it, and the
        channel's pings (set short by the test) keep a missing one from hanging."""
        for _ in range(at_most):
            frame = self.socket.receive_json()
            if frame["type"].startswith("jam."):
                return frame  # type: ignore[no-any-return]
        raise AssertionError("nothing of a Jam arrived")

    def until_closed(self, at_most: int = 6) -> tuple[int, list[dict[str, Any]]]:
        """The close code, and what still arrived before it; fails when the channel stays open."""
        before: list[dict[str, Any]] = []
        with pytest.raises(WebSocketDisconnect) as closed:
            for _ in range(at_most):
                before.append(self.socket.receive_json())
        return closed.value.code, before


@contextmanager
def ear(client: TestClient, headers: dict[str, str]) -> Iterator[Ear]:
    person = client.get(f"{V1}/me", headers=headers).json()["id"]
    device = next(d["id"] for d in client.get(f"{V1}/me/devices", headers=headers).json()["items"] if d["thisDevice"])
    with client.websocket_connect("/encore/live") as socket:
        socket.send_json({"type": "auth", "token": headers["Authorization"].split()[1]})
        assert socket.receive_json()["type"] == "hello"
        yield Ear(client, socket, person, device)


def database(client: TestClient) -> Any:
    return client.app.state.services.db  # type: ignore[attr-defined]


def place(client: TestClient) -> jam_store.Place:
    services = client.app.state.services  # type: ignore[attr-defined]
    return jam_store.Place(services.identity.server_id, services.stream_key)


def sql(client: TestClient, statement: str, *values: object) -> list[Any]:
    with database(client).tx() as conn:
        return list(conn.execute(statement, values).fetchall())


def ident(jam_: dict[str, Any], member: int) -> dict[str, str]:
    return jam_["members"][member]["person"]  # type: ignore[no-any-return]


def two_in_a_jam(client: TestClient) -> tuple[dict[str, str], dict[str, str], dict[str, Any]]:
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    assert join(client, hers, made["code"]).status_code == 200
    return phone, hers, made


# ------------------------------------------------------------------------------------------------ who hears what


def test_everybody_attached_hears_a_change_and_nobody_else(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    tablet, stranger = sign_in(client, device="Tablet"), sign_in(client, "mia", "Mia's phone")
    jm = made["jam"]["id"]
    with ear(client, phone) as host, ear(client, tablet) as idle, ear(client, hers) as friend, ear(client, stranger) as other:
        for one in (host, idle, friend, other):
            one.heard()
        done = press(client, phone, jm, 99, "setRepeat", mode="all").json()["jam"]
        for one in (host, friend):
            [frame] = one.heard()
            assert frame == {"type": "jam.state", "state": done}
            assert "nextEntry" not in frame["state"] and "removed" not in frame["state"] and "code" not in frame
        assert idle.heard() == [] and other.heard() == []
        press(client, phone, jm, 99, "setRepeat", mode="all")  # the same press again
        press(client, phone, jm, 99, "pause", key="op-00000002")  # it is paused already
        assert host.heard() == [] and friend.heard() == [], "nothing changed: nothing is said"


def test_a_device_that_connects_is_sent_the_jam_it_is_in(client: TestClient) -> None:
    phone, _hers, _made = two_in_a_jam(client)
    tablet, stranger = sign_in(client, device="Tablet"), sign_in(client, "mia", "Mia's phone")
    with ear(client, phone) as host:
        assert host.heard() == [{"type": "jam.state", "state": current(client, phone)["jam"]}]
    for headers in (tablet, stranger):
        with ear(client, headers) as one:
            assert one.heard() == []


def test_a_device_that_connects_after_somebody_was_signed_out_hears_the_jam_as_it_is(client: TestClient) -> None:
    phone, _hers, _made = two_in_a_jam(client)
    sql(client, "UPDATE device SET revoked_at = 1 WHERE name = 'Her phone'")  # a command-line tool
    with ear(client, phone) as host:
        frames = host.heard()
        assert frames and all(len(f["state"]["members"]) == 1 for f in frames), frames


def test_whoever_is_removed_is_told_and_hears_nothing_more(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    jm = made["jam"]["id"]
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        her = ident(current(client, phone)["jam"], 1)
        assert press(client, phone, jm, 99, "kick", person=her).status_code == 200
        assert friend.heard() == [{"type": "jam.ended", "id": jm, "why": "removed"}]
        [state] = host.heard()
        assert len(state["state"]["members"]) == 1
        press(client, phone, jm, 99, "setRepeat", key="op-00000002", mode="all")
        assert friend.heard() == [] and len(host.heard()) == 1


def test_whoever_asked_is_not_told_that_it_is_over_for_them(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    tablet, third = sign_in(client, device="Tablet"), sign_in(client, "mia", "Mia's phone")
    jm = made["jam"]["id"]
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 200
    assert join(client, third, made["code"]).status_code == 200
    with ear(client, phone) as host, ear(client, tablet) as remote, ear(client, hers) as friend, ear(client, third) as leaver:
        for one in (host, remote, friend, leaver):
            one.heard()
        assert client.delete(f"{V1}/jams/{jm}/me", headers=third).status_code == 200
        assert leaver.heard() == [], "it asked: its answer says so"
        assert [len(f["state"]["members"]) for f in friend.heard()] == [2]
        host.heard(), remote.heard()

        assert client.delete(f"{V1}/jams/{jm}/me", headers=phone).status_code == 200
        assert host.heard() == [], "its person is still in, on the tablet"
        assert [f["type"] for f in friend.heard()] == ["jam.state"]
        remote.heard()

        assert client.delete(f"{V1}/jams/{jm}/me", headers=tablet).status_code == 200  # the host's last device
        assert friend.heard() == [{"type": "jam.ended", "id": jm, "why": "host_left"}]
        assert remote.heard() == []
        assert host.heard() == [{"type": "jam.ended", "id": jm, "why": "host_left"}], "it left, and its person's Jam is now over"


def test_the_host_ends_the_jam_from_one_of_two_devices(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    tablet = sign_in(client, device="Tablet")
    jm = made["jam"]["id"]
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 200
    assert press(client, hers, jm, 99, "end").status_code == 403, "only the host"
    with ear(client, phone) as host, ear(client, tablet) as other, ear(client, hers) as friend:
        for one in (host, other, friend):
            one.heard()
        answer = press(client, phone, jm, 99, "end", key="op-00000002")
        assert answer.status_code == 200 and answer.json()["jam"]["ended"] is True
        assert friend.heard() == other.heard() == [{"type": "jam.ended", "id": jm, "why": "host_left"}]
        assert host.heard() == [], "it asked"
    assert jams(client) == 0 and current(client, tablet)["jam"] is None


@pytest.mark.parametrize(
    ("done_by", "why"),
    [
        ("my other device ends it", "host_left"),
        ("the host ends it", "host_left"),
        ("the host removes me", "removed"),
        ("I leave", "left"),
    ],
)
def test_a_device_that_only_offers_the_jam_is_told_when_it_is_over_for_its_person(
    client: TestClient, done_by: str, why: str
) -> None:
    """It is not attached and is sent nothing of the Jam, but it may be showing "Your Jam is on ...": found in the walk of 4 Dec 2026, where
    nothing ever took that back."""
    phone, hers, made = two_in_a_jam(client)
    mine_host = done_by == "my other device ends it"
    tablet = sign_in(client, device="Tablet") if mine_host else sign_in(client, "nina", "Her tablet")
    stranger = sign_in(client, "mia", "Mia's phone")
    jm = made["jam"]["id"]
    with ear(client, tablet) as offering, ear(client, stranger) as other:
        offering.heard(), other.heard()
        if done_by in ("my other device ends it", "the host ends it"):
            assert press(client, phone, jm, 99, "end").status_code == 200
        elif done_by == "the host removes me":
            assert press(client, phone, jm, 99, "kick", person=ident(current(client, phone)["jam"], 1)).status_code == 200
        else:
            assert client.delete(f"{V1}/jams/{jm}/me", headers=hers).status_code == 200
        assert offering.heard() == [{"type": "jam.ended", "id": jm, "why": why}]
        assert other.heard() == [], "nothing to somebody who was never in it"


def test_a_change_that_leaves_me_in_says_nothing_to_my_device_that_is_not_attached(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    spare = sign_in(client, "nina", "Her spare")
    jm = made["jam"]["id"]
    with ear(client, spare) as offering:
        offering.heard()
        assert press(client, phone, jm, 99, "setRepeat", mode="all").status_code == 200
        assert client.put(f"{V1}/jams/{jm}/me", headers=hers, json={"ready": False}).status_code == 200
        assert offering.heard() == []


def test_a_signed_out_device_is_closed_and_sent_nothing_of_the_jam(client: TestClient) -> None:
    phone, hers, _made = two_in_a_jam(client)
    spare = sign_in(client, "nina", "Her spare")
    her_phone = devices(client, spare)["Her phone"]
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        assert client.delete(f"{V1}/me/devices/{her_phone}", headers=spare).status_code == 200
        code, before = friend.closed_by_now()
        assert code == 4401 and [f for f in before if f["type"].startswith("jam.")] == []
        [state] = host.heard()
        assert len(state["state"]["members"]) == 1


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE device SET revoked_at = 1 WHERE id = ?",
        "UPDATE device SET kind = 'web', created_at = 1, last_seen = 1 WHERE id = ?",
    ],
    ids=["revoked by a tool", "a browser past its limit"],
)
def test_a_device_found_signed_out_by_somebody_elses_call_has_its_channel_closed(client: TestClient, statement: str) -> None:
    phone, hers, made = two_in_a_jam(client)
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        sql(client, statement, friend.device)
        assert press(client, phone, made["jam"]["id"], 99, "setRepeat", mode="all").status_code == 200
        code, before = friend.closed_by_now()
        assert code == 4401 and before == []
        assert [len(f["state"]["members"]) for f in host.heard()] == [1]


def test_a_signed_out_device_of_somebody_who_stays_is_not_told_they_were_removed(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    tablet = sign_in(client, device="Tablet")
    assert client.post(f"{V1}/jams/{made['jam']['id']}/me", headers=tablet, json=REMOTE).status_code == 200
    ids = devices(client, phone)
    me = client.get(f"{V1}/me", headers=phone).json()["id"]
    sql(client, "UPDATE device SET revoked_at = 1 WHERE id = ?", ids["Tablet"])
    with database(client).tx() as conn:
        told = jam_store.reconcile_person(conn, place(client), me)
    assert told.signed_out == {(me, ids["Tablet"])}
    assert sorted(frame["type"] for _p, _d, frame in jam_store.frames(told)) == ["jam.state", "jam.state"]


def test_one_call_that_writes_twice_tells_each_device_once_what_is_true_at_the_end(client: TestClient) -> None:
    """Playing alone: the Jam is first corrected (somebody a tool signed out), then the person's other speaker is silenced."""
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    her_tablet, third = sign_in(client, "nina", "Her tablet"), sign_in(client, "mia", "Mia's phone")
    made = start(client, phone)
    assert join(client, her_tablet, made["code"]).status_code == 200
    assert join(client, third, made["code"], REMOTE).status_code == 200
    ids = devices(client, hers)
    sql(client, "UPDATE device SET revoked_at = 1 WHERE name = 'Mia''s phone'")
    nina = client.get(f"{V1}/me", headers=hers).json()["id"]
    with database(client).tx() as conn:
        told = jam_store.claimed_alone(conn, place(client), nina, ids["Her phone"])
    sent = jam_store.frames(told)
    after = current(client, phone)["jam"]
    to = [(person, device, frame["type"]) for person, device, frame in sent]
    assert len(to) == len(set(to)) == 3, sent
    states = [frame["state"] for _p, _d, frame in sent if frame["type"] == "jam.state"]
    assert [s["rev"] for s in states] == [after["rev"], after["rev"]]
    assert [d["plays"] for d in after["members"][1]["devices"]] == [False]
    assert [(device, frame["why"]) for _p, device, frame in sent if frame["type"] == "jam.ended"] == [(None, "left")], (
        "signed out, not removed"
    )


# ------------------------------------------------------------------------------------------------ the clock


def test_the_clock_is_answered_and_nonsense_is_not(client: TestClient) -> None:
    phone = sign_in(client, device="Phone")
    with ear(client, phone) as one:
        one.heard()
        for junk in (
            '{"type":"jam.clock","t0":"1"}',
            '{"type":"jam.clock","t0":NaN}',
            '{"type":"jam.clock","t0":true}',
            '{"type":"jam.clock"}',
            '{"type":"jam.clock","t0":1,"pad":"' + "x" * 300 + '"}',
            '{"type":"other","t0":1}',
            "[1]",
            "not json",
        ):
            one.socket.send_text(junk)
        one.socket.send_bytes(b"x")
        one.socket.send_json({"type": "jam.clock", "t0": 12345})
        answer = one.socket.receive_json()
        assert (answer["type"], answer["t0"]) == ("jam.clock", 12345), "the first answer is to the one good message"
        assert abs(answer["serverMs"] - now_ms()) < 10_000


def test_the_clock_is_answered_before_the_device_is_checked(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """The answer carries one time of the server: anything it waits for spoils the measurement. One check at a time runs beside it."""
    release, entered, asked, gave_up = threading.Event(), threading.Event(), [], []
    real = jam_live.signed_out_on_the_channel
    started = live_routes._check_still_signed_in
    checks: list[int] = []

    def counted(*args: Any) -> Any:
        checks.append(1)  # counted where a check is made, on the reading task: no thread has to have started
        return started(*args)

    def held(*args: Any) -> bool:
        asked.append(1)
        entered.set()
        if not release.wait(5):
            gave_up.append(1)
        return real(*args)

    monkeypatch.setattr(jam_live, "signed_out_on_the_channel", held)
    monkeypatch.setattr(live_routes, "_check_still_signed_in", counted)
    monkeypatch.setattr(live_routes, "PING_EVERY_S", 0.5)
    phone = sign_in(client, device="Phone")
    with ear(client, phone) as one:
        one.heard()
        answers = []
        for n in range(4):
            one.socket.send_json({"type": "jam.clock", "t0": n})
        while len(answers) < 4:
            frame = one.socket.receive_json()
            if frame["type"] == "jam.clock":
                answers.append(frame["t0"])
        assert answers == [0, 1, 2, 3] and gave_up == [], "answered while the check was still held"
        assert entered.wait(5), "the check runs beside the answers"
        # The fourth answer shows that the reading task is past the third message and what it started.
        assert len(checks) == 1 and len(asked) == 1, "one check at a time"
        sql(client, "UPDATE device SET revoked_at = 1 WHERE id = ?", one.device)
        release.set()
        assert one.until_closed(at_most=8)[0] == 4401


def test_one_state_is_copied_and_encoded_once_for_everybody(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    phone, hers, made = two_in_a_jam(client)
    tablet = sign_in(client, device="Tablet")
    jm = made["jam"]["id"]
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 200
    me = client.get(f"{V1}/me", headers=phone).json()["id"]
    with database(client).tx() as conn:
        _state, told = jam_store.change(conn, place(client), jm, me, devices(client, phone)["Tablet"], {"ready": False})
    sent = [frame for _person, _device, frame in jam_store.frames(told)]
    assert len(sent) == 3 and all(frame["state"] is sent[0]["state"] for frame in sent)

    encoded: list[str] = []
    real = live.encode
    by_the_loop: list[str] = []
    plain = WebSocket.send_json

    async def watched(self: WebSocket, data: Any, mode: str = "text") -> None:
        by_the_loop.append(data["type"])
        await plain(self, data, mode)

    with ear(client, phone) as one, ear(client, tablet) as two, ear(client, hers) as three:
        for each in (one, two, three):
            each.heard()
        monkeypatch.setattr(live, "encode", lambda frame: (encoded.append(frame["type"]), real(frame))[1])
        monkeypatch.setattr(WebSocket, "send_json", watched)  # from here: what connecting sent is not counted
        done = press(client, phone, jm, 99, "setRepeat", mode="all").json()["jam"]
        for each in (one, two, three):
            assert each.heard() == [{"type": "jam.state", "state": done}]
    assert encoded == ["jam.state"] and "jam.state" not in by_the_loop, "no socket encodes it again"


def test_a_device_that_talks_too_much_is_closed(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(live_routes, "MESSAGES_PER_MINUTE", 3)
    phone = sign_in(client, device="Phone")
    with ear(client, phone) as one:
        one.heard()
        one.socket.send_text("nonsense")  # counts too: the fourth message is one too many
        for n in range(4):
            one.socket.send_json({"type": "jam.clock", "t0": n})
        code, before = one.until_closed(at_most=4)
        assert code == 4429 and [f["t0"] for f in before] in ([], [0], [0, 1])


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE device SET revoked_at = 1 WHERE id = ?",
        "UPDATE device SET kind = 'web', created_at = 1, last_seen = 1 WHERE id = ?",
        "UPDATE person SET locked = 1 WHERE id = (SELECT person FROM device WHERE id = ?)",
    ],
    ids=["revoked by a tool", "a browser past its limit", "locked by a tool"],
)
@pytest.mark.parametrize("in_a_jam", [True, False], ids=["in a Jam", "in none"])
def test_a_clock_message_finds_a_device_that_is_signed_out(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, statement: str, in_a_jam: bool
) -> None:
    monkeypatch.setattr(live_routes, "PING_EVERY_S", 0.5)  # a channel that stays open then fails this instead of hanging it
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    if in_a_jam:
        assert join(client, hers, made["code"]).status_code == 200
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        sql(client, statement, friend.device)
        friend.socket.send_json({"type": "jam.clock", "t0": 1})
        code, before = friend.until_closed(at_most=8)  # the clock is answered at once; the check closes right after
        assert code == 4401 and {f["type"] for f in before} <= {"jam.clock", "ping"}, before
        if in_a_jam:  # sent by the thread that checked, which may still be sending as the closed channel is seen
            assert len(host.next_jam()["state"]["members"]) == 1, "it left the Jam, and the others hear it"


def test_a_browser_past_its_limit_is_out_of_the_jam_at_the_next_members_call(client: TestClient) -> None:
    """It sends nothing: a closed tab. Twelve hours unused, it must not stay a speaker."""
    phone, hers, made = two_in_a_jam(client)
    sql(client, "UPDATE device SET kind = 'web', created_at = 1, last_seen = 1 WHERE name = 'Her phone'")
    done = press(client, phone, made["jam"]["id"], 99, "setRepeat", mode="all").json()["jam"]
    assert len(done["members"]) == 1
    nina = sql(client, "SELECT person, id FROM device WHERE name = 'Her phone'")[0]
    with pytest.raises(ApiError), database(client).tx() as conn:
        jam_store.current(conn, place(client), nina["person"], nina["id"])


# ------------------------------------------------------------------------------------------------ six idle hours


def watch(client: TestClient, ahead_ms: int) -> JamWatch:
    services = client.app.state.services  # type: ignore[attr-defined]
    return JamWatch(services.db, services.hub, place(client), clock=lambda: now_ms() + ahead_ms)


def jams(client: TestClient) -> int:
    return int(sql(client, "SELECT COUNT(*) AS n FROM jam")[0]["n"])


def test_a_jam_nobody_uses_for_six_hours_ends_and_says_so(client: TestClient) -> None:
    phone, hers, made = two_in_a_jam(client)
    jm = made["jam"]["id"]
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        watch(client, 5 * HOUR).tick()
        assert jams(client) == 1 and host.heard() == []
        watch(client, 6 * HOUR + 1000).tick()
        for one in (host, friend):
            assert one.heard() == [{"type": "jam.ended", "id": jm, "why": "idle"}]
    assert jams(client) == 0 and join(client, hers, made["code"]).status_code == 404


@pytest.mark.parametrize(
    ("playing", "listening", "kept"),
    [(True, "speaker", True), (True, "remote", False), (False, "speaker", False), (True, "nobody", False)],
)
def test_a_jam_playing_on_a_connected_speaker_is_in_use(client: TestClient, playing: bool, listening: str, kept: bool) -> None:
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    made = start(client, phone, start={"refs": two_songs(client), "index": 0, "posMs": 0, "playing": playing})
    assert client.post(f"{V1}/jams/{made['jam']['id']}/me", headers=tablet, json=REMOTE).status_code == 200
    later = watch(client, 7 * HOUR)
    if listening == "nobody":
        later.tick()
    else:
        with ear(client, phone if listening == "speaker" else tablet):
            later.tick()
    assert jams(client) == (1 if kept else 0)
    if kept:
        assert sql(client, "SELECT command_at AS at FROM jam")[0]["at"] > now_ms() + 6 * HOUR, "noted as used then"
        watch(client, 14 * HOUR).tick()  # the speaker has gone since
        assert jams(client) == 0


def test_the_watch_writes_nothing_for_a_jam_used_in_the_last_hour(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Also one that plays on a connected speaker: it is noted as used once an hour at most, not at every look."""
    phone = sign_in(client, device="Phone")
    start(client, phone, start={"refs": two_songs(client), "index": 0, "posMs": 0, "playing": True})
    wrote: list[int] = []
    real = database(client).tx
    with ear(client, phone):
        monkeypatch.setattr(database(client), "tx", lambda: (wrote.append(1), real())[1])
        watch(client, HOUR // 2).tick()
        assert wrote == []


def test_the_watch_takes_no_write_lock_for_a_jam_that_needs_nothing(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Paused and quiet for two hours: it is looked at every minute for four more, and must not hold up every writer each time."""
    start(client, sign_in(client, device="Phone"))
    wrote: list[int] = []
    real = database(client).tx
    monkeypatch.setattr(database(client), "tx", lambda: (wrote.append(1), real())[1])
    watch(client, 2 * HOUR).tick()
    assert wrote == []
    watch(client, 7 * HOUR).tick()
    assert wrote == [1] and jams(client) == 0


def test_the_watch_takes_out_whoever_a_quiet_jam_may_not_keep(client: TestClient) -> None:
    two_in_a_jam(client)
    sql(client, "UPDATE device SET revoked_at = 1 WHERE name = 'Her phone'")  # a command-line tool, and nobody asks for the Jam
    watch(client, 2 * HOUR).tick()
    assert sql(client, "SELECT COUNT(*) AS n FROM jam_member")[0]["n"] == 1


def test_only_a_members_own_change_counts_as_use(client: TestClient) -> None:
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    hers = sign_in(client, "nina", "Her phone")
    made = start(client, phone)
    jm = made["jam"]["id"]

    def used(act: Any) -> bool:
        sql(client, "UPDATE jam SET command_at = 5")
        act()
        return bool(sql(client, "SELECT command_at AS at FROM jam")[0]["at"] > 5)

    assert not used(lambda: press(client, phone, jm, 99, "pause")), "it is paused already"
    assert used(lambda: join(client, hers, made["code"]))
    assert used(lambda: press(client, phone, jm, 99, "setRepeat", key="op-00000002", mode="all"))
    assert used(lambda: client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE))
    assert used(lambda: client.put(f"{V1}/jams/{jm}/me", headers=tablet, json={"ready": False}))
    assert used(lambda: client.delete(f"{V1}/jams/{jm}/me", headers=tablet))
    assert not used(lambda: client.post(f"{V1}/playback/claim", headers=sign_in(client, device="Third"))), "playing alone"
    sql(client, "UPDATE device SET revoked_at = 1 WHERE name = 'Her phone'")
    assert not used(lambda: current(client, phone)), "taking somebody out is not use"


def test_the_watch_runs_with_the_server_and_stops_with_it(tmp_path: Path, verifier: FakeVerifier) -> None:
    def watching() -> int:
        return sum(1 for thread in threading.enumerate() if thread.name == "jam-watch" and thread.is_alive())

    settings = Settings(
        data_dir=tmp_path / "data", music_dir=tmp_path / "m", navidrome_url="http://navidrome.invalid", youtube=False
    )
    before = watching()
    with TestClient(create_app(settings, verifier=verifier)) as client:
        client.get(f"{V1}/me", params=creds("marwa"))
        assert watching() == before + 1
    assert watching() == before


def test_the_server_says_it_has_jams(client: TestClient) -> None:
    assert "jam" in client.get(f"{V1}/info").json()["features"]


def test_a_speaker_hears_who_took_it_over_and_the_jam(client: TestClient) -> None:
    """A write nobody in the Jam asked for (playing alone) reaches the others by the same line as a press."""
    phone, hers, _made = two_in_a_jam(client)
    spare = sign_in(client, "nina", "Her spare")
    with ear(client, phone) as host, ear(client, hers) as friend:
        host.heard(), friend.heard()
        assert client.post(f"{V1}/playback/claim", headers=spare).json()["claimed"] is True
        for one in (host, friend):
            [frame] = one.heard()
            assert [d["plays"] for d in frame["state"]["members"][1]["devices"]] == [False]
    assert SPEAKER["plays"] is True


# ------------------------------------------------------------------------------------------------ a device that is slow


def state(rev: int, jam_id: str = "jm_x") -> dict[str, Any]:
    return {"type": "jam.state", "state": {"id": jam_id, "rev": rev}}


def drained(hub: Hub, connection: Any) -> list[dict[str, Any]]:
    found = []
    while not connection.queue.empty():
        frame = hub.resolve(connection, connection.queue.get_nowait())
        if frame is not None:
            found.append(frame)
    return found


def on_a_slow_device(offered: list[dict[str, Any]], later: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """What is sent after [offered] has piled up, and then (if given) after [later] arrives on the emptied queue."""

    async def run() -> list[dict[str, Any]]:
        hub = Hub()
        slow = hub.attach("pn", "dv")
        for frame in offered:
            Hub._offer(slow, frame)
        first = drained(hub, slow)
        if later is None:
            return first
        for frame in later:
            Hub._offer(slow, frame)
        return drained(hub, slow)

    return asyncio.run(run())


def test_only_the_newest_state_of_a_jam_waits_for_a_slow_device() -> None:
    sent = on_a_slow_device([state(1), state(2), state(4), state(3), state(7, "jm_y")])
    assert [(f["state"]["id"], f["state"]["rev"]) for f in sent] == [("jm_x", 4), ("jm_y", 7)]


def test_an_end_leaves_no_state_waiting() -> None:
    ended = {"type": "jam.ended", "id": "jm_x", "why": "removed"}
    assert on_a_slow_device([state(1), ended]) == [ended]


@pytest.mark.parametrize("state_first", [True, False], ids=["its place is dropped", "it does not get in"])
def test_a_state_lost_to_a_full_queue_does_not_hold_back_the_next(state_first: bool) -> None:
    others = [{"type": "other", "n": n} for n in range(200)]
    piled = [state(1), *others] if state_first else [*others, state(1)]
    assert on_a_slow_device(piled, later=[state(2)]) == [state(2)]


@pytest.mark.parametrize("tablet_listening", [True, False])
def test_the_first_song_added_leaves_a_chosen_speaker_that_is_there(client: TestClient, tablet_listening: bool) -> None:
    """The tablet was chosen to play; a song added from the phone must not take the sound away from it. A tablet that is gone plays nothing:
    then the phone, where the song was added, plays."""
    phone, tablet = sign_in(client, device="Phone"), sign_in(client, device="Tablet")
    ids = devices(client, phone)
    jm = start(client, phone)["jam"]["id"]
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=SPEAKER).status_code == 200

    def add() -> dict[str, bool]:
        rev = current(client, phone)["jam"]["rev"]
        added = press(client, phone, jm, rev, "add", ref=two_songs(client)[0], at="end", queued=True)
        assert added.status_code == 200, added.text
        return {d["device"]["id"]: d["plays"] for d in added.json()["jam"]["members"][0]["devices"]}

    if tablet_listening:
        with ear(client, tablet):
            plays = add()
        assert plays == {ids["Phone"]: False, ids["Tablet"]: True}
    else:
        assert add() == {ids["Phone"]: True, ids["Tablet"]: False}


def test_leaving_everywhere_takes_all_of_a_persons_devices_out(client: TestClient) -> None:
    """A guest's "Leave Jam" is the person leaving; their other devices are told and the Jam goes on for the host."""
    phone, hers, made = two_in_a_jam(client)
    jm = made["jam"]["id"]
    tablet = sign_in(client, "nina", "Her tablet")
    assert client.post(f"{V1}/jams/{jm}/me", headers=tablet, json=REMOTE).status_code == 200
    with ear(client, tablet) as other:
        other.heard()
        left = client.delete(f"{V1}/jams/{jm}/me", params={"everywhere": "true"}, headers=hers)
        assert left.status_code == 200 and left.json()["jam"] is None
        assert other.heard() == [{"type": "jam.ended", "id": jm, "why": "left"}]
    assert current(client, tablet)["jam"] is None
    assert len(current(client, phone)["jam"]["members"]) == 1
