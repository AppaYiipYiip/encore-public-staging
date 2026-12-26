"""Song refs: one per real-world recording, shared by everybody on the server (docs/04 section 3, docs/19 section 2).

A ref exists the moment anyone sees a song (search, import, recommendation). It is the identity used for likes, playlists, queues,
playback state and history. Finding the ref a described song already has is the heart of "one copy, many people": ISRC, then the
catalogue and video ids, then the normalised artist + title (and which version it is), with the length within 3 seconds.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable, Iterable, Iterator, Sequence
from typing import Any, Protocol

from . import missing
from .artist_basis import BASES, NOT_PERFORMERS, is_known_basis
from .catalogue import release_key
from .errors import ApiError
from .ids import new_id, now_ms
from .keeper.covers import cover_url_ok
from .keeper.placement import DURATION_TOLERANCE_MS as DURATION_TOLERANCE_MS
from .textnorm import artist_key, artist_parts, is_unknown_artist, title_key, version_signature
from .textnorm import (
    is_placeholder_album as is_placeholder_album,
)  # the one definition lives with `is_unknown_artist`; `refs.is_placeholder_album` stays the name callers use

#: Two recordings with the same normalised name are the same song when their lengths differ by no more than this. It is DEFINED in `keeper.placement`
#: (the keeper compares files with it and must not import `refs`, which imports the keeper); this name stays for every reader of it (`album_finder`).

_TEXT_LIMIT = 300
_MAX_ARTISTS = 20


def norm_key(artist: str, title: str) -> str:
    """The artist and the title as people would compare them, and *which version it is*: "Fade Into You" and
    "Fade Into You (The Avener Rework)" are two songs even though only a bracket tells them apart.

    **The key is `artist|title|version` in ANY alphabet and no artist or title part of it is empty while there is something to read** (P2-25, audit B-37): the
    fold keeps the letters of every script (`textnorm.fold`), and a part with no word at all (a song called "Audio", a band called `!!!`) falls back to its
    own text, so two different songs never share a key because they were both "nothing". The version part is empty for most songs. A key made of ASCII letters,
    digits and punctuation is what it always was, except a part that used to be empty."""
    version = " ".join(sorted(version_signature(title)))
    return f"{artist_key(artist)}|{title_key(title)}|{version}"


def key_is_degenerate(key: str | None) -> bool:
    """Is the artist or the title segment of a stored key EMPTY? The cheap sign of damage by the old fold (`||`, `fairuz||`, `|habibi|`): no key the fold makes
    now has one. The version segment is empty in nearly every key and is never looked at. A key that is not three segments is damaged too."""
    parts = (key or "").split("|")
    return len(parts) != 3 or not parts[0] or not parts[1]


def recheck_pending(conn: sqlite3.Connection, ref_id: str) -> bool:
    """Is this ref on the worklist of the one-time key repair (`ref_recheck`, P2-25 slice 3)? Its files may belong to OTHER songs (the old fold glued them on),
    so a repair that moves a file or merges identities by a file (`refmerge`, N-34's refile) must leave it alone until the rehome of slice 4 has judged them.
    STOP-GAP(P2-25 one-shot-repair; remove after 0.1.0): goes with the worklist (N-36)."""
    return conn.execute("SELECT 1 FROM ref_recheck WHERE ref = ?", (ref_id,)).fetchone() is not None


def _clean(value: object, limit: int = _TEXT_LIMIT) -> str | None:
    if not isinstance(value, str):
        return None
    text = " ".join(value.split())
    return text[:limit] if text else None


def _int(value: object, lo: int, hi: int) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        number = int(value)
    except (OverflowError, ValueError):  # a JSON body may carry Infinity or NaN, which int() refuses
        return None
    return number if lo <= number <= hi else None


def parse_item(raw: object) -> dict[str, Any]:
    """What a client may send to describe a song; raises `validation` for what cannot be a song at all."""
    if not isinstance(raw, dict):
        raise ApiError("validation", "A song needs a title and an artist.")
    title = _clean(raw.get("title"))
    artists_raw = raw.get("artists")
    artists = [a for a in (_clean(x, 200) for x in (artists_raw if isinstance(artists_raw, list) else [])) if a][:_MAX_ARTISTS]
    if not artists and _clean(raw.get("artist"), 200):
        artists = [_clean(raw.get("artist"), 200) or ""]
    if title is None or not artists:
        raise ApiError("validation", "A song needs a title and an artist.")
    return {
        "title": title,
        "artists": artists,
        "album": _clean(raw.get("album")),
        # The placeholder "Unknown Artist" is not a fact about who an album is by (it is what the keeper tags a channel song with, N-26 slice 3: the music server's own answer for such a
        # file must never come back as the ref's album artist, where it would flow into the cover key and the album pass).
        "album_artist": None if (cleaned := _clean(raw.get("albumArtist"), 200)) and is_unknown_artist(cleaned) else cleaned,
        "track_no": _int(raw.get("trackNo"), 1, 999),
        "disc_no": _int(raw.get("discNo"), 1, 99),
        "year": _int(raw.get("year"), 1900, 2100),
        "duration_ms": _int(raw.get("durationMs"), 1000, 24 * 3600 * 1000),
        "isrc": (_clean(raw.get("isrc"), 20) or "").replace("-", "").upper() or None,
        "mbid": _clean(raw.get("mbid"), 40),
        "deezer_id": _clean(str(raw["deezerId"]), 30) if raw.get("deezerId") is not None else None,
        "ytm_video_id": _video_id(raw.get("videoId")),
        "cover_url": _cover(raw.get("coverUrl")),
        # A picture the SOURCE gave this song (an import's YouTube thumbnail): shown only while there is no real cover (P1-26).
        "thumb_url": _cover(raw.get("thumbnailUrl")),
        "explicit": 1 if raw.get("explicit") is True else 0,
    }


def video_thumbnail(video_id: object) -> str | None:
    """YouTube's thumbnail of a video: `mqdefault` is 320x180 with no black bars for ANY kind of upload (`hqdefault` is 480x360 and keeps bars
    on top and bottom of a widescreen video), and the app's cover crop (`BoxFit.cover`) keeps the middle square (for a song's own "Topic" upload,
    the art). Soft on a big album header, but never a bar and never a letter.
    Served only when a song has no other picture (P1-26): the 321 songs of the test server that have a video and no cover were letter tiles."""
    vid = _video_id(video_id)
    return f"https://i.ytimg.com/vi/{vid}/mqdefault.jpg" if vid else None


def _video_id(value: object) -> str | None:
    text = _clean(value, 11)
    return text if text is not None and len(text) == 11 and all(c.isalnum() or c in "-_" for c in text) else None


def _cover(value: object) -> str | None:
    """A picture address a phone describes a song with: kept only from the hosts the keeper itself fetches pictures from. Every phone that shows
    the song loads this address, so "any https address" let a member pick the host every phone asks (AUDIT B6)."""
    text = _clean(value, 500)
    return text if text is not None and cover_url_ok(text) and "@" not in text.split("/", 3)[2] else None


def row_to_ref(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    """The API's shape of a ref, with the server's copy of the song when there is one."""
    # A row the music server knows comes before one it does not, preferred or not: `keep/progress` calls the song ready as soon as ANY row has a music-server id (`keep_progress._linked`), so the file
    # a phone is told of has to be one of those. The keeper attaches a new file without an id when the music server has not found it yet, as the preferred one; a phone told of THAT row waited for
    # this song for ever, beside a server that called it ready (RS1-dl99).
    file_row = conn.execute(
        "SELECT id, navidrome_song_id, codec, bitrate_kbps, meta, audio_key FROM song_file WHERE ref = ? ORDER BY navidrome_song_id IS NULL, preferred DESC, added_at DESC LIMIT 1",
        (row["id"],),
    ).fetchone()
    ref: dict[str, Any] = {
        "id": row["id"],
        "title": row["title"],
        "artists": json.loads(row["artists"]),
        "album": row["album"],
        "albumArtist": row["album_artist"],
        "trackNo": row["track_no"],
        "discNo": row["disc_no"],
        "year": row["year"],
        "durationMs": row["duration_ms"],
        "isrc": row["isrc"],
        "mbid": row["mbid"],
        "deezerId": row["deezer_id"],
        "videoId": row["ytm_video_id"],
        # The real cover wins; then the thumbnail the source gave the song; then, as the last resort, YouTube's own thumbnail of the video the song
        # plays from (derived, never stored: the cover finder still sees a song whose `cover_url` is empty and replaces all of these).
        "coverUrl": row["cover_url"] or row["thumb_url"] or video_thumbnail(row["ytm_video_id"]),
        "explicit": bool(row["explicit"]),
        "file": None
        if file_row is None
        else {
            "id": file_row["id"],
            "navidromeSongId": file_row["navidrome_song_id"],
            "codec": file_row["codec"],
            "bitrateKbps": file_row["bitrate_kbps"],
            "meta": json.loads(file_row["meta"]) if file_row["meta"] else {},
        },
    }
    # The audio-only key (N-38): what a phone compares to know a downloaded copy is still the same sound, whatever happened to the tags. Absent, not null, until the server has made one
    # (and for a file ffmpeg cannot read): an app from before this field reads nothing new, and the new app falls back to what it did.
    if file_row is not None and file_row["audio_key"]:
        ref["file"]["audioKey"] = file_row["audio_key"]
    # A song the server already knows it cannot get (N-13): only while the memory is believed, and never for a song the server has a file of (it plays).
    # Absent, not null, when there is none: an app from before this field reads nothing new, and the new app treats it as optional.
    unavailable = missing.public(missing.standing_of(row, now_ms())) if file_row is None else None
    if unavailable is not None:
        ref["unavailable"] = unavailable
    return ref


#: The longest chain of merges followed. The repair keeps `ref_merge.into_id` pointing at a live ref, so one hop is the norm; this only stops a damaged
#: table (a loop) from looping.
_MAX_HOPS = 16
#: How many ids one query asks about (SQLite's limit on the numbers in one statement is lower on older builds).
_ID_CHUNK = 400


def _merged_into(conn: sqlite3.Connection, ref_ids: Iterable[str]) -> dict[str, str]:
    """`{old id: the ref that took its place}` for those of these ids that were merged away."""
    wanted = list(dict.fromkeys(ref_ids))
    found: dict[str, str] = {}
    for start in range(0, len(wanted), _ID_CHUNK):
        chunk = wanted[start : start + _ID_CHUNK]
        marks = ",".join("?" * len(chunk))
        for row in conn.execute(f"SELECT old_id, into_id FROM ref_merge WHERE old_id IN ({marks})", chunk):  # noqa: S608 - placeholders only
            found[row["old_id"]] = row["into_id"]
    return found


def canonical_many(conn: sqlite3.Connection, ref_ids: Iterable[str]) -> dict[str, str]:
    """`{id: the id to use now}` for each of these song ids. A ref that was merged into another (N-11) no longer exists, but a client may still name
    it (an old app, an edit queued offline, a signed address handed out before the repair): its answer is the ref that took its place. An id that was
    never merged answers itself, so a made-up id still fails where it always did."""
    answer = {ref_id: ref_id for ref_id in ref_ids}
    for _ in range(_MAX_HOPS):
        step = _merged_into(conn, set(answer.values()))
        if not step:
            break
        answer = {asked: step.get(now, now) for asked, now in answer.items()}
    return answer


def canonical(conn: sqlite3.Connection, ref_id: str) -> str:
    """The id to use now for one song id (see [canonical_many]). Every place that takes a song id from a client calls this first."""
    return canonical_many(conn, [ref_id])[ref_id]


def get_ref(conn: sqlite3.Connection, ref_id: str, *, facts: bool = False) -> dict[str, Any]:
    """The song's ref. An id that was merged into another answers with the survivor (its `id` says which one). With [facts] the dict also carries `artistBasis` and `uploader`
    (N-26: who the artist is evidence of): for the server's own use (the keeper tags and files by them), never for an API answer, which does not have them."""
    row = conn.execute("SELECT * FROM song_ref WHERE id = ?", (canonical(conn, ref_id),)).fetchone()
    if row is None:
        raise ApiError("not_found", "That song is not known to this server.")
    ref = row_to_ref(conn, row)
    if facts:
        ref = {**ref, "artistBasis": row["artist_basis"], "uploader": row["uploader"]}
    return ref


