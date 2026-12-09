from gen import *
import asbuilt

QP = ("sometimes  when i open the app it doesnt show any songs or anything and askss me to close th eapp and re open it , like wtf")
DRAW = "../design/directions/screens-player-together-and-more.html"

b = []
b.append(decided([
    "<strong>The app never tells a person to close it and open it again.</strong> The words today are \"Playback is not available right now. Close the app and open it again.\" (<code>deferred_playback_facade.dart</code>). Written as WRONG on the owner's word and on the code: the player's one start is tried once and the failure is kept until the app is closed. The new rule is a sentence and a way forward that a person can press (REQ-PLR-01, 02).",
    "<strong>One part failing must not blank the others.</strong> A player that did not start leaves the songs, the playlists and Home exactly as they are (REQ-PLR-03). \"It doesn't show any songs or anything\" has a second, separate cause that is <strong>not found</strong>; it is written as an owed investigation (section 2) and the first-run area (ONB) owns its sentence.",
    "<strong>Everything else on these screens is carried as built</strong> (mini player, Now playing, lyrics, queue, song menu, sleep timer and equalizer, devices, share, lock screen and car): the inventory and <code>docs/33</code> already specify them state by state, and the drawings exist (linked in section 3). They are listed here with a card each so that the baseline holds them, not because the owner has complained.",
    "<strong>Starting speed and scrolling are not repeated here</strong>: REQ-NFR-04 to 06 (a press makes sound), REQ-NFR-01 and 13 (scrolling) and REQ-LST-07 (a fixed slowness stays fixed) own them.",
]))

b.append(h2("1. What the owner said, and what exists"))
b.append(callout('The owner, 9 Dec 2026 (second message): <em>"' + QP + '"</em> (build 179, <code>9805c26</code>)'))
b.append(table(["Report", "Today (read in the code, not walked)"], [
    ["The app asks to be closed and opened again", pill("s-wrong", "WRONG") + " <code>DeferredPlaybackFacade._startFailed</code> (<code>features/player/deferred_playback_facade.dart</code>) shows \"Playback is not available right now. Close the app and open it again.\" when the audio engine's one start throws, and from then on every command goes to a silent stand-in: there is no second try and no button. What made the engine fail to start is <strong>UNKNOWN</strong>: the provider that builds it (<code>playbackEngineProvider</code>) waits for the active server, the audio handler, the library browser and more, and any of them failing gives this message."],
    ["Sometimes it shows no songs or anything", pill("s-unknown", "UNKNOWN") + " not found. The player failing does not by itself blank the library (the facade lets the screens start first). Causes still open: no active server found at start (the engine and the screens both read <code>activeServerIdProvider</code>), the first sync not finished, a database that did not open. Owed: reproduce on a copy of the owner's data (never on VM 108) and read the startup log."],
]))
b.append(p("<strong>What changed since the owner's build.</strong> The owner reported on build 179, <code>9805c26</code>. <code>main</code> is <code>935cef1a</code>, 15 commits later: #235, #237, #238, #240 and #242 changed playback start and takeover (B-171, B-175, B-176, B-177, B-179), and #231 offline Play (B-164, B-165). They touch <code>deferred_playback_facade.dart</code> and <code>playback_providers.dart</code> for other faults. <strong>Whether any of them changed this failure is not established</strong>; the first step is to reproduce it on <code>main</code> and on build 179."))

b.append(h2("2. The dead end, as it is today (read)"))
b.append(ul([
    "The engine is created once by <code>playbackEngineProvider</code>, behind <code>DeferredPlaybackFacade</code>, so that the screens can open at once (startup budget R-03/R-07).",
    "If that future fails, <code>_startFailed</code> logs it, puts a stand-in (<code>NoopPlaybackFacade</code>) in place for good and posts the one notice. Nothing retries it; nothing offers a button; the notice is the only trace a person sees, and it names no cause.",
    "A cold start after a long time, a start while Android has just killed the app's audio service, a database still being opened and a server that is not yet known are all places this can happen. <strong>None of these is proven to be the cause.</strong>",
    "The rule it breaks is already written: REQ-NFR-14 (never leave the player in a state with no visible reason and no way out).",
]))
b.append(callout("<strong>What must be done first (a task, not a fix):</strong> (1) a test that makes the engine's start throw once and shows today's player staying silent for good (TC-PLR-02); (2) a reproduction attempt of \"no songs\" on a copy of the owner's data with the startup log kept (TC-PLR-03). A change is made only after the first fails on <code>main</code>.", ""))

