"""td-set.html: the technical design of Settings (REQ-SET): playback and Data saver, notification categories, privacy, language and
accessibility later, What's new and Help. python td_set.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
SC = A + "features/settings/settings_controller.dart"

faults = []
faults.append('<div class="td-fault" id="f-cats">' + h3("F1 · Three alert switches where the rule allows two categories (" + rq("REQ-SET-06") + ", WRONG)") + p(
    "Settings holds three phone notification switches: music on the server, releases, imports (" + cite(SC, 108, "final bool alertsOnServer;") + ", " + cite(SC, 111, "final bool alertsReleases;") + ", " + cite(SC, 114, "final bool alertsImports;") +
    "); ADR-R44 and D-48 d allow two opt-in categories, and neither is the Jam invitation the owner asked for. The permission is asked at a start when any switch is on (" + cite(A + "app/app.dart", 120, "askForNotificationsOnce(") + ").") + "</div>")

faults.append('<div class="td-fault" id="f-name">' + h3("F2 · Your server shows “My music server” instead of its name (" + rq("REQ-SET-02") + ")") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 86, "F-16") + "): after a fresh sign-in on Android 10 the Settings card named the server “My music server”. Sign-in writes that placeholder (" + cite(A + "core/server_name.dart", 5, "const defaultServerName = 'My music server';") + "); the real name arrives later only if a signed-in call succeeds. <b>Design:</b> the ONB page’s F4: the name comes from <code>GET info</code> at sign-in, and the card says “Checking…” rather than a made-up name until it is known.") + "</div>")
s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-SET-02", cite(A + "core/server_name.dart", 5, "const defaultServerName = 'My music server';"), links(("f-name", "F2"))),
    ("REQ-SET-03", cite(A + "app/providers.dart", 187, "bool dataSaverInForce("), links(("c-play", "2.2"))),
    ("REQ-SET-04", cite(A + "features/settings/settings_screens.dart", 491, "title: const Text('Rebuild library'),"), links(("c-lib", "2.7"))),
    ("REQ-SET-06", cite(SC, 114, "alertsImports"), links(("f-cats", "F1"), ("c-cats", "2.3"), ("m-cat", "6.1"), ("d-set", "3"))),
    ("REQ-SET-07", cite(SC, 105, "final bool privateListening;"), links(("c-privacy", "2.4"))),
    ("REQ-SET-09", na("later, when the owner asks (P6)"), links(("c-later", "2.5"))),
    ("REQ-SET-11", na("no What's new card, no Help page"), links(("c-help", "2.6"), ("q-new", "5.1"))),
]))

s2 = [fig("dg-set-components", "Diagram SE-1 · Settings", comp("tdse1", "Settings", [
    ("The phone", 10, 450, [("ctrl", "settings_controller.dart", "one settings object", "b b-acc"), ("saver", "dataSaverInForce", "Wi-Fi: nothing limited", "b b-acc"),
                            ("alerts", "alert switches", "three today; two categories", "b b-warn"), ("help", "What's new + Help (proposed)", "bundled with the build", "b b-dash")]),
    ("The Encore server", 500, 430, [("vis", "visibility (SOC page)", "the privacy rows", "b b-dash"), ("news", "notifications", "the categories' sources", "b b-acc")]),
], [("alerts", "news"), ("ctrl", "vis", {"dashed": True})], foot="dashed: proposed · orange: what changes"),
    "Settings are one object on the phone; the privacy rows are kept on the server because other people’s views depend on them.")]
s2.append(anchor("c-play", "2.2 Playback and Data saver (" + rq("REQ-SET-03") + ")"))
s2.append(p("Data saver is already a cap, decided in one place (" + cite(A + "app/providers.dart", 187, "dataSaverInForce(") + "): on Wi-Fi nothing is limited; on mobile data it holds streaming quality (" + cite(A + "app/playback_providers.dart", 105, "smallOnly:") + "), new downloads (" +
            cite(A + "data/downloads/download_manager.dart", 61, "cappedForDataSaver()") + ") and how far ahead songs are prepared (" + cite(A + "app/playback_providers.dart", 53, "dataSaverInForce ? 1 : 2") + "). Pictures join it: covers at the small size on mobile data. "
            "Crossfade is the player page’s (" + rq("REQ-PLR-16") + "); its row is added here when it is built. <b>Walked on build 183 (" + cite("docs/requirements/gen/rig/verdicts-2026-12-10.json") + "): autoplay, mono audio and offline mode are not on the page either</b> (it holds “Gapless playback is always on”, quality per network, Data saver, equalizer, levelling and quiet places: " + cite(A + "features/settings/playback_settings_screen.dart", 26, "'Gapless playback is always on. Quality is applied by your server, '") + "). <b>Design:</b> three more rows on that same page, one switch each in the settings object (" + cite(SC, 196, "class SettingsController extends Notifier<AppSettings>") + "): <i>Autoplay</i> (when the queue ends, play on with similar songs), <i>Mono audio</i> (both ears hear the same mix, set on the player itself, not by a conversion on the server) and <i>Offline mode</i> (the app uses only what is on the phone and makes no calls to the server). Each row says in one sentence what it does and what stays the same when it is off; each is read when a song starts, so a change applies to the next one."))
s2.append(anchor("c-cats", "2.3 Two categories, off by default (" + rq("REQ-SET-06") + ")"))
s2.append(tbl(["Category (" + prop("NotifyCategory") + ")", "Sentence", "Replaces"], [
    ("New music from artists you follow", "“A phone notification when an artist you follow releases something.”", "<code>alertsOnServer</code> and <code>alertsReleases</code> (" + rq("REQ-BRW-11") + ")"),
    ("Jam invitations", "“A phone notification when a friend invites you to a Jam.”", "new (" + rq("REQ-JAM-23") + ")"),
]))
s2.append(p("The import switch goes: an import’s end is the download card’s (the DLD page). Both start off; Android’s permission is asked at the moment one is switched on, never at a start. The owner-only “Your server needs you” (" + rq("REQ-ACC-15") + ") is not a category for everybody: it is shown to owners only. "
            "Existing switches migrate: if either of the two music switches was on, the first category starts on (the person had chosen it)."))
s2.append(anchor("c-privacy", "2.4 Privacy and social (" + rq("REQ-SET-07") + ")"))
s2.append(p("One page: Private listening (exists), the four visibility rows of " + rq("REQ-SOC-06") + " (each Only me, Friends, Everyone on this server), taste match (" + rq("REQ-SOC-15") + "), friends on other servers (" + rq("REQ-SOC-12") + "), and Blocked people. The visibility rows are read and written on the server (" + prop("PUT me/visibility") + "), shown from the last answer when offline, greyed with “Changes need your server.”"))
s2.append(anchor("c-later", "2.5 Language and accessibility, later (" + rq("REQ-SET-09") + ")"))
s2.append(p("What keeps them cheap later: every sentence is already in one words file per area, which becomes the translation table (Flutter’s ARB files); layouts follow the system text size and the right-to-left direction (" + rq("REQ-NFR-23") + "). Nothing is built until the owner asks; the pages are drawn first."))
s2.append(anchor("c-help", "2.6 What’s new and Help (" + rq("REQ-SET-11") + ")"))
s2.append(ul([
    "<b>What’s new:</b> the release step (the REL page) writes three lines into " + prop("app/assets/whats_new.json") + " inside the build; at the first start of a new version the app shows one card with them, and stores " + prop("lastSeenVersion") + " so it shows once. No network.",
    "<b>Help:</b> five short answers (how songs reach you, away from home, downloads, Jams, privacy) bundled in the app, each linking to its guide on GitHub (D-56); the owner reviews the words.",
    "<b>Report a problem:</b> opens a prefilled GitHub issue page with the version and the request ids of the last failures (" + rq("REQ-SRV-14") + "), never a password, address or title; the person sees the text before sending.",
]))

s2.append(anchor("c-lib", "2.7 “Play adds a song to my library” (" + rq("REQ-SET-04") + ")"))
s2.append(p("Walked on build 183 (" + cite("docs/requirements/gen/rig/verdicts-2026-12-10.json") + "): the Library &amp; sync page has Songs, Last sync, Sync while closed, Sync now and Rebuild library (" + cite(A + "features/settings/settings_screens.dart", 491, "title: const Text('Rebuild library'),") + "), and no such setting; the words are nowhere in the app. <b>Design:</b> one more switch on that page, " + prop("playAddsToLibrary") + " in the settings object (" + cite(SC, 196, "class SettingsController extends Notifier<AppSettings>") + "), its sentence “Playing a song adds it to your library.” and its off state saying what stays the same. It is read at the moment a play starts, so a change applies to the next play. Its default is written into the requirement (REQ-SET-04) before it is built; until then nothing reads it."))
s3 = [anchor("d-set", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("phone settings", "<code>alertsOnServer</code>, <code>alertsReleases</code>, <code>alertsImports</code>", "→ " + prop("notifyNewMusic") + ", " + prop("notifyJam") + " (migrated once)"),
    ("phone settings", prop("lastSeenVersion"), "new"),
    ("encore.db", "visibility (SOC page)", "—"),
]), p("Nothing here stores an address of a phone or a visitor (P3-34).")]
s4 = [tbl(["Interface", "What"], [("<code>PUT me/visibility</code> (SOC page)", "the privacy rows"), ("GitHub’s new-issue page", "opened in the browser with the text the person saw")]), h3("Outside calls"), p("None from the app except opening GitHub pages the person chose.")]

q_new = seq2("tdse2", "The first start after an update", ["Person", "App", "whats_new.json"], [
    ("m", 0, 1, "opens Encore"),
    ("self", 1, "version > lastSeenVersion?"),
    ("m", 1, 2, "read three lines"),
    ("m", 1, 0, "What's new card (once)", True),
    ("self", 1, "lastSeenVersion = version"),
])
s5 = [anchor("q-new", "5.1 What’s new"), fig("dg-set-new", "Diagram SE-2 · The first start after an update", q_new, "The lines ship inside the build and are shown once per version, with no network.")]
m_cat = sm("tdse3", "A notification category", 940, 170, {
    "off": (60, 60, 160, 50, "off (default)", "", "b"),
    "ask": (380, 60, 190, 50, "asking Android", "the permission", "b b-info"),
    "on": (720, 60, 160, 50, "on", "", "b b-acc"),
}, [
    ("off", "r", "ask", "l", "switched on", {"at": (300, 54)}),
    ("ask", "r", "on", "l", "allowed", {"at": (645, 54)}),
    ("ask", "b", "off", "b", "refused: the switch goes back, one sentence", {"via": [(475, 150), (140, 150)], "at": (307, 144), "dashed": True}),
])
s6 = [anchor("m-cat", "6.1 A category"), fig("dg-set-sm-cat", "Diagram SE-3 · A notification category", m_cat, "Android is asked only when a person switches a category on.")]
s7 = [tbl(["Question", "Answer"], [("Privacy rows", "Kept on the server, read by the one visibility function."), ("Report a problem", "Shows its text first; carries no password, address or title."),
                                     ("Privacy (P3-34)", "No phone, visitor or public address is stored or sent.")])]
s8 = [tbl(["Operation", "Budget"], [("Settings opens", "L (" + rq("REQ-NFR-03") + ")"), ("What’s new", "with the first frame, no network")])]
s9 = [ul(["A browser shows the same rows that make sense there (privacy, help); notification categories are a phone’s."])]
s10 = [anchor("t-set", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-SET-03", rq("REQ-SET-03"), "Wi-Fi: nothing limited; mobile: the four caps", cite("app/test/app/data_saver_test.dart")),
    ("TC-SET-04", rq("REQ-SET-04"), "the switch on: a play adds the song; off: it does not; the page shows the sentence", prop("app/test/features/play_adds_to_library_test.dart")),
    ("TC-SET-06", rq("REQ-SET-06"), "two categories; migration; permission at the switch", prop("app/test/features/notify_categories_test.dart")),
    ("TC-SET-11", rq("REQ-SET-11"), "the card once per version", prop("app/test/features/whats_new_test.dart")),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "Two categories with their migration", "the previous build"), ("2", "Privacy page (with SOC)", "the previous build"), ("3", "What’s new, Help, Report a problem", "the previous build")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Merging two music switches surprises a person who had only one on.", "The migration keeps the category on if either was on; the row’s sentence says what it does.")])]
disagree = []
decided = ["<b>The two categories are new music from followed artists and Jam invitations</b>; the import switch goes.", "<b>What’s new ships inside the build</b>, shown once per version.",
           "<b>Report a problem opens a GitHub issue page</b> with a text the person sees first."]
plain = ("<p>This page is about Settings. Data saver already only limits things on mobile data; pictures join it. The app has three notification switches where the rule allows two: they become “new music from artists you follow” and “Jam invitations”, off by default. "
         "Privacy gets one page with who can see what. After an update a short “What’s new” card shows once, and Help answers five common questions.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-SET-02": ["f-name"], "REQ-SET-03": ["c-play"], "REQ-SET-04": ["c-lib"], "REQ-SET-06": ["f-cats", "c-cats", "m-cat", "d-set"], "REQ-SET-07": ["c-privacy"], "REQ-SET-09": ["c-later"], "REQ-SET-11": ["c-help", "q-new"]}
rc = write_td_page(area="SET", fname="td-set.html", title="Settings", lead="Data saver as a cap, two notification categories, one privacy page, and What’s new with Help.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree, touched_exists=["REQ-SET-02"])
sys.exit(rc)
