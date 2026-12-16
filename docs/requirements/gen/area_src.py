from carry import *
import cards_new
import asbuilt

b = []
b.append(decided([
    "<strong>Search is one screen, and the Jam uses it.</strong> The Jam's own search (<code>add_songs_sheet.dart</code>) is removed in favour of this screen in adding mode (REQ-JAM-04, 05; drawing J-2). This page only requires that Search can be put in adding mode without growing a second search (REQ-SRC-08); the Jam page owns what adding mode looks like.",
    "<strong>Nothing about Search changes for the owner except that.</strong> The owner has not complained about Search; the inventory specifies its states, including offline and \"a song the server cannot get\", and the drawings exist. This page carries them and puts a card on each so that the baseline holds them.",
    "<strong>Speed and language are numbers elsewhere:</strong> REQ-NFR-07 (results as you type), REQ-NFR-12 (a full-text search in 30 ms on 50,000 songs), REQ-NFR-23 (Arabic and Cyrillic).",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["S-11", "S-12"], {
    "S-11": "Adding mode for the Jam (REQ-SRC-08; the bar is drawn in J-2). Everything else is kept.",
    "S-12": "Adding mode: a tap adds to the end with a tick (REQ-JAM-05; drawn J-2). Everything else is kept.",
}))
b.append(h2("2. Every control"))
b.append(controls([
    K("The search field", "Z4", "A field under the title (picture S-11); types a query; results update as the person types, from the phone's own copy first", "L", "S-12 results as the person types", "REQ-SRC-01", "EXISTS"),
    K("Clear (tooltip and button)", "Z5", "The cross at the end of the field (picture S-12); empties it and returns to the empty page", "I", "S-11 empty", "REQ-SRC-01", "EXISTS"),
    K("Genre tiles; Browse all", "Z4", "The heading Browse all and the coloured tiles under it (picture S-11); a tile opens that genre's page", "S", "S-13", "REQ-SRC-07", "EXISTS"),
    K("Recents", "Z4", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: after a result was opened, \u201cRecent searches\u201d with a Clear button and the row \u201cmarlow\u201d sit above Browse all (<code>design-captures/S-11/after-a-result-was-played.png</code>); after five searches with no result tapped, none were kept (<code>design-captures/S-11/start.png</code>, <code>design-captures/S-11/focused-empty.png</code>). Only a search whose result was opened is kept.", "L", "The search again", "REQ-SRC-07", "EXISTS"),
    K("Results: Top result, Songs, Albums, Artists, Playlists", "Z4", "A top card and sections under it (picture S-12); the library answers first, the catalogue second, and the two look the same", "L the library; S the catalogue", "S-17, S-18, S-19, the player", "REQ-SRC-02, 03", "EXISTS"),
    K("\"In your library\" chip and the other filter chips", "Z4", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the results are a Top result card, then Songs, then Artists; no filter chip of any kind is on the page (<code>design-captures/S-12/results-library-artist.png</code>, <code>design-captures/S-12/results-library-artist-scrolled.png</code>, <code>design-captures/S-12/results-twinkle-catalogue-off.png</code>). The only \u201cIn your library\u201d in the code is a tag at the end of a catalogue row the person already owns (<code>app/lib/features/search/search_results.dart:646</code>), not a filter. Intended: narrow the results.", "L", "The same results, fewer", "REQ-SRC-09", "MISSING"),
    K("A row's More options (⋮)", "Z5", "The three dots at the end of a song row (picture S-12); opens the song menu (S-34)", "I", "S-34", "REQ-SRC-03", "EXISTS"),
    K("A grey row: \"Not downloaded\" (offline) or \"Not available on your server\" (a song the server cannot get)", "Z4", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: offline, the rows not on the phone are grey with \u201cNot downloaded\u201d (<code>design-captures/S-17/offline-scrolled-1.png</code>, the same row widget as the search results). A song the server cannot get is <strong>not</strong> grey and says nothing beforehand: the tap tries it, a snackbar says \u201cCouldn\u2019t play\u201d and the app tries the next songs (six answers of 502 in four seconds in the rig's server log, 11 Dec 2026; <code>design-captures/S-13/tap-catalogue-song-6s.png</code>, <code>design-captures/S-13/after-cascade-paused.png</code>; finding F-20, REQ-SRC-05). \u201cNot available on your server\u201d was never seen: the rig server has no verdict for those songs.", "I", "—", "REQ-SRC-04, 05", "PARTIAL"),
    K("\"Adding to the Jam\" bar", "Z4", "A bar above the field with Done at its end (drawing J-2); shown only in adding mode", "I", "The Jam page", "REQ-SRC-08", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-SRC-01", "Search as you type, the same on every device", "MUST",
    "Search shall update its results as the person types, from the phone's own copy of the library first and the catalogue second, and shall be the only search the app has.",
    "EXISTS", BUILT + " The Jam has a second search until REQ-JAM-04 removes it.",
    "Type three letters: library rows appear first, catalogue rows after, with the numbers of REQ-NFR-07 and 12.",
    "Test + measurement M-9 (REQ-NFR-07).", "<code>docs/design/00-screen-inventory.md</code> S-11, S-12; <code>docs/19</code>; owner, 5 Dec 2026 (one search page)."))
b.append(C("REQ-SRC-02", "The library answers first, the catalogue second", "MUST",
    "The results page shall show what is in the person's library at once and add catalogue results as they arrive, without moving the rows already shown.",
    "WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-14: the person\u2019s own song (Twinkle Twinkle Little Star, in the library) did not appear for \u201ctwinkle\u201d or \u201clittle star\u201d: every row was the catalogue\u2019s. " + BUILT,
    "With the catalogue slowed by 3 s, the library rows are on screen at once and do not jump when the catalogue rows arrive.",
    "Test + walk.", "<code>docs/design/00-screen-inventory.md</code> S-12 (state P)."))
b.append(C("REQ-SRC-03", "Owned and catalogue songs look the same", "MUST",
    "A result shall carry only Spotify's icons (downloaded, liked, explicit) and no marker of what is on the server; a song of the catalogue and a song of the library shall look the same.",
    "EXISTS", BUILT,
    "A search that returns both kinds: no row has a badge that tells them apart, apart from the grey rows of REQ-SRC-04 and 05.",
    "Inspection + golden test.", "<code>docs/design/00-screen-inventory.md</code> S-12; the owner's rule \"copy Spotify\" (24 Oct 2026)."))
b.append(C("REQ-SRC-04", "Offline, Search searches the phone's music", "MUST",
    "Offline, the field's hint shall say \"Search your music\", results that are not on the phone shall be grey with \"Not downloaded\", one quiet last line shall say what more cannot be done in the words of its cause (\"More results need a connection.\" or \"More results need your server.\"), and there shall be no \"Closest\" and no \"Ask for it\".",
    "EXISTS", BUILT + " Drawn 5 Nov 2026 (P1-16). " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: offline, the rows not on the phone are grey with \u201cNot downloaded\u201d (<code>design-captures/S-17/offline-scrolled-1.png</code>) and the genre tiles stay with their names dimmed (<code>design-captures/S-11/offline-genre-tiles.png</code>); the genre page says why it cannot open (<code>design-captures/S-13/offline.png</code>). The grey \u201cNot available on your server\u201d row belongs to REQ-SRC-05, not to this card.",
    "With airplane mode and with the server stopped, the page says the matching sentence and plays downloaded rows.",
    "Walk on profiles A and B + existing tests.", "<code>docs/design/00-screen-inventory.md</code> S-11, S-12 (O); REQ-NFR-15, 17."))
b.append(C("REQ-SRC-05", "A song the server cannot get is grey, with its own words", "MUST",
    "A result the server already knows it cannot get shall be grey like \"Not downloaded\", say \"Not available on your server\" in place of the artist, keep its place, and say the server's sentence when tapped.",
    "WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-20: a song the server cannot get (catalogue songs with YouTube off) is not grey beforehand; a tap says Couldn\u2019t play and the app tries the next song of the list, six failures in four seconds, until paused. " + BUILT + " (N-13, B-128).",
    "A search that returns a song with a remembered refusal shows the grey row and the sentence when tapped; Play on the page leaves it out.",
    "Existing tests + walk.", "<code>docs/design/00-screen-inventory.md</code> S-12 (drawn 14 Nov 2026)."))
b.append(C("REQ-SRC-06", "Arabic, Cyrillic and other scripts search like Latin", "MUST",
    "A search for a title in any script shall find, rank and show it exactly as it does for a Latin title, and the layout shall mirror for right-to-left languages.",
    "WRONG", "(read 10 Dec 2026) the phone's index is SQLite full-text search with the <code>unicode61</code> tokenizer (<code>app/lib/data/db/app_database.dart:128</code>) and the query is cut into runs of letters and digits (<code>app/lib/data/db/search_dao.dart:18</code>): a Hindi word is cut at its vowel signs, and Thai, Japanese and Chinese titles, written without spaces, have no word inside to match. The project's own tests for these scripts are skipped on purpose (<code>app/test/data/db/search_scripts_gap_test.dart:7</code>). The one fold for every alphabet exists (<code>app/lib/domain/text_fold.dart:31</code>) but the index does not use it.",
    "A library with Cyrillic and Arabic titles: typing a prefix finds them; the results page mirrors in an Arabic locale.",
    "Test + walk.", "REQ-NFR-23; <code>docs/19</code>."))
b.append(C("REQ-SRC-07", "The empty page: recents, genres, \"type a song\"", "SHOULD",
    "Before anything is typed, Search shall show recent searches, the genre tiles and one line that says what to do; offline the tiles are dimmed and nothing is added.",
    "EXISTS", BUILT + " " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: recent searches appear only after a result was opened, with a Clear button, above Browse all (<code>design-captures/S-11/after-a-result-was-played.png</code>); with none, only the genre tiles show (<code>design-captures/S-11/start.png</code>).",
    "The empty page in online, offline and server-away states matches the drawings.",
    "Walk.", "<code>docs/design/00-screen-inventory.md</code> S-11."))
b.append(P("REQ-SRC-08", "Search has an adding mode, and no second search", "MUST",
    "Search shall be able to run in an adding mode, started by a caller (the Jam), that shows the bar of drawing J-2 and changes what a tap on a result does as REQ-JAM-05 says; no other screen shall contain a search field of its own.",
    "MISSING", "(read) the Jam builds its own (<code>add_songs_sheet.dart</code>, 186 lines).",
    "Inspection: <code>features/jam</code> has no search field; the Jam's \"Add songs\" opens the Search tab in adding mode; a Cyrillic or Arabic query behaves as outside a Jam.",
    "Inspection + test; the test is shared with REQ-JAM-04 (one test case proves both: <code>TC-JAM-04</code>), the inspection is <code>TC-SRC-08</code>.",
    "The owner, 5 Dec 2026: \"its so stupid we built a new way of searching of songs in jam while we have the real search page already built in\". The mode flag, as the way to meet it, is the advisor's."))
b.append(C("REQ-SRC-09", "Filter chips on the results", "COULD",
    "The results page shall keep its filter chips (for example \"In your library\"); more chips may be added later without changing the page.",
    "MISSING", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: no filter chip is on the results page (<code>design-captures/S-12/results-library-artist.png</code>, <code>design-captures/S-12/results-library-artist-scrolled.png</code>, <code>design-captures/S-12/results-twinkle-catalogue-off.png</code>). The only \u201cIn your library\u201d is a tag on a catalogue row the person already owns (<code>app/lib/features/search/search_results.dart:646</code>). The first version of this card said the chips were built; they are not. The design is in <code>td-src.html</code> (2.7).",
    "A row of chips (All, Songs, Artists, In your library) sits above the results; each narrows them, and a screen reader says which is chosen.",
    "Test + walk.", "<code>search_results.dart</code>; REQ-NFR-24; the old drawings of S-12."))
b.append(asbuilt.kept_card("SRC", 10, "search screens"))
b.append(cards_new.gap_cards("SRC") + cards_new.more_cards("SRC"))
b.append(h2("4. State table"))
b.append(states([
    ("Empty (recents, genres, type a song)", "existing drawings of S-11", "REQ-SRC-07", "linked"),
    ("Typing; library first, then catalogue", "existing drawings of S-12", "REQ-SRC-02", "linked"),
    ("No results", "\"Nothing matches ...\"; offline: \"Nothing in your music matches ...\"", "REQ-SRC-04", "linked"),
    ("Offline / server away", "the same page, with the two-way sentence", "REQ-SRC-04", "linked"),
    ("A song the server cannot get", "grey row, its own words", "REQ-SRC-05", "linked"),
    ("Adding mode (Jam)", "J-2 in the Jam page", "REQ-SRC-08", "J-2"),
    ("Voice search (later)", "not drawn: later", "—", "later"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-SRC-01 to 05", "REQ-SRC-01 to 05", "Existing widget and golden tests, plus a walk of every state of S-11 and S-12 on profiles A and B"),
    ("TC-SRC-06", "REQ-SRC-06", "A library of Cyrillic and Arabic titles; search and mirror check"),
    ("TC-SRC-07, 09", "REQ-SRC-07, 09", "Walk"),
    ("TC-SRC-08", "REQ-SRC-08", "Inspection and the Jam test TC-JAM-04"),
    ("TC-SRC-11", "REQ-SRC-11", "A table-driven test over a list of real mistypes, and a walk"),
    ("TC-SRC-12", "REQ-SRC-12", "Server tests and a two-phone walk"),
]))
b.append(asbuilt.appendix("SRC", "".join(b), "REQ-SRC-10"))
page("req-src.html", "Search (REQ-SRC)", "Search",
     "Search and results",
     "Search, its results, offline and unavailable songs, and the adding mode the Jam uses. Carried from the inventory and the drawings; the one change is that the Jam stops having a search of its own.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-11</code>, <code>S-12</code>. Most cards are carried from the inventory; \"Today\" means the code was read for controls and not walked.",
     "".join(b))
print("src written")
