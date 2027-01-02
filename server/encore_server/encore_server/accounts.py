"""People (docs/21, docs/tasks P3-01): invitations, joining, the owner's list of people, password resets, and the limits that keep a stranger
from guessing a password.

Passwords live in the music server only; this module hands one over when an account is made or changed and keeps nothing of it. Codes
(an invitation, a reset) are shown once and kept as a hash. Everything a person *has* (likes, playlists, history) belongs to the `person`
row and is deleted with it.
"""

from __future__ import annotations

import contextlib
import hashlib
import logging
import re
import secrets
import sqlite3
import threading
import time
import weakref
from collections import defaultdict, deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from . import library
from .auth import issue_device
from .db import Database
from .errors import ApiError
from .ids import is_id, new_id, now_ms
from .music_names import music_account_locked, music_user_key, people_of_music_user, person_of_music_user
from .navidrome_admin import NameTaken, NavidromeAdmin, ReadOnlyMusicServer
from .notifications import Notifications

log = logging.getLogger("encore_server.accounts")

INVITE_TTL_S = 7 * 24 * 3600

#: How long after an invitation was used the same name and password may ask again for the answer to the join, which may have been lost on the way (B15).
REJOIN_WINDOW_S = 600
RESET_TTL_S = 3600

_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTVWXYZ23456789"  # no 0/O, 1/I/L: a code is read out and typed
_USERNAME = re.compile(r"^[a-z0-9][a-z0-9._-]{1,30}[a-z0-9]$")
_RESERVED = frozenset(
    {"admin", "administrator", "root", "encore", "encore-admin", "navidrome", "system", "owner", "guest", "everyone"}
)

INVALID_CODE = "That invitation is not valid any more. Ask for a new one."
RESET_REFUSED = (
    "The reset link or new password was not accepted. Use the newest link and a password of 8 to 128 characters that is not your username, "
    "or ask the owner for a new link."
)


def new_code() -> str:
    """Twelve characters in three groups, like `K7M2-QX9P-4RTV`."""
    raw = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(12))
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def hash_code(code: str) -> str:
    """The code as it is stored: typed in any case, with or without dashes and spaces, it is the same code."""
    cleaned = re.sub(r"[^A-Za-z0-9]", "", code).upper()
    return hashlib.sha256(cleaned.encode()).hexdigest()


def clean_username(value: object) -> str:
    name = value.strip().lower() if isinstance(value, str) else ""
    if not _USERNAME.match(name):
        raise ApiError(
            "validation",
            "A username is 3 to 32 letters, digits, dots, dashes or underscores, starting and ending with a letter or digit.",
        )
    if name in _RESERVED:
        raise ApiError("conflict", "That name is not available. Choose another.")
    return name


def clean_password(value: object, username: str = "") -> str:
    if not isinstance(value, str) or not 8 <= len(value) <= 128:
        raise ApiError("validation", "A password is 8 to 128 characters.")
    if value.lower() == username.lower():
        raise ApiError("validation", "The password cannot be the same as the name.")
    return value


class Limiter:
    """A sliding window per key, in memory: [allow] says how many milliseconds to wait, or `None` when the request may go on.

    A restart forgets it, which is fine for what it is for (five wrong passwords a minute); the lock after twenty is in the database."""

    #: A cancelled request can abandon a worker while it holds a login-check slot. The request's holder returns it immediately, and this
    #: expiry is the second layer: a later reservation never lets a dead worker hold a slot forever.
    IN_FLIGHT_TTL_S = 90.0

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._inflight: dict[str, dict[str, _InFlight]] = {}
        self._next_reservation = 0
        self._lock = threading.Lock()

    def reserve(self, key: str, credential: str, ceiling: int) -> Reservation | None:
        """Takes one slot of [key] for this distinct credential, unless [ceiling] distinct credentials are already being checked.

        Repeated calls with the same login share one slot and hold a reference to it; the raw credential is never kept, only its digest.
        A returned reservation has a generation so an abandoned, expired worker cannot release a newer check of the same credential.
        """
        now = self._clock()
        with self._lock:
            self._drop_stale_in_flight(now)
            entries = self._inflight.setdefault(key, {})
            if held := entries.get(credential):
                held.references += 1
                held.touched_at = now
                return Reservation(key, credential, held.generation)
            if len(entries) >= ceiling:
                return None
            self._next_reservation += 1
            held = _InFlight(1, now, self._next_reservation)
            entries[credential] = held
            return Reservation(key, credential, held.generation)

    def release(self, reservation: Reservation) -> None:
        with self._lock:
            entries = self._inflight.get(reservation.key)
            if entries is None:
                return
            held = entries.get(reservation.credential)
            if held is None or held.generation != reservation.generation:
                return  # an expired holder is not allowed to release a newer reservation of the same credential
            held.references -= 1
            if held.references > 0:
                held.touched_at = self._clock()
                return
            del entries[reservation.credential]
            if not entries:
                del self._inflight[reservation.key]

    def in_flight(self) -> int:
        """How many slots are taken, all keys together (for the tests and the Health page)."""
        with self._lock:
            return sum(len(entries) for entries in self._inflight.values())

    def _drop_stale_in_flight(self, now: float) -> None:
        for key, entries in list(self._inflight.items()):
            for credential, held in list(entries.items()):
                if now - held.touched_at >= self.IN_FLIGHT_TTL_S:
                    del entries[credential]
            if not entries:
                del self._inflight[key]

    def allow(self, key: str, limit: int, window_s: float) -> int | None:
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= window_s:
                hits.popleft()
            if len(hits) >= limit:
                return int((hits[0] + window_s - now) * 1000) + 1
            hits.append(now)
            if len(self._hits) > 5000:  # a flood of different keys must not grow this for ever
                for stale in [k for k, v in self._hits.items() if not v or now - v[-1] >= window_s]:
                    del self._hits[stale]
        return None

    def refuse(self, key: str, limit: int, window_s: float) -> None:
        wait = self.allow(key, limit, window_s)
        if wait is not None:
            raise ApiError("rate_limited", "Too many tries. Wait a moment and try again.", retry_after_ms=wait)

    def peek(self, key: str, limit: int, window_s: float) -> int | None:
        """Like [allow], but without counting this one: how many milliseconds to wait, or `None` when the key is under its limit."""
        now = self._clock()
        with self._lock:
            hits = self._hits.get(key)
            if not hits:
                return None
            while hits and now - hits[0] >= window_s:
                hits.popleft()
            if len(hits) >= limit:
                return int((hits[0] + window_s - now) * 1000) + 1
        return None

    def hit(self, key: str, window_s: float) -> None:
        """Counts one for [key] without asking anything."""
        now = self._clock()
        with self._lock:
            hits = self._hits[key]
            while hits and now - hits[0] >= window_s:
                hits.popleft()
            hits.append(now)
            if len(self._hits) > 5000:  # a flood of different keys must not grow this for ever
                for stale in [k for k, v in self._hits.items() if not v or now - v[-1] >= window_s]:
                    del self._hits[stale]