def ref_exists(conn: sqlite3.Connection, ref_id: str) -> bool:
    return conn.execute("SELECT 1 FROM song_ref WHERE id = ?", (ref_id,)).fetchone() is not None


def _compatible(row: sqlite3.Row, duration_ms: int | None) -> bool:
    known = row["duration_ms"]
    return known is None or duration_ms is None or abs(known - duration_ms) <= DURATION_TOLERANCE_MS


def _survivor(conn: sqlite3.Connection, into_id: str) -> sqlite3.Row | None:
    row = conn.execute("SELECT * FROM song_ref WHERE id = ?", (canonical(conn, into_id),)).fetchone()
    return row  # type: ignore[no-any-return]


def _find_merged(conn: sqlite3.Connection, column: str, value: str) -> sqlite3.Row | None:
    """The survivor of a ref that was merged away and had this id."""
    for row in conn.execute(f"SELECT into_id FROM ref_merge WHERE {column} = ? ORDER BY seq DESC", (value,)):  # noqa: S608 - fixed column names
        survivor = _survivor(conn, row["into_id"])
        if survivor is not None:
            return survivor
    return None


def _same_names(item: dict[str, Any], row: sqlite3.Row) -> bool:
    """Does the description name the title and an artist of this ref (normalised)? A catalogue song number is only what a client says it is, so on its
    own it does not name a ref: without this the description is matched as if it carried no number."""

    def names(artists: list[str]) -> set[str]:
        return {artist_key(part) for artist in artists for part in (artist, *artist_parts(artist))}

    return title_key(item["title"]) == title_key(row["title"]) and bool(
        names(item["artists"]) & names(json.loads(row["artists"]))
    )


