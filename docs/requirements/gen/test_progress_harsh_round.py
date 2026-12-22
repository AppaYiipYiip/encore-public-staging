"""Tests of the harsh-round bars in progress.py (run beside the script):

    python docs/requirements/gen/test_progress_harsh_round.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import progress  # noqa: E402

CARDS = {"REQ-SOC-01", "REQ-SOC-02"}
SCREENS = {"S-01", "S-02"}


class HarshRoundFileTest(unittest.TestCase):
    """harsh-round.json: only ids that exist count; a bad file is 0 with a note, never a crash."""

    def read(self, content):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "harsh-round.json")
            if content is not None:
                with open(path, "w", encoding="utf-8") as f:
                    f.write(content if isinstance(content, str) else json.dumps(content))
            old, progress.HARSH = progress.HARSH, path
            try:
                out = io.StringIO()
                with contextlib.redirect_stdout(out):
                    cards, screens, note = progress.harsh_round(CARDS, SCREENS)
            finally:
                progress.HARSH = old
        return cards, screens, note, out.getvalue()

    def test_the_empty_list_passes_nothing(self):
        cards, screens, note, printed = self.read({"explanation": "x", "cards": [], "screens": []})
        self.assertEqual((cards, screens), (set(), set()))
        self.assertIn("0", note)
        self.assertEqual(printed, "")

    def test_known_ids_count_and_unknown_ids_are_ignored_and_named(self):
        cards, screens, _, printed = self.read({"cards": ["REQ-SOC-01", "REQ-ZZ-99"], "screens": ["S-02", "S-99"]})
        self.assertEqual(cards, {"REQ-SOC-01"})
        self.assertEqual(screens, {"S-02"})
        self.assertIn("REQ-ZZ-99", printed)
        self.assertIn("S-99", printed)

    def test_a_missing_file_is_zero_with_a_note(self):
        cards, screens, note, _ = self.read(None)
        self.assertEqual((cards, screens), (set(), set()))
        self.assertIn("missing", note)

    def test_a_broken_file_is_zero_with_a_note(self):
        for broken in ("{not json", "[1, 2, 3]", '{"cards": "REQ-SOC-01", "screens": []}', '{"cards": [7], "screens": []}'):
            cards, screens, note, _ = self.read(broken)
            self.assertEqual((cards, screens), (set(), set()), broken)
            self.assertIn("harsh-round.json", note)


class PassedBarTest(unittest.TestCase):
    def test_the_passed_bar_is_beside_the_approved_one_with_the_same_total(self):
        reqs = [dict(id="REQ-SOC-01", status=["APPROVED"]), dict(id="REQ-SOC-02", status=["APPROVED"])]
        bars = progress.cards_bar(reqs, {"REQ-SOC-01"}, "note")
        self.assertEqual([b["key"] for b in bars], ["cards_approved", "cards_approved_harsh"])
        self.assertEqual(bars[1]["total"], bars[0]["total"])
        self.assertEqual(bars[1]["done"], 1)
        self.assertIn("harsh round", bars[1]["label"])
        self.assertNotEqual(bars[1]["label"], bars[0]["label"])

    def test_a_passed_bar_counts_only_what_its_approved_bar_counts(self):
        approved = dict(key="design_phone", label="Screens with a phone design drawing (a target)", done=1, total=59, note="x")
        passed = progress.passed_bar(approved, "Phone drawings", {"S-01", "S-02"}, {"S-01"}, "note")
        self.assertEqual((passed["done"], passed["total"]), (1, 59))

    def test_the_passed_done_is_never_over_its_total(self):
        approved = dict(key="cards_approved", label="Requirement cards approved", done=0, total=2, note="x")
        passed = progress.passed_bar(approved, "Requirement cards", {"REQ-A-01", "REQ-A-02", "REQ-A-03"},
                                     {"REQ-A-01", "REQ-A-02"}, "note")
        self.assertEqual((passed["done"], passed["total"]), (2, 2))


if __name__ == "__main__":
    unittest.main()
