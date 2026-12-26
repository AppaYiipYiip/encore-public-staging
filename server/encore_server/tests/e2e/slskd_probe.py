"""Run inside the Encore server's container by `slskd_e2e.sh`: `python - STEP < slskd_probe.py`. It drives the real server's admin routes and looks at the real slskd."""

from __future__ import annotations

import glob
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx

ENCORE = "http://127.0.0.1:4533/encore/api/v1"
SLSKD = "http://slskd:5030/api/v0"
PASSWORD = "correct horse battery"
CONFIG = Path("/slskd/encore-slskd.yml")


def token() -> dict[str, str]:
    answer = httpx.post(
        f"{ENCORE}/auth/login",
        json={"username": "riley", "password": PASSWORD, "deviceName": "ci", "deviceKind": "web"},
        timeout=30,
    )
    answer.raise_for_status()
    return {"Authorization": f"Bearer {answer.json()['deviceToken']}"}


def encore(method: str, path: str, body: Any = None) -> httpx.Response:
    return httpx.request(method, ENCORE + path, json=body, headers=token(), timeout=60)


def status() -> dict[str, Any]:
    answer = encore("GET", "/admin/soulseek")
    answer.raise_for_status()
    return answer.json()


def version() -> int:
    return status()["riskTextVersion"]


def config() -> dict[str, Any]:
    lines = CONFIG.read_text(encoding="utf-8").splitlines()
    return json.loads("\n".join(line for line in lines if not line.startswith("#")))


def slskd(method: str, path: str, key: str | None = None, body: Any = None) -> httpx.Response:
    headers = {"X-API-Key": key or config()["web"]["authentication"]["api_keys"]["encore"]["key"]}
    return httpx.request(method, SLSKD + path, json=body, headers=headers, timeout=20)


def options() -> dict[str, Any]:
    """slskd's settings as it runs them, asked with the web sign-in Encore made (only an administrator may, and Encore's key is not one)."""
    web = config()["web"]["authentication"]
    session = httpx.post(f"{SLSKD}/session", json={"username": web["username"], "password": web["password"]}, timeout=20)
    session.raise_for_status()
    answer = httpx.get(f"{SLSKD}/options", headers={"Authorization": f"Bearer {session.json()['token']}"}, timeout=20)
    answer.raise_for_status()
    return answer.json()


def wait_shared(files: int, seconds: float = 180) -> None:
    """slskd has looked through what it shares and counts exactly [files] files."""
    deadline = time.monotonic() + seconds
    seen: object = None
    while time.monotonic() < deadline:
        try:
            seen = slskd("GET", "/application").json()["shares"]
            if seen["ready"] and not seen["scanning"] and seen["files"] == files:
                print(f"  ok: slskd shares {files} files")
                return
        except Exception as error:  # noqa: BLE001 - it is being started again
            seen = type(error).__name__
        time.sleep(2)
    dump()
    raise SystemExit(f"FAILED: never {files} shared files: {seen}")


def wait_state(wanted: str, seconds: float = 90) -> dict[str, Any]:
    deadline = time.monotonic() + seconds
    last: dict[str, Any] = {}
    while time.monotonic() < deadline:
        last = status()["connection"]
        if last["state"] == wanted:
            print(f"  state {wanted}: {last['words']}")
            return last
        time.sleep(2)
    dump()
    raise SystemExit(f"never {wanted}: {last}")


def dump() -> None:
    """What slskd itself says, for the person reading the log of the run."""
    for path in ("/application", "/events?limit=20", "/conversations"):
        try:
            answer = slskd("GET", path)
            print(f"  --- {path}: {answer.status_code} {answer.text[:2500]}")
        except Exception as error:  # noqa: BLE001 - this is only telling
            print(f"  --- {path}: {type(error).__name__}")
    for log in sorted(glob.glob("/slskd/logs/*.log")):
        lines = Path(log).read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"  --- {log}")
        for line in lines[-25:]:
            print("     ", line[:300])


