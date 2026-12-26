"""The shelves of "Made for you" (docs/17 `GET recs/home`, docs/20 sections 2 and 3, REQ-REC-04 to 08; P4-01).

Ported from the old recommendations service (`server/legacy/encore-recs`: Made for you, Because you play, deeper cuts, new releases, the
smart-shuffle pool), with the catalogue this server already asks (Deezer) in place of its three public services, and with what it lacked: mixes,
rediscovery from the person's own past, and suggestions from the library alone when the catalogue is off.

**Two halves.** [build] makes one person's shelves and is run by the server's own pass (`rec_worker.py`), never while somebody waits. What it stores
is song ids and catalogue songs. [view] turns that into the answer at the moment it is asked, and applies there everything that may have changed
since: what the person said no to or blocks, their explicit setting, what they may see, what turned out to be unobtainable, a song merged or gone.

**Where ideas come from.** The person's own plays, likes, saved releases, follows and playlists (`taste.py`, nobody else's); songs this server has that
the person may see; and, when the catalogue is on, the radio and best-known songs of their favourite artists. A catalogue song is offered only where it
can be played (YouTube on) and makes no ref (B-126). Every item carries its reason in words.
"""

from __future__ import annotations

import logging
import random
import sqlite3
import time
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, TypeVar

from . import library, moods, recs, refs, taste
from .catalogue import Catalogue
from .deezer import Budget, BudgetSpent, LookupUnavailable, NotInCatalogue
from .errors import ApiError
from .rec_feedback import Hidden, hidden_for
from .textnorm import artist_parts, is_unknown_artist

log = logging.getLogger("encore_server.shelves")

#: The favourite artists a pass looks at.
MAX_SEEDS = 12
MAX_MIXES = 6
MIX_SIZE = 30
#: Of a mix, how many are songs the person has not played (40 %).
MIX_NEW = 12
MIX_MIN = 5
MIX_ARTISTS = 5
MIX_PER_ARTIST = 4
SHELF_PER_ARTIST = 2
BECAUSE_ARTISTS = 3
BECAUSE_SIZE = 10
SHELF_SIZE = 15
#: A shelf of fewer songs than this is not worth a heading (two: one artist gives a shelf at most two).
SHELF_MIN = 2
DEEPER_ARTISTS = 6
RELEASE_DAYS = 28
RELEASES_SHOWN = 10
REDISCOVER_DAYS = 90
POOL_SIZE = 100
POOL_PER_ARTIST = 3
#: The most outside requests one pass may make for one person (REQ-REC-20), and how long each waits its turn.
REQUEST_CEILING = 100
REQUEST_WAIT_S = 20.0
#: Less than this to go on (about five plays, or two likes) and the honest answer is "play a few songs", not a guess.
MIN_SIGNAL = 5.0
FEW_PLAYS = 20

T = TypeVar("T")


class Source:
    """The catalogue as one pass asks it: one request at a time, with a pause after each, at most [REQUEST_CEILING] in all. After the first time it
    cannot be asked, nothing more is asked (and [failed] says so: what comes of this pass is not the whole answer)."""

    def __init__(self, catalogue: Catalogue, pause: Callable[[], None], *, ceiling: int = REQUEST_CEILING) -> None:
        self._catalogue = catalogue
        self._pause = pause
        self.budget = Budget(ceiling)
        self.failed = False

    def _ask(self, job: Callable[[], T], empty: T) -> T:
        if self.failed or self.budget.left <= 0:
            return empty
        before = self.budget.left
        try:
            return job()
        except (NotInCatalogue, BudgetSpent):
            return empty
        except LookupUnavailable:
            self.failed = True
            return empty
        finally:
            if self.budget.left < before:  # something went out (a remembered answer costs nothing and waits for nothing)
                self._pause()

    def artist(self, name: str) -> tuple[str, str] | None:
        """The catalogue's `(id, name)` of this artist. Its name may be only the first of a combined credit ("A & B" found as "A")."""
        names = list(dict.fromkeys(n.strip() for n in [name, *artist_parts(name)[:1]] if n.strip()))

        def asking(one: str) -> Callable[[], tuple[str, str] | None]:
            return lambda: self._catalogue.pass_artist(
                one, lambda hit: recs.same_artist(names, hit), budget=self.budget, wait_s=REQUEST_WAIT_S
            )

        for one in names:
            found = self._ask(asking(one), None)
            if found:
                return found
        return None

    def radio(self, ident: str) -> list[dict[str, Any]]:
        return self._ask(lambda: self._catalogue.pass_radio(ident, budget=self.budget, wait_s=REQUEST_WAIT_S), [])

    def top(self, ident: str) -> list[dict[str, Any]]:
        return self._ask(lambda: self._catalogue.pass_top(ident, budget=self.budget, wait_s=REQUEST_WAIT_S), [])

    def releases(self, ident: str, credit: str) -> list[dict[str, Any]]:
        return self._ask(lambda: self._catalogue.pass_releases(ident, credit, budget=self.budget, wait_s=REQUEST_WAIT_S), [])

    def release_genres(self, ident: str) -> list[int]:
        """Genre numbers of that artist's releases. The listing is the one [releases] already asked, so a remembered answer costs nothing."""
        return self._ask(lambda: self._catalogue.pass_release_genre_ids(ident, budget=self.budget, wait_s=REQUEST_WAIT_S), [])


