"""design-lst.html: the lists area (LST: Liked Songs S-15, a playlist S-17, an album S-18, the Create menu S-22) as replicas of build 183
checked against the walker's captures (D-87), with the targets the cards and rules ask for.

    python design_lst.py        (from gen/): writes the page and runs its lint; exit 1 on any hole
    python replica_check.py     (from gen/, by hand; Playwright and Edge): measures every frame of every replica page
"""
import replica_frames as rf
import replica_page as rp
from replica_data import MINI, ROAD_TRIP, ROAD_TRIP_COVERS, WALKER_WORDS
from replica_page import A10, F

CAP = "design-captures/S-17/"
CM = "app/lib/features/common/collection_menu.dart"
PE = "app/lib/playback/playback_engine.dart"
PA = "app/lib/features/common/playlist_actions.dart"
DL = "app/lib/domain/download_line.dart"
TYPED = {"har", "zzqx"}   # what the walker typed into Find in playlist
SCROLL_1 = 651.64 - 131.27   # long-top.xml: Salt Wind's row starts 539.64 dp down, so Gulls at Six's at 651.64; long-scrolled-1.xml: 131.27
SCROLL_2 = SCROLL_1 + 355.27 - 114.0   # cannot-play-tapped-1s.png (no dump): Lantern Row's cover starts 118 dp down, its row 4 dp above


