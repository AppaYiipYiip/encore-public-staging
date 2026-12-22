from carry import *
import holes

b = []
b.append(decided([
    "<strong>This is design for other clients, not building for them</strong> (D-79). The owner asked that a server feature work on Android and also be thought through for a browser, iOS and Android TV, and that a voice request such as \"Alexa, play x\" be considered. Nothing in this area is built or scheduled except the Android voice request, which the app may already half do (REQ-CLT-05). It amends D-18 (phone and PC only) at the design level only: parking a platform is not the same as forgetting it when the contract is designed.",
    "<strong>The rule that makes all of it cheap is one rule:</strong> a client talks only to its own Encore server, through one contract (ADR-R38, REQ-CLT-01). If that holds, a browser, a television or an iPhone is a new front end. If a feature is built with a step only an Android app can take, every later client pays for it. The cards below list the Android-only steps found so far and say what removes each.",
    "<strong>iOS needs things the owner cannot provide</strong> (a Mac and an Apple developer account; nobody on the project is known to have either, and D-59 says the owner is not a coder), so it is written as a design and a list of prerequisites, never as a task. A television client is parked by D-18; its quality bar is written from Google's own list so that nothing built now makes it impossible.",
    "<strong>Three decisions were taken by the advisor on 10 Dec 2026 (D-88; the owner may overrule)</strong>: a closed app is woken by the share link, the app's own periodic check and, for people who run one, UnifiedPush, never by a service the project runs (A-4, on the SRV page); other music players get a documented door, off by default, after the first Android release (A-5); no voice assistant beyond Android's for now (A-6).",
]))
b.append(h2("1. The Android-only steps found in a read of the code", "android-only"))
b.append(p("A reading, not an audit. Each row is a place where something that should be the same for every client names Android."))
b.append('<div class="tablewrap">' + table(["Where", "What it assumes", "What removes it", "Requirement"], [
    ("<code>join_page.py</code>, <code>jam_page.py</code>", "The page a friend opens from an invitation link offers \"Open in Encore\" with the Android package name; the Jam link does the same", "A page that chooses what to offer by the visitor's system (open the app, open a browser player, show how to get the app)", "REQ-CLT-01"),
    ("<code>config.py</code> (where a friend gets the app)", "The address given to a friend names \"the Android app\"; D-40 (there is no store) is open", "A per-platform list of where to get a client; Android's file today, the browser player later", "REQ-CLT-01"),
    ("<code>notifications.py</code> and the background job", "Notices are listed to be fetched by the Android app's periodic job; there is no registration of a device for a wake-up", "A device registration with a provider chosen per client (the app's periodic check and UnifiedPush on Android, Web Push, Apple's service); no relay run by the project and no Firebase key in a Host's server, decided (A-4, D-88)", "REQ-SRV-12, REQ-CLT-08"),
    ("The Jam's clock and the nearby speaker's", "Each client has to do its own clock correction and its own radio", "The correction rule written once (REQ-JAM-15) so every client implements the same thing; the radio stays Android's", "REQ-JAM-15, REQ-GRP-15"),
]) + "</div>")

