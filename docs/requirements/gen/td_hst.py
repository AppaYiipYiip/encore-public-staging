"""td-hst.html: the technical design of the Host's pages (REQ-HST): two doors for every action, restore and update as buttons, the
password reset page, usage figures without watching anyone, a disk budget and a biggest song, and pages that fit every width."""
import sys

from td_common import *  # noqa: F401,F403

S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
W = S + "web/"
K = S + "keeper/keeper.py"

faults = []
faults.append('<div class="td-fault" id="f-limits">' + h3("F1 · The keeper’s limits are not the card’s, and are not settings (" + rq("REQ-HST-13") + ")") + p(
    "The card says the keeper refuses a file over 45 minutes or 80 MB. The code says 250 MB and 150 minutes (" + cite(K, 130, "max_file_mb: int = 250", 131) + "); the 45 minutes was an old limit on <i>playing</i> that the streaming path removed (" + cite(S + "sources/youtube/stream.py", 3, "refused anything longer than 45 minutes") +
    "). Only the floor reaches the keeper from the settings (" + cite(S + "api.py", 200, "KeepSettings(music_dir=settings.music_dir, min_free_gb=settings.min_free_gb)") + "): the two limits are defaults no Host can change. Below the floor the keeper waits 30 minutes and tries again (" +
    cite(K, 278, "if free_gb(s.root) < s.min_free_gb:", 279) + "); the floor is <code>ENCORE_MIN_FREE_GB</code>, 10 GB by default (" + cite(S + "config.py", 152, "ENCORE_MIN_FREE_GB") + ").") + "</div>")
faults.append('<div class="td-fault" id="f-restore">' + h3("F2 · Restore is “never a button” in the code; W-09 and D-61 make it one (" + rq("REQ-HST-05") + ", PARTIAL)") + p(
    "The Backups page says a restore “is a command on the server computer and never a button” (" + cite(W + "backups.js", 101, "never a button") + "), against D-61 (every Host action has two doors).") + "</div>")
faults.append('<div class="td-fault" id="f-narrow">' + h3("F3 · Below 820 px the admin pages hide columns with their words (" + rq("REQ-HST-14") + ", PARTIAL)") + p(
    "At 820 px the rail becomes a wrapping row and four kinds of cells are hidden outright (" + cite(W + "admin.css", 184, "@media (max-width: 820px) {", 193) + "); a second rule at 520 px (" + cite(W + "admin.css", 99, "@media (max-width: 520px) {") + ") only regroups the Home numbers. What a hidden column said is then nowhere on the page.") + "</div>")

faults.append('<div class="td-fault" id="f-switch">' + h3("F4 · The Host’s catalogue switch does not reach the phone (" + rq("REQ-HST-06") + ")") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 71, "F-13") + "): with <code>ENCORE_CATALOGUE=0</code> search and the artist page still showed the catalogue’s songs, because the phone asks the catalogue itself (" + cite("app/lib/data/catalogue/deezer_client.dart", 15, "baseUrl: 'https://api.deezer.com'") + "). A switch on the settings page must mean what it says. <b>Design:</b> the catalogue moves behind the server (the REC page’s F1, as the lyrics move behind it on the PLR page); the settings page’s switch then governs every request, and a test with the switch off asserts that no catalogue row reaches the phone.") + "</div>")
s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-HST-06", cite("app/lib/data/catalogue/deezer_client.dart", 15, "api.deezer.com"), links(("f-switch", "F4"))),
    ("REQ-HST-01", cite(S + "ops/__init__.py", 1, "Operations (docs/36 section 1)"), links(("c-doors", "2.2"), ("t-hst", "10"))),
    ("REQ-HST-07", cite(W + "admin.js", 53, "const PAGES = ["), links(("c-logs", "2.9"))),
    ("REQ-HST-05", cite(W + "backups.js", 101, "never a button"), links(("f-restore", "F2"), ("c-restore", "2.3"), ("q-restore", "5.1"))),
    ("REQ-HST-09", cite(S + "routes/people.py", 153, '@router.post("/auth/reset")'), links(("c-reset", "2.4"))),
    ("REQ-HST-10", na("parked (P6, ADR-R42): nothing is built in this baseline"), links(("c-player", "2.7"))),
    ("REQ-HST-12", na("no usage figures exist"), links(("c-stats", "2.5"), ("d-hst", "3"))),
    ("REQ-HST-13", cite(K, 130, "max_file_mb: int = 250"), links(("f-limits", "F1"), ("c-budget", "2.6"), ("d-hst", "3"), ("m-budget", "6.1"))),
    ("REQ-HST-14", cite(W + "admin.css", 184, "max-width: 820px"), links(("f-narrow", "F3"), ("c-widths", "2.8"))),
    ("REQ-HST-03", cite(S + "health.py", 80, "def build(f: Facts)"), links(("c-budget", "2.6"))),
]))

