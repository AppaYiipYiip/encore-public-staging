"""td-mnt.html: the technical design of keeping it running (REQ-MNT): YouTube's health in words, a restore proved after every
backup, logs with a cap, the four alerts, moving computers, security reports, the Android policy, licences, and keeping the
baseline true. python td_mnt.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

S = "server/encore_server/encore_server/"
C = "server/encore_server/deploy/compose.yaml"
EN = "server/encore_server/deploy/encore"

faults = []
faults.append('<div class="td-fault" id="f-logs">' + h3("F1 · No log has a size limit (" + rq("REQ-MNT-06") + ", WRONG)") + p(
    "The compose file gives its services no <code>logging</code> section (" + cite(C, 44, "image: ${ENCORE_IMAGE:-ghcr.io/appayiipyiip/encore-server}:${ENCORE_TAG:-main}", 45) + ", " + cite(C, 10, "image: deluan/navidrome:0.64.2") +
    "), so Docker’s default driver keeps every line for ever. <b>Design:</b> each service gets the <code>local</code> driver with explicit caps: Encore 10 MB × 3, Navidrome 5 MB × 2, the helper 5 MB × 2: 50 MB in all; <code>encore logs</code> keeps working; a test reads the compose file and fails on a service without caps.") + "</div>")
faults.append('<div class="td-fault" id="f-restore">' + h3("F2 · A restore has been proved by hand only (" + rq("REQ-MNT-05") + ")") + p(
    "Backups are made nightly and before every update (" + cite(EN, 9, "encore backup") + "); nothing checks that one can be put back. <b>Design:</b> after each nightly backup, " + prop("encore backup --verify") + " restores it into a temporary folder with the public half of the key, opens both databases, compares the counts of people, playlists, likes and songs with the live ones, and deletes the folder; a mismatch is an alert (2.4). It runs on every Host’s own machine, so no project machine is needed.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. REQ-MNT-01, 03, 04, 09 and 10 are EXISTS.")]
s1.append(covered_table([
    ("REQ-MNT-02", cite(S + "web/home.js", 28, 'if (row.id === "youtube" && row.restingUntil)'), links(("c-yt", "2.2"))),
    ("REQ-MNT-05", cite(EN, 9, "encore backup"), links(("f-restore", "F2"), ("q-verify", "5.1"))),
    ("REQ-MNT-06", cite(C, 44, "image:"), links(("f-logs", "F1"))),
    ("REQ-MNT-07", cite(S + "routes/admin_health.py", 96, "def health("), links(("c-alerts", "2.3"), ("m-alert", "6.1"))),
    ("REQ-MNT-08", cite(EN, 10, "encore restore FILE"), links(("c-move", "2.4"))),
    ("REQ-MNT-11", cite("SECURITY.md", 3, "Please report a vulnerability privately"), links(("c-policy", "2.5"))),
    ("REQ-MNT-12", na("the matrix names Android 10 and 16; there is no written policy"), links(("c-policy", "2.5"))),
    ("REQ-MNT-13", cite("THIRD_PARTY_NOTICES.md", 1, "# Third-party notices"), links(("c-policy", "2.5"))),
    ("REQ-MNT-14", na("this baseline is new; nothing compares a card with its test yet"), links(("c-true", "2.6"))),
]))
s2 = [fig("dg-mnt-components", "Diagram MN-1 · Keeping it running", comp("tdmn1", "Keeping it running", [
    ("On the Host's computer", 10, 330, [("bk", "nightly backup", "then --verify (proposed)", "b b-warn"), ("logs", "logs", "50 MB cap", "b b-warn")]),
    ("The Encore server", 380, 330, [("hw", "HealthWatch", "the SRV and ACC pages", "b b-dash"), ("hp", "admin Home", "needs you first", "b b-acc")]),
    ("The project", 750, 180, [("gh", "GitHub", "weekly image, Dependabot", "b b-acc")]),
], [("bk", "hw"), ("hw", "hp")], foot="the weekly image keeps the YouTube extractor fresh (EXISTS) · dashed: proposed · orange: what changes"),
    "Each failure reaches the Host in words with its one action.")]
s2.append(anchor("c-yt", "2.2 YouTube not working, in words (" + rq("REQ-MNT-02") + ")"))
s2.append(p("The admin Home already words a resting YouTube (" + cite(S + "web/home.js", 28, "Resting until") + "). When every extractor copy fails, the health answer says “Songs from YouTube are not working right now. Encore will try again at 14:20.” and the app’s player says the same in one line, never a code; after 24 h it becomes an alert (2.3)."))
s2.append(anchor("c-alerts", "2.3 Four alerts (" + rq("REQ-MNT-07") + ")"))
s2.append(tbl(["Condition", "Words", "Action"], [
    ("disk 90 % full", "“The music disk is 90 % full.”", "Open storage"), ("a backup failed or did not verify", "“Last night’s backup did not work.”", "Open backups"),
    ("the away-from-home sign-in ends within 14 days", "“Away from home stops working on 3 March.”", "Renew"), ("YouTube not working for 24 h", "“Songs from YouTube have not worked since yesterday.”", "Open YouTube"),
]))
s2.append(p("Each is a <code>needsYou</code> item of the health answer (the band of the VIS page) and, once per condition, a notice on the Host’s phone (the SRV page’s kind <code>server_needs_you</code>), within 5 minutes."))
s2.append(anchor("c-move", "2.4 Moving to a new computer (" + rq("REQ-MNT-08") + ")"))
s2.append(p(prop("encore move") + " on the new computer: install, then restore the newest backup (with the key typed), then point at the music folder; the page lists what is not in a backup (the music files, the YouTube sign-in of the INS page, the logs) and says where each comes from."))
s2.append(anchor("c-policy", "2.5 Security reports, Android, licences (" + rq("REQ-MNT-11") + ", 12, 13)"))
s2.append(ul(["The private reporting button is a repository setting only the owner may change; a release check reads (never writes) whether it is on and, if not, leaves the owner a pink item with the exact steps. Answer within 7 days (" + cite("SECURITY.md", 5, "We aim to answer within 7 days.") + ").",
              "Android: each version supported two years after its release; a new one in the matrix within a month; the matrix page carries its date and a check fails when it is older than a release.",
              "Licences: " + prop("tools/notices_check.py") + " compares the names in " + cite("app/pubspec.lock") + " and " + cite("server/encore_server/pyproject.toml") + " with " + cite("THIRD_PARTY_NOTICES.md", 1, "# Third-party notices") + " and fails on one missing."]))
s2.append(anchor("c-true", "2.6 The baseline stays true (" + rq("REQ-MNT-14") + ")"))
s2.append(p("A pull request that changes behaviour changes its card in the same pull request; the checker (" + cite("docs/requirements/check.py") + ") reads the test results of a release and reports any card whose Today disagrees with its test; the advisor re-reads every approved page at each release, logged on the index page."))
s3 = [p("No table. The verify step writes nothing outside a temporary folder it deletes. The alerts store no device or address (P3-34).")]
s4 = [p("Commands: " + prop("encore backup --verify") + ", " + prop("encore move") + "; the health answer’s <code>needsYou</code> gains the four kinds.")]
q = seq2("tdmn2", "The nightly backup, verified", ["Timer", "encore", "temp folder", "HealthWatch"], [
    ("m", 0, 1, "backup"), ("m", 1, 2, "restore the new file"), ("self", 1, "compare counts"),
    ("alt", "they differ, or it fails"), ("m", 1, 3, "alert: last night’s backup did not work"), ("end",), ("m", 1, 2, "delete")])
s5 = [anchor("q-verify", "5.1 Verify"), fig("dg-mnt-verify", "Diagram MN-2 · The nightly backup, verified", q, "Every backup is restored once before it is trusted.")]
m = sm("tdmn3", "An alert", 940, 180, {"ok": (40, 60, 170, 50, "fine", "", "b b-acc"), "on": (380, 60, 170, 50, "needs you", "band + one notice", "b b-warn"), "seen": (720, 60, 170, 50, "acted on", "", "b")},
       [("ok", "r", "on", "l", "condition true", {"at": (295, 54)}), ("on", "r", "seen", "l", "action", {"at": (635, 54)}), ("seen", "b", "ok", "b", "condition false", {"via": [(805, 150), (125, 150)], "at": (465, 144), "dashed": True})])
s6 = [anchor("m-alert", "6.1 An alert"), fig("dg-mnt-sm", "Diagram MN-3 · An alert", m, "One notice per condition, cleared when the condition goes.")]
s7 = [p("The verify step uses the key’s public half only and never the secret one; security reports go only through the private channel.")]
s8 = [p("The verify step runs after the nightly backup, in the background, and is not on any person’s path.")]
s9 = [p("The admin pages are the browser client of this area; nothing new.")]
s10 = [tbl(["Test", "Proves", "Where"], [("TC-MNT-05", rq("REQ-MNT-05"), prop("server/encore_server/tests/test_backup_verify.py")), ("TC-MNT-06", rq("REQ-MNT-06"), prop("server/encore_server/tests/test_compose_logging.py")),
                                           ("TC-MNT-07", rq("REQ-MNT-07"), "each condition forced on a test server"), ("TC-MNT-13", rq("REQ-MNT-13"), prop("tools/notices_check.py"))])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "Log caps (F1)", "the previous compose"), ("2", "Backup verify (F2) and the four alerts", "verify off"), ("3", "encore move; the release checks", "—")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Verify doubles the disk use for a moment.", "The step checks free space first and skips with an alert when short.")])]
decided = ["<b>Restores are verified on the Host’s own machine</b>, after each nightly backup.", "<b>50 MB of logs in all</b>, by explicit caps per service."]
plain = "<p>This page is about keeping a server healthy without the owner remembering anything: logs that cannot fill the disk, every backup checked by putting it back once, four alerts in plain words, moving to a new computer, and the project’s own checks on security reports and licences.</p>"
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7), "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-MNT-02": ["c-yt"], "REQ-MNT-05": ["f-restore", "q-verify"], "REQ-MNT-06": ["f-logs"], "REQ-MNT-07": ["c-alerts", "m-alert"], "REQ-MNT-08": ["c-move"],
           "REQ-MNT-11": ["c-policy"], "REQ-MNT-12": ["c-policy"], "REQ-MNT-13": ["c-policy"], "REQ-MNT-14": ["c-true"]}
rc = write_td_page(area="MNT", fname="td-mnt.html", title="keeping it running", lead="Logs with a cap, every backup verified, four alerts in words, moving, and the project's own checks.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=[], touched_exists=[])
sys.exit(rc)
