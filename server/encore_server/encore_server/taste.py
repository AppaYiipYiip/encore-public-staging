"""One person's taste, counted from that person's own plays, likes, saved releases, follows and playlists (docs/20 section 1, REQ-REC-02, 03).

Nothing here learns or predicts, and **nothing another person does is read**: every query names the person. The weights are docs/20's. Each signal
counts twice, once with a half-life of 30 days (recent taste) and once with a half-life of a year (long-term taste); an artist's score is the sum.
"Not for me" on ONE song takes that song away and nothing else (REQ-REC-29: the artist's other songs stay), so it is no weight against the artist.
"""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass, field

from . import recs
from .rec_feedback import Hidden
from .textnorm import is_unknown_artist

DAY_MS = 86_400_000
RECENT_HALF_LIFE_DAYS = 30.0
LONG_HALF_LIFE_DAYS = 365.0

PLAY, SKIP, LIKE, SAVED_ALBUM, FOLLOW, PLAYLIST = 1.0, -1.0, 3.0, 2.0, 4.0, 2.0
#: A play counts when this much of the song was heard; of a song of unknown length, when [MIN_COUNTED_MS] was.
COUNTED_SHARE = 0.7
MIN_COUNTED_MS = 30_000
#: A short play is a dislike only when the song was OFFERED (its playback context says so): a person skipping around their own list means nothing.
SUGGESTED_CONTEXTS = ("recs:", "radio:")
#: Two plays this far apart are two sittings.
SESSION_GAP_MS = 30 * 60 * 1000


@dataclass
class Song:
    """A song the person has something to do with."""

    ref: str
    artists: list[str]
    title: str
    explicit: bool
    plays: int = 0
    last_played: int = 0
    liked_at: int = 0
    saved: bool = False

    @property
    def artist(self) -> str:
        return self.artists[0] if self.artists else ""


@dataclass
class Artist:
    key: str
    name: str
    recent: float = 0.0
    long: float = 0.0
    last_played: int = 0

    @property
    def score(self) -> float:
        return self.recent + self.long


@dataclass
class Taste:
    artists: dict[str, Artist] = field(default_factory=dict)
    songs: dict[str, Song] = field(default_factory=dict)
    #: every play the person has reported, and how many of them counted
    plays: int = 0
    counted: int = 0
    #: the positive weights before any fading: how much there is to go on at all
    signal: float = 0.0
    #: for each artist (folded name), the sittings they were heard in. Never counted pair by pair: a long history has millions of pairs
    sittings: dict[str, set[int]] = field(default_factory=dict)
    #: the folded names of the artists they follow
    followed: set[str] = field(default_factory=set)

    def together(self, one: str, other: str) -> int:
        """In how many sittings both were heard."""
        return len(self.sittings.get(one, set()) & self.sittings.get(other, set()))

    def top(self, limit: int) -> list[Artist]:
        liked = [a for a in self.artists.values() if a.score > 0]
        return sorted(liked, key=lambda a: (-a.score, a.key))[:limit]


class _Scorer:
    def __init__(self, taste: Taste, hidden: Hidden, now: int) -> None:
        self.taste, self.hidden, self.now = taste, hidden, now
        self.names: dict[str, Counter[str]] = {}

    def add(self, name: str, weight: float, at: int) -> str | None:
        """Gives the artist [weight] as of [at]; the artist's key, or None for nobody (unknown, or one the person said no to)."""
        key = recs.artist_fold(name)
        if not key or is_unknown_artist(name) or key in self.hidden.artists:
            return None
        artist = self.taste.artists.get(key)
        if artist is None:
            artist = self.taste.artists[key] = Artist(key, name)
        self.names.setdefault(key, Counter())[name] += 1
        age = max(0, self.now - at) / DAY_MS
        artist.recent += weight * 0.5 ** (age / RECENT_HALF_LIFE_DAYS)
        artist.long += weight * 0.5 ** (age / LONG_HALF_LIFE_DAYS)
        if weight > 0:
            self.taste.signal += weight
        return key

    def spell(self) -> None:
        for key, spellings in self.names.items():
            self.taste.artists[key].name = max(spellings.items(), key=lambda s: (s[1], s[0]))[0]


_SONG = "r.title AS title, r.artists AS artists, r.explicit AS explicit"


