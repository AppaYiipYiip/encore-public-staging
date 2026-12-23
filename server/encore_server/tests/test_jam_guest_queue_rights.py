"""What a guest may do to a Jam's shared queue (REQ-JAM-13; the queue advisor's ruling of 22 Dec 2026).

The host alone moves a song or clears what comes after the current one; anybody may remove a song
they added themselves. The server is asked over its routes, the way the app asks it.
"""

from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from tests.conftest import resolve, song
from tests.test_api import V1, sign_in
from tests.test_jam_routes import SPEAKER, press, said, start


def a_jam(client: TestClient, songs: int = 3) -> tuple[dict[str, str], dict[str, str], dict[str, Any]]:
    """A host's phone, a guest's phone, and the Jam the guest has joined with [songs] songs in it."""
    phone, hers = sign_in(client, device="Phone"), sign_in(client, "nina", "Her phone")
    refs = [resolve(client, "marwa", song(f"Song {i}"))[0]["id"] for i in range(songs)]
    made = start(client, phone, start={"refs": refs, "playing": True})
    joined = client.post(f"{V1}/jams/join", headers=hers, json={"code": made["code"], **SPEAKER})
    assert joined.status_code == 200, joined.text
    return phone, hers, joined.json()["jam"]


def now(client: TestClient, headers: dict[str, str]) -> dict[str, Any]:
    answer = client.get(f"{V1}/jams/current", headers=headers)
    assert answer.status_code == 200, answer.text
    return answer.json()["jam"]  # type: ignore[no-any-return]


def entries(state: dict[str, Any]) -> list[int]:
    return [e["entry"] for e in state["queue"]]


def test_a_guest_cannot_clear_the_jams_queue(client: TestClient) -> None:
    phone, hers, state = a_jam(client)
    current = state["queue"][state["index"]]["entry"]

    answer = press(client, hers, state["id"], state["rev"], "clearAfter", entry=current)

    assert answer.status_code == 403, answer.text
    assert entries(now(client, phone)) == entries(state), "nothing was cleared"


def test_a_guest_cannot_move_a_song(client: TestClient) -> None:
    phone, hers, state = a_jam(client)
    moved = state["queue"][-1]["entry"]

    answer = press(client, hers, state["id"], state["rev"], "move", entry=moved, after=None)

    assert answer.status_code == 403, answer.text
    assert entries(now(client, phone)) == entries(state), "the order is the host's"


def test_a_guest_cannot_remove_somebody_elses_song(client: TestClient) -> None:
    phone, hers, state = a_jam(client)
    theirs = state["queue"][0]["entry"]  # the host added every song when the Jam started

    answer = press(client, hers, state["id"], state["rev"], "remove", entry=theirs)

    assert answer.status_code == 403, answer.text
    assert theirs in entries(now(client, phone)), "the host's song stayed"


def test_a_guest_may_remove_their_own_song(client: TestClient) -> None:
    """REQ-JAM-13: "every person shall be able to remove a song they added" - the repair keeps this."""
    phone, hers, state = a_jam(client)
    mine = resolve(client, "marwa", song("Mine"))[0]["id"]
    added = press(client, hers, state["id"], state["rev"], "add", ref=mine, at="end").json()["jam"]
    guest = next(m["person"]["id"] for m in added["members"] if m["role"] != "host")
    own = next(e for e in added["queue"] if e["addedBy"]["id"] == guest)

    answer = press(client, hers, added["id"], added["rev"], "remove", entry=own["entry"], key="op-00000002")

    assert answer.status_code == 200, answer.text
    assert own["entry"] not in entries(now(client, phone))


def test_a_jump_by_a_guest_keeps_every_song_it_passes_over(client: TestClient) -> None:
    """`_jump` only moves the index (`jam.py:570-576`, `_go_to` `:229-233`): nothing is removed, so one tap is no Clear."""
    phone, hers, state = a_jam(client)
    target = state["queue"][-1]["entry"]

    answer = press(client, hers, state["id"], state["rev"], "jump", entry=target)

    assert answer.status_code == 200, answer.text
    after = answer.json()["jam"]
    assert entries(after) == entries(state), "no song was lost"
    assert after["queue"][after["index"]]["entry"] == target


