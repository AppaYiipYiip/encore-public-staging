"""`python -m encore_server setup`: the steps of a first install that live inside the music server (docs/tasks P3-05).

The installer starts the two containers and then runs this inside the Encore one, with the owner's choices on standard input (never on
the command line, where `ps` and shell history would show a password). It makes, once:

* the music server's own administrator for the Encore server (the name and the generated password are in the install's `.env`), which the
  server uses to scan the library and to make accounts for the people the owner invites; and
* the owner's account, an ordinary account that nobody else knows the password of. The first person to sign in on a new server is its owner.

Running it again is safe: what exists is left as it is and said so. Nothing here prints or logs a password.
"""

from __future__ import annotations

import json
import logging
import sqlite3
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, TextIO

import httpx

from . import library, own_server
from .accounts import clean_password, clean_username
from .config import Settings
from .db import Database
from .errors import ApiError
from .navidrome_admin import AdminUnavailable, NameTaken, NavidromeAdmin, post_login

log = logging.getLogger("encore_server.setup")


class SetupError(Exception):
    """A step of the first install that cannot go on. The message is a sentence for the person running the installer."""


@dataclass(frozen=True)
class SetupResult:
    #: "created" or "existing", for the Encore server's own account in the music server and for the owner's.
    administrator: str
    owner: str


