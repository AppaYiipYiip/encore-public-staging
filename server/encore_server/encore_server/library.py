"""A person's library: likes, playlists, plays and the change feed (docs/17 sections 3 and 5, docs/18).

Every operation is meaningful on its own and idempotent, so two devices' offline edits merge: adds from both survive, a removed entry
stays removed, a move of a removed entry is dropped, renames are last-writer-wins by arrival. The change log says *what was touched*;
`changes()` reads the current state of those things, so a client that misses an event or asks twice still ends up right.
"""

from __future__ import annotations

import sqlite3
import unicodedata
from typing import Any

from . import refs
from .errors import ApiError
from .ids import is_id, new_id, now_ms
from .music_names import person_of_music_user

#: Positions are fractional; below this gap between neighbours the playlist is renumbered.
_MIN_GAP = 1e-6

MAX_PLAYLIST_NAME = 200
#: The most a playlist's comment (its one-line description) keeps: the server refuses a longer one instead of cutting it, because it is
#: the page's field and the person can see and shorten it (the page names the same limit, docs/17).
MAX_PLAYLIST_COMMENT = 300
MAX_ENTRIES_PER_CALL = 500
CHANGES_PAGE = 500

#: The largest number SQLite holds in an INTEGER column. A cursor past it can only mean "nothing newer", so it is held there: a
#: thirty-digit cursor (or a negative one that long) was an OverflowError, a 500, from a request that only reads.
MAX_CURSOR = 2**63 - 1


def cursor_number(value: str) -> int:
    """A cursor a phone sends back as a number the database can compare: held to its range; what is not a number is the client's mistake."""
    try:
        return min(max(int(value), 0), MAX_CURSOR)
    except ValueError:
        raise ApiError("validation", "The cursor is a number, as the server gave it.") from None


# ----------------------------------------------------------------------------------------------- people

#: The most a person's display name keeps: the invitation, the profile edit and the music server's own name are all cut here (B-53).
MAX_PERSON_NAME = 60

#: What a name never keeps, besides every control character (`Cc`): the bidi overrides and isolates, which can make one name read as
#: another in a list. The directional MARKS (RLM, LRM, ALM) stay: real right-to-left names use them.
_DROPPED_IN_NAME = frozenset("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069")


def storable(text: str) -> bool:
    """Whether the database can keep [text]. An app's string is UTF-16, and a cut at a length can leave half a character (a lone
    surrogate): JSON carries it, no encoding does, so it would fail the write itself."""
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def person_name(value: object, fallback: str) -> str:
    """A person's display name, cleaned the one way: runs of space become one, on one line, with no control character, at most
    [MAX_PERSON_NAME] characters; [fallback] when nothing that shows is left. The same rule for a name typed at setup, chosen by an
    invited person, edited in the profile, or held by the music server."""
    text = " ".join(value.split()) if isinstance(value, str) else ""
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Cc" and ch not in _DROPPED_IN_NAME and storable(ch))
    shown = text.strip()[:MAX_PERSON_NAME]
    # A name is something that shows: a zero-width space, a byte-order mark or a lone combining mark renders blank in a list.
    if not any(unicodedata.category(ch)[0] in "LNPS" for ch in shown):
        return fallback
    return shown


def ensure_person(
    conn: sqlite3.Connection, navidrome_user: str, *, admin: bool = False, display_name: object = None
) -> sqlite3.Row:
    """The person for a music-server user: made the first time they are seen, with [display_name] (what the music server holds for
    the account) or their login when there is none. The caller asks the music server OUTSIDE this transaction (B-18). The first person
    on a server, or a music-server administrator, is the owner.

    A person is found the way the music server finds the account ([person_of_music_user]): another case of the same name is the same
    person, and a second row is never made for it."""
    row = person_of_music_user(conn, navidrome_user)
    if row is not None:
        return row
    first = conn.execute("SELECT 1 FROM person LIMIT 1").fetchone() is None
    person_id = new_id("pn")
    conn.execute(
        "INSERT INTO person (id, navidrome_user, display_name, role, created_at) VALUES (?,?,?,?,?)",
        (person_id, navidrome_user, person_name(display_name, navidrome_user), "owner" if first or admin else "member", now_ms()),
    )
    return conn.execute("SELECT * FROM person WHERE id = ?", (person_id,)).fetchone()  # type: ignore[no-any-return]


def _touch(conn: sqlite3.Connection, person: str, kind: str, target: str, parent: str | None = None) -> int:
    """Logs that [target] was touched. An `entry` is logged with its playlist ([parent]): once the entry is purged (`tombstone_purge`) the feed can only say
    `{id, playlist, deleted: true}` if the log remembers the playlist, and a phone skips an entry that names none. A writer that forgets it is refused."""
    if kind == "entry" and not parent:
        raise ValueError("an entry is logged with its playlist")
    cursor = conn.execute(
        "INSERT INTO change_log (person, kind, target, parent, at) VALUES (?,?,?,?,?)", (person, kind, target, parent, now_ms())
    )
    return int(cursor.lastrowid or 0)


def latest_cursor(conn: sqlite3.Connection, person: str) -> int:
    row = conn.execute("SELECT COALESCE(MAX(seq), 0) AS seq FROM change_log WHERE person = ?", (person,)).fetchone()
    return int(row["seq"])


# ----------------------------------------------------------------------------------------------- who a playlist is for

OWNER = "owner"
EDITOR = "editor"


def members(conn: sqlite3.Connection, playlist_id: str) -> list[str]:
    """The people the maker let in and who are still in (N-56), the first to join first. The maker is not one of them."""
    return [
        str(row["person"])
        for row in conn.execute(
            "SELECT person FROM playlist_member WHERE playlist = ? AND removed_at IS NULL ORDER BY joined_at, person",
            (playlist_id,),
        )
    ]


