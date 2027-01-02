"""Your own music server (P3-11, REQ-INS-08): Encore uses a Navidrome somebody already runs instead of the one it installs.

**Encore never changes that server.** It signs in, reads, plays, and asks it to scan its folder. It makes, renames, removes and
re-passwords no account there (`NavidromeAdmin.read_only` is the one place that holds this), and the only thing it writes on the
computer is its own `Encore/` folder inside the music folder, as with its own music server.

What follows from that:

* Who may use Encore is Encore's own list. The owner is the administrator whose login was given here; everybody else comes by
  invitation and types the name and password of an account they already have there. Any other account of that server is refused
  (audit B-85).
* The choice is made once, while the install has no people: likes, playlists and history belong to account names, so a server
  with people cannot be moved to another music server under them.
* It is kept in `setting` (so the backup carries it): the address, the administrator's name and password. The password is stored as
  it is, like the one the installer makes for the bundled server in `.env`. A token would not do: Navidrome has no key for a
  program, the session its own API hands out ends when unused and only the password starts another, and the token-and-salt pair of
  the Subsonic API does not open that API (which says where the files are) while being just as lasting as the password.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import sqlite3
from collections.abc import Callable
from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx

from . import library
from .auth import subsonic_token
from .config import Settings
from .db import Database
from .navidrome_admin import post_login
from .netaddr import is_private_host
from .place import on_disk

log = logging.getLogger("encore_server.own_server")

SETTING_KEY = "own_music_server"
#: Left in the data folder while an own music server is in use: the `encore` command reads it and leaves the spare one asleep.
MARKER = "own-music-server"
#: The oldest Navidrome whose answers Encore reads (the place of a file relative to its library). Measured on 0.64.2 only.
OLDEST = (0, 55)
#: The account names a phone's login can carry (`auth._USER`).
ACCOUNT_NAME = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
SAMPLE = 50
_LOCAL_NAMES = frozenset({"localhost", "127.0.0.1", "::1"})


class OwnServerError(Exception):
    """A sentence for the person who is connecting their music server."""


@dataclass(frozen=True)
class Stored:
    url: str
    user: str
    password: str = field(repr=False)


@dataclass(frozen=True)
class Report:
    url: str
    user: str
    shown_name: str
    version: str
    songs: int | None
    warnings: tuple[str, ...] = ()


def _http(given: httpx.Client | None, timeout: float = 15.0) -> AbstractContextManager[httpx.Client]:
    """The caller's client as it is, or one of our own that is closed after use."""
    return nullcontext(given) if given is not None else httpx.Client(timeout=timeout)


def in_container() -> bool:
    return Path("/.dockerenv").exists()


def clean_address(text: object, *, container: bool | None = None) -> str:
    """The music server's address as Encore will ask it. `localhost` typed by a person means the computer, which from inside the
    container is `host.docker.internal` (compose.yaml gives it). The password goes there, so plain http only where the app allows it
    (`netaddr.is_private_host`); an address typed without a scheme gets http there and https everywhere else."""
    raw = text.strip() if isinstance(text, str) else ""
    typed_scheme = "://" in raw
    if raw and not typed_scheme:
        raw = "https://" + raw
    try:
        parts = urlsplit(raw)
        host, port = parts.hostname, parts.port
    except ValueError:
        host, port, parts = None, None, None
    if (
        parts is None
        or parts.scheme not in ("http", "https")
        or not host
        or parts.username
        or parts.password
        or parts.query
        or parts.fragment
    ):
        raise OwnServerError("Type the address of your music server, for example 192.168.1.10:4533.")
    if host in _LOCAL_NAMES and (in_container() if container is None else container):
        host = "host.docker.internal"
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc += f":{port}"
    scheme = parts.scheme
    try:
        # judged as the client that will connect reads it, not as another parser does
        private = is_private_host(httpx.URL(f"{scheme}://{netloc}").host)
    except httpx.InvalidURL:
        raise OwnServerError("Type the address of your music server, for example 192.168.1.10:4533.") from None
    if not typed_scheme:
        scheme = "http" if private else "https"
    elif scheme == "http" and not private:
        raise OwnServerError(
            "That address is on the internet, so it must start with https://. Plain http is for your home network or Tailscale."
        )
    return urlunsplit((scheme, netloc, parts.path.rstrip("/"), "", ""))


# ------------------------------------------------------------------------------------------------ what is stored


def stored(conn: sqlite3.Connection) -> Stored | None:
    row = conn.execute("SELECT value FROM setting WHERE key = ?", (SETTING_KEY,)).fetchone()
    if row is None:
        return None
    try:
        value = json.loads(row["value"])
        return Stored(str(value["url"]), str(value["user"]), str(value["password"]))
    except (ValueError, KeyError, TypeError):
        # Never fall back to the spare server in silence: it has none of this household's accounts.
        raise RuntimeError("The stored details of your music server cannot be read. Restore a backup (encore restore).") from None


def _put(conn: sqlite3.Connection, what: Stored) -> None:
    conn.execute(
        "INSERT OR REPLACE INTO setting (key, value) VALUES (?, ?)",
        (SETTING_KEY, json.dumps({"url": what.url, "user": what.user, "password": what.password})),
    )


