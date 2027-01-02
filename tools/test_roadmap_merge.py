"""Two pull requests that mark different items and add different changelog entries must merge by themselves, also in GitHub's merge (no local merge driver)."""
from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import changelog  # noqa: E402
import roadmap_plan as rp  # noqa: E402
import roadmap_testkit as kit  # noqa: E402

LOG = "# Changelog\n\n## Unreleased\n\n" + changelog.MARK + " -->\n\n* old line\n"


class MergeTests(unittest.TestCase):
    def test_two_branches_that_mark_neighbouring_items_merge_cleanly(self) -> None:
        d = kit.tree()
        (d / "CHANGELOG.md").write_text(LOG, encoding="utf-8")

        def git(*args: str) -> subprocess.CompletedProcess:
            return subprocess.run(["git", "-C", str(d), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args], capture_output=True, text=True, check=True)

        git("init", "-q", "-b", "main")
        git("add", "-A")
        git("commit", "-q", "-m", "start")
        for branch, item, state in (("one", "P1-01", "walked"), ("two", "P1-02", "walked")):
            git("checkout", "-q", "-b", branch, "main")
            rp.mark(d, item, state, "walked on the pair, record b12")
            (d / "changelog").mkdir(exist_ok=True)
            (d / "changelog" / f"2027-01-02-{branch}.md").write_text(f"* line {branch}\n", encoding="utf-8")
            git("add", "-A")
            git("commit", "-q", "-m", branch)
        git("merge", "-q", "--no-edit", "one")           # raises on a conflict
        p = rp.load(d)
        self.assertEqual((p.order, sorted(p.status)), (["P1-03"], ["P1-01", "P1-02"]))
        self.assertEqual(rp.validate(p)[0], [])
        self.assertEqual(changelog.text(d).splitlines(), ["* line two", "* line one"])
        self.assertEqual(changelog.problems(d), [])
        (d / "CHANGELOG.md").write_text(LOG.replace("## Unreleased\n", "## Unreleased\n\n* added by habit\n"), encoding="utf-8")
        self.assertTrue(any("own file" in m for m in changelog.problems(d)))
        self.assertEqual(changelog.fold(d), 2)


if __name__ == "__main__":
    unittest.main()
