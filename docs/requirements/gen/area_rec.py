from carry import *
import holes

b = []
b.append(decided([
    "<strong>The owner called this \"very important\" and not yet built</strong> (D-80: \"a recommendation system ... since we have different type of shuffles just like in spotify but we dont have it ready yet. lets design it\"). It was designed once in <code>docs/20</code> (the signals, the rows, the cost, the privacy, how to know it is good) and promised in D-2 and D-4 (a recommendation profile per person). Nothing of it is built: the add-on <code>recommendations</code> is a stub that always says off, and the shuffle button is a plain random order on the phone.",
    "<strong>What this page adds to <code>docs/20</code> is what it left open.</strong> (1) Its candidates come from Deezer and ListenBrainz, but a Host may switch the catalogue off (<code>ENCORE_CATALOGUE=0</code>, ADR-R47): suggestions must still work from the library alone (REQ-REC-04, 05). (2) \"Every suggestion is playable\" assumed YouTube: what a suggestion is when only owned files, Soulseek or nothing else exist is written out (REQ-REC-06). (3) The kinds of shuffle are spelled out exactly, with what the button does, what the person sees in the queue and what one tap does (REQ-REC-10 to 13), after reading Spotify's own pages (<a href=\"08-research.html#R-25\">R-25</a>). (4) Search and suggestions are on the server, because the phone still asks an outside service for search itself (REQ-REC-01).",
    "<strong>Carried, not redone:</strong> the weights, the two time scales, the rows, the cost, the privacy rule (never what other people on this server play) and the way to know the result is good are <code>docs/20</code>'s and are marked CARRIED with its section. Numbers the advisor added are PROPOSAL.",
    "<strong>No new screens.</strong> Suggestions live on screens that exist: Home (S-10), Now playing (S-31), the queue (S-33), the song menu (S-34), the playlist page (S-17) and the settings pages (S-72). Their owners are BRW, PLR, LST and SET; this page says what changes on each (the coverage page lists them as cross-area).",
    "<strong>One decision is owed</strong> (A-8, section 4): whether to look at the sound of the songs (audio analysis). It does not block anything.",
]))

# ------------------------------------------------------------------ drawings
ph_queue = phone(top("Queue", "‹", "⋮"),
    head("Now playing"),
    row("Glass Hours", "Marlow Park", "cur", "▮▮"),
    head("Next up · Smart Shuffle"),
    row("Soft Machine", "Marlow Park", "", "☰"),
    '<div class="ph-row" style="position:relative;border-left:3px solid var(--e-accent)">' + pin(1, "left:-6px;top:-8px") +
    '<div class="ph-cover"></div><div class="tx"><div class="a">Open Window <span style="color:var(--e-accent)">✦ Suggested</span></div>'
    '<div class="b">Quiet Harbor · Because you play Marlow Park</div></div><span class="m">+</span></div>',
    '<div style="display:flex;gap:8px;padding:2px 12px 8px 12px;justify-content:flex-end;position:relative">' + pin(2, "left:12px;top:-4px") +
    '<span class="ph-chip on">+ Add to Slow Light</span><span class="ph-chip" style="position:relative">' + pin(3, "right:-6px;top:-12px") + 'Not for me</span></div>',
    row("Quiet Orbit", "Marlow Park", "", "☰"),
    row("Blue Static", "Marlow Park", "", "☰"),
    nav(2))
ph_home = phone('<div style="padding:10px 14px;font-size:20px;font-weight:800">Good evening</div>',
    head("Made for you"),
    '<div style="display:flex;gap:8px;padding:0 12px;position:relative">' + pin(4, "right:-4px;top:-16px") +
    '<div style="flex:1"><div class="ph-cover" style="width:100%;height:78px;background:linear-gradient(135deg,#2f6b55,#1d3b4f)"></div><div style="font-size:11px;font-weight:700">Made for you 1</div><div style="font-size:10px;color:var(--e-on-muted)">Marlow Park, Quiet Harbor and more</div></div>'
    '<div style="flex:1"><div class="ph-cover" style="width:100%;height:78px;background:linear-gradient(135deg,#6b4b3b,#2f2f55)"></div><div style="font-size:11px;font-weight:700">Made for you 2</div><div style="font-size:10px;color:var(--e-on-muted)">The Lanterns and more</div></div></div>',
    head("Because you play Marlow Park"),
    row("Open Window", "Quiet Harbor · related to Marlow Park", "", "⋮", pin(5, "right:-2px;top:-6px")),
    row("Lamp Light", "The Lanterns · related to Marlow Park", "", "⋮"),
    head("Not in your library yet"),
    '<div class="ph-row" style="position:relative">' + pin(6, "right:-2px;top:-6px") + '<div class="ph-cover"></div><div class="tx"><div class="a">Paper Boats</div><div class="b">Quiet Harbor · you could ask for it</div></div><span class="ph-chip on" style="flex:none">Ask for this</span></div>',
    nav(0))
ph_mix = phone(top("", "‹", "⋮"),
    '<div class="ph-hero"><div style="width:120px;height:120px;border-radius:8px;display:grid;grid-template-columns:1fr 1fr;gap:2px;overflow:hidden;margin:0 auto">'
    '<i style="background:#2f6b55"></i><i style="background:#1d3b4f"></i><i style="background:#6b4b3b"></i><i style="background:#2f2f55"></i></div>' + pin(7, "right:60px;top:-8px") +
    '<div class="ph-h1">Made for you 1</div><div class="ph-sub">Marlow Park, Quiet Harbor and more · changes tonight</div></div>',
    '<div style="display:flex;gap:10px;padding:4px 12px;justify-content:center;position:relative">' + pin(8, "left:24px;top:-6px") + '<span class="ph-chip">Save as playlist</span><span class="ph-chip">Shuffle</span><span class="ph-chip on">Play</span></div>',
    row("Open Window", "Quiet Harbor · Because you play Marlow Park", "", "⋮", pin(9, "right:-2px;top:-6px")),
    row("Lamp Light", "The Lanterns · New to you", "", "⋮"),
    row("Soft Machine", "Marlow Park · You have not played it for 4 months", "", "⋮"),
    nav(0))
ph_set = phone(top("Playback", "‹", ""),
    head("Shuffle"),
    row("Fewer repeats", "Songs you heard lately come later. This is the default.", "cur", "◉", pin(10, "right:-2px;top:-6px")),
    row("Standard", "Every song has the same chance, every time.", "", "○"),
    row("Include Smart Shuffle in play modes", "Mixes in suggestions, marked, about one in five songs.", "", "●", pin(11, "right:-2px;top:-6px")),
    head("Privacy · Suggestions"),
    row("Show suggestions", "Home rows, radio and Smart Shuffle.", "", "●"),
    row("Suggestions you hid", "3 songs · 1 artist", "", "›", pin(12, "right:-2px;top:-6px")),
    row("Reset what suggestions know about me", "Asks first. Your plays and likes stay.", "", "›"),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">Asked for ideas: your library; your music server\'s similar songs; Deezer\'s related artists. Deezer learns that someone at this server is interested in an artist, not who.</div>',
    nav(2))