def audience(conn: sqlite3.Connection, playlist_id: str) -> list[str]:
    """Everybody whose library holds this playlist: its maker, then its members. Nobody when there is no such playlist."""
    row = conn.execute("SELECT owner FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    return [] if row is None else [str(row["owner"]), *members(conn, playlist_id)]


def role_of(conn: sqlite3.Connection, person: str, playlist: sqlite3.Row) -> str | None:
    """`owner` (the maker), `editor` (let in by the maker) or `None`: for [person] the playlist does not exist. The server's own owner has
    no say in anybody's playlist (docs/21): only who made it and who the maker let in."""
    if playlist["owner"] == person:
        return OWNER
    found = conn.execute(
        "SELECT 1 FROM playlist_member WHERE playlist = ? AND person = ? AND removed_at IS NULL", (playlist["id"], person)
    ).fetchone()
    return EDITOR if found is not None else None


def _tell(conn: sqlite3.Connection, playlist_id: str, kind: str, target: str) -> None:
    """Logs that [target] (the playlist, or one of its entries) was touched, for everybody who has the playlist."""
    for person in audience(conn, playlist_id):
        _touch(conn, person, kind, target, playlist_id if kind == "entry" else None)


def touch_ref_holders(conn: sqlite3.Connection, ref_id: str) -> dict[str, int]:
    """The song's file changed (kept, replaced, linked): everybody who has it liked or in a playlist is told it changed, so their
    apps learn the song can now be played from the server's copy. Returns each such person's new cursor."""
    touched: dict[str, int] = {}
    for row in conn.execute("SELECT person FROM library_item WHERE kind = 'like' AND target = ?", (ref_id,)).fetchall():
        touched[row["person"]] = _touch(conn, row["person"], "like", ref_id)
    for row in conn.execute(
        "SELECT e.id AS entry, e.playlist AS playlist FROM playlist_entry e JOIN playlist p ON p.id = e.playlist"
        " WHERE e.ref = ? AND e.deleted_at IS NULL AND p.deleted_at IS NULL",
        (ref_id,),
    ).fetchall():
        for person in audience(conn, row["playlist"]):
            touched[person] = _touch(conn, person, "entry", row["entry"], row["playlist"])
    return touched


# ----------------------------------------------------------------------------------------------- likes and the other sets


def set_item(conn: sqlite3.Connection, person: str, kind: str, target: str, *, at: object = None) -> bool:
    """Adds to a person's set (like, saved album, followed artist). `True` when it was not there before.

    [at] is when the person did it, when that is earlier than now (a phone bringing over the likes it already had keeps their order, so Liked
    Songs reads the way it did); anything else is now."""
    if kind == "like":
        target = refs.canonical(conn, target)  # a song merged into another (N-11): the like is the survivor's
        if not refs.ref_exists(conn, target):
            raise ApiError("not_found", "That song is not known to this server.")
    now = now_ms()
    when = at if isinstance(at, int) and not isinstance(at, bool) and 0 < at <= now else now
    cursor = conn.execute(
        "INSERT OR IGNORE INTO library_item (person, kind, target, at) VALUES (?,?,?,?)", (person, kind, target, when)
    )
    if cursor.rowcount:
        _touch(conn, person, kind, target)
        return True
    return False


def add_album_refs(conn: sqlite3.Connection, person: str, album: str, ref_ids: list[str]) -> None:
    """The songs of a saved release, remembered with the save: the phone's Download screen counts how many of them the server has ready."""
    conn.executemany(
        "INSERT OR IGNORE INTO saved_album_ref (person, album, ref) VALUES (?,?,?)",
        [(person, album, ref_id) for ref_id in ref_ids],
    )


def clear_item(conn: sqlite3.Connection, person: str, kind: str, target: str) -> bool:
    if kind == "like":
        target = refs.canonical(conn, target)  # the like of a merged song was moved to the survivor: this is how it is taken away
    if kind == "saved_album":
        conn.execute("DELETE FROM saved_album_ref WHERE person = ? AND album = ?", (person, target))
    cursor = conn.execute("DELETE FROM library_item WHERE person = ? AND kind = ? AND target = ?", (person, kind, target))
    if cursor.rowcount:
        _touch(conn, person, kind, target)
        return True
    return False


# ----------------------------------------------------------------------------------------------- playlists


def _clean_name(name: object) -> str:
    text = " ".join(name.split()) if isinstance(name, str) else ""
    if not text:
        raise ApiError("validation", "A playlist needs a name.")
    if not storable(text):
        raise ApiError("validation", "That name has half a character in it. Type it again.")
    return text[:MAX_PLAYLIST_NAME]


def _clean_comment(comment: object) -> str | None:
    """A playlist's comment as the server keeps it: one line (runs of space folded), trimmed, at most [MAX_PLAYLIST_COMMENT]
    characters, or None when nothing is left. Not text, too long, or text the database cannot keep, is the client's mistake, said
    in one sentence. Unlike a name it is never cut silently: the page shows the same limit and the person can shorten it."""
    refused = f"A playlist's comment is text, at most {MAX_PLAYLIST_COMMENT} characters."
    if comment is None:
        return None
    if not isinstance(comment, str):
        raise ApiError("validation", refused)
    text = " ".join(comment.split())
    if len(text) > MAX_PLAYLIST_COMMENT:
        raise ApiError("validation", refused)
    if not storable(text):
        raise ApiError("validation", refused)
    return text or None


def _open_playlist(conn: sqlite3.Connection, person: str, playlist_id: str) -> sqlite3.Row:
    """A live playlist [person] may read and change the songs of: its maker's, or one the maker let them into."""
    row = conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    if row is None or row["deleted_at"] is not None or role_of(conn, person, row) is None:
        raise ApiError("not_found", "That playlist does not exist (any more).")
    return row  # type: ignore[no-any-return]


def _own_playlist(conn: sqlite3.Connection, person: str, playlist_id: str) -> sqlite3.Row:
    """A live playlist [person] made: its name, description, picture, people and its deletion are theirs alone. A member is told so; anybody
    else is told there is no such playlist."""
    row = _open_playlist(conn, person, playlist_id)
    if row["owner"] != person:
        raise ApiError("forbidden", "Only the person who made this playlist can do that.")
    return row


def create_playlist(
    conn: sqlite3.Connection, person: str, playlist_id: str, name: object, cover: object = None, comment: object = None
) -> sqlite3.Row:
    """Makes a playlist with the id the client chose (so a create that was retried is one playlist). [comment] is its description."""
    if not is_id(playlist_id, "pl"):
        raise ApiError("validation", "A playlist id looks like pl_ followed by 26 characters.")
    existing = conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    if existing is not None:
        if existing["owner"] != person:
            raise ApiError("conflict", "That playlist id is taken.")
        return existing  # type: ignore[no-any-return]
    now = now_ms()
    conn.execute(
        "INSERT INTO playlist (id, owner, name, cover, comment, created_at, updated_at) VALUES (?,?,?,?,?,?,?)",
        (playlist_id, person, _clean_name(name), cover if isinstance(cover, str) else None, _clean_comment(comment), now, now),
    )
    _touch(conn, person, "playlist", playlist_id)
    return conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()  # type: ignore[no-any-return]


def patch_playlist(conn: sqlite3.Connection, person: str, playlist_id: str, body: dict[str, Any]) -> sqlite3.Row:
    """Changes the fields the body names and keeps the others: an app that sends only `name` loses nothing (docs/17)."""
    row = _own_playlist(conn, person, playlist_id)
    name = _clean_name(body["name"]) if "name" in body else row["name"]
    cover = body["cover"] if "cover" in body and (body["cover"] is None or isinstance(body["cover"], str)) else row["cover"]
    comment = _clean_comment(body["comment"]) if "comment" in body else row["comment"]
    conn.execute(
        "UPDATE playlist SET name = ?, cover = ?, comment = ?, updated_at = ? WHERE id = ?",
        (name, cover, comment, now_ms(), playlist_id),
    )
    _tell(conn, playlist_id, "playlist", playlist_id)
    return conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()  # type: ignore[no-any-return]


def delete_playlist(conn: sqlite3.Connection, person: str, playlist_id: str) -> bool:
    row = conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    if row is None or row["deleted_at"] is not None:
        return False  # deleting what is not there is a success: the answer is the same either way
    if row["owner"] != person:
        # A member who deletes it takes it out of their OWN library: they leave. (An app from before N-56 only knows "delete"; answering
        # a success that changed nothing would leave its screen saying something else than the server.)
        return remove_member(conn, person, playlist_id, person)
    conn.execute("UPDATE playlist SET deleted_at = ?, updated_at = ? WHERE id = ?", (now_ms(), now_ms(), playlist_id))
    conn.execute("DELETE FROM playlist_invite WHERE playlist = ?", (playlist_id,))
    for member in members(conn, playlist_id):
        _release_asks(conn, playlist_id, member)
    _tell(conn, playlist_id, "playlist", playlist_id)
    return True


def remove_member(conn: sqlite3.Connection, person: str, playlist_id: str, who: str) -> bool:
    """[person] takes [who] out of the playlist: the maker anybody, a member only themself (they leave). The songs [who] added stay. Being
    taken out also ends every invitation link of the playlist, or the link they joined with would let them back in. `True` when [who] was in."""
    row = conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    if who == person:
        if row is None or role_of(conn, person, row) != EDITOR:
            return False  # not in it (any more): the answer is the same either way
    else:
        row = _own_playlist(conn, person, playlist_id)
    changed = conn.execute(
        "UPDATE playlist_member SET removed_at = ? WHERE playlist = ? AND person = ? AND removed_at IS NULL",
        (now_ms(), playlist_id, who),
    ).rowcount
    if not changed:
        return False
    if who != person:
        conn.execute("DELETE FROM playlist_invite WHERE playlist = ?", (playlist_id,))
    _release_asks(conn, playlist_id, who)
    _count_shared(conn, playlist_id)
    _touch(conn, who, "playlist", playlist_id)  # answered to them as gone (`changes`)
    _tell(conn, playlist_id, "playlist", playlist_id)
    return True


def _release_asks(conn: sqlite3.Connection, playlist_id: str, member: str) -> None:
    """Lets go of what [member] asked the server to work on among this playlist's songs (an add, a download of it, a play).

    A person is told of the files of songs they asked for ([_VISIBLE]), so a request must not outlive their place in the playlist. The work
    itself stays queued, as nobody's (`scheduler._pick` gives that a turn of its own): the songs are still wanted. Songs taken out of the
    playlist earlier count too."""
    conn.execute(
        "DELETE FROM work_item_person WHERE person = ? AND item IN (SELECT w.id FROM work_item w JOIN playlist_entry e ON e.ref = w.ref"
        " WHERE e.playlist = ?)",
        (member, playlist_id),
    )


def release_asks_of_purged(conn: sqlite3.Connection, entry_ids: list[str]) -> None:
    """Called before removed entries are deleted for good (`tombstone_purge`): after that nothing says which songs a playlist ever held,
    so what its members, and those who were, asked for among them is let go here ([_release_asks])."""
    for entry_id in entry_ids:
        conn.execute(
            "DELETE FROM work_item_person WHERE person IN (SELECT m.person FROM playlist_entry e JOIN playlist_member m"
            " ON m.playlist = e.playlist WHERE e.id = :entry) AND item IN (SELECT w.id FROM work_item w JOIN playlist_entry e"
            " ON e.ref = w.ref WHERE e.id = :entry)",
            {"entry": entry_id},
        )


def _count_shared(conn: sqlite3.Connection, playlist_id: str) -> None:
    """`collaborative` says whether anybody besides the maker is in the playlist."""
    conn.execute(
        "UPDATE playlist SET updated_at = ?, collaborative ="
        " EXISTS (SELECT 1 FROM playlist_member m WHERE m.playlist = playlist.id AND m.removed_at IS NULL) WHERE id = ?",
        (now_ms(), playlist_id),
    )


def add_member(conn: sqlite3.Connection, playlist_id: str, person: str) -> bool:
    """Puts [person] into the playlist and tells everybody. `False` when they are in it already (its maker always is). The caller has checked
    that they were invited."""
    row = conn.execute("SELECT * FROM playlist WHERE id = ?", (playlist_id,)).fetchone()
    if row is None or role_of(conn, person, row) is not None:
        return False
    first = not members(conn, playlist_id)
    conn.execute(
        "INSERT INTO playlist_member (playlist, person, joined_at) VALUES (?,?,?)"
        " ON CONFLICT (playlist, person) DO UPDATE SET joined_at = excluded.joined_at, removed_at = NULL",
        (playlist_id, person, now_ms()),
    )
    _count_shared(conn, playlist_id)
    # The playlist first, then its songs: the feed comes in pages, and a phone drops a song of a playlist it does not know yet.
    _tell(conn, playlist_id, "playlist", playlist_id)
    # Every entry, for the person who joins; for the others too when this makes the playlist shared, so that their phones learn who added
    # each song. A person who was in before is also told the entries of that time, so that a removal they missed reaches them.
    before = {
        str(row["target"])
        for row in conn.execute(
            "SELECT DISTINCT target FROM change_log WHERE person = ? AND kind = 'entry' AND parent = ?", (person, playlist_id)
        )
    }
    told = audience(conn, playlist_id) if first else [person]
    for entry in _entries(conn, playlist_id):
        before.discard(entry["id"])
        for who in told:
            _touch(conn, who, "entry", entry["id"], playlist_id)
    for old in sorted(before):
        _touch(conn, person, "entry", old, playlist_id)
    return True


def _entries(conn: sqlite3.Connection, playlist_id: str) -> list[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT * FROM playlist_entry WHERE playlist = ? AND deleted_at IS NULL ORDER BY position, id", (playlist_id,)
        )
    )