@dataclass
class _InFlight:
    references: int
    touched_at: float
    generation: int


@dataclass(frozen=True)
class Reservation:
    """One reference to a distinct in-flight credential. It never contains the credential itself."""

    key: str
    credential: str
    generation: int


class Attempt:
    """A check of a login that is under way: the slots it holds, given back by [release] (once) or by leaving a `with` (P3-34 slice 2d)."""

    def __init__(self, limiter: Limiter, reservations: list[Reservation]) -> None:
        self._limiter = limiter
        self._reservations = reservations
        self._lock = threading.Lock()

    def release(self) -> None:
        with self._lock:
            reservations, self._reservations = self._reservations, []
        for reservation in reservations:
            self._limiter.release(reservation)

    def __enter__(self) -> Attempt:
        return self

    def __exit__(self, *_: object) -> None:
        self.release()


class LoginGuard:
    """Wrong guesses are **slowed**, never punished with a lock (AUDIT B1 and B2, docs/32 AC-21).

    What is counted is a *wrong* answer, per name and address, per address and (P3-34 slice 2a) per name wherever it comes from, in a minute. A request that is about to be
    checked is refused first when it has been wrong too often, so a guesser is not allowed to keep asking the music server. Nobody is locked and no device is signed out by a
    guess. **A device the server already knows is never refused** (`vouched`: a login the music server accepted within the day, see `NavidromeVerifier.vouched`): where Docker
    hides the visitor's address everybody shares one address, and the owner's app must not be held up by a stranger's guesses; the exemption skips the refusals and never the check.
    What is NOT exempt, and says so in words in docs/21: a new sign-in (a new phone) and an app that changes its salt on every call, while their account is under attack.
    """

    PAIR = (5, 60.0)
    ADDRESS = (30, 60.0)
    #: Across all addresses: a guesser spread over many addresses is slowed for the name (one address alone can add five a minute, its pair limit, so it takes four to reach this).
    ACCOUNT = (20, 60.0)

    #: How many checks of an unknown login may be under way AT ONCE (P3-34 slice 2d): a wrong answer is counted only once the music server has given it, so sixty guesses sent together all met a count
    #: of zero and all passed. Far above what an app does in parallel (a screen of covers is a dozen or two, and Dart, OkHttp and the browsers keep 5 to 10 connections to a host), so a fresh-salt
    #: app is not held up; far below a script's burst, which is held to these instead of to its own size, and counted as wrong afterwards like any other. A known device reserves nothing.
    IN_FLIGHT_PAIR = 16  # one name from one address
    IN_FLIGHT_ACCOUNT = 32  # one name from anywhere
    IN_FLIGHT_ADDRESS = 48  # one address (where Docker hides the visitor, everybody shares it)

    def __init__(self, limiter: Limiter) -> None:
        self._limiter = limiter

    @staticmethod
    def _pair(name: str, address: str) -> str:
        return f"guess:{name.lower()}@{address}"

    @staticmethod
    def _account(name: str) -> str:
        return f"guess-account:{name.lower()}"

    def refuse(self, name: str, address: str, *, vouched: bool = False) -> None:
        if vouched:
            return
        waits = [
            self._limiter.peek(self._pair(name, address), *self.PAIR),
            self._limiter.peek(f"guess-address:{address}", *self.ADDRESS),
            self._limiter.peek(self._account(name), *self.ACCOUNT),
        ]
        wait = max((w for w in waits if w is not None), default=None)
        if wait is not None:
            seconds = max(1, -(-wait // 1000))
            raise ApiError(
                "rate_limited",
                f"Too many wrong passwords from here. Try again in {seconds} second{'s' if seconds != 1 else ''}.",
                retry_after_ms=wait,
            )

    @staticmethod
    def _credential(name: str, token: str, salt: str) -> str:
        """The in-flight identity the music server will check. The raw token/password and salt never leave this call."""
        digest = hashlib.sha256()
        for part in (name, token, salt):
            encoded = part.encode()
            digest.update(len(encoded).to_bytes(8, "big"))
            digest.update(encoded)
        return digest.hexdigest()

    def begin(self, name: str, address: str, token: str, salt: str, *, vouched: bool = False) -> Attempt:
        """[refuse], and then a slot for the check that is about to start: use as `with guard.begin(...):` around the music server's check and the [failed] that follows it, so the slot is given
        back on every way out (accepted, refused, an error, a music server that does not answer). Concurrent repeats of one credential share a slot; distinct credentials are held to the ceiling.
        Raises the same `rate_limited` when too many checks of this login are under way at once."""
        self.refuse(name, address, vouched=vouched)
        if vouched:
            return Attempt(self._limiter, [])
        credential = self._credential(name, token, salt)
        taken: list[Reservation] = []
        for key, ceiling in (
            (f"inflight-pair:{self._pair(name, address)}", self.IN_FLIGHT_PAIR),
            (f"inflight-address:{address}", self.IN_FLIGHT_ADDRESS),
            (f"inflight-account:{self._account(name)}", self.IN_FLIGHT_ACCOUNT),
        ):
            reservation = self._limiter.reserve(key, credential, ceiling)
            if reservation is None:
                for held in taken:
                    self._limiter.release(held)
                raise ApiError("rate_limited", "Too many tries at once. Wait a moment and try again.", retry_after_ms=1000)
            taken.append(reservation)
        return Attempt(self._limiter, taken)

    def failed(self, name: str, address: str) -> None:
        self._limiter.hit(self._pair(name, address), self.PAIR[1])
        self._limiter.hit(f"guess-address:{address}", self.ADDRESS[1])
        self._limiter.hit(self._account(name), self.ACCOUNT[1])


#: One lock per database, shared by every Accounts object in the process. A running server makes one, but a test - or a
#: process that makes several apps - makes more than one on the same database, and "is this the last owner?" must be
#: asked by one request at a time across all of them. Keyed weakly so a database a test let go does not stay here.
_people_locks: weakref.WeakKeyDictionary[Database, threading.Lock] = weakref.WeakKeyDictionary()
_people_locks_guard = threading.Lock()

#: How long a lock, unlock or demotion waits for another change to the people before it answers `server_busy`. A removal
#: holds the people lock while it asks the music server, and that call has no deadline of its own (a timeout per request,
#: retries, pages): waiting without bound would hang the owner's request behind a music server that never answers.
PEOPLE_LOCK_WAIT_S = 1.0

#: How long a lock waits for a password reset of the same account. The reset holds its account's lock while it asks the
#: music server to change the password, which cannot be undone: a lock that ended the link meanwhile would keep the lock
#: but leave the new password live after an unlock. Bounded like PEOPLE_LOCK_WAIT_S, so a music server that never
#: answers cannot hang the owner's request either.
RESET_LOCK_WAIT_S = 1.0

#: Lock order, everywhere, or two requests deadlock: the people lock (`_people_change`), then ONE account's reset lock
#: (`_reset_change`), then a database transaction. A holder of a reset lock never asks for the people lock, and nobody
#: waits for a lock while holding one of the same kind.


def _people_lock(db: Database) -> threading.Lock:
    with _people_locks_guard:
        return _people_locks.setdefault(db, threading.Lock())


class Accounts:
    def __init__(
        self,
        db: Database,
        admin: NavidromeAdmin | None,
        *,
        clock: Callable[[], float] = time.time,
        notifications: Notifications | None = None,
        server_name: str = "this server",
        on_ended: Callable[[str, str | None], None] | None = None,
        own_music_server: bool = False,
    ) -> None:
        #: The music server is the person's own (P3-11): no account is made, removed or re-passworded there.
        self._own_server = own_music_server
        self._db = db
        self._admin = admin
        self._clock = clock
        self._notifications = notifications
        self._server_name = server_name
        self._on_ended = on_ended
        # A reset and an owner replacing that person's link must choose one order before either can change the music server.  The database claim
        # keeps that order across request threads; this lock also keeps an owner request from cancelling a claim after its password change began.
        self._reset_locks: dict[str, threading.Lock] = {}
        self._reset_lock_guard = threading.Lock()
        #: One at a time for a change to who can sign in (a lock, a demotion, a removal), across every Accounts of this database.
        self._people_lock = _people_lock(db)
        #: Wrong passwords typed on an invitation, on a music server of the person's own (P3-11).
        self._join_guesses = Limiter()

    def _ended(self, person_id: str, user: str | None) -> None:
        """This person's devices (and, with [user], the music server's remembered yes for them) have ended: whoever holds a live connection or a
        remembered login for them is told to let go (AUDIT B4, B5)."""
        if self._on_ended is not None:
            self._on_ended(person_id, user)

    def _now_ms(self) -> int:
        return int(self._clock() * 1000)

    def _need_admin(self) -> NavidromeAdmin:
        if self._admin is None or not self._admin.configured:
            raise ApiError("server_busy", "This server is not set up to add or change people yet.")
        return self._admin

    # ------------------------------------------------------------------ names

    #: The `setting` row that records the one-time repair (B-53) as done. Written only after the music server answered, so one that was
    #: down is asked again later.
    NAMES_REPAIRED = "person_names_repaired"

    def music_name(self, username: str) -> str | None:
        """The name the music server holds for [username], or `None` when it cannot be asked (no account API, a server that is down, an
        account it does not know). It is a name and never a check: the caller falls back to the login and the sign-in goes on."""
        admin = self._admin
        if admin is None or not admin.configured:
            return None
        try:
            found = admin.find(username)
        except Exception as error:  # noqa: BLE001 - a music server that is down must never fail a sign-in (B-53)
            log.info("the music server could not be asked for the name of %r: %s", username, type(error).__name__)
            return None
        name = found.get("name") if found else None
        return name if isinstance(name, str) and name.strip() else None

    def repair_names_once(self) -> int:
        """The one-time repair of B-53, for people made before it: a row whose display name is still its login gets the name the music
        server holds, when that is different and not empty. A name somebody chose is never touched. Returns how many rows changed.

        People who came by invitation are left alone: joining gave the music server and this database the same name, so a row of theirs
        that shows the login is one they chose afterwards (`PATCH /me` changes only this database).

        It runs once because it leaves [NAMES_REPAIRED] in `setting`, and only after the music server answered: with the music server
        down nothing is marked, so the next call (the hourly errand) asks again. It never raises because of the music server, and is
        never run inside a write transaction while the music server is asked."""
        admin = self._admin
        if admin is None or not admin.configured:
            return 0
        try:
            with self._db.read() as conn:
                if conn.execute("SELECT 1 FROM setting WHERE key = ?", (self.NAMES_REPAIRED,)).fetchone() is not None:
                    return 0
            held = {music_user_key(str(u.get("userName", ""))): u.get("name") for u in admin.users()}
        except Exception as error:  # noqa: BLE001 - the music server is down: try again later, never fail or block the server
            log.info("the one-time name repair waits: the music server could not be asked (%s)", type(error).__name__)
            return 0
        fixed = 0
        with self._db.tx() as conn:
            # The rows are read in the same transaction that changes them: one made by a sign-in meanwhile is seen too, never missed by a stale list.
            rows = conn.execute(
                "SELECT id, navidrome_user FROM person WHERE display_name = navidrome_user AND invited_by IS NULL"
            ).fetchall()
            if rows and not held:
                # The music server listed nobody, though people exist: that is not an answer (a server with people on it lists at least the accounts
                # they use; a page that failed silently, or an API that changed shape, answers an empty list). Nothing is marked, so it is asked again.
                return 0
            for row in rows:
                shown = library.person_name(held.get(music_user_key(str(row["navidrome_user"]))), "")
                if not shown or shown == row["navidrome_user"]:
                    continue
                fixed += conn.execute(
                    "UPDATE person SET display_name = ? WHERE id = ? AND display_name = navidrome_user", (shown, row["id"])
                ).rowcount
            conn.execute("INSERT OR IGNORE INTO setting (key, value) VALUES (?, '1')", (self.NAMES_REPAIRED,))
        if fixed:
            log.info("the one-time name repair gave %d people the name the music server holds", fixed)
        return fixed

    def release_abandoned_reset_claims(self) -> None:
        """For the server's start only (`api.create_app`): a claim is not a used code, and a process that died while the music server was being
        asked could not give it back. Never in the constructor: anything else that builds this class beside a running server would free a claim
        that request still holds."""
        with self._db.tx() as conn:
            conn.execute("UPDATE reset_code SET claim_token = NULL WHERE used_at IS NULL AND claim_token IS NOT NULL")

    def _reset_lock_for(self, account: str) -> threading.Lock:
        """One lock per music-server ACCOUNT (`music_user_key`): a link belongs to the account, so a replacement or a
        redemption of any row of it must take the same lock."""
        with self._reset_lock_guard:
            return self._reset_locks.setdefault(account, threading.Lock())

    @contextlib.contextmanager
    def _reset_change(self, account: str) -> Iterator[None]:
        """One change to an account's password links at a time, bounded (RESET_LOCK_WAIT_S): a reset holds it while the
        music server changes the password, so a lock that ends the link either happens before the reset's claim or
        after its finished change - never between them. Waits at most a moment, then `server_busy`."""
        lock = self._reset_lock_for(account)
        if not lock.acquire(timeout=RESET_LOCK_WAIT_S):
            raise ApiError("server_busy", "A password reset for this person is still under way. Try again in a moment.")
        try:
            yield
        finally:
            lock.release()

    # ------------------------------------------------------------------ invitations

    def create_invite(self, owner: str, *, role: object = "member", note: object = None) -> dict[str, Any]:
        """A one-person invitation, valid for seven days. The code is in the answer once and nowhere else.

        An invitation never makes an owner: looking after the server is given afterwards, on the People page, never by a link.
        [role] is ignored so an old client that still asks for an owner gets a member instead of a refusal.
        """
        del role
        role_name = "member"
        text = " ".join(note.split())[:80] if isinstance(note, str) and note.strip() else None
        code = new_code()
        now = self._now_ms()
        invite_id = new_id("iv")
        with self._db.tx() as conn:
            conn.execute(
                "INSERT INTO invite (id, code_hash, role, created_by, note, created_at, expires_at) VALUES (?,?,?,?,?,?,?)",
                (invite_id, hash_code(code), role_name, owner, text, now, now + INVITE_TTL_S * 1000),
            )
        return {
            "id": invite_id,
            "code": code,
            "role": role_name,
            "note": text,
            "createdAt": now,
            "expiresAt": now + INVITE_TTL_S * 1000,
        }

    def list_invites(self) -> list[dict[str, Any]]:
        now = self._now_ms()
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT i.*, p.display_name AS used_name FROM invite i LEFT JOIN person p ON p.id = i.used_by ORDER BY i.created_at DESC LIMIT 100"
            ).fetchall()
        return [
            {
                "id": r["id"],
                "role": r["role"],
                "note": r["note"],
                "createdAt": r["created_at"],
                "expiresAt": r["expires_at"],
                "state": "revoked"
                if r["revoked_at"]
                else "used"
                if r["used_at"]
                else "expired"
                if r["expires_at"] <= now
                else "open",
                "usedBy": r["used_name"],
                "usedAt": r["used_at"],
            }
            for r in rows
        ]

    def revoke_invite(self, invite_id: str) -> bool:
        with self._db.tx() as conn:
            return bool(
                conn.execute(
                    "UPDATE invite SET revoked_at = ? WHERE id = ? AND used_at IS NULL AND revoked_at IS NULL",
                    (self._now_ms(), invite_id),
                ).rowcount
            )

    def _open_invite(self, conn: sqlite3.Connection, code: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM invite WHERE code_hash = ?", (hash_code(code),)).fetchone()
        if row is None or row["used_at"] or row["revoked_at"] or row["expires_at"] <= self._now_ms():
            raise ApiError("not_found", INVALID_CODE)
        return row  # type: ignore[no-any-return]

    def check_invite(self, code: str) -> dict[str, Any]:
        """What the join screen shows before the person chooses a name: who invited them."""
        with self._db.read() as conn:
            row = self._open_invite(conn, code)
            inviter = conn.execute("SELECT display_name FROM person WHERE id = ?", (row["created_by"],)).fetchone()
        return {"invitedBy": inviter["display_name"] if inviter else None, "expiresAt": row["expires_at"]}

    def rejoin_person(self, code: str, username: object) -> sqlite3.Row | None:
        """The person who used this invitation, when it was used a moment ago (see [REJOIN_WINDOW_S]) and by this very name: a join whose answer was
        lost on the way (B15). `None` for anything else: a code nobody used, a revoked one, a late one, another name. The caller still makes
        the person prove the password."""
        if not isinstance(username, str) or not username.strip():
            return None
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT i.used_at AS used_at, i.revoked_at AS revoked_at, p.* FROM invite i JOIN person p ON p.id = i.used_by WHERE i.code_hash = ?",
                (hash_code(code),),
            ).fetchone()
        if row is None or row["revoked_at"] or not row["used_at"]:
            return None
        if self._now_ms() - row["used_at"] > REJOIN_WINDOW_S * 1000:
            return None
        if music_user_key(str(row["navidrome_user"])) != music_user_key(username.strip()):
            return None
        return row  # type: ignore[no-any-return]

    def join(
        self,
        code: str,
        username: object,
        password: object,
        display_name: object,
        device_name: str,
        app_version: str | None,
        *,
        device_kind: str = "phone",
    ) -> dict[str, Any]:
        """The invited person chooses a name and a password: the music server makes the account, this server makes the person, the invitation
        is used up. Returns what a sign-in returns. The new person is always a member."""
        admin = self._need_admin()
        # On a music server of the person's own nothing is made there (P3-11): the invited person brings an account of it.
        own = self._own_server
        if own:
            name, shown = self._existing_account(admin, code, username, password, display_name)
        else:
            name = clean_username(username)
            secret = clean_password(password, name)
            shown = library.person_name(display_name, name)
            with self._db.read() as conn:
                self._open_invite(conn, code)  # refuse a bad code before touching the music server
            try:
                admin.create_user(name, shown, secret)
            except NameTaken:
                raise ApiError("conflict", "That name is already taken. Choose another.") from None
        try:
            with self._db.tx() as conn:
                invite = self._open_invite(conn, code)  # another request may have used it meanwhile
                if person_of_music_user(conn, name) is not None:
                    # The music server would have refused the name above; a row of it without an account there (a
                    # removed account, a restored backup) must not become a second row for one name.
                    raise ApiError("conflict", "That name is already taken. Choose another.")
                person_id = new_id("pn")
                conn.execute(
                    "INSERT INTO person (id, navidrome_user, display_name, role, invited_by, created_at) VALUES (?,?,?,?,?,?)",
                    (person_id, name, shown, "member", invite["created_by"], now_ms()),
                )
                conn.execute("UPDATE invite SET used_by = ?, used_at = ? WHERE id = ?", (person_id, self._now_ms(), invite["id"]))
                device_id, token = issue_device(conn, person_id, device_name, device_kind, app_version)
        except Exception:
            if not own:
                admin.delete_user(name)  # nobody is left half-made
            raise
        log.info("%s joined", name)
        if self._notifications is not None and invite["created_by"]:
            # The owner who made the invitation hears of it in the bell, once, however often this is retried.
            self._notifications.tell(
                invite["created_by"],
                "invite_used",
                f"{shown} joined {self._server_name}",
                body="With the invitation you made.",
                dedupe=f"invite:{invite['id']}",
            )
        return {
            "deviceToken": token,
            "device": {"id": device_id, "name": device_name},
            "person": {"id": person_id, "name": shown, "username": name, "role": "member"},
        }

    def heal_libraries(self) -> int:
        """A person whose music-server account has no library sees no songs and cannot stream; gives them the library. Returns how many."""
        admin = self._admin
        if admin is None or not admin.configured:
            return 0
        with self._db.read() as conn:
            names = [r["navidrome_user"] for r in conn.execute("SELECT navidrome_user FROM person")]
        return admin.give_libraries(names)

    # ------------------------------------------------------------------ the owner's list of people

    def people(self) -> list[dict[str, Any]]:
        """Who is on this server: names, roles, when last seen and how many devices. Counts only: an owner never sees what anybody listens to."""
        with self._db.read() as conn:
            rows = conn.execute(
                "SELECT p.*, (SELECT COUNT(*) FROM device d WHERE d.person = p.id AND d.revoked_at IS NULL) AS devices,"
                " (SELECT MAX(d.last_seen) FROM device d WHERE d.person = p.id) AS last_seen,"
                " (SELECT display_name FROM person i WHERE i.id = p.invited_by) AS invited_by_name"
                " FROM person p ORDER BY p.created_at"
            ).fetchall()
        return [
            {
                "id": r["id"],
                "username": r["navidrome_user"],
                "name": r["display_name"],
                "role": r["role"],
                "locked": bool(r["locked"]),
                "explicitOk": bool(r["explicit_ok"]),
                "devices": r["devices"],
                "lastSeen": r["last_seen"],
                "invitedBy": r["invited_by_name"],
                "createdAt": r["created_at"],
            }
            for r in rows
        ]

    def _person(self, conn: sqlite3.Connection, person_id: str) -> sqlite3.Row:
        row = conn.execute("SELECT * FROM person WHERE id = ?", (person_id,)).fetchone() if is_id(person_id, "pn") else None
        if row is None:
            raise ApiError("not_found", "There is nobody with that id.")
        return row  # type: ignore[no-any-return]

    def _owner_accounts(
        self, conn: sqlite3.Connection, *, demote: str | None = None, lock_account_of: str | None = None
    ) -> set[str]:
        """The music-server accounts a sign-in can still reach an owner through.

        A sign-in always lands on the OLDEST row of an account (`music_names.person_of_music_user`) and is refused while
        any row of it is locked, so a later owner row of a database that holds two rows for one account is no owner
        anyone can sign in as. [demote] is a row that is about to stop being an owner; [lock_account_of] a row whose
        whole account is about to be locked (or removed and its other rows locked)."""
        skipping = None
        if lock_account_of is not None:
            skipping = music_user_key(str(self._person(conn, lock_account_of)["navidrome_user"]))
        accounts: dict[str, list[sqlite3.Row]] = {}
        for row in conn.execute("SELECT id, navidrome_user, role, locked FROM person ORDER BY created_at, id"):
            accounts.setdefault(music_user_key(str(row["navidrome_user"])), []).append(row)
        reachable: set[str] = set()
        for key, account in accounts.items():
            if key == skipping or any(row["locked"] for row in account):
                continue
            oldest = account[0]
            if oldest["role"] == "owner" and oldest["id"] != demote:
                reachable.add(key)
        return reachable

    def _only_owner(self, conn: sqlite3.Connection, person_id: str, *, whole_account: bool) -> bool:
        """Would this change leave the server with no owner a sign-in can reach (nobody in charge)?

        An owner row counts only when a sign-in can reach it: the OLDEST row of an unlocked account
        (`music_names.person_of_music_user`). [whole_account] is a lock or a removal, which holds for every row of
        the account; without it, a demotion of one row."""
        if whole_account:
            return not self._owner_accounts(conn, lock_account_of=person_id)
        return not self._owner_accounts(conn, demote=person_id)

    @contextlib.contextmanager
    def _people_change(self) -> Iterator[None]:
        """One change to who can sign in at a time, across every Accounts of this database - but bounded: a removal
        holds the lock across its music-server call, so a lock, unlock or demotion behind a stuck one gives up with
        `server_busy` instead of waiting without bound."""
        if not self._people_lock.acquire(timeout=PEOPLE_LOCK_WAIT_S):
            raise ApiError("server_busy", "Another change to the people is still under way. Try again in a moment.")
        try:
            yield
        finally:
            self._people_lock.release()

    @contextlib.contextmanager
    def _account_links(self, person_id: str) -> Iterator[None]:
        """The account's reset lock for a change of the people that may end its links (a lock, an unlock): read from
        the row, then taken like a reset takes it (bounded, `_reset_change`). Called under the people lock, so the row
        cannot be removed meanwhile."""
        with self._db.read() as conn:
            account = music_user_key(str(self._person(conn, person_id)["navidrome_user"]))
        with self._reset_change(account):
            yield

    def update_person(self, by: str, person_id: str, body: dict[str, Any]) -> dict[str, Any]:
        # One at a time with a removal and with another update: "is this the last owner who can sign in?" and the write
        # it guards must not be split by a request that locks or demotes the other owner in between. Bounded, so a
        # removal stuck at the music server cannot hold this request for ever (_people_change).
        # Also one at a time with a reset of the account, whose password change at the music server cannot be undone:
        # ending its link meanwhile would keep the lock but leave the new password live after an unlock.
        with self._people_change(), self._account_links(person_id), self._db.tx() as conn:
            row = self._person(conn, person_id)
            role = body.get("role", row["role"])
            if role not in ("owner", "member"):
                raise ApiError("validation", "A role is owner or member.")
            locked = body.get("locked", bool(row["locked"]))
            explicit = body.get("explicitOk", bool(row["explicit_ok"]))
            if not isinstance(locked, bool) or not isinstance(explicit, bool):
                raise ApiError("validation", "locked and explicitOk are true or false.")
            # A lock holds for the whole account and a demotion can take away the oldest row: either may leave the
            # server with no owner a sign-in reaches, which _only_owner answers.
            if (locked or (role != "owner" and row["role"] == "owner")) and self._only_owner(
                conn, person_id, whole_account=locked
            ):
                raise ApiError("conflict", "A server needs at least one owner who is not locked out.")
            account_rows = people_of_music_user(conn, row["navidrome_user"])
            account = [other["id"] for other in account_rows]
            was_locked = any(other["locked"] for other in account_rows)
            if locked:
                # A lock is the ACCOUNT's (it holds for every spelling), so it is yourself you lock out by another case of
                # your own name, and every row of the account loses its devices - not only the one that was clicked.
                me = self._person(conn, by)
                if person_id == by or music_user_key(row["navidrome_user"]) == music_user_key(me["navidrome_user"]):
                    raise ApiError("conflict", "You cannot lock yourself out.")
            conn.execute("UPDATE person SET role = ?, explicit_ok = ? WHERE id = ?", (role, 1 if explicit else 0, person_id))
            # The lock flag is the account's (locked_by_account says a row's lock came from it), so an owner who unlocks
            # the row they see unlocks the account - but never a row that was locked by itself for another reason: that
            # one keeps its lock until it is unlocked by its own name. A request that says nothing about the lock (a
            # role change) leaves it alone. The failed count follows the lock.
            if "locked" in body:
                if locked:
                    for other in account:
                        # Only a row that was not locked before takes the account's marker: a row already locked by
                        # itself (an old lock, locked_by_account = 0) keeps its own lock, which a later unlock of the
                        # account must not clear.
                        conn.execute("UPDATE person SET locked_by_account = 1 WHERE id = ? AND locked = 0", (other,))
                        conn.execute("UPDATE person SET locked = 1 WHERE id = ?", (other,))
                else:
                    conn.execute(
                        "UPDATE person SET locked = 0, locked_by_account = 0, failed_logins = 0 WHERE id = ?", (person_id,)
                    )
                    for other in account:
                        conn.execute(
                            "UPDATE person SET locked = 0, locked_by_account = 0, failed_logins = 0 WHERE id = ? AND locked_by_account = 1",
                            (other,),
                        )
                    if was_locked:
                        # An upgraded database may hold a link made while the account was locked (the old code made
                        # them); unlocking must not bring it back.
                        for other in account:
                            conn.execute(
                                "UPDATE reset_code SET used_at = ?, claim_token = NULL WHERE person = ? AND used_at IS NULL",
                                (now_ms(), other),
                            )
            elif not locked:
                conn.execute("UPDATE person SET failed_logins = 0 WHERE id = ?", (person_id,))
            if locked:
                for other in account:
                    # A lock ends every open way back in, the reset links too: a link held before the lock must not outlive it.
                    conn.execute(
                        "UPDATE reset_code SET used_at = ?, claim_token = NULL WHERE person = ? AND used_at IS NULL",
                        (now_ms(), other),
                    )
                    conn.execute("UPDATE device SET revoked_at = ? WHERE person = ? AND revoked_at IS NULL", (now_ms(), other))
        if locked:
            for other in account:
                self._ended(other, row["navidrome_user"])
        return next(p for p in self.people() if p["id"] == person_id)

    #: Wrong passwords on invitations in a minute: for one name, and in all.
    JOIN_GUESSES_NAME = (5, 60.0)
    JOIN_GUESSES_ALL = (20, 60.0)

    def _existing_account(
        self, admin: NavidromeAdmin, code: str, username: object, password: object, display_name: object
    ) -> tuple[str, str]:
        """The invited person's account on the person's own music server, proved by its password: `(name, shown name)`. The invitation
        is checked first, and an account that is already a person is refused before its password is looked at."""
        how = "This server uses a music server of its own: type the name and password of your account there."
        typed = username.strip() if isinstance(username, str) else ""
        with self._db.read() as conn:
            self._open_invite(conn, code)
            if typed and person_of_music_user(conn, typed) is not None:
                raise ApiError("conflict", "That account is already here. Sign in with it instead.")
        if not typed or not isinstance(password, str) or not password:
            raise ApiError("validation", how)
        key = f"join-guess:{music_user_key(typed)}"
        if self._join_guesses.peek(key, *self.JOIN_GUESSES_NAME) or self._join_guesses.peek("join-guess", *self.JOIN_GUESSES_ALL):
            raise ApiError("rate_limited", "Too many wrong passwords. Try again in a minute.", retry_after_ms=60_000)
        account = admin.sign_in(typed, password)
        if account is None:
            self._join_guesses.hit(key, self.JOIN_GUESSES_NAME[1])
            self._join_guesses.hit("join-guess", self.JOIN_GUESSES_ALL[1])
            raise ApiError("validation", how + " That name and password were not accepted.")
        if account.get("isAdmin") is not False:
            raise ApiError(
                "validation", "That account is an administrator of the music server. Join with an ordinary account there."
            )
        name = str(account.get("username") or typed)
        return name, library.person_name(display_name, library.person_name(account.get("name"), name))

    def _refuse_own_server(self) -> None:
        """A password of the person's own music server is changed there, never by Encore (P3-11)."""
        if self._own_server:
            raise ReadOnlyMusicServer()

    def remove_person(self, by: str, person_id: str) -> None:
        """Deletes the person: their account in the music server, their library, history and devices. The music files stay (docs/21 section 6).
        On a music server of the person's own the account there is left as it is (P3-11), and without a person here it signs in to nothing.

        One music-server account may hold two rows (a database from before the case rule). Only the CHOSEN row is deleted,
        with its library and devices; the other rows are locked, and their devices ended, instead - a removal never
        deletes a library the owner did not see (root's ruling of 22 Dec 2026, docs/32 AC-26).

        It takes the people lock and then the account's reset lock (the one order, see RESET_LOCK_WAIT_S), both bounded:
        it cannot race a lock or a demotion, it cannot end a kept row's link while that reset is changing the
        music-server password, and a music server that never answers cannot hold the owner's request for ever."""
        admin = self._need_admin()
        # Held from the last-owner check to the write after the music server answered: while it waits, no other request
        # may lock, demote or remove the owner who is keeping the server in charge. Bounded (_people_change): a removal
        # stuck at the music server gives the next request `server_busy` instead of holding it for ever.
        with self._people_change():
            with self._db.read() as conn:
                row = self._person(conn, person_id)
                account = [other["id"] for other in people_of_music_user(conn, row["navidrome_user"])]
                if person_id == by or by in account:
                    raise ApiError("conflict", "You cannot remove yourself here.")
                if row["role"] == "owner" and self._only_owner(conn, person_id, whole_account=True):
                    raise ApiError("conflict", "A server needs at least one owner.")
                others = [other for other in account if other != person_id]
                # The others are locked: that must not lock out the last owner (root's ruling 3).
                about_to_lock = set()
                for other in others:
                    found = conn.execute("SELECT navidrome_user, role, locked FROM person WHERE id = ?", (other,)).fetchone()
                    if found is not None and found["role"] == "owner" and not found["locked"]:
                        about_to_lock.add(music_user_key(found["navidrome_user"]))
                if about_to_lock and not self._owner_accounts(conn, lock_account_of=person_id):
                    raise ApiError("conflict", "A server needs at least one owner.")
            # The account's reset lock, after the people lock: a reset changing its password must finish (or this gives
            # up) before a removal may end the kept rows' links - else the kept row stays locked with a new password
            # that is live after an unlock, while its link looks dead.
            with self._reset_change(music_user_key(str(row["navidrome_user"]))):
                if not others and not self._own_server:
                    # The music-server account goes only with its LAST row. A row kept above is locked, not deleted, and an
                    # unlock must leave a person who can sign in again - else the last-owner rule counts a row nobody
                    # reaches (docs/32 AC-23, AC-26).
                    admin.delete_user(row["navidrome_user"])
                with self._db.tx() as conn:
                    # Shared playlists first (N-56): what this person added to other people's playlists stays there, and everybody
                    # who loses or gains anything is told. Then their own playlists and songs go with them.
                    library.forget_in_playlists(conn, person_id)
                    conn.execute("DELETE FROM playlist_entry WHERE added_by = ?", (person_id,))
                    conn.execute("DELETE FROM person WHERE id = ?", (person_id,))
                    for other in others:
                        # Only a row that was not locked before takes the account's marker: a row locked by itself keeps
                        # its own lock, which an unlock of the account must not clear.
                        conn.execute("UPDATE person SET locked_by_account = 1 WHERE id = ? AND locked = 0", (other,))
                        conn.execute("UPDATE person SET locked = 1 WHERE id = ?", (other,))
                        # The kept row is locked, so its open reset links end with its devices.
                        conn.execute(
                            "UPDATE reset_code SET used_at = ?, claim_token = NULL WHERE person = ? AND used_at IS NULL",
                            (now_ms(), other),
                        )
                        conn.execute(
                            "UPDATE device SET revoked_at = ? WHERE person = ? AND revoked_at IS NULL", (now_ms(), other)
                        )
        for other in [person_id, *others]:
            self._ended(other, row["navidrome_user"])

    # ------------------------------------------------------------------ passwords

    def create_reset(self, person_id: str) -> dict[str, Any]:
        """A one-hour link for somebody who forgot their password (the owner sends it; the owner never learns the new password).

        Nobody of a locked account gets one: the lock is the account's and ends every open link, so a link could only be a way
        round it. The menu does not offer it for a locked person either. The link is the ACCOUNT's too: a new one ends the
        open links of every row of it, not only the row it was asked for."""
        self._refuse_own_server()
        code = new_code()
        now = self._now_ms()
        with self._db.read() as conn:
            key = music_user_key(str(self._person(conn, person_id)["navidrome_user"]))
        with self._reset_change(key), self._db.tx() as conn:
            person = self._person(conn, person_id)
            if music_account_locked(conn, person["navidrome_user"]):
                raise ApiError("conflict", "This person is locked. Unlock them before making a reset link.")
            # This includes an in-flight claim.  A failed claimant can only release its own still-open claim, so it cannot bring this old
            # code back after its owner has made a replacement.
            for other in people_of_music_user(conn, person["navidrome_user"]):
                conn.execute(
                    "UPDATE reset_code SET used_at = ?, claim_token = NULL WHERE person = ? AND used_at IS NULL",
                    (now, other["id"]),
                )
            conn.execute(
                "INSERT INTO reset_code (id, person, code_hash, created_at, expires_at) VALUES (?,?,?,?,?)",
                (new_id("rc"), person_id, hash_code(code), now, now + RESET_TTL_S * 1000),
            )
        return {"code": code, "expiresAt": now + RESET_TTL_S * 1000}

    def reset_link_live(self, code: str) -> bool:
        """Would this password link work right now? For the page the link opens; it claims and spends nothing."""
        with self._db.read() as conn:
            row = conn.execute(
                "SELECT p.navidrome_user AS navidrome_user FROM reset_code r JOIN person p ON p.id = r.person "
                "WHERE r.code_hash = ? AND r.used_at IS NULL AND r.claim_token IS NULL AND r.expires_at > ?",
                (hash_code(code), self._now_ms()),
            ).fetchone()
            return row is not None and not music_account_locked(conn, row["navidrome_user"])

    def reset_password(self, code: str, password: object, device_name: str | None, app_version: str | None) -> dict[str, Any]:
        """The link's new password. Every device of the person is signed out; a device is made only when the caller
        names one (a page names none), and a lock is never lifted: a locked account's link is refused like a dead one."""
        admin = self._need_admin()
        self._refuse_own_server()
        # All ordinary reset refusals are deliberately one answer.  In particular, a too-short password must not say whether the link is live.
        try:
            secret = clean_password(password)
        except ApiError:
            raise ApiError("validation", RESET_REFUSED) from None
        with self._db.read() as conn:
            owner = conn.execute(
                "SELECT r.person AS person, p.navidrome_user AS navidrome_user FROM reset_code r "
                "JOIN person p ON p.id = r.person WHERE r.code_hash = ?",
                (hash_code(code),),
            ).fetchone()
            if owner is not None and music_account_locked(conn, owner["navidrome_user"]):
                # A lock is the account's and ends its links; a link held anyway is no way round it, and says what any dead one says.
                raise ApiError("validation", RESET_REFUSED)
        if owner is None:
            raise ApiError("validation", RESET_REFUSED)

        claim = secrets.token_urlsafe(24)
        with self._reset_lock_for(music_user_key(str(owner["navidrome_user"]))):
            with self._db.tx() as conn:
                claimed = conn.execute(
                    "UPDATE reset_code SET claim_token = ? "
                    "WHERE code_hash = ? AND used_at IS NULL AND claim_token IS NULL AND expires_at > ?",
                    (claim, hash_code(code), self._now_ms()),
                )
                if claimed.rowcount != 1:
                    raise ApiError("validation", RESET_REFUSED)
                row = conn.execute(
                    "SELECT r.id AS rid, p.* FROM reset_code r JOIN person p ON p.id = r.person "
                    "WHERE r.code_hash = ? AND r.claim_token = ?",
                    (hash_code(code), claim),
                ).fetchone()
            if row is None:  # pragma: no cover - the conditional update and select are one transaction
                raise ApiError("internal")
            try:
                # This part needs the account name, so it happens after the claim.  Its public answer stays the generic refusal, rather than letting a
                # caller find a live link by deliberately using the account name as the password.
                clean_password(secret, row["navidrome_user"])
            except ApiError:
                self._release_reset_claim(row["rid"], claim)
                raise ApiError("validation", RESET_REFUSED) from None
            try:
                admin.set_password(row["navidrome_user"], secret)
            except BaseException as error:
                # Whatever stopped the change (the music server not answering, a client gone, the server stopping) gives the link back.
                self._release_reset_claim(row["rid"], claim)
                if isinstance(error, Exception):
                    # Said as what it is: telling a person their good link "was not accepted" would send them back to the owner for nothing. Only a
                    # caller who already holds a live link can meet this answer, and only while the music server fails.
                    raise ApiError(
                        "server_busy", "The password could not be changed just now. Try the same link again in a minute."
                    ) from error
                raise
            with self._db.tx() as conn:
                finished = conn.execute(
                    "UPDATE reset_code SET used_at = ?, claim_token = NULL WHERE id = ? AND used_at IS NULL AND claim_token = ?",
                    (self._now_ms(), row["rid"], claim),
                )
                # A lock (or a newer link) of the account may have ended this claim while the music server changed the
                # password, so the change is not lost: the answer is a dead link's, and nothing is lifted.
                spent = finished.rowcount == 1
                # The whole music-server account: a database from before the case rule may hold two rows
                # of it, and a device left on the other would keep working after the reset.
                rows = people_of_music_user(conn, row["navidrome_user"]) or [row]
                account = [other["id"] for other in rows]
                still_locked = any(other["locked"] for other in rows)
                for other in account:
                    # A link lifts no lock, the owner's or one a failed login made: it brings a fresh password, so
                    # only the count of wrong tries is cleared, and nothing at all while the account is locked.
                    if spent and not still_locked:
                        conn.execute("UPDATE person SET failed_logins = 0 WHERE id = ?", (other,))
                    conn.execute("UPDATE device SET revoked_at = ? WHERE person = ? AND revoked_at IS NULL", (now_ms(), other))
                device_id: str | None = None
                token: str | None = None
                if spent and device_name and not still_locked:
                    device_id, token = issue_device(conn, row["id"], device_name, "phone", app_version)
        # Every device that was there is signed out and the old password's remembered yes is forgotten (a device, if asked for, is made above).
        for other in account:
            self._ended(other, row["navidrome_user"])
        if not spent:
            # The music-server password did change, but the account was locked (or the link replaced) meanwhile: keep the
            # lock and say what any dead link says, never an internal error.
            raise ApiError("validation", RESET_REFUSED)
        made: dict[str, Any] = {"person": {"id": row["id"], "name": row["display_name"], "role": row["role"]}}
        if device_id is not None and token is not None:
            made["deviceToken"] = token
            made["device"] = {"id": device_id, "name": device_name}
        return made

    def _release_reset_claim(self, reset_id: str, claim: str) -> None:
        """Return only this still-open claim to its link; a newer owner link has already made the old row used."""
        with self._db.tx() as conn:
            conn.execute(
                "UPDATE reset_code SET claim_token = NULL WHERE id = ? AND claim_token = ? AND used_at IS NULL",
                (reset_id, claim),
            )

    def change_password(self, navidrome_user: str, password: object) -> None:
        self._refuse_own_server()
        self._need_admin().set_password(navidrome_user, clean_password(password, navidrome_user))

    # ------------------------------------------------------------------ wrong passwords

    def failed_login(self, username: str) -> None:
        """A wrong password for a person who exists: counted for the owner to see, **and nothing more**. It used to lock the account after twenty and
        sign out every device, which let a stranger lock the only owner out of his own server (AUDIT B2). Slowing the guesses is [LoginGuard]'s job;
        a lock is only ever the owner's own act."""
        with self._db.tx() as conn:
            # The row the music server's account is, under any spelling of its name (the same choice a sign-in makes):
            # before, another case counted against nobody.
            person = person_of_music_user(conn, username)
            if person is not None:
                conn.execute("UPDATE person SET failed_logins = failed_logins + 1 WHERE id = ? AND locked = 0", (person["id"],))

    def good_login(self, person_id: str) -> None:
        with self._db.tx() as conn:
            conn.execute("UPDATE person SET failed_logins = 0 WHERE id = ? AND failed_logins != 0", (person_id,))
