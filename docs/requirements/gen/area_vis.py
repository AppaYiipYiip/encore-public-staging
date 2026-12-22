from carry import *


def pic(fn, label, w=190):
    return (f'<span class="shotbox" style="width:{w}px"><a href="atlas-shots/{fn}"><img class="shot" style="width:{w}px" loading="lazy" '
            f'src="atlas-shots/{fn}" alt="{label}"></a><br><span class="small"><b>{label}</b></span></span>')


b = []
b.append(decided([
    "<strong>The owner's words (D-80):</strong> \"i do expect a visually appealing app and server\"; \"you may think you re done but im sure your missing details / requirements, things to improve, buttons and how they act, how long something takes to do something,  where a button is and stuff\". Until now the baseline described screens from drawings and from reading the code. With real pictures from a running app (the <a href=\"atlas.html\">atlas</a>) it is possible, for the first time, to see what looks unfinished.",
    "<strong>This page is a design review of those pictures.</strong> Each finding is tied to a picture in the atlas, says what is wrong in plain words, and is written as a requirement with, for the main ones, a drawing of what to do instead. The pictures are from build 183 on an emulator with a small made-up library and from a browser on a clean test server; a bigger real library will fill some of the empty places, which is itself a finding (a first impression is made on a small library).",
    "<strong>It owns no screens.</strong> The fixes land on screens owned by BRW, PLR, SRC, ONB and HST; the coverage page lists them as cross-area. Nothing here changes how anything behaves (D-77): it is paper until approved.",
    "<strong>Why the pictures show letter tiles (D-82).</strong> The test library is made up. Its script gives each album one cover file, a plain coloured square with the album's initials, so the albums do show a cover and it looks like a tile; its artists do not exist, so there is no photo for the music server to find and the app draws a disc with initials; the playlist tile is the app's own, and why it is not a mosaic of its songs' covers (REQ-VIS-12) was not established. So these pictures say nothing about how a real library, with real covers and real artist photos, looks in the app: that has to be photographed too.",
    "<strong>What this page does not do:</strong> choose a new look. The app's look is Spotify's familiar one (the owner's rule, <code>docs/16</code>); the findings are about what is unfinished inside that look.",
]))

# ------------------------------------------------------------------ drawings
def tile(txt, bg, w="100%"):
    return (f'<div style="aspect-ratio:1;border-radius:6px;background:{bg};display:grid;place-items:center;font-weight:800;font-size:20px;color:#fff;'
            f'text-shadow:0 1px 2px rgba(0,0,0,.35)">{txt}</div>')


ph_home = phone('<div style="display:flex;gap:10px;align-items:center;padding:10px 14px">' + circle_avatar("S", 28) + '<span style="font-size:17px;font-weight:800;flex:1">Good evening</span><span>🔔 ⚙</span></div>',
    chips(["Playlists", "Albums", "Jam"], -1),
    '<div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;padding:4px 12px;position:relative">' + pin(1, "right:-2px;top:-10px") +
    '<div class="ph-card" style="margin:0;padding:6px 8px;font-size:11px;font-weight:700">♥ Liked Songs</div><div class="ph-card" style="margin:0;padding:6px 8px;font-size:11px;font-weight:700">Slow Light</div>'
    '<div class="ph-card" style="margin:0;padding:6px 8px;font-size:11px;font-weight:700">Sunday drive</div><div class="ph-card" style="margin:0;padding:6px 8px;font-size:11px;font-weight:700">Night Market</div></div>',
    head("Made for you"),
    '<div style="display:flex;gap:8px;padding:0 12px;position:relative">' + pin(2, "right:-2px;top:-14px") +
    '<div style="flex:1">' + tile("1", "linear-gradient(135deg,#2f6b55,#1d3b4f)") + '</div><div style="flex:1">' + tile("2", "linear-gradient(135deg,#6b4b3b,#2f2f55)") + '</div><div style="flex:1">' + tile("3", "linear-gradient(135deg,#55402f,#3b6b57)") + '</div></div>',
    head("New on the server"),
    '<div style="display:flex;gap:8px;padding:0 12px">' + '<div style="flex:1">' + tile("SL", "#2b6b8f") + '</div><div style="flex:1">' + tile("NM", "#8f5a2b") + '</div><div style="flex:1">' + tile("LT", "#6b2b8f") + '</div></div>',
    '<div style="padding:10px 14px;font-size:11px;color:var(--e-on-muted);text-align:center;position:relative">' + pin(3, "right:20px;top:-6px") + 'That is everything for now. Play a few songs and this page fills.</div>',
    nav(0))
