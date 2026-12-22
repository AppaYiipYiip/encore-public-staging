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

# ---------------------------------------------------------------- typo search and Wrong song? (drawn 20 Dec 2026)
# No new screen is in the app today (see the cards' Today). Sketches of what the requirements ask (D-87).
typo_artist = short(find("Marlow Patk"), head("Artists"),
    row("Marlow Park", "Artist · 3 releases", "", "›", pin(1, "right:-2px;top:-6px")), h=170)
typo_song = short(find("Dawn Signl"), head("Songs"),
    row("Dawn Signal", "Marlow Park · 3:42", "", "⋮", pin(1, "right:-2px;top:-6px")), h=140)
typo_album = short(find("Slow Lght"), head("Albums"),
    row("Slow Light", "Marlow Park · 2024 · 9 songs", "", "›", pin(1, "right:-2px;top:-6px")), h=140)

b.append(h3("Typo search, drawn (20 Dec 2026)"))
b.append(p("The results page (S-12) exists; the forgiveness of a typo exists for artist names only. Each drawing shows one kind of result with one letter wrong. Read from the code, not walked; sketches, not the app's look (D-87)."))
b.append(frames([
    figure(typo_artist, "<b>Drawing SRC-1 · An artist's name with one letter wrong (S-12).</b> The one kind the code forgives today.", [
        (1, "Marlow Park is shown although no name begins with \u201cMarlow Patk\u201d; the artist alone, without their songs or albums. <em>REQ-SRC-11</em>")]),
    figure(typo_song, "<b>Drawing SRC-2 · A song's title with one letter wrong (S-12).</b> Not in the code: songs are matched by the exact start of each word.", [
        (1, "The song the person meant is among the first results. <em>REQ-SRC-11</em>")]),
    figure(typo_album, "<b>Drawing SRC-3 · An album's title with one letter wrong (S-12).</b> Not in the code: albums are matched like songs.", [
        (1, "The album the person meant is among the first results. <em>REQ-SRC-11</em>")]),
]))


def _opt(t, pinhtml=""):
    return f'<div class="opt" style="position:relative">{pinhtml}{t}</div>'


