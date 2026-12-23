#!/usr/bin/env python3
"""The page follows main by itself, and says plainly when it cannot.

The roadmap page is served from a checkout of its own (the live page), and a small
refresher runs beside it every few minutes. This module is the testable half of that
refresher; it never touches the page's checkout except through the steps below:

* it reads where the checkout stands: HEAD, the moment of its last commit (the last
  time the page was brought up to date) and origin/main;
* it measures whether main has roadmap rows the page does not have, and for how
  long: a row younger than the grace (15 minutes) is on its way, not late;
* it checks a merge without touching anything (git merge-tree) and merges only when
  the answer is clean; a conflict is aborted, so the checkout is left exactly as it
  was and the page shows a red line instead of half a merge;
* the one generated file docs/requirements/progress.json may be thrown away before
  a merge; anything else that is changed is never thrown away, above all
  docs/roadmap (the owner's order, ideas and notes).

The refresher (local/trail/tools/roadmap_live_refresh.py) calls refresh() each round
and writes the answer beside the page's other local facts; the board reads it and
shows "This page is behind: last brought up to date at HH:MM" when behind is true.

Standard library only. Every git call is plain `git -C <checkout> ...`, so a test
can point it at a temporary repository.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import roadmap_launch as launch

GRACE = timedelta(minutes=15)          # a row younger than this is not late yet
ROADMAP = "docs/roadmap"               # the rows the page shows
GENERATED = "docs/requirements/progress.json"   # counted again every round; may be thrown away before a merge
MAIN_REMOTE = "origin"
MAIN_BRANCH = "main"


# ------------------------------------------------------------------------------------------------------------------ git
def _git(repo: Path, args: list[str], runner=subprocess.run) -> subprocess.CompletedProcess | None:
    """One git command in the checkout; None only when git cannot run at all (no git, no folder)."""
    try:
        return runner(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8",
                      errors="replace", timeout=120, creationflags=launch.NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return None


def _out(repo: Path, args: list[str], runner=subprocess.run) -> str | None:
    """What git printed, or None when the command failed (no repository, no such ref)."""
    r = _git(repo, args, runner)
    return r.stdout if r is not None and r.returncode == 0 else None


def _when(text: str) -> datetime | None:
    """A git date (%ct or ISO) as a time with a zone; None for junk."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        stamp = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            stamp = datetime.fromtimestamp(int(text), timezone.utc)
        except (ValueError, OSError, OverflowError):
            return None
    return stamp if stamp.tzinfo else stamp.astimezone()


def _now(now: datetime | None) -> datetime:
    now = now or datetime.now()
    return now if now.tzinfo else now.astimezone()


def _iso(stamp: datetime | None) -> str:
    return stamp.astimezone().isoformat(timespec="seconds") if stamp else ""


def hm(text: str) -> str:
    """An ISO moment as HH:MM on this computer, or "" when it cannot be read."""
    stamp = _when(text)
    return stamp.astimezone().strftime("%H:%M") if stamp else ""


def head(repo: Path, runner=subprocess.run) -> str | None:
    return (_out(repo, ["rev-parse", "HEAD"], runner) or "").strip() or None


def updated_at(repo: Path, runner=subprocess.run) -> str:
    """The moment of HEAD: the last time the page was brought up to date."""
    return _iso(_when(_out(repo, ["log", "-1", "--format=%ct", "HEAD"], runner) or ""))


def main_sha(repo: Path, remote: str = MAIN_REMOTE, branch: str = MAIN_BRANCH, runner=subprocess.run) -> str | None:
    """The main branch this checkout can see: origin/main, else a local main; None when neither is here."""
    for ref in (f"refs/remotes/{remote}/{branch}", f"refs/heads/{branch}"):
        sha = (_out(repo, ["rev-parse", "--verify", "-q", ref], runner) or "").strip()
        if sha:
            return sha
    return None


def missing_rows(repo: Path, ref: str, runner=subprocess.run) -> list[str]:
    """The files under docs/roadmap that main has and the page's checkout does not: added or changed on main's
    side. A file only the page has (an older note, local material) is not missing."""
    out = _out(repo, ["diff", "--name-status", "HEAD", ref, "--", ROADMAP], runner)
    rows = []
    for line in (out or "").splitlines():
        parts = line.split("\t")
        if len(parts) >= 2 and parts[0][:1] in ("A", "M", "R", "C"):
            rows.append(parts[-1].strip())
    return [r for r in rows if r]


def rows_since(repo: Path, ref: str, runner=subprocess.run) -> str:
    """When main first had a roadmap row the page lacks: the oldest commit of main's that touched docs/roadmap.
    Empty when there is none. (Oldest, not newest: the wait is measured from the first row.)"""
    out = _out(repo, ["log", "--reverse", "--format=%ct", f"HEAD..{ref}", "--", ROADMAP], runner)
    first = (out or "").strip().splitlines()[:1]
    return _iso(_when(first[0])) if first else ""


def merge_check(repo: Path, ref: str, runner=subprocess.run) -> str:
    """Would merging ref into HEAD be clean, without touching the checkout? "clean", "conflict" or "unknown".
    git merge-tree writes the merged tree in memory only (git 2.38 and newer); on an older git the answer is unknown."""
    r = _git(repo, ["merge-tree", "--write-tree", "HEAD", ref], runner)
    if r is None:
        return "unknown"
    if r.returncode == 0:
        return "clean"
    if r.returncode == 1:
        return "conflict"
    return "unknown"


def dirty(repo: Path, runner=subprocess.run) -> list[str]:
    """Changed tracked files in the checkout, except the generated progress.json (which may be thrown away)."""
    out = _out(repo, ["status", "--porcelain", "--untracked-files=no"], runner) or ""
    names = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        name = line[3:].strip().strip('"').replace("\\", "/")
        if name != GENERATED:
            names.append(name)
    return names


