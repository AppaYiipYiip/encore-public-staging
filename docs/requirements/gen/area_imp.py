from carry import *
import cards_new
import asbuilt

b = []
b.append(decided([
    "<strong>Importing and requesting are carried from the inventory and the earlier decisions</strong>; the owner has not complained about them in the words quoted in this baseline. D-67 is the owner's own number for speed: a 200-song YouTube Music playlist imported in 8 min 40 s at a 1.5 s pace in the test, and the pace is 3 to 8 s (4 by default, about 13 minutes) so that YouTube is not stressed.",
    "<strong>The \"connect your download service\" sheet is here</strong>, not under downloads: it connects the server's request service (Lidarr-style) and is reached from Requests.",
    "<strong>The \"no change for 30 minutes\" sentence is a PROPOSAL</strong> of the lead (decision D1, 17 Nov 2026), not confirmed by the owner; it is carried as drawn and tagged as such.",
    "<strong>Bring your music (S-06)</strong> is part of first run in the plan (US-05) and does not exist yet.",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["S-06", "S-20", "S-60", "S-61"]))
b.append(h2("2. Every control"))
b.append(controls([
    K("Import: Spotify, YouTube Music, paste a link, a file", "Z4", "One page (picture S-72, Import music): a link field with a paste icon at its end, an Import button that stays grey until there is a link, and under \"Or from a file\" a Choose a file button; starts an import of a playlist or of liked songs", "J", "S-20", "REQ-IMP-02", "EXISTS"),
    K("Your imports: Stop", "Z4", "(read from the code) a button on the import's card; asks \"Stop this import?\" first (Keep going, Stop). Walked 10-11 Dec 2026 on the rig, build 183: the import of a four-song file was done at once (<code>design-captures/S-60/with-one-import.png</code>), so Stop was never shown; it needs a long import (the rig has no catalogue and no YouTube).", "S", "The card says it stopped", "REQ-IMP-02, 03", "UNKNOWN"),
    K("Your imports: Open", "Z4", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the import's card (\u201c4 songs, 0 saved on your server, 4 not found\u201d) opens the imported playlist when pressed (<code>design-captures/S-60/with-one-import-bottom.png</code>, <code>design-captures/S-60/file-imported-playlist-top.png</code>); no separate button called Open playlist was seen, so the words of the code (Open playlist, Open liked songs, See the songs) are not confirmed.", "L", "The imported playlist", "REQ-IMP-02, 03", "PARTIAL"),
    K("Imported playlist: progress per song, a song that could not be found, failed", "Z4", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: no row of the imported playlist shows any state; a song not found looks like any other until it is tapped (<code>design-captures/S-60/file-imported-playlist-songs.png</code>). All four songs were counted \u201cnot found\u201d although three are in the rig's library; tapping one in no library and tapping one the library has both failed (\u201cCouldn\u2019t play\u201d, 502) and the app moved on to the next song (<code>design-captures/S-60/tap-song-not-found-7s.png</code>, <code>design-captures/S-60/imported-library-song-plays.png</code>; finding F-23). Intended: each song's state, a song can be left out, Open in library when done.", "S", "—", "REQ-IMP-03", "WRONG"),
    K("Requests: Request, ask by name", "Z5", "(read from the code) the Request chip at the end of a result row that is not in the library; asks the server's request service for music it does not have; shows sent, done, refused. Walked 10-11 Dec 2026 on the rig, build 183: Settings shows Notifications where Requests would be (<code>design-captures/S-72/notifications.png</code>); the code offers Requests only on a plain music server with a download service, never on an Encore server, and the rig has no such server, so it stays unseen.", "S", "The chip changes to the state", "REQ-IMP-04", "UNKNOWN"),
    K("Connect your download service sheet: Connect, Use another address, Search my network, Type the address, Check and connect, Sign in, I don't have one, Cancel", "Z10", "(read from the code) a sheet with these buttons in steps: finds the request service next to the server or takes its address, and signs in", "S", "S-61", "REQ-IMP-05", "UNKNOWN"),
    K("Bring your music: Spotify, YouTube Music (new)", "Z4", "Offers Spotify and YouTube Music at the end of first run, each with three ways (share it to Encore, paste a link, a data file) as the old drawings of S-06 and US-05 say; starts an import", "J", "S-60", "REQ-IMP-01", "MISSING"),
    K("Bring your music: Skip (new)", "Z4", "Ends the offer, once; it never appears again unprompted", "I", "Home", "REQ-IMP-01", "MISSING"),
]))
import holes
b.append(h3("Bring your music, drawn (10 Dec 2026)"))
b.append(p("<strong>Bring your music (S-06) has no screen in the app</strong>: these are the old drawings' words (US-05) drawn again as PROPOSAL, Today MISSING. The page it leads to, Import music (link, file, share from the other app), exists (picture S-72). <strong>Corrected here:</strong> the first version of this page said the three ways were \"a link, a file, the person's account\"; US-05 and the old drawings say share it to Encore, paste a link, and Spotify's data file, and the app has no sign-in to Spotify or YouTube Music."))
b.append(holes.BM_FRAMES)
b.append(holes.IMP_P3_CONTROLS)

# ---------------------------------------------------------------- Follow the original and export (drawn 20 Dec 2026)
# Both cards are MISSING in the app (their Today is in cards_new.py): these are sketches of what the requirements ask (D-87).
imp_follow = short(top("Road trip", "&lsaquo;", "&#8942;"),
    '<div class="ph-hero">' + circle_avatar("RT", 84, "#3b4f6b") + '<div class="ph-h1">Road trip</div>'
    '<div class="ph-sub">24 songs - 20 in your library, fetching the other 4</div></div>',
    '<div class="ph-actions"><span class="ph-chip">Open in library</span><span style="flex:1"></span><span class="ph-play">&#9654;</span></div>',
    '<div class="ph-card" style="position:relative">' + pin(1, "right:2px;top:-4px") +
    '<div style="display:flex;align-items:center;gap:8px"><div style="flex:1"><div style="font-weight:700;font-size:12.5px">Follow the original</div>'
    '<div style="font-size:10.5px;color:var(--e-on-muted)">Checked once a night, 02:00-05:00</div></div>' + holes.tog(True) + '</div></div>',
    '<div style="padding:6px 14px 2px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(2, "right:6px;top:0px") + '3 new songs from the original</div>',
    '<div style="padding:2px 14px 6px;font-size:10.5px;color:var(--e-on-faint);position:relative">' + pin(3, "right:6px;top:-2px") + 'Spotify shows at most 100 songs of a playlist through its link.</div>',
    head("Songs"),
    row("Glass Hours", "Marlow Park", "", "&#8942;"), row("Quiet Orbit", "Marlow Park", "", "&#8942;"), row("Salt Wind", "Nina Hale", "", "&#8942;"),
    h=470)
imp_follow_ask = short(top("Road trip", "&lsaquo;", "&#8942;"),
    row("Glass Hours", "Marlow Park", "", "&#8942;"), row("Quiet Orbit", "Marlow Park", "", "&#8942;"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 6px">'
    '<div style="font-weight:700;font-size:13px">The original changed</div>'
    '<div style="font-size:11px;color:var(--e-on-muted)">3 songs left the Spotify playlist. You changed this playlist here, so nothing was removed.</div>'
    '<div style="display:flex;gap:16px;margin-top:10px;font-size:11.5px;font-weight:700;color:var(--e-accent);position:relative">'
    + pin(1, "right:2px;top:-4px") + '<span>Keep mine</span><span style="color:var(--e-on)">Remove 3</span></div></div></div>',
    h=330)
imp_menu = short(top("Road trip", "&lsaquo;", "&#8942;"),
    row("Glass Hours", "Marlow Park", "", "&#8942;"), row("Quiet Orbit", "Marlow Park", "", "&#8942;"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div>'
    '<div style="padding:2px 16px 6px;border-bottom:1px solid var(--e-outline)"><b>Road trip</b><div style="font-size:11px;color:var(--e-on-muted)">Playlist - 24 songs</div></div>'
    '<div class="opt">Play next</div><div class="opt">Add to queue</div><div class="opt">Add to playlist</div>'
    '<div class="opt" style="position:relative">' + pin(1, "right:12px;top:6px") + 'Export playlist</div>'
    '<div class="opt">Rename playlist</div><div class="opt">Delete playlist</div></div>',
    h=430)
imp_export = short(top("Road trip", "&lsaquo;", "&#8942;"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 6px">'
    '<div style="font-weight:700;font-size:13px">Export Road trip</div>'
    '<div style="font-size:11px;color:var(--e-on-muted)">24 songs. The file is made on this phone; nothing is sent.</div></div>'
    '<div class="opt" style="position:relative">' + pin(1, "right:12px;top:6px") + 'M3U - length, artist and title</div>'
    '<div class="opt">CSV - title, artist, album, length</div><div class="opt">JSON - the same, with the kind</div>'
    '<div style="padding:10px 16px 0;position:relative">' + pin(2, "right:16px;top:2px") + btn("Share the file") + '</div></div>',
    h=340)
b.append(h3("Following an original and exporting a playlist, drawn (20 Dec 2026)"))
b.append(p("The imported playlist page (S-20) and the playlist's More sheet (S-17) exist; the Follow switch, the quiet line and Export are new. Read from the code, not walked."))
b.append(frames([
    figure(imp_follow, "<b>Drawing IMP-1 - The imported playlist with Follow the original (S-20).</b> The page exists (S-20); the switch, the line and the 100-song sentence are new. There is no S-20 capture folder yet; the page was captured under S-60 (<code>design-captures/S-60/file-imported-playlist-top.png</code>).", [
        (1, "Follow the original (new): on by default for a public playlist; off stops the nightly read. <em>REQ-IMP-09</em>"),
        (2, "The quiet line (new): what changed at the original. <em>REQ-IMP-09</em>"),
        (3, "The 100-song sentence (new here): Spotify shows at most 100 songs through its link (<code>readers.py:48</code>); the import review already says it. <em>REQ-IMP-09</em>")]),
    figure(imp_follow_ask, "<b>Drawing IMP-2 - The ask after a change at the original (new).</b> Shown only when the person changed the playlist here since the last read; otherwise the server applies the change.", [
        (1, "Keep mine, or remove the 3 songs the original lost. <em>REQ-IMP-09</em>")]),
    figure(imp_menu, "<b>Drawing IMP-3 - The playlist's More sheet with Export playlist (S-17).</b> The playlist page and its More sheet exist (S-17; capture <code>design-captures/S-17/more-options-own-playlist.png</code>); Export playlist is new.", [
        (1, "Export playlist (new): opens the export sheet (IMP-4). <em>REQ-IMP-10</em>")]),
    figure(imp_export, "<b>Drawing IMP-4 - Export (new).</b> The format and the share step; the phone writes the file from its own copy.", [
        (1, "M3U, CSV or JSON (new): the file's format. <em>REQ-IMP-10</em>"),
        (2, "Share the file (new): hands it to the phone's share step; nothing goes to the server. <em>REQ-IMP-10</em>")]),
]))
b.append(h3("Following and export: every control (the switch, the ask, Export and the format steps are new)"))
b.append(controls([
    K("Imported playlist: Follow the original", "Z4", "A switch on the imported playlist (drawing IMP-1), on by default for a public playlist; off stops the nightly read", "S", "The server follows or stops following", "REQ-IMP-09", "MISSING"),
    K("Imported playlist: the ask after a change at the original (Keep mine, Remove 3)", "Z11", "Shown when songs left the original and the person edited the playlist here (IMP-2)", "S", "The playlist stays as edited, or loses the 3 songs", "REQ-IMP-09", "MISSING"),
    K("Playlist More sheet: Export playlist", "Z10", "A row in the playlist's More sheet (IMP-3); opens the export sheet", "I", "The export sheet (IMP-4)", "REQ-IMP-10", "MISSING"),
    K("Export: M3U, CSV or JSON", "Z10", "The file's format (IMP-4): M3U with length, artist and title; CSV and JSON with the songs' facts", "L", "The file to share", "REQ-IMP-10", "MISSING"),
    K("Export: Share the file", "Z10", "Hands the written file to the phone's share step (IMP-4); nothing is sent to the server", "L", "The phone's share sheet", "REQ-IMP-10", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-IMP-01", "Bring your music at the end of first run", "SHOULD",
    "After a person's first sign-in, the app shall offer Spotify and YouTube Music, each with three ways to bring music (share it to Encore from the other app, paste a link, Spotify's data file; the file is Spotify only) and a Skip, once.",
    "MISSING", "(read) the screen does not exist (inventory: new, US-05).",
    "First run offers it once; Skip ends it; it never appears again unprompted.", "Walk.", "inventory S-06; US-05."))
b.append(C("REQ-IMP-02", "Import a playlist or liked songs", "MUST",
    "A person shall be able to import a playlist from Spotify or YouTube Music by link or file, see counts as it runs, stop it, and find it again in Your imports; the states are zero, link recognised, running, done, a list that cannot be read.",
    "PARTIAL", BUILT + " Walked 10-11 Dec 2026 on the rig, build 183 (<code>gen/rig/verdicts-2026-12-10.json</code>): a four-song file imported, the playlist appeared at once and Your imports shows the card with its counts (<code>design-captures/S-60/with-one-import-bottom.png</code>); Stop never showed because the import ended at once. <strong>The counts are wrong for songs the Host already has</strong> (" + "<code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-23" + "): of four songs, three in the library with the same title, artist and album, the card said 0 saved on your server and 4 not found. Imported songs are not matched to what the server has; the fault is carried on REQ-IMP-03 and in <code>td-imp.html</code> (F2). The card is PARTIAL until a song the server already has is counted as saved.",
    "A 200-song public playlist imports; every state is reached; a song the server already has is counted as saved.", "Walk + existing tests.", "inventory S-60; <code>docs/23</code>."))
b.append(C("REQ-IMP-03", "An imported playlist shows its songs and what could not be found", "MUST",
    "The imported playlist shall show progress per song, mark a song that could not be found, and say when an import failed.",
    "WRONG", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: no row shows any state, and a song not found looks like any other until it is tapped (<code>design-captures/S-60/file-imported-playlist-songs.png</code>). Worse, an imported CSV of songs the Host already has in its library matched 0 of 4 (finding F-23, gen/rig/measurements/2026-12-10-walk-findings.txt F-23): the card counts all four not found, and tapping one fails with a 502 (<code>design-captures/S-60/tap-song-not-found-7s.png</code>) while the same song plays from the library (<code>design-captures/S-60/imported-library-song-plays.png</code>). The cause is read in the server code: <code>td-imp.html</code> F2.",
    "A list with one unmatched song shows it marked; a song the server already has is matched and plays; a failed import says so.", "Walk.", "inventory S-20."))
b.append(C("REQ-IMP-04", "Request music the server does not have", "SHOULD",
    "A person shall be able to ask for music by name or by pressing Request; the screen shows sent, done and refused; an arrived request is announced once.",
    "EXISTS", BUILT,
    "A request goes through each state.", "Walk.", "inventory S-61."))
b.append(C("REQ-IMP-05", "Connect a download service", "COULD",
    "The Requests page shall let a person connect the server's download service by finding it next to the server or typing its address and signing in; \"I don't have one\" ends the sheet.",
    "EXISTS", "(read) <code>download_service_sheet.dart</code>.",
    "Each path of the sheet reaches a connected state or a sentence.", "Walk.", "inventory S-61 (the sheet's file is not named there)."))
b.append(C("REQ-IMP-06", "An import runs at the pace the Host chose", "MUST",
    "A 200-song YouTube Music playlist shall import in about 10 minutes at a 3 s pace and about 13 at the default 4 s, with none failed and no refusal by YouTube, while the person keeps using the app.",
    "EXISTS", "measured 7 Nov 2026 by the lead (D-67): 8 min 40 s at a 1.5 s pace, none failed; the shipped default is 4 s.",
    "Re-measured on the release candidate with the default pace.", "Measurement.", "D-67 (the owner's own numbers)."))
b.append(P("REQ-IMP-07", "An import that stopped changing says so once", "SHOULD",
    "An import with no change for 30 minutes shall say \"No change for 30 minutes. Your server may still be working.\" under the counts, once, and by no notification.",
    "PARTIAL", "(read) drawn 17 Nov 2026 and proposed by the lead (decision D1); the built code was not checked.",
    "A stalled import shows the sentence and no notification; the Stop beside it works.", "Test + walk.",
    "The lead's proposal of 17 Nov 2026 (N-42), not confirmed by the owner."))
b.append(asbuilt.kept_card("IMP", 8, "import and request screens"))
import holes
b.append(holes.IMP)
b.append(cards_new.more_cards("IMP"))
b.append(h2("4. State table"))
b.append(states([
    ("Import: every state of S-60", "existing drawings of S-60", "REQ-IMP-02, 07", "linked"),
    ("Imported playlist: D, saved, a song not found, failed", "existing drawings of S-20", "REQ-IMP-03", "linked"),
    ("Requests: E, sent, D, done, refused", "existing drawings of S-61", "REQ-IMP-04", "linked"),
    ("Bring your music: Z, three ways per source, skipped", "existing drawings of S-06; drawn again as PROPOSAL", "REQ-IMP-01", "BM-1 to BM-4"),
    ("The download service sheet: finding, found, typed, signing in", "not drawn", "REQ-IMP-05", "M-1, M-2"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-IMP-01 to 05", "REQ-IMP-01 to 05", "Existing tests plus a walk on profiles A and B; Bring your music (BM-1 to BM-4) is new: a widget test of each screen, and a walk that Skip ends the offer once and the Home card stays until the first import"),
    ("TC-IMP-06", "REQ-IMP-06", "A timed import of a real 200-song public playlist (the owner said on 14 Nov 2026 that the YouTube look-up budget is not a concern for walks)"),
    ("TC-IMP-07", "REQ-IMP-07", "A stalled import on a test server"),
    ("TC-IMP-09, 10", "REQ-IMP-09, 10", "A week-long rig run with a public playlist; a file check of an export"),
]))
b.append(asbuilt.appendix("IMP", "".join(b), "REQ-IMP-08"))
page("req-imp.html", "Import and requests (REQ-IMP)", "Import and requests",
     "Bring your music, import, imported playlists and requests",
     "Bringing music from Spotify or YouTube Music, the Import page, imported playlists, requests, and connecting the server's download service. Carried from the inventory and D-67.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-06</code>, <code>S-20</code>, <code>S-60</code>, <code>S-61</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("imp written")