def wait_for_music_server(
    base_url: str,
    *,
    seconds: float = 120.0,
    client: httpx.Client | None = None,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> None:
    """Returns once the music server answers `/ping`; a sentence ([SetupError]) when it does not within [seconds]."""
    http = client or httpx.Client(timeout=5.0)
    end = clock() + seconds
    while True:
        try:
            if http.get(f"{base_url.rstrip('/')}/ping").status_code == 200:
                return
        except httpx.HTTPError as error:
            log.debug("the music server is not up yet: %s", type(error).__name__)
        if clock() >= end:
            raise SetupError("The music server did not start in time. Run `encore logs` to see why.")
        sleep(2.0)


#: What a person is told when the music server keeps answering "too many sign-ins" even after waiting: not a wrong password, not a broken install.
TOO_MANY_SIGN_INS = "The music server is refusing sign-ins for a minute because there were too many in a short time. Wait a minute and run the installer again."


def signs_in(
    base_url: str, user: str, password: str, *, client: httpx.Client, sleep: Callable[[float], None] = time.sleep
) -> bool:
    """Whether the music server lets [user] in with [password]."""
    try:
        answer = post_login(client, base_url, user, password, sleep=sleep)
    except httpx.HTTPError:
        return False
    if answer.status_code == 429:
        raise SetupError(TOO_MANY_SIGN_INS)
    return answer.status_code == 200


def ensure_administrator(
    base_url: str, user: str, password: str, *, client: httpx.Client, sleep: Callable[[float], None] = time.sleep
) -> str:
    """The music server's first account is its administrator, made by one call while it has no accounts at all (the call is refused after
    that). `"existing"` when this account already signs in; [SetupError] when the music server has other accounts and refuses this one."""
    base = base_url.rstrip("/")
    try:
        signed_in = post_login(client, base, user, password, sleep=sleep)
        if signed_in.status_code == 200:
            return "existing"
        if signed_in.status_code == 429:
            raise SetupError(TOO_MANY_SIGN_INS)
        made = client.post(f"{base}/auth/createAdmin", json={"username": user, "password": password})
    except httpx.HTTPError as error:
        raise SetupError("The music server is not answering.") from error
    if made.status_code in (200, 201):
        return "created"
    raise SetupError(
        "The music server already has accounts, and it does not accept the account this install made for it. "
        "This happens when an older install left its data behind: run `encore uninstall --everything` and install again."
    )


def run_administrator(settings: Settings, *, client: httpx.Client | None = None, wait: bool = True) -> str:
    """Makes the music server's own administrator for this Encore server, once (`"created"`, or `"existing"` when it already signs in). **Every install does this, whichever
    door makes the owner, as soon as the music server answers**: a music server with no account at all hands its first one to whoever asks (`/auth/createAdmin`), so it must
    never be left empty while a Host has not yet made theirs (docs/36 section 2). [SetupError] says what to do when it cannot."""
    if not (settings.navidrome_admin_user and settings.navidrome_admin_password):
        raise SetupError(
            "This install has no account for the music server (ENCORE_NAVIDROME_ADMIN_USER and _PASSWORD are not set)."
        )
    http = client or httpx.Client(timeout=15.0)
    if wait:
        wait_for_music_server(settings.navidrome_url, client=http)
    return ensure_administrator(
        settings.navidrome_url, settings.navidrome_admin_user, settings.navidrome_admin_password, client=http
    )


def run_setup(settings: Settings, owner: dict[str, Any], *, client: httpx.Client | None = None, wait: bool = True) -> SetupResult:
    """Makes the music server's administrator and the owner's account; see the module's text. [SetupError] says what to do when it cannot."""
    try:
        username = clean_username(owner.get("username"))
        password = clean_password(owner.get("password"), username)
    except ApiError as error:
        raise SetupError(error.message) from error
    shown = owner.get("name")
    display = library.person_name(shown, username)

    http = client or httpx.Client(timeout=15.0)
    administrator = run_administrator(settings, client=http, wait=wait)

    admin = NavidromeAdmin(settings.navidrome_url, settings.navidrome_admin_user, settings.navidrome_admin_password, client=http)
    try:
        admin.create_user(username, display, password)
        made = "created"
    except NameTaken:
        # An earlier install that was interrupted already made this account. The same password is fine; a different one must not be
        # taken for granted, or the person would believe the new password is the one that works.
        if not signs_in(settings.navidrome_url, username, password, client=http):
            raise SetupError(
                f'An account named "{username}" already exists on this server, made by an install that was interrupted, with a '
                "different password. Type the password you chose the first time, or run `encore uninstall --everything` and install again."
            ) from None
        made = "existing"
    except AdminUnavailable as error:
        raise SetupError(error.message) from error
    return SetupResult(administrator=administrator, owner=made)


def _own_music_server(settings: Settings) -> bool:
    """Whether a music server of the person's own was connected (`own_server.py`), read from the database if there is one."""
    if not settings.db_path.is_file():
        return False
    try:
        with Database(settings.db_path).read() as conn:
            return own_server.stored(conn) is not None
    except sqlite3.OperationalError:
        return False  # a database with no `setting` table yet


def command(
    stdin: TextIO = sys.stdin,
    stdout: TextIO = sys.stdout,
    stderr: TextIO = sys.stderr,
    settings: Settings | None = None,
    *,
    administrator_only: bool = False,
) -> int:
    """`setup` on the command line: the owner as JSON on [stdin] (`username`, `password`, optional `name`). 0 when done, 2 for a sentence. With [administrator_only]
    (`setup --administrator-only`: nothing is read) only the music server's own administrator is made: what every install does, the owner being made in the browser."""
    settings = settings or Settings.from_env()
    if _own_music_server(settings):
        # Their music server is theirs: this install makes no account in it (P3-11), and the spare one is asleep.
        if not administrator_only:
            stderr.write("setup: this install uses your own music server; sign in with your account on it.\n")
            return 2
        stdout.write("administrator=own\n")
        return 0
    if administrator_only:
        try:
            stdout.write(f"administrator={run_administrator(settings)}\n")
        except SetupError as error:
            stderr.write(f"setup: {error}\n")
            return 2
        return 0
    try:
        owner = json.loads(stdin.read() or "{}")
        if not isinstance(owner, dict):
            raise ValueError
    except ValueError:
        stderr.write("setup: expected the owner's details as JSON on standard input.\n")
        return 2
    try:
        result = run_setup(settings, owner)
    except SetupError as error:
        stderr.write(f"setup: {error}\n")
        return 2
    stdout.write(f"administrator={result.administrator}\nowner={result.owner}\n")
    return 0


def default_owner_account(settings: Settings, owner: dict[str, Any]) -> SetupResult:
    """What the browser's first-run step calls (`owner_setup`): the same steps as the command, with a wait for the music server short enough for a page to bear."""
    wait_for_music_server(settings.navidrome_url, seconds=20.0)
    return run_setup(settings, owner, wait=False)
