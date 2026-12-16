"""One design capture of the rig phone: picture, full uiautomator dump, sidecar and an index line (walker, 10 Dec 2026).

  python -I capture.py SCREEN STATE "how it was reached" [--note "..."] [--no-xml] [--xml-from OTHER_STATE] [--account riley]

Writes docs/requirements/design-captures/SCREEN/STATE.png (downscaled so that 1 px = 1 dp: 1080 px / 2.75 = 393 px on the
Android 10 rig emulator, NOT 360: see the sidecar), STATE.xml (the whole `uiautomator dump`, bounds left in device px) and
STATE.json (device, density, bar mode, build, date, how reached), and adds or replaces the entry in design-captures/index.json.

A dump can fail while a song plays (uiautomator waits for the screen to be idle): one try with a time limit, then the
picture is kept and the sidecar says so (--xml-from names the state of the same screen whose dump stands in).
Needs: the emulator on emulator-5554, Pillow (the PC's Python 3.13 has it). Never run it while a password is on screen.
"""
import argparse
import datetime
import io
import json
import os
import re
import subprocess
import sys

from PIL import Image

ADB = r"C:\dev\android-sdk\platform-tools\adb.exe"
SERIAL = os.environ.get("ANDROID_SERIAL", "emulator-5554")
HERE = os.path.dirname(os.path.abspath(__file__))
CAPS = os.path.normpath(os.path.join(HERE, "..", "..", "design-captures"))
INDEX = os.path.join(CAPS, "index.json")

DEVICE = {
    "avd": "encore_nb_a10",
    "android": "10 (API 29, x86_64, Google APIs image)",
    "profile": "Pixel 3a",
    "screen_px": [1080, 2220],
    "density_dpi": 440,
    "px_per_dp": 2.75,
    "screen_dp": [392.7, 807.3],
    "nav_bar": "three-button (back, home, recents)",
    "nav_bar_top_px": 2088,
    "status_bar_px": 66,
    "gpu": "swiftshader_indirect",
}
DEVICE_API36 = {
    "avd": "encore_api36", "android": "16 (API 36, x86_64)", "profile": "Pixel-class default AVD",
    "screen_px": [1080, 2400], "density_dpi": 420, "px_per_dp": 2.625, "screen_dp": [411.4, 914.3],
    "nav_bar": "gesture (a handle, no buttons)", "nav_bar_top_px": None, "status_bar_px": None, "gpu": "swiftshader_indirect",
}
if os.environ.get("RIG_DEVICE") == "api36":  # only to settle a question (the reference device is encore_nb_a10)
    DEVICE = DEVICE_API36

APP = {"build": 183, "commit": "ef59b21f", "apk": "releases-archive/walk-183-ef59b21f/encore-183-ef59b21f-x64-walk-only.apk",
       "package": "app.encore.player"}
SERVER = {"what": "the rig's Encore server (native, port 4533, reached as 10.0.2.2:4533) on Navidrome 0.64.2 (Docker shots-nd)",
          "name": "Maple Street", "youtube": "off", "catalogue": "off", "music": "made-up tone songs (make_music.py)"}
if os.environ.get("RIG_SERVER") == "vm109":  # from 16 Dec 2026 the rig's server is VM 109 (the owner's order), not the PC's native server
    SERVER = {"what": "the rig's Encore server on Proxmox VM 109 'encore-walk' (Docker, image built from main 935cef1a, reached over the LAN) with Navidrome 0.64.2 (Docker, same VM)",
              "name": "Maple Street", "youtube": "off", "catalogue": "off", "music": "the same made-up tone songs (make_music.py), 23 of them scanned",
              "differs_from_pc_rig": "a fresh library state (no playlists, likes or history until made); riley and sara re-made; server 935cef1a instead of the walker's worktree code; real LAN address instead of 10.0.2.2"}


def adb(*a, timeout=30):
    return subprocess.run([ADB, "-s", SERIAL, *a], capture_output=True, timeout=timeout)


def picture():
    raw = adb("exec-out", "screencap", "-p").stdout
    im = Image.open(io.BytesIO(raw)).convert("RGB")
    w, h = im.size
    dp_w = round(w / DEVICE["px_per_dp"])
    dp_h = round(h / DEVICE["px_per_dp"])
    return im.resize((dp_w, dp_h), Image.LANCZOS), (w, h)


