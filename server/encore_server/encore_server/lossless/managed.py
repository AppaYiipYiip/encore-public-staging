"""slskd when Encore runs it (docs/35 "Encore runs it"): the settings file that is its on and off switch, and whether the program is there at all.

The install's compose file has an `slskd` service that does nothing until `encore-slskd.yml` appears in the folder the two share: the file present means "run",
changed means "start again with these", gone means "stop" (the small script in `deploy/compose.yaml`). **Only the server writes it** (the `encore` command stores
the choice, and the server's worker follows it): the file holds the Soulseek password and the key, and is for the server's and slskd's user alone.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

#: Where the Encore server finds slskd in the install's own network. No port of slskd's is published.
ADDRESS = "http://slskd:5030"
CONFIG_NAME = "encore-slskd.yml"
ALIVE_NAME = "encore-alive"
#: The script writes its sign of life every two seconds; older than this and nothing is running it.
ALIVE_S = 30
#: The shared folder as slskd sees it (deploy/compose.yaml mounts it there, and Encore sees it as `ENCORE_SLSKD_DIR`).
APP_DIR = "/app"
#: slskd deletes a finished or a half download after this long: Encore has made its own copy long before.
KEEP_DOWNLOADS_MIN = 24 * 60
#: Set without asking (docs/35): uploads to other people, at once and in all.
UPLOAD_SLOTS = 2
UPLOAD_KIB_S = 500
#: How often slskd looks at the shared folders again, in minutes (the least it takes). Encore also asks it to after adding a song.
RESCAN_MIN = 60
#: The endings of a music file, and the only files ever offered. A list of what may go out, never of what may not: a person's folder holds anything (bank
#: statements, password files, keys, mail), and nobody can list all of it.
MUSIC_ENDINGS = (
    "aac",
    "aif",
    "aifc",
    "aiff",
    "alac",
    "ape",
    "dff",
    "dsf",
    "flac",
    "m4a",
    "mp2",
    "mp3",
    "mpc",
    "oga",
    "ogg",
    "opus",
    "tta",
    "wav",
    "wma",
    "wv",
)
#: Never offered even with a music ending: hidden files and folders, and the half-made copies of `deliver.py`.
NEVER_SHARED = (r"[\\/]\.", r"\.encore-lossless-")
#: What slskd writes when its sign-in ends for good, and what says it is in again.
_REFUSED, _ELSEWHERE, _SIGNED_IN = "invalid username or password", "another client logged in", "Logged in to the Soulseek server"
_LOG_TAIL = 200_000


@dataclass(frozen=True)
class Config:
    username: str
    password: str
    #: the key Encore asks slskd with
    api_key: str
    #: slskd's own web sign-in, which replaces its `slskd` / `slskd`: nobody is ever told it
    web_user: str
    web_password: str
    #: folders as slskd sees them; empty shares nothing
    shares: tuple[str, ...] = ()
    #: every folder below them (`folders_below`)
    folders: tuple[str, ...] = ()
    #: `host:port` of the Soulseek server, only for tests; empty is slskd's own default
    server: str = ""
    #: counted up to start slskd again with the same choices ("Reconnect")
    start: int = 0


def writable_name(name: str) -> bool:
    """Linux keeps names that are not UTF-8 (old libraries have Latin-1 ones). They cannot go into slskd's settings, the database or an answer."""
    try:
        name.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return True


def folders_below(music_dir: Path, shares: tuple[str, ...]) -> tuple[str, ...]:
    """The shared folders and every folder below them, as slskd sees them (the music folder is `/music` there). Hidden ones and links are left out, as slskd
    leaves them out, and so is a folder whose name cannot be written, with all below it (not named, it is not offered)."""
    found: set[str] = set()
    for share in shares:
        found.add(share)
        root = music_dir.joinpath(*share.removeprefix("/music").strip("/").split("/"))
        for folder, names, _ in os.walk(root):
            names[:] = [
                n for n in names if not n.startswith(".") and writable_name(n) and not os.path.islink(os.path.join(folder, n))
            ]
            below = Path(folder).relative_to(root).as_posix()
            here = share if below == "." else f"{share}/{below}"
            found.update(f"{here}/{n}" for n in names)
    return tuple(sorted(found))


#: Folders by name, each holding the folders below it.
_Folders = dict[str, "_Folders"]


