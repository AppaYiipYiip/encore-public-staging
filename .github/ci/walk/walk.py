#!/usr/bin/env python3
"""Walks the built app like a person on an Android emulator: types the sign-in, searches, plays.

Run by `.github/workflows/emulator-walk.yml` while the emulator is up (the workflow installs the
APK first). It drives the phone the way `tools/journeys/ui.py` does - a uiautomator dump, then a
tap on what the dump shows, never blind - with `adb` from PATH (the emulator action puts it
there) instead of the owner's PC path.

Why adb/uiautomator and not Flutter `integration_test`, or Maestro:

* The regression this walk exists to prove is B-181 (typing dead on every page opened over the
  tabs, fixed in #265). It is about the soft keyboard: when the IME opens, the page is rebuilt
  if its widget tree changes shape. `WidgetTester.enterText` writes straight into the framework
  and never opens the IME, so the broken commit a893614b would pass it. Here a field is tapped
  for real, the keyboard must really open, and what was typed must still be on the screen
  afterwards - which is exactly what broke.
* But the broken page only changes shape when the navigation bar's height goes from its real
  value to zero as the keyboard opens, and that needs the app to draw under the bar: Android 15
  (API 35) and later force it, API 34 does not. Run 51100553541 walked a893614b on API 34 and
  passed all 16 steps with nothing ever rebuilt. So the walk first proves that precondition
  (`prove_the_bar_is_seen`, from `dumpsys window`) and fails with one clear sentence when the
  app does not reach the bar - it can never silently go blind again.
* Maestro would drive the same adb layer, at the price of an extra Java tool to download,
  install and trust in the job; adb is already on the runner and the repository already walks
  with it (docs/11 ADR-R41 T6: `ui.py` walks on a real emulator, `integration_test` for what
  needs the real engine).

"Sound is really decoded" means what `tools/journeys/play_timing.py` means by audible: the
media session says PLAYING *and* the audio system has a started track - and, on top, the
position the session reports keeps moving between two reads. The screen itself cannot be
read while a song plays: `uiautomator dump` waits for an idle window, and the moving player
never gives one (run 51092080221), so the player screen is checked once the song has ended.

An ordinary day (`WALK_DAY=1`, steps-ordinary-day.md): the same walk goes on past the first
song - pause and play, next and previous, the queue, a like, a playlist made from the queue, the
server restarted under the app with the app recovering, and a sign-out and sign-in. With
`WALK_SETUP=1` it is the installed server's walk: the owner is made on the setup page in the
phone's browser, and the listener joins with an invitation the owner made. Without the switch
the walk is exactly the short one it was.

No secret is ever printed or written: the password is pushed to the phone in a temporary file
and typed from there (the way `ui.py typefile` does it), and no screen is saved while it could
show the password in a plain field. The setup code and the invitation link are treated the same
way (`SECRETS`): never printed, and scrubbed from every saved dump and log.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import IO

# The release build of a walk is the test one (its own id, signed with the committed
# test key, app/android/app/build.gradle.kts): the id and the activity are what the
# workflow gives, and the app id alone is enough for the short walk.
PACKAGE = os.environ.get("WALK_PACKAGE", "app.encore.player")
ACTIVITY = os.environ.get("WALK_ACTIVITY", "") or f"{PACKAGE}/.MainActivity"
ADDRESS = os.environ.get("WALK_ADDRESS", "10.0.2.2:4533")
USER = os.environ.get("WALK_PERSON_USER", "")
PASSWORD = os.environ.get("WALK_PERSON_PASSWORD", "")
SONG = os.environ.get("WALK_SONG", "Sunrise Roads")
OUT = Path(os.environ.get("WALK_OUT", "walk-artifacts"))
SERIAL = os.environ.get("ANDROID_SERIAL", "")
# The old leg (an old Android) is a compatibility check, not the regression
# proof: before API 35 the app does not draw under the navigation bar, so the
# bar precondition is not required there.
REQUIRE_BAR_INSET = os.environ.get("WALK_REQUIRE_BAR_INSET", "1") != "0"

# An ordinary day: the longer walk, off by default so the short walk stays exactly
# what it was. WALK_SETUP is the installed server's first run: the owner on the
# setup page, then a listener who joins by invitation (only the music is placed
# by a script).
DAY = os.environ.get("WALK_DAY", "0") == "1"
SETUP = os.environ.get("WALK_SETUP", "0") == "1"
OWNER_USER = os.environ.get("WALK_OWNER_USER", "")
OWNER_PASSWORD = os.environ.get("WALK_OWNER_PASSWORD", "")
SETUP_CODE = os.environ.get("WALK_SETUP_CODE", "")
# The server as this computer reaches it (the app reaches it as 10.0.2.2): used to
# wait for it after a restart, never to set it up.
SERVER_URL = os.environ.get("WALK_SERVER_URL", "").rstrip("/")
# The commands the person who runs the server would use, run on this computer:
# `encore restart` and `encore addon youtube off` (with sudo on the runner).
SERVER_RESTART = os.environ.get("WALK_SERVER_RESTART", "")
YOUTUBE_OFF = os.environ.get("WALK_YOUTUBE_OFF", "")

# Never in an artifact or a log line: the passwords, the setup code, and the
# invitation link (and its code) once it is made.
SECRETS = [secret for secret in (PASSWORD, OWNER_PASSWORD, SETUP_CODE) if secret]


def scrub(text: str) -> str:
    """[text] with every secret this walk knows of replaced: what is saved is read by anybody."""
    for secret in SECRETS:
        if secret:
            text = text.replace(secret, "[secret]")
    return text


ADB = ""
STEPS = 0


class Fail(Exception):
    """The walk saw something a person should not: the message is the finding."""


# ------------------------------------------------------------------ the phone


def _adb_path() -> str:
    found = os.environ.get("ADB") or shutil.which("adb")
    if found:
        return found
    sdk = os.environ.get("ANDROID_HOME") or os.environ.get("ANDROID_SDK_ROOT") or ""
    name = "adb.exe" if os.name == "nt" else "adb"
    candidate = Path(sdk) / "platform-tools" / name
    if sdk and candidate.exists():
        return str(candidate)
    raise Fail("adb was not found (set ADB, put it in PATH or set ANDROID_HOME)")


def adb(*args: str, binary: bool = False, timeout: float = 120) -> str | bytes:
    done = subprocess.run(
        [ADB, *(["-s", SERIAL] if SERIAL else []), *args],
        capture_output=True,
        timeout=timeout,
    )
    if binary:
        return done.stdout
    return done.stdout.decode("utf-8", "replace")


def step(what: str) -> None:
    global STEPS
    STEPS += 1
    print(f"{STEPS:2}. {what}", flush=True)


# ------------------------------------------------------------------ the bar

# `dumpsys window` prints the navigation bar in more than one shape across
# Android versions: the display's InsetsState (`type=navigationBars frame=...`,
# Android 11 and later), an InsetsSource of its own (`mType=navigationBars
# mFrame=...`) and, on Android 10, the stable inset.
_NAV_BAR_FRAME = re.compile(r"type=navigationBars\b[^\n]*?\bframe=\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_NAV_BAR_SOURCE = re.compile(r"mType=navigationBars\b[^\n]*?\bmFrame=\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_STABLE_INSET = re.compile(r"mStableInsets=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)")
# The app window's configuration: the whole screen, and the part given to the app.
_WINDOW_HEADER = re.compile(r"^\s*Window #")
_RECT = re.compile(r"mBounds=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)")
_APP_RECT = re.compile(r"mAppBounds=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)")
_FRAME = re.compile(r"mFrame=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)")


def navigation_bar_height(dump: str) -> int:
    """The navigation bar's height in pixels as [dump] prints it (0 when it is not there)."""
    heights = [
        int(found.group(4)) - int(found.group(2))
        for pattern in (_NAV_BAR_FRAME, _NAV_BAR_SOURCE)
        for found in pattern.finditer(dump)
    ]
    stable = _STABLE_INSET.search(dump)
    if stable:
        heights.append(int(stable.group(4)))
    return max([height for height in heights if height > 0], default=0)


