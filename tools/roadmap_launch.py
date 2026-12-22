#!/usr/bin/env python3
"""Opening the roadmap board like an app, and making sure only ONE board runs.

* The board opens in its own window with no address bar (a Chromium "app window": Brave, Chrome or Edge), so nobody has to look at or type an address. Where there is
  no such browser it opens a normal tab of the default browser. The address still exists for a bookmark: http://roadmap.localhost:8765/ (the name *.localhost
  always means this computer in Chrome, Brave, Edge and Firefox) or http://127.0.0.1:8765/.
* ONE instance: a second start never opens a second server on another port. If a board already answers on the port, the new start just opens a window on it;
  it replaces the running board only when its own code is really newer (a newer commit date, never merely a different hash). (On 3 Nov 2026 a board still
  running old code wrote a stale file into the plan; two servers on two ports is how that happens.)
"""
from __future__ import annotations

import http.client
import json
import ntpath
import os
import posixpath
import shutil
import signal
import subprocess
import sys
import time
import webbrowser
from datetime import datetime, timezone

NAME = "roadmap.localhost"
APP_SIZE = "--window-size=1180,900"
#: A child started by a console-less parent (the board under pythonw) gets a new console unless this is passed; the owner sees it as a black
#: window flashing. On Windows the real flag, elsewhere 0 (the default, accepted by subprocess everywhere). Tests: test_roadmap_subprocess.py.
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _paths(platform: str):
    """The path rules of the platform being asked about, not of the machine running this code: the logic is then the same on every host and testable on all of them."""
    return ntpath if platform == "win32" else posixpath


def candidates(env: dict[str, str] | None = None, platform: str | None = None, which=shutil.which) -> list[str]:
    """Chromium-based browsers, the owner's own first (ROADMAP_BROWSER), then Brave, Chrome, Edge."""
    env = os.environ if env is None else env
    platform = platform or sys.platform
    pp = _paths(platform)
    out: list[str] = []
    if env.get("ROADMAP_BROWSER"):
        out.append(env["ROADMAP_BROWSER"])
    if platform == "win32":
        roots = [env.get(k, "") for k in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData")]
        for sub in (r"BraveSoftware\Brave-Browser\Application\brave.exe", r"Google\Chrome\Application\chrome.exe", r"Microsoft\Edge\Application\msedge.exe"):
            out += [pp.join(r, sub) for r in roots if r]
    elif platform == "darwin":
        for app in ("Brave Browser", "Google Chrome", "Microsoft Edge"):
            out.append(f"/Applications/{app}.app/Contents/MacOS/{app}")
    else:
        for exe in ("brave-browser", "brave", "google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
            w = which(exe)
            if w:
                out.append(w)
    return out


def find_app_browser(env: dict[str, str] | None = None, platform: str | None = None, exists=os.path.exists, which=shutil.which) -> str | None:
    for c in candidates(env, platform, which):
        if exists(c):
            return c
    return None


def open_board(port: int, app_window: bool = True, env: dict[str, str] | None = None, platform: str | None = None, exists=os.path.exists,
               spawn=subprocess.Popen, tab=webbrowser.open) -> str:
    """Returns a short description of what was opened (for the console and the tests)."""
    exe = find_app_browser(env, platform, exists) if app_window else None
    if exe:
        try:
            spawn([exe, f"--app=http://{NAME}:{port}/", APP_SIZE], close_fds=True, creationflags=NO_WINDOW)
            return f"app window ({_paths(platform or sys.platform).basename(exe)})"
        except OSError:
            pass                                          # fall through to a plain tab
    tab(f"http://127.0.0.1:{port}/")                      # the numeric address works in every browser
    return "browser tab"


def probe(port: int, timeout: float = 2.0) -> dict | None:
    """Is a roadmap board answering on this port? Its /api/hello (who, which code, which folder), or None when the port is free or some other program owns it."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("GET", "/api/hello", headers={"Host": f"127.0.0.1:{port}"})
        r = c.getresponse()
        data = json.loads(r.read() or b"{}")
        return data if isinstance(data, dict) and data.get("board") == "encore-roadmap" else None
    except (OSError, ValueError, http.client.HTTPException):
        return None
    finally:
        c.close()


def code_date(folder, files, runner=subprocess.run) -> int | None:
    """When the board code in this folder was last changed (the time of its newest commit), or None when git cannot say.
    A board reports it at start, so two boards can tell which code is really NEWER: a different hash alone says nothing about age."""
    try:
        r = runner(["git", "-C", str(folder), "log", "-1", "--format=%ct", "--", *files], capture_output=True, text=True, timeout=10,
                   creationflags=NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (r.stdout or "").strip()
    return int(text) if r.returncode == 0 and text.isdigit() else None


def started_at(other: dict) -> int | None:
    """When the running board started, as Unix time. Its code was loaded then, so it cannot be newer than that: a later commit
    date of ours proves ours is newer even when the running board does not report its own code date."""
    try:
        return int(datetime.strptime(str(other["started"]), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp())
    except (KeyError, ValueError):
        return None


def decide_when_port_is_taken(other: dict | None, code: str, port: int, mine: int | None = None) -> tuple[str, str]:
    """('open', message) when the board answering on the port should just be shown; ('replace', message) when it runs older code
    than this one; ('refuse', message) when the port belongs to another program. Plain words: the owner reads this in a console
    window. A person is never left with only a message: a board is always opened, and it is replaced only when this code is really
    newer - by commit date, never merely because its hash differs."""
    if other is None:
        return "refuse", (f"Port {port} is used by another program, not by the roadmap board. Close that program, or start this one on another port with:  --port {port + 1}")
    if other.get("code") == code:
        return "open", "The board is already running: opening it. (Nothing new was started.)"
    theirs = other.get("code_date")
    if not isinstance(theirs, int):
        theirs = started_at(other)                       # an upper bound: the code it loaded cannot be newer than its start
    if mine is not None and isinstance(theirs, int) and mine > theirs:
        return "replace", (f"The board on port {port} (process {other.get('pid', '?')}) runs older code: replacing it with this one.")
    return "open", (f"The board is already running on port {port} (process {other.get('pid', '?')}): opening it. (Nothing new was started.)")


def stop_board(other: dict, port: int, timeout: float = 20.0) -> bool:
    """Stops the board that answered on the port (probe identified it as the board) and waits until it is gone; True when it is.
    Only used to replace a board with really newer code - never to stop a program that is not the board."""
    pid = other.get("pid")
    if not isinstance(pid, int) or pid <= 0 or pid == os.getpid():
        return False
    try:
        os.kill(pid, signal.SIGTERM)
    except OSError:
        return False
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if probe(port, timeout=0.5) is None:
            return True
        time.sleep(0.2)
    return False