@dataclass(frozen=True)
class Pick:
    """A song that could go on a shelf: one this server knows ([ref]) or one of the catalogue's ([track])."""

    artists: tuple[str, ...]
    title: str
    ref: str | None = None
    track: dict[str, Any] | None = None
    reason: str = ""
    #: artists besides the song's own credits whose block takes it away: who it was chosen for, and whoever else the catalogue names on it
    also: tuple[str, ...] = ()
    #: the same by catalogue number, for "No AI music"
    also_ids: tuple[str, ...] = ()
    #: the artist whose radio it was chosen from ("Because you play ..."): goes when every song of theirs that the person has goes
    seed: str = ""

    @property
    def artist(self) -> str:
        return self.artists[0] if self.artists else ""

    @property
    def key(self) -> str:
        return recs.song_key(self.artist, self.title)

    def why(self, reason: str, *because_of: str) -> Pick:
        return replace(self, reason=reason, also=(*self.also, *because_of))

    def entry(self) -> dict[str, Any]:
        song = {"ref": self.ref} if self.ref is not None else {"track": self.track}
        return {
            **song,
            "reason": self.reason,
            **({"also": list(dict.fromkeys(self.also))} if self.also else {}),
            **({"alsoIds": list(self.also_ids)} if self.also_ids else {}),
            **({"seed": self.seed} if self.seed else {}),
        }


def _of_ref(ref: dict[str, Any]) -> Pick:
    return Pick(tuple(str(a) for a in ref["artists"]), ref["title"], ref=ref["id"])


def _of_track(track: dict[str, Any]) -> Pick:
    shown = {k: v for k, v in track.items() if k not in ("credits", "creditIds")}
    return Pick(
        tuple(a["name"] for a in track["artists"]),
        track["title"],
        track=shown,
        also=tuple(track.get("credits", ())),
        also_ids=tuple(track.get("creditIds", ())),
    )


@dataclass
class Built:
    body: dict[str, Any]
    plays: int
    #: False: the catalogue could not be asked for part of it
    complete: bool = True


@dataclass
class _Shelf:
    """Takes songs while the rules hold: each song once on the whole page (REQ-REC-07) and only so many of one artist here."""

    used: set[str]
    size: int
    per_artist: int
    picks: list[Pick] = field(default_factory=list)
    count: Counter[str] = field(default_factory=Counter)

    def take(self, pick: Pick) -> bool:
        who = recs.artist_fold(pick.artist)
        if len(self.picks) >= self.size or pick.key in self.used or self.count[who] >= self.per_artist:
            return False
        self.used.add(pick.key)
        self.count[who] += 1
        self.picks.append(pick)
        return True

    def fill(self, picks: Iterable[Pick], limit: int | None = None) -> None:
        taken = 0
        for pick in picks:
            if limit is not None and taken >= limit:
                return
            taken += self.take(pick)


def _interleave(lists: Sequence[Sequence[Pick]]) -> list[Pick]:
    """One from each list in turn, so no artist's songs come as a block."""
    depth = max((len(one) for one in lists), default=0)
    return [one[i] for i in range(depth) for one in lists if i < len(one)]


def _spread(picks: list[Pick]) -> list[Pick]:
    order = recs.spread([(p.artist, {"at": i}) for i, p in enumerate(picks)], after="")
    return [picks[item["at"]] for item in order]