def _s17():
    out = []
    tap = {"mini": "design-plr.html#f-S-31-playing"}
    out.append(F("f-S-17-empty", "S-17", "E", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "empty", "2:27", playing=MINI, tap=tap),
                 capture=CAP + "empty-with-mini-player.png", dump=CAP + "empty-with-mini-player.xml",
                 note="A playlist the person just made: no songs yet.",
                 why_differs="The walker's Android 10 emulator draws the generated cover almost black (rgb 20 20 22) where the code draws a "
                             "gradient (GradientFallback, hue 96 for this name); the same kind of playlist on the Android 16 emulator draws the "
                             "gradient (design-captures/S-17/empty-reopened-api36.png), so the black is that emulator's drawing, not the app's, "
                             "and the replica draws the code's gradient."))
    out.append(F("f-S-17-loaded", "S-17", "loaded", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap),
                 capture=CAP + "long-top.png", dump=CAP + "long-top.xml",
                 note="23 songs: Low Tide's four downloaded (the tick), then 19 not downloaded."))
    out.append(F("t-S-17-loaded", "S-17", "loaded", "target", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap, whole_covers=True),
                 base="f-S-17-loaded",
                 changes=[{"what": "The cover is four whole album covers in a 2 x 2 grid when the playlist has four albums or more, and the "
                                   "first album's cover alone when it has fewer; no tile crops a cover to a strip.",
                           "why": "OWNER-strength (the walker's U-01, 2026-12-10-walk-findings.txt): with five albums today's golden mosaic "
                                  "(mosaic_layout.dart:20-75, cover_art.dart:290-318) gives unequal tiles and crops one square cover to a "
                                  "narrow strip (Salt and Cedar in long-top.png and long-top-api36.png), so that cover is no longer "
                                  "recognisable. The letters on the tiles are the rig's own cover pictures (make_music.py; the walker's F-08), "
                                  "not text the app draws. SPOTIFY: a playlist's cover is four whole covers. Today's layout is ADR-024 "
                                  "(R-09): the change needs the lead's ruling (Findings)."}]))
    out.append(F("f-S-17-scrolled", "S-17", "loaded", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap, scroll=SCROLL_1, current="Dawn Signal"),
                 capture=CAP + "long-scrolled-1.png", dump=CAP + "long-scrolled-1.xml",
                 note=f"Scrolled {SCROLL_1:g} dp (from the dumps: Gulls at Six is 651.64 dp down at the top and 131.27 dp down here): the "
                      "header has shrunk to its bar, which takes the album colour and the playlist's name.",
                 why_differs="Rows, words and colours match under the overlay (18 of 18 nodes within 4 dp); what differs is the edge of "
                             "the letters, drawn by the browser and not by Flutter, over a page of many short words."))
    # ---- editing: the playlist's own menu (Rename, Delete) is what the build offers to edit a playlist
    out.append(F("f-S-17-editing", "S-17", "editing", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "empty", "2:27", playing=MINI, tap=tap,
                                              sheet_html=rf.sheet("Road trip", f"{CM}:89-94", [
                                                  ("edit_outlined", "Rename playlist", f"{CM}:122-130"),
                                                  ("delete_outline_rounded", "Delete playlist", f"{CM}:131-143")], 0)),
                 capture=CAP + "empty-more-options.png", dump=CAP + "empty-more-options.xml",
                 note="The page's ⋮ opens the playlist's menu: Rename and Delete are how the build edits a playlist (a song leaves it from the "
                      "song's own menu, S-34). The sheet opens in the shell's navigator, so the mini player and the bar stay under it, "
                      "uncovered and tappable (the walker's U-05 says the same of the Create sheet).",
                 why_differs="The capture's cover is the Android 10 emulator's near-black gradient (the walker's F-17), under the scrim."))
    # ---- O: offline
    off_mini = ("Bright Wire", "Marlow Park", "Slow Light", False, 0.15)
    out.append(F("f-S-17-offline", "S-17", "O", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "7:22", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=off_mini, tap=tap, scroll=SCROLL_1, offline=True),
                 capture=CAP + "offline-scrolled-1.png", dump=CAP + "offline-scrolled-1.xml",
                 note="No network: the four downloaded songs play; every other row is at 0.45 with “Not downloaded” and a cloud."))
    out.append(F("f-S-17-offline-tap", "S-17", "O", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "7:24", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=off_mini[:4] + (0.0,), tap=tap, scroll=SCROLL_1,
                                              offline=True, sheet_html=rf.snackbar("Not downloaded. Connect to play it.", f"{PE}:1419")),
                 capture=CAP + "offline-tap-not-downloaded.png", dump=CAP + "offline-tap-not-downloaded.xml",
                 note="A tap on a song that is not downloaded, offline: the app says why and plays nothing."))
    # ---- a song that cannot play (the walker moved Rain on Tin's file away: F-05)
    pb_mini = ("Rain on Tin", "The Lanterns", "Paper Boats", False, 0.73)
    out.append(F("f-S-17-cannot-play", "S-17", "a song that cannot play", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:31", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=pb_mini, tap=tap, scroll=SCROLL_2,
                                              current="Rain on Tin", mini_loading=True),
                 capture=CAP + "cannot-play-tapped-1s.png",
                 note="A second after the tap on a song whose file is gone: it is the current song (the accent) and the mini player waits. "
                      "About 8 s later the app moves to the next song with no word and no mark (the walker's F-05). The capture has no dump: "
                      "the walker's tool cannot dump while a song is loading.",
                 why_differs="No dump, so the scroll is read off the picture (to the pixel) and the spinner turns; the rows, words and colours "
                             "match under the overlay."))
    out.append(F("t-S-17-cannot-play", "S-17", "a song that cannot play", "target", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:31", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=pb_mini, tap=tap, scroll=SCROLL_2,
                                              current="Rain on Tin", mini_loading=True,
                                              failed=("Rain on Tin", "Couldn't play Rain on Tin", f"{PE}:2073")),
                 base="f-S-17-cannot-play",
                 changes=[{"what": "When the song fails, its row says so in red in the artist's place, with the sentence the player already "
                                   "makes (“Couldn't play Rain on Tin”, or the server's reason after a colon), and keeps it while the list is open.",
                           "why": "WRONG: REQ-PLY-04's table (“It failed just now and may pass: red subtitle, the failure's own sentence”); "
                                  "today the sentence is made (playback_engine.dart:2069-2075) but no row shows it (the walker's F-05)."}]))
    # ---- a song the server already knows it cannot get
    out.append(F("f-S-17-marked", "S-17", "a song the server already knows it cannot get", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:31", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap, scroll=SCROLL_2,
                                              marked={"Rain on Tin"}),
                 note="Built from the code (widgets.dart:189-347, detail_screens.dart:155-207): the rig's server had not marked a song when "
                      "the walker passed, so there is no capture. The row is grey, its cover at 0.6, with “Not available on your server”."))
    # ---- downloading and a stopped download (no capture: the rig's downloads finish in a moment)
    dl_line = rf.stage_line("Downloading to this phone · 6 of 23", f"{DL}:320", 6 / 23, 1.0, button=("Stop", "Stop the download"))
    out.append(F("f-S-17-downloading", "S-17", "downloading", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap, dl=("downloading", 6, 23),
                                              extra_lines=dl_line),
                 note="Built from the code (download_status.dart:137-230, download_line.dart:320, download_button.dart:110-210): the "
                      "server has every song and the phone has 6 of 23. Stop stands under the bar."))
    st_line = rf.stage_line("Stopped · 4 of 23 on this phone", f"{DL}:264", 4 / 23, 4 / 23, stopped=True, button=("Resume", "Resume the download"))
    out.append(F("f-S-17-stopped", "S-17", "a stopped download", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap, dl=("stopped", 4, 23),
                                              extra_lines=st_line),
                 note="Built from the code (download_line.dart:255-276, download_status.dart:205-215, download_button.dart:134-139): the "
                      "person pressed Stop with 4 songs on the phone; the bar is grey, Resume takes Stop's place, the button shows a pause mark."))
    # ---- C: an edit refused
    out.append(F("f-S-17-refused", "S-17", "C", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                                              albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap,
                                              sheet_html=rf.snackbar('"Road trip" cannot be changed', f"{PA}:185-190")),
                 note="Built from the code (playlist_actions.dart:178-190): when the server refuses to add songs, the screen where the person "
                      "added them says so; drawn here over the playlist. No capture: the rig's server accepts every edit."))
    # ---- find in a playlist
    cs_mini = ("Cedar Smoke", "Quiet Harbor", "Salt and Cedar", False, 0.17)
    har = [r for r in ROAD_TRIP if "har" in (r[0] + " " + r[1]).lower()]
    for fid_, q, rows, cap, note in [
            ("f-S-17-find-open", "", ROAD_TRIP, "find-open-empty", "Find in playlist tapped: the field takes the top, the keyboard opens and every song is listed."),
            ("f-S-17-find-har", "har", har, "find-typed-har", "“har” typed: the songs whose title, artist or album match (Quiet Harbor's, Harbour Light)."),
            ("f-S-17-find-none", "zzqx", [], "find-no-match", "Nothing matches: the page says so in the list's own words.")]:
        out.append(F(fid_, "S-17", "find in a playlist", "today", A10,
                     (lambda q, rows: lambda fid, dev: rf.find_page(fid, dev, "Find in playlist", q, rows, "7:07", playing=cs_mini,
                                                                    current="Cedar Smoke", no_results_in="this playlist" if not rows else None,
                                                                    keyboard_top=510.18))(q, rows),
                     capture=CAP + cap + ".png", dump=CAP + cap + ".xml", note=note,
                     why_differs="The phone's keyboard is drawn as a plain block: it is the phone's, not the app's."))
    out.append(F("f-S-17-loading", "S-17", "L (songs not on the phone yet)", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "loading", "2:30", count=23, playing=MINI, tap=tap),
                 note="Built from the code (detail_screens.dart:481-502): the walker could not hold the page in this state."))
    out.append(F("t-S-17-loading", "S-17", "L (songs not on the phone yet)", "target", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Road trip", "riley", "skeleton", "2:30", count=23, playing=MINI, tap=tap),
                 base="f-S-17-loading",
                 changes=[{"parts_removed": ["spinner"], "parts_added": ["placeholder-rows"],
                           "what": "The spinner under the header becomes rows of the real row height with no words, as many as fit (at most 8).",
                           "why": "WRONG: REQ-PLY-08 (Today WRONG: one spinner, detail_screens.dart:498-501)."}]))
    return out


