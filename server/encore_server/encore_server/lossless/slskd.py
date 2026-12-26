"""What Encore asks of slskd, the program of the Host's that is on the Soulseek network (P4-04, the "Yours" state).

Only what getting one song needs: is it there and signed in, one search, asking a peer for one file, how that transfer goes. **Nothing of the Host's own is
touched**: Encore deletes only the searches it made and cancels only the transfers it asked for.

The key is sent as a header to the one address the Host entered and nowhere else (redirects are not followed), and it appears in no message, log line or
exception of this module.
"""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote

import httpx

log = logging.getLogger("encore_server.lossless")

#: "Is it there" is asked while a page waits (the admin page gives up after 10 s), so it gets far less time than a request for a file.
STATUS_TIMEOUT_S = 3.0
ENQUEUE_TIMEOUT_S = 30.0
#: An answer bigger than this is not slskd's.
_MAX_ANSWER = 8_000_000
_KEY = re.compile(r"[\x21-\x7e]{8,255}")
#: Whole words only: "bandwidth" or "abandoned" must not stop slskd for half an hour.
_BAN = re.compile(r"\bban(ned)?\b", re.IGNORECASE)
_ADDRESS = re.compile(r"https?://(?:\[[0-9A-Fa-f:]+\]|[A-Za-z0-9._-]+)(?::[0-9]{1,5})?(?:/[A-Za-z0-9._~-]+)*")


class SlskdProblem(Exception):
    """slskd did not do what was asked; the message is a plain sentence for the Host."""


class Unreachable(SlskdProblem):
    pass


class Refused(SlskdProblem):
    """The key was not accepted."""


class NotAllowed(SlskdProblem):
    """The key is good, but it may only read: slskd answers 403 to what needs more."""


class Busy(SlskdProblem):
    """slskd is doing something else right now (it takes one search, and one request to download, at a time): ask again in a moment."""


@dataclass(frozen=True)
class Status:
    signed_in: bool
    #: it is not signed in and is not going to try again: Soulseek turned the name down, or somebody else signed in with it
    gave_up: bool = False


def clean_address(text: object) -> str | None:
    """`http(s)://host[:port][/path]` and nothing else (no user name, no question mark), or `None`."""
    if not isinstance(text, str):
        return None
    address = text.strip().rstrip("/")
    return address if len(address) <= 200 and _ADDRESS.fullmatch(address) else None


def clean_key(text: object) -> str | None:
    if not isinstance(text, str):
        return None
    key = text.strip()
    return key if _KEY.fullmatch(key) else None


