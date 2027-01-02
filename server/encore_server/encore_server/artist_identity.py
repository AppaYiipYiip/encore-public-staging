"""Which catalogue artist a library artist is (P2-12 slice 3, N-14).

The phone used to answer this itself, on every visit, with two or three catalogue calls in a row. Now the server answers it once,
remembers it for the household (`artist_catalogue`), and every client asks one question.

The rule, by cost: (1) the catalogue has one artist of that name: that one; (2) several: the one, among the three best known, whose
releases match the most of the library's album titles; (3) none matches: the best known, marked a guess (`fans`), which a client
shows without its face; no artist of that name: remembered as none. Two namesakes that match equally well are not told apart: the
better known one is answered as a guess and nothing is remembered.

Only the artist's name goes to the catalogue; album titles are compared here. What the name and albums ARE comes from the music
server, by the artist's id, never from the phone: the answer is stored for everybody, so one phone's word must not decide it.
A catalogue that could not be asked, even about one namesake, decides and stores nothing.
"""

from __future__ import annotations

import hashlib
import logging
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .catalogue import Catalogue
from .db import Database
from .deezer import LookupUnavailable, NotInCatalogue
from .ids import now_ms
from .textnorm import artist_key, is_unknown_artist, title_key

log = logging.getLogger("encore_server.artist_identity")

_DAY_MS = 24 * 3600 * 1000
#: When an answer is looked at again. A guess soon; "no such artist" sooner, because a catalogue adds artists.
RECHECK_MS = {"only": 180 * _DAY_MS, "overlap": 180 * _DAY_MS, "fans": 30 * _DAY_MS, "none": 7 * _DAY_MS}
#: How many namesakes have their releases looked at.
NAMESAKES = 3


@dataclass(frozen=True)
class Identity:
    catalogue_id: str | None
    basis: str
    #: False: nothing told the namesakes apart just now (a tie). It is answered, never remembered.
    sure: bool = True


def _albums_hash(albums: list[str]) -> str:
    return hashlib.sha256("\n".join(sorted({title_key(a) for a in albums})).encode()).hexdigest()


def identify(catalogue: Catalogue, name: str, albums: list[str], *, charge: Callable[[], object] | None = None) -> Identity:
    """The rule of the module's text. [LookupUnavailable] when the catalogue could not be asked enough to decide."""
    if is_unknown_artist(name):
        return Identity(None, "none")
    want = artist_key(name)
    found = catalogue.search(name, ("artists",), 8, charge=charge)
    same = [a for a in found.get("artists", []) if artist_key(a["name"]) == want and a.get("albumCount") != 0]
    if not same:
        return Identity(None, "none")
    if len(same) == 1:
        return Identity(same[0]["id"], "only")
    same.sort(key=lambda a: a.get("fans") or 0, reverse=True)
    mine = {title_key(a) for a in albums}
    #: candidate -> how many of the library's album titles it released, in the order of how known they are
    counts: dict[str, int] = {}
    for candidate in same[:NAMESAKES] if mine else []:
        try:
            page = catalogue.artist_page(candidate["id"], ("releases",), charge=charge)
        except NotInCatalogue:
            continue
        if "releases" in page.get("unavailable", []):
            raise LookupUnavailable("the namesakes could not all be asked")
        counts[candidate["id"]] = len(mine & {title_key(r["title"]) for r in page.get("releases", [])})
    matched = max(counts.values(), default=0)
    if matched == 0:
        return Identity(same[0]["id"], "fans")
    leaders = [ident for ident, count in counts.items() if count == matched]
    if len(leaders) == 1:
        return Identity(leaders[0], "overlap")
    return Identity(leaders[0], "fans", sure=False)


class NoSuchArtist(Exception):
    """The music server has no artist with that id."""


class MusicServerAway(Exception):
    """The music server did not answer and nothing is remembered about this artist."""


def of_library_artist(
    db: Database,
    music_ask: Callable[[str, dict[str, str]], dict[str, Any] | None],
    catalogue: Catalogue,
    artist_id: str,
    *,
    hint: str = "",
    charge: Callable[[], object] | None = None,
    clock: Callable[[], int] = now_ms,
) -> Identity:
    """The remembered answer for the library artist [artist_id], deciding (again) when there is none or it is old.

    [music_ask] is `NavidromeClient.ask`. [hint] (the name the phone shows) is used only when the music server does not answer and
    nothing is remembered, and what it leads to is not stored."""
    with db.read() as conn:
        row = conn.execute("SELECT * FROM artist_catalogue WHERE artist_id = ?", (artist_id,)).fetchone()
    body = music_ask("getArtist", {"id": artist_id})
    if body is None:
        if row is not None:
            return Identity(row["catalogue_id"], row["basis"])
        if not hint:
            raise MusicServerAway
        return identify(catalogue, hint, [], charge=charge)
    artist = body.get("artist")
    if body.get("status") != "ok" or not isinstance(artist, dict) or not artist.get("name"):
        raise NoSuchArtist
    name = str(artist["name"])
    listed = artist.get("album")
    listed = listed if isinstance(listed, list) else [listed] if isinstance(listed, dict) else []
    albums = [str(a["name"]) for a in listed if isinstance(a, dict) and a.get("name")]
    held = _albums_hash(albums)
    now = clock()
    same_name = row is not None and row["name"] == name
    if same_name and now < row["recheck_at"] and (row["basis"] != "fans" or row["albums"] == held):
        return Identity(row["catalogue_id"], row["basis"])
    try:
        decided = identify(catalogue, name, albums, charge=charge)
    except LookupUnavailable:
        if same_name:
            return Identity(row["catalogue_id"], row["basis"])  # an old answer is better than none
        raise
    with db.tx() as conn:
        if not decided.sure:
            conn.execute("DELETE FROM artist_catalogue WHERE artist_id = ?", (artist_id,))  # an older answer no longer holds
            return decided
        conn.execute(
            "INSERT OR REPLACE INTO artist_catalogue (artist_id, name, catalogue_id, basis, albums, decided_at, recheck_at)"
            " VALUES (?,?,?,?,?,?,?)",
            (artist_id, name, decided.catalogue_id, decided.basis, held, now, now + RECHECK_MS[decided.basis]),
        )
    return decided
