"""Tests of the plain-words numbers at the top of the board (tools/roadmap_progress.py): the six-week finished
line from the history of status.json, the pages counts, this week's fault fixes, what changed since yesterday,
and that a tree with no git history still gives a short honest answer instead of an error."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_board as rb  # noqa: E402
import roadmap_progress as pg  # noqa: E402
import roadmap_testkit as kit  # noqa: E402

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)


def _run(*args, cwd: Path, env: dict | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, check=True,
                          env={**os.environ, **(env or {})})


class Repo(unittest.TestCase):
    """A tiny git repository whose roadmap files have a history at chosen moments."""

    def setUp(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        _run("init", "-q", cwd=self.root)
        _run("config", "user.name", "Test", cwd=self.root)
        _run("config", "user.email", "test@example.invalid", cwd=self.root)
        (self.root / "docs/roadmap/progress").mkdir(parents=True)
        self.commit("start", NOW - timedelta(days=60), add=False)

    def write(self, rel: str, data) -> None:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")

    def commit(self, message: str, when: datetime, add: bool = True) -> None:
        if add:
            _run("add", "-A", cwd=self.root)
            stamp = when.strftime("%Y-%m-%dT%H:%M:%S+0000")
            _run("commit", "-q", "-m", message, cwd=self.root, env={"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp})
        else:
            _run("commit", "-q", "--allow-empty", "-m", message, cwd=self.root,
                 env={"GIT_AUTHOR_DATE": when.strftime("%Y-%m-%dT%H:%M:%S+0000"), "GIT_COMMITTER_DATE": when.strftime("%Y-%m-%dT%H:%M:%S+0000")})


class HistoryTests(Repo):
    def test_the_finished_line_is_flat_where_nothing_changed(self):
        self.write(pg.STATUS, {"A": {"state": "walked"}})
        self.commit("one walked", NOW - timedelta(days=50))
        self.write(pg.STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}})
        self.commit("two walked", NOW - timedelta(days=30))
        self.write(pg.STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}, "C": {"state": "walked"}, "D": {"state": "built"}})
        self.commit("three walked", NOW - timedelta(days=2))
        self.write(pg.STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}, "C": {"state": "walked"}, "D": {"state": "walked"}})
        h = pg.finished_history(self.root, now=NOW)
        self.assertEqual(h["state"], "ok")
        self.assertEqual([p["finished"] for p in h["points"]], [1, 1, 2, 2, 2, 2, 4])   # six weeks, then today's file
        self.assertEqual(len(h["points"]), 7)

    def test_no_git_is_a_short_state_not_an_error(self):
        h = pg.finished_history(kit.tree(), now=NOW)
        self.assertEqual(h["state"], "no-git")
        self.assertEqual(pg.changed_since_yesterday(kit.tree(), now=NOW)["state"], "no-history")
        self.assertTrue(all(p["finished"] is None for p in h["points"][:-1]))
        self.assertEqual(h["points"][-1]["finished"], 0)    # today's file can still be counted; the past cannot

    def test_a_shallow_clone_says_so(self):
        shallow = lambda *a, **k: SimpleNamespace(returncode=0, stdout="true\n")   # noqa: E731
        self.assertTrue(pg._shallow(self.root, shallow))

    def test_changed_since_yesterday_names_the_moves(self):
        self.write(pg.STATUS, {"A": {"state": "walked", "evidence": "x"}, "B": {"state": "built"}, "E": {"state": "built", "evidence": "old"}})
        self.commit("before", NOW - timedelta(days=3))
        self.write(pg.STATUS, {"A": {"state": "walked", "evidence": "x"}, "B": {"state": "walked"}, "E": {"state": "built", "evidence": "new"},
                               "F": {"state": "todo"}})
        c = pg.changed_since_yesterday(self.root, now=NOW)
        self.assertEqual(c["state"], "ok")
        self.assertEqual(c["lines"], ["1 new item in the plan", "1 item finished", "1 item was updated (its proof or date)"])
        self.assertEqual((c["since"], c["yesterday"]), ("2026-12-20", "2026-12-22"))

    def test_changed_lines_are_at_most_five(self):
        before = {f"P{i}": {"state": "todo"} for i in range(6)}
        self.write(pg.STATUS, before)
        self.commit("before", NOW - timedelta(days=2))
        after = dict(before)
        after["P0"] = {"state": "walked"}
        after["P1"] = {"state": "built"}
        after["P2"] = {"state": "reopened"}
        after["P3"] = {"state": "todo", "evidence": "new proof"}
        del after["P5"]
        after["N1"] = {"state": "todo"}
        self.write(pg.STATUS, after)
        lines = pg.changed_since_yesterday(self.root, now=NOW)["lines"]
        self.assertEqual(len(lines), 5)                     # six kinds of change, the most is five
        self.assertEqual(lines[-1], "1 item was updated (its proof or date)")   # the removal is the one left out
        self.assertTrue(any("no longer" in line for line in pg._changes({"A": {"state": "todo"}}, {})))

    def test_nothing_changed_is_said_in_words(self):
        self.write(pg.STATUS, {"A": {"state": "walked"}})
        self.commit("only", NOW - timedelta(days=2))
        self.assertEqual(pg.changed_since_yesterday(self.root, now=NOW)["lines"], ["Nothing changed in the roadmap since yesterday."])


class FaultTests(Repo):
    def bugs(self, *rows):
        return {"updated": "2026-12-23", "bugs": list(rows)}

    def row(self, bid, status, pr=None, note="x"):
        return {"id": bid, "title": "t", "severity": "low", "status": status, "pr": pr, "source": "s", "note": note}

    def test_fixed_this_week_counts_the_fixes_that_merged_in_seven_days(self):
        self.write(pg.BUGS, self.bugs(self.row("B-1", "fixed", 10), self.row("B-2", "open")))
        self.commit("start", NOW - timedelta(days=20))
        for days, subject in ((10, "an old fix (#12)"), (3, "a fix (#10)"), (2, "another fix (#11)")):
            _run("commit", "-q", "--allow-empty", "-m", subject, cwd=self.root,
                 env={"GIT_AUTHOR_DATE": (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S+0000"),
                      "GIT_COMMITTER_DATE": (NOW - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S+0000")})
        self.write(pg.BUGS, self.bugs(self.row("B-1", "fixed", 10), self.row("B-2", "fixed", 11), self.row("B-3", "fixed", 12)))
        f = pg.faults_fixed_this_week(self.root, now=NOW)
        self.assertEqual(f["state"], "ok")
        self.assertEqual(f["fixed"], 2)          # #10 and #11; #12 merged ten days ago
        self.assertEqual(pg.faults_fixed_this_week(kit.tree(), now=NOW)["state"], "missing")


class PagesTests(unittest.TestCase):
    def pages(self, rows) -> Path:
        d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, d, True)
        (d / "docs/roadmap").mkdir(parents=True)
        (d / "docs/roadmap/pages.json").write_text(json.dumps({"updated": "2026-12-23", "pages": rows}), encoding="utf-8")
        return d

    def test_counts_are_cumulative(self):
        d = self.pages([{"name": "A", "stage": "drawn", "date": "2026-12-23"},
                        {"name": "B", "stage": "chosen", "date": "2026-12-23"},
                        {"name": "C", "stage": "built", "date": "2026-12-23"},
                        {"name": "D", "stage": "tried", "date": "2026-12-23"},
                        {"name": "E", "stage": "on-phone", "date": "2026-12-23"},
                        {"name": "F", "stage": "not a stage", "date": "2026-12-23"}])
        p = pg.read_pages(d)
        self.assertEqual(p["state"], "ok")
        self.assertEqual(p["counts"], {"drawn": 5, "built": 3, "on-phone": 1})   # F is skipped
        self.assertEqual(p["total"], 5)

    def test_nothing_recorded_is_not_zero(self):
        p = pg.read_pages(self.pages([{"name": "C", "stage": "built", "date": "2026-12-23"}]))
        self.assertEqual(p["counts"], {"drawn": 1, "built": 1, "on-phone": None})

    def test_missing_and_broken_files_are_short_states(self):
        self.assertEqual(pg.read_pages(Path(tempfile.mkdtemp()))["state"], "missing")
        d = self.pages([])
        (d / "docs/roadmap/pages.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(pg.read_pages(d)["state"], "bad")


class WalkSplitTests(unittest.TestCase):
    def test_a_walk_on_a_test_server_says_native_pair(self):
        self.assertEqual(pg.walk_split(["NATIVE PAIR, 23 Dec: ...", "  NATIVE PAIR 2"]), {"installed": 0, "test": 2})

    def test_every_other_walk_counts_as_installed(self):
        self.assertEqual(pg.walk_split(["7 Nov, pair 2 (VM 108)", "after the NATIVE PAIR walk", "", None]), {"installed": 4, "test": 0})


class BoardTests(unittest.TestCase):
    def test_the_headline_is_at_the_very_top_and_every_label_is_there(self):
        st = rb.board_state(kit.tree())
        self.assertEqual(st["headline"]["finished"], {"done": 0, "total": 3})
        self.assertEqual(st["headline"]["waiting"], 0)
        self.assertEqual(st["headline"]["history"]["state"], "no-git")
        self.assertEqual(st["headline"]["pages"]["state"], "missing")
        text = rb.PAGE.read_text(encoding="utf-8")
        top = text.index('id="headline"')
        self.assertLess(top, text.index('id="workingCard"'))
        self.assertLess(top, text.index('id="progressCard"'))
        for words in ("Finished: ", "Built, still to be tried: ", "Walked on the installed server: ", "to be repeated at the release: ", "Pages: drawn ", "Faults: fixed this week ", "Changed since yesterday:",
                      "Your phone has an old version of Encore"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
