from carry import *
import asbuilt

b = []
b.append(decided([
    "<strong>The Host's pages are carried from <code>docs/15</code>, <code>36</code> and the inventory</strong>; the owner has not complained about them in the words quoted in this baseline. They are PC-only (D-18): every drawing of them is a browser page, never a phone screen.",
    "<strong>Every Host action is a button AND a command, built once</strong> (D-61, <code>docs/36</code>): a table test makes the two doors equal. This is the rule that the new Host settings of other areas (REQ-DLD-05, REQ-SOC-12) must follow.",
    "<strong>W-09 (the pages the new rules change) and W-10 (password reset) are drawn and not built.</strong> They stay MISSING until approved.",
    "<strong>Two rows are added by other areas</strong>: the optional YouTube account under Advanced (REQ-DLD-05; drawing D-4) and the switch \"Friends on other servers\" (REQ-SOC-12), which is the Host's level of the three levels of consent.",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["W-01", "W-02", "W-03", "W-04", "W-05", "W-06", "W-07", "W-08", "W-09", "W-10"], {
    "W-07": "Advanced · YouTube account (REQ-DLD-05; D-4) and the switch \"Friends on other servers\" (REQ-SOC-12).",
    "W-05": "Its sibling W-11 (the Jam link page) is written by JAM (REQ-JAM-09).",
}))
b.append(h2("2. Every control"))
b.append(controls([
    ("Installer wizard: name and password, music folder, measuring, away from home, all set", "Sets the server up once; the same installation as the `encore` command makes", "W-02", "REQ-HST-02", "EXISTS"),
    ("Health: YouTube working, disk, last backup, version, yt-dlp updated, how Encore sees visitors", "Shows the server's condition; a warning or failure says what to do", "W-04", "REQ-HST-03", "EXISTS"),
    ("People and invitations: invite, revoke, remove with a reason", "Manages accounts and one-use invitation links", "—", "REQ-HST-04", "EXISTS"),
    ("Library, Away from home, Backups, Updates", "Each page: loaded, working, failed; Restore and Update are buttons with a question first", "—", "REQ-HST-05", "PARTIAL"),
    ("Settings: name and colour, feature switches, YouTube state, Advanced · YouTube account (new), Friends on other servers (new)", "Changes what the app follows; says in words when a switch cannot be honoured", "—", "REQ-HST-06, REQ-DLD-05, REQ-SOC-12", "PARTIAL"),
    ("Logs and diagnostics: a copy to send, the versions", "Shows what the server has been saying; never a secret", "—", "REQ-HST-07", "EXISTS"),
    ("Join page: valid, used, expired, app not installed, app opens", "What a browser shows for an invitation link", "—", "REQ-HST-08", "EXISTS"),
    ("Password reset page", "A link opens a page that sets a new password", "—", "REQ-HST-09", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-HST-01", "Every Host action is a button and a command", "MUST",
    "Every action a Host can take shall be one operation in the server with two doors, a button on a page and an `encore` command, and a test shall fail when a door is missing or the two disagree.",
    "PARTIAL", "(read) operations live in <code>server/encore_server/encore_server/ops/</code>; the table test is specified in <code>docs/36</code> section 1; whether it covers every operation was not checked.",
    "For every operation the route and the command give the same result, the same audit line and the same refusal sentences on a fake helper.", "Test.", "D-61; <code>docs/36</code> section 1."))
b.append(C("REQ-HST-02", "The installer wizard", "MUST",
    "The wizard shall take a person without a terminal from nothing to a working server through the pages name and password, music folder, measuring, away from home, and all set; a step that fails shall say what to do; it shall be closed against a takeover during first run.",
    "EXISTS", BUILT,
    "A clean install walks every page; a failed step shows its sentence; a second person cannot take over a half-finished setup.", "Walk (install-e2e) + tests.", "inventory W-01; <code>docs/15</code> section 2; <code>docs/36</code> (H36)."))
b.append(C("REQ-HST-03", "Health says what is wrong and what to do", "MUST",
    "The health page shall show YouTube working, disk, last backup, version, the extractor's freshness and how Encore sees visitors, with a state for all good, a warning, a failure and too early to tell.",
    "EXISTS", BUILT,
    "Each state is reached on a test server.", "Walk.", "inventory W-02; D-45; P3-34."))
b.append(C("REQ-HST-04", "People and invitations", "MUST",
    "The Host shall see every account, invite with a one-use link (a guest, another owner, or someone who can invite), revoke an invitation, and remove a person with a reason that says what is deleted and what stays.",
    "EXISTS", BUILT,
    "An invitation is made, used once, and refused the second time; removing a person deletes their account, playlists and likes and leaves the files.", "Walk + tests.", "inventory W-03; <code>docs/21</code>; REQ-SOC-13."))
b.append(C("REQ-HST-05", "Library, away from home, backups and updates", "MUST",
    "These pages shall let the Host scan the library, set how the phone reaches the server from outside, back up and restore, and update, each as a button with its question first and its progress in words; Restore and Update shall be disabled with a reason when they cannot run.",
    "PARTIAL", "(read) the pages are built; W-09 shows the new rules (Restore as a button, Updates with an Update button, the add-on list) and is marked not built. <strong>Seen on build 183 (a browser on a clean test server, 9 Dec 2026, W-04 Backups):</strong> the page offers Back up now but says \"This page cannot make a backup yet\" until a helper is installed on the server computer (<code>sudo encore helper install</code>), and says that a restore \"is a command on the server computer and never a button\"; that is the older rule and differs from W-09 and D-61. The same server's Home page lists nine status lines as plain text with no state colour beyond a small dot (see REQ-VIS-08).",
    "Each page in each state; the new W-09 states after approval.", "Walk + tests.", "inventory W-04, W-09; <code>docs/22</code>, <code>docs/35</code>, <code>docs/36</code>."))
b.append(C("REQ-HST-06", "Settings: the switches the app follows", "SHOULD",
    "The Host's settings page shall hold the server's name and colour and the feature switches the app follows; a switch the server cannot honour shall say so in words.",
    "EXISTS", BUILT,
    "A switch is changed and the app follows it at its next refresh; an unhonourable switch says why.", "Walk + test.", "inventory W-07; <code>docs/35</code>."))
b.append(C("REQ-HST-07", "Logs and diagnostics", "MUST",
    "The logs page shall show what the server has been saying, let the Host copy it to send to somebody, and show the versions; it shall never show a password, key or login link.",
    "EXISTS", BUILT,
    "A log with a sign-in in it shows no secret.", "Test + inspection.", "inventory W-08; REQ-NFR-34, 42."))
b.append(C("REQ-HST-08", "The join page", "MUST",
    "A browser that opens an invitation link shall show what to do in each case: valid, used, expired, the app is not installed (download it), the app opens.",
    "EXISTS", BUILT,
    "Each case is reached with a test invitation.", "Walk.", "inventory W-05."))
b.append(C("REQ-HST-09", "The password reset page", "SHOULD",
    "A drawn password link shall open a page that sets a new password and says when the link is dead; the server's reset exists and has no client today.",
    "MISSING", "(read) the page does not exist (inventory W-10).",
    "A valid link sets a password; a dead link shows W-05's page.", "Test + walk.", "inventory W-10; <code>docs/36</code> section 6 (P3-16); <code>docs/32</code> AC-6, AC-24."))
b.append(C("REQ-HST-10", "The web player is parked", "COULD",
    "A browser player shall later offer everything of S-10 to S-52 at class X, using the one server rulebook; nothing in this baseline builds it.",
    "MISSING", "(read) parked (P6, ADR-R42).",
    "Not before it is un-parked.", "Later.", "inventory W-06; REQ-NFR-43."))
b.append(asbuilt.kept_card("HST", 11, "admin and installer pages"))
b.append(h2("4. State table"))
b.append(states([
    ("Installer: each page, working, done, a failed step", "existing drawings of W-01", "REQ-HST-02", "linked"),
    ("Health: all good / warning / failure / too early to tell", "existing drawings of W-02", "REQ-HST-03", "linked"),
    ("People: empty / loaded / invite made / removing", "existing drawings of W-03", "REQ-HST-04", "linked"),
    ("Library, away from home, backups, updates: loaded / working / failed", "existing drawings of W-04, W-09", "REQ-HST-05", "linked"),
    ("Settings: loaded / changed / cannot be honoured", "existing drawings of W-07; the YouTube row is D-4", "REQ-HST-06", "linked"),
    ("Logs: loaded / empty / long", "existing drawings of W-08", "REQ-HST-07", "linked"),
    ("Join page: valid / used / expired / not installed / app opens", "existing drawings of W-05", "REQ-HST-08", "linked"),
    ("Password reset: valid link / done", "existing drawings of W-10", "REQ-HST-09", "linked"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-HST-01", "REQ-HST-01", "The table test over every operation (route against command)"),
    ("TC-HST-02", "REQ-HST-02", "install-e2e on a clean machine"),
    ("TC-HST-03 to 08", "REQ-HST-03 to 08", "Existing tests plus a walk of each page in a PC browser"),
    ("TC-HST-09, 10", "REQ-HST-09, 10", "After approval; later"),
]))
b.append(asbuilt.appendix("HST", "".join(b), "REQ-HST-11"))
page("req-hst.html", "The Host's pages and the installer (REQ-HST)", "The Host's pages",
     "The installer wizard and the Host's admin pages",
     "The installer, the admin pages (health, people, library, backups, updates, settings, logs), the join page and the reset page. PC-only. Carried from <code>docs/15</code>, <code>36</code> and the inventory.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Pages: <code>W-01</code> to <code>W-10</code> (<code>W-11</code> belongs to the Jam). \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("hst written")
