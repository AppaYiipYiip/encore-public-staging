"""slskd when Encore runs it (docs/35 "Encore runs it"): the settings file that is its on and off switch, and whether the program is there at all.

The install's compose file has an `slskd` service that does nothing until `encore-slskd.yml` appears in the folder the two share: the file present means "run",
changed means "start again with these", gone means "stop" (the small script in `deploy/compose.yaml`). **Only the server writes it** (the `encore` command stores
the choice, and the server's worker follows it): the file holds the Soulseek password and the key, and is for the server's and slskd's user alone.
"""

from __future__ import annotations

import json
import os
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
#: Files that are never music: pictures, documents, programs, videos. A rule on the END of a name, never "audio files only": slskd applies these to folder
#: names too, and such a rule would leave whole folders out.
NOT_MUSIC = (
    r"(?i)\.(jpe?g|png|gif|webp|bmp|tiff?|heic|avif|pdf|docx?|xlsx?|pptx?|od[tsp]|rtf|txt|md|nfo|log|cue|m3u8?|pls|sfv|lrc|json|xml|yml|yaml|ini|db|html?"
    r"|url|lnk|torrent|zip|rar|7z|tar|gz|iso|exe|msi|apk|dmg|bat|cmd|sh|py|js|mp4|mkv|avi|mov|wmv|webm|srt|sub|ass)$"
)
#: Never shared, whatever is shared: hidden files and folders, the half-made copies of `deliver.py`, and what is not music.
NEVER_SHARED = (r"[\\/]\.", r"\.encore-lossless-", NOT_MUSIC)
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
    #: `host:port` of the Soulseek server, only for tests; empty is slskd's own default
    server: str = ""
    #: counted up to start slskd again with the same choices ("Reconnect")
    start: int = 0


def render(config: Config) -> str:
    """slskd's settings. Written as JSON, which YAML reads as it is: a password may hold quotes, `#` or `:`."""
    soulseek: dict[str, object] = {"username": config.username, "password": config.password}
    if config.server:
        host, _, port = config.server.rpartition(":")
        soulseek.update({"address": host, "port": int(port)})
    shares: dict[str, object] = {"directories": list(config.shares), "filters": list(NEVER_SHARED)}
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

    def write(self, config: Config) -> None:
        """Puts the settings in place, whole or not at all; the same settings again change nothing (a change starts slskd again)."""
        text = render(config)
        for folder in (self.downloads, self.path / "incomplete"):
            folder.mkdir(exist_ok=True)
        target = self.path / CONFIG_NAME
        try:
            if target.read_text(encoding="utf-8") == text:
                return
        except OSError:
            pass
        handle, temporary = tempfile.mkstemp(prefix=".encore-slskd-", dir=self.path)  # made for this user alone (0600)
        try:
            with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as out:
                out.write(text)
            os.replace(temporary, target)
        finally:
            Path(temporary).unlink(missing_ok=True)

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
