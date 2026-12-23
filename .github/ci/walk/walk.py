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

No secret is ever printed or written: the password is pushed to the phone in a temporary file
and typed from there (the way `ui.py typefile` does it), and no screen is saved while it could
show the password in a plain field.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import IO

PACKAGE = "app.encore.player"
ACTIVITY = f"{PACKAGE}/.MainActivity"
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
_APP_BOUNDS = re.compile(
    r"mBounds=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)"
    r" mAppBounds=Rect\((-?\d+), (-?\d+) - (-?\d+), (-?\d+)\)"
)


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


def app_and_screen_bottoms(dump: str) -> tuple[int, int] | None:
    """(the app's bottom, the screen's bottom) from the app window's configuration, or None.

    `mAppBounds` is the part of the screen the app is given: it stops above the
    system bars unless the app is laid out edge to edge (Android 15 and later,
    or an app that asks for it on an older Android).
    """
    lines = dump.splitlines()
    for at, line in enumerate(lines):
        if "Window{" not in line or PACKAGE not in line:
            continue
        for after in lines[at : at + 80]:
            found = _APP_BOUNDS.search(after)
            if found:
                return int(found.group(8)), int(found.group(4))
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
    bottoms = app_and_screen_bottoms(dump)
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
        raise Fail(
            "could not read the app window's bounds from dumpsys window, so the walk cannot prove"
            " that the app draws under the navigation bar"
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


def session() -> dict:
    """The app's own media session, as the platform holds it: state, position, speed, and when it was reported.

    Found by its own name line, never the Bluetooth or system sessions beside it. Read with `dumpsys`,
    which answers whatever the screen does - unlike `uiautomator dump`, which waits for an idle window and
    so never answered while a song played (run 51092080221: the dumps at 15:20:57, 15:21:09, 15:21:21 and
    15:21:33 never came back; the next one did at 15:21:34, after the 45 s song had ended)."""
    dump = str(adb("shell", "dumpsys", "media_session"))
    lines = dump.splitlines()
    found = {"state": "none", "position": 0, "speed": 0.0, "updated": 0, "pid": "", "dump": dump}
    for at, line in enumerate(lines):
        if not line.strip().startswith(f"media-session {PACKAGE}/"):
            continue
        for after in lines[at : at + 20]:
            owner = re.search(r"ownerPid=(\d+)", after)
            if owner:
                found["pid"] = owner.group(1)
            state = _SESSION.search(after)
            if state:
                found.update(
                    state=state.group(1),
                    position=int(state.group(2)),
                    speed=float(state.group(3)),
                    updated=int(state.group(4)),
                )
                break
        break
    return found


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
    """Playing, and the place moves: the sound is really decoded, not a stuck track.

    Movement is proved only from what the app itself reported, in two readings about 6 s
    apart: a newer `updated` AND a larger `position`. Nothing is extrapolated - the old
    check added `speed * (now - updated)` to the last report, which passes a player stuck
    at position=3 exactly as well as a playing one (review of PR 282, F1).

    The app reports on changes only, which is why the second reading is taken at a pause:
    `_publish` (app/lib/playback/encore_audio_handler.dart:211) runs from the snapshot
    stream (:132), `_emitSnapshot` drops a snapshot equal to the last one
    (app/lib/playback/playback_engine.dart:2327), and the snapshot's equality does not
    include the position (app/lib/features/player/playback_facade.dart:191) - so during a
    steady song no report is made, and only a jump republishes one
    (encore_audio_handler.dart:314, a seek). Pausing makes the app report where the song
    really got to; the song is resumed at once after, and the walk goes on as before.
    """
    state = wait_playing()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "media-session.txt").write_text(state["dump"], encoding="utf-8")
    first = state
    time.sleep(6)
    key("MEDIA_PAUSE")
    end = time.monotonic() + 20
    second = session()
    while second["state"] != "PAUSED" and time.monotonic() < end:
        time.sleep(0.5)
        second = session()
    (OUT / "media-session-after.txt").write_text(second["dump"], encoding="utf-8")
    moved = second["position"] - first["position"]
    print(
        f"   the app reported position {first['position'] / 1000:.1f} s at {first['updated']} ms"
        f" -> {second['position'] / 1000:.1f} s at {second['updated']} ms"
        f" ({second['state']}, {moved / 1000:.1f} s)"
    )
    if second["state"] != "PAUSED":
        raise Fail(f"the pause did not reach the player within 20 s (it says {second['state']})")
    if second["updated"] <= first["updated"]:
        raise Fail("the app did not report again: the position read twice is one report, so no movement is proved")
    if moved < 2000:
        raise Fail(f"the position did not move as the app reported it ({first['position']} ms -> {second['position']} ms): nothing is being decoded")
    key("MEDIA_PLAY")
    wait_playing()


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
    (OUT / f"{name}.txt").write_text(text + "\n", encoding="utf-8")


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
        lines = [line for line in raw.splitlines() if "uiautomator" not in line]
        OUT.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"   logcat: {OUT / name} ({len(lines)} lines)")


LOGCAT = Logcat()


def platform_state(name: str) -> None:
    """What the platform thinks is playing at the moment of a failure: the media session and the audio system."""
    OUT.mkdir(parents=True, exist_ok=True)
    for what in ("media_session", "audio"):
        (OUT / f"{name}-{what}.txt").write_text(str(adb("shell", "dumpsys", what)), encoding="utf-8")


# ------------------------------------------------------------------ the walk


def sign_in() -> None:
    step("a fresh install opens on the sign-in screen")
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
    type_text(USER)
    wait_for(USER, 10)

    step("typing the password")
    tap_field(2, "Password")
    wait_ime()
    type_secret(PASSWORD)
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
            # The server's one sentence for a locked account (routes/common.py LOCKED, shown
            # as it is by connect_screen): no password can work, so do not wait out the 180 s.
            "This account is locked. Ask the owner of this server to unlock it.",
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


def main() -> int:
    global ADB
    ADB = _adb_path()
    if not USER or not PASSWORD:
        raise Fail("WALK_PERSON_USER and WALK_PERSON_PASSWORD must be set")
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"walk: {PACKAGE} on {SERIAL or 'the one device'}, server {ADDRESS}", flush=True)

    step("the phone is awake and unlocked")
    adb("shell", "input", "keyevent", "KEYCODE_WAKEUP")
    adb("shell", "wm", "dismiss-keyguard")
    adb("shell", "svc", "power", "stayon", "true")
    # The emulator has no hardware keyboard, but if an image reports one, the soft keyboard must still show: it is the thing being walked.
    adb("shell", "settings", "put", "secure", "show_ime_with_hard_keyboard", "1")

    sign_in()
    shot("1-home")
    save_screen("1-home")

    search_and_play()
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
