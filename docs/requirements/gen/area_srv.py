from carry import *
import cards_new

b = []
b.append(decided([
    "<strong>This area has no screens.</strong> It holds what the server must do and guarantee so that every screen's requirement can be met: the API, the live channel, data, security, the sources, keeping songs, and operations. Most of it is already specified in <code>docs/17</code>, <code>18</code>, <code>21</code>, <code>22</code>, <code>24</code> and the non-functional requirements; each card carries a rule and points to where it is specified.",
    "<strong>New server work follows from the owner's requests of 9 Dec 2026</strong>: friends and visibility (REQ-SOC), profile pictures (REQ-SOC-10), the server-to-server channel for friends (REQ-SOC-07, 12), invitation events (REQ-JAM-18). They are cards here too, so that the server's part is written, not implied.",
    "<strong>The server is not blamed for any reported defect in this baseline.</strong> The owner's two reports about downloads and starting are on the phone (REQ-DLD, REQ-PLR); the server's part there is that it remembers a refusal for seven days and does not retry by itself (REQ-SRV-06).",
]))
b.append(h2("1. Requirements"))
b.append(C("REQ-SRV-01", "One rulebook for every client", "MUST",
    "Every client (the phone now, a browser, a television or an iPhone later) shall use the one API of <code>docs/17</code>; a client carries a request id that appears in the server's log.",
    "PARTIAL", "(read 10 Dec 2026) one API serves the phone (<code>server/encore_server/encore_server/api.py</code>) and the server reads, makes and logs a request id (<code>server/encore_server/encore_server/request_id.py:6</code>); the phone sends none (nothing under <code>app/lib</code>), so the acceptance below holds only once REQ-SRV-14's app half exists.",
    "A request from the phone is found in the server's log by its id.", "Test.", "<code>docs/17</code>; REQ-NFR-42, 43."))
b.append(C("REQ-SRV-02", "A live channel with the same rules for everything", "MUST",
    "Changes (a like, a playlist edit, a position, a Jam press, an invitation) shall reach a person's other devices through the live channel, within the numbers of REQ-NFR-08 to 11, and a lost connection shall catch up by sync, never lose an edit.",
    "EXISTS", "(read) <code>live.py</code>, <code>jam_live.py</code>.",
    "A change on one device shows on a second within the numbers; killing the app and rebooting loses no offline edit.", "Test + measurement.", "<code>docs/17</code>; REQ-NFR-08 to 11, 16."))
b.append(C("REQ-SRV-03", "Data changes are additive and backed up", "MUST",
    "A change to the database shall be a numbered migration that is additive, shall run after an automatic backup, and shall be undone by restoring it.",
    "EXISTS", "(read) <code>migration.py</code>, <code>migrations/</code>.",
    "Migrating a copy of the owner's data forward and restoring it gives the same data.", "Test on a copy; never on the live server without a rehearsal, a backup and a snapshot.", "<code>docs/18</code>; REQ-NFR-41; the rule of 4 Dec 2026 about the owner's data."))
b.append(C("REQ-SRV-04", "Roles are enforced on every route", "MUST",
    "Every route shall check the caller's role (Host, listener, guest) as <code>docs/21</code> says; a route test shall exist for each role and for a caller with no session.",
    "EXISTS", "(read) <code>auth.py</code>, <code>identity.py</code>; coverage by role was not audited.",
    "A table of routes by role: each cell is tested and refuses with a sentence.", "Test.", "<code>docs/21</code> sections 2 to 4; REQ-NFR-32."))
b.append(P("REQ-SRV-05", "Profile content is released only by the owner's setting", "MUST",
    "A route that returns a person's profile, their listening, their top artists or a playlist shall return only what that person's visibility setting (REQ-SOC-06) allows for the caller's relation (the person, a friend, someone on this server, a friend of another server), and nothing for a stranger.",
    "MISSING", "(read) no visibility setting exists. <strong>Comes with Friends (REQ-SOC): it is not built now and does not hold up the friend build.</strong>",
    "A table of every route that returns profile content by relation: each cell shows exactly what the setting allows; changing a setting changes the cell on the next request.", "Test (route tests per relation).",
    "Follows from the owner's request that profiles have private parts (9 Dec 2026); the table is the advisor's way to make the rule checkable."))
