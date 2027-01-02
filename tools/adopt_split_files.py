#!/usr/bin/env python3
"""For a branch made before the shared files were split. Run it once, in the middle of `git merge origin/main`, when status.json, CHANGELOG.md or docs/08 conflict:

    python tools/adopt_split_files.py <short-name-for-the-changelog-file>

It takes what THIS branch changed (its status entries and its changelog lines), writes them as the new per-file form, takes main's CHANGELOG.md, and stages that.
docs/08-roadmap.md takes main's version unless this branch also changed its prose (then it says so and leaves it to you). Then finish the merge as usual.
Delete this script when no pull request from before the split is open.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from roadmap_plan import ANY_ID  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TABLE = re.compile(r"<!-- order:begin.*?<!-- order:end -->", re.S)


def git(*args: str, ok: bool = False) -> str | None:
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if r.returncode and not ok:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return None if r.returncode else r.stdout


def show(ref: str, path: str) -> str:
    return git("show", f"{ref}:{path}", ok=True) or ""


def known_items(*refs: str) -> set[str]:
    """The ids in items.json of the branch and of main that have the form of an id (a branch can write anything into its own items.json)."""
    return {k for ref in refs for k in json.loads(show(ref, "docs/roadmap/items.json") or "{}") if re.fullmatch(ANY_ID, k)}


def main(argv: list[str]) -> int:
    if len(argv) != 1 or not re.match(r"^[a-z0-9][a-z0-9-]*$", argv[0]):
        raise SystemExit(__doc__)
    if git("rev-parse", "-q", "--verify", "MERGE_HEAD", ok=True) is None:
        raise SystemExit("run this in the middle of `git merge origin/main`")
    base = git("merge-base", "HEAD", "MERGE_HEAD").strip()

    old = "docs/roadmap/status.json"
    before, mine = (json.loads(show(ref, old) or "{}") for ref in (base, "HEAD"))
    changed = {item: entry for item, entry in mine.items() if before.get(item) != entry}
    unknown = sorted(set(changed) - known_items("HEAD", "MERGE_HEAD"))
    if unknown:                                     # the key becomes a file name: refuse everything before anything is written
        raise SystemExit(f"{old} of this branch has keys that are not roadmap items, nothing was written: {unknown!r}")
    for item, entry in changed.items():
        f = ROOT / "docs/roadmap/status" / f"{item}.json"
        theirs = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
        if theirs.get("at", "") > entry.get("at", ""):
            print(f"{item}: main marked it later; main's entry kept")
            continue
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(entry, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        git("add", str(f))
        print(f"{item}: written to docs/roadmap/status/{item}.json")
    git("rm", "-q", "-f", "--ignore-unmatch", old)

    had = set(show(base, "CHANGELOG.md").splitlines())
    new = [l for l in show("HEAD", "CHANGELOG.md").splitlines() if l.startswith("* ") and l not in had]
    if new:
        f = ROOT / "changelog" / f"{date.today().isoformat()}-{argv[0]}.md"
        f.parent.mkdir(exist_ok=True)
        f.write_text("\n".join(new) + "\n", encoding="utf-8", newline="\n")
        git("add", str(f))
        print(f"{len(new)} changelog line(s): written to changelog/{f.name}")
    git("checkout", "MERGE_HEAD", "--", "CHANGELOG.md")

    road = "docs/08-roadmap.md"
    if TABLE.sub("", show(base, road)) == TABLE.sub("", show("HEAD", road)):
        git("checkout", "MERGE_HEAD", "--", road)
    else:
        print(f"{road}: this branch changed its prose; resolve it by hand (drop the generated table)")
    left = (git("diff", "--name-only", "--diff-filter=U") or "").split()
    print("still to resolve: " + ", ".join(left) if left else "nothing left in conflict; finish with git commit")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