def dump_xml():
    try:
        out = adb("exec-out", "uiautomator", "dump", "/dev/tty", timeout=25).stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return None, "the dump timed out (25 s): the screen never became idle"
    i, j = out.find("<?xml"), out.rfind("</hierarchy>")
    if i < 0 or j < 0:
        return None, "the dump failed: " + out.strip()[:160]
    xml = out[i:j + len("</hierarchy>")]
    # One node per line, so a diff of two states reads; the attributes and bounds are untouched.
    xml = re.sub(r"(<node |</node>)", r"\n\1", xml)
    return xml + "\n", None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("screen")
    p.add_argument("state")
    p.add_argument("how")
    p.add_argument("--note", default="")
    p.add_argument("--no-xml", action="store_true")
    p.add_argument("--xml-from", default="")
    p.add_argument("--account", default="riley (owner)")
    a = p.parse_args()
    folder = os.path.join(CAPS, a.screen)
    os.makedirs(folder, exist_ok=True)
    base = os.path.join(folder, a.state)

    im, full = picture()
    im.save(base + ".png", optimize=True)
    xml_status = "skipped"
    if not a.no_xml:
        xml, err = dump_xml()
        if xml:
            open(base + ".xml", "w", encoding="utf-8", newline="\n").write(xml)
            xml_status = "ok"
        else:
            xml_status = err
    if xml_status != "ok" and a.xml_from:
        xml_status += f"; the dump of the same screen in state '{a.xml_from}' stands in ({a.screen}/{a.xml_from}.xml)"

    now = datetime.datetime.now().astimezone()
    side = {
        "line": f"{DEVICE['avd']} ({DEVICE['profile']}, Android {DEVICE['android'].split(' ')[0]}), {DEVICE['screen_px'][0]}x{DEVICE['screen_px'][1]} px at "
                f"{DEVICE['density_dpi']} dpi = {DEVICE['px_per_dp']} px per dp ({DEVICE['screen_dp'][0]} x {DEVICE['screen_dp'][1]} dp), "
                f"{DEVICE['nav_bar']}, Encore build 183 ({APP['commit']}), {now:%Y-%m-%d}",
        "screen": a.screen, "state": a.state,
        "device": DEVICE, "app": APP, "server": SERVER, "account": a.account,
        "png": {"size_px": list(im.size), "scale": "1 px = 1 dp (downscaled from the device's %dx%d px by %s, Lanczos)" % (*full, DEVICE["px_per_dp"])},
        "xml": {"status": xml_status, "bounds": f"device px (divide by {DEVICE['px_per_dp']} for dp)"},
        "how_reached": a.how, "note": a.note, "taken": now.isoformat(timespec="seconds"),
    }
    json.dump(side, open(base + ".json", "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)

    idx = json.load(open(INDEX, encoding="utf-8")) if os.path.exists(INDEX) else {"about": "", "captures": [], "unreachable": []}
    idx["about"] = ("Design captures of the built app and the Host's web pages (walker, 10 Dec 2026). Phone pictures are 1 px = 1 dp "
                    "(393 px wide on the 440-dpi rig emulator); the .xml is the whole uiautomator dump with bounds in device px; "
                    "the .json sidecar says device, density, bar mode, build and date. 'unreachable' lists states the rig cannot give, with why.")
    files = [f"{a.screen}/{a.state}.png", f"{a.screen}/{a.state}.json"] + ([f"{a.screen}/{a.state}.xml"] if xml_status == "ok" else [])
    entry = {"screen": a.screen, "state": a.state, "files": files, "how_reached": a.how, "date": f"{now:%Y-%m-%d}",
             "xml": "ok" if xml_status == "ok" else xml_status}
    if a.note:
        entry["note"] = a.note
    idx["captures"] = [e for e in idx["captures"] if not (e["screen"] == a.screen and e["state"] == a.state)] + [entry]
    idx["captures"].sort(key=lambda e: (e["screen"], e["state"]))
    json.dump(idx, open(INDEX, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(f"captured {a.screen}/{a.state}: png {im.size[0]}x{im.size[1]}, xml {xml_status[:60]}")


if __name__ == "__main__":
    sys.exit(main())
