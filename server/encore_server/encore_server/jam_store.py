"""Where Jams live (P4-02 slice 2a, docs/tasks/P4-full-feature-set.md "Slice 2a and 2b").

The rules are `jam.py`; this module keeps their state, one row per Jam. Every change runs inside ONE transaction that also checks who asks and
removes whoever is not allowed in any more (a signed-out device, a locked or removed person, also when a command-line tool did it in another
process). A changed Jam is written by ONE function, `_save`, which first gives every device that has just become a speaker its person's
one-device lease (P2-09): a speaker holds the lease, whichever path made it one. The same function notes in a `Told` who must hear of the
change; whoever opened the transaction sends it after the commit (`jam_live.tell`).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import re
import secrets
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from . import jam, playback, refs
from .auth import DEVICE_STATE, signed_out
from .errors import ApiError
from .ids import is_id, new_id, now_ms
from .music_names import music_account_locked
from .setup_code import ALPHABET, normalize

CODE_LENGTH = 10
#: The newest commands of one Jam that are remembered, so that a repeat does one thing. A repeat comes within seconds; this is many hours of a
#: busy Jam, and it bounds what any member can make the server keep.
MAX_OPERATIONS = 5_000
#: A Jam nobody has used for this long ends.
IDLE_MS = 6 * 3600 * 1000
#: How often, at most, the watch notes a Jam that plays on a connected speaker as used (and the least it must have been quiet to be looked at).
IN_USE_EVERY_MS = 3600 * 1000
_OPERATION_ID = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
#: The one answer to a code that lets nobody in: unknown, ended, closed to newcomers, full, or the person was removed. Telling them apart would say
#: which codes are real.
NO_SUCH_CODE = "That code does not open a Jam. Ask for the current one."
#: The one answer to an invitation that lets nobody in: never made, declined, the Jam ended, or the person was removed from it.
NO_SUCH_INVITE = "That invitation does not work any more."
_REFUSALS: dict[str, tuple[str, str]] = {
    "ended": ("not_found", "That Jam has ended."),
    "not_member": ("forbidden", "Join the Jam on this device first."),
    "not_attached": ("forbidden", "Join the Jam on this device first."),
    "host_only": ("forbidden", "Only the person who started the Jam can do that."),
    "not_yours": ("forbidden", "You can only remove a song you added."),
    "no_such_entry": ("not_found", "That song is not in the Jam's list."),
    "queue_full": ("validation", "The Jam's list is full."),
    "nothing_to_play": ("validation", "There is nothing to play."),
    "not_playable_device": ("validation", "That device cannot play right now."),
    "no_such_member": ("not_found", "That person is not in the Jam."),
    "cannot_remove_host": ("validation", "The person who started the Jam cannot be removed; they can leave."),
    "invalid": ("validation", "That request was not understood."),
    "too_many_devices": ("validation", "That is as many devices as one person can bring into a Jam."),
}


@dataclass(frozen=True)
class Place:
    """This server and its secret: people and devices are named with the server's id; codes are hashed under its stored secret."""

    server_id: str
    key: bytes

    def ident(self, own_id: str) -> dict[str, str]:
        return {"server": self.server_id, "id": own_id}


@dataclass
class News:
    """What one transaction did to one Jam."""

    place: Place
    state: dict[str, Any]  # as last written
    why: str  # should it be over: `host_left` or `idle`
    devices: set[tuple[str, str]] = field(
        default_factory=set
    )  # (person, device) here, attached before or after any of the writes
    persons: set[str] = field(default_factory=set)  # the people of this server who were members before or after any of the writes


@dataclass
class Told:
    """What to send after the commit (`jam_live.tell`). A transaction may write a Jam more than once: each device is told once, what is true
    at the end."""

    #: Each one-device lease a Jam device has just taken: (person, device, previous holder, state).
    claims: list[tuple[str, str, str | None, dict[str, Any]]] = field(default_factory=list)
    #: The device whose own call this is: it is not told that a Jam is over for it, its answer says so.
    actor: str | None = None
    news: dict[str, News] = field(default_factory=dict)
    #: (person, device) taken out of a Jam because they are not signed in: their live channel closes.
    signed_out: set[tuple[str, str]] = field(default_factory=set)
    #: Songs this call has just made a Jam's next ones: made ready after the commit (`jam.coming`).
    coming: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------------------ codes


