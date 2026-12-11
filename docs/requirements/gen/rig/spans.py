"""Reads the app's own [perf] spans for opening pages and for tap-to-sound (M-2, M-9, REQ-NFR-03, 04), repeated.

    ANDROID_SERIAL=emulator-5554 python -X utf8 -I spans.py artist|album-play [REPEATS]

  artist      Library tab, open the artist page named in ARTIST ("Marlow Park, Artist"), read `open.artist.shell` and `open.artist.full`, Back; repeat.
  album-play  with the album page already open, tap two song rows in turn (by position, see SONGS), read `play.tap->playing` and `play.audible`; repeat.

The spans are written by the app itself (app/lib/core/perf.dart) to the log; nothing in the app was changed for this. The signed-in phone must show the
account's own library. Output: the values, then the median and the worst. An emulator on a PC is not a phone: say which one next to the numbers.
"""
import os
import re
import statistics
import subprocess
import sys
import time

ADB = r"C:\dev\android-sdk\platform-tools\adb.exe"
SERIAL = os.environ.get("ANDROID_SERIAL", "emulator-5554")
HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(HERE, "..", "..", "..", "..", "tools", "journeys", "ui.py")
ARTIST = os.environ.get("ARTIST", "Marlow Park, Artist")
ALBUM = os.environ.get("ALBUM", "Slow Light, Album")


def adb(*a):
    r = subprocess.run([ADB, "-s", SERIAL, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.replace("\r", "")


def ui(*a):
    r = subprocess.run([sys.executable, "-X", "utf8", "-I", UI, *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "ANDROID_SERIAL": SERIAL})
    return r.returncode, r.stdout


def spans(names):
    out = adb("logcat", "-d", "-s", "flutter:I")
    found = {}
    for n in names:
        found[n] = [int(m.group(1)) for m in re.finditer(r"span " + re.escape(n) + r" (\d+) ms", out)]
    return found


def stats(label, values):
    if not values:
        print(f"{label}: no value in the log")
        return
    print(f"{label}: n={len(values)} median {statistics.median(values):.0f} ms, worst {max(values)} ms, best {min(values)} ms; values {values}")


def artist(n):
    ui("tap", "Your Library")
    time.sleep(1.5)
    adb("logcat", "-c")
    for _ in range(n):
        code, _ = ui("tap", ARTIST)
        if code:
            raise SystemExit("could not open the artist page: " + ARTIST)
        time.sleep(2.5)
        adb("shell", "input", "keyevent", "4")
        time.sleep(1.5)
    r = spans(["open.artist.shell", "open.artist.full"])
    for k, v in r.items():
        stats(k, v)


def album_play(n):
    # The album page must already be open (a screen cannot be read by name while a song plays, so this does not look for it).
    # The screen cannot be read by name while a song plays (uiautomator never sees the moving progress bar as idle), so the rows are tapped by
    # position. SONGS = "x,y;x,y" in pixels of the album page; the default is the first two rows of the 1080x2220 rig phone.
    spots = [tuple(p.split(",")) for p in os.environ.get("SONGS", "540,1539;540,1676").split(";")]
    adb("logcat", "-c")
    for i in range(n):
        x, y = spots[i % len(spots)]
        ui("tapxy", x, y)
        time.sleep(4)
    r = spans(["play.tap->playing", "play.audible"])
    for k, v in r.items():
        stats(k, v)


what = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
{"artist": artist, "album-play": album_play}[what](n)
