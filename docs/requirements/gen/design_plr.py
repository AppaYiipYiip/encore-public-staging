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
                 np_(CEDAR, "0:02", "0:14", 0.17, False, "7:09", snack=("Will play next", "app/lib/features/common/track_menu.dart:288 and app/lib/features/common/queue_words.dart:18-19"), **one),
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
                     snack=("Couldn't play Rain on Tin", f"{PE}:2103-2107 and app/lib/app/app.dart:89"), **one),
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


from replica_data import ROAD_TRIP, ROAD_TRIP_COVERS
QCAP = "design-captures/S-33/"
AFTER_CEDAR = [x[:3] for x in ROAD_TRIP[ROAD_TRIP.index(next(r for r in ROAD_TRIP if r[0] == "Cedar Smoke")) + 1:]]


def _queue(clock, upnext, scroll=0.0, labels=None, lifted=None, current=CEDAR, playing=False):
    def make(fid, dev):
        return rf.now_playing(fid, dev, *current, "0:02", "0:14", 0.17, playing, False, True, clock, repeat="one",
                              overlay=rf.queue_sheet(dev, current, upnext, playing=playing, scroll=scroll, labels=labels, lifted=lifted))
    return make


def _s33():
    out = []
    played_next = [CEDAR] + AFTER_CEDAR
    out.append(F("f-S-33-loaded", "S-33", "loaded", "today", A10, _queue("7:09", AFTER_CEDAR),
                 capture=QCAP + "loaded-from-playlist.png", dump=QCAP + "loaded-from-playlist.xml",
                 note="The Queue button of Now playing: the song playing, then “Next up”, the rest of Road trip, each with a drag handle."))
    out.append(F("f-S-33-play-next", "S-33", "loaded", "today", A10, _queue("7:09", played_next),
                 capture=QCAP + "after-play-next-one-list.png", dump=QCAP + "after-play-next-one-list.xml",
                 note="After Play next on the song playing: a second Cedar Smoke heads “Next up”, and nothing says it was added by hand and the "
                      "rest come from Road trip (the walker's F-09)."))
    out.append(F("t-S-33-play-next", "S-33", "loaded", "target", A10,
                 _queue("7:09", played_next, labels=[("Next in queue", 0), ("Next from Road trip", 1)]),
                 base="f-S-33-play-next",
                 changes=[{"nodes_added": ["Next in queue", "Next from Road trip"], "nodes_removed": ["Next up"],
                           "nodes_moved": [x[0] for x in AFTER_CEDAR], "parts_moved": ["cover"],
                           "what": "The queue says where its songs come from, as Spotify's: “Next in queue” over the songs the person added, "
                                   "then “Next from Road trip” over the rest of the list. The rows under the second header move down 36 dp.",
                           "why": "OWNER-strength: the walker's F-09 (the queue lacks its headers). WRONG: REQ-PLR-07. SPOTIFY. The inventory's own words "
                                  "for S-33 (“Next in queue”, “Next from <playlist or album>”)."}]))
    n = len(AFTER_CEDAR)
    out.append(F("f-S-33-scrolled", "S-33", "loaded", "today", A10, _queue("7:10", AFTER_CEDAR, scroll=n * 72 + 32 - (759.27 - 340.73)),
                 capture=QCAP + "scrolled-bottom.png", dump=QCAP + "scrolled-bottom.xml",
                 note="Swiped to the end of the list: 32 dp under the last song."))
    out.append(F("f-S-33-empty", "S-33", "E", "today", A10, _queue("7:31", [], current=("Bright Wire", "Marlow Park", "Slow Light")),
                 note="Built from the code (queue_sheet.dart:93-100): the last song of the list plays: “Nothing queued” and how to add "
                      "songs; Clear is gone."))
    out.append(F("f-S-33-reordering", "S-33", "reordering", "today", A10, _queue("7:09", AFTER_CEDAR, lifted="Lamp Oil"),
                 note="Built from the code (queue_sheet.dart:103-141): a song held by its handle lifts out of the list (Flutter's "
                      "ReorderableListView draws it raised) and the others make room as it moves."))
    out.append(F("f-S-33-not-ready", "S-33", "a song that is not ready", "today", A10,
                 lambda fid, dev: rf.now_playing(fid, dev, "Bright Wire", "Marlow Park", "Slow Light", "0:02", "0:14", 0.15, False, False, False,
                                                 "7:22", repeat="one", strip=rf.OFFLINE_STRIP, waiting=True,
                                                 overlay=rf.queue_sheet(dev, ("Bright Wire", "Marlow Park", "Slow Light"), [])),
                 note="Built from the code: a queue row has no state (queue_sheet.dart:176-228): a song that is not downloaded while the "
                      "phone is offline, or that the server cannot get, looks like any other; only the player, once it reaches it, says so."))
    return out