CATALOGUE = {"I'm a Little Train", "Apples and Bananas", "Super Simple Songs", "IA"}   # the catalogue's, seen on the rig (design-captures/S-19); IA: the monogram the app makes of the first
CATALOGUE_NOTE = ("The rig's catalogue is off, so no capture shows this state: the release and songs are ones the catalogue gave on the "
                  "rig (design-captures/S-19), standing for any; the catalogue's cover picture is drawn as the app's own fallback; "
                  "the songs' lengths, which the catalogue gives, are left out because none was seen.")
LOW_TIDE = [(t, "Quiet Harbor", True) for t in ("Salt Wind", "Old Pier", "Gulls at Six", "Net and Rope")]
CAP18 = "design-captures/S-18/"


def _s18():
    out = []
    tap = {"mini": "design-plr.html#f-S-31-playing"}
    out.append(F("f-S-18-loaded", "S-18", "loaded", "today", A10,
                 lambda fid, dev: rf.album(fid, dev, "Low Tide", "Quiet Harbor", 2022, [(t, a, False) for t, a, _ in LOW_TIDE], 1, "2:29",
                                           playing=MINI, tap=tap),
                 capture=CAP18 + "loaded-not-downloaded.png", dump=CAP18 + "loaded-not-downloaded.xml",
                 note="An album of the library, not downloaded: numbered rows, the artist as a 48 dp tap target, the year, songs and time."))
    out.append(F("f-S-18-downloaded", "S-18", "loaded", "today", A10,
                 lambda fid, dev: rf.album(fid, dev, "Low Tide", "Quiet Harbor", 2022, LOW_TIDE, 1, "2:29", playing=MINI, tap=tap,
                                           dl=("complete", 4, 4)),
                 capture=CAP18 + "downloaded.png", dump=CAP18 + "downloaded.xml",
                 note="The same album downloaded: the button is a filled accent disc and every row has the tick."))
    out.append(F("f-S-18-downloaded-scrolled", "S-18", "loaded", "today", A10,
                 lambda fid, dev: rf.album(fid, dev, "Low Tide", "Quiet Harbor", 2022, LOW_TIDE, 1, "2:29", playing=MINI, tap=tap,
                                           dl=("complete", 4, 4), scroll=347.64 - 191.27),
                 capture=CAP18 + "downloaded-scrolled.png", dump=CAP18 + "downloaded-scrolled.xml",
                 note="Scrolled 156.37 dp (the title is 347.64 dp down at the top, 191.27 here): the cover shrinks to 0.83 of its size and "
                      "fades; the four songs fit above the mini player."))
    tw_mini = ("Bright Wire", "Marlow Park", "Slow Light", False, 0.15)
    out.append(F("f-S-18-offline", "S-18", "O", "today", A10,
                 lambda fid, dev: rf.album(fid, dev, "Twinkle Twinkle Little Star", "Super Simple Songs", None,
                                           [("Twinkle Twinkle Little Star", "Super Simple Songs", False)], 3, "7:22", playing=tw_mini, tap=tap,
                                           offline=True),
                 capture=CAP18 + "offline-not-downloaded.png", dump=CAP18 + "offline-not-downloaded.xml",
                 note="No network: the album's one song is not downloaded, so its row is at 0.45 with “Not downloaded” and a cloud."))
    out.append(F("f-S-18-loading", "S-18", "L", "today", A10,
                 lambda fid, dev: rf.placeholder_page(fid, dev, "album", "app/lib/features/detail/detail_screens.dart:255", False, "2:29", playing=MINI, tap=tap),
                 note="Built from the code (widgets.dart:503-521): the album is not on the phone yet and the phone is looking."))
    out.append(F("f-S-18-missing", "S-18", "L", "today", A10,
                 lambda fid, dev: rf.placeholder_page(fid, dev, "album", "app/lib/features/detail/detail_screens.dart:255", True, "2:29", playing=MINI, tap=tap),
                 note="Built from the code: the phone looked, waited 4 s, and the album is not there."))
    return out