def mark(data_dir: Path, own: bool) -> None:
    """Keeps [MARKER] saying what the database says. Not fatal: without it the spare music server only runs for nothing."""
    try:
        if own:
            (data_dir / MARKER).write_text("yes\n", encoding="utf-8")
        else:
            (data_dir / MARKER).unlink(missing_ok=True)
    except OSError as error:
        log.warning("could not note which music server is used: %s", type(error).__name__)


def apply(settings: Settings, db: Database) -> Settings:
    """[settings] pointed at the person's own music server when one is connected. Its web page is never passed through Encore: it has
    an address of its own, and the accounts there are not Encore's to guard."""
    with db.read() as conn:
        what = stored(conn)
    mark(settings.data_dir, what is not None)
    if what is None:
        return settings
    return replace(
        settings,
        navidrome_url=what.url,
        navidrome_admin_user=what.user,
        navidrome_admin_password=what.password,
        own_music_server=True,
        music_web_page=False,
    )


# ------------------------------------------------------------------------------------------------ looking at their server (reads only)


def _subsonic(client: httpx.Client, url: str, user: str, password: str, method: str) -> dict[str, Any]:
    salt = secrets.token_hex(6)
    query = {"u": user, "t": subsonic_token(password, salt), "s": salt, "v": "1.16.1", "c": "encore-server", "f": "json"}
    body = client.get(f"{url}/rest/{method}.view", params=query).json().get("subsonic-response")
    if not isinstance(body, dict):
        raise ValueError("no subsonic answer")
    return body


def _version_of(text: str) -> tuple[int, int]:
    found = re.match(r"\s*v?(\d+)\.(\d+)", text)
    return (int(found[1]), int(found[2])) if found else (0, 0)


def _sign_in(client: httpx.Client, url: str, user: str, password: str) -> dict[str, Any]:
    answer = post_login(client, url, user, password, tries=1)
    if answer.status_code == 429:
        raise OwnServerError(
            "Your music server is refusing sign-ins for a minute because there were too many. Wait a minute and try again."
        )
    if answer.status_code != 200:
        raise OwnServerError("Your music server did not accept that name and password.")
    body = answer.json()
    if not isinstance(body, dict) or not body.get("token"):
        raise OwnServerError("That address did not answer like a music server.")
    return body


def check(
    address: object,
    user: object,
    password: object,
    music_dir: Path,
    *,
    client: httpx.Client | None = None,
    container: bool | None = None,
) -> tuple[Report, Stored]:
    """Everything REQ-INS-08 asks before a music server is used: that it is a Navidrome new enough, that the login is an
    administrator's, how many songs it holds, and that the songs it lists are in the folder Encore was installed with. Only reads."""
    url = clean_address(address, container=container)
    name = user.strip() if isinstance(user, str) else ""
    secret = password if isinstance(password, str) else ""
    if not name or not secret:
        raise OwnServerError("Type the name and password of an administrator of your music server.")
    if not ACCOUNT_NAME.match(name):
        raise OwnServerError(
            "That account name has characters an Encore phone cannot sign in with (use letters, digits, . - _ @)."
        )
    with _http(client) as http:
        try:
            try:
                ping = _subsonic(http, url, name, secret, "ping")
            except (httpx.HTTPError, ValueError, AttributeError):
                raise OwnServerError(
                    f"Your music server could not be reached at {url}. Check the address; it must be one this computer can open."
                ) from None
            if str(ping.get("type", "")).lower() != "navidrome":
                raise OwnServerError(
                    "Encore can use a Navidrome music server only. What answers at that address is something else."
                )
            version = str(ping.get("serverVersion", "")).split(" ")[0]
            if _version_of(version) < OLDEST:
                raise OwnServerError(
                    f"Your Navidrome is version {version or 'unknown'}; Encore needs {OLDEST[0]}.{OLDEST[1]} or newer."
                )
            session = _sign_in(http, url, name, secret)
            if not session.get("isAdmin"):
                raise OwnServerError("That account is not an administrator of your music server. Use one that is.")
            headers = {"X-ND-Authorization": f"Bearer {session['token']}"}
            status = _subsonic(http, url, name, secret, "getScanStatus").get("scanStatus") or {}
            songs = status.get("count")
            songs = songs if isinstance(songs, int) else None
            warnings: list[str] = []
            libraries = http.get(f"{url}/api/library", headers=headers)
            if libraries.status_code == 200 and isinstance(libraries.json(), list) and len(libraries.json()) > 1:
                warnings.append(
                    f"Your music server has {len(libraries.json())} libraries. Everybody you invite to Encore sees the songs of all of them."
                )
            listed = http.get(f"{url}/api/song?_start=0&_end={SAMPLE}&_sort=id&_order=ASC", headers=headers)
            if listed.status_code != 200 or not isinstance(listed.json(), list):
                raise OwnServerError("Your music server did not list its songs, so Encore cannot check the music folder.")
            sample = [
                song for song in listed.json() if isinstance(song, dict) and isinstance(song.get("path"), str) and song["path"]
            ]
        except (httpx.HTTPError, ValueError):
            raise OwnServerError("Your music server stopped answering while it was being checked. Try again.") from None
    found = 0
    for song in sample:
        file = on_disk(music_dir, song["path"])
        size = song.get("size")
        if file is not None and (not isinstance(size, int) or file.stat().st_size == size):
            found += 1
    if sample and found == 0:
        raise OwnServerError(
            f"None of the songs your music server lists is in the music folder Encore was installed with ({music_dir} inside Encore). "
            "Encore must be given the same folder your music server reads."
        )
    if not sample:
        warnings.append("Your music server lists no songs yet, so Encore could not check that both read the same folder.")
    elif found < len(sample):
        warnings.append(
            f"{len(sample) - found} of the {len(sample)} songs looked at are not in Encore's music folder: they play, but Encore cannot "
            "read their files."
        )
    folder = music_dir / "Encore"
    if not folder.is_dir() or not os.access(folder, os.W_OK):
        raise OwnServerError("Encore cannot write its own folder, Encore, inside your music folder.")
    shown = library.person_name(session.get("name"), name)
    account = str(session.get("username") or name)
    return Report(url, account, shown, version, songs, tuple(warnings)), Stored(url, account, secret)


