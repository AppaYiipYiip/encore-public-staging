"""design-plr.html: the player area (PLR: Now playing S-31 and the screens round it) as replicas of build 183 checked against captures
(D-87), with the targets the cards and rules ask for.

    python design_plr.py        (from gen/): writes the page and runs its lint; exit 1 on any hole
    python replica_check.py     (from gen/, by hand; Playwright and Edge): measures every frame of every replica page
"""
import replica_frames as rf
import replica_page as rp
from replica_data import WALKER_WORDS
from replica_page import A10, F


CAP = "design-captures/S-31/"
NP = "app/lib/features/player/now_playing_screen.dart"
PE = "app/lib/playback/playback_engine.dart"
# The fractions are the dumps' (the Slider's value, “17%”): the clock under it shows whole seconds.
SCROLL = 464.73 - 289.45          # the page swiped up to the Lyrics card: the title moves from 464.73 to 289.45 (the dumps)
TWINKLE_LINES = ["Like a diamond in the sky", "Twinkle, twinkle, little star", "How I wonder what you are", "Twinkle, twinkle, little star"]
CEDAR = ("Cedar Smoke", "Quiet Harbor", "Salt and Cedar")
DAWN = ("Dawn Signal", "Marlow Park", "Slow Light")
TWINKLE = ("Twinkle Twinkle Little Star", "Super Simple Songs", "Twinkle Twinkle Little Star")
OTHER_PHONE = "sdk_gphone64_x86_64"   # the walker's second emulator (encore_api36) by its model name: no capture shows it yet


def np_(song, at, length, frac, playing, clock, has_next=True, **kw):
    return lambda fid, dev: rf.now_playing(fid, dev, *song, at, length, frac, playing, False, has_next, clock, **kw)


