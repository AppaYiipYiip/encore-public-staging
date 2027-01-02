"""Friends on this server (REQ-SOC-01, 02, 04, 06, 08, 11): a two-sided link, asked for and accepted, ended by either side.

**Nothing of a person is shown to anybody without their yes.** Nobody is in the list of people until they said others may find them
(`person.findable`), and what they listen to is shown only when they set it to friends (`person.show_listening`, "only me" until then) and the
playing device said it was not in private listening (`playback_state.shareable`). Asking somebody, and accepting, show the two names to each other.

**A side of a link is a text** (migration 0040): `pn_...` here, and later `peer:<server>:<person>` for another server. This module accepts only
people of this server; anything else is "nobody".

**A block cannot be detected.** The blocked person's request is stored and answered exactly like one nobody has answered yet; the blocker never
sees it and is not told.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any

from . import ai_artists, refs
from .errors import ApiError
from .ids import is_id, new_id, now_ms
from .music_names import music_user_key

#: The one answer for a person who cannot be asked: no such id, not findable, locked, removed, of another server.
NOBODY = "There is nobody with that id."
NO_REQUEST = "That request is not there any more."
#: The Host's switch "people of this server can find each other" (`host_setting`), on unless it says `off`.
DIRECTORY_KEY = "friends.directory"
#: A device that has said nothing for this long is not playing any more (docs/17: three heartbeats).
PLAYING_FRESH_MS = 45_000
#: Who may see what a person listens to. `server` (everyone here) is in the database for the profile page, which does not exist yet: setting it
#: would show nothing more than `friends`, so it is not accepted.
SHOW_LISTENING = ("me", "friends")


@dataclass(frozen=True)
class Done:
    """What an action changed: where the two now stand (`sent`, `friend`, `none`), whom to tell, and the id of the request."""

    state: str
    link: str | None = None
    #: Whether the other person's devices are to hear of it. False for anything a block hides.
    tell: bool = False


def notice_key(link: str) -> str:
    return f"friend:{link}"


def directory_on(conn: sqlite3.Connection) -> bool:
    row = conn.execute("SELECT value FROM host_setting WHERE key = ?", (DIRECTORY_KEY,)).fetchone()
    return row is None or row["value"] != "off"


def reachable(conn: sqlite3.Connection) -> dict[str, sqlite3.Row]:
    """The people friends can be made with: one row per music-server account (the one a sign-in uses), no locked account."""
    accounts: dict[str, list[sqlite3.Row]] = {}
    for row in conn.execute(
        "SELECT id, navidrome_user, display_name, role, locked, findable, show_listening, explicit_ok FROM person ORDER BY created_at, id"
    ):
        accounts.setdefault(music_user_key(str(row["navidrome_user"])), []).append(row)
    return {rows[0]["id"]: rows[0] for rows in accounts.values() if not any(r["locked"] for r in rows)}


def _blocked_by(conn: sqlite3.Connection, person: str) -> set[str]:
    return {r["blocked"] for r in conn.execute("SELECT blocked FROM person_block WHERE person = ?", (person,))}


def _pair(one: str, other: str) -> tuple[str, str]:
    return (one, other) if one < other else (other, one)


def _link(conn: sqlite3.Connection, one: str, other: str) -> sqlite3.Row | None:
    row: sqlite3.Row | None = conn.execute("SELECT * FROM friend_link WHERE a = ? AND b = ?", _pair(one, other)).fetchone()
    return row


def _state(row: sqlite3.Row | None, me: str) -> str:
    if row is None:
        return "none"
    if row["state"] == "friends":
        return "friend"
    return "sent" if row["asked_by"] == me else "incoming"


def _other(row: sqlite3.Row, me: str) -> str:
    return str(row["b"] if row["a"] == me else row["a"])


def _links(conn: sqlite3.Connection, me: str) -> dict[str, sqlite3.Row]:
    rows = conn.execute("SELECT * FROM friend_link WHERE a = ? OR b = ?", (me, me))
    return {_other(row, me): row for row in rows}


def _forget_notice(conn: sqlite3.Connection, row: sqlite3.Row) -> None:
    """A request that was answered or withdrawn leaves no "wants to be your friend" behind."""
    asked = _other(row, row["asked_by"])
    conn.execute("DELETE FROM notification WHERE person = ? AND dedupe = ?", (asked, notice_key(row["id"])))


# ------------------------------------------------------------------------------------------------ reading


def view(conn: sqlite3.Connection, me: str) -> dict[str, Any]:
    """Everything the Friends page shows: requests to me, friends (with what they play, when they let me see), requests of mine, my settings."""
    people = reachable(conn)
    blocked = _blocked_by(conn, me)
    mine = people.get(me)
    items: list[dict[str, Any]] = []
    for other, row in _links(conn, me).items():
        person = people.get(other)
        if person is None or other in blocked:
            continue
        item: dict[str, Any] = {"id": other, "name": person["display_name"], "server": None, "state": _state(row, me)}
        if item["state"] == "friend":
            item["since"] = row["since"]
            listening = _listening(conn, person, me, mine)
            if listening is not None:
                item["listening"] = listening
        items.append(item)
    order = {"incoming": 0, "friend": 1, "sent": 2}
    items.sort(key=lambda i: (order[i["state"]], i["name"].casefold(), i["id"]))
    own = conn.execute("SELECT findable, show_listening FROM person WHERE id = ?", (me,)).fetchone()
    return {
        "items": items,
        "findable": None if own["findable"] is None else bool(own["findable"]),
        "showListening": own["show_listening"],
        "directory": directory_on(conn),
    }


def _listening(
    conn: sqlite3.Connection, person: sqlite3.Row, viewer: str, viewer_row: sqlite3.Row | None
) -> dict[str, Any] | None:
    """What [person] plays now, or played last; nothing unless they let friends see it. "Now" comes from the playback state, and only when the
    playing device said it was not in private listening; "last" comes from the recorded plays, which private listening never makes."""
    if person["show_listening"] == "me":
        return None
    state = conn.execute(
        "SELECT ref, playing, shareable, updated_at FROM playback_state WHERE person = ?", (person["id"],)
    ).fetchone()
    now = now_ms()
    if (
        state is not None
        and state["shareable"]
        and state["playing"]
        and state["ref"]
        and now - state["updated_at"] < PLAYING_FRESH_MS
    ):
        ref, playing, at = state["ref"], True, state["updated_at"]
    else:
        last = conn.execute(
            "SELECT ref, at FROM play_event WHERE person = ? ORDER BY at DESC LIMIT 1", (person["id"],)
        ).fetchone()
        if last is None:
            return None
        ref, playing, at = last["ref"], False, last["at"]
    ref = refs.canonical(conn, ref)
    if not refs.ref_exists(conn, ref):
        return None
    song = refs.get_ref(conn, ref)
    # The viewer's own filters hold here as everywhere: no explicit song for who may not have one, and no AI music for who switched it off.
    if song["explicit"] and viewer_row is not None and not viewer_row["explicit_ok"]:
        return None
    ai_artists.annotate(conn, viewer, song)
    if "ai" in song and ai_artists.switched_off(conn, viewer):
        return None
    return {"song": song, "playing": playing, "at": at}


def directory(conn: sqlite3.Connection, me: str) -> list[dict[str, Any]]:
    """The people of this server who said they may be found, by name, and where I stand with each. Nothing else of them."""
    if not directory_on(conn):
        return []
    links, blocked = _links(conn, me), _blocked_by(conn, me)
    found = [
        {"id": ident, "name": person["display_name"], "state": _state(links.get(ident), me)}
        for ident, person in reachable(conn).items()
        if ident != me and person["findable"] == 1 and ident not in blocked
    ]
    found.sort(key=lambda i: (i["name"].casefold(), i["id"]))
    return found


def blocked_list(conn: sqlite3.Connection, me: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT p.id, p.display_name FROM person_block b JOIN person p ON p.id = b.blocked WHERE b.person = ? ORDER BY p.display_name",
        (me,),
    )
    return [{"id": r["id"], "name": r["display_name"]} for r in rows]


# ------------------------------------------------------------------------------------------------ the link


def _someone(conn: sqlite3.Connection, me: str, other: str) -> sqlite3.Row:
    """[other] as a person of this server who is not me."""
    if other == me:
        raise ApiError("validation", "That is you.")
    person = reachable(conn).get(other) if is_id(other, "pn") else None
    if person is None:
        raise ApiError("not_found", NOBODY)
    return person


def ask(conn: sqlite3.Connection, me: str, other: str) -> Done:
    """Asks [other] to be a friend. Safe to repeat. Two people who ask each other are friends."""
    person = _someone(conn, me, other)
    if other in _blocked_by(conn, me):
        raise ApiError("conflict", "You blocked them. Unblock them first.")
    row = _link(conn, me, other)
    if row is not None:
        if _state(row, me) == "incoming":
            return accept(conn, me, other)
        # Already asked, or already friends: the same answer again, and nobody is told twice.
        return Done(_state(row, me), row["id"])
    if person["findable"] != 1 or not directory_on(conn):
        raise ApiError("not_found", NOBODY)
    link = new_id("fr")
    a, b = _pair(me, other)
    conn.execute(
        "INSERT INTO friend_link (id, a, b, state, asked_by, created_at) VALUES (?,?,?,'asked',?,?)", (link, a, b, me, now_ms())
    )
    return Done("sent", link, tell=me not in _blocked_by(conn, other))


def accept(conn: sqlite3.Connection, me: str, other: str) -> Done:
    """Only the person who was asked accepts. Accepting again is answered again (a lost answer)."""
    _someone(conn, me, other)
    row = _link(conn, me, other)
    state = _state(row, me)
    if row is None or state == "sent" or other in _blocked_by(conn, me):
        raise ApiError("not_found", NO_REQUEST)
    if state == "friend":
        return Done("friend", row["id"])
    _forget_notice(conn, row)
    conn.execute("UPDATE friend_link SET state = 'friends', since = ? WHERE id = ?", (now_ms(), row["id"]))
    return Done("friend", row["id"], tell=True)


def end(conn: sqlite3.Connection, me: str, other: str) -> Done:
    """Removes a friend, withdraws my request or declines theirs: all one thing, ending the link. Safe to repeat."""
    row = _link(conn, me, other)
    # A request of somebody I blocked stays as it is, unseen: ending it would show them that something changed.
    if row is None or other in _blocked_by(conn, me):
        return Done("none")
    _forget_notice(conn, row)
    conn.execute("DELETE FROM friend_link WHERE id = ?", (row["id"],))
    return Done("none", row["id"], tell=True)


def _known(conn: sqlite3.Connection, me: str, other: str) -> sqlite3.Row:
    """A person I can have come across: in the list of people, or linked with me. Their name is not given away to a guessed id."""
    person = _someone(conn, me, other)
    if (
        not (person["findable"] == 1 and directory_on(conn))
        and _link(conn, me, other) is None
        and other not in _blocked_by(conn, me)
    ):
        raise ApiError("not_found", NOBODY)
    return person


def block(conn: sqlite3.Connection, me: str, other: str) -> Done:
    """Ends whatever is between us and keeps [other] out of my sight. Their screens show what removing would show."""
    _known(conn, me, other)
    done = end(conn, me, other)
    conn.execute("INSERT OR IGNORE INTO person_block (person, blocked, at) VALUES (?,?,?)", (me, other, now_ms()))
    return done


def unblock(conn: sqlite3.Connection, me: str, other: str) -> None:
    conn.execute("DELETE FROM person_block WHERE person = ? AND blocked = ?", (me, other))


def report(conn: sqlite3.Connection, me: str, other: str) -> tuple[list[str], str, str]:
    """Who is to hear of a report (the owners, never the reported person), and the two names, which is all they are told."""
    person = _known(conn, me, other)
    people = reachable(conn)
    owners = [ident for ident, row in people.items() if row["role"] == "owner" and ident not in (me, other)]
    if not owners:
        raise ApiError("conflict", "There is nobody else who runs this server to tell.")
    mine = conn.execute("SELECT display_name FROM person WHERE id = ?", (me,)).fetchone()["display_name"]
    return owners, mine, person["display_name"]


def set_own(conn: sqlite3.Connection, me: str, findable: bool | None, show_listening: str | None) -> None:
    if findable is not None:
        conn.execute("UPDATE person SET findable = ? WHERE id = ?", (1 if findable else 0, me))
    if show_listening is not None:
        conn.execute("UPDATE person SET show_listening = ? WHERE id = ?", (show_listening, me))


def friends_of(conn: sqlite3.Connection, me: str) -> set[str]:
    return {other for other, row in _links(conn, me).items() if row["state"] == "friends"}


def linked_to(conn: sqlite3.Connection, me: str) -> set[str]:
    return set(_links(conn, me))