def app_and_screen_bottoms(dump: str, screen: int = 0) -> tuple[int, int] | None:
    """(the app's bottom, the screen's bottom) from the app windows' configuration, or None.

    `mAppBounds` is the part of the screen the app is given: it stops above the
    system bars unless the app is laid out edge to edge (Android 15 and later,
    or an app that asks for it on an older Android). `mFrame` is the window's
    own frame, the same fact when the configuration line is not printed; the
    display's height is [screen] when the window does not say it.

    Every window whose title names the app is tried, and each one's whole block
    is read (until the next `Window #`), with the rectangles looked for
    separately: run 51169326683 found none on the expected line within a fixed
    80 lines, although the bar itself was read (63 px) and the app is edge to
    edge in the picture. The launch-splash window carries the app's name too.
    """
    lines = dump.splitlines()
    for at, line in enumerate(lines):
        if "Window{" not in line or PACKAGE not in line:
            continue
        bounds = app = frame = None
        for after in lines[at + 1 :]:
            if _WINDOW_HEADER.match(after):
                break
            bounds = bounds or _RECT.search(after)
            app = app or _APP_RECT.search(after)
            frame = frame or _FRAME.search(after)
        screen_bottom = int(bounds.group(4)) if bounds else screen
        app_bottom = int(app.group(4)) if app else (int(frame.group(4)) if frame else 0)
        if app_bottom and screen_bottom:
            return app_bottom, screen_bottom
    return None


def prove_the_bar_is_seen() -> None:
    """The precondition: the app must draw under the navigation bar, or this walk is blind.

    The broken commit a893614b changes its page's widget tree when the bar's
    height goes to zero, and while the keyboard is open that only happens if the
    app had the bar's height to begin with. Android 15 (API 35) and later force
    every app edge to edge; API 34 does not, and run 51100553541 walked
    a893614b on API 34 and passed all 16 steps with nothing ever rebuilt.
    """
    if not REQUIRE_BAR_INSET:
        print("   (this leg does not require the navigation bar inset)")
        return
    sdk = int(str(adb("shell", "getprop", "ro.build.version.sdk")).strip() or 0)
    dump = str(adb("shell", "dumpsys", "window"))
    bar = navigation_bar_height(dump)
    bottoms = app_and_screen_bottoms(dump, screen_size()[1])
    print(f"   Android API {sdk}, navigation bar {bar} px, app/screen bottom {bottoms}", flush=True)
    if sdk < 35:
        raise Fail(
            f"this is Android API {sdk}: before API 35 the navigation bar is not drawn over the app,"
            " so SystemBarInset.bottomOf is 0 and this walk could prove nothing about typing - run it on API 36"
        )
    if bar == 0:
        raise Fail(
            "the navigation bar inset is 0: the app could not see the bar, so the walk could not"
            " prove that typing survives it - the emulator profile must have a navigation bar"
        )
    if bottoms is None:
        windows = [line.strip() for line in dump.splitlines() if "Window{" in line and PACKAGE in line]
        raise Fail(
            f"could not read the app window's bounds from dumpsys window ({len(windows)} window line(s)"
            " for the app), so the walk cannot prove that the app draws under the navigation bar"
        )
    app_bottom, screen_bottom = bottoms
    if app_bottom <= screen_bottom - bar:
        raise Fail(
            f"the navigation bar inset the app sees is 0 (the app's window ends at {app_bottom} px,"
            f" the bar starts at {screen_bottom - bar}): the app does not draw under the bar, so the"
            " walk would be blind to typing bugs - run it on API 36"
        )


# ------------------------------------------------------------------ what is on screen


def screen() -> list[dict]:
    """Every element the accessibility tree shows: its label, centre, bounds and class."""
    for _ in range(5):
        out = adb("exec-out", "uiautomator", "dump", "/dev/tty")
        assert isinstance(out, str)
        start, end = out.find("<?xml"), out.rfind("</hierarchy>")
        if start >= 0 and end > 0:
            root = ET.fromstring(out[start : end + len("</hierarchy>")])
            found = []
            for node in root.iter("node"):
                label = (
                    (node.get("text") or "").strip()
                    or (node.get("content-desc") or "").strip()
                ).replace("\n", " | ")
                box = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", node.get("bounds") or "")
                if not box:
                    continue
                left, top, right, bottom = map(int, box.groups())
                found.append(
                    {
                        "label": label,
                        "x": (left + right) // 2,
                        "y": (top + bottom) // 2,
                        "w": right - left,
                        "h": bottom - top,
                        "click": node.get("clickable") == "true",
                        "cls": node.get("class", ""),
                    }
                )
            return found
        time.sleep(0.8)
    raise Fail("could not read the screen (uiautomator dump did not answer)")


def matches(what: str, nodes: list[dict] | None = None) -> list[dict]:
    nodes = screen() if nodes is None else nodes
    return [n for n in nodes if n["label"] and what.lower() in n["label"].lower()]


def wait_for(what: str, seconds: float = 20.0) -> dict:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        hits = matches(what)
        if hits:
            return hits[0]
        time.sleep(1.0)
    raise Fail(f"{what!r} did not appear within {seconds:.0f} s")


def tap_node(node: dict) -> None:
    adb("shell", "input", "tap", str(node["x"]), str(node["y"]))


def tap(what: str, *, nth: int = 1, clickable: bool | None = None, scrolls: int = 0) -> dict:
    """Tap the nth match; with [scrolls], scroll up and look again that many times (a button below the keyboard-fold)."""
    for attempt in range(scrolls + 1):
        hits = [n for n in matches(what) if clickable is None or n["click"] == clickable]
        if len(hits) >= nth:
            tap_node(hits[nth - 1])
            return hits[nth - 1]
        if attempt < scrolls:
            scroll_up()
    raise Fail(f"not on screen: {what!r}")