def _s31():
    out = []
    one = {"repeat": "one"}
    out.append(F("f-S-31-paused", "S-31", "paused", "today", A10, np_(CEDAR, "0:02", "0:14", 0.17, False, "7:08", **one),
                 capture=CAP + "paused-top.png", dump=CAP + "paused-top.xml",
                 note="Opened from the mini player, paused. Repeat is on “Repeat one” from an earlier session (the walker's U-04: the three "
                      "repeat states are hard to tell apart; on and one differ only by a small 1)."))
    out.append(F("t-S-31-paused", "S-31", "paused", "target", A10,
                 lambda fid, dev: rf.now_playing(fid, dev, *CEDAR, "0:02", "0:14", 0.17, False, False, True, "7:08", repeat="one",
                                                 artist_tap_48=True, on_dots=True),
                 base="f-S-31-paused",
                 changes=[{"nodes_resized": ["Quiet Harbor"], "nodes_moved": ["Add to Liked Songs"], "shift": {"below": "Quiet Harbor", "dy": 26},
                           "what": "The artist's name becomes a 48 dp tap target (the name is centred in it, 13 dp lower than today); the title "
                                   "row is 26 dp taller, so the heart, centred on it, sits 13 dp lower, and everything under the row moves down "
                                   "26 dp: the Lyrics card peeks 26 dp less.",
                           "why": "RULE: 48 dp tap targets (03-design-method). Today the tap target is the name's own 22 dp line "
                                  "(now_playing_screen.dart:362-392: an InkWell round the Text)."},
                          {"parts_added": ["on-dot"],
                           "what": "Shuffle and Repeat, when on, carry a 4 dp dot in the accent under the icon, as Spotify draws them; Repeat one "
                                   "keeps its 1. Off is the plain icon in onBg, all is the icon in the accent with the dot, one adds the 1.",
                           "why": "OWNER-strength: the walker's U-04 (the repeat states are hard to tell apart at a glance). SPOTIFY: the dot."}]))
    out.append(F("f-S-31-paused-scrolled", "S-31", "paused", "today", A10, np_(CEDAR, "0:02", "0:14", 0.17, False, "7:08", scroll=SCROLL, **one),
                 capture=CAP + "paused-scrolled-no-lyrics.png", dump=CAP + "paused-scrolled-no-lyrics.xml",
                 note="The page swiped up to the Lyrics card: a song with no lyrics says so, in a card of the same size (188 dp)."))
    out.append(F("f-S-31-lrc", "S-31", "paused", "today", A10, np_(DAWN, "0:04", "0:14", 0.35, False, "7:12", scroll=SCROLL, **one),
                 capture=CAP + "paused-scrolled-lrc-not-used.png", dump=CAP + "paused-scrolled-lrc-not-used.xml",
                 note="Dawn Signal has a synced .lrc file beside it on the server, and the card still says “No lyrics for this song”: "
                      "the file is not used (see Findings)."))
    out.append(F("f-S-31-synced", "S-31", "paused", "today", A10,
                 np_(TWINKLE, "0:36", "2:31", 36 / 151, False, "7:26", scroll=SCROLL, lyrics=TWINKLE_LINES, has_next=False,
                     source="Twinkle Twinkle Little Star", **one),
                 capture=CAP + "paused-scrolled-synced-lyrics.png", dump=CAP + "paused-scrolled-synced-lyrics.xml",
                 note="A song with synced lyrics: the card starts at the current line (in white) and shows the next three (at 0.65). "
                      "The last song of its queue: Next is greyed although Repeat is on (the walker's U-06)."))
    out.append(F("f-S-31-playing", "S-31", "playing", "today", A10, np_(DAWN, "0:04", "0:14", 4 / 14, True, "7:11", **one),
                 capture=CAP + "playing-top.png",
                 note="Playing: Pause in the round button. No dump: the phone cannot dump while a song plays (the walker's R-04)."))
    out.append(F("f-S-31-playing-album", "S-31", "playing", "today", A10,
                 np_(TWINKLE, "0:08", "2:31", 8 / 151, True, "7:25", lyrics=TWINKLE_LINES, has_next=False, source="Twinkle Twinkle Little Star", **one),
                 capture=CAP + "playing-top-lyrics-song.png",
                 note="Played from its album: PLAYING FROM names the album. The Lyrics card's title row peeks with its two signs."))
    out.append(F("f-S-31-play-next", "S-31", "playing", "today", A10,
                 np_(CEDAR, "0:02", "0:14", 0.17, False, "7:09", snack=("Will play next", "app/lib/features/common/track_menu.dart:286"), **one),
                 capture=CAP + "play-next-snackbar.png", dump=CAP + "play-next-snackbar.xml",
                 note="“...” > Play next on the song playing: the confirmation stands over the foot of the page."))
    out.append(F("f-S-31-buffering", "S-31", "B", "today", A10, np_(DAWN, "0:00", "0:14", 0.0, False, "7:11", loading=True, **one),
                 note="Built from the code (now_playing_screen.dart:452-459): while the song loads the round button is a spinner. No capture: "
                      "the rig's songs load at once."))
    out.append(F("f-S-31-offline", "S-31", "waiting for the server", "today", A10,
                 np_(("Bright Wire", "Marlow Park", "Slow Light"), "0:02", "0:14", 0.15, False, "7:21", strip=rf.OFFLINE_STRIP, waiting=True,
                     has_next=False, **one),
                 capture=CAP + "offline-paused.png", dump=CAP + "offline-paused.xml",
                 note="No network and a song that is not downloaded: the strip says so at the top, and the scrubber turns into a dashed line "
                      "in the warning colour with a hollow thumb until the server answers (scrubber.dart:42-48)."))
    out.append(F("f-S-31-cannot-play", "S-31", "cannot play", "today", A10,
                 np_(CEDAR, "0:00", "0:14", 0.0, False, "7:06", loading=True,
                     snack=("Couldn't play Rain on Tin", f"{PE}:2071-2075 and app/lib/app/app.dart:88"), **one),
                 note="Built from the code: Rain on Tin's file had moved away (the walker's S-30 capture); the player says “Couldn't play Rain "
                      "on Tin” in a plain snackbar, not in red (the walker's F-05), and goes on to the next song, Cedar Smoke, at once. When "
                      "several fail in a row it tries each (the walker's F-20: six in four seconds) before it gives up (playback_engine.dart:2066-2086)."))
    out.append(F("f-S-31-elsewhere", "S-31", "another device plays", "today", A10,
                 np_(DAWN, "0:04", "0:14", 4 / 14, False, "7:11", elsewhere=rf.elsewhere_bar(f"Playing on {OTHER_PHONE}", "Play here"), **one),
                 note="Built from the code (playing_elsewhere_bar.dart): another of riley's devices plays; the line under the bottom row says "
                      "where, with Play here. The device's name is the walker's second emulator's model, which no capture shows yet."))
    out.append(F("f-S-31-ended", "S-31", "ended", "today", A10,
                 np_(("Bright Wire", "Marlow Park", "Slow Light"), "0:00", "0:14", 0.0, False, "7:30", has_next=False),
                 note="Built from the code (playback_engine.dart:1905-1924): the last song of Road trip ended: the player pauses, goes back "
                      "to 0:00 of that song, and Next is greyed."))
    out.append(F("f-S-31-jam", "S-31", "a Jam song", "today", A10,
                 np_(DAWN, "0:04", "0:14", 4 / 14, True, "7:40", source="Jam", has_next=False),
                 note="Built from the code (jam_facade.dart:137-176): in a Jam the player plays the Jam's queue and says PLAYING FROM Jam; "
                      "the buttons act on the Jam for everybody."))
    return out


