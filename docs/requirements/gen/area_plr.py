from gen import *
import cards_new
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
b.append(table(["Report", "As built (read in the code, not walked)"], [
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
b.append(p("Where each control is, and how long it takes, is read from the real pictures of build 183 (<a href=\"atlas.html\">atlas</a>: S-30, S-31, S-32, S-33, S-34, S-35) and from the code. The zone codes and the classes I, L, S and J are those of REQ-NFR-18 and 19; the times are the classes' limits, not measurements (M-13 to M-15 are not run)."))
b.append(h3("S-30 Mini player"))
b.append(controls([
    K("Mini player: its body (cover, title), tap or swipe up", "Z7", "Opens Now playing; the song is not interrupted", "I", "S-31", "REQ-PLR-04", "EXISTS"),
    K("Mini player: the pause / play button at its right end", "Z7", "Pauses or resumes; the picture shows this one button and no Next button", "I", "—", "REQ-PLR-04", "EXISTS"),
    K("Mini player: swipe left for the next song, swipe right for the previous", "Z7", "Skips with a short buzz and the mini player stays; the mini player has no Next button, which is also how the old drawing (S-30) draws it (the pause button only); skipping by swipe is in the code (<code>mini_player.dart</code>) and is not shown anywhere on screen", "S the next song starts within 2 s at home unless it is downloaded; many quick swipes are B-106", "—", "REQ-PLR-04", "EXISTS"),
    K("The line \"The player did not start\" and Try again", "Z7", "Shown only when the engine did not start; Try again restarts it", "L", "The normal mini player", "REQ-PLR-01, 02", "MISSING"),
    K("\"Nearby speaker · 4 phones\" line", "Z7", "Shown only while a nearby group runs; opens S-55", "I", "S-55", "REQ-GRP-01", "MISSING"),
    K("Dismiss (connection strip)", "Z7", "Hides the strip until the state changes", "I", "S-90", "REQ-PLR-04", "EXISTS"),
]))
b.append(h3("S-31 Now playing"))
b.append(controls([
    K("Close player (down chevron)", "Z1", "Returns to where the person was", "I", "—", "REQ-PLR-05", "EXISTS"),
    K("PLAYING FROM &lt;source&gt;", "Z2", "Names the playlist, album or search the song came from; a tap opens it", "L from the phone's copy; S for a search", "The source", "REQ-PLR-05", "EXISTS"),
    K("More options (three dots)", "Z3", "Opens the song menu (S-34)", "I", "S-34", "REQ-PLR-05", "EXISTS"),
    K("The heart, right of the title", "Z4", "Likes or unlikes; the heart changes at once and the server is told afterwards (pending likes)", "I", "—", "REQ-PLR-05", "EXISTS"),
    K("Scrubber with times", "Z9", "Seeks", "S the knob follows the finger at once; the sound resumes within 2 s at home for a song that is not downloaded", "—", "REQ-PLR-05", "EXISTS"),
    K("Shuffle (left end of the transport row) and Repeat (right end)", "Z9", "Change the order and the repeat state; the icon shows the state", "I", "—", "REQ-PLR-05, REQ-REC-10, 26", "EXISTS"),
    K("Previous and Next", "Z9", "Go to the neighbouring song", "S within 2 s at home unless the song is downloaded", "—", "REQ-PLR-05", "EXISTS"),
    K("Big Play / Pause (centre of the transport row)", "Z9", "Plays or pauses", "I", "—", "REQ-PLR-05", "EXISTS"),
    K("Where the sound goes (green chip, \"This phone\", left under the transport row)", "Z9", "Opens the Devices sheet (S-36)", "I", "S-36", "REQ-PLR-10", "EXISTS"),
    K("Share (icon, right under the transport row)", "Z9", "Opens the system's sharing; \"This phone could not open sharing\" if it cannot", "L", "S-37", "REQ-PLR-11", "EXISTS"),
    K("Queue (icon, at the right end of that row)", "Z9", "Opens the queue (S-33)", "L", "S-33", "REQ-PLR-07", "EXISTS"),
    K("The Lyrics card (bottom of the page; it peeks over the edge and the page scrolls, REQ-VIS-06)", "Z4", "Always there, the same size in every state; a tap opens S-32 when the song has lyrics, and does nothing when it has none (read in the code: the card then says \"No lyrics for this song\" and is not a button)", "I the screen opens; the lines inside come from the server, already asked for ahead of time (\"Looking for lyrics...\" while they load)", "S-32", "REQ-PLR-06", "EXISTS"),
    K("The failure card of PL-2 (Try again, Details)", "Z4", "Shown only when the engine did not start", "L", "Diagnostics", "REQ-PLR-01, 02", "MISSING"),
]))
b.append(h3("S-32 Lyrics, S-33 Queue, S-35 Sleep timer and Equalizer"))
b.append(controls([
    K("Close lyrics (down chevron, top left)", "Z1", "Returns to Now playing", "I", "S-31", "REQ-PLR-06", "EXISTS"),
    K("Lyrics: scrubber, Previous, Play / Pause, Next (bottom of the screen)", "Z9", "As on Now playing; the lyrics scroll in time when synced", "S for Previous and Next; I for the rest", "—", "REQ-PLR-06", "EXISTS"),
    K("Queue: Save (top right of the sheet's title row)", "Z10", "Makes a playlist from the queue", "L the playlist exists on the phone at once and is sent to the server afterwards", "A new playlist", "REQ-PLR-07", "EXISTS"),
    K("Queue: Clear (next to Save)", "Z10", "Empties \"Next up\"; whether it asks first or can be undone was not tried", "I", "—", "REQ-PLR-07", "EXISTS"),
    K("Queue: the two-bar handle at the end of a row, remove, the sparkle on a recommended song", "Z5", "Reorders by dragging; removes; the headers say where songs come from (\"Now playing\", \"Next up\", \"Next from &lt;playlist&gt;\")", "I", "—", "REQ-PLR-07", "EXISTS"),
    K("Sleep timer sheet: 5, 10, 15, 30, 45, 60 minutes, End of this song", "Z10", "Stops playback after the chosen time; the song menu's entry then reads \"Sleep timer (time left)\"; the picture shows no Off row while no timer runs", "I", "—", "REQ-PLR-09", "EXISTS"),
]))
b.append(p("<b>The Equalizer has no picture yet</b>, so its zone is read from the code (<code>equalizer_screen.dart</code>) and its Today is UNKNOWN until the page is captured:"))
b.append(controls([
    K("Equalizer: bands", "Z4", "(read from the code) a switch, a row of presets, and one vertical slider per band; moving a slider changes the sound at once <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> Settings > Playback > Equalizer has a switch, four presets (Flat, Bass boost, Bass reducer, Treble boost) and five sliders (60 Hz, 230 Hz, 910 Hz, 3.6 kHz, 14 kHz); Bass boost sets +6 / +4 / 0 / 0 / 0, and while a song played Android listed an Equalizer effect, enabled, on the app’s audio session; the sound itself was not heard on the emulator (<code>design-captures/S-35/equalizer.png</code>, <code>design-captures/S-35/equalizer-on-bass-boost.png</code>).", "L", "The sound", "REQ-PLR-09", "EXISTS"),
    K("Equalizer: Reset to flat", "Z4", "(read from the code) a text button under the bands; returns every band to flat <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> after Bass boost, the text button under the bands set every band back to +0 (<code>design-captures/S-35/equalizer-reset-flat.png</code>).", "L", "The sound", "REQ-PLR-09", "EXISTS"),
]))
b.append(h3("S-34 Song menu and Add to playlist, S-36 Devices, S-37 Share"))
b.append(controls([
    K("Song menu rows, in the order of the picture: Add to Liked Songs, Add to playlist, Download, Play next, Add to queue, Go to album, Go to artist", "Z10", "Each acts on the song at once; for a song the server cannot get, its line says \"Not available on your server\" and Play next / Add to queue / Download say the server's sentence when tapped. One widget serves every list and Now playing (<code>common/track_menu.dart</code>)", "I the row acts; S the server's sentence for a song it cannot get", "—", "REQ-PLR-08", "EXISTS"),
    K("Song menu, only when opened from Now playing: Sleep timer (reads \"Sleep timer (time left)\" while one runs)", "Z10", "Opens the sleep timer sheet (S-35); the picture of the menu from Now playing ends with it", "I", "S-35", "REQ-PLR-09", "EXISTS"),
    K("Song menu, only when opened from a playlist: Remove from this playlist", "Z10", "Removes the song from that playlist only; the song is not deleted (the code has no confirmation; whether Undo is offered was not tried)", "L the row leaves the list at once and the server is told afterwards", "—", "REQ-PLR-08", "EXISTS"),
    K("Add to playlist: New playlist, Playlist name, Cancel", "Z11", "Makes a playlist and adds the song", "L", "—", "REQ-PLR-08", "EXISTS"),
    K("Delete playlist? Cancel, Delete", "Z11", "Asks before deleting; the songs stay", "I", "—", "REQ-PLR-08", "EXISTS"),
    K("Devices: \"The sound is playing here\", \"Choose another sound output\", \"Another phone or a browser\"", "Z10", "The first is a note; the second opens Android's own list; the third says \"not built yet\" until P4-07", "I", "—", "REQ-PLR-10", "PARTIAL"),
    K("Share what I'm listening to", "Z10", "Becomes the setting \"What I am listening to\" (REQ-SOC-06, 08); the item stays as a shortcut", "I", "S-28 (privacy)", "REQ-PLR-11", "EXISTS"),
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
    ("PARTIAL", "(read 22 Dec 2026) the mini player shows the song, one spinner while it loads and one play/pause button (<code>app/lib/features/player/mini_player.dart:118-137</code>); it has no separate buffering, waiting or cannot-play state, and no sentence for a song that cannot play. Another device plays is a separate bar (<code>app/lib/features/player/playing_elsewhere_bar.dart:24-33</code>), and the strip's four sentences are in <code>app/lib/features/common/connection_banner.dart:42-62</code>. Not walked."),
    "Each state of S-30 and each sentence of the strip is reached once on the release candidate and matches the drawing; a test per state fails first for the states that are missing.",
    "Existing tests + a walk of each state, <code>TC-PLR-04</code>.",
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
b.append(req("REQ-PLR-14", "Lyrics that the person's own files carry reach the app", "MUST", "PROPOSAL",
    "Lyrics that a song's own files carry (a synced <code>.lrc</code> file next to the song, or lyrics embedded in the file) shall reach the app and be shown on Now playing and on the Lyrics screen, before any outside source is asked; the request for them shall use the id that the music server knows (or the Encore server shall translate its own song id), and \"none for this song\" shall be shown only when no source has lyrics. A \"none\" kept for a song shall be forgotten when the song's files change.",
    ("WRONG", "(seen 10 Dec 2026, build 183, the Android 10 emulator only; not looked at on Android 16) a song with a synced <code>.lrc</code> file shows \"No lyrics for this song\". The music server returns those lyrics when asked with its own song id, both directly and through the Encore server's gateway (a direct request, 5 lines synced); asked with the Encore id of the same song (<code>sr_…</code>) it answers \"data not found\" (error 70). Its own log holds 12 failed <code>getLyricsBySongId</code> requests, all \"data not found\", over two days of rig use (which app or request made each was not recorded). The cause is read in the code: the app's song table keeps the Encore id as the song's id (<code>encore_writer.dart</code>: <code>id: ref.id</code>) and the music server's own id in a separate column <code>fileId</code> that nothing in lyrics uses; <code>lyrics_screen.dart</code> and <code>lyrics_prefetch.dart</code> pass the song's id, the <code>sr_</code> one, to <code>getLyricsBySongId</code>. (The request itself is not logged; a test of the id the repository sends is TC-PLR-14.) The app keeps a \"none\" for a day per song (<code>lyrics_repository.dart</code>), so a wrong \"none\" stays. Lyrics from outside sources (LRCLIB) hide the fault for well-known songs."),
    "On the rig, a song with a synced <code>.lrc</code> file shows its lyrics on Now playing and S-32 within 1 s of opening (class L), the first time; a song with embedded lyrics the same; a song with neither shows \"none\"; after the file is added to a song that had \"none\" the lyrics appear within one sync.",
    "A rig song with a sidecar file, the music server's log of the request, and a unit test of the id the repository sends, <code>TC-PLR-14</code>.",
    source="<code>lyrics_repository.dart</code> says the first source is \"the user's own server (embedded/sidecar lyrics - best quality)\"; the measurement of 10 Dec 2026 (the lead's, on the rig).",
    why="A built feature that does not do what its own code comment says; the owner reads lyrics on their phone and sees only what an outside source has for popular songs. Found while preparing the owner's three-button check (REQ-NFR-22); it made that check harder: the Lyrics card does nothing for a song with no lyrics (read in <code>now_playing_screen.dart</code>: the tap is off when there are none), so the Lyrics screen could only be opened with a song that an outside service knows. That check was then run and did not reproduce the report (REQ-NFR-22, M-16).",
    reuse="<code>lyrics_repository.dart</code>, <code>opensubsonic_client.dart</code> <code>getLyricsBySongId</code>; the music server's sidecar support."))
b.append(req("REQ-PLR-15", "Lyrics come through the Encore server, never from the phone to an outside service", "SHOULD", "PROPOSAL",
    "When the add-on <code>lyrics</code> is on, the phone shall ask only its own Encore server for lyrics, and the server shall ask the outside source once for everybody and keep the answer; with the add-on off, no lyrics request leaves the house (<code>docs/35</code>; ADR-R38: clients talk only to their own server).",
    ("WRONG", "(read) the app creates <code>LrcLibClient()</code> in <code>providers.dart</code> and asks LRCLIB from the phone; the add-on <code>lyrics</code> is a line planned as P2-14 (<code>addons/lyrics.py</code>), so nothing on the server asks an outside source and the add-on's off switch cannot stop the phone."),
    "With the add-on off, a traffic capture of the phone while three songs play shows no request to any outside lyrics host; with it on, the phone's only lyrics request goes to the Encore server and the server's capture shows one outside request per song for all listeners.",
    "A traffic capture on the phone and on the server, <code>TC-PLR-15</code>.",
    source="<code>CLAUDE.md</code> (clients are thin, ADR-R38: the server talks to lyrics and every other outside service); <code>docs/35</code>.",
    why="A web client or a TV could not ask LRCLIB the way the phone does, and a Host who switches the add-on off would expect no outside request.",
    reuse="The add-on <code>lyrics</code> (P2-14); the cover finder's pattern (<code>cover_finder.py</code>)."))
b.append(req("REQ-PLR-07", "The queue says where songs come from", "MUST", "CARRIED",
    "The queue shall keep its sections (\"Now playing\", \"Next in queue\", \"Next from &lt;source&gt;\", recommendations when the server has them), reorder, remove and Save; inside a Jam its words are those of REQ-JAM-06.",
    ("WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-09: the queue is one Next up list; a song added with Play next has no Next in queue header and the playlist\u2019s songs are not headed Next from its name. (read) <code>queue_sheet.dart</code>; the Jam wording is MISSING until REQ-JAM-06 is built."),
    "On the rig: play a playlist, press Play next on a song: the queue shows it under \"Next in queue\" and the playlist's songs under \"Next from &lt;playlist&gt;\" (today one \"Next up\" list: F-09 fails). Reorder with the handle, remove a song, and Save the queue as a playlist: each shows at once, in the right section.",
    "Walk + existing tests, <code>TC-PLR-07</code>.",
    source="<code>docs/design/00-screen-inventory.md</code> S-33."))
b.append(req("REQ-PLR-08", "The song menu keeps what it does, and says what cannot be had", "MUST", "CARRIED",
    "The song menu shall keep its items; for a song the server cannot get its line shall say \"Not available on your server\", and the items that need the song shall say the server's sentence when tapped.",
    ("EXISTS", "(read) <code>track_menu.dart</code>, <code>playlist_actions.dart</code> (N-13, B-128)."),
    "The existing tests.",
    "Existing tests + walk with an unavailable song.",
    source="<code>docs/design/00-screen-inventory.md</code> S-34 (drawn 14 Nov 2026)."))
b.append(req("REQ-PLR-09", "Sleep timer and equalizer stay", "SHOULD", "CARRIED",
    "The sleep timer (off, on, a value) and the equalizer (bands, Reset to flat) shall stay as built; Speed stays out of the player (D-23).",
    ("EXISTS", "(read) <code>sleep_timer_sheet.dart</code>, <code>equalizer_screen.dart</code>. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the equalizer\u2019s switch, four presets, five bands and Reset to flat were seen and Android attached its Equalizer effect while a song played; the sound was not heard (emulator) (<code>design-captures/S-35/equalizer.png</code>, <code>design-captures/S-35/equalizer-reset-flat.png</code>)."),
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
b.append(req("REQ-PLR-12", "The lock screen, notification and car keep their states, and a call or an unplugged headset is handled", "MUST", "CARRIED",
    "The lock-screen card, the notification and the car's browse tree shall keep their states (playing, paused, buffering, cannot play). A phone call shall pause the music and it shall not start again by itself when the call ends (B-142); unplugged headphones shall pause it; a Bluetooth device connecting or leaving shall not leave it playing to nobody; another app taking the sound shall be obeyed, and coming back shall not start it unasked.",
    ("PARTIAL", "(read 22 Dec 2026) <code>app/lib/playback/just_audio_backend.dart:33</code> lets the audio plugin handle interruptions (a call, another app taking the sound), and <code>app/lib/app/bootstrap.dart:97-100</code> configures the session as music. Only the Jam listens for an interruption or unplugged headphones itself (<code>app/lib/features/jam/jam_wiring.dart:24-34</code>); outside a Jam nothing in the app listens for unplugged headphones or a Bluetooth route change (a search of <code>app/lib</code> for <code>becomingNoisy</code> finds only the Jam). <code>encore_audio_handler.dart</code> has no such handling. Not walked in a car or on a real phone."),
    "On a real phone: a call pauses it and it stays paused after; unplugging headphones pauses it; Bluetooth off and on does not leave it playing to nobody; another app's sound is obeyed. Each state of the lock screen and the car matches the drawing.",
    "Existing tests + a walk on a real phone and in Android Auto's desktop head unit, <code>TC-PLR-12</code>.",
    source="<code>docs/design/00-screen-inventory.md</code> S-94."))
b.append(asbuilt.kept_card("PLR", 13, "player screens"))

import holes
b.append(holes.PLR)

# ---------------------------------------------------------------- Crossfade, the home-screen widget and one loudness (drawn 20 Dec 2026)
# The Playback page exists (docs/requirements/design-captures/S-72/playback.png); the Crossfade row is new. Read from the code, not walked.


def setrow(title, subline="", right="", pinhtml=""):
    return ('<div style="padding:6px 12px;position:relative">' + pinhtml +
            '<div style="display:flex;align-items:center;gap:10px"><div style="flex:1;min-width:0">'
            '<div style="font-weight:600;font-size:12px">' + title + '</div>' +
            ('<div style="font-size:10.5px;color:var(--e-on-muted)">' + subline + '</div>' if subline else "") +
            '</div>' + right + '</div></div>')


def sechead(t):
    return '<div class="ph-head" style="color:var(--e-accent);font-size:10px;letter-spacing:.6px">' + t + '</div>'


playback_page = short(top("Playback", "‹", ""),
    '<div style="padding:2px 12px 8px;font-size:10.5px;color:var(--e-on-muted)">Gapless playback is always on. Quality is applied by your server, so it costs the phone no battery.</div>',
    sechead("PLAYBACK"),
    setrow("Crossfade", "Fade the end of one song into the next.",
           '<span style="font-size:10.5px;color:var(--e-on-muted)">Off</span>', pin(1, "right:2px;top:-4px")),
    '<div style="padding:0 12px 4px;display:flex;align-items:center;gap:8px;font-size:9px;color:var(--e-on-muted)"><span>Off</span><span style="flex:1;height:3px;border-radius:2px;background:var(--e-surface-high);position:relative"><i style="position:absolute;left:1px;top:-4px;width:10px;height:10px;border-radius:50%;background:var(--e-accent)"></i></span><span>12 s</span></div>',
    '<div style="padding:0 12px 8px;font-size:10.5px;color:var(--e-on-muted);position:relative">' + pin(2, "right:2px;top:-4px") + 'Songs of one album that are gapless stay gapless.</div>',
    sechead("STREAMING QUALITY"),
    setrow("On Wi-Fi", "", '<span style="font-size:10.5px;color:var(--e-on-muted)">Original</span>'),
    setrow("On mobile data", "", '<span style="font-size:10.5px;color:var(--e-on-muted)">High</span>'),
    sechead("SOUND"),
    setrow("Equalizer", "Presets and 5-band control.", '<span style="color:var(--e-on-muted)">›</span>'),
    setrow("Volume levelling", "Makes loud and quiet songs play at a similar volume (ReplayGain).",
           '<span style="font-size:10.5px;color:var(--e-on-muted)">Song</span>'),
    h=420)

# A launcher widget is not a phone screen: a small box wireframe of the widget itself.
_w_cover = '<div style="width:38px;height:38px;border-radius:6px;background:#3b6b57;flex:none"></div>'
w_small = ('<div style="width:150px;background:#141418;border:1px solid #3a3a42;border-radius:14px;padding:8px;position:relative;color:#fff">' + pin(1, "right:-6px;top:-8px") +
    '<div style="display:flex;gap:8px;align-items:center">' + _w_cover +
    '<div style="min-width:0;flex:1;font-weight:700;font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Sunflower</div></div>'
    '<div style="display:flex;justify-content:flex-end;margin-top:6px;font-size:12px">⏸</div></div>')
w_wide = ('<div style="width:224px;background:#141418;border:1px solid #3a3a42;border-radius:14px;padding:8px;position:relative;color:#fff">' + pin(2, "right:-6px;top:-8px") +
    '<div style="display:flex;gap:8px;align-items:center">' + _w_cover +
    '<div style="min-width:0;flex:1"><div style="font-weight:700;font-size:10.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">Sunflower</div><div style="font-size:9px;color:#9a9aa3">Post Malone</div></div>'
    '<div style="display:flex;gap:9px;font-size:12px">⏮<span>⏸</span>⏭</div></div></div>')
w_empty = ('<div style="width:224px;background:#141418;border:1px dashed #55555e;border-radius:14px;padding:8px 9px;position:relative;color:#c9c9cf;font-size:9.5px">' + pin(3, "right:-6px;top:-8px") +
    '<div style="font-weight:700;font-size:10.5px;color:#fff">Nothing is playing</div>'
    '<div style="margin-top:2px">Tap to open Encore and choose a song.</div>'
    '<div style="margin-top:2px">Offline: your server cannot be reached; the last song stays named.</div>'
    '<div style="margin-top:2px">Never opened: open Encore once to finish setting up.</div></div>')
widget_boxes = ('<div style="width:270px;padding:12px;background:var(--e-surface);border-radius:12px;display:flex;flex-direction:column;gap:10px">'
    '<div style="font-size:9px;letter-spacing:.6px;color:var(--e-on-muted)">HOME SCREEN</div>' + w_small + w_wide + w_empty + '</div>')

b.append(frames([
    figure(playback_page, "<b>Drawing PL-4 · The Playback page with the new Crossfade row (S-72).</b> The page exists: <code>docs/requirements/design-captures/S-72/playback.png</code>; the Crossfade row, its slider and the gapless note are new. Read from the code, not walked; a sketch, not the app's look (D-87).", [
        (1, "Crossfade (new): Off by default, or 1 to 12 seconds; the value is kept on the phone. <em>REQ-PLR-16</em>"),
        (2, "A gapless album is not faded between its songs, whatever the setting. <em>REQ-PLR-16</em>")]),
    figure(widget_boxes, "<b>Drawing PL-5 · The home-screen widget, small and wide (new).</b> A launcher widget, not a screen of the app; drawn for approval before it is built, which the card asks for. Read from the code, not walked.", [
        (1, "Small (new): cover, title, and one button that is play or pause. <em>REQ-PLR-17</em>"),
        (2, "Wide (new): cover, title, artist, previous, play or pause, next. <em>REQ-PLR-17</em>"),
        (3, "In words, never a blank box: nothing playing, offline, or never opened. <em>REQ-PLR-17</em>")]),
]))

b.append(h3("Crossfade and the home-screen widget: every control (the Crossfade row and the widget are new)"))
b.append(controls([
    K("Settings › Playback: Crossfade (Off, 1 to 12 seconds)", "Z4", "A slider from Off to 12 s (drawing PL-4); the value is kept on the phone and is off by default", "L", "The next song fades in while this one fades out; gapless songs of an album are not faded", "REQ-PLR-16", "MISSING"),
    K("Home-screen widget (small): cover, title, play / pause", "Z7", "A launcher widget that works with the app closed (PL-5); the one button pauses or resumes", "I", "The song", "REQ-PLR-17", "MISSING"),
    K("Home-screen widget (wide): cover, title, artist, previous, play / pause, next", "Z7", "The same widget, wide (PL-5); previous and next move the queue", "I for play and pause; S for previous and next", "The song; the queue", "REQ-PLR-17", "MISSING"),
    K("Home-screen widget: the words when nothing plays, offline or never opened", "Z7", "One line of words instead of a blank box (PL-5)", "L", "What the widget says", "REQ-PLR-17", "MISSING"),
]))

b.append(cards_new.more_cards("PLR"))

# ---------------------------------------------------------------- written from the advisor's rulings of 22 Dec 2026 (R3: Player)
b.append(req("REQ-PLR-19", "Songs that fail one after another stop the player, and it says so", "MUST", "PROPOSAL",
    "When a song fails for good, the player shall name it in one sentence and go on to the next; after three songs in a row fail it shall stop, keep the queue and the place, and say in one sentence that it stopped and what to do; Play shall then try the song it stopped on again. A failure caused by no connection or an absent server shall wait for the connection instead of counting as a failed song.",
    ("PARTIAL", "(read 22 Dec 2026) the engine does this much: a failed song is named (\"Couldn't play &lt;title&gt;\") and skipped, and after <code>maxConsecutiveFailures = 3</code> (<code>app/lib/playback/playback_engine.dart:82</code>) it gives up and says \"Playback stopped: several tracks in a row failed. Check your connection.\" (<code>:2100-2118</code>); the queue is kept and Play loads again (<code>_giveUp</code>, <code>:2126-2137</code>); no connection waits instead of counting (<code>:2043-2063</code>). Nothing fixes the number or the words in a requirement or a test, and the stopped state is not walked."),
    "Three songs in a row made to fail: the third failure stops it, the sentence shows, the queue is still there at the same place, and Play tries that song again; with the server stopped, nothing counts as a failed song and it waits.",
    "Test (the engine with songs made to fail) + walk, <code>TC-PLR-19</code>.",
    source="The advisor, 22 Dec 2026 (R3: Player, \"what happens when songs fail one after another and when it stops\"); the engine's own handling at <code>playback_engine.dart:2098-2120</code>.",
    why="The number 3 and the sentence are the engine's today, not a decision. The owner saw a player that spun for ever (7 Nov 2026); a rule with a test keeps this from coming back.",
    reuse="The engine's failure handling (<code>_failed</code>, <code>_giveUp</code>) and its playback notice; no new screen."))
b.append(req("REQ-PLR-20", "Fast repeated Next ends on exactly the song asked for", "MUST", "PROPOSAL",
    "Ten presses of Next, fast or slow, shall end on exactly the tenth song after the one that played, playing it once; no press shall be lost or applied twice, the title and cover shall never name another song than the one heard, and no press shall leave the player paused on a song nobody chose.",
    ("PARTIAL", "(read 22 Dec 2026) presses are queued one after another (<code>app/lib/playback/playback_engine.dart:1040-1076</code>, <code>_run</code>), which is what keeps them from being lost; but B-106 is open: on 7 Nov 2026 (build 133) four presses on songs the server had not looked up yet left the player PAUSED on \"P.I.M.P.\", the song after the one asked for, with no word (<code>docs/tasks/AUDIT-BUILT-2026-11-05.md</code>, B-106). It was seen once and not reproduced, and no test presses Next faster than the songs load."),
    "Ten presses at 300 ms and ten at 1 s, on songs the server has not seen: the tenth song after is the one shown and heard, once; the player is not paused; the title and cover match the sound at every stop; no failure notice.",
    "Test (a slow fake backend) + walk on two emulators, <code>TC-PLR-20</code>.",
    source="The advisor, 22 Dec 2026 (R3: Player, \"fast repeated Next (B-106)\"); B-106 itself is in <code>docs/tasks/AUDIT-BUILT-2026-11-05.md</code>.",
    why="B-106 is the only recorded case where a press left the player on a song nobody chose; the owner's rule is that the player never gets stuck.",
    reuse="The player's one command queue (<code>_run</code>) and the existing Next tests."))
b.append(req("REQ-PLR-21", "Carry on where you were, on one device at a time", "MUST", "PROPOSAL",
    "When a person reopens the app, the queue and the place in the song shall come back, paused; when another of their devices starts playing, this one shall stop and say where it plays; only one device of a person shall sound at a time, and taking it back shall go on where the other device got to.",
    ("PARTIAL", "(read 22 Dec 2026) the queue and place are saved and restored paused (<code>app/lib/playback/playback_engine.dart:431</code>, <code>:2342-2380</code>); a second device takes over and the first yields (<code>app/lib/app/playback_sync.dart:1029-1043</code>), and taking it back goes on from the other device's place (<code>_placeElsewhere</code>, <code>:1147-1164</code>, B-171). What is not proven: that exactly one device ever sounds (the #237, #238, #240 and #242 fixes are not walked on two phones), and a reopen offline after a Jam was not tried."),
    "Two phones, same account: play on A, open B and press Play: A stops within 2 s and B goes on at A's place (±1 s); reopen A offline: its queue and place are there, paused; go back to A: it takes the place B reached.",
    "Test + two-phone walk, <code>TC-PLR-21</code>.",
    source="The advisor, 22 Dec 2026 (R3: Player, \"carrying on where you were, on one device at a time\"); B-171 to B-179.",
    why="The owner's phone is the one device they carry; a second that plays over it is the fault B-171 to B-179 were about.",
    reuse="The saved queue and place, and the playback sync's takeover (<code>playback_sync.dart</code>)."))

b.append(h3("One loudness: every control (both exist today)"))
b.append(controls([
    K("Settings › Playback: Volume levelling (Off / Song / Album)", "Z4", "Chooses which ReplayGain value is followed (S-72, <code>design-captures/S-72/playback.png</code>); applied when a song becomes current", "L", "The loudness of the songs that follow", "REQ-PLR-18", "EXISTS"),
    K("Settings › Playback: Quiet places", "Z4", "Shown when levelling is on; allows a quiet song to be made louder, up to +9 dB through Android's loudness enhancer", "L", "The loudness of the songs that follow", "REQ-PLR-18", "EXISTS"),
]))
b.append(p("REQ-PLR-18 has no new screen: the Volume levelling controls it speaks of are already on the Playback page (S-72, <code>design-captures/S-72/playback.png</code>) and the statement names no new control. What it still asks for is a measured loudness for a song without tags, so that no song is left louder or quieter than its neighbours."))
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
    ("TC-PLR-14, 15", "REQ-PLR-14, 15", "A rig song with a sidecar lyrics file and the music server's log; a traffic capture on the phone and on the server"),
    ("TC-PLR-16, 17, 18", "REQ-PLR-16, 17, 18", "An audio capture on both emulators; a walk with the widget; a loudness measurement of five rig songs"),
    ("TC-PLR-19, 20, 21", "REQ-PLR-19, 20, 21", "Engine tests with songs made to fail and a slow backend; a two-phone walk of the place and the takeover"),
    ("TC-PLR-04 to 12", "REQ-PLR-04 to 12", "Existing tests; one walk of every state on the release candidate on profile A and B"),
]))

b.append(asbuilt.appendix("PLR", "".join(b), "REQ-PLR-13"))
page("req-plr.html", "Player (REQ-PLR)", "Player",
     "Player: mini player, now playing, queue, devices",
     "The mini player, Now playing, lyrics, the queue, the song menu, the sleep timer and equalizer, devices, share and the lock screen. Written from the owner's report of 9 Dec 2026 (a dead end that asks to close the app) and the inventory's specification of each screen, which is carried.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-30</code> to <code>S-37</code> and <code>S-94</code>. Code read on <code>main</code> 935cef1a; the owner reported on build 179 (<code>9805c26</code>). \"Today\" means read in the code, not walked.",
     "".join(b))
print("plr written")