# ------------------------------------------------------------------ 1. what it is
b.append(h2("1. What is carried and what is not", "carried"))
b.append(p("<code>docs/20</code> is the design. These are its parts, kept as they are. Cards below cite the section; where this page changes or adds something the card says PROPOSAL."))
b.append('<div class="tablewrap">' + table(["From <code>docs/20</code>", "What it says", "Card"], [
    ("§1 signals and weights", "Played 70 % or more: +1. Skipped under 30 s (only a song the person chose, or a suggestion): -1. Liked +3, saved album +2, followed artist +4, added to a playlist +2. \"Not for me\": song -10, artist hidden. First-run artist picks and imported playlists: +2 per artist.", "REQ-REC-02"),
    ("§1 two time scales", "Recent taste (half-life 30 days) and long-term taste (half-life one year); artist and genre affinities; how adventurous the person is.", "REQ-REC-03"),
    ("§2 candidates", "Related artists (Deezer, ListenBrainz), their top songs, new releases, the person's own past, country charts for a cold start. Never what other people on the server play.", "REQ-REC-04, 19"),
    ("§3 rows", "Made for you (2 to 6 mixes, 30 songs, about 40 % new), Because you play X, New from artists you love, Rediscover and Deeper cuts, Radio, Smart Shuffle; every item carries its reason.", "REQ-REC-07, 08, 12, 14"),
    ("§4 cost", "Nightly per person and after 20 new plays; 2 s of processor per person on a Pi 4 for 10,000 plays; 100 outside calls per person per night at most; rows cached on the phone.", "REQ-REC-20, 22"),
    ("§5 privacy", "The profile is the person's; the Host sees on or off and counts; friends see nothing; asking Deezer tells it that someone at this server likes an artist.", "REQ-REC-19"),
    ("§6 how we know", "Offline hit rate against \"related artists only\"; online share played 30 s and saved; the owner's week.", "REQ-REC-25"),
]) + "</div>")

# ------------------------------------------------------------------ 2. drawings
b.append(h2("2. Drawings", "drawings"))
b.append(p("Four drawings of screens that exist, showing only what changes. They are paper until the owner approves them (D-77); the shapes follow what the real pictures show (the three dots at the end of a row, the action row under a cover; see the <a href=\"atlas.html\">atlas</a>)."))
b.append(frames([
    figure(ph_queue, "<b>Drawing REC-1 · The queue while Smart Shuffle is on (S-33).</b> A suggestion is marked and can be kept or refused in place.", [
        (1, "The sparkle badge and the reason in words. A suggestion is never unmarked. <em>REQ-REC-08, 12</em>"),
        (2, "One tap adds it to the list that is playing (the list's name is on the button). <em>REQ-REC-12</em>"),
        (3, "Not for me: it leaves the queue, the song is never suggested again, Undo shows for 5 seconds. <em>REQ-REC-16</em>")]),
    figure(ph_home, "<b>Drawing REC-2 · Home with suggestions (S-10).</b> Shelves in the order of REQ-REC-07; each item says why.", [
        (4, "A mix is a tile with a generated cover and the artists in it. <em>REQ-REC-09</em>"),
        (5, "The three dots on a suggestion include Not for me. <em>REQ-REC-16</em>"),
        (6, "A song that is not in the library and cannot be played: shown only here, with a button that asks for it, never inside a shuffle or a radio. <em>REQ-REC-06</em>")]),
    figure(ph_mix, "<b>Drawing REC-3 · A mix opens as a playlist page (S-17, read-only kind).</b> It says when it changes and can be kept.", [
        (7, "A 2 by 2 cover made from four covers in the mix; if a cover is missing, the tinted tile the rest of the app uses. <em>REQ-REC-09</em>"),
        (8, "Save as playlist copies today's songs into a playlist of the person's; the mix goes on changing. <em>REQ-REC-09</em>"),
        (9, "Every row carries its reason. <em>REQ-REC-08</em>")]),
    figure(ph_set, "<b>Drawing REC-4 · Where the person controls it (S-72: Playback and Privacy).</b>", [
        (10, "The style of shuffle: Fewer repeats or Standard. <em>REQ-REC-11</em>"),
        (11, "Smart Shuffle in or out of the shuffle button's cycle. <em>REQ-REC-10, 12</em>"),
        (12, "What was hidden, one tap to bring each back. <em>REQ-REC-17</em>")]),
]))
b.append(h3("The rest of the states and flows (added 10 Dec 2026)"))
b.append(p("The shuffle button in its three states and its fallback, Smart Shuffle without a server, the radio, the song menu of a suggestion, the block-an-artist and Not for me flows with Undo, what was blocked and hidden, and Home for a person just starting out. Each is the part of a screen that changes; the screens are the other areas&rsquo;. They are paper until the owner approves them (D-77). Where the picture of a screen shows where a control sits, the zone follows the picture (the atlas): the three dots of an artist page are in the action row under the artist&rsquo;s picture, as on every list page."))
b.append(holes.REC_FRAMES)
b.append(h3("Every control these drawings show"))
b.append(controls([
    K("The shuffle button (Now playing): one tap steps off, shuffle, Smart Shuffle", "Z9", "Steps to the next state and shows it with the icon", "I", "The order of the queue changes at once; the third state needs the server for its suggestions", "REQ-REC-10, 26", "PARTIAL"),
    K("The one-line message after each tap (\"Shuffle is on\")", "Z11", "Names the state that is now on; goes by itself after 2 s; no button", "I", "—", "REQ-REC-26", "MISSING"),
    K("The shuffle button on a list's action row", "Z6", "The same button with the same three states for that list; the state is kept for that list", "I", "The list's play order", "REQ-REC-26", "PARTIAL"),
    K("The song menu: Go to radio", "Z10", "Starts a radio from this song and closes the menu", "S the first sound within 2 s; no server: a snackbar says so", "The queue of REC-8", "REQ-REC-14, 22", "MISSING"),
    K("The song menu of a suggestion: Not for me", "Z10", "Opens the sheet of REC-14", "I", "The Not for me sheet", "REQ-REC-16, 29", "MISSING"),
    K("The song menu: Don't play this artist", "Z10", "Blocks the song's artist for this account and shows Undo", "I the banner or the greyed rows show at once; the server is told behind it", "The artist is blocked; a snackbar with Undo", "REQ-REC-27, 28", "MISSING"),
    K("The artist page's three dots (under the picture)", "Z6", "Opens the artist's menu: Go to radio, Don't play this artist, and the rows the page has", "I", "A bottom sheet", "REQ-REC-14, 28", "MISSING"),
    K("The artist's menu: Go to radio", "Z10", "Starts a radio from the artist", "S the first sound within 2 s", "A queue made from the artist", "REQ-REC-14", "MISSING"),
    K("The artist's menu: Don't play this artist", "Z10", "Blocks the artist; no question first because Undo is offered", "I", "The artist page with its banner (REC-11)", "REQ-REC-28", "MISSING"),
    K("Unblock (the artist page's banner)", "Z4", "Removes the block at once", "I the server is told behind it", "The artist page as before", "REQ-REC-28", "MISSING"),
    K("Undo (snackbar after a block or a Not for me)", "Z11", "Reverses what was just done; the snackbar goes by itself after 5 s", "I", "The song or artist returns", "REQ-REC-16, 28", "MISSING"),
    K("Play anyway (a greyed Blocked song)", "Z5", "Plays that one song once; the block stays", "S within 2 s at home unless the song is downloaded", "The player", "REQ-REC-28", "MISSING"),
    K("The Not for me sheet: This song", "Z10", "Hides the song from suggestions for good and removes the row now", "I", "The row leaves; Undo for 5 s", "REQ-REC-16, 29", "MISSING"),
    K("The Not for me sheet: This artist", "Z10", "Hides the artist from suggestions; the person's own lists are not changed", "I", "The row and the artist's other suggestions leave; Undo for 5 s", "REQ-REC-16, 29", "MISSING"),
    K("The Not for me sheet: Block this artist", "Z10", "As Don't play this artist", "I", "As REC-11", "REQ-REC-28, 29", "MISSING"),
    K("Settings, Suggestions, Blocked artists: Unblock", "Z5", "Removes that block", "I", "The row leaves the list; Undo for 5 s", "REQ-REC-17, 28", "MISSING"),
    K("Settings, Suggestions, Suggestions you hid: Bring back", "Z5", "Makes that song or artist suggestable again", "I", "The row leaves the list", "REQ-REC-17", "MISSING"),
]))

