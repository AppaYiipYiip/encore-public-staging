"""What every route module shares: the services of a request, who is asking, the answer shapes and the address of the asker (docs/17 section 1)."""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from .. import (
    ai_artists,
    library,
    netaddr,
    subsonic_guard,
)
from ..accounts import Accounts, Attempt, Limiter, LoginGuard
from ..artist_finder import ArtistFinder
from ..artist_photos import ArtistPhotos
from ..auth import (
    DEVICE_STATE,
    Principal,
    Verifier,
    bearer_token,
    hash_token,
    signed_out,
    subsonic_credentials,
)
from ..catalogue import Catalogue
from ..config import Settings
from ..db import Database
from ..errors import ApiError
from ..helper import HelperClient
from ..identity import ServerIdentity
from ..ids import is_id, now_ms
from ..imports.service import ImportService
from ..imports.watch import ImportWatch
from ..keep_watch import KeepWatch
from ..keeper.failures import cannot_code, describe_failure, describe_wait
from ..keeper.keeper import Keeper
from ..keeper.triggers import want_kept as _want_kept
from ..live import Hub
from ..lossless.service import Lossless
from ..lyrics import LyricsService
from ..migration import SubsonicUser
from ..music_names import music_account_locked, person_of_music_user
from ..navidrome import NavidromeClient
from ..notifications import Notifications
from ..rec_worker import SuggestionWorker
from ..scanner import LibraryLinker
from ..scheduler import Scheduler
from ..sources.youtube.source import YoutubeSource
from ..sources.youtube.updater import Tools
from ..storage import Meter
from ..video_repair import VideoRepair

log = logging.getLogger("encore_server.api")


API_PREFIX = "/encore/api/v1"

#: `jam-link`: the server answers the page a Jam's link opens in a browser (`/encore/jam/{code}`); an app shows no link without the word.
#: `device-auth`: an ordinary `/encore/api/v1` call may be signed with `Authorization: Bearer <device token>` and no music-server login
#: (REQ-SRV-15); an app uses its device key only when the word is listed, and otherwise sends exactly what it sent before.
FEATURES = [
    "library",
    "playback",
    "playback-claim",
    "live",
    "refs",
    "unavailable-ids",
    "ref-gone",
    "my-plays",
    "jam",
    "jam-link",
    "device-auth",
    #: `playlist-edit`: a playlist carries a `comment` (its page's description) that a create and a PATCH take
    #: (docs/17 "A playlist's comment"). An app that does not find it shows no description field.
    "playlist-edit",
    #: a playlist can be shared with other people of this server (docs/17 "Playlists two people add to")
    "shared-playlists",
    #: artists, albums and songs carry `ai` when reported as AI; `ai/artists` and `PATCH me` `noAiMusic` (docs/17 "Reported as AI")
    "ai-labels",
    #: `files.changed` on the live channel when the server has new files (P3-35). An app that does not find the word still learns of them on its next full sync.
    "files-changed",
]
#: What a server with a music-server account adds: `GET artist-photos`, the photo it settled for each artist.
ARTIST_PHOTO_FEATURES = ["artist-photos"]
#: What a server that keeps songs adds: `keep` (the song-by-song calls and `keep/progress`, `keep/watch`, `keep/retry`), `keep-ask` (`POST keep/ask`, a
#: whole download asked for at once) and `import-kept` (`import.progress` is pushed when a song of an import is STORED too, not only when one is matched: a phone that finds
#: the word may stop asking `GET imports` every few seconds, N-43). An app that finds a feature missing does without it; it never tries a route to find out (docs/17 "Versions").
KEEP_FEATURES = ["keep", "keep-ask", "import-kept"]
#: What a server whose Host has not switched the catalogue off adds (`ENCORE_CATALOGUE=0`): the routes under `catalogue/` (docs/17 section 3).
CATALOGUE_FEATURES = ["catalogue"]
#: What a server with the catalogue and the add-on `recommendations` on adds: `GET recs/radio` (song radio).
RADIO_FEATURES = ["radio"]
#: What a server with the add-on `recommendations` on adds, with or without the catalogue: `GET recs/home`, `recs/pool` and `recs/feedback`.
RECS_FEATURES = ["recs"]
#: What a server whose Host has the add-on `lyrics` on adds: `GET refs/{sr}/lyrics` (REQ-PLR-15). Off, the app shows only the lyrics a
#: song's own file carries and never asks an outside lyrics service itself on an Encore server.
LYRICS_FEATURES = ["lyrics"]