s2 = [fig("dg-hst-components", "Diagram HS-1 · The Host's pages", comp("tdh1", "Host", [
    ("Browser (admin pages)", 10, 330, [("admin", "admin.js + pages", "Home, People, Away, Backups…", "b b-acc"), ("css", "admin.css", "820 / 520 px rules", "b b-warn"),
                                        ("reset", "reset page (proposed)", "W-10", "b b-dash"), ("stats", "Usage page (proposed)", "no names below 3", "b b-dash")]),
    ("The Encore server", 380, 330, [("ops", "ops/ (one function each)", "route + command", "b b-acc"), ("helper", "admin_helper + helper", "backups, away, restart", "b b-acc"),
                                     ("keeper", "keeper.py", "floor; 250 MB / 150 min", "b b-warn"), ("count", "stats.count (proposed)", "one function", "b b-dash")]),
    ("The computer", 740, 190, [("cli", "encore command", "the second door", "b"), ("disk", "The music disk", "budget (proposed)", "b")]),
], [("admin", "ops"), ("ops", "helper"), ("cli", "ops"), ("stats", "count", {"dashed": True}), ("keeper", "disk")], foot="dashed: proposed · orange: what changes"),
    "Every Host action is a function in ops/ with two thin doors: an admin route and the encore command.")]
s2.append(anchor("c-doors", "2.2 Two doors for every action, checked (" + rq("REQ-HST-01") + ")"))
s2.append(p("The package says the rule (" + cite(S + "ops/__init__.py", 1, "Operations") + "); the command knows six today (" + cite(S + "ops/cli.py", 36, "usage: op addon list") + "). " + prop("ops.REGISTRY") +
            " lists every operation with its route, its command and its refusal sentences; " + prop(T + "test_two_doors.py") + " walks it, calls both doors on a fake helper, and fails when a door is missing, the results differ, or the audit lines differ. Backups, restore, update, away and restart join the registry."))
