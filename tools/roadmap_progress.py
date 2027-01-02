#!/usr/bin/env python3
"""The plain-words numbers at the top of the roadmap board, all computed, none typed by hand:

* the finished line: how many roadmap items were finished at the end of each of the last six weeks,
  read from the git history of docs/roadmap/status/ (flat where it was flat, never smoothed);
* the pages counts: from docs/roadmap/pages.json (one row per page, its stage and date; the counts are
  cumulative, so a built page also counts as drawn; no choice is recorded anywhere, so none is counted; on-phone
  is "not recorded yet" (None), never 0, until a page records it);
* the fault fixes of the last seven days: the faults of docs/roadmap/progress/bugs.json whose fix (the PR,
  or the commit in its note) merged in that time;
* what changed since yesterday: the states of docs/roadmap/status/ a day ago against now, one
  ordinary sentence per item that really changed (a rewrite of only its proof or date is not news).

A shallow clone (or no git at all) has no history: every part then says so in a short state instead of
guessing, and the board still opens. Standard library only.
"""
from __future__ import annotations

import json
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import roadmap_launch as launch

WEEKS = 6
MAX_CHANGED = 5     # a busy day must not bury the page
STAGES = ("drawn", "chosen", "built", "tried", "on-phone")     # from first to farthest; counts are cumulative
STATUS = "docs/roadmap/status"                   # one <ID>.json per item
OLD_STATUS = "docs/roadmap/status.json"          # the one file it was before; still read from the history
ITEMS = "docs/roadmap/items.json"
BUGS = "docs/roadmap/progress/bugs.json"
PAGES = "docs/roadmap/pages.json"