def _merged_by_number(conn: sqlite3.Connection, item: dict[str, Any], number: str) -> sqlite3.Row | None:
    """[_find_merged] for a catalogue song number: the names must agree with the survivor, or be the ones the merged ref had."""
    key = norm_key(item["artists"][0], item["title"])
    for gone in conn.execute("SELECT into_id, norm_key FROM ref_merge WHERE deezer_id = ? ORDER BY seq DESC", (number,)):
        survivor = _survivor(conn, gone["into_id"])
        if survivor is not None and (gone["norm_key"] == key or _same_names(item, survivor)):
            return survivor
    return None


#: The kinds of evidence [candidates] yields, strongest first: the ids of live refs, the ids of merged ones, the artist + title + length of live refs, then of merged ones.
TIER_IDS = "ids"
TIER_MERGED_IDS = "merged ids"
TIER_NAME = "name"
TIER_MERGED_NAME = "merged name"


def candidates(conn: sqlite3.Connection, item: dict[str, Any]) -> Iterator[tuple[str, sqlite3.Row]]:
    """Every ref a described song may be, as `(tier of evidence, the ref)`, the strongest evidence first, lazily (a caller that takes only the first does only the
    queries up to it). **This is the ONE definition of "which ref does this description name"**: [find] is its first row, and the rehome of P2-25 slice 4 asks for all
    the refs of the first tier (`matches`) so that it never has a second copy of the rule.

    A ref that was merged into another (N-11) is still found, as the survivor: the same song described the way the deleted ref was (the music server's tags list the
    artists as one string and the length a few seconds off) must not make the duplicate again. The order is the strength of the evidence: the ids of live refs, the ids
    of merged ones, then the artist + title + length of live refs, then of merged ones.

    **A song whose artist is the placeholder for "nobody" ("Unknown Artist", N-26) is found by its ids and by nothing else**: the name of two different nameless songs
    is the same string, so matching it would put the second song on the first one's ref, with the first one's audio, for good."""
    ids = (("isrc", item["isrc"]), ("deezer_id", item["deezer_id"]), ("ytm_video_id", item["ytm_video_id"]))
    for column, value in ids:
        if value:
            row = conn.execute(f"SELECT * FROM song_ref WHERE {column} = ?", (value,)).fetchone()  # noqa: S608 - fixed column names
            if row is not None and (column != "deezer_id" or _same_names(item, row)):
                yield TIER_IDS, row
    for column, value in ids:
        if value:
            merged = _merged_by_number(conn, item, value) if column == "deezer_id" else _find_merged(conn, column, value)
            if merged is not None:
                yield TIER_MERGED_IDS, merged
    if is_unknown_artist(item["artists"][0]):
        return  # no name to go by (the live refs and the tombstones below are both read by name)
    key = norm_key(item["artists"][0], item["title"])
    for row in conn.execute("SELECT * FROM song_ref WHERE norm_key = ? ORDER BY created_at", (key,)):
        if _compatible(row, item["duration_ms"]):
            yield TIER_NAME, row
    # The length is compared with the DELETED ref's own (kept in `ref_merge`), not with the survivor's, which may be seconds off.
    for gone in conn.execute("SELECT into_id, duration_ms FROM ref_merge WHERE norm_key = ? ORDER BY seq", (key,)):
        if _compatible(gone, item["duration_ms"]):
            survivor = _survivor(conn, gone["into_id"])
            if survivor is not None:
                yield TIER_MERGED_NAME, survivor


def find(conn: sqlite3.Connection, item: dict[str, Any]) -> sqlite3.Row | None:
    """The ref a described song already has, or `None`: the first of [candidates] (the strongest evidence, then the oldest ref)."""
    for _tier, row in candidates(conn, item):
        return row
    return None


