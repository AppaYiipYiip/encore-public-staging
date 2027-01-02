"""Tests of the plain-words numbers at the top of the board (tools/roadmap_progress.py): the six-week finished
line from the history of status.json, the pages counts, this week's fault fixes, what changed since yesterday,
and that a tree with no git history still gives a short honest answer instead of an error."""
from __future__ import annotations

import json
import os
import re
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
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}})
        self.commit("one walked", NOW - timedelta(days=50))
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}})
        self.commit("two walked", NOW - timedelta(days=30))
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}, "C": {"state": "walked"}, "D": {"state": "built"}})
        self.commit("three walked", NOW - timedelta(days=2))
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}, "B": {"state": "walked"}, "C": {"state": "walked"}, "D": {"state": "walked"}})
        h = pg.finished_history(self.root, now=NOW)
        self.assertEqual(h["state"], "ok")
        self.assertEqual([p["finished"] for p in h["points"]], [1, 1, 2, 2, 2, 2, 4])   # six weeks, then today's file
        self.assertEqual(len(h["points"]), 7)

    def test_the_history_runs_on_across_the_split_into_one_file_per_item(self):
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}, "B": {"state": "built"}})
        self.commit("one file", NOW - timedelta(days=20))
        (self.root / pg.OLD_STATUS).unlink()
        self.write(pg.STATUS + "/A.json", {"state": "walked"})
        self.write(pg.STATUS + "/B.json", {"state": "built"})
        self.commit("split", NOW - timedelta(days=10))
        self.write(pg.STATUS + "/B.json", {"state": "walked"})
        h = pg.finished_history(self.root, now=NOW)
        self.assertEqual([p["finished"] for p in h["points"]], [None, None, None, None, 1, 1, 2])
        self.assertEqual(pg.changed_since_yesterday(self.root, now=NOW)["lines"], ["B: finished"])

    def test_no_git_is_a_short_state_not_an_error(self):
        h = pg.finished_history(kit.tree(), now=NOW)
        self.assertEqual(h["state"], "no-git")
        self.assertEqual(pg.changed_since_yesterday(kit.tree(), now=NOW)["state"], "no-history")
        self.assertTrue(all(p["finished"] is None for p in h["points"][:-1]))
        self.assertEqual(h["points"][-1]["finished"], 0)    # today's file can still be counted; the past cannot

    def test_a_shallow_clone_says_so(self):
        shallow = lambda *a, **k: SimpleNamespace(returncode=0, stdout="true\n")   # noqa: E731
        self.assertTrue(pg._shallow(self.root, shallow))

    def test_changed_since_yesterday_names_each_item_by_its_title(self):
        self.write("docs/roadmap/items.json", {"A": {"title": "Alpha"}, "B": {"title": "Beta"},
                                               "E": {"title": "Echo"}, "F": {"title": "Foxtrot"}})
        self.write(pg.OLD_STATUS, {"A": {"state": "walked", "evidence": "x"}, "B": {"state": "built"}, "E": {"state": "built", "evidence": "old"}})
        self.commit("before", NOW - timedelta(days=3))
        self.write(pg.OLD_STATUS, {"A": {"state": "walked", "evidence": "x"}, "B": {"state": "walked"}, "E": {"state": "built", "evidence": "new"},
                               "F": {"state": "todo"}})
        c = pg.changed_since_yesterday(self.root, now=NOW)
        self.assertEqual(c["state"], "ok")
        # B was finished, F is new; E got only a new proof, which is not news, and A did not move
        self.assertEqual(c["lines"], ["Beta: finished", "Foxtrot: new in the plan"])
        self.assertEqual((c["since"], c["yesterday"]), ("2026-12-20", "2026-12-22"))

    def test_every_changed_item_gets_its_own_line(self):
        before = {f"P{i}": {"state": "todo"} for i in range(6)}
        self.write(pg.OLD_STATUS, before)
        self.commit("before", NOW - timedelta(days=2))
        after = dict(before)
        after["P0"] = {"state": "walked"}
        after["P1"] = {"state": "built"}
        after["P2"] = {"state": "reopened"}
        after["P3"] = {"state": "todo", "evidence": "new proof"}    # a rewrite: no line
        del after["P5"]
        after["N1"] = {"state": "todo"}
        self.write(pg.OLD_STATUS, after)
        lines = pg.changed_since_yesterday(self.root, now=NOW)["lines"]
        self.assertEqual(lines, ["N1: new in the plan", "P0: finished", "P1: built, waiting to be tried",
                                 "P2: reopened after a problem", "P5: no longer in the plan"])
        self.assertTrue(any("no longer" in line for line in pg._changes({"A": {"state": "todo"}}, {})))

    def test_a_busy_day_shows_five_lines_and_counts_the_rest(self):
        before = {f"P{i}": {"state": "todo"} for i in range(8)}
        after = {k: {"state": "walked"} for k in before}
        lines = pg._changes(before, after)
        self.assertEqual(lines[:5], [f"P{i}: finished" for i in range(5)])
        self.assertEqual(lines[5:], ["and 3 more"])

    def test_a_rewrite_of_only_proof_or_date_is_not_news(self):
        self.write(pg.OLD_STATUS, {"A": {"state": "built", "evidence": "old", "at": "2026-12-20"}})
        self.commit("before", NOW - timedelta(days=2))
        self.write(pg.OLD_STATUS, {"A": {"state": "built", "evidence": "new", "at": "2026-12-22"}})
        self.assertEqual(pg.changed_since_yesterday(self.root, now=NOW)["lines"], ["No item was finished since yesterday."])

    def test_nothing_changed_is_said_in_words(self):
        self.write(pg.OLD_STATUS, {"A": {"state": "walked"}})
        self.commit("only", NOW - timedelta(days=2))
        self.assertEqual(pg.changed_since_yesterday(self.root, now=NOW)["lines"], ["No item was finished since yesterday."])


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