def test_the_host_may_still_move_and_clear(client: TestClient) -> None:
    """The repair takes rights from guests only: the host's are REQ-JAM-13's."""
    phone, _, state = a_jam(client)
    moved = press(client, phone, state["id"], state["rev"], "move", entry=state["queue"][-1]["entry"], after=None).json()["jam"]
    assert entries(moved)[0] == state["queue"][-1]["entry"]

    current = moved["queue"][moved["index"]]["entry"]
    cleared = press(client, phone, moved["id"], moved["rev"], "clearAfter", entry=current, key="op-00000002").json()["jam"]
    assert len(cleared["queue"]) == cleared["index"] + 1


def test_the_host_may_remove_a_guests_song(client: TestClient) -> None:
    phone, hers, state = a_jam(client)
    mine = resolve(client, "marwa", song("Guest's"))[0]["id"]
    added = press(client, hers, state["id"], state["rev"], "add", ref=mine, at="end").json()["jam"]
    guest = next(m["person"]["id"] for m in added["members"] if m["role"] != "host")
    own = next(e for e in added["queue"] if e["addedBy"]["id"] == guest)

    answer = press(client, phone, added["id"], added["rev"], "remove", entry=own["entry"], key="op-00000002")

    assert answer.status_code == 200, answer.text
    assert own["entry"] not in entries(now(client, phone))


def test_a_guest_may_remove_their_song_after_the_host_moved_it(client: TestClient) -> None:
    """REQ-JAM-13 gives the right by who added it, not by where it stands now."""
    phone, hers, state = a_jam(client)
    mine = resolve(client, "marwa", song("Mine"))[0]["id"]
    added = press(client, hers, state["id"], state["rev"], "add", ref=mine, at="end").json()["jam"]
    own = added["queue"][-1]["entry"]
    moved = press(client, phone, added["id"], added["rev"], "move", entry=own, after=None, key="op-00000002").json()["jam"]

    answer = press(client, hers, moved["id"], moved["rev"], "remove", entry=own, key="op-00000003")

    assert answer.status_code == 200, answer.text
    assert own not in entries(now(client, phone))


def test_a_guest_is_told_why_in_the_words_an_older_app_shows(client: TestClient) -> None:
    """An app from before the repair still shows the controls: the server's sentence is what its person reads, and nothing changes."""
    phone, hers, state = a_jam(client)
    current = state["queue"][state["index"]]["entry"]

    clear = press(client, hers, state["id"], state["rev"], "clearAfter", entry=current)
    move = press(
        client, hers, state["id"], state["rev"], "move", entry=state["queue"][-1]["entry"], after=None, key="op-00000002"
    )
    remove = press(client, hers, state["id"], state["rev"], "remove", entry=state["queue"][0]["entry"], key="op-00000003")

    assert said(clear) == (403, "forbidden", "Only the person who started the Jam can do that.")
    assert said(move) == (403, "forbidden", "Only the person who started the Jam can do that.")
    assert said(remove) == (403, "forbidden", "You can only remove a song you added.")
    assert entries(now(client, phone)) == entries(state), "a refusal changes nothing"


def test_a_guests_refused_press_is_not_remembered_and_a_retried_one_runs_once(client: TestClient) -> None:
    """A press retried after a lost answer (the app's one retry): a refusal stays a refusal, an accepted change is not made twice."""
    phone, hers, state = a_jam(client)
    current = state["queue"][state["index"]]["entry"]

    refused = press(client, hers, state["id"], state["rev"], "clearAfter", entry=current, key="op-00000001")
    again = press(client, hers, state["id"], state["rev"], "clearAfter", entry=current, key="op-00000001")
    assert refused.status_code == again.status_code == 403
    assert entries(now(client, phone)) == entries(state)

    mine = resolve(client, "marwa", song("Mine"))[0]["id"]
    added = press(client, hers, state["id"], state["rev"], "add", ref=mine, at="end", key="op-00000002").json()["jam"]
    own = added["queue"][-1]["entry"]
    done = press(client, hers, added["id"], added["rev"], "remove", entry=own, key="op-00000003")
    retried = press(client, hers, added["id"], added["rev"], "remove", entry=own, key="op-00000003")

    assert done.status_code == retried.status_code == 200
    assert own not in entries(now(client, phone))