def tap_tab(name: str) -> None:
    """The bottom bar's tab, not a page title with the same word: it is the clickable one lowest on the screen."""
    hits = [n for n in matches(name) if n["click"]]
    if not hits:
        raise Fail(f"the {name!r} tab is not on screen")
    tap_node(max(hits, key=lambda n: n["y"]))


_SIZE: tuple[int, int] | None = None


def screen_size() -> tuple[int, int]:
    global _SIZE
    if _SIZE is None:
        found = re.search(r"(\d+)x(\d+)", str(adb("shell", "wm", "size")))
        _SIZE = (int(found.group(1)), int(found.group(2))) if found else (1080, 1920)
    return _SIZE


def scroll_up() -> None:
    width, height = screen_size()
    adb("shell", "input", "swipe", str(width // 2), str(int(height * 0.7)), str(width // 2), str(int(height * 0.35)), "600")
    time.sleep(0.8)


# ------------------------------------------------------------------ typing


def ime_shown() -> bool:
    found = re.search(r"mInputShown=(\w+)", str(adb("shell", "dumpsys", "input_method")))
    return bool(found) and found.group(1) == "true"


def wait_ime(seconds: float = 20.0) -> None:
    """The keyboard must open and stay: a walk that cannot see it proves nothing about typing."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if ime_shown():
            return
        time.sleep(0.5)
    raise Fail("the keyboard did not open (or closed again) after tapping the field: typing cannot be proved")


def wait_fields(count: int, seconds: float = 20.0) -> None:
    """[count] text fields must be on screen. A field's `labelText` is drawn, never exposed to uiautomator
    (the walk's dump of 22 Dec showed the three sign-in fields as unlabelled EditTexts), so the class is
    what is waited for, not a label that can never appear."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if len([n for n in screen() if "EditText" in n["cls"]]) >= count:
            return
        time.sleep(1.0)
    raise Fail(f"{count} text field(s) did not appear within {seconds:.0f} s")


def tap_field(index: int, label: str) -> None:
    """The index-th text field, read from a dump; a label is the fallback for a screen that shows no EditText."""
    fields = [n for n in screen() if "EditText" in n["cls"]]
    if fields:
        if index >= len(fields):
            raise Fail(f"the {label!r} field is not on screen ({len(fields)} text fields)")
        tap_node(fields[index])
        return
    hits = matches(label)
    if not hits:
        raise Fail(f"the {label!r} field is not on screen")
    tap_node(hits[0])


def type_text(text: str) -> None:
    adb("shell", "input", "text", text.replace(" ", "%s"))


def type_secret(secret: str) -> None:
    """A password: pushed in a file and typed on the phone, never in this machine's process list."""
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".txt", encoding="utf-8") as handle:
        handle.write(secret)
        local = handle.name
    try:
        adb("push", local, "/data/local/tmp/_walk.txt")
    finally:
        os.unlink(local)
    adb("shell", 'input text "$(cat /data/local/tmp/_walk.txt)"; rm -f /data/local/tmp/_walk.txt')


def key(name: str) -> None:
    adb("shell", "input", "keyevent", "KEYCODE_" + name)


# ------------------------------------------------------------------ the player


_CLOCK = re.compile(r"^\d{1,2}:\d{2}$")


def clocks() -> list[str]:
    """The player's own clocks (position, length): below the seek bar, never the status bar's time of day."""
    nodes = screen()
    seek = [n for n in nodes if n["label"] == "Seek" or "SeekBar" in n["cls"]]
    floor = min((n["y"] for n in seek), default=screen_size()[1] // 10)
    return [n["label"] for n in nodes if _CLOCK.match(n["label"]) and n["y"] > floor]


def clock_seconds(text: str) -> int:
    minutes, seconds = text.split(":")
    return int(minutes) * 60 + int(seconds)


def two_clocks() -> list[str]:
    for attempt in range(3):
        found = clocks()
        if len(found) >= 2:
            return found
        if attempt < 2:
            scroll_up()
    raise Fail("the player's position and the song's length are not on screen")


_SESSION = re.compile(
    r"state=PlaybackState \{state=(\w+)\(\d+\), position=(\d+), buffered position=\d+, "
    r"speed=([\d.]+), updated=(\d+)"
)
# `dumpsys media_session` prints the metadata as one line: `metadata: size=7,
# description=Sunrise Roads, Walk Along, Morning Walks, ...` - the title is the
# first part. A title with a comma in it would be cut; the walk's made-up songs
# have none, and a wrong title fails loudly at the next check.
_METADATA = re.compile(r"metadata: size=\d+, description=(.*)")


def session() -> dict:
    """The app's own media session, as the platform holds it: state, position, speed, title, and when it was reported.

    Found by its own name line, never the Bluetooth or system sessions beside it. Read with `dumpsys`,
    which answers whatever the screen does - unlike `uiautomator dump`, which waits for an idle window and
    so never answered while a song played (run 51092080221: the dumps at 15:20:57, 15:21:09, 15:21:21 and
    15:21:33 never came back; the next one did at 15:21:34, after the 45 s song had ended)."""
    dump = str(adb("shell", "dumpsys", "media_session"))
    lines = dump.splitlines()
    found = {"state": "none", "position": 0, "speed": 0.0, "updated": 0, "pid": "", "title": "", "dump": dump}
    for at, line in enumerate(lines):
        if not line.strip().startswith(f"media-session {PACKAGE}/"):
            continue
        got_state = False
        for after in lines[at : at + 20]:
            owner = re.search(r"ownerPid=(\d+)", after)
            if owner:
                found["pid"] = owner.group(1)
            metadata = _METADATA.search(after)
            if metadata:
                found["title"] = metadata.group(1).split(",")[0].strip()
            state = _SESSION.search(after)
            if state and not got_state:
                found.update(
                    state=state.group(1),
                    position=int(state.group(2)),
                    speed=float(state.group(3)),
                    updated=int(state.group(4)),
                )
                got_state = True
        break
    return found


def uptime_ms() -> float:
    """The phone's milliseconds since boot: the clock PlaybackState.updated is given in (SystemClock.elapsedRealtime)."""
    return float(str(adb("shell", "cat", "/proc/uptime")).split()[0]) * 1000


def heard_position(state: dict) -> float:
    """Where the song stands now, in ms: the last reported position, plus the time since it was reported while it plays.

    The app reports a position when something changes and gives the speed and the time of the report
    (encore_audio_handler `_publish`), so the position alone can stand still between two reads while the
    song goes on; the platform's own players extrapolate the same way."""
    if state["state"] != "PLAYING":
        return float(state["position"])
    return state["position"] + max(0.0, uptime_ms() - state["updated"]) * state["speed"]


def started_track(pid: str) -> bool:
    """A started AudioTrack of the app itself (not another app's sound): the platform's word that sound runs."""
    if not pid:
        return False
    audio = str(adb("shell", "dumpsys", "audio"))
    for line in audio.splitlines():
        if "u/pid:" not in line or "state:started" not in line:
            continue
        if line.split("u/pid:")[1].split()[0].rsplit("/", 1)[-1] == pid:
            return True
    return False


def wait_playing(seconds: float = 120.0) -> dict:
    """The song really plays, decided without the screen: the media session is PLAYING and the app's AudioTrack is started.

    Same test as tools/journeys/play_timing.py calls audible."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        state = session()
        if state["state"] == "PLAYING" and started_track(state["pid"]):
            return state
        time.sleep(2)
    raise Fail(f"the song did not play: no PLAYING media session on a started AudioTrack within {seconds:.0f} s")


def plays_and_moves() -> None:
    """Playing, and the place moves: the sound is really decoded, not a stuck track."""
    state = wait_playing()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "media-session.txt").write_text(scrub(state["dump"]), encoding="utf-8")
    first = heard_position(state)
    time.sleep(6)
    second = heard_position(session())
    moved = (second - first) / 1000
    print(f"   position {first / 1000:.1f} s -> {second / 1000:.1f} s ({moved:.1f} s)")
    if moved < 2:
        raise Fail(f"the position did not move ({first / 1000:.1f} s -> {second / 1000:.1f} s): nothing is being decoded")


def wait_stopped(seconds: float = 180.0) -> None:
    """The song runs out (the app pauses on its last song): only then can the screen be read again."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if session()["state"] not in ("PLAYING", "BUFFERING"):
            return
        time.sleep(2)
    raise Fail(f"the song was still playing after {seconds:.0f} s")


def tap_exact(what: str) -> None:
    """The one node whose label is exactly [what]: 'Play' is also inside 'Sound plays on ...'."""
    hits = [n for n in screen() if n["label"] == what and n["click"]]
    if not hits:
        raise Fail(f"not on screen: {what!r} (exactly)")
    tap_node(hits[0])


# ------------------------------------------------------------------ what is kept


def shot(name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    png = adb("exec-out", "screencap", "-p", binary=True)
    assert isinstance(png, bytes)
    if not png.startswith(b"\x89PNG"):
        raise Fail("the screenshot did not come back as a PNG")
    (OUT / f"{name}.png").write_bytes(png)
    print(f"   screenshot: {OUT / (name + '.png')}")


def save_screen(name: str) -> None:
    """The dump as text, for the artifact - never when it shows the password in a plain field."""
    lines = [
        f"{'*' if n['click'] else ' '} ({n['x']:4},{n['y']:4}) {n['w']}x{n['h']} [{n['cls']}] {n['label'][:160]}"
        for n in screen()
    ]
    text = "\n".join(lines)
    if PASSWORD and PASSWORD in text:
        print("   (the screen shows the password in a plain field: not saved)")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}.txt").write_text(scrub(text) + "\n", encoding="utf-8")


class Logcat:
    """Everything the phone says, from the app's start to the end, kept for the artifact.

    `adb logcat -d -t 600` at failure kept only the last lines - the uiautomator dumps of the
    failing step - so the tap that mattered was long gone (run 51088275177: the saved log began
    86 s after the song was tapped, and held nothing of the player). The buffer is read as it is
    written instead, from just before the app starts, and uiautomator's own chatter is dropped
    when it is saved.
    """

    def __init__(self) -> None:
        self._handle: IO[bytes] | None = None
        self._path: Path | None = None
        self._process: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        adb("logcat", "-c")
        fd, name = tempfile.mkstemp(suffix=".log")
        self._path = Path(name)
        self._handle = os.fdopen(fd, "wb")
        self._process = subprocess.Popen(
            [ADB, *(["-s", SERIAL] if SERIAL else []), "logcat", "-v", "threadtime"],
            stdout=self._handle,
            stderr=subprocess.DEVNULL,
        )

    def save(self, name: str) -> None:
        if self._process is None or self._handle is None or self._path is None:
            return
        self._process.terminate()
        try:
            self._process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        self._handle.close()
        raw = self._path.read_text("utf-8", "replace")
        self._path.unlink()
        self._process, self._handle, self._path = None, None, None
        lines = [scrub(line) for line in raw.splitlines() if "uiautomator" not in line]
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"   logcat: {OUT / name} ({len(lines)} lines)")


LOGCAT = Logcat()


def platform_state(name: str) -> None:
    """What the platform thinks is playing at the moment of a failure: the media session, the audio system, and the windows."""
    OUT.mkdir(parents=True, exist_ok=True)
    for what in ("media_session", "audio", "window"):
        (OUT / f"{name}-{what}.txt").write_text(str(adb("shell", "dumpsys", what)), encoding="utf-8")


# ------------------------------------------------------------------ the walk


def sign_in(user: str = "", password: str = "", *, fresh: bool = True) -> None:
    """Type a sign-in. [fresh] clears the app first and starts the log: only the walk's first one.

    A sign-in after a sign-out (the ordinary day) keeps the app's log and its files: what the
    person typed there is still on the phone, only the account is gone.
    """
    user = user or USER
    password = password or PASSWORD
    step("a fresh install opens on the sign-in screen" if fresh else "the sign-in screen after signing out")
    if fresh:
        adb("shell", "pm", "clear", PACKAGE)
        LOGCAT.start()
    adb("shell", "am", "start", "-W", "-n", ACTIVITY)
    wait_for("Welcome to", 90)
    prove_the_bar_is_seen()
    wait_fields(3)

    step("tapping the server address field opens the keyboard")
    tap_field(0, "Server address")
    wait_ime()

    step("typing the server address, which stays in the field")
    type_text(ADDRESS)
    wait_for(ADDRESS, 10)

    step("typing the username, which stays in the field")
    tap_field(1, "Username")
    wait_ime()
    type_text(user)
    wait_for(user, 10)

    step("typing the password")
    tap_field(2, "Password")
    wait_ime()
    type_secret(password)
    if ime_shown():
        key("BACK")  # the keyboard goes, the page stays

    step("Connect signs in and lands on Home")
    tap("Connect", clickable=True, scrolls=2)
    wait_signed_in(180)


def wait_signed_in(seconds: float) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        labels = [n["label"] for n in screen()]
        if any("Your Library" in label for label in labels):
            return
        for problem in (
            "Enter your server address",
            "Enter your username",
            "Enter your password",
            "was not accepted",
            "Can't reach",
        ):
            if any(problem in label for label in labels):
                raise Fail(f"signing in failed: {problem!r} is on screen")
        time.sleep(1.5)
    raise Fail(f"the app did not reach Home within {seconds:.0f} s of Connect")


def search_and_play() -> None:
    step("the Search tab")
    tap_tab("Search")
    wait_fields(1, 30)

    step("typing a search, which stays in the field")
    tap_field(0, "What do you want to listen to?")
    wait_ime()
    type_text("Sunrise")
    fields = [n for n in screen() if "EditText" in n["cls"]]
    if not any("Sunrise" in n["label"] for n in fields):
        raise Fail("the search field did not keep the typed word")
    key("BACK")

    step(f"waiting for {SONG!r} (the first sync delivers the library)")
    wait_for(SONG, 240)

    step("tapping the song plays it")
    tap(SONG)

    step("the platform proves it plays: a PLAYING media session on a started track, and the position moves")
    plays_and_moves()

    step("the song runs out, and the screen can be read again")
    wait_stopped()

    step("the full player opens from the mini player")
    wait_for("Now playing:", 60)
    tap("Now playing:")
    wait_for(SONG, 30)

    step("the player shows the song and its two clocks")
    found = two_clocks()
    print(f"   clocks {found[0]} of {found[1]}")
    if clock_seconds(found[1]) <= 0:
        raise Fail("the player shows no length for the song")
    shot("2-player")
    save_screen("2-player")

    step("Play in the player starts it again")
    tap_exact("Play")
    plays_and_moves()
    shot("3-playing")


# ------------------------------------------------------------------ an ordinary day

# What the day walk claims, one line each: the expected sentence is written here,
# in the code, before the run; the seen one is filled in as it goes. At the end
# they are the run's summary (GITHUB_STEP_SUMMARY), beside the commit and run.
CLAIMS: list[dict] = []


def claim(item: str, expected: str, seen: str, artifact: str = "") -> None:
    CLAIMS.append({"item": item, "expected": expected, "seen": seen, "artifact": artifact})
    print(f"   claim {item}: {seen}", flush=True)


def write_summary() -> None:
    """The claims as a table where the run can be read (the job summary), never a file in the repository."""
    path = os.environ.get("GITHUB_STEP_SUMMARY", "")
    if not path or not CLAIMS:
        return
    commit = os.environ.get("WALK_COMMIT", "")
    run = os.environ.get("GITHUB_RUN_ID", "")
    lines = [
        "## Walk claims",
        "",
        "| item | expected (written before) | seen | picture or log | commit | run |",
        "|---|---|---|---|---|---|",
    ]
    for item in CLAIMS:
        lines.append(
            f"| {item['item']} | {item['expected']} | {item['seen']} | {item['artifact'] or '-'} | {commit[:12] or '-'} | {run or '-'} |"
        )
    with open(path, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def wait_exact(what: str, seconds: float = 30.0) -> dict:
    """The node whose label is exactly [what]: a row titled like the song, not the mini player's
    'Now playing: <song>, ...' sentence around it."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        hits = [n for n in screen() if n["label"] == what]
        if hits:
            return hits[0]
        time.sleep(1.0)
    raise Fail(f"{what!r} (exactly) was not on screen within {seconds:.0f} s")


def wait_state(wanted: str, seconds: float = 30.0) -> dict:
    """The media session, once it says [wanted]: read from dumpsys, which answers while a song plays."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        state = session()
        if state["state"] == wanted:
            return state
        time.sleep(0.5)
    raise Fail(f"the media session did not say {wanted} within {seconds:.0f} s (it says {session()['state']})")


def wait_gone(what: str, seconds: float = 60.0) -> None:
    """[what] left the screen: the tap on it did something (a page opened, a dialog closed)."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if not matches(what):
            return
        time.sleep(1.0)
    raise Fail(f"{what!r} was still on screen {seconds:.0f} s after tapping it")


def current_title() -> str:
    """The song the media session is on: the platform's own copy of the metadata, not the screen."""
    state = session()
    if not state["title"]:
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / "media-session-no-title.txt").write_text(scrub(state["dump"]), encoding="utf-8")
        raise Fail("the media session showed no song title")
    return state["title"]


def nearest_clickable(anchor: dict, side: str) -> dict:
    """The closest clickable control beside [anchor] on the same line.

    Flutter's IconButton tooltips ('Next', 'Previous', ...) do not reach uiautomator, so a
    control with no semantics label of its own is found by the labelled control it sits beside,
    in the player's order (now_playing_screen.dart: shuffle, previous, play, next, repeat).
    """
    nodes = [n for n in screen() if n["click"] and abs(n["y"] - anchor["y"]) <= 60]
    if side == "right":
        beside = [n for n in nodes if n["x"] > anchor["x"]]
        if not beside:
            raise Fail(f"nothing clickable to the right of {anchor['label']!r}")
        return min(beside, key=lambda n: n["x"])
    beside = [n for n in nodes if n["x"] < anchor["x"]]
    if not beside:
        raise Fail(f"nothing clickable to the left of {anchor['label']!r}")
    return max(beside, key=lambda n: n["x"])


def queue_button() -> dict:
    """The queue button of the player's last row: the rightmost control beside the sound chip.

    Share sits between them (now_playing_screen.dart: the chip, Share, Queue): the walk never
    taps Share, so it refuses to guess unless exactly those two controls are there.
    """
    nodes = screen()
    chip = [n for n in nodes if n["label"].startswith("Sound plays on")]
    if not chip:
        raise Fail("the sound-output chip is not on screen: is the full player open?")
    row = [n for n in nodes if n["click"] and abs(n["y"] - chip[0]["y"]) <= 60 and n["x"] > chip[0]["x"]]
    if len(row) != 2:
        raise Fail(f"expected Share and Queue beside the sound chip, found {len(row)}: not tapping anything")
    return max(row, key=lambda n: n["x"])


def app_pid() -> str:
    """This app's process id: if it changes, the app was restarted rather than recovering."""
    return str(adb("shell", "pidof", PACKAGE)).strip()


def host_command(command: str, what: str) -> str:
    """A command on the computer that runs the server, as the person who runs it would type it."""
    if not command:
        raise Fail(f"no command was given for: {what}")
    print(f"   $ {command}", flush=True)
    done = subprocess.run(shlex.split(command), capture_output=True, text=True, timeout=900)
    output = (done.stdout + done.stderr).strip()
    for line in output.splitlines()[-8:]:
        print(f"   {scrub(line)}", flush=True)
    if done.returncode != 0:
        raise Fail(f"{what} failed: {command} exited {done.returncode}")
    return output


def wait_server_answers(seconds: float = 180.0) -> None:
    """The server, from this computer, once it answers again after a restart."""
    if not SERVER_URL:
        raise Fail("WALK_SERVER_URL is not set: cannot tell when the server is back")
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            with urllib.request.urlopen(SERVER_URL + "/encore/api/v1/info", timeout=5) as answer:
                if answer.status == 200:
                    return
        except OSError:
            pass
        time.sleep(2)
    raise Fail(f"the server did not answer at {SERVER_URL} within {seconds:.0f} s")


def swipe_left(node: dict) -> None:
    """A swipe from the right edge to the left one, across the row [node] sits in (like / unlike)."""
    width, _ = screen_size()
    adb("shell", "input", "swipe", str(width - 40), str(node["y"]), "40", str(node["y"]), "300")
    time.sleep(0.8)


def go_home() -> None:
    """Back to the tabs: closes the player, a sheet or a pushed page, never more than that."""
    for _ in range(4):
        nodes = screen()
        if any(n["label"] == "Home" and n["click"] for n in nodes):
            tap_tab("Home")
            time.sleep(0.8)
            return
        key("BACK")
        time.sleep(0.8)
    raise Fail("could not get back to the tabs (Home is not on screen)")


def leave_player() -> None:
    """Close the full player if it is open (a sheet over it first, if any)."""
    for _ in range(3):
        nodes = screen()
        if not any(n["label"] == "Seek" or "SeekBar" in n["cls"] for n in nodes):
            return
        key("BACK")
        time.sleep(0.8)


def tap_dialog_button(what: str) -> None:
    """The button of a question, when the page behind it has a control with the same words."""
    hits = [n for n in screen() if n["label"] == what and n["click"]]
    buttons = [n for n in hits if "Button" in n["cls"]]
    if len(buttons) == 1:
        tap_node(buttons[0])
        return
    if len(hits) == 1:
        tap_node(hits[0])
        return
    raise Fail(f"cannot tell which {what!r} is the question's button ({len(hits)} on screen)")


def set_text_field(index: int, label: str, text: str) -> None:
    """The index-th text field, emptied first and then typed into: a page that kept an old search
    (or an address) must not end with the two joined."""
    fields = [n for n in screen() if "EditText" in n["cls"]]
    if index >= len(fields):
        raise Fail(f"the {label!r} field is not on screen ({len(fields)} text fields)")
    field = fields[index]
    tap_node(field)
    wait_ime()
    if field["label"]:
        key("MOVE_END")
        for _ in range(len(field["label"]) + 8):
            key("DEL")
    type_checked(text)


def dismiss_bubbles() -> None:
    """Chrome's own bubbles (save this password?): their harmless answer, never 'Save'."""
    for word in ("Never", "No thanks", "Not now"):
        hits = [n for n in screen() if n["label"] == word and n["click"]]
        if hits:
            tap_node(hits[0])
            time.sleep(0.5)
            return


def chrome_open(url: str, marker: str) -> None:
    """Open [url] in the phone's browser and get past its first-run screens, until [marker] is on screen."""
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url)
    started = time.monotonic()
    attempts = 1
    end = started + 120
    while time.monotonic() < end:
        nodes = screen()
        if any(marker in n["label"] for n in nodes):
            return
        # A first run can swallow the address: open it again, a few times, until it stays.
        if attempts < 3 and time.monotonic() - started > 30:
            adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url)
            attempts += 1
            started = time.monotonic()
        by_label = {n["label"]: n for n in nodes if n["label"]}
        tapped = False
        # The chooser ("Open with"), then the browser's own first run: each by its own words.
        for word in ("Just once", "Accept & continue", "Use without an account", "No thanks", "Keep Google", "Got it"):
            if word in by_label:
                tap_node(by_label[word])
                tapped = True
                break
        if not tapped and "Chrome" in by_label:
            tap_node(by_label["Chrome"])
            tapped = True
        if not tapped:
            time.sleep(2)
    raise Fail(f"the browser did not show the page (waited for {marker!r})")