b.append(h2("3. What the person sees (drawings)"))
b.append(p("The states of these screens that this page does not change are already drawn, with their states, in <a href=\"" + DRAW + "\">screens-player-together-and-more.html</a> (S-30 to S-37) and, for the lock screen, in the same file; they stay as the reference. Drawn below are the states this page changes."))
ph1 = phone(top("Library", "", ""),
    row("Liked Songs", "312 songs", "", ""),
    row("Road trip", "42 songs", "", ""),
    row("Late night", "31 songs", "", ""),
    row("Gym", "20 songs", "", ""),
    '<div style="height:250px"></div>',
    '<div class="ph-mini" style="position:relative;border:1px solid #5a2a2a">' + pin(1, "left:-6px;top:-12px") + '<div><div style="font-weight:700;font-size:12px">The player did not start</div><div style="font-size:11px;color:var(--e-on-muted)">Your music is still here. Tap Try again.</div></div><span style="color:var(--e-accent);font-weight:700;font-size:12px;position:relative">Try again' + pin(2, "right:-6px;top:-14px") + '</span></div>',
    nav(2))
ph2 = phone(top("Now playing", "⌄", "⋮"),
    '<div style="margin:26px auto 8px;width:200px;height:200px;background:#1b1b20;border-radius:8px"></div>',
    '<div style="text-align:center;font-weight:800;font-size:15px">Sunflower</div><div style="text-align:center;font-size:12px;color:var(--e-on-muted)">Post Malone</div>',
    '<div class="ph-card" style="position:relative;border:1px solid #5a2a2a">' + pin(3, "right:-4px;top:-8px") + '<b>The player did not start.</b><div style="font-size:11px;color:var(--e-on-muted);margin-top:3px">Nothing was lost. Try again, or open Details to see what went wrong.</div><div style="display:flex;gap:10px;margin-top:8px"><span class="ph-chip on">Try again</span><span class="ph-chip" style="position:relative">' + pin(4, "right:-4px;top:-12px") + 'Details</span></div></div>')
b.append(frames([
    figure(ph1, "<b>Drawing PL-1 · The player did not start (S-30), over a library that is still there.</b>", [
        (1, "One calm sentence; the songs and playlists stay. <em>REQ-PLR-01, 03</em>"),
        (2, "Try again restarts the player without closing the app. <em>REQ-PLR-02</em>")]),
    figure(ph2, "<b>Drawing PL-2 · The same state on Now playing (S-31).</b>", [
        (3, "Says it, says nothing was lost, offers the way forward. <em>REQ-PLR-01, 02</em>"),
        (4, "Details opens Diagnostics (Settings, About) with the startup log; no password in it. <em>REQ-PLR-02</em>")]),
]))

