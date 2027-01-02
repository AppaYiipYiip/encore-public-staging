"""Inviting a person of this server into a Jam (REQ-BRW-08's card): an owner who is in the Jam asks, the person finds it in What's new and
accepts without a code, or declines."""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from tests.test_api import V1, sign_in
from tests.test_jam_live import ear
from tests.test_jam_routes import SPEAKER, current, press, start


def person(client: TestClient, headers: dict[str, str]) -> str:
    return client.get(f"{V1}/me", headers=headers).json()["id"]  # type: ignore[no-any-return]


def invite(client: TestClient, headers: dict[str, str], jm: str, who: str) -> Any:
    return client.post(f"{V1}/jams/{jm}/invites", headers=headers, json={"person": who})


def accept(client: TestClient, headers: dict[str, str], jm: str) -> Any:
    return client.post(f"{V1}/jams/{jm}/invites/accept", headers=headers, json=SPEAKER)


def decline(client: TestClient, headers: dict[str, str], jm: str) -> Any:
    return client.post(f"{V1}/jams/{jm}/invites/decline", headers=headers)


def cards(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    items = client.get(f"{V1}/notifications", headers=headers).json()["items"]
    return [i for i in items if i["kind"] == "jam"]


def asked(client: TestClient) -> tuple[dict[str, str], dict[str, str], str]:
    """The owner's Jam, with the second person invited."""
    owner, guest = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    jm = start(client, owner)["jam"]["id"]
    assert invite(client, owner, jm, person(client, guest)).status_code == 200
    return owner, guest, jm


def test_an_invitation_is_one_card_however_often_it_is_sent(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    assert invite(client, owner, jm, person(client, guest)).status_code == 200
    (card,) = cards(client, guest)
    assert card["jam"] == {"id": jm, "state": "open"}
    assert card["title"].endswith("invited you to a Jam")
    assert cards(client, owner) == []


def test_accepting_joins_without_a_code(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    answer = accept(client, guest, jm)
    assert answer.status_code == 200, answer.text
    assert answer.json()["attached"] is True and len(current(client, owner)["jam"]["members"]) == 2
    assert cards(client, guest)[0]["jam"]["state"] == "joined"
    assert accept(client, guest, jm).status_code == 200, "a lost answer may be asked again"


def test_declining_tells_the_inviter_once(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    with ear(client, owner) as heard:
        heard.heard()
        assert decline(client, guest, jm).status_code == 200
        assert decline(client, guest, jm).status_code == 200
        name = client.get(f"{V1}/me", headers=guest).json()["name"]
        assert heard.heard() == [{"type": "jam.declined", "id": jm, "name": name}]
    assert cards(client, guest)[0]["jam"]["state"] == "declined"
    assert accept(client, guest, jm).status_code == 404
    assert cards(client, owner) == [], "never a card of its own"


def test_an_ended_jams_card_says_so_and_lets_nobody_in(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    assert press(client, owner, jm, 99, "end").status_code == 200
    assert cards(client, guest)[0]["jam"]["state"] == "ended"
    assert accept(client, guest, jm).status_code == 404


def test_somebody_removed_cannot_come_back_through_an_old_invitation(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    inside = accept(client, guest, jm).json()["jam"]
    assert press(client, owner, jm, inside["rev"], "kick", person=inside["members"][1]["person"]).status_code == 200
    assert accept(client, guest, jm).status_code == 404
    assert current(client, guest)["jam"] is None
    assert invite(client, owner, jm, person(client, guest)).status_code == 409


def test_only_an_owner_in_the_jam_invites_and_only_the_invited_person_answers(client: TestClient) -> None:
    owner, guest, jm = asked(client)
    third = sign_in(client, "mia", "Their phone")
    assert invite(client, guest, jm, person(client, third)).status_code == 403, "a member invites nobody"
    assert accept(client, third, jm).status_code == 404
    assert decline(client, third, jm).status_code == 404
    other = start(client, third)["jam"]["id"]
    assert invite(client, owner, other, person(client, guest)).status_code == 403, "not in that Jam"
    assert invite(client, owner, jm, person(client, owner)).status_code == 400, "not oneself"
    assert invite(client, owner, jm, "pn_" + "0" * 26).status_code == 404
