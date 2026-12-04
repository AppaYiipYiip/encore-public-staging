"""The Jam's rules (P4-02 slice 1): the shared table `fixtures/jam_cases.json`, the old reducer's cases all accounted for, and invariants over
random sequences of commands and of people coming and going."""

from __future__ import annotations

import copy
import json
import random
import re
from pathlib import Path
from typing import Any

import pytest

from encore_server import jam

HERE = Path(__file__).parent
TABLE = json.loads((HERE / "fixtures" / "jam_cases.json").read_text(encoding="utf-8"))
OLD_TESTS = HERE.parents[2] / "packages" / "encore_session" / "test" / "reducer_test.dart"


def person(name: str) -> dict[str, str]:
    return {"server": "home", "id": f"pn_{name}"}


def device(name: str) -> dict[str, str]:
    return {"server": "home", "id": name}


def info(name: str, *, plays: bool = True) -> dict[str, Any]:
    return {"device": device(name), "name": name, "plays": plays, "ready": True}


def song(name: str, duration: int, fields: dict[str, Any] | None = None) -> dict[str, Any]:
    extra = {k: ("x" * int(v[1:]) if isinstance(v, str) and v.startswith("@") else v) for k, v in (fields or {}).items()}
    return {"title": name, "durationMs": duration, **extra}


def build(start: dict[str, Any]) -> dict[str, Any]:
    spec = TABLE["defaults"] | start
    names = [f"s{i}" for i in range(spec["fill"])] if "fill" in spec else spec["queue"]
    host, *others = spec["people"]
    made = jam.new(
        "jm_test",
        person(host),
        host,
        info(f"d-{host}"),
        now_ms=0,
        songs=[(f"sr_{n}", song(n, spec["durationMs"])) for n in names],
        index=spec["index"],
        playing=spec["playing"],
    )
    assert made.refused is None, made.refused
    state = made.state
    for who in [*others, *(f"p{i}" for i in range(spec.get("crowd", 0)))]:
        joined = jam.join(state, person(who), who, info(f"d-{who}"), now_ms=0)
        assert joined.refused is None, joined.refused
        state = joined.state
    if "repeat" in spec:
        state = jam.apply(
            state, person(host), device(f"d-{host}"), {"op": "setRepeat", "mode": spec["repeat"]}, base_rev=state["rev"], now_ms=0
        ).state
    return state


def command(do: dict[str, Any]) -> dict[str, Any]:
    made = dict(do)
    if made["op"] == "add":
        name = made.pop("song", None)
        if name is not None:
            made["ref"] = f"sr_{name}"
        made["song"] = song(name or "x", TABLE["defaults"]["durationMs"], made.pop("fields", None))
    if made["op"] == "kick":
        made["person"] = person(made["person"])
    if made["op"] == "output" and "to" in made:
        to = made.pop("to")
        made["output"] = {"mode": "everyone"} if to == "everyone" else {"mode": "one", "device": device(to.split(":", 1)[1])}
    return made


def step(state: dict[str, Any], what: dict[str, Any]) -> jam.Outcome:
    at = what.get("at", 0)
    if "join" in what:
        return jam.join(state, person(what["join"]), what["join"], info(f"d-{what['join']}"), now_ms=at)
    if "attach" in what:
        a = what["attach"]
        return jam.attach(state, person(a["person"]), info(a["device"], plays=a["plays"]), now_ms=at)
    if "change" in what:
        c = what["change"]
        return jam.change_device(
            state, person(c["person"]), device(c["device"]), now_ms=at, plays=c.get("plays"), ready=c.get("ready")
        )
    if "detach" in what:
        d = what["detach"]
        return jam.detach(state, person(d["person"]), device(d["device"]), now_ms=at)
    if "leave" in what:
        return jam.leave(state, person(what["leave"]), now_ms=at)
    by = what["by"]
    base = what.get("base", state["rev"])
    return jam.apply(state, person(by), device(what.get("device", f"d-{by}")), command(what["do"]), base_rev=base, now_ms=at)


def name_of(ref: str) -> str:
    return ref.removeprefix("sr_")


