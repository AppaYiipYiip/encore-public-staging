"""Cold, hot and back-out starts of the app with `am start -W` (M-3), repeated, with the phone's own words for the kind of start.

    ANDROID_SERIAL=emulator-5554 python -I start_times.py LABEL [REPEATS] [offline]

For each kind it prints the median and the worst of TotalTime (the time to the first frame, which Android calls TTID: it is NOT the time to a
Home with its content: Android's own page says so) and of WaitTime, and the LaunchState that the phone printed (COLD, WARM or HOT), so a run
that was not the kind it was meant to be shows. With `offline` the phone is put in airplane mode first (REQ-NFR-02 asks for no network) and
put back afterwards. An emulator on a PC is not a phone: say which emulator, which GPU mode and which build next to every number.
"""
import os
import re
import statistics
import subprocess
import sys
import time

ADB = r"C:\dev\android-sdk\platform-tools\adb.exe"
SERIAL = os.environ.get("ANDROID_SERIAL", "emulator-5554")
ACT = "app.encore.player/app.encore.player.MainActivity"
PKG = "app.encore.player"


def adb(*a):
    r = subprocess.run([ADB, "-s", SERIAL, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.stdout.replace("\r", "")


def start():
    out = adb("shell", "am", "start", "-W", "-n", ACT)
    g = lambda k: (re.search(k + r":\s*(\w+)", out) or [None, None])[1]
    return g("LaunchState"), int(g("TotalTime") or -1), int(g("WaitTime") or -1)


def home_settled():
    time.sleep(6)  # the app is up and has drawn Home before the next press


def run(kind, n):
    rows = []
    for _ in range(n):
        if kind == "cold":
            adb("shell", "am", "force-stop", PKG)
            time.sleep(2.5)
        elif kind == "hot":
            adb("shell", "input", "keyevent", "KEYCODE_HOME")
            time.sleep(2.5)
        elif kind == "back-out":
            adb("shell", "input", "keyevent", "KEYCODE_BACK")
            time.sleep(0.8)
            adb("shell", "input", "keyevent", "KEYCODE_BACK")
            time.sleep(2.5)
        rows.append(start())
        home_settled() if kind == "cold" else time.sleep(2)
    return rows


def show(kind, rows):
    tot = [r[1] for r in rows]
    wait = [r[2] for r in rows]
    print(f"| {kind} | {len(rows)} | {statistics.median(tot):.0f} / {max(tot)} / {min(tot)} | {statistics.median(wait):.0f} / {max(wait)} | "
          f"{','.join(sorted({r[0] or '?' for r in rows}))} |")
    sys.stdout.flush()


label = sys.argv[1]
n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
offline = "offline" in sys.argv[3:]
if offline:
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable")
    time.sleep(6)
print(f"{label} ({'airplane mode' if offline else 'network on'}), {n} repeats; TotalTime ms median / worst / best, WaitTime ms median / worst")
print("| kind | n | TotalTime (first frame) | WaitTime | LaunchState the phone printed |")
print("|---|---|---|---|---|")
try:
    start()  # one throw-away start so the first run is not the one after an install or a long idle
    home_settled()
    show("cold (force-stop first)", run("cold", n))
    show("hot (Home key, then start)", run("hot", n))
    show("back out (Back twice, then start)", run("back-out", n))
finally:
    if offline:
        adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