# ------------------------------------------------------------------ 3. requirements
b.append(h2("3. Requirements", "requirements"))
b.append(h3("The shape of it"))

b.append(h3("Blocking and not liking (new, D-82)"))
b.append(controls([
    K("Don't play this artist (the artist page's three dots, which are in the action row under the picture)", "Z6", "Blocks the artist for this account, says what it did and shows Undo for 5 s", "I the page shows the Blocked banner at once; the server is told behind it and, if it cannot be, the banner says so and tries again", "The artist page with a banner; Settings, Suggestions, Blocked artists", "REQ-REC-27, 28", "MISSING"),
    K("Don't play this artist (a song's menu)", "Z10", "The same, from any song", "I", "—", "REQ-REC-27, 28", "MISSING"),
    K("The banner on a blocked artist's page: Unblock", "Z4", "Removes the block; suggestions that were hidden come back at the next run", "I", "The artist page", "REQ-REC-28", "MISSING"),
    K("Settings, Suggestions, Blocked artists: Unblock", "Z4", "Lists every blocked artist with Unblock; empty says so", "S 2 s home / 4 s away to load; Unblock is I", "—", "REQ-REC-28", "MISSING"),
    K("A greyed row \"Blocked\": Play anyway", "Z5", "Plays that one song once, on purpose", "S within 2 s at home unless downloaded", "S-31", "REQ-REC-28", "MISSING"),
]))

b.append(P("REQ-REC-01", "Search and suggestions are made on the server", "MUST",
    "Search, suggestions, mixes and radio shall be made by the person's own Encore server and sent to the app as lists; the app shall never ask an outside music service for them itself, so that a browser or a television client gets the same answers (ADR-R38).",
    "WRONG", "(seen on build 183, 9 Dec 2026, an emulator on a clean test server with the catalogue and YouTube switched off on the server) the app's search returned real-world songs and artists while the server logged no catalogue request: the phone asked an outside service itself. <code>docs/17</code> lists <code>recs/home</code>, <code>recs/radio</code> and <code>recs/feedback</code> as planned and none exists. The destination of the phone's request was not captured.",
    "With the server's catalogue off, a search from the app causes no request from the phone to any address but the server's (read from the server's access log and a capture of the phone's traffic); with the catalogue on, the same search is one call to the server. A request to <code>recs/home</code> from a script with a device token returns the rows.",
    "A traffic capture on the emulator (tooling) + route tests, <code>TC-REC-01</code>.",
    "The thin-client rule is ADR-R38; the finding is this baseline's own measurement. It is also why a browser or television client is cheap (REQ-CLT-01).",
    reuse="ADR-R38 and its table of the calls still made from the phone; the rig in <code>docs/requirements/gen/rig/</code>."))
b.append(O("REQ-REC-02", "A listening profile per person, made from what that person does", "MUST",
    "Each person shall have a profile of their own taste, made only from their own plays, likes, saved albums, followed artists, playlists, \"Not for me\" and the first-run picks, with the weights of <code>docs/20</code> section 1; nothing another person does shall change it.",
    "PARTIAL", "(read) the table <code>play_event</code> exists (person, song, time, milliseconds played, device, context; migration 0001) and the app reports plays; no profile is made from it. The add-on <code>addons/recommendations.py</code> is a stub whose state is always off and which says it is planned as P4-05.",
    "For a made-up person with a known history, the profile's top artists equal the ones the weights give by hand (a table test); a second person with a different history gets a different profile; deleting a person deletes the profile.",
    "Unit tests on made-up histories, <code>TC-REC-02</code>.",
    "D-2 (owner, 21 Oct 2026): \"each one has his own ... recommendation system profile tailored to him\"; D-4 puts recommendations in the first full version. The weights are <code>docs/20</code> section 1.",
    reuse="<code>docs/20</code> section 1; the table <code>play_event</code>."))
b.append(C("REQ-REC-03", "Recent taste and long-term taste", "MUST",
    "The profile shall hold two readings of taste, recent (half-life 30 days) and long-term (half-life one year), the person's artist and genre affinities, and how adventurous the person is (the share of plays on artists new to them); a person with no history shall get none of it and be treated as new (REQ-REC-18).",
    "MISSING", "(read) nothing computes it.",
    "A made-up history whose taste changed 40 days ago: the recent reading follows the change and the long-term reading still shows the old taste; the numbers equal the half-life formula to 3 decimals.",
    "Unit tests, <code>TC-REC-03</code>.",
    "<code>docs/20</code> section 1 (the half-lives and the adventurousness share).",
    reuse="<code>docs/20</code> section 1."))
b.append(h3("Where ideas come from, and what can be played"))
b.append(P("REQ-REC-04", "Ideas come from a ladder of sources, and each rung is optional", "MUST",
    "Suggestions shall be built from these rungs, each added to the ones below it and none required but the first: <b>1</b> the person's own library (tags: genre, year, artist, album artist; songs played in the same session; neighbours on the same album and by the same artist; songs from the person's past they have not played for months); <b>2</b> the music server's similar-songs call (Navidrome's <code>getSimilarSongs</code>, which asks ListenBrainz by default and adds songs from the library when too few come back, <a href=\"08-research.html#R-26\">R-26</a>) when that service is reachable; <b>3</b> the catalogue (Deezer's related artists and top songs, new releases) when the catalogue is on; <b>4</b> a look at the sound of the songs, only if REQ-REC-24 is taken up. The settings page shall say which rungs are in use.",
    "MISSING", "(read) nothing exists; the catalogue module (<code>catalogue.py</code>, <code>deezer.py</code>) already reads Deezer for pictures and search; the music server is Navidrome, whose similar-songs call was not tried on a test server.",
    "With every outside service switched off (rung 1 only) a person with 50 plays gets Home rows made only from files they own, each with a reason; adding rung 2 or 3 adds songs and changes nothing the rung below gave; the settings page lists exactly the rungs that answered in the last run.",
    "A run on a test server with each rung switched on and off, <code>TC-REC-04</code>.",
    "<code>docs/20</code> section 2 has only rung 3 (and the person's past). Rung 1 and 2 are added because a Host may switch the catalogue off, because many of the people this is for have a library of their own and few plays, and because the music server already offers rung 2. Navidrome's similarity depends on outside services it asks itself and has an open issue about one fallback (R-26), so rung 2 is a bonus and is never relied on.",
    reuse="<code>docs/20</code> section 2; Navidrome's similar-songs call; the catalogue module."))
