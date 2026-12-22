from carry import *
import cards_new
import asbuilt

b = []
b.append(decided([
    "<strong>Settings is carried from the inventory</strong>: the list, Your server, the pages (the sections of Spotify's own settings, made smaller), About and diagnostics, and later Language and Accessibility. The owner has not complained about them in the words quoted in this baseline.",
    "<strong>Two rows are added by other areas</strong>: \"Nearby speaker\" (REQ-GRP-01; drawing G-1) and the privacy settings of SOC (REQ-SOC-06; drawing F-4, listed under \"Privacy and social\"). The settings that belong to downloads (quality, Wi-Fi only, storage limit, remove all) are carried by DLD (REQ-DLD-09, 10).",
    "<strong>Notifications are opt-in and few</strong>: at most two phone categories, both off by default (D-48 d), one of them \"Jam invitations\"; REQ-DLD-13 is a switch on Downloads and storage, not a third category, so this rule stands.",
    "<strong>Diagnostics never shows a password</strong> (REQ-NFR-34) and is where \"Details\" of REQ-PLR-02 leads.",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["S-70", "S-71", "S-72", "S-74", "S-75"], {
    "S-70": "A \"Nearby speaker\" row (REQ-GRP-01).",
    "S-72": "The Privacy &amp; your music page as built holds the settings of REQ-SET-07; the visibility settings of REQ-SOC-06 and taste match of REQ-SOC-15 are not built; Downloads and storage gains the switch of REQ-DLD-13 (a setting of the downloads, not a notification category) and is DLD's.",
    "S-74": "The startup log is reachable from the player's Details (REQ-PLR-02).",
}))
b.append(h2("2. Every control"))
b.append(controls([
    K("Search settings", "Z4", "A field at the top of the page (picture S-70); finds a settings page by its words (including \"data saver\", \"mobile data\", \"metered\")", "L", "S-72", "REQ-SET-01", "EXISTS"),
    K("The server card (working, offline, server away, another server)", "Z4", "The card under the search field (picture S-70): the server's name, who is signed in, how it is reached, when it last synced; shows the state in one sentence; opens Your server <strong>walked 20 Dec 2026 on the owner's Galaxy A35 (Android 16), build 162:</strong> once the app was signed in the card showed the server's name, qaowner and “Synced just now”; before that, Home's sentence pointed at “Settings &gt; Your server” while the list had no such row (the drawer's row is shown only when a server is saved; the saved server could not be read at that moment) - <code>gen/rig/measurements/2026-12-20-real-phone-findings.txt</code> F-26 (<code>design-captures/S-10/real-phone-no-server-2026-12-20.png</code>, <code>design-captures/S-70/real-phone-settings-2026-12-20.png</code>).", "I", "S-71", "REQ-SET-02", "EXISTS"),
    K("Your server: how this phone reaches it (At home, Away), each address checks itself, no test button, learned addresses", "Z4", "One row per address with its answer at the end (picture S-71: a tick and \"711 ms\"); each checks itself when the page opens", "S", "—", "REQ-SET-02", "EXISTS"),
    K("Your server: Add an address", "Z4", "A row (picture S-71) that adds a typed address, for example for reaching the server away from home", "I", "A field", "REQ-SET-02", "EXISTS"),
    K("Playback: streaming quality per network (On Wi-Fi, On mobile data)", "Z4", "Two rows with their value at the end (picture S-72, Playback); a tap opens the choice", "I", "The choice", "REQ-SET-03", "EXISTS"),
    K("Playback: Data saver", "Z4", "A switch (picture S-72); a cap that never overwrites the person's own choices", "L", "The qualities in force", "REQ-SET-03", "EXISTS"),
    K("Playback: volume levelling", "Z4", "Three choices, Off, Song, Album (picture S-72)", "L", "The volume of songs", "REQ-SET-03", "EXISTS"),
    K("Playback: equalizer", "Z4", "A row (picture S-72) that opens the Equalizer page (REQ-PLR-09)", "I", "The Equalizer page", "REQ-SET-03", "EXISTS"),
    K("Playback: crossfade, gapless, autoplay, mono audio, offline mode", "Z4", "Not in the part of the Playback picture that is shown (it says gapless is always on); where each is, is not known from a picture <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> Settings > Playback, scrolled to the bottom: “Gapless playback is always on”, streaming quality per network, data saver, equalizer, volume levelling and quiet places. There is no crossfade, autoplay, mono audio or offline mode (<code>design-captures/S-72/playback.png</code>, <code>design-captures/S-72/playback-bottom.png</code>).", "L", "How the player behaves", "REQ-SET-03", "PARTIAL"),
    K("Library and sync: Songs in your library, Last sync", "Z4", "Two lines at the top of the page (picture S-72, Library &amp; sync); not controls", "I", "—", "REQ-SET-04", "EXISTS"),
    K("Library and sync: Sync while the app is closed", "Z4", "A row (picture S-72): every 6 hours, only on a network, never on a low battery", "L", "The background job", "REQ-SET-04", "EXISTS"),
    K("Library and sync: Sync now", "Z4", "A row (picture S-72): checks the server for changes", "S", "The library, as it changes", "REQ-SET-04", "EXISTS"),
    K("Library and sync: Rebuild library", "Z4", "A row (picture S-72): re-reads everything from the server; use if something looks off", "J", "The library, rebuilt", "REQ-SET-04", "EXISTS"),
    K("\"Play adds a song to my library\"", "Z4", "A setting of the library; it is not in the picture of Library &amp; sync, so where it lives is not known from a picture <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> every settings page was read and the app’s code searched: no such setting, and the words are not in the app (<code>design-captures/S-72/library-and-sync.png</code>, <code>design-captures/S-72/privacy-and-your-music.png</code>).", "L", "—", "REQ-SET-04", "MISSING"),
    K("Appearance: True black background; Lyrics: Text size, Keep screen on", "Z4", "Display options; their pages are not pictured <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> Appearance offers Dark, Light, Follow system and “True black background”; Lyrics offers Text size (100 % with a slider) and Keep screen on (<code>design-captures/S-72/appearance.png</code>, <code>design-captures/S-72/lyrics.png</code>).", "L", "How the app looks", "REQ-SET-05", "EXISTS"),
    K("Notifications (two opt-in categories)", "Z4", "Switch categories on; Android's permission is asked only then; drawing ACC-6 shows the extra row an owner has", "L", "What may reach the notification shade", "REQ-SET-06", "PARTIAL"),
    K("Privacy &amp; your music (the built page)", "Z4", "Show \"New on the server\" (on by default), Private listening (off by default) and the line Signed in as; the page is S-72", "S", "The same page", "REQ-SET-07", "EXISTS"),
    K("Visibility settings (not built)", "Z4", "Who can see what: the settings of REQ-SOC-06 and taste match (REQ-SOC-15), not on the page yet; they start closed: Only me, and off", "S", "The same page", "REQ-SOC-06", "MISSING"),
    K("Nearby speaker (new row)", "Z4", "A row in Settings (drawing G-1); opens S-55", "I", "S-55", "REQ-GRP-01", "MISSING"),
    K("About and credits: Version, Open-source licences", "Z4", "A row of the list (picture S-70: \"Version, credits, diagnostics\") opens a page with them", "I", "The page", "REQ-SET-08", "EXISTS"),
    K("About and credits: Diagnostics (recent app activity, no passwords)", "Z4", "Shows the log and copies it; the page is not pictured <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> Settings > About &amp; credits > Diagnostics holds Run a background sync pass now, Send a test notification, Copy report and a performance switch; the report shows version, server, playback, downloads, alerts, battery, latencies and the recent log, with no password or token in it (<code>design-captures/S-74/about.png</code>, <code>design-captures/S-74/diagnostics.png</code>). <strong>Walked 20 Dec 2026 on the owner's Galaxy A35 (Android 16), build 162:</strong> in the stale start the log repeated “database is locked” on <code>PRAGMA user_version</code>, “the playback engine did not start” and “the saved server could not be read”; after a relaunch they no longer appeared - <code>gen/rig/measurements/2026-12-20-real-phone-findings.txt</code> F-27 (<code>design-captures/S-74/real-phone-diagnostics-2026-12-20.png</code>).", "I", "The log", "REQ-SET-08", "EXISTS"),
    K("Language and Accessibility options (later)", "Z4", "Rows of the list; not built", "I", "—", "REQ-SET-09", "MISSING"),
]))
import holes
b.append(h3("Language and Accessibility options, drawn (10 Dec 2026)"))
b.append(p("<strong>S-75 is later and has no screen in the app</strong>: the old drawings' words drawn again as PROPOSAL (LA-1, LA-2), Today MISSING. They are layouts only, so the decision about where they live is already made when they are built."))
b.append(holes.LA_FRAMES)
b.append(holes.SET_P3_CONTROLS)
# ---------------------------------------------------------------- What's new, Help and Report a problem (drawn 20 Dec 2026)
# New screens: none of them is in the app today (see REQ-SET-11's Today). Sketches of what the requirement asks (D-87).
wn_card = short(top("Home", "", ""),
    '<div style="padding:10px 12px 2px;font-size:18px;font-weight:800">Good evening</div>',
    '<div class="ph-card" style="border-left:3px solid var(--e-accent)">' + pin(4, "right:-6px;top:-8px") +
    '<div style="font-weight:800;font-size:13px">What&rsquo;s new in 0.9.5</div>'
    '<div style="font-size:11px;color:var(--e-on-muted);margin-top:2px">Three lines from the release notes</div>'
    '<div style="font-size:11.5px;margin-top:5px">&bull; Downloads finish in the background.<br>&bull; A Jam link opens the Jam for everyone.<br>&bull; The queue keeps its place.</div>'
    '<div style="display:flex;gap:16px;margin-top:8px;font-size:11.5px;font-weight:700;color:var(--e-accent);position:relative">' + pin(5, "right:2px;top:-4px") +
    '<span>Read the notes</span><span>Okay</span></div></div>',
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">' + pin(6, "right:-4px;top:-8px") +
    'Once after an update, not on every start.</div>',
    h=300)

help_page = short(top("Help", "&larr;", ""),
    sub("Short answers. Each one opens its guide.", True),
    row("How songs reach you", "Your server keeps them; this phone plays them", "", "&rsaquo;", pin(7, "right:-2px;top:-6px")),
    row("Listening away from home", "At home, away, and what to do when neither works", "", "&rsaquo;"),
    row("Downloads", "What stays on the phone, and how to free space", "", "&rsaquo;"),
    row("Jams", "Listening together, and who can join", "", "&rsaquo;"),
    row("Privacy", "What is shared, and with whom", "", "&rsaquo;"),
    row("Report a problem", "Shows what will be sent before anything is", "", "&rsaquo;", pin(8, "right:-2px;top:-6px")),
    '<div class="ph-card" style="font-size:11px;color:var(--e-on-muted)">The full guides open in the browser; the short answers are in the app.</div>',
    h=400)

report_sheet = short(top("Help", "&larr;", ""),
    row("How songs reach you", "Your server keeps them; this phone plays them", "", "&rsaquo;"),
    '<div class="ph-dim"></div>',
    '<div class="ph-sheet"><div class="grab"></div><div style="padding:2px 16px 4px">'
    '<b>Report a problem</b>'
    '<div style="font-size:11px;color:var(--e-on-muted)">This is what will be sent. Nothing else.</div>'
    '<div style="font-size:10.5px;background:var(--e-surface);border-radius:8px;padding:6px;margin-top:4px">Encore 0.9.5 (162) &middot; Android 16<br>Server: encore 0.9.5<br>Last errors: req-8f2a, req-91c4</div></div>'
    '<div class="opt" style="display:flex;gap:14px;font-weight:700;color:var(--e-accent)">' + pin(9, "right:4px;top:-10px") + 'Open GitHub<span style="color:var(--e-on)">Copy</span><span style="color:var(--e-on-muted)">Close</span></div></div>',
    h=330)

b.append(frames([
    figure(wn_card, "<b>Drawing SET-1 · The What's new card at the first start of a new version (shown on Home, S-10; Read the notes opens S-24).</b> One card with three lines from the release notes, once per version.", [
        (4, "The card, after an update and not on every start. <em>REQ-SET-11</em>"),
        (5, "Read the notes opens the What's new page; Okay closes the card. <em>REQ-SET-11</em>"),
        (6, "Kept by the version, so a restart does not show it again. <em>REQ-SET-11</em>")]),
    figure(help_page, "<b>Drawing SET-2 · Help (new).</b> Five short answers, each opening its guide, and Report a problem at the foot.", [
        (7, "One answer per question, in plain words. <em>REQ-SET-11</em>"),
        (8, "Report a problem: from the same place as Help. <em>REQ-SET-11</em>")]),
    figure(report_sheet, "<b>Drawing SET-3 · Report a problem (new).</b> What will be sent is shown first: the version, the server's version and the last request ids; never a password, an address or a song title.", [
        (9, "Open GitHub, Copy or Close; nothing is sent by the app itself. <em>REQ-SET-11, REQ-SRV-14</em>")]),
]))
b.append(h3("What's new, Help and Report a problem (new)"))
b.append(controls([
    K("What's new card: Read the notes", "Z4", "The card at the first start after an update (drawing SET-1); opens the What's new page with the same three lines", "I", "S-24 What's new", "REQ-SET-11", "MISSING"),
    K("What's new card: Okay", "Z4", "Closes the card and remembers the version, so it does not come back", "I", "The card goes; the What's new page keeps the notes", "REQ-SET-11", "MISSING"),
    K("Help: the five answers (How songs reach you, Listening away from home, Downloads, Jams, Privacy)", "Z4", "One short answer each, in the app (drawing SET-2); a link at its end opens the full guide", "I", "The guide in the browser", "REQ-SET-11", "MISSING"),
    K("Help: Report a problem", "Z4", "A row at the foot of Help (SET-2); opens what will be sent (SET-3)", "I", "SET-3", "REQ-SET-11", "MISSING"),
    K("The report: Open GitHub", "Z10", "Opens the prefilled report page in the browser; the person sees the text first (SET-3)", "I", "The browser", "REQ-SET-11, REQ-SRV-14", "MISSING"),
    K("The report: Copy", "Z10", "Copies the same text, for a person who sends it another way", "L", "The clipboard", "REQ-SET-11", "MISSING"),
    K("The report: Close", "Z10", "Closes the sheet; nothing is sent", "I", "Help", "REQ-SET-11", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-SET-01", "Settings is a list with a search", "MUST",
    "Settings shall be a list of pages with a search field, a server card at the top and the account rows (Switch user, Sign out), as drawn.",
    "EXISTS", BUILT,
    "Search for \"data saver\" finds Playback; the server card shows each connection state.", "Walk + existing tests.", "inventory S-70; D-61."))
b.append(C("REQ-SET-02", "Your server shows how this phone reaches it", "MUST",
    "Your server shall show a hero card with the server's name and one sentence of status, \"How this phone reaches it\" with an address for home and one for away, each checking itself when the page opens, with no test button.",
    "PARTIAL", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-16: after a fresh sign-in on the Android 10 emulator the Settings card named the server \u201cMy music server\u201d instead of its name; on Android 16 the name was right. " + BUILT + " <strong>Walked 20 Dec 2026 on the owner's Galaxy A35 (Android 16), build 162</strong> (<code>gen/rig/measurements/2026-12-20-real-phone-findings.txt</code> F-26): once signed in the card showed the name and “Synced just now”; in the stale start before it, Home pointed at a “Your server” row that did not exist.",
    "Each address shows its own answer when the page opens; learned addresses are listed.", "Walk.", "inventory S-71; <code>docs/31</code> O-8; F40."))
b.append(C("REQ-SET-03", "Playback settings, with Data saver as a cap", "SHOULD",
    "Playback shall hold crossfade, gapless, autoplay, volume levelling, equalizer, mono audio, offline mode and streaming quality per network; Data saver shall be one switch that only limits quality, new downloads, pictures and how far ahead songs are prepared while the phone is on mobile data, and shall never overwrite the person's own choices.",
    "PARTIAL", BUILT + " <strong>Crossfade does not exist</strong>: no file in <code>app/lib</code> mentions it (a search on 10 Dec 2026); it is REQ-PLR-16. " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the bottom of Settings > Playback also has <strong>no autoplay, mono audio or offline mode</strong> (<code>design-captures/S-72/playback-bottom.png</code>).",
    "With Data saver on and the phone on Wi-Fi nothing is limited and the page says so; on mobile data the four things change and the person's choices come back when it is switched off.",
    "Walk + existing tests.", "inventory S-72 (P4-24)."))
b.append(C("REQ-SET-04", "Library and sync", "SHOULD",
    "Library and sync shall let a person see the number of songs and the last sync, sync now, sync while the app is closed (only on a network and never on a low battery), rebuild the library from the server, and choose whether Play adds a song to the library.",
    "PARTIAL", BUILT + " " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: every settings page was read: <strong>no \u201cPlay adds a song to my library\u201d setting</strong> exists and the words are not in the app (<code>design-captures/S-72/library-and-sync.png</code>); the rest of the page is as built.",
    "Each control does what its sentence says; Rebuild asks first.", "Walk.", "inventory S-72; P1-14."))
b.append(C("REQ-SET-05", "Appearance and lyrics options", "COULD",
    "Appearance (theme, true black, text size) and the lyrics options (text size, keep the screen on while lyrics are open) shall stay as built.",
    "EXISTS", BUILT + " " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: Appearance shows Dark, Light, Follow system and True black background; Lyrics shows Text size and Keep screen on (<code>design-captures/S-72/appearance.png</code>, <code>design-captures/S-72/lyrics.png</code>).", "The existing tests.", "Existing tests.", "inventory S-72."))
b.append(C("REQ-SET-06", "Notifications: few, opt-in, off by default", "MUST",
    "Notifications shall hold at most two opt-in phone categories, both off, one sentence each; Android's permission shall be asked only when one is switched on.",
    "WRONG", "(read 10 Dec 2026) the app has three alert switches (<code>app/lib/features/settings/settings_controller.dart:108</code> server, <code>app/lib/features/settings/settings_controller.dart:111</code> releases, <code>app/lib/features/settings/settings_controller.dart:114</code> imports) and none for Jam invitations, against the two categories of D-48 d.",
    "A fresh install posts no notification except the download card the person started; each category appears with its sentence.", "Walk + tests.", "inventory S-72; D-48 (d); ADR-R44."))
b.append(C("REQ-SET-07", "Privacy & your music", "SHOULD",
    "The page Privacy & your music (S-72) shall hold: the switch Show \"New on the server\" (on by default; it changes Home on this phone, at once), the switch Private listening (off by default; what it does is REQ-ACC-06), and one line that says who is signed in, which is not a control. The visibility settings (REQ-SOC-06) and taste match (REQ-SOC-15) join this page only when those cards are approved, and start closed: Only me, and off.",
    "EXISTS", "(read) the page is built (<code>household_settings_screen.dart</code>); not walked.",
    "On a fresh install Show \"New on the server\" is on and Private listening is off; switching the first off removes the shelf from Home at once and it stays off after a restart; the line names the person signed in and changes when the profile changes; no row for visibility or taste match is shown before those cards are built.",
    "Test + walk.", "inventory S-72; D-78."))
b.append(C("REQ-SET-08", "About and diagnostics", "MUST",
    "About shall show the version, the open-source licences and Diagnostics, which shows recent app activity, copies it, and never contains a password, key or login link.",
    "EXISTS", "(read) <code>diagnostics_screen.dart</code>, <code>settings_screens.dart</code>. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the Diagnostics page opens from About, its report was read in the dump and holds no password or token (<code>design-captures/S-74/diagnostics.png</code>).",
    "A log with a sign-in in it shows no password; Copy works.", "Existing tests + inspection.", "inventory S-74; REQ-NFR-34."))
b.append(C("REQ-SET-09", "Language and accessibility options (later)", "COULD",
    "A Language page and Accessibility options shall be added when the owner asks; the layouts already allow them.",
    "MISSING", "(read) later (<code>docs/tasks/P6-later.md</code>).",
    "Drawn first, then built.", "Later.", "inventory S-75."))
b.append(asbuilt.kept_card("SET", 10, "settings screens"))
b.append(cards_new.more_cards("SET"))
b.append(h2("4. State table"))
b.append(states([
    ("Settings: loaded; the server card in each connection state", "existing drawings of S-70", "REQ-SET-01", "linked"),
    ("Your server: working, offline, server away, another server, checking, learned addresses", "existing drawings of S-71", "REQ-SET-02", "linked"),
    ("Each settings page: loaded, a value changed, a value the server refuses", "existing drawings of S-72", "REQ-SET-03 to 07", "linked"),
    ("About and diagnostics: loaded, a log copied", "existing drawings of S-74", "REQ-SET-08", "linked"),
    ("Language; Accessibility options (later)", "existing drawings of S-75; drawn again as PROPOSAL", "REQ-SET-09", "LA-1, LA-2"),
    ("The Nearby speaker row", "G-1", "REQ-GRP-01", "G-1"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-SET-01 to 08", "REQ-SET-01 to 08", "Existing tests plus a walk of every page on profiles A and B"),
    ("TC-SET-09", "REQ-SET-09", "Later; LA-1 and LA-2 are drawn first; with right-to-left and 200 % text each page is checked against its drawing"),
    ("TC-SET-10", "REQ-SET-10", "Existing tests"),
    ("TC-SET-11", "REQ-SET-11", "A walk after installing a newer build, and the owner's review of the five answers"),
]))
b.append(asbuilt.appendix("SET", "".join(b), "REQ-SET-10"))
page("req-set.html", "Settings and about (REQ-SET)", "Settings",
     "Settings, Your server and About",
     "The Settings list and each page, Your server, About and diagnostics, and the later Language and Accessibility pages. Carried from the inventory; two rows are added by other areas.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-70</code> to <code>S-72</code>, <code>S-74</code>, <code>S-75</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("set written")
