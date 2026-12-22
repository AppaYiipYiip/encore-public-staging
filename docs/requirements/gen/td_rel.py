"""td-rel.html: the technical design of releasing (REQ-REL): an app over the last one, a server update with a rollback that is one
command, an app with an older server, no file before its walk, one release key, and one commit for the pair. python td_rel.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

G = "app/android/app/build.gradle.kts"
EN = "server/encore_server/deploy/encore"
S = "server/encore_server/encore_server/"

faults = []
faults.append('<div class="td-fault" id="f-debug">' + h3("F1 · A release built without the key is signed with the debug key, silently (" + rq("REQ-REL-05") + ")") + p(
    "The release build falls back to the debug key when <code>key.properties</code> is missing (" + cite(G, 56, "signingConfig = if (keystorePropertiesFile.exists()) {", 60) + "). A file signed that way installs once and then forces a reinstall (and the loss of downloads) at the next update. <b>Design:</b> a release build fails with a sentence when the key is missing; only a build marked <code>-Pwalk</code> may use the debug key, and its file name says so (as the walker’s files already do).") + "</div>")
faults.append('<div class="td-fault" id="f-back">' + h3("F2 · The way back after an update is a sentence of four manual steps (" + rq("REQ-REL-02") + ")") + p(
    "<code>encore update</code> keeps the previous program and prints how to go back by hand (" + cite(EN, 185, "The way back after an update, in one sentence.", 193) + "). <b>Design:</b> " + prop("encore rollback") + " does those steps in order (the image kept as <code>before-update</code>, the saved compose file, the backup made first), with the button the HST page gives it; a CI job updates a copy, walks, rolls back, walks again and compares.") + "</div>")
faults.append('<div class="td-fault" id="f-minapp">' + h3("F3 · The server says which app it needs and nobody reads it (" + rq("REQ-REL-03") + ")") + p(
    "The server publishes <code>minAppVersion</code> (" + cite(S + "routes/info.py", 52, '"minAppVersion": MIN_APP_VERSION,') + ", " + cite(S + "__init__.py", 7, 'MIN_APP_VERSION = "0.1.0"') + "); the app ignores it (the ONB page’s F3). The other direction, a new app on an older server, has no general rule.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. REQ-REL-06 and 07 are EXISTS. The release key stays the owner’s (D-88).")]
s1.append(covered_table([
    ("REQ-REL-01", na("N-55’s work is paused on a branch; nothing checks itself after an install over"), links(("c-over", "2.2"))),
    ("REQ-REL-02", cite(EN, 7, "encore update"), links(("f-back", "F2"), ("c-update", "2.3"), ("q-update", "5.1"))),
    ("REQ-REL-03", cite(S + "routes/info.py", 52, "minAppVersion"), links(("f-minapp", "F3"), ("c-older", "2.4"))),
    ("REQ-REL-04", na("a written rule in RELEASE-CANDIDATE.md, enforced by nothing"), links(("c-pair", "2.5"))),
    ("REQ-REL-05", cite(G, 43, "signingConfigs {"), links(("f-debug", "F1"), ("c-pair", "2.5"))),
    ("REQ-REL-08", cite(".github/workflows/server-image.yml", 24, "cron: '17 4 * * 1'"), links(("c-pair", "2.5"), ("m-rel", "6.1"))),
    ("REQ-REL-09", cite(".github/pull_request_template.md", 10, "Phone/emulator profile") + " (no rule is written or enforced)", links(("c-pair", "2.5"), ("m-rel", "6.1"))),
]))
s2 = [fig("dg-rel-components", "Diagram RE-1 · A release", comp("tdre1", "A release", [
    ("One commit", 10, 330, [("tag", "a tag vN", "one version", "b b-acc"), ("wf", "release workflow (proposed)", "builds both", "b b-dash")]),
    ("The pair", 380, 330, [("apk", "app files per type", "signed by the one key", "b b-warn"), ("img", "server image", "same version", "b b-acc")]),
    ("Before handing out", 750, 180, [("walk", "the walk record", "G5 per area, G6", "b")]),
], [("tag", "wf"), ("wf", "apk"), ("apk", "walk")], foot="the workflow also builds the server image from the same tag · dashed: proposed · orange: what changes"),
    "One tag builds both halves; nothing leaves before its walk is recorded.")]
s2.append(anchor("c-over", "2.2 An app over the previous one (" + rq("REQ-REL-01") + ")"))
s2.append(p("The app records the build it last ran in " + prop("app_meta.lastBuild") + "; when it starts on a newer build it runs a self-check once (database opens at its schema, the downloads folder is readable, the account’s tokens answer, one downloaded song plays offline) and shows one line only if something failed. TC-REL-01 installs build N over N−1 on a phone with downloads, plays and likes."))
s2.append(anchor("c-update", "2.3 A server update with a rollback (" + rq("REQ-REL-02") + ")"))
s2.append(p("Update: a backup, the newest image, a check that it answers (built). Rollback (F2): one command and one button. Migrations are forward-only, so the rollback restores the backup made first; the page says what is lost (anything done after the update)."))
s2.append(anchor("c-older", "2.4 Old and new together (" + rq("REQ-REL-03") + ")"))
s2.append(ul(["A new app on an older server: every feature the app draws is gated by <code>GET info</code>’s feature list; a missing one shows its sentence (“Your server is older than this app: ask the Host to update it for Jams.”), never a spinner.",
              "An old app on a newer server: the app reads <code>minAppVersion</code> and shows the update page of the ONB page when it is below.", "A CI job runs the new app’s contract tests against the previous image."]))
s2.append(anchor("c-pair", "2.5 One key, one commit, no file before its walk (" + rq("REQ-REL-04") + ", 05, 08)"))
s2.append(ul(["A tag builds the app files (one per processor type, the NFR page’s F6) and the server image with the same version and commit, written on the walk record.",
              "The key: made once by the owner on their own computer (a pink item with exact steps), kept in their password manager and as a GitHub secret; the workflow signs; the key never enters the repository.",
              "The release is created as a draft; a check refuses to publish it until the walk record for that build exists and names the pair (G6)."]))
s3 = [p("No database change. The app keeps " + prop("app_meta.lastBuild") + " in its own database. Nothing about a device is stored (P3-34 does not apply).")]
s4 = [p("No route. Commands: " + cite(EN, 7, "encore update") + " (built), " + prop("encore rollback") + ".")]
q = seq2("tdre2", "Update and roll back", ["Host", "encore", "Docker"], [
    ("m", 0, 1, "update"), ("self", 1, "backup; keep image as before-update"), ("m", 1, 2, "pull, up"),
    ("alt", "does not answer, or the Host is unhappy"), ("m", 0, 1, "rollback"), ("m", 1, 2, "before-update image; saved compose"), ("self", 1, "restore the first backup"), ("end",)])
s5 = [anchor("q-update", "5.1 Update and roll back"), fig("dg-rel-update", "Diagram RE-2 · Update and roll back", q, "The way back is one command.")]
m = sm("tdre3", "A release", 940, 180, {"draft": (40, 60, 170, 50, "draft", "built from a tag", "b"), "walked": (380, 60, 170, 50, "walked", "record linked", "b b-info"), "out": (720, 60, 170, 50, "published", "handed out", "b b-acc")},
       [("draft", "r", "walked", "l", "G5 + G6", {"at": (295, 54)}), ("walked", "r", "out", "l", "check passes", {"at": (635, 54)})])
s6 = [anchor("m-rel", "6.1 A release"), fig("dg-rel-sm", "Diagram RE-3 · A release", m, "A draft cannot be published before its walk.")]
s7 = [p("The release key is the owner’s alone and never in the repository; a lost key forces every phone to reinstall, so it is kept in two places.")]
s8 = [p("Not a speed area: an update’s downtime is under a minute on the CI machines (the install job’s timings on the NFR page).")]
s9 = [p("A browser client is served by the server image, so it is always the server’s own version and needs no compatibility rule.")]
s10 = [tbl(["Test", "Proves", "Where"], [("TC-REL-01", rq("REQ-REL-01"), "a walk over N−1"), ("TC-REL-02", rq("REQ-REL-02"), prop(".github/workflows/update-rollback.yml")), ("TC-REL-03", rq("REQ-REL-03"), "contract tests against the previous image"), ("TC-REL-05", rq("REQ-REL-05"), "two builds install over each other")])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The release build refuses the debug key (F1)", "—"), ("2", "encore rollback (F2)", "the printed steps stay"), ("3", "The release workflow and its check", "manual releases")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "The key is lost.", "Two copies, checked at each release by signing a test file.")])]
decided = ["<b>A release build without the key fails</b> instead of using the debug key.", "<b>Rollback is one command</b> doing the printed steps.", "<b>A release is a draft until its walk record exists.</b>"]
plain = "<p>This page is about handing out new versions: the app installs over the old one keeping everything, the server updates with one command to go back, old and new versions say what they lack, and nothing reaches anyone before it was walked.</p>"
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7), "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-REL-01": ["c-over"], "REQ-REL-02": ["f-back", "c-update", "q-update"], "REQ-REL-03": ["f-minapp", "c-older"], "REQ-REL-04": ["c-pair"], "REQ-REL-05": ["f-debug", "c-pair"], "REQ-REL-08": ["c-pair", "m-rel"], "REQ-REL-09": ["c-pair", "m-rel"]}
rc = write_td_page(area="REL", fname="td-rel.html", title="releasing", lead="One commit for the pair, one key, a rollback that is one command, and no file before its walk.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=[], touched_exists=[])
sys.exit(rc)
