#!/usr/bin/env python3
"""Decides whether a slow proof runs on this trigger (docs/06 section 7).

The slow proofs - the emulator walk, the clean install with backup and
restore, the wide-layout overflow matrix and the test APK - are too slow for
every pull request. This gate is the one place that decides, for each of them:

* started by hand, on a pull request (the workflow's paths filter says which
  ones touch what the proof covers) or on a proof branch (``ci/**``,
  ``apk/**``): always run;
* on ``main``: the daily scheduled run runs when anything merged since the
  last green run, and a push runs when at least ``--threshold`` merges did;
* no earlier green run, or a GitHub API error: run. The gate never skips on a
  doubt.

A run is green only when it succeeded *and* its proof job really ran and
succeeded. A run where this gate skipped still has an overall conclusion of
``success``, but its proof job is ``skipped`` - so the proof job's conclusion
is what tells the two apart, and a skipped run never moves the mark.

Standard library only (urllib), so a runner needs nothing installed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

API = "https://api.github.com"
MAX_RUNS_LOOKED_AT = 20
MAX_PAGES = 5
# The events that run the proof on main itself. A pull request run is never
# one, even when its head branch is called main (a fork's default branch is).
MAIN_EVENTS = ("push", "schedule", "workflow_dispatch")


class ApiError(Exception):
    """The GitHub API did not answer something the gate needs."""


def api_get(path: str, token: str = "", timeout: int = 20) -> dict:
    """One GET of the GitHub API; any failure is an ApiError, never a None."""
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "encore-slow-proofs-gate",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(API + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise ApiError(f"HTTP {error.code} for {path}") from error
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
        raise ApiError(f"{error} for {path}") from error


@dataclass
class Decision:
    """What the gate decided, and the facts a person needs to see why."""

    run: bool
    reason: str
    last_green: dict | None = None
    merges: int | None = None
    commits: list[str] = field(default_factory=list)


def proof_job_matches(name: str, wanted: str) -> bool:
    """The proof job, including every leg of a matrix one.

    A matrix job is named ``Test APK (android-arm64)`` and so on, so the
    wanted name is a prefix followed by a leg in parentheses.
    """
    return name == wanted or name.startswith(wanted + " (")


def find_last_green(get, repo: str, workflow: str, proof_job: str) -> dict | None:
    """The newest successful run on main whose proof job really succeeded.

    Only a run of main itself is a baseline: a push, the schedule or a manual
    run there. The runs query matches a pull request by its head branch, so a
    fork's pull request from a branch called main would otherwise be taken
    for a run of main - it proves its own branch, not main.
    """
    looked_at = 0
    workflow_path = urllib.parse.quote(workflow, safe="")
    for page in range(1, MAX_PAGES + 1):
        data = get(
            f"/repos/{repo}/actions/workflows/{workflow_path}/runs"
            f"?branch=main&status=success&per_page=50&page={page}"
        )
        runs = data.get("workflow_runs") or []
        if not runs:
            return None
        for run in runs:
            if run.get("conclusion") != "success":
                continue
            if run.get("event") not in MAIN_EVENTS:
                continue
            if run.get("head_branch") != "main":
                continue
            head_repo = (run.get("head_repository") or {}).get("full_name")
            if head_repo and head_repo.lower() != repo.lower():
                continue
            if looked_at >= MAX_RUNS_LOOKED_AT:
                return None
            looked_at += 1
            jobs = get(
                f"/repos/{repo}/actions/runs/{run['id']}/jobs"
                f"?filter=latest&per_page=100"
            ).get("jobs") or []
            proof = [
                job
                for job in jobs
                if proof_job_matches(job.get("name", ""), proof_job)
            ]
            if proof and all(job.get("conclusion") == "success" for job in proof):
                return {
                    "id": run["id"],
                    "number": run.get("run_number"),
                    "head_sha": run.get("head_sha", ""),
                    "url": run.get("html_url", ""),
                    "created_at": run.get("created_at", ""),
                }
    return None


def merges_since(get, repo: str, base_sha: str) -> tuple[int, list[str]]:
    """Commits on main since base_sha, and their first lines.

    Every pull request is squash-merged here, so one commit is one merged pull
    request and this is the first-parent count. If a merge commit ever holds
    side commits they are counted too: the proof then runs earlier, never
    later, which is the safe direction.
    """
    if not base_sha:
        raise ApiError("the last green run has no head commit")
    data = get(f"/repos/{repo}/compare/{base_sha}...main")
    subjects = []
    for commit in data.get("commits") or []:
        message = str(commit.get("commit", {}).get("message", ""))
        subjects.append(message.splitlines()[0] if message else "(no message)")
    total = int(data.get("total_commits", len(subjects)))
    return total, subjects


def decide(
    get,
    *,
    repo: str,
    workflow: str,
    proof_job: str,
    event: str,
    ref: str,
    threshold: int = 10,
) -> Decision:
    """The whole rule, as one pure function over the API answers."""
    forced = None
    if event == "workflow_dispatch":
        forced = "it was started by hand"
    elif event == "pull_request":
        forced = "it is a pull request that touches what it proves"
    elif event == "push" and ref != "refs/heads/main":
        forced = f"it is a push to {ref}, a proof branch"
    elif event not in ("push", "schedule"):
        forced = f"its trigger is {event}"

    try:
        last_green = find_last_green(get, repo, workflow, proof_job)
        if last_green is None:
            decision = Decision(
                True,
                "no earlier green run of this proof, so every merge is a suspect",
            )
        else:
            count, commits = merges_since(get, repo, last_green["head_sha"])
            if event == "schedule":
                run = count > 0
                reason = (
                    f"{count} merge(s) since the last green run"
                    if run
                    else "nothing merged since the last green run"
                )
            else:
                run = count >= threshold
                reason = (
                    f"{count} merge(s) since the last green run"
                    f" (a push runs at {threshold})"
                )
            decision = Decision(run, reason, last_green, count, commits)
    except ApiError as error:
        decision = Decision(
            True,
            f"the GitHub API could not answer ({error}),"
            " so it runs rather than risk a silent skip",
        )

    if forced is not None:
        detail = decision.reason
        decision.run = True
        decision.reason = f"always runs: {forced} ({detail})"
    return decision


def as_code(text: str) -> str:
    """Markdown that shows text as it is - a commit title can hold anything.

    A code span renders links and HTML as plain text, and a fence longer than
    any backtick run inside keeps the title from ending the span early.
    """
    longest = max((len(run) for run in re.findall(r"`+", text)), default=0)
    fence = "`" * (longest + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"


def summary(decision: Decision, *, workflow: str, proof_job: str, event: str) -> str:
    """The markdown written where the run can be read, above all on a failure."""
    lines = [
        f"## Slow proofs gate: `{workflow}` / `{proof_job}`",
        "",
        f"- Trigger: `{event}`",
    ]
    if decision.last_green is not None:
        last = decision.last_green
        number = f"#{last['number']}" if last.get("number") else f"run {last['id']}"
        link = f"[{number}]({last['url']})" if last.get("url") else number
        lines.append(f"- Last green run: {link} at `{last['head_sha'][:12]}`")
    else:
        lines.append("- Last green run: none found")
    if decision.merges is not None:
        lines.append(f"- Merges since then: **{decision.merges}**")
    lines.append(
        f"- Decision: **{'run' if decision.run else 'skip'}** - {decision.reason}"
    )
    if decision.commits:
        lines += [
            "",
            "<details><summary>The merges since the last green run"
            " (the suspects if this proof fails)</summary>",
            "",
        ]
        shown = decision.commits[:100]
        lines += [f"- {as_code(subject)}" for subject in shown]
        if decision.merges is not None and decision.merges > len(shown):
            lines.append(f"- and {decision.merges - len(shown)} more")
        lines += ["", "</details>"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Decides whether a slow proof runs on this trigger."
    )
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument(
        "--workflow",
        required=True,
        help="the calling workflow's file name, e.g. emulator-walk.yml",
    )
    parser.add_argument(
        "--proof-job",
        required=True,
        help="the name of the job that really does the proof",
    )
    parser.add_argument("--event", required=True, help="the trigger's name")
    parser.add_argument("--ref", default="", help="the branch or tag that was built")
    parser.add_argument("--threshold", type=int, default=10)
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN", ""))
    parser.add_argument(
        "--summary", default="", help="append the summary here ($GITHUB_STEP_SUMMARY)"
    )
    parser.add_argument(
        "--output", default="", help="append run=true|false here ($GITHUB_OUTPUT)"
    )
    args = parser.parse_args(argv)

    def get(path):
        return api_get(path, args.token)

    decision = decide(
        get,
        repo=args.repo,
        workflow=args.workflow,
        proof_job=args.proof_job,
        event=args.event,
        ref=args.ref,
        threshold=args.threshold,
    )
    text = summary(
        decision, workflow=args.workflow, proof_job=args.proof_job, event=args.event
    )
    print(text, end="")
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as handle:
            handle.write(text)
    if args.output:
        with open(args.output, "a", encoding="utf-8") as handle:
            handle.write(f"run={'true' if decision.run else 'false'}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