b.append(P("REQ-REC-05", "Suggestions work with the catalogue off and with no internet", "MUST",
    "When the Host has switched the catalogue off (<code>ENCORE_CATALOGUE=0</code>) or the server has no internet, Home rows, radio and Smart Shuffle shall still be made from the library (rung 1 and rung 2 if it answers), shall say so in one line (\"made from your library\"), and shall make no request to any outside address.",
    "MISSING", "(read) nothing exists. The catalogue switch is built and, off, \"no request is ever opened\" (<code>config.py</code>).",
    "On a server with <code>ENCORE_CATALOGUE=0</code> and the network cable out, a person with 200 plays gets at least two Home rows and a working song radio; the server's access log and the capture show no outside request.",
    "Test server with the catalogue off and the network blocked, <code>TC-REC-05</code>.",
    "A Host can turn the catalogue off (ADR-R47, <code>docs/35</code>) and the product is for strangers in any setup; a feature that only works with a third party's service would fail the ones who most wanted no outside calls.",
    reuse="ADR-R47; the catalogue switch."))
b.append(P("REQ-REC-06", "A suggestion is only offered if it can be played, and what \"can be played\" means", "MUST",
    "An item shall appear in a shuffle, a radio or a Home row of songs only if it can be played now by one of these: <b>in the library</b> (a file the music server has); <b>from the web</b> (the YouTube add-on is on and the song resolves); a song that cannot be played now but could be obtained (the Host runs Soulseek or Lidarr and the person may ask for songs) shall appear only in the separate row \"Not in your library yet\" with the button \"Ask for this\" and never inside a shuffle or a radio; an item that cannot be played or asked for shall not appear at all, not be greyed.",
    "MISSING", "(read) nothing exists; the YouTube add-on and the request routes exist (<code>docs/35</code>, REQ-IMP); how a catalogue song is proved playable before it is shown was not checked.",
    "Switch YouTube off and the Soulseek add-on off: no row contains a song that is not in the library. Switch YouTube on: songs from the web appear marked, and each one plays within the time of REQ-NFR-04 or is removed on the next run. Switch Soulseek on: \"Not in your library yet\" appears with the button, and the button makes a request that REQ-IMP shows.",
    "A run on a test server in each of the four add-on settings, <code>TC-REC-06</code>.",
    "<code>docs/20</code> says \"every suggestion is playable (owned or from YouTube)\". The owner's setups include servers with no YouTube and with Soulseek only, so the rule is written for each source; the separate row keeps a song nobody can play now out of the listening flow.",
    reuse="REQ-IMP (requests); <code>docs/35</code> section 2."))
b.append(h3("What Home and the mixes show"))
b.append(C("REQ-REC-07", "Home shelves and when each refreshes", "MUST",
    "Home shall offer, in this order and each only when it has something to show: <b>Made for you</b> (2 to 6 mixes of 30 songs, about 40 % new to the person, made nightly); <b>Because you play X</b> (for the three most recently played artists; nightly); <b>New from artists you love</b> (releases of the last 4 weeks; daily; one entry in the bell per release and no phone notification unless the person switches one on, ADR-R44); <b>Rediscover</b> and <b>Deeper cuts</b> (from the person's own past; weekly); and, when REQ-REC-06 allows it, <b>Not in your library yet</b>. No song shall be in two shelves and at most two songs by one artist in a shelf.",
    "MISSING", "(read) Home today has the greeting, shortcuts, \"New from artists you play\" (what everybody added), the person's playlists and the Year in Music card; the real picture on build 183 shows them (S-10). No shelf above exists.",
    "A made-up person with 500 plays gets the shelves above with the stated sizes; none has a song twice or more than two of one artist; a new release by a followed artist adds one bell entry.",
    "Unit tests on made-up histories + a picture of Home with each shelf, <code>TC-REC-07</code>.",
    "<code>docs/20</code> section 3 (the rows and their refresh) and ADR-R44 (the bell).",
    reuse="<code>docs/20</code> section 3; the Home screen S-10."))
b.append(C("REQ-REC-08", "Every suggestion says why", "MUST",
    "Every suggested item, in a shelf, a mix, a radio or the queue, shall carry its reason in words in the same place on every screen (under the title, in the secondary colour): \"Because you play Marlow Park\", \"You have not played it for 4 months\", \"New to you\", \"Made from your library\".",
    "MISSING", "(read) nothing exists.",
    "Every item the REC tests make has a non-empty reason that names an artist or a rule that exists in the person's profile; a screenshot of each of the four surfaces shows the reason in the same place.",
    "Inspection of the pictures + a test on the lists, <code>TC-REC-08</code>.",
    "<code>docs/20</code> section 3 (\"every item carries its reason\").",
    reuse="<code>docs/20</code> section 3."))
b.append(P("REQ-REC-09", "A mix is a page like a playlist, with a cover, a name and a way to keep it", "SHOULD",
    "A mix shall open as the playlist page (S-17) in a read-only kind: a cover of four covers from the mix (the tinted tile where one is missing), the name \"Made for you 1\" with the artists it is mostly made of, the words \"changes tonight\", Play, Shuffle, Save as playlist (which copies the songs of today into a playlist of the person's, so a mix is never lost by a refresh) and a reason under each row; \"Not for me\" is on each row's menu.",
    "MISSING", "(read) the playlist page exists; no read-only suggestion kind exists. The real Home picture shows lettered tiles for covers (\"SL\"), which a mix cover must not repeat.",
    "A mix opens within the time of REQ-NFR-03; Save as playlist makes a playlist of the same 30 songs in under 2 s and the mix is unchanged afterwards; a mix with fewer than four covers shows the tinted tiles of the rest of the app.",
    "Walk on the emulator + a picture, <code>TC-REC-09</code>.",
    "The owner asked for a visually appealing app (D-80); a collage is the usual answer. The generated name and 2 by 2 cover are ours; Spotify's own are not copied.",
    reuse="The playlist screen S-17 (<code>features/library</code>); the lettered, tinted tile the app uses for a missing cover."))
b.append(h3("Shuffle: what the button does"))
b.append(O("REQ-REC-10", "The app has more than one kind of shuffle, as Spotify's does: shuffle and Smart Shuffle", "MUST",
    "The app shall offer shuffle in more than one kind: a plain shuffle and a Smart Shuffle that mixes suggestions into what is playing; the person shall be able to tell which one is on. How the button steps through them is REQ-REC-26.",
    "PARTIAL", "(read) <code>playback/queue_model.dart</code> has a boolean shuffle (on or off; the order is a random permutation, <code>_shuffled</code>); the button and the media-session shuffle mode exist; there is no Smart Shuffle and no style. Not walked.",
    "A person can switch from a plain shuffle to a Smart Shuffle on a playlist and can see which is on.",
    "Walk on the emulator + a handler test of the media-session shuffle mode, <code>TC-REC-10</code>.",
    "The owner (D-80): \"we have different type of shuffles just like in spotify but we dont have it ready yet\". Spotify's kinds are in its own support page: shuffle, two styles and Smart Shuffle (<a href=\"08-research.html#R-25\">R-25</a>).",
    reuse="Spotify's shuffle kinds (R-25); the queue model."))
b.append(P("REQ-REC-11", "Two styles of shuffle: Fewer repeats (the default) and Standard", "SHOULD",
    "Shuffle shall come in two styles chosen under Settings, Playback: <b>Standard</b> (every song has the same chance and nothing is remembered: today's behaviour) and <b>Fewer repeats</b> (the default: the phone makes five random orders of the list and keeps the one with the best freshness score, where a song the person played in the last 7 days counts against an order the earlier it is placed). The rule is written once and every client repeats it (REQ-CLT-01); it uses the play history the phone already holds so it works offline.",
    "MISSING", "(read) only the standard random order exists.",
    "On a list of 100 songs where 20 were played yesterday, over 1,000 runs the mean number of those 20 in the first 20 places is at least 30 % lower with Fewer repeats than with Standard, and no song is missing or doubled; the order is made in under 100 ms for 5,000 songs on the mid-range phone.",
    "A statistical unit test + a timing, <code>TC-REC-11</code>.",
    "Spotify's two styles and the idea (five orders, a freshness score) are from its own pages (R-25: \"chooses the best option from multiple random sequences based on a freshness score\"); the pages give no formula, so the five, the 7 days, the 30 % and the 100 ms are ours.",
    reuse="Spotify's styles (R-25); the play history on the phone."))