@dataclass
class Services:
    settings: Settings
    db: Database
    hub: Hub
    verifier: Verifier
    youtube: YoutubeSource | None = None
    scheduler: Scheduler | None = None
    keeper: Keeper | None = None
    linker: LibraryLinker | None = None
    imports: ImportService | None = None
    accounts: Accounts | None = None
    notifications: Notifications | None = None
    limiter: Limiter | None = None
    music_as: Callable[[str, str, str], SubsonicUser] | None = None
    #: The yt-dlp updater and the restart that waits for a quiet moment (docs/11 ADR-R39); `None` when off.
    tools: Tools | None = None
    #: Who this server is: its key and the id made from it (docs/11 ADR-R40).
    identity: ServerIdentity | None = None
    #: The music server as this server's own account: kept songs and covers are passed on through it, so a phone needs no login of the music server.
    music: NavidromeClient | None = None
    #: The secret that signs song and picture addresses. Made once and never changed, so it is read once at start: a screen shows thirty pictures,
    #: and each of those requests used to open a write transaction just to read it.
    #: **If a way to change it is ever added** (a "sign out everywhere" that also invalidates handed-out addresses, a leaked key), that change must
    #: replace THIS copy too: the database row is no longer read per request, so changing only the row would leave the old key signing and checking.
    stream_key: bytes = b""
    #: Tells a device how its downloads are going (`PUT keep/watch`, the live event `keep.progress`); `None` when this server does not keep songs.
    keep_watch: KeepWatch | None = None
    #: Tells a person's devices when a song of an import is stored (`import.progress`, N-43); `None` when this server does not keep songs.
    import_watch: ImportWatch | None = None
    video_repair: VideoRepair | None = None
    #: Finds pictures for the artists the music server has none for (N-15); one of the background errands, `None` when there is no music-server account.
    artist_finder: ArtistFinder | None = None
    #: The one photo per artist the server settles, keeps and sends to the phones; `None` when there is no music-server account.
    artist_photos: ArtistPhotos | None = None
    #: What the phones' search, artist and album pages are answered from (P2-12): the one gate to the catalogue, its cache and its shapes.
    catalogue: Catalogue | None = None
    #: Higher-quality songs from the Host's own slskd (P4-04); the add-on says whether it is on.
    lossless: Lossless | None = None
    #: The count of what is on the disk, for the Storage page (P3-13).
    storage: Meter | None = None
    #: Lyrics of a song, from one outside source asked once for everybody (REQ-PLR-15); `None` when the Host has the add-on off.
    lyrics: LyricsService | None = None
    #: Makes the "Made for you" shelves (rec_worker.py); `None` when the Host has the add-on off.
    suggestions: SuggestionWorker | None = None
    #: Makes the music server's account for the owner of a server that is being set up in the browser (`setup.run_setup`; a test puts its own).
    make_owner_account: Callable[[Settings, dict[str, Any]], Any] | None = None
    #: The client a check of the Host's own music server uses (P3-11); None: one of its own. A test gives one.
    own_server_client: httpx.Client | None = None
    #: The helper (docs/36 section 3): what the admin pages ask of the computer; `None` when this install has none.
    helper: HelperClient | None = None
    #: The server's own gateways and addresses, read once at start (`netaddr.read_own_network`); `None` when it cannot read them. What lets the server tell a visitor from the
    #: gateway that hides one (P3-34): without it no direct visitor is proved to be at home.
    own_network: netaddr.OwnNetwork | None = None


def services(request: Request) -> Services:
    return request.app.state.services  # type: ignore[no-any-return]


