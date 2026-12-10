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


SCREENS = {
    "S-17": {"rating": "KEEP+", "reasons": [
        ("WRONG", "REQ-PLY-08: the songs-loading state is one spinner (detail_screens.dart:498-501)."),
        ("OWNER", "The walker's U-01: with five albums the mosaic crops one cover to a strip (mosaic_layout.dart:20-75)."),
        ("WRONG", "The walker's F-05: a song whose file is gone is never marked red; the app skips it with no word (S-17's inventory "
                  "state “a song that cannot play”)."),
        ("OWNER", "The walker's F-12: on a 807 dp tall phone the empty playlist's “Find songs” button is below the fold, behind the mini player.")],
        "states": {"E": ["f-S-17-empty"], "loaded": ["f-S-17-loaded", "t-S-17-loaded"],
                   "L (songs not on the phone yet)": ["f-S-17-loading", "t-S-17-loading"]}},
}

FINDINGS = [
    ("The mosaic change contradicts ADR-024 (R-09), the golden mosaic: the lead decides whether the RULE item stands.",
     "mosaic_layout.dart:1-15 cites R-09 and ADR-024; the walker's U-01 (long-top.png, long-top-api36.png)."),
]

PAGE = rp.Page("design-lst.html", "Designs: lists (LST)", "Lists: Liked Songs, a playlist, an album, Create",
               "The lists area of build 183 rebuilt one to one from its code and checked against the walker's captures (D-87), with the "
               "changes the cards and the rules ask for.",
               _s17(), SCREENS, data_words=WALKER_WORDS, findings=FINDINGS, area="LST")

if __name__ == "__main__":
    PAGE.main()
