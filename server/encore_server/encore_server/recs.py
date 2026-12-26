"""Song radio: a song, then songs like it, page after page (docs/20 section 7, docs/17 `GET recs/radio`; the first slice of P4-01).

**The source** is the catalogue's own radio of an artist (Deezer), asked by this server only (ADR-R38), through the one gate and its cache
(`catalogue.py`): two requests for the first page of a song, at most three for a later one, nothing for a page asked again the same day.

**What a page holds:** the catalogue's songs, mixed with songs this server already has by the same artists (only the ones the person may see:
`library.visible_to`), each song once, at most [PER_ARTIST] of one artist and never two of them in a row while another artist waits. A song the
server has comes as its ref; a catalogue song comes in the catalogue's shape and **no ref is made for it here** (B-126): the app resolves it only when
it is about to be queued. Nothing is asked of YouTube here. What the person said no to, or blocks, is left out (`rec_feedback.py`).
"""

from __future__ import annotations

import random
import sqlite3
from typing import TYPE_CHECKING, Any

from . import library, refs
from .errors import ApiError
from .textnorm import artist_key, artist_parts, is_unknown_artist, title_key, version_signature

if TYPE_CHECKING:
    from .rec_feedback import Hidden

#: The most songs of one artist on a page (the seed's own artist included).
PER_ARTIST = 3
#: A song the server has takes every third place while there are any.
OWNED_EVERY = 3


def artist_fold(name: str) -> str:
    """A name as two artist names are compared here: the shared fold, without a leading "the"."""
    key = artist_key(name)
    return key[4:] if key.startswith("the ") else key


def song_key(artist: str, title: str) -> str:
    """What makes two rows one song on a radio: the lead artist, the title and which version it is."""
    return f"{artist_fold(artist)}|{title_key(title)}|{' '.join(sorted(version_signature(title)))}"


def seed_artists(ref: dict[str, Any]) -> list[str]:
    """The names a ref's artist may be known under, the likeliest first: the lead credit as written, then its first name alone ("A & B" is "A")."""
    lead = str(ref["artists"][0]) if ref.get("artists") else ""
    if not lead or is_unknown_artist(lead):
        return []
    names = [lead, *artist_parts(lead)[:1]]
    return list(dict.fromkeys(n.strip() for n in names if n.strip()))


def same_artist(names: list[str], other: str) -> bool:
    wanted = {artist_fold(n) for n in names}
    return artist_fold(other) in wanted


def owned_by(conn: sqlite3.Connection, person: str, names: list[str]) -> list[dict[str, Any]]:
    """The songs this server has a file of whose lead artist is one of [names] and that [person] may see, in no particular order."""
    found: dict[str, dict[str, Any]] = {}
    for key in dict.fromkeys(artist_key(n) for n in names):
        if not key:
            continue
        # `norm_key` is `artist|title|version`: everything from "artist|" up to "artist}" ("}" is the character after "|") is that artist's.
        rows = conn.execute(
            "SELECT r.id FROM song_ref r WHERE r.norm_key >= ? AND r.norm_key < ? AND EXISTS (SELECT 1 FROM song_file f WHERE f.ref = r.id)",
            (f"{key}|", f"{key}}}"),
        ).fetchall()
        for row in rows:
            if row["id"] not in found and library.visible_to(conn, person, row["id"]):
                found[row["id"]] = refs.get_ref(conn, row["id"])
    return list(found.values())


def explicit_ok(conn: sqlite3.Connection, person: str) -> bool:
    row = conn.execute("SELECT explicit_ok FROM person WHERE id = ?", (person,)).fetchone()
    return row is not None and bool(row["explicit_ok"])


def known_explicit(conn: sqlite3.Connection, description: dict[str, Any]) -> bool:
    """Is the ref the app would get for this description marked explicit (a clean listing resolves to the server's explicit copy)?"""
    try:
        row = refs.find(conn, refs.parse_item(description))
    except ApiError:
        return False  # not a song the app could resolve either
    return row is not None and bool(row["explicit"])