LS = "app/lib/features/library/library_screen.dart"
CAP22 = "design-captures/S-22/"
LIBRARY_UNDER = ("The page under the scrim is Your Library (S-14), whose replica is drawn with the browse area (BRW); here the page under it "
                 "is left plain, so the picture differs there and only there.")


def _s22():
    out = []
    tap = {"mini": "design-plr.html#f-S-31-playing"}
    items = [("playlist_add_rounded", "New playlist", f"{LS}:288-289", "Start empty and add songs as you go.", f"{LS}:290"),
             ("move_to_inbox_rounded", "Import from Spotify or YouTube Music", f"{LS}:297-298", "Paste a playlist or artist link.", f"{LS}:299")]
    out.append(F("f-S-22-menu", "S-22", "the menu open", "today", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:26", inner=rf.sheet(None, None, items, 0, end_gap=8), playing=MINI, tap=tap),
                 capture=CAP22 + "menu-open.png", dump=CAP22 + "menu-open.xml",
                 note="The “+” of Your Library opens the Create sheet: New playlist and Import. It opens in the shell's navigator, so the mini "
                      "player and the bar stay uncovered and tappable under it (the walker's U-05).",
                 why_differs=LIBRARY_UNDER))
    out.append(F("t-S-22-menu", "S-22", "the menu open", "target", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:26", overlay=rf.sheet(None, None, items, dev["bottom"], end_gap=8), playing=MINI,
                                                tap=tap),
                 base="f-S-22-menu",
                 changes=[{"nodes_removed": ["Now playing: Dawn Signal, Marlow Park. Open player", "Play", "73", "Home", "Search", "Your Library"],
                           "nodes_resized": ["Scrim"], "nodes_moved": ["Dismiss", "New playlist", "Import from Spotify or YouTube Music"],
                           "parts_moved": ["sheet"],
                           "what": "The Create sheet opens over the whole app, as a sheet of the root navigator: the scrim covers the mini player "
                                   "and the bar too, and the sheet rises from the foot of the screen.",
                           "why": "OWNER-strength: the walker's U-05 (the tab bar stays tappable under the scrim, so a tap meant to close the "
                                  "sheet changes tab). RULE: one modal layer at a time. showEncoreSheet already takes useRootNavigator "
                                  "(encore_sheet.dart:14 and 21); library_screen.dart:280-281 does not pass it."}]))
    dsrc = (f"{PA}:37", f"{PA}:89", f"{PA}:95", f"{PA}:39")
    out.append(F("f-S-22-naming", "S-22", "naming", "today", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:26", playing=MINI, tap=tap, keyboard_top=510.18,
                                                overlay=rf.name_dialog(dev, "New playlist", "", "Playlist name", "Create", 510.18, dsrc)),
                 capture=CAP22 + "naming-empty-keyboard.png", dump=CAP22 + "naming-empty-keyboard.xml",
                 note="New playlist tapped: the dialog asks for a name, the keyboard opens.",
                 why_differs=LIBRARY_UNDER + " The keyboard is the phone's, drawn as a plain block."))
    out.append(F("f-S-22-naming-typed", "S-22", "naming", "today", A10,
                 lambda fid, dev: rf.shell_page(fid, dev, "2:26", playing=MINI, tap=tap, keyboard_top=510.18,
                                                overlay=rf.name_dialog(dev, "New playlist", "Road trip", "Playlist name", "Create", 510.18, dsrc)),
                 capture=CAP22 + "naming-typed.png", dump=CAP22 + "naming-typed.xml",
                 note="A name typed.",
                 why_differs=LIBRARY_UNDER + " The keyboard is the phone's, drawn as a plain block."))
    tt_mini = ("Twinkle Twinkle Little Star", "Super Simple Songs", "Twinkle Twinkle Little Star", False, 0.39)
    out.append(F("f-S-22-created", "S-22", "created", "today", A10,
                 lambda fid, dev: rf.playlist(fid, dev, "Empty for now", "riley", "empty", "7:27", playing=tt_mini, tap=tap),
                 capture="design-captures/S-17/empty-new.png", dump="design-captures/S-17/empty-new.xml",
                 note="Create opens the new playlist at once (playlist_actions.dart:113-130, open: true): the empty playlist page (S-17, E).",
                 why_differs="The Android 10 emulator draws the generated cover near-black (the walker's F-17); the replica draws the code's gradient."))
    return out