def check(before: dict[str, Any], outcome: jam.Outcome, expect: dict[str, Any], where: str) -> None:
    after = outcome.state
    assert outcome.refused == expect.get("refused"), f"{where}: refused {outcome.refused!r}"
    queue = [name_of(e["ref"]) for e in after["queue"]]
    seen: dict[str, Any] = {
        "queue": queue,
        "entries": [e["entry"] for e in after["queue"]],
        "current": name_of(after["queue"][after["index"]]["ref"]) if after["queue"] else None,
        "playing": after["playing"],
        "anchor": [after["anchor"]["serverMs"], after["anchor"]["posMs"]],
        "rev": "0" if after["rev"] == before["rev"] else f"+{after['rev'] - before['rev']}",
        "people": [m["person"]["id"].removeprefix("pn_") for m in after["members"]],
        "ended": after["ended"],
        "closed": after["closed"],
        "volume": after["volume"],
        "repeat": after["repeat"],
        "output": "everyone" if after["output"]["mode"] == "everyone" else f"one:{after['output']['device']['id']}",
        "sounding": [d["id"] for d in jam.sounding(after)],
    }
    for key, wanted in expect.items():
        if key == "refused":
            continue
        if key == "positionAt":
            assert jam.position_ms(after, wanted[0]) == wanted[1], f"{where}: position"
        elif key == "transport":
            assert (after["transportRev"] == after["rev"] and after["rev"] != before["rev"]) is wanted, f"{where}: transport"
        elif key == "addedBy":
            for song_name, who in wanted.items():
                entry = next(e for e in after["queue"] if e["ref"] == f"sr_{song_name}")
                assert entry["addedBy"] == person(who), f"{where}: addedBy"
        elif key == "songOf":
            for song_name, description in wanted.items():
                assert next(e for e in after["queue"] if e["ref"] == f"sr_{song_name}")["song"] == description, f"{where}: song"
        else:
            assert seen[key] == wanted, f"{where}: {key} is {seen[key]!r}, wanted {wanted!r}"


@pytest.mark.parametrize("case", TABLE["cases"], ids=[c["name"] for c in TABLE["cases"]])
def test_the_table(case: dict[str, Any]) -> None:
    state = build(case.get("start", {}))
    for number, what in enumerate(case["steps"], 1):
        before = copy.deepcopy(state)
        outcome = step(state, what)
        assert state == before, f"step {number}: the state given was changed"
        if outcome.refused is not None:
            assert outcome.state == before, f"step {number}: a refusal changed something"
        check(before, outcome, what.get("expect", {}), f"step {number} {json.dumps(what)[:120]}")
        invariants(before, outcome.state)
        state = outcome.state


def test_every_case_of_the_old_reducer_is_carried_over_or_dropped_with_a_reason() -> None:
    """The port keeps the rules: each test of the old Dart reducer is named by a case of the table, or listed as dropped and why."""
    source = OLD_TESTS.read_text(encoding="utf-8")
    names = []
    for found in re.finditer(r"\btest\(\s*((?:'(?:[^'\\]|\\.)*'\s*)+),", source):
        names.append("".join(re.findall(r"'((?:[^'\\]|\\.)*)'", found.group(1))).replace("\\'", "'"))
    assert len(names) > 40, "the old tests were not read"
    carried = {name for case in TABLE["cases"] for name in case["old"]}
    dropped = TABLE["dropped"]
    assert sorted(set(names) - carried - set(dropped)) == [], "old cases nobody accounts for"
    assert sorted((carried | set(dropped)) - set(names)) == [], "names that are not old tests"
    assert all(reason.strip() for reason in dropped.values())


def test_a_snapshot_holds_what_a_client_is_sent_and_nothing_else() -> None:
    state = build({})
    sent = jam.snapshot(state)
    assert set(sent) == set(jam.SNAPSHOT_KEYS)
    assert {"nextEntry", "removed", "cannot", "failedInARow"}.isdisjoint(sent)
    sent["queue"].clear()
    assert state["queue"], "a snapshot is a copy"


def test_people_and_devices_are_told_apart_by_server_and_id_together() -> None:
    """P4-10 adds guests from other servers: the same id on another server is somebody else."""
    state = build({"people": ["host", "sara"]})
    guest = {"server": "away", "id": "pn_sara"}
    hers = {"device": {"server": "away", "id": "d-sara"}, "name": "her phone", "plays": True, "ready": True}
    joined = jam.join(state, guest, "Sara from away", hers, now_ms=0)
    assert joined.refused is None and len(joined.state["members"]) == 3
    kicked = jam.apply(
        joined.state, person("host"), device("d-host"), {"op": "kick", "person": guest}, base_rev=joined.state["rev"], now_ms=0
    )
    assert [m["person"] for m in kicked.state["members"]] == [person("host"), person("sara")]
    assert jam.join(kicked.state, person("sara"), "sara", info("d-sara"), now_ms=0).refused is None