s2.append(anchor("c-restore", "2.3 Restore and update as buttons (" + rq("REQ-HST-05") + ")"))
s2.append(ul([
    "<b>Restore</b> (W-09): pick a backup, read what it replaces (“Accounts, playlists and likes are replaced by those of 3 Dec. Songs stay.”), type the backup key, press Restore. The helper runs the same restore the command runs; the page shows progress in words and the server restarts. Disabled with its reason when the helper is missing (“Install the helper first: …”) or no backup exists.",
    "<b>Update</b>: shows the version and the newer one, “Update” runs the helper’s pull-and-restart; disabled with its reason (no helper, a restore running).",
    "The page’s old sentence goes; the rule that a page never shows a Tailscale sign-in link is a different rule and stays (the ACC page).",
]))
s2.append(anchor("c-reset", "2.4 The password reset page (" + rq("REQ-HST-09") + ")"))
s2.append(p(prop("GET /encore/reset/{code}") + " serves a page (W-10) with two password fields that calls the existing route (" + cite(S + "routes/people.py", 153, "/auth/reset") + "); a dead or used link shows the page of W-05 (“This link has expired. Ask the person who runs your server for a new one.”)."))
s2.append(anchor("c-stats", "2.5 How the server is used, without watching anyone (" + rq("REQ-HST-12") + ")"))
s2.append(ul([
    prop("stats.count(period)") + " is the one function: hours played per day, week, month (from <code>play_event</code>); distinct listeners; Jams held, Jam minutes, people per Jam (from " + prop("jam_record") + ", one row written when a Jam ends: " + cite(S + "jam.py", 703, "def _end(") + "); the most played songs and artists.",
    "<b>The rule of three:</b> a figure made from plays is shown only when at least 3 different people are behind it; otherwise “Shown when at least 3 people have listened.”",
    "<b>Names</b> only for a person who switched on " + prop("hostMaySee") + " (“Let the Host see my listening”, off by default, the app saying exactly what is shown).",
    "“Offline and online” means both, decided (HST-12, D-88): plays from downloads against plays streamed (a play reports its <code>source</code>, which the phone already records: from the day this is built), and how many people are online now (devices seen in the last 5 minutes, a count only).",
    "Two doors: " + prop("GET admin/stats") + " draws it; " + prop("encore stats") + " prints it.",
]))
s2.append(anchor("c-budget", "2.6 A disk budget and a biggest song (" + rq("REQ-HST-13") + ")"))
s2.append(ul([
    "Two new settings: " + prop("ENCORE_MUSIC_BUDGET_GB") + " (empty: no budget) and the biggest song, which makes the existing limits settings: " + prop("ENCORE_MAX_SONG_MB") + " (250) and " + prop("ENCORE_MAX_SONG_MINUTES") + " (150), passed into the keeper beside the floor.",
    "Before keeping a song the keeper checks: the floor (exists), then that the Encore folder plus the new file stays within the budget. Over the budget it gives up with a reason the phone shows: “Your server is full. The person who runs it can make room.”; over the biggest song: “This song is longer than your server keeps (150 minutes).” Playing is never refused for either.",
    "The Free space line (" + cite(S + "health.py", 80, "def build(") + ") says “312 of 400 GB used by Encore’s music · room for about 16,000 songs” and needs the Host at 90 % of the budget; the owner notice of the ACC page uses the same number. The installer offers to set the budget (" + rq("REQ-INS-15") + ").",
]))
s2.append(anchor("c-player", "2.7 The web player, parked (" + rq("REQ-HST-10") + ")"))
s2.append(p("Nothing is built. What keeps it possible: every rule lives on the server and the routes are the same for a browser (" + rq("REQ-CLT-01") + ")."))
s2.append(anchor("c-widths", "2.8 Four widths and 200 % zoom (" + rq("REQ-HST-14") + ")"))
s2.append(tbl(["Width (" + prop("--w-compact") + " …)", "Menu", "Tables", "Health summary"], [
    ("under 600 px (a phone’s browser)", "a Menu button at the top", "one card per row, its first column as the title, every other column a labelled line", "above"),
    ("600 – 839 px", "a rail of icons, the name under each (never only on hover)", "the table; a column that does not fit moves into the row’s card, never hidden", "above"),
    ("840 – 1439 px", "the side menu with words", "the table", "above"),
    ("1440 px and up", "the side menu", "the table at a readable width (at most 1100 px)", "beside the page"),
]))
s2.append(p("The rules of " + cite(W + "admin.css", 184, "max-width: 820px") + " are replaced by these three breakpoints (600, 840, 1440); no <code>display: none</code> on a cell whose words are not elsewhere. At 200 % zoom a 1280 px window is 640 px wide and takes the 600 – 839 layout; nothing scrolls sideways except a wide table on purpose; every action is reachable by keyboard."))