ph_covers = phone(top("Your Library", "", "⌕ +"),
    '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:8px;padding:10px 12px;position:relative">' + pin(4, "right:-2px;top:-6px") +
    tile("SL", "#2b6b8f") + tile("NM", "#8f5a2b") + tile("LT", "#6b2b8f") + tile("QO", "#2b8f66") + tile("HW", "#8f2b4a") + tile("DS", "#7a8f2b") + "</div>",
    '<div style="padding:4px 14px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(5, "right:12px;top:-4px") + 'The colour comes from the name, so Slow Light is the same blue in a list, on Now playing and in the notification. Letters keep a 4.5 to 1 contrast against it.</div>',
    nav(2))
adm = browser("encore.local/admin", ["Home", "People", "Away from home", "Backups"], "Home",
    '<div style="font-size:16px;font-weight:800;margin-bottom:4px">Home</div><div style="color:#9a9aa3;font-size:11px;margin-bottom:8px">One thing needs you. Last checked a moment ago.</div>',
    '<div class="note" style="border-left:3px solid #e8a33a;margin:6px 0">' + pin(6, "right:-4px;top:-8px") + '<b style="color:#e8a33a">Needs you</b> · No backup yet <span style="float:right"><span class="abtn" style="margin:0">Back up now</span></span><br>A backup is made every night once the helper is installed.</div>',
    '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">'
    '<div class="note" style="margin:0"><span style="color:#19E68C">●</span> <b>Music server</b><br>Working<br>22 songs</div>'
    '<div class="note" style="margin:0"><span style="color:#8a8a93">○</span> <b>Songs from YouTube</b><br>Off<br>Turn on</div>'
    '<div class="note" style="margin:0"><span style="color:#19E68C">●</span> <b>Disk</b><br>369 GB free<br>room for 67,000 songs</div>'
    '<div class="note" style="margin:0"><span style="color:#8a8a93">○</span> <b>Away from home</b><br>Not set up<br>Set up</div>'
    '<div class="note" style="margin:0"><span style="color:#19E68C">●</span> <b>People</b><br>1 owner<br>Invite someone</div>'
    '<div class="note" style="margin:0"><span style="color:#19E68C">●</span> <b>Encore</b><br>Version 0.1.0<br>Up to date</div>' + pin(7, "right:-4px;top:-8px") + '</div>')

# ------------------------------------------------------------------ 1. the pictures
b.append(h2("1. What the pictures show", "pictures"))
b.append(p("One row per finding. The picture is the evidence; click it for the full size. A thumbnail cannot show a small fault, so the sentence says where to look."))
b.append('<div class="tablewrap">' + table(["Picture", "What looks unfinished", "Where to look", "Requirement"], [
    (pic("S-10--emu-home.webp", "Home, build 183", 150), "After \"New on the server\" the page ends and about a third of the screen is empty; the greeting row, two chips and a lone Liked Songs tile float; the only shelf is what everybody added.", "Below the three tiles", "REQ-VIS-02"),
    (pic("S-14--emu-your-library-with-content.webp", "Your Library", 150) + pic("S-18--emu-album.webp", "An album", 150), "In these pictures every album carries the test library's own cover file (one plain tile per album, made by its script), so the colours differ because the files differ and say nothing about the app. What is seen is the artist Marlow Park drawn two ways: a round \"SL\" in the Library (an album's cover in a circle) and, on its own page, a brown disc with \"MP\" (the app's own tile): the same artist has a different picture and different letters in different places.", "The three rows of the library and the cover of the album", "REQ-VIS-03"),
    (pic("S-11--emu-search-start.webp", "Search, Browse all", 150), "Fourteen fixed, saturated genre tiles whatever the library holds; the rig library's songs are tagged Indie and Electronic and neither is a tile (Electro is the nearest). Whether a tap on a tile with no songs opens an empty page was not tried.", "The tile grid", "REQ-VIS-04"),
    (pic("S-19--emu-artist.webp", "An artist", 150), "Between the round picture and \"Discography\" there is only \"1 album\"; no popular songs, nothing about the artist; the lower half is empty.", "Below the Play button", "REQ-VIS-05"),
    (pic("S-31--emu-now-playing-playing.webp", "Now playing", 150), "Looked at and kept: the Lyrics card peeks over the bottom edge and is tall when empty, which is the owner's own rule (one height in every state, P1-23) and the page scrolls.", "The bottom of the screen", "REQ-VIS-06"),
    (pic("S-18--emu-album.webp", "An album, scrolled to the top", 150), "The last visible song row ends under the tab bar; whether the list can be scrolled far enough to clear the mini player was not checked.", "The fifth row", "REQ-VIS-07"),
    (pic("W-02--web-admin-home.webp", "Admin Home (a browser)", 230), "Nine rows of small grey text with a dot; a warning (\"Admin buttons: not installed\") looks like any other row; it reads as a log, not as a page that tells you what to do.", "The whole list", "REQ-VIS-08"),
    (pic("W-01--web-first-run-create-owner.webp", "First run (a browser)", 230), "A bare form in a narrow column on an empty page: no brand, no \"Step n of 9\", no explanation of what comes next.", "The whole page", "REQ-VIS-09"),
    (pic("S-01--emu-welcome.webp", "Welcome", 150), "Two ways in compete on one page (paste a setup link; type an address, a name and a password) and the choice between them is a small text link.", "The first third", "REQ-VIS-10"),
]) + "</div>")