b.append(P("REQ-REC-12", "Smart Shuffle: marked suggestions, kept or refused in place", "SHOULD",
    "In Smart Shuffle about one song in five shall be a suggestion (REQ-REC-04, 06) in a list of at least 10 songs the person owns or has; every suggestion shall be marked with a sparkle and the words \"Suggested\" in the queue, on Now playing and in the notification, with its reason; one tap on <b>Add to &lt;the list&gt;</b> keeps it; <b>Not for me</b> removes it and teaches the profile (REQ-REC-16); a suggestion skipped in under 30 s counts as a skip (-1, <code>docs/20</code>). Smart Shuffle is not offered inside a Jam (the queue is shared), in offline mode, or on a list with fewer than 10 songs; if the server cannot be reached during Smart Shuffle the list goes on as a plain shuffle and the queue says so once.",
    "MISSING", "(read) nothing exists. The queue screen exists (S-33; real picture on build 183: Now playing, Next up, Save and Clear).",
    "On a 20-song playlist 3 or 4 of every 20 played songs are suggestions, each marked in all three places; Add keeps one in the playlist; the third tap of the shuffle button is absent in a Jam and offline; with the server stopped the next song still plays.",
    "Walk on the emulator + a handler test, <code>TC-REC-12</code>.",
    "<code>docs/20</code> says about one in five and marked; the minimum of 10 songs and the three places the mark must show are ours. Spotify's pages do not state a share or a minimum (R-25: a search summary said one in three above 15 songs; that was not on the page and is not used). The ratio is the first thing to tune after the owner's week.",
    reuse="<code>docs/20</code> section 3; the queue screen."))
b.append(P("REQ-REC-13", "Tapping a song while shuffling plays it next and leaves the shuffle alone", "SHOULD",
    "While a list is shuffled, a tap on a song of that list shall play that song next and keep the rest of the order, not reshuffle it.",
    "WRONG", "(read 10 Dec 2026) a tap on a song of a list plays the list again through the queue's <code>replace</code> with the shuffle kept on (<code>app/lib/playback/playback_engine.dart:734</code>–735), and <code>replace</code> draws a new random order for every song after the tapped one (<code>app/lib/playback/queue_model.dart:227</code>–234): the rest is reshuffled.",
    "On a shuffled 20-song list, a tap on a song makes it the next song and the songs after it are the same as before the tap.",
    "Walk on the emulator, <code>TC-REC-13</code>.",
    "Spotify added exactly this for free and paid listeners in November 2025 (R-25); it is the complaint everybody has about a shuffled list.",
    reuse="Spotify's behaviour (R-25)."))
b.append(h3("Radio, feedback and control"))
b.append(C("REQ-REC-14", "A radio from any song, album or artist", "MUST",
    "The three dots of a song, an album and an artist shall offer <b>Go to radio</b>: a queue made from the seed's artist, the related artists' best songs and matching songs of the library, first sound within 2 seconds, each item with its reason.",
    "MISSING", "(read) nothing exists; the song menu today (real picture, build 183) offers Add to Liked Songs, Add to playlist, Download, Play next, Add to queue, Go to album, Go to artist and Sleep timer.",
    "From a song a radio of 50 songs is made; first sound within 2 seconds of the tap on the home network with the data cached (REQ-NFR-04 for a server song); with the catalogue off (REQ-REC-05) the radio is made from the library.",
    "Route test + walk, <code>TC-REC-14</code>.",
    "<code>docs/20</code> section 3 (Radio from any song or artist, on demand, within 2 seconds); the route is <code>recs/radio?seed=</code> (<code>docs/17</code>).",
    reuse="<code>docs/20</code> section 3; the song menu."))
b.append(P("REQ-REC-15", "A radio does not end by itself", "SHOULD",
    "A radio shall add twenty more songs when five are left, with the same rules as the first fifty, and shall say \"Radio · Marlow Park\" as the place it plays from.",
    "MISSING", "(read) nothing exists.",
    "A radio left to play for 3 hours never runs out and never repeats a song within 100 songs.",
    "Test over a long run, <code>TC-REC-15</code>.",
    "A radio that ends is a playlist; the point of a radio is that it goes on. The five and the twenty are ours.",
    reuse="REQ-REC-14."))
b.append(C("REQ-REC-16", "Not for me", "MUST",
    "A song, a mix row or a suggestion's menu shall offer <b>Not for me: this song</b> and <b>Not for me: this artist</b>; the choice takes the song out of the list at once, is never suggested again unless the person undoes it (-10 for a song, the artist hidden from suggestions), shows <b>Undo</b> for 5 seconds, and changes only that person's rows.",
    "MISSING", "(read) nothing exists; <code>recs/feedback</code> is planned (<code>docs/17</code>).",
    "A person hides a song and an artist: neither appears in any shelf, mix, radio or Smart Shuffle on the next run, nor in the current queue; another person's suggestions are unchanged; Undo within 5 seconds restores both.",
    "Route test + walk, <code>TC-REC-16</code>.",
    "<code>docs/20</code> section 1 (-10 and hide the artist) and the roadmap's P4-01 (\"Not for me\" is part of the first version).",
    reuse="<code>docs/20</code> section 1."))
b.append(P("REQ-REC-17", "The person can see, undo, reset and turn off what suggestions know", "MUST",
    "Under Settings, Privacy the person shall have: <b>Show suggestions</b> (off: no shelves, no radio, no Smart Shuffle state; nothing is deleted); <b>Suggestions you hid</b> (the songs and artists with one tap each to bring them back); <b>Reset what suggestions know about me</b> (asks first; clears the profile; keeps the plays, likes and playlists); and a list of which outside services were asked in the last run and what each learns. A play made in Private listening shall never feed the profile (<code>docs/20</code>).",
    "MISSING", "(read) Private listening exists and keeps a play out of the history (real picture of Settings, Privacy & your music, build 183); the rest does not.",
    "Each of the four works on the emulator; after Reset the Home shelves are those of a new person; after Show suggestions off nothing is requested from <code>recs/*</code> (server log).",
    "Walk on the emulator + a route test, <code>TC-REC-17</code>.",
    "A person must be able to steer and undo what a system learns about them; Spotify's support page shows a switch for Smart Shuffle (<a href=\"08-research.html#R-25\">R-25</a>) and, from a search summary of its newsroom, a taste profile that lets a person exclude plays (<a href=\"08-research.html#R-34\">R-34</a>). The four controls are ours.",
    reuse="Settings, Privacy & your music (S-72)."))