def _tree(paths: tuple[str, ...]) -> str:
    """A regular expression that matches exactly [paths], sharing what they begin with (a library has thousands of folders)."""
    root: _Folders = {}
    wanted: set[tuple[str, ...]] = set()
    for path in paths:
        parts = tuple(path.strip("/").split("/"))
        wanted.add(parts)
        node = root
        for part in parts:
            node = node.setdefault(part, {})

    def below(node: _Folders, done: tuple[str, ...]) -> str:
        choices = []
        for name, children in sorted(node.items()):
            here = (*done, name)
            more = ""
            if children:
                more = "(?:/" + below(children, here) + ")" + ("?" if here in wanted else "")
            choices.append(re.escape(name) + more)
        return "(?:" + "|".join(choices) + ")" if choices else "(?!)"

    return "/" + below(root, ()) if root else "(?!)"


def only_music(folders: tuple[str, ...]) -> str:
    """One slskd share filter that hides everything which is neither a music file (by its ending) nor one of [folders].

    slskd tries each filter, without case, on folder paths and file paths alike, and a filter cannot tell which it has: by its name alone a folder such as
    `Vol. 2` looks like any file. So the folders are named. A folder or a file that appears later is hidden until the settings are written again."""
    endings = "|".join(MUSIC_ENDINGS)
    end = r"(?![\s\S])"  # the very end of the path, in a form both .NET and Python read alike
    return rf"^(?!(?-i:{_tree(folders)}){end})(?![\s\S]*\.(?:{endings}){end})"


def render(config: Config) -> str:
    """slskd's settings. Written as JSON, which YAML reads as it is: a password may hold quotes, `#` or `:`."""
    soulseek: dict[str, object] = {"username": config.username, "password": config.password}
    if config.server:
        host, _, port = config.server.rpartition(":")
        soulseek.update({"address": host, "port": int(port)})
    shares: dict[str, object] = {"directories": list(config.shares), "filters": [*NEVER_SHARED, only_music(config.folders)]}
    if config.shares:
        shares["cache"] = {"retention": RESCAN_MIN}
    else:
        soulseek["distributed_network"] = {"disabled": True}  # nothing to offer: it only costs traffic
    document = {
        "flags": {"no_version_check": True, "no_config_watch": True},
        "soulseek": soulseek,
        "directories": {"downloads": f"{APP_DIR}/downloads", "incomplete": f"{APP_DIR}/incomplete"},
        "shares": shares,
        "transfers": {"upload": {"slots": UPLOAD_SLOTS, "speed_limit": UPLOAD_KIB_S}},
        "retention": {"files": {"complete": KEEP_DOWNLOADS_MIN, "incomplete": KEEP_DOWNLOADS_MIN}},
        "web": {
            "https": {"disabled": True},
            "authentication": {
                "username": config.web_user,
                "password": config.web_password,
                "api_keys": {"encore": {"key": config.api_key, "role": "readwrite", "cidr": "0.0.0.0/0,::/0"}},
            },
        },
    }
    return f"# start {config.start}\n" + json.dumps(document, indent=2, ensure_ascii=False) + "\n"


class Folder:
    """The folder shared with slskd, as this server sees it."""

    def __init__(self, path: Path) -> None:
        self.path = path

    @property
    def downloads(self) -> Path:
        return self.path / "downloads"

    def program_is_there(self, now: float | None = None) -> bool:
        """Whether the slskd service of this install is up and watching the folder."""
        try:
            written = (self.path / ALIVE_NAME).stat().st_mtime
        except OSError:
            return False
        return (time.time() if now is None else now) - written < ALIVE_S

    def write(self, config: Config) -> bool:
        """Puts the settings in place, whole or not at all; the same settings again change nothing. True when other settings were there before: slskd starts
        again."""
        text = render(config)
        for folder in (self.downloads, self.path / "incomplete"):
            folder.mkdir(exist_ok=True)
        target = self.path / CONFIG_NAME
        before = None
        with contextlib.suppress(OSError):
            before = target.read_text(encoding="utf-8")
        if before == text:
            return False
        handle, temporary = tempfile.mkstemp(prefix=".encore-slskd-", dir=self.path)  # made for this user alone (0600)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
                out.write(text)
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)
        return before is not None

    def remove(self) -> None:
        (self.path / CONFIG_NAME).unlink(missing_ok=True)

    def sign_in_end(self) -> str | None:
        """Why the running slskd's last sign-in ended, from its own log (the script starts each run with an empty one): `refused` (the name or password),
        `elsewhere` (the same account signed in somewhere else), or `None`."""
        try:
            newest = max((self.path / "logs").glob("*.log"), key=lambda found: found.stat().st_mtime)
            with newest.open("rb") as log:
                log.seek(max(0, newest.stat().st_size - _LOG_TAIL))
                lines = log.read().decode("utf-8", "replace").splitlines()
        except (OSError, ValueError):
            return None
        for line in reversed(lines):
            if _SIGNED_IN in line:
                return None
            if _ELSEWHERE in line:
                return "elsewhere"
            if _REFUSED in line:
                return "refused"
        return None