# ------------------------------------------------------------------ 2. drawings
b.append(h2("2. Drawings", "drawings"))
b.append(frames([
    figure(ph_home, "<b>Drawing V-1 · Home that is never half empty (S-10).</b> Shortcuts in a grid, the person's shelves, a closing line.", [
        (1, "Shortcuts: Liked Songs and the person's most used lists, two by two, the way the Spotify screen has them. <em>REQ-VIS-02</em>"),
        (2, "Made for you shelves (REQ-REC-07) with generated covers. <em>REQ-VIS-02, 03</em>"),
        (3, "When there is little to show the page ends on a sentence, never on blank space. <em>REQ-VIS-02</em>")]),
    figure(ph_covers, "<b>Drawing V-2 · A cover that is yours when there is no picture (S-14).</b> Each album and artist gets a colour made from its name.", [
        (4, "Six different albums, six colours; the same everywhere the album is shown. <em>REQ-VIS-03</em>"),
        (5, "The rule, and the contrast guard. <em>REQ-VIS-03</em>")]),
    figure(adm, "<b>Drawing V-3 · The admin Home as a page that tells you what to do (W-02).</b>", [
        (6, "What needs the owner comes first, in its own band, with the button that fixes it. <em>REQ-VIS-08</em>"),
        (7, "The rest as cards with a state colour, one fact and one action each. <em>REQ-VIS-08</em>")]),
]))

# ------------------------------------------------------------------ 3. requirements
b.append(h2("3. Requirements", "requirements"))
b.append(O("REQ-VIS-01", "The app and the server's pages shall be visually appealing, and finished", "MUST",
    "Every screen of the app and every page of the server shall look finished and appealing: nothing that looks unfinished.",
    "UNKNOWN", "(read) 54 real pictures of 29 screens existed when this was written (the <a href=\"atlas.html\">atlas</a>); the nine findings below come from looking at them; the built screens without a picture have not been looked at.",
    "The owner, looking at the picture of each screen at its area's review, does not name anything that looks unfinished.",
    "The owner's review of the pictures at each area's approval (gate G3), <code>TC-VIS-01</code>.",
    "The owner (D-80): \"i do expect a visually appealing app and server\"; \"im sure your missing details\".",
    reuse="The atlas; <code>docs/16</code> (look and feel)."))
b.append(P("REQ-VIS-02", "Home is never half empty", "SHOULD",
    "Home shall fill its first screen: shortcuts as a grid of the person's most used lists with Liked Songs first; then the shelves of REQ-REC-07 and Recently played; with a small library or a new person, fewer shelves, and the page shall end on one closing sentence (\"That is everything for now. Play a few songs and this page fills.\") and never on blank space; no shelf shall be empty.",
    "WRONG", "(seen, build 183, a new person on a 22-song library, S-10) after the New on the server shelf about a third of the screen above the tab bar is empty; Liked Songs sits alone at half width; there is no Recently played on Home (the screen S-23 exists).",
    "On the rig's 22-song library with a new person the Home picture has no empty band taller than 15 % of the screen; with 500 plays it has at least four shelves.",
    "A picture of Home for a new person and for one with history, <code>TC-VIS-02</code>.",
    "The finding is the picture's. The grid of shortcuts is the familiar Spotify Home (<code>docs/16</code>); the 15 % is ours.",
    reuse="Home S-10; Recently played S-23; REQ-REC-07."))