b.append(h2("4. Every control"))
b.append(h3("S-30 Mini player"))
b.append(controls([
    ("The mini player (cover, title, play / pause, next; tap to open Now playing)", "Shows what plays; play and pause; opens S-31; states: playing, paused, buffering, waiting for the server, cannot play (one plain sentence), another device plays", "S-31", "REQ-PLR-04", "EXISTS"),
    ("The line \"The player did not start\" and Try again", "Shown only when the engine did not start; Try again restarts it", "The normal mini player", "REQ-PLR-01, 02", "MISSING"),
    ("\"Nearby speaker · 4 phones\" line", "Shown only while a nearby group runs; opens S-55", "S-55", "REQ-GRP-01", "MISSING"),
    ("Dismiss (connection strip)", "Hides the strip until the state changes", "S-90", "REQ-PLR-04", "EXISTS"),
]))
b.append(h3("S-31 Now playing"))
b.append(controls([
    ("Close player (down chevron)", "Returns to where the person was", "—", "REQ-PLR-05", "EXISTS"),
    ("PLAYING FROM &lt;source&gt;", "Names the playlist, album or search the song came from; a tap opens it", "The source", "REQ-PLR-05", "EXISTS"),
    ("More options (⋮)", "Opens the song menu (S-34)", "S-34", "REQ-PLR-05", "EXISTS"),
    ("Cover, title, artist, heart, scrubber with times", "As Spotify's mobile Now playing; the heart likes; the scrubber seeks", "—", "REQ-PLR-05", "EXISTS"),
    ("Shuffle, Previous, big Play / Pause, Next, Repeat", "Control playback", "—", "REQ-PLR-05", "EXISTS"),
    ("Where the sound goes (chip: \"Sound plays on …\")", "Opens the Devices sheet (S-36)", "S-36", "REQ-PLR-10", "EXISTS"),
    ("Share", "Opens the system's sharing; \"This phone could not open sharing\" if it cannot", "S-37", "REQ-PLR-11", "EXISTS"),
    ("Queue", "Opens the queue (S-33)", "S-33", "REQ-PLR-07", "EXISTS"),
    ("The Lyrics card", "Always there, the same size in every state; a tap opens S-32", "S-32", "REQ-PLR-06", "EXISTS"),
    ("The failure card of PL-2 (Try again, Details)", "Shown only when the engine did not start", "Diagnostics", "REQ-PLR-01, 02", "MISSING"),
]))
b.append(h3("S-32 Lyrics, S-33 Queue, S-35 Sleep timer and Equalizer"))
b.append(controls([
    ("Close lyrics, Previous, Next (lyrics)", "As on Now playing; the lyrics scroll in time when synced", "—", "REQ-PLR-06", "EXISTS"),
    ("Queue: Save, Clear, reorder, remove, recommended-song sparkle and remove", "Save makes a playlist from the queue; Clear empties it; headers say where songs come from (\"Next in queue\", \"Next from &lt;playlist&gt;\")", "—", "REQ-PLR-07", "EXISTS"),
    ("Sleep timer sheet (off, on, a value)", "Stops playback after the chosen time", "—", "REQ-PLR-09", "EXISTS"),
    ("Equalizer: bands, Reset to flat", "Changes the sound; Reset returns every band to flat", "—", "REQ-PLR-09", "EXISTS"),
]))
b.append(h3("S-34 Song menu and Add to playlist, S-36 Devices, S-37 Share"))
b.append(controls([
    ("Add to Liked Songs, Add to playlist, Play next, Add to queue, Go to album, Go to artist, Credits, Share, Download, Remove from this playlist", "The song menu; for a song the server cannot get, its line says \"Not available on your server\" and Play next / Add to queue / Download say the server's sentence when tapped", "—", "REQ-PLR-08", "EXISTS"),
    ("Add to playlist: New playlist, Playlist name, Cancel", "Makes a playlist and adds the song", "—", "REQ-PLR-08", "EXISTS"),
    ("Delete playlist? Cancel, Delete", "Asks before deleting; the songs stay", "—", "REQ-PLR-08", "EXISTS"),
    ("Devices: \"The sound is playing here\", \"Choose another sound output\", \"Another phone or a browser\"", "The first is a note; the second opens Android's own list; the third says \"not built yet\" until P4-07", "—", "REQ-PLR-10", "PARTIAL"),
    ("Share what I'm listening to", "Becomes the setting \"What I am listening to\" (REQ-SOC-06, 08); the item stays as a shortcut", "S-28 (privacy)", "REQ-PLR-11", "EXISTS"),
]))