def playable(conn: sqlite3.Connection, person: str, ids: Sequence[str], *, youtube: bool) -> set[str]:
    """Which of these songs the person can play now (REQ-REC-06): a file they may see, or, with YouTube on, one not known to be unobtainable."""
    have: set[str] = set()
    for start in range(0, len(ids), 500):
        chunk = ids[start : start + 500]
        marks = ",".join("?" * len(chunk))
        rows = conn.execute(f"SELECT DISTINCT ref FROM song_file WHERE ref IN ({marks})", tuple(chunk))  # noqa: S608 - only marks are formatted in
        have.update(row["ref"] for row in rows)
    found = {ref for ref in have if library.visible_to(conn, person, ref)}
    if youtube:
        rest = [ref for ref in ids if ref not in found]
        verdicts = refs.unavailable_for_ids(conn, rest)
        found.update(ref for ref, verdict in zip(rest, verdicts, strict=True) if verdict is None)
    return found


def _offerable(
    conn: sqlite3.Connection,
    tracks: Sequence[dict[str, Any]],
    hidden: Hidden,
    explicit_ok: bool,
) -> list[dict[str, Any]]:
    """The catalogue songs this person may be offered."""
    kept = [
        t
        for t in tracks
        if t["artists"]
        and not hidden.track(t)
        and (explicit_ok or not (t["explicit"] or recs.known_explicit(conn, t["description"])))
    ]
    verdicts = refs.unavailable_for(conn, [t["description"] for t in kept]) if kept else []
    return [t for t, verdict in zip(kept, verdicts, strict=True) if verdict is None]


# ------------------------------------------------------------------------------------------------------------------ building