b.append(P("REQ-REC-18", "A person with five plays, and a library with none", "MUST",
    "A person with fewer than 20 plays shall get shelves made from the first-run picks (<code>docs/20</code>: +2 per picked artist), the person's liked songs and the library's most played artists, labelled \"Just starting out: the more you listen, the better this gets\"; a server with nobody's plays shall still show \"Start with something\" built from the library's artists, with no empty shelf and no spinner.",
    "PARTIAL", "(read) Home has a \"Start with something\" empty state drawn in the inventory (state Z); the artist picks of <code>docs/20</code> (A5) are not built.",
    "A new person on a 22-song library sees a Home with at least one shelf within 2 seconds of opening; picking three artists changes the shelf; no shelf is empty.",
    "Walk on the emulator on the rig, <code>TC-REC-18</code>.",
    "<code>docs/20</code> cold start uses country charts, which need the catalogue; strangers' servers will often have neither history nor catalogue, so the library itself is the first source.",
    reuse="<code>docs/20</code> sections 1 and 2."))
b.append(C("REQ-REC-19", "Nothing leaves the server about what a person plays, and nobody sees another's taste", "MUST",
    "Suggestions shall never be made from what other people on the server play; the Host shall see only whether suggestions are on and counts; friends shall see nothing unless the person shares activity (REQ-SOC); no listening data shall leave the server except the artist names asked of the catalogue, which shall be said in the privacy text (\"Deezer learns that someone at this server likes an artist, not who\") and shall be cached for everybody for 30 days.",
    "MISSING", "(read) nothing exists to check.",
    "A test with two people on one server: person A's plays never change person B's shelves; the server's outbound requests during a run contain artist names only, no person id, no device, no time of listening; the privacy text on the settings page says this.",
    "Test with a capture of the outbound requests, <code>TC-REC-19</code>.",
    "<code>docs/20</code> section 5 and <code>docs/21</code>.",
    reuse="<code>docs/20</code> section 5."))
b.append(h3("Cost, the machines it runs on, and keeping it good"))
b.append(C("REQ-REC-20", "Cost and schedule", "MUST",
    "The nightly pass shall use at most 2 seconds of processor per person for a history of 10,000 plays on a Raspberry Pi 4 class machine, at most 100 outside calls per person per night, and shall run after 20 new plays as well; it shall never run while a person is waiting for a screen.",
    "UNKNOWN", "(read) nothing exists to measure; the measurement is M-13 on the NFR page.",
    "M-13 gives at most 2 s (10,000 plays) and 100 calls on the lowest machine the installer supports.",
    "Measurement M-13, <code>TC-REC-20</code>.",
    "<code>docs/20</code> section 4. The numbers are its own and are only tested here.",
    reuse="<code>docs/20</code> section 4."))
b.append(P("REQ-REC-21", "A pass that was missed because the machine was asleep or off is made up on waking", "SHOULD",
    "If the nightly pass did not run (the computer was asleep, switched off or had no power for a night, as a laptop or a Raspberry Pi on a shelf will be), the pass shall run once soon after the server starts or wakes, at low priority, so that Home has fresh shelves by the time the person opens the app; the shelves shall say when they were made.",
    "MISSING", "(read) the server's hourly jobs (<code>scanner</code>, <code>cover_finder</code>) run on a timer in the process; whether they catch up after a gap was not checked.",
    "Stop the server for 30 hours, start it: within 10 minutes the pass has run once and the shelves carry that day's date.",
    "Test with a stopped server, <code>TC-REC-21</code>.",
    "The owner expects the server to run on a spare Windows laptop or a Raspberry Pi (D-80); both sleep and lose power more often than a rack machine (REQ-INS-05, 06).",
    reuse="The server's job timer."))
b.append(C("REQ-REC-22", "Shelves are kept on the phone and open with no server", "SHOULD",
    "The app shall keep the last shelves and mixes it was given and show them with no server, marked with the time they were made; Smart Shuffle and radio need the server and say so in a sentence when it cannot be reached (REQ-REC-12).",
    "MISSING", "(read) nothing exists.",
    "With the server stopped, Home shows the last shelves within the time of REQ-NFR-02 and each has its time; a radio from a song says it needs the server.",
    "Walk on the emulator with the rig's server stopped, <code>TC-REC-22</code>.",
    "<code>docs/20</code> section 4 (\"the app caches rows for offline\").",
    reuse="<code>docs/20</code> section 4."))
b.append(C("REQ-REC-23", "The Host can switch suggestions off", "MUST",
    "The add-on <code>recommendations</code> (\"Suggestions\", default runs) shall have a switch on the admin Settings page and a command (<code>encore addon recommendations off</code>); off removes the shelves, the radio entries and the third state of the shuffle button from every app through <code>GET info</code> features, and deletes nothing already learned.",
    "PARTIAL", "(read) the add-on exists as a manifest whose state is always off (<code>addons/recommendations.py</code>, <code>planned=P4-05</code>); the switch and the feature word are not built.",
    "Switching it off on the test server removes the three things from the app on the next refresh; switching it on brings them back with the same profile.",
    "Route test + walk, <code>TC-REC-23</code>.",
    "<code>docs/35</code> section 2 (\"Suggestions (recommendations), made-for-you shelves, runs or off, default runs\") and the rule that off is safe.",
    reuse="<code>docs/35</code>; the add-on model."))
b.append(P("REQ-REC-24", "Looking at the sound of the songs (audio analysis): a later, optional step", "COULD",
    "If decision A-8 says yes, the server shall be able to analyse the sound of the songs on the Host's own computer (no file leaves it), off by default, with the time and disk it needs shown before it is switched on, and use the result as rung 4 of REQ-REC-04: songs that sound alike, for a library with poor tags (as files from Soulseek often have) or no outside similarity.",
    "MISSING", "(read) nothing exists; the music server has a plugin route for audio-based similarity (R-26).",
    "M-15 gives the time and cost for a 5,000-song FLAC library on the lowest machine; with it on, a radio from a song with no tags returns songs that sound alike (judged by the owner's ear on the rig library, since a sound measure has no other judge).",
    "Measurement M-15 + a listening test, <code>TC-REC-24</code>.",
    "Plexamp does exactly this on the person's own server and users report a first analysis of days to weeks (<a href=\"08-research.html#R-27\">R-27</a>), a cost the Host must see first. COULD because nothing else in this area depends on it.",
    reuse="Navidrome's plugin interface (R-26) before anything of our own."))
b.append(C("REQ-REC-25", "How we know it is good", "SHOULD",
    "Before the owner's week, the hit rate shall be measured offline on made-up histories and, with each person's consent, on real ones: recommend from history up to day d and count how many songs played in the following week were in the shelves, against a baseline of \"related artists only\"; online, the share of shown items played for 30 seconds or saved, per shelf.",
    "MISSING", "(read) no measurement exists.",
    "The hit rate at 30 songs beats the baseline by at least 20 % (relative) on the made-up histories and the number is written in <code>docs/evidence</code>; the owner's verdict after a week of his own listening is the P4 exit criterion (<code>docs/08</code>).",
    "A script and a written result, <code>TC-REC-25</code>.",
    "<code>docs/20</code> section 6; the 20 % is ours.",
    reuse="<code>docs/20</code> section 6."))