b.append(P("REQ-VIS-03", "A missing cover gets its own colour, the same everywhere", "SHOULD",
    "When an album or an artist has no picture, its tile shall take a colour made from its name (a fixed set of 24 hues, chosen so that white letters keep a 4.5 to 1 contrast) with its initials, and shall show that colour in every place the album appears: lists, the album page, Now playing's background, the mini player, the notification and the lock screen; a person who has a picture shall always see the picture.",
    "PARTIAL", "(seen, build 183, S-10, S-14, S-18, S-19) The rig gives every album a cover file, a plain tile with its initials and a colour of its own, made by its script, so the albums here show that file everywhere and the app's own tile for an album with no cover has not been seen. What is seen is the app's own tile for an artist and a playlist, and the same artist drawn two ways: a round \"SL\" in the Library (an album's cover in a circle) and a brown disc with \"MP\" on its own page. One thing, two pictures.",
    "Twenty albums with no picture give at least 12 distinguishable colours on a list; one album has the same colour in all six places; every letter and tile pair passes 4.5 to 1.",
    "A script that renders the tile for 20 names and measures the contrast, plus a picture, <code>TC-VIS-03</code>.",
    "The finding is the pictures'. The 24 hues, the 12 and the 4.5 to 1 (the accessibility guideline) are ours.",
    reuse="The tinted tile of the app; the cover finder, which fetches real pictures (<code>cover_finder.py</code>)."))
b.append(P("REQ-VIS-04", "Browse all shows what the library has", "SHOULD",
    "Search's Browse all shall show first the genres and moods the library actually holds, each with its count (\"Rock · 42 songs\"), then, after a line, the rest only if the catalogue is on; a tile that leads to nothing shall not be shown.",
    "WRONG", "(seen, build 183, S-11) fourteen fixed genre tiles appear; the rig library is tagged Indie and Electronic (<code>make_music.py</code>), neither of which is a tile. Not tried: a tap on a tile with no songs.",
    "On the rig's library the first tiles are the genres of its songs with counts, and no tile opens an empty page.",
    "A picture and a walk, <code>TC-VIS-04</code>.",
    "The finding is the picture's; a tile that opens an empty page would be a dead end, which the owner has complained about elsewhere (D-77); whether that happens must be tried.",
    reuse="REQ-SRC; the genre page S-13."))
b.append(P("REQ-VIS-05", "An artist page has the artist's popular songs and fills its page", "SHOULD",
    "The artist page (S-19) shall show, below Play and Shuffle, Popular (up to five songs, by the person's plays and the server's), then Discography, then, when known, Appears on and a short About; with one album the page shall not leave more than 15 % empty.",
    "WRONG", "(seen, build 183, S-19) the page shows \"1 album\" and a Discography with one tile; the lower half is empty.",
    "On the rig's artist the picture shows Popular with up to five rows; no empty band over 15 %.",
    "A picture, <code>TC-VIS-05</code>.",
    "The finding is the picture's; Popular on an artist page is what Spotify's artist page has (<code>docs/16</code>).",
    reuse="The artist page; REQ-REC-07."))
b.append(C("REQ-VIS-06", "The lyrics card keeps one height in every state, and the page scrolls: looked at and kept", "SHOULD",
    "The lyrics card on Now playing shall keep the same height whether the song has lyrics, is looking for them or has none, so that going from one song to the next does not make the page jump, and shall peek over the bottom edge of a page that scrolls.",
    "EXISTS", "(read) <code>now_playing_screen.dart</code>: <code>kLyricsCardHeight = 188</code>, \"the same in every state\", chosen by the owner on 7 Nov 2026 (P1-23); the page is a <code>SingleChildScrollView</code>. The real picture (build 183, S-31) shows the card cut by the bottom edge and tall with one line in it: that is this design, not a fault. Not walked: whether the page scrolls far enough to show the card whole on the shortest phones.",
    "On a 5-inch phone and at 130 % font the page scrolls until the card is whole; the card's height does not change between a song with lyrics and one without.",
    "A golden picture at two sizes, <code>TC-VIS-06</code>.",
    "The code comment records the owner's rule (P1-23). The finding first written on this page, \"the card is cut off\", was withdrawn after the code was read.",
    reuse="P1-23; the player's golden tests."))
