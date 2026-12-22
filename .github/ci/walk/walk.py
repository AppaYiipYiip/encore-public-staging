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
* Maestro would drive the same adb layer, at the price of an extra Java tool to download,
  install and trust in the job; adb is already on the runner and the repository already walks
  with it (docs/11 ADR-R41 T6: `ui.py` walks on a real emulator, `integration_test` for what
  needs the real engine).

"Sound is really decoded" means what `tools/journeys/play_timing.py` means by audible: the
media session says PLAYING *and* the audio system has a started track - and, on top, the
player's own position keeps moving between two reads of the screen.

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


def wait_playing(seconds: float = 90.0) -> None:
    """The transport button says Pause once the song is playing; one scroll if it is below the fold."""
    end = time.monotonic() + seconds
    scrolled = False
    while time.monotonic() < end:
        if matches("Pause"):
            return
        if not scrolled and time.monotonic() > end - seconds + 15:
            scroll_up()
            scrolled = True
        time.sleep(2)
    raise Fail("the player never showed Pause: nothing is playing")


def media_state() -> tuple[bool, bool, str]:
    """(the media session says PLAYING, an AudioTrack is started, the session dump). Same test as play_timing.py."""
    session = str(adb("shell", "dumpsys", "media_session"))
    audio = str(adb("shell", "dumpsys", "audio"))
    playing = "state=PLAYING" in session or "state=3 (PLAYING)" in session
    started = "AudioTrack" in audio and "state:started" in audio
    return playing, started, session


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
    wait_for("Now playing:", 60)
    playing, started, _ = media_state()
    print(f"   after the tap: media session playing={playing}, a started track={started}")

    step("the full player opens from the mini player")
    tap("Now playing:")
    wait_playing()

    step("the position moves: the sound is really decoded")
    first = two_clocks()
    time.sleep(6)
    second = two_clocks()
    moved = clock_seconds(second[0]) - clock_seconds(first[0])
    print(f"   position {first[0]} -> {second[0]} ({moved} s), length {first[1]}")
    if moved < 2:
        raise Fail(f"the position did not move ({first[0]} -> {second[0]}): nothing is being decoded")
    if clock_seconds(first[1]) != clock_seconds(second[1]):
        raise Fail("the song's length changed while it played")

    step("the platform agrees: the media session plays and a track is started")
    playing, started, session = media_state()
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "media-session.txt").write_text(session, encoding="utf-8")
    if not playing:
        raise Fail("the media session does not say PLAYING")
    if not started:
        raise Fail("the audio system has no started track (AudioTrack / state:started)")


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
    shot("2-player")
    save_screen("2-player")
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
            save_screen("failure-screen")
            platform_state("failure")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no screen diagnostics: {later})", flush=True)
        try:
            LOGCAT.save("failure-logcat.txt")
        except Exception as later:  # noqa: BLE001 - diagnostics must never hide the finding
            print(f"(no logcat: {later})", flush=True)
        return 1


if __name__ == "__main__":
    sys.exit(run())