# ------------------------------------------------------------------------------------------------------------------ git
def _git(root: Path, args: list[str], runner=subprocess.run) -> str | None:
    """What git printed, or None when git cannot answer (no git, not a repository, a timeout)."""
    try:
        r = runner(["git", "-C", str(root), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                   timeout=30, creationflags=launch.NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout if r.returncode == 0 else None


def _commits(root: Path, runner) -> list[tuple[str, int]] | None:
    """The commits that touched the status files, newest first, as (sha, unix time); None when git cannot answer."""
    out = _git(root, ["log", "--format=%H %ct", "--", STATUS, OLD_STATUS], runner)
    if out is None:
        return None
    commits = []
    for line in out.splitlines():
        sha, _, ts = line.partition(" ")
        if sha and ts.isdigit():
            commits.append((sha, int(ts)))
    return commits


def _shallow(root: Path, runner) -> bool:
    return (_git(root, ["rev-parse", "--is-shallow-repository"], runner) or "").strip() == "true"


def _joined(texts: dict[str, str]) -> str:
    """The per-item files as the one object the rest of this module reads."""
    return json.dumps({k: _json(v.lstrip("\ufeff")) for k, v in texts.items()})


def _at(root: Path, commits: list[tuple[str, int]], when: datetime, runner) -> str | None:
    """The states as they were at `when`: the newest commit at or before it, read from git; None when no commit is that old."""
    for sha, ts in commits:                       # newest first
        if ts > when.timestamp():
            continue
        old = _git(root, ["show", f"{sha}:{OLD_STATUS}"], runner)
        if old is not None:
            return old
        out = _git(root, ["grep", "-e", "", sha, "--", STATUS], runner)          # every line of every file, in one call
        if out is None:
            return None
        files: dict[str, list[str]] = {}
        for line in out.split("\n"):
            parts = line.split(":", 2)
            if len(parts) == 3:
                files.setdefault(Path(parts[1]).stem, []).append(parts[2])
        return _joined({k: "\n".join(v) for k, v in files.items()})
    return None


def _status_now(root: Path) -> str | None:
    d = Path(root) / STATUS
    if not d.is_dir():
        return _read(Path(root) / OLD_STATUS)
    return _joined({f.stem: _read(f) or "" for f in sorted(d.glob("*.json"))})


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8-sig")     # a Windows editor's BOM is not a mistake
    except (OSError, ValueError):                       # missing, or not text at all: a short state, never an exception
        return None


def _json(text: str | None):
    if text is None:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return None


def _states(text: str | None) -> dict[str, str] | None:
    """One item id -> its state (todo, built, walked, ...); None for a file that is missing or not an object of objects."""
    entries = _entries(text)
    if entries is None:
        return None
    return {k: v["state"] for k, v in entries.items()}


def _entries(text: str | None) -> dict[str, dict] | None:
    """One item id -> its stored entry as it is (state, proof, date, who), for telling a real update from a rewrite."""
    data = _json(text)
    if not isinstance(data, dict):
        return None
    out = {}
    for key, value in data.items():
        if not isinstance(value, dict):
            value = {}
        state = value.get("state")
        out[str(key)] = {**value, "state": state if isinstance(state, str) and state else "todo"}
    return out


def _walked(text: str | None) -> int | None:
    states = _states(text)
    return None if states is None else sum(1 for s in states.values() if s == "walked")


def _faults(text: str | None) -> list[dict] | None:
    """The faults of docs/roadmap/progress/bugs.json (dropped ones left out), each with its id, status, pr and note."""
    data = _json(text)
    bugs = data.get("bugs") if isinstance(data, dict) else None
    if not isinstance(bugs, list):
        return None
    out = []
    for b in bugs:
        if not isinstance(b, dict) or b.get("status") == "dropped":
            continue
        out.append({"id": str(b.get("id") or ""),
                    "status": b.get("status") if b.get("status") in ("open", "fixed", "walked") else "open",
                    "pr": b.get("pr") if isinstance(b.get("pr"), int) and not isinstance(b.get("pr"), bool) else None,
                    "note": b.get("note") if isinstance(b.get("note"), str) else ""})
    return out


def _is_fixed(status: str | None) -> bool:
    return status in ("fixed", "walked")


def _merged_since(root: Path, now: datetime, runner) -> tuple[set[str], set[int]] | None:
    """The commits (full shas and the PR numbers in their subjects) of the last seven days; None when git cannot say."""
    out = _git(root, ["log", f"--since={(now - timedelta(days=7)).strftime('%Y-%m-%dT%H:%M:%SZ')}", "--format=%H%x09%s"], runner)
    if out is None:
        return None
    shas, prs = set(), set()
    for line in out.splitlines():
        sha, _, subject = line.partition("\t")
        if sha:
            shas.add(sha)
        prs.update(int(n) for n in re.findall(r"\(#(\d+)\)", subject))
    return shas, prs


# ------------------------------------------------------------------------------------------------------------------ the facts, cached
_CACHE: dict[tuple, dict] = {}


def _mtime(path: Path) -> int:
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def _facts(root: Path, now: datetime, runner) -> dict:
    """Everything the top of the page shows that comes from history, computed once per file change and day
    (the board asks again every ten seconds; git is not run again for the same answer)."""
    key = (str(Path(root).resolve()), now.date().isoformat(), _status_now(root), _mtime(Path(root) / ITEMS),
           _mtime(Path(root) / BUGS), (_git(root, ["rev-parse", "HEAD"], runner) or "").strip())
    if key in _CACHE:
        return _CACHE[key]
    _CACHE.clear()

    status_commits = _commits(root, runner)
    shallow = _shallow(root, runner)

    # 1. finished at the end of each week, from the history of the status files
    points = []
    for i in range(WEEKS, -1, -1):
        at = now - timedelta(weeks=i)
        text = _status_now(root) if i == 0 else (_at(root, status_commits, at, runner) if status_commits is not None else None)
        points.append({"at": at.date().isoformat(), "finished": _walked(text)})
    if status_commits is None:
        history = {"state": "no-git", "points": points}
    elif shallow:
        history = {"state": "shallow", "points": points}
    elif sum(1 for p in points if p["finished"] is not None) < 2:
        history = {"state": "no-history", "points": points}
    else:
        history = {"state": "ok", "points": points}

    # 2. what changed since yesterday, from the same history
    yesterday = (now - timedelta(days=1)).date().isoformat()
    changed = {"state": "no-history", "since": "", "yesterday": yesterday, "lines": []}
    if status_commits is not None and not shallow:
        before_at = now - timedelta(days=1)
        before_text = _at(root, status_commits, before_at, runner)
        before, after = _entries(before_text), _entries(_status_now(root))
        since = next((ts for sha, ts in status_commits if ts <= before_at.timestamp()), None)
        if before is not None and after is not None:
            changed = {"state": "ok", "since": datetime.fromtimestamp(since, timezone.utc).date().isoformat() if since else "",
                       "yesterday": yesterday, "lines": _changes(before, after, _titles(_read(root / ITEMS)))}

    # 3. faults fixed in the last seven days: a fault counts when its fix merged then (its PR, or the commit in its note)
    faults_now = _faults(_read(root / BUGS))
    merged = _merged_since(root, now, runner)
    if faults_now is None:
        faults = {"state": "missing", "fixed": None}
    elif merged is None:
        faults = {"state": "no-git", "fixed": None}
    elif shallow:
        faults = {"state": "shallow", "fixed": None}
    else:
        shas, prs = merged
        fixed = 0
        for f in faults_now:
            if not _is_fixed(f["status"]):
                continue
            if f["pr"] in prs or any(sha.startswith(c) for c in re.findall(r"(?<![\w-])[0-9a-f]{7,40}(?![\w-])", f["note"]) for sha in shas):
                fixed += 1
        faults = {"state": "ok", "fixed": fixed}

    _CACHE[key] = {"history": history, "changed": changed, "faults": faults}
    return _CACHE[key]


#: The plain words of a state on the "changed since yesterday" lines; never the stored word itself.
STATE_WORDS = {"walked": "finished", "built": "built, waiting to be tried",
               "reopened": "reopened after a problem", "todo": "back in the plan as not done"}


def _titles(text: str | None) -> dict[str, str]:
    """One item id -> its title, from docs/roadmap/items.json; empty for a missing or broken file."""
    data = _json(text)
    if not isinstance(data, dict):
        return {}
    return {str(k): v["title"] for k, v in data.items()
            if isinstance(v, dict) and isinstance(v.get("title"), str) and v["title"].strip()}


def _changes(before: dict[str, dict], after: dict[str, dict], titles: dict[str, str] | None = None) -> list[str]:
    """One ordinary sentence per item that really changed, named by its title.

    A rewrite of only an item's proof, date or author is not news: it changed no state, so it gets no line.
    """
    titles = titles or {}

    def name(k: str) -> str:
        return titles.get(k) or k

    lines = []
    for k in sorted(set(before) | set(after)):
        if k not in before:
            lines.append(f"{name(k)}: new in the plan")
        elif k not in after:
            lines.append(f"{name(k)}: no longer in the plan")
        elif after[k]["state"] != before[k]["state"]:
            state = after[k]["state"]
            lines.append(f"{name(k)}: {STATE_WORDS.get(state, state)}")
    if len(lines) > MAX_CHANGED:
        lines = lines[:MAX_CHANGED] + [f"and {len(lines) - MAX_CHANGED} more"]
    return lines or ["No item was finished since yesterday."]


# ------------------------------------------------------------------------------------------------------------------ the public answers
def finished_history(root: Path, now: datetime | None = None, runner=subprocess.run) -> dict:
    """{"state": ok|no-git|shallow|no-history, "points": [{at, finished}, ...]} - one point per week end, and today last."""
    now = _utc(now)
    return _facts(Path(root), now, runner)["history"]


def changed_since_yesterday(root: Path, now: datetime | None = None, runner=subprocess.run) -> dict:
    """{"state": ok|no-history, "since": the date of the saved version compared with, "lines": at most five sentences, then "and N more"}."""
    now = _utc(now)
    return _facts(Path(root), now, runner)["changed"]


def faults_fixed_this_week(root: Path, now: datetime | None = None, runner=subprocess.run) -> dict:
    """{"state": ok|missing|no-git|shallow, "fixed": count of faults whose fix merged in the last seven days}."""
    now = _utc(now)
    return _facts(Path(root), now, runner)["faults"]


def tried_split(evidences) -> dict:
    """The finished items by where they were tried, said only when the evidence says it.

    "NATIVE PAIR" means a test server (repeated before release), "INSTALLED PAIR" a real installed
    server; every other proof (another way, an older version) is counted apart, never as installed.
    """
    texts = [str(e or "").lstrip() for e in evidences]
    test = sum(1 for e in texts if e.startswith("NATIVE PAIR"))
    installed = sum(1 for e in texts if e.startswith("INSTALLED PAIR"))
    return {"installed": installed, "test": test, "other": len(texts) - installed - test}


def read_pages(root: Path) -> dict:
    """docs/roadmap/pages.json as cumulative counts: a built page also counts as drawn. A missing or
    broken file is a short state, never an exception on the board."""
    path = Path(root) / PAGES
    if not path.is_file():
        return {"state": "missing", "counts": {}, "total": 0, "updated": ""}
    data = _json(_read(path))
    rows = data.get("pages") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        return {"state": "bad", "counts": {}, "total": 0, "updated": ""}
    index = {s: i for i, s in enumerate(STAGES)}
    stages = [r["stage"] for r in rows
              if isinstance(r, dict) and isinstance(r.get("name"), str) and r["name"].strip()
              and isinstance(r.get("stage"), str) and r["stage"] in index]
    counts = {s: sum(1 for st in stages if index[st] >= index[s]) for s in STAGES if s not in ("chosen", "tried")}
    counts["on-phone"] = counts["on-phone"] or None     # nothing recorded is not the same as none
    return {"state": "ok", "counts": counts, "total": len(stages), "updated": str(data.get("updated") or "")}


def _utc(now: datetime | None) -> datetime:
    return (now or datetime.now()).astimezone(timezone.utc)     # a naive time is the computer's own, as people mean it