def matches(conn: sqlite3.Connection, item: dict[str, Any]) -> list[sqlite3.Row]:
    """Every ref of the FIRST tier of evidence that names this description (`[]` when none does): `find` answers the first of them. When the strongest evidence is an
    id, only the refs that id names count (a ref that merely has the same name is not this recording); when it is the name, every live ref with that name and a
    compatible length counts (two refs of one song are two answers, neither is wrong). Used to ask "is THIS ref one of the answers" (P2-25 slice 4)."""
    answers: list[sqlite3.Row] = []
    first: str | None = None
    for tier, row in candidates(conn, item):
        if first is None:
            first = tier
        elif tier != first:
            break
        answers.append(row)
    return answers


#: How far a list's length may be from the library file's own before they are not taken for one song: a listing (an import's, a phone's export) is
#: 1 to 12 s off a file's (N-11), so the ref match's 3 s would never find the songs the Host already owns.
LIBRARY_LISTING_TOLERANCE_MS = 15_000


def library_copy(
    conn: sqlite3.Connection, item: dict[str, Any], *, tolerance_ms: int = LIBRARY_LISTING_TOLERANCE_MS
) -> sqlite3.Row | None:
    """The ref of a song the server's own library already holds a file of, for a description that came from a list (an import, REQ-IMP-03), or `None`.
    The music server's strongest identity first (ISRC exactly), else artist + title + version with the CLOSEST length inside [tolerance_ms]: a listing's
    length is not a file's own (1 to 12 s off, N-11), so the 3 s rule of [find] would miss the very songs the library has. Two refs equally close with
    DIFFERENT lengths are no answer (`None`: a wrong permanent link is worse than one more download), while twins of one recording (one length) are.
    A ref whose file the music server does not have an id of is no copy: nothing could play it. It creates nothing and changes nothing."""
    if item["isrc"]:
        row = conn.execute(
            "SELECT r.* FROM song_ref r WHERE r.isrc = ? AND EXISTS (SELECT 1 FROM song_file f WHERE f.ref = r.id AND f.navidrome_song_id IS NOT NULL)"
            " ORDER BY r.created_at LIMIT 1",
            (item["isrc"],),
        ).fetchone()
        if row is not None:
            return row if isinstance(row, sqlite3.Row) else None
    if is_unknown_artist(item["artists"][0]):
        return None  # no name to go by (the same rule as [candidates])
    # The credit as written is tried first (a library tagged with the whole string), then its first name: a list often
    # says "Artist feat. Guest" where the file is tagged "Artist" (the cut is textnorm.artist_parts, the one definition).
    length = item["duration_ms"]
    for name in dict.fromkeys([item["artists"][0], *artist_parts(item["artists"][0])[:1]]):
        rows: list[sqlite3.Row] = conn.execute(
            "SELECT r.* FROM song_ref r WHERE r.norm_key = ? AND EXISTS (SELECT 1 FROM song_file f WHERE f.ref = r.id AND f.navidrome_song_id IS NOT NULL)"
            " ORDER BY r.created_at, r.id",
            (norm_key(name, item["title"]),),
        ).fetchall()
        if not rows:
            continue
        if length is None:
            return rows[0]  # nothing tells them apart: the oldest ref, as the merge's survivor is

        def distance(row: sqlite3.Row) -> int:
            known = row["duration_ms"]
            return tolerance_ms if known is None else abs(int(known) - length)  # an unknown length fits, but a known one wins

        fitting = [row for row in rows if distance(row) <= tolerance_ms]
        if fitting:
            best = min(distance(row) for row in fitting)
            closest = [row for row in fitting if distance(row) == best]
            if len({row["duration_ms"] for row in closest}) > 1:
                return None  # two different lengths are equally close: a coin flip would be a wrong permanent link
            return closest[0]
    return None


def names_ref(conn: sqlite3.Connection, ref_id: str, item: dict[str, Any]) -> bool:
    """Could this description be THIS ref's song, by ANY evidence: the ref is an answer of any tier of [candidates] (the strongest tier included: a ref that merely has the
    same name is a plausible answer next to the ref an id names), or its own artist and title are the description's (`norm_key`) **whatever its length says**. The rehome of
    P2-25 slice 4 asks this before it takes a file off a ref: when the file's own ref also fits the tags, the tags do not prove the file is in the wrong place, and a wrong
    move is worse than none (it leaves the people who liked that ref with a song that has no file, and two refs that share no file are never merged).

    The length is left out of the second test on purpose: a ref whose length was filled in after its file was attached (the catalogue's, a few seconds or a minute off) is
    not an answer of `candidates` to the tags it was made from, and that is exactly the ref a file must not be moved away from on that ground alone. A ref whose key is the
    description's may therefore be a different recording of the same song (a live version, a longer cut): the file stays and the ref is judged by nobody; its cost is
    the rehome's (docs/18, "the rehome")."""
    if any(str(row["id"]) == ref_id for _tier, row in candidates(conn, item)):
        return True
    if is_unknown_artist(item["artists"][0]):
        return False  # no name to go by
    row = conn.execute("SELECT norm_key FROM song_ref WHERE id = ?", (ref_id,)).fetchone()
    return row is not None and bool(row["norm_key"]) and row["norm_key"] == norm_key(item["artists"][0], item["title"])


def lead_artist(artists: object) -> str:
    """The first artist of a stored (JSON) or described list of artists, as the name key reads it."""
    if isinstance(artists, str):
        try:
            artists = json.loads(artists)
        except ValueError:
            return ""
    return str(artists[0]) if isinstance(artists, list) and artists else ""


def _same_artist(a: str, b: str) -> bool:
    """The same artist as the name key compares them: the keys are equal and say something (two names that fold to nothing are never "the same": `!!!` is
    not `???`, and before P2-25 every two non-Latin artists were `'' == ''`)."""
    key = artist_key(a)
    return bool(key) and key == artist_key(b)


