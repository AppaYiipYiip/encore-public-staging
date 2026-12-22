#!/usr/bin/env python3
"""Check the countable list of faults (docs/roadmap/progress/bugs.json).

The file is read by the roadmap page, so its shape is a contract: one object per
fault, merged duplicates under one id, and an honest status. This tool checks the
shape, the allowed words, that every id is unique, and that a fault said to be
fixed or walked names where (a pull request, or a commit in its note).

Standard library only. Run from the repository root:

    python -I tools/check_bugs.py [--path FILE] [--quiet]

Exit code 0 when the file is valid, 1 with one line per problem otherwise.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parents[1] / "docs" / "roadmap" / "progress" / "bugs.json"
FIELDS = {"id", "title", "severity", "status", "pr", "source", "note"}
SEVERITIES = ("high", "medium", "low")
STATUSES = ("open", "fixed", "walked", "dropped")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
COMMIT = re.compile(r"(?<![\w-])[0-9a-f]{7,40}(?![\w-])")
PR_REF = re.compile(r"#\d+")
MAX_TITLE = 100


def check(data: object) -> list[str]:
    problems: list[str] = []
    if not isinstance(data, dict):
        return ["the file must hold one object with 'updated' and 'bugs'"]
    extra = set(data) - {"updated", "bugs"}
    if extra:
        problems.append(f"unknown top-level keys: {', '.join(sorted(extra))}")
    updated = data.get("updated")
    if not isinstance(updated, str) or not DATE.match(updated):
        problems.append("'updated' must be a date written YYYY-MM-DD")
    bugs = data.get("bugs")
    if not isinstance(bugs, list):
        return problems + ["'bugs' must be a list"]

    ids: set[str] = set()
    for index, bug in enumerate(bugs):
        where = f"bugs[{index}]"
        if not isinstance(bug, dict):
            problems.append(f"{where}: must be an object")
            continue
        missing = FIELDS - set(bug)
        unknown = set(bug) - FIELDS
        if missing:
            problems.append(f"{where}: missing {', '.join(sorted(missing))}")
        if unknown:
            problems.append(f"{where}: unknown fields {', '.join(sorted(unknown))}")

        bug_id = bug.get("id")
        if not isinstance(bug_id, str) or not bug_id.strip():
            problems.append(f"{where}: 'id' must be a non-empty string")
        elif bug_id in ids:
            problems.append(f"{where}: id {bug_id!r} is used twice")
        else:
            ids.add(bug_id)
            where = bug_id

        title = bug.get("title")
        if not isinstance(title, str) or not title.strip():
            problems.append(f"{where}: 'title' must be a non-empty string")
        elif len(title) > MAX_TITLE:
            problems.append(f"{where}: title is {len(title)} characters, the most is {MAX_TITLE}")

        if bug.get("severity") not in SEVERITIES:
            problems.append(f"{where}: severity must be one of {', '.join(SEVERITIES)}")
        status = bug.get("status")
        if status not in STATUSES:
            problems.append(f"{where}: status must be one of {', '.join(STATUSES)}")

        pr = bug.get("pr")
        if pr is not None and (not isinstance(pr, int) or isinstance(pr, bool) or pr <= 0):
            problems.append(f"{where}: 'pr' must be a positive number or null")

        for field in ("source", "note"):
            value = bug.get(field)
            if not isinstance(value, str) or not value.strip():
                problems.append(f"{where}: {field!r} must be a non-empty string")

        note = bug.get("note") if isinstance(bug.get("note"), str) else ""
        if status in ("fixed", "walked") and not (isinstance(pr, int) or COMMIT.search(note) or PR_REF.search(note)):
            problems.append(f"{where}: {status} needs a pr or a commit (or #pr) in its note")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--path", type=Path, default=DEFAULT_PATH, help="the file to check")
    parser.add_argument("--quiet", action="store_true", help="print only the problems")
    args = parser.parse_args(argv)

    try:
        data = json.loads(args.path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        print(f"{args.path}: not found", file=sys.stderr)
        return 1
    except json.JSONDecodeError as error:
        print(f"{args.path}: not JSON: {error}", file=sys.stderr)
        return 1

    problems = check(data)
    bugs = data.get("bugs", []) if isinstance(data, dict) else []
    if not args.quiet and isinstance(bugs, list):
        by_status = Counter(bug.get("status") for bug in bugs if isinstance(bug, dict))
        by_severity = Counter(bug.get("severity") for bug in bugs if isinstance(bug, dict))
        fixed = by_status.get("fixed", 0) + by_status.get("walked", 0)
        share = f" ({fixed * 100 // len(bugs)}%)" if bugs else ""
        print(f"{len(bugs)} faults: " + ", ".join(f"{by_status.get(s, 0)} {s}" for s in STATUSES) + f"; fixed or walked: {fixed}{share}")
        print("by severity: " + ", ".join(f"{by_severity.get(s, 0)} {s}" for s in SEVERITIES))

    for problem in problems:
        print(problem, file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