def music_name(svc: Services, user: str) -> str | None:
    """The name the music server holds for [user], asked OUTSIDE any transaction (a slow answer must not hold the write lock, B-18);
    `None` when there is no account service or the music server cannot be asked: the login is used, exactly as before (B-53)."""
    return svc.accounts.music_name(user) if svc.accounts is not None else None


# ------------------------------------------------------------------------------------------------ who is asking


def get_principal(request: Request) -> Principal:
    svc = services(request)
    headers = dict(request.headers.items())
    token = bearer_token(headers.get("authorization"))
    # Signing in is a READ. The database is in WAL mode so that readers never wait for the writer; a sign-in that wrote (or merely took the write lock)
    # on every request made every call of every phone queue behind every other (measured: B-10, 20 phones, p95 of a plain read 2.5 s).
    if token is not None:
        with svc.db.read() as conn:
            row = conn.execute(
                f"SELECT d.id AS device, p.id AS person, p.navidrome_user AS user, p.role AS role, {DEVICE_STATE}"  # noqa: S608 - a constant
                " FROM device d JOIN person p ON p.id = d.person WHERE d.token_hash = ?",
                (hash_token(token),),
            ).fetchone()
            # A lock is the ACCOUNT's, whatever spelling or row the device belongs to (docs/32 AC-22: every request refused):
            # a database from before the case rule may hold a second row of it, and a lock made before this rule may not have
            # ended that row's devices. It is answered as a revoked device (the app already knows that card), never as a hint
            # of which row is locked.
            locked = row is not None and music_account_locked(conn, row["user"])
        # The sentence is the one every app already shows; `details.reason` is what a newer app reads to tell "this phone was ended"
        # (sign out, revoke, lock: sign in again, never make a new device by yourself) from "this server never heard of that key"
        # (a restored backup: signing in again once is what the app does today). An app from before ignores it.
        if row is None:
            raise ApiError(
                "unauthorized",
                "This device is not signed in any more. Sign in again.",
                details={"reason": "device-unknown"},
            )
        why = signed_out(row, now_ms())
        if why is None and locked:
            why = "revoked"
        if why == "revoked":
            raise ApiError(
                "unauthorized",
                "This device is not signed in any more. Sign in again.",
                details={"reason": "device-revoked"},
            )
        if why == "expired":
            raise ApiError(
                "unauthorized",
                "This browser was signed out after a while. Sign in again.",
                details={"reason": "device-expired"},
            )
        _note_device_seen(svc, row["device"], row["seen"], request)
        return Principal(row["person"], row["user"], row["role"], row["device"])

    creds = subsonic_credentials(dict(request.query_params.items()), headers)
    if creds is None:
        raise ApiError("unauthorized")
    user, subsonic, salt = creds
    check_music_login(request, user, subsonic, salt)
    with svc.db.read() as conn:
        # The music server's own account name rule: another case of the same name is the same person (never a second row).
        person = person_of_music_user(conn, user)
        # The whole account, not only that row: a remembered good login (`known_good`) skips `_refuse_locked`, and a lock on
        # a second row of the account must still hold here (docs/32 AC-22).
        locked = person is not None and music_account_locked(conn, user)
    if person is None:
        if svc.settings.own_music_server:
            # An account of the person's own music server is not an account of Encore until it was invited (P3-11, audit B-85).
            raise ApiError("forbidden", NOT_INVITED)
        # A person seen for the first time. The music server is asked OUTSIDE any transaction: a slow answer (seconds) must not hold the
        # write lock, which would stop every other phone for as long (measured: B-18). `ensure_person` looks again inside its own transaction.
        admin = svc.verifier.is_admin(user, subsonic, salt)
        shown = music_name(svc, user)
        with svc.db.tx() as conn:
            person = library.ensure_person(conn, user, admin=admin, display_name=shown)
            locked = music_account_locked(conn, user)
    if locked:
        raise ApiError("forbidden", LOCKED, details={"reason": LOCKED_REASON})
    device = request.headers.get("x-encore-device")
    return Principal(person["id"], user, person["role"], device if device and is_id(device, "dv") else None)


#: A device's "last seen" is written at most this often.
LAST_SEEN_EVERY_MS = 60_000


