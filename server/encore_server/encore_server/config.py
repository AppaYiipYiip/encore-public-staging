"""Settings, read from the environment (the container sets them; defaults suit a development machine)."""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import setup_code

log = logging.getLogger("encore_server.config")


def clean_time_zone(text: str) -> str:
    """The Host's time zone as an IANA name the server can really load (`zoneinfo`), else `UTC`. Empty is UTC without a word; a name that does not load is UTC with one line in the log (the zone data
    is the `tzdata` package's, so a name that is right loads on any image)."""
    name = text.strip()
    if not name:
        return "UTC"
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        log.warning(
            "ENCORE_TIME_ZONE=%r is not a time zone this server knows (use a name such as Europe/Paris): counting in UTC", name
        )
        return "UTC"
    return name


def clean_url(text: str) -> str:
    """An address as phones should be told it: `http(s)://host[:port]` with nothing after it; anything else is "unknown"."""
    text = text.strip().rstrip("/")
    return text if re.fullmatch(r"https?://[A-Za-z0-9.-]+(:[0-9]{1,5})?", text) else ""


#: The Host's choice of the pace at YouTube (D-67, owner 7 Nov 2026): 3 to 8 seconds on average between background requests, 4 unless the Host says otherwise.
#: 3 saves 200 songs in about 10 minutes, 4 in about 13, 8 in about 27. Outside the range the nearest end is used, so a typo cannot switch pacing off.
MIN_PACE_S = 3.0
MAX_PACE_S = 8.0
DEFAULT_PACE_S = 4.0


def pace_from(value: str) -> float:
    """The pace a Host wrote in `ENCORE_YOUTUBE_PACE_S`: nothing or something that is not a number is the default, anything else is held to 3 to 8."""
    try:
        wanted = float(value.strip())
    except ValueError:
        return DEFAULT_PACE_S
    if wanted != wanted:  # NaN
        return DEFAULT_PACE_S
    return min(MAX_PACE_S, max(MIN_PACE_S, wanted))