def build(
    conn_of: Callable[[], Any],
    person: str,
    *,
    now: int,
    source: Source | None,
    youtube: bool,
) -> Built:
    """One person's shelves. [conn_of] opens a read (`Database.read`): no connection is held while the catalogue is asked."""
    rng = random.Random(f"{person}:{time.strftime('%Y-%m-%d', time.gmtime(now / 1000))}")

    with conn_of() as conn:
        # "No AI music" is applied when the shelves are read, not here: switching it off then brings back what was there
        hidden = hidden_for(conn, person, ai=False)
        mine = taste.profile(conn, person, now, hidden)
        explicit_ok = recs.explicit_ok(conn, person)
        if mine.signal < MIN_SIGNAL:
            return Built(_starter(conn, person, hidden, explicit_ok, rng), mine.plays, source is None or not source.failed)

    seeds = mine.top(MAX_SEEDS)
    old = now - REDISCOVER_DAYS * taste.DAY_MS
    by_artist: dict[str, list[taste.Song]] = {}
    for song in mine.songs.values():
        if not (hidden.song(song.artists, song.title, song.ref) or (song.explicit and not explicit_ok)):
            by_artist.setdefault(recs.artist_fold(song.artist), []).append(song)
    faded = [
        s for songs in by_artist.values() for s in songs if (s.plays >= 2 or s.liked_at) and max(s.last_played, s.liked_at) < old
    ]

    def usable(conn: sqlite3.Connection, names: list[str]) -> list[Pick]:
        found = recs.owned_by(conn, person, names) if names else []
        return [
            _of_ref(r) for r in found if not hidden.song(r["artists"], r["title"], r["id"]) and (explicit_ok or not r["explicit"])
        ]

    #: what the person has already heard or saved: never "new"
    known = {recs.song_key(s.artist, s.title) for s in mine.songs.values()}
    with conn_of() as conn:
        wanted = [s.ref for s in mine.songs.values()] + [s.ref for s in faded]
        can = playable(conn, person, list(dict.fromkeys(wanted)), youtube=youtube)
        owned = {a.key: [p for p in usable(conn, [a.name]) if p.key not in known] for a in seeds}
        tagged = moods.genres_of_refs(
            conn,
            list(
                dict.fromkeys([s.ref for s in mine.songs.values()] + [p.ref for picks in owned.values() for p in picks if p.ref])
            ),
        )

    def familiar_order(songs: list[taste.Song]) -> list[Pick]:
        """Weighted at random: what is played and liked more tends to come first, and another day gives another order."""
        ordered = sorted(
            # a song they only ever skipped is not one of theirs
            (s for s in songs if s.ref in can and (s.plays or s.liked_at or s.saved)),
            key=lambda s: -(rng.random() ** (1.0 / (1 + s.plays + (3 if s.liked_at else 0)))),
        )
        out = []
        for s in ordered:
            why = "You liked this" if s.liked_at else f"You play {s.artist}" if s.plays else "You added this"
            out.append(Pick(tuple(s.artists), s.title, ref=s.ref, reason=why))
        return out

    familiar = {a.key: familiar_order(by_artist.get(a.key, [])) for a in seeds}
    for picks in owned.values():
        rng.shuffle(picks)

    # ---- what the catalogue says about these artists (each question once, one at a time)
    radio: dict[str, list[dict[str, Any]]] = {}
    top: dict[str, list[dict[str, Any]]] = {}
    #: (the name the album is labelled with, the catalogue's own name of that artist, the album)
    releases: list[tuple[str, str, dict[str, Any]]] = []
    #: catalogue genre numbers of each seed's releases, from the same listing as [releases]
    album_moods: dict[str, list[str | None]] = {}
    #: the catalogue's own name of each seed
    matched: dict[str, str] = {}
    if source is not None:
        idents: dict[str, str] = {}
        for artist in seeds:
            found = source.artist(artist.name)
            if found:
                idents[artist.key], matched[artist.key] = found
                radio[artist.key] = source.radio(found[0])
        if youtube:
            for artist in seeds[:DEEPER_ARTISTS]:
                if artist.key in idents:
                    top[artist.key] = source.top(idents[artist.key])
            credit = {idents[a.key]: (a.name, matched[a.key]) for a in seeds if a.key in idents}
            # and the followed artists who are not among the favourites
            others_followed = [mine.artists[k] for k in sorted(mine.followed - {a.key for a in seeds})]
            for artist in others_followed[:MAX_SEEDS]:
                found = source.artist(artist.name)
                if found:
                    credit[found[0]] = (artist.name, found[1])
            for ident, (name, theirs) in credit.items():
                albums = source.releases(ident, name)
                releases.extend((name, theirs, album) for album in albums)
                key = recs.artist_fold(name)
                album_moods.setdefault(key, []).extend(moods.mood_of_catalogue(g) for g in source.release_genres(ident))

    #: the songs the catalogue calls explicit: the server's own unmarked copy of one is that song (the radio's rule)
    explicit = sorted(
        {
            recs.song_key(t["artists"][0]["name"], t["title"])
            for rows in [*radio.values(), *top.values()]
            for t in rows
            if t["explicit"] and t["artists"]
        }
    )
    banned = set() if explicit_ok else set(explicit)
    familiar = {key: [p for p in picks if p.key not in banned] for key, picks in familiar.items()}
    owned = {key: [p for p in picks if p.key not in banned] for key, picks in owned.items()}

    #: who each seed's radio plays besides the seed
    related = {
        key: list(
            dict.fromkeys(
                t["artists"][0]["name"] for t in rows if t["artists"] and recs.artist_fold(t["artists"][0]["name"]) != key
            )
        )
        for key, rows in radio.items()
    }
    with conn_of() as conn:
        others = list(dict.fromkeys(name for names in related.values() for name in names))
        theirs_owned: dict[str, list[Pick]] = {}
        for pick in usable(conn, others):
            if pick.key not in known and pick.key not in banned:
                theirs_owned.setdefault(recs.artist_fold(pick.artist), []).append(pick)
        radio_songs = {key: _offerable(conn, rows, hidden, explicit_ok) for key, rows in radio.items()} if youtube else {}
        top_songs = {key: _offerable(conn, rows, hidden, explicit_ok) for key, rows in top.items()}
        tagged.update(moods.genres_of_refs(conn, [p.ref for picks in theirs_owned.values() for p in picks if p.ref]))
    #: a song the server has is offered as the server's, also when the catalogue named it
    have = {p.key: p for picks in [*owned.values(), *theirs_owned.values()] for p in picks}

    def fresh(rows: Sequence[dict[str, Any]]) -> list[Pick]:
        out = []
        for track in rows:
            pick = _of_track(track)
            if pick.key not in known and pick.key not in banned:
                out.append(replace(have[pick.key], also=pick.also, also_ids=pick.also_ids) if pick.key in have else pick)
        return out

    def related_to(artist: taste.Artist) -> list[Pick]:
        """Songs by artists like this one that the person has not heard."""
        why = f"Because you play {artist.name}"
        from_radio = [p for p in fresh(radio_songs.get(artist.key, [])) if recs.artist_fold(p.artist) != artist.key]
        from_shelf = [p for name in related.get(artist.key, []) for p in theirs_owned.get(recs.artist_fold(name), [])]
        # a no to the artist it was chosen for takes it away too, so that nothing still says it is because of them
        because_of = (artist.name, matched.get(artist.key, artist.name))
        return [replace(p.why(why, *because_of), seed=artist.name) for p in [*from_shelf, *from_radio]]

    def new_by(artist: taste.Artist) -> list[Pick]:
        on_shelf = [p.why("In your library, not played yet") for p in owned.get(artist.key, [])]
        from_radio = [
            p.why("New to you") for p in fresh(radio_songs.get(artist.key, [])) if recs.artist_fold(p.artist) == artist.key
        ]
        return [*on_shelf, *from_radio]

    used: set[str] = set()

    # ---- rediscover: claimed first, so that a mix does not take these songs away from the shelf that is about them
    rediscover = _Shelf(used, SHELF_SIZE, SHELF_PER_ARTIST)
    for song in sorted(faded, key=lambda s: (-(s.plays + (3 if s.liked_at else 0)), s.ref)):
        if song.ref in can and recs.song_key(song.artist, song.title) not in banned:
            months = (now - max(song.last_played, song.liked_at)) // (30 * taste.DAY_MS)
            why = f"You have not played it for {months} months" if song.last_played else f"You liked it {months} months ago"
            rediscover.take(Pick(tuple(song.artists), song.title, ref=song.ref, reason=why))
    if len(rediscover.picks) < SHELF_MIN:
        used.difference_update(p.key for p in rediscover.picks)
        rediscover.picks = []

    # ---- the mixes
    mixes: list[dict[str, Any]] = []
    weighed = [
        (
            cluster,
            _interleave([familiar[a.key] for a in cluster]),
            _interleave([new_by(a) for a in cluster] + [related_to(a) for a in cluster]),
        )
        for cluster in _clusters(seeds, related, mine.together)
    ]
    thin = [a for cluster, old_songs, new_songs in weighed if len(old_songs) + len(new_songs) < 2 * MIX_MIN for a in cluster]
    groups = [entry for entry in weighed if len(entry[1]) + len(entry[2]) >= 2 * MIX_MIN]
    if thin:  # artists with too little for a mix of their own share one
        groups.append(
            (
                thin,
                _interleave([familiar[a.key] for a in thin]),
                _interleave([new_by(a) for a in thin] + [related_to(a) for a in thin]),
            )
        )
    for _, old_songs, new_songs in groups:
        if len(mixes) >= MAX_MIXES:
            break
        picks = _mix(used, old_songs, new_songs)
        if len(picks) < MIX_MIN:
            used.difference_update(p.key for p in picks)
            continue
        number = len(mixes) + 1
        mixes.append({"id": f"mix-{number}", "title": f"Made for you {number}", "items": [p.entry() for p in picks]})

    shelves: list[dict[str, Any]] = []
    if mixes:
        shelves.append({"id": "made-for-you", "kind": "mixes", "title": "Made for you", "items": mixes})

    mood_shelf = _mood_playlists(
        mine,
        tagged,
        album_moods,
        owned,
        theirs_owned,
        radio_songs if youtube else {},
        have,
        known,
        banned,
        can,
        rng,
    )
    if mood_shelf:
        shelves.append(mood_shelf)

    def songs_shelf(ident: str, title: str, shelf: _Shelf) -> None:
        if len(shelf.picks) >= SHELF_MIN:
            shelves.append({"id": ident, "kind": "songs", "title": title, "items": [p.entry() for p in shelf.picks]})
        else:
            used.difference_update(p.key for p in shelf.picks)

    # ---- because you play: the three artists played last
    recent = sorted((a for a in seeds if a.last_played), key=lambda a: -a.last_played)[:BECAUSE_ARTISTS]
    for number, artist in enumerate(recent, start=1):
        shelf = _Shelf(used, BECAUSE_SIZE, SHELF_PER_ARTIST)
        shelf.fill(related_to(artist))
        songs_shelf(f"because-{number}", f"Because you play {artist.name}", shelf)

    # ---- new releases by the favourite and the followed artists
    today = time.strftime("%Y-%m-%d", time.gmtime(now / 1000))
    since = time.strftime("%Y-%m-%d", time.gmtime((now - RELEASE_DAYS * taste.DAY_MS) / 1000))
    out = sorted(
        ((name, theirs, a) for name, theirs, a in releases if since <= str(a["releaseDate"] or "") <= today),
        key=lambda one: str(one[2]["releaseDate"]),
        reverse=True,
    )
    if out:
        items = [{"album": album, "reason": f"New from {name}", "also": [theirs]} for name, theirs, album in out[:RELEASES_SHOWN]]
        shelves.append({"id": "new-releases", "kind": "releases", "title": "New from artists you love", "items": items})

    if rediscover.picks:
        shelves.append(
            {"id": "rediscover", "kind": "songs", "title": "Rediscover", "items": [p.entry() for p in rediscover.picks]}
        )

    # ---- deeper cuts: more of the favourites
    deeper = _Shelf(used, SHELF_SIZE, SHELF_PER_ARTIST)
    deeper.fill(
        _interleave(
            [
                [
                    p.why(f"More from {a.name} that you have not played")
                    for p in [*owned.get(a.key, []), *fresh(top_songs.get(a.key, []) if youtube else [])]
                    if recs.artist_fold(p.artist) == a.key
                ]
                for a in seeds[:DEEPER_ARTISTS]
            ]
        )
    )
    songs_shelf("deeper-cuts", "Deeper cuts", deeper)

    # ---- what smart shuffle draws from: new songs only, few of each artist
    pool = _Shelf(set(), POOL_SIZE, POOL_PER_ARTIST)
    pool.fill(_interleave([[*related_to(a), *new_by(a)] for a in seeds]))
    rng.shuffle(pool.picks)

    made_from = "catalogue" if any(radio.values()) else "library"
    body = {
        "state": "ready" if shelves else "new",
        "madeFrom": made_from,
        "shelves": shelves,
        "pool": [p.entry() for p in pool.picks],
        "explicit": explicit,
        #: the person's own songs of each artist something was chosen because of
        "seeds": {a.name: [s.ref for s in mine.songs.values() if recs.artist_fold(s.artist) == a.key] for a in seeds},
    }
    return Built(body, mine.plays, source is None or not source.failed)