LIKED = [("Dawn Signal", "Marlow Park", "Slow Light", False)]
LIKED_NOTE = (" The rig's Liked Songs holds one song (Your Library says “Playlist • 1 song”, design-captures/S-14) that no capture names: "
              "Dawn Signal stands for it. Built from the code: the walker has not opened Liked Songs yet.")


def _s15():
    out = []
    tap = {"mini": "design-plr.html#f-S-31-playing"}
    out.append(F("f-S-15-empty", "S-15", "E", "today", A10,
                 lambda fid, dev: rf.liked(fid, dev, "empty", "2:30", playing=MINI, tap=tap),
                 note="Nothing liked yet: the page says how to like a song (detail_screens.dart:863-870). Built from the code."))
    out.append(F("f-S-15-loaded", "S-15", "loaded", "today", A10,
                 lambda fid, dev: rf.liked(fid, dev, "loaded", "2:30", songs=LIKED, playing=MINI, tap=tap, current="Dawn Signal"),
                 note="The liked songs, newest first, with Find in Liked Songs above the buttons." + LIKED_NOTE))
    out.append(F("f-S-15-offline", "S-15", "O", "today", A10,
                 lambda fid, dev: rf.liked(fid, dev, "loaded", "7:22", songs=LIKED, playing=("Bright Wire", "Marlow Park", "Slow Light", False, 0.15),
                                           tap=tap, offline=True),
                 note="No network: a liked song that is not downloaded is at 0.45 with “Not downloaded” and a cloud." + LIKED_NOTE))
    out.append(F("f-S-15-marked", "S-15", "a liked song the server cannot get", "today", A10,
                 lambda fid, dev: rf.liked(fid, dev, "loaded", "2:30", songs=LIKED, playing=MINI, tap=tap, marked={"Dawn Signal"}),
                 note="The server has tried and cannot get the song: the row is grey with “Not available on your server” (N-13)." + LIKED_NOTE))
    out.append(F("f-S-15-find", "S-15", "find in Liked Songs", "today", A10,
                 lambda fid, dev: rf.find_page(fid, dev, "Find in Liked Songs", "", LIKED, "2:30", playing=MINI, current="Dawn Signal",
                                               keyboard_top=510.18),
                 note="Find in Liked Songs tapped: the same finding page as a playlist's, naming the list (playlist_find.dart:15)." + LIKED_NOTE))
    out.append(F("f-S-15-find-none", "S-15", "find in Liked Songs", "today", A10,
                 lambda fid, dev: rf.find_page(fid, dev, "Find in Liked Songs", "zzqx", [], "2:30", playing=MINI, no_results_in="Liked Songs",
                                               keyboard_top=510.18),
                 note="Nothing matches: the words name Liked Songs." + LIKED_NOTE))
    # ---- the catalogue (the rig's catalogue is off: built from the code with names the walker's captures show from it, S-19)
    tt_mini = ("Bright Wire", "Marlow Park", "Slow Light", False, 0.15)
    out.append(F("f-S-18-partly", "S-18", "partly on the server", "today", A10,
                 lambda fid, dev: rf.album(fid, dev, "Twinkle Twinkle Little Star", "Super Simple Songs", None,
                                           [("Twinkle Twinkle Little Star", "Super Simple Songs", False)], 3, "7:25", playing=tt_mini, tap=tap,
                                           gap_count=(1, 2), missing=["Apples and Bananas"]),
                 note="Built from the code (detail_screens.dart:241-358, album_gap.dart): the catalogue knows the album has songs the library "
                      "lacks; they follow under “Not in your library”, each a tap away. " + CATALOGUE_NOTE))
    out.append(F("f-S-18-catalogue", "S-18", '"not on your server yet"', "today", A10,
                 lambda fid, dev: rf.catalogue_album(fid, dev, "I'm a Little Train", "Super Simple Songs", 2026, "Single",
                                                     ["I'm a Little Train"], "7:25", playing=tt_mini, tap=tap),
                 note="Built from the code (catalogue_screens.dart:290-453, an Encore server with the catalogue on): a release the server does "
                      "not have; a tap plays a song and the server gets it. " + CATALOGUE_NOTE))
    out.append(F("f-S-18-catalogue-marked", "S-18", "a catalogue song the server cannot get", "today", A10,
                 lambda fid, dev: rf.catalogue_album(fid, dev, "I'm a Little Train", "Super Simple Songs", 2026, "Single",
                                                     ["I'm a Little Train"], "7:25", playing=tt_mini, tap=tap, marked={"I'm a Little Train"}),
                 note="The server has tried and cannot get the song: its row is grey with “Not available on your server”. " + CATALOGUE_NOTE))
    return out


