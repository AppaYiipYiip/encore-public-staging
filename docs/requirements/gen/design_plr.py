"""design-plr.html: the player area (PLR: Now playing S-31 and the screens round it) as replicas of build 183 checked against captures
(D-87), with the targets the cards and rules ask for.

    python design_plr.py        (from gen/): writes the page and runs its lint; exit 1 on any hole
    python replica_check.py     (from gen/, by hand; Playwright and Edge): measures every frame of every replica page
"""
import replica_frames as rf
import replica_page as rp
from replica_data import WALKER_WORDS
from replica_page import API, F


def _s31():
    out = []
    out.append(F("f-S-31-paused", "S-31", "paused", "today", API,
                 lambda fid, dev: rf.now_playing(fid, dev, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56"),
                 capture="design-assets/captures/S-31--emu-now-playing.webp",
                 note="The last song of the queue, at its start: Next is greyed. No lyrics for this song."))
    out.append(F("f-S-31-playing", "S-31", "playing", "today", API,
                 lambda fid, dev: rf.now_playing(fid, dev, "Dawn Signal", "Marlow Park", "Slow Light", "0:04", "0:14", 4 / 14, True, False, True, "8:57"),
                 capture="design-assets/captures/S-31--emu-now-playing-playing-and-liked.webp",
                 note="The capture's file name says liked; the picture shows the heart empty, so the replica draws it empty."))
    out.append(F("t-S-31-paused", "S-31", "paused", "target", API,
                 lambda fid, dev: rf.now_playing(fid, dev, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56",
                                                 artist_tap_48=True),
                 base="f-S-31-paused",
                 changes=[{"nodes_resized": ["Marlow Park"], "nodes_moved": ["Add to Liked Songs"], "shift": {"below": "Marlow Park", "dy": 26},
                           "what": "The artist's name becomes a 48 dp tap target (the name is centred in it, 13 dp lower than today); the title "
                                   "row is 26 dp taller, so the heart, centred on it, sits 13 dp lower, and everything under the row moves down "
                                   "26 dp: on this phone the Lyrics card peeks 26 dp less.",
                           "why": "RULE: 48 dp tap targets (03-design-method). Today the tap target is the name's own 22 dp line "
                                  "(now_playing_screen.dart:360-391: an InkWell round the Text)."}]))
    return out


SCREENS = {
    "S-31": {"rating": "KEEP+", "reasons": [("RULE", "The artist's name is a 22 dp tap target (now_playing_screen.dart:360-391).")],
             "states": {"paused": ["f-S-31-paused", "t-S-31-paused"], "playing": ["f-S-31-playing"]}},
}

PAGE = rp.Page("design-plr.html", "Designs: the player (PLR)", "The player: Now playing and the screens round it",
               "The player area of build 183 rebuilt one to one from its code and checked against captures (D-87), with the changes the "
               "cards and the rules ask for.",
               _s31(), SCREENS, data_words=WALKER_WORDS, area="PLR")

if __name__ == "__main__":
    PAGE.main()