b.append(h2("2. The layouts, drawn (design only)", "layouts"))
b.append(p("The inventory draws class X (a browser window) and class T (a television, 960 by 540 dp, a remote with arrows, OK and Back) for most screens; the pictures of the app show only the phone. Here are Home, Your Library and Now playing at a wide window, and Home and Now playing on a television, so that the other clients have a picture before anyone writes a line. The old drawings in <code>docs/design/directions</code> already show some of these screens at class X and T (they are history until the owner approves these) and the television's sign-in by a code (S-08: the code shown, waiting, expired, signed in; REQ-ONB-11). Nothing here is built or scheduled; they are paper until the owner approves them (D-77, D-79)."))
b.append(table(["Zone (REQ-NFR-19)", "Phone", "Browser window (X)", "Television (T)"], [
    ("Z1 Back, close", "Top left", "Top left of the main column; the browser's own Back button works too", "The remote's Back button; it always works"),
    ("Z2 Title", "Top bar, centre or left", "The page title in the main column", "The screen's title at the top"),
    ("Z3 Search, create, bell, settings, profile", "Top right", "Top right of the main column", "Search and Settings are in the rail; the profile is chosen when signing in"),
    ("Z4 The page", "Scrolls", "Scrolls; shelves show as many tiles as fit", "Rows; the arrows move the focus; one row moves with its focus"),
    ("Z5 End of a row", "Three dots, heart", "The same; a right click opens the same menu", "Reached by moving right from the row (there is no long press)"),
    ("Z6 Action row under a cover", "Download, more, shuffle, Play", "The same row", "The same row, each button focusable"),
    ("Z7 Mini player", "Above the tab bar", "The player bar across the bottom", "None: Now playing is a screen; a one-line strip shows what plays while the person browses"),
    ("Z8 Tab bar", "Bottom", "A side list at the left", "A rail at the left"),
    ("Z9 Transport", "Under the cover", "In the bar, and in the Now playing page; adds a volume control", "On Now playing; the focus starts on Play"),
    ("Z10 Bottom sheet", "From the bottom", "A side panel or a popover; Esc closes it", "A panel from the right edge; Back closes it"),
    ("Z11 Dialog or snackbar", "Centre, bottom", "A dialog in the centre; a toast at the bottom left above the bar", "A dialog in the centre; a toast at the bottom"),
]))
b.append(holes.CLT_FRAMES)
b.append(h3("Every control of the two layouts"))
b.append(controls([
    K("Browser: the side list (Home, Search, Your Library)", "Z8", "Opens that page; the same three places as the phone's tab bar", "I", "The page", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: the profile, the bell, settings and Jam (top right of the page)", "Z3", "As on the phone", "I", "The same pages and menu as the phone", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: a tile or a row (click)", "Z4", "Opens the album, artist or playlist", "S", "The page, with a skeleton after 300 ms", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: the playing song in the bar (cover and title)", "Z7", "Opens Now playing", "I", "The page of CLT-3", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: shuffle and repeat in the bar", "Z9", "The same states as the phone; shuffle has three (REQ-REC-26)", "I", "The order of the queue", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: previous and next in the bar", "Z9", "Skips", "S", "The next song starts", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: play and pause in the bar", "Z9", "Plays or pauses", "I", "—", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: the scrubber with times", "Z9", "Seeks; the knob follows the finger or mouse at once", "S", "The song moves", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: queue (icon at the right of the bar)", "Z9", "Opens the queue as a panel beside the page", "L", "A side panel", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: volume (slider at the right of the bar)", "Z9", "Sets the volume of the page's audio", "I", "—", "REQ-CLT-02, 09", "MISSING"),
    K("Browser: the keyboard and the media keys (Space, left and right arrows, play, next, previous)", "Z4", "Space plays and pauses; the arrows move 10 seconds; the media keys do what they say", "I", "—", "REQ-CLT-02, 09", "MISSING"),
    K("Television: the rail (Home, Search, Your Library, Settings)", "Z8", "The focus moves with the arrows; OK opens", "I", "The page", "REQ-CLT-03, 09", "MISSING"),
    K("Television: a tile (the focus, then OK)", "Z4", "Opens the album, artist or playlist, or plays it", "S", "The page or the player", "REQ-CLT-03, 09", "MISSING"),
    K("Television: Back on the remote", "Z1", "Goes back one screen; on Home it asks nothing and leaves the app", "I", "The screen before", "REQ-CLT-03, 09", "MISSING"),
    K("Television: OK on Play and Pause", "Z9", "Plays or pauses", "I", "—", "REQ-CLT-03, 09", "MISSING"),
    K("Television: left and right on Now playing", "Z9", "Rewinds and fast-forwards by a step of 10 seconds", "S", "The song moves", "REQ-CLT-03, 09", "MISSING"),
    K("Television: down on Now playing (Up next)", "Z4", "Moves the focus to the next songs", "I", "The row of Up next", "REQ-CLT-03, 09", "MISSING"),
]))
b.append(h2("3. Spoken requests: the dialogue", "voice"))
b.append(p("Android's own voice request (REQ-CLT-05) is the only one that could be built soon; the others wait for decision A-6. This table says what each kind of request does and what the person sees, so that the handler has a specification. The assistant's own spoken confirmation is the assistant's, not Encore's; what Encore decides is what plays, and what it shows."))
b.append(holes.CLT_VOICE)
b.append(h2("4. Requirements", "requirements"))
b.append(P("REQ-CLT-01", "One contract for every client, and no step only Android can take", "MUST",
    "Every feature the server offers shall be reachable through the server's one API (<code>docs/17</code>) by a client that is not the Android app; a media element shall need no header (signed addresses); where a step today names Android (section 1), a card shall say what removes it; a feature built from now on shall list, in its card, what a browser, an iOS app and a television client need from the server.",
    "WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-13, F-07: the phone calls two outside services itself, the catalogue (<code>deezer_client.dart</code>) and lyrics (<code>lrclib_client.dart</code>), against ADR-R38. (read) ADR-R38 states the rule and lists the outside calls the phone still made on 23 Oct 2026; the signed stream address is built; the four Android-only steps of section 1 were found. <strong>Seen on 9 Dec 2026 (build 183, an emulator on a clean test server with the catalogue and YouTube switched off on the server):</strong> the search of the app still returned real-world songs and artists while the server logged no catalogue request, so the phone asks an outside service for search itself (docs/17 says nothing in the app calls the catalogue routes yet). The phone traffic was not captured, so the destination is not known.",
    "A script written from <code>docs/17</code> alone (no app code) signs in, lists the library, searches, plays a song through its signed address, edits a playlist, joins a Jam and presses play; section 1 is empty or every row has a card.",
    "Conformance script (tooling) + inspection of the route table, <code>TC-CLT-01</code>.",
    "The owner's fifth message asks for the server to be thought through for a browser, iOS and Android TV as well as Android (D-79). The rule is ADR-R38's; making it a checkable script and listing the Android-only steps are the advisor's.",
    reuse="ADR-R38; the signed addresses of <code>docs/17</code> section 1."))
b.append(P("REQ-CLT-02", "A browser client: the design", "COULD",
    "A browser client shall be a front end on the same contract: the screens whose class is X in the inventory, with no offline downloads (a browser streams), notifications by Web Push, and the Host's pages unchanged.",
    "MISSING", "(read) <code>docs/design/00-screen-inventory.md</code> draws class X for most screens; REQ-HST-10 parks the web player; no browser client exists. The Host's pages are web pages today.",
    "The class X drawings exist for every screen a browser shows (they do: see the atlas); a browser build is a later plan, not part of this baseline's schedule.",
    "Inspection of the drawings, <code>TC-CLT-02</code>.",
    "Written because the owner asked that a server feature also be thought through for a browser (D-79); that it is COULD and design-only is the advisor's.",
    reuse="The class X drawings in <code>docs/design/directions</code>."))
b.append(P("REQ-CLT-03", "An Android TV client: the design", "COULD",
    "A television client shall reach every control with a D-pad and show which one has focus, need no touchscreen, pause and resume on the centre press, rewind and fast-forward on left and right, keep the screen from going ambient while it plays, and sign in by a code shown on the screen and entered on a phone.",
    "MISSING", "(read) nothing exists; D-18 parks it. The sign-in by code needs a server route (REQ-ONB, REQ-ACC).",
    "A drawing of Home, Now playing and sign-in for a 10-foot screen with the focus drawn; the code route listed in <code>docs/17</code> as planned.",
    "Inspection of the drawings and the route list, <code>TC-CLT-03</code>.",
    "The owner asked for Android TV to be thought through (D-79). The list is Google's own quality list for TV apps (<a href=\"08-research.html#R-17\">R-17</a>), read from a search summary; which items apply to a music app is the advisor's reading."))
b.append(P("REQ-CLT-04", "An iOS client: the design and its prerequisites", "COULD",
    "An iOS client shall use the same contract; it needs a Mac and a paid Apple developer account (not bought, D-86: with a free account an installed build stops after 7 days, so iOS stays Later until somebody who has both joins), the local-network permission for discovery, background audio and the lock-screen controls, a share extension for links, a wake-up through Apple's push service (REQ-SRV-12, A-4), and the Siri media intent for a spoken request.",
    "MISSING", "(read) nothing exists; nobody on the project is known to have a Mac or an Apple account (D-59: the owner is not a coder).",
    "The prerequisites are listed; no task is created.",
    "Inspection, <code>TC-CLT-04</code>.",
    "The owner asked for iOS to be thought through (D-79). That it is written as a list of prerequisites and never a task is the advisor's, because nobody is known to hold the prerequisites.",
    reuse="The Siri media intent and its limits are in <a href=\"08-research.html#R-15\">R-15</a>."))
b.append(P("REQ-CLT-05", "\"Play x on Encore\" by voice on Android", "SHOULD",
    "A spoken request to the phone's assistant to play a song, album, artist or playlist by name shall start it in Encore, through Encore's own search on the server; a request with no name (\"play music on Encore\") shall resume what was playing; a name Encore cannot find shall be said in one sentence.",
    "WRONG", "(read 10 Dec 2026) <code>playFromSearch</code> (<code>app/lib/playback/encore_audio_handler.dart:475</code>) asks the media browser, which searches the phone's own copy of the library, not the server (<code>app/lib/playback/library_browser.dart:271</code>), ignores the request's extras (what kind of thing was named), and returns silently when nothing is found (<code>app/lib/playback/encore_audio_handler.dart:479</code>), so a missing name is never said. Whether Google Assistant reaches it was not tried.",
    "On a real phone with the assistant: \"play &lt;a song in the library&gt; on Encore\" plays it; \"play music on Encore\" resumes; a name that does not exist gets the sentence; the same on the emulator with the Android command that sends the same request.",
    "Demonstration on a real phone + a test of the handler with a search query, <code>TC-CLT-05</code>.",
    "The owner asked that voice requests be considered (D-79). Android documents this as the standard way for a media app (<a href=\"08-research.html#R-14\">R-14</a>); the three behaviours are that page's, the sentence is the advisor's.",
    reuse="<code>playFromSearch</code> already exists in the handler."))
b.append(P("REQ-CLT-06", "Alexa and Siri: only if wanted", "COULD",
    "Alexa shall be supported only after a decision (A-6): it needs a public HTTPS address that checks the request signature, account linking by OAuth with a certificate from an approved authority, and certification with test credentials; Siri needs the iOS app first (REQ-CLT-04).",
    "MISSING", "(read) nothing exists.",
    "No work is done before the decision; the costs are on this page.",
    "Inspection, <code>TC-CLT-06</code>.",
    "The owner floated \"alexa play x song or idk\" (D-79). The costs are Amazon's and Apple's own rules (<a href=\"08-research.html#R-16\">R-16</a>, <a href=\"08-research.html#R-15\">R-15</a>), read from search summaries; making it a decision is the advisor's."))
b.append(P("REQ-CLT-07", "Other music players can play the library (OpenSubsonic)", "COULD",
    "If decision A-5 is yes, a person shall be able to use an existing OpenSubsonic player against their Encore server for the library and playback, knowing that friends, Jams, likes sync and downloads of Encore do not exist there; the Host shall be able to switch it off.",
    "UNKNOWN", "(read) the gateway passes the music server's <code>/rest/</code> to the internet (<code>docs/04</code> section 9, <code>gateway.py</code>); whether an Encore device token or a music-server login is accepted there, and which OpenSubsonic extensions the music server offers, was not read.",
    "With the option on, a third-party player connects with a login, lists the library and plays a song; with it off the request is refused with a sentence.",
    "Walk with one open-source player on a test server, <code>TC-CLT-07</code>.",
    "OpenSubsonic is a documented, extensible contract that existing players speak (<a href=\"08-research.html#R-11\">R-11</a>); whether to support it officially is the advisor's question to the owner (A-5)."))
b.append(P("REQ-CLT-08", "A closed app or page is woken in the way its platform allows", "SHOULD",
    "A wake-up shall use what each platform gives for free and with no service run by the project (A-4, D-88): on Android the app's own periodic check (minutes late) and UnifiedPush for people who run a distributor (seconds); Web Push for a browser; Apple's service for iOS when there is one; nothing for a television; the content is never in the wake (REQ-SRV-12). No Firebase key is shipped inside a Host's server.",
    "MISSING", "(read) nothing exists.",
    "A device registers with a provider; the server wakes it with no content; the client fetches. Per provider, the same test as REQ-SRV-12.",
    "Test per provider, <code>TC-CLT-08</code>.",
    "Follows from REQ-SRV-12 and the owner's wish that an invitation reach a closed app (REQ-JAM-22); the provider list is the standard set of each platform."))
b.append(P("REQ-CLT-09", "How the phone's zones become a wide window and a television screen", "COULD",
    "A browser client and a television client shall keep every control of the phone and put each in the place of its zone given in the table of section 2: the tab bar becomes a side list or a rail, the mini player and the transport become one bar across a wide window, a bottom sheet becomes a side panel, and on a television every control is reachable with the arrows, OK and Back, the focus is drawn with an outline that does not rely on colour, there is no hover-only and no long-press control, Back always works, rewind and fast-forward are on left and right and the screen stays awake while a song plays; a wide window shall also have a volume control and the keys of the table; no control that exists on the phone shall be missing from a wide window because it is wide.",
    "MISSING", "(read) the inventory lists class X and T for most screens and draws some of them (the old drawings in <code>docs/design/directions</code>); the pictures of the app show only the phone; no client other than the phone exists.",
    "TC-CLT-09: for each screen drawn in CLT-1 to CLT-5 the controls of the phone's table are present, in the zone of section 2; on a television a script walks the focus with the arrows from the first control of Home to the last and finds none that cannot be reached and none without a visible focus; Back works on every screen.",
    "Inspection of the drawings; a focus-walk script when a television client exists, <code>TC-CLT-09</code>.",
    why="The owner asked that a server feature also be thought through for a browser and Android TV (D-79) and wants a one-to-one picture of everything (D-79); the mapping, the 10-second step and the keys are the advisor's, the rules for the television are Google's list as read (<a href=\"08-research.html#R-17\">R-17</a>).",
    reuse="REQ-NFR-19 (the zones); the class X and T drawings of the inventory; REQ-CLT-02, 03."))
b.append(P("REQ-CLT-10", "Spoken requests: what plays, what is shown, what is never done", "COULD",
    "A spoken request to the assistant of the phone shall do what the table of section 3 says: a request that names a song, an album, an artist or a playlist shall play the best match from the person's own server without a spoken follow-up question; a request with no name shall resume; a name that cannot be found shall change nothing and be said in one sentence on the phone; with no server only downloaded songs shall be offered, and the sentence says so; and a spoken request shall never change a setting, an invitation, a block, a download or the account.",
    "WRONG", "(read 10 Dec 2026) <code>playFromSearch</code> ignores the extras, so an album or a playlist named by voice is searched as plain words (<code>app/lib/playback/encore_audio_handler.dart:475</code>), and a name that is not found changes nothing and says nothing (<code>app/lib/playback/encore_audio_handler.dart:479</code>): the table's sentence is missing. Whether the assistant reaches it and reads a sentence aloud was not tried.",
    "TC-CLT-10: with the Android command that sends the same request as the assistant, each row of the table is tried on the rig: the song plays, the playlist plays in its order, a missing name plays nothing and shows the sentence, with the server stopped a downloaded song plays and a not downloaded one shows the offline sentence, and no setting changes.",
    "A handler test and a demonstration on a real phone, <code>TC-CLT-10</code>.",
    why="The owner floated \"alexa play x song\" (D-79); the table is what the handler must decide, written so that Android's request (R-14) and a later assistant use one behaviour. Nothing here is an Alexa or Siri design (REQ-CLT-06). The defaults (most recent list, Liked Songs shuffled, best match without asking) are the advisor's.",
    reuse="REQ-CLT-05; <code>playFromSearch</code>; the server's search (REQ-SRC)."))

b.append(h2("2b. Foldables, tablets and the car (D-87)", "large-and-car"))
b.append(O("REQ-CLT-11", "Foldables and tablets: the same app, laid out for the window it has", "SHOULD",
    "The Android app shall lay itself out by the width of its window, not by the kind of device, using Android's three width classes (<a href=\"08-research.html#R-77\">R-77</a>): <strong>compact</strong> (under 600 dp: the phone as today, upright), <strong>medium</strong> (600 to 839 dp: an unfolded foldable, a small tablet, a phone on its side: a navigation rail instead of the bottom bar, lists in two columns where a list is a grid, the full player with the cover and the controls side by side), <strong>expanded</strong> (840 dp and up: a tablet on its side, a desktop window: the rail, the page, and Now playing or the queue as a second pane). "
    "Folding, unfolding, turning or resizing the window shall never stop or restart the song, lose the place in a list, or close an open sheet without a reason; a half-folded phone on a table (tabletop) shall put the cover above the fold and the controls below it; nothing shall sit on the hinge. The rules of REQ-NFR-22 (text scale, every navigation mode, nothing under a system bar) hold at every width.",
    "PARTIAL", "(read 10 Dec 2026) a phone is kept upright and a screen whose shorter side is 600 dp or more turns freely (<code>app/lib/app/orientation_policy.dart:24</code>); the activity may be resized (<code>AndroidManifest.xml</code> line 46); no screen changes its layout by width: no rail, no second pane, no tabletop layout. Never tried on a foldable or a tablet.",
    "TC-CLT-11: on Android's resizable emulator (compact, medium, expanded, and the foldable profile folded, half-open and open) every screen of the inventory is opened at each width: the layout of the table above is used, no text is cut off and nothing sits under a bar or the hinge; while a song plays the window is folded, unfolded, turned and resized ten times: the sound never stops and the list keeps its place.",
    "A walk on the resizable emulator at every width and posture, <code>TC-CLT-11</code>; a real foldable when one is available.",
    "The owner, 10 Dec 2026 (D-87): \"how would the app behind on foldable phones ? tablets ?\". This amends D-18's parking of tablets for design (as D-79 did for other clients): the layouts are drawn now in the design set; building them is planned in its turn.",
    reuse="REQ-CLT-09 (the zones become a rail and panes); the X drawings of the inventory; the full player's layout."))
b.append(O("REQ-CLT-12", "Android Auto: the car draws the screens; Encore gives it a short, safe tree", "SHOULD",
    "In a car (Android Auto, and Android Automotive where the car runs Android) the car shall draw every screen itself from the tree of songs the app gives it; Encore shall design that tree: <strong>at most 4 tabs</strong> at the top (Home with the person's recent lists, Playlists, Library holding Albums, Artists and Liked Songs as groups, Downloaded) and <strong>no more than three levels</strong> below a tab (<a href=\"08-research.html#R-76\">R-76</a>); every item has its cover; a list longer than the car accepts ends with a <em>Shuffle all</em> item rather than being cut silently; voice search plays the best match at once (the table of REQ-CLT-10); while driving nothing asks the driver to read or type: no invitation, no sign-in, no import, no setting, and an error is one short sentence the car can show (\"Not available offline\"). "
    "With no server the car shall show the Downloaded tab first and say once that only downloaded songs play. Encore's own name and cover only; no drawing of the car's screens uses another company's look.",
    "PARTIAL", "(read 10 Dec 2026) a tree exists and is read from the phone's own database: six top-level items, Recently played, Playlists, Albums, Artists, Liked songs, Downloaded (<code>app/lib/playback/library_browser.dart:74</code> to 79), which is two more than the car's limit of four; search is offered (<code>app/lib/app/media_service.dart:22</code>); the lock-screen and car states are REQ-PLR-12. Never tried with the desktop head unit or a car.",
    "TC-CLT-12: on Google's desktop head unit (free, part of the Android tools) the tree shows 4 tabs, no path deeper than three levels, a cover on every item, a long list ending with Shuffle all; a spoken \"play Sunflower\" plays at once; with the server stopped the Downloaded tab comes first with its sentence; no screen asks for typing. M-22 measures how many items a list may hold before the car cuts it.",
    "A walk on the desktop head unit, <code>TC-CLT-12</code>; a real car when one is available.",
    "The owner, 10 Dec 2026 (D-87): \"android auto ?\". The tab and depth limits are Google's (R-76); the tabs chosen are the advisor's.",
    reuse="<code>library_browser.dart</code>, <code>media_service.dart</code>, REQ-PLR-12, REQ-CLT-10."))

b.append(h2("5. Decisions taken", "decisions"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-5", "Support other music players through an OpenSubsonic-compatible door? (REQ-CLT-07)",
     "(a) <strong>No, leave it unmentioned</strong>: nothing to maintain; the gateway may let some players through by accident. (b) <strong>Yes, as a documented extra</strong> with a Host switch: many existing players for iOS, TV and desktop work at once for the library and for playback, with no friends, Jams or sync; the cost is a second contract to keep compatible and to secure (REQ-NFR-32). <strong>Advisor's pick (yours to overrule):</strong> (b), written as COULD, after the first Android release; first find out what the gateway lets through today.",
     "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> (b): a documented extra, off by default, switched on by the Host, after the first Android release; it goes through Encore\u2019s own signed-in door, never through the music server\u2019s own page (P3-34)."],
    ["A-6", "Voice assistants beyond Android's (REQ-CLT-06)",
     "(a) <strong>No</strong>. (b) <strong>Alexa</strong>: a public HTTPS address, request-signature checks, account linking and certification for each language: weeks of work and a service to keep running. (c) <strong>Siri</strong>: only with an iOS app. <strong>Advisor's pick (yours to overrule):</strong> (a) until there is an iOS app or a request from friends; Android's voice request (REQ-CLT-05) is the cheap one and is wanted first.",
     "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> (a), no: Alexa needs a public, certified service the project would have to run (D-86, no central service); Siri needs an iOS app, which is Later. Android\u2019s own voice request (REQ-CLT-05) comes first."],
]))
b.append(h2("6. Test cases owed", "tests"))
b.append(tests([
    ("TC-CLT-01", "REQ-CLT-01", "A conformance script written from docs/17 (tooling, allowed under the freeze) + inspection of the route table"),
    ("TC-CLT-02 to 04", "REQ-CLT-02 to 04", "Inspection of the drawings and of the prerequisites list"),
    ("TC-CLT-05", "REQ-CLT-05", "Demonstration on a real phone with the assistant + a handler test with a search query"),
    ("TC-CLT-06, 07", "REQ-CLT-06, 07", "Inspection; a walk with one open-source player"),
    ("TC-CLT-08", "REQ-CLT-08", "Per provider, after decision A-4"),
    ("TC-CLT-09, 10", "REQ-CLT-09, 10", "Inspection of the drawings and, later, a focus walk on a television client; a handler test and a demonstration with the Android command"),
    ("TC-CLT-11", "REQ-CLT-11", "A walk on Android's resizable emulator at every width and fold posture, playing a song through every change"),
    ("TC-CLT-12", "REQ-CLT-12", "A walk on Google's desktop head unit: the tabs, the depth, the covers, voice, no server"),
]))
page("req-clt.html", "Other clients and voice (REQ-CLT)", "Other clients and voice",
     "Other clients and voice: a browser, iOS, Android TV, voice assistants, other players",
     "How the server's one contract serves clients that are not the Android app, and what a spoken request needs. Design for them, not building for them.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> This area has no built screens of its own; section 2 draws the browser and television layouts (design only, nothing is built) beside the inventory's classes of screen. \"Today\" means the code was read, not walked.",
     "".join(b))
print("clt written")
