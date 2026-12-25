"""Higher-quality songs, the "Yours" state (P4-04, docs/35): the Host runs slskd, Encore asks it for one song the Host picked and adds a checked copy.

One row of `lossless_want` per song is the whole memory, so a restart carries on where it was:

    queued -> searching -> downloading -> checking -> adding -> done
                  ^            |              |
                  +------ the next person who shares it ------+          or  failed, with one plain sentence

[Lossless.step] moves the one request in hand as far as it can go **without waiting** for slskd or the music server; [LosslessWorker] calls it every couple of seconds.
One song is in hand at a time: Soulseek is a shared network, and this is a person's own slskd.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import library, refs
from ..addons.lossless import ADDON
from ..audio_key import audio_key_of
from ..db import Database
from ..errors import ApiError
from ..host_settings import HostSettings, addon_key
from ..ids import now_ms
from ..keeper.keeper import KEPT_FOLDER
from ..keeper.placement import DURATION_TOLERANCE_MS
from ..navidrome import NavidromeClient, file_meta
from ..place import on_disk
from ..real_paths import Places
from ..textnorm import fold, mentions_version, title_key, words
from .album_tags import album_tags
from .deliver import PART_PREFIX, LibraryProblem, add_to_library
from .folders import holds_more_than_downloads
from .slskd import Busy, NotAllowed, Slskd, SlskdProblem, Unreachable, clean_address, clean_key
from .slskd import Refused as KeyRefused
from .sound import fingerprint, same_sound
from .verify import MAX_BYTES, Refused, Wanted, verify

log = logging.getLogger("encore_server.lossless")

ADDRESS_KEY = "lossless.address"
SECRET_KEY = "lossless.key"

NO_OWN_COPY = "Encore could not read your own copy of this song, so a new one could not be compared with it. Nothing was added."
#: Endings that are lossless, and ones that are not. Anything else (an `.m4a` can be either) is counted as unknown rather than guessed.
LOSSLESS = frozenset({"flac", "wav", "aiff", "aif", "ape", "wv", "alac", "dsf", "dff", "tta"})
LOSSY = frozenset({"mp3", "ogg", "oga", "opus", "aac", "wma", "mpc"})

ACTIVE = ("queued", "searching", "downloading", "checking", "adding")

#: slskd's own searches end after about 15 seconds. After this long Encore tells it to stop and takes what there is.
SEARCH_STOP_S = 40
#: ... and after this long it gives up on the search altogether.
SEARCH_GIVE_UP_S = 90
#: A download slskd calls finished may still be on its way from the incomplete folder to the downloads folder.
MOVE_S = 120
#: A download that has not moved for this long is given up, and the next person is asked.
STALL_S = 15 * 60
#: The longest one request may take in all.
TOTAL_S = 3 * 3600
#: How long slskd may stay busy (it takes one search at a time) before a request that has not started is given up.
BUSY_S = 10 * 60
#: How long to wait for the music server to list the new file.
ADD_S = 20 * 60
#: How many people are tried for one request.
MAX_CANDIDATES = 3
#: How far a search answer's length (whole seconds) may be from the song's.
LENGTH_SLACK_MS = DURATION_TOLERANCE_MS + 1000


@dataclass(frozen=True)
class Check:
    """One thing the page says: whether it is all right and the sentence."""

    ok: bool
    words: str


# ------------------------------------------------------------------ what a search gives back (everything in it is a stranger's text)


def _name_parts(filename: str) -> list[str]:
    return [part for part in filename.replace("\\", "/").split("/") if part]


def _word_set(text: str) -> set[str]:
    return set(words(fold(text)))


def candidates(answers: list[dict[str, Any]], ref: dict[str, Any], limit: int = MAX_CANDIDATES) -> list[dict[str, Any]]:
    """Who to ask, best first: a `.flac` whose name carries the song and the artist, of about the right length, from a person with a free slot and a short queue.
    This only chooses what to download: what arrives is checked again, from its own bytes (`verify.py`)."""
    title_words = set(title_key(ref["title"]).split())
    artist_words = _word_set(ref["artists"][0])
    version = mentions_version(ref["title"]) | mentions_version(str(ref.get("album") or ""))
    wanted_ms = ref.get("durationMs")
    found: list[tuple[tuple[int, int, int], dict[str, Any]]] = []
    for answer in answers:
        username = answer.get("username")
        files = answer.get("files")
        if not isinstance(username, str) or not username or len(username) > 200 or not isinstance(files, list):
            continue
        best: tuple[tuple[int, int, int], dict[str, Any]] | None = None
        for file in files:
            if not isinstance(file, dict) or file.get("isLocked"):
                continue
            filename, size = file.get("filename"), file.get("size")
            if not isinstance(filename, str) or len(filename) > 1000 or not isinstance(size, int) or not 0 < size <= MAX_BYTES:
                continue
            parts = _name_parts(filename)
            if not parts or not parts[-1].lower().endswith(".flac"):
                continue
            stem = parts[-1][: -len(".flac")]
            if not title_words or not title_words <= _word_set(stem):
                continue
            if artist_words and not artist_words <= _word_set(" ".join(parts)):
                continue
            if mentions_version(stem) - version:
                continue
            length = file.get("length")
            if isinstance(length, (int, float)) and wanted_ms and abs(length * 1000 - wanted_ms) > LENGTH_SLACK_MS:
                continue
            rank = (
                0 if answer.get("hasFreeUploadSlot") else 1,
                _number(answer.get("queueLength")),
                -_number(answer.get("uploadSpeed")),
            )
            if best is None or rank < best[0]:
                best = (rank, {"username": username, "filename": filename, "size": size})
        if best is not None:
            found.append(best)
    found.sort(key=lambda pair: pair[0])
    return [candidate for _, candidate in found[:limit]]


def _number(value: object) -> int:
    return int(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


# ------------------------------------------------------------------ where slskd put it


def _walk(folder: Path, depth: int = 8, budget: int = 100_000) -> Iterator[os.DirEntry[str]]:
    """The ordinary files below [folder], links not followed."""
    waiting = [(str(folder), 0)]
    while waiting and budget > 0:
        path, level = waiting.pop()
        try:
            entries = list(os.scandir(path))
        except OSError:
            continue
        for entry in entries:
            budget -= 1
            if entry.is_dir(follow_symlinks=False):
                if level < depth:
                    waiting.append((entry.path, level + 1))
            elif entry.is_file(follow_symlinks=False):
                yield entry


def find_download(folder: Path, filename: str, size: int) -> Path | None:
    """The file slskd saved for [filename] of [size] bytes. **No path is ever built from the stranger's name**: the folder is looked through, and a file counts
    when its size is the same and its name is that name (slskd changes characters a disk does not take, and adds a number to a name that is taken)."""
    parts = _name_parts(filename)
    if not parts:
        return None
    wanted = "".join(words(fold(parts[-1][:-5] if parts[-1].lower().endswith(".flac") else parts[-1])))
    best: tuple[float, str] | None = None
    for entry in _walk(folder):
        name = entry.name
        if not name.lower().endswith(".flac"):
            continue
        try:
            about = entry.stat(follow_symlinks=False)
        except OSError:
            continue
        if about.st_size != size or not "".join(words(fold(name[:-5]))).startswith(wanted):
            continue
        if best is None or about.st_mtime > best[0]:
            best = (about.st_mtime, entry.path)
    return Path(best[1]) if best else None


# ------------------------------------------------------------------ the service


class Lossless:
    def __init__(
        self,
        db: Database,
        music_dir: Path,
        downloads: Path | None,
        navidrome: NavidromeClient | None,
        *,
        on_changed: Callable[[dict[str, int]], None] | None = None,
        slskd_factory: Callable[[str, str], Slskd] | None = None,
        clock: Callable[[], float] = time.time,
        check_file: Callable[[Path, Wanted], object] = verify,
        min_free_gb: float = 10.0,
        places: Places | None = None,
        data_dir: Path | None = None,
        host_downloads: str = "",
        host_music: str = "",
        fingerprint_: Callable[..., list[int]] = fingerprint,
    ) -> None:
        self._db = db
        self._music = music_dir
        self._downloads = downloads
        self._navidrome = navidrome
        self._on_changed = on_changed
        self._slskd = slskd_factory or Slskd
        self._clock = clock
        self._check_file = check_file
        self._min_free_gb = min_free_gb
        #: The music server's native API: where a library file really lies (its other API builds a path from the tags, N-53).
        self._places = places
        #: What the download folder must not hold, and where the two folders lie on the computer (`folders.py`).
        self._data_dir = data_dir
        self._host_downloads = host_downloads
        self._host_music = host_music
        self._fingerprint = fingerprint_

    # ------------------------------------------------------------ the Host's two settings

    def _stored(self) -> tuple[str, str]:
        """The address and the key as one pair: read apart, a save in between could send the old key to the new address."""
        found = HostSettings(self._db).get_many(ADDRESS_KEY, SECRET_KEY)
        return found.get(ADDRESS_KEY, ""), found.get(SECRET_KEY, "")

    def configured(self) -> bool:
        return all(self._stored())

    def on(self) -> bool:
        return HostSettings(self._db).get(addon_key("lossless")) == "yours"

    def _client(self) -> Slskd | None:
        address, key = self._stored()
        return self._slskd(address, key) if address and key else None

    def connect(self, address: object, key: object, *, by: str) -> None:
        """Saves where slskd is and its key. A key that is saved is never sent to another address: a new address needs the key typed again."""
        cleaned = clean_address(address)
        if cleaned is None:
            raise ApiError("validation", "Enter slskd's address as it is typed in a browser, such as http://192.168.1.10:5030.")
        stored_address, stored_key = self._stored()
        if key is None or (isinstance(key, str) and not key.strip()):
            if not stored_key or cleaned != stored_address:
                raise ApiError("validation", "Enter the key as well. A saved key is never sent to a different address.")
            new_key = stored_key
        else:
            checked = clean_key(key)
            if checked is None:
                raise ApiError("validation", "That is not an slskd key: it is at least 8 characters with no spaces.")
            new_key = checked
        HostSettings(self._db).put_many({ADDRESS_KEY: cleaned, SECRET_KEY: new_key}, by)

    # ------------------------------------------------------------ what the page and the command say

    def connection(self) -> Check:
        client = self._client()
        if client is None:
            return Check(False, "Not connected yet: enter slskd's address and key.")
        try:
            status = client.status()
        except SlskdProblem as problem:
            return Check(False, str(problem))
        if not status.signed_in:
            return Check(False, "slskd answers, but it is not signed in to Soulseek. Sign it in from slskd's own page.")
        return Check(True, "Connected")

    def downloads_folder(self) -> Check:
        if self._downloads is None:
            return Check(
                False,
                "Encore cannot see slskd's download folder yet, so it cannot take the files. It is shared once, on the computer that runs Encore.",
            )
        if holds_more_than_downloads(
            self._downloads, music=self._music, data=self._data_dir, host_folder=self._host_downloads, host_music=self._host_music
        ):
            return Check(
                False,
                "The folder shared as slskd's download folder holds more than downloads (the whole disk, a system folder, your music folder or a folder around it), "
                "so Encore takes nothing from it. Share slskd's download folder alone.",
            )
        try:
            with os.scandir(self._downloads) as entries:
                next(entries, None)
        except OSError:
            return Check(
                False,
                "Encore cannot open the folder it was given as slskd's download folder. Check that it exists and can be read.",
            )
        return Check(True, "Encore can read slskd's download folder.")

    def library_folder(self) -> Check:
        folder = self._music / KEPT_FOLDER
        probe = folder if folder.is_dir() else self._music
        if probe.is_dir() and os.access(probe, os.W_OK):
            return Check(True, "Copies are added to the Encore folder inside your music folder.")
        return Check(False, "Encore cannot write into its folder inside your music folder, so it cannot add a copy.")

    def blocker(self) -> str | None:
        """Why a song cannot be asked for right now, or `None`."""
        if not self.on():
            return "Turn on Higher-quality songs first."
        if self._navidrome is None or not self._navidrome.configured:
            return "This server is not set up to talk to its music server, so it cannot add files."
        for check in (self.library_folder(), self.downloads_folder()):
            if not check.ok:
                return check.words
        connection = self.connection()
        return None if connection.ok else connection.words

    def status(self) -> dict[str, Any]:
        """Everything the page and `encore soulseek` show. Never the key, only whether one is saved."""
        address, key = self._stored()
        library_folder, downloads = self.library_folder(), self.downloads_folder()
        connection = self.connection()
        return {
            "on": self.on(),
            "riskText": ADDON.risk_text,
            "riskTextVersion": ADDON.risk_text_version,
            "address": address,
            "keySet": bool(key),
            "connection": {"ok": connection.ok, "words": connection.words},
            "downloads": {"ok": downloads.ok, "words": downloads.words},
            "library": {"ok": library_folder.ok, "words": library_folder.words},
            "downloadsCommand": "sudo encore soulseek downloads /path/to/slskd/downloads",
            "counts": self.counts(),
            "requests": self.requests(),
        }

    def counts(self) -> dict[str, int]:
        """Songs of the library (files the music server lists), by whether any of their files is lossless."""
        kinds: dict[str, set[str]] = {}
        with self._db.read() as conn:
            for row in conn.execute(
                "SELECT ref, lower(coalesce(json_extract(meta, '$.suffix'), codec, '')) AS suffix,"
                " coalesce(json_extract(meta, '$.bitRate'), bitrate_kbps, 0) AS rate FROM song_file WHERE navidrome_song_id IS NOT NULL"
            ):
                kinds.setdefault(row["ref"], set()).add(_kind(row["suffix"], row["rate"]))
        found = {"lossless": 0, "other": 0, "unknown": 0}
        for kind in kinds.values():
            found["lossless" if "lossless" in kind else "unknown" if "unknown" in kind else "other"] += 1
        return {**found, "total": len(kinds)}

    def find_songs(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        """Library songs with no lossless file yet, whose artist or title has every word of [query]."""
        wanted = words(fold(query))[:8]
        if not wanted:
            return []
        clauses = " AND ".join("song_ref.norm_key LIKE ?" for _ in wanted)
        sql = (
            "SELECT DISTINCT song_ref.id, song_ref.title, song_ref.artists, song_ref.album FROM song_ref"  # noqa: S608 - only placeholders are formatted in
            f" JOIN song_file ON song_file.ref = song_ref.id AND song_file.navidrome_song_id IS NOT NULL WHERE {clauses}"
            " ORDER BY song_ref.norm_key LIMIT 200"
        )
        out: list[dict[str, Any]] = []
        with self._db.read() as conn:
            for row in conn.execute(sql, [f"%{word}%" for word in wanted]):
                if self._is_lossless(conn, row["id"]):
                    continue
                out.append(
                    {
                        "ref": row["id"],
                        "title": row["title"],
                        "artist": ", ".join(json.loads(row["artists"])),
                        "album": row["album"],
                    }
                )
                if len(out) == limit:
                    break
        return out

    @staticmethod
    def _is_lossless(conn: sqlite3.Connection, ref_id: str) -> bool:
        rows = conn.execute(
            "SELECT lower(coalesce(json_extract(meta, '$.suffix'), codec, '')) AS suffix FROM song_file WHERE ref = ? AND navidrome_song_id IS NOT NULL",
            (ref_id,),
        ).fetchall()
        return any(row["suffix"] in LOSSLESS for row in rows)

    def requests(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT w.ref, w.state, w.words, w.updated_at, r.title, r.artists FROM lossless_want w JOIN song_ref r ON r.id = w.ref"
                " ORDER BY w.updated_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [
            {
                "ref": row["ref"],
                "title": row["title"],
                "artist": ", ".join(json.loads(row["artists"])),
                "state": row["state"],
                "words": row["words"],
                "updatedAt": row["updated_at"],
            }
            for row in rows
        ]

    # ------------------------------------------------------------ asking for a song

    def want(self, ref_id: object, *, by: str) -> dict[str, Any]:
        """Asks for a lossless copy of one library song. Asking again while it is under way changes nothing."""
        if not isinstance(ref_id, str):
            raise ApiError("validation", "Say which song.")
        if not self.on():
            raise ApiError("conflict", "Turn on Higher-quality songs first.")
        now = now_ms()
        with self._db.tx() as conn:
            ref = refs.get_ref(conn, ref_id)
            ref_id = ref["id"]
            listed = conn.execute("SELECT 1 FROM song_file WHERE ref = ? AND navidrome_song_id IS NOT NULL", (ref_id,)).fetchone()
            if listed is None:
                raise ApiError("conflict", "That song is not in your library, so there is no copy to improve on.")
            if self._is_lossless(conn, ref_id):
                raise ApiError("conflict", "That song already has a lossless copy.")
            if not ref.get("durationMs"):
                raise ApiError(
                    "conflict", "The library does not say how long that song is, so a copy of it could not be checked."
                )
            old = conn.execute("SELECT state, detail FROM lossless_want WHERE ref = ?", (ref_id,)).fetchone()
            if old is None or old["state"] not in ACTIVE:
                # A file that was added but never listed is picked up again, not downloaded a second time.
                placed = json.loads(old["detail"]).get("placed") if old is not None else None
                again = bool(placed) and (self._music / str(placed)).is_file()
                state, said, detail = (
                    (
                        "adding",
                        "Waiting for the music server to notice the new file.",
                        {"placed": placed, **_old_ids(conn, ref_id)},
                    )
                    if again
                    else ("queued", "Waiting to start.", {})
                )
                conn.execute(
                    "INSERT INTO lossless_want (ref, state, words, detail, requested_by, created_at, updated_at, since) VALUES (?,?,?,?,?,?,?,?)"
                    " ON CONFLICT (ref) DO UPDATE SET state = excluded.state, words = excluded.words, detail = excluded.detail,"
                    " requested_by = excluded.requested_by, created_at = excluded.created_at, updated_at = excluded.updated_at, since = excluded.since",
                    (ref_id, state, said, json.dumps(detail), by, now, now, self._now()),
                )
        return next(r for r in self.requests(1000) if r["ref"] == ref_id)

    def sweep(self) -> None:
        """Removes the hidden half copies a stop in the middle left anywhere in Encore's folder (when the worker starts, so nothing is being made)."""
        for folder, _, names in os.walk(self._music / KEPT_FOLDER, followlinks=False):
            for name in names:
                if name.startswith(PART_PREFIX) and name.endswith(".flac") and not os.path.islink(os.path.join(folder, name)):
                    with contextlib.suppress(OSError):
                        os.unlink(os.path.join(folder, name))

    # ------------------------------------------------------------ the one step

    def _now(self) -> int:
        return int(self._clock() * 1000)

    def step(self) -> bool:
        """Moves the request in hand on by one step. `False` when there is nothing to do."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT * FROM lossless_want WHERE state IN ('queued', 'searching', 'downloading', 'checking', 'adding')"
                " ORDER BY state = 'queued', created_at, ref LIMIT 1"
            ).fetchone()
        if row is None:
            return False
        ref_id, state = str(row["ref"]), str(row["state"])
        try:
            detail = json.loads(row["detail"])
            if not self.on() and state != "adding":
                self._cancel(detail)
                self._set(ref_id, "failed", "Higher-quality songs was switched off.", detail)
                return True
            waited = self._now() - detail.get("started", self._now())
            if state == "queued" and waited > BUSY_S * 1000:
                self._set(ref_id, "failed", "slskd stayed busy, so the search never started. You can ask again.", detail)
                return True
            if state != "adding" and waited > TOTAL_S * 1000:
                self._cancel(detail)
                self._set(ref_id, "failed", "It took too long, so it was stopped. You can ask again.", detail)
                return True
            {
                "queued": self._start,
                "searching": self._search,
                "downloading": self._download,
                "checking": self._check,
                "adding": self._add,
            }[state](row, detail)
        except (Unreachable, KeyRefused, Busy) as problem:
            self._wait(ref_id, str(problem))
        except SlskdProblem as problem:
            self._set(ref_id, "failed", str(problem), None)
        except Exception:  # noqa: BLE001 - one request must never stop the server, or be tried for ever
            log.exception("a lossless request for %s failed", ref_id)
            self._set(ref_id, "failed", "Something went wrong on the server. The server's log says what.", None)
        return True

    def _set(self, ref_id: str, state: str, said: str, detail: dict[str, Any] | None) -> None:
        """Writes the new state; [since] moves only when the state does."""
        with self._db.tx() as conn:
            conn.execute(
                "UPDATE lossless_want SET since = CASE WHEN state = ? THEN since ELSE ? END, state = ?, words = ?,"
                " detail = coalesce(?, detail), updated_at = ? WHERE ref = ?",
                (state, self._now(), state, said, None if detail is None else json.dumps(detail), now_ms(), ref_id),
            )

    def _wait(self, ref_id: str, said: str) -> None:
        with self._db.tx() as conn:
            conn.execute("UPDATE lossless_want SET words = ?, updated_at = ? WHERE ref = ?", (said, now_ms(), ref_id))

    def _cancel(self, detail: dict[str, Any]) -> None:
        """Takes back what Encore itself asked slskd for: its search, its transfer."""
        client = self._client()
        if client is None:
            return
        try:
            if detail.get("search"):
                client.forget_search(detail["search"])
            current = detail.get("current")
            if current and current.get("ours", True):
                transfer = client.transfer(current["username"], current["filename"])
                if transfer and transfer.get("id") and "Succeeded" not in str(transfer.get("state")):
                    client.cancel(current["username"], str(transfer["id"]))
        except SlskdProblem as problem:
            log.info("could not take back a request to slskd: %s", problem)

    def _start(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        blocker = self.blocker()
        client = self._client()
        if blocker is not None or client is None:
            self._set(row["ref"], "failed", blocker or "Not connected.", None)
            return
        # The time limit of a request that cannot start counts from its first try, not from when it was asked for (it may have waited behind another).
        detail.setdefault("started", self._now())
        self._set(row["ref"], "queued", "Waiting to start.", detail)
        with self._db.read() as conn:
            ref = refs.get_ref(conn, row["ref"])
        # Without the person's own copy to compare with, nothing that is downloaded could be used: said before anything is asked of Soulseek.
        if self._own_sound(ref["id"])[1] is None:
            self._set(row["ref"], "failed", NO_OWN_COPY, detail)
            return
        text = " ".join([*words(fold(ref["artists"][0])), *title_key(ref["title"]).split()])
        search = client.start_search(text)
        self._set(
            row["ref"], "searching", "Looking for it on Soulseek.",
            {"search": search, "started": detail["started"], "queue": [], "why": ""},
        )  # fmt: skip

    def _search(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        client = self._client()
        if client is None:
            self._set(row["ref"], "failed", "Not connected.", None)
            return
        waited = self._now() - row["since"]
        if not client.search_finished(detail["search"]):
            if waited > SEARCH_GIVE_UP_S * 1000:
                client.forget_search(detail["search"])
                detail["search"] = None
                self._set(row["ref"], "failed", "The search on Soulseek did not finish. You can ask again later.", detail)
            elif waited > SEARCH_STOP_S * 1000:
                client.stop_search(detail["search"])
            return
        with self._db.read() as conn:
            ref = refs.get_ref(conn, row["ref"])
        found = candidates(client.search_answers(detail["search"]), ref)
        client.forget_search(detail["search"])
        detail.update({"search": None, "queue": found})
        if not found:
            self._set(
                row["ref"],
                "failed",
                "Nobody on Soulseek is sharing a lossless copy of this song right now. You can ask again later.",
                detail,
            )
            return
        self._next(row["ref"], detail)

    def _next(self, ref_id: str, detail: dict[str, Any]) -> None:
        """Asks the next person for the file; fails when there is nobody left."""
        client = self._client()
        if client is None:
            self._set(ref_id, "failed", "Not connected.", None)
            return
        while detail.get("queue"):
            current = detail["queue"][0]
            try:
                ours = client.enqueue(current["username"], current["filename"], current["size"])
            except NotAllowed:
                raise
            except (Unreachable, KeyRefused, Busy):
                detail["current"] = None
                self._set(ref_id, "downloading", "Waiting for slskd.", detail)
                raise
            except SlskdProblem as problem:
                detail["queue"].pop(0)
                detail["why"] = str(problem)
                continue
            detail["queue"].pop(0)
            detail.update({"current": {**current, "ours": ours}, "bytes": 0, "moved": self._now()})
            self._set(ref_id, "downloading", "Asking for the file.", detail)
            return
        why = detail.get("why") or "None of the people who had it sent it."
        detail["current"] = None
        self._set(ref_id, "failed", f"{why} You can ask again later.", detail)

    def _download(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        client = self._client()
        current = detail.get("current")
        if client is None:
            self._set(row["ref"], "failed", "Not connected.", None)
            return
        if not current:  # slskd was busy or away when the next person was to be asked
            self._next(row["ref"], detail)
            return
        transfer = client.transfer(current["username"], current["filename"])
        state = str(transfer.get("state") or "") if transfer else ""
        if "Completed" in state:
            if "Succeeded" in state:
                self._set(row["ref"], "checking", "Checking the file.", detail)
                return
            detail["why"] = "The download did not finish."
            self._cancel(detail)
            self._next(row["ref"], detail)
            return
        done = _number(transfer.get("bytesTransferred")) if transfer else 0
        if done > detail.get("bytes", 0):
            detail.update({"bytes": done, "moved": self._now()})
        elif self._now() - detail.get("moved", self._now()) > STALL_S * 1000:
            detail["why"] = "The person sharing it did not send it."
            self._cancel(detail)
            self._next(row["ref"], detail)
            return
        percent = min(99, done * 100 // current["size"])
        said = f"Downloading: {percent}%." if done else "Waiting for the person sharing it to send it."
        self._set(row["ref"], "downloading", said, detail)

    def _check(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        current = detail.get("current")
        folder = self.downloads_folder()
        if not current or self._downloads is None or not folder.ok:
            self._set(row["ref"], "failed", folder.words, None)
            return
        source = find_download(self._downloads, current["filename"], current["size"])
        if source is None:
            if self._now() - row["since"] < MOVE_S * 1000:
                return
            self._set(
                row["ref"], "failed",
                "slskd says the download finished, but the file is not in the folder Encore was given. Check that it is slskd's download folder.",
                detail,
            )  # fmt: skip
            return
        with self._db.read() as conn:
            ref = refs.get_ref(conn, row["ref"], facts=True)
            old = _old_ids(conn, ref["id"])
        wanted = Wanted(title=ref["title"], artists=tuple(ref["artists"]), duration_ms=ref.get("durationMs"))
        original, own = self._own_sound(ref["id"])
        if original is None or own is None:
            self._set(row["ref"], "failed", NO_OWN_COPY, detail)
            return

        def check(part: Path) -> None:
            self._check_file(part, wanted)
            if not same_sound(own, self._fingerprint(part, flac=True)):
                raise Refused("It does not sound like your own copy of this song.")

        try:
            placed = add_to_library(
                source,
                ref,
                music_dir=self._music,
                kept_root=self._music / KEPT_FOLDER,
                check=check,
                cover=self._cover(ref),
                album=album_tags(original),
                min_free_gb=self._min_free_gb,
            )
        except LibraryProblem as problem:
            self._set(row["ref"], "failed", str(problem), detail)
            return
        except Refused as refusal:
            log.info("a downloaded file for %s was not used: %s", row["ref"], refusal)
            detail["why"] = f"A file was downloaded but not used. {refusal}"
            detail["current"] = None
            self._next(row["ref"], detail)
            return
        detail.update({"placed": placed.relative_to(self._music).as_posix(), **old})
        self._set(row["ref"], "adding", "Waiting for the music server to notice the new file.", detail)
        if self._navidrome is not None:
            self._navidrome.start_scan()

    def _original(self, ref_id: str) -> Path | None:
        """The person's own file of the song (never a copy this added), or `None` when it cannot be found on the disk."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT navidrome_song_id, path, path_real FROM song_file WHERE ref = ? AND navidrome_song_id IS NOT NULL"
                " AND source != 'quality' ORDER BY preferred DESC, added_at DESC",
                (ref_id,),
            ).fetchall()
        for row in rows:
            found = on_disk(self._music, str(row["path"])) if row["path_real"] and row["path"] else None
            if found is None and self._places is not None:
                try:
                    place = self._places.song_places([str(row["navidrome_song_id"])]).get(str(row["navidrome_song_id"]))
                except Exception as error:  # noqa: BLE001 - an answer that cannot be had is a file that cannot be found
                    log.warning("the music server did not say where a song's file lies (%s)", type(error).__name__)
                    place = None
                found = on_disk(self._music, place) if place else None
            if found is not None:
                return found
        return None

    def _own_sound(self, ref_id: str) -> tuple[Path | None, list[int] | None]:
        """The person's own file and the fingerprint of its sound; `None` for what cannot be had."""
        original = self._original(ref_id)
        if original is None:
            return None, None
        try:
            return original, self._fingerprint(original)
        except Refused:
            return original, None

    def _cover(self, ref: dict[str, Any]) -> bytes | None:
        """The picture the song already has, so that the copy shows the same one. Never a reason to fail."""
        art = ((ref.get("file") or {}).get("meta") or {}).get("coverArt")
        if not art or self._navidrome is None:
            return None
        try:
            found = self._navidrome.cover(str(art))
        except Exception:  # noqa: BLE001 - a picture is a nicety
            return None
        return found[0] if found else None

    def _add(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        navidrome, placed = self._navidrome, detail.get("placed")
        path = self._music / str(placed)
        if navidrome is None or not placed or not path.is_file():
            self._set(row["ref"], "failed", "The new file is not there any more.", detail)
            return
        size = path.stat().st_size
        with self._db.read() as conn:
            ref = refs.get_ref(conn, row["ref"])
        song_id = None
        if not navidrome.scanning():
            song_id = self._listed(ref, size, set(detail.get("oldIds") or []))
        if song_id is None:
            waited = self._now() - row["since"]
            if waited > ADD_S * 1000:
                self._set(
                    row["ref"], "failed",
                    "The copy is in the Encore folder of your music folder, but the music server has not listed it. Ask again to check once more.",
                    detail,
                )  # fmt: skip
            elif self._now() - detail.get("scanned", 0) > 60_000:
                navidrome.start_scan()
                detail["scanned"] = self._now()
                self._set(row["ref"], "adding", "Waiting for the music server to notice the new file.", detail)
            return
        self._link(ref["id"], str(placed), path, song_id)
        self._set(row["ref"], "done", "Added: a lossless copy of this song is in your library.", detail)

    def _listed(self, ref: dict[str, Any], size: int, old_ids: set[str]) -> str | None:
        """The music server's id of the new file: a song it did not have before, of exactly this many bytes."""
        assert self._navidrome is not None
        for query in (f"{ref['artists'][0]} {ref['title']}", ref["title"]):
            for song in self._navidrome.search_songs(query):
                if (
                    song.get("size") == size
                    and str(song.get("suffix") or "").lower() == "flac"
                    and str(song.get("id")) not in old_ids
                ):
                    return str(song["id"])
        return None

    def _link(self, ref_id: str, relative: str, path: Path, song_id: str) -> None:
        """The copy becomes the song's preferred file: likes, playlists and plays stay where they are, on the song."""
        assert self._navidrome is not None
        meta = file_meta(self._navidrome.get_song(song_id) or {})
        size = path.stat().st_size
        try:
            key: str | None = audio_key_of(path)
        except Exception:  # noqa: BLE001 - the hourly errand makes it later
            key = None
        rate = meta.get("bitRate")
        with self._db.tx() as conn:
            file_id = refs.attach_file(
                conn,
                ref_id,
                navidrome_song_id=song_id,
                path=relative,
                codec="flac",
                bitrate_kbps=rate if isinstance(rate, int) else None,
                source="quality",
                meta=meta or None,
                audio_key=key,
                audio_key_size=size if key is not None else None,
                path_real=True,
            )
            # A file the library scan had already attached keeps its old place in the order: it is put first here.
            changed = conn.execute(
                "UPDATE song_file SET preferred = (id = ?) WHERE ref = ? AND preferred != (id = ?)", (file_id, ref_id, file_id)
            ).rowcount
            if changed:
                refs.touch_file(conn, ref_id)
            touched = library.touch_ref_holders(conn, ref_id)
        if touched and self._on_changed is not None:
            self._on_changed(touched)


def _old_ids(conn: sqlite3.Connection, ref_id: str) -> dict[str, list[str]]:
    """The music server's ids the song had before the copy was added (the copy is none of these)."""
    rows = conn.execute(
        "SELECT navidrome_song_id FROM song_file WHERE ref = ? AND navidrome_song_id IS NOT NULL", (ref_id,)
    ).fetchall()
    return {"oldIds": [str(row["navidrome_song_id"]) for row in rows]}


def _kind(suffix: str, rate: object) -> str:
    if suffix in LOSSLESS:
        return "lossless"
    if suffix in LOSSY:
        return "other"
    # An .m4a holds either AAC or ALAC: a low rate can only be AAC.
    if suffix in ("m4a", "mp4") and isinstance(rate, int) and 0 < rate <= 400:
        return "other"
    return "unknown"


class LosslessWorker:
    """Calls [Lossless.step] while there is something to do."""

    def __init__(self, service: Lossless, *, busy_s: float = 2.0, idle_s: float = 5.0) -> None:
        self._service = service
        self._busy = busy_s
        self._idle = idle_s
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._loop, name="lossless", daemon=True)
        self._thread.start()

    def ask_to_stop(self) -> None:
        """Tells the loop to end and does not wait: everything it knows is in the database, and a copy that was half made is made again at the next start
        (`stopping.py`)."""
        self._stop.set()

    def _loop(self) -> None:
        try:
            self._service.sweep()
        except Exception:  # noqa: BLE001 - tidying is never a reason not to work
            log.exception("the leftover copies could not be tidied away")
        while not self._stop.is_set():
            try:
                busy = self._service.step()
            except Exception:  # noqa: BLE001 - a locked database is not the end of the worker
                log.exception("the lossless worker's step failed")
                busy = False
            self._stop.wait(self._busy if busy else self._idle)