def facts_to_fill(
    *,
    have_basis: str | None,
    have_uploader: str | None,
    have_artist: str,
    have_video: str | None,
    basis: str | None,
    uploader: str | None,
    artist: str,
    video: str | None,
) -> dict[str, str]:
    """The fact columns (`artist_basis`, `uploader`) a reading may FILL on a ref, as `{column: value}` (N-26 slice 2). ONE rule for both places that
    describe a ref a second time: a song described again (`_enrich`) and two refs of one file merged (`refmerge`). `have_*` is what the ref holds (the
    video it will hold once this description or merge has filled the ids), the rest is the reading.

    **Facts are only ever FILLED, never rewritten.** A set basis or uploader is never changed, by a stronger reading (a Topic upload after a personal one)
    or a weaker one: the design (section 4) fills a NULL basis only when the artist agrees and says nothing of an upgrade, and an upgrade is not a fact
    column on its own, it goes with the artist, title and key the facts describe (the repair of stored rows, slice 5; N-28 for the catalogue's answer).

    * The **basis** is a fact about the ref's artist, so it is filled only when the reading names the SAME artist (as the name key compares them).
    * A reading that says `channel` or `unknown` is a fact about THAT UPLOAD, so it is filled only when the ref plays from the very video the reading
      came from. Otherwise a real performer's catalogue ref (NULL: a performer) found by name for an upload on the band's own channel would be downgraded,
      and the finders would then never look for its picture or its cover. `declared` and `title` name a performer and need no video.
    * The **uploader** is the channel of the UPLOAD the ref was made from. A NEW ref stores it whatever the video (the design: "the channel's name, when
      the song came from an upload"; a removed upload has no video id and a title that names its performer, which is exactly the row that needs it).
      A ref FOUND takes it only when it plays from the very video the reading came from, whatever the artist: another upload's channel is not
      attributed to a ref that was not made from it (it is what the repair of slice 5 needs to recognise a ref filed under its channel)."""
    updates: dict[str, str] = {}
    same_video = video is not None and have_video == video
    if (
        basis is not None
        and have_basis is None
        and _same_artist(have_artist, artist)
        and (basis not in NOT_PERFORMERS or same_video)
    ):
        updates["artist_basis"] = basis
    if uploader and have_uploader is None and same_video:
        updates["uploader"] = uploader
    return updates


class ReleaseFacts(Protocol):
    """What the catalogue said of the release a song is on and of the song's place on it (`album_finder.Match` is one): the shape `release_facts_to_fill` reads."""

    @property
    def deezer_id(self) -> str: ...

    @property
    def isrc(self) -> str | None: ...

    @property
    def album(self) -> str: ...

    @property
    def year(self) -> int | None: ...

    @property
    def track_no(self) -> int | None: ...

    @property
    def disc_no(self) -> int | None: ...

    @property
    def cover(self) -> str | None: ...


def release_facts_to_fill(conn: sqlite3.Connection, row: sqlite3.Row, found: ReleaseFacts) -> dict[str, Any]:
    """The columns of a song's row the catalogue's RELEASE may FILL, as `{column: value}` (N-34 slice 2): ONE rule for the album pass, the keeper's new keeps
    (slice 3) and the repair (slice 5), next to [facts_to_fill].

    **Fill only, never rewrite**: a song's identity is its id (likes, playlist entries and the kept file point at it), and a stamped album is effectively
    permanent (the repair files the song by it). So a column is written only where the row has none: the album when it has none or the music server's
    placeholder (`is_placeholder_album`), the track number, the disc, the year, the picture (only the catalogue's own host: `cover_url_ok`), and the two ids
    (`isrc`, `deezer_id`) only when no OTHER song holds them (the unique indexes would refuse the write; `album_finder` already says HELD for such a pair, this
    is the second layer).

    **Nothing of another release.** A row that already has a REAL album is the song of THAT release: the album is its own (an import gave it), and the track
    number, the year and the picture of the catalogue's release would describe another one, so when the two albums are not one release (`catalogue.release_key`:
    a deluxe edition is its original) NOTHING is written, ids included: the row never said it was this recording. The title, the artists, the key and the
    album artist are never written."""
    if is_placeholder_album(found.album):
        return {}  # a release called `Unknown Album` is the music server's word for no album: nothing of it is a fact to write
    have = row["album"]
    placeholder = is_placeholder_album(have)
    if not placeholder and release_key(str(have)) != release_key(found.album):
        return {}
    updates: dict[str, Any] = {}
    if placeholder:
        album = _clean(found.album)
        if album is not None:
            updates["album"] = album
    for column, value in (("track_no", found.track_no), ("disc_no", found.disc_no), ("year", found.year)):
        if value is not None and row[column] is None:
            updates[column] = value
    if row["cover_url"] is None and cover_url_ok(found.cover):
        updates["cover_url"] = found.cover
    for column, ident in (("deezer_id", found.deezer_id), ("isrc", found.isrc)):
        if ident and row[column] is None:
            taken = conn.execute(f"SELECT 1 FROM song_ref WHERE {column} = ? AND id != ?", (ident, row["id"])).fetchone()  # noqa: S608 - fixed column names
            if taken is None:
                updates[column] = ident
    return updates


def forget_placeholder_album(row: sqlite3.Row) -> dict[str, Any]:
    """`{"album": None}` for a row whose album is the music server's placeholder (`[Unknown Album]`) or blank, else nothing. The 595 literals on the owner's server
    were written by the library scan before the N-11 guard; the placeholder says "no album" and so does NULL, and the album pass writes NULL for every song it
    asks about, found or not (the phones are told by the caller). A real album, an album that merely STARTS like the placeholder, and NULL are left alone."""
    have = row["album"]
    return {"album": None} if isinstance(have, str) and is_placeholder_album(have) else {}


#: The columns `candidates` finds a ref by: its length (the name tier compares it) and its three ids. A description may fill them like any other gap (a scan, a phone), but
#: a caller whose NEXT decision reads them must not write them itself (`resolve_keeping_identity`, the rehome).
IDENTITY_COLUMNS = ("duration_ms", "isrc", "deezer_id", "ytm_video_id")


