#!/usr/bin/env python3
"""The split of the shared files, rebuilt from main and compared with it, for as long as the pull request that splits them is open (main keeps moving under it).

Usage:  python -I tools/split_from_main.py [--ref origin/main]           rebuild docs/roadmap/status/ and CHANGELOG.md from the ref, then compare
        python -I tools/split_from_main.py --check [--ref origin/main]   compare only: exit 1 on any difference

Run `git fetch origin` first. In a conflicted `git merge origin/main`: rebuild, `git rm docs/roadmap/status.json`, `git add docs/roadmap/status CHANGELOG.md`.
The comparison: every status entry of the ref equals its file, there is no other file; every line of the ref's CHANGELOG.md is in CHANGELOG.md or changelog/ (as often
as there), and CHANGELOG.md has no other line than the two the split adds. Delete this script once the split is on main.
"""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INTRO = ("**A new change is a new file in [`changelog/`](changelog/), not a line here** (every pull request writing at the same place conflicted). "
         "`python tools/changelog.py` prints them newest first; they move below at a release.")
MARK = "<!-- new entries are files in changelog/ ; the list below is from before that, or folded in at a release -->"
#: (the line of main's file after which the split adds its own line)
ADDED = (("User-visible changes, newest first.", INTRO), ("Everything below is built and tested", MARK))


def show(ref: str, path: str) -> str:
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"{ref} has no {path}: {r.stderr.strip()} (after the split is on main there is nothing to compare; delete this script)")
    return r.stdout


def rebuild(ref: str) -> None:
    status = json.loads(show(ref, "docs/roadmap/status.json"))
    d = ROOT / "docs/roadmap/status"
    d.mkdir(parents=True, exist_ok=True)
    for f in d.glob("*.json"):
        if f.stem not in status:
            f.unlink()
    for item, entry in status.items():
        if Path(item).name != item:
            raise SystemExit(f"not an item id: {item!r}")
        (d / f"{item}.json").write_text(json.dumps(entry, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    out = []
    todo = list(ADDED)
    for line in show(ref, "CHANGELOG.md").split("\n"):
        out.append(line)
        if todo and line.startswith(todo[0][0]):
            out += ["", todo.pop(0)[1]]
    if todo:
        raise SystemExit(f"CHANGELOG.md of {ref} no longer has the line that starts {todo[0][0]!r}")
    (ROOT / "CHANGELOG.md").write_text("\n".join(out), encoding="utf-8", newline="\n")


def differences(ref: str) -> list[str]:
    out = []
    status = json.loads(show(ref, "docs/roadmap/status.json"))
    files = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in (ROOT / "docs/roadmap/status").glob("*.json")}
    for item in sorted(set(status) | set(files)):
        if status.get(item) != files.get(item):
            out.append(f"status {item}: " + ("only in " + ref if item not in files else "not in " + ref if item not in status else "differs"))
    main = Counter(l for l in show(ref, "CHANGELOG.md").split("\n") if l.strip())
    log = Counter(l for l in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").split("\n") if l.strip())
    entries = Counter(l for f in (ROOT / "changelog").glob("*.md") for l in f.read_text(encoding="utf-8").split("\n") if l.strip())
    out += [f"changelog line of {ref} is missing: {l[:100]}" for l in (main - log - entries)]
    out += [f"CHANGELOG.md has a line {ref} has not: {l[:100]}" for l in (log - main - Counter([INTRO, MARK]))]
    return out


def main(argv: list[str]) -> int:
    ref = argv[argv.index("--ref") + 1] if "--ref" in argv else "origin/main"
    if "--check" not in argv:
        rebuild(ref)
    bad = differences(ref)
    sys.stdout.reconfigure(encoding="utf-8")
    n = len(json.loads(show(ref, "docs/roadmap/status.json")))
    lines = sum(1 for l in show(ref, "CHANGELOG.md").split("\n") if l.strip())
    sha = subprocess.run(["git", "rev-parse", "--short", ref], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    print("\n".join(bad) if bad else f"same as {ref} ({sha}): {n} status entries and {lines} changelog lines, nothing lost, nothing changed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
