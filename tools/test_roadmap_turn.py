"""D-74, the owner's rule of 5 Dec 2026: nothing new starts before what is above it in the plan is done and fixed. `roadmap.py start` and `update --resume` refuse it."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap as cli  # noqa: E402
import roadmap_plan as rp  # noqa: E402
import roadmap_testkit as kit  # noqa: E402
import roadmap_work as rw  # noqa: E402

WALKED = {"state": "walked", "evidence": "walked on the pair, record x1"}
BUILT = {"state": "built", "evidence": "built in #1"}


class TurnTests(unittest.TestCase):
    def run_cli(self, root: Path, *args: str) -> tuple[int, str]:
        out, err = io.StringIO(), io.StringIO()
        with mock.patch.dict(os.environ, {"ROADMAP_ROLE": "", "ROADMAP_BY": ""}), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = cli.main(["--root", str(root), *args])
        return code, out.getvalue() + err.getvalue()

    def start(self, root: Path, *items: str, role: str = "agent") -> tuple[int, str]:
        return self.run_cli(root, "start", *items, "--doing", "the work", "--role", role, "--by", "Claude")

    def test_the_top_item_starts_and_the_one_below_it_waits_with_the_reason(self) -> None:
        root = kit.tree()
        code, text = self.start(root, "P1-02")
        self.assertEqual(code, 2, text)
        self.assertIn("P1-02 waits", text)
        self.assertIn("P1-01 [todo]", text)
        self.assertEqual(rw.list_claims(root), [], "nothing was announced")
        self.assertEqual(self.start(root, "P1-01")[0], 0)

    def test_built_is_not_finished_and_walked_is(self) -> None:
        self.assertEqual(self.start(kit.tree(status={"P1-01": BUILT}), "P1-02")[0], 2, "built, not walked, still holds up what is below")
        self.assertEqual(self.start(kit.tree(order=["P1-02", "P1-03"], status={"P1-01": WALKED}), "P1-02")[0], 0)

    def test_an_item_whose_only_step_left_is_the_owners_does_not_hold_up_the_plan(self) -> None:
        root = kit.tree(status={"P1-01": {**BUILT, "owner_step": "play one song and tell Claude"}})
        code, text = self.start(root, "P1-02")
        self.assertEqual(code, 0, text)
        self.assertIn("play one song and tell Claude", self.run_cli(root, "brief")[1])

    def test_a_pink_item_does_not_hold_up_the_plan(self) -> None:
        items = {**kit.ITEMS, "P1-01": {"title": "A", "kind": "owner"}}
        self.assertEqual(self.start(kit.tree(items=items), "P1-02")[0], 0)

    def test_items_taken_up_together_do_not_hold_up_each_other_but_a_gap_does(self) -> None:
        self.assertEqual(self.start(kit.tree(), "P1-01", "P1-02")[0], 0)
        code, text = self.start(kit.tree(), "P1-01", "P1-03")
        self.assertEqual(code, 2)
        self.assertIn("P1-02", text)

    def test_the_owner_is_not_held_and_a_paused_claim_is_not_resumed_out_of_turn(self) -> None:
        self.assertEqual(self.start(kit.tree(), "P1-03", role="owner")[0], 0)
        root = kit.tree(order=["P1-02", "P1-03"], status={"P1-01": WALKED})
        self.assertEqual(self.start(root, "P1-02")[0], 0)
        self.assertEqual(self.run_cli(root, "update", "P1-02", "--pause")[0], 0)
        # the owner drags something unfinished above it
        rp.write_order(root, ["P1-03", "P1-02"])
        code, text = self.run_cli(root, "update", "P1-02", "--resume")
        self.assertEqual(code, 2, text)
        self.assertIn("P1-03", text)

    def test_the_owners_step_is_written_with_built_only(self) -> None:
        root = kit.tree()
        code, text = self.run_cli(root, "mark", "P1-01", "todo", "--owner-step", "play one song and tell Claude")
        self.assertEqual(code, 2, text)
        code, text = self.run_cli(root, "mark", "P1-01", "built", "--evidence", "built in #1", "--owner-step", "play one song and tell Claude")
        self.assertEqual(code, 0, text)
        self.assertEqual(json.loads((root / "docs/roadmap/status.json").read_text(encoding="utf-8"))["P1-01"]["owner_step"], "play one song and tell Claude")
        self.assertEqual(rp.validate(rp.load(root))[0], [])


if __name__ == "__main__":
    unittest.main()
