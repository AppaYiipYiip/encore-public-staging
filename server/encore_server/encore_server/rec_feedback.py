"""What a person said no to (docs/17 `recs/feedback`, REQ-REC-16, 27, 28): a song, an artist that is not for them, or an artist they block.

One person's "no" changes nothing for anybody else. It is applied when suggestions are READ (radio, shelves, pool), so it counts at once and an undo
brings back what was there. It is kept by name (see the migration): a catalogue song has no ref.

**An artist matches a song when the artist is one of the song's credits, as a whole name** (folded: case, accents, a leading "the"). Every name of
a song's list of artists is a credit. A combined credit held as ONE name is not taken apart: "Vale & Harbor" is not blocked by blocking "Vale",
because too many band names have an "&" or a comma in them.

**"No AI music"** (ai_artists.py) is the same filter: while a person has it on, the artists reported as AI are hidden from them too, by their
catalogue NUMBER (never by name), and so are the held songs known to be theirs.

**A song whose artist is not known** ("Unknown Artist") has no name to be kept by (every such "Track 01" would be the same song), so that one is
kept by its ref, and follows it through a merge.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any

from . import ai_artists, recs, refs
from .errors import ApiError
from .ids import new_id, now_ms
from .textnorm import is_unknown_artist

KINDS = ("song", "artist", "block")
#: More than anybody means; a client in a loop must not fill the database.
MAX_ENTRIES = 5000


@dataclass(frozen=True)
class Hidden:
    """One person's "no", ready to be asked about songs."""

    artists: set[str] = field(default_factory=set)
    songs: set[str] = field(default_factory=set)
    #: song ids, for songs whose artist is not known
    refs: set[str] = field(default_factory=set)
    #: catalogue artist numbers reported as AI, while the person has "No AI music" on (their held songs are then in [refs])
    ai: set[str] = field(default_factory=set)

    def by_ai(self, ids: Iterable[str]) -> bool:
        return not self.ai.isdisjoint(ids)

    def track(self, track: dict[str, Any]) -> bool:
        """The same question of a song in the catalogue's shape, whose credits have numbers and which may name others on it (`credits`)."""
        return (
            self.song([a["name"] for a in track["artists"]], track["title"])
            or any(self.artist(name) for name in track.get("credits", ()))
            or self.by_ai([*(str(a["id"]) for a in track["artists"]), *track.get("creditIds", ())])
        )

    def artist(self, name: str) -> bool:
        return recs.artist_fold(name) in self.artists

    def song(self, artists: Sequence[str], title: str, ref: str | None = None) -> bool:
        """Is the song with these credits (the lead first), this title and, where the server has it, this [ref] one the person does not want
        suggested?"""
        if ref in self.refs or any(self.artist(name) for name in artists):
            return True
        return recs.song_key(artists[0] if artists else "", title) in self.songs


def hidden_for(conn: sqlite3.Connection, person: str, *, ai: bool = True) -> Hidden:
    """The keys are made NOW from the stored names, never read from the `key` column (which only keeps an entry from being made twice): the way names
    are folded changes between versions (`keyrepair`), and a block must not stop matching because of that."""
    hidden = Hidden()
    by_ref: list[str] = []
    for row in conn.execute("SELECT kind, artist, title, ref FROM rec_hidden WHERE person = ?", (person,)):
        if row["ref"] is not None:
            by_ref.append(row["ref"])
        elif row["kind"] == "song":
            hidden.songs.add(recs.song_key(row["artist"], row["title"] or ""))
        else:
            hidden.artists.add(recs.artist_fold(row["artist"]))
    hidden.refs.update(refs.canonical_many(conn, by_ref).values())
    if ai and ai_artists.switched_off(conn, person):
        hidden.ai.update(ai_artists.marked(conn, person))
        hidden.refs.update(ai_artists.refs_of(conn, hidden.ai))
    return hidden


def _entry(row: sqlite3.Row) -> dict[str, Any]:
    return {"id": row["id"], "kind": row["kind"], "artist": row["artist"], "title": row["title"], "at": row["at"]}


def entries(conn: sqlite3.Connection, person: str) -> list[dict[str, Any]]:
    rows = conn.execute("SELECT * FROM rec_hidden WHERE person = ? ORDER BY at DESC, id DESC", (person,)).fetchall()
    return [_entry(row) for row in rows]


def _named(value: object, what: str) -> str:
    text = " ".join(value.split()) if isinstance(value, str) else ""
    if not 0 < len(text) <= 300:
        raise ApiError("validation", f"Say which {what} you mean.")
    return text


def add(conn: sqlite3.Connection, person: str, body: dict[str, Any]) -> dict[str, Any]:
    """`{kind, ref}` or `{kind, artist, title?}`. Saying it twice is saying it once: the first entry comes back."""
    kind = body.get("kind")
    if not isinstance(kind, str) or kind not in KINDS:
        raise ApiError("validation", "kind is song, artist or block.")
    artist: object = body.get("artist")
    title: object = body.get("title")
    ref = body.get("ref")
    song: dict[str, Any] | None = None
    if ref is not None:
        if not isinstance(ref, str) or not 1 <= len(ref) <= 64:
            raise ApiError("validation", "The song must be a song ref.")
        song = refs.get_ref(conn, ref)
        # an artist named with the ref wins: a song has several, and the person may mean the second
        artist = artist or (song["artists"][0] if song["artists"] else "")
        title = song["title"]
    name = _named(artist, "artist")
    only_ref: str | None = None
    if is_unknown_artist(name):
        if kind != "song":
            raise ApiError("validation", "This song's artist is not known, so it cannot be hidden by artist.")
        if song is None:
            raise ApiError("validation", "This song's artist is not known, so say which song with its ref.")
        only_ref = str(song["id"])
    if kind == "song":
        heading: str | None = _named(title, "song")
        key = f"ref:{only_ref}" if only_ref else recs.song_key(name, heading or "")
    else:
        heading, key = None, recs.artist_fold(name)
    found = conn.execute("SELECT * FROM rec_hidden WHERE person = ? AND kind = ? AND key = ?", (person, kind, key)).fetchone()
    if found is not None:
        return _entry(found)
    count = conn.execute("SELECT COUNT(*) AS n FROM rec_hidden WHERE person = ?", (person,)).fetchone()["n"]
    if count >= MAX_ENTRIES:
        raise ApiError("validation", "That list is full. Take something off it first.")
    ident = new_id("rh")
    conn.execute(
        "INSERT INTO rec_hidden (id, person, kind, key, artist, title, ref, at) VALUES (?,?,?,?,?,?,?,?)",
        (ident, person, kind, key, name, heading, only_ref, now_ms()),
    )
    return _entry(conn.execute("SELECT * FROM rec_hidden WHERE id = ?", (ident,)).fetchone())


def remove(conn: sqlite3.Connection, person: str, ident: str) -> None:
    """Undo. Somebody else's entry, or one that is gone, is left alone and the answer is the same: it is not on the person's list."""
    conn.execute("DELETE FROM rec_hidden WHERE id = ? AND person = ?", (ident, person))