def _enrich(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    item: dict[str, Any],
    basis: str | None = None,
    uploader: str | None = None,
    *,
    fill_identity: bool = True,
) -> sqlite3.Row:
    """What the ref lacked and this description knows is added (an id another ref already owns is never taken from it). The artist, the title and the
    key are never rewritten (identity: likes, playlists and the kept file point at the ref); the facts only fill (`facts_to_fill`). With [fill_identity] off the length and the
    ids (`IDENTITY_COLUMNS`) are left as they are: the rest still fills."""
    updates: dict[str, Any] = {}
    for column in ("album", "album_artist", "track_no", "disc_no", "year", "duration_ms", "mbid", "cover_url", "thumb_url"):
        if column in IDENTITY_COLUMNS and not fill_identity:
            continue
        if row[column] is None and item[column] is not None:
            if column == "album" and is_placeholder_album(item[column]):
                continue  # "[Unknown Album]" says there is no album: a ref without one stays without (N-11)
            updates[column] = item[column]
    for column in ("isrc", "deezer_id", "ytm_video_id") if fill_identity else ():
        value = item[column]
        if value and row[column] is None:
            taken = conn.execute(f"SELECT 1 FROM song_ref WHERE {column} = ?", (value,)).fetchone()  # noqa: S608 - fixed column names
            if taken is None:
                updates[column] = value
    if item["explicit"] and not row["explicit"]:
        updates["explicit"] = 1
    updates.update(
        facts_to_fill(
            have_basis=row["artist_basis"],
            have_uploader=row["uploader"],
            have_artist=lead_artist(row["artists"]),
            have_video=updates.get("ytm_video_id", row["ytm_video_id"]),
            basis=basis,
            uploader=uploader,
            artist=item["artists"][0],
            video=item["ytm_video_id"],
        )
    )
    if not updates:
        return row
    assignments = ", ".join(f"{column} = ?" for column in updates)
    conn.execute(f"UPDATE song_ref SET {assignments} WHERE id = ?", (*updates.values(), row["id"]))  # noqa: S608 - fixed column names
    if "ytm_video_id" in updates:
        clear_missing(conn, row["id"])  # somebody knows an upload of this song: what was remembered about its absence is void
    return conn.execute("SELECT * FROM song_ref WHERE id = ?", (row["id"],)).fetchone()  # type: ignore[no-any-return]


def resolve(
    conn: sqlite3.Connection, raw: object, *, artist_basis: str | None = None, uploader: str | None = None
) -> dict[str, Any]:
    """Finds or makes the ref for a described song; the same song described twice (or by two people) is one ref.

    [artist_basis] and [uploader] are how the importer read an upload (N-26, `imports/uploads.py`): see `artist_basis.py`. They are keyword arguments, **never
    part of the description** (`parse_item` is shared with phones: a client cannot mark itself `declared`). A new ref stores them; a ref found keeps its
    artist, title and key and takes a missing fact only by the rule of [facts_to_fill]. A basis nobody knows is a mistake of the importer and is refused."""
    return _resolve(conn, raw, artist_basis, uploader, fill_identity=True)


def resolve_keeping_identity(conn: sqlite3.Connection, raw: object) -> dict[str, Any]:
    """[resolve] for a caller whose NEXT decision reads the length and the ids of a ref (`IDENTITY_COLUMNS`): a ref that is FOUND keeps them whatever the description says,
    and every other gap still fills; a ref that is MADE is described in full (it cannot disagree with anything). The rehome of P2-25 slice 4 re-points a file onto a song with
    this, so that the move does not change what the next file of the same pass is judged by (`rehome.py`).
    STOP-GAP(P2-25 one-shot-repair; remove after 0.1.0): its only caller is the rehome; it goes with it (N-36), and `IDENTITY_COLUMNS`, the `fill_identity` switch of `_enrich`
    and `_resolve`, and the `alive` filter of `ensure_one_preferred` with it."""
    return _resolve(conn, raw, None, None, fill_identity=False)


def _resolve(
    conn: sqlite3.Connection, raw: object, artist_basis: str | None, uploader: str | None, *, fill_identity: bool
) -> dict[str, Any]:
    if artist_basis is not None and not is_known_basis(artist_basis):
        raise ValueError(f"unknown artist basis {artist_basis!r}; one of {', '.join(BASES)}")
    item = parse_item(raw)
    cleaned_uploader = _clean(uploader, 200) if uploader else None
    row = find(conn, item)
    if row is None:
        ref_id = new_id("sr")
        for column in ("isrc", "deezer_id", "ytm_video_id"):
            # A description that carries an id some other ref owns has been matched above; this only guards a race.
            if item[column] and conn.execute(f"SELECT 1 FROM song_ref WHERE {column} = ?", (item[column],)).fetchone():  # noqa: S608
                item[column] = None
        conn.execute(
            "INSERT INTO song_ref (id, title, artists, album, album_artist, track_no, disc_no, year, duration_ms, isrc, mbid, deezer_id,"
            " ytm_video_id, cover_url, thumb_url, explicit, norm_key, created_at, artist_basis, uploader)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                ref_id,
                item["title"],
                json.dumps(item["artists"], ensure_ascii=False),
                item["album"],
                item["album_artist"],
                item["track_no"],
                item["disc_no"],
                item["year"],
                item["duration_ms"],
                item["isrc"],
                item["mbid"],
                item["deezer_id"],
                item["ytm_video_id"],
                item["cover_url"],
                item["thumb_url"],
                item["explicit"],
                norm_key(item["artists"][0], item["title"]),
                now_ms(),
                artist_basis,
                cleaned_uploader,
            ),
        )
        row = conn.execute("SELECT * FROM song_ref WHERE id = ?", (ref_id,)).fetchone()
    else:
        row = _enrich(conn, row, item, artist_basis, cleaned_uploader, fill_identity=fill_identity)
    return row_to_ref(conn, row)