b.append(P("REQ-REC-26", "How the shuffle button steps: off, shuffle, Smart Shuffle, one tap each", "MUST",
    "The shuffle button shall step through three states with one tap each, in this order: <b>off</b> (the list plays in its order), <b>shuffle</b> (a random order in the style chosen, REQ-REC-11) and <b>Smart Shuffle</b> (shuffle with marked suggestions, REQ-REC-12); the icon shows the state and a one-line message names it each time (\"Smart Shuffle is on\"); when suggestions are off for the person or the Host (REQ-REC-17, 23) the button has two states; a state set on a list is kept for that list until the person changes it; the same button, with the same states, is on Now playing (Z9) and on the action row of a list (Z6).",
    "PARTIAL", "(read) the button exists with two states (see REQ-REC-10).",
    "A person taps the button three times on a playlist of 20 songs: the order is the list's, then random, then random with marked suggestions; the third tap is absent when suggestions are off; the state of a list is the same when the person comes back to it.",
    "Walk on the emulator, <code>TC-REC-26</code>.",
    "Spotify's support page gives this cycle (off, shuffle, Smart Shuffle) and says Smart Shuffle is for playlists and Liked Songs (<a href=\"08-research.html#R-25\">R-25</a>); the messages, the per-list memory and the two-state fallback are ours.",
    reuse="Spotify's cycle (R-25); the shuffle button of the app."))

# ------------------------------------------------------------------ the button table

b.append(O("REQ-REC-27", "A person can block an artist for their own account and say they do not like a suggestion", "MUST",
    "A person shall be able to block an artist for their own account, so that artist is no longer suggested to them, and to say about any suggestion that they do not like it; neither changes anything for another person.",
    "MISSING", "(read) nothing exists: no block, no hidden artist and no Not for me (REQ-REC-16) in <code>app/lib</code> or the server; <code>recs/feedback</code> is planned (<code>docs/17</code>).",
    "A person blocks an artist from the artist page and from a song's menu: none of that artist's songs appear in any shelf, mix, radio or Smart Shuffle on the next run nor in the current queue; another person's suggestions are unchanged; Undo works for 5 s; the blocked list is in Settings with Unblock; Not for me is on every suggestion.",
    "A walk with two accounts and a test of the next run, <code>TC-REC-27</code>.",
    "The owner (D-82): \"i would imagine blocking an artist for my account to be a thing, or having something recommended that i dont like\".",
    reuse="REQ-REC-16 (Not for me); <code>docs/20</code> section 1 (minus 10 for the song and hide the artist)."))
b.append(P("REQ-REC-28", "Block, case by case: where it is set, what it does, how it is undone", "MUST",
    "Block shall be set from the artist page (the three dots), from a song's menu and from the Not for me sheet, and undone with Undo for 5 s, with Unblock on the artist's banner and from Settings, Suggestions, Blocked artists. It shall mean: <b>never</b> in suggestions, shuffle, Smart Shuffle, radio, Made for you or New from artists; in a list the person plays (an album, a playlist, Liked Songs) a blocked artist's songs are shown greyed as Blocked and are skipped by Play, Next and shuffle, with Play anyway on the row; a song the person taps on purpose elsewhere plays; search still finds the artist and marks it; downloads, Liked Songs and Year in Music are unchanged; <b>in a Jam the queue is shared, so the block does not change what plays for everybody</b>: the person's phone says so once and they can leave, and nothing is skipped silently. The block lives on the server so it follows the person to every device.",
    "MISSING", "(read) nothing exists. Spotify's mobile app has Don't play this artist in the artist page's menu; staff say it stops the artist being played but songs can still appear in playlists and recommendations, and users report it is not reliable or synced across devices (<a href=\"08-research.html#R-43\">R-43</a>: forum posts and press, from a search summary).",
    "TC-REC-28: with an artist blocked, a 20-song playlist of which 4 are the artist's plays 16 songs through Play, Next and shuffle and shows 4 greyed rows; a radio, a mix and Smart Shuffle of 50 songs contain none; the same account on a second phone shows the block within 10 s; in a Jam the block changes nothing and the note appears once; Unblock brings the songs back to the next suggestion run.",
    "A walk with two phones and a Jam, a test of the filter in the suggestion pass, <code>TC-REC-28</code>.",
    why="Spotify's feature is reported to leak (playlists, recommendations, devices), so every case is written down to be checkable. Skipping in the person's own lists (rather than playing them) is the advisor's pick because a block that still plays the artist is the complaint; the owner may overrule it and choose \"play but mark\". The Jam rule follows from the queue being shared (<code>docs/33</code>).",
    reuse="REQ-REC-16; the Undo snackbar; the suggestion pass filter; Settings, Suggestions (REQ-REC-17)."))
b.append(P("REQ-REC-29", "The Not for me sheet: three choices, the lightest first, each saying what it does", "SHOULD",
    "On a suggestion, a mix row or a radio row, Not for me shall open a sheet (REC-14) with three choices in this order, each with one line under it that says what it will do: <b>This song</b> (never suggested again; the row leaves now), <b>This artist</b> (not suggested; the person's own lists, shuffle of them and search are unchanged), and <b>Block this artist</b> (REQ-REC-28). Each shall show Undo for 5 seconds. Not for me shall be offered only on a row the system suggested, never on a song the person put in a list themselves; for those the song menu has Don't play this artist.",
    "MISSING", "(read) nothing exists. REQ-REC-16 gives two choices (the song, the artist) without a sheet; REQ-REC-28 adds the block.",
    "TC-REC-29: on a suggestion the sheet shows the three lines; each choice does what its line says and no more (This song leaves the artist's other songs; This artist leaves a playlist that holds the artist's songs untouched; Block follows the cases of REQ-REC-28); Undo restores each; the sheet is not offered on a song of the person's own playlist; the sheet's rows are 48 dp tall.",
    "A walk with two accounts and a test of the suggestion pass, <code>TC-REC-29</code>.",
    why="The owner named two things in one sentence, blocking an artist and having something recommended that they do not like (D-82). REQ-REC-16 and 28 give both; one sheet puts them side by side in words so the person can tell a dislike of one song, a dislike of what is suggested from an artist, and a block of an artist apart. The three choices and their order are the advisor's.",
    reuse="REQ-REC-16 and 28; the bottom sheet of the song menu (S-34)."))
b.append(P("REQ-REC-30", "The one-time notes of suggestions: one sentence, said once, gone when the cause is gone", "SHOULD",
    "Every note that suggestions, shuffle, radio and blocks show in place of a screen's content shall be one plain sentence, shall appear once per cause (not at every tap), shall go when its cause goes, shall never become a phone notification, and shall be read by TalkBack as one sentence. The sentences are: <b>Smart Shuffle paused.</b> \"Your server cannot be reached, so this is a plain shuffle.\" (REC-6); <b>Go to radio with no server:</b> \"A radio needs your server, and it cannot be reached. Try again when it can.\" (REC-9); <b>a block in a Jam:</b> \"You blocked &lt;artist&gt;. In a Jam everybody hears the same list, so their songs still play.\" (REC-13); <b>a new person:</b> \"Just starting out. The more you listen, the better this gets.\" below 20 plays (REC-17); <b>old shelves:</b> \"Made &lt;when&gt; · your server cannot be reached, so these are the last ones\" (REC-17).",
    "MISSING", "(read) none of the five exists; the connection strip (S-90) is the app's one standing sentence for an outage and is not changed by this card.",
    "TC-REC-30: each note appears on its cause and not before; a second tap on the same cause does not repeat it; it is gone within 2 s of the cause ending; a TalkBack walk reads each as one sentence; none reaches the notification shade.",
    "A walk with the server stopped and a TalkBack walk, <code>TC-REC-30</code>.",
    why="The words follow the rule of the whole baseline that an error is one sentence with what to do (<code>docs/15</code>); a note that repeats at every tap is the kind of noise the owner complained about for the notification per playlist (D-77). The sentences are the advisor's.",
    reuse="The connection strip S-90 (REQ-ONB); the snackbar of the app."))