def _renumber(conn: sqlite3.Connection, playlist_id: str) -> None:
    for index, row in enumerate(_entries(conn, playlist_id), start=1):
        conn.execute("UPDATE playlist_entry SET position = ? WHERE id = ?", (float(index), row["id"]))


def add_entries(
    conn: sqlite3.Connection, person: str, playlist_id: str, items: list[dict[str, str]], *, after: str | None = None
) -> list[str]:
    """Adds songs ([items]: `{ref, id?}`; the client's own `pe_` ids make a retry harmless) at the end, or after the entry [after].
    Returns the ids of the entries that were added now."""
    _open_playlist(conn, person, playlist_id)
    if not items or len(items) > MAX_ENTRIES_PER_CALL:
        raise ApiError("validation", f"Add between 1 and {MAX_ENTRIES_PER_CALL} songs at a time.")
    # Songs merged into another (N-11) are added as the survivor.
    canon = refs.canonical_many(conn, [str(item.get("ref", "")) for item in items])
    items = [{**item, "ref": canon[str(item.get("ref", ""))]} for item in items]
    for item in items:
        if not refs.ref_exists(conn, item.get("ref", "")):
            raise ApiError("not_found", "A song in that list is not known to this server.", details={"ref": item.get("ref")})
        if "id" in item and not is_id(item["id"], "pe"):
            raise ApiError("validation", "An entry id looks like pe_ followed by 26 characters.")

    current = _entries(conn, playlist_id)
    if after is not None:
        anchor = next((i for i, row in enumerate(current) if row["id"] == after), None)
        if anchor is None:
            after = None  # the entry it was to follow is gone (removed elsewhere): the end is the next best place
    if after is None:
        low = current[-1]["position"] if current else 0.0
        high = None
    else:
        index = next(i for i, row in enumerate(current) if row["id"] == after)
        low = current[index]["position"]
        high = current[index + 1]["position"] if index + 1 < len(current) else None

    added: list[str] = []
    fresh = [
        item for item in items if not conn.execute("SELECT 1 FROM playlist_entry WHERE id = ?", (item.get("id", ""),)).fetchone()
    ]
    count = len(fresh)
    if count and high is not None and (high - low) / (count + 1) < _MIN_GAP:
        _renumber(conn, playlist_id)
        return add_entries(conn, person, playlist_id, items, after=after)
    now = now_ms()
    for offset, item in enumerate(fresh, start=1):
        entry_id = item.get("id") or new_id("pe")
        position = low + offset * ((high - low) / (count + 1)) if high is not None else low + offset
        conn.execute(
            "INSERT INTO playlist_entry (id, playlist, position, ref, added_by, at) VALUES (?,?,?,?,?,?)",
            (entry_id, playlist_id, position, item["ref"], person, now),
        )
        _tell(conn, playlist_id, "entry", entry_id)
        added.append(entry_id)
    if added:
        conn.execute("UPDATE playlist SET updated_at = ? WHERE id = ?", (now, playlist_id))
        _tell(conn, playlist_id, "playlist", playlist_id)
    return added