def type_checked(text: str) -> None:
    """Type into the focused field, and type it again (emptied) if its first key was lost.

    `adb shell input text` right after a focus change can lose the first character:
    run 51165171045 typed 'walk-owner' and the field kept 'alk-owner'. The text is
    known, so the field is read back and retyped once - never accepted as it is.
    """
    type_text(text)
    if _typed(text):
        return
    kept = [
        n
        for n in screen()
        if "EditText" in n["cls"]
        and n["label"]
        and len(n["label"]) < len(text)
        and text.endswith(n["label"])
    ]
    if not kept:
        raise Fail(f"the typed text {text!r} is not in any field")
    print(f"   the field kept {kept[0]['label']!r}: typing {text!r} again", flush=True)
    tap_node(kept[0])
    wait_ime()
    key("MOVE_END")
    for _ in range(len(kept[0]["label"]) + 8):
        key("DEL")
    time.sleep(0.5)
    type_text(text)
    if not _typed(text):
        raise Fail(f"the typed text {text!r} did not stay in the field")


def _typed(text: str, seconds: float = 10.0) -> bool:
    """Whether a text field kept exactly [text]."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if any(n["label"] == text for n in screen() if "EditText" in n["cls"]):
            return True
        time.sleep(1.0)
    return False


def retype_password(index: int) -> None:
    """The index-th field, emptied and typed again with the owner's password (a password cannot be read back)."""
    fields = [n for n in screen() if "EditText" in n["cls"]]
    if index >= len(fields):
        raise Fail(f"the password field {index} is not on screen ({len(fields)} text fields)")
    tap_node(fields[index])
    wait_ime()
    key("MOVE_END")
    adb("shell", "input", "keyevent", *(["KEYCODE_DEL"] * 40))
    time.sleep(0.3)
    type_secret(OWNER_PASSWORD)


