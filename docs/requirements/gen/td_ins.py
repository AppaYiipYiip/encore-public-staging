"""td-ins.html: the technical design of installing (REQ-INS): one resumable decision tree with two doors, every target (Linux, Docker
hosts, a ready image, Windows unsigned, Raspberry Pi), coming from Plex or Navidrome, the cards and their dependencies, Soulseek, the
progress page, and the YouTube sign-in. python td_ins.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
IN = "server/encore_server/deploy/install.sh"
AD = S + "addons/"

faults = []
faults.append('<div class="td-fault" id="f-needs">' + h3("F1 · A choice that depends on another blocks instead of following (" + rq("REQ-INS-16") + ")") + p(
    "The add-on model already has the field the cards need (" + cite(AD + "model.py", 33, "needs: tuple[str, ...] = ()") + ") and two add-ons use it (" + cite(AD + "album_pass.py", 15, 'needs=("catalogue",)') + ", " + cite(AD + "federation.py", 15, 'needs=("away",)') +
    "). Switching a parent off is refused: “Turn off X first: it needs Y.” (" + cite(S + "ops/addon.py", 63, "if addon.id in other.needs", 65) + "); the card wants the child switched off with it and hidden. The higher-quality add-on does not name Soulseek as its need, and there is no Soulseek or age-restricted add-on yet.") + "</div>")
faults.append('<div class="td-fault" id="f-arch">' + h3("F2 · Only 64-bit Intel or AMD Linux installs (" + rq("REQ-INS-03") + ", 04, 05, 06)") + p(
    "The installer refuses every other machine in a sentence (" + cite(IN, 133, 'case "$(uname -m)" in', 135) + "); there is no image for a hypervisor, no Windows program and no ARM image.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. iOS stays Later (D-79). The Windows program is not signed with a bought certificate (D-86, R-71).")]
s1.append(covered_table([
    ("REQ-INS-01", cite(IN, 161, "The first install writes this before its settings file"), links(("c-tree", "2.2"), ("m-step", "6.1"))),
    ("REQ-INS-02", cite(IN, 5, "--yes --owner NAME"), links(("c-doors", "2.3"))),
    ("REQ-INS-03", cite(IN, 133, 'case "$(uname -m)" in'), links(("f-arch", "F2"), ("c-targets", "2.4"))),
    ("REQ-INS-04", na("no ready image for a hypervisor exists yet"), links(("c-targets", "2.4"))),
    ("REQ-INS-05", na("nothing exists for Windows yet (D-58: Later)"), links(("c-targets", "2.4"), ("q-win", "5.1"))),
    ("REQ-INS-06", cite(IN, 135, "64-bit Intel or AMD"), links(("c-targets", "2.4"))),
    ("REQ-INS-07", na("the installer has no Plex question"), links(("c-from", "2.5"))),
    ("REQ-INS-08", cite(AD + "music_server.py", 1, "The add-on `music-server`"), links(("c-from", "2.5"))),
    ("REQ-INS-09", na("there is no Soulseek add-on in addons/"), links(("c-soulseek", "2.7"))),
    ("REQ-INS-10", na("there is no Soulseek add-on in addons/"), links(("c-soulseek", "2.7"))),
    ("REQ-INS-11", cite(AD + "lossless.py", 1, "The add-on `lossless`"), links(("c-soulseek", "2.7"))),
    ("REQ-INS-12", cite(AD + "model.py", 40, "feature: str | None = None"), links(("c-cards", "2.6"))),
    ("REQ-INS-13", cite(IN, 150, "No internet connection"), links(("c-tree", "2.2"))),
    ("REQ-INS-14", cite(IN, 7, "Running it again is safe"), links(("c-doors", "2.3"))),
    ("REQ-INS-15", cite(AD + "model.py", 33, "needs"), links(("c-cards", "2.6"), ("m-card", "6.2"))),
    ("REQ-INS-16", cite(S + "ops/addon.py", 63, "other.needs"), links(("f-needs", "F1"), ("c-cards", "2.6"), ("m-card", "6.2"))),
    ("REQ-INS-17", na("the command door prints lines; the page that watches is drawn, not built"), links(("c-progress", "2.8"))),
    ("REQ-INS-18", na("there is no page that watches an install"), links(("c-progress", "2.8"))),
    ("REQ-INS-19", na("there is no Soulseek add-on in addons/"), links(("c-soulseek", "2.7"))),
    ("REQ-INS-20", cite(S + "sources/youtube/lean.py", 299, "def _extractor(self, cookiefile"), links(("c-signin", "2.9"), ("q-signin", "5.2"))),
    ("REQ-INS-21", cite(S + "sources/youtube/lean.py", 299, "cookiefile"), links(("c-signin", "2.9"), ("q-signin", "5.2"), ("d-ins", "3"))),
]))

s2 = [fig("dg-ins-components", "Diagram IN-1 · Installing", comp("tdin1", "Installing", [
    ("Doors", 10, 320, [("sh", "install.sh", "the command door; Linux amd64", "b b-acc"), ("wiz", "setup pages (W-01)", "the button door", "b b-acc"),
                        ("win", "Windows program (proposed)", "unsigned; walls in words", "b b-dash"), ("img", "VM / Pi images (proposed)", "first start makes its secrets", "b b-dash")]),
    ("The Encore server", 370, 330, [("addons", "addons/ (model, needs)", "one table for both doors", "b b-warn"), ("setup", "routes/setup.py", "first run, setup code", "b b-acc"),
                                     ("signin", "sign-in window (proposed)", "a browser fetched only when on", "b b-dash")]),
    ("Beside it", 740, 190, [("nd", "Navidrome", "installed or the person's own", "b"), ("slskd", "slskd (proposed)", "asked by Encore directly", "b b-dash")]),
], [("sh", "addons"), ("wiz", "setup"), ("win", "sh", {"dashed": True}), ("addons", "nd"), ("addons", "slskd", {"dashed": True})], foot="dashed: proposed · orange: what changes"),
    "Two doors read one table of add-ons; every target ends in the same containers.")]
s2.append(anchor("c-tree", "2.2 One decision tree, resumable, with sentences and times (" + rq("REQ-INS-01") + ", " + rq("REQ-INS-13") + ")"))
s2.append(ul([
    "The order: where it runs → page 0 (the basics: the music folder, the music server Encore installs or one the person runs) → page 1 and page 2 of cards (2.6) → install → the owner’s account (the setup code, as built: " + cite(S + "routes/setup.py", 58, "def setup_state(") + "). Every question has a default so Continue always works; every one but “where it runs” is answerable later on the admin pages.",
    "Resume: the installer already writes a marker before its settings and removes it when the owner exists (" + cite(IN, 161, "The first install writes this") + "). It becomes a step journal " + prop("/var/lib/encore/install-steps") + " (one line per finished step); a run finds the last finished step and continues there; the button door reads the same journal.",
    "Each wall already has a sentence with the fix in the command door (" + cite(IN, 150, "No internet connection: check the cable or the Wi-Fi and run the same line again.") + ", " + cite(IN, 154, "Something else already uses port") + "); the table of walls is shared by both doors, and the first screen says “about N minutes” from measurement M-14.",
]))
s2.append(anchor("c-doors", "2.3 Two doors, and updating, removing, moving (" + rq("REQ-INS-02") + ", " + rq("REQ-INS-14") + ")"))
s2.append(p("One table, " + prop("install/questions.py") + ", lists each question with its page, its flag (for example <code>--with youtube --without lyrics</code>, <code>--music-dir</code>, <code>--owner</code>, which exists: " + cite(IN, 5, "--yes --owner NAME") +
            "), its default and its refusal sentences; the setup pages and <code>install.sh --help</code> are generated from it, and " + prop(T + "test_install_doors.py") + " fails when a door lacks a question. <code>encore update</code>, <code>encore uninstall</code> and <code>encore move</code> are operations of the HST page’s registry, each with its button; uninstall says what it kept (the data folder, the backups) and never touches the music folder or a music server the person already ran."))
s2.append(anchor("c-targets", "2.4 Every target (" + rq("REQ-INS-03") + ", 04, 05, 06)"))
s2.append(tbl(["Target", "Door", "Design"], [
    ("Linux amd64", cite(IN) + ", the setup pages", "as built"),
    ("A machine that runs containers (NAS, Unraid, TrueNAS, Synology)", "the documented compose file (" + cite("server/encore_server/deploy/compose.yaml", 110, "ENCORE_PORT") + ") with its variables listed", "the same image; the installer’s questions become variables"),
    ("A hypervisor", "a ready image (" + prop("encore-appliance.qcow2") + ", and an OVA)", "Debian with Docker and the image; no secret inside: the first start makes the setup code, the keys and the database, and prints the link on the console"),
    ("Windows 11", prop("EncoreSetup.exe") + ", <b>not signed</b> (D-86)", "the download page draws Windows’ warning and says why it appears and what to click (More info, then Run anyway); the free open-source signing of R-71 is applied for when the program exists. Walls in words: virtualisation off, edition, WSL 2, Docker Desktop, 8 GB; each changed only after a yes; then, each after a yes: no sleep on power, start with Windows, home network through the firewall. Docker Desktop’s terms are shown as they are that day; the alternative weighed (an engine inside a WSL distribution) is named."),
    ("Raspberry Pi 4/5, 4 GB, 64-bit", "the same image written to a card, or " + cite(IN), "after ARM images exist (P3-17): the architecture check accepts <code>aarch64</code>, refuses 32-bit in a sentence, and says the music belongs on a USB disk"),
    ("iOS", "—", "Later (D-79)"),
]))
s2.append(anchor("c-from", "2.5 Coming from Plex or an existing Navidrome (" + rq("REQ-INS-07") + ", " + rq("REQ-INS-08") + ")"))
s2.append(ul([
    "<b>Plex:</b> Encore’s music folder points at the folder Plex reads, mounted read-only except the one folder Encore owns; playlists come from M3U files the person exports (the page says how, since Plex has no export of its own, R-32) through the import of the IMP page; one sentence says ratings, play counts and history stay in Plex.",
    "<b>An existing Navidrome</b> (the <code>music-server</code> add-on, state “yours”: " + cite(AD + "music_server.py", 1, "music-server") + "): the address and an administrator’s login are checked (version, login, song count, that the Encore folder is reachable); nothing it holds is changed beyond Encore’s folder; uninstall leaves it as it was.",
]))
s2.append(anchor("c-cards", "2.6 The cards and what depends on what (" + rq("REQ-INS-12") + ", 15, 16)"))
s2.append(tbl(["Card (add-on id)", "Page", "Default", "Shown only when (<code>needs</code>)", "Read first"], [
    ("Songs from YouTube (<code>youtube</code>)", "1", "on", "—", "no"),
    ("Age-restricted songs, 18+ (" + prop("youtube-age") + ")", "1", "off", "<code>youtube</code>", "yes (D-84)"),
    ("Songs from Soulseek (" + prop("soulseek") + ")", "1", "off", "—", "yes"),
    ("Higher quality first, FLAC (<code>lossless</code>)", "1", "off", "<code>soulseek</code> (added to its needs)", "its cost first"),
    ("Pictures and search (<code>catalogue</code>)", "1", "on", "—", "no"),
    ("Real albums (<code>album-pass</code>)", "1", "on", "<code>catalogue</code> (exists)", "yes (a stamp is permanent until the SRV page’s undo)"),
    ("Lyrics from the internet (<code>lyrics</code>)", "1", "on", "—", "no"),
    ("Away from home (<code>away</code>)", "2", "off until set up", "—", "no"),
    ("Friends on other servers (<code>federation</code>)", "2", "off", "<code>away</code> (exists)", "no; “Not built yet” until P4-09"),
    ("Backups, Update by itself, Suggestions", "2", "on, off, on", "—", "no"),
    ("The music server’s own web page (<code>music-web-page</code>)", "2, folded", "off", "the folded part is opened", "yes"),
]))
s2.append(p("<b>The rule change in one place</b> (" + cite(S + "ops/addon.py", 63, "other.needs") + "): switching a parent off switches its children off in the same operation and says so (“Real albums is switched off too.”), instead of refusing; a child is drawn only under a parent that is on, never greyed. The same table drives the pages, the command’s <code>--with</code>/<code>--without</code> and the admin Add-ons page; the app draws only the features the server lists (<code>GET info</code>). The foot of page 2 says the cost (“About 6 minutes, 2.1 GB”)."))
s2.append(anchor("c-soulseek", "2.7 Soulseek, said before the yes (" + rq("REQ-INS-09") + ", 10, 11, 19)"))
s2.append(ul([
    "<b>Read first</b> (" + rq("REQ-INS-19") + "): an account with a name and password; Soulseek’s terms require 18 or older; slskd puts a person who shares less than one folder into a low-priority group by default; what the law may say where the person lives; that an obscure album may find nothing. Only an explicit Yes turns it on.",
    "<b>One choice sets up one container</b>, decided (A-9, D-88): slskd beside Encore, its configuration written by the installer, the download folder inside Encore’s folder; <b>Encore asks slskd directly</b>, with no Lidarr or Soularr installed by Encore (Lidarr’s metadata service was broken for weeks in mid-2025, R-78). It upgrades kept songs first, then serves requests. It shares nothing by default; one folder is offered.",
    "<b>The port</b> 50300 is not published (P4-04): “Soulseek works without it, with fewer sources.” After start, a connection test says one of three things: connected; connected with the port closed; not connected (with the one thing to check). The router is never touched.",
    "<b>FLAC</b>: before the switch, the free space and the cost (a four-minute song about 20–30 MB against about 10 MB at 320 kbps); prefers lossless when offered, falls back to the best lossy.",
]))
s2.append(anchor("c-progress", "2.8 Watching the install (" + rq("REQ-INS-17") + ", " + rq("REQ-INS-18") + ")"))
s2.append(p("The page lists the real stages from the step journal (checking the computer, getting Encore, the music server, each chosen add-on, opening the first-run page), each done, now or waiting; a small motion on the current one (a pulse, still under “reduce motion”); one sentence of what it does; a percent only when a download size is known; “about N minutes” after 10 s; Stop where stopping is safe; Keep going in the background. Never a bar that moves by time alone."))
s2.append(anchor("c-signin", "2.9 Age-restricted songs: the sign-in on the server (" + rq("REQ-INS-20") + ", " + rq("REQ-INS-21") + ")"))
s2.append(ul([
    "The risk text first (a Google account you do not care about; it may be locked; never your main account; kept on this computer only; deletable any time).",
    "“I understand, open the sign-in window” starts " + prop("encore-signin") + ", a small browser component fetched only when the add-on is switched on, running on the server computer and shown inside the admin page to the signed-in Host only (home network: the admin rule of the ACC page). The Host signs in by hand; at Done the window closes.",
    "Encore keeps only the youtube.com cookies in " + prop("secrets/youtube-signin") + ", readable by Encore alone, <b>left out of backups, logs and every answer</b> (the same file the DLD page uses), deletes the browser profile, and hands the file to the extractor’s hook (" + cite(S + "sources/youtube/lean.py", 299, "cookiefile") + "). Switching off deletes the file and the component.",
    "The fallback (Advanced): a cookies file, by the page or " + prop("encore youtube-cookies import FILE") + ", same text and storage.",
    "Who may play these: the Host; members only person by person (off by default: a member may be a minor). Downloads with the sign-in wait 5 to 10 s between each.",
]))

s3 = [anchor("d-ins", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("computer", prop("/var/lib/encore/install-steps"), "the step journal"),
    ("data folder", prop("secrets/youtube-signin"), "mode 600, not in backups"),
    ("addons", "<code>lossless.needs</code> += <code>soulseek</code>; new " + prop("soulseek") + ", " + prop("youtube-age"), "the add-on table"),
    ("encore.db", "person setting " + prop("mayPlayAgeRestricted"), "NEW column, default 0"),
]), p("No phone, visitor or public address is stored by the installer or the sign-in (P3-34); the install log holds no secret, as built (" + cite(IN, 8, "nothing secret is printed or logged") + ").")]
s4 = [anchor("i-ins", "4.1 Interfaces"), tbl(["Interface", "What"], [
    ("<code>PUT admin/addons/{id}</code> (exists)", "now cascades to children and answers <code>{changed: [ids]}</code>"),
    (prop("POST admin/youtube-signin/window") + " · " + prop("POST …/done") + " · " + prop("DELETE admin/youtube-signin"), "open the window, keep the cookies, delete"),
    ("<code>install.sh --with ID --without ID</code>", "the same table"),
]), h3("Outside calls"), p("Docker’s registry and GitHub releases (downloads), Soulseek’s network (only when on), Google’s sign-in page inside the window (only when the Host opens it).")]
q_win = seq2("tdin2", "Installing on a Windows laptop", ["Person", "EncoreSetup.exe", "Windows"], [
    ("m", 0, 2, "opens the downloaded program"),
    ("m", 2, 0, "SmartScreen: unknown publisher", True),
    ("note", 0, "the download page drew this: More info, Run anyway"),
    ("m", 0, 1, "Run anyway"),
    ("self", 1, "walls: virtualisation, WSL 2, Docker Desktop, 8 GB"),
    ("alt", "a wall"),
    ("m", 1, 0, "the sentence and the fix; change only after a yes", True),
    ("end",),
    ("m", 1, 0, "no sleep on power? start with Windows? home network?", True),
])
q_signin = seq2("tdin3", "The age-restricted sign-in", ["Host", "Admin page", "Encore server", "sign-in window"], [
    ("m", 0, 1, "reads the risk text; I understand"),
    ("m", 1, 2, "POST admin/youtube-signin/window"),
    ("m", 2, 3, "start the component (home network, Host only)"),
    ("m", 0, 3, "signs in by hand"),
    ("m", 0, 1, "Done"),
    ("m", 2, 3, "take youtube.com cookies; close; delete profile"),
    ("self", 2, "secrets/ (not in backups); clear age memories"),
])
s5 = [anchor("q-win", "5.1 Windows"), fig("dg-ins-win", "Diagram IN-2 · Installing on a Windows laptop", q_win, "The unsigned program’s warning is expected and drawn; each wall is a sentence and changes nothing without a yes."),
      anchor("q-signin", "5.2 The sign-in"), fig("dg-ins-signin", "Diagram IN-3 · The age-restricted sign-in", q_signin, "The Host signs in by hand in a window on the server; only the cookies are kept, never in a backup.")]
m_step = sm("tdin4", "An install step", 940, 180, {
    "wait": (40, 60, 160, 50, "waiting", "", "b"),
    "now": (380, 60, 180, 50, "now", "motion; one sentence", "b b-info"),
    "done": (720, 60, 160, 50, "done", "written to the journal", "b b-acc"),
}, [
    ("wait", "r", "now", "l", "its turn", {"at": (290, 54)}),
    ("now", "r", "done", "l", "finished", {"at": (640, 54)}),
    ("now", "b", "wait", "b", "power lost: the next run starts here", {"via": [(470, 150), (120, 150)], "at": (295, 144), "dashed": True}),
])
m_card = sm("tdin5", "A card with a parent", 940, 190, {
    "hidden": (40, 70, 170, 50, "not shown", "parent off", "b"),
    "off": (380, 70, 170, 50, "shown, off", "", "b"),
    "on": (720, 70, 170, 50, "on", "after Read first: Yes", "b b-acc"),
}, [
    ("hidden", "r", "off", "l", "parent switched on", {"at": (295, 64)}),
    ("off", "r", "on", "l", "Yes in its risk text", {"at": (635, 64)}),
    ("on", "b", "hidden", "b", "parent switched off: this goes off too", {"via": [(805, 165), (125, 165)], "at": (465, 158), "dashed": True}),
])
s6 = [anchor("m-step", "6.1 A step"), fig("dg-ins-sm-step", "Diagram IN-4 · An install step", m_step, "A step is done only when written to the journal; a cut run resumes at the first unfinished step."),
      anchor("m-card", "6.2 A dependent card"), fig("dg-ins-sm-card", "Diagram IN-5 · A card with a parent", m_card, "A child appears under its parent and follows it off.")]
s7 = [tbl(["Question", "Answer"], [
    ("Unsigned program", "Said and drawn on the download page; the program’s checksum is published beside it."),
    ("Images", "No secret inside an image; each machine makes its own at first start."),
    ("The sign-in", "Host only, home network, cookies only, never in a backup, log or answer; members need the Host’s per-person yes."),
    ("Soulseek", "Off by default; no port published; the router is never touched."),
    ("Privacy (P3-34)", "No phone, visitor or public address is stored."),
])]
s8 = [tbl(["Operation", "Budget", "Measured"], [("Each branch of the tree", "“about N minutes”, J", "M-14 per target"), ("The sign-in window", "opens within 10 s once fetched", "—")])]
s9 = [ul(["The button door is a browser page (the setup pages); its widths follow the HST page (" + rq("REQ-HST-14") + ")."])]
s10 = [anchor("t-ins", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-INS-01", rq("REQ-INS-01"), "interrupted after each step, the same result", cite("server/encore_server/tests/e2e/install_e2e.sh")),
    ("TC-INS-02", rq("REQ-INS-02"), "no question missing from a door", prop(T + "test_install_doors.py")),
    ("TC-INS-16", rq("REQ-INS-16"), "cascade off; children hidden", cite(T + "test_addons.py")),
    ("TC-INS-21", rq("REQ-INS-21"), "cookies absent from a backup and every answer", prop(T + "test_youtube_signin.py")),
    ("TC-INS-05", rq("REQ-INS-05"), "Windows walks, Pro and Home", "walk"),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The needs cascade and the two pages of cards", "the previous image"), ("2", "Step journal, progress page", "the previous installer"),
                                   ("3", "Soulseek set; FLAC", "the add-on off"), ("4", "The sign-in window", "the add-on off deletes it"), ("5", "Images; then Windows; then Pi, each in its turn (D-58)", "—")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Google refuses the sign-in in the server’s window.", "The page says so and offers the cookies file (the card’s fallback)."),
                                                 ("R2", "Windows Home cannot run the containers.", "R-30 settled on a clean Home machine before the program is built.")])]
decided = ["<b>The `needs` field drives the cards</b>, and switching a parent off now switches its children off instead of refusing.",
           "<b>The step journal replaces the single marker</b>, read by both doors.",
           "<b>The sign-in cookies live in secrets/, never in a backup</b>, the same file the DLD page uses.",
           "<b>The Windows program ships unsigned</b> with its warning drawn on the download page."]
plain = ("<p>This page is about installing. The command installer exists for 64-bit Linux and is safe to run again. The design adds one shared list of questions for the command and the pages, a journal so a cut install continues, "
         "a ready image for virtual machines, a Windows program (not signed, because nothing is bought: Windows will warn, and the download page shows what to click), and a Raspberry Pi path. "
         "The choices are cards on two pages; a choice that needs another appears under it and switches off with it. Soulseek and age-restricted YouTube songs each say their risks before the yes.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["c-tree", "m-step"], "02": ["c-doors"], "03": ["f-arch", "c-targets"], "04": ["c-targets"], "05": ["c-targets", "q-win"], "06": ["c-targets"], "07": ["c-from"], "08": ["c-from"],
     "09": ["c-soulseek"], "10": ["c-soulseek"], "11": ["c-soulseek"], "12": ["c-cards"], "13": ["c-tree"], "14": ["c-doors"], "15": ["c-cards", "m-card"], "16": ["f-needs", "c-cards", "m-card"],
     "17": ["c-progress"], "18": ["c-progress"], "19": ["c-soulseek"], "20": ["c-signin", "q-signin"], "21": ["c-signin", "q-signin", "d-ins"]}
entries = {"REQ-INS-" + k: v for k, v in E.items()}
rc = write_td_page(area="INS", fname="td-ins.html", title="installing", lead="One resumable tree with two doors, every target, the cards and their dependencies, Soulseek, the progress page and the YouTube sign-in.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=[], touched_exists=[])
sys.exit(rc)
