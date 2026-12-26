"""The rules of a Jam (docs/tasks/P4-full-feature-set.md: "P4-02 · The contract" and "Slice 1: the rules"; D-72).

Pure and deterministic: no database, no clock of its own (the caller passes the server's time). A state is a dict of JSON values; every function
returns an `Outcome` with a new state and never changes the state it was given. Nothing here is routed yet.

The rules are Spotify Jam's, and the old reducer's (the package that went with P4-02): everybody in a Jam plays, pauses, skips, seeks and adds to
the queue, and removes a song they added; the host alone clears and moves the queue, removes anybody's song, picks the speaker, sets the volume,
removes people and closes the door. `tests/fixtures/jam_cases.json` is the table of
cases, written so that another client can run it too.
"""

from __future__ import annotations

import copy
import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

MAX_PEOPLE = 32
MAX_QUEUE = 500
#: The most devices one person can have attached to a Jam (each is carried in every snapshot).
MAX_DEVICES = 8
#: The most one song's description may weigh: it is carried in every snapshot to every device.
MAX_SONG_BYTES = 4096
PREVIOUS_RESTARTS_AFTER_MS = 3000
#: An `ended` from a device that has not seen the latest change still counts this close to the song's end.
ENDED_GRACE_MS = 2000
REPEATS = ("off", "all", "one")
ADD_AT = ("end", "next", "now")
#: What changes what plays or where: a press made without having seen the latest such change does nothing.
PRESSES = frozenset({"play", "pause", "seek", "next", "previous", "jump"})
HOST_ONLY = frozenset({"output", "setVolume", "kick", "newCode", "closed", "end"})

#: What a client is sent; the rest of the state is the server's own.
SNAPSHOT_KEYS = (
    "id",
    "rev",
    "transportRev",
    "ended",
    "closed",
    "members",
    "queue",
    "index",
    "playing",
    "anchor",
    "repeat",
    "output",
    "volume",
)

State = dict[str, Any]
Ident = dict[str, str]


@dataclass(frozen=True)
class Outcome:
    """The state after, or the unchanged one and why not: a stable code the route puts into words."""

    state: State
    refused: str | None = None