@dataclass(frozen=True)
class Settings:
    data_dir: Path = Path("/data")
    music_dir: Path = Path("/music")
    navidrome_url: str = "http://navidrome:4533"
    host: str = "0.0.0.0"  # noqa: S104 - a container: the published port is the only way in
    port: int = 4533
    server_name: str = "My music server"
    #: Addresses (or networks, `10.0.0.0/8`) of the proxies in front of this server whose `X-Forwarded-For` is believed, besides this machine, the
    #: home and Docker networks and Tailscale, which always are (AUDIT B11). Empty is right for the guided install.
    trusted_proxies: tuple[str, ...] = ()
    #: Where a friend gets the Android app, when the owner has somewhere to send them (an address; docs/10 D-40 is open: there is no store). The join page shows
    #: "Get Encore" only when this is set; otherwise it says to ask the person who invited them.
    app_url: str = ""
    log_level: str = "INFO"
    youtube: bool = True
    #: The server fetches, checks and switches to a newer yt-dlp by itself (docs/11 ADR-R39). Off for a Host who pins versions or has no outside access.
    auto_tools: bool = True
    #: The addresses this server tells its phones about (docs/11 ADR-R40): the installer writes the home one, `encore funnel on` the away one. Empty: unknown.
    home_url: str = ""
    away_url: str = ""
    #: The time zone "today" is counted in on the admin Home (`ENCORE_TIME_ZONE`, an IANA name; the installer writes the computer's own). UTC when it is empty or not a zone this server knows.
    time_zone: str = "UTC"
    #: The setup code of a server whose owner is made in the browser (docs/36 section 2): empty once there is nobody to make (the headless door) or a code that is not well formed.
    setup_code: str = field(default="", repr=False)
    #: The helper (docs/36 section 3): the socket the Encore server asks it through and the token that goes with it. Both come from the compose override `encore helper install` writes; empty: no helper.
    helper_socket: str = ""
    helper_token: str = field(default="", repr=False)
    #: Mean seconds between the background look-ups and downloads at YouTube (D-67): the Host picks 3 to 8 in `.env`, 4 by default; a test may set 0 (no pacing).
    youtube_pace_s: float = DEFAULT_PACE_S
    fault: str = ""
    #: The catalogue (Deezer's public search, docs/11 ADR-R47): this server asks it for pictures and answers its phones' search, artist and album pages from
    #: it. It is not a choice of the Host's: always on for a server. Off only in the project's own test rigs (`ENCORE_TEST_NO_CATALOGUE=1`).
    catalogue: bool = True
    #: This install's settings file still says `ENCORE_CATALOGUE=0` from when it was a choice. Ignored, except that Real albums does not start by itself (host_settings).
    catalogue_was_off: bool = False
    #: Suggestions: song radio (`GET recs/radio`, recs.py). It asks the catalogue, so it needs that too. Off (`ENCORE_RECOMMENDATIONS=0`), the
    #: feature is not listed and the phones show no "Start radio".
    recommendations: bool = True
    #: Lyrics, asked of one outside source by THIS server once for everybody (REQ-PLR-15, docs/23 section 3, ADR-R38). Off (`ENCORE_LYRICS=0`), no
    #: request is ever opened to it and the feature is not listed: the phones then show only the lyrics their songs' own files carry.
    lyrics: bool = True
    #: P3-34 (audit B-56): the music server's OWN web page, sign-in and `/api` through this server's address. Shut by default for everybody; on, they open only to a visitor the
    #: server can PROVE is on the home network (`netaddr.provably_home`). The Subsonic API (`/rest`) is the apps' door and is not governed by this.
    music_web_page: bool = False
    #: N-34, the album pass and the keeper's question about a NEW keep (which album is this song on): `ENCORE_ALBUM_PASS=0` stops BOTH (nothing is asked of the catalogue for an album and
    #: nothing is stamped); it is NOT `ENCORE_CATALOGUE=0`, which also stops the pictures and the catalogue's pages. A stamp is permanent and reaches the Host's disk through a later keep, so a
    #: Host who does not want it can say so.
    album_pass: bool = True
    #: Keeping (docs/04 D-3): saved songs are copied into the music folder. Off, everything still plays by streaming.
    keep: bool = True
    #: The worker threads that do background work; off in tests, which run the scheduler by hand.
    workers: bool = True
    #: slskd's download folder as this server sees it (P4-04, docs/35 "Yours"): written by the compose override `encore soulseek downloads` makes. `None`: not shared.
    slskd_downloads: Path | None = None
    #: The places on the computer of that folder and of the music folder, from the same override: inside the container every shared folder has one name, so these are
    #: how the server can refuse a download folder that holds the music or the system (`lossless/folders.py`).
    slskd_downloads_host: str = ""
    music_host: str = ""
    #: The folder shared with Encore's own slskd (docs/35 "Runs"), set in the image; a test may name another Soulseek server (`host:port`) for slskd.
    slskd_dir: Path | None = None
    slskd_server: str = ""
    #: The music server is one the person already runs (P3-11, `own_server.py`): never read from the environment, set from the database at start. Encore then changes nothing there.
    own_music_server: bool = False
    #: The administrator the installer made in the music server, for scans and looking songs up. Nobody else's login.
    navidrome_admin_user: str = ""
    navidrome_admin_password: str = ""
    #: The folder of the app built for the browser (P6-02, `ENCORE_WEB_APP_DIR`); `None`: the package's own `web_app/`. No build there: no browser app.
    web_app_dir: Path | None = None
    min_free_gb: float = 10.0
    #: The Host's limits on what Encore keeps, until the Storage page stores another choice (P3-13): the room for kept songs (0: no limit) and the biggest one song.
    max_kept_gb: float = 0.0
    max_file_mb: int = 250
    max_song_minutes: int = 150
    #: A song nobody saved is kept once it was played on this many different days.
    keep_after_play_days: int = 2
    #: How often the server looks at the music server's songs to give them refs (0 turns it off).
    scan_every_min: int = 60
    extras: dict[str, str] = field(default_factory=dict)

    @property
    def db_path(self) -> Path:
        return self.data_dir / "encore.db"

    @staticmethod
    def from_env(env: dict[str, str] | None = None) -> Settings:
        e = dict(os.environ) if env is None else env
        return Settings(
            data_dir=Path(e.get("ENCORE_DATA_DIR", "/data")),
            music_dir=Path(e.get("ENCORE_MUSIC_DIR", "/music")),
            web_app_dir=Path(e["ENCORE_WEB_APP_DIR"]) if e.get("ENCORE_WEB_APP_DIR", "").strip() else None,
            navidrome_url=e.get("ENCORE_NAVIDROME_URL", "http://navidrome:4533").rstrip("/"),
            host=e.get("ENCORE_HOST", "0.0.0.0"),  # noqa: S104
            port=int(e.get("ENCORE_PORT", "4533")),
            server_name=e.get("ENCORE_SERVER_NAME", "My music server"),
            trusted_proxies=tuple(p.strip() for p in e.get("ENCORE_TRUSTED_PROXIES", "").split(",") if p.strip()),
            app_url=e.get("ENCORE_APP_URL", "").strip(),
            log_level=e.get("ENCORE_LOG_LEVEL", "INFO").upper(),
            youtube=e.get("ENCORE_YOUTUBE", "1").strip().lower() not in ("0", "false", "no"),
            auto_tools=e.get("ENCORE_AUTO_TOOLS", "1").strip().lower() not in ("0", "false", "no"),
            home_url=clean_url(e.get("ENCORE_HOME_URL", "")),
            away_url=clean_url(e.get("ENCORE_AWAY_URL", "")),
            time_zone=clean_time_zone(e.get("ENCORE_TIME_ZONE", "")),
            helper_socket=e.get("ENCORE_HELPER_SOCKET", "").strip(),
            helper_token=e.get("ENCORE_HELPER_TOKEN", "").strip(),
            setup_code=setup_code.show(e.get("ENCORE_SETUP_CODE", ""))
            if setup_code.well_formed(e.get("ENCORE_SETUP_CODE", ""))
            else "",
            youtube_pace_s=pace_from(e.get("ENCORE_YOUTUBE_PACE_S", "")),
            fault=e.get("ENCORE_FAULT", "").strip(),
            catalogue=e.get("ENCORE_TEST_NO_CATALOGUE", "").strip() != "1",
            catalogue_was_off=e.get("ENCORE_CATALOGUE", "1").strip().lower() in ("0", "false", "no"),
            recommendations=e.get("ENCORE_RECOMMENDATIONS", "1").strip().lower() not in ("0", "false", "no"),
            lyrics=e.get("ENCORE_LYRICS", "1").strip().lower() not in ("0", "false", "no"),
            slskd_downloads=Path(e["ENCORE_SLSKD_DOWNLOADS"].strip()) if e.get("ENCORE_SLSKD_DOWNLOADS", "").strip() else None,
            slskd_downloads_host=e.get("ENCORE_SLSKD_DOWNLOADS_HOST", "").strip(),
            music_host=e.get("ENCORE_MUSIC_HOST", "").strip(),
            slskd_dir=Path(e["ENCORE_SLSKD_DIR"].strip()) if e.get("ENCORE_SLSKD_DIR", "").strip() else None,
            slskd_server=e.get("ENCORE_SLSKD_SERVER", "").strip(),
            music_web_page=e.get("ENCORE_MUSIC_WEB_PAGE", "0").strip().lower() in ("1", "true", "yes"),
            album_pass=e.get("ENCORE_ALBUM_PASS", "1").strip().lower() not in ("0", "false", "no"),
            keep=e.get("ENCORE_KEEP", "1").strip().lower() not in ("0", "false", "no"),
            workers=e.get("ENCORE_WORKERS", "1").strip().lower() not in ("0", "false", "no"),
            navidrome_admin_user=e.get("ENCORE_NAVIDROME_ADMIN_USER", "").strip(),
            navidrome_admin_password=e.get("ENCORE_NAVIDROME_ADMIN_PASSWORD", ""),
            min_free_gb=float(e.get("ENCORE_MIN_FREE_GB", "10")),
            max_kept_gb=float(e.get("ENCORE_MAX_KEPT_GB", "0")),
            max_file_mb=int(e.get("ENCORE_MAX_FILE_MB", "250")),
            max_song_minutes=int(e.get("ENCORE_MAX_SONG_MINUTES", "150")),
            keep_after_play_days=int(e.get("ENCORE_KEEP_AFTER_PLAY_DAYS", "2")),
            scan_every_min=int(e.get("ENCORE_SCAN_EVERY_MIN", "60")),
        )