def _without_explicit(
    conn: sqlite3.Connection, owned: list[dict[str, Any]], catalogue_songs: list[dict[str, Any]]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Both lists without the explicit songs. A song either side calls explicit is left out of both: the server's unmarked copy of a song the
    catalogue lists as explicit is that song, and a clean listing of a song whose copy here is explicit would play that copy."""

    def of_ref(ref: dict[str, Any]) -> str:
        return song_key(str(ref["artists"][0]) if ref["artists"] else "", ref["title"])

    def of_song(song: dict[str, Any]) -> str:
        return song_key(song["artists"][0]["name"] if song["artists"] else "", song["title"])

    banned = {of_ref(r) for r in owned if r["explicit"]} | {of_song(c) for c in catalogue_songs if c["explicit"]}
    return (
        [r for r in owned if not r["explicit"] and of_ref(r) not in banned],
        [
            c
            for c in catalogue_songs
            if not c["explicit"] and of_song(c) not in banned and not known_explicit(conn, c["description"])
        ],
    )


def page(
    conn: sqlite3.Connection,
    person: str,
    seed: dict[str, Any],
    catalogue_songs: list[dict[str, Any]],
    *,
    first: bool,
    hidden: Hidden | None = None,
    rng: random.Random | None = None,
) -> list[dict[str, Any]]:
    """The items of one page: `{"ref": ...}` (the server has it) or `{"track": ...}` (the catalogue's shape, with the `explicit` flag taken
    off again)."""
    names = seed_artists(seed)
    on_page = [c["artists"][0]["name"] for c in catalogue_songs if c["artists"]]
    owned = owned_by(conn, person, [*(names if first else []), *on_page])
    if not explicit_ok(conn, person):
        owned, catalogue_songs = _without_explicit(conn, owned, catalogue_songs)
    if hidden is not None:  # what the person said no to, and what they block (rec_feedback.py)
        owned = [r for r in owned if not hidden.song(r["artists"], r["title"], r["id"])]
        catalogue_songs = [c for c in catalogue_songs if not hidden.song([a["name"] for a in c["artists"]], c["title"])]
    catalogue_songs = [{k: v for k, v in c.items() if k != "explicit"} for c in catalogue_songs]
    (rng or random.Random()).shuffle(owned)

    seen = {song_key(str(seed["artists"][0]), seed["title"])}
    count: dict[str, int] = {}

    def take(artist: str, title: str) -> bool:
        key = song_key(artist, title)
        who = artist_fold(artist)
        if key in seen or count.get(who, 0) >= PER_ARTIST:
            return False
        seen.add(key)
        count[who] = count.get(who, 0) + 1
        return True

    mine: list[tuple[str, dict[str, Any]]] = []
    for ref in owned:
        artist = str(ref["artists"][0]) if ref["artists"] else ""
        # A third of the page at most is what the server has, so that the radio stays a radio and not the person's own library.
        if len(mine) >= max(3, len(catalogue_songs) // OWNED_EVERY):
            break
        if ref["id"] != seed["id"] and take(artist, ref["title"]):
            mine.append((artist, {"ref": ref}))
    theirs = [(c["artists"][0]["name"], c) for c in catalogue_songs if c["artists"] and take(c["artists"][0]["name"], c["title"])]
    # A song the server already knows it cannot get (N-13) is not offered.
    verdicts = refs.unavailable_for(conn, [c["description"] for _, c in theirs]) if theirs else []
    fresh = [(artist, {"track": c}) for (artist, c), verdict in zip(theirs, verdicts, strict=True) if verdict is None]

    mixed: list[tuple[str, dict[str, Any]]] = []
    while mine or fresh:
        source = mine if mine and (len(mixed) % OWNED_EVERY == OWNED_EVERY - 1 or not fresh) else fresh
        mixed.append(source.pop(0))
    return spread(mixed, after=str(seed["artists"][0]) if first else "")


def spread(songs: list[tuple[str, dict[str, Any]]], *, after: str) -> list[dict[str, Any]]:
    """The same songs, in the same order as far as possible, without the same artist twice in a row while another artist is waiting."""
    waiting = list(songs)
    out: list[dict[str, Any]] = []
    last = artist_fold(after)
    while waiting:
        index = next((i for i, (artist, _) in enumerate(waiting) if artist_fold(artist) != last), 0)
        artist, item = waiting.pop(index)
        last = artist_fold(artist)
        out.append(item)
    return out
