"""td-clt.html: the technical design of other clients (REQ-CLT): one contract with the Android-only steps removed, the browser,
television and iOS designs, voice, other players (A-5), waking per platform (A-4), the zones on wide screens, foldables and tablets
by width class, and Android Auto's short tree. python td_clt.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
AT = "app/test/"
S = "server/encore_server/encore_server/"
LB = A + "playback/library_browser.dart"
MF = "app/android/app/src/main/AndroidManifest.xml"

faults = []
faults.append('<div class="td-fault" id="f-car">' + h3("F1 · The car gets six tabs, two more than it shows (" + rq("REQ-CLT-12") + ")") + p(
    "The root of the tree is six fixed items (" + cite(LB, 74, "BrowseNode(id: BrowseIds.recent, title: 'Recently played', browsable: true),", 79) + "); the car shows at most four as tabs (R-76). Search is offered to the car (" +
    cite(A + "app/media_service.dart", 22, "'android.media.browse.SEARCH_SUPPORTED': true,") + ") and a spoken request goes to " + cite(A + "playback/encore_audio_handler.dart", 475, "Future<void> playFromSearch(String query,") +
    ", which ignores the request’s extras (what kind of thing was named) and does nothing at all when nothing is found (" + cite(A + "playback/encore_audio_handler.dart", 479, "if (request == null || facade == null) return;") + "): no sentence.") + "</div>")
faults.append('<div class="td-fault" id="f-width">' + h3("F2 · No screen lays itself out by width (" + rq("REQ-CLT-11") + ")") + p(
    "A phone is kept upright and a screen whose shorter side is 600 dp or more turns freely (" + cite(A + "app/orientation_policy.dart", 24, "final phone = MediaQuery.sizeOf(context).shortestSide < 600;", 29) +
    "); the activity already survives a fold, a turn and a resize without being made again (" + cite(MF, 44, "android:configChanges=\"orientation|keyboardHidden|keyboard|screenSize|smallestScreenSize") + ", " + cite(MF, 46, 'android:resizeableActivity="true"') +
    "), but every screen draws the phone layout at any width: no rail, no second pane, nothing for a half-folded phone.") + "</div>")
faults.append('<div class="td-fault" id="f-android">' + h3("F3 · Four steps only Android can take (" + rq("REQ-CLT-01") + ")") + p(
    "The invitation and Jam pages offer only an Android intent (" + cite(S + "join_page.py", 145, 'intent = f"intent://{host}{path}#Intent;scheme={proto};package={APP_PACKAGE};end"') + ", " + cite(S + "jam_page.py", 38, "intent://") +
    "); where a friend gets a client is one Android address (" + cite(S + "config.py", 68, "Where a friend gets the Android app") + "); notices are fetched by Android’s periodic job only (" + cite(A + "app/background_sync.dart", 154, "class WorkmanagerSyncScheduler") +
    "); and the phone asks the catalogue and the lyrics site itself, which the walker saw with the Host’s catalogue switch off (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 71, "F-13") + ", " + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 42, "F-07") + "). Both move behind the server: the catalogue by the REC page’s F1, the lyrics by the PLR page’s F2; the architecture test’s list of allowed outside hosts then becomes empty (the NFR page’s F2).") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. Decided (A-4, D-88): no relay run by the project and no Firebase key in a Host’s server. Decided (A-5, D-88): other players get a documented door, off by default, after the first Android release, through Encore’s own signed-in door only. Decided (A-6, D-88): no voice assistant beyond Android’s for now. iOS stays Later (D-79, D-86).")]
s1.append(covered_table([
    ("REQ-CLT-01", cite(S + "join_page.py", 145, "intent://"), links(("f-android", "F3"), ("c-contract", "2.2"))),
    ("REQ-CLT-02", na("no browser client exists; the Host’s pages are web pages"), links(("c-other", "2.3"))),
    ("REQ-CLT-03", na("no television client exists (D-18 parks it)"), links(("c-other", "2.3"))),
    ("REQ-CLT-04", na("no iOS client exists; nobody holds a Mac and an Apple account"), links(("c-other", "2.3"))),
    ("REQ-CLT-05", cite(A + "playback/encore_audio_handler.dart", 475, "playFromSearch"), links(("c-voice", "2.4"), ("q-voice", "5.1"))),
    ("REQ-CLT-06", na("decided (A-6, D-88): no voice assistant beyond Android’s for now"), links(("c-voice", "2.4"))),
    ("REQ-CLT-07", cite(S + "gateway.py", 63, '_SUBSONIC = re.compile(r"/rest(?:/[A-Za-z0-9._~-]+)*")'), links(("c-players", "2.5"))),
    ("REQ-CLT-08", cite(A + "app/background_sync.dart", 154, "WorkmanagerSyncScheduler"), links(("c-wake", "2.6"))),
    ("REQ-CLT-09", na("no client other than the phone draws the zones"), links(("c-zones", "2.7"))),
    ("REQ-CLT-10", cite(A + "playback/encore_audio_handler.dart", 479, "if (request == null || facade == null) return;"), links(("f-car", "F1"), ("c-voice", "2.4"), ("q-voice", "5.1"))),
    ("REQ-CLT-11", cite(A + "app/orientation_policy.dart", 24, "shortestSide < 600"), links(("f-width", "F2"), ("c-width", "2.8"), ("m-width", "6.1"))),
    ("REQ-CLT-12", cite(LB, 74, "BrowseIds.recent"), links(("f-car", "F1"), ("c-car", "2.9"))),
]))

s2 = [fig("dg-clt-components", "Diagram CL-1 · Every client, one contract", comp("tdcl1", "Every client, one contract", [
    ("Clients", 10, 330, [("and", "Android app", "phone, foldable, tablet", "b b-warn"), ("car", "Android Auto", "the car draws the tree", "b b-warn"),
                          ("web", "browser (design)", "class X", "b b-dash"), ("tv", "television (design)", "class T, D-pad", "b b-dash")]),
    ("The Encore server", 380, 330, [("api", "one API (docs/17)", "signed addresses", "b b-acc"), ("wake", "wake registry (proposed)", "periodic, UnifiedPush, Web Push", "b b-dash"),
                                     ("sub", "OpenSubsonic door (proposed)", "off by default (A-5)", "b b-dash")]),
    ("Other players", 750, 180, [("op", "OpenSubsonic players", "library and playback only", "b")]),
], [("and", "api"), ("web", "wake", {"dashed": True}), ("op", "sub", {"dashed": True})], foot="the car reaches the server only through the Android app · dashed: proposed · orange: what changes"),
    "A new client is a new front end on the same contract; nothing on the server names Android.")]
s2.append(anchor("c-contract", "2.2 One contract (" + rq("REQ-CLT-01") + ")"))
s2.append(ul([
    "A script " + prop("tools/contract_walk.py") + ", written from docs/17 alone, signs in, lists the library, searches, plays through a signed address (" + cite(S + "auth.py", 382, "STREAM_URL_TTL_S = 6 * 3600") + ", no header needed), edits a playlist, joins a Jam and presses play. It runs in CI against the test server; a step it cannot take is a failing test.",
    "The four steps of F3 go: the invitation and Jam pages choose what to offer by the visitor’s system (open the Android app, open a browser player when there is one, how to get a client); " + prop("ENCORE_CLIENTS") + " lists where each client is got; wake-ups are registered per provider (2.6); the clock rule is written once (the JAM and GRP pages).",
    "A card from now on lists what a browser, an iOS app and a television need from the server.",
]))
s2.append(anchor("c-other", "2.3 A browser, a television, an iPhone: designs only (" + rq("REQ-CLT-02") + ", 03, 04)"))
s2.append(tbl(["Client", "What it is", "What the server needs", "When"], [
    ("Browser", "the class X screens; streams only (no offline downloads); Web Push; the Host’s pages unchanged", "CORS for the client’s own origin only; signed addresses (built)", "a later plan"),
    ("Television", "the class T screens; D-pad focus with an outline; centre press pauses; left and right step 10 s; the screen stays awake while playing", prop("POST session/device-code") + " and " + prop("POST session/device-code/approve") + ": a code on the screen, approved on the phone", "parked (D-18)"),
    ("iOS", "a Mac and a paid Apple account are prerequisites (not bought, D-86; a free account’s build stops after 7 days); local-network permission, background audio, lock screen, a share extension, Apple’s wake service, the Siri media intent", "the same API; an Apple push key only if somebody provides it", "Later; no task is created"),
]))
s2.append(anchor("c-voice", "2.4 Spoken requests on Android (" + rq("REQ-CLT-05") + ", 06, 10)"))
s2.append(tbl(["Request", "What happens"], [
    ("names a song, album, artist or playlist", "the extras’ focus (song, album, artist, playlist) picks the kind; the phone’s copy is searched first, then the server’s search when it is reachable; the best match plays with no question back"),
    ("names nothing (“play music on Encore”)", "resume what was playing; if nothing was, the most recent list; if none, Liked Songs shuffled"),
    ("a name that is not found", "nothing changes; the playback state carries the one sentence “Encore cannot find Sunflower.”, which the car and the assistant show"),
    ("no server", "only downloaded songs; the sentence says “Only downloaded songs play without your server.”"),
    ("anything else", "never changes a setting, an invitation, a block, a download or the account"),
]))
s2.append(p("Alexa and Siri: decided (A-6, D-88), not now; the costs stay written on the card (a public HTTPS address, OAuth account linking, certification; Siri needs the iOS app)."))
s2.append(anchor("c-players", "2.5 Other music players (" + rq("REQ-CLT-07") + ")"))
s2.append(p("Decided (A-5, D-88). Today the gateway passes the music server’s Subsonic paths (" + cite(S + "gateway.py", 63, "_SUBSONIC") + ") with the music server’s own logins. After the first Android release, a Host switch " + prop("ENCORE_OTHER_PLAYERS") + " (off by default) opens " + prop("/encore/subsonic/") + ": Encore checks an app password the person makes on their Account page (per player, revocable), then forwards to the music server as that person’s music-server account. Off, the door answers 403 “Other players are switched off on this server.”. The Account page says what such a player cannot do: friends, Jams, likes sync, downloads."))
s2.append(anchor("c-wake", "2.6 Waking a closed client (" + rq("REQ-CLT-08") + ")"))
s2.append(tbl(["Client", "Way", "How soon"], [
    ("Android", "the periodic check (" + cite(A + "app/background_sync.dart", 154, "WorkmanagerSyncScheduler") + "), and UnifiedPush when the person runs a distributor (the SRV page’s design)", "minutes late (WorkManager’s 15 min at best, Doze may defer it); seconds with UnifiedPush"),
    ("Browser", "Web Push with keys each server makes for itself (VAPID); no project service", "seconds"),
    ("iOS", "Apple’s service, only when an iOS app exists", "—"),
    ("Television", "none; it checks when opened", "—"),
]))
s2.append(p("Every wake carries no content (REQ-SRV-12); the client fetches. No Firebase key is shipped inside a Host’s server. A registration stores the provider’s endpoint for that device and nothing about its network address (P3-34)."))
s2.append(anchor("c-zones", "2.7 The zones on a wide window and a television (" + rq("REQ-CLT-09") + ")"))
s2.append(p("The tab bar becomes a rail; the mini player and the transport become one bar across the window; a bottom sheet becomes a side panel; a wide window adds a volume control and keys (Space play/pause, arrows ±10 s, / search). On a television every control is reachable with the arrows, OK and Back; the focus is an outline, not a colour; there is no hover-only and no long-press control. No control that exists on the phone is missing from a wide window. The same mapping drives the Android layouts of 2.8."))
s2.append(anchor("c-width", "2.8 Foldables and tablets by width (" + rq("REQ-CLT-11") + ")"))
s2.append(tbl(["Width class", "Layout"], [
    ("compact, under 600 dp", "the phone as today (kept upright on phones by " + cite(A + "app/orientation_policy.dart", 24, "shortestSide < 600") + ")"),
    ("medium, 600–839 dp", "a navigation rail; grids in two columns; the full player with the cover and the controls side by side"),
    ("expanded, 840 dp and up", "the rail, the page, and Now playing or the queue as a second pane"),
]))
s2.append(ul([
    "One " + prop(A + "app/window_class.dart") + " reads <code>MediaQuery.sizeOf(context).width</code> and every screen asks it; the shell swaps the bottom bar for a rail and adds the second pane.",
    "<b>Tabletop:</b> when <code>MediaQuery.displayFeaturesOf</code> reports a fold that is half open across the window, Now playing puts the cover above the fold and the controls below; nothing is drawn across the fold’s bounds.",
    "<b>Nothing restarts:</b> the activity is not made again on a fold or resize (F2’s manifest lines); playback lives in the audio service; each list keeps its place with a page-storage key; an open sheet stays open. A test folds, turns and resizes ten times while a song plays.",
    "The rules of REQ-NFR-22 hold at every width.",
]))
s2.append(anchor("c-car", "2.9 Android Auto: a short, safe tree (" + rq("REQ-CLT-12") + ")"))
s2.append(tbl(["Tab", "Level 1", "Level 2", "Level 3"], [
    ("Home", "the person’s recent lists (playable)", "songs", "—"),
    ("Playlists", "playlists", "songs", "—"),
    ("Library", "Albums · Artists · Liked Songs (groups)", "an album / an artist", "songs (an artist’s grouped by album)"),
    ("Downloaded", "downloaded songs and lists", "songs", "—"),
]))
s2.append(ul([
    "<code>kBrowseRoot</code> becomes these four; Recently played moves into Home; every item carries a cover (the VIS page’s tile when there is none, rendered as a picture).",
    "A list longer than the car accepts ends with one <b>Shuffle all</b> item; the number is measured (M-22) and read from the car’s root hints where it gives one.",
    "With no server the root puts Downloaded first and the playback state says once “Only downloaded songs play without your server.”",
    "Nothing asks the driver to read or type: no invitation, sign-in, import or setting is reachable from the tree; an error is one short sentence (“Not available offline”). Encore’s own name and covers only.",
]))

s3 = [tbl(["Store", "What", "Change"], [
    ("encore.db", prop("wake_registration") + ": device, provider, endpoint, created", "NEW; no network address (P3-34)"),
    ("encore.db", prop("app_password") + ": person, label, hash, created, last_used day", "NEW (A-5)"),
    ("host settings", prop("ENCORE_OTHER_PLAYERS") + ", " + prop("ENCORE_CLIENTS"), "two settings"),
]), p("Rollback: drop the two tables. An older app keeps its six-item car tree and its phone layout.")]
s4 = [tbl(["Route", "What", "Refusals"], [
    (prop("POST devices/wake") + " · " + prop("DELETE devices/wake"), "register or remove a wake endpoint", "400 “That wake provider is not known.”"),
    (prop("POST me/app-passwords") + " · " + prop("DELETE me/app-passwords/{id}"), "make or revoke a player password (shown once)", "403 “Other players are switched off on this server.”"),
    (prop("/encore/subsonic/…"), "the OpenSubsonic door", "401 “That password is not known or was revoked.”"),
    (prop("POST session/device-code"), "a television’s sign-in code (design)", "—"),
]), h3("Outside calls"), p("By the server only: a UnifiedPush distributor or a browser’s push service, each with no content.")]
q_voice = seq2("tdcl2", "“Play Sunflower on Encore”", ["Assistant", "Audio handler", "Phone's copy", "Encore server"], [
    ("m", 0, 1, "playFromSearch(\"Sunflower\", focus: song)"),
    ("m", 1, 2, "search the copy"),
    ("alt", "not in the copy, server reachable"),
    ("m", 1, 3, "search"),
    ("end",),
    ("alt", "nothing found"),
    ("m", 1, 0, "state error: Encore cannot find Sunflower.", True),
    ("else", "found"),
    ("self", 1, "play the best match, no question"),
    ("end",),
])
s5 = [anchor("q-voice", "5.1 A spoken request"), fig("dg-clt-voice", "Diagram CL-2 · A spoken request", q_voice, "The best match plays at once; a miss is a sentence, never silence.")]
m_width = sm("tdcl3", "The window's width class", 940, 180, {
    "c": (40, 60, 170, 50, "compact", "bottom bar", "b"),
    "m": (380, 60, 170, 50, "medium", "rail; side by side", "b b-info"),
    "e": (720, 60, 170, 50, "expanded", "rail + second pane", "b b-acc"),
}, [
    ("c", "r", "m", "l", "unfold, turn, resize", {"at": (295, 54)}),
    ("m", "r", "e", "l", "wider", {"at": (635, 54)}),
    ("e", "b", "c", "b", "fold: the song plays on", {"via": [(805, 150), (125, 150)], "at": (465, 144), "dashed": True}),
])
s6 = [anchor("m-width", "6.1 Width classes"), fig("dg-clt-sm-width", "Diagram CL-3 · The window's width class", m_width, "The layout follows the width; nothing restarts on a change.")]
s7 = [tbl(["Question", "Answer"], [("Wake-ups", "No content; no project service; no Firebase key in a Host’s server (A-4)."), ("Other players", "Off by default; per-player passwords, revocable; Encore’s door only (A-5)."),
                                   ("The car", "Nothing typed or read while driving."), ("Privacy (P3-34)", "A wake registration stores the provider’s endpoint only, never an address.")])]
s8 = [tbl(["Operation", "Budget", "Class"], [("A spoken request to sound", "≤ 2 s from the copy", "L"), ("A fold or resize", "no audible gap", "I")])]
s9 = [p("This area is where the browser client is designed (2.3, 2.7); its server needs are CORS for its own origin, Web Push, and nothing else new.")]
s10 = [tbl(["Test", "Proves", "File"], [
    ("TC-CLT-01", rq("REQ-CLT-01"), prop("tools/contract_walk.py")),
    ("TC-CLT-05", rq("REQ-CLT-05") + ", 10", cite(AT + "playback/audio_handler_test.dart")),
    ("TC-CLT-11", rq("REQ-CLT-11"), cite(AT + "app/orientation_policy_test.dart") + " and the resizable emulator walk"),
    ("TC-CLT-12", rq("REQ-CLT-12"), cite(AT + "playback/library_browser_test.dart") + " and the desktop head unit (M-22)"),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The car’s four tabs, Shuffle all, voice sentences", "the previous app"), ("2", "Width classes, rail, second pane, tabletop", "compact everywhere"),
                                   ("3", "Contract walk; the join and Jam pages by system", "—"), ("4", "Other players door (after the first release)", "the switch off")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Cars cut long lists at different sizes.", "M-22 on the desktop head unit; Shuffle all at the measured size."),
                                                 ("R2", "The assistant passes no focus for a playlist.", "TC-CLT-05 with the Android command that sends the same request.")])]
disagreements = [disagreement_row("area CLT §1 (row 3)", "a registration per provider “(Firebase or the project's relay, …)”", "no registration exists", "A-4 (D-88): no relay run by the project and no Firebase key in a Host’s server", "the baseline (A-4)")]
decided = ["<b>The car’s root becomes four tabs</b>; Recently played moves into Home.", "<b>A spoken miss is a sentence in the playback state</b>, never silence.",
           "<b>Layout by width class with one helper</b>; phones stay upright as today.", "<b>Other players use per-player app passwords</b> through Encore’s own door (A-5)."]
plain = ("<p>This page is about every client that is not the phone as it is today: tablets and foldables, Android Auto, voice requests, a later browser and television, and other music players. "
         "Tablets get a side rail and a second pane, and folding never stops the song. The car gets four tabs and nothing to type. A voice request plays the best match or says why it cannot.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["f-android", "c-contract"], "02": ["c-other"], "03": ["c-other"], "04": ["c-other"], "05": ["c-voice", "q-voice"], "06": ["c-voice"], "07": ["c-players"], "08": ["c-wake"],
     "09": ["c-zones"], "10": ["f-car", "c-voice", "q-voice"], "11": ["f-width", "c-width", "m-width"], "12": ["f-car", "c-car"]}
entries = {"REQ-CLT-" + k: v for k, v in E.items()}
rc = write_td_page(area="CLT", fname="td-clt.html", title="other clients", lead="One contract, the car’s four tabs, voice, width classes for foldables and tablets, waking per platform and other players.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagreements, touched_exists=[])
sys.exit(rc)