SCREENS = {
    "S-17": {"rating": "KEEP+", "reasons": [
        ("WRONG", "REQ-PLY-08: the songs-loading state is one spinner (detail_screens.dart:498-501)."),
        ("OWNER", "The walker's U-01: with five albums the mosaic crops one cover to a strip (mosaic_layout.dart:20-75)."),
        ("WRONG", "The walker's F-05: a song whose file is gone is never marked red; the app skips it with no word (S-17's inventory "
                  "state “a song that cannot play”)."),
        ("OWNER", "The walker's F-12: on a 807 dp tall phone the empty playlist's “Find songs” button is below the fold, behind the mini player.")],
        "states": {"E": ["f-S-17-empty"], "loaded": ["f-S-17-loaded", "t-S-17-loaded", "f-S-17-scrolled"], "editing": ["f-S-17-editing"],
                   "C": ["f-S-17-refused"], "O": ["f-S-17-offline", "f-S-17-offline-tap"],
                   "a song that cannot play": ["f-S-17-cannot-play", "t-S-17-cannot-play"],
                   "a song the server already knows it cannot get": ["f-S-17-marked"],
                   "downloading": ["f-S-17-downloading"], "a stopped download": ["f-S-17-stopped"],
                   "find in a playlist": ["f-S-17-find-open", "f-S-17-find-har", "f-S-17-find-none"],
                   "L (songs not on the phone yet)": ["f-S-17-loading", "t-S-17-loading"]}},
}