def forwarded_for(request: Request) -> str | None:
    """EVERY `X-Forwarded-For` line of the request, in order, as one list. A proxy may add a line of its own instead of extending the one the
    visitor wrote; `headers.get` reads only the first, which is then the visitor's own word."""
    return ", ".join(request.headers.getlist("x-forwarded-for")) or None


def peer_class_of(request: Request) -> netaddr.PeerClass:
    """Only the class of the way this request reached the server (`own`, `other`, `unknown`), never the address (P3-34)."""
    svc = services(request)
    return netaddr.peer_class(
        request.client.host if request.client else None,
        forwarded_for(request),
        svc.own_network,
        netaddr.networks(svc.settings.trusted_proxies),
    )


def _note_device_seen(svc: Services, device: str, seen: int | None, request: Request) -> None:
    """Writes when a device was last seen, at most once a minute. A best effort: being unable to write it (the database is busy) never refuses the
    request that is being signed in."""
    now = now_ms()
    if seen is not None and seen >= now - LAST_SEEN_EVERY_MS:
        return
    peer_class = peer_class_of(request)
    try:
        with svc.db.tx() as conn:
            conn.execute(
                "UPDATE device SET last_seen = ?, last_seen_peer_class = ? WHERE id = ? AND (last_seen IS NULL OR last_seen < ?)",
                (now, peer_class, device, now - LAST_SEEN_EVERY_MS),
            )
    except sqlite3.OperationalError:
        log.debug("could not note that a device was seen: the database is busy")


def check_music_login(request: Request, user: str, subsonic: str, salt: str) -> None:
    """The one place a music-server login (`u`, `t`, `s`) is checked, for the Encore API and for the Subsonic API that is open to the internet
    (AUDIT B12b: it used to be a second copy of nothing, i.e. no check at all). Raises an `ApiError` to refuse.

    Not a login the music server has already vouched for: a guesser is slowed before the music server is asked, a locked account says so
    whatever the password (so its answer never confirms a right one), and a wrong answer is counted (AUDIT B1, B2). A wrong answer is logged
    with the name that was tried and the visibility class of the way it came (`own`, `other`, `unknown`), never with the address or the token;
    that is at most thirty lines an address a minute, because a refused guess is not counted again."""
    svc = services(request)
    known = getattr(svc.verifier, "known_good", None)
    if known is not None and known(user, subsonic, salt):
        return
    address = client_address(request)
    guard = LoginGuard(limiter_of(request))
    # A device the server already knows (a login the music server accepted within the day) is not refused by the guess limits; the music server still checks it just below.
    vouched = getattr(svc.verifier, "vouched", None)
    with guard.begin(
        user, address, subsonic, salt, vouched=bool(callable(vouched) and vouched(user, subsonic, salt))
    ):  # a slot while the music server is asked (P3-34 slice 2d)
        _refuse_locked(svc, user)
        if not svc.verifier.verify(user, subsonic, salt):
            guard.failed(user, address)
            log.info("a wrong music-server login was refused: name %r, from %s", user, peer_class_of(request))
            raise ApiError("unauthorized", "The music server did not accept that login.")


async def authorize_public_subsonic(request: Request, login: subsonic_guard.HomeLogin | None) -> None:
    """A call to the Subsonic API that comes from the internet is signed in like any other call to this server (AUDIT B12b). Only the token login
    (`u`, `t`, `s`) is understood: a plain password (`p=`, `p=enc:`) or an API key is refused, because a password a stranger can try without limit
    is exactly what this guard exists to stop (docs/21: Subsonic apps that send only `p=` cannot sign in through the public address).

    [login] is the login the gateway read from the call the way the MUSIC SERVER reads it (the address and the form body; never an `X-Encore-*` header, which the music server ignores; a name given
    twice already refused): the login that is checked here is the one the music server will check, never a decoy (P3-34 slice 2b review)."""
    # Only the shapes the apps of this server make (the music server takes any, and the home door counts any): a name of letters and digits, a 32-hex token, a salt of 4 to 64 letters and digits.
    if login is None or subsonic_credentials({"u": login.user, "t": login.token, "s": login.salt}, {}) is None:
        raise ApiError(
            "unauthorized", "Sign in with a token login (u, t and s). A plain password is not accepted from the internet."
        )
    await run_in_threadpool(
        _check_public_subsonic, request, login.user, login.token.lower(), login.salt
    )  # asking the music server is a blocking call