def setup_page() -> None:
    """The owner's account on the setup page, in the phone's browser (docs/15 section 2, docs/36).

    Typed, not tapped: the page puts the cursor in the first field when it opens
    (setup.js: `name.focus()`), and Tab moves through its form in the order it is
    written (name, username, password, again, the reveal box, the button). Each
    focus change is given a moment before keys are sent, and every field whose
    text can be read is read back (type_checked).
    """
    step("the owner's account, on the setup page in the phone's browser")
    if not (SETUP_CODE and OWNER_USER and OWNER_PASSWORD):
        raise Fail("WALK_SETUP_CODE, WALK_OWNER_USER and WALK_OWNER_PASSWORD must be set for the setup page")
    chrome_open(f"http://{ADDRESS}/setup?code={SETUP_CODE}", "Your name")
    time.sleep(1)
    type_checked("Walk owner")
    key("TAB")
    time.sleep(1.5)
    type_checked(OWNER_USER)
    key("TAB")
    time.sleep(1.5)
    type_secret(OWNER_PASSWORD)
    key("TAB")
    time.sleep(1.5)
    type_secret(OWNER_PASSWORD)
    tabs = 2  # from the "again" field: the reveal box, then the button
    if matches("The two passwords are not the same"):
        # The page itself says a key was lost: empty both and type them again.
        print("   the page says the two passwords differ: typing them again", flush=True)
        retype_password(3)
        retype_password(2)
        tabs = 3  # from the password field: again, the reveal box, the button
    for _ in range(tabs):
        key("TAB")
    key("ENTER")

    step("the recovery key page: saved, then on to the admin pages")
    end = time.monotonic() + 120
    while time.monotonic() < end:
        if matches("Your recovery key"):
            break
        dismiss_bubbles()
        time.sleep(2)
    else:
        raise Fail("the setup page did not show the recovery key")
    tap("I have saved my recovery key")
    tap("Continue to the admin pages")
    wait_gone("Continue to the admin pages")
    adb("shell", "input", "keyevent", "KEYCODE_HOME")
    time.sleep(1)


