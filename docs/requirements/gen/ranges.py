"""Keeps the hard-coded requirement ranges and area counts of index.html in step with the pages (run by build.py)."""
import glob
import os
import re

REQ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
counts = {}
for f in glob.glob(os.path.join(REQ, "req-*.html")) + [os.path.join(REQ, "02-nfr.html")]:
    s = open(f, encoding="utf-8").read()
    for m in re.finditer(r'(?:<span class="id">|<tr id=")REQ-([A-Z]+)-(\d+)', s):
        counts[m.group(1)] = max(counts.get(m.group(1), 0), int(m.group(2)))
p = os.path.join(REQ, "index.html")
s = open(p, encoding="utf-8", newline="").read()
n = 0


def fix(m):
    global n
    area = m.group(1)
    if area in counts:
        n += 1
        return f"REQ-{area}-01 to {counts[area]:02d}"
    return m.group(0)


s2 = re.sub(r"REQ-([A-Z]+)-01 to \d+", fix, s)
open(p, "w", encoding="utf-8", newline="").write(s2)
print("ranges refreshed:", n)