def has_people(db: Database) -> bool:
    with db.read() as conn:
        return conn.execute("SELECT 1 FROM person LIMIT 1").fetchone() is not None


TOO_LATE = "This server already has people, so its music server cannot be changed: their likes and playlists belong to it."


def attach(conn: sqlite3.Connection, report: Report, what: Stored) -> sqlite3.Row:
    """Stores the choice and makes the administrator the owner, in the caller's one write transaction."""
    if conn.execute("SELECT 1 FROM person LIMIT 1").fetchone() is not None:
        raise OwnServerError(TOO_LATE)
    _put(conn, what)
    return library.ensure_person(conn, report.user, admin=True, display_name=report.shown_name)


def set_password(db: Database, password: object, *, client: httpx.Client | None = None) -> None:
    """The administrator's password was changed in the music server: Encore is told the new one, once it works."""
    with db.read() as conn:
        what = stored(conn)
    if what is None:
        raise OwnServerError("This server uses the music server Encore installed, not one of your own.")
    secret = password if isinstance(password, str) else ""
    try:
        with _http(client) as http:
            _sign_in(http, what.url, what.user, secret)
    except (httpx.HTTPError, ValueError):
        raise OwnServerError(f"Your music server could not be reached at {what.url}.") from None
    with db.tx() as conn:
        _put(conn, replace(what, password=secret))


def health(what: Stored, *, client: httpx.Client | None = None) -> str:
    """`ok`, `password-changed` or `unreachable`."""
    try:
        with _http(client, 10.0) as http:
            answer = _subsonic(http, what.url, what.user, what.password, "ping")
    except (httpx.HTTPError, ValueError, AttributeError):
        return "unreachable"
    if answer.get("status") == "ok":
        return "ok"
    error = answer.get("error")
    return "password-changed" if isinstance(error, dict) and error.get("code") == 40 else "unreachable"


# ------------------------------------------------------------------------------------------------ the command door


def command(
    args: list[str],
    stdin: Any,
    stdout: Any,
    stderr: Any,
    *,
    settings: Settings | None = None,
    client: Callable[[], httpx.Client | None] | None = None,
) -> int:
    """`python -m encore_server music-server use|password|status` (`encore music-server` runs it). Secrets come as JSON on standard
    input, never on a command line."""
    settings = settings or Settings.from_env()
    db = Database(settings.db_path)
    make = client or (lambda: None)
    word = args[0] if args else "status"
    try:
        if word == "status":
            with db.read() as conn:
                what = stored(conn)
            if what is None:
                stdout.write("own=no\n")
            else:
                stdout.write(f"own=yes\naddress={what.url}\naccount={what.user}\nhealth={health(what, client=make())}\n")
            return 0
        try:
            details = json.loads(stdin.read() or "{}")
            if not isinstance(details, dict):
                raise ValueError
        except ValueError:
            stderr.write("music-server: expected the details as JSON on standard input.\n")
            return 2
        if word == "use":
            if has_people(db):
                raise OwnServerError(TOO_LATE)
            report, what = check(
                details.get("url"), details.get("username"), details.get("password"), settings.music_dir, client=make()
            )
            with db.tx() as conn:
                attach(conn, report, what)
            mark(settings.data_dir, True)
            (settings.data_dir / "setup-complete").write_text("done\n", encoding="utf-8")
            stdout.write(f"address={report.url}\nowner={report.user}\nversion={report.version}\n")
            if report.songs is not None:
                stdout.write(f"songs={report.songs}\n")
            for warning in report.warnings:
                stdout.write(f"warning={warning}\n")
            return 0
        if word == "password":
            set_password(db, details.get("password"), client=make())
            stdout.write("password=stored\n")
            return 0
        stderr.write("music-server: use `use`, `password` or `status`.\n")
        return 2
    except OwnServerError as error:
        stderr.write(f"music-server: {error}\n")
        return 2