b.append(P("REQ-VIS-07", "The last row of a list can always be scrolled clear of the mini player", "MUST",
    "Every list shall end with space equal to the mini player's height and the tab bar's, so that the last row can be brought fully into view while a song plays.",
    "UNKNOWN", "(read 10 Dec 2026) the shell puts the mini player and the tab bar in <code>bottomNavigationBar</code> without <code>extendBody</code> (<code>app/lib/app/shell.dart:43</code>–48), so each tab's body ends above them and its last row should scroll clear; the picture (build 183, S-18) shows a list not scrolled to its end. Not walked to the end of each list, so UNKNOWN. The walker found one real case nearby: an empty playlist's Find songs below the first screen (REQ-PLY-09).",
    "With a song playing, scrolling any list to its end shows the last row fully above the mini player.",
    "A walk on each list screen and a golden picture, <code>TC-VIS-07</code>.",
    "A list that cannot show its last row is a basic fault; the picture suggests it, the walk must settle it.",
    reuse="REQ-LST (the list engine)."))
b.append(P("REQ-VIS-08", "The admin Home tells the Host what to do, in cards", "SHOULD",
    "The admin Home (W-02) shall open with what needs the owner, in its own band, each with the one button that fixes it, then the rest as cards with a state colour (working, needs you, off), one fact and one action each; it shall not be a list of small grey text rows.",
    "PARTIAL", "(read 10 Dec 2026) the admin Home already draws what needs the Host first, as cards with one button each (<code>server/encore_server/encore_server/web/home.js:52</code>–55, <code>server/encore_server/encore_server/web/home.js:80</code>); the rest is one list of small rows (<code>server/encore_server/encore_server/web/home.js:81</code>), and the missing helper is one of those rows, not a needs-you card. (seen, build 183, a browser on a clean test server, W-02) nine rows of small text with a dot; a warning looks like a plain row.",
    "On a test server with one warning and one failure the picture shows them first, each with its button; every card has a colour that is not the only carrier of the state (an icon and a word as well).",
    "A picture on the rig, <code>TC-VIS-08</code>.",
    "The finding is the picture's; REQ-ACC-10 puts the same lines on the owner's phone, so the two should look related.",
    reuse="W-02; <code>admin/health</code>; REQ-ACC-10."))
b.append(P("REQ-VIS-09", "The first-run page is a welcome, not a bare form", "SHOULD",
    "The first page of the browser installer shall show the Encore mark, the line \"Step 1 of 9\" with a progress bar, one sentence of what comes next, and the form in a card; each later page keeps the same frame.",
    "WRONG", "(seen, build 183, a browser, W-01) a bare four-field form on an empty page; <code>docs/15</code> draws a progress line \"Step n of 9\" that is not on the page.",
    "The picture of each wizard page has the mark, the progress line and the card.",
    "A picture of each page, <code>TC-VIS-09</code>.",
    "<code>docs/15</code> draws it; the finding is that the built page does not.",
    reuse="<code>docs/15</code> section 2; W-01."))
b.append(P("REQ-VIS-10", "The Welcome page leads with one way in", "COULD",
    "The Welcome page shall lead with one primary button, \"Scan or paste your invitation\", and put typing an address, a name and a password under \"I already have an account\"; a person who has an invitation never has to read the form.",
    "WRONG", "(seen, build 183, S-01) a text link for the setup link and a three-field form share one page; the link is small and sits above the explanation.",
    "A person with an invitation reaches the Join screen with one tap; a person with an account reaches the form with one tap.",
    "A walk and a picture, <code>TC-VIS-10</code>.",
    "The finding is the picture's; the order follows the owner's join flow (an invitation is the usual way in, D-69).",
    reuse="REQ-ONB; the Welcome page S-01."))