b.append(C("REQ-SRV-06", "The YouTube source is paced and remembers refusals", "MUST",
    "Look-ups at YouTube shall be paced at 3 to 8 seconds on average (4 by default), back off when YouTube refuses, and a refusal the source answered (not found, removed, age-restricted) shall be remembered for seven days and never retried by a background sweep.",
    "EXISTS", "(read) <code>missing.py</code> and the source code; the default pace and the window are specified in D-67 and N-13.",
    "A refused song is not looked up again for seven days unless a person taps it; the pace stays inside 3 to 8 seconds.", "Test + log inspection.", "D-67; N-13 (<code>missing.py</code>); REQ-NFR-33."))
b.append(C("REQ-SRV-07", "Keeping songs is a job per request, and says what failed", "MUST",
    "Keeping a playlist's songs shall be a job that reports how many are ready, queued, keeping and failed, with a reason for each failure, and that stops by itself when everything is done or refused.",
    "EXISTS", "(read) <code>keeper/</code>, <code>keep_progress.py</code>.",
    "A playlist with a refused song ends with its failure counted and no further work.", "Test.", "<code>docs/23</code>; P2-22."))
b.append(C("REQ-SRV-08", "Operations: backup, update, restore, move", "MUST",
    "The server shall update with a rollback, keep the YouTube extractor fresh without a release, back up and restore, and move to a new computer, each as an operation with two doors (REQ-HST-01).",
    "PARTIAL", "(read 22 Dec 2026) backup and restore exist (<code>backup.py</code>, <code>encore backup / restore</code>) and <code>encore update</code> runs; going back after an update is not an operation: the update keeps the running program as the <code>before-update</code> image, writes <code>update-record.txt</code> and <code>compose.yaml.before-update</code>, and prints manual steps to go back (<code>server/encore_server/deploy/encore</code>, <code>cmd_update</code> and <code>way_back</code>); nothing rolls back by itself.",
    "A backup restores on a clean machine; an update that fails rolls back.", "Test + walk.", "<code>docs/22</code>; REQ-NFR-41."))
b.append(P("REQ-SRV-09", "Events for friends and invitations", "MUST",
    "The server shall raise live events and news items for a friend request, an accepted request, a Jam invitation and its answer, to the person concerned only, in addition to the four kinds it has (release, jam, invite_used, import_done).",
    "MISSING", "(read) <code>notifications.py</code> has the four kinds only; nothing sends a Jam invitation. <strong>Comes with Friends and the Jam invitation (REQ-SOC-04, REQ-JAM-18): not built now; it does not hold up the friend build.</strong>",
    "A request, an acceptance, an invitation and a decline each reach the right person once and nobody else.", "Test.",
    "Needed by REQ-SOC-04 and REQ-JAM-18, which are the owner's requests of 9 Dec 2026; the kinds and \"to that person only\" are the advisor's."))
b.append(P("REQ-SRV-10", "A signed channel between connected servers", "MUST",
    "Two servers shall talk only after both Hosts allowed it (off by default), only with signed requests whose keys were pinned when the friendship was made, only for the friend's profile content, a Jam's clock and song descriptions, never for a file, and a Host shall be able to cut it at once.",
    "MISSING", "(read) <code>docs/13</code> section 4 is a design; no code exists. <strong>Comes with Friends: not built now; it does not hold up the friend build. It also needs a hostile security review before any code.</strong>",
    "With the Host's switch off, the log shows no outgoing or incoming server request; with it on and a bad signature, the request is refused; no audio file crosses.", "Test (two-server rig).",
    "<code>docs/13</code> section 4 and D-69 designed it; D-78 amends its rule on profiles. The \"never a file\" and \"cut at once\" are carried, the test shape is the advisor's.",
    reuse="One channel for the Jam and for friends, not two."))
b.append(P("REQ-SRV-11", "Profile pictures are stored small", "SHOULD",
    "The server shall accept a profile picture, keep a square version of at most 256 pixels and 100 KB, serve it with a long-lived cache header, and delete it with the account.",
    "MISSING", "(read) no route. <strong>Comes with Friends (REQ-SOC-10): not built now; it does not hold up the friend build.</strong>",
    "A 12 MB photo uploaded: the stored file is at most 100 KB; deleting the account deletes the picture.", "Test.",
    "Supports REQ-SOC-10; the numbers are the advisor's."))
