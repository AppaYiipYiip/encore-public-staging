#!/usr/bin/env python3
"""The movement proof of walk.py on recorded dumps: a frozen player fails, a playing one passes.

    python -I test_plays_and_moves.py -v

The dumps are the platform's own text, in the shape run 51159515562's artifact held
(media-session.txt line 40: `state=PlaybackState {state=PLAYING(3), position=3, buffered
position=3, speed=1.0, updated=166165, ...}`). Only the phone's adb and clock are faked:
session(), started_track(), key() and plays_and_moves() are the walk's own.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))

import walk

# The app's session as dumpsys prints it, found by its name line. The PLAYING reading is the
# recorded one; the others are the same session 6 s later, at the pause: what a playing app
# reports, what a frozen one reports (the stuck place again, with a newer time), and a
# newer report whose place went back (a seek, or the next song started).
PLAYING_AT_START = """\
Media session service (0):
  Media session stack:
    media-session app.encore.player/.PlaybackService
      ownerPid=1234, ownerUid=10123
      state=PlaybackState {state=PLAYING(3), position=3, buffered position=3, speed=1.0, updated=166165, actions=0, error=null, extras=null}
"""

PAUSED_AFTER_6S = """\
Media session service (0):
  Media session stack:
    media-session app.encore.player/.PlaybackService
      ownerPid=1234, ownerUid=10123
      state=PlaybackState {state=PAUSED(2), position=6003, buffered position=6003, speed=1.0, updated=172165, actions=0, error=null, extras=null}
"""

FROZEN_ON_PAUSE = """\
Media session service (0):
  Media session stack:
    media-session app.encore.player/.PlaybackService
      ownerPid=1234, ownerUid=10123
      state=PlaybackState {state=PAUSED(2), position=3, buffered position=3, speed=1.0, updated=172165, actions=0, error=null, extras=null}
"""

WENT_BACK_ON_PAUSE = """\
Media session service (0):
  Media session stack:
    media-session app.encore.player/.PlaybackService
      ownerPid=1234, ownerUid=10123
      state=PlaybackState {state=PAUSED(2), position=0, buffered position=0, speed=1.0, updated=172165, actions=0, error=null, extras=null}
"""

AUDIO = """\
Audio playback (lastly played comes first)
  piid:5 uid/pid:10123/1234 default:true active:true
    AudioPlaybackConfiguration piid:5 uid/pid:10123/1234 type:android.media.AudioTrack u/pid:10123/1234 state:started
"""


class Clock:
    """The walk's clock: the seconds it sleeps are the seconds the recorded phone moves by."""

    def __init__(self) -> None:
        self.now = 0.0

    def sleep(self, seconds: float) -> None:
        self.now += seconds

    def monotonic(self) -> float:
        return self.now


class Phone:
    """A recorded phone: adb answers from the dumps, and the media keys land on the app."""

    def __init__(self, playing: str, later: str, clock: Clock) -> None:
        self.playing = playing
        self.later = later
        self.clock = clock
        self.paused = False

    def adb(self, *args: str, binary: bool = False, timeout: float = 120) -> str:
        if args == ("shell", "dumpsys", "media_session"):
            return self.later if self.paused else self.playing
        if args == ("shell", "dumpsys", "audio"):
            return AUDIO
        if args == ("shell", "cat", "/proc/uptime"):
            # The clock PlaybackState.updated is in, in seconds: the old extrapolation read it.
            return f"{166.165 + self.clock.now:.3f} 0.00\n"
        if args == ("shell", "input", "keyevent", "KEYCODE_MEDIA_PAUSE"):
            self.paused = True
            return ""
        if args == ("shell", "input", "keyevent", "KEYCODE_MEDIA_PLAY"):
            self.paused = False
            return ""
        raise AssertionError(f"the recorded phone has no answer for {args}")


class TheMovementIsProved(unittest.TestCase):
    def walk(self, playing: str, later: str) -> None:
        clock = Clock()
        phone = Phone(playing, later, clock)
        with tempfile.TemporaryDirectory() as out, \
                mock.patch.object(walk, "adb", phone.adb), \
                mock.patch.object(walk, "time", clock), \
                mock.patch.object(walk, "OUT", Path(out)):
            walk.plays_and_moves()

    def test_a_playing_player_passes(self) -> None:
        self.walk(PLAYING_AT_START, PAUSED_AFTER_6S)

    def test_a_frozen_player_fails(self) -> None:
        with self.assertRaises(walk.Fail) as raised:
            self.walk(PLAYING_AT_START, FROZEN_ON_PAUSE)
        self.assertIn("did not move", str(raised.exception))

    def test_a_report_that_went_back_is_not_movement(self) -> None:
        with self.assertRaises(walk.Fail) as raised:
            self.walk(PLAYING_AT_START, WENT_BACK_ON_PAUSE)
        self.assertIn("did not move", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