def check(what: str, ok: bool) -> None:
    if not ok:
        dump()
        raise SystemExit(f"FAILED: {what}")
    print(f"  ok: {what}")


def setup(share: str, name: str | None = None, password: str | None = None, **more: Any) -> None:
    body: dict[str, Any] = {"riskTextVersion": version(), "share": share, **more}
    if name is not None:
        body.update({"name": name, "password": password})
    answer = encore("POST", "/admin/soulseek/setup", body)
    check(f"setup share={share} is accepted ({answer.status_code} {answer.text[:300]})", answer.status_code == 200)


def main(step: str) -> None:
    if step == "connect":
        refused = encore("POST", "/admin/soulseek/setup", {"share": "nothing"})
        check("nothing happens without the yes", refused.status_code == 400 and not CONFIG.exists())
        setup("nothing")
        wait_state("connected")
        dump()
    elif step == "keys":
        check("the key works", slskd("GET", "/application").status_code == 200)
        check("a wrong key is refused", slskd("GET", "/application", key="wrong-key-0000000000000000").status_code == 401)
        default = httpx.post(f"{SLSKD}/session", json={"username": "slskd", "password": "slskd"}, timeout=20)
        check(f"slskd/slskd is refused ({default.status_code})", default.status_code == 401)
        web = config()["web"]["authentication"]
        ours = httpx.post(f"{SLSKD}/session", json={"username": web["username"], "password": web["password"]}, timeout=20)
        check("the made web sign-in works", ours.status_code == 200)
        running = options()
        check("nothing is shared", not running["shares"]["directories"])
        check("two uploads at once", running["transfers"]["upload"]["slots"] == 2)
        check("500 KiB/s in all", running["transfers"]["upload"]["speedLimit"] == 500)
        check("the download folder", running["directories"]["downloads"] == "/app/downloads")
        check("no look for a newer version", running["flags"]["noVersionCheck"] is True)
        check("the key may not read the settings", slskd("GET", "/options").status_code == 403)
    elif step == "shares":
        wait_shared(0)
        # each answer, and the files slskd then offers: the pictures and text files beside the songs are never among them
        # the whole library: one, two, mine, kept, three, four and the 2000 of the large library
        for share, folder, files in (("downloads", None, 0), ("folder", "Own", 1), ("library", None, 2006), ("nothing", None, 0)):
            answer = encore("POST", "/admin/soulseek/share", {"share": share, "folder": folder})
            check(f"share={share} is accepted ({answer.status_code} {answer.text[:200]})", answer.status_code == 200)
            time.sleep(6)  # the program is started again with the new settings
            wait_shared(files)
            expected = {
                "downloads": ["/music/Encore/From Soulseek"],
                "folder": ["/music/Own"],
                "library": ["/music"],
                "nothing": [],
            }[share]
            check(f"slskd shares exactly {expected}", options()["shares"]["directories"] == expected)
        wait_state("connected")
    elif step == "refused":
        setup("nothing", "taken-name", "a-password")
        wait_state("refused")
        dump()
    elif step == "kicked":
        setup("nothing", "kick-me", "a-password")
        wait_state("elsewhere")
        dump()
        deadline = time.monotonic() + 40
        while CONFIG.exists() and time.monotonic() < deadline:
            time.sleep(2)
        check("the settings are taken away, so the program stops", not CONFIG.exists())
    elif step == "reconnect":
        check("it still says why", status()["connection"]["state"] == "elsewhere")
        check("Reconnect starts it again", encore("POST", "/admin/soulseek/reconnect").status_code == 200)
        wait_state("connected")
    elif step == "off":
        answer = encore("PUT", "/admin/addons/lossless", {"state": "off"})
        check("off is accepted", answer.status_code == 200)
    else:
        raise SystemExit(f"no such step: {step}")


if __name__ == "__main__":
    main(sys.argv[1])