class _Refused(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


# ------------------------------------------------------------------------------------------------ reading


def snapshot(state: State) -> State:
    shown = {name: copy.deepcopy(state[name]) for name in SNAPSHOT_KEYS}
    if "codeRev" in state:  # absent until a second code is made
        shown["codeRev"] = state["codeRev"]
    return shown


def position_ms(state: State, now_ms: int) -> int:
    """Where the current song is at the server's time [now_ms]."""
    anchor = state["anchor"]
    if not state["playing"]:
        return int(anchor["posMs"])
    return max(0, int(anchor["posMs"]) + now_ms - int(anchor["serverMs"]))


def current(state: State) -> dict[str, Any] | None:
    queue = state["queue"]
    return queue[state["index"]] if queue else None


#: How many songs after the one the Jam is on its server makes ready: the same two a phone asks for.
AHEAD = 2


def coming(state: State) -> list[str]:
    """The refs of the songs the Jam plays after the one it is on, the next [AHEAD] of them: what its server makes ready (B-157). None while one
    song repeats, or when the Jam is over."""
    queue, index = state["queue"], state["index"]
    if state["ended"] or state["repeat"] == "one" or not queue:
        return []
    after = queue[index + 1 :] + (queue[:index] if state["repeat"] == "all" else [])
    return [str(entry["ref"]) for entry in after[:AHEAD]]


def _same(a: Ident, b: Ident) -> bool:
    return a["server"] == b["server"] and a["id"] == b["id"]


def member(state: State, person: Ident) -> dict[str, Any] | None:
    return next((m for m in state["members"] if _same(m["person"], person)), None)


def _device(of: dict[str, Any], device: Ident) -> dict[str, Any] | None:
    return next((d for d in of["devices"] if _same(d["device"], device)), None)


def sounding(state: State) -> list[Ident]:
    """The devices that make sound: in mode "everyone" every attached one that plays and is ready; in mode "one" that device only."""
    able = [d["device"] for m in state["members"] for d in m["devices"] if d["plays"] and d["ready"]]
    if state["output"]["mode"] == "one":
        chosen = state["output"]["device"]
        return [d for d in able if _same(d, chosen)]
    return able


def _find(state: State, entry: int) -> int | None:
    """The queue index of [entry]; `None` when it has been removed. A number never given is refused."""
    if isinstance(entry, bool) or not isinstance(entry, int) or entry < 1:
        raise _Refused("invalid")
    if entry >= state["nextEntry"]:
        raise _Refused("no_such_entry")
    return next((i for i, e in enumerate(state["queue"]) if e["entry"] == entry), None)


# ------------------------------------------------------------------------------------------------ checking what comes in


def _text(value: object, longest: int) -> str:
    """Text that can be stored and sent on: JSON lets a client send half a character (a lone surrogate), which no encoding takes."""
    if not isinstance(value, str) or not 0 < len(value) <= longest:
        raise _Refused("invalid")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise _Refused("invalid") from None
    return value


def _ident(value: object) -> Ident:
    if not isinstance(value, dict) or set(value) != {"server", "id"}:
        raise _Refused("invalid")
    return {"server": _text(value["server"], 100), "id": _text(value["id"], 100)}


def _name(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise _Refused("invalid")
    return _text(" ".join(value.split())[:80], 80)


def _flag(value: object) -> bool:
    if not isinstance(value, bool):
        raise _Refused("invalid")
    return value


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise _Refused("invalid")
    return value


def _can(value: object) -> dict[str, bool]:
    if value is None:
        return {"nudge": False, "volume": False}
    if not isinstance(value, dict) or not set(value) <= {"nudge", "volume"}:
        raise _Refused("invalid")
    return {"nudge": _flag(value.get("nudge", False)), "volume": _flag(value.get("volume", False))}


def _new_device(info: object) -> dict[str, Any]:
    if not isinstance(info, dict):
        raise _Refused("invalid")
    # `plays` and `ready` are said, never assumed: a device is not made a speaker by leaving a word out.
    return {
        "device": _ident(info.get("device")),
        "name": _name(info.get("name")),
        "plays": _flag(info.get("plays")),
        "ready": _flag(info.get("ready")),
        "can": _can(info.get("can")),
    }


def _description(song: object) -> dict[str, Any]:
    """A song's description as every device will be sent it: JSON that can be written down, not too heavy, its length a real one when said."""
    if not isinstance(song, dict):
        raise _Refused("invalid")
    try:
        weight = len(json.dumps(song, ensure_ascii=False, allow_nan=False).encode("utf-8"))
    except (TypeError, ValueError, RecursionError):  # a UnicodeEncodeError is a ValueError
        raise _Refused("invalid") from None
    length = song.get("durationMs")
    if weight > MAX_SONG_BYTES or (
        length is not None and (isinstance(length, bool) or not isinstance(length, int) or length <= 0)
    ):
        raise _Refused("invalid")
    return copy.deepcopy(song)


def _length_ms(entry: dict[str, Any]) -> int | None:
    length = entry["song"].get("durationMs")
    return None if length is None else int(length)


def _entry(state: State, ref: object, song: object, added_by: Ident) -> dict[str, Any]:
    if not _text(ref, 64).startswith("sr_"):
        raise _Refused("invalid")
    description = _description(song)
    number = state["nextEntry"]
    state["nextEntry"] = number + 1
    return {"entry": number, "ref": ref, "addedBy": dict(added_by), "song": description}


# ------------------------------------------------------------------------------------------------ the moves the rules share


def _anchor(state: State, now_ms: int, at_ms: int) -> None:
    state["anchor"] = {"serverMs": now_ms, "posMs": at_ms}


def _go_to(state: State, index: int, now_ms: int) -> None:
    """The song at [index], from its start. Who could not play the one before says nothing about this one."""
    state["index"] = index
    state["cannot"] = []
    _anchor(state, now_ms, 0)


def _stop_here(state: State, now_ms: int, at_ms: int) -> None:
    state["playing"] = False
    _anchor(state, now_ms, at_ms)


def _skip_forward(state: State, now_ms: int, *, wrap: bool) -> None:
    if not state["queue"]:
        return
    if state["index"] + 1 < len(state["queue"]):
        _go_to(state, state["index"] + 1, now_ms)
    elif wrap:
        _go_to(state, 0, now_ms)
    else:
        # The end of the queue: stop on the last song, ready to play it again.
        state["cannot"] = []
        _stop_here(state, now_ms, 0)


def _judge_cannot(state: State, now_ms: int) -> bool:
    """Skips the current song when every device that sounds has said it has no audio for it. Whether it did."""
    if not state["playing"] or not state["queue"]:
        return False
    devices = sounding(state)
    if not devices or not all(any(_same(d, said) for said in state["cannot"]) for d in devices):
        return False
    state["failedInARow"] += 1
    if state["failedInARow"] >= len(state["queue"]):
        # As many songs in a row as there are: nothing here can be played, so it stops instead of spinning for ever.
        state["cannot"] = []
        _stop_here(state, now_ms, 0)
    else:
        _skip_forward(state, now_ms, wrap=state["repeat"] == "all")
    return True


def _settle(state: State, now_ms: int) -> bool:
    """After people or devices changed: the speaker that is gone, and the song nobody left can play. Whether what plays or where changed."""
    moved = False
    if state["output"]["mode"] == "one" and not sounding(state):
        _stop_here(state, now_ms, position_ms(state, now_ms))
        state["output"] = {"mode": "everyone"}
        moved = True
    attached = [d["device"] for m in state["members"] for d in m["devices"]]
    state["cannot"] = [said for said in state["cannot"] if any(_same(said, d) for d in attached)]
    return _judge_cannot(state, now_ms) or moved


def _one_sounding_per_person(of: dict[str, Any], keep: Ident) -> None:
    chosen = _device(of, keep)
    if chosen is None or not chosen["plays"]:
        return
    for other in of["devices"]:
        if not _same(other["device"], keep):
            other["plays"] = False


def _remove_person(state: State, person: Ident) -> None:
    gone = member(state, person)
    if gone is None:
        return
    state["members"] = [m for m in state["members"] if m is not gone]
    if gone["role"] == "host":
        state["ended"] = True
        state["playing"] = False


def _change(state: State, work: Callable[[State], bool]) -> Outcome:
    """Runs [work] on a copy; it answers whether what plays or where changed. `rev` goes up once, only when something a client sees changed."""
    after = copy.deepcopy(state)
    try:
        moved = work(after)
    except _Refused as refusal:
        return Outcome(state, refusal.code)
    if snapshot(after) != snapshot(state) or moved:
        after["rev"] = state["rev"] + 1
        if moved:
            after["transportRev"] = after["rev"]
    return Outcome(after)


def _alive(state: State) -> None:
    if state["ended"]:
        raise _Refused("ended")


# ------------------------------------------------------------------------------------------------ people and devices


def new(
    jam_id: str,
    person: Ident,
    person_name: str,
    device: dict[str, Any],
    *,
    now_ms: int,
    songs: Sequence[tuple[str, dict[str, Any]]] = (),
    index: int = 0,
    at_ms: int = 0,
    playing: bool = False,
) -> Outcome:
    """A Jam begins with its host, one of the host's devices and exactly what that device says it shows."""
    state: State = {
        "id": jam_id,
        "rev": 1,
        "transportRev": 1,
        "ended": False,
        "closed": False,
        "members": [],
        "queue": [],
        "index": 0,
        "playing": False,
        "anchor": {"serverMs": now_ms, "posMs": 0},
        "repeat": "off",
        "output": {"mode": "everyone"},
        "volume": 100,
        "nextEntry": 1,
        "removed": [],
        "cannot": [],
        "failedInARow": 0,
    }
    try:
        host = _ident(person)
        state["members"] = [{"person": host, "name": _name(person_name), "role": "host", "devices": [_new_device(device)]}]
        if len(songs) > MAX_QUEUE:
            raise _Refused("queue_full")
        state["queue"] = [_entry(state, ref, song, host) for ref, song in songs]
        if state["queue"]:
            if _count(index) >= len(state["queue"]):
                raise _Refused("invalid")
            state["index"] = index
            state["playing"] = _flag(playing)
            _anchor(state, now_ms, _count(at_ms))
    except _Refused as refusal:
        return Outcome(state, refusal.code)
    return Outcome(state)


def _attach(state: State, of: dict[str, Any], device: dict[str, Any]) -> None:
    for other in state["members"]:
        if other is not of and _device(other, device["device"]) is not None:
            raise _Refused("invalid")  # one device cannot be two people
    if _device(of, device["device"]) is None and len(of["devices"]) >= MAX_DEVICES:
        raise _Refused("too_many_devices")
    of["devices"] = [d for d in of["devices"] if not _same(d["device"], device["device"])] + [device]
    _one_sounding_per_person(of, device["device"])


def join(state: State, person: Ident, person_name: str, device: dict[str, Any], *, now_ms: int) -> Outcome:
    """Somebody who knows the code joins; a person already in the Jam simply attaches this device. (The route answers every refusal a stranger
    can meet here with one same sentence.)"""

    def work(after: State) -> bool:
        _alive(after)
        who, what = _ident(person), _new_device(device)
        of = member(after, who)
        if of is None:
            if any(_same(who, gone) for gone in after["removed"]):
                raise _Refused("removed")
            if after["closed"]:
                raise _Refused("closed")
            if len(after["members"]) >= MAX_PEOPLE:
                raise _Refused("full")
            of = {"person": who, "name": _name(person_name), "role": "member", "devices": []}
            after["members"].append(of)
        _attach(after, of, what)
        return _settle(after, now_ms)

    return _change(state, work)


def attach(state: State, person: Ident, device: dict[str, Any], *, now_ms: int) -> Outcome:
    """Another device of a person who is already in (no code)."""

    def work(after: State) -> bool:
        _alive(after)
        of = member(after, _ident(person))
        if of is None:
            raise _Refused("not_member")
        _attach(after, of, _new_device(device))
        return _settle(after, now_ms)

    return _change(state, work)


def change_device(
    state: State,
    person: Ident,
    device: Ident,
    *,
    now_ms: int,
    plays: bool | None = None,
    ready: bool | None = None,
    can: dict[str, bool] | None = None,
) -> Outcome:
    def work(after: State) -> bool:
        _alive(after)
        of = member(after, _ident(person))
        if of is None:
            raise _Refused("not_member")
        mine = _device(of, _ident(device))
        if mine is None:
            raise _Refused("not_attached")
        if plays is not None:
            mine["plays"] = _flag(plays)
            _one_sounding_per_person(of, mine["device"])
        if ready is not None:
            mine["ready"] = _flag(ready)
        if can is not None:
            mine["can"] = _can(can)
        return _settle(after, now_ms)

    return _change(state, work)


def detach(state: State, person: Ident, device: Ident, *, now_ms: int) -> Outcome:
    """This device leaves; with a person's last device the person leaves, and with the host the Jam ends."""

    def work(after: State) -> bool:
        _alive(after)
        of = member(after, _ident(person))
        which = _ident(device)
        if of is None or _device(of, which) is None:
            return False
        of["devices"] = [d for d in of["devices"] if not _same(d["device"], which)]
        if not of["devices"]:
            _remove_person(after, of["person"])
        return _settle(after, now_ms) if not after["ended"] else True

    return _change(state, work)


def leave(state: State, person: Ident, *, now_ms: int) -> Outcome:
    """A person leaves with every device (signed out, locked, or gone)."""

    def work(after: State) -> bool:
        _alive(after)
        who = _ident(person)
        if member(after, who) is None:
            return False
        _remove_person(after, who)
        return _settle(after, now_ms) if not after["ended"] else True

    return _change(state, work)


# ------------------------------------------------------------------------------------------------ commands


def apply(
    state: State,
    person: Ident,
    device: Ident,
    command: dict[str, Any],
    *,
    base_rev: int,
    now_ms: int,
    speaker_elsewhere: bool = False,
) -> Outcome:
    """One command from a person's attached device. [base_rev] is the revision that device had seen when the person pressed.
    [speaker_elsewhere]: another of the person's devices makes the Jam's sound and is connected right now."""

    def work(after: State) -> bool:
        _alive(after)
        of = member(after, _ident(person))
        if of is None:
            raise _Refused("not_member")
        mine = _device(of, _ident(device))
        if mine is None:
            raise _Refused("not_attached")
        op = command.get("op") if isinstance(command, dict) else None
        handler = _COMMANDS.get(op) if isinstance(op, str) else None
        if handler is None:
            raise _Refused("invalid")
        if op in HOST_ONLY and of["role"] != "host":
            raise _Refused("host_only")
        seen = _count(base_rev)
        if op in PRESSES and seen < after["transportRev"]:
            return False  # a late press never wins
        moved = handler(
            after,
            command,
            _Who(of["person"], mine["device"], seen, host=of["role"] == "host", speaker_elsewhere=speaker_elsewhere),
            now_ms,
        )
        if moved and op in PRESSES:
            after["failedInARow"] = 0
        return moved

    return _change(state, work)


@dataclass(frozen=True)
class _Who:
    person: Ident
    device: Ident
    base_rev: int
    #: The person started the Jam: the host alone moves songs and clears, and removes others' songs (REQ-JAM-13).
    host: bool
    speaker_elsewhere: bool = False


def _play(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if not state["queue"]:
        raise _Refused("nothing_to_play")
    if state["playing"]:
        return False
    _anchor(state, now_ms, position_ms(state, now_ms))
    state["playing"] = True
    state["failedInARow"] = 0
    _judge_cannot(state, now_ms)
    return True


def _pause(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if not state["playing"]:
        return False
    _stop_here(state, now_ms, position_ms(state, now_ms))
    return True


def _is_current(state: State, command: dict[str, Any]) -> bool:
    return _find(state, command.get("entry", 0)) == state["index"] and bool(state["queue"])


def _seek(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    to = _count(command.get("posMs"))
    if not _is_current(state, command):
        return False
    length = _length_ms(state["queue"][state["index"]])
    if length is not None:
        to = min(to, length)
    _anchor(state, now_ms, to)
    return True


def _next(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if not _is_current(state, command):
        return False
    _skip_forward(state, now_ms, wrap=state["repeat"] == "all")
    return True


def _previous(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if not _is_current(state, command):
        return False
    if position_ms(state, now_ms) > PREVIOUS_RESTARTS_AFTER_MS or state["index"] == 0:
        _go_to(state, state["index"], now_ms)
    else:
        _go_to(state, state["index"] - 1, now_ms)
    return True


def _jump(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    to = _find(state, command.get("entry", 0))
    if to is None:
        return False
    _go_to(state, to, now_ms)
    state["playing"] = True
    return True


def _queued_end(state: State) -> int:
    """The place behind the songs a person added that wait directly after the current one."""
    end = int(state["index"]) + 1
    while end < len(state["queue"]) and state["queue"][end].get("queued"):
        end += 1
    return end


def _sound_where_added(state: State, who: _Who) -> None:
    """A person alone in their own Jam adds its first song: the device they add it on plays it, whatever made that device a remote meanwhile
    (playing on another device does). A speaker the person chose that is there to be heard keeps the sound."""
    if not who.host or len(state["members"]) != 1 or who.speaker_elsewhere:
        return
    of = state["members"][0]
    mine = _device(of, who.device)
    if mine is None:
        return
    mine["plays"] = True
    _one_sounding_per_person(of, mine["device"])
    if state["output"]["mode"] == "one" and not _same(state["output"]["device"], mine["device"]):
        state["output"] = {"mode": "everyone"}


def _add(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    """With `at` "end", `queued` says whose add it is. True: a person's, so it goes behind the current song and what was added before,
    ahead of the rest of the list. False: a list still arriving, at the true end. Not said: an app from before the flag, at the true end as
    it expects, but marked as a person's (in a Jam that holds a list, later adds from updated apps still play before it). A flag and not a fourth `at`, so that a server from before
    it, which does not read it, still takes the song (at the end)."""
    where = command.get("at", "end")
    if where not in ADD_AT:
        raise _Refused("invalid")
    said = "queued" in command
    queued = said and _flag(command["queued"])
    if len(state["queue"]) >= MAX_QUEUE:
        raise _Refused("queue_full")
    empty = not state["queue"]
    entry = _entry(state, command.get("ref"), command.get("song"), who.person)
    if queued or not said or where != "end":
        entry["queued"] = True  # Play next and play now are a person's own choice too
    if empty:
        state["queue"] = [entry]
        _go_to(state, 0, now_ms)
        # Nothing plays until somebody adds a song: the song a person adds then starts. A list still arriving is nobody's press.
        state["playing"] = bool(entry.get("queued"))
        if entry.get("queued"):
            _sound_where_added(state, who)
        return True
    at = state["index"] + 1
    if where == "end":
        at = _queued_end(state) if queued else len(state["queue"])
    state["queue"].insert(at, entry)
    if where != "now":
        return False
    # The song somebody just pressed play on is the one that plays, from its start.
    _go_to(state, at, now_ms)
    state["playing"] = True
    state["failedInARow"] = 0
    return True


def _remove(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    at = _find(state, command.get("entry", 0))
    if at is None:
        return False
    # REQ-JAM-13: everybody may remove a song they added; the host any song.
    if not who.host and state["queue"][at]["addedBy"] != who.person:
        raise _Refused("not_yours")
    del state["queue"][at]
    if not state["queue"]:
        state["index"] = 0
        state["cannot"] = []
        _stop_here(state, now_ms, 0)
        return True
    if at < state["index"]:
        state["index"] -= 1
        return False
    if at > state["index"]:
        return False
    # The current song was removed: the next one takes its place (the first, if it was the last).
    _go_to(state, at if at < len(state["queue"]) else 0, now_ms)
    return True


def _move(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if not who.host:
        raise _Refused("host_only")
    if "after" not in command:
        raise _Refused("invalid")
    entry, after = command.get("entry", 0), command["after"]
    at = _find(state, entry)
    if after is not None and _find(state, after) is None:
        return False
    if at is None or after == entry:
        return False
    playing_entry = state["queue"][state["index"]]["entry"]
    moved = state["queue"].pop(at)
    to = 0 if after is None else next(i for i, e in enumerate(state["queue"]) if e["entry"] == after) + 1
    state["queue"].insert(to, moved)
    state["index"] = next(i for i, e in enumerate(state["queue"]) if e["entry"] == playing_entry)
    # Dragged in ahead of a song that waits: it waits with them now, or the next one added would go ahead of the rest.
    between, behind = state["queue"][state["index"] + 1 : to], state["queue"][to + 1 : to + 2]
    if to > state["index"] and behind and all(e.get("queued") for e in between + behind):
        moved["queued"] = True
    return False


def _set_repeat(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    if command.get("mode") not in REPEATS:
        raise _Refused("invalid")
    state["repeat"] = command["mode"]
    return False


def _ended(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    """Every device that plays notices a song's end at about the same moment and says so: the queue moves once."""
    at = _find(state, command.get("entry", 0))
    if at is None or not state["playing"] or at != state["index"]:
        return False
    if who.base_rev < state["transportRev"]:
        length = _length_ms(state["queue"][at])
        near_end = length is not None and position_ms(state, now_ms) >= length - ENDED_GRACE_MS
        if not near_end:
            return False  # somebody has sought back (or changed something) since that device looked
    state["failedInARow"] = 0
    if state["repeat"] == "one":
        _go_to(state, at, now_ms)
    else:
        _skip_forward(state, now_ms, wrap=state["repeat"] == "all")
    return True


def _cannot(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    at = _find(state, command.get("entry", 0))
    if at is None or at != state["index"]:
        return False
    if not any(_same(who.device, d) for d in sounding(state)):
        return False
    if not any(_same(who.device, said) for said in state["cannot"]):
        state["cannot"].append(dict(who.device))
    return _judge_cannot(state, now_ms)


def _output(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    wanted = command.get("output")
    if not isinstance(wanted, dict) or wanted.get("mode") not in ("everyone", "one"):
        raise _Refused("invalid")
    if wanted["mode"] == "everyone":
        chosen: dict[str, Any] = {"mode": "everyone"}
    else:
        device = _ident(wanted.get("device"))
        able = [d for m in state["members"] for d in m["devices"] if d["plays"] and d["ready"]]
        if not any(_same(device, d["device"]) for d in able):
            raise _Refused("not_playable_device")
        chosen = {"mode": "one", "device": device}
    if chosen == state["output"]:
        return False
    state["output"] = chosen
    _judge_cannot(state, now_ms)
    return True


def _set_volume(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    level = _count(command.get("level"))
    if level > 100:
        raise _Refused("invalid")
    state["volume"] = level
    return False


def _end(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    """The Jam is over for everybody, whatever devices the host has attached (leaving from one of two only detaches it)."""
    state["ended"] = True
    state["playing"] = False
    return True


def _clear_after(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    """Everything after the current song goes: one command, not one for each song of a long list. It names the current entry, so a press made
    while another song was current changes nothing."""
    if not who.host:
        raise _Refused("host_only")
    if not _is_current(state, command):
        return False
    del state["queue"][state["index"] + 1 :]
    return False  # what plays, and where, stays


def _kick(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    target = member(state, _ident(command.get("person")))
    if target is None:
        raise _Refused("no_such_member")
    if target["role"] == "host":
        raise _Refused("cannot_remove_host")
    state["removed"].append(dict(target["person"]))
    _remove_person(state, target["person"])
    return _settle(state, now_ms)


def _new_code(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    # The code lives beside the state (the route keeps only its keyed hash). THAT there is a new one is part of it, so that no device goes
    # on showing the old.
    state["codeRev"] = state.get("codeRev", 0) + 1
    return False


def _closed(state: State, command: dict[str, Any], who: _Who, now_ms: int) -> bool:
    state["closed"] = _flag(command.get("closed"))
    return False


_COMMANDS: dict[str, Callable[[State, dict[str, Any], _Who, int], bool]] = {
    "play": _play,
    "pause": _pause,
    "seek": _seek,
    "next": _next,
    "previous": _previous,
    "jump": _jump,
    "add": _add,
    "remove": _remove,
    "move": _move,
    "setRepeat": _set_repeat,
    "ended": _ended,
    "cannot": _cannot,
    "output": _output,
    "setVolume": _set_volume,
    "kick": _kick,
    "newCode": _new_code,
    "closed": _closed,
    "end": _end,
    "clearAfter": _clear_after,
}
