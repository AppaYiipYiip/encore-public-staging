"""Two pull requests that mark different items and add different changelog entries must merge by themselves, also in GitHub's merge (no local merge driver)."""
from __future__ import annotations

import shutil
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

    def test_the_helper_for_old_branches_refuses_a_key_that_is_not_an_item(self) -> None:
        d = kit.tree()
        old = d / "docs/roadmap/status.json"

        def git(*args: str) -> None:
            subprocess.run(["git", "-C", str(d), "-c", "user.name=Test", "-c", "user.email=test@example.invalid", *args], capture_output=True, text=True, check=True)

        git("init", "-q", "-b", "main")
        (d / "tools").mkdir()
        for name in ("adopt_split_files.py", "roadmap_plan.py"):
            shutil.copy(Path(__file__).parent / name, d / "tools" / name)
        (d / "CHANGELOG.md").write_text(LOG, encoding="utf-8")
        old.write_text("{}", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "start")
        git("checkout", "-q", "-b", "old")
        old.write_text('{"../../../escaped": {"state": "built"}}', encoding="utf-8")
        git("commit", "-q", "-a", "-m", "crafted")
        git("checkout", "-q", "main")
        (d / "other.txt").write_text("x", encoding="utf-8")
        git("add", "-A")
        git("commit", "-q", "-m", "main moves")
        git("checkout", "-q", "old")
        git("merge", "-q", "--no-commit", "main")
        r = subprocess.run([sys.executable, "-I", str(d / "tools/adopt_split_files.py"), "crafted"], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("not roadmap items", r.stderr)
        self.assertEqual(list(d.rglob("escaped*")) + list(d.parent.glob("escaped*")), [])


if __name__ == "__main__":
    unittest.main()