s2.append(anchor("c-libpage", "2.8 A Library page (" + rq("REQ-HST-05") + ")"))
s2.append(p("Walked on build 183 (" + cite("docs/requirements/gen/rig/verdicts-2026-12-10.json") + "): the admin site has no Library page. <b>Cause:</b> the page was never written; the rail lists the four that exist (" + cite(W + "admin.js", 53, "const PAGES = [", 58) + "). <b>Fix:</b> a fifth entry, “Library” (" + prop(W + "library.js") + "), drawn by W-04: the number of songs, when the library was last scanned, and a “Scan now” button that shows progress in words and a stated reason when it cannot run; the same action as " + prop("encore scan") + " (REQ-HST-01, two doors)."))
s2.append(anchor("c-logs", "2.9 A Logs and diagnostics page (" + rq("REQ-HST-07") + ")"))
s2.append(p("Walked on build 183 (" + cite("docs/requirements/gen/rig/verdicts-2026-12-10.json") + "): the admin site has no Logs page. <b>Cause:</b> the rail lists only the pages written, four of them (" + cite(W + "admin.js", 53, "const PAGES = [", 58) + "); the server’s version is only in the public answer of " + cite(S + "routes/info.py", 53, '"serverVersion": __version__,') + ", and its log level is a setting (" + cite(S + "config.py", 131, 'log_level=e.get("ENCORE_LOG_LEVEL", "INFO").upper(),') + ") with no page to read what was logged."))
s2.append(ul([
    "<b>Page:</b> a fifth entry in the list, “Logs and diagnostics” (" + prop(W + "logs.js") + "), drawn by W-08: the last lines the server said (a bounded ring kept in memory, " + prop("logbuffer.py") + "), the versions of the server, the helper and the music server it reads, and a “Copy for support” button that copies the same text.",
    "<b>Never a secret:</b> every line goes through the one redaction the phone’s Diagnostics already follows (REQ-NFR-34, 42): passwords, keys, tokens and login links are replaced before the line enters the ring, so what the page shows and what Copy copies cannot differ.",
    "<b>Two doors (REQ-HST-01):</b> " + prop("GET admin/logs") + " draws it; " + prop("encore logs") + " prints the same text.",
]))
s3 = [anchor("d-hst", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("settings", prop("ENCORE_MUSIC_BUDGET_GB") + ", " + prop("ENCORE_MAX_SONG_MB") + ", " + prop("ENCORE_MAX_SONG_MINUTES"), "new environment settings (compose and the installer write them)"),
    ("encore.db", prop("jam_record") + ": id; ended_at; minutes; people; devices", "NEW; no names, no songs"),
    ("encore.db", "person setting " + prop("hostMaySee"), "NEW column, default 0"),
]), p("Never stored: a phone’s, a visitor’s or a public address, a prefix or a hash (P3-34). The reset route’s limiter counts by address in memory only; nothing of it is written.")]
s4 = [anchor("i-hst", "4.1 Routes (home network only, the owner)"), tbl(["Route", "Command", "What"], [
    (prop("POST admin/backups/{id}/restore"), "<code>encore restore FILE</code>", "the key in the body; 409 with the helper’s sentence"),
    (prop("POST admin/update"), "<code>encore update</code>", "pull and restart through the helper"),
    (prop("GET admin/stats"), prop("encore stats"), "the figures, the rule of three applied"),
    (prop("GET /encore/reset/{code}"), "—", "the page; it calls <code>POST auth/reset</code>"),
])]
q_restore = seq2("tdh2", "Restoring from the page", ["Host", "Admin page", "Encore server", "Helper"], [
    ("m", 0, 1, "choose 3 Dec; read what is replaced"),
    ("m", 0, 1, "type the backup key; Restore"),
    ("m", 1, 2, "POST admin/backups/{id}/restore"),
    ("m", 2, 3, "restore (the same function as the command)"),
    ("alt", "the key is wrong"),
    ("m", 3, 2, "refused", True),
    ("m", 2, 1, "409: “That backup key does not open this backup.”", True),
    ("end",),
    ("m", 3, 2, "done; restart", True),
])
s5 = [anchor("q-restore", "5.1 Restore"), fig("dg-hst-restore", "Diagram HS-2 · Restoring from the page", q_restore, "The button and the command call one function through the helper; a wrong key changes nothing.")]
m_budget = sm("tdh3", "The music disk", 940, 190, {
    "ok": (40, 70, 160, 50, "room", "Working", "b b-acc"),
    "near": (380, 70, 190, 50, "90 % of the budget", "needs you", "b b-warn"),
    "full": (720, 70, 170, 50, "full", "keeping stops, playing goes on", "b b-bad"),
}, [
    ("ok", "r", "near", "l", "songs kept", {"at": (290, 64)}),
    ("near", "r", "full", "l", "budget or floor reached", {"at": (645, 64)}),
    ("full", "b", "ok", "b", "the Host makes room or raises the budget", {"via": [(805, 165), (120, 165)], "at": (460, 158), "dashed": True}),
])
s6 = [anchor("m-budget", "6.1 The disk"), fig("dg-hst-sm-budget", "Diagram HS-3 · The music disk", m_budget, "The Host hears at 90 %; at the limit keeping stops with a sentence, never playing.")]
s7 = [tbl(["Question", "Answer"], [("Restore", "Home network, the owner, the backup key typed; the helper does it; an audit line either way."),
                                     ("Usage figures", "No name without the person’s switch; nothing below 3 people."),
                                     ("Privacy (P3-34)", "No phone, visitor or public address is stored; jam_record holds counts only.")])]
