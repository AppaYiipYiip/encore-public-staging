"""Signs the rig phone in through the app's own form (S-03), never showing or printing the password.

  python -I signin.py [USER] [ADDRESS]      defaults: riley, 10.0.2.2:4533; the password is the rig's (C:/dev/encore-shots-rig/pw-current.txt)

Each field is found again in a fresh dump after the keyboard is closed (the form moves when a hint or an error line appears, and a tap
while the keyboard is up can land on the keyboard: on 10 Dec 2026 that typed the password into the name field). The password is typed
only after the dump says the password field has the focus.
"""
import os
import re
import subprocess
import sys
import time

ADB = r"C:\dev\android-sdk\platform-tools\adb.exe"
SERIAL = os.environ.get("ANDROID_SERIAL", "emulator-5554")
UI = "C:/Users/marwa/Desktop/better audio player/encore-live/tools/journeys/ui.py"
PW = "C:/dev/encore-shots-rig/pw-current.txt"  # the current one only; pw.txt lists every private string for the grep guard


def adb(*a):
    return subprocess.run([ADB, "-s", SERIAL, *a], capture_output=True, text=True, encoding="utf-8", errors="replace")


def fields():
    out = adb("exec-out", "uiautomator", "dump", "/dev/tty").stdout
    res = []
    for m in re.finditer(r'<node [^>]*class="android.widget.EditText"[^>]*>', out):
        n = m.group(0)
        b = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', n).groups()
        l, t, r, bt = map(int, b)
        res.append({"x": (l + r) // 2, "y": (t + bt) // 2, "password": 'password="true"' in n, "focused": 'focused="true"' in n})
    return res


def close_keyboard():
    if "mInputShown=true" in adb("shell", "dumpsys", "input_method").stdout:
        adb("shell", "input", "keyevent", "KEYCODE_BACK")
        time.sleep(1.0)


def main():
    user = sys.argv[1] if len(sys.argv) > 1 else "riley"
    address = sys.argv[2] if len(sys.argv) > 2 else "10.0.2.2:4533"
    env = dict(os.environ, ANDROID_SERIAL=SERIAL)
    for i, value in ((0, address), (1, user)):
        close_keyboard()
        f = fields()[i]
        adb("shell", "input", "tap", str(f["x"]), str(f["y"]))
        time.sleep(0.8)
        subprocess.run([sys.executable, "-I", UI, "type", value], env=env, capture_output=True)
        time.sleep(0.5)
    close_keyboard()
    pw = [f for f in fields() if f["password"]][0]
    adb("shell", "input", "tap", str(pw["x"]), str(pw["y"]))
    time.sleep(1.0)
    if not [f for f in fields() if f["password"] and f["focused"]]:
        print("the password field did not take the focus: nothing typed")
        return 1
    subprocess.run([sys.executable, "-I", UI, "typefile", PW], env=env, capture_output=True)
    time.sleep(0.5)
    close_keyboard()
    subprocess.run([sys.executable, "-I", UI, "tap", "Connect"], env=env, capture_output=True)
    print(f"Connect pressed for {user} at {address}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
