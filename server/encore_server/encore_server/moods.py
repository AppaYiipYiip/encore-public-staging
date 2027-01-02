"""Mood playlists for Home (`shelves.py`, docs/17 `GET recs/home`).

The server names a mood from a song's genre, never from a guess about how the song sounds. Two sources, library first:

1. The genre tag already stored on the person's file (`song_file.meta.genre`, from the music server). No outside call.
2. When the suggestion pass already asked the catalogue for a favourite artist's releases, the album's `genre_id` (Deezer). That
   field is kept in the cache of a request the pass already makes; it is not a new outside call.

A genre that does not clearly belong to Calm, Energetic, Sad or Focus is left unclassified. A mood with too few classified songs is
not shown. How often a genre matches the mood a person would name is not measured on real listening: Calm and Energetic from extreme
genres (Classical, Metal) are more often right than Sad from Blues alone.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from collections.abc import Iterable, Sequence

from .textnorm import fold

#: Person-facing playlists, in the order Home draws them.
MOODS: tuple[tuple[str, str], ...] = (
    ("calm", "Calm"),
    ("energetic", "Energetic"),
    ("sad", "Sad"),
    ("focus", "Focus"),
)

#: Deezer genre numbers (`catalogue.GENRES`) that clearly belong to one mood. Pop, Rock-as-alternative, R&B and the regional
#: genres stay unclassified: they do not tell a mood.
_BY_CATALOGUE: dict[int, str] = {
    129: "calm",  # Jazz
    98: "focus",  # Classical
    466: "calm",  # Folk
    116: "energetic",  # Rap / Hip Hop
    113: "energetic",  # Dance
    106: "energetic",  # Electro
    464: "energetic",  # Metal
    152: "energetic",  # Rock
    153: "sad",  # Blues
}

#: File-tag words, folded. First matching mood in [_TAG_ORDER] wins when a tag names several.
_BY_TAG: dict[str, str] = {
    "jazz": "calm",
    "folk": "calm",
    "ambient": "calm",
    "acoustic": "calm",
    "chill": "calm",
    "lounge": "calm",
    "new age": "calm",
    "easy listening": "calm",
    "classical": "focus",
    "instrumental": "focus",
    "soundtrack": "focus",
    "piano": "focus",
    "study": "focus",
    "dance": "energetic",
    "electro": "energetic",
    "electronic": "energetic",
    "metal": "energetic",
    "rock": "energetic",
    "punk": "energetic",
    "hip hop": "energetic",
    "hip-hop": "energetic",
    "rap": "energetic",
    "techno": "energetic",
    "house": "energetic",
    "drum and bass": "energetic",
    "blues": "sad",
    "sad": "sad",
}

_TAG_ORDER = ("sad", "energetic", "focus", "calm")

#: An artist inherits a mood only when this many of their classified songs (or albums) agree, and at least two in three.
INHERIT_MIN = 3


def mood_of_catalogue(genre_id: int | None) -> str | None:
    return _BY_CATALOGUE.get(genre_id) if genre_id else None


def mood_of_tag(genre: str | None) -> str | None:
    """The mood of a file's genre tag, or `None` when the tag does not clearly name one."""
    if not genre or not genre.strip():
        return None
    folded = fold(genre)
    hits = {mood for word, mood in _BY_TAG.items() if word in folded}
    for mood in _TAG_ORDER:
        if mood in hits:
            return mood
    return None


def leading_mood(moods: Iterable[str | None], *, least: int = INHERIT_MIN) -> str | None:
    """The mood most of these agree on, or `None` when there is too little agreement to inherit."""
    counted = Counter(m for m in moods if m)
    total = sum(counted.values())
    if total < least:
        return None
    mood, n = counted.most_common(1)[0]
    if n * 3 < total * 2:
        return None
    return mood


def genres_of_refs(conn: sqlite3.Connection, ref_ids: Sequence[str]) -> dict[str, str]:
    """The genre tag of each of these songs that has one, from the preferred file."""
    found: dict[str, str] = {}
    ids = list(dict.fromkeys(ref_ids))
    for start in range(0, len(ids), 500):
        chunk = ids[start : start + 500]
        if not chunk:
            continue
        marks = ",".join("?" * len(chunk))
        rows = conn.execute(
            f"SELECT ref, meta FROM song_file WHERE ref IN ({marks}) AND meta IS NOT NULL"  # noqa: S608 - only marks are formatted in
            " ORDER BY preferred DESC, added_at DESC",
            tuple(chunk),
        )
        for row in rows:
            if row["ref"] in found:
                continue
            try:
                meta = json.loads(row["meta"])
            except (TypeError, ValueError):
                continue
            genre = meta.get("genre") if isinstance(meta, dict) else None
            if isinstance(genre, str) and genre.strip():
                found[row["ref"]] = genre.strip()
    return found
