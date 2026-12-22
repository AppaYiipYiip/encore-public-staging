"""td-acc.html: the technical design of accounts and the owner's section (REQ-ACC): the profile menu, Your account, deleting an account,
one app with an owner section (status card, pause, the admin pages, owner notices, away from home). python td_acc.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
W = S + "web/"

faults = []
faults.append('<div class="td-fault" id="f-home-only">' + h3("F1 · Every admin route answers only on the home network (" + rq("REQ-ACC-10") + ", " + rq("REQ-ACC-12") + ": a constraint the cards do not name)") + p(
    "Each admin route depends on " + cite(S + "routes/common.py", 460, "def refuse_public(request: Request)") + ", which answers “not found” to a request that came through the away address or from a public address (" + cite(S + "routes/common.py", 464, "if is_public_request(request):") +
    "); the health route does too (" + cite(S + "routes/admin_health.py", 96, "Depends(refuse_public)") + "). So an owner’s phone away from home cannot read the status card, cannot pause, and the admin pages do not open on the away address, which " + rq("REQ-ACC-12") +
    "’s acceptance expects. <b>Design:</b> the rule stays (it is docs/15 §4’s and a security rule); the phone shows the last reading with its time, and what needs the owner travels as a notice, which works anywhere (2.6, 2.8).") + "</div>")
faults.append('<div class="td-fault" id="f-away">' + h3("F2 · “Set up away from home” is partly built, and a page may not show a sign-in link (" + rq("REQ-ACC-14") + ", PARTIAL)") + p(
    "The admin pages have an Away from home page (" + cite(W + "admin.js", 56, '{ id: "away", label: "Away from home"') + ") whose one action switches the address on or off (" + cite(W + "away.js", 117, '"/admin/away/on"') + ", " + cite(S + "routes/admin_helper.py", 131, "def away_on(") +
    ") for a Tailscale that is already set up, and it says why it does no more: “a sign-in link joins the computer to the network of whoever completes it, so no page is allowed to show one” (" + cite(W + "away.js", 2, "a sign-in link joins the") +
    "). <b>Design:</b> the button keeps that rule (2.9).") + "</div>")

faults.append('<div class="td-fault" id="f-device-session">' + h3("F3 · Signing a device out does not hold: the phone makes itself a new device (" + rq("REQ-ACC-03") + ", PARTIAL; walk F-24)") + p(
    "<b>Seen</b> (finding F-24, 10-11 Dec 2026, build 183): the person signed the phone out from another device, the server answered 200, and the phone went on working; Sync now succeeded and the device list showed a new device made seconds later. Each sign-in at the admin pages also made a new “Browser (admin pages)” device (five rows after the walk). "
    "<b>The cause, read:</b> the server does end the device: the key is marked cancelled (" + cite(S + "routes/session.py", 157, "def revoke_device(") + ") and its next call is refused as “not signed in any more” (" + cite(S + "routes/common.py", 170, 'if why == "revoked"') + "). "
    "The phone treats any such refusal as a lost token to replace: it forgets the saved key (" + cite(A + "data/encore/encore_api.dart", 317, "deviceRefused != null") + " calls " + cite(A + "data/encore/encore_device.dart", 173, "Future<void> forget(") + ") and the next call signs in again with the password it still keeps (" +
    cite(A + "data/encore/encore_device.dart", 116, "final result = await _api.login(") + "), which makes a new device (" + cite(S + "routes/session.py", 87, "device_id, device_token = issue_device(") + "). Its ordinary calls also carry the music-server login in the address, which the server accepts with no device at all (" + cite(A + "data/encore/encore_api.dart", 66, "..._auth()") + "), so a cancelled key cuts off nothing but the live channel. "
    "The admin pages sign in on every visit without ending the previous browser device (" + cite(S + "web/api.js", 58, 'deviceName: "Browser (admin pages)"') + ") and the server keeps them all. "
    "<b>The fix at the source</b> belongs to " + rq("REQ-SRV-15") + " (td-srv F1): once the phone holds only a device key, a refusal that says “revoked” (the server already tells it apart from an unknown key) ends this phone’s session in the app, with the sentence “You were signed out from another device. Sign in again.”, and never signs in by itself; only a key the server has never heard of (a restored server) may be replaced, and only by asking the person. "
    "For the admin pages: a sign-in from the same browser replaces its earlier browser device (the old token is sent as a header and cancelled in the same write) and the device list groups browsers under one line; the server also ends a browser device after 12 hours unused, as docs/36 says. "
    "<b>Tests:</b> TC-ACC-03 (a revoked key ends the app’s session and makes no new device row; a second admin sign-in leaves one browser device). <b>Rollout:</b> app and server together; a phone that still has a password keeps working until the SRV-15 change removes it.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-ACC-02", cite(A + "features/home/you_drawer.dart", 99, "Text('People')"), links(("c-menu", "2.2"))),
    ("REQ-ACC-03", cite(S + "routes/session.py", 132, "def devices(") + ", " + cite(S + "routes/people.py", 163, "def change_password("), links(("f-device-session", "F3"), ("c-account", "2.3"), ("i-acc", "4"))),
("REQ-ACC-16", cite(S + "routes/common.py", 191, "SELECT * FROM person WHERE navidrome_user = ?") + " (a person is found by their username today)", links(("c-account", "2.3"), ("i-acc", "4"))),
    ("REQ-ACC-07", cite(S + "accounts.py", 634, "def remove_person("), links(("c-delete", "2.4"), ("i-acc", "4"))),
    ("REQ-ACC-09", cite(S + "routes/common.py", 468, "def require_owner(p: Principal)"), links(("c-one", "2.5"), ("s7-acc", "7"))),
    ("REQ-ACC-10", cite(S + "routes/admin_health.py", 96, "def health("), links(("f-home-only", "F1"), ("c-card", "2.6"), ("q-card", "5.1"), ("m-line", "6.2"))),
    ("REQ-ACC-11", na("no pause exists in the keeper or the import service (searched for pause)"), links(("c-pause", "2.7"), ("d-acc", "3"), ("m-pause", "6.1"))),
    ("REQ-ACC-12", cite(S + "routes/common.py", 460, "def refuse_public"), links(("f-home-only", "F1"), ("c-admin", "2.8"))),
    ("REQ-ACC-13", cite(S + "notifications.py", 21, "KINDS = frozenset"), links(("c-notice", "2.8"), ("q-notice", "5.2"), ("d-acc", "3"))),
    ("REQ-ACC-14", cite(W + "away.js", 117, '"/admin/away/on"'), links(("f-away", "F2"), ("c-away", "2.9"))),
    ("REQ-ACC-15", cite(A + "features/settings/your_server_screen.dart", 30, "class YourServerScreen"), links(("c-card", "2.6"), ("c-pause", "2.7"), ("c-admin", "2.8"))),
    ("REQ-ACC-05", cite(S + "routes/people.py", 141, "def remove_person("), links(("c-delete", "2.4"))),
]))

s2 = [fig("dg-acc-components", "Diagram AC-1 · Accounts and the owner's section", comp("tda1", "Accounts", [
    ("The phone", 10, 330, [("drawer", "you_drawer.dart", "the profile menu", "b b-acc"), ("account", "Your account (proposed)", "name, password, devices", "b b-dash"),
                            ("yours", "YourServerScreen", "+ owner section (proposed)", "b b-warn"), ("bell", "The bell", "owner notices too", "b b-acc")]),
    ("The Encore server", 380, 330, [("me", "me, me/password, me/devices", "exist", "b b-acc"), ("health", "admin/health", "home network only", "b b-warn"),
                                     ("pause", "admin/pause (proposed)", "read live by keeper, imports", "b b-dash"), ("watch", "HealthWatch (proposed)", "owner notices", "b b-dash"),
                                     ("away", "admin/away + helper", "on/off exists", "b b-acc")]),
    ("Outside", 750, 180, [("browser", "The phone's browser", "the admin pages", "b"), ("ts", "Tailscale", "on the computer", "b")]),
], [("account", "me"), ("yours", "health"), ("yours", "pause", {"dashed": True}), ("watch", "bell", {"dashed": True}), ("away", "ts")],
    foot="dashed: proposed · orange: home network only today · Open the admin pages hands over to the phone’s browser"),
    "A person’s own account uses routes that exist; the owner’s section reads the admin routes, which answer only at home; what needs the owner arrives as a notice in the bell.")]
s2.append(anchor("c-menu", "2.2 The profile menu (" + rq("REQ-ACC-02") + ")"))
s2.append(p("The menu has its rows (" + cite(A + "features/home/you_drawer.dart", 99, "People") + ", " + cite(A + "features/home/you_drawer.dart", 107, "Jam") + ", Settings, Your server, Add account, Sign out). A row shows only when the server lists the feature word of its screen, so a row never leads nowhere; " +
            prop("Friends") + " joins, opening S-57, with a dot while a <code>friend_request</code> notice is unread (the kinds of the SRV page)."))
s2.append(anchor("c-account", "2.3 Your account (" + rq("REQ-ACC-03") + ")"))
s2.append(p("The server half exists: the name (" + cite(S + "routes/people.py", 194, "def update_me(") + "), the password (" + cite(S + "routes/people.py", 163, "def change_password(") + "), the devices (" + cite(S + "routes/session.py", 132, "def devices(") + ") and signing one out (" +
            cite(S + "routes/session.py", 157, "def revoke_device(") + "). " + prop("AccountScreen") + " (S-28) shows them: this phone first, marked “This phone”; signing out another one says “It is signed out the next time it reaches the server.” A password change signs out every other device (the server already revokes them: the SRV page, F1)."))
s2.append(p("The username change (" + rq("REQ-ACC-16") + ") goes on the same page, after the current password. It waits until every lookup goes by the person’s fixed id: today the server finds a person by their username (" + cite(S + "routes/common.py", 191, "SELECT * FROM person WHERE navidrome_user = ?") + "), so a changed username would look like a new, empty person; the phone also compares usernames to decide which playlists are the person’s."))
s2.append(anchor("c-delete", "2.4 Deleting my account (" + rq("REQ-ACC-07") + ")"))
s2.append(p(prop("DELETE me") + " with the password, after the question “Delete your account? Your playlists, likes and history on this server are deleted. The music files stay.” It reuses the removal the owner already has (" + cite(S + "accounts.py", 634, "def remove_person(") +
            "), which deletes the person, their library, history and devices and keeps the files; a person may remove themselves except the only owner (the rule of " + cite(S + "accounts.py", 642, "A server needs at least one owner.") + "). The phone then drops the profile."))
s2.append(anchor("c-one", "2.5 One app; the owner’s section (" + rq("REQ-ACC-09") + ")"))
s2.append(p("The role comes from <code>GET me</code>; the section is drawn only for <code>owner</code>, and the router refuses its paths for anybody else. Every owner action calls the routes the admin pages call, and the server refuses a member in words (" + cite(S + "routes/common.py", 470, "Only the owner of this server can do that.") + ")."))
s2.append(anchor("c-card", "2.6 The status card (" + rq("REQ-ACC-10") + ", " + rq("REQ-ACC-15") + ")"))
s2.append(tbl(["Line (order of the card)", "From the health facts (" + cite(S + "routes/admin_health.py", 50, "def collect(svc: Services)") + ")", "Needs the owner when"], [
    ("1 · The music server", "<code>music_answers</code>", "it does not answer"),
    ("2 · Songs from the web", "<code>youtube_state</code>, <code>tools_degraded</code>", "refused or the tool is degraded (resting is not: it comes back by itself)"),
    ("3 · Free space", "<code>free_bytes</code>, <code>floor_bytes</code> (" + cite(S + "config.py", 152, "ENCORE_MIN_FREE_GB") + "), “room for about N songs”", "below the floor (see the disagreement on 5 GB / 5 %)"),
    ("4 · The last backup", "the backups list (" + cite(S + "routes/admin_helper.py", 86, "def list_backups(") + ")", "failed, or none for 3 days"),
    ("5 · The version", "<code>version</code> and the update check", "an update exists"),
    ("6 · People and devices", "<code>people</code>, <code>devices</code>", "never (it informs)"),
]))
s2.append(p("Each line is a mark and a word (tick “Working”, exclamation and the words, cross “Not working”), never colour alone. The phone keeps the last answer with the time it was read (" + prop("owner_health_cache") +
            "); away from home it shows that answer and “Read at 14:02, on your home Wi-Fi” (F1)."))
s2.append(anchor("c-pause", "2.7 Pause keeping songs and imports (" + rq("REQ-ACC-11") + ")"))
s2.append(p(prop("POST admin/pause {on}") + " writes " + prop("server_state.paused_at") + "; the keeper and the import service read it before each new song (live, no restart), so new work stops within 10 s and work in flight ends normally. Before the switch: “Imports for 3 people will wait.” (the count of people with work waiting). "
            "After: Undo for 5 s; then a banner with Resume for as long as it lasts, on the phone and on the admin Home."))
s2.append(anchor("c-admin", "2.8 Open the admin pages; owner notices (" + rq("REQ-ACC-12") + ", " + rq("REQ-ACC-13") + ")") + "<span id=\"c-notice\"></span>")
s2.append(ul([
    "<b>Open the admin pages</b> opens the phone’s browser at the home address’s <code>/encore/admin</code> when the phone is on the home network; away from home it says “The admin pages open on your home Wi-Fi.” and opens nothing (F1). A member never sees it.",
    "<b>Owner notices:</b> " + prop("HealthWatch") + ", a one-minute errand on the server, compares the health lines with the last ones and, when a line starts needing the owner, adds one " + prop("server_needs_you") + " notice to each owner (the <code>dedupe</code> key is the line and its state); when the line works again the notice is marked read. The kind joins the rebuild of the notification table on the SRV page (M3), so the table is rebuilt once. A phone notification only if the owner switched on “Your server needs you” (Settings › Notifications, owner only, off by default), by the wake paths of decision A-4 (the periodic check; UnifiedPush). No secret, address or file name in the words.",
]))
s2.append(anchor("c-away", "2.9 Away from home as a button (" + rq("REQ-ACC-14") + ")"))
s2.append(p("The admin Away page keeps its switch. The one step it cannot do, signing the computer in to Tailscale, stays off every page (F2) and becomes a button <b>on the computer itself</b>: on Windows and Mac the installer’s helper opens Tailscale’s own sign-in on that computer’s screen; on a server with no screen the page says “Sign in on the server computer: run encore away setup.” (the command, the second door, D-61). Each step is said, with “about 3 minutes” until M-14 measures it. "
            "The invitation dialog’s note opens the admin Away page instead of naming the command (" + cite(A + "features/people/invite_dialog.dart", 208, "encore funnel on") + ")."))

s3 = [anchor("d-acc", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("encore.db", prop("server_state") + " (one row: paused_at INT NULL, paused_by TEXT NULL)", "NEW"),
    ("encore.db", "<code>notification</code> with " + prop("server_needs_you"), "in the SRV page’s rebuild (M3)"),
    ("phone", prop("owner_health_cache") + " (the last answer and its time)", "a settings key"),
]), p("Nothing stores a phone’s or a visitor’s address (P3-34). The health answer counts people and devices and carries a summary of address classes, never an address (" + cite(S + "routes/admin_health.py", 62, "peer_classes = [") + ").")]

s4 = [anchor("i-acc", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who"], [
    ("<code>PATCH me</code>, <code>POST me/password</code>, <code>GET me/devices</code>, <code>DELETE me/devices/{dv}</code>", "exist", "as built", "the person"),
    (prop("DELETE me"), "<code>{password}</code> → 204", "401 wrong password · 409: “A server needs at least one owner.”", "the person"),
    ("<code>GET admin/health</code>", "the lines", "404 away from home; 403 a member", "the owner, at home"),
    (prop("POST admin/pause"), "<code>{on}</code> → <code>{pausedAt, waiting}</code>", "404 away; 403 a member", "the owner, at home"),
]), h3("4.2 Live"), p("The pause and owner notices arrive as <code>notification.new</code>; the admin Home reads the pause on refresh."), h3("4.3 Outside calls"), p("None new (the update check is the HST page’s).")]

q_card = seq2("tda2", "The owner opens Your server", ["Owner", "Phone", "Encore server"], [
    ("m", 0, 1, "Your server"),
    ("alt", "on the home Wi-Fi"),
    ("m", 1, 2, "GET admin/health"),
    ("m", 2, 1, "six lines", True),
    ("self", 1, "keep with its time"),
    ("else", "away from home"),
    ("m", 1, 2, "GET admin/health"),
    ("x", 2, 1, "404 (refuse_public)"),
    ("self", 1, "the last answer, 'Read at 14:02'"),
    ("end",),
])
q_notice = seq2("tda3", "The music server stops", ["HealthWatch", "notifications", "Owner's phone", "Member's phone"], [
    ("self", 0, "every minute: the lines"),
    ("note", 0, "music server: working → not working"),
    ("m", 0, 1, "add server_needs_you to each owner (dedupe)"),
    ("m", 1, 2, "notification.new; the periodic check if closed", True),
    ("note", 3, "nothing"),
    ("alt", "it works again"),
    ("m", 0, 1, "mark the notice read"),
    ("end",),
])
s5 = [anchor("q-card", "5.1 The status card"), fig("dg-acc-card", "Diagram AC-2 · The owner opens Your server", q_card, "At home the card is read fresh; away from home the admin route says not found by design and the phone shows the last reading with its time."),
      anchor("q-notice", "5.2 An owner notice"), fig("dg-acc-notice", "Diagram AC-3 · The music server stops", q_notice, "A line that starts needing the owner makes one notice per owner, and it clears itself when the line works again.")]

m_pause = sm("tda4", "Pause", 940, 190, {
    "run": (40, 70, 170, 50, "running", "", "b b-acc"),
    "undo": (380, 70, 190, 50, "paused, Undo 5 s", "", "b b-warn"),
    "paused": (720, 70, 180, 50, "paused", "banner: Resume", "b b-warn"),
}, [
    ("run", "r", "undo", "l", "Pause (after the sentence)", {"at": (295, 64)}),
    ("undo", "r", "paused", "l", "5 s pass", {"at": (645, 64)}),
    ("undo", "b-20", "run", "b+20", "Undo", {"via": [(455, 160), (145, 160)], "at": (300, 154)}),
    ("paused", "b", "run", "b-20", "Resume", {"via": [(810, 175), (105, 175)], "at": (455, 180), "dashed": True}),
])
m_line = sm("tda5", "A status line", 940, 190, {
    "ok": (40, 70, 170, 50, "Working", "tick", "b b-acc"),
    "needs": (380, 70, 190, 50, "needs you", "exclamation + words", "b b-warn"),
    "down": (720, 70, 180, 50, "Not working", "cross + one thing to do", "b b-bad"),
}, [
    ("ok", "r", "needs", "l", "a threshold crossed", {"at": (295, 64)}),
    ("needs", "r", "down", "l", "it stops", {"at": (645, 64)}),
    ("down", "b", "ok", "b", "it works again (the notice is marked read)", {"via": [(810, 165), (125, 165)], "at": (465, 158), "dashed": True}),
])
s6 = [anchor("m-pause", "6.1 Pause"), fig("dg-acc-sm-pause", "Diagram AC-4 · Pause", m_pause, "A pause can be undone for 5 seconds, then stays visible with Resume until it is lifted."),
      anchor("m-line", "6.2 A status line"), fig("dg-acc-sm-line", "Diagram AC-5 · A status line", m_line, "Each line moves between three states with a mark and a word; leaving “needs you” clears the notice.")]

s7 = [anchor("s7-acc", "7.1 Rules"), tbl(["Question", "Answer"], [
    ("Roles", "The owner section is drawn for the owner only and every route checks the role (" + cite(S + "routes/common.py", 468, "def require_owner") + "); a member’s link to it is refused."),
    ("Home network only", "Admin routes stay home-only (F1); the card says when it was read; owner notices travel anywhere and carry no secret, address or file name."),
    ("Deleting", "Asks for the password; deletes the person’s library, history and devices; the files stay; the only owner cannot."),
    ("Privacy (P3-34)", "No phone, visitor or public address, prefix or hash is stored; the device list shows names and last-seen times, and the class of the last address only, as built."),
])]

s8 = [tbl(["Operation", "Budget", "Measured"], [
    ("The status card at home", "S · within 2 s (" + rq("REQ-NFR-18") + ")", "—"),
    ("Pause takes effect", "within 10 s", "TC-ACC-11"),
    ("An owner notice", "within 5 minutes (the card); one minute of watching plus the periodic check", "TC-ACC-13"),
])]

s9 = [ul(["The admin pages are the browser client of the owner’s section: the same routes, the same six lines (W-02)."])]

s10 = [anchor("t-acc", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-ACC-02", rq("REQ-ACC-02"), "rows by feature word; Friends", cite("app/test/features/you_drawer_test.dart")),
    ("TC-ACC-03", rq("REQ-ACC-03"), "the three edits; another device signed out at its next contact, and the signed-out phone makes no new device (F3)", prop(T + "test_my_devices.py")),
    ("TC-ACC-07", rq("REQ-ACC-07"), "self-deletion; the only owner refused", prop(T + "test_delete_me.py")),
    ("TC-ACC-10/15", rq("REQ-ACC-10") + ", " + rq("REQ-ACC-15"), "six lines in order; away shows the cache", prop("app/test/features/owner_section_test.dart")),
    ("TC-ACC-11", rq("REQ-ACC-11"), "the keeper and imports stop within 10 s; Undo", prop(T + "test_pause.py")),
    ("TC-ACC-13", rq("REQ-ACC-13"), "one notice per owner, none for a member, cleared on recovery", prop(T + "test_health_watch.py")),
    ("TC-ACC-14", rq("REQ-ACC-14"), "the button and the command end in the same state", "walk"),
])]

s11 = [anchor("o-acc", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "Your account; the menu; Friends", "the previous build"),
    ("2", "The owner section: card, Open the admin pages", "the previous build"),
    ("3", "Pause (server, then the phone)", "the image back"),
    ("4", "HealthWatch and owner notices (with the SRV rebuild)", "the image back"),
    ("5", "Away: the helper’s sign-in on the computer; the invitation’s link", "the previous build"),
    ("6", "Deleting my account", "the image back"),
])]

s12 = [anchor("r-acc", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "An owner away from home may expect fresh lines.", "The time on the card; owner notices cover what needs them."),
    ("R2", "A helper opening a sign-in on a computer someone else uses.", "Only the installer’s helper, only on the computer, only after the owner pressed the button."),
])]

disagree = [
]

decided = [
    "<b>Admin routes stay home-network only</b>; the phone shows the last reading with its time away from home.",
    "<b>Owner notices are one new kind, added in the SRV page’s single rebuild of the table.</b>",
    "<b>Pause is one row read live by the keeper and imports</b>, with Undo 5 s and a Resume banner.",
    "<b>The Tailscale sign-in is a button on the computer, never on a page</b>; the command stays the second door.",
    "<b>Deleting an account reuses the owner’s removal</b>, allowed for oneself except the only owner.",
]

plain = ("<p>This page is about your account and what the owner sees in the app. A person can already change their name and password and sign out a device on the server; the app needs the screen. "
         "For the owner, the app gets a short status card (six lines), a Pause switch, a link to the admin pages and notices when the server needs them. One thing the cards do not say: the admin parts only answer on the home Wi-Fi, on purpose; "
         "away from home the app shows the last reading and the notices still arrive. Setting up “away from home” partly exists; the sign-in to Tailscale stays on the server computer for safety.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-ACC-02": ["c-menu"], "REQ-ACC-03": ["f-device-session", "c-account", "i-acc"], "REQ-ACC-16": ["c-account", "i-acc"], "REQ-ACC-07": ["c-delete", "i-acc"], "REQ-ACC-09": ["c-one", "s7-acc"],
           "REQ-ACC-10": ["f-home-only", "c-card", "q-card", "m-line"], "REQ-ACC-11": ["c-pause", "d-acc", "m-pause"], "REQ-ACC-12": ["f-home-only", "c-admin"],
           "REQ-ACC-13": ["c-notice", "q-notice", "d-acc"], "REQ-ACC-14": ["f-away", "c-away"], "REQ-ACC-15": ["c-card", "c-pause", "c-admin"], "REQ-ACC-05": ["c-delete"]}
rc = write_td_page(area="ACC", fname="td-acc.html", title="accounts and the owner’s section", lead="Your account, deleting it, and one app with an owner section: status, pause, the admin pages, notices, and away from home.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-ACC-05"])
sys.exit(rc)