def remember_video(conn: sqlite3.Connection, ref_id: str, video_id: str, *, replacing: str | None = None) -> bool:
    """A play found the upload of this song: the next play needs no search. An upload another ref already owns is never taken from it.

    With [replacing] (N-13) the ref's own upload turned out to be gone and a search found another: that dead id is replaced, and only that one. The dead
    id stays in the column until a live one replaces it, on purpose: a phone's description of an imported song carries the same dead id, and writing it
    into an empty column would void what the server remembers about the song."""
    cursor = conn.execute(
        "UPDATE song_ref SET ytm_video_id = ? WHERE id = ? AND (ytm_video_id IS NULL OR ytm_video_id = ?)"
        " AND NOT EXISTS (SELECT 1 FROM song_ref WHERE ytm_video_id = ?)",
        (video_id, ref_id, replacing, video_id),
    )
    if cursor.rowcount:
        clear_missing(conn, ref_id)  # an upload was found: the song is not missing
    return bool(cursor.rowcount)


_MISSING_COLUMNS = "missing_reason, missing_at, missing_tried_at, missing_rev"


def remember_missing(conn: sqlite3.Connection, ref_id: str, reason: str, *, now: int | None = None) -> None:
    """The source ANSWERED no about this song (N-13, `missing.py`): remembered for a window. `missing_at` is when it was first learned and stays across
    later tries; `missing_tried_at` is this try. **The files feed is not told**: it is the phone's index of what the server KEEPS, a ref that has no file
    is not its business (300 songs of an import that were not found would be 300 rows to write and retire on every phone), and the phone reads the mark
    from the ref it resolves and from `POST refs/unavailable`."""
    if reason not in missing.REASONS:
        raise ValueError(f"not a reason a song is missing: {reason!r}")
    at = now_ms() if now is None else now
    conn.execute(
        "UPDATE song_ref SET missing_reason = ?, missing_at = COALESCE(missing_at, ?), missing_tried_at = ?, missing_rev = ? WHERE id = ?",
        (reason, at, at, missing.MATCHER_REVISION, ref_id),
    )


def clear_missing(conn: sqlite3.Connection, ref_id: str) -> bool:
    """The song was found (an upload, a file): what was remembered about its absence is void."""
    cursor = conn.execute(
        "UPDATE song_ref SET missing_reason = NULL, missing_at = NULL, missing_tried_at = NULL, missing_rev = NULL"
        " WHERE id = ? AND missing_reason IS NOT NULL",
        (ref_id,),
    )
    return bool(cursor.rowcount)


def _verdict_of(conn: sqlite3.Connection, row: sqlite3.Row | None, at: int) -> dict[str, Any] | None:
    """What this ref remembers about being impossible to get, as the API shows it (`missing.public`): `None` for no row, a song the server keeps (it has a
    file: it plays, whatever an old memory says) and a memory that is no longer believed."""
    if row is None or conn.execute("SELECT 1 FROM song_file WHERE ref = ? LIMIT 1", (row["id"],)).fetchone() is not None:
        return None
    return missing.public(missing.standing_of(row, at))


def unavailable_for(
    conn: sqlite3.Connection, raw_songs: Sequence[object], *, now: int | None = None
) -> list[dict[str, Any] | None]:
    """For each described song, in order: what the server remembers about it being impossible to get (`missing.public`), or `None`. A read: no ref is made
    for a song the server has not seen, and a song the server keeps (it has a file) is never unavailable. A description that cannot be read answers
    `None`, as one that matches nothing does: the question is about songs, not about the asker's mistakes."""
    at = now_ms() if now is None else now
    answers: list[dict[str, Any] | None] = []
    for raw in raw_songs:
        try:
            row = find(conn, parse_item(raw))
        except ApiError:
            answers.append(None)
            continue
        answers.append(_verdict_of(conn, row, at))
    return answers


def unavailable_for_ids(
    conn: sqlite3.Connection, raw_ids: Sequence[object], *, now: int | None = None
) -> list[dict[str, Any] | None]:
    """The same answer for songs the asker names by ref id: the rows of a phone's own library are refs, so it has the exact identity and needs no
    description of the song (B-128: a library row, a playlist entry, a liked song). An id that was merged into another (N-11) answers for the survivor,
    as every route that takes a song id from a client does; an id that is not one, or that no ref has, answers `None`. A read, like [unavailable_for]."""
    at = now_ms() if now is None else now
    texts = [raw for raw in raw_ids if isinstance(raw, str)]
    live = canonical_many(conn, texts)
    answers: list[dict[str, Any] | None] = []
    for raw in raw_ids:
        row = conn.execute("SELECT * FROM song_ref WHERE id = ?", (live[raw],)).fetchone() if isinstance(raw, str) else None
        answers.append(_verdict_of(conn, row, at))
    return answers


def file_holders(conn: sqlite3.Connection, song_ids: Sequence[str]) -> dict[str, sqlite3.Row]:
    """The row of `song_file` that holds each of these ids of the music server, whichever ref it is attached to. A file belongs to ONE ref, and
    the row says which: it was attached on purpose (the keeper saved it for that ref), so it is more reliable than what the file's tags say.
    An id several refs hold (what the scan made before N-11) answers with the oldest row, the one that was attached first.

    Only the id is used, never the path: the music server lists a file at a path it builds from the tags (`JAY-Z/[Unknown Album]/Empire State Of
    Mind.opus`), the keeper saved it at its own (`Encore/JAY-Z/Singles/Empire State Of Mind.opus`), so the two never compare equal (N-11)."""
    holders: dict[str, sqlite3.Row] = {}
    wanted = [i for i in dict.fromkeys(song_ids) if i]
    for start in range(0, len(wanted), _ID_CHUNK):
        chunk = wanted[start : start + _ID_CHUNK]
        marks = ",".join("?" * len(chunk))
        for row in conn.execute(
            f"SELECT id, ref, navidrome_song_id, path FROM song_file WHERE navidrome_song_id IN ({marks}) ORDER BY added_at, rowid",  # noqa: S608
            chunk,
        ):
            holders.setdefault(row["navidrome_song_id"], row)
    return holders