def _clusters(
    seeds: list[taste.Artist], related: dict[str, list[str]], together: Callable[[str, str], int]
) -> list[list[taste.Artist]]:
    """The favourite artists in groups that belong together: the catalogue plays them on each other's radio, or the person hears them in one sitting."""
    near = {key: {recs.artist_fold(n) for n in names} for key, names in related.items()}

    def linked(one: str, other: str) -> bool:
        return other in near.get(one, ()) or one in near.get(other, ()) or together(one, other) >= 2

    left = list(seeds)
    groups: list[list[taste.Artist]] = []
    while left:
        group = [left.pop(0)]
        for artist in list(left):
            if len(group) < MIX_ARTISTS and linked(group[0].key, artist.key):
                group.append(artist)
                left.remove(artist)
        groups.append(group)
    return groups


def _mood_playlists(
    mine: taste.Taste,
    tagged: dict[str, str],
    album_moods: dict[str, list[str | None]],
    owned: dict[str, list[Pick]],
    theirs_owned: dict[str, list[Pick]],
    radio_songs: dict[str, list[dict[str, Any]]],
    have: dict[str, Pick],
    known: set[str],
    banned: set[str],
    can: set[str],
    rng: random.Random,
) -> dict[str, Any] | None:
    """Ready-made mood playlists from classified songs. Library songs first; a mood with too few songs is left out."""
    by_artist: dict[str, list[str | None]] = {}
    for song in mine.songs.values():
        tag = tagged.get(song.ref)
        by_artist.setdefault(recs.artist_fold(song.artist), []).append(moods.mood_of_tag(tag) if tag else None)
    artist_mood: dict[str, str] = {}
    for key, found in by_artist.items():
        lead = moods.leading_mood(found)
        if lead:
            artist_mood[key] = lead
    for key, found in album_moods.items():
        if key not in artist_mood:
            lead = moods.leading_mood(found)
            if lead:
                artist_mood[key] = lead

    def mood_of(pick: Pick) -> str | None:
        if pick.ref and (tag := tagged.get(pick.ref)):
            named = moods.mood_of_tag(tag)
            if named:
                return named
        return artist_mood.get(recs.artist_fold(pick.artist))

    library: dict[str, list[Pick]] = {ident: [] for ident, _ in moods.MOODS}
    catalogue: dict[str, list[Pick]] = {ident: [] for ident, _ in moods.MOODS}
    seen: set[str] = set()

    def offer(pick: Pick, into: dict[str, list[Pick]], why: str) -> None:
        if pick.key in seen or pick.key in banned:
            return
        mood = mood_of(pick)
        if mood is None:
            return
        seen.add(pick.key)
        into[mood].append(pick.why(why))

    heard = sorted(
        (s for s in mine.songs.values() if s.ref in can and (s.plays or s.liked_at or s.saved)),
        key=lambda s: -(s.plays + (3 if s.liked_at else 0) + rng.random()),
    )
    for song in heard:
        why = "You liked this" if song.liked_at else f"You play {song.artist}" if song.plays else "You added this"
        offer(Pick(tuple(song.artists), song.title, ref=song.ref), library, why)
    for picks in [*owned.values(), *theirs_owned.values()]:
        for pick in picks:
            offer(pick, library, "In your library")
    for rows in radio_songs.values():
        for track in rows:
            pick = _of_track(track)
            if pick.key in known:
                continue
            offer(
                replace(have[pick.key], also=pick.also, also_ids=pick.also_ids) if pick.key in have else pick,
                catalogue,
                "Like what you play",
            )

    items: list[dict[str, Any]] = []
    for ident, title in moods.MOODS:
        shelf = _Shelf(set(), MIX_SIZE, MIX_PER_ARTIST)
        shelf.fill(library[ident])
        shelf.fill(catalogue[ident])
        if len(shelf.picks) < MIX_MIN:
            continue
        items.append({"id": f"mood-{ident}", "title": title, "items": [p.entry() for p in _spread(shelf.picks)]})
    if not items:
        return None
    return {"id": "moods", "kind": "mixes", "title": "Moods", "items": items}