def remove_entries(conn: sqlite3.Connection, person: str, playlist_id: str, entry_ids: list[str]) -> list[str]:
    _open_playlist(conn, person, playlist_id)
    removed: list[str] = []
    for entry_id in entry_ids:
        cursor = conn.execute(
            "UPDATE playlist_entry SET deleted_at = ? WHERE id = ? AND playlist = ? AND deleted_at IS NULL",
            (now_ms(), entry_id, playlist_id),
        )
        if cursor.rowcount:
            _tell(conn, playlist_id, "entry", entry_id)
            removed.append(entry_id)
    if removed:
        conn.execute("UPDATE playlist SET updated_at = ? WHERE id = ?", (now_ms(), playlist_id))
        _tell(conn, playlist_id, "playlist", playlist_id)
    return removed


def reorder(conn: sqlite3.Connection, person: str, playlist_id: str, entry_ids: list[str]) -> None:
    """Puts the listed entries in this order, in the places they occupy now: an entry another device added meanwhile, or one that
    is not listed, stays where it is, and an entry that was removed elsewhere is simply left out."""
    _open_playlist(conn, person, playlist_id)
    live = {row["id"]: row for row in _entries(conn, playlist_id)}
    wanted = [entry_id for entry_id in entry_ids if entry_id in live]
    slots = sorted(live[entry_id]["position"] for entry_id in wanted)
    for entry_id, position in zip(wanted, slots, strict=True):
        if live[entry_id]["position"] != position:
            conn.execute("UPDATE playlist_entry SET position = ? WHERE id = ?", (position, entry_id))
            _tell(conn, playlist_id, "entry", entry_id)
        else:
            # The asking phone has shown its own order meanwhile: it is told where every entry it named is, moved or not.
            _touch(conn, person, "entry", entry_id, playlist_id)