b.append(h3("The shuffle button, state by state"))
b.append('<div class="tablewrap">' + table(["State", "Icon", "What plays", "The message", "Needs the server?"], [
    ("Off", "crossed arrows, grey", "The list in its order.", "\"Shuffle is off\"", "No"),
    ("Shuffle", "crossed arrows, green", "A random order in the style chosen (Fewer repeats or Standard, REQ-REC-11), made on the phone.", "\"Shuffle is on\"", "No"),
    ("Smart Shuffle", "crossed arrows with a sparkle, green", "The shuffle, with a marked suggestion about every fifth song (REQ-REC-12).", "\"Smart Shuffle is on\"", "Yes, for the suggestions; without it, plain shuffle and one note in the queue"),
]) + "</div>")

# ------------------------------------------------------------------ 4. controls
b.append(h2("4. Every control that suggestions add or change", "controls"))
b.append(p("Zones and classes are the rules of <a href=\"02-nfr.html#rules\">REQ-NFR-18 and 19</a>. Screens are the other areas'; this table says what is added to them."))
b.append(controls([
    K("Shuffle button (three states)", "Z9", "Steps off, shuffle, Smart Shuffle and shows the state.", "I", "Re-orders the queue; names the state in one line.", "REQ-REC-10, 26", "PARTIAL"),
    K("Shuffle button on a list's action row", "Z6", "The same button, on a playlist, album or Liked Songs page.", "I", "Starts the list in that state.", "REQ-REC-10, 26", "PARTIAL"),
    K("Sparkle badge and reason on a suggestion", "Z5", "Marks a suggestion in the queue, on Now playing and in the notification.", "I", "Nothing: it is a label.", "REQ-REC-08, 12", "MISSING"),
    K("Add to &lt;the list&gt; on a suggestion", "Z5", "Keeps the suggestion in the list that is playing.", "I", "Adds it; the mark goes; the change is sent behind it.", "REQ-REC-12", "MISSING"),
    K("Not for me on a suggestion or a row", "Z10", "Takes the song or artist out and teaches the profile.", "I", "Removes it now; shows Undo for 5 s.", "REQ-REC-16", "MISSING"),
    K("Undo (after Not for me)", "Z11", "Brings back what was just hidden.", "I", "Puts it back; the profile is corrected.", "REQ-REC-16", "MISSING"),
    K("A Made for you tile", "Z4", "Opens the mix.", "S", "The mix page; shelves cached for no server.", "REQ-REC-07, 09, 22", "MISSING"),
    K("Play on a mix", "Z6", "Plays the mix from the top.", "S", "The player, first sound as REQ-NFR-04.", "REQ-REC-09", "MISSING"),
    K("Save as playlist on a mix", "Z6", "Copies today's songs into a playlist of the person's.", "S", "A new playlist; a snackbar names it.", "REQ-REC-09", "MISSING"),
    K("Go to radio in a song's, album's or artist's menu", "Z10", "Starts a radio from the seed.", "S", "A queue of 50 songs that goes on.", "REQ-REC-14, 15", "MISSING"),
    K("Ask for this in Not in your library yet", "Z5", "Asks the Host's source for the song.", "S", "A request that REQ-IMP shows; the row shows it was asked.", "REQ-REC-06", "MISSING"),
    K("Shuffle style (Fewer repeats, Standard)", "Z4", "Chooses how shuffle orders songs.", "I", "Applies to the next shuffle.", "REQ-REC-11", "MISSING"),
    K("Include Smart Shuffle in play modes", "Z4", "Puts the third state in or out of the shuffle button's cycle.", "I", "The button's cycle.", "REQ-REC-10, 12", "MISSING"),
    K("Show suggestions", "Z4", "Turns Home shelves, radio and Smart Shuffle on or off for this person.", "I", "The shelves go or return; nothing is deleted.", "REQ-REC-17", "MISSING"),
    K("Suggestions you hid", "Z4", "Lists hidden songs and artists, one tap each to bring them back.", "L", "Restores one; the next run may suggest it.", "REQ-REC-17", "MISSING"),
    K("Reset what suggestions know about me", "Z11", "Clears the profile after asking.", "S", "Home shows a new person's shelves.", "REQ-REC-17", "MISSING"),
    K("The Host's Suggestions switch (admin Settings)", "Z4", "Turns the add-on on or off for everybody.", "S restart note", "Removes or returns the three things from the apps.", "REQ-REC-23", "PARTIAL"),
]))

b.append(h2("5. Decision taken (A-8)", "decisions"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-8", "Look at the sound of the songs (audio analysis) as a fourth source of ideas? (REQ-REC-24)",
     "(a) <strong>Not now</strong>: rungs 1 to 3 already give suggestions with or without outside services, and nothing here depends on analysis. (b) <strong>Yes, through the music server's own plugin route</strong> (<a href=\"08-research.html#R-26\">R-26</a>): little of our own to keep; the cost (days on a Pi, Plexamp users say, <a href=\"08-research.html#R-27\">R-27</a>) is shown before it is switched on. (c) <strong>Our own analysis</strong>: the most work and the most to keep up. <strong>Advisor's pick: (a) now, (b) when the owner has used the first three rungs for a week and finds them poor for files with bad tags.</strong>",
     "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> Not now (a); the music server’s own plugin route (b) is the designed later add-on, switched on only after the owner has used the first three rungs for a week and finds them poor for files with bad tags; its cost is shown before it is switched on."],
]))
b.append(h2("6. Test cases owed", "tests"))
b.append(tests([
    ("TC-REC-01", "REQ-REC-01", "A traffic capture on the emulator (tooling, allowed under the freeze) + route tests"),
    ("TC-REC-02, 03", "REQ-REC-02, 03", "Unit tests on made-up histories"),
    ("TC-REC-04, 05, 06", "REQ-REC-04, 05, 06", "A run on a test server with each source and add-on switched on and off"),
    ("TC-REC-07, 08, 09", "REQ-REC-07, 08, 09", "Unit tests + a picture of each shelf and the mix page"),
    ("TC-REC-10 to 13, 26", "REQ-REC-10 to 13, 26", "Walks on the emulator, a statistical test for the style, a handler test"),
    ("TC-REC-14, 15, 16, 17", "REQ-REC-14 to 17", "Route tests and walks"),
    ("TC-REC-18 to 23", "REQ-REC-18 to 23", "Walks on the rig, a capture of outbound requests, M-13, a stopped-server run"),
    ("TC-REC-24, 25", "REQ-REC-24, 25", "M-15 and a listening test; the offline hit-rate script"),
    ("TC-REC-27, 28", "REQ-REC-27, 28", "A walk with two accounts and a Jam; a test of the filter in the suggestion pass"),
    ("TC-REC-29, 30", "REQ-REC-29, 30", "A walk with two accounts; a walk with the server stopped and a TalkBack walk"),
]))
page("req-rec.html", "Suggestions and shuffle (REQ-REC)", "Suggestions and shuffle",
     "Suggestions, radio and the kinds of shuffle",
     "How Encore makes Home shelves, radio and Smart Shuffle for each person, with or without outside services, and exactly what the shuffle button does. Carried from the old design, with the gaps filled.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Nothing in this area is built: the add-on is a stub and shuffle is a plain random order. The weights and rows are <code>docs/20</code>'s; numbers marked PROPOSAL are the advisor's. Spotify's behaviour is quoted from its own pages (<a href=\"08-research.html#R-25\">R-25</a>); what the pages do not say is not claimed.",
     "".join(b))
print("rec written")