import design_lst as lst
MCAP = "design-captures/S-34/"
NP_ROWS = ["Add to Liked Songs", "Add to playlist", "Download", "Play next", "Add to queue", "Go to album", "Go to artist", "Sleep timer"]
PL_ROWS = ["Add to Liked Songs", "Add to playlist", "Download", "Remove from this playlist", "Play next", "Add to queue", "Go to album",
           "Go to artist"]
RAIN = ("Rain on Tin", "The Lanterns", "Paper Boats")
CEDAR_MINI = ("Cedar Smoke", "Quiet Harbor", "Salt and Cedar", False, 0.17)


def _menu_np(clock, quality="WAV", song=CEDAR, **kw):
    return lambda fid, dev: rf.now_playing(fid, dev, *song, "0:02", "0:14", 0.17, False, False, True, clock, repeat="one",
                                           overlay=rf.track_menu(*song, quality, NP_ROWS, dev["bottom"]), **kw)


def _menu_pl(clock, marked=False):
    return lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", clock, songs=lst.ROAD_TRIP, count=23, minutes=5,
                                        albums_for_mosaic=lst.ROAD_TRIP_COVERS, playing=CEDAR_MINI, scroll=lst.SCROLL_2,
                                        sheet_html=rf.track_menu(*RAIN, "WAV", PL_ROWS, 0, marked=marked))


def _s34():
    out = []
    out.append(F("f-S-34-from-player", "S-34", "loaded", "today", A10, _menu_np("7:09"),
                 capture=MCAP + "from-now-playing.png", dump=MCAP + "from-now-playing.xml",
                 note="“...” on Now playing: the song's own menu, with the player's Sleep timer at the end. The line under the title gives "
                      "the file's format (“WAV”: the walker's U-03)."))
    out.append(F("t-S-34-from-player", "S-34", "loaded", "target", A10, _menu_np("7:09", quality=""),
                 base="f-S-34-from-player",
                 changes=[{"nodes_resized": ["Quiet Harbor • WAV"], "nodes_added": ["Quiet Harbor"], "nodes_removed": ["Quiet Harbor • WAV"],
                           "what": "The line under the song's title names the artist only, as Spotify's; the file's format is left out of it.",
                           "why": "OWNER-strength: the walker's U-03 (“WAV” is a technical word a listener does not need). SPOTIFY."}]))
    out.append(F("f-S-34-timer-on", "S-34", "loaded", "today", A10, _menu_np("7:09"),
                 capture=MCAP + "from-now-playing-timer-on.png", dump=MCAP + "from-now-playing-timer-on.xml",
                 note="With a 30-minute sleep timer running, the row still says “Sleep timer”: the code means it to add the time left "
                      "(now_playing_screen.dart:557-559) but reads the timer once, before it has a value (see Findings)."))
    out.append(F("f-S-34-from-row", "S-34", "loaded", "today", A10, _menu_pl("7:07"),
                 capture=MCAP + "from-playlist-row-expanded.png", dump=MCAP + "from-playlist-row-expanded.xml",
                 note="“⋮” on a row of Road trip: the menu adds Remove from this playlist. It opens in the tab, so it ends at the mini player."))
    out.append(F("f-S-34-add", "S-34", "loaded", "today", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:27", playing=lst.MINI,
                                                inner=rf.add_to_playlist_sheet([("Road trip", 0)], 0)),
                 capture=MCAP + "add-to-playlist-sheet.png", dump=MCAP + "add-to-playlist-sheet.xml",
                 why_differs=lst.LIBRARY_UNDER + " The Android 10 emulator draws Road trip's generated cover near-black (the walker's F-17).",
                 note="Add to playlist: New playlist, then the playlists the person may change (here Road trip, still empty)."))
    out.append(F("f-S-34-add-empty", "S-34", "E", "today", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:27", playing=lst.MINI, inner=rf.add_to_playlist_sheet([], 0)),
                 note="Built from the code (playlist_actions.dart:216-248): no playlist yet: only New playlist."))
    out.append(F("f-S-34-offline", "S-34", "O", "today", A10,
                 lambda fid, dev: rf.now_playing(fid, dev, "Bright Wire", "Marlow Park", "Slow Light", "0:02", "0:14", 0.15, False, False, False,
                                                 "7:21", repeat="one", strip=rf.OFFLINE_STRIP, waiting=True,
                                                 overlay=rf.track_menu("Bright Wire", "Marlow Park", "Slow Light", "WAV", NP_ROWS, dev["bottom"])),
                 note="Built from the code: offline the menu looks as always (track_menu.dart has no offline state); a row that needs the "
                      "server says so in a snackbar when tapped."))
    out.append(F("f-S-34-file-missing", "S-34", "a song the server cannot get", "today", A10, _menu_pl("7:07"),
                 capture=MCAP + "from-playlist-row-file-missing.png", dump=MCAP + "from-playlist-row-file-missing.xml",
                 note="Rain on Tin's file is gone and it failed a minute before, yet the menu's line still says “The Lanterns • WAV”: "
                      "the server has not marked it (the walker's F-05)."))
    out.append(F("f-S-34-marked", "S-34", "a song the server cannot get", "today", A10, _menu_pl("7:07", marked=True),
                 note="Built from the code (track_menu.dart:169-171): once the server has marked the song, the line says “Not available on "
                      "your server”; every row stays, and Play next, Add to queue and Download say the server's sentence when tapped."))
    return out