def _check_public_subsonic(request: Request, user: str, subsonic: str, salt: str) -> None:
    # A remembered yes must never open a locked account: the Encore API looks the person up after the check, this door has no such later step.
    _refuse_locked(services(request), user)
    check_music_login(request, user, subsonic, salt)


#: The one sentence of a locked account, at every door: the API, the public Subsonic door and (in a Subsonic answer) the home one.
LOCKED = "This account is locked. Ask the owner of this server to unlock it."

#: What a newer app reads instead of the sentence (`details.reason`): the sentence is English and may be changed.
#: The home door's Subsonic answer has no `details`, so there the code-0 refusal and the sentence are all it can carry.
LOCKED_REASON = "account_locked"


#: What an account of the person's own music server is told when nobody invited it (P3-11).
NOT_INVITED = "This account is not part of Encore here yet. Ask the owner for an invitation."


def _refuse_locked(svc: Services, user: str) -> None:
    """A locked account is refused before its password is looked at, so the answer never tells anybody whether a guess was right.

    The name is matched the way the music server matches it (`music_names.music_user_key`), and a lock on ANY row of
    the account holds: a database from before that rule may hold two rows that differ only in case."""
    with svc.db.read() as conn:
        locked = music_account_locked(conn, user)
    if locked:
        raise ApiError("forbidden", LOCKED, details={"reason": LOCKED_REASON})


def _integer(text: str) -> int:
    """A whole number of a request body. The database holds 64 bits (SQLite's INTEGER); a longer number was an OverflowError,
    a 500, wherever it met a query. It is refused here, once, for every route."""
    number = int(text) if len(text) <= 20 else None
    if number is None or not -(2**63) <= number < 2**63:
        raise ApiError("validation", "A number in the request is too large.")
    return number


async def _parsed_body(request: Request) -> object:
    return json.loads(await request.body(), parse_int=_integer)


async def json_body(request: Request) -> dict[str, Any]:
    try:
        data = await _parsed_body(request)
    except (ValueError, RecursionError):  # not JSON, or nested so deep that reading it fails
        raise ApiError("validation", "The request body must be JSON.") from None
    if not isinstance(data, dict):
        raise ApiError("validation", "The request body must be a JSON object.")
    return data


async def optional_body(request: Request) -> dict[str, Any]:
    """The JSON body when there is one (a like needs none); anything else is no body. A number too large is still refused: read as
    "no body", `{"upTo": <that>}` would have marked all the news read."""
    try:
        data = await _parsed_body(request)
    except (ValueError, RecursionError):
        return {}
    return data if isinstance(data, dict) else {}


def _server_time() -> int:
    return now_ms()


def _ok(payload: dict[str, Any] | None = None, status: int = 200) -> JSONResponse:
    return JSONResponse({**(payload or {}), "serverTime": _server_time()}, status_code=status)


def _youtube_status(youtube: YoutubeSource | None) -> dict[str, Any]:
    """`{state: off|ok|resting, resumesInSec}`: whether YouTube is holding this server back, and for how long (the same in `info` and in the keep progress)."""
    if youtube is not None and hasattr(youtube, "status"):
        return youtube.status()
    return {"state": "off", "resumesInSec": 0}


def client_address(request: Request) -> str:
    """Who is asking, for every limit: the address of the connection; and only when that connection is a proxy of ours (this machine, the home or
    Docker network, Tailscale, or one the owner listed) the address it says it forwarded: the right-most one that is not itself a proxy, never the
    client-written first one (AUDIT B11, `netaddr`)."""
    peer = request.client.host if request.client else ""
    extra = netaddr.networks(services(request).settings.trusted_proxies)
    return netaddr.client_address(peer, forwarded_for(request), extra)