class Slskd:
    def __init__(self, address: str, key: str, *, client: httpx.Client | None = None, timeout: float = 10.0) -> None:
        self._base = address.rstrip("/") + "/api/v0"
        self._key = key
        self._client = client
        self._timeout = timeout

    def _call(self, method: str, path: str, body: Any = None, timeout: float | None = None) -> tuple[int, Any]:
        timeout = timeout or self._timeout
        client = self._client or httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False)
        try:
            with client.stream(
                method,
                self._base + path,
                json=body,
                headers={"X-API-Key": self._key, "User-Agent": "encore-server"},
                follow_redirects=False,
                timeout=timeout,
            ) as response:
                status = response.status_code
                raw = bytearray()
                for chunk in response.iter_bytes():
                    raw += chunk
                    if len(raw) > _MAX_ANSWER:
                        raise SlskdProblem("The answer from that address is far too big to be slskd's.")
        except (httpx.HTTPError, httpx.InvalidURL) as error:
            log.info("slskd did not answer %s: %s", path.split("?")[0], type(error).__name__)
            raise Unreachable(
                "slskd does not answer at that address. Check that it is running, and that the address is one this server can reach."
            ) from None
        finally:
            if self._client is None:
                client.close()
        if status == 401:
            raise Refused("slskd did not accept the key. Check the key in slskd's settings and enter it again.")
        if status == 403:
            raise NotAllowed("slskd's key may not do that. Give the key the readwrite role in slskd's settings, then ask again.")
        if status == 429:
            raise Busy("slskd is busy. Encore asks again in a moment.")
        if not raw:
            return status, None
        try:
            return status, httpx.Response(200, content=bytes(raw)).json()
        except ValueError:
            return status, None

    # ------------------------------------------------------------------ is it there

    def status(self) -> Status:
        code, data = self._call("GET", "/application", timeout=STATUS_TIMEOUT_S)
        server = data.get("server") if isinstance(data, dict) else None
        if code != 200 or not isinstance(server, dict):
            raise SlskdProblem("Something answers at that address, but it is not slskd. Check the address.")
        # slskd stops trying after a sign-in that was turned down ("connection watchdog" off), and keeps trying when the server cannot be reached. It also has
        # the watchdog off before its first try, while it looks through the shared folders.
        watchdog, shares = data.get("connectionWatchdog"), data.get("shares")
        gave_up = (
            not server.get("isLoggedIn")
            and not server.get("isConnected")
            and not server.get("isTransitioning")
            and isinstance(watchdog, dict)
            and watchdog.get("isEnabled") is False
            and not (isinstance(shares, dict) and (shares.get("scanning") or shares.get("scanPending")))
        )
        return Status(signed_in=bool(server.get("isLoggedIn")), gave_up=gave_up)

    def rescan(self) -> None:
        """Looks at the shared folders again, so that a song just added is offered. Not waited for."""
        self._call("PUT", "/shares")

    def banned_since(self, seen: str) -> str | None:
        """The time of the newest message from Soulseek's own `server` that speaks of a ban, when it is newer than [seen]; else `None`."""
        code, data = self._call("GET", "/conversations/server/messages")
        if code != 200 or not isinstance(data, list):
            return None
        times = [
            str(message.get("timestamp"))
            for message in data
            if isinstance(message, dict)
            and _BAN.search(str(message.get("message", "")))
            and str(message.get("timestamp", "")) > seen
        ]
        return max(times, default=None)

    # ------------------------------------------------------------------ one search

    def start_search(self, text: str) -> str:
        search_id = str(uuid.uuid4())
        # No `searchTimeout`: its unit is milliseconds in some versions of slskd and seconds in others, and each version's own default is 15 seconds.
        code, _ = self._call("POST", "/searches", {"id": search_id, "searchText": text, "responseLimit": 100, "fileLimit": 2000})
        if code not in (200, 201):
            raise SlskdProblem("slskd did not start the search. It may not be signed in to Soulseek.")
        return search_id

    def search_finished(self, search_id: str) -> bool:
        code, data = self._call("GET", f"/searches/{quote(search_id, safe='')}")
        if code != 200 or not isinstance(data, dict):
            raise SlskdProblem("slskd forgot the search.")
        return bool(data.get("isComplete"))

    def stop_search(self, search_id: str) -> None:
        self._call("PUT", f"/searches/{quote(search_id, safe='')}")

    def search_answers(self, search_id: str) -> list[dict[str, Any]]:
        code, data = self._call("GET", f"/searches/{quote(search_id, safe='')}/responses")
        if code != 200 or not isinstance(data, list):
            raise SlskdProblem("slskd did not give the search's answers.")
        return [r for r in data if isinstance(r, dict)]

    def forget_search(self, search_id: str) -> None:
        self._call("DELETE", f"/searches/{quote(search_id, safe='')}")

    # ------------------------------------------------------------------ one file from one peer

    def enqueue(self, username: str, filename: str, size: int) -> bool:
        """Asks for one file. `True`: this request made a new download. `False`: the same file was already on its way (the Host's own, which Encore
        watches and never cancels). slskd answers 201 even when it took nothing, so what it lists as failed is read."""
        # slskd reaches the other person before it answers, which takes longer than its other answers
        path = f"/transfers/downloads/{quote(username, safe='')}"
        code, data = self._call("POST", path, [{"filename": filename, "size": size}], timeout=ENQUEUE_TIMEOUT_S)
        if code not in (200, 201):
            raise SlskdProblem("That person could not be asked for the file (they may have gone offline).")
        if isinstance(data, dict) and data.get("failed"):
            current = self.transfer(username, filename)
            if current is not None and "Completed" not in str(current.get("state")):
                return False
            raise SlskdProblem("That person would not send the file.")
        return True

    def transfer(self, username: str, filename: str) -> dict[str, Any] | None:
        """The download of exactly [filename] from [username] as slskd lists it (the newest one, if there are several), or `None`."""
        code, data = self._call("GET", f"/transfers/downloads/{quote(username, safe='')}")
        if code == 404:
            return None
        if code != 200 or not isinstance(data, dict):
            raise SlskdProblem("slskd did not say how the download is going.")
        found = [
            f
            for directory in data.get("directories") or []
            if isinstance(directory, dict)
            for f in directory.get("files") or []
            if isinstance(f, dict) and f.get("filename") == filename
        ]
        return max(found, key=lambda f: str(f.get("requestedAt") or f.get("enqueuedAt") or ""), default=None)

    def cancel(self, username: str, transfer_id: str) -> None:
        self._call("DELETE", f"/transfers/downloads/{quote(username, safe='')}/{quote(transfer_id, safe='')}?remove=true")
