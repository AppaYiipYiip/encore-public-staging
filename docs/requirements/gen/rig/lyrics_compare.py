"""python -I lyrics_compare.py DIR : compares the control (A-*) and treatment (B-*) dumps of lyrics_control.sh, element by element.

Labels are matched with digits and times removed (a playing song changes them); a difference is a tappable element whose centre or size
moved by more than 2 px, or that exists in only one run.
"""
import os
import re
import sys

d = sys.argv[1]


def load(p):
    out = {}
    for line in open(p, encoding="utf-8", errors="replace"):
        m = re.match(r"\s*(\*?)\s*\(\s*(\d+),\s*(\d+)\)\s+(\d+)x(\d+)\s*(.*)", line)
        if not m or not m.group(1):
            continue
        _, x, y, w, h, lab = m.groups()
        key = re.sub(r"[\d:%]+", "#", lab.strip())[:50]
        out.setdefault(key, []).append((int(x), int(y), int(w), int(h)))
    return out


total = 0
for screen in ["home", "nowplaying-top", "nowplaying-bottom", "library"]:
    a, b = load(os.path.join(d, f"A-{screen}.txt")), load(os.path.join(d, f"B-{screen}.txt"))
    moved, only_a, only_b = [], [], []
    for k in sorted(set(a) | set(b)):
        if k not in a:
            only_b.append(k)
            continue
        if k not in b:
            only_a.append(k)
            continue
        for p, q in zip(a[k], b[k]):
            if max(abs(p[i] - q[i]) for i in range(4)) > 2:
                moved.append((k, p, q))
    print(f"{screen}: A {sum(len(v) for v in a.values())} tappable, B {sum(len(v) for v in b.values())}; "
          f"moved {len(moved)}, only in A {len(only_a)}, only in B {len(only_b)}")
    for k, p, q in moved:
        print("   moved:", k, p, "->", q)
    for k in only_a:
        print("   only in A:", k)
    for k in only_b:
        print("   only in B:", k)
    total += len(moved)
print("total moved:", total)