b.append(cards_new.srv_cards())
b.append(cards_new.gap_cards("SRV"))
b.append(p("REQ-SRV-13 has no screen of its own: the dry run is a command's report on a copy, and no Host page shows the list or an undo, so nothing is drawn."))
b.append(cards_new.more_cards("SRV"))
b.append(p("REQ-SRV-14 has no screen of its own: a request id travels with every request and is written in the server's log and error body, so nothing is drawn."))
b.append(p("REQ-SRV-15 has no screen of its own yet: it is about what the phone stores and sends, and the list of devices with a sign-out per device (S-28, area SET) is not built, so nothing is drawn."))
b.append(req("REQ-SRV-16", "A short write never waits behind a long one", "MUST", "PROPOSAL",
    "A short write (a like, a play, a Jam press, a notification) shall complete within its class's time (REQ-NFR-08 to 11) while a long job writes (an import, a merge, a backup), and shall never fail because the database is busy; the long job shall lose nothing while it gives way.",
    ("WRONG", "(read 22 Dec 2026) every write takes the one SQLite write lock: <code>server/encore_server/encore_server/db.py:42</code> waits 15 s for it and <code>:72-84</code> opens each transaction with <code>BEGIN IMMEDIATE</code>. A long transaction makes every other writer wait, and the code already expects a locked database: <code>notifications.py:64-70</code> lets a notification fail and only logs it, and <code>rehome.py:96</code> says of its transaction that every other writer waits for it. The import that locked everybody out is the recorded case (R5 no. 6)."),
    "With a deliberately long write running (an import of 10,000 songs), 100 likes, plays and Jam presses from two phones all succeed, each within its class's time; none says the database is locked; the long job's own result is complete.",
    "Test (a long write beside short writes, on a copy) + a two-phone walk during an import, <code>TC-SRV-16</code>.",
    source="The advisor, 22 Dec 2026 (R3: Server, \"a short write never waits behind a long one\"); the import that locked everybody out (R5 no. 6).",
    why="The owner and everybody else were locked out by an import; the 15 s wait is kept (R5 no. 6), so the short writes must be kept out of the long one's way instead of waiting for it.",
    reuse="The one transaction helper (<code>db.py</code>) and the import's batches.",
    ruling="The rule has to bind the long job: it writes in small batches and never holds the write lock longer than the shortest time in REQ-NFR-08 to 11 allows. Test with the real import. Drop the 30 s case. Take migrations out: they run before the server answers anybody."))
b.append(h2("2. State and test table"))
b.append(tests([
    ("TC-SRV-01 to 04, 06 to 08", "REQ-SRV-01 to 04, 06 to 08", "Existing server tests (152 test files under <code>server/encore_server</code> at the time of writing) plus the checks named in each card"),
    ("TC-SRV-05, 09, 10, 11", "REQ-SRV-05, 09, 10, 11", "New route and rig tests, owed with the areas SOC, JAM and GRP"),
    ("TC-SRV-12", "REQ-SRV-12", "Server test, two-phone walk with one phone closed, and a capture of the wake message (decision A-4 first)"),
    ("TC-SRV-13", "REQ-SRV-13", "A dry run on a copy of a library, a rule test with the incident's songs"),
    ("TC-SRV-14", "REQ-SRV-14", "A server test and a walk"),
    ("TC-SRV-15", "REQ-SRV-15", "A traffic capture on the phone and a server test of the key's hashing and cancelling"),
    ("TC-SRV-16", "REQ-SRV-16", "A long write held beside short writes on a copy; a walk during an import"),
]))
b.append(h2("3. Decision taken (A-4)"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [cards_new.A4]))
page("req-srv.html", "Server platform (REQ-SRV)", "Server platform",
     "The server: API, live channel, data, security, sources and operations",
     "What the server must do so that every screen's requirement can be met. No screens. Mostly carried from the existing documents; the new server work follows from the owner's friends and profiles requests.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> This area has no screens and so no controls table; its cards point to the document that already specifies each rule. \"Today\" means the code was read at the file named, not walked.",
     "".join(b))
print("srv written")