b.append(h2("5. Requirements"))
b.append(req("REQ-PLR-01", "No dead end: never \"close the app and open it again\"", "MUST", "OWNER",
    "When playback cannot start or has failed, the app shall say so in one plain sentence, shall say that nothing was lost, and shall give the person a way forward that they can press; it shall never tell a person to close the app and open it again.",
    ("WRONG", "(read, on the owner's word, build 179) \"Playback is not available right now. Close the app and open it again.\" in <code>deferred_playback_facade.dart</code>; no way forward on the screen. Main (<code>935cef1a</code>) still has the sentence."),
    "With the engine's start made to fail once, the mini player and Now playing show the sentence of drawing PL-1 / PL-2; the text \"close the app\" appears nowhere in the app's strings (a search of the source finds none).",
    "Test (TC-PLR-01) + inspection (search of the strings) + walk.",
    source="The owner, 9 Dec 2026: \"it doesnt show any songs or anything and askss me to close th eapp and re open it , like wtf\"; REQ-NFR-14."))
b.append(req("REQ-PLR-02", "A player that did not start is retried and can be retried", "MUST", "PROPOSAL",
    "The app shall try to start the player again by itself up to three times, one second apart, before it shows the failure; the failure shall carry a Try again button that restarts the player without closing the app, and Details that opens Diagnostics with the startup log; every failed start shall be written to that log.",
    ("MISSING", "(read) one start, no retry, no button (<code>_startFailed</code>); a log line is written (<code>Log.error</code>) but Diagnostics does not name it."),
    "TC-PLR-02: with the engine made to fail on its first two starts, the player comes up on the third with no notice; with three failures the PL-1 card shows, Try again starts it when the cause is gone; the log has three entries with the error.",
    "Test (the facade with an injected failing engine) + walk with the failure injected.",
    why="The need is the owner's (a dead end, \"like wtf\"). Three tries and one second are the advisor's; the log and Details reuse Diagnostics (S-74). If the cause is found, it is fixed at the source as well; this card is the second layer that stays correct afterwards (the project's standing rule).",
    reuse="Diagnostics already shows recent app activity without passwords; the facade already has a place for the notice."))
b.append(req("REQ-PLR-03", "A failed player never hides the songs", "MUST", "PROPOSAL",
    "A failure of the player, the engine or one sync shall not blank, hide or disable the library, the playlists, Home or search; each screen shall show what is on the phone and say what is wrong only in its own place.",
    ("PARTIAL", "(read) the facade lets the screens start before the engine; the reason for an empty library at start is UNKNOWN (section 1), so this is not proven either way."),
    "With the engine failing and the server stopped, the library and a playlist open from the database with their songs; with the database holding songs, no screen shows \"no songs\" (TC-PLR-03).",
    "Test + walk on a copy of the owner's data.",
    why="The owner's \"it doesnt show any songs or anything\" (9 Dec 2026); the cause is not found, so the rule is stated as an outcome. REQ-NFR-02, 03 and 15 say the same for start-up and offline; this card names the player."))
b.append(req("REQ-PLR-04", "The mini player and the connection strip keep their states", "MUST", "CARRIED",
    "The mini player shall keep its states (playing, paused, buffering, waiting for the server, cannot play with one plain sentence, another device plays) and the connection strip its words, as the inventory and docs/33 specify.",
    ("EXISTS", "(read) <code>mini_player.dart</code>, <code>connection_banner.dart</code>; not walked."),
    "The existing widget tests and the drawn states of S-30.",
    "Existing tests + walk of each state.",
    source="<code>docs/design/00-screen-inventory.md</code> S-30; <code>docs/33</code>."))
b.append(req("REQ-PLR-05", "Now playing is Spotify's layout", "MUST", "CARRIED",
    "Now playing shall keep the layout the inventory specifies (down chevron, Playing from, a large cover, title and artist left, heart right, scrubber with times, shuffle, previous, big play, next, repeat, the sound-output chip, Share and Queue, and the Lyrics card of constant size under them).",
    ("EXISTS", "(read) <code>now_playing_screen.dart</code>; not walked in this baseline."),
    "The existing golden and widget tests; the drawings of S-31.",
    "Existing tests + walk.",
    source="<code>docs/design/00-screen-inventory.md</code> S-31 (P1-22 to P1-25; D-66); owner's Spotify-copy rule of 24 Oct 2026."))
