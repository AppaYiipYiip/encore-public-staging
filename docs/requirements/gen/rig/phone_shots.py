"""Turns the raw pictures of the owner's phone into atlas-shots/<screen>--phone-<state>.webp (and its +gesture twin).

    python gen/rig/phone_shots.py <folder> [--build "162 (b575189)"]

The raw names are <screen>--<state>.png (with the buttons) and <screen>--<state>+gesture.png (swipe gestures).
The phone picture has no emulator border to crop: it is resized to 540 px wide (Lanczos) and saved as WEBP quality 75.
Each picture's entry is written to atlas-shots/dates.json: origin phone, the day of the raw file, and the build given.
ENCORE_SHOTS_DST points the output (and dates.json) elsewhere, for the temporary-folder test.
"""
import argparse
import datetime
import json
import os

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
DST = os.environ.get("ENCORE_SHOTS_DST", os.path.join(os.path.dirname(os.path.dirname(HERE)), "atlas-shots"))
DATES = os.path.join(DST, "dates.json")
BUILD = "162 (b575189)"


def load_dates():
    if not os.path.exists(DATES):
        return {}
    with open(DATES, encoding="utf-8") as f:
        return json.load(f)


def save_dates(dates):
    with open(DATES, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(dates.items())), f, indent=2, ensure_ascii=False)
        f.write("\n")


def convert(p, out):
    im = Image.open(p).convert("RGB")
    im = im.resize((540, round(im.height * 540 / im.width)), Image.LANCZOS)
    im.save(out, "WEBP", quality=75, method=6)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Keep the owner's phone pictures in the atlas, with their dates.")
    ap.add_argument("folder", help="the folder with the raw phone PNGs")
    ap.add_argument("--build", default=BUILD, help=f"the build the phone runs (default {BUILD})")
    args = ap.parse_args(argv)
    dates = load_dates()
    n = 0
    for name in sorted(os.listdir(args.folder)):
        if not name.endswith(".png"):
            continue
        screen, sep, state = name[:-4].partition("--")
        if not sep or not screen or not state:
            print("skipped (not <screen>--<state>.png):", name)
            continue
        p = os.path.join(args.folder, name)
        out_name = f"{screen}--phone-{state}.webp"
        convert(p, os.path.join(DST, out_name))
        day = datetime.date.fromtimestamp(os.path.getmtime(p)).isoformat()
        entry = {"taken": day, "taken_source": "taken: raw capture " + name, "build": args.build, "origin": "phone"}
        if dates.get(out_name, {}).get("redacted"):
            entry["redacted"] = True
        dates[out_name] = entry
        print("kept", out_name, "-", day, "from", name)
        n += 1
    if n:
        save_dates(dates)
    print(n, "phone pictures kept")
    return 0


if __name__ == "__main__":
    main()
