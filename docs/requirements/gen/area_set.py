from carry import *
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
    ("Search settings", "Finds a settings page by its words (including \"data saver\", \"mobile data\", \"metered\")", "S-72", "REQ-SET-01", "EXISTS"),
    ("The server card (working, offline, server away, another server)", "Shows the state in one sentence; opens Your server", "S-71", "REQ-SET-02", "EXISTS"),
    ("Your server: how this phone reaches it (At home, Away), each address checks itself, no test button, learned addresses", "Shows and edits addresses", "—", "REQ-SET-02", "EXISTS"),
    ("Playback: crossfade, gapless, autoplay, volume levelling, equalizer, mono audio, offline mode, streaming quality per network, Data saver", "Changes how the player behaves; Data saver is a cap that never overwrites the person's own choices", "—", "REQ-SET-03", "EXISTS"),
    ("Library and sync: Songs in your library, Last sync, Sync while the app is closed, Sync now, Rebuild library, \"Play adds a song to my library\"", "Controls syncing and repairing the local library", "—", "REQ-SET-04", "EXISTS"),
    ("Appearance: True black background; Lyrics: Text size, Keep screen on", "Display options", "—", "REQ-SET-05", "EXISTS"),
    ("Notifications (two opt-in categories)", "Switch categories on; Android's permission is asked only then", "—", "REQ-SET-06", "PARTIAL"),
    ("Privacy and social (new settings of SOC)", "Who can see what; private listening; taste match", "S-28", "REQ-SET-07, REQ-SOC-06", "PARTIAL"),
    ("Nearby speaker (new row)", "Opens S-55", "S-55", "REQ-GRP-01", "MISSING"),
    ("About and credits: Version, Open-source licences, Diagnostics (recent app activity, no passwords)", "Shows versions and licences; Diagnostics shows the log and copies it", "—", "REQ-SET-08", "EXISTS"),
    ("Language and Accessibility options (later)", "Not built", "—", "REQ-SET-09", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-SET-01", "Settings is a list with a search", "MUST",
    "Settings shall be a list of pages with a search field, a server card at the top and the account rows (Switch user, Sign out), as drawn.",
    "EXISTS", BUILT,
    "Search for \"data saver\" finds Playback; the server card shows each connection state.", "Walk + existing tests.", "inventory S-70; D-61."))
b.append(C("REQ-SET-02", "Your server shows how this phone reaches it", "MUST",
    "Your server shall show a hero card with the server's name and one sentence of status, \"How this phone reaches it\" with an address for home and one for away, each checking itself when the page opens, with no test button.",
    "EXISTS", BUILT,
    "Each address shows its own answer when the page opens; learned addresses are listed.", "Walk.", "inventory S-71; <code>docs/31</code> O-8; F40."))
b.append(C("REQ-SET-03", "Playback settings, with Data saver as a cap", "SHOULD",
    "Playback shall hold crossfade, gapless, autoplay, volume levelling, equalizer, mono audio, offline mode and streaming quality per network; Data saver shall be one switch that only limits quality, new downloads, pictures and how far ahead songs are prepared while the phone is on mobile data, and shall never overwrite the person's own choices.",
    "EXISTS", BUILT,
    "With Data saver on and the phone on Wi-Fi nothing is limited and the page says so; on mobile data the four things change and the person's choices come back when it is switched off.",
    "Walk + existing tests.", "inventory S-72 (P4-24)."))
b.append(C("REQ-SET-04", "Library and sync", "SHOULD",
    "Library and sync shall let a person see the number of songs and the last sync, sync now, sync while the app is closed (only on a network and never on a low battery), rebuild the library from the server, and choose whether Play adds a song to the library.",
    "EXISTS", BUILT,
    "Each control does what its sentence says; Rebuild asks first.", "Walk.", "inventory S-72; P1-14."))
b.append(C("REQ-SET-05", "Appearance and lyrics options", "COULD",
    "Appearance (theme, true black, text size) and the lyrics options (text size, keep the screen on while lyrics are open) shall stay as built.",
    "EXISTS", BUILT, "The existing tests.", "Existing tests.", "inventory S-72."))
b.append(C("REQ-SET-06", "Notifications: few, opt-in, off by default", "MUST",
    "Notifications shall hold at most two opt-in phone categories, both off, one sentence each; Android's permission shall be asked only when one is switched on.",
    "PARTIAL", "(read) the app has switches for new music, releases, imports and requests (<code>alertsImports</code> and others); the inventory says three switches trimmed to two (D-48 d); whether the code matches was not checked.",
    "A fresh install posts no notification except the download card the person started; each category appears with its sentence.", "Walk + tests.", "inventory S-72; D-48 (d); ADR-R44."))
b.append(C("REQ-SET-07", "Privacy and social settings", "SHOULD",
    "Privacy and social shall hold private listening, the visibility settings of REQ-SOC-06 and taste match, all opt-in.",
    "PARTIAL", "(read) private listening exists; the others are MISSING (REQ-SOC-06, 15).",
    "See REQ-SOC-06.", "Test + walk.", "inventory S-72; D-78."))
b.append(C("REQ-SET-08", "About and diagnostics", "MUST",
    "About shall show the version, the open-source licences and Diagnostics, which shows recent app activity, copies it, and never contains a password, key or login link.",
    "EXISTS", "(read) <code>diagnostics_screen.dart</code>, <code>settings_screens.dart</code>.",
    "A log with a sign-in in it shows no password; Copy works.", "Existing tests + inspection.", "inventory S-74; REQ-NFR-34."))
b.append(C("REQ-SET-09", "Language and accessibility options (later)", "COULD",
    "A Language page and Accessibility options shall be added when the owner asks; the layouts already allow them.",
    "MISSING", "(read) later (<code>docs/tasks/P6-later.md</code>).",
    "Drawn first, then built.", "Later.", "inventory S-75."))
b.append(asbuilt.kept_card("SET", 10, "settings screens"))
b.append(h2("4. State table"))
b.append(states([
    ("Settings: loaded; the server card in each connection state", "existing drawings of S-70", "REQ-SET-01", "linked"),
    ("Your server: working, offline, server away, another server, checking, learned addresses", "existing drawings of S-71", "REQ-SET-02", "linked"),
    ("Each settings page: loaded, a value changed, a value the server refuses", "existing drawings of S-72", "REQ-SET-03 to 07", "linked"),
    ("About and diagnostics: loaded, a log copied", "existing drawings of S-74", "REQ-SET-08", "linked"),
    ("The Nearby speaker row", "G-1", "REQ-GRP-01", "G-1"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-SET-01 to 08", "REQ-SET-01 to 08", "Existing tests plus a walk of every page on profiles A and B"),
    ("TC-SET-09", "REQ-SET-09", "Later"),
    ("TC-SET-10", "REQ-SET-10", "Existing tests"),
]))
b.append(asbuilt.appendix("SET", "".join(b), "REQ-SET-10"))
page("req-set.html", "Settings and about (REQ-SET)", "Settings",
     "Settings, Your server and About",
     "The Settings list and each page, Your server, About and diagnostics, and the later Language and Accessibility pages. Carried from the inventory; two rows are added by other areas.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-70</code> to <code>S-72</code>, <code>S-74</code>, <code>S-75</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("set written")