def _by_the_away_address(request: Request) -> bool:
    """Did the request come in under the away address (the name the internet reaches this server by)? Then the visitor is the internet, whatever address the connection shows."""
    away = services(request).settings.away_url
    host = (request.headers.get("host") or "").rsplit(":", 1)[0].lower() if "]" not in (request.headers.get("host") or "") else ""
    return bool(away and host and host == (urlparse(away).hostname or "").lower())


def is_public_request(request: Request) -> bool:
    """Did this request come in from the public internet (through the away address, or from an address that is not ours)? The gateway lets such a
    request reach only the Subsonic API of the music server (AUDIT B12)."""
    if _by_the_away_address(request):
        return True
    return netaddr.is_public(client_address(request))


def music_web_page_open(request: Request) -> bool:
    """May this visitor open the music server's own web page, sign-in and `/api` through the gateway? (P3-34, audit B-56.) Only when the Host switched `music-web-page` on AND the
    server can PROVE the visitor is on the home network (`netaddr.provably_home`): a private address is not proof, because where Docker hides the visitor's address everybody
    arrives from the network's own gateway. Never for a request under the away address."""
    svc = services(request)
    if not svc.settings.music_web_page or _by_the_away_address(request):
        return False
    peer = request.client.host if request.client else None
    return netaddr.provably_home(peer, forwarded_for(request), svc.own_network, netaddr.networks(svc.settings.trusted_proxies))


class HomeAttempt:
    """What [HomeLoginGuard.begin] hands the gateway: the refusal to answer with (or `None`), and the slot the check holds, given back by [release] once the music server has answered."""

    def __init__(self, refusal: tuple[int, dict[str, str], bytes] | None, attempt: Attempt | None) -> None:
        self.refusal = refusal
        self._attempt = attempt

    def release(self) -> None:
        if self._attempt is not None:
            self._attempt.release()