def _mix(used: set[str], old: list[Pick], new: list[Pick]) -> list[Pick]:
    """Up to [MIX_SIZE] songs, two in five of them new to the person while there are enough of both. An artist has at most [MIX_PER_ARTIST] of them,
    more only when there are too few artists to fill a mix otherwise."""
    artists = len({recs.artist_fold(p.artist) for p in [*old, *new]}) or 1
    shelf = _Shelf(used, MIX_SIZE, max(MIX_PER_ARTIST, -(-MIX_SIZE // artists)))
    kinds = (iter(old), iter(new))
    while len(shelf.picks) < MIX_SIZE:
        wanted = 1 if len(shelf.picks) % 5 in (1, 3) else 0
        # `any` stops at the first song the mix takes; when one kind has run out, the other fills in
        if not any(shelf.take(p) for p in kinds[wanted]) and not any(shelf.take(p) for p in kinds[1 - wanted]):
            break
    return _spread(shelf.picks)


def _starter(conn: sqlite3.Connection, person: str, hidden: Hidden, explicit_ok: bool, rng: random.Random) -> dict[str, Any]:
    """For a person there is nothing to go on yet: songs of the server's own folder (everybody's to see; never anybody's plays)."""
    ids = [
        row["ref"] for row in conn.execute("SELECT DISTINCT ref FROM song_file WHERE source = 'library' ORDER BY ref LIMIT 5000")
    ]
    rng.shuffle(ids)
    shelf = _Shelf(set(), SHELF_SIZE, SHELF_PER_ARTIST)
    for ident in ids:
        if len(shelf.picks) >= SHELF_SIZE:
            break
        row = refs.get_ref(conn, ident)
        if (
            row["artists"]
            and not is_unknown_artist(row["artists"][0])
            and not hidden.song(row["artists"], row["title"], ident)
            and (explicit_ok or not row["explicit"])
        ):
            shelf.take(_of_ref(row).why("From your library"))
    shelves = []
    if len(shelf.picks) >= SHELF_MIN:
        shelves.append(
            {"id": "start", "kind": "songs", "title": "Start with something", "items": [p.entry() for p in shelf.picks]}
        )
    return {"state": "new", "madeFrom": "library", "shelves": shelves, "pool": []}


# ------------------------------------------------------------------------------------------------------------------ reading


class _View:
    """Turns stored entries into what the app draws, leaving out what this person should not be shown NOW."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        person: str,
        entries: list[dict[str, Any]],
        explicit: Sequence[str],
        *,
        youtube: bool,
        seeds: dict[str, list[str]] | None = None,
    ) -> None:
        self.conn = conn
        self.hidden = hidden_for(conn, person)
        #: artists every song of whom (of the person's) "No AI music" hides: what was chosen because of them goes too
        self.gone = {
            name
            for name, held in (seeds or {}).items()
            if self.hidden.ai and held and set(refs.canonical_many(conn, held).values()) <= self.hidden.refs
        }
        self.explicit_ok = recs.explicit_ok(conn, person)
        self.banned = set() if self.explicit_ok else set(explicit)
        stored = [e["ref"] for e in entries if "ref" in e]
        #: a song merged since the build answers as its survivor; one that is gone is left out
        self.now = refs.canonical_many(conn, stored)
        self.can = playable(conn, person, list(dict.fromkeys(self.now.values())), youtube=youtube)
        self.refs: dict[str, dict[str, Any]] = {}
        tracks = [e["track"] for e in entries if "track" in e] if youtube else []
        self.offered = {t["id"] for t in _offerable(conn, tracks, self.hidden, self.explicit_ok)}

    def item(self, entry: dict[str, Any], seen: set[str]) -> dict[str, Any] | None:
        if any(self.hidden.artist(name) for name in entry.get("also", ())):
            return None
        if self.hidden.by_ai(entry.get("alsoIds", ())) or entry.get("seed") in self.gone:
            return None
        if "ref" in entry:
            ident = self.now.get(entry["ref"], entry["ref"])
            if ident not in self.can:
                return None
            if ident not in self.refs:
                try:
                    self.refs[ident] = refs.get_ref(self.conn, ident)
                except ApiError:
                    return None
            ref = self.refs[ident]
            if (
                self.hidden.song(ref["artists"], ref["title"], ident)
                or (ref["explicit"] and not self.explicit_ok)
                or ident in seen
            ):
                return None
            if recs.song_key(ref["artists"][0] if ref["artists"] else "", ref["title"]) in self.banned:
                return None
            seen.add(ident)
            return {"ref": ref, "reason": entry["reason"]}
        track = entry["track"]
        if track["id"] not in self.offered or f"t{track['id']}" in seen:
            return None
        if recs.song_key(track["artists"][0]["name"], track["title"]) in self.banned:
            return None
        seen.add(f"t{track['id']}")
        return {"track": {k: v for k, v in track.items() if k != "explicit"}, "reason": entry["reason"]}


def _lead(item: dict[str, Any]) -> str:
    row = item.get("ref") or item["track"]
    who = row["artists"][0] if row["artists"] else ""
    return str(who["name"] if isinstance(who, dict) else who)


def _made_of(items: list[dict[str, Any]]) -> str:
    """ "A, B and more": who a mix is mostly made of."""
    names = [name for name, _ in Counter(_lead(i) for i in items).most_common()]
    if len(names) > 2:
        return f"{names[0]}, {names[1]} and more"
    return " and ".join(names)


def view(conn: sqlite3.Connection, person: str, body: dict[str, Any], *, youtube: bool) -> list[dict[str, Any]]:
    """The stored shelves as the app gets them now. A shelf or mix with nothing left is not there."""
    entries: list[dict[str, Any]] = []
    for shelf in body["shelves"]:
        if shelf["kind"] == "songs":
            entries.extend(shelf["items"])
        elif shelf["kind"] == "mixes":
            entries.extend(e for mix in shelf["items"] for e in mix["items"])
    seen: set[str] = set()
    #: mood playlists may hold a song that is also on another shelf; within moods a song is still once
    mood_seen: set[str] = set()
    look = _View(conn, person, entries, body.get("explicit", []), youtube=youtube, seeds=body.get("seeds"))

    def songs(stored: list[dict[str, Any]], into: set[str]) -> list[dict[str, Any]]:
        return [item for item in (look.item(e, into) for e in stored) if item is not None]

    out: list[dict[str, Any]] = []
    for shelf in body["shelves"]:
        items: list[dict[str, Any]]
        if shelf["kind"] == "mixes":
            items = []
            into = mood_seen if shelf["id"] == "moods" else seen
            for mix in shelf["items"]:
                left = songs(mix["items"], into)
                if left:
                    items.append({"id": mix["id"], "title": mix["title"], "subtitle": _made_of(left), "items": left})
        elif shelf["kind"] == "releases":
            items = [
                {"album": i["album"], "reason": i["reason"]}
                for i in (shelf["items"] if youtube else [])
                if not any(look.hidden.artist(n) for n in [*(a["name"] for a in i["album"]["artists"]), *i.get("also", ())])
                and not look.hidden.by_ai(str(a["id"]) for a in i["album"]["artists"])
            ]
        else:
            items = songs(shelf["items"], seen)
        if items:
            out.append({**shelf, "items": items})
    return out


def view_pool(conn: sqlite3.Connection, person: str, body: dict[str, Any], *, youtube: bool) -> list[dict[str, Any]]:
    stored = body.get("pool", [])
    look = _View(conn, person, stored, body.get("explicit", []), youtube=youtube, seeds=body.get("seeds"))
    seen: set[str] = set()
    return [item for item in (look.item(e, seen) for e in stored) if item is not None]
