"""A stand-in for slskd's API, as the source of slskd (master, read 25 Dec 2026) describes it: the routes, the answers and the traps.

* `POST transfers/downloads/{user}` answers **201 even when it took nothing**; what it could not take is in `failed`.
* A download is `Completed` whether it worked or not: only `Succeeded` is success.
* The file is saved as `<downloads>/<the folder it was in>/<name>`, and a name that is taken gets `_<number>` added. The answer never says where.
* A wrong key is 401; a second search or request at the same moment is 429; a user who has no downloads is 404.
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import httpx

KEY = "k3y-of-the-fake-slskd-0000000000"


class FakeSlskd:
    def __init__(self, downloads: Path | None = None) -> None:
        self.downloads = downloads
        self.logged_in = True
        self.answers: list[dict[str, Any]] = []
        #: what a peer's file holds, by (user, remote name): bytes, or None for a download that fails
        self.files: dict[tuple[str, str], bytes | None] = {}
        self.refuse: set[str] = set()
        self.rejects: set[str] = set()  # people who say no once asked: the transfer ends rejected
        self.busy = False
        self.read_only = False  # a key with the read role: it can look, not ask
        self.search_done = True
        self.auto = True  # a download completes the moment it is looked at
        self.requests: list[tuple[str, str]] = []
        self.searches: list[str] = []
        self.deleted_searches: list[str] = []
        self.transfers: dict[tuple[str, str], dict[str, Any]] = {}
        self.cancelled: list[str] = []
        self._ids = 0

    # ------------------------------------------------------------------ what a test sets up

    def shares(self, user: str, name: str, content: bytes | None, *, length: int | None = None, **extra: Any) -> None:
        """[user] shares [name] (a Windows-style path, as peers send) holding [content] (None: the transfer fails)."""
        size = len(content) if content is not None else 1000
        file: dict[str, Any] = {"filename": name, "size": size, "extension": "flac"}
        if length is not None:
            file["length"] = length
        answer = next((a for a in self.answers if a["username"] == user), None)
        if answer is None:
            answer = {
                "username": user,
                "hasFreeUploadSlot": True,
                "queueLength": 0,
                "uploadSpeed": 100000,
                "files": [],
                "lockedFiles": [],
            }
            self.answers.append(answer)
        answer.update(extra)
        answer["files"].append(file)
        self.files[(user, name)] = content

    def client(self, address: str, key: str) -> Any:
        from encore_server.lossless.slskd import Slskd

        return Slskd(address, key, client=httpx.Client(transport=httpx.MockTransport(self.handle)))

    # ------------------------------------------------------------------ the API

    def handle(self, request: httpx.Request) -> httpx.Response:
        path = request.url.raw_path.decode().split("?")[0]
        self.requests.append((request.method, path))
        if request.headers.get("X-API-Key") != KEY:
            return httpx.Response(401)
        path = path.removeprefix("/api/v0")
        if self.read_only and request.method != "GET":
            return httpx.Response(403)
        body = json.loads(request.content) if request.content else None
        if path == "/application":
            return httpx.Response(200, json={"server": {"isConnected": True, "isLoggedIn": self.logged_in}})
        if path == "/searches" and request.method == "POST":
            if self.busy:
                return httpx.Response(429)
            self.searches.append(body["searchText"])
            return httpx.Response(200, json={"id": body["id"]})
        found = re.fullmatch(r"/searches/([^/]+)(/responses)?", path)
        if found:
            if request.method == "DELETE":
                self.deleted_searches.append(found[1])
                return httpx.Response(204)
            if request.method == "PUT":
                self.search_done = True
                return httpx.Response(200)
            if found[2]:
                return httpx.Response(200, json=self.answers)
            return httpx.Response(200, json={"id": found[1], "isComplete": self.search_done})
        found = re.fullmatch(r"/transfers/downloads/([^/]+)(?:/([^/]+))?", path)
        if found:
            user = unquote(found[1])
            if request.method == "POST":
                return self._enqueue(user, body)
            if request.method == "DELETE":
                self.cancelled.append(unquote(found[2]))
                for key, transfer in list(self.transfers.items()):
                    if transfer["id"] == unquote(found[2]):
                        del self.transfers[key]
                return httpx.Response(204)
            return self._list(user)
        return httpx.Response(404)

    def _enqueue(self, user: str, body: list[dict[str, Any]]) -> httpx.Response:
        if self.busy:
            return httpx.Response(429)
        if user in self.refuse:
            return httpx.Response(201, json={"enqueued": [], "failed": [{}]})
        if not self.logged_in:
            # slskd cannot find the other person while it is not signed in, and says so as an error (its source, 0.26.2)
            return httpx.Response(500, json="The server connection must be connected and logged in to fetch user endpoint")
        for wanted in body:
            current = self.transfers.get((user, wanted["filename"]))
            if current and "Completed" not in current["state"]:
                return httpx.Response(201, json={"enqueued": [], "failed": [{}]})
            self._ids += 1
            self.transfers[(user, wanted["filename"])] = {
                "id": f"00000000-0000-0000-0000-{self._ids:012d}",
                "username": user,
                "filename": wanted["filename"],
                "size": wanted["size"],
                "state": "Queued, Remotely",
                "bytesTransferred": 0,
                "requestedAt": f"2026-12-25T00:00:{self._ids:02d}",
            }
        return httpx.Response(201, json={"enqueued": body, "failed": []})

    def _list(self, user: str) -> httpx.Response:
        files = [t for (owner, _), t in self.transfers.items() if owner == user]
        if not files:
            return httpx.Response(404)
        if self.auto:
            for transfer in files:
                if "Completed" not in transfer["state"]:
                    self.finish(user, transfer["filename"])
        return httpx.Response(200, json={"username": user, "directories": [{"directory": "x", "files": files}]})

    def finish(self, user: str, name: str) -> None:
        transfer = self.transfers[(user, name)]
        if user in self.rejects:
            transfer.update(state="Completed, Rejected", exception="Transfer rejected: File not shared.")
            return
        content = self.files.get((user, name))
        if content is None:
            transfer["state"] = "Completed, Errored"
            return
        transfer.update(state="Completed, Succeeded", bytesTransferred=len(content))
        if self.downloads is None:
            return
        parts = [p for p in name.replace("\\", "/").split("/") if p and p not in (".", "..")]
        folder = self.downloads / (parts[-2] if len(parts) > 1 else "")
        folder.mkdir(parents=True, exist_ok=True)
        clean = re.sub(r'[<>:"|?*]', "_", parts[-1])
        target = folder / clean
        number = 0
        while target.exists():
            number += 1
            target = folder / f"{Path(clean).stem}_{number}{Path(clean).suffix}"
        target.write_bytes(content)


@contextmanager
def served(fake: FakeSlskd) -> Iterator[str]:
    """[fake] over real HTTP on this computer, for a server or a command that makes its own client. Yields its address. Looks only (GET)."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            answer = fake.handle(httpx.Request("GET", f"http://slskd{self.path}", headers=dict(self.headers)))
            self.send_response(answer.status_code)
            self.send_header("Content-Length", str(len(answer.content)))
            self.end_headers()
            self.wfile.write(answer.content)

        def log_message(self, format: str, *args: Any) -> None:
            pass

    running = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=running.serve_forever, daemon=True).start()
    try:
        yield f"http://127.0.0.1:{running.server_address[1]}"
    finally:
        running.shutdown()
        running.server_close()