SCREENS = {
    "S-31": {"rating": "KEEP+",
             "reasons": [("RULE", "The artist's name is a 22 dp tap target (now_playing_screen.dart:362-392)."),
                         ("OWNER", "The walker's U-04: the repeat states are hard to tell apart; U-06: with Repeat one, Next is greyed on the "
                                   "last song."),
                         ("WRONG", "The walker's F-05 and F-20: a song that cannot play is said in a plain snackbar and the player tries the "
                                   "next songs one after another (REQ-PLY-04).")],
             "states": {"playing": ["f-S-31-playing", "f-S-31-playing-album", "f-S-31-play-next"],
                        "paused": ["f-S-31-paused", "t-S-31-paused", "f-S-31-paused-scrolled", "f-S-31-lrc", "f-S-31-synced"],
                        "B": ["f-S-31-buffering"], "waiting for the server": ["f-S-31-offline"], "cannot play": ["f-S-31-cannot-play"],
                        "another device plays": ["f-S-31-elsewhere"], "ended": ["f-S-31-ended"], "a Jam song": ["f-S-31-jam"]}},
}

FINDINGS = [
    ("S-31: Dawn Signal has a synced .lrc file beside it on the server (the rig's make_music.py writes one), and the Lyrics card says "
     "“No lyrics for this song”: the file is not read, while Twinkle Twinkle Little Star's lyrics (embedded) show.",
     "design-captures/S-31/paused-scrolled-lrc-not-used.json"),
    ("S-31: the line “Playing on <device>” cuts a device's name to one line; a phone's own name (Android's model name, as the Jam shows "
     "“Android SDK built for x86_64”) is often longer than the line. Built from the code, not walked.", "app/lib/features/player/playing_elsewhere_bar.dart:54-59"),
]

PAGE = rp.Page("design-plr.html", "Designs: the player (PLR)", "The player: Now playing and the screens round it",
               "The player area of build 183 rebuilt one to one from its code and checked against captures (D-87), with the changes the "
               "cards and the rules ask for.",
               _s31(), SCREENS, data_words=WALKER_WORDS | set(TWINKLE_LINES) | {OTHER_PHONE, "Jam"},
               findings=FINDINGS, area="PLR")

if __name__ == "__main__":
    PAGE.main()
