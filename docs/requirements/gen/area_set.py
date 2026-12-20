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
    "S-72": "The Privacy and social page holds the settings of REQ-SOC-06; Downloads and storage gains the switch of REQ-DLD-13 (a setting of the downloads, not a notification category) and is DLD's.",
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
    K("Privacy and social (new settings of SOC)", "Z4", "Who can see what; private listening; taste match. The page as built is Privacy &amp; your music (picture S-72): Show \"New on the server\", Private listening, Signed in as", "S", "The same page", "REQ-SET-07, REQ-SOC-06", "PARTIAL"),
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
b.append(C("REQ-SET-07", "Privacy and social settings", "SHOULD",
    "Privacy and social shall hold private listening, the visibility settings of REQ-SOC-06 and taste match, all opt-in.",
    "PARTIAL", "(read) private listening exists; the others are MISSING (REQ-SOC-06, 15).",
    "See REQ-SOC-06.", "Test + walk.", "inventory S-72; D-78."))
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
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-70</code> to <code>S-72</code>, <code>S-74</code>, <code>S-75</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("set written")