@pytest.mark.parametrize(
    "broken",
    [
        {"plays": None},
        {"ready": None},
        {"name": "\ud800"},
        {"name": "   "},
        {"device": {"server": "home", "id": "\ud800"}},
        {"device": {"server": "home"}},
        {"can": {"nudge": 1}},
    ],
    ids=[
        "plays unsaid",
        "ready unsaid",
        "half a character",
        "no name",
        "half a character in the id",
        "half an id",
        "a can that is no flag",
    ],
)
def test_a_device_says_what_it_is_or_is_not_let_in(broken: dict[str, Any]) -> None:
    """A device is never made a speaker by a missing word, and nothing that cannot be stored gets into the state."""
    state = build({})
    description = {key: value for key, value in (info("tv") | broken).items() if value is not None}
    assert jam.attach(state, person("sara"), description, now_ms=0).refused == "invalid"


@pytest.mark.parametrize("extra", [{"x": float("nan")}, {"x": float("inf")}, {"x": {1, 2}}], ids=["nan", "infinity", "not JSON"])
def test_a_description_no_client_could_read_is_refused(extra: dict[str, Any]) -> None:
    state = build({})
    command_ = {"op": "add", "ref": "sr_x", "at": "end", "song": extra}
    assert jam.apply(state, person("sara"), device("d-sara"), command_, base_rev=state["rev"], now_ms=0).refused == "invalid"


def test_a_device_cannot_be_two_people() -> None:
    state = build({})
    assert jam.attach(state, person("ben"), info("d-sara"), now_ms=0).refused == "invalid"


@pytest.mark.parametrize(
    "songs, index, refused",
    [(501, 0, "queue_full"), (3, 3, "invalid"), (3, -1, "invalid")],
)
def test_a_jam_does_not_begin_with_more_than_it_may_hold(songs: int, index: int, refused: str) -> None:
    made = jam.new(
        "jm_x",
        person("host"),
        "host",
        info("d-host"),
        now_ms=0,
        songs=[(f"sr_{i}", song(str(i), 1000)) for i in range(songs)],
        index=index,
    )
    assert made.refused == refused


def test_a_jam_begins_with_what_the_device_says_it_shows() -> None:
    made = jam.new(
        "jm_x",
        person("host"),
        "host",
        info("d-host"),
        now_ms=5_000,
        songs=[("sr_a", song("a", 1000)), ("sr_b", song("b", 1000))],
        index=1,
        at_ms=700,
        playing=True,
    )
    assert made.refused is None
    assert (made.state["index"], made.state["playing"], jam.position_ms(made.state, 5_100)) == (1, True, 800)
    assert (made.state["rev"], made.state["transportRev"], made.state["nextEntry"]) == (1, 1, 3)


# ------------------------------------------------------------------------------------------------ whatever happens, in any order


def invariants(before: dict[str, Any], state: dict[str, Any]) -> None:
    assert state["rev"] >= before["rev"] and state["transportRev"] <= state["rev"]
    assert state["transportRev"] >= before["transportRev"]
    entries = [e["entry"] for e in state["queue"]]
    assert len(entries) == len(set(entries)) and all(0 < n < state["nextEntry"] for n in entries)
    assert state["nextEntry"] >= before["nextEntry"]
    assert len(entries) <= jam.MAX_QUEUE and len(state["members"]) <= jam.MAX_PEOPLE
    assert (0 <= state["index"] < len(entries)) if entries else state["index"] == 0
    assert not (state["playing"] and (state["ended"] or not entries))
    people = [(m["person"]["server"], m["person"]["id"]) for m in state["members"]]
    assert len(people) == len(set(people))
    assert state["ended"] or [m["role"] for m in state["members"]].count("host") == 1
    assert all((r["server"], r["id"]) not in people for r in state["removed"])
    devices = [(d["device"]["server"], d["device"]["id"]) for m in state["members"] for d in m["devices"]]
    assert len(devices) == len(set(devices))
    for m in state["members"]:
        assert m["devices"], "a person without a device has left"
        assert len(m["devices"]) <= jam.MAX_DEVICES
        assert sum(d["plays"] for d in m["devices"]) <= 1, "one sounding device per person"
    if state["output"]["mode"] == "one" and not state["ended"]:
        assert jam.sounding(state), "a chosen speaker can sound"
    assert all((s["server"], s["id"]) in devices for s in state["cannot"]) or state["ended"]
    if state["playing"] and jam.sounding(state):
        assert not all(any(d == said for said in state["cannot"]) for d in jam.sounding(state)), (
            "an unplayable song is not sat on"
        )
    if jam.snapshot(state) != jam.snapshot(before):
        assert state["rev"] == before["rev"] + 1, "what a client sees changes with one new revision"