b.append(req("REQ-PLR-06", "Lyrics keep their states", "SHOULD", "CARRIED",
    "Lyrics shall keep their states: looking, synced, plain (not synced), none for this song, offline.",
    ("EXISTS", "(read) <code>lyrics_screen.dart</code>."),
    "The existing tests.",
    "Existing tests.",
    source="<code>docs/design/00-screen-inventory.md</code> S-32."))
b.append(req("REQ-PLR-07", "The queue says where songs come from", "MUST", "CARRIED",
    "The queue shall keep its sections (\"Now playing\", \"Next in queue\", \"Next from &lt;source&gt;\", recommendations when the server has them), reorder, remove and Save; inside a Jam its words are those of REQ-JAM-06.",
    ("EXISTS", "(read) <code>queue_sheet.dart</code>; the Jam wording is MISSING until REQ-JAM-06 is built."),
    "The existing tests; the Jam rows are tested under TC-JAM-06.",
    "Existing tests.",
    source="<code>docs/design/00-screen-inventory.md</code> S-33."))
b.append(req("REQ-PLR-08", "The song menu keeps what it does, and says what cannot be had", "MUST", "CARRIED",
    "The song menu shall keep its items; for a song the server cannot get its line shall say \"Not available on your server\", and the items that need the song shall say the server's sentence when tapped.",
    ("EXISTS", "(read) <code>track_menu.dart</code>, <code>playlist_actions.dart</code> (N-13, B-128)."),
    "The existing tests.",
    "Existing tests + walk with an unavailable song.",
    source="<code>docs/design/00-screen-inventory.md</code> S-34 (drawn 14 Nov 2026)."))
b.append(req("REQ-PLR-09", "Sleep timer and equalizer stay", "SHOULD", "CARRIED",
    "The sleep timer (off, on, a value) and the equalizer (bands, Reset to flat) shall stay as built; Speed stays out of the player (D-23).",
    ("EXISTS", "(read) <code>sleep_timer_sheet.dart</code>, <code>equalizer_screen.dart</code>."),
    "The existing tests.",
    "Existing tests.",
    source="<code>docs/design/00-screen-inventory.md</code> S-35; D-23."))
b.append(req("REQ-PLR-10", "Devices: here and elsewhere", "SHOULD", "CARRIED",
    "The Devices sheet shall keep its present words (this phone, Android's own list one tap away) and say that other devices are not built yet until they are (P4-07).",
    ("PARTIAL", "(read) <code>output_row.dart</code>; \"your other devices\" says it is not built."),
    "The existing tests; the sentence is checked by a copy review.",
    "Existing tests + inspection.",
    source="<code>docs/design/00-screen-inventory.md</code> S-36; D-66, P1-25."))
b.append(req("REQ-PLR-11", "Share stays; what I'm listening to moves to privacy", "SHOULD", "CARRIED",
    "Share shall keep opening the system's sharing; \"Share what I'm listening to\" shall become the setting of REQ-SOC-06 and stay as a shortcut to it.",
    ("EXISTS", "(read) <code>share_listening_tile.dart</code>; the setting is MISSING."),
    "The existing tests; the shortcut is tested under TC-SOC-08.",
    "Existing tests.",
    source="<code>docs/design/00-screen-inventory.md</code> S-37; D-78."))
b.append(req("REQ-PLR-12", "The lock screen, notification and car keep their states", "MUST", "CARRIED",
    "The lock-screen card, the notification and the car's browse tree shall keep their states (playing, paused, buffering, cannot play).",
    ("EXISTS", "(read) <code>encore_audio_handler.dart</code>; not walked in a car."),
    "The existing tests; a walk with Android Auto's desktop head unit or a real car.",
    "Existing tests + walk.",
    source="<code>docs/design/00-screen-inventory.md</code> S-94."))
