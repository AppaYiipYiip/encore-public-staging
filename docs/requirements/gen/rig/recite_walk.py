"""Re-point every cite() of the technical-design pages into the walk findings file to the line that now starts with its finding id.

Run it after the walker adds findings (they shift the lines), then build.py. Prints what moved."""
import glob, os, re
G = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + "/"
WF = G + "rig/measurements/2026-12-10-walk-findings.txt"
lines = open(WF, encoding="utf-8").read().split("\n")
where = {}
for n, l in enumerate(lines, 1):
    m = re.match(r"([FUR]-\d+)\s", l)
    if m and m.group(1) not in where:
        where[m.group(1)] = n
pat = re.compile(r'(cite\((?:"docs/requirements/gen/rig/measurements/2026-12-10-walk-findings\.txt"|F),\s*)(\d+)(,\s*"([FUR]-\d+)")')
for f in sorted(glob.glob(G + "td_*.py")):
    s = open(f, encoding="utf-8", newline="").read()
    if "walk-findings" not in s:
        continue
    has_F = 'F = "docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt"' in s
    out = []
    def fix(m):
        if m.group(1).rstrip().endswith("F,") and not has_F:
            return m.group(0)
        fid = m.group(4)
        new = where[fid]
        if int(m.group(2)) != new:
            out.append(f"{fid} {m.group(2)}->{new}")
        return m.group(1) + str(new) + m.group(3)
    s2 = pat.sub(fix, s)
    if s2 != s:
        open(f, "w", encoding="utf-8", newline="").write(s2)
    print(os.path.basename(f), out)