song_menu = short(top("Search", "‹", "⋮"), find("Dawn Signal"), head("Songs"),
    row("Dawn Signal", "Marlow Park · 3:42", "", "⋮"), row("Glass Hours", "Marlow Park · 4:05", "", "⋮"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div>'
    '<div style="display:flex;gap:9px;padding:2px 16px 6px;align-items:center;border-bottom:1px solid var(--e-outline)"><div class="ph-cover"></div><div><b>Dawn Signal</b><div style="font-size:11px;color:var(--e-on-muted)">Marlow Park · 3:42</div></div></div>'
    + _opt("Add to Liked Songs") + _opt("Add to playlist") + _opt("Download") + _opt("Play next")
    + _opt("Add to queue") + _opt("Go to album") + _opt("Go to artist")
    + _opt("Wrong song?", pin(1, "right:12px;top:6px"))
    + '</div>', h=520)


def _alt(title, subline, chosen=False, pinhtml=""):
    chip = '<span class="ph-chip on">Chosen ✓</span>' if chosen else '<span class="ph-chip">Use</span>'
    return ('<div class="opt" style="display:flex;align-items:center;gap:8px;position:relative">' + pinhtml +
            '<span style="flex:1"><b>' + title + '</b><div style="font-size:10.5px;color:var(--e-on-muted)">' + subline + '</div></span>'
            '<span style="color:var(--e-accent);font-size:13px">▶</span>' + chip + '</div>')


wrong_sheet = short(top("Search", "‹", "⋮"), find("Dawn Signal"), head("Songs"), row("Dawn Signal", "Marlow Park · 3:42", "", "⋮"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div>'
    '<div style="padding:2px 16px 6px;border-bottom:1px solid var(--e-outline)"><b>Wrong song?</b><div style="font-size:11px;color:var(--e-on-muted)">Up to 5 alternatives from the catalogue. Each plays in full.</div></div>'
    + _alt("Dawn Signal", "Studio · Marlow Park · 3:42", chosen=True, pinhtml=pin(1, "right:-2px;top:-6px"))
    + _alt("Dawn Signal", "Live at the Lighthouse · Marlow Park · 4:18", pinhtml=pin(2, "right:-2px;top:-6px"))
    + _alt("Dawn Signal", "Acoustic · Marlow Park · 3:37")
    + _alt("Dawn Signal", "Radio edit · Marlow Park · 3:20")
    + _alt("Dawn Signal", "Remastered · Marlow Park · 3:44")
    + '<div style="padding:4px 16px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(3, "right:-2px;top:-6px")
    + 'Likes, playlist places and downloads move to the new version. The Host can undo it.</div>'
    + '</div>', h=430)

adm_music = browser("encore.local/admin", ["Home", "People", "Away from home", "Backups", "Music"], "Music",
    '<div style="font-size:16px;font-weight:800;margin-bottom:4px">Music</div><div style="color:#9a9aa3;font-size:11px;margin-bottom:8px">Fixes you made, newest first. Each can be undone.</div>',
    '<div class="rowx"><span><b>Dawn Signal</b><small>Live version replaced by the studio one · 2 minutes ago · by you</small></span><span><span class="abtn" style="margin:0">Undo</span>' + pin(1, "right:-4px;top:-8px") + '</span></div>',
    '<div class="rowx"><span><b>Glass Hours</b><small>Title fixed · yesterday · by you</small></span><span style="color:#9a9aa3">Undo</span></div>',
    '<div class="note" style="margin-top:10px">' + pin(2, "right:-4px;top:-8px") + '<b>Edit a song</b><br>Title, artist, album and picture. Nothing changes until you save.</div>',
    '<div class="abtn">Edit a song</div>')

b.append(h3("Wrong song?, drawn (20 Dec 2026)"))
b.append(p("The song menu (S-34) exists; the Wrong song? entry, the alternatives and the Host's undo do not. Read from the code, not walked; sketches, not the app's look (D-87)."))
b.append(frames([
    figure(song_menu, "<b>Drawing SRC-4 · The song menu with Wrong song? (S-34).</b> The menu exists; the last row is new.", [
        (1, "Wrong song?: opens the alternatives (SRC-5). <em>REQ-SRC-12</em>")]),
    figure(wrong_sheet, "<b>Drawing SRC-5 · Wrong song? (new).</b> Up to 5 alternatives from the catalogue, each playable in full.", [
        (1, "Chosen ✓: the version that will replace the old one for everybody on the server. <em>REQ-SRC-12</em>"),
        (2, "The ▶ of any row plays that alternative in full, never a 30-second preview (D-64). <em>REQ-SRC-12</em>"),
        (3, "Likes, playlist places and downloads move with it; the Host can undo it (SRC-6). <em>REQ-SRC-12</em>")]),
    figure(adm_music, "<b>Drawing SRC-6 · The Host's Music page (admin, new).</b> The admin exists with Home, People, Away from home and Backups; this page is not in it.", [
        (1, "Undo puts the old version back for everyone. <em>REQ-SRC-12</em>"),
        (2, "The Host's edit of a song's title, artist, album and picture. <em>REQ-SRC-12</em>")]),
]))

b.append(h3("Wrong song?: every control (the menu entry, the alternatives and the Host's undo are new)"))
b.append(controls([
    K("Song menu: Wrong song?", "Z10", "A row at the end of the song menu (drawing SRC-4); opens the alternatives", "S", "The alternatives sheet (SRC-5)", "REQ-SRC-12", "MISSING"),
    K("Wrong song?: an alternative's ▶", "Z10", "Plays that alternative in full, never a 30-second preview (D-64; SRC-5)", "S", "The player", "REQ-SRC-12", "MISSING"),
    K("Wrong song?: Use / Chosen ✓", "Z10", "Picks one of the 5 alternatives (SRC-5); Chosen ✓ replaces the old version for everyone on the server", "S", "The new version everywhere; a history line for the Host", "REQ-SRC-12", "MISSING"),
    K("Admin › Music: Undo", "Z4", "A button on each fix in the Host's list (SRC-6); puts the old version back", "S", "The old version again", "REQ-SRC-12", "MISSING"),
    K("Admin › Music: Edit a song", "Z4", "Title, artist, album and picture of a song (SRC-6); saved to the server", "S", "Every phone's library", "REQ-SRC-12", "MISSING"),
]))

b.append(cards_new.gap_cards("SRC") + cards_new.more_cards("SRC"))
b.append(h2("4. State table"))
b.append(states([
    ("Empty (recents, genres, type a song)", "existing drawings of S-11", "REQ-SRC-07", "linked"),
    ("Typing; library first, then catalogue", "existing drawings of S-12", "REQ-SRC-02", "linked"),
    ("No results", "\"Nothing matches ...\"; offline: \"Nothing in your music matches ...\"", "REQ-SRC-04", "linked"),
    ("Offline / server away", "the same page, with the two-way sentence", "REQ-SRC-04", "linked"),
    ("A song the server cannot get", "grey row, its own words", "REQ-SRC-05", "linked"),
    ("Adding mode (Jam)", "J-2 in the Jam page", "REQ-SRC-08", "J-2"),
    ("A name typed with a letter or two wrong", "the result the person meant, among the first (SRC-1 to SRC-3)", "REQ-SRC-11", "SRC-1 to SRC-3"),
    ("Wrong song?: the alternatives, a chosen one, the Host's undo", "the sheet and the Host's list (SRC-4 to SRC-6)", "REQ-SRC-12", "SRC-4 to SRC-6"),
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
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-11</code>, <code>S-12</code>. Most cards are carried from the inventory; \"Today\" means the code was read for controls and not walked.",
     "".join(b))
print("src written")
