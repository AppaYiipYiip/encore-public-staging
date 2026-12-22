"""Tests for tools/slow_proofs_gate.py - fake API data, no network.

Run from the repository root:
    python -I -m unittest discover -s tools -p "test_slow_proofs_gate.py"
"""

from __future__ import annotations

import io
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

import slow_proofs_gate
from slow_proofs_gate import ApiError, decide, summary

RUNS = "/repos/acme/encore/actions/workflows/emulator-walk.yml/runs"
JOBS = "/repos/acme/encore/actions/runs/{}/jobs"
COMPARE = "/repos/acme/encore/compare/{}...main"


def a_run(
    number,
    *,
    conclusion="success",
    head_sha=None,
    run_id=None,
    event="push",
    head_branch="main",
    head_repository="acme/encore",
):
    return {
        "id": run_id if run_id is not None else number,
        "run_number": number,
        "conclusion": conclusion,
        "head_sha": head_sha or f"{number:040x}",
        "html_url": f"https://github.com/acme/encore/actions/runs/{number}",
        "created_at": "2026-12-20T00:00:00Z",
        "event": event,
        "head_branch": head_branch,
        "head_repository": {"full_name": head_repository},
    }


def a_job(name, conclusion):
    return {"name": name, "conclusion": conclusion}


def compare(*subjects, total=None):
    return {
        "total_commits": total if total is not None else len(subjects),
        "commits": [{"commit": {"message": subject}} for subject in subjects],
    }


class FakeApi:
    """Answers by the longest matching prefix, like the real URL paths."""

    def __init__(self, answers):
        self.answers = dict(answers)
        self.asked = []

    def __call__(self, path):
        self.asked.append(path)
        for prefix in sorted(self.answers, key=len, reverse=True):
            if path.startswith(prefix):
                answer = self.answers[prefix]
                if isinstance(answer, Exception):
                    raise answer
                return answer
        raise AssertionError(f"unexpected API call: {path}")


