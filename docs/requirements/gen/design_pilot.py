"""design-pilot.html: the replica pilot (D-87): the playlist page (S-17) and Now playing (S-31) as 1:1 replicas of build 183, and one
redesigned state of each.

    python design_pilot.py      (from gen/): writes the page and runs its lint; exit 1 on any hole
    python replica_check.py     (from gen/, by hand; needs Playwright and Edge): measures every frame in a browser, compares it with
                                the capture's dump, the target with its replica, runs the visual rules; writes gen/replica-check.json

The build never opens a browser: this page's lint reads replica-check.json and fails when it is stale (a frame changed since it was
measured) or when a measured rule fails. What is checked is written on the page.
"""
import hashlib
import html
import json
import os
import re
import sys

import design_common as dc
import gen
import replica_frames as rf
import replica_page as rp
from replica_page import F, API, A10, WALK, EMU  # noqa: F401

ROAD_TRIP = [("Salt Wind", "Quiet Harbor", "Low Tide", True), ("Old Pier", "Quiet Harbor", "Low Tide", True),
             ("Gulls at Six", "Quiet Harbor", "Low Tide", True), ("Net and Rope", "Quiet Harbor", "Low Tide", True)]
# The order of the covers in the mosaic is the playlist's (most songs first, then first seen: MosaicLayout.pickCovers); the walker's
# capture shows it, and MosaicLayout.compute puts the five tiles where the capture has them.
ROAD_TRIP_COVERS = ["Slow Light", "Night Market", "Low Tide", "Paper Boats", "Salt and Cedar"]
MINI = ("Dawn Signal", "Marlow Park", "Slow Light", False, 0.73)   # the walker's mini player: the dump's progress bar says 73


def _frames():
    out = []
    # ---- S-17
    tap17 = {"mini": "f-S-31-playing"}
    out.append(F("f-S-17-empty", "S-17", "E", "today", A10,
                 rf.playlist("f-S-17-empty", A10, "Road trip", "riley", "empty", "2:27", playing=MINI, tap=tap17),
                 capture="design-captures/S-17/empty-with-mini-player.png", dump="design-captures/S-17/empty-with-mini-player.xml",
                 note="A playlist the person just made: no songs yet. The capture's generated cover is almost black (rgb 20 20 22) with grey letters, "
                      "where the code draws a green gradient (GradientFallback, hue 96 for this name); the Android 16 capture of the same state "
                      "(design-assets/captures/S-17--emu-playlist-empty.webp) draws the gradient. Not explained yet: see the report."))
    out.append(F("f-S-17-loaded", "S-17", "loaded", "today", A10,
                 rf.playlist("f-S-17-loaded", A10, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                             albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap17),
                 capture="design-captures/S-17/long-top.png", dump="design-captures/S-17/long-top.xml",
                 note="23 songs: Low Tide's four downloaded (the tick), then 19 not downloaded."))
    out.append(F("f-S-17-loading", "S-17", "L (songs not on the phone yet)", "today", A10,
                 rf.playlist("f-S-17-loading", A10, "Road trip", "riley", "loading", "2:30", count=23, playing=MINI, tap=tap17),
                 note="No capture: built from the code (detail_screens.dart:481-502). The walker could not hold the page in this state."))
    out.append(F("t-S-17-loading", "S-17", "L (songs not on the phone yet)", "target", A10,
                 rf.playlist("t-S-17-loading", A10, "Road trip", "riley", "skeleton", "2:30", count=23, playing=MINI, tap=tap17),
                 base="f-S-17-loading",
                 changes=[{"parts_removed": ["spinner"], "parts_added": ["placeholder-rows"],
                           "what": "The spinner under the header becomes rows of the real row height with no words, as many as fit (at most 8).",
                           "why": "WRONG: REQ-PLY-08 (Today WRONG: one spinner, detail_screens.dart:498-501)."}]))
    # ---- S-31
    tap31 = {}
    out.append(F("f-S-31-paused", "S-31", "paused", "today", API,
                 rf.now_playing("f-S-31-paused", API, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56", tap=tap31),
                 capture="design-assets/captures/S-31--emu-now-playing.webp",
                 note="The last song of the queue, at its start: Next is greyed. No lyrics for this song."))
    out.append(F("f-S-31-playing", "S-31", "playing", "today", API,
                 rf.now_playing("f-S-31-playing", API, "Dawn Signal", "Marlow Park", "Slow Light", "0:04", "0:14", 4 / 14, True, False, True, "8:57", tap=tap31),
                 capture="design-assets/captures/S-31--emu-now-playing-playing-and-liked.webp",
                 note="The capture's file name says liked; the picture shows the heart empty, so the replica draws it empty."))
    out.append(F("t-S-31-paused", "S-31", "paused", "target", API,
                 rf.now_playing("t-S-31-paused", API, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56",
                                artist_tap_48=True, tap=tap31),
                 base="f-S-31-paused",
                 changes=[{"nodes_resized": ["Marlow Park"], "nodes_moved": ["Add to Liked Songs"], "shift": {"below": "Marlow Park", "dy": 26},
                           "what": "The artist's name becomes a 48 dp tap target (the name is centred in it, 13 dp lower than today); the title "
                                   "row is 26 dp taller, so the heart, centred on it, sits 13 dp lower, and everything under the row moves down "
                                   "26 dp: on this phone the Lyrics card peeks 26 dp less.",
                           "why": "RULE: 48 dp tap targets (03-design-method). Today the tap target is the name's own 22 dp line "
                                  "(now_playing_screen.dart:360-391: an InkWell round the Text)."}]))
    return out


SCREENS = {
    "S-17": {"rating": "KEEP+", "reasons": [("WRONG", "REQ-PLY-08: the songs-loading state is one spinner (detail_screens.dart:498-501).")],
             "states": {"E": ["f-S-17-empty"], "loaded": ["f-S-17-loaded"], "L (songs not on the phone yet)": ["f-S-17-loading", "t-S-17-loading"]}},
    "S-31": {"rating": "KEEP+", "reasons": [("RULE", "The artist's name is a 22 dp tap target (now_playing_screen.dart:360-391).")],
             "states": {"paused": ["f-S-31-paused", "t-S-31-paused"], "playing": ["f-S-31-playing"]}},
}

PILOT = rp.Page("design-pilot.html", "Designs: the replica pilot", "Replica pilot: the playlist page and Now playing",
                "Two screens of build 183 rebuilt one to one from their code and checked against captures of the real app (D-87), with one "
                "redesigned state each: the method every area page follows.",
                _frames(), SCREENS, data_words={"Road trip", "riley", "Sunday drive", "sara", "RT", "SD"})

if __name__ == "__main__":
    PILOT.main()
