"""Higher-quality songs (P4-04, docs/35): through slskd, Encore's own ("Runs", `managed.py`) or the Host's ("Yours"), Encore asks for one song the Host picked
and adds a checked copy. Nothing is asked of slskd or of Soulseek until the Host has accepted the present warning.

One row of `lossless_want` per song is the whole memory, so a restart carries on where it was:

    queued -> searching -> downloading -> checking -> adding -> done
                  ^            |              |
                  +------ the next person who shares it ------+          or  failed, with one plain sentence

[Lossless.step] moves the one request in hand as far as it can go **without waiting** for slskd or the music server; [LosslessWorker] calls it every couple of seconds.
One song is in hand at a time: Soulseek is a shared network, and this is a person's own slskd.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import logging
import os
import secrets
import socket
import sqlite3
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .. import audit, library, refs
from ..addons.lossless import ACCEPT_LABEL, ADDON
from ..addons.model import OFF, RUNS, YOURS
from ..audio_key import audio_key_of
from ..db import Database
from ..errors import ApiError
from ..helper import HelperClient, HelperUnavailable
from ..host_settings import HostSettings, addon_key
from ..ids import now_ms
from ..keeper.keeper import KEPT_FOLDER
from ..keeper.placement import DURATION_TOLERANCE_MS
from ..navidrome import NavidromeClient, file_meta
from ..ops import addon as ops_addon
from ..place import on_disk
from ..real_paths import Places
from ..storage import Limits, folder_bytes
from ..textnorm import fold, mentions_version, title_key, words
from .album_tags import album_tags
from .deliver import PART_PREFIX, LibraryProblem, add_to_library
from .folders import holds_more_than_downloads
from .managed import ADDRESS, RESCAN_MIN, Config, Folder, folders_below, writable_name
from .slskd import Busy, NotAllowed, Slskd, SlskdProblem, Unreachable, clean_address, clean_key
from .slskd import Refused as KeyRefused
from .sound import fingerprint, same_sound
from .spectrum import LOSSY_COPY, verdict_of_file
from .verify import MAX_BYTES, Refused, Wanted, verify

log = logging.getLogger("encore_server.lossless")

ADDRESS_KEY = "lossless.address"
SECRET_KEY = "lossless.key"

#: Encore's own slskd: the Soulseek account, what is shared, and the key and web sign-in Encore made for it. Kept apart from the Host's own slskd above.
RUN_NAME = "lossless.run.name"
RUN_PASSWORD = "lossless.run.password"
RUN_MADE = "lossless.run.made"  # "1": Encore made the account up
RUN_SHARE = "lossless.run.share"
RUN_FOLDER = "lossless.run.folder"
RUN_KEY = "lossless.run.key"
RUN_WEB_USER = "lossless.run.web_user"
RUN_WEB_PASSWORD = "lossless.run.web_password"
RUN_KEPT_NAME = "lossless.run.kept_name"  # the account Encore made, kept while the person uses their own
RUN_KEPT_PASSWORD = "lossless.run.kept_password"
RUN_STARTS = "lossless.run.starts"  # counted up to start slskd again with the same choices
RUN_PAUSE = "lossless.run.pause"  # {"until": ms, "why": "ban" | "silent"}: slskd stays stopped until then
RUN_SIGNED = "lossless.run.signed"  # the name that has signed in at least once
RUN_TRIES = "lossless.run.tries"  # names tried in place of a taken one
RUN_BAN = "lossless.run.ban"  # the time of the last ban message acted on
RUN_ELSEWHERE = (
    "lossless.run.elsewhere"  # "1": the account signed in somewhere else; slskd stays stopped until the Host says Reconnect
)
RUN_KEYS = (RUN_NAME, RUN_PASSWORD, RUN_MADE, RUN_SHARE, RUN_FOLDER, RUN_KEY, RUN_WEB_USER, RUN_WEB_PASSWORD, RUN_STARTS)
SEARCHES = "lossless.searches"  # when searches were made, and for what (their digest)
ACTIVITY = (
    "lossless.activity"  # how often: searches, found, refusals, waits, bans. The owner sees them; the pace is tuned from them
)
ACTIVITY_NAMES = ("searches", "found", "refusals", "waits", "bans")
#: **The one setting of the search pace**: seconds between searches once a few quick ones are spent. It starts slow, and doubles after a ban.
PACE = "lossless.search_every_s"

#: What can be shared. Never a default: the person picks.
SHARE_CHOICES = ("nothing", "downloads", "folder", "library")
#: The songs Encore got from Soulseek, apart from the songs it keeps from elsewhere: what "downloads" shares.
FROM_SOULSEEK = "From Soulseek"
SOULSEEK_HOST = "vps.slsknet.org:2271"
#: Soulseek's own limit for a name: 1 to 30 printable ASCII characters, no space at either end.
MAX_NAME = 30
MAX_PASSWORD = 128
#: Soulseek stops an account that searches too fast. A few quick searches for a person who taps, then one every [PACE] seconds, and never the same one twice in
#: ten minutes.
SEARCH_BURST, SEARCH_EVERY_S, SEARCH_EVERY_MAX_S, SEARCH_REPEAT_S = 3, 30, 5 * 60, 10 * 60
#: A sign-in nobody answers is Soulseek being down or a temporary ban: stopping for this long is what it asks.
PAUSE_S = 30 * 60
NO_ANSWER_S = 3 * 60
#: How often the running slskd is looked at.
WATCH_S = 15
#: How many times a made-up name that is taken is replaced by another.
MAX_TRIES = 3

ACCEPT_FIRST = "Read the warning and accept it first."
PROGRAM_MISSING = (
    "The program that connects to Soulseek is not running here. If you have just turned it on, it may still be downloading: look again in a few minutes. "
    "Otherwise, on the computer that runs Encore, type: sudo encore soulseek program"
)
GETTING_PROGRAM = "Getting the Soulseek program (about 105 MB the first time)…"
#: How long after asking the computer for the program the page says it is on its way.
GETTING_S = 15 * 60
NO_PROGRAM_HERE = "This installation cannot run the Soulseek program itself. Connect your own slskd instead."
ELSEWHERE = "Your Soulseek name was used in another program, so this one stopped. Close the other one, then press Reconnect."
TAKEN = "That name is taken. Encore is trying another."
REFUSED_MADE = "Soulseek did not accept the name Encore made. Use an account of your own, or press Reconnect later."
REFUSED_OWN = "Soulseek did not accept this name and password. If you have not signed in for a month, the name may have been given to someone else."
NO_SOULSEEK = "This server cannot find Soulseek. An ad blocker on your network may be blocking it."
PAUSED = {
    "ban": "Soulseek paused this account for 30 minutes because of too many searches. Encore waits, then continues by itself.",
    "silent": "Soulseek is not answering. It may be down, or it may have blocked this account for a while. Encore waits 30 minutes, then tries again.",
}
NOT_WRITTEN = (
    "The Soulseek program's settings could not be written on this computer, so it is stopped. The server's log says why."
)
TOO_BIG = "This file is bigger than the biggest song this server keeps. The limit is on the Storage page."
NO_ROOM = "The storage limit you set for Encore is reached. It can be raised on the Storage page."
ONLY_TOO_BIG = "Only copies bigger than the biggest song this server keeps were found. The limit is on the Storage page."
NOBODY = "Nobody online has this right now. Soulseek also hides some artists. You can ask again later."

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
    #: for the connection line: connected | starting | refused | unreachable | missing | accept | unset
    state: str = ""


# ------------------------------------------------------------------ what a search gives back (everything in it is a stranger's text)


def _name_parts(filename: str) -> list[str]:
    return [part for part in filename.replace("\\", "/").split("/") if part]


def _word_set(text: str) -> set[str]:
    return set(words(fold(text)))


def candidates(
    answers: list[dict[str, Any]], ref: dict[str, Any], limit: int = MAX_CANDIDATES, max_bytes: int = MAX_BYTES
) -> list[dict[str, Any]]:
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
            if not isinstance(filename, str) or len(filename) > 1000 or not isinstance(size, int) or not 0 < size <= max_bytes:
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


def made_up_name() -> str:
    """An ordinary-looking name with nothing that all Encore servers share: a ban on such a sign would ban every one of them."""
    syllables = "".join(secrets.choice("bdfgklmnprstvz") + secrets.choice("aeio") for _ in range(3))
    return f"{syllables}{secrets.randbelow(90) + 10}"


def share_dirs(share: str, folder: str) -> tuple[str, ...]:
    """What slskd is told to share, as folders it sees (the music folder is mounted read-only at /music)."""
    if share == "downloads":
        return (f"/music/{KEPT_FOLDER}/{FROM_SOULSEEK}",)
    if share == "folder" and folder:
        return (f"/music/{folder}",)
    return ("/music",) if share == "library" else ()


def _resolves(server: str) -> bool:
    host = server.rpartition(":")[0]
    try:
        socket.getaddrinfo(host, None)
    except OSError:
        return False
    return True


def _good_name(name: object) -> bool:
    return isinstance(name, str) and 0 < len(name) <= MAX_NAME and name == name.strip() and all(" " <= c <= "~" for c in name)


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def _made_account() -> dict[str, str]:
    name, password = made_up_name(), secrets.token_urlsafe(15)
    return {RUN_NAME: name, RUN_PASSWORD: password, RUN_MADE: "1", RUN_KEPT_NAME: name, RUN_KEPT_PASSWORD: password}


def _may_try_another(stored: dict[str, str]) -> bool:
    """A made-up name that never signed in may be taken by somebody: another is tried, a few times."""
    return (
        stored.get(RUN_MADE) == "1"
        and stored.get(RUN_SIGNED) != stored.get(RUN_NAME)
        and int(stored.get(RUN_TRIES) or "0") < MAX_TRIES
    )


def _accept_first() -> ApiError:
    return ApiError(
        "validation",
        ACCEPT_FIRST,
        details={"riskText": ADDON.risk_text, "riskTextVersion": ADDON.risk_text_version, "acceptLabel": ACCEPT_LABEL},
    )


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
        slskd_dir: Path | None = None,
        slskd_server: str = "",
        resolves: Callable[[str], bool] = _resolves,
        spectrum_: Callable[[Path], str] = verdict_of_file,
        limits: Callable[[], Limits] | None = None,
        helper: HelperClient | None = None,
    ) -> None:
        self._db = db
        self._music = music_dir
        #: slskd's download folder of the Host's own slskd ("Yours"), as shared into this server.
        self._yours_downloads = downloads
        #: The folder shared with Encore's own slskd ("Runs"), when the install has that service.
        self._own = Folder(slskd_dir) if slskd_dir is not None else None
        self._server_override = slskd_server
        #: What asks the computer for Encore's own slskd, which is downloaded only for a person who chooses it (docs/36 section 3).
        self._helper = helper
        #: when the computer was last asked for it
        self._asked_at: float | None = None
        self._resolves = resolves
        self._spectrum = spectrum_
        self._watched = 0.0
        #: the folders below what is shared: (what, when looked, the list)
        self._folders: tuple[tuple[str, ...], float, tuple[str, ...]] | None = None
        #: since when a sign-in has been tried without an answer
        self._trying_since: float | None = None
        self._writing = threading.Lock()
        #: the settings for slskd could not be written the last time
        self._broken = False
        self._navidrome = navidrome
        self._on_changed = on_changed
        self._slskd = slskd_factory or Slskd
        self._clock = clock
        self._check_file = check_file
        self._min_free_gb = min_free_gb
        #: The Host's limits on what Encore keeps, as they are now (P3-13).
        self._limits = limits
        #: The music server's native API: where a library file really lies (its other API builds a path from the tags, N-53).
        self._places = places
        #: What the download folder must not hold, and where the two folders lie on the computer (`folders.py`).
        self._data_dir = data_dir
        self._host_downloads = host_downloads
        self._host_music = host_music
        self._fingerprint = fingerprint_

    # ------------------------------------------------------------ the Host's choices

    def mode(self) -> str:
        """`runs`, `yours` or `off`, as the Host chose."""
        stored = HostSettings(self._db).get(addon_key("lossless"))
        return stored if stored in (RUNS, YOURS) else OFF

    def accepted(self) -> bool:
        """The Host has said yes to the warning as it reads now."""
        return HostSettings(self._db).accepted_version(ADDON.id) == ADDON.risk_text_version

    def _yours(self) -> tuple[str, str]:
        """The address and the key as one pair: read apart, a save in between could send the old key to the new address."""
        found = HostSettings(self._db).get_many(ADDRESS_KEY, SECRET_KEY)
        return found.get(ADDRESS_KEY, ""), found.get(SECRET_KEY, "")

    def _stored(self) -> tuple[str, str]:
        """Where the slskd in use is, and its key: Encore's own in "runs", else the Host's."""
        if self.mode() == RUNS:
            key = HostSettings(self._db).get(RUN_KEY) or ""
            return (ADDRESS, key) if key else ("", "")
        return self._yours()

    @property
    def _downloads(self) -> Path | None:
        if self.mode() == RUNS:
            return self._own.downloads if self._own is not None else None
        return self._yours_downloads

    @_downloads.setter
    def _downloads(self, folder: Path | None) -> None:
        self._yours_downloads = folder

    def configured(self) -> bool:
        return all(self._stored())

    def on_door(self) -> str:
        """Which "on" the command means: the one in use, else the one used last, else the person's own where it is connected, else Encore's own."""
        if self.mode() != OFF:
            return self.mode()
        last = HostSettings(self._db).get(f"last.{ADDON.id}")
        if last in (RUNS, YOURS):
            return last
        return RUNS if not all(self._yours()) and HostSettings(self._db).get(RUN_NAME) else YOURS

    def program_is_there(self) -> bool:
        return self._own is not None and self._own.program_is_there(self._clock())

    def on(self) -> bool:
        return self.mode() != OFF and self.accepted()

    def can_fetch_program(self) -> bool:
        """The install has a folder for Encore's own slskd and a helper that can download and start it."""
        return self._own is not None and self._helper is not None and self._helper.available()

    def _fetch_program(self, by: str) -> None:
        """Where the program is not running, asks the computer to download and start it. Refuses, in words, where there is nobody to ask."""
        if self.program_is_there():
            return
        if self._own is None or self._helper is None or not self._helper.available():
            raise ApiError("conflict", PROGRAM_MISSING)
        try:
            answer = self._helper.call("soulseek.start")
        except HelperUnavailable as error:
            raise ApiError("server_busy", error.message, status=503) from error
        outcome = "done" if answer.failed is None else f"refused: {answer.failed}"
        with self._db.tx() as conn:
            audit.record(conn, "helper", by, f"soulseek.start was asked from the admin pages by {by}: {outcome}")
        if answer.failed is not None:
            raise ApiError("conflict", answer.failed)
        self._asked_at = self._clock()

    def bring_program(self, risk_version: object, *, by: str) -> None:
        """For "runs" switched on by its state alone, with an account saved before: the program is asked for once the warning is accepted."""
        accepting = self.accepted() or risk_version == ADDON.risk_text_version
        stored = HostSettings(self._db).get_many(RUN_NAME, RUN_PASSWORD)
        if self._own is not None and accepting and stored.get(RUN_NAME) and stored.get(RUN_PASSWORD):
            self._fetch_program(by)

    def _client(self) -> Slskd | None:
        address, key = self._stored()
        return self._slskd(address, key) if address and key else None

    def connect(self, address: object, key: object, *, by: str, risk_version: object = None, check: bool = False) -> None:
        """Saves where the Host's own slskd is and its key, once the warning is accepted. A key that is saved is never sent to another address: a new address
        needs the key typed again. With [check], that slskd is asked first, and nothing is saved unless it answers and takes the key."""
        accepting = risk_version == ADDON.risk_text_version and not isinstance(risk_version, bool)
        if not accepting and not self.accepted():
            raise _accept_first()
        cleaned = clean_address(address)
        if cleaned is None:
            raise ApiError("validation", "Enter slskd's address as it is typed in a browser, such as http://192.168.1.10:5030.")
        stored_address, stored_key = self._yours()
        if key is None or (isinstance(key, str) and not key.strip()):
            if not stored_key or cleaned != stored_address:
                raise ApiError("validation", "Enter the key as well. A saved key is never sent to a different address.")
            new_key = stored_key
        else:
            checked = clean_key(key)
            if checked is None:
                raise ApiError("validation", "That is not an slskd key: it is at least 8 characters with no spaces.")
            new_key = checked
        if check:
            try:
                self._slskd(cleaned, new_key).status()
            except SlskdProblem as problem:
                raise ApiError("validation", str(problem)) from None
        settings = HostSettings(self._db)
        if accepting:
            settings.accept(ADDON.id, ADDON.risk_text_version, by)
        settings.put_many({ADDRESS_KEY: cleaned, SECRET_KEY: new_key}, by)

    # ------------------------------------------------------------ Encore's own slskd ("Runs")

    def setup(
        self,
        *,
        risk_version: object,
        name: object,
        password: object,
        share: object,
        by: str,
        folder: object = None,
        apply: bool = True,
    ) -> None:
        """Turns "runs" on: the Host's yes, the account (theirs, or one Encore makes up) and what is shared, then slskd's settings. [apply] is false for the
        `encore` command, which is another process: the server's worker writes the settings (only it may)."""
        if risk_version != ADDON.risk_text_version or isinstance(risk_version, bool):
            raise _accept_first()
        if self._own is None:
            raise ApiError("conflict", NO_PROGRAM_HERE)
        if not self.program_is_there() and not self.can_fetch_program():
            raise ApiError("conflict", PROGRAM_MISSING)
        chosen, folder_ = self._checked_share(share, folder)
        if (name is None) != (password is None):
            raise ApiError("validation", "Give both the name and the password, or neither.")
        if name is not None and not _good_name(name):
            raise ApiError(
                "validation", f"A Soulseek name is 1 to {MAX_NAME} letters, numbers or signs, with no space at either end."
            )
        if password is not None and not (
            isinstance(password, str) and 0 < len(password) <= MAX_PASSWORD and password.isprintable()
        ):
            raise ApiError("validation", "Enter the password of that Soulseek account.")
        self._fetch_program(by)  # every answer has been checked, and nothing is saved when the computer cannot get it
        settings = HostSettings(self._db)
        stored = settings.get_many(*RUN_KEYS, RUN_KEPT_NAME, RUN_KEPT_PASSWORD)
        pause = self._pause()
        if isinstance(name, str) and isinstance(password, str):
            account = {RUN_NAME: name, RUN_PASSWORD: password, RUN_MADE: "0"}
        elif stored.get(RUN_MADE) == "1" and stored.get(RUN_NAME) and stored.get(RUN_PASSWORD):
            account = {}  # the account made before is used again
        elif stored.get(RUN_KEPT_NAME) and stored.get(RUN_KEPT_PASSWORD):
            account = {RUN_NAME: stored[RUN_KEPT_NAME], RUN_PASSWORD: stored[RUN_KEPT_PASSWORD], RUN_MADE: "1"}
        else:
            account = _made_account()
        made_once = {
            RUN_KEY: secrets.token_urlsafe(32),
            RUN_WEB_USER: secrets.token_urlsafe(12),
            RUN_WEB_PASSWORD: secrets.token_urlsafe(24),
        }
        account.update({key: value for key, value in made_once.items() if not stored.get(key)})
        account.update({RUN_SHARE: chosen, RUN_FOLDER: folder_, RUN_TRIES: "0", RUN_ELSEWHERE: ""})
        # off and on is no way round a pause: a ban stands whatever the account, and an unanswered sign-in for the same one
        if pause is None or (pause != "ban" and account.get(RUN_NAME, stored.get(RUN_NAME)) != stored.get(RUN_NAME)):
            account[RUN_PAUSE] = ""
        was_running = self.mode() == RUNS
        settings.put_many(account, by)
        ops_addon.set_state(self._db, lambda _: OFF, ADDON.id, RUNS, by=by, risk_text_version=risk_version)
        self._trying_since = None
        if was_running and any(
            stored.get(key) != value for key, value in account.items() if key in (RUN_NAME, RUN_PASSWORD, RUN_SHARE, RUN_FOLDER)
        ):
            self._requeue()  # slskd starts again with them
        if apply:
            self.reconcile()

    def change_share(self, share: object, folder: object, *, by: str) -> None:
        """Another answer to "what do you share", with the account left as it is."""
        if self.mode() != RUNS:
            raise ApiError("conflict", "Turn on Songs from Soulseek first.")
        if not self.accepted():
            raise _accept_first()
        chosen, folder_ = self._checked_share(share, folder)
        stored = HostSettings(self._db).get_many(RUN_SHARE, RUN_FOLDER)
        HostSettings(self._db).put_many({RUN_SHARE: chosen, RUN_FOLDER: folder_}, by)
        if (stored.get(RUN_SHARE), stored.get(RUN_FOLDER, "")) != (chosen, folder_):
            self._requeue()  # slskd starts again to offer something else
        self.reconcile()

    def _checked_share(self, share: object, folder: object) -> tuple[str, str]:
        if not isinstance(share, str) or share not in SHARE_CHOICES:
            raise ApiError(
                "validation", "Choose what to share: nothing, the songs from Soulseek, one folder, or your whole music folder."
            )
        if share != "folder":
            return share, ""
        if not isinstance(folder, str) or not folder.strip("/ "):
            raise ApiError("validation", "Choose the folder to share.")
        parts = folder.strip("/").split("/")
        outside = "That folder is not in your music folder."
        if (
            len(folder) > 500
            or "\\" in folder
            or not writable_name(folder)
            or any(p in ("", ".", "..") or p.startswith(".") for p in parts)
        ):
            raise ApiError("validation", outside)
        found = self._music.joinpath(*parts)
        if not found.is_dir() or self._music.resolve() not in found.resolve().parents:
            raise ApiError("validation", outside)
        return share, "/".join(parts)

    def folders(self) -> list[str]:
        """The folders of the music folder a person can choose to share (not the hidden ones, nor Encore's own)."""
        try:
            with os.scandir(self._music) as entries:
                names = [
                    e.name
                    for e in entries
                    if e.is_dir(follow_symlinks=False)
                    and not e.name.startswith(".")
                    and e.name != KEPT_FOLDER
                    and writable_name(e.name)
                ]
        except OSError:
            return []
        return sorted(names, key=str.casefold)[:500]

    def account(self) -> dict[str, Any]:
        """The Soulseek account of Encore's own slskd, for the owner to see (no other answer holds the password)."""
        stored = HostSettings(self._db).get_many(RUN_NAME, RUN_PASSWORD, RUN_MADE)
        return {"name": stored.get(RUN_NAME, ""), "password": stored.get(RUN_PASSWORD, ""), "made": stored.get(RUN_MADE) == "1"}

    def reconnect(self, *, by: str) -> None:
        """Starts slskd again (after the account signed in elsewhere, or a refusal). Not during a pause Soulseek asked for."""
        if self.mode() != RUNS or not self.accepted():
            raise ApiError("conflict", "Turn on Songs from Soulseek first.")
        pause = self._pause()
        if pause is not None:
            raise ApiError("conflict", PAUSED[pause])
        HostSettings(self._db).put_many({RUN_TRIES: "0", RUN_ELSEWHERE: ""}, by)
        self._restart(by)
        self.reconcile()

    def _restart(self, by: str) -> None:
        settings = HostSettings(self._db)
        settings.put(RUN_STARTS, str(int(settings.get(RUN_STARTS) or "0") + 1), by)
        self._trying_since = None
        self._requeue()

    def _requeue(self) -> None:
        """slskd is about to be stopped, and what it was doing with it: the request in hand goes back a step, to be asked again."""
        with self._db.tx() as conn:
            for row in conn.execute(
                "SELECT ref, state, detail FROM lossless_want WHERE state IN ('searching', 'downloading')"
            ).fetchall():
                detail = json.loads(row["detail"])
                if row["state"] == "searching":
                    state, detail = "queued", {"again": True}
                else:
                    state, current = "downloading", detail.get("current")
                    if current:
                        detail["queue"] = [{k: current[k] for k in ("username", "filename", "size")}, *detail.get("queue", [])]
                    detail["current"] = None
                conn.execute(
                    "UPDATE lossless_want SET state = ?, detail = ?, since = ?, words = 'Waiting for Soulseek.' WHERE ref = ?",
                    (state, json.dumps(detail), self._now(), row["ref"]),
                )

    def _elsewhere(self) -> bool:
        return HostSettings(self._db).get(RUN_ELSEWHERE) == "1"

    def _pause(self) -> str | None:
        """Why slskd is being left stopped right now (`ban` or `silent`), or `None`."""
        try:
            stored = json.loads(HostSettings(self._db).get(RUN_PAUSE) or "{}")
            return str(stored["why"]) if stored.get("until", 0) > self._now() and stored.get("why") in PAUSED else None
        except (ValueError, TypeError, KeyError, AttributeError):
            return None

    def _pause_now(self, why: str) -> None:
        HostSettings(self._db).put(RUN_PAUSE, json.dumps({"until": self._now() + PAUSE_S * 1000, "why": why}), "server")
        self._trying_since = None
        self._requeue()
        self.reconcile()

    def watch(self) -> None:
        """Looks at the running slskd now and then: a ban, a sign-in nobody answers (both stop it for half an hour), and a made-up name that is taken (another is tried)."""
        now = self._clock()
        if now - self._watched < WATCH_S or self.mode() != RUNS or not self.accepted() or self._own is None:
            return
        self._watched = now
        client = self._client()
        if client is None or self._pause() is not None or self._elsewhere() or not self._own.program_is_there(now):
            self._trying_since = None
            return
        settings = HostSettings(self._db)
        try:
            status = client.status()
            banned = client.banned_since(settings.get(RUN_BAN) or "")
        except SlskdProblem:
            return
        if banned is not None:
            settings.put(RUN_BAN, banned, "server")
            self._count("bans")
            settings.put(PACE, str(min(SEARCH_EVERY_MAX_S, self.search_every_s() * 2)), "server")  # slower from now on
            self._pause_now("ban")
            return
        stored = settings.get_many(RUN_NAME, RUN_MADE, RUN_SIGNED, RUN_TRIES)
        if status.signed_in:
            self._trying_since = None
            if stored.get(RUN_SIGNED) != stored.get(RUN_NAME):
                settings.put(RUN_SIGNED, stored.get(RUN_NAME, ""), "server")
        elif status.gave_up:
            self._trying_since = None
            ended = self._own.sign_in_end()
            if ended == "elsewhere":
                # remembered, and slskd stopped: a restart would otherwise sign in again and throw the other program off
                settings.put(RUN_ELSEWHERE, "1", "server")
                self.reconcile()
            elif ended == "refused" and _may_try_another(stored):
                settings.put_many({**_made_account(), RUN_TRIES: str(int(stored.get(RUN_TRIES) or "0") + 1)}, "server")
                self._requeue()
                self.reconcile()
        elif not self._resolves(self._server_override or SOULSEEK_HOST):
            self._trying_since = None  # no internet, or Soulseek blocked: not a sign-in that goes unanswered
        elif self._trying_since is None:
            self._trying_since = now
        elif now - self._trying_since >= NO_ANSWER_S:
            self._pause_now("silent")

    def _folders_of(self, shares: tuple[str, ...]) -> tuple[str, ...]:
        """The folders that may be seen. Looked for again when what is shared changes, and once an hour (a new folder joins then), but never under a search or a
        download: a new list starts slskd again."""
        now = self._clock()
        if self._folders is not None and self._folders[0] == shares:
            _, looked, found = self._folders
            if now - looked < RESCAN_MIN * 60 or self._in_hand():
                return found
        found = folders_below(self._music, shares)
        self._folders = (shares, now, found)
        return found

    def _in_hand(self) -> bool:
        with self._db.read() as conn:
            return (
                conn.execute("SELECT 1 FROM lossless_want WHERE state IN ('searching', 'downloading') LIMIT 1").fetchone()
                is not None
            )

    def reconcile(self) -> None:
        """Makes slskd's settings file say what the Host chose: there while "runs" is on and accepted and no pause is asked for, gone otherwise. Only the server
        calls this. **If the chosen settings cannot be made or written, there are none**: slskd stops, and is never left on an older choice (a share that was
        taken back)."""
        if self._own is None:
            return
        with self._writing:
            try:
                stored = HostSettings(self._db).get_many(*RUN_KEYS)
                ready = all(stored.get(key) for key in (RUN_NAME, RUN_PASSWORD, RUN_KEY))
                if self.mode() == RUNS and self.accepted() and ready and self._pause() is None and not self._elsewhere():
                    self._write_settings(stored)
                else:
                    self._own.remove()
                self._broken = False
            except Exception as error:  # noqa: BLE001 - whatever it is, a full disk or a name that cannot be written: stop slskd
                with contextlib.suppress(OSError):
                    self._own.remove()
                if not self._broken:
                    log.warning(
                        "the Soulseek program's settings could not be written, so it is stopped (%s)",
                        type(error).__name__,
                        exc_info=True,
                    )
                    self._broken = True

    def _write_settings(self, stored: dict[str, str]) -> None:
        assert self._own is not None
        share = stored.get(RUN_SHARE, "nothing")
        if share == "downloads":
            with contextlib.suppress(OSError):  # a library that cannot be written is said on the page
                (self._music / KEPT_FOLDER / FROM_SOULSEEK).mkdir(parents=True, exist_ok=True)
        shares = share_dirs(share, stored.get(RUN_FOLDER, ""))
        changed = self._own.write(
            Config(
                username=stored[RUN_NAME],
                password=stored[RUN_PASSWORD],
                api_key=stored[RUN_KEY],
                web_user=stored.get(RUN_WEB_USER, "") or secrets.token_urlsafe(12),
                web_password=stored.get(RUN_WEB_PASSWORD, "") or secrets.token_urlsafe(24),
                shares=shares,
                folders=self._folders_of(shares),
                server=self._server_override,
                start=int(stored.get(RUN_STARTS) or "0"),
            )
        )
        if changed:
            self._requeue()  # slskd starts again: what it was doing is asked again

    # ------------------------------------------------------------ what the page and the command say

    def connection(self) -> Check:
        mode = self.mode()
        if mode != OFF and not self.accepted():
            return Check(False, "The warning has changed. " + ACCEPT_FIRST, "accept")
        if mode == RUNS:
            if self._own is None:
                return Check(False, NO_PROGRAM_HERE, "missing")
            if not self._own.program_is_there(self._clock()):
                if self._asked_at is not None and self._clock() - self._asked_at < GETTING_S:
                    return Check(False, GETTING_PROGRAM, "starting")
                return Check(False, PROGRAM_MISSING, "missing")
        elif not self.accepted():
            return Check(False, ACCEPT_FIRST, "accept")
        if mode == RUNS and self._elsewhere():
            return Check(False, ELSEWHERE, "elsewhere")
        if mode == RUNS and (pause := self._pause()) is not None:
            return Check(False, PAUSED[pause], "paused")
        if mode == RUNS and self._broken:
            return Check(False, NOT_WRITTEN, "missing")
        client = self._client()
        if client is None:
            return Check(False, "Not connected yet: enter slskd's address and key.", "unset")
        try:
            status = client.status()
        except Unreachable as problem:
            if mode == RUNS:
                return Check(False, "Starting the Soulseek program…", "starting")
            return Check(False, str(problem), "unreachable")
        except SlskdProblem as problem:
            return Check(False, str(problem), "unreachable")
        if status.signed_in:
            return Check(True, "Connected", "connected")
        if mode != RUNS:
            return Check(
                False, "slskd answers, but it is not signed in to Soulseek. Sign it in from slskd's own page.", "refused"
            )
        if status.gave_up:
            if self._own is not None and self._own.sign_in_end() == "elsewhere":
                return Check(False, ELSEWHERE, "elsewhere")
            stored = HostSettings(self._db).get_many(RUN_NAME, RUN_MADE, RUN_SIGNED, RUN_TRIES)
            if _may_try_another(stored):
                return Check(False, TAKEN, "starting")
            return Check(False, REFUSED_MADE if stored.get(RUN_MADE) == "1" else REFUSED_OWN, "refused")
        if not self._resolves(self._server_override or SOULSEEK_HOST):
            return Check(False, NO_SOULSEEK, "nodns")
        return Check(False, "Connecting to Soulseek…", "starting")

    def downloads_folder(self) -> Check:
        if self.mode() == RUNS:
            if self._own is not None and self._own.downloads.is_dir():
                return Check(True, "Encore and the Soulseek program share one download folder.")
            return Check(False, "The Soulseek program's download folder is not there yet.")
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
        if self.mode() == OFF:
            return "Turn on Higher-quality songs first."
        if not self.accepted():
            return ACCEPT_FIRST
        if self._navidrome is None or not self._navidrome.configured:
            return "This server is not set up to talk to its music server, so it cannot add files."
        for check in (self.library_folder(), self.downloads_folder()):
            if not check.ok:
                return check.words
        connection = self.connection()
        return None if connection.ok else connection.words

    def status(self) -> dict[str, Any]:
        """Everything the page and `encore soulseek` show. Never a key or a password, only whether one is saved."""
        address, key = self._yours()
        library_folder, downloads = self.library_folder(), self.downloads_folder()
        connection = self.connection()
        stored = HostSettings(self._db).get_many(RUN_NAME, RUN_MADE, RUN_SHARE, RUN_FOLDER)
        # offered where the program runs, and where the computer can be asked to get it
        there = self.program_is_there() or self.can_fetch_program()
        return {
            "on": self.on(),
            "mode": self.mode(),
            "accepted": self.accepted(),
            "acceptLabel": ACCEPT_LABEL,
            "riskText": ADDON.risk_text,
            "riskTextVersion": ADDON.risk_text_version,
            "address": address,
            "keySet": bool(key),
            "run": {
                "available": there,
                "unavailable": None if there else (PROGRAM_MISSING if self._own is not None else NO_PROGRAM_HERE),
                "name": stored.get(RUN_NAME, ""),
                "made": stored.get(RUN_MADE) == "1",
                "share": stored.get(RUN_SHARE, "nothing"),
                "folder": stored.get(RUN_FOLDER, ""),
            },
            "connection": {"ok": connection.ok, "words": connection.words, "state": connection.state},
            "downloads": {"ok": downloads.ok, "words": downloads.words},
            "library": {"ok": library_folder.ok, "words": library_folder.words},
            "downloadsCommand": "sudo encore soulseek downloads /path/to/slskd/downloads",
            "counts": self.counts(),
            "activity": {**self.activity(), "searchEveryS": self.search_every_s()},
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
                # it failed because people will not send to somebody who shares nothing: the page offers to change that
                "changeShare": "share nothing" in row["words"],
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

    def _room(self, size: int) -> None:
        """Refuses a file of [size] bytes that passes the Host's limits. Nothing is ever removed to make room."""
        if self._limits is None:
            return
        limits = self._limits()
        if size > self._biggest():
            raise LibraryProblem(TOO_BIG)
        if limits.max_kept_bytes is not None and folder_bytes(self._music / KEPT_FOLDER) + size > limits.max_kept_bytes:
            raise LibraryProblem(NO_ROOM)

    def _biggest(self) -> int:
        """The biggest file that is added: the Host's biggest song where they stored one, never over what a copy may be at all."""
        limits = self._limits() if self._limits is not None else None
        return min(MAX_BYTES, limits.max_song_mb * 1024 * 1024) if limits is not None and limits.song_chosen else MAX_BYTES

    def retry_refused(self) -> None:
        """Asks again for the songs a limit refused (the Host raised one)."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT ref, requested_by FROM lossless_want WHERE state = 'failed' AND words IN (?, ?, ?)",
                (TOO_BIG, NO_ROOM, ONLY_TOO_BIG),
            ).fetchall()
        for row in rows:
            with contextlib.suppress(ApiError):  # switched off, or the song has its copy by now
                self.want(row["ref"], by=row["requested_by"])
                with (
                    self._db.tx() as conn
                ):  # searched just before it was refused, perhaps: it then waits its turn instead of failing
                    conn.execute(
                        "UPDATE lossless_want SET detail = ? WHERE ref = ? AND state = 'queued'", ('{"retry": true}', row["ref"])
                    )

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
            if state == "queued":
                try:
                    self._room(1)  # already full: nobody is asked for a file that could not be kept
                except LibraryProblem as problem:
                    self._set(ref_id, "failed", str(problem), detail)
                    return True
            if not self.on() and state != "adding":
                self._cancel(detail)
                said = (
                    "Higher-quality songs was switched off." if self.mode() == OFF else "The warning has changed. " + ACCEPT_FIRST
                )
                self._set(ref_id, "failed", said, detail)
                return True
            if state != "adding" and detail.get("mode", self.mode()) != self.mode():
                # its search and download are in the other slskd
                self._set(
                    ref_id,
                    "failed",
                    "Higher-quality songs was set up differently while this was under way. You can ask again.",
                    None,
                )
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
        if self.mode() == RUNS and (line := self.connection()).state in ("starting", "paused", "nodns"):
            # Encore's own slskd is on its way: the request waits for it
            waiting = detail.setdefault("waiting", self._now())
            if self._now() - waiting > TOTAL_S * 1000:
                self._set(row["ref"], "failed", f"{line.words} You can ask again later.", detail)
            else:
                self._set(row["ref"], "queued", line.words, detail)
            return
        blocker = self.blocker()
        client = self._client()
        if blocker is not None or client is None:
            self._set(row["ref"], "failed", blocker or "Not connected.", None)
            return
        with self._db.read() as conn:
            ref = refs.get_ref(conn, row["ref"])
        text = " ".join([*words(fold(ref["artists"][0])), *title_key(ref["title"]).split()])
        pace = self._pace(text, again=bool(detail.get("again")))
        if pace == "repeat" and not detail.get("retry"):
            self._set(row["ref"], "failed", "This song was searched for a moment ago. Ask again in 10 minutes.", detail)
            return
        if pace in ("wait", "repeat"):
            self._count("waits", detail)
            self._set(
                row["ref"],
                "queued",
                "Waiting a moment before the next search: Soulseek stops accounts that search too fast.",
                detail,
            )
            return
        # The time limit of a request that cannot start counts from its first try, not from when it was asked for (it may have waited behind another).
        detail.setdefault("started", self._now())
        self._set(row["ref"], "queued", "Waiting to start.", detail)
        # Without the person's own copy to compare with, nothing that is downloaded could be used: said before anything is asked of Soulseek.
        if self._own_sound(ref["id"])[1] is None:
            self._set(row["ref"], "failed", NO_OWN_COPY, detail)
            return
        search = client.start_search(text)
        self._searched(text)
        self._count("searches")
        self._set(
            row["ref"], "searching", "Looking for it on Soulseek.",
            {"search": search, "started": detail["started"], "queue": [], "why": "", "mode": self.mode()},
        )  # fmt: skip

    def _searches(self) -> list[tuple[int, str]]:
        try:
            stored = json.loads(HostSettings(self._db).get(SEARCHES) or "[]")
            keep = max(SEARCH_REPEAT_S, SEARCH_BURST * self.search_every_s())
            return [(int(at), str(what)) for at, what in stored if self._now() - int(at) < keep * 1000]
        except (ValueError, TypeError):
            return []

    def _pace(self, text: str, *, again: bool) -> str | None:
        """`wait` while searches come too fast, `repeat` for the same search within ten minutes (unless [again]: slskd was stopped under it), else `None`."""
        made = self._searches()
        if not again and any(what == _digest(text) and self._now() - at < SEARCH_REPEAT_S * 1000 for at, what in made):
            return "repeat"
        window = SEARCH_BURST * self.search_every_s()
        recent = sum(1 for at, _ in made if self._now() - at < window * 1000)
        return "wait" if recent >= SEARCH_BURST else None

    def search_every_s(self) -> int:
        try:
            return max(1, int(HostSettings(self._db).get(PACE) or SEARCH_EVERY_S))
        except ValueError:
            return SEARCH_EVERY_S

    # ------------------------------------------------------------ what is counted

    def activity(self) -> dict[str, int]:
        try:
            stored = json.loads(HostSettings(self._db).get(ACTIVITY) or "{}")
            return {name: int(stored.get(name, 0)) for name in ACTIVITY_NAMES}
        except (ValueError, TypeError, AttributeError):
            return dict.fromkeys(ACTIVITY_NAMES, 0)

    def _count(self, name: str, detail: dict[str, Any] | None = None) -> None:
        """One more of [name]; with [detail], once for that request only."""
        if detail is not None:
            if name in detail.setdefault("counted", []):
                return
            detail["counted"].append(name)
        counts = self.activity()
        counts[name] += 1
        HostSettings(self._db).put(ACTIVITY, json.dumps(counts), "server")

    def _searched(self, text: str) -> None:
        HostSettings(self._db).put(SEARCHES, json.dumps([*self._searches(), (self._now(), _digest(text))][-40:]), "server")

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
        answers = client.search_answers(detail["search"])
        found = candidates(answers, ref, max_bytes=self._biggest())
        too_big = not found and bool(candidates(answers, ref))
        client.forget_search(detail["search"])
        detail.update({"search": None, "queue": found})
        if not found:
            self._set(
                row["ref"],
                "failed",
                ONLY_TOO_BIG if too_big else NOBODY,
                detail,
            )
            return
        self._count("found")
        self._next(row["ref"], detail)

    def _next(self, ref_id: str, detail: dict[str, Any]) -> None:
        """Asks the next person for the file; fails when there is nobody left."""
        client = self._client()
        if client is None:
            self._set(ref_id, "failed", "Not connected.", None)
            return
        if self._held(ref_id, detail):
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
                if self._held(ref_id, detail):  # it was slskd's sign-in that went, not this person
                    return
                detail["queue"].pop(0)  # gone offline, or not to be asked: the next one. No refusal: nobody said no
                detail["why"] = str(problem)
                continue
            detail["queue"].pop(0)
            detail.update({"current": {**current, "ours": ours}, "bytes": 0, "moved": self._now()})
            self._set(ref_id, "downloading", "Asking for the file.", detail)
            return
        why = detail.get("why") or "None of the people who had it sent it."
        if refused := detail.get("refused", 0):
            why = f"{refused} {'person' if refused == 1 else 'people'} would not send this."
            if self.mode() == RUNS and HostSettings(self._db).get(RUN_SHARE) == "nothing":
                why += " That often happens to people who share nothing."
        detail["current"] = None
        self._set(ref_id, "failed", f"{why} You can ask again later.", detail)

    def _held(self, ref_id: str, detail: dict[str, Any]) -> bool:
        """Whether slskd cannot ask anybody right now (starting, paused, signed out, away). The request then waits where it is, with the people still to ask,
        and says why; the wait is not counted against the person sharing."""
        line = self.connection()
        if line.state == "connected":
            return False
        detail["moved"] = self._now()
        self._set(ref_id, "downloading", line.words, detail)
        return True

    def _download(self, row: sqlite3.Row, detail: dict[str, Any]) -> None:
        client = self._client()
        current = detail.get("current")
        if client is None:
            self._set(row["ref"], "failed", "Not connected.", None)
            return
        if not current:  # slskd was busy or away when the next person was to be asked
            self._next(row["ref"], detail)
            return
        if self._held(row["ref"], detail):
            return
        transfer = client.transfer(current["username"], current["filename"])
        state = str(transfer.get("state") or "") if transfer else ""
        if "Completed" in state:
            if "Succeeded" in state:
                self._set(row["ref"], "checking", "Checking the file.", detail)
                return
            detail["why"] = "The download did not finish."
            said_no = f"{state} {transfer.get('exception') if transfer else ''}"
            if any(sign in said_no for sign in ("Rejected", "not shared", "Banned")):
                detail["refused"] = detail.get("refused", 0) + 1
                self._count("refusals")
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
        if "Queued" in state:
            self._count("waits", detail)  # waiting for a turn at the other person's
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
            verdict = self._spectrum(part)
            if verdict == "lossy":
                raise Refused(LOSSY_COPY)
            detail["unsure"] = verdict != "lossless"

        try:
            placed = add_to_library(
                source,
                ref,
                music_dir=self._music,
                kept_root=self._music / KEPT_FOLDER / FROM_SOULSEEK,
                check=check,
                cover=self._cover(ref),
                album=album_tags(original),
                min_free_gb=self._min_free_gb,
                room=self._room,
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
        client = self._client()
        if self.mode() == RUNS and client is not None and HostSettings(self._db).get(RUN_SHARE) != "nothing":
            with contextlib.suppress(SlskdProblem):
                client.rescan()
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
        doubt = " Encore could not tell whether it is truly lossless." if detail.get("unsure") else ""
        self._set(row["ref"], "done", f"Added: a lossless copy of this song is in your library.{doubt}", detail)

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
        if self._on_changed is not None:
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
                self._service.reconcile()  # a choice made with the `encore` command is another process: followed here
                self._service.watch()
                busy = self._service.step()
            except Exception:  # noqa: BLE001 - a locked database is not the end of the worker
                log.exception("the lossless worker's step failed")
                busy = False
            self._stop.wait(self._busy if busy else self._idle)