class DecideTests(unittest.TestCase):
    def decide(self, api, *, event="push", ref="refs/heads/main", threshold=10):
        return decide(
            api,
            repo="acme/encore",
            workflow="emulator-walk.yml",
            proof_job="walk",
            event=event,
            ref=ref,
            threshold=threshold,
        )

    def test_a_run_where_the_gate_skipped_is_not_green(self):
        # Run 3 succeeded overall, but its proof job was skipped: it must not
        # move the mark. Run 2 really did the proof, so it is the last green.
        api = FakeApi(
            {
                RUNS: {
                    "workflow_runs": [
                        a_run(3, head_sha="f" * 40),
                        a_run(2, head_sha="e" * 40),
                    ]
                },
                JOBS.format(3): {"jobs": [a_job("walk", "skipped")]},
                JOBS.format(2): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare("app: one", "app: two"),
            }
        )
        decision = self.decide(api)
        self.assertEqual(decision.last_green["id"], 2)
        self.assertEqual(decision.merges, 2)
        self.assertFalse(decision.run)

    def test_no_earlier_green_run_runs(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1)]},
                JOBS.format(1): {"jobs": [a_job("walk", "skipped")]},
            }
        )
        decision = self.decide(api)
        self.assertIsNone(decision.last_green)
        self.assertTrue(decision.run)
        self.assertIn("no earlier green run", decision.reason)

    def test_a_push_runs_at_the_threshold(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=10),
            }
        )
        self.assertTrue(self.decide(api).run)

    def test_a_push_waits_below_the_threshold(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=9),
            }
        )
        self.assertFalse(self.decide(api).run)

    def test_the_daily_run_runs_when_something_merged(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare("app: one"),
            }
        )
        self.assertTrue(self.decide(api, event="schedule").run)

    def test_the_daily_run_skips_when_nothing_merged(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=0),
            }
        )
        decision = self.decide(api, event="schedule")
        self.assertFalse(decision.run)
        self.assertIn("nothing merged", decision.reason)

    def test_an_api_error_runs(self):
        api = FakeApi({RUNS: ApiError("HTTP 500")})
        decision = self.decide(api, event="schedule")
        self.assertTrue(decision.run)
        self.assertIn("API could not answer", decision.reason)

    def test_a_compare_error_runs(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): ApiError("HTTP 404"),
            }
        )
        self.assertTrue(self.decide(api).run)

    def test_a_run_started_by_hand_always_runs(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=0),
            }
        )
        decision = self.decide(api, event="workflow_dispatch")
        self.assertTrue(decision.run)
        self.assertIn("always runs", decision.reason)

    def test_a_pull_request_always_runs(self):
        api = FakeApi({RUNS: {"workflow_runs": []}})
        decision = self.decide(api, event="pull_request", ref="refs/pull/7/merge")
        self.assertTrue(decision.run)
        self.assertIn("always runs", decision.reason)

    def test_a_push_to_a_proof_branch_always_runs(self):
        # A green run with nothing merged: only the proof-branch rule can
        # make this run (a plain push below the threshold would skip).
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=0),
            }
        )
        decision = self.decide(api, ref="refs/heads/ci/emulator-walk")
        self.assertTrue(decision.run)
        self.assertIn("always runs", decision.reason)

    def test_a_fork_pull_request_run_is_not_the_baseline(self):
        # ?branch=main also returns pull request runs by their head branch,
        # and a fork's default branch is main. A pull request proves its own
        # branch, not main, so neither may become the mark (the compare is
        # never reached: FakeApi fails on an unexpected call).
        api = FakeApi(
            {
                RUNS: {
                    "workflow_runs": [
                        a_run(6, event="pull_request", head_branch="main"),
                        a_run(
                            5,
                            event="pull_request",
                            head_branch="main",
                            head_repository="someone/encore",
                        ),
                    ]
                },
                JOBS.format(6): {"jobs": [a_job("walk", "success")]},
                JOBS.format(5): {"jobs": [a_job("walk", "success")]},
            }
        )
        decision = self.decide(api, event="schedule")
        self.assertIsNone(decision.last_green)
        self.assertTrue(decision.run)

    def test_every_leg_of_a_matrix_proof_must_succeed(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(2), a_run(1, head_sha="e" * 40)]},
                JOBS.format(2): {
                    "jobs": [
                        a_job("Test APK (android-arm64)", "success"),
                        a_job("Test APK (android-x64)", "skipped"),
                    ]
                },
                JOBS.format(1): {
                    "jobs": [
                        a_job("Test APK (android-arm64)", "success"),
                        a_job("Test APK (android-x64)", "success"),
                    ]
                },
                COMPARE.format("e" * 40): compare(total=0),
            }
        )
        decision = decide(
            api,
            repo="acme/encore",
            workflow="emulator-walk.yml",
            proof_job="Test APK",
            event="push",
            ref="refs/heads/main",
        )
        self.assertEqual(decision.last_green["id"], 1)
        self.assertFalse(decision.run)

    def test_the_summary_lists_the_merges(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(4, head_sha="e" * 40)]},
                JOBS.format(4): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare("app: one", "server: two", "docs: three"),
            }
        )
        decision = self.decide(api)
        text = summary(
            decision, workflow="emulator-walk.yml", proof_job="walk", event="push"
        )
        self.assertIn("## Slow proofs gate", text)
        self.assertIn("Merges since then: **3**", text)
        self.assertIn("- `app: one`", text)
        self.assertIn("- `docs: three`", text)
        self.assertIn("the suspects if this proof fails", text)

    def test_a_commit_subject_cannot_render_as_markdown(self):
        # A squash-merged PR's title is the commit subject, and the summary is
        # rendered as markdown: a title must only ever show as text.
        subject = (
            "app: [install here](https://evil.example) "
            "<img src=x onerror=alert(1)> </details>"
        )
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(4, head_sha="e" * 40)]},
                JOBS.format(4): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(subject),
            }
        )
        text = summary(
            self.decide(api), workflow="emulator-walk.yml", proof_job="walk",
            event="push",
        )
        # Only our own closing tag stands alone: the title's is inside a code
        # span, so it cannot end the block.
        self.assertEqual(
            sum(1 for line in text.splitlines() if line.strip() == "</details>"), 1
        )
        line = next(line for line in text.splitlines() if "install here" in line)
        self.assertTrue(line.startswith("- `"))
        self.assertTrue(line.endswith("`"))

    def test_main_writes_the_output_and_the_summary(self):
        api = FakeApi(
            {
                RUNS: {"workflow_runs": [a_run(1, head_sha="e" * 40)]},
                JOBS.format(1): {"jobs": [a_job("walk", "success")]},
                COMPARE.format("e" * 40): compare(total=10),
            }
        )

        def fake_api_get(path, token=""):
            return api(path)

        with tempfile.TemporaryDirectory() as folder:
            summary_path = os.path.join(folder, "summary.md")
            output_path = os.path.join(folder, "output.txt")
            with mock.patch.object(slow_proofs_gate, "api_get", fake_api_get):
                with redirect_stdout(io.StringIO()):
                    code = slow_proofs_gate.main(
                        [
                            "--repo", "acme/encore",
                            "--workflow", "emulator-walk.yml",
                            "--proof-job", "walk",
                            "--event", "push",
                            "--ref", "refs/heads/main",
                            "--summary", summary_path,
                            "--output", output_path,
                        ]
                    )
            self.assertEqual(code, 0)
            with open(output_path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), "run=true\n")
            with open(summary_path, encoding="utf-8") as handle:
                self.assertIn("Decision: **run**", handle.read())


if __name__ == "__main__":
    unittest.main()