def random_step(r: random.Random, state: dict[str, Any], now: int) -> dict[str, Any]:
    names = ["host", "sara", "ben", "mia", "tom"]
    who = r.choice(names)
    dev = r.choice([f"d-{who}", f"d-{who}", "tv-" + who, "car-" + who])
    entry = r.randint(0, state["nextEntry"] + 1)
    if state["queue"] and r.random() < 0.7:
        entry = r.choice(state["queue"])["entry"] if r.random() < 0.4 else state["queue"][state["index"]]["entry"]
    kind = r.choice(["do"] * 14 + ["join", "attach", "change", "change", "detach", "leave"])
    if kind == "join":
        return {"join": who, "at": now}
    if kind == "attach":
        return {"attach": {"person": who, "device": dev, "plays": r.random() < 0.6}, "at": now}
    if kind == "change":
        return {
            "change": {
                "person": who,
                "device": dev,
                "plays": r.choice([None, True, False]),
                "ready": r.choice([None, True, True, False]),
            },
            "at": now,
        }
    if kind == "detach":
        return {"detach": {"person": who, "device": dev}, "at": now}
    if kind == "leave":
        return {"leave": who if who != "host" or r.random() < 0.03 else "ben", "at": now}
    op = r.choice(
        [
            "play",
            "play",
            "pause",
            "seek",
            "next",
            "previous",
            "jump",
            "add",
            "add",
            "remove",
            "move",
            "setRepeat",
            "ended",
            "cannot",
            "cannot",
            "cannot",
            "output",
            "setVolume",
            "kick",
            "closed",
            "clearAfter",
        ]
    )
    if r.random() < 0.005:  # rarely: it is the end of the sequence's Jam
        op = "end"
    do: dict[str, Any] = {"op": op}
    if op in ("seek", "next", "previous", "jump", "remove", "move", "ended", "cannot", "clearAfter"):
        do["entry"] = entry
    if op == "seek":
        do["posMs"] = r.randint(0, 250_000)
    if op == "add":
        do |= {"song": f"n{now}", "at": r.choice(["end", "next", "now"])}
    if op == "move":
        do["after"] = r.choice([None, r.randint(1, state["nextEntry"])])
    if op == "setRepeat":
        do["mode"] = r.choice(["off", "all", "one"])
    if op == "output":
        do["to"] = r.choice(["everyone", f"one:d-{r.choice(names)}", f"one:{dev}"])
    if op == "setVolume":
        do["level"] = r.randint(0, 100)
    if op == "kick":
        do["person"] = r.choice(names[1:])
    if op == "closed":
        do["closed"] = r.random() < 0.3
    actor = "host" if op in jam.HOST_ONLY and r.random() < 0.8 else who
    mine = jam.member(state, person(actor))
    actor_device = r.choice(mine["devices"])["device"]["id"] if mine and r.random() < 0.95 else dev
    base = state["rev"] if r.random() < 0.85 else r.randint(0, state["rev"])
    return {"by": actor, "device": actor_device, "do": do, "base": base, "at": now}


@pytest.mark.parametrize("seed", range(60))
def test_whatever_happens_in_any_order_the_state_stays_whole(seed: int) -> None:
    r = random.Random(seed)
    state = build({"playing": bool(seed % 2)})
    now = 0
    for _ in range(400):
        now += r.choice([1, 40, 900, 5_000, 120_000])
        what = random_step(r, state, now)
        before = copy.deepcopy(state)
        outcome = step(state, what)
        assert state == before
        if outcome.refused is not None:
            assert outcome.state == before
        invariants(before, outcome.state)
        state = outcome.state
        if state["ended"]:
            state = build({"playing": True})
            now = 0
