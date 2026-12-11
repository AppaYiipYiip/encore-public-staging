"""Removes one design capture (its .png, .xml, .json and its index entry), or renames it: a capture taken under the wrong name.

  python -I drop_capture.py SCREEN STATE                     remove
  python -I drop_capture.py SCREEN STATE NEWSCREEN NEWSTATE  rename (the sidecar and the index entry follow)
"""
import json
import os
import sys

CAPS = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "design-captures"))
INDEX = os.path.join(CAPS, "index.json")
screen, state = sys.argv[1], sys.argv[2]
new = sys.argv[3:5]
idx = json.load(open(INDEX, encoding="utf-8"))
old = [e for e in idx["captures"] if e["screen"] == screen and e["state"] == state]
idx["captures"] = [e for e in idx["captures"] if not (e["screen"] == screen and e["state"] == state)]
for ext in ("png", "xml", "json"):
    src = os.path.join(CAPS, screen, f"{state}.{ext}")
    if not os.path.exists(src):
        continue
    if new:
        os.makedirs(os.path.join(CAPS, new[0]), exist_ok=True)
        dst = os.path.join(CAPS, new[0], f"{new[1]}.{ext}")
        os.replace(src, dst)
        if ext == "json":
            side = json.load(open(dst, encoding="utf-8"))
            side["screen"], side["state"] = new
            json.dump(side, open(dst, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    else:
        os.remove(src)
if new and old:
    e = old[0]
    e["screen"], e["state"] = new
    e["files"] = [f"{new[0]}/{new[1]}.{f.rsplit('.', 1)[1]}" for f in e["files"]]
    idx["captures"].append(e)
    idx["captures"].sort(key=lambda e: (e["screen"], e["state"]))
if os.path.isdir(os.path.join(CAPS, screen)) and not os.listdir(os.path.join(CAPS, screen)):
    os.rmdir(os.path.join(CAPS, screen))
json.dump(idx, open(INDEX, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
print("renamed" if new else "removed", screen, state, "->", new or "")