def _names(conn: sqlite3.Connection, people: set[str]) -> dict[str, str]:
    """The display name of each of [people]. A person who never chose one has their sign-in name as display name (`ensure_person`)."""
    found: dict[str, str] = {}
    for person in people:
        row = conn.execute("SELECT display_name FROM person WHERE id = ?", (person,)).fetchone()
        if row is not None:
            found[person] = str(row["display_name"])
    return found


def forget_in_playlists(conn: sqlite3.Connection, person: str) -> None:
    """Called before [person]'s account is removed, in that transaction (N-56).

    A song they added to somebody else's playlist is that playlist's: it stays, and counts as its maker's from now on. Their places as a member go.
    The members of THEIR playlists lose those with the account: they are told here, and once the rows are gone the feed answers them as gone."""
    for row in conn.execute("SELECT id FROM playlist WHERE owner = ?", (person,)).fetchall():
        for member in members(conn, row["id"]):
            _touch(conn, member, "playlist", row["id"])
    joined = [
        row["playlist"] for row in conn.execute("SELECT playlist FROM playlist_member WHERE person = ?", (person,)).fetchall()
    ]
    theirs = conn.execute(
        "SELECT e.id AS entry, e.playlist AS playlist, p.owner AS owner FROM playlist_entry e JOIN playlist p ON p.id = e.playlist"
        " WHERE e.added_by = ? AND p.owner <> ?",
        (person, person),
    ).fetchall()
    conn.execute("DELETE FROM playlist_member WHERE person = ?", (person,))
    for row in theirs:
        conn.execute("UPDATE playlist_entry SET added_by = ? WHERE id = ?", (row["owner"], row["entry"]))
        _tell(conn, row["playlist"], "entry", row["entry"])
    for playlist_id in joined:
        _count_shared(conn, playlist_id)
        _tell(conn, playlist_id, "playlist", playlist_id)


def playlist_json(conn: sqlite3.Connection, row: sqlite3.Row, viewer: str, *, with_entries: bool = False) -> dict[str, Any]:
    """The playlist as [viewer] (its maker or a member) sees it: `role` is theirs; `people` is the maker and the members of a shared one."""
    mine = row["owner"] == viewer
    others = members(conn, row["id"]) if row["deleted_at"] is None else []
    names = _names(conn, {row["owner"], *others})
    out: dict[str, Any] = {
        "id": row["id"],
        "name": row["name"],
        "cover": row["cover"],
        "comment": row["comment"],
        "collaborative": bool(others),
        # The maker's own playlist in their music server, for their phone alone (`finishMove`).
        "sourceId": row["source_id"] if mine else None,
        "role": OWNER if mine else EDITOR,
        "ownerName": names.get(row["owner"], ""),
        "people": [
            {"id": person, "name": names.get(person, ""), "role": OWNER if person == row["owner"] else EDITOR}
            for person in ([row["owner"], *others] if others else [])
        ],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
        "deleted": row["deleted_at"] is not None,
    }
    if with_entries:
        entries = _entries(conn, row["id"])
        added = _names(conn, {e["added_by"] for e in entries})
        out["entries"] = [entry_json(e, added) for e in entries]
    return out


def entry_json(row: sqlite3.Row, names: dict[str, str]) -> dict[str, Any]:
    return {
        "addedBy": {"id": row["added_by"], "name": names.get(row["added_by"], "")},
        "id": row["id"],
        "playlist": row["playlist"],
        "ref": row["ref"],
        "position": row["position"],
        "addedAt": row["at"],
        "deleted": row["deleted_at"] is not None,
    }


