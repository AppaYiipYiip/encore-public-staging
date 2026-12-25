"""Tests of the page following main: a temporary git repository is the page's checkout, a second clone is main.

(1) main moves on and the page follows; (2) when the merge conflicts the checkout stays clean and the red line shows.
Also the fifteen-minute grace, what may be thrown away before a merge, and the plain words of the line.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

import roadmap_board as rb
import roadmap_live as rl

DAY = "2026-12-23T10:00:00+00:00"
NOW = datetime(2026, 12, 23, 10, 30, tzinfo=timezone.utc)


def git(repo: Path, *args: str, date: str | None = None) -> str:
    env = dict(os.environ, GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="t@example.invalid",
               GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="t@example.invalid")
    if date:
        env["GIT_AUTHOR_DATE"] = env["GIT_COMMITTER_DATE"] = date
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, encoding="utf-8", env=env)
    if r.returncode != 0:
        raise AssertionError(r.stderr or r.stdout)
    return r.stdout


def commit(repo: Path, rel: str, text: str, msg: str = "a change", date: str | None = None) -> None:
    p = Path(repo) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    git(repo, "add", rel)
    git(repo, "commit", "-m", msg, date=date)


class PageTest(unittest.TestCase):
    """A page checkout cloned from a bare remote, and a second clone that plays main."""

    def setUp(self) -> None:
        self.base = Path(tempfile.mkdtemp())
        self.remote = self.base / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", str(self.remote)], check=True)
        self.page = self.base / "page"
        subprocess.run(["git", "clone", "-q", str(self.remote), str(self.page)], check=True)
        # A made-up identity in the temp repo: git needs one even for a conflicting merge (it refuses before writing
        # MERGE_HEAD), and a CI machine has none - only this repository's own checkout does.
        git(self.page, "config", "user.name", "Test")
        git(self.page, "config", "user.email", "t@example.invalid")
        commit(self.page, "docs/roadmap/status.json", "{}", "the plan", date=DAY)
        commit(self.page, "docs/requirements/progress.json", '{"bars": []}', "the count", date=DAY)
        git(self.page, "branch", "-M", "main")
        git(self.page, "push", "-q", "origin", "main")
        self.writer = self.base / "writer"
        subprocess.run(["git", "clone", "-q", "-b", "main", str(self.remote), str(self.writer)], check=True)

    def main_moves(self, rel: str = "docs/roadmap/status.json", text: str = '{"x": 1}', date: str = "2026-12-23T10:05:00+00:00") -> None:
        commit(self.writer, rel, text, "main moves", date=date)
        git(self.writer, "push", "-q", "origin", "main")

    def test_main_moves_on_and_the_page_follows(self):
        self.main_moves()
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["action"], "merged")
        self.assertFalse(got["behind"])
        self.assertEqual((self.page / "docs/roadmap/status.json").read_text(encoding="utf-8"), '{"x": 1}')
        self.assertFalse((self.page / ".git" / "MERGE_HEAD").exists())
        self.assertEqual(git(self.page, "status", "--porcelain"), "")

    def test_a_merge_conflict_keeps_the_checkout_clean_and_shows_the_red_line(self):
        commit(self.page, "docs/roadmap/status.json", '{"page": 1}', "the page's own row", date="2026-12-23T10:02:00+00:00")
        self.main_moves(text='{"main": 1}', date="2026-12-23T10:03:00+00:00")
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["action"], "conflict")
        self.assertTrue(got["behind"])
        kept = (self.page / "docs/roadmap/status.json").read_text(encoding="utf-8")
        self.assertEqual(kept, '{"page": 1}')                       # the page's own row is kept, untouched
        self.assertNotIn("<<<<<<<", kept)
        self.assertFalse((self.page / ".git" / "MERGE_HEAD").exists())   # never a half merge
        self.assertEqual(git(self.page, "status", "--porcelain"), "")    # and the checkout stays clean
        now_file = self.base / "roadmap-now.json"
        now_file.write_text(json.dumps({"live": got}), encoding="utf-8")
        shown = rb.read_live(self.page, now_file=now_file, now=NOW)
        self.assertTrue(shown["behind"])
        self.assertTrue(shown["line"].startswith("This page is behind: last brought up to date at "))

    def test_a_file_only_the_page_has_is_not_missing(self):
        self.main_moves()
        commit(self.page, "docs/roadmap/notes/OWN/one.json", '{"note": 1}', "a page note", date="2026-12-23T10:04:00+00:00")
        git(self.page, "fetch", "-q", "origin", "main")
        got = rl.status(self.page, now=NOW)
        self.assertIn("docs/roadmap/status.json", got["missing"])
        self.assertNotIn("docs/roadmap/notes/OWN/one.json", got["missing"])   # the page's own material is not "missing"

    def test_a_row_younger_than_fifteen_minutes_is_not_late_yet(self):
        self.main_moves(date="2026-12-23T10:10:00+00:00")
        git(self.page, "fetch", "-q", "origin", "main")
        early = rl.status(self.page, now=datetime(2026, 12, 23, 10, 20, tzinfo=timezone.utc))
        self.assertFalse(early["behind"])
        late = rl.status(self.page, now=datetime(2026, 12, 23, 10, 30, tzinfo=timezone.utc))
        self.assertTrue(late["behind"])
        self.assertEqual(late["updated_at"][:16], "2026-12-23T10:00")

    def test_the_generated_count_may_be_discarded_but_the_owner_s_roadmap_changes_never(self):
        (self.page / "docs/requirements/progress.json").write_text('{"dirty": true}', encoding="utf-8")
        self.main_moves()
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["action"], "merged")
        self.assertEqual((self.page / "docs/requirements/progress.json").read_text(encoding="utf-8"), '{"bars": []}')
        (self.page / "docs/roadmap/status.json").write_text('{"owner": "typed this"}', encoding="utf-8")
        self.main_moves(text='{"x": 4}', date="2026-12-23T10:10:00+00:00")
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["action"], "refused")
        self.assertTrue(got["behind"])
        self.assertEqual((self.page / "docs/roadmap/status.json").read_text(encoding="utf-8"), '{"owner": "typed this"}')

    def test_a_half_merge_left_by_a_crash_is_undone_first(self):
        commit(self.page, "docs/roadmap/status.json", '{"page": 1}', "the page's own row", date="2026-12-23T10:02:00+00:00")
        self.main_moves(text='{"main": 1}', date="2026-12-23T10:03:00+00:00")
        git(self.page, "fetch", "-q", "origin", "main")
        subprocess.run(["git", "-C", str(self.page), "merge", "origin/main"], capture_output=True, text=True)
        self.assertTrue((self.page / ".git" / "MERGE_HEAD").exists())      # as a crash would leave it
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["action"], "conflict")
        self.assertFalse((self.page / ".git" / "MERGE_HEAD").exists())
        self.assertEqual(git(self.page, "status", "--porcelain"), "")
        self.assertEqual((self.page / "docs/roadmap/status.json").read_text(encoding="utf-8"), '{"page": 1}')

    def test_a_fetch_that_fails_is_said_and_never_passes_as_up_to_date(self):
        self.main_moves()                                            # main has a row the page cannot see now
        self.remote.rename(self.base / "gone.git")
        said = []
        got = rl.refresh(self.page, now=NOW, log=said.append)
        self.assertEqual(got["fetch"], "failed")
        self.assertIn("could not be fetched", got["why"])
        self.assertTrue(said and said[0].startswith("fetch failed: "))

    def test_a_saved_failed_fetch_says_could_not_check_and_not_up_to_date(self):
        self.main_moves()
        self.remote.rename(self.base / "gone.git")
        got = rl.refresh(self.page, now=NOW)
        now_file = self.base / "roadmap-now.json"
        now_file.write_text(json.dumps({"live": got}), encoding="utf-8")
        shown = rb.read_live(self.page, now_file=now_file, now=NOW)
        self.assertEqual(shown["fetch"], "failed")
        self.assertIn("could not check just now", shown["quiet"].lower())
        self.assertIn("could not check just now", shown["line"].lower())
        self.assertNotIn("up to date", shown["quiet"].lower())
        self.assertNotIn("up to date", shown["line"].lower())

    def test_a_saved_failed_fetch_with_conflict_keeps_behind_and_never_claims_up_to_date(self):
        commit(self.page, "docs/roadmap/status.json", '{"page": 1}', "the page's own row", date="2026-12-23T10:02:00+00:00")
        self.main_moves(text='{"main": 1}', date="2026-12-23T10:03:00+00:00")
        git(self.page, "fetch", "-q", "origin", "main")
        self.remote.rename(self.base / "gone.git")
        got = rl.refresh(self.page, now=NOW)
        now_file = self.base / "roadmap-now.json"
        now_file.write_text(json.dumps({"live": got}), encoding="utf-8")
        shown = rb.read_live(self.page, now_file=now_file, now=NOW)
        self.assertTrue(shown["behind"])
        self.assertEqual(shown["fetch"], "failed")
        self.assertIn("could not check just now", shown["quiet"].lower())
        self.assertIn("could not check just now", shown["line"].lower())
        self.assertNotIn("up to date", shown["quiet"].lower())
        self.assertNotIn("up to date", shown["line"].lower())

    def test_a_saved_successful_fetch_reads_as_brought_up_to_date(self):
        got = rl.refresh(self.page, now=NOW)
        self.assertEqual(got["fetch"], "ok")
        now_file = self.base / "roadmap-now.json"
        now_file.write_text(json.dumps({"live": got}), encoding="utf-8")
        shown = rb.read_live(self.page, now_file=now_file, now=NOW)
        self.assertEqual(shown["line"], "")
        self.assertTrue(shown["quiet"].startswith("brought up to date at "))

    def test_a_folder_that_is_no_git_checkout_is_a_calm_answer(self):
        got = rl.status(self.base / "nothing")
        self.assertEqual((got["updated_at"], got["behind"], got["main"]), ("", False, ""))
        self.assertIn("not a git checkout", got["why"])

    def test_the_time_is_hh_mm_or_nothing(self):
        self.assertRegex(rl.hm("2026-12-23T10:30:00+00:00"), r"^\d\d:\d\d$")
        self.assertEqual(rl.hm(""), "")
        self.assertEqual(rl.hm("not a time"), "")


if __name__ == "__main__":
    unittest.main()