def new_code() -> str:
    raw = "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))
    return f"{raw[:5]}-{raw[5:]}"


def code_hash(key: bytes, code: str) -> str:
    return hmac.new(key, b"jam-code:" + normalize(code).encode(), hashlib.sha256).hexdigest()


# ------------------------------------------------------------------------------------------------ rows


def _load(conn: sqlite3.Connection, jam_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT state FROM jam WHERE id = ?", (jam_id,)).fetchone()
    return None if row is None else json.loads(row["state"])


def _write(conn: sqlite3.Connection, place: Place, state: dict[str, Any], *, used: bool = False) -> None:
    if state["ended"]:
        # Nothing of an ended Jam is kept: its members, its remembered commands and its code go with it.
        conn.execute("DELETE FROM jam WHERE id = ?", (state["id"],))
        return
    conn.execute(
        # `command_at`: when the Jam was last used (a member's own call changed it, or the watch found it playing).
        "UPDATE jam SET state = ?, command_at = CASE WHEN ? THEN ? ELSE command_at END WHERE id = ?",
        (json.dumps(state), used, now_ms(), state["id"]),
    )
    conn.execute("DELETE FROM jam_member WHERE jam = ?", (state["id"],))
    for m in state["members"]:
        if m["person"]["server"] == place.server_id:
            conn.execute("INSERT INTO jam_member (person, jam) VALUES (?, ?)", (m["person"]["id"], state["id"]))


def jam_of(conn: sqlite3.Connection, person: str) -> str | None:
    row = conn.execute("SELECT jam FROM jam_member WHERE person = ?", (person,)).fetchone()
    return None if row is None else row["jam"]


# ------------------------------------------------------------------------------------------------ who may be in


def _device_row(conn: sqlite3.Connection, person: str, device: str) -> sqlite3.Row:
    """This person's device, signed in now, and the person not locked: checked inside the transaction that changes the Jam."""
    row = conn.execute(
        f"SELECT d.name AS device_name, p.display_name AS person_name, p.navidrome_user AS user, {DEVICE_STATE}"  # noqa: S608 - a constant
        " FROM device d JOIN person p ON p.id = d.person WHERE d.id = ? AND d.person = ?",
        (device, person),
    ).fetchone()
    # The same reason the sign-in gives (routes/common.py): without one a newer app takes this for an older server, forgets
    # its key and signs in again, which an ended device must never do.
    why = "unknown" if row is None else signed_out(row, now_ms())
    if why is None and music_account_locked(conn, row["user"]):
        why = "revoked"  # a lock is the ACCOUNT's (docs/32 AC-22), also on a second row of it
    if why is not None:
        raise ApiError(
            "unauthorized", "This device is not signed in any more. Sign in again.", details={"reason": f"device-{why}"}
        )
    return row  # type: ignore[no-any-return]


def _reconciled(conn: sqlite3.Connection, place: Place, state: dict[str, Any]) -> dict[str, Any]:
    """The state without whoever may not be in it any more."""
    now = now_ms()
    for m in list(state["members"]):
        if state["ended"] or m["person"]["server"] != place.server_id:
            continue
        person = m["person"]["id"]
        mine = conn.execute("SELECT navidrome_user FROM person WHERE id = ?", (person,)).fetchone()
        # A lock is the ACCOUNT's: a second row for the same music-server account may hold it (docs/32 AC-22).
        allowed = mine is not None and not music_account_locked(conn, mine["navidrome_user"])
        if not allowed:
            state = jam.leave(state, m["person"], now_ms=now).state
            continue
        for d in list(m["devices"]):
            row = conn.execute(
                f"SELECT p.navidrome_user AS user, {DEVICE_STATE} FROM device d JOIN person p ON p.id = d.person WHERE d.id = ? AND d.person = ?",  # noqa: S608 - a constant
                (d["device"]["id"], person),
            ).fetchone()
            out = signed_out(row, now)
            if out is None and row is not None and music_account_locked(conn, row["user"]):
                out = "revoked"
            if out is not None and not state["ended"]:
                state = jam.detach(state, m["person"], d["device"], now_ms=now).state
    return state


def reconcile_person(conn: sqlite3.Connection, place: Place, person: str) -> Told:
    """Run after anything that signs a device of [person] out, or locks or removes them: they leave their Jam at once. One look-up and one Jam,
    whatever the server holds. The caller sends what is returned after the commit."""
    told = Told()
    jam_id = jam_of(conn, person)
    if jam_id is not None:
        _open(conn, place, jam_id, told)
    return told


def _open(conn: sqlite3.Connection, place: Place, jam_id: str, told: Told) -> dict[str, Any]:
    """The Jam as it may be now, written back when somebody had to be taken out of it."""
    state = _load(conn, jam_id) if is_id(jam_id, "jm") else None
    if state is None:
        raise ApiError("not_found", "There is no such Jam.")
    after = _reconciled(conn, place, state)
    if after != state:
        told.signed_out |= attached_here(place, state) - attached_here(place, after)  # reconciling takes out nobody else
        _save(conn, place, state, after, told)
    return after


def _mine(place: Place, state: dict[str, Any], person: str) -> dict[str, Any]:
    """The state, when [person] is in it: a Jam answers nothing to anybody else, not even that it ended."""
    if jam.member(state, place.ident(person)) is None:
        raise ApiError("forbidden", "Join the Jam on this device first.")
    return state


# ------------------------------------------------------------------------------------------------ the one-device lease


def _sounding_here(place: Place, state: dict[str, Any]) -> set[str]:
    """The devices of this server that make sound in the Jam. With no song there is none: an empty Jam (the Jam page makes one) takes nobody's
    lease, so it stops nothing that plays elsewhere; the first song does."""
    if state["ended"] or not state["queue"]:
        return set()
    return {d["id"] for d in jam.sounding(state) if d["server"] == place.server_id}


def _save(
    conn: sqlite3.Connection,
    place: Place,
    before: dict[str, Any] | None,
    after: dict[str, Any],
    told: Told,
    *,
    used: bool = False,
    why: str = "host_left",
) -> None:
    """The ONE writer of a changed Jam: whoever becomes a speaker takes their lease in the same transaction, and who must hear of the change
    is noted. [used]: a member's own call made it."""
    changed = before is None or after["rev"] != before["rev"]
    _claim_for_new_sound(conn, place, before, after, told)
    _write(conn, place, after, used=used and changed)
    if not changed:
        return
    news = told.news.get(after["id"])
    if news is None:
        news = told.news[after["id"]] = News(place, after, why)
    news.state = after
    if after["ended"]:
        news.why = why
    news.devices |= attached_here(place, after) | (set() if before is None else attached_here(place, before))
    news.persons |= members_here(place, after) | (set() if before is None else members_here(place, before))


def members_here(place: Place, state: dict[str, Any]) -> set[str]:
    """Every member who is a person of this server."""
    return {m["person"]["id"] for m in state["members"] if m["person"]["server"] == place.server_id}


def attached_here(place: Place, state: dict[str, Any]) -> set[tuple[str, str]]:
    """(person, device) of every device of this server that is attached."""
    return {
        (m["person"]["id"], d["device"]["id"])
        for m in state["members"]
        for d in m["devices"]
        if m["person"]["server"] == place.server_id and d["device"]["server"] == place.server_id
    }


def frame_for(place: Place, state: dict[str, Any], person: str, device: str) -> dict[str, Any] | None:
    """The `jam.state` this device is sent, when it is attached to a Jam that goes on."""
    if state["ended"] or (person, device) not in attached_here(place, state):
        return None
    return _state_frame(state)


def _state_frame(state: dict[str, Any]) -> dict[str, Any]:
    return {"type": "jam.state", "state": jam.snapshot(state)}


def _why_over(news: News, person: str) -> str:
    """Why a Jam is over for this person: it ended, or it goes on without them (the host removed them, or they went or were signed out)."""
    if news.state["ended"]:
        return news.why
    return "removed" if news.place.ident(person) in news.state["removed"] else "left"


def frames(told: Told) -> list[tuple[str, str | None, dict[str, Any]]]:
    """(person, device, frame) for everything the writes of a transaction changed: the newest state to every attached device; `jam.ended` to
    every person a Jam is over for, with no device named: ALL their devices hear it, because one that is not attached may be offering the Jam
    ("Your Jam is on ...") and nothing else would take that back. The device that asked is not told (`jam_live.tell`)."""
    out: list[tuple[str, str | None, dict[str, Any]]] = []
    for jam_id, news in told.news.items():
        state = news.state
        members = members_here(news.place, state)
        attached = set() if state["ended"] else attached_here(news.place, state)
        shown = _state_frame(state) if attached else None  # ONE copy of a state, shared by everybody it goes to
        if shown is not None:
            out.extend((person, device, shown) for person, device in sorted(news.devices & attached))
        for person in sorted(news.persons if state["ended"] else news.persons - members):
            out.append((person, None, {"type": "jam.ended", "id": jam_id, "why": _why_over(news, person)}))
    return out


# ------------------------------------------------------------------------------------------------ the idle watch


def quiet(conn: sqlite3.Connection, now: int) -> list[str]:
    """The Jams not noted as used for an hour: the only ones the watch looks into."""
    return [row["id"] for row in conn.execute("SELECT id FROM jam WHERE command_at < ?", (now - IN_USE_EVERY_MS,))]


def wants_writing(conn: sqlite3.Connection, place: Place, jam_id: str, connected: Callable[[str, str], bool], now: int) -> bool:
    """Read without writing: does this quiet Jam need anything written (somebody taken out, noted as used, or ended)?"""
    row = conn.execute("SELECT state, command_at FROM jam WHERE id = ?", (jam_id,)).fetchone()
    if row is None:
        return False
    state = json.loads(row["state"])
    return _reconciled(conn, place, state) != state or _due(place, state, row["command_at"], connected, now) is not None


def _due(place: Place, state: dict[str, Any], used_at: int, connected: Callable[[str, str], bool], now: int) -> str | None:
    """What a quiet Jam is due: `used` (it plays on a connected speaker), `end` (unused for six hours), or nothing."""
    speakers = _sounding_here(place, state)
    if state["playing"] and any(connected(p, d) for p, d in attached_here(place, state) if d in speakers):
        return "used"
    return "end" if used_at < now - IDLE_MS else None


def look_into(conn: sqlite3.Connection, place: Place, jam_id: str, connected: Callable[[str, str], bool], now: int) -> Told:
    """One quiet Jam, inside a transaction: playing on a connected speaker, it is noted as used; unused for six hours, it ends."""
    told = Told()
    row = conn.execute("SELECT command_at FROM jam WHERE id = ?", (jam_id,)).fetchone()
    if row is None or row["command_at"] >= now - IN_USE_EVERY_MS:
        return told
    state = _open(conn, place, jam_id, told)
    if state["ended"]:
        return told
    due = _due(place, state, row["command_at"], connected, now)
    if due == "used":
        conn.execute("UPDATE jam SET command_at = ? WHERE id = ?", (now, jam_id))
    elif due == "end":
        host = next(m["person"] for m in state["members"] if m["role"] == "host")
        _save(conn, place, state, jam.leave(state, host, now_ms=now).state, told, why="idle")
    return told


def _claim_for_new_sound(
    conn: sqlite3.Connection, place: Place, before: dict[str, Any] | None, after: dict[str, Any], told: Told
) -> None:
    """A device that becomes a speaker of a Jam (attached, plays, ready and in the output; the Jam playing or paused) takes the person's
    one-device lease, as pressing Play alone would (P2-09)."""
    new = _sounding_here(place, after) - (set() if before is None else _sounding_here(place, before))
    for m in after["members"]:
        for d in m["devices"]:
            if d["device"]["id"] in new:
                state, previous, claimed = playback.claim(conn, m["person"]["id"], d["device"]["id"], 0)
                if claimed:
                    told.claims.append((m["person"]["id"], d["device"]["id"], previous, state))


def claimed_alone(conn: sqlite3.Connection, place: Place, person: str, device: str) -> Told:
    """A person pressed Play outside the Jam on [device]: their other device stops being a speaker of the Jam (it stays attached, as a
    remote). When that device was the one room's output, the others become speakers again, so the answer has people to tell."""
    told = Told()
    jam_id = jam_of(conn, person)
    if jam_id is None:
        return told
    state = _open(conn, place, jam_id, told)
    mine = jam.member(state, place.ident(person))
    if mine is None:
        return told
    after = state
    for d in mine["devices"]:
        if d["plays"] and d["device"]["id"] != device:
            changed = jam.change_device(after, place.ident(person), d["device"], now_ms=now_ms(), plays=False)
            if changed.refused is None:
                after = changed.state
    if after != state:
        _save(conn, place, state, after, told)
    return told


# ------------------------------------------------------------------------------------------------ what a client asks


def _description_of(conn: sqlite3.Connection, place: Place, ref_id: object) -> tuple[str, dict[str, Any]]:
    """A song as this server knows it: the client names a ref and never describes it. `origin` is whose ref it is: a server that relays the Jam
    to its own people (P4-10) gives the entry a ref of its own and leaves this as it was."""
    if not isinstance(ref_id, str) or not is_id(ref_id, "sr"):
        raise ApiError("validation", "A Jam is given songs by their ref.")
    ref = refs.get_ref(conn, ref_id)
    song = {
        "title": ref["title"],
        "artists": ref["artists"],
        "album": ref["album"],
        "durationMs": ref["durationMs"] if isinstance(ref["durationMs"], int) and ref["durationMs"] > 0 else None,
        "isrc": ref["isrc"],
        "mbid": ref["mbid"],
        "ytmVideoId": ref["videoId"],
        "origin": {"server": place.server_id, "ref": ref["id"]},
    }
    return ref["id"], song


def _device_said(place: Place, device: str, name: str, said: dict[str, Any]) -> dict[str, Any]:
    return {
        "device": place.ident(device),
        "name": name,
        "plays": said.get("plays"),
        "ready": said.get("ready"),
        "can": said.get("can"),
    }


def _refuse(code: str) -> ApiError:
    kind, sentence = _REFUSALS.get(code, _REFUSALS["invalid"])
    return ApiError(kind, sentence)


def _not_elsewhere(conn: sqlite3.Connection, place: Place, person: str, here: str | None, told: Told) -> None:
    other = jam_of(conn, person)
    if other is not None and other != here:
        _open(conn, place, other, told)  # somebody a command-line tool signed out everywhere is in no Jam any more
        other = jam_of(conn, person)
    if other is not None and other != here:
        raise ApiError("conflict", "You are already in a Jam. Leave it first.", details={"jam": other})


def _give_up_own_empty(conn: sqlite3.Connection, place: Place, person: str, joining: str, told: Told) -> None:
    """A friend's good code is taken over a Jam of one's own that holds no song and nobody else (opening the Jam page makes one): it ends, on
    every device of theirs, not only on the one that joins."""
    other = jam_of(conn, person)
    if other is None or other == joining:
        return
    state = _open(conn, place, other, told)
    me = place.ident(person)
    if state["ended"] or state["queue"] or [m["person"] for m in state["members"]] != [me]:
        return
    _save(conn, place, state, jam.leave(state, me, now_ms=now_ms()).state, told)


def create(
    conn: sqlite3.Connection, place: Place, person: str, device: str, body: dict[str, Any]
) -> tuple[dict[str, Any], str, Told]:
    who = _device_row(conn, person, device)
    told = Told(actor=device)
    _not_elsewhere(conn, place, person, None, told)
    start = body.get("start")
    songs: list[tuple[str, dict[str, Any]]] = []
    index, at_ms, playing = 0, 0, False
    if start is not None:
        if not isinstance(start, dict) or not isinstance(start.get("refs"), list) or len(start["refs"]) > jam.MAX_QUEUE:
            raise ApiError("validation", f"A Jam starts with at most {jam.MAX_QUEUE} songs, named by their refs.")
        songs = [_description_of(conn, place, ref) for ref in start["refs"]]
        index, at_ms, playing = start.get("index", 0), start.get("posMs", 0), start.get("playing", False)
    jam_id = new_id("jm")
    made = jam.new(
        jam_id,
        place.ident(person),
        who["person_name"],
        _device_said(place, device, who["device_name"], body),
        now_ms=now_ms(),
        songs=songs,
        index=index,
        at_ms=at_ms,
        playing=playing,
    )
    if made.refused is not None:
        raise _refuse(made.refused)
    code = new_code()
    now = now_ms()
    conn.execute(
        "INSERT INTO jam (id, state, code_hash, created_at, command_at) VALUES (?,?,?,?,?)",
        (jam_id, json.dumps(made.state), code_hash(place.key, code), now, now),
    )
    _save(conn, place, None, made.state, told)
    told.coming = jam.coming(made.state)
    return made.state, code, told


def join(conn: sqlite3.Connection, place: Place, person: str, device: str, body: dict[str, Any]) -> tuple[dict[str, Any], Told]:
    who = _device_row(conn, person, device)
    code = body.get("code")
    row = None
    # A code is plain letters and digits; anything else (half a character too) is simply a wrong code.
    if isinstance(code, str) and len(code) <= 40 and code.isascii():
        row = conn.execute("SELECT id FROM jam WHERE code_hash = ?", (code_hash(place.key, code),)).fetchone()
    if row is None:
        raise ApiError("not_found", NO_SUCH_CODE)
    told = Told(actor=device)
    return _enter(conn, place, row["id"], person, device, who, body, told, NO_SUCH_CODE), told


def _enter(
    conn: sqlite3.Connection,
    place: Place,
    jam_id: str,
    person: str,
    device: str,
    who: sqlite3.Row,
    body: dict[str, Any],
    told: Told,
    no_entry: str,
) -> dict[str, Any]:
    """Somebody let in, by a code or by an invitation: the one way into a Jam. [no_entry] is said for every reason it lets nobody in."""
    before = _open(conn, place, jam_id, told)
    joined = jam.join(
        before, place.ident(person), who["person_name"], _device_said(place, device, who["device_name"], body), now_ms=now_ms()
    )
    if joined.refused in ("ended", "closed", "full", "removed"):
        raise ApiError("not_found", no_entry)
    if joined.refused is not None:
        raise _refuse(joined.refused)
    # Only now, for a code that would let them in: asked before, "you are already in a Jam" would tell a closed Jam's code from a wrong one.
    _give_up_own_empty(conn, place, person, jam_id, told)
    _not_elsewhere(conn, place, person, jam_id, told)
    _save(conn, place, before, joined.state, told, used=True)
    return joined.state


# ------------------------------------------------------------------------------------------------ invitations


def invite(
    conn: sqlite3.Connection, place: Place, jam_id: str, person: str, device: str, invited: object
) -> tuple[str, str, Told]:
    """An owner (the route checks) who is in the Jam asks a person of this server into it. One invitation per person and Jam: asking again
    changes nothing. Returns who was asked and the inviter's name."""
    who = _device_row(conn, person, device)
    told = Told(actor=device)
    state = _mine(place, _open(conn, place, jam_id, told), person)
    if not isinstance(invited, str) or not is_id(invited, "pn"):
        raise ApiError("not_found", "There is nobody with that id.")
    if invited == person:
        raise ApiError("validation", "You are in the Jam already.")
    row = conn.execute("SELECT navidrome_user AS user FROM person WHERE id = ?", (invited,)).fetchone()
    if row is None or music_account_locked(conn, row["user"]):
        raise ApiError("not_found", "There is nobody with that id.")
    if jam.member(state, place.ident(invited)) is not None:
        raise ApiError("conflict", "They are in the Jam already.")
    if place.ident(invited) in state["removed"]:
        raise ApiError("conflict", "They were removed from this Jam.")
    conn.execute(
        "INSERT OR IGNORE INTO jam_invite (jam, person, inviter, state, created_at) VALUES (?,?,?,'open',?)",
        (jam_id, invited, person, now_ms()),
    )
    return invited, who["person_name"], told


def accept(
    conn: sqlite3.Connection, place: Place, jam_id: str, person: str, device: str, body: dict[str, Any]
) -> tuple[dict[str, Any], Told]:
    """The invited person comes in, without a code. Asking again once in is answered again (a lost answer)."""
    who = _device_row(conn, person, device)
    row = conn.execute("SELECT state FROM jam_invite WHERE jam = ? AND person = ?", (jam_id, person)).fetchone()
    if row is None or row["state"] == "declined" or (row["state"] == "accepted" and jam_of(conn, person) != jam_id):
        raise ApiError("not_found", NO_SUCH_INVITE)
    told = Told(actor=device)
    state = _enter(conn, place, jam_id, person, device, who, body, told, NO_SUCH_INVITE)
    conn.execute("UPDATE jam_invite SET state = 'accepted' WHERE jam = ? AND person = ?", (jam_id, person))
    return state, told


def decline(conn: sqlite3.Connection, jam_id: str, person: str, device: str) -> tuple[str, str] | None:
    """The invited person says no. Returns the inviter and the person's name the first time, for the inviter to be told; nothing after."""
    who = _device_row(conn, person, device)
    row = conn.execute("SELECT inviter, state FROM jam_invite WHERE jam = ? AND person = ?", (jam_id, person)).fetchone()
    if row is None:
        raise ApiError("not_found", NO_SUCH_INVITE)
    if row["state"] != "open":
        return None
    conn.execute("UPDATE jam_invite SET state = 'declined' WHERE jam = ? AND person = ?", (jam_id, person))
    return row["inviter"], who["person_name"]


def look(conn: sqlite3.Connection, place: Place, person: str, device: str) -> tuple[dict[str, Any] | None, bool]:
    """The Jam this person is in, read without writing. The second value: somebody in it may not be any more, so what to answer is only known
    after it has been opened in a transaction (`current`)."""
    _device_row(conn, person, device)
    jam_id = jam_of(conn, person)
    state = None if jam_id is None else _load(conn, jam_id)
    if state is None:
        return None, False
    if _reconciled(conn, place, state) != state:
        return None, True
    return (state if jam.member(state, place.ident(person)) is not None else None), False


def current(conn: sqlite3.Connection, place: Place, person: str, device: str) -> tuple[dict[str, Any] | None, Told]:
    """The same inside a transaction: whoever may not be in it any more is taken out first."""
    _device_row(conn, person, device)
    told = Told(actor=device)
    jam_id = jam_of(conn, person)
    if jam_id is None:
        return None, told
    state = _open(conn, place, jam_id, told)
    mine = jam.member(state, place.ident(person))
    return (None if mine is None or state["ended"] else state), told


def attach(
    conn: sqlite3.Connection, place: Place, jam_id: str, person: str, device: str, body: dict[str, Any]
) -> tuple[dict[str, Any], Told]:
    who = _device_row(conn, person, device)
    told = Told(actor=device)
    before = _mine(place, _open(conn, place, jam_id, told), person)
    done = jam.attach(before, place.ident(person), _device_said(place, device, who["device_name"], body), now_ms=now_ms())
    return _finish(conn, place, before, done, told), told


def change(
    conn: sqlite3.Connection, place: Place, jam_id: str, person: str, device: str, body: dict[str, Any]
) -> tuple[dict[str, Any], Told]:
    _device_row(conn, person, device)
    told = Told(actor=device)
    before = _mine(place, _open(conn, place, jam_id, told), person)
    done = jam.change_device(
        before,
        place.ident(person),
        place.ident(device),
        now_ms=now_ms(),
        plays=body.get("plays"),
        ready=body.get("ready"),
        can=body.get("can"),
    )
    return _finish(conn, place, before, done, told), told


def detach(
    conn: sqlite3.Connection, place: Place, jam_id: str, person: str, device: str, *, everywhere: bool = False
) -> tuple[dict[str, Any], Told]:
    """This device leaves; with [everywhere] the person leaves, on every device of theirs."""
    _device_row(conn, person, device)
    told = Told(actor=device)
    before = _mine(place, _open(conn, place, jam_id, told), person)
    if everywhere:
        done = jam.leave(before, place.ident(person), now_ms=now_ms())
    else:
        done = jam.detach(before, place.ident(person), place.ident(device), now_ms=now_ms())
    return _finish(conn, place, before, done, told), told


def _finish(conn: sqlite3.Connection, place: Place, before: dict[str, Any], done: jam.Outcome, told: Told) -> dict[str, Any]:
    if done.refused is not None:
        raise _refuse(done.refused)
    _save(conn, place, before, done.state, told, used=True)
    return done.state


def command(
    conn: sqlite3.Connection,
    place: Place,
    jam_id: str,
    person: str,
    device: str,
    body: dict[str, Any],
    connected: Callable[[str, str], bool] = lambda person, device: False,
) -> tuple[dict[str, Any], str | None, Told]:
    """One command. Returns the Jam as it is after it, a new code when one was asked for, and what to tell."""
    _device_row(conn, person, device)
    told = Told(actor=device)
    before = _mine(place, _open(conn, place, jam_id, told), person)
    operation, sent, base_rev = body.get("operationId"), body.get("command"), body.get("baseRev")
    if not isinstance(operation, str) or not _OPERATION_ID.match(operation) or not isinstance(sent, dict):
        raise ApiError("validation", "A command needs an operationId, the revision it was pressed on and the command.")
    try:
        digest = hashlib.sha256(json.dumps([sent, base_rev], sort_keys=True, allow_nan=False).encode()).hexdigest()
    except (TypeError, ValueError, RecursionError):
        raise _refuse("invalid") from None
    seen = conn.execute(
        "SELECT command_hash FROM jam_operation WHERE jam = ? AND device = ? AND operation_id = ?", (jam_id, device, operation)
    ).fetchone()
    if seen is not None:
        if seen["command_hash"] != digest:
            raise ApiError("validation", "That operationId was already used for another command.")
        return before, None, told
    asked = {key: value for key, value in sent.items() if key not in ("song", "ref") or sent.get("op") != "add"}
    if sent.get("op") == "add":
        asked["ref"], asked["song"] = _description_of(conn, place, sent.get("ref"))
    # Not _sounding_here: before the first song an empty Jam counts no speaker there, and this is exactly that moment.
    speakers = {d["id"] for d in jam.sounding(before) if d["server"] == place.server_id}
    elsewhere = any(d in speakers and d != device and p == person and connected(p, d) for p, d in attached_here(place, before))
    done = jam.apply(
        before,
        place.ident(person),
        place.ident(device),
        asked,
        base_rev=base_rev,  # type: ignore[arg-type]
        now_ms=now_ms(),
        speaker_elsewhere=elsewhere,
    )
    state = _finish(conn, place, before, done, told)
    already = set(jam.coming(before))
    told.coming = [ref for ref in jam.coming(state) if ref not in already]
    code = None
    if sent.get("op") == "newCode":
        code = new_code()
        conn.execute("UPDATE jam SET code_hash = ? WHERE id = ?", (code_hash(place.key, code), jam_id))
    if not state["ended"]:
        conn.execute(
            "INSERT INTO jam_operation (jam, device, operation_id, command_hash, rev) VALUES (?,?,?,?,?)",
            (jam_id, device, operation, digest, state["rev"]),
        )
        conn.execute(
            "DELETE FROM jam_operation WHERE jam = ? AND rowid <= "
            "(SELECT rowid FROM jam_operation WHERE jam = ? ORDER BY rowid DESC LIMIT 1 OFFSET ?)",
            (jam_id, jam_id, MAX_OPERATIONS),
        )
    return state, code, told