s8 = [tbl(["Operation", "Budget"], [("The admin Home", "S"), ("Usage figures for a month", "S · one query per figure over indexed play_event"), ("Restore", "J · in words, with progress")])]
s9 = [ul(["These pages are the browser client of the Host; the widths of 2.8 are what make them usable on a phone’s browser."])]
s10 = [anchor("t-hst", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-HST-01", rq("REQ-HST-01"), "every operation has both doors and they agree", prop(T + "test_two_doors.py")),
    ("TC-HST-05", rq("REQ-HST-05"), "restore and update buttons; disabled reasons", cite(T + "test_addons.py") + " (the pattern), " + prop(T + "test_restore_button.py")),
    ("TC-HST-07", rq("REQ-HST-07"), "a log line with a sign-in in it shows no secret on the page or in Copy; the page is in the side list at four widths", prop(T + "test_logs_page.py")),
    ("TC-HST-12", rq("REQ-HST-12"), "the rule of three; names only with the switch", prop(T + "test_stats.py")),
    ("TC-HST-13", rq("REQ-HST-13"), "a small budget: warning at 90 %, the sentence when full", prop(T + "test_music_budget.py")),
    ("TC-HST-14", rq("REQ-HST-14"), "screenshots at 360, 600, 840, 1440 px and 200 %", "a headless browser check"),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The four widths", "the previous image"), ("2", "The registry and its test; reset page", "the previous image"),
                                   ("3", "Budget and the biggest song as settings", "the settings empty = today"), ("4", "Restore and update buttons", "the previous image"), ("5", "Usage figures", "the previous image")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "A restore button is pressed by mistake.", "The key must be typed; what is replaced is said first.")])]
disagree = [
    disagreement_row("Card " + rq("REQ-HST-05") + " / " + cite(W + "backups.js", 101, "never a button"), "W-09 and D-61: Restore is a button after a question.", "The page: “a command on the server computer and never a button”", "MUST", "D-61: both doors."),
]
decided = ["<b>The keeper’s two limits become settings with today’s values</b> (250 MB, 150 minutes), and a budget joins the floor.",
           "<b>Restore is a button that needs the backup key typed</b>, through the helper.",
           "<b>Usage figures follow the rule of three</b> and show names only by the person’s own switch.",
           "<b>Three breakpoints, 600 / 840 / 1440</b>, and no hidden column without its words."]
plain = ("<p>This page is about the Host’s web pages. Every action gets a button and a command, checked by one test. Restore and Update become buttons (the page says “never a button” today). "
         "A password reset page is added. The Host sees how the server is used without seeing who listens to what. A disk budget can be set; the biggest-song limit, which the cards remembered as 45 minutes and 80 MB, is really 150 minutes and 250 MB and becomes a setting. "
         "The pages are redrawn for a phone’s browser, half a screen, a laptop and a wide monitor.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-HST-06": ["f-switch"], "REQ-HST-07": ["c-logs"], "REQ-HST-01": ["c-doors", "t-hst"], "REQ-HST-05": ["f-restore", "c-restore", "c-libpage", "q-restore"], "REQ-HST-09": ["c-reset"], "REQ-HST-10": ["c-player"],
           "REQ-HST-12": ["c-stats", "d-hst"], "REQ-HST-13": ["f-limits", "c-budget", "d-hst", "m-budget"], "REQ-HST-14": ["f-narrow", "c-widths"], "REQ-HST-03": ["c-budget"]}
rc = write_td_page(area="HST", fname="td-hst.html", title="the Host’s pages", lead="Two doors for every action, restore and update as buttons, a reset page, usage without watching anyone, a disk budget, and four widths.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree, touched_exists=["REQ-HST-03", "REQ-HST-06"])
sys.exit(rc)