class TriedSplitTests(unittest.TestCase):
    def test_a_test_server_says_native_pair(self):
        self.assertEqual(pg.tried_split(["NATIVE PAIR, 23 Dec: ...", "  NATIVE PAIR 2"]), {"installed": 0, "test": 2, "other": 0})

    def test_an_installed_server_says_installed_pair(self):
        self.assertEqual(pg.tried_split(["INSTALLED PAIR abc123: ...", "INSTALLED PAIR def456"]), {"installed": 2, "test": 0, "other": 0})

    def test_every_other_proof_is_counted_apart_never_as_installed(self):
        # only a row that says INSTALLED PAIR counts as installed; an old record says nothing of the kind
        self.assertEqual(pg.tried_split(["7 Nov, pair 2 (VM 108)", "after the NATIVE PAIR walk", "", None]),
                         {"installed": 0, "test": 0, "other": 4})

    def test_the_three_sides_add_up_to_the_finished_items(self):
        evidences = ["INSTALLED PAIR a", "NATIVE PAIR b", "7 Nov record c", "NATIVE PAIR d", None]
        split = pg.tried_split(evidences)
        self.assertEqual((split["installed"], split["test"], split["other"]), (1, 2, 2))
        self.assertEqual(sum(split.values()), len(evidences))


class BoardTests(unittest.TestCase):
    def test_the_headline_is_after_what_you_asked_for_and_every_label_is_there(self):
        st = rb.board_state(kit.tree())
        self.assertEqual(st["headline"]["finished"], {"done": 0, "total": 3})
        self.assertEqual(st["headline"]["waiting"], 0)
        self.assertEqual(st["headline"]["history"]["state"], "no-git")
        self.assertEqual(st["headline"]["pages"]["state"], "missing")
        text = rb.PAGE.read_text(encoding="utf-8")
        top = text.index('id="headline"')
        self.assertLess(text.index('id="wishesCard"'), top)
        self.assertLess(top, text.index('id="workingCard"'))
        self.assertLess(top, text.index('id="progressCard"'))
        for words in ("Finished: ", "Built, still to be tried: ", "Changed since yesterday:", 'worksLine("app", "App")', 'worksLine("server", "Server")', 'worksLine("browser", "Browser")',
                      "Tried on a real installed server: ", "to be repeated before release: ",
                      "Proved in another way or on an older version: ", "Pages: drawn ", "Faults: fixed this week ",
                      "What changed today", "The goal today", "Your phone has an old version of Encore"):
            self.assertIn(words, text)

    def test_the_finished_sparkline_scale_starts_at_zero(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        at = text.index("function sparkline")
        spark = text[at:text.index("\nfunction ", at + 1)]
        self.assertIn("lo = 0", spark)                 # 26 to 27 is one more row, not a rocket
        self.assertNotIn("Math.min(...vals)", spark)

    def test_the_three_tried_sides_add_up_to_the_finished_items(self):
        st = rb.board_state(kit.tree(status={"P1-01": {"state": "walked", "evidence": "INSTALLED PAIR a"},
                                            "P1-02": {"state": "walked", "evidence": "NATIVE PAIR b"}}))
        h = st["headline"]
        self.assertEqual(h["tried"], {"installed": 1, "test": 1, "other": 0})
        self.assertEqual(sum(h["tried"].values()), h["finished"]["done"])

    def test_the_works_lines_and_headline_have_separate_functions_and_both_show(self):
        text = rb.PAGE.read_text(encoding="utf-8")
        names = re.findall(r"\bfunction\s+(\w+)\s*\(", text)
        self.assertEqual(names.count("renderHeadline"), 1, "renderHeadline must be defined only once")
        works_match = re.search(r"\bfunction\s+(\w+)\s*\([^)]*\)\s*\{[^}]*worksLine\(", text)
        self.assertIsNotNone(works_match, "a function must draw the App, Server and Browser lines")
        works_fn = works_match.group(1)
        self.assertNotEqual(works_fn, "renderHeadline")
        self.assertEqual(names.count(works_fn), 1, f"{works_fn} must be defined only once")
        start = text.index("function renderAll()")
        render_all = text[start:text.index("\n}", start)]
        self.assertIn("renderHeadline();", render_all)
        self.assertIn(f"{works_fn}();", render_all)
        self.assertLess(render_all.index("renderHeadline()"), render_all.index(f"{works_fn}()"),
                        "renderHeadline clears #headline, so the works lines must be added after it")
        works_body = text[works_match.start():text.index("\n}", works_match.start())]
        self.assertNotIn('.textContent = ""', works_body)


if __name__ == "__main__":
    unittest.main()
