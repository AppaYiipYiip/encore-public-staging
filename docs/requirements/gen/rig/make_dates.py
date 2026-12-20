"""Writes atlas-shots/dates.json: for every picture, the day it was taken (or added), its build and its origin.

The day is the matching raw capture's modification date when there is one (the mappings in keep_shots.py), else the
picture's first commit date in git, recorded as "added". Run by hand after pictures are added or re-taken:

    cd docs/requirements && python gen/rig/make_dates.py
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REQ = os.path.dirname(os.path.dirname(HERE))
ROOT = os.path.dirname(os.path.dirname(REQ))
SHOTS = os.path.join(REQ, "atlas-shots")
sys.path.insert(0, HERE)
import keep_shots  # noqa: E402  (only its tables: the script does nothing when imported)


def raw_days():
    """atlas file name -> (day, raw file name), for the pictures whose raw capture still exists."""
    out = {}
    for src, dst, *_ in keep_shots.entries():
        p = keep_shots.RAW + src + ".png"
        if os.path.exists(p):
            out.setdefault(dst + ".webp", (keep_shots.raw_date(p), os.path.basename(p)))
    return out


def first_commit(name):
    """The day the picture was first committed, YYYY-MM-DD (None if it has no commit yet)."""
    rel = os.path.join("docs", "requirements", "atlas-shots", name).replace("\\", "/")
    r = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cs", "--", rel],
                       cwd=ROOT, capture_output=True, text=True, check=True)
    lines = [x for x in r.stdout.splitlines() if x.strip()]
    return lines[-1] if lines else None


def origin_of(name):
    state = name.split("--", 1)[1].rsplit(".", 1)[0]
    for origin in ("phone", "emu", "golden", "web"):
        if state.startswith(origin + "-"):
            return origin
    return None


def nav_of(name):
    """The navigation version a picture shows: a swipe-gesture twin, the two-button bar, or the three-button bar of a phone or emulator picture."""
    if "gesture" in name:
        return "gesture"
    if "2button" in name:
        return "two-button"
    return "three-button" if origin_of(name) in ("emu", "phone") else None


def main():
    raw = raw_days()
    dates = {}
    path = os.path.join(SHOTS, "dates.json")
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
    for name in sorted(os.listdir(SHOTS)):
        if not name.endswith((".webp", ".png")):
            continue
        origin = origin_of(name)
        if origin is None:
            continue
        if origin == "phone":
            # the phone converter (gen/rig/phone_shots.py) owns these: it knows the build and keeps the redaction flag
            entry = dict(old.get(name, {"taken": first_commit(name), "taken_source": "added: first commit",
                                        "build": None, "origin": origin}))
            entry["nav"] = nav_of(name)
            dates[name] = entry
            continue
        if name in raw:
            day, raw_name = raw[name]
            source = "taken: raw capture " + raw_name
        else:
            day = first_commit(name)
            source = "added: first commit"
        entry = {"taken": day, "taken_source": source,
                 "build": keep_shots.BUILD if origin == "emu" else None, "origin": origin, "nav": nav_of(name)}
        if old.get(name, {}).get("redacted"):
            entry["redacted"] = True
        dates[name] = entry
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(dict(sorted(dates.items())), f, indent=2, ensure_ascii=False)
        f.write("\n")
    print(len(dates), "pictures dated")


if __name__ == "__main__":
    main()