def invite_someone() -> str:
    """The owner makes one invitation, and its link is read from the screen (never tapped Share)."""
    step("the owner makes an invitation for the listener")
    go_home()
    tap_exact("Your account")
    wait_for("Your server", 30)
    # A list row's label carries its subtitle too: matched by its words, not exactly.
    tap("Your server", clickable=True)
    wait_for("Invite someone", 60)
    tap("Invite someone", clickable=True)
    wait_for("Create invitation link", 30)
    tap_exact("Create invitation link")
    end = time.monotonic() + 30
    found = ""
    while time.monotonic() < end and not found:
        for node in screen():
            hit = re.search(r"https?://\S+/encore/join/\S+", node["label"])
            if hit:
                found = hit.group(0)
                break
        time.sleep(1)
    if not found:
        raise Fail("the invitation link did not appear on the screen")
    SECRETS.append(found)
    code = found.rsplit("/", 1)[-1].split("?", 1)[0]
    SECRETS.append(code)
    print(f"   an invitation was made ({len(code)} characters of code, kept out of every artifact)", flush=True)
    tap_exact("Close")
    return found


def invitation_for_the_emulator(url: str) -> str:
    """The invitation link addressed as the emulator reaches this server, the code and key kept.

    The server writes its own home address in the link (the runner's address); from the
    emulator the same server is 10.0.2.2, which is also the address the app signs in to.
    """
    parts = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((parts.scheme, ADDRESS, parts.path, parts.query, ""))