def list_playlists(conn: sqlite3.Connection, person: str) -> list[dict[str, Any]]:
    """The person's own playlists and the ones they were let into."""
    rows = conn.execute(
        "SELECT * FROM playlist WHERE deleted_at IS NULL AND (owner = :person OR id IN"
        " (SELECT playlist FROM playlist_member WHERE person = :person AND removed_at IS NULL)) ORDER BY created_at",
        {"person": person},
    ).fetchall()
    return [playlist_json(conn, row, person) for row in rows]


def get_playlist(conn: sqlite3.Connection, person: str, playlist_id: str) -> dict[str, Any]:
    return playlist_json(conn, _open_playlist(conn, person, playlist_id), person, with_entries=True)


# ----------------------------------------------------------------------------------------------- plays


def record_play(
    conn: sqlite3.Connection,
    person: str,
    *,
    play_id: object,
    ref: str,
    at: object,
    ms_played: object,
    device: str | None,
    context: object,
) -> bool:
    """One listening, for history, "recently played", Year in Music and recommendations. A retried report (the same id) is one play."""
    if not isinstance(play_id, str) or not play_id or len(play_id) > 64:
        raise ApiError("validation", "A play needs an id of its own.")
    ref = refs.canonical(conn, ref)  # a play reported with the id of a song merged into another is the survivor's (N-11)
    if not refs.ref_exists(conn, ref):
        raise ApiError("not_found", "That song is not known to this server.")
    played = (
        ms_played
        if isinstance(ms_played, int) and not isinstance(ms_played, bool) and 0 <= ms_played <= 48 * 3600 * 1000
        else None
    )
    if played is None:
        raise ApiError("validation", "How long it was played is missing.")
    stamp = at if isinstance(at, int) and not isinstance(at, bool) and at > 0 else now_ms()
    cursor = conn.execute(
        "INSERT OR IGNORE INTO play_event (id, person, ref, at, ms_played, device, context) VALUES (?,?,?,?,?,?,?)",
        (play_id, person, ref, stamp, played, device, context if isinstance(context, str) else None),
    )
    return bool(cursor.rowcount)


#: A play shorter than this is a skip, not a listen: it does not count towards keeping a song nobody saved.
MIN_COUNTED_PLAY_MS = 30_000

#: The most plays one page of [my_plays] holds (the lists of docs/17 section 1: `?limit=` up to 500).
MAX_PLAYS_PAGE = 500


def _play_cursor(value: str | None) -> tuple[int, str] | None:
    """`<at>:<id>` as [my_plays] made it; nothing for the first page. A cursor that is anything else is the client's mistake, said as such."""
    if value is None or value == "":
        return None
    at_text, _, play_id = value.partition(":")
    try:
        at = min(int(at_text), MAX_CURSOR)
    except ValueError:
        raise ApiError("validation", "The cursor is the one the server gave, unchanged.") from None
    if not play_id or at < 0:
        raise ApiError("validation", "The cursor is the one the server gave, unchanged.")
    return at, play_id


def my_plays(conn: sqlite3.Connection, person: str, *, limit: int, cursor: str | None) -> dict[str, Any]:
    """The person's own plays, newest first (`GET me/plays`, P3-34 slice 0): what the phone reported to `POST plays` and nothing else, the song as the survivor of a
    merge (refmerge rewrites `play_event.ref`). The page is cut at `(at, id)`, not at `at` alone, because plays of one millisecond happen (a queue played offline and
    reported together) and a cut at `at` would skip or repeat them; the index `play_event_person (person, at)` carries the walk."""
    size = min(max(limit, 1), MAX_PLAYS_PAGE)
    after = _play_cursor(cursor)
    where = "person = ?"
    args: list[object] = [person]
    if after is not None:
        where += " AND (at < ? OR (at = ? AND id < ?))"
        args += [after[0], after[0], after[1]]
    rows = conn.execute(
        f"SELECT id, ref, at, ms_played, context FROM play_event WHERE {where} ORDER BY at DESC, id DESC LIMIT ?",  # noqa: S608 - only fixed text is formatted in
        (*args, size + 1),
    ).fetchall()
    more = len(rows) > size
    page = rows[:size]
    return {
        "items": [
            {"id": r["id"], "ref": r["ref"], "at": r["at"], "msPlayed": r["ms_played"], "context": r["context"]} for r in page
        ],
        "nextCursor": f"{page[-1]['at']}:{page[-1]['id']}" if more else None,
    }


def played_on_days(conn: sqlite3.Connection, ref_id: str) -> int:
    """On how many different days (UTC) the song was really listened to, by anybody: the rule that keeps a song after the second one."""
    row = conn.execute(
        "SELECT COUNT(DISTINCT date(at / 1000, 'unixepoch')) AS days FROM play_event WHERE ref = ? AND ms_played >= ?",
        (ref_id, MIN_COUNTED_PLAY_MS),
    ).fetchone()
    return int(row["days"])


# ----------------------------------------------------------------------------------------------- the server's files


FILES_PAGE = 500

