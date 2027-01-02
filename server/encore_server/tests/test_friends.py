"""Friends on this server (REQ-SOC-01, 02, 04, 08, 11): what must never be shown, and what must be gone."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from encore_server.db import Database
from tests.conftest import FakeVerifier
from tests.test_api import V1, sign_in
from tests.test_jam_live import Ear, ear


@pytest.fixture(autouse=True)
def sara_runs_the_server(verifier: FakeVerifier) -> None:
    verifier.passwords["sara"] = "pw-sara"
    verifier.admins.add("sara")


def pid(client: TestClient, headers: dict[str, str]) -> str:
    return client.get(f"{V1}/me", headers=headers).json()["id"]  # type: ignore[no-any-return]


def findable(client: TestClient, headers: dict[str, str], value: bool = True) -> None:
    assert client.put(f"{V1}/friends/settings", headers=headers, json={"findable": value}).status_code == 200


def friends(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    return client.get(f"{V1}/friends", headers=headers).json()["items"]  # type: ignore[no-any-return]


def directory(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    return client.get(f"{V1}/friends/people", headers=headers).json()["items"]  # type: ignore[no-any-return]


def news(client: TestClient, headers: dict[str, str]) -> list[str]:
    items = client.get(f"{V1}/notifications", headers=headers).json()["items"]
    return [i["title"] for i in items if i["kind"] == "friend"]


def ask(client: TestClient, headers: dict[str, str], who: str) -> Any:
    return client.post(f"{V1}/friends/{who}", headers=headers)


def accept(client: TestClient, headers: dict[str, str], who: str) -> Any:
    return client.post(f"{V1}/friends/{who}/accept", headers=headers)


def heard(device: Ear) -> set[str]:
    """The kinds of everything this device was sent up to a marker sent now (so a missing frame fails instead of waiting)."""
    device.client.app.state.services.hub.publish(device.person, {"type": "test.mark"}, only_device=device.device)  # type: ignore[attr-defined]
    found: set[str] = set()
    while (kind := device.socket.receive_json()["type"]) != "test.mark":
        found.add(kind)
    return found


def three(client: TestClient) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    """The owner (the first sign-in) and two members, all three findable."""
    people = sign_in(client, "sara", "One"), sign_in(client, "nina", "Two"), sign_in(client, "mia", "Three")
    for headers in people:
        findable(client, headers)
    return people


def test_nobody_is_listed_or_askable_until_they_say_so(client: TestClient) -> None:
    sara, nina = sign_in(client, "sara", "One"), sign_in(client, "nina", "Two")
    assert directory(client, sara) == []
    assert client.get(f"{V1}/friends", headers=nina).json()["findable"] is None
    assert ask(client, sara, pid(client, nina)).status_code == 404
    findable(client, nina)
    (entry,) = directory(client, sara)
    assert set(entry) == {"id", "name", "state"}, "a name and where we stand, nothing else of them"
    assert ask(client, sara, pid(client, nina)).json()["state"] == "sent"


def test_ask_accept_and_either_side_ends_it(client: TestClient) -> None:
    sara, nina, _ = three(client)
    with ear(client, nina) as phone:
        heard(phone)
        assert ask(client, sara, pid(client, nina)).status_code == 200
        assert {"notification.new", "friends.changed"} <= heard(phone)
    assert [i["state"] for i in friends(client, nina)] == ["incoming"]
    assert news(client, nina) and news(client, nina)[0].endswith("wants to be your friend")
    assert accept(client, nina, pid(client, sara)).json()["state"] == "friend"
    assert accept(client, nina, pid(client, sara)).status_code == 200, "a lost answer may be asked again"
    assert [i["state"] for i in friends(client, sara)] == ["friend"] == [i["state"] for i in friends(client, nina)]
    assert news(client, nina) == [], "an answered request is no longer asked"
    assert client.delete(f"{V1}/friends/{pid(client, sara)}", headers=nina).status_code == 200
    assert friends(client, sara) == [] == friends(client, nina)


def test_only_the_person_asked_accepts_and_a_third_sees_nothing(client: TestClient) -> None:
    sara, nina, mia = three(client)
    ask(client, sara, pid(client, nina))
    assert accept(client, sara, pid(client, nina)).status_code == 404, "the one who asked cannot accept"
    assert accept(client, mia, pid(client, sara)).status_code == 404
    assert client.delete(f"{V1}/friends/{pid(client, sara)}", headers=mia).status_code == 200
    assert friends(client, mia) == [] and [i["state"] for i in friends(client, nina)] == ["incoming"]
    assert ask(client, nina, pid(client, sara)).json()["state"] == "friend", "two who ask each other are friends"


def test_a_blocked_ask_cannot_be_told_from_one_nobody_answered(client: TestClient) -> None:
    sara, nina, mia = three(client)
    who_sara = pid(client, sara)
    ask(client, sara, pid(client, nina))
    accept(client, nina, who_sara)
    assert client.put(f"{V1}/friends/{who_sara}/block", headers=nina).status_code == 200
    assert friends(client, sara) == [] and who_sara not in [i["id"] for i in directory(client, nina)]

    # The same asks, one to who blocked and one to who has not answered: the same answers and the same screens.
    asks = [[ask(client, sara, pid(client, other)) for _ in range(2)] for other in (nina, mia)]
    assert [(a.status_code, a.json()["state"]) for a in asks[0]] == [(a.status_code, a.json()["state"]) for a in asks[1]]
    assert sorted(i["state"] for i in friends(client, sara)) == ["sent", "sent"]
    assert {i["state"] for i in directory(client, sara)} == {"sent"}
    assert friends(client, nina) == [] and news(client, nina) == []
    assert accept(client, nina, who_sara).status_code == 404
    client.delete(f"{V1}/friends/{who_sara}", headers=nina)
    assert len(friends(client, sara)) == 2, "the blocker's calls change nothing on the blocked person's screen"


def test_the_hosts_switch_hides_everybody_and_only_the_owner_has_it(client: TestClient) -> None:
    sara, nina, mia = three(client)
    assert client.put(f"{V1}/friends/settings", headers=nina, json={"directory": False}).status_code == 403
    assert client.put(f"{V1}/friends/settings", headers=sara, json={"directory": False}).status_code == 200
    assert directory(client, nina) == []
    assert ask(client, nina, pid(client, mia)).status_code == 404


def play(client: TestClient, headers: dict[str, str], song: str, **extra: Any) -> None:
    claimed = client.post(f"{V1}/playback/claim", headers=headers, json={"startedAgoMs": 0}).json()["state"]
    body = {"rev": claimed["rev"], "ref": song, "positionMs": 0, "queue": [song], "index": 0, "playing": True, **extra}
    answer = client.put(f"{V1}/playback", headers=headers, json=body)
    assert answer.status_code == 200, answer.text


def a_song(client: TestClient, headers: dict[str, str]) -> str:
    item = {"title": "Dawn Signal", "artists": ["Marlow Park"], "durationMs": 180_000}
    answer = client.post(f"{V1}/refs/resolve", headers=headers, json={"songs": [item]})
    assert answer.status_code == 200, answer.text
    return str(answer.json()["items"][0]["id"])


def test_what_a_friend_plays_is_seen_only_with_their_yes_and_never_in_private_listening(client: TestClient) -> None:
    sara, nina, mia = three(client)
    ask(client, sara, pid(client, nina))
    accept(client, nina, pid(client, sara))
    song = a_song(client, sara)
    seen = lambda headers: [i.get("listening") for i in friends(client, headers) if i["state"] == "friend"]  # noqa: E731

    play(client, sara, song, private=False)
    assert seen(nina) == [None], "only me until they say otherwise"
    assert client.put(f"{V1}/friends/settings", headers=sara, json={"showListening": "friends"}).status_code == 200
    assert seen(nina)[0]["playing"] is True and seen(nina)[0]["song"]["title"] == "Dawn Signal"
    assert seen(mia) == []

    play(client, sara, song, private=True)
    assert seen(nina) == [None], "private listening shows nothing"
    play(client, sara, song)
    assert seen(nina) == [None], "an app that does not say is not a yes"
    assert client.put(f"{V1}/friends/settings", headers=sara, json={"showListening": "server"}).status_code == 400


def test_removing_an_account_leaves_no_link_or_block_behind(tmp_path: Path) -> None:
    db = Database(tmp_path / "encore.db")
    db.migrate()
    with db.tx() as conn:
        for name in ("pn_a", "pn_b", "pn_c"):
            conn.execute("INSERT INTO person (id, navidrome_user, display_name, created_at) VALUES (?,?,?,0)", (name, name, name))
        conn.execute(
            "INSERT INTO friend_link (id, a, b, state, asked_by, created_at) VALUES ('fr_1','pn_a','pn_b','friends','pn_b',0)"
        )
        conn.execute(
            "INSERT INTO friend_link (id, a, b, state, asked_by, created_at) VALUES ('fr_2','pn_b','pn_c','asked','pn_b',0)"
        )
        conn.execute("INSERT INTO person_block (person, blocked, at) VALUES ('pn_a','pn_b',0), ('pn_b','pn_c',0)")
        conn.execute("DELETE FROM person WHERE id = 'pn_b'")
        assert conn.execute("SELECT COUNT(*) FROM friend_link").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM person_block").fetchone()[0] == 0


def test_the_step_keeps_the_news_and_never_gives_a_number_twice(tmp_path: Path) -> None:
    db = Database(tmp_path / "encore.db")
    every = db._migrations()  # noqa: SLF001
    db.migrate(migrations=[m for m in every if m[0] < 40])
    with db.tx() as conn:
        conn.execute("INSERT INTO person (id, navidrome_user, display_name, created_at) VALUES ('pn_a','a','A',0)")
        for title in ("first", "second"):
            conn.execute("INSERT INTO notification (person, kind, title, created_at) VALUES ('pn_a','playlist',?,0)", (title,))
        conn.execute("DELETE FROM notification WHERE title = 'second'")
    db.migrate(migrations=every)
    with db.tx() as conn:
        assert [tuple(r) for r in conn.execute("SELECT id, title FROM notification")] == [(1, "first")]
        conn.execute("INSERT INTO notification (person, kind, title, created_at) VALUES ('pn_a','friend','third',0)")
        assert conn.execute("SELECT id FROM notification WHERE title = 'third'").fetchone()[0] == 3