b.append(P("REQ-VIS-11", "Every screen is checked against one list, at four sizes, before its area is approved", "SHOULD",
    "Before an area passes design approval, a picture of each of its screens shall be taken on a small phone, a large phone, with the font at 130 % and in the light theme if one exists, and checked against this list: no empty block where content should be; no clipped text (except a card that is meant to peek at the edge of a page that scrolls); no control smaller than 48 dp wide or tall; text with at least 4.5 to 1 contrast against its background; the same kind of control in the same zone (REQ-NFR-19); one visual language across the app and the server's web pages (the same colours, type and card shapes); no page that reads as a log; and no control under the phone's own bars, which means that with the three-button navigation bar the last control of every screen is fully above it (REQ-NFR-22, 26; D-83).",
    "MISSING", "(read) the golden tests render the real screens at one size; the emulator pictures are one size.",
    "The four pictures of each screen exist in the atlas folder or a linked evidence folder, each with its list ticked or its finding written.",
    "Inspection, <code>TC-VIS-11</code>.",
    "Looking at the pictures showed faults that one size hides, and a fault that is a design (the lyrics card, REQ-VIS-06) is easy to mistake for a bug without the list. The 48 dp is Android's touch size and the 4.5 to 1 is the accessibility guideline for normal text; the four sizes are ours.",
    reuse="The golden tests; the rig; REQ-NFR-19."))

b.append(P("REQ-VIS-12", "Where every picture comes from, in order, and what shows when there is none", "SHOULD",
    "Every album, artist and playlist shall have a picture whenever one can exist, from these sources in this order, and a generated one (REQ-VIS-03) when none can: <b>album</b>: a cover file in the album's folder, then a picture embedded in the song files, then, when the catalogue is on, the server's cover finder; <b>artist</b>: an image file in the artist's folder, then the music server's artist image (Navidrome asks Deezer for it by default, with no key, when its external services are on, <a href=\"08-research.html#R-38\">R-38</a>), then one the Host uploads on the artist page; <b>playlist</b>: one the person uploads, then a mosaic of up to four album covers. A setting on the admin page, \"Pictures and artist photos: from the web, or only from my files\", shall say what leaves the house and shall be told once to the Host when a picture is fetched from the web.",
    "UNKNOWN", "(read) the app asks the server for a cover by id and has a fallback that finds one by artist and title (<code>cover_art.dart</code>), and a mosaic layout for playlists (<code>mosaic_layout.dart</code>); the shipped stack sets no Navidrome option for external services (only an integration test turns Deezer off), so Navidrome's default would apply, unverified on a real library; the app's artist tiles in the pictures are letters. The pictures here show tiles because the rig's album covers are plain made-up tiles and its artists are invented; why the playlist shows its own tile and not a mosaic of its songs' covers was not established.",
    "On a test library of real, tagged albums with covers and real artists, at least 90 % of the albums and artists on the Library, Album and Artist pages show a picture (counted), the rest show a generated tile; a playlist with four covered songs shows a four-cover mosaic; with the web setting off, a traffic capture shows no picture request leaving the house.",
    "A count on a test library of open-licence albums and a traffic capture, <code>TC-VIS-12</code>.",
    why="The owner (D-82) asked: \"why in the screenshot the albums playlists artists dont have profile picture ?\". The order of sources is Navidrome's own (R-38) with ours added after it; the 90 % is ours; the setting follows the add-on <code>catalogue</code>'s rule that off opens no connection (<code>docs/35</code>).",
    reuse="Navidrome's artwork order; <code>cover_art.dart</code>; <code>mosaic_layout.dart</code>; REQ-VIS-03."))

b.append(h2("4. Test cases owed", "tests"))
b.append(tests([
    ("TC-VIS-01, 11", "REQ-VIS-01, 11", "A review of the pictures at each area's approval"),
    ("TC-VIS-02 to 07", "REQ-VIS-02 to 07", "Pictures and golden tests at three sizes; a contrast script; walks"),
    ("TC-VIS-08 to 10", "REQ-VIS-08 to 10", "Pictures of the Host's pages on the rig; a walk of the Welcome page"),
    ("TC-VIS-12", "REQ-VIS-12", "A count on a test library of real albums; a traffic capture with the web setting off"),
]))
page("req-vis.html", "Visual quality (REQ-VIS)", "Visual quality",
     "Visual quality: what the real pictures show is unfinished",
     "A design review of the real pictures of the app and the server's pages: what looks unfinished, where to look, and what to do instead.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> The pictures are from build 183 on an emulator with a small made-up library and from a browser on a clean test server (see the atlas). Findings are what the pictures show; a larger library will fill some empty places. This area owns no screens.",
     "".join(b))
print("vis written")
