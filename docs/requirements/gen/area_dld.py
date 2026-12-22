from carry import *
import cards_new


QD = ("some songs fial to download because i mnot loged in with a google accoutn in the server and they are agre restirected however each time i open the phone i get a notification per playlists that has a missing song. lets say i have 5 playlists i would get 5 notifications")

b = []
b.append(decided([
    "<strong>The notification defect is written as WRONG on the owner's word, with the cause UNKNOWN.</strong> The page names the leading suspect, which is read in the code and not proven, and requires a test that fails on today's code before any fix (section 2).",
    "<strong>A notice is about something that happened, once.</strong> A person is told at most once about each song that cannot be downloaded, in one notice for all playlists, and never again just because the app was opened (REQ-DLD-01, 02).",
    "<strong>Songs that cannot be downloaded are named, grouped by reason, and left alone</strong> in the Downloaded list, with the reason in plain words and what a person can do (REQ-DLD-03, 04). They are not retried by the app on its own.",
    "<strong>Age-restricted songs and a YouTube sign-in.</strong> What the records say: D-20 (no YouTube sign-in in v1 and none in the wizard; \"revisit only if X-1 or real use shows refusals hurting someone\"), D-65 (the risk to a Host's own account) and D-67 (the sign-in comes back as an opt-in Advanced option with a throwaway account <em>if YouTube starts refusing the server's address</em>). The server keeps age-restricted as its own reason (<code>missing.py</code>) in anticipation of such an option. <em>Decided (yours to overrule):</em> the owner's report is \"real use\" in D-20's sense, although it is not D-67's trigger; the option is written as an opt-in, off by default, in the Host's Advanced pages, with the risk said in words, and <strong>the way the sign-in is made is REQ-INS-20 and 21</strong> (D-84: a real browser window run by the server, a Google account the Host does not care about, the risks said first, a cookies file only as the fallback; decision A-3 is closed). Nothing changes for a Host who never turns it on. The planning page's \"never by default: a Google account inside the server\" still holds, because opt-in is not default.",
    "<strong>Nothing in this area is built until the owner approves it.</strong> The notification defect is the one thing a narrow exception to the coding freeze could cover if it were found to be damaging data; it is not (it is noise), so it waits.",
]))

b.append(h2("1. What the owner said, and what exists"))
b.append(callout('The owner, 9 Dec 2026 (second message): <em>"' + QD + '"</em>'))
b.append(table(["Report", "As built (read in the code, not walked)"], [
    ["Songs fail to download because the server has no Google sign-in and they are age restricted", pill("s-partial", "PARTIAL") + " the server answers \"age_restricted\" as a reason of its own and remembers it for 7 days (<code>missing.py</code>, N-13); the phone shows \"N did not come\" on the job's line and a Retry button (<code>download_status.dart</code>). A sign-in option for the server was deferred in D-67 and does not exist as a setting (the cookie hook is in the extractor)."],
    ["A notification per playlist that has a missing song, each time the app is opened", pill("s-wrong", "WRONG") + " on the owner's word; <strong>cause UNKNOWN</strong>. See section 2."],
]))

b.append(h2("2. The notification defect: what the code does, and the leading suspect"))
b.append(p("Read on <code>main</code> 935cef1a. <strong>This is a reading, not a proof.</strong>"))
b.append(ul([
    "Every download of a playlist is a <em>job</em> with its own key (<code>download_card_jobs.dart</code>). The presenter (<code>download_card_presenter.dart</code>) posts a <em>result card</em> whenever a job was <em>running</em> at one look and is <em>over</em> at the next (<code>resultsBetween</code>, <code>download_card.dart</code>). A job that ends with songs the server could not get is in the phase <em>partly</em> and its card says \"&lt;name&gt;: N songs did not come\" (<code>didNotComeTitle</code>).",
    "It used to be one id per playlist job (derived from the job's key), so <strong>five playlists gave five cards</strong>, which is what the owner counted. #262 (read on <code>main</code>, not walked) made one result card on one fixed id, adding a look's results together and keeping what the card names.",
    "<strong>Leading suspect:</strong> at every start of the app the jobs are built again from the database and the server's status. If, for a moment, a playlist with a missing song reads as <em>running</em> before its status has loaded, and then as <em>over</em> (<code>stuck</code> becomes <em>partly</em>), the presenter sees \"was running, is over\" and posts the card, for every such playlist, every time the app starts. This fits \"each time I open the phone\" and \"5 playlists, 5 notifications\".",
    "Not the cause: the grouped import alert (one id for all imports, <code>alerts_service.dart</code>) and the one-card-per-job <em>running</em> card (one fixed id). The new-music, release, import and request alerts each have one fixed id (4101 to 4104), and the end-of-import card has one (7301).",
    "Not established: whether the first look really passes through a running state; whether anything starts a job again at each launch (the server has no background retry of missing songs, <code>missing.py</code>).",
]))
b.append(callout("<strong>What must be done first (a task, not a fix):</strong> a test that feeds the presenter the first two looks of a cold start with five playlists, each with one song the server cannot get, and fails today if five cards are posted (TC-DLD-02). Only after it fails is a change made; it is shown to fail without the change (the project's rule for a proof-test).", ""))

