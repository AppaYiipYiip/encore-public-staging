"""The perf table's words must be true on any screen, not only a 60 Hz one."""
import unittest

import perf_session


class TableHeaderTests(unittest.TestCase):
    def test_the_jank_column_does_not_claim_a_60_hz_budget(self):
        # The count comes from the app, which holds each frame to the screen's
        # own refresh budget (16.7 ms at 60 Hz, 8.3 ms at 120 Hz).
        self.assertNotIn("16.7", perf_session.TABLE_HEADER)
        self.assertIn("budget", perf_session.TABLE_HEADER)


if __name__ == "__main__":
    unittest.main()
