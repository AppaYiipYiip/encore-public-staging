#!/usr/bin/env python3
"""The sign-in check of walk.py on recorded screens: a locked account stops the walk at once.

    python -I test_sign_in_problems.py -v

The locked sentence is the app's own: the server answers a locked account with
routes/common.py's LOCKED, and connect_screen shows that sentence as the
form's error text, word for word. Before the walk knew it, it waited the whole
180 s and then said only that Home did not appear. Only the phone's screen and
clock are faked here; wait_signed_in is the walk's own.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import walk

# What the accessibility tree shows on the connect screen when the account is
# locked: the server's sentence, shown as it is.
LOCKED = [
    {"label": "This account is locked. Ask the owner of this server to unlock it."}
]

# The same form for a wrong password: the app's own sentence.
WRONG_PASSWORD = [
    {"label": "The server is there, but the username or password was not accepted."}
]


class Clock:
    """The walk's clock: every sleep the walk asks for moves it by that much."""

    def __init__(self) -> None:
        self.now = 0.0
        self.slept = 0.0

    def sleep(self, seconds: float) -> None:
        self.now += seconds
        self.slept += seconds

    def monotonic(self) -> float:
        return self.now


class TheSignInCheck(unittest.TestCase):
    def wait(self, labels: list[dict]) -> tuple[walk.Fail, Clock]:
        clock = Clock()
        with mock.patch.object(walk, "screen", return_value=labels), \
                mock.patch.object(walk, "time", clock):
            with self.assertRaises(walk.Fail) as raised:
                walk.wait_signed_in(180)
        return raised.exception, clock

    def test_a_locked_account_fails_at_once_with_the_server_sentence(self) -> None:
        failure, clock = self.wait(LOCKED)
        self.assertIn("This account is locked", str(failure))
        self.assertEqual(clock.slept, 0, "it must stop on the first look, not after 180 s")

    def test_a_wrong_password_still_fails_fast(self) -> None:
        failure, clock = self.wait(WRONG_PASSWORD)
        self.assertIn("was not accepted", str(failure))
        self.assertEqual(clock.slept, 0)

    def test_home_returns_without_complaint(self) -> None:
        clock = Clock()
        with mock.patch.object(
            walk, "screen", return_value=[{"label": "Your Library"}]
        ), mock.patch.object(walk, "time", clock):
            walk.wait_signed_in(180)
        self.assertEqual(clock.slept, 0)


if __name__ == "__main__":
    unittest.main()
