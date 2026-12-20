"""td-nfr.html: the technical design of the qualities every area shares (REQ-NFR): how each is measured and enforced, the
measurements of 10 Dec 2026 against the budgets, resilience, the two rules every control follows, versions, text scale and the
phone's bars, accessibility, size, security and privacy, and keeping Later possible. python td_nfr.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
AT = "app/test/"
S = "server/encore_server/encore_server/"
G = "app/android/app/build.gradle.kts"
M = "docs/requirements/gen/rig/measurements/2026-12-10-a10-build183.txt"
F = "docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt"

faults = []
faults.append('<div class="td-fault" id="f-minsdk">' + h3("F1 · The oldest Android is Flutter’s default, never a decision (" + rq("REQ-NFR-21") + ")") + p(
    "The lowest version is " + cite(G, 32, "minSdk = flutter.minSdkVersion") + " (24, Android 7.0, on build 183) while the oldest Android ever run is 10. <b>Design:</b> " + prop("minSdk = 29") + " written as a number with a comment naming the decision (profile A, Android 10), so an install on an older phone is refused by Android with its own sentence instead of running untested.") + "</div>")
faults.append('<div class="td-fault" id="f-outside">' + h3("F2 · The phone calls two outside services itself (" + rq("REQ-NFR-31") + ")") + p(
    "The architecture test already counts them as known violations (" + cite(AT + "architecture_test.dart", 119, "'lib/data/api/lrclib_client.dart': 1,", 120) + "); the walker saw both on build 183 (" + cite(F, 42, "F-07") + ", " + cite(F, 71, "F-13") +
    "). The fixes are the PLR page’s lyrics route and the REC page’s catalogue client; when both land the baseline of the ratchet becomes empty and any new outside host fails the test.") + "</div>")
faults.append('<div class="td-fault" id="f-rid">' + h3("F3 · The server reads a request id the phone never sends (" + rq("REQ-NFR-42") + ")") + p(
    "The server takes <code>X-Request-Id</code> and puts it into every log line (" + cite(S + "request_id.py", 24, 'HEADER = "x-request-id"') + ", " + cite(S + "api.py", 464, "error.body(request_id_of(request))") +
    "); no file under <code>app/lib</code> sets it. <b>Design:</b> one Dio interceptor " + prop(A + "data/api/request_id_interceptor.dart") + " adds a ULID per call and keeps the last 50 with their outcome in memory, so Report a problem (the SET page) can attach them.") + "</div>")
faults.append('<div class="td-fault" id="f-401">' + h3("F4 · A signed-out phone keeps knocking and locks out its whole home address (" + rq("REQ-NFR-17") + ")") + p(
    "The walker signed a device out at the server: the app never said “Sign in again”, kept sending the old music-server login, and the server counted each as a guess until it refused every call from that address (" + cite(F, 15, "F-02") +
    "); the server’s rule is right for a guesser (" + cite(S + "auth.py", 210, "The gateway saw the music server REFUSE a login that was known") + "). <b>Fix at the source, the phone:</b> the first 401 that says the device is not signed in stops every call from that account, clears its tokens and shows S-04; a test sends a 401 and asserts no further call.") + "</div>")
faults.append('<div class="td-fault" id="f-bars">' + h3("F5 · The space of the phone’s bars is handled screen by screen (" + rq("REQ-NFR-26") + ")") + p(
    "The navigation bar is transparent with Android’s contrast turned off (" + cite(A + "app/app.dart", 223, "systemNavigationBarContrastEnforced: false,") + "), and the bars’ space is read in 23 separate files. Not reproduced by the walker on Android 10 and 16; the owner saw it (D-83). <b>Design:</b> one " + prop(A + "design/insets.dart") + " that every screen, sheet and dialog uses, and an architecture rule that no other file reads the bars’ padding.") + "</div>")
faults.append('<div class="td-fault" id="f-size">' + h3("F6 · One app file carries three processor types (" + rq("REQ-NFR-25") + ")") + p(
    "The build keeps three (" + cite(G, 38, 'abiFilters += listOf("arm64-v8a", "x86_64", "armeabi-v7a")') + "): 75 MB, of which a phone runs one. <b>Design:</b> the release publishes one file per type (arm64 about 27 MB) and the download page picks by the visitor’s phone; the universal file stays for whoever cannot tell.") + "</div>")

faults.append('<div class="td-fault" id="f-log">' + h3("F7 · The log keeps callers\u2019 addresses (" + rq("REQ-NFR-30") + ", PARTIAL)") + p(
    "The database keeps none (the walker read every table of the rig\u2019s database, read-only), but two writers put an address in the log: " + cite(S + "routes/common.py", 214, "counted against address %s") + " and " + cite(S + "routes/common.py", 370, "counted against address %s") +
    ", and uvicorn\u2019s own line for each accepted live-channel connection (the server is started with " + cite(S + "__main__.py", 84, "access_log=False") + ", which silences request lines but not that one). <b>Fix at the source:</b> the two server lines name the device or the kind of address (own, other, unknown) instead of the address; the live-channel line is silenced by setting the <code>uvicorn.error</code> logger to warning for that message, or by a log filter " + prop(S + "log_filter.py") +
    " that drops any text shaped like an address. The counter that locks out a guesser keeps its address in memory only. <b>Test:</b> TC-NFR-30 also searches the log of the same run. <b>Rollout:</b> with the next server image; old logs are not rewritten, and the owner is told that logs from before it may hold addresses.") + "</div>")

COV = {
    "01": (cite(M, 79, "scroll-playlist"), "c-speed"), "02": (cite(M, 49, "cold (force-stop first)"), "c-speed"), "03": (cite(M, 65, "open.artist.shell"), "c-speed"),
    "04": (cite(M, 68, "play.audible"), "c-speed"), "05": (na("not measured in this run: YouTube was off on the rig"), "c-speed"), "06": (na("preparing is not measured on its own yet"), "c-speed"),
    "07": (na("search as you type was not measured in this run"), "c-speed"), "08": (na("resume on another device was not measured in this run"), "c-speed"),
    "09": (na("one device at a time was not measured in this run"), "c-speed"), "10": (na("change propagation was not measured in this run"), "c-speed"),
    "11": (na("a Jam press across devices was not measured in this run"), "c-speed"), "13": (cite(M, 94, "scroll-here"), "c-speed"),
    "14": (cite(F, 31, "F-05"), "c-res"), "15": (na("offline open was not measured in this run"), "c-res"), "16": (na("offline edits were not killed and checked in this run"), "c-res"),
    "17": (cite(F, 15, "F-02"), "f-401"), "18": (na("the classes are a rule; check.py counts the controls that lack one"), "c-rules"), "19": (na("the zones are a rule; check.py counts the controls that lack one"), "c-rules"),
    "21": (cite(G, 32, "minSdk = flutter.minSdkVersion"), "f-minsdk"), "22": (cite(A + "app/app.dart", 223, "systemNavigationBarContrastEnforced: false,"), "c-compat"),
    "23": (na("right-to-left mirroring was not walked"), "c-compat"), "24": (cite(AT + "features/screens_golden_test.dart"), "c-a11y"), "25": (cite(G, 38, "abiFilters"), "f-size"),
    "26": (cite(A + "app/app.dart", 223, "systemNavigationBarContrastEnforced"), "f-bars"), "27": (na("TalkBack and Switch Access were not walked task by task"), "c-a11y"),
    "28": (na("contrast and motion are not checked by a test yet"), "c-a11y"), "29": (cite(S + "web/home.js", 1, "The Home page (W-02"), "c-a11y"),
    "30": (cite(S + "auth.py", 219, "Is this a device the server already knows"), "f-log"), "31": (cite(AT + "architecture_test.dart", 119, "lrclib_client.dart"), "f-outside"),
    "32": (na("no route-by-role test covers every route yet"), "c-sec"), "33": (cite(S + "deezer.py", 340, "if status == 429 or status >= 500 or status == 403:"), "c-sec"),
    "41": (na("carried by the MNT and REL pages"), "c-ops"), "42": (cite(S + "request_id.py", 24, 'HEADER = "x-request-id"'), "f-rid"), "43": (cite(G, 38, "abiFilters"), "c-ops"),
}
s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>; measured the same day on the Android 10 rig emulator (software GPU: frame figures there are pessimistic) by the walker (" + cite(M, 1, "# Measurements of 10 Dec 2026") + "). REQ-NFR-12, 34 and 40 are EXISTS.")]
s1.append(covered_table([("REQ-NFR-" + k, v[0], links((v[1], v[1]))) for k, v in COV.items()]))

s2 = [fig("dg-nfr-components", "Diagram NF-1 · How a quality is held", comp("tdnf1", "How a quality is held", [
    ("In the app", 10, 330, [("perf", "PerfMonitor spans", "named begin / end", "b b-acc"), ("arch", "architecture_test", "ratchets", "b b-acc"), ("gold", "golden + screen rules", "four sizes", "b b-warn")]),
    ("On the rig", 380, 330, [("rig", "gen/rig scripts", "timing, starts, scroll", "b b-acc"), ("walk", "the walker", "captures, findings", "b b-acc")]),
    ("Gates", 750, 180, [("check", "check.py", "zones and classes", "b b-acc"), ("g5", "G5 / G6", "walked on the pair", "b")]),
], [("perf", "rig"), ("rig", "check")], foot="the goldens and the architecture ratchets run in CI on every pull request · orange: what changes"),
    "Each quality has a number, a script that measures it and a gate that reads the result.")]
s2.append(anchor("c-speed", "2.2 Speed: budgets against the measurements of 10 Dec (" + rq("REQ-NFR-01") + " to 13)"))
s2.append(tbl(["Card", "Budget", "Measured (Android 10 emulator, build 183)", "Reading", "What holds it"], [
    (rq("REQ-NFR-02"), "≤ 0.7 s to a usable Home", "first frame 1.24 s median cold (" + cite(M, 49, "cold (force-stop first)") + "); the app’s own bootstrap to first frame 302 ms (" + cite(M, 58, "app.bootstrap->firstFrame") + ")", "most of the time is before Dart runs: the engine’s start on a software GPU; a real phone is measured before a verdict", "the span " + prop("app.coldStart->homeUsable") + " and M-1 on the owner’s phone"),
    (rq("REQ-NFR-03"), "frame and first rows ≤ 300 ms", "the artist page’s frame 30 ms median (" + cite(M, 65, "open.artist.shell") + ")", "met", "the span per page"),
    (rq("REQ-NFR-04"), "≤ 0.7 s at home", "audible 349 ms median, 553 worst (" + cite(M, 68, "play.audible") + ")", "met", "the span <code>play.audible</code>"),
    (rq("REQ-NFR-01") + ", 13", "no frame over 16.7 ms on 1,000 rows, also while playing", "54 % of frames over budget idle, 64 % while playing; longest 54.9 ms (" + cite(M, 79, "scroll-playlist") + ", " + cite(M, 94, "scroll-here") + "); on the owner's A35 (20 Dec 2026, 189 songs, nothing playing) 13.2 % of frames over budget - the budget is 8.3 ms, the 120 Hz display's interval (" + cite(A + "core/perf.dart", 106, "static Duration frameBudget()", 110) + "), not 16.7 ms - and p99 25.1 ms with late start p90 343 ms are the worst 5-second window's values, not percentiles of all frames (" + cite("tools/journeys/perf_session.py", 132, "work_p50_ms", 137) + "; perf-a35-build162-real-phone--scroll-playlist.json)", "the software GPU doubles the raster; the build half (27 ms worst) is the app’s and is reduced first: rows of fixed height, pictures decoded at row size", prop(AT + "perf/scroll_budget_test.dart") + " (build time per row) and M-2 on a real phone"),
    (rq("REQ-NFR-05") + ", 06", "≤ 10 s; prepared ≤ 1 s", "—", "measured with YouTube on, on a VM not the owner’s", "spans per source"),
    (rq("REQ-NFR-07"), "≤ 50 ms local", "—", "measured with the SRC page’s new index", cite(AT + "data/perf/db_perf_test.dart")),
    (rq("REQ-NFR-08") + ", 09, 10, 11", "1 s, 1 s, 2 s, Jam", "—", "two devices on the rig, one script", prop("docs/requirements/gen/rig/two_devices.py")),
]))
s2.append(p("The server is not the slow part: every call the phone makes answers in under 10 ms median on loopback, a 1,000-song playlist in 9 ms (" + cite(M, 22, "GET /info") + " onwards)."))
s2.append(anchor("c-res", "2.3 Resilience (" + rq("REQ-NFR-14") + " to 17)"))
s2.append(ul([
    "Every state of the player has a visible reason and a way out. The walker’s missing file (" + cite(F, 31, "F-05") + "): 12 tries in 8 s, then a silent skip. <b>Design:</b> a 502 that says the file is gone is not retried; the row turns to “Cannot play: the file is missing on your server” at once, and the skip is said.",
    "Offline open and play: Home from the phone’s copy; a test with the server stopped and the network off.",
    "Edits offline survive a kill: every edit is a row in the phone’s outbox before it is shown; a test kills the process between the two.",
    "One calm sentence per outage, the ONB page’s strip; F4 above.",
]))
s2.append(anchor("c-rules", "2.4 The two rules every control follows (" + rq("REQ-NFR-18") + ", " + rq("REQ-NFR-19") + ")"))
s2.append(p("Every control table in every area names its zone (one of eleven) and its class (instant, light, slow, journey); the baseline’s checker (" + cite("docs/requirements/check.py") + ") counts the ones that lack them and the count may only go down. A class is enforced in the app by the span its control opens; a slow control shows its progress after 1 s, a journey its stages and “about N minutes” after 10 s."))
s2.append(anchor("c-compat", "2.5 Versions, text scale, the bars, scripts (" + rq("REQ-NFR-21") + " to 23, 26)"))
s2.append(ul(["Android 10 to 16 (F1), both walked per release (profiles A and B).", "Text scale 0.85 to 2.0 and three navigation modes in the golden matrix (the VIS page’s four sizes, plus 2.0); the walker’s bar checker (" + cite("docs/requirements/gen/rig/nbcheck.sh") + ") runs on every release candidate.",
               "The bars’ space from one place (F5).", "Right-to-left: every <code>EdgeInsets</code> becomes <code>EdgeInsetsDirectional</code> under a lint, and one golden in Arabic."]))
s2.append(anchor("c-a11y", "2.6 Accessibility (" + rq("REQ-NFR-24") + ", 27, 28, 29)"))
s2.append(p("The screen rules of the VIS page (48 dp, 4.5:1, labels on every tappable widget) run in the golden test; TalkBack and Switch Access walk each area’s journeys once per release; “reduce motion” stops every animation that is not progress; the server’s pages are walked with the keyboard alone (" + cite(S + "web/home.js", 1, "The Home page") + " and the others) with a visible focus."))
s2.append(anchor("c-sec", "2.7 Security and privacy (" + rq("REQ-NFR-30") + " to 33)"))
s2.append(ul([
    "<b>P3-34:</b> “Never persist a visitor, phone or public IP address (nor a prefix or stable hash)”. A test " + prop("server/encore_server/tests/test_no_address_stored.py") + " makes calls from three addresses, then searches every table and file of the data folder for them (and for their prefixes); a device keeps only its <code>own</code>/<code>other</code>/<code>unknown</code> class with <code>last_seen</code> (" + cite(S + "auth.py", 219, "Is this a device the server already knows") + ").",
    "Outside calls only from the server (F2).",
    "Roles: one table from docs/21 §2, and a test that calls every route as Host, Listener, guest and nobody and compares with it.",
    "Pacing: every outside service has a budget and backs off on 429 and 403 (" + cite(S + "deezer.py", 340, "if status == 429") + "); a test per client.",
]))
s2.append(anchor("c-ops", "2.8 Operations and keeping Later possible (" + rq("REQ-NFR-41") + " to 43)"))
s2.append(p("Updates, backups and moves are the MNT and REL pages. Request ids are F3. Later stays possible: the server image builds for arm64 too (P3-17); every client uses docs/17; layouts use width classes (the CLT page); a new phone plugin needs a browser or server alternative named in its card; nothing assumes every item is a song (a <code>kind</code> on every playable row)."))

s3 = [p("No table of its own. P3-34 applies to every area that stores or logs anything about a device, and this page’s test checks all of them.")]
s4 = [p("No route of its own; the header <code>X-Request-Id</code> (F3) is added to docs/17 §1.")]
q = seq2("tdnf2", "A signed-out phone", ["Phone", "Encore server"], [
    ("m", 0, 1, "any call"),
    ("m", 1, 0, "401: this device is not signed in", True),
    ("self", 0, "stop every call of that account; clear tokens"),
    ("note", 0, "S-04: Sign in again"),
])
s5 = [anchor("q-401", "5.1 After a 401"), fig("dg-nfr-401", "Diagram NF-2 · A signed-out phone", q, "The phone stops at the first refusal, so a home address is never locked out by a stale phone.")]
m = sm("tdnf3", "A measured budget", 940, 180, {
    "set": (40, 60, 170, 50, "budget written", "a number", "b"),
    "meas": (380, 60, 170, 50, "measured", "script + device", "b b-info"),
    "held": (720, 60, 170, 50, "held by a gate", "test or G5", "b b-acc"),
}, [("set", "r", "meas", "l", "rig or real phone", {"at": (295, 54)}), ("meas", "r", "held", "l", "within", {"at": (635, 54)}),
    ("meas", "b", "set", "b", "outside: fix, or change the number with the evidence", {"via": [(465, 150), (125, 150)], "at": (295, 144), "dashed": True})])
s6 = [anchor("m-budget", "6.1 A budget"), fig("dg-nfr-sm", "Diagram NF-3 · A measured budget", m, "A number is changed only with evidence, never to make a test pass.")]
s7 = [p("The privacy rule of P3-34, the outside-calls rule, roles per route and pacing are designed in section 2.7; F2 and F4 are their known faults. This page’s address test is the one check that covers every area at once.")]
s8 = [p("Section 2.2 holds the speed budget of the whole product, with the measurements of 10 Dec 2026 beside each number and the gate that keeps it.")]
s9 = [ul(["A browser client has the same budgets, measured in a browser; the server’s pages meet REQ-NFR-29."])]
s10 = [tbl(["Test", "Proves", "File"], [
    ("TC-NFR-21", rq("REQ-NFR-21"), cite(G, 32, "minSdk")),
    ("TC-NFR-30", rq("REQ-NFR-30"), prop("server/encore_server/tests/test_no_address_stored.py")),
    ("TC-NFR-31", rq("REQ-NFR-31"), cite(AT + "architecture_test.dart", 112, "no client code calls an outside service itself")),
    ("TC-NFR-17", rq("REQ-NFR-17"), prop(AT + "data/api/signed_out_test.dart")),
    ("TC-NFR-01", rq("REQ-NFR-01"), "M-2 and " + prop(AT + "perf/scroll_budget_test.dart")),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "F4 (stop on 401) and F3 (request ids)", "the previous app"), ("2", "F1 minSdk 29; F6 per-type files", "the universal file"), ("3", "Insets in one place (F5)", "—"), ("4", "The address test; the roles test", "—")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Cold start stays over 0.7 s on a mid phone.", "M-1 on the owner’s A35 and an Android 10 phone."), ("R2", "Scrolling misses on a real phone, not only the emulator.", "M-2 on a real phone with the same script (run 20 Dec 2026 on the owner's A35, 189 songs, nothing playing: 13.2 % janky frames of 151, judged against the 120 Hz display's 8.3 ms (" + cite(A + "core/perf.dart", 106, "static Duration frameBudget()", 110) + "); p99 25.1 ms is the worst 5-second window's value, not a percentile of all frames (" + cite("tools/journeys/perf_session.py", 132, "work_p50_ms", 137) + ") - confirmed; still owed at 1,000 rows and while playing).")])]
decided = ["<b>minSdk 29</b> as a written number.", "<b>A phone stops at the first 401</b> of a signed-out device.", "<b>One file per processor type</b> plus the universal one.", "<b>One place for the bars’ space</b>, held by an architecture rule."]
plain = ("<p>This page is about qualities every screen shares: speed, working offline, accessibility, privacy and safety. The walker measured the app on 10 December: playing a song takes about a third of a second; "
         "a cold start and scrolling are slower than the targets on the emulator and must be measured on a real phone. Six known faults come first, such as the app installing on Android versions nobody tested and a signed-out phone locking out the whole house.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-NFR-" + k: [v[1]] for k, v in COV.items()}
rc = write_td_page(area="NFR", fname="td-nfr.html", title="qualities every area shares", lead="Each quality with its number, its measurement of 10 Dec and the gate that holds it; six known faults first.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=[], touched_exists=[])
sys.exit(rc)