def _song(taste: Taste, row: sqlite3.Row) -> Song:
    song = taste.songs.get(row["ref"])
    if song is None:
        song = taste.songs[row["ref"]] = Song(
            row["ref"], [str(a) for a in json.loads(row["artists"])], row["title"], bool(row["explicit"])
        )
    return song


def profile(conn: sqlite3.Connection, person: str, now: int, hidden: Hidden) -> Taste:
    taste = Taste()
    score = _Scorer(taste, hidden, now)

    sitting = 0
    last = 0
    for row in conn.execute(
        f"SELECT p.ref AS ref, p.at AS at, p.ms_played AS ms, p.context AS context, r.duration_ms AS duration, {_SONG}"  # noqa: S608 - fixed text
        " FROM play_event p JOIN song_ref r ON r.id = p.ref WHERE p.person = ? ORDER BY p.at",
        (person,),
    ):
        taste.plays += 1
        song = _song(taste, row)
        duration, heard, at = row["duration"], row["ms"], row["at"]
        if heard >= (COUNTED_SHARE * duration if duration else MIN_COUNTED_MS):
            taste.counted += 1
            song.plays += 1
            song.last_played = max(song.last_played, at)
            key = score.add(song.artist, PLAY, at)
            if at - last > SESSION_GAP_MS:
                sitting += 1
            last = at
            if key:
                taste.sittings.setdefault(key, set()).add(sitting)
                taste.artists[key].last_played = max(taste.artists[key].last_played, at)
        elif heard < MIN_COUNTED_MS and str(row["context"] or "").startswith(SUGGESTED_CONTEXTS):
            score.add(song.artist, SKIP, at)

    for row in conn.execute(
        f"SELECT li.target AS ref, li.at AS at, {_SONG} FROM library_item li JOIN song_ref r ON r.id = li.target"  # noqa: S608 - fixed text
        " WHERE li.person = ? AND li.kind = 'like'",
        (person,),
    ):
        song = _song(taste, row)
        song.liked_at = row["at"]
        score.add(song.artist, LIKE, row["at"])

    albums: set[tuple[str, str]] = set()  # a saved release counts once for its artist, however many songs it has
    for row in conn.execute(
        f"SELECT s.album AS album, s.ref AS ref, li.at AS at, {_SONG} FROM saved_album_ref s"  # noqa: S608 - fixed text
        " JOIN library_item li ON li.person = s.person AND li.kind = 'saved_album' AND li.target = s.album"
        " JOIN song_ref r ON r.id = s.ref WHERE s.person = ?",
        (person,),
    ):
        song = _song(taste, row)
        song.saved = True
        once = (row["album"], recs.artist_fold(song.artist))
        if once not in albums:
            albums.add(once)
            score.add(song.artist, SAVED_ALBUM, row["at"])

    lists: set[tuple[str, str]] = set()  # once for each artist of each playlist: one long import must not drown what is played
    for row in conn.execute(
        f"SELECT pe.playlist AS playlist, pe.ref AS ref, pe.at AS at, {_SONG} FROM playlist_entry pe"  # noqa: S608 - fixed text
        " JOIN playlist pl ON pl.id = pe.playlist JOIN song_ref r ON r.id = pe.ref"
        # What the person added, in playlists that are still theirs: their own, or one they are in (N-56).
        " WHERE pe.added_by = ? AND pe.deleted_at IS NULL AND pl.deleted_at IS NULL AND (pl.owner = ? OR pl.id IN"
        " (SELECT playlist FROM playlist_member WHERE person = ? AND removed_at IS NULL)) ORDER BY pe.at DESC",
        (person, person, person),
    ):
        song = _song(taste, row)
        song.saved = True
        once = (row["playlist"], recs.artist_fold(song.artist))
        if once not in lists:
            lists.add(once)
            score.add(song.artist, PLAYLIST, row["at"])

    # A follow is kept by the music server's own artist id; the artist photos (migration 0035) hold the name that goes with it.
    for row in conn.execute(
        "SELECT a.name AS name, li.at AS at FROM library_item li JOIN artist_photo a ON a.artist_id = li.target"
        " WHERE li.person = ? AND li.kind = 'follow_artist'",
        (person,),
    ):
        key = score.add(row["name"], FOLLOW, row["at"])
        if key:
            taste.followed.add(key)

    score.spell()
    return taste