S30CAP = "design-captures/S-30/"
S32CAP = "design-captures/S-32/"
S36CAP = "design-captures/S-36/"
S32_LINES = ["Twinkle, twinkle, little star", "How I wonder what you are", "Up above the world so high", "Like a diamond in the sky",
             "Twinkle, twinkle, little star", "How I wonder what you are", "", "Twinkle, twinkle, little star", ""]
# synced-paused.xml: the second line starts 8.36 dp under the list's top; the first is 86.08 dp tall, so it starts 77.72 dp above it:
# the list is scrolled 161.46 (its 20% padding) + 77.72 = 239.18 dp.
S32_SCROLL = 239.18


def _s30():
    """One frame: the mini player over the playlist it was opened from, as the walker's capture shows it (no dump)."""
    return [F("f-S-30-playing", "S-30", "playing", "today", A10,
              lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "7:06", songs=ROAD_TRIP, count=23, minutes=5,
                                           albums_for_mosaic=ROAD_TRIP_COVERS, playing=("Cedar Smoke", "Quiet Harbor", "Salt and Cedar", True, 0.05),
                                           current="Cedar Smoke", scroll=762.0),
              capture=S30CAP + "stuck-playing-after-skip.png",
              note="The mini player while Cedar Smoke plays over Road trip (the pause sign: playing). No dump: the walker's capture of the "
                   "stuck-playing fault (F-06), so the scroll is read off the picture.")]


def _s32():
    return [F("f-S-32-synced-paused", "S-32", "synced", "today", A10,
              lambda fid, dev: rf.lyrics(fid, dev, TWINKLE[0], TWINKLE[1], TWINKLE[2], S32_LINES, 3, "0:36", "2:31", 36 / 151, False, "7:26",
                                         S32_SCROLL),
              capture=S32CAP + "synced-paused.png", dump=S32CAP + "synced-paused.xml",
              note="Synced lyrics, paused: the active line (“Like a diamond in the sky”) in white, the lines before it at 0.42, the ones after "
                   "at 0.62, blank lines as dots.",
              why_differs="The dump matches 14 of 14 nodes within 4 dp; what differs is the edge of the 28 dp letters (Figtree drawn by the "
                          "browser, not by Flutter) and the last step of the backdrop's gradient.")]


def _s36():
    return [F("f-S-36-one-device", "S-36", "one device", "today", A10,
              lambda fid, dev: rf.now_playing(fid, dev, "Cedar Smoke", "Quiet Harbor", "Salt and Cedar", "0:02", "0:14", 0.17, False, False, True,
                                              "7:10", repeat="one", overlay=rf.devices_sheet(dev)),
              capture=S36CAP + "device-picker-one-device.png", dump=S36CAP + "device-picker-one-device.xml",
              note="The sound chip on Now playing opens Encore's own Devices sheet: where the sound goes now (This phone), Android's list one "
                   "tap away, and Your other devices saying playing elsewhere is not built yet.",
              why_differs="The sheet matches the dump (8 of 8 nodes within 4 dp); the picture differs under it: the player's backdrop fades to "
                          "the background at 85% of the height where the app's gradient has gone only 65% of the way, and the scrim darkens both.")]


