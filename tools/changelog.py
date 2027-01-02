#!/usr/bin/env python3
"""The changelog entries since the last release: one file each in changelog/, so two pull requests never write at the same place.

A file is named YYYY-MM-DD-short-name.md and holds its line(s), each starting with `* `.

Usage:  python -I tools/changelog.py            print them, newest first
        python -I tools/changelog.py --check    fail on a badly made entry, or a line added to CHANGELOG.md's head by habit (CI)
        python -I tools/changelog.py --fold     at a release: move them into CHANGELOG.md, then commit
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*\.md$")
MARK = "<!-- new entries are files in changelog/"


def entries(root: Path) -> list[Path]:
    return sorted((f for f in (root / "changelog").glob("*") if f.is_file()), key=lambda f: f.name, reverse=True)


def text(root: Path) -> str:
    return "\n".join(f.read_text(encoding="utf-8-sig").strip() for f in entries(root))


def problems(root: Path) -> list[str]:
    out = []
    for f in entries(root):
        if not NAME.match(f.name):
            out.append(f"changelog/{f.name}: name it YYYY-MM-DD-short-name.md (lower case, dashes)")
        elif not f.read_text(encoding="utf-8-sig").lstrip().startswith("* "):
            out.append(f"changelog/{f.name}: an entry starts with `* `")
    log = (root / "CHANGELOG.md").read_text(encoding="utf-8")
    head, mark, _ = log.partition(MARK)
    if not mark:
        out.append("CHANGELOG.md: the line that starts `" + MARK + "` is missing")
    elif any(l.startswith("* ") for l in head.splitlines()):
        out.append("CHANGELOG.md: a new entry goes in its own file in changelog/, not here")
    return out


def fold(root: Path) -> int:
    path = root / "CHANGELOG.md"
    lines = path.read_text(encoding="utf-8").split("\n")
    at = next(i for i, l in enumerate(lines) if l.startswith(MARK))
    found = entries(root)
    if found:
        lines[at + 1:at + 1] = ["", text(root)]
        path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
        for f in found:
            f.unlink()
    return len(found)


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if "--check" in argv:
        bad = problems(ROOT)
        print("\n".join(bad) or f"changelog: {len(entries(ROOT))} entries, all well made")
        return 1 if bad else 0
    if "--fold" in argv:
        print(f"moved {fold(ROOT)} entries into CHANGELOG.md")
        return 0
    print(text(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
