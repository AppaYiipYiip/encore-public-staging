"""The first screen of the board: the glance comes first, everything else waits behind a click, and red is only for what needs the owner."""
from __future__ import annotations

import re
import sys
import unittest
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_board as rb  # noqa: E402
import roadmap_testkit as kit  # noqa: E402


class Places(HTMLParser):
    """For every element with an id: the folds (<details>) it sits in, and the order the ids appear in."""

    def __init__(self) -> None:
        super().__init__()
        self.folds: list[dict] = []
        self.inside: dict[str, list[dict]] = {}

    def handle_starttag(self, tag, attrs) -> None:
        a = dict(attrs)
        if "id" in a:
            self.inside[a["id"]] = list(self.folds)
        if tag == "details":
            self.folds.append(a)

    def handle_endtag(self, tag) -> None:
        if tag == "details":
            self.folds.pop()


class FirstScreenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.text = rb.PAGE.read_text(encoding="utf-8")
        self.page = Places()
        self.page.feed(self.text)

    def test_the_glance_and_the_messages_are_never_folded_away(self):
        for seen in ("glance", "gLead", "gTiles", "gNext", "gOrder", "gNeeds", "gWorking", "msg", "behind", "banners", "drawer"):
            self.assertEqual(self.page.inside[seen], [], seen)
        ids = list(self.page.inside)
        self.assertLess(ids.index("gWorking"), ids.index("foldAsked"))

    def test_everything_else_is_still_there_and_starts_folded(self):
        for folded in ("todayCard", "wishesCard", "changedCard", "headline", "goalsCard", "workingCard", "progressCard", "waitingCard",
                       "summary", "plan", "laterList", "fq", "addNow", "addLater", "reload", "boardNotes", "bookLinks", "pendingBox", "smallNumbers"):
            folds = self.page.inside[folded]
            self.assertTrue(folds, folded)
            self.assertFalse(any("open" in f for f in folds), folded)

    def test_red_is_kept_for_what_the_owner_must_act_on(self):
        self.assertEqual(len(re.findall(r'"banner bad"', self.text)), 1)      # only "this board is running old code": he has to reopen it
        self.assertNotIn("chip bad", self.text)
        self.assertNotIn('it.kind === "owner" ? el("span", "chip pink"', self.text)      # a step of his that has nothing to do yet is not pink


class OwnerStepTests(unittest.TestCase):
    """The one step left that is the owner's reaches the page, so it can say "needs you"; a finished item carries none."""

    def state_of_first(self, entry: dict) -> dict:
        return rb.board_state(kit.tree(status={"P1-01": entry}))["items"]["P1-01"]

    def test_a_built_item_carries_the_step_only_the_owner_can_do(self):
        step = "Play one invented song and say what you heard."
        self.assertEqual(self.state_of_first({"state": "built", "evidence": "x", "owner_step": step})["owner_step"], step)

    def test_a_finished_item_and_a_plain_built_one_carry_none(self):
        self.assertEqual(self.state_of_first({"state": "walked", "evidence": "x", "owner_step": "old words"})["owner_step"], "")
        self.assertEqual(self.state_of_first({"state": "built", "evidence": "x"})["owner_step"], "")


if __name__ == "__main__":
    unittest.main()