SCREENS = {
    "S-30": {"rating": "KEEP",
             "reasons": [],
             "states": {"playing": ["f-S-30-playing"], "paused": "n/a: no capture yet", "B": "n/a: no capture yet",
                        "waiting for the server": "n/a: no capture yet", "cannot play": "n/a: no capture yet",
                        "another device plays": "n/a: no capture yet", "the connection strip O/U": "n/a: no capture yet"}},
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
    "S-32": {"rating": "KEEP",
             "reasons": [],
             "states": {"L": "n/a: no capture yet", "synced": ["f-S-32-synced-paused"],
                        "plain": "n/a: no capture yet", "none": "n/a: no capture yet", "O": "n/a: no capture yet"}},
    "S-33": {"rating": "KEEP+",
             "reasons": [("OWNER", "The walker's F-09: the queue lacks the headers that say where its songs come from."),
                         ("WRONG", "A song that is not ready looks like any other in the queue (queue_sheet.dart:176-228).")],
             "states": {"E": ["f-S-33-empty"], "loaded": ["f-S-33-loaded", "f-S-33-play-next", "t-S-33-play-next", "f-S-33-scrolled"],
                        "a song that is not ready": ["f-S-33-not-ready"], "reordering": ["f-S-33-reordering"]}},
    "S-34": {"rating": "KEEP+",
             "reasons": [("OWNER", "The walker's U-03: the song's line gives the file format (“WAV”)."),
                         ("WRONG", "The player's Sleep timer row does not say the time left while a timer runs (now_playing_screen.dart:557-559).")],
             "states": {"loaded": ["f-S-34-from-player", "t-S-34-from-player", "f-S-34-timer-on", "f-S-34-from-row", "f-S-34-add"],
                        "E": ["f-S-34-add-empty"], "O": ["f-S-34-offline"],
                        "a song the server cannot get": ["f-S-34-file-missing", "f-S-34-marked"]}},
    "S-36": {"rating": "KEEP",
             "reasons": [],
             "states": {"one device": ["f-S-36-one-device"], "several": "n/a: no capture yet",
                        "one is unreachable": "n/a: no capture yet", "take over": "n/a: no capture yet"}},
    "S-37": {"rating": "KEEP",
             "reasons": [],
             "states": {"loaded": "n/a: the capture is Android's share sheet, not a screen Encore draws (design-captures/S-37)",
                        "O": "n/a: no capture yet"}},
    "S-94": {"rating": "KEEP",
             "reasons": [],
             "states": {"playing": "n/a: Android's lock screen and notification, not a screen Encore draws",
                        "paused": "n/a: Android's notification, not a screen Encore draws (the capture is the shade, design-captures/S-94)",
                        "B": "n/a: no capture yet", "cannot play": "n/a: no capture yet"}},
}

FINDINGS = [
    ("S-34: with a 30-minute sleep timer running, the player's menu still says “Sleep timer” without the time left "
     "(design-captures/S-34/from-now-playing-timer-on.png); the code reads the timer once with ref.read.", "app/lib/features/player/now_playing_screen.dart:546-560"),
    ("S-31: Dawn Signal has a synced .lrc file beside it on the server (the rig's make_music.py writes one), and the Lyrics card says "
     "“No lyrics for this song”: the file is not read, while Twinkle Twinkle Little Star's lyrics (embedded) show.",
     "design-captures/S-31/paused-scrolled-lrc-not-used.json"),
    ("S-31: the line “Playing on <device>” cuts a device's name to one line; a phone's own name (Android's model name, as the Jam shows "
     "“Android SDK built for x86_64”) is often longer than the line. Built from the code, not walked.", "app/lib/features/player/playing_elsewhere_bar.dart:54-59"),
    ("S-30: after a skip the mini player showed Cedar Smoke as playing (pause sign, progress frozen) while Android's media session still "
     "said playing 4.5 hours later; the walker says it may be the emulator's audio, so the same run on a real phone is owed (the walker's F-06).",
     "design-captures/S-30/stuck-playing-after-skip.png"),
    ("S-32: the Lyrics card and screen say “No lyrics for this song” for songs whose .lrc file sits beside them on the server, and the phone "
     "asks lrclib.net itself for lyrics (against ADR-R38); Twinkle Twinkle Little Star showed lrclib's lines, more than the Host's 6-line file "
     "(the walker's F-07).", "design-captures/S-32/synced-paused.png"),
    ("S-36: “Choose another sound output” opens Android 10's Connected devices settings page, not a list of outputs; the way back is the "
     "Back key (the walker's F-11).", "design-captures/S-36/android-output-switcher.png"),
    ("S-32: the playing capture is not drawn: its lyrics (lrclib's, more lines than the Host's file) are cut by the screen, so the list "
     "cannot be read whole from the picture; only the paused capture, whose dump lists it, is a replica.",
     "design-captures/S-32/synced-playing.png"),
    ("S-37: Share hands Android only the text “Cedar Smoke by Quiet Harbor”: no link a friend could open (the walker's F-10).",
     "design-captures/S-37/share-from-now-playing.png"),
]

PAGE = rp.Page("design-plr.html", "Designs: the player (PLR)", "The player: Now playing and the screens round it",
               "The player area of build 183 rebuilt one to one from its code and checked against captures (D-87), with the changes the "
               "cards and the rules ask for.",
               _s30() + _s31() + _s32() + _s33() + _s34() + _s36(), SCREENS,
               data_words=WALKER_WORDS | set(TWINKLE_LINES) | set(S32_LINES) | {OTHER_PHONE, "Jam"},
               findings=FINDINGS, area="PLR")

if __name__ == "__main__":
    PAGE.main()