b.append(asbuilt.kept_card("PLR", 13, "player screens"))

import holes
b.append(holes.PLR)
b.append(h2("6. State table"))
b.append(states([
    ("Mini player: playing, paused, buffering", f'<a href="{DRAW}">S-30 in the existing drawings</a>', "REQ-PLR-04", "linked"),
    ("Mini player: waiting for the server / cannot play / another device plays", f'<a href="{DRAW}">S-30 in the existing drawings</a>', "REQ-PLR-04", "linked"),
    ("The player did not start", "PL-1, PL-2", "REQ-PLR-01, 02", "PL-1, PL-2"),
    ("The player is starting (first second after opening)", "the mini player is absent until there is something to play; no spinner on the library", "REQ-PLR-03", "PL-3"),
    ("Retrying by itself (three tries)", "nothing shown unless the third fails", "REQ-PLR-02", "none: nothing is shown"),
    ("Now playing: every state of S-31", f'<a href="{DRAW}">S-31 in the existing drawings</a>', "REQ-PLR-05", "linked"),
    ("Lyrics: synced / plain / none / offline", f'<a href="{DRAW}">S-32 in the existing drawings</a>', "REQ-PLR-06", "linked"),
    ("Queue: empty / loaded / a song not ready / reordering", f'<a href="{DRAW}">S-33 in the existing drawings</a>', "REQ-PLR-07", "linked"),
    ("Song menu: loaded / no playlists / offline / a song the server cannot get", f'<a href="{DRAW}">S-34 in the existing drawings</a>', "REQ-PLR-08", "linked"),
    ("Sleep timer, Equalizer", f'<a href="{DRAW}">S-35 in the existing drawings</a>', "REQ-PLR-09", "linked"),
    ("Devices: one device / several / one unreachable / take over", "the first is built; the others wait for P4-07", "REQ-PLR-10", "later (P4-07)"),
    ("Share: loaded / offline", f'<a href="{DRAW}">S-37 in the existing drawings</a>', "REQ-PLR-11", "linked"),
    ("Lock screen: playing / paused / buffering / cannot play", "platform; drawn in the S-94 notes", "REQ-PLR-12", "linked"),
]))
b.append(callout("<strong>\"linked\"</strong> means the state is already drawn in the existing design file and is unchanged by this page; <strong>\"hole\"</strong> means it is not drawn. The existing file is history until the owner approves (D-77), so a linked state is approved only with this page.", ""))

b.append(h2("7. Test cases owed"))
b.append(tests([
    ("TC-PLR-01", "REQ-PLR-01", "Failing-engine test; a search of the source for the old sentence; walk"),
    ("TC-PLR-02", "REQ-PLR-02", "Facade test with an engine that fails twice, then three times; Diagnostics shows the log"),
    ("TC-PLR-03", "REQ-PLR-03", "Database-with-songs test with the engine failing and the server stopped; reproduction attempt of \"no songs\" on a copy of the owner's data"),
    ("TC-PLR-04 to 12", "REQ-PLR-04 to 12", "Existing tests; one walk of every state on the release candidate on profile A and B"),
]))

b.append(asbuilt.appendix("PLR", "".join(b), "REQ-PLR-13"))
page("req-plr.html", "Player (REQ-PLR)", "Player",
     "Player: mini player, now playing, queue, devices",
     "The mini player, Now playing, lyrics, the queue, the song menu, the sleep timer and equalizer, devices, share and the lock screen. Written from the owner's report of 9 Dec 2026 (a dead end that asks to close the app) and the inventory's specification of each screen, which is carried.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-30</code> to <code>S-37</code> and <code>S-94</code>. Code read on <code>main</code> 935cef1a; the owner reported on build 179 (<code>9805c26</code>). \"Today\" means read in the code, not walked.",
     "".join(b))
print("plr written")