b.append(h2("3. What the person sees (drawings)"))
ph_wrong = phone(top("", "", ""),
    '<div style="padding:10px 12px;font-size:12px;font-weight:700">Notifications</div>',
    card('<div style="font-size:11px;color:var(--e-on-muted)">Encore · Downloads</div><div style="font-weight:700;font-size:12px">"Road trip": 1 song did not come</div><div style="font-size:11px;color:var(--e-on-muted)">13 of 14 are on this phone</div>'),
    card('<div style="font-size:11px;color:var(--e-on-muted)">Encore · Downloads</div><div style="font-weight:700;font-size:12px">"Late night": 1 song did not come</div><div style="font-size:11px;color:var(--e-on-muted)">30 of 31 are on this phone</div>'),
    card('<div style="font-size:11px;color:var(--e-on-muted)">Encore · Downloads</div><div style="font-weight:700;font-size:12px">"Gym": 1 song did not come</div><div style="font-size:11px;color:var(--e-on-muted)">19 of 20 are on this phone</div>'),
    '<div class="ph-card" style="font-size:11px;color:#ff8a8a;position:relative">' + pin(1, "right:-4px;top:-8px") + 'Today, on every start of the app: one card for every playlist with a missing song. This is the defect.</div>')
ph_right = phone(top("", "", ""),
    '<div style="padding:10px 12px;font-size:12px;font-weight:700">Notifications</div>',
    card('<div style="font-size:11px;color:var(--e-on-muted)">Encore · Downloads</div><div style="font-weight:700;font-size:12px">2 songs cannot be downloaded</div><div style="font-size:11px;color:var(--e-on-muted)">YouTube asks for an age check · in 3 playlists. Tap to see which.</div>' + pin(2, "right:6px;top:6px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted);position:relative">' + pin(3, "right:-4px;top:-8px") + 'Once, for the songs a person has not been told about. Opening the app again posts nothing.</div>')
ph_list = phone(top("Downloaded", "‹", "⋮"),
    row("Road trip", "13 of 14 on this phone", "", "✓", pin(4, "right:-2px;top:-6px")),
    row("Late night", "30 of 31 on this phone", "", "✓"),
    row("Gym", "19 of 20 on this phone", "", "✓"),
    '<div style="padding:10px 12px 2px;font-weight:700;font-size:12.5px;position:relative">' + pin(5, "right:6px;top:6px") + 'Cannot be downloaded · 2</div>',
    '<div style="padding:0 12px;font-size:11px;color:var(--e-on-muted)">YouTube asks for an age check, and this server has no YouTube sign-in. The songs stay in your playlists and play only where they can be found.</div>',
    row("Song title A", "Age check · in Road trip", "grey", ""),
    row("Song title B", "Age check · in Gym and Late night", "grey", ""),
    btn("Retry the songs that did not come", True, pin(6, "left:-2px;top:-8px")),
    nav(2))
ph_host = browser("your-server/admin/settings", ["Health", "People", "Library", "Settings", "Logs"], "Settings",
    '<h4>Music sources</h4>',
    '<div class="rowx"><div>Pace of background requests<small>The average gap between requests to YouTube</small></div><div>4 seconds</div></div>',
    '<div class="rowx"><div>Advanced · YouTube account<small>Off</small>' + pin(7, "left:-2px;top:-6px") + '</div><div>Change</div></div>',
    '<div class="note">' + pin(8, "right:-4px;top:-8px") + '<b style="color:#EDEDEF">Only for age-restricted songs.</b> Use a spare YouTube account, never your own: YouTube can refuse or close an account that a program uses. The sign-in stays on this server. Switching it on forgets the age-check refusals the server remembers, so the next tap or download tries those songs again.</div>',
    '<div class="abtn">Continue' + pin(9, "right:-10px;top:-8px") + '</div> <span style="color:#9a9aa3;font-size:11px">how the sign-in is made: REQ-INS-20, 21 (D-84)</span>')
b.append(frames([
    figure(ph_wrong, "<b>Drawing D-1 · What the owner reports (S-95).</b> Today's behaviour, drawn so it is agreed what is wrong.", [(1, "One card per playlist, on every start. <em>REQ-DLD-01</em>")]),
    figure(ph_right, "<b>Drawing D-2 · What it should be (S-95).</b>", [
        (2, "One notice for all playlists, with the reason. <em>REQ-DLD-01, 04</em>"),
        (3, "Posted once for what is new; nothing on later starts. <em>REQ-DLD-02</em>")]),
    figure(ph_list, "<b>Drawing D-3 · Downloaded (S-16): a group for what cannot be had.</b>", [
        (4, "Each playlist's line says how many are on the phone. <em>REQ-DLD-07</em>"),
        (5, "The group names the reason in plain words and where the songs are. <em>REQ-DLD-03, 04</em>"),
        (6, "Retry is the person's choice, never automatic. <em>REQ-DLD-06</em>")]),
    figure(ph_host, "<b>Drawing D-4 · The Host's page in a browser (W-07, PC only): the optional YouTube account.</b> Off by default, in words that say the risk. The sign-in step itself is REQ-INS-20 and 21 (D-84), drawn on the Host's pages.", [
        (7, "Advanced, Off. <em>REQ-DLD-05</em>"),
        (8, "The risk, said plainly, before anything is entered. <em>REQ-DLD-05</em>"),
        (9, "Continues to the sign-in of REQ-INS-21 (D-84). <em>REQ-DLD-05, REQ-INS-21</em>")]),
]))
b.append(p("Existing drawings: S-16 in <code>docs/design/directions/screens-library-and-browse.html</code>, S-95 in <code>screens-first-run-and-settings.html</code> (every state of the cards: starting, running, dated, result). They stay valid for everything this page does not change; D-2 to D-4 above are the changed parts."))

b.append(h2("4. Every control"))
b.append(h3("S-16 Downloaded and its lines (built)"))
b.append(controls([
    K("A download's line", "Z4", "(read from the code) shows the name, how many songs are on the phone out of the total, and its state (starting, running, stopped, ready, did not come) <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Road trip (23 songs, 4 already on the phone) stayed at 4 of 23 for 5 minutes; the playlist page shows only the ring (&ldquo;Downloading Road trip, 17 percent&rdquo;), no line or bar under it; the sheet says &ldquo;Downloading 4 of 23 - 23 songs, 1.2 MB on this phone&rdquo;, Your Library says &ldquo;Playlist - Downloading 4 of 23&rdquo;, and Downloads and storage lists the row with a trash button. The line with a bar, a cause and Stop is drawn only for two-stage downloads (<code>download_status.dart</code>), which the rig cannot make (no YouTube); no cause was said anywhere (F-18; <code>design-captures/S-17/downloading-4s.png</code>, <code>design-captures/S-96/sheet-while-coming.png</code>, <code>design-captures/S-16/road-trip-stuck.png</code>, <code>design-captures/S-72/downloads-and-storage-while-stuck.png</code>).</em>", "L", "Opens the playlist", "REQ-DLD-07", "PARTIAL"),
    K("Stop / Stop the download", "Z4", "(read from the code) a text button under the line and the bar; stops the phone's copy for that download, what is kept stays; the line says Stopping first", "S", "The line says it is stopped", "REQ-DLD-07", "UNKNOWN"),
    K("Resume / Resume the download", "Z4", "(read from the code) takes Stop's place on a stopped download; starts the copy again", "S", "The line runs", "REQ-DLD-07", "UNKNOWN"),
    K("Retry / Retry the songs that did not come", "Z4", "(read from the code) shown only when songs did not come; asks the server again for the songs it failed to get and the phone again for the files it could not take; never stands alone <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Road trip after one of its 23 songs could not come: the page shows only the ring (&ldquo;Some downloads failed. Tap for options&rdquo;), no Retry button; the sheet the ring opens has &ldquo;Try again now&rdquo; (<code>design-captures/S-17/after-try-again.png</code>, <code>design-captures/S-96/sheet-one-song-did-not-come.png</code>).</em>", "S", "The line runs", "REQ-DLD-06", "PARTIAL"),
    K("\"and N more\"", "Z4", "(read from the code) a line under the named songs that did not come; says how many are not listed <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: no song that did not come is named anywhere (finding F-25), so there is no &ldquo;and N more&rdquo; line either (<code>design-captures/S-96/sheet-one-song-did-not-come.png</code>).</em>", "I", "—", "REQ-DLD-07", "MISSING"),
    K("Try again now (song menu)", "Z10", "(read from the code) a row of the download's sheet; retries now instead of waiting for the back-off; not offered on a stopped download <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the sheet&rsquo;s Try again now after the 23rd song failed asked the download again; the ring&rsquo;s label became &ldquo;Some downloads failed. Tap for options&rdquo; because the file is still gone (<code>design-captures/S-96/try-again-now-1s.png</code>, <code>design-captures/S-17/after-try-again.png</code>).</em>", "S", "The song line", "REQ-DLD-06", "EXISTS"),
    K("Cannot be downloaded (new group)", "Z4", "Lists songs that cannot be had, grouped by reason, with the sentence of REQ-DLD-04; drawing D-3", "L", "Kept; no automatic retry", "REQ-DLD-03, 04", "MISSING"),
]))
b.append(h3("S-95 The download notification (built)"))
b.append(controls([
    K("The running card", "Z11", "(read from the code) outside the app, in the notification shade (Z11 is the nearest zone: a message that arrives over the page); one card on one id, refreshed in place; the live words in the app, the dated words outside it <em>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the shade showed an Encore card &ldquo;Downloading Road trip - Waiting for Wi-Fi - 22 of 23&rdquo; with a bar among the silent notifications (<code>design-captures/S-95/shade.png</code>). A tap on the card was not seen: it was gone the second time.</em>", "I", "Opens Downloaded", "REQ-DLD-08", "EXISTS"),
    K("A result card (ready / did not come / stopped)", "Z11", "Outside the app, in the notification shade; posted when a download ends while the app watches; <strong>changes</strong>: one notice for all playlists, only for what is new (REQ-DLD-01, 02)", "I", "Opens Downloaded", "REQ-DLD-01, 02", "WRONG"),
    K("The notification permission prompt: Allow", "Z4", "(read from the code) the full-screen sentence before the system's question, \"Show download progress?\"", "L the system answers", "The system's permission question", "REQ-DLD-11", "UNKNOWN"),
    K("The notification permission prompt: Not now", "Z4", "(read from the code) ends the question; going back does the same; asked once", "I", "Back to the download", "REQ-DLD-11", "UNKNOWN"),
]))
b.append(h3("S-96 The download sheet and the removal question (built)"))
b.append(controls([
    K("Remove download (tooltip)", "Z10", "(read from the code) the song menu's row; takes one downloaded song off the phone", "L", "The song, not downloaded", "REQ-DLD-10", "UNKNOWN"),
    K("Remove all downloads? Cancel, Remove", "Z11", "Asks before removing; says how many songs and that the songs stay on the server", "L", "Back to the list", "REQ-DLD-10", "EXISTS"),
    K("Downloads &amp; storage in Settings: Quality, Download over Wi-Fi only, Storage limit", "Z4", "Control when, how much and at what quality songs are kept on the phone; downloads pause when the limit is reached", "L", "Kept as built", "REQ-DLD-09", "EXISTS"),
    K("Downloads &amp; storage in Settings: Remove all downloads", "Z4", "Opens the question of the row above", "I", "The question", "REQ-DLD-09, 10", "EXISTS"),
]))
b.append(h3("W-07 The Host's settings: the new Advanced row"))
b.append(controls([
    K("Advanced · YouTube account", "Z4", "A row on the Host's settings page in a browser; opens the page that says the risk; the sign-in is REQ-INS-21 (D-84); switching it off removes the stored sign-in from the server", "S", "The page of D-4", "REQ-DLD-05", "MISSING"),
]))

b.append(h2("5. Requirements"))
b.append(req("REQ-DLD-01", "One notice for all playlists, with a reason", "MUST", "PROPOSAL",
    "When songs cannot be downloaded the app shall tell the person with one notice for all playlists, naming how many songs and why in one sentence, never one notice per playlist.",
    ("WRONG", "(read, on the owner's word) one result card per playlist job. #262 (read on <code>main</code>, not walked) now posts one result card on one fixed id, adding a look's results together; the cause of the repetition at each start is still UNKNOWN (section 2). The card must name how many songs and why: the built card for several downloads counts downloads (\"5 downloads have songs that did not come\") and says \"Tap to see why\" (<code>download_card_words.dart:51-52</code>, <code>:92-94</code>), so it is still WRONG for that reason too, not only for the repeat at start."),
    "Five playlists, each with one song the server cannot get: after a download of all five, exactly one notice exists in the shade; its text names 5 songs, the reason, and tapping it opens the Downloaded list.",
    "Unit test of the presenter (TC-DLD-01) + walk on the release candidate.",
    why="The owner, 9 Dec 2026: \"each time i open the phone i get a notification per playlists that has a missing song. lets say i have 5 playlists i would get 5 notifications\". The complaint is the owner's; one grouped notice as the answer is the advisor's.",
    reuse="The one id of the running card (<code>kRunningCardId</code>) shows the pattern; the result card keeps the grouping rule of imports (<code>alerts_service.dart</code>, one id for all)."))
b.append(req("REQ-DLD-02", "Starting the app posts nothing about the past", "MUST", "OWNER",
    "A notice shall be posted only for an end that happened since the last time the person was told, and any start of the app's code, with the screen open or without it (the person opening the phone, a background job, the media service), shall by itself post no notice about downloads, however many playlists have a song that cannot be had.",
    ("WRONG", "(read, on the owner's word) a notice appears at every start; the leading suspect is a start-up look that reads a settled job as running and then as over (section 2). Not proven. The presenter is built where the app widget is built (<code>app.dart</code>), so every start of the app's code runs it; the background sync job (<code>runBackgroundSync</code>) does not build it. Whether the media service can start the app's code without a screen was not found out and is <strong>UNKNOWN</strong>; the requirement and test cover both. #262 changed the result card's id and its memory, but nothing proves the start-up re-post is gone; TC-DLD-02 still has to fail first."),
    "TC-DLD-02: a cold start of the app (once with the screen, once as a media-service start without it) on a database with five playlists that each have one unavailable song, ten starts in a row: the number of notices posted after the first start is 0, and the first start posts at most the one notice of REQ-DLD-01. The test is shown to fail on <code>main</code> 935cef1a before any change.",
    "Unit test of the presenter on a cold-start sequence + walk with ten starts.",
    source="The owner, 9 Dec 2026: \"each time i open the phone i get a notification per playlists that has a missing song\"."))
b.append(req("REQ-DLD-03", "Songs that cannot be downloaded are listed, with a reason, and left alone", "MUST", "PROPOSAL",
    "Songs the server cannot get shall be listed in a group in Downloaded, grouped by reason (age check, removed from the source, not found), each with the playlists it is in; the app shall not retry them on its own; the server's seven-day memory stays.",
    ("PARTIAL", "(read) the server remembers the reason for seven days (<code>missing.py</code>) and the job's line shows \"N did not come\"; no list of the songs by reason exists."),
    "With songs of each reason: the group shows three sub-lists with the right words; opening the app and waiting 10 minutes sends no request to the server for them (server log).",
    "Test + walk.",
    why="The owner reports the failure and the repeated notices; a place that says what and why is the advisor's way to stop both. The 7 days is carried from N-13.",
    reuse="<code>missing.py</code> already stores the reason; S-16 already has a place for the line."))
b.append(req("REQ-DLD-04", "Say it in plain words, and say what can be done", "MUST", "PROPOSAL",
    "Each reason shall have one sentence of its own: for an age check, that YouTube asks for an age check and this server has no YouTube sign-in; for removed, that the upload is gone; for not found, that nothing acceptable matched; each shall say what the person can do (nothing, Retry, or ask the Host).",
    ("PARTIAL", "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-25 and F-18. F-25: the same download left overnight reached 22 of 23 and the 23rd could not come; the sheet says &ldquo;Some songs could not be downloaded&rdquo; and the Library row &ldquo;22 of 23 downloaded - some did not come&rdquo;, but no screen names the song or gives a reason (<code>design-captures/S-96/sheet-one-song-did-not-come.png</code>, <code>design-captures/S-17/one-song-did-not-come-bottom.png</code>, <code>design-captures/S-16/road-trip-next-day.png</code>). F-18: a one-stage download that stalls (Road trip held at 4 of 23 for over 5 minutes) says no cause anywhere and offers no Stop: the line with a cause is drawn only for two-stage downloads (<code>download_status.dart</code>). (read) the server's messages exist per reason (<code>sources/youtube/stream.py</code>, <code>MESSAGES</code>); the phone shows its own line."),
    "A copy review of the three sentences; a walk with one song of each reason.",
    "Inspection + walk.",
    why="The owner's complaint is partly that the person cannot tell why; the words are the advisor's."))
b.append(req("REQ-DLD-05", "The downloads side of the YouTube sign-in (REQ-INS-20, 21)", "SHOULD", "PROPOSAL",
    "The Host's Advanced page, how the sign-in is made and what it keeps are REQ-INS-20 and 21: this card is the downloads side only. With it off, nothing changes for a download. With it on, an age-restricted song is tried again at the next tap or download (there is no background retry: REQ-SRV-06), and switching it off removes the stored sign-in.",
    ("PARTIAL", "(read) <code>missing.py</code> keeps age-restricted as a reason of its own in anticipation of this option (D-67); the extractor has a cookies-file hook; no setting, page or sign-in step exists."),
    "With it off, an age-restricted song keeps its reason and is not retried by itself; with it on, an age-restricted test song downloads at the next tap or download; switching it off removes the stored sign-in (checked on disk and in a backup).",
    "Test + walk on a test server with a spare account.",
    why="The owner's report of 9 Dec 2026 (age-restricted songs fail with no Google sign-in). D-67 anticipated an opt-in sign-in but for a different trigger (YouTube refusing the address), and D-20 and D-65 argue against it by default; it is an opt-in Advanced option. The sign-in itself is written once, in REQ-INS-20 and 21 (D-84), not here.",
    reuse="The extractor's cookies hook and the separate reason in <code>missing.py</code>; the Host's settings page (W-07)."))
b.append(req("REQ-DLD-06", "Retry is the person's choice", "MUST", "CARRIED",
    "Retrying a song or a download shall happen only when the person presses Retry or Try again now, and Retry shall appear only where there is something to retry.",
    ("EXISTS", "(read) <code>download_status.dart</code>. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: after a song of Road trip could not come, the sheet the ring opens offers Try again now, and it asked the download again (<code>design-captures/S-96/try-again-now-1s.png</code>, <code>design-captures/S-17/after-try-again.png</code>); nothing retried by itself. The page itself showed no Retry button, only the ring; the card is kept EXISTS because Try again now is the person-chosen retry it asks for, and the page's missing Retry is written on its row."),
    "The existing tests stay green.",
    "Walk + existing tests.",
    source="The owner, 7 Nov 2026 (in the code comment of <code>download_status.dart</code>): a Retry that stands alone with nothing failed is a bug."))
b.append(req("REQ-DLD-07", "The Downloaded list says what is happening, and what did not come", "MUST", "CARRIED",
    "The Downloaded list shall show each download's name, how many songs are on the phone out of the total, its stage and, when it waits or stops, the one cause in words; a running download shall offer Stop and a stopped one Resume; a song that did not come shall be named with its reason and a Retry, and the playlist page shall show the same line and bar, not only the ring.",
    ("PARTIAL", "(read) <code>download_status.dart</code>, <code>download_providers.dart</code>. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Road trip (23 songs) and Low Tide (4 songs). Seen as built: the Download button's ring with its stage, the sheet, Your Library's row with its words (&ldquo;Downloading 4 of 23&rdquo;, &ldquo;Waiting for Wi-Fi - 22 of 23&rdquo;, &ldquo;Downloaded - 4 songs&rdquo;). Not as built: the playlist page shows only the ring, no line or bar under it, and no song that did not come is named, so there is no &ldquo;and N more&rdquo; (F-25). Stop and Resume never appeared on a download whose songs were already on the server (F-18), so they stay UNKNOWN. Captures: <code>design-captures/S-17/downloading-4s.png</code>, <code>design-captures/S-96/sheet-while-coming.png</code>, <code>design-captures/S-96/sheet-waiting-for-wifi.png</code>, <code>design-captures/S-16/road-trip-stuck.png</code>, <code>design-captures/S-18/downloaded.png</code>. The card is PARTIAL because rows of it are now PARTIAL or MISSING."),
    "Walk on the release candidate with a 23-song playlist whose 23rd song cannot come: while it runs the line shows N of 23 with a bar, and the one cause when it waits; Stop is there, the line says Stopped, Resume starts it again, and nothing restarts by itself; the song that did not come is named with its reason and Retry, and &ldquo;and N more&rdquo; appears when more than one is not listed; the playlist page shows the same line and bar, not only the ring.",
    "Walk.",
    source="Built under P2-22 and later; the drawings S-16."))
b.append(req("REQ-DLD-08", "One running card on one id", "MUST", "CARRIED",
    "While downloads run there shall be one running card, refreshed in place, live in the app and dated outside it.",
    ("EXISTS", "(read) <code>download_card_presenter.dart</code>. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the shade showed the one Encore card with its bar while Road trip waited for Wi-Fi (<code>design-captures/S-95/shade.png</code>); a tap on it was not seen."),
    "The existing presenter tests.",
    "Existing tests.",
    source="P2-29; the owner's \"no notification\" complaint of 6 Nov 2026 shaped the dated card."))
b.append(req("REQ-DLD-09", "Wi-Fi only, storage limit and quality stay", "SHOULD", "CARRIED",
    "The settings that keep downloads to Wi-Fi, to a storage limit and to a quality shall stay as built.",
    ("EXISTS", "(read) <code>settings_screens.dart</code>."),
    "On mobile data with Download over Wi-Fi only on, a download waits and its line says it waits for Wi-Fi; with it off, it starts within 10 s. Set the storage limit below what is used: downloads pause with the amber line; raise it: they go on. For each Quality option, a new download's file has that option's extension and a bitrate in its band (read from the file). Each value is still there after the app is closed and opened.",
    "Walk on both emulators + a file check of each quality.",
    source="Built earlier."))
b.append(req("REQ-DLD-10", "Removing a download asks first", "MUST", "CARRIED",
    "Removing one download or all of them shall ask, say how many songs, and say that the songs stay on the server.",
    ("EXISTS", "(read) <code>settings_screens.dart</code>. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the trash on Road trip in Downloads and storage asked &ldquo;Remove Road trip from this phone?&rdquo;, said 22 songs (6.4 MB) would be deleted and that the music stays on the server; Cancel changed nothing (<code>design-captures/S-72/remove-download-question.png</code>)."),
    "Remove one download: the question names the playlist and how many songs, and says the songs stay on the server; Cancel changes nothing and the songs are still on the phone; Remove takes exactly those songs off, the server keeps them, and the Downloaded count falls by that number. Remove all: the question gives the total, and after Remove no downloaded song is left on the phone.",
    "Walk on the release candidate.",
    source="Built earlier."))
b.append(req("REQ-DLD-11", "The notification permission is asked once, in words", "MUST", "CARRIED",
    "The app shall ask for the notification permission once, say why, and work (showing state in the app) when it is refused.",
    ("EXISTS", "(read) <code>download_notifications_prompt.dart</code>."),
    "On Android 12 and 16, a fresh install: the first download shows one sentence and the system question once; Not now: no second question, the download still runs and the in-app line shows its state; with the permission refused no card is posted and the line in the app says everything; Allow: one running card; opening the app again asks nothing.",
    "Walk on Android 12 and 16.",
    source="S-92."))

b.append(cards_new.gap_cards("DLD"))
b.append(p("REQ-DLD-15 has no screen of its own: it is about what the app's process and the system do after the app is swiped away, so nothing is drawn for it. The running card a person sees is S-95, already drawn as D-1 and D-2 above."))
b.append(cards_new.more_cards("DLD"))
b.append(p("REQ-DLD-16 to 19 have no screen of their own either: they are about how a file is fetched, checked, swapped and kept in step, and the states of a download are already drawn on this page. They add no control."))
b.append(h2("6. Decision taken (A-3)"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-3", "How the Host signs in to YouTube for age-restricted songs", "<strong>Closed by the owner\u2019s own decision D-84 (10 Dec 2026).</strong> A real browser window run by the server, a Google account the Host does not care about, the risks said first; a cookies file only as the fallback. Written once, in REQ-INS-20 and 21.", "REQ-INS-20, 21 (the sign-in); REQ-DLD-05 (its downloads side)"],
]))
b.append(P("REQ-DLD-13", "The notice about songs that cannot be downloaded can be switched off", "SHOULD",
    "Settings, Downloads and storage shall hold one switch for the notice about songs that could not be downloaded. It is on by default, keeps the person's choice and never changes itself. Off, a download with missing songs posts no result notice; the running card, the notice of a download that came complete, and the lines in Downloaded stay as they are. When several downloads end together and the switch is off, the one notice counts only those that came complete.",
    "MISSING", "(read) the notices are posted whenever Android's permission is granted; the switches found in the code are for new music, releases, imports and requests (<code>alertsImports</code> and others), none for download results. The design rule ADR-R44 (nothing of the news channel reaches the notification shade unless the person switched it on) is about the bell, and S-95's cards are a separate design.",
    "Fresh install, nothing touched: a download that ends with a missing song posts one notice (REQ-DLD-01). Switch it off: the next one posts none, and Downloaded still names the song and the reason. Off, with one complete and one incomplete download ending together: one notice, about the complete one only. The switch is unchanged after a restart.",
    "Test + walk.",
    "The owner's complaint about repeated notices (9 Dec 2026) is answered by REQ-DLD-01 and 02; a switch is the advisor's second layer so that a person who still finds them noisy can silence them. On by default, and the person's choice is kept.",
    reuse="Settings, Downloads and storage (inventory S-72) already holds the downloads' own switches."))
b.append(C("REQ-DLD-14", "Offline, what cannot play says so in words and changes nothing", "MUST",
    "With no connection to the server, a song or a list that is not on the phone shall be grey and say \"Not downloaded\" in words; a tap on it shall say \"Not downloaded. Connect to play it.\" (or \"Not downloaded. Can't reach your server.\" when the phone has internet and the server is silent) and shall load nothing, skip nothing and change nothing, so that the song that is playing goes on; Next shall go on to the next song that can play, or, with none, move nothing and say \"The next songs are not downloaded. Connect to play them.\"; and when the connection returns, the grey and the strip shall go by themselves and the downloads that waited shall continue by themselves, but no song shall start playing by itself.",
    "EXISTS", "(read) <code>docs/33</code> PB-27 and PB-F5 say built, with the tests named there (<code>offline, Next skips songs that are not downloaded</code>, <code>offline, a tap on a song that is not downloaded says so and changes nothing</code>); <code>playability.dart</code>, <code>playback_engine.dart</code> (the two sentences) and <code>download_line.dart</code> (the waiting reasons) hold the words. <strong>Partly walked</strong> on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code> (10-11 Dec 2026): offline, Road trip and Home showed rows and tiles greyed with &ldquo;Not downloaded&rdquo;, and a tap on a song not downloaded showed &ldquo;Not downloaded. Connect to play it.&rdquo; (<code>design-captures/S-17/offline-scrolled-1.png</code>, <code>design-captures/S-10/offline-after-a-while.png</code>, <code>design-captures/S-17/offline-tap-not-downloaded.png</code>). Not walked: Next while offline, the sentence for a silent server, the return of the connection (REQ-NFR-15 is PARTIAL).",
    "Airplane mode with some songs downloaded: the downloaded playlist keeps its colour, the others are grey; a tap on a grey song shows the sentence and the playing song does not stop; Next skips to the next downloaded song, and with none shows its sentence; switch the connection back on: the strip and the grey go, a download that waited moves on, and nothing starts playing.",
    "Existing tests of PB-27 and PB-F5 + one walk with airplane mode and one with the server stopped while Wi-Fi is on (REQ-NFR-15).",
    "<code>docs/33</code> PB-27, PB-F5, PB-35; <code>docs/31</code> CN-1, CN-4b; D-42, D-45; the drawings OFF-1 to OFF-5.",
    reuse="Nothing is added to the app: the card names what the code already does so that the walk can check it."))
import asbuilt
b.append(asbuilt.kept_card("DLD", 12, "downloads screens"))
import holes
b.append(holes.DLD)
b.append(h3("Every state of a download, and the offline rules, drawn (10 Dec 2026)"))
b.append(p("The old drawings of S-16, S-17, S-95, S-96, S-72, S-14, S-18 and S-11 (in <code>docs/design/directions</code>) already show these states and stay as history until the owner approves this page (D-77). They are drawn again here so that each state has its pins, its control row and a card. The sentences are the app's own, read in <code>download_line.dart</code>, <code>download_stop_words.dart</code>, <code>connection_banner.dart</code>, <code>playability.dart</code>, <code>playback_engine.dart</code> and <code>storage_widgets.dart</code>; the names and numbers are samples. <strong>The app has no state called \"cancelled\" and none called \"paused\" by itself:</strong> the person's Stop is the one way a download is cancelled (the phone's copy only, what is on the phone is kept), a stopped download is <em>stopped</em>, and the word \"paused\" is used only when the storage limit or a nearly full phone holds the queue (DL-10). A song that fails has a reason, and a download that is over has no state of its own: it is a line that says how many songs are on the phone."))
b.append(holes.DL_FRAMES)
b.append(h3("Offline: what keeps working, and what a tap says"))
b.append(holes.OFF_FRAMES)
b.append(h3("The cards outside the app (S-95)"))
b.append(holes.NOT_FRAMES)
b.append(h3("The sentences of a download's line (read from the code)"))
b.append(holes.DL_SENTENCES)
b.append(h3("Every control of the states above"))
b.append(holes.DL_CONTROLS)
b.append(holes.NOT_CONTROLS)
b.append(h2("7. State table"))
b.append(states([
    ("No downloads", "the empty state as built", "REQ-DLD-07", "S-16"),
    ("Downloading", "line with the bar; one running card", "REQ-DLD-07, 08", "S-16, S-95"),
    ("Some songs cannot be had", "D-3 group; the playlist's line says how many are on the phone", "REQ-DLD-03", "D-3"),
    ("A notice after downloads end", "D-2 (one, grouped)", "REQ-DLD-01", "D-2"),
    ("Opening the app", "nothing posted about the past", "REQ-DLD-02", "D-2"),
    ("Age-restricted songs and the Host has switched the sign-in on", "the refusals are forgotten: the songs are tried again at the next tap or download, and leave the group when they arrive", "REQ-DLD-05", "D-5"),
    ("The server cannot be reached", "the lines stay; the dated card says what the server had", "REQ-DLD-08", "S-95"),
    ("Notifications refused", "no card; the lines in the app say everything", "REQ-DLD-11", "S-92"),
    ("A download waits (its turn, Wi-Fi, a connection, your server)", "the line says the one cause; what is on the phone keeps its count and its bar", "REQ-DLD-07", "DL-1, DL-4, DL-5"),
    ("A download is stopped", "Stopping&hellip;, then Stopped with Resume; nothing restarts by itself", "REQ-DLD-06, 07", "DL-2, DL-7, DL-8"),
    ("Songs did not come; a download is finished", "named with a reason and Retry; a line with a check", "REQ-DLD-03, 04, 07", "DL-3"),
    ("The storage limit is reached or the phone is almost full", "an amber banner on Downloads &amp; storage; downloads are paused", "REQ-DLD-09", "DL-10"),
    ("A download is removed", "the question first; Cancel changes nothing", "REQ-DLD-10", "DL-9"),
    ("Offline: a song or list that is not on the phone", "grey with Not downloaded; a tap says so and changes nothing; Next goes to the next downloaded song", "REQ-DLD-14", "OFF-1 to OFF-5"),
    ("The connection comes back", "the strip and the grey go at once; waiting downloads continue; no song starts by itself", "REQ-DLD-14", "OFF-5"),
]))

b.append(h2("8. Test cases owed"))
b.append(tests([
    ("TC-DLD-01", "REQ-DLD-01", "Presenter unit test: five playlists, one unavailable song each, one notice"),
    ("TC-DLD-02", "REQ-DLD-02", "Cold-start sequence test (fails on main 935cef1a first), then ten starts on a real phone"),
    ("TC-DLD-03, 04", "REQ-DLD-03, 04", "Server log check of no background retry; copy review; walk with one song of each reason"),
    ("TC-DLD-05", "REQ-DLD-05", "Test server with a spare account: on (the remembered age-restricted refusals are cleared), the next tap retries, off (stored sign-in removed); owed after decision A-3"),
    ("TC-DLD-06 to 11", "REQ-DLD-06 to 11", "Existing tests plus one walk on the release candidate"),
    ("TC-DLD-13", "REQ-DLD-13", "Presenter test with the setting off and on; walk"),
    ("TC-DLD-14", "REQ-DLD-14", "Existing engine tests of PB-27 and PB-F5; walk in airplane mode and with the server stopped while Wi-Fi is on; one screenshot per drawing DL-1 to DL-10 and OFF-1 to OFF-5 from a fake state"),
    ("TC-DLD-15", "REQ-DLD-15", "A walk on both emulators and one phone: swipe the app away mid-download"),
    ("TC-DLD-16", "REQ-DLD-16", "Engine tests and a walk: format and a checked rename"),
    ("TC-DLD-17", "REQ-DLD-17", "An engine test and a walk: a killed download keeps its finished songs"),
    ("TC-DLD-18", "REQ-DLD-18", "Engine tests and a walk: a stale copy is replaced and never unplayable"),
    ("TC-DLD-19", "REQ-DLD-19", "Engine tests and a two-device walk: pins stay in sync"),
]))

b.append(asbuilt.appendix("DLD", "".join(b), "REQ-DLD-12"))
page("req-dld.html", "Downloads and offline (REQ-DLD)", "Downloads and offline",
     "Downloads and offline",
     "The Downloaded list, the notifications about downloads, the songs that cannot be downloaded and why, and the optional YouTube sign-in. Written from the owner's report of 9 Dec 2026 and the code of main 935cef1a.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-16</code>, <code>S-95</code>, <code>S-96</code>, and one row of <code>W-07</code> (owned by HST). The settings in &quot;Downloads &amp; storage&quot; are listed here because they belong to downloads; the rest of Settings is area SET. The cause of the notification defect is <strong>UNKNOWN</strong>: this page names a suspect and a test, not a fix.",
     "".join(b))
print("dld written")