SCREENS["S-18"] = {
    "rating": "KEEP", "reasons": [],
    "states": {"loaded": ["f-S-18-loaded", "f-S-18-downloaded", "f-S-18-downloaded-scrolled"], "O": ["f-S-18-offline"],
               "L": ["f-S-18-loading", "f-S-18-missing"], "partly on the server": ["f-S-18-partly"],
               '"not on your server yet"': ["f-S-18-catalogue"], "a catalogue song the server cannot get": ["f-S-18-catalogue-marked"]}}

SCREENS["S-22"] = {
    "rating": "KEEP+", "reasons": [("OWNER", "The walker's U-05: the Create sheet leaves the mini player and the tab bar tappable under its scrim.")],
    "states": {"closed": "n/a: the menu closed is Your Library (S-14) as it stands, drawn with the browse area (BRW)",
               "the menu open": ["f-S-22-menu", "t-S-22-menu"], "naming": ["f-S-22-naming", "f-S-22-naming-typed"],
               "refused": "n/a: no card says what a refused or taken name says, and the build accepts any name (playlist_actions.dart:113-130); "
                          "a card is proposed in Findings",
               "created": ["f-S-22-created"]}}

SCREENS["S-15"] = {
    "rating": "KEEP", "reasons": [],
    "states": {"E": ["f-S-15-empty"], "loaded": ["f-S-15-loaded"], "O": ["f-S-15-offline"],
               "a liked song the server cannot get": ["f-S-15-marked"], "find in Liked Songs": ["f-S-15-find", "f-S-15-find-none"]}}

FINDINGS = [
    ("S-22 “refused (34)”: no card says what the app says when a playlist name is refused or taken; the build accepts any name. "
     "Proposed card: the name dialog stays open and says why under the field, in the server's words.", "playlist_actions.dart:20-140"),
    ("The mosaic change contradicts ADR-024 (R-09), the golden mosaic: the lead decides whether the RULE item stands.",
     "mosaic_layout.dart:1-15 cites R-09 and ADR-024; the walker's U-01 (long-top.png, long-top-api36.png)."),
]

PAGE = rp.Page("design-lst.html", "Designs: lists (LST)", "Lists: Liked Songs, a playlist, an album, Create",
               "The lists area of build 183 rebuilt one to one from its code and checked against the walker's captures (D-87), with the "
               "changes the cards and the rules ask for.",
               _s15() + _s17() + _s18() + _s22(), SCREENS, data_words=WALKER_WORDS | TYPED | CATALOGUE, findings=FINDINGS, area="LST")

if __name__ == "__main__":
    PAGE.main()