class HomeLoginGuard:
    """Wrong logins at HOME on `/rest`, counted from the music server's own answer (P3-34 slice 2b, audit B-56; `subsonic_guard.py` is the pure half).

    At home the music server checks a login, not this one, so the gateway passes the call on; this is what it asks of the guard around it. BEFORE: a call that carries a login (a token, `p=`,
    `p=enc:`, in the address or in a form body) is refused, in the format the app asked for, when its name, address or account has had too many wrong answers, unless it is a device this
    server already knows (a login the music server accepted within the day: the memory of `NavidromeVerifier.vouched`, which this renews and drops from what the gateway SEES). AFTER: a small,
    sized json or xml answer with a login-refused code is a wrong guess and is counted; anything else that is a 200 or a 206 is the music server accepting the login."""

    def begin(self, request: Request, login: subsonic_guard.HomeLogin, holder: Any) -> HomeAttempt:
        """The refusal to answer instead of passing the call on (a name, address or account with too many wrong answers, or too many checks of it under way at once), or the slot the check holds
        while the music server answers (P3-34 slice 2d): the gateway gives it back with `release`, on every way out."""
        svc = services(request)
        with svc.db.read() as conn:
            # The same lock as the public door and the API (docs/32 AC-22: every request is refused): a person of this
            # server, under any spelling of their name. A music-server account that is no Encore person is not
            # touched (no row matches), so the apps of the household go on exactly as before.
            locked = music_account_locked(conn, login.user)
        if locked:
            fmt, callback = subsonic_guard.format_of(dict(request.query_params.items()))
            body, kind = subsonic_guard.refusal_body(fmt, callback, LOCKED)
            result = HomeAttempt((403, {"Content-Type": kind, "Cache-Control": "no-store"}, body), None)
        else:
            vouched = getattr(svc.verifier, "vouched", None)
            known = bool(callable(vouched) and vouched(login.user, login.token, login.salt))
            try:
                attempt = LoginGuard(limiter_of(request)).begin(
                    login.user, client_address(request), login.token, login.salt, vouched=known
                )
            except ApiError as refusal:
                fmt, callback = subsonic_guard.format_of(dict(request.query_params.items()))
                body, kind = subsonic_guard.refusal_body(fmt, callback, "Too many wrong tries. Wait a moment and try again.")
                wait_s = max(1, -(-(refusal.retry_after_ms or 1000) // 1000))
                result = HomeAttempt(
                    (429, {"Content-Type": kind, "Retry-After": str(wait_s), "Cache-Control": "no-store"}, body), None
                )
            else:
                result = HomeAttempt(None, attempt)
        # The async request made this holder before awaiting this worker. If it was cancelled, put releases the just-acquired slot instead
        # of leaving it in memory forever; otherwise the gateway owns it until the music server has answered.
        holder.put(result)
        return result

    def settle(self, request: Request, login: subsonic_guard.HomeLogin, *, refused: bool) -> None:
        svc = services(request)
        if refused:
            address = client_address(request)
            LoginGuard(limiter_of(request)).failed(login.user, address)
            log.info(
                "a wrong music-server login at the home door was counted: name %r, from %s",
                login.user,
                peer_class_of(request),
            )
            drop = getattr(svc.verifier, "drop_vouch", None)
            if callable(drop):
                drop(login.user, login.token, login.salt)
            return
        note = getattr(svc.verifier, "note_accepted", None)
        if callable(note):
            note(login.user, login.token, login.salt)


def accounts_of(request: Request) -> Accounts:
    service = services(request).accounts
    assert service is not None
    return service


def notifications_of(request: Request) -> Notifications:
    service = services(request).notifications
    assert service is not None
    return service


def limiter_of(request: Request) -> Limiter:
    limiter = services(request).limiter
    assert limiter is not None
    return limiter


def refuse_public(request: Request) -> None:
    """A dependency of every admin route and page (docs/36 section 2, `15` section 4: "home network only; never on the public address"): a request that came in
    from the internet gets the very answer an unknown route of ours gets, so it learns nothing about what is here. Declared BEFORE the sign-in dependency, so a
    stranger without a token is told "not found", not "sign in"."""
    if is_public_request(request):
        raise ApiError("not_found")


def flagged(request: Request, p: Principal, answer: dict[str, Any]) -> dict[str, Any]:
    """[answer] with `ai` on every artist, album and song in it that is reported as AI, as this person is to see it (docs/17 "Reported as AI").
    The answer must be this call's own copy: it is changed."""
    with services(request).db.read() as conn:
        ai_artists.annotate(conn, p.person_id, answer)
    return answer


def require_owner(p: Principal) -> None:
    if p.role != "owner":
        raise ApiError("forbidden", "Only the owner of this server can do that.")


def _keep_state(svc: Services, conn: Any, ref_id: str, *, host: bool = False) -> dict[str, Any]:
    """How the server is getting one song. The `reason` is a sentence for the person who asks (`keeper/failures.py`): the Host reads the cause, anybody
    else the plain fact, and never the raw text the keeper stored (it can name an exception, a file or a folder)."""
    linked = conn.execute("SELECT 1 FROM song_file WHERE ref = ? AND navidrome_song_id IS NOT NULL LIMIT 1", (ref_id,)).fetchone()
    if linked is not None:
        return {"state": "kept"}
    if svc.scheduler is None or not svc.scheduler.handles("keep"):
        return {"state": "unavailable", "reason": "This server does not keep songs."}
    item = svc.scheduler.state_of("keep", ref_id)
    if item is None or item["state"] in ("cancelled", "done"):
        return {"state": "none"}
    state = {"queued": "queued", "running": "keeping", "failed": "failed"}.get(str(item["state"]), "queued")
    error = str(item["error"]) if item["error"] else None
    reason = describe_failure(error, host=host).reason if state == "failed" else describe_wait(error, host=host)
    cannot = cannot_code(error) if state == "failed" else None
    return {"state": state, **({"reason": reason} if reason else {}), **({"cannot": cannot} if cannot else {})}


_COVER_ID = re.compile(r"^[A-Za-z0-9._-]{1,80}$")


def _changed(svc: Services, p: Principal, conn_cursor: int) -> None:
    svc.hub.publish(p.person_id, {"type": "library.changed", "cursor": str(conn_cursor)}, except_device=p.device_id)


def want_kept(svc: Services, conn: sqlite3.Connection, person: str, ref_ids: list[str]) -> None:
    _want_kept(svc.scheduler, conn, person, ref_ids)