def join_by_invitation(url: str) -> None:
    """The listener opens the invitation in the app and chooses a name and password (no browser)."""
    step("the listener joins with the invitation")
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url, "-p", PACKAGE)
    wait_for("Join ", 90)
    wait_fields(2, 30)
    tap_field(0, "Username")
    wait_ime()
    type_checked(USER)
    tap_field(1, "Password")
    wait_ime()
    type_secret(PASSWORD)
    if ime_shown():
        key("BACK")
    tap("Join", clickable=True, scrolls=2)
    wait_signed_in(180)


def youtube_off() -> None:
    """YouTube off before the first search (a typed search is enough for the server to ask it)."""
    if not YOUTUBE_OFF:
        print("   (no command was given to switch YouTube off)", flush=True)
        return
    step("YouTube is switched off before the first search")
    host_command(YOUTUBE_OFF, "switching YouTube off")
    print("   YouTube is off for this run (encore addon youtube off)", flush=True)


def pause_if_playing() -> None:
    """Pause with the media key, only when a song plays: the screen can then be read (it never
    goes idle while the player moves). The key is what a headset's button sends."""
    if session()["state"] == "PLAYING":
        key("MEDIA_PAUSE")
        wait_state("PAUSED")


def start_a_list() -> None:
    """Play a song from a search with several results: next and previous need a list to move in."""
    step("a search with several results, played from one of them")
    leave_player()
    tap_tab("Search")
    wait_fields(1, 30)
    set_text_field(0, "What do you want to listen to?", "a")
    key("BACK")
    row = wait_exact(SONG, 180)
    tap_node(row)
    wait_playing()
    # The screen never goes idle while a song plays: pause (the media key) before reading it.
    pause_if_playing()
    wait_for("Now playing:", 60)
    tap("Now playing:")
    wait_for(SONG, 30)
    claim("search and play", "the searched song is found and plays", f"played {SONG!r} from the search results", "media-session.txt")


def pause_and_play() -> None:
    """Pause and play with the big button, and the position kept (steps-ordinary-day.md step 11).

    The screen cannot be read while a song plays, so the first pause is the headset-style
    media key; after that the screen is readable and the app's own button is tapped twice -
    it is one control whose label switches between Play and Pause (now_playing_screen.dart).
    """
    step("the big button plays, pauses, and the position is kept")
    pause_if_playing()
    button = wait_exact("Play")
    before = heard_position(session())
    tap_node(button)
    wait_playing()
    time.sleep(5)
    tap_node(button)
    wait_state("PAUSED")
    wait_exact("Play")
    after = heard_position(session())
    print(f"   position {before / 1000:.1f} s -> {after / 1000:.1f} s", flush=True)
    if after - before < 3000:
        raise Fail(f"the position did not move while it played ({before / 1000:.1f} s -> {after / 1000:.1f} s)")
    claim("pause and play", "the big button pauses and plays, the position kept", f"position {before / 1000:.1f} s -> {after / 1000:.1f} s", "log")


def next_song() -> None:
    step("next: the next song of the list plays")
    before = current_title()
    button = wait_exact("Play")
    tap_node(nearest_clickable(button, "right"))
    wait_playing()
    time.sleep(2)
    tap_node(button)
    wait_state("PAUSED")
    wait_exact("Play")
    after = current_title()
    print(f"   {before!r} -> {after!r}", flush=True)
    if after == before:
        raise Fail(f"next did not change the song (still {after!r})")
    claim("next", "the next song of the list plays", f"{before!r} -> {after!r}", "log")


def previous_song() -> None:
    step("previous: back one place, or the song restarted (recorded which)")
    before = current_title()
    button = wait_exact("Play")
    tap_node(nearest_clickable(button, "left"))
    wait_playing()
    time.sleep(2)
    tap_node(button)
    wait_state("PAUSED")
    wait_exact("Play")
    after = current_title()
    print(f"   {before!r} -> {after!r}", flush=True)
    if after == before:
        position = heard_position(session())
        if position > 5000:
            raise Fail(f"previous did nothing ({after!r}, at {position / 1000:.1f} s)")
        print("   it restarted the same song (the player does that after a few seconds: accepted)", flush=True)
    claim("previous", "back one place or the song restarted, never two", f"{before!r} -> {after!r}", "log")


def the_queue() -> None:
    step("the queue shows what is playing and what comes next")
    tap_node(queue_button())
    wait_for("Now playing", 30)
    if not matches("Next up") and not matches("Nothing queued"):
        raise Fail("the queue shows neither 'Next up' nor 'Nothing queued'")
    save_screen("5-queue")
    claim("queue", "Now playing and the next songs (or Nothing queued) are shown", "the queue showed Now playing and its next songs", "5-queue.txt")
    key("BACK")
    time.sleep(1)