def ensure_one_preferred(
    conn: sqlite3.Connection, ref_id: str, *, alive: Callable[[str | None, int], bool] | None = None
) -> None:
    """A ref that holds any file has exactly ONE preferred one: the one it has, or the newest when it has none or several (the rule of a merge, `refmerge`, and of a
    file that moves to another song, `rehome`). A ref with no file is left alone. With [alive] (`link_listing.Listing.alive`: the music server's id and when the row was
    added) only the files that pass the test are chosen from, so a pass that only adds never makes the song play a row the next pass that prunes removes; a ref with
    no such file is left alone too."""
    rows = conn.execute(
        "SELECT id, preferred, navidrome_song_id, added_at FROM song_file WHERE ref = ? ORDER BY preferred DESC, added_at DESC, rowid DESC",
        (ref_id,),
    ).fetchall()
    if alive is not None:
        rows = [row for row in rows if alive(row["navidrome_song_id"], row["added_at"])]
    if rows and sum(row["preferred"] for row in rows) != 1:
        conn.execute("UPDATE song_file SET preferred = (id = ?) WHERE ref = ?", (rows[0]["id"], ref_id))


def touch_file(conn: sqlite3.Connection, ref_id: str) -> int:
    """The song's file changed: the feed of the server's files (`GET /library/files`) will say so."""
    cursor = conn.execute("INSERT INTO file_log (ref, at) VALUES (?, ?)", (ref_id, now_ms()))
    return int(cursor.lastrowid or 0)


def attach_file(
    conn: sqlite3.Connection,
    ref_id: str,
    *,
    navidrome_song_id: str | None,
    path: str | None,
    codec: str | None,
    bitrate_kbps: int | None,
    source: str = "library",
    meta: dict[str, Any] | None = None,
    audio_key: str | None = None,
    audio_key_size: int | None = None,
    path_real: bool = False,
) -> str:
    """The server has (or now keeps) a copy of this song. **[path_real] says [path] is where the file really lies** (the keeper placed it): it then WINS over a path the row already has (the scanner's
    is the music server's tag-built one, N-53), and the row is marked checked. The scanner never says so: a path it stores is unverified, and never overwrites one the row has. [audio_key] (with the size it was taken at) is the keeper's own, made from the file it just placed (`audio_key.py`). Replacing a file changes only this: likes and playlists never move.
    Attaching what is already attached changes nothing (and writes nothing to the feed), so a scan can run as often as it likes."""
    if not ref_exists(conn, ref_id):
        raise ApiError("not_found", "That song is not known to this server.")
    meta_json = json.dumps(meta, separators=(",", ":"), sort_keys=True) if meta else None
    clear_missing(conn, ref_id)  # the server has a file of this song now: whatever was remembered about its absence is void
    existing = conn.execute(
        "SELECT id, navidrome_song_id, path, path_real, source, codec, bitrate_kbps, meta, audio_key, audio_key_size FROM song_file WHERE ref = ?"
        " AND ((navidrome_song_id IS NOT NULL AND navidrome_song_id = ?) OR (? = 1 AND path_real = 1 AND path IS NOT NULL AND path = ?))",
        # A path is a way to find the row of the same file only when it is a REAL place on both sides (N-53): the music server builds a library song's path from its TAGS, so two copies of one song (two
        # folders, the same tags) report one path, and matching by it made the second copy take the first copy's row and overwrite its id, every pass.
        (ref_id, navidrome_song_id, 1 if path_real and path else 0, path),
    ).fetchone()
    if existing is not None:
        changed = False
        # The keeper's own link (it says where the file really is) takes over a row the scanner made first: the place, the mark AND the source, so the row is the kept file it is (the keeper's own-file
        # lookups and the repairs select `source = 'youtube'`). Only the keeper writes that source, and it links only files under its own folder.
        keepers = bool(path_real and path)
        place, checked = (path, 1) if keepers else (existing["path"] or path, existing["path_real"])
        merged = (
            navidrome_song_id or existing["navidrome_song_id"],
            place,
            checked,
            source if keepers else existing["source"],
            codec or existing["codec"],
            bitrate_kbps if bitrate_kbps is not None else existing["bitrate_kbps"],
            meta_json or existing["meta"],
        )
        if merged != (
            existing["navidrome_song_id"],
            existing["path"],
            existing["path_real"],
            existing["source"],
            existing["codec"],
            existing["bitrate_kbps"],
            existing["meta"],
        ):
            conn.execute(
                "UPDATE song_file SET navidrome_song_id = ?, path = ?, path_real = ?, source = ?, codec = ?, bitrate_kbps = ?, meta = ? WHERE id = ?",
                (*merged, existing["id"]),
            )
            changed = True
        if audio_key is not None and (audio_key, audio_key_size) != (existing["audio_key"], existing["audio_key_size"]):
            conn.execute(
                "UPDATE song_file SET audio_key = ?, audio_key_size = ? WHERE id = ?", (audio_key, audio_key_size, existing["id"])
            )
            changed = changed or audio_key != (
                existing["audio_key"] or ""
            )  # the same key at another size (a tag rewrite) tells no phone anything
        if changed:
            touch_file(conn, ref_id)
        return str(existing["id"])
    file_id = new_id("sf")
    conn.execute("UPDATE song_file SET preferred = 0 WHERE ref = ?", (ref_id,))
    conn.execute(
        "INSERT INTO song_file (id, ref, navidrome_song_id, path, path_real, codec, bitrate_kbps, source, preferred, added_at, meta, audio_key, audio_key_size)"
        " VALUES (?,?,?,?,?,?,?,?,1,?,?,?,?)",
        (
            file_id,
            ref_id,
            navidrome_song_id,
            path,
            1 if path_real and path else 0,
            codec,
            bitrate_kbps,
            source,
            now_ms(),
            meta_json,
            audio_key,
            audio_key_size,
        ),
    )
    touch_file(conn, ref_id)
    return file_id
