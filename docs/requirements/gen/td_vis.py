"""td-vis.html: the technical design of how it looks (REQ-VIS): Home filled, one colour per missing cover, Browse all from the
library, the artist page's Popular from plays, the last row clear of the mini player, the admin Home in cards, the first-run frame,
the Welcome page's one way in, the four-size check and where every picture comes from. python td_vis.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
AT = "app/test/"
S = "server/encore_server/encore_server/"
W = S + "web/"
WALK = "030984a041a7a4f321b114eb79cd61904d3f14d8"
CAP = "docs/requirements/design-captures/S-10/loaded-owner-evening.json"

faults = []
faults.append('<div class="td-fault" id="f-browse">' + h3("F1 · Browse all shows the catalogue’s fixed genres, not the library’s (" + rq("REQ-VIS-04") + ")") + p(
    "The grid is built from a fixed list (" + cite(A + "features/search/search_screen.dart", 246, "itemCount: kCatalogueGenres.length,") + ", " + cite(A + "data/catalogue/catalogue_models.dart", 150, "kCatalogueGenres = [") +
    "), while the phone already holds each song’s and album’s genre (" + cite(A + "data/db/tables.dart", 116, "TextColumn get genre") + ", " + cite(A + "data/db/tables.dart", 71, "TextColumn get genre") + "). The rig’s Indie and Electronic are not tiles.") + "</div>")
faults.append('<div class="td-fault" id="f-popular">' + h3("F2 · The artist page has Popular only from the catalogue (" + rq("REQ-VIS-05") + ")") + p(
    "Popular is drawn only when the catalogue knows the artist (" + cite(A + "features/detail/detail_screens.dart", 750, "if (catalogueArtist != null && releasesAsync != null) ...[", 751) +
    "); otherwise the page is the Discography alone (" + cite(A + "features/detail/detail_screens.dart", 760, "...libraryDiscography,") + "), which is the half-empty page of the picture. The person’s and the server’s own plays are never used.") + "</div>")
faults.append('<div class="td-fault" id="f-hues">' + h3("F3 · Eight hues for every missing cover (" + rq("REQ-VIS-03") + ")") + p(
    "The tile colour comes from eight hues (" + cite(A + "design/tokens.dart", 181, "const hues = [158.0, 200.0, 262.0, 320.0, 12.0, 38.0, 96.0, 226.0];") + "), so twenty albums cannot give twelve distinguishable colours; an artist is drawn two ways (the Library’s round album cover, the page’s disc).") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. The walker’s pictures (build 183) are on " + branch(WALK, CAP) + " and beside it. REQ-VIS-06 is EXISTS and is not designed again.")]
s1.append(covered_table([
    ("REQ-VIS-01", cite(A + "design/tokens.dart", 181, "const hues"), links(("c-lang", "2.2"))),
    ("REQ-VIS-02", cite(A + "features/home/home_screen.dart", 117, "crossAxisCount: 2,"), links(("c-home", "2.3"))),
    ("REQ-VIS-03", cite(A + "design/tokens.dart", 181, "const hues"), links(("f-hues", "F3"), ("c-tile", "2.4"))),
    ("REQ-VIS-04", cite(A + "features/search/search_screen.dart", 246, "kCatalogueGenres.length"), links(("f-browse", "F1"), ("c-browse", "2.5"))),
    ("REQ-VIS-05", cite(A + "features/detail/detail_screens.dart", 750, "catalogueArtist != null"), links(("f-popular", "F2"), ("c-artist", "2.6"))),
    ("REQ-VIS-07", cite(A + "app/shell.dart", 43, "bottomNavigationBar: Column("), links(("c-last", "2.7"))),
    ("REQ-VIS-08", cite(W + "home.js", 80, "answer.needsYou.map"), links(("c-admin", "2.8"))),
    ("REQ-VIS-09", cite(W + "setup.js", 1, "The first run in the browser"), links(("c-admin", "2.8"))),
    ("REQ-VIS-10", cite(A + "features/onboarding/connect_screen.dart", 236, "Got a setup link? Paste it"), links(("c-welcome", "2.9"))),
    ("REQ-VIS-11", cite(AT + "features/screens_golden_test.dart"), links(("c-check", "2.10"), ("m-check", "6.1"))),
    ("REQ-VIS-12", cite(A + "features/common/cover_art.dart", 76, "class CoverArt extends ConsumerWidget"), links(("c-pictures", "2.11"), ("q-pic", "5.1"))),
]))

s2 = [fig("dg-vis-components", "Diagram VI-1 · How it looks", comp("tdvi1", "How it looks", [
    ("App", 10, 330, [("tok", "design/tokens.dart", "24 hues; one tile everywhere", "b b-warn"), ("home", "Home, Search, Artist", "filled from the library", "b b-warn"),
                      ("cover", "CoverArt", "picture, else the tile", "b b-acc")]),
    ("Server pages", 380, 330, [("css", "web/tokens.css", "the same colours and type", "b b-acc"), ("adm", "home.js, setup.js", "cards; Step n of 9", "b b-warn")]),
    ("Checks", 750, 180, [("gold", "goldens at four sizes", "the one list", "b b-dash")]),
], [("tok", "css", {"dashed": True})], foot="the goldens check every app screen and every server page · dashed: proposed links · orange: what changes"),
    "One visual language for the app and the server’s pages; the four-size check holds it.")]
s2.append(anchor("c-lang", "2.2 One visual language (" + rq("REQ-VIS-01") + ")"))
s2.append(p("The app’s tokens (" + cite(A + "design/tokens.dart", 181, "const hues") + ") and the server’s (" + cite(W + "tokens.css") + ") are generated from one list " + prop("design/tokens.json") + " by a small script, so colours, type sizes and card radii cannot drift; " + prop(AT + "design/tokens_parity_test.dart") + " fails when the two differ. Every redesign is drawn first as an HTML page in the design folder (D-86), never in Dart, and a drawing is a 1:1 copy of the app (D-87)."))
s2.append(anchor("c-home", "2.3 Home is never half empty (" + rq("REQ-VIS-02") + ")"))
s2.append(ul([
    "Shortcuts stay the two-column grid (" + cite(A + "features/home/home_screen.dart", 117, "crossAxisCount: 2,") + ") filled up to 6 or 8 tiles: Liked Songs first, then the most played lists, then recent albums; an odd count is completed by Recently played’s next item, so no tile sits alone at half width.",
    "Then the REC page’s shelves and Recently played (the BRW page’s design). A small library shows fewer shelves and ends on one sentence: “That is everything for now. Play a few songs and this page fills.” No shelf is ever empty.",
]))
s2.append(anchor("c-tile", "2.4 One colour per missing cover, the same everywhere (" + rq("REQ-VIS-03") + ")"))
s2.append(p("<code>tintFor</code> gets 24 hues (every 15°) at a lightness where white initials keep 4.5:1, checked by " + prop(AT + "design/tint_contrast_test.dart") + " over all 24; the seed is the album’s (or artist’s) id, not its title, so two albums called “Greatest Hits” differ. The same colour is passed to the album page, Now playing’s background, the mini player, the notification and the lock screen (the notification gets a rendered tile with the initials). An artist without a picture is one round tile with initials everywhere."))
s2.append(anchor("c-browse", "2.5 Browse all from the library (" + rq("REQ-VIS-04") + ")"))
s2.append(p("A query on the phone’s own copy, " + prop("SearchDao.genresWithCounts()") + " (songs grouped by their genre, folded with <code>textFold</code>), draws the library’s genres first with “Rock · 42 songs”, then a divider and the catalogue’s genres only when the server lists the <code>catalogue</code> feature; a catalogue tile that opens an empty page is never drawn (the server’s genre answer is asked once and cached). It works offline."))
s2.append(anchor("c-artist", "2.6 The artist page fills its page (" + rq("REQ-VIS-05") + ")"))
s2.append(p("Popular comes from plays first: up to five songs ordered by the person’s own plays, then the server’s total plays (" + prop("GET library/artists/{id}/popular") + ", counts only, from <code>play_event</code>); the catalogue’s Popular is used only when the server has fewer than five played songs of that artist. Then Discography, Appears on (songs on other artists’ albums) and About when known. A one-album artist fills the page with Popular and the album’s songs."))
s2.append(anchor("c-last", "2.7 The last row clears the mini player (" + rq("REQ-VIS-07") + ")"))
s2.append(p("The reading: the shell puts the mini player and the tab bar in <code>bottomNavigationBar</code> (" + cite(A + "app/shell.dart", 43, "bottomNavigationBar: Column(", 48) + ") without <code>extendBody</code>, so every tab’s body ends above them and its last row can be scrolled clear; the picture’s cut row was a list not scrolled to its end. The card says UNKNOWN; the design keeps this layout and adds a golden test that scrolls each list to its end with a song playing (" + prop(AT + "features/last_row_test.dart") + "), and a rule that no screen sets <code>extendBody</code>. The walker found the real case behind the worry (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 67, "F-12") + "): an empty playlist’s Find songs button sits below the first screen on a 392 × 807 dp phone. The rule added to the four-size checker: <b>an empty state’s action is inside the first screen</b> at the small-phone size."))
s2.append(anchor("c-admin", "2.8 The admin Home and the first-run frame (" + rq("REQ-VIS-08") + ", " + rq("REQ-VIS-09") + ")"))
s2.append(ul([
    "The admin Home already draws what needs the Host first, as cards with one button (" + cite(W + "home.js", 52, "function needNode(need, go, label) {", 55) + ", " + cite(W + "home.js", 80, "answer.needsYou.map") + "); the rest is one list of rows (" + cite(W + "home.js", 81, 'el("div", { class: "card hlist" }') + "). The rest becomes cards: a state colour with its word (working, needs you, off), one fact, one action. The missing helper becomes a <code>needsYou</code> item of the health answer instead of a row, so it is in the band. The card’s WRONG is PARTIAL (correction for the lead).",
    "The first-run pages (" + cite(W + "setup.js", 1, "The first run in the browser") + ") get one frame: the Encore mark, “Step n of 9” with a progress bar, one sentence of what comes next, the form in a card; the frame is shared by every page of the installer’s button door (the INS page).",
]))
s2.append(anchor("c-welcome", "2.9 The Welcome page’s one way in (" + rq("REQ-VIS-10") + ")"))
s2.append(p("The ONB page’s order: one primary button “Scan or paste your invitation” (camera or clipboard), and under it “I already have an account”, which opens the form. The small text link (" + cite(A + "features/onboarding/connect_screen.dart", 236, "Got a setup link? Paste it") + ") goes."))
s2.append(anchor("c-check", "2.10 The one list, at four sizes (" + rq("REQ-VIS-11") + ")"))
s2.append(p("The golden test (" + cite(AT + "features/screens_golden_test.dart") + ") renders each screen at four configurations: a small phone (360 × 640 dp), a large phone (412 × 915 dp), the font at 130 %, and the light theme when one exists, each with the three-button navigation bar. A checker " + prop(AT + "features/screen_rules.dart") + " walks the widget tree of each: no tap target under 48 dp, no text under 4.5:1 against its background, no clipped text (except the peeking lyrics card), no control under the system bars. Before an area is approved, the pictures and the checker’s result are in the atlas folder."))
s2.append(anchor("c-pictures", "2.11 Where every picture comes from (" + rq("REQ-VIS-12") + ")"))
s2.append(tbl(["Thing", "In this order", "When none"], [
    ("Album", "a cover file in its folder → a picture inside the song files → the server’s cover finder (" + cite(S + "cover_finder.py", 98, "class CoverFinder:") + ") when pictures from the web are on", "the 24-hue tile"),
    ("Artist", "an image in the artist’s folder → the music server’s artist image (Navidrome asks Deezer by default when its outside services are on, R-38) → one the Host uploads on the artist page", "the round tile"),
    ("Playlist", "one the person uploads → a mosaic of up to four album covers (" + cite(A + "domain/mosaic_layout.dart") + ")", "the tile"),
]))
s2.append(p("One admin setting, “Pictures and artist photos: from the web, or only from my files”, sets both Encore’s catalogue pictures and Navidrome’s outside-services switch (the integration test already turns Navidrome’s Deezer off: " + cite("server/encore_server/tests/integration/compose.yaml", 17, 'ND_DEEZER_ENABLED: "false"') + "); the Host is told once what leaves the house. Why the rig’s playlist shows a tile and not a mosaic is checked first in slice 1. The walker saw a five-album mosaic cut one cover to a narrow strip (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 129, "U-01") + "): " + cite(A + "domain/mosaic_layout.dart") + " always uses four equal squares (the first four distinct covers)."))

s3 = [tbl(["Store", "Change"], [(prop("design/tokens.json"), "the one list of tokens"), ("artist", "an uploaded picture, as a file in Encore’s data folder"), ("host settings", prop("picturesFromWeb"))]),
      p("Nothing about a device is stored by this area (P3-34 does not apply). Rollback: the previous app and pages.")]
s4 = [tbl(["Route", "What"], [(prop("GET library/artists/{id}/popular"), "up to five song ids with counts; 404 “That artist is not on this server.”"),
                              (prop("PUT admin/artists/{id}/picture"), "the Host uploads; 413 “That picture is larger than 5 MB.”")]),
      h3("Outside calls"), p("By the server only, when pictures from the web are on: the cover finder, and Navidrome’s own artist images.")]
q_pic = seq2("tdvi2", "Drawing a cover", ["CoverArt", "Encore server", "music folder", "the web"], [
    ("m", 0, 1, "cover of album A"),
    ("m", 1, 2, "cover file, then a picture in the songs"),
    ("alt", "none, and pictures from the web on"),
    ("m", 1, 3, "cover finder (never from the phone)"),
    ("end",),
    ("alt", "still none"),
    ("m", 1, 0, "404: draw the 24-hue tile from the id", True),
    ("end",),
])
s5 = [anchor("q-pic", "5.1 A cover"), fig("dg-vis-pic", "Diagram VI-2 · Drawing a cover", q_pic, "The phone asks only its server; the tile is the same colour everywhere.")]
m_check = sm("tdvi3", "A screen at area approval", 940, 180, {
    "draw": (40, 60, 170, 50, "drawn (HTML)", "1:1 with the app", "b b-info"),
    "four": (380, 60, 170, 50, "four pictures", "checker run", "b b-info"),
    "ok": (720, 60, 170, 50, "passes the list", "or a finding written", "b b-acc"),
}, [
    ("draw", "r", "four", "l", "built", {"at": (295, 54)}),
    ("four", "r", "ok", "l", "list ticked", {"at": (635, 54)}),
])
s6 = [anchor("m-check", "6.1 A screen’s check"), fig("dg-vis-sm-check", "Diagram VI-3 · A screen at area approval", m_check, "Every screen goes through the same list before its area is approved.")]
s7 = [tbl(["Question", "Answer"], [("Pictures from the web", "Only by the server, only when the Host allows, said once."), ("Uploads", "The Host’s picture is checked as an image and stripped of its metadata.")])]
s8 = [tbl(["Operation", "Budget", "Class"], [("Home first screen filled", "within REQ-NFR-02", "I"), ("Browse all genres", "from the phone’s copy, ≤ 100 ms", "I")])]
s9 = [ul(["The server’s pages share the tokens; a browser client draws the same tile from the same id."])]
s10 = [tbl(["Test", "Proves", "File"], [
    ("TC-VIS-03", rq("REQ-VIS-03"), prop(AT + "design/tint_contrast_test.dart")),
    ("TC-VIS-04", rq("REQ-VIS-04"), prop(AT + "data/genres_with_counts_test.dart")),
    ("TC-VIS-07", rq("REQ-VIS-07"), prop(AT + "features/last_row_test.dart")),
    ("TC-VIS-11", rq("REQ-VIS-11"), cite(AT + "features/screens_golden_test.dart")),
    ("TC-VIS-12", rq("REQ-VIS-12"), "a count on an open-licence library and a traffic capture"),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "Tokens shared; 24 hues; Browse all; Popular from plays", "the previous app"), ("2", "Home filled; admin cards; first-run frame; Welcome", "the previous pages"), ("3", "Four-size checker", "—")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "24 hues are not distinguishable enough at small sizes.", "TC-VIS-03 with a colour-difference threshold, and the owner’s look at a list of 20.")])]
disagreements = []
decided = ["<b>Popular comes from plays first</b>, the catalogue only fills it.", "<b>The tile’s seed is the id</b>, not the title.", "<b>One token list drives the app and the server’s pages.</b>"]
plain = ("<p>This page is about how the app and the server’s pages look. Search shows the music the library really has; an artist’s page shows their most played songs; an album without a cover gets its own colour, the same in every place. "
         "Home never ends on blank space. The admin Home shows what needs you as cards. Every screen is checked against one list at four sizes before its area is approved.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["c-lang"], "02": ["c-home"], "03": ["f-hues", "c-tile"], "04": ["f-browse", "c-browse"], "05": ["f-popular", "c-artist"], "07": ["c-last"], "08": ["c-admin"], "09": ["c-admin"],
     "10": ["c-welcome"], "11": ["c-check", "m-check"], "12": ["c-pictures", "q-pic"]}
entries = {"REQ-VIS-" + k: v for k, v in E.items()}
rc = write_td_page(area="VIS", fname="td-vis.html", title="how it looks", lead="The library’s own genres, Popular from plays, a colour per missing cover, Home filled, the admin in cards, and one check at four sizes.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagreements, touched_exists=["REQ-VIS-06"])
sys.exit(rc)