#: What makes a file change the person's to see (the privacy matrix of docs/21 section 2: another member's library, likes and what they play
#: are private - "the Host cannot see what I play either", US-41). The household's own library files are no person's save, and a song the
#: person's own like, saved release (`saved_album_ref`: a save's target is the ALBUM's id, never a song's), playlist, import, active keep,
#: playing song or queue names is theirs. Somebody else's playlist (N-56) counts only while the person is in it and the song is; who
#: added a song never says who may hear of it. A song only ANOTHER person's save made is not told to them: the files stay shared (D-2) and the
#: song still plays from search, but its save is not announced. A ref with no file at all is told to everybody: "this song's file is gone"
#: says nothing about anybody, and a phone that is not told keeps a row that looks playable. `play_event` is left out on purpose: nothing
#: indexes its ref, and one person's plays can be hundreds of thousands of rows to read for every song.
_VISIBLE = """
    NOT EXISTS (SELECT 1 FROM song_file f WHERE f.ref = :ref)
    OR EXISTS (SELECT 1 FROM song_file f WHERE f.ref = :ref AND f.source = 'library')
    OR EXISTS (SELECT 1 FROM library_item li WHERE li.person = :person AND li.kind = 'like' AND li.target = :ref)
    OR EXISTS (SELECT 1 FROM saved_album_ref s WHERE s.person = :person AND s.ref = :ref)
    OR EXISTS (SELECT 1 FROM playlist_entry pe JOIN playlist pl ON pl.id = pe.playlist WHERE pe.ref = :ref AND pl.owner = :person)
    OR EXISTS (SELECT 1 FROM playlist_member pm JOIN playlist pl ON pl.id = pm.playlist JOIN playlist_entry pe ON pe.playlist = pm.playlist
        WHERE pm.person = :person AND pm.removed_at IS NULL AND pl.deleted_at IS NULL AND pe.deleted_at IS NULL AND pe.ref = :ref)
    OR EXISTS (SELECT 1 FROM import_entry ie JOIN import im ON im.id = ie.import WHERE ie.ref = :ref AND im.person = :person)
    OR EXISTS (SELECT 1 FROM work_item wi JOIN work_item_person wp ON wp.item = wi.id WHERE wi.ref = :ref AND wp.person = :person)
    OR EXISTS (SELECT 1 FROM playback_state ps WHERE ps.person = :person AND (ps.ref = :ref OR instr(ps.queue, :ref) > 0))
"""


def visible_to(conn: sqlite3.Connection, person: str, ref_id: str) -> bool:
    """Is this file change the person's to see (see [_VISIBLE])? A read that changes nothing."""
    return conn.execute(f"SELECT 1 WHERE {_VISIBLE}", {"person": person, "ref": ref_id}).fetchone() is not None


def files_since(
    conn: sqlite3.Connection,
    person: str,
    since: int,
    limit: int = FILES_PAGE,
    merges_since: int | None = None,
    gone_since: int | None = None,
) -> dict[str, Any]:
    """The songs whose file changed after cursor [since], as they are now (`file` is null when the server no longer has one). This is the
    app's browse index of what the server keeps: one first pass, then only what changed. **What is told to [person] is theirs to know**
    ([_VISIBLE]): another member's private save is read (the cursor moves past it, so the page is honest) but not sent, and that phone's own
    rows are never removed by this feed - the song is still reachable from search and from the person's own change feed, which carries a like's
    or an entry's ref with its file.

    `merges` is the other half of the same answer: the songs that were merged into another (N-11), after cursor [merges_since] of their own (the
    `seq` of `ref_merge`: not [since], which counts changes of files, whose rows the merge moves). Each is `{from, into, seq}`: the id that no longer
    exists and the one that took its place. A phone folds its own copy of `from` into `into`. It pages like the songs do (`mergesMore`). An app that
    does not send [merges_since] (one that predates merges) is sent none.

    `gone` is the third half of the same answer (N-27 slice 2c): the refs the server RETIRED (`ref_janitor`, table `ref_gone`), after cursor [gone_since]
    of their own: `[{id, seq}]`, paged like the others (`goneMore`). A phone drops its row for such an id when nothing of the person's points at it. This
    feed skips a ref that no longer exists, so it could never say so by itself. An app that does not send [gone_since] (one that predates it) is sent an
    empty list and the cursor "0": nothing for it to act on."""
    rows = conn.execute(
        "SELECT ref, MAX(seq) AS seq FROM file_log WHERE seq > ? GROUP BY ref ORDER BY seq LIMIT ?", (since, limit)
    ).fetchall()
    cursor = rows[-1]["seq"] if rows else since
    more = len(rows) == limit and conn.execute("SELECT 1 FROM file_log WHERE seq > ?", (cursor,)).fetchone() is not None
    told = [row["ref"] for row in rows if visible_to(conn, person, row["ref"])]
    merges, merges_cursor, merges_more = merges_after(conn, merges_since, limit) if merges_since is not None else ([], 0, False)
    gone, gone_cursor, gone_more = gone_after(conn, gone_since, limit) if gone_since is not None else ([], 0, False)
    return {
        "refs": [refs.get_ref(conn, ref) for ref in told if refs.ref_exists(conn, ref)],
        "cursor": str(cursor),
        "more": more,
        "merges": merges,
        "mergesCursor": str(merges_cursor),
        "mergesMore": merges_more,
        "gone": gone,
        "goneCursor": str(gone_cursor),
        "goneMore": gone_more,
    }


def gone_after(conn: sqlite3.Connection, since: int, limit: int) -> tuple[list[dict[str, Any]], int, bool]:
    """The refs retired after cursor [since], oldest first: `(the list, the cursor to ask from next, whether there are more)`. The table is tiny and never
    purged (one row per retired ref), so a phone that updates months later still gets all of it."""
    rows = conn.execute("SELECT seq, ref_id FROM ref_gone WHERE seq > ? ORDER BY seq LIMIT ?", (since, limit)).fetchall()
    cursor = int(rows[-1]["seq"]) if rows else since
    more = len(rows) == limit and conn.execute("SELECT 1 FROM ref_gone WHERE seq > ?", (cursor,)).fetchone() is not None
    return [{"id": r["ref_id"], "seq": r["seq"]} for r in rows], cursor, more