def like_a_song() -> None:
    step("swiping a song to the left likes it, and Liked Songs has it")
    leave_player()
    tap_tab("Search")
    wait_fields(1, 30)
    set_text_field(0, "What do you want to listen to?", "Sunrise")
    key("BACK")
    row = wait_exact(SONG, 120)
    swipe_left(row)
    wait_for("Added to Liked Songs", 30)
    tap_tab("Your Library")
    find_scrolling("Liked Songs")
    tap("Liked Songs")
    wait_exact(SONG, 60)
    key("BACK")
    time.sleep(1)
    claim("like", "the song is liked and Liked Songs holds it", f"{SONG!r} is in Liked Songs", f"swipe left on {SONG}")


def find_scrolling(what: str, seconds: float = 20.0, scrolls: int = 3) -> None:
    """[what] on screen - waited for, then looked for further down a list that is longer than the screen."""
    for attempt in range(scrolls + 1):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if matches(what):
                return
            time.sleep(1.0)
        if attempt < scrolls:
            scroll_up()
    raise Fail(f"{what!r} was not on screen, even after scrolling")


def open_player() -> None:
    """The full player: from the mini player, which the pages keep above the tabs."""
    nodes = screen()
    if any(n["label"] == "Seek" or "SeekBar" in n["cls"] for n in nodes):
        return
    wait_for("Now playing:", 60)
    tap("Now playing:")
    time.sleep(2)


def make_a_playlist() -> None:
    step("saving the queue as a playlist, and finding it in Your Library")
    name = "Walk of the day"
    open_player()
    tap_node(queue_button())
    wait_for("Now playing", 30)
    tap_exact("Save")
    wait_for("New playlist", 30)
    wait_fields(1, 20)
    tap_field(0, "Playlist name")
    type_checked(name)
    tap_exact("Create")
    wait_for(name, 60)
    key("BACK")
    time.sleep(1)
    tap_tab("Your Library")
    wait_for("Your Library", 30)
    find_scrolling(name)
    claim("playlist", "the queue is saved as a playlist and it is in Your Library", f"the playlist {name!r} is in Your Library", "log")


def restart_the_server() -> None:
    """Restart the server under the app; the app must keep running and play again by itself.

    A song is played again afterwards, from the search: its stream is asked of the
    restarted server, so a stale connection, a lost sign-in or a dead session fails
    loudly here instead of passing on buffered audio.
    """
    step("the server restarts under the app, and the app plays again without being restarted")
    if not SERVER_RESTART:
        raise Fail("WALK_SERVER_RESTART is not set: cannot restart the server")
    pause_if_playing()
    pid = app_pid()
    if not pid:
        raise Fail("the app is not running before the restart")
    host_command(SERVER_RESTART, "restarting the server")
    wait_server_answers()
    if app_pid() != pid:
        raise Fail(f"the app was restarted by itself (process {pid} -> {app_pid()}): it did not recover")

    leave_player()
    tap_tab("Search")
    wait_fields(1, 60)
    set_text_field(0, "What do you want to listen to?", "Sunrise")
    key("BACK")
    row = wait_exact(SONG, 60)
    tap_node(row)
    wait_playing(180)
    key("MEDIA_PAUSE")
    wait_state("PAUSED")
    claim("server restart", "the app keeps running and plays again", f"process {pid} kept, played again after the restart", "log")


def sign_out() -> None:
    step("signing out from the account menu")
    go_home()
    tap_exact("Your account")
    wait_for("Sign out", 30)
    tap("Sign out", clickable=True)
    wait_for("Sign out of", 30)
    tap_dialog_button("Sign out")
    wait_for("Welcome to", 60)


def sign_in_again(user: str, password: str) -> None:
    step("signing in again")
    wait_fields(3, 60)
    set_text_field(0, "Server address", ADDRESS)
    set_text_field(1, "Username", user)
    fields = [n for n in screen() if "EditText" in n["cls"]]
    tap_node(fields[2])
    wait_ime()
    type_secret(password)
    if ime_shown():
        key("BACK")
    tap("Connect", clickable=True, scrolls=2)
    wait_signed_in(180)


def ordinary_day() -> None:
    """The steps of steps-ordinary-day.md that need no real phone and no second person.

    Each step reads the screen after every tap; a step the app cannot pass is a finding,
    raised by name, never a step quietly made easier.
    """
    # The first song of the short walk is still playing: pause before reading anything.
    pause_if_playing()
    start_a_list()
    pause_and_play()
    next_song()
    previous_song()
    the_queue()
    like_a_song()
    make_a_playlist()
    restart_the_server()
    sign_out()
    sign_in_again(USER, PASSWORD)
    shot("6-signed-in-again")
    save_screen("6-signed-in-again")
    claim("sign out and in", "the app returns to the sign-in screen and signs in again", "signed in again", "6-signed-in-again.png")
    write_summary()


def main() -> int:
    global ADB
    ADB = _adb_path()
    if not USER or not PASSWORD:
        raise Fail("WALK_PERSON_USER and WALK_PERSON_PASSWORD must be set")
    if DAY and SETUP and not (OWNER_USER and OWNER_PASSWORD):
        raise Fail("WALK_OWNER_USER and WALK_OWNER_PASSWORD must be set when WALK_SETUP=1")
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"walk: {PACKAGE} on {SERIAL or 'the one device'}, server {ADDRESS}", flush=True)

    step("the phone is awake and unlocked")
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    adb("shell", "wm", "dismiss-keyguard")
    adb("shell", "svc", "power", "stayon", "true")
    # The emulator has no hardware keyboard, but if an image reports one, the soft keyboard must still show: it is the thing being walked.
    adb("shell", "settings", "put", "secure", "show_ime_with_hard_keyboard", "1")

    if DAY and SETUP:
        setup_page()
        sign_in(OWNER_USER, OWNER_PASSWORD)
        invitation = invite_someone()
        sign_out()
        join_by_invitation(invitation_for_the_emulator(invitation))
    else:
        sign_in()
    if DAY:
        youtube_off()
    shot("1-home")
    save_screen("1-home")

    search_and_play()
    if DAY:
        ordinary_day()
    LOGCAT.save("logcat.txt")
    print(f"PASS: typed the sign-in, searched and played {SONG!r} with the position moving", flush=True)
    return 0


def run() -> int:
    """The entry point: a finding is printed as FAIL with what can be kept, and is the exit code 1."""
    try:
        return main()
    except Fail as failure:
        print(f"FAIL: {failure}", flush=True)
        try:
            shot("failure-screen")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no screenshot: {later})", flush=True)
        try:
            platform_state("failure")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no platform state: {later})", flush=True)
        try:
            save_screen("failure-screen")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no screen dump: {later})", flush=True)
        try:
            LOGCAT.save("failure-logcat.txt")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no logcat: {later})", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(run())