# ------------------------------------------------------------------------------------------------------------------ the answer
def status(repo: Path, remote: str = MAIN_REMOTE, branch: str = MAIN_BRANCH, now: datetime | None = None,
           grace: timedelta = GRACE, check_merge: bool = False, runner=subprocess.run) -> dict:
    """Where the page's checkout stands against main, in one small object the board can show.

    {"updated_at": when HEAD was made, "head", "main", "missing": rows main has and the page lacks,
     "since": when main first had them, "behind": bool, "merge": only when check_merge,
     "why": one plain sentence}
    """
    now = _now(now)
    root = Path(repo)
    sha, main = head(root, runner), main_sha(root, remote, branch, runner)
    answer = {"updated_at": updated_at(root, runner), "head": sha or "", "main": main or "",
              "missing": [], "since": "", "behind": False, "why": ""}
    if sha is None:
        answer["why"] = "this folder is not a git checkout, so there is nothing to bring up to date"
        return answer
    if main is None:
        answer["why"] = "main is not here to compare with"
        return answer
    ancestor = _git(root, ["merge-base", "--is-ancestor", main, "HEAD"], runner)
    if main == sha or (ancestor is not None and ancestor.returncode == 0):
        answer["why"] = "the page has everything main has"
        if check_merge:
            answer["merge"] = "clean"
        return answer
    answer["missing"] = missing_rows(root, main, runner)
    answer["since"] = rows_since(root, main, runner)
    since = _when(answer["since"])
    late = since is not None and now - since > grace
    answer["behind"] = bool(answer["missing"]) and late
    if not answer["missing"]:
        answer["why"] = "main has moved but no roadmap row changed"
    elif not late:
        answer["why"] = "main has new roadmap rows, less than %d minutes old" % (grace.total_seconds() // 60)
    else:
        answer["why"] = "main has roadmap rows this page does not have"
    if check_merge:
        answer["merge"] = merge_check(root, main, runner)
        if answer["merge"] == "conflict":
            answer["behind"] = True
            answer["why"] = "main and the page change the same words, so they cannot be joined by themselves"
    return answer


def refresh(repo: Path, remote: str = MAIN_REMOTE, branch: str = MAIN_BRANCH, now: datetime | None = None,
            grace: timedelta = GRACE, runner=subprocess.run, log=None) -> dict:
    """One round: fetch main, and merge it into the checkout when that is clean and safe.

    Never leaves a half merge: a merge that conflicts is aborted before returning. The generated
    progress.json may be thrown away; any other changed file stops the round (the owner's work is kept).
    The answer is status() after the round plus {"checked_at", "action", "fetch"}.
    """
    say = log or (lambda line: None)
    now = _now(now)
    root = Path(repo)
    if (_out(root, ["rev-parse", "-q", "--verify", "MERGE_HEAD"], runner) or "").strip():
        _git(root, ["merge", "--abort"], runner)        # a half merge left by a crash is undone first, never kept
    answer = status(root, remote, branch, now=now, grace=grace, check_merge=False, runner=runner)
    fetch = _git(root, ["fetch", "--quiet", remote, branch], runner)
    answer["fetch"] = "ok" if fetch is not None and fetch.returncode == 0 else "failed"
    if answer["fetch"] != "ok":
        answer["why"] = "main could not be fetched just now"
        detail = ((fetch.stderr or fetch.stdout or "").strip().splitlines() or ["no words"])[-1] if fetch is not None else "git could not run"
        say("fetch failed: " + detail)
    answer = status(root, remote, branch, now=now, grace=grace, check_merge=True, runner=runner)
    answer["checked_at"] = now.isoformat(timespec="seconds")
    answer["action"] = "none"
    if not answer["missing"]:
        return answer
    if answer["merge"] == "conflict":
        answer["action"] = "conflict"
        return answer
    changed = dirty(root)
    if changed:
        answer["behind"] = True
        answer["action"] = "refused"
        answer["why"] = "the page has changes that must not be thrown away: " + ", ".join(changed[:3])
        return answer
    if (_out(root, ["status", "--porcelain", "--", GENERATED], runner) or "").strip():
        _git(root, ["checkout", "HEAD", "--", GENERATED], runner)      # generated again right after the merge
    merge = _git(root, ["merge", "--no-edit", answer["main"]], runner)
    if merge is None or merge.returncode != 0:
        _git(root, ["merge", "--abort"], runner)                        # never a half merge in the page's checkout
        answer["action"] = "conflict"
        answer["merge"] = "conflict"
        answer["behind"] = True
        answer["why"] = "main and the page change the same words, so they cannot be joined by themselves"
        detail = ((merge.stderr or merge.stdout or "").strip().splitlines() or ["no words"])[-1] if merge is not None else "git could not run"
        say("merge failed and was aborted: " + detail)
        after = status(root, remote, branch, now=now, grace=grace, check_merge=False, runner=runner)
        answer.update({"updated_at": after["updated_at"], "head": after["head"], "missing": after["missing"], "since": after["since"]})
        return answer
    after = status(root, remote, branch, now=now, grace=grace, check_merge=False, runner=runner)
    answer.update({"updated_at": after["updated_at"] or answer["checked_at"], "head": after["head"], "missing": after["missing"],
                   "since": after["since"], "behind": False, "merge": "clean", "action": "merged",
                   "why": "main was joined into the page"})
    say("merged main into the page")
    return answer


# ------------------------------------------------------------------------------------------------------------------ the saved answer
def saved(path) -> dict:
    """The "live" part of a refresher's saved answer (roadmap-now.json), or {} when there is none or it is broken."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    live = data.get("live") if isinstance(data, dict) else None
    return live if isinstance(live, dict) else {}
