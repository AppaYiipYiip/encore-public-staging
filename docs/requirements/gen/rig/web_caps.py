"""Design captures of the Host's web pages (W-xx) at four window widths, with the PC's Chrome/Edge driven over DevTools (tests.devtools, as the
other web_*.py scripts; Playwright's own browser is not installed on this PC), walker 10 Dec 2026.

  python -P web_caps.py SCREEN STATE URL "how reached" [--signin] [--note "..."] [--widths 360,600,840,1440] [--js "code run before the shot"]

For each width: design-captures/SCREEN/STATE-<w>.png (the whole page, CSS px = 1 px, device scale 1), STATE-<w>.html (the page's DOM after
it settled: the web's equivalent of the phone's uiautomator dump) and one sidecar STATE.json for all widths; adds the entries to index.json.
--signin signs in at /encore/admin first as the rig's riley (password from pw-current.txt, typed by the script, never printed).
"""
import argparse
import datetime
import json
import os
import sys

import base64

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "server", "encore_server")))
from tests.devtools import Browser, find_browser  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CAPS = os.path.normpath(os.path.join(HERE, "..", "..", "design-captures"))
INDEX = os.path.join(CAPS, "index.json")
BASE = "http://127.0.0.1:4533"


def fill(b, element_id, value):
    b.js(f"(()=>{{const e=document.getElementById({json.dumps(element_id)});e.focus();e.value={json.dumps(value)};e.dispatchEvent(new Event('input',{{bubbles:true}}));}})()")


def sign_in(b):
    pw = open("C:/dev/encore-shots-rig/pw-current.txt", encoding="utf-8").read().strip()
    b.go(BASE + "/encore/admin")
    b.pump(1.0)
    fill(b, "user", "riley")
    fill(b, "password", pw)
    b.js("document.querySelector('button[type=submit]').click()")
    b.pump(2.5)


def full_shot(b, path, width):
    height = int(b.js("Math.max(document.documentElement.scrollHeight, document.body ? document.body.scrollHeight : 0, 600)") or 800)
    height = min(height, 12000)
    b.call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=width < 600)
    b.pump(0.6)
    data = b.call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                  clip={"x": 0, "y": 0, "width": width, "height": height, "scale": 1})["data"]
    open(path, "wb").write(base64.b64decode(data))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("screen"); p.add_argument("state"); p.add_argument("url"); p.add_argument("how")
    p.add_argument("--signin", action="store_true"); p.add_argument("--note", default="")
    p.add_argument("--widths", default="360,600,840,1440"); p.add_argument("--js", default="")
    p.add_argument("--wait", type=int, default=1500)
    a = p.parse_args()
    widths = [int(w) for w in a.widths.split(",")]
    folder = os.path.join(CAPS, a.screen)
    os.makedirs(folder, exist_ok=True)
    now = datetime.datetime.now().astimezone()
    files, titles = [], {}
    with Browser(find_browser(), size=(1440, 900)) as b:
        if a.signin:
            sign_in(b)
        url = a.url if a.url.startswith("http") else BASE + a.url
        for w in widths:
            b.call("Emulation.setDeviceMetricsOverride", width=w, height=800 if w < 840 else 900, deviceScaleFactor=1, mobile=w < 600)
            b.go(url)
            b.pump(a.wait / 1000)
            if a.js:
                b.js(a.js)
                b.pump(0.8)
            base = os.path.join(folder, f"{a.state}-{w}")
            full_shot(b, base + ".png", w)
            open(base + ".html", "w", encoding="utf-8", newline="\n").write(b.js("document.documentElement.outerHTML") or "")
            b.call("Emulation.clearDeviceMetricsOverride")
            files += [f"{a.screen}/{a.state}-{w}.png", f"{a.screen}/{a.state}-{w}.html"]
            titles[w] = b.js("document.title")
    side = {"line": f"Chrome/Edge over DevTools at window widths {', '.join(map(str, widths))} CSS px, device scale 1, full-page shots; "
                    f"the rig's Encore server (127.0.0.1:4533, the walker's worktree code); {now:%Y-%m-%d}",
            "screen": a.screen, "state": a.state, "url": a.url.split("?")[0] if "/join/" in a.url else a.url,
            "signed_in_as": "riley (owner)" if a.signin else "nobody", "titles": titles,
            "how_reached": a.how, "note": a.note, "taken": now.isoformat(timespec="seconds")}
    json.dump(side, open(os.path.join(folder, f"{a.state}.json"), "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    files.append(f"{a.screen}/{a.state}.json")
    idx = json.load(open(INDEX, encoding="utf-8"))
    entry = {"screen": a.screen, "state": a.state, "files": files, "how_reached": a.how, "date": f"{now:%Y-%m-%d}", "xml": "web: .html DOM per width"}
    if a.note:
        entry["note"] = a.note
    idx["captures"] = [e for e in idx["captures"] if not (e["screen"] == a.screen and e["state"] == a.state)] + [entry]
    idx["captures"].sort(key=lambda e: (e["screen"], e["state"]))
    json.dump(idx, open(INDEX, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print(f"captured {a.screen}/{a.state} at {widths}: {titles}")


if __name__ == "__main__":
    sys.exit(main())