def merges_after(conn: sqlite3.Connection, since: int, limit: int) -> tuple[list[dict[str, Any]], int, bool]:
    """The merges after cursor [since], oldest first: `(the list, the cursor to ask from next, whether there are more)`. The table is tiny (one row
    per song ever merged), so a phone that updates months later still gets all of it."""
    rows = conn.execute(
        "SELECT seq, old_id, into_id FROM ref_merge WHERE seq > ? ORDER BY seq LIMIT ?", (since, limit)
    ).fetchall()
    cursor = int(rows[-1]["seq"]) if rows else since
    more = len(rows) == limit and conn.execute("SELECT 1 FROM ref_merge WHERE seq > ?", (cursor,)).fetchone() is not None
    return [{"from": r["old_id"], "into": r["into_id"], "seq": r["seq"]} for r in rows], cursor, more


# ----------------------------------------------------------------------------------------------- the change feed


def changes(conn: sqlite3.Connection, person: str, since: int) -> dict[str, Any]:
    """Everything that changed for [person] after cursor [since], as the state it is in now (docs/17: `library/changes`)."""
    rows = list(
        conn.execute(
            "SELECT seq, kind, target, parent FROM change_log WHERE person = ? AND seq > ? ORDER BY seq LIMIT ?",
            (person, since, CHANGES_PAGE),
        )
    )
    cursor = rows[-1]["seq"] if rows else since
    more = (
        len(rows) == CHANGES_PAGE
        and conn.execute("SELECT 1 FROM change_log WHERE person = ? AND seq > ?", (person, cursor)).fetchone() is not None
    )

    touched: dict[str, set[str]] = {}
    playlist_of_entry: dict[str, str] = {}
    for row in rows:
        touched.setdefault(row["kind"], set()).add(row["target"])
        if row["kind"] == "entry" and row["parent"]:
            playlist_of_entry[row["target"]] = row["parent"]

    likes: list[dict[str, Any]] = []
    for target in sorted(touched.get("like", ())):
        item = conn.execute(
            "SELECT at FROM library_item WHERE person = ? AND kind = 'like' AND target = ?", (person, target)
        ).fetchone()
        likes.append({"ref": target, "at": item["at"] if item else None, "removed": item is None})
    albums = [_set_state(conn, person, "saved_album", t) for t in sorted(touched.get("saved_album", ()))]
    follows = [_set_state(conn, person, "follow_artist", t) for t in sorted(touched.get("follow_artist", ()))]

    # A thing the log names is answered with the state it is in now. One that is [person]'s, or that they are a member of, is answered as it is (a
    # deleted one with `deleted: true`: its row is its tombstone). A playlist they were taken out of (or left) is answered as gone, with its id and
    # nothing else. Any other row that exists but is somebody else's is NOT answered: the phone must never be told a live shared playlist was deleted.
    # Only when NO row with that id exists at all, whoever owns it, is it told deleted: a purged entry (`tombstone_purge`) or a removed account's. `change_log` is never pruned, which is what makes this answer reach a phone that
    # was away for any time: if it ever is, a phone whose cursor is older than the oldest row needs a way to know (docs/18 "change_log").
    playlists: list[dict[str, Any]] = []
    for target in sorted(touched.get("playlist", ())):
        row = conn.execute("SELECT * FROM playlist WHERE id = ?", (target,)).fetchone()
        if row is None:
            playlists.append({"id": target, "deleted": True})
        elif role_of(conn, person, row) is not None:
            playlists.append(playlist_json(conn, row, person))
        elif conn.execute(
            "SELECT 1 FROM playlist_member WHERE playlist = ? AND person = ? AND removed_at IS NOT NULL", (target, person)
        ).fetchone():
            playlists.append({"id": target, "deleted": True})
    entries: list[dict[str, Any]] = []
    names: dict[str, str] = {}
    for target in sorted(touched.get("entry", ())):
        row = conn.execute(
            "SELECT e.* FROM playlist_entry e JOIN playlist p ON p.id = e.playlist WHERE e.id = :id AND (p.owner = :person OR EXISTS"
            " (SELECT 1 FROM playlist_member m WHERE m.playlist = p.id AND m.person = :person AND m.removed_at IS NULL))",
            {"id": target, "person": person},
        ).fetchone()
        if row is not None:
            if row["added_by"] not in names:
                names.update(_names(conn, {row["added_by"]}))
            entries.append(entry_json(row, names))
        elif conn.execute("SELECT 1 FROM playlist_entry WHERE id = ?", (target,)).fetchone() is None:
            gone: dict[str, Any] = {"id": target}
            if target in playlist_of_entry:
                gone["playlist"] = playlist_of_entry[target]  # the phone skips an entry that names no playlist
            entries.append({**gone, "deleted": True})

    wanted = {like["ref"] for like in likes if not like["removed"]} | {e["ref"] for e in entries if not e["deleted"]}
    ref_list = [refs.get_ref(conn, ref_id) for ref_id in sorted(wanted) if refs.ref_exists(conn, ref_id)]
    return {
        "refs": ref_list,
        "likes": likes,
        "savedAlbums": albums,
        "follows": follows,
        "playlists": playlists,
        "entries": entries,
        "cursor": str(cursor),
        "more": more,
    }


def _set_state(conn: sqlite3.Connection, person: str, kind: str, target: str) -> dict[str, Any]:
    item = conn.execute(
        "SELECT at FROM library_item WHERE person = ? AND kind = ? AND target = ?", (person, kind, target)
    ).fetchone()
    return {"id": target, "at": item["at"] if item else None, "removed": item is None}
