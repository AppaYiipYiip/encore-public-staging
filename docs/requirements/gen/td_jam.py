"""td-jam.html: the technical design of the Jam (REQ-JAM): an empty start, one's own music paused and given back, adding with the one
Search, the page and its list, invitations to friends (also with the app closed), host rights, timing, and the ways a server is reached."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
J = A + "features/jam/"

faults = []
faults.append('<div class="td-fault" id="f-start">' + h3("F1 · A new Jam takes the phone’s queue (" + rq("REQ-JAM-01") + ", WRONG)") + p(
    "“Start a Jam” starts an empty Jam this phone hosts (" + cite(J + "jam_providers.dart", 595, "Future<void> start()") + "; nothing of this phone’s queue, playlist or current song goes in, " + cite(J + "jam_providers.dart", 594, "nothing of this phone's own queue") +
    "). The walker started a Jam, joined it and ended it on build 183 and all of that worked; the empty start itself was not tried (the card stays WRONG on the owner\u2019s word and the code). <b>Design:</b> the plain button sends no songs; a start from a song, album or playlist sends exactly that (2.2).") + "</div>")
faults.append('<div class="td-fault" id="f-search">' + h3("F2 · The Jam has its own search and its own words (" + rq("REQ-JAM-04") + ", " + rq("REQ-JAM-06") + ", WRONG)") + p(
    "“Add songs” opens the app’s one Search in adding mode (" + cite(J + "jam_screen.dart", 244, "no search of the Jam's own") + "); the song menu says “Add to Jam queue” in a Jam (" + cite(A + "features/common/queue_words.dart", 15, "String get addToQueue") + "), “Add to queue” outside (" + cite(A + "features/common/track_menu.dart", 293, "label: words.addToQueue") +
    "). <b>Design:</b> Search’s adding mode (the SRC page, 2.3) and words that say “the Jam” (2.3).") + "</div>")
faults.append('<div class="td-fault" id="f-time">' + h3("F3 · A song added and skipped to is late (" + rq("REQ-JAM-15") + ", PARTIAL: T3 3.9 s for 3 s, T4 1.5 s for 1 s, measured on the old emulator)") + p(
    "The server makes ready the two songs after the one playing (" + cite(S + "jam.py", 90, "AHEAD = 2") + "), so a song added at the end and jumped to at once is fetched only when the jump arrives. Phones keep in step by round trips on the live channel and seek above 250 ms or nudge the speed above 40 ms (" +
    cite(A + "data/jam/jam_clock.dart", 255, "this.seekAboveMs = 250", 258) + "). <b>Design:</b> make ready on add, and start every phone at a time set ahead by the server (2.6).") + "</div>")

faults.append('<div class="td-fault" id="f-ended">' + h3("F4 · “Songs from this Jam” lists songs that never sounded and misses the one added (" + rq("REQ-JAM-14") + ", WRONG; walk F-21)") + p(
    "The walk (finding F-21 of 10 Dec 2026, in the walker’s findings file on the walk branch) ended a Jam: the list held four songs the phone had failed to play before the Jam and not the song added through Add songs. <b>The causes, read.</b> "
    "The list is every entry up to where the Jam stood, plus any this phone saw as current (" + cite(J + "jam_providers.dart", 202, "List<JamEntry> get played {") + "); it never asks whether a song sounded. "
    "The Jam began with the phone’s own queue (F1), and the server skips a song every speaker said it cannot play by moving past it (" + cite(S + "jam.py", 254, "def _judge_cannot(state: State, now_ms: int) -> bool:") +
    "), so a song skipped that way is “up to where the Jam stood” and is listed. A song added at the end (" + cite(S + "jam.py", 592, 'at = len(state["queue"]) if where == "end" else state["index"] + 1') + ") that the Jam never reached is not.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. Waking a closed app follows the decision of the SRV page: decided (A-4, D-88).")]
s1.append(covered_table([
    ("REQ-JAM-01", cite(J + "jam_providers.dart", 595, "Future<void> start()"), links(("f-start", "F1"), ("c-start", "2.2"), ("q-start", "5.1"))),
    ("REQ-JAM-02", cite(J + "jam_speaker.dart", 234, "The person's own music is back"), links(("c-start", "2.2"), ("q-start", "5.1"))),
    ("REQ-JAM-03", cite(A + "app/playback_sync.dart", 325, "void onSuspensionChanged()"), links(("c-start", "2.2"), ("d-jam", "3"), ("m-own", "6.1"))),
    ("REQ-JAM-04", cite(J + "jam_screen.dart", 247, "context.go('/search');"), links(("f-search", "F2"), ("c-add", "2.3"))),
    ("REQ-JAM-05", cite(S + "jam.py", 29, 'ADD_AT = ("end", "next", "now")'), links(("c-add", "2.3"))),
    ("REQ-JAM-06", cite(A + "features/common/track_menu.dart", 293, "label: words.addToQueue"), links(("f-search", "F2"), ("c-add", "2.3"))),
    ("REQ-JAM-07", cite(A + "data/jam/jam_models.dart", 168, "required this.addedBy"), links(("c-page", "2.4"))),
    ("REQ-JAM-08", cite(J + "jam_screen.dart", 17, "class JamScreen"), links(("c-page", "2.4"))),
    ("REQ-JAM-09", cite(S + "routes/jam.py", 1, "") + " (the link page <code>GET /encore/jam/{code}</code>)", links(("c-invite", "2.5"))),
    ("REQ-JAM-10", cite(S + "jam.py", 117, 'd["plays"] and d["ready"]'), links(("c-page", "2.4"), ("m-join", "6.2"))),
    ("REQ-JAM-11", cite(J + "jam_providers.dart", 595, "Future<void> start()"), links(("c-start", "2.2"))),
    ("REQ-JAM-12", cite(S + "jam.py", 32, "HOST_ONLY = frozenset"), links(("c-rights", "2.7"), ("i-jam", "4"))),
    ("REQ-JAM-13", cite(S + "jam.py", 747, '"remove": _remove,', 748), links(("c-rights", "2.7"))),
    ("REQ-JAM-15", cite(S + "jam.py", 90, "AHEAD = 2"), links(("f-time", "F3"), ("c-time", "2.6"), ("q-time", "5.3"))),
    ("REQ-JAM-16", na("needs a real phone; no audio focus code specific to calls was read"), links(("c-focus", "2.8"))),
    ("REQ-JAM-18", cite(S + "notifications.py", 21, '"jam"'), links(("c-invite", "2.5"), ("q-invite", "5.2"), ("d-jam", "3"))),
    ("REQ-JAM-20", cite(S + "jam_store.py", 46, "The Jam's list is full."), links(("c-rights", "2.7"))),
    ("REQ-JAM-22", cite(S + "notifications.py", 21, "KINDS"), links(("c-invite", "2.5"), ("q-invite", "5.2"))),
    ("REQ-JAM-23", cite(S + "notifications.py", 21, "KINDS"), links(("c-invite", "2.5"))),
    ("REQ-JAM-24", cite(S + "routes/live.py", 38, "async def live(websocket: WebSocket)"), links(("c-reach", "2.9"), ("r-jam", "12"))),
    ("REQ-JAM-14", cite(S + "jam.py", 32, '"end"'), links(("c-start", "2.2"))),
    ("REQ-JAM-25", cite(S + "jam.py", 592, 'at = len(state["queue"]) if where == "end"'), links(("c-tap", "2.10"), ("c-add", "2.3"))),
    ("REQ-JAM-26", cite(S + "jam.py", 597, "_go_to(state, at, now_ms)"), links(("c-tap", "2.10"), ("c-rights", "2.7"))),
]))

s2 = [fig("dg-jam-components", "Diagram JA-1 · The Jam", comp("tdj1", "The Jam", [
    ("The phone", 10, 330, [("screen", "JamScreen + jam_providers", "start, page, controls", "b b-warn"), ("sheet", "add_songs_sheet.dart", "a second search (to remove)", "b b-bad"),
                            ("search", "Search, adding mode (proposed)", "the SRC page", "b b-dash"), ("clock", "jam_clock.dart", "round trips; seek or nudge", "b b-acc"),
                            ("own", "own queue, suspended", "playback_sync", "b b-acc")]),
    ("The Encore server", 380, 320, [("rules", "jam.py", "the rules; HOST_ONLY", "b b-acc"), ("store", "jam_store.py + 0029_jam.sql", "state, members, operations", "b b-acc"),
                                     ("live", "WS /encore/live", "frames after each commit", "b b-acc"), ("inv", "invitations (proposed)", "jam_invite, answer", "b b-dash")]),
    ("Outside", 740, 190, [("msg", "Any messenger", "the share link", "b"), ("up", "UnifiedPush (opt-in)", "a wake with no content", "b b-dash")]),
], [("screen", "rules"), ("sheet", "rules", {"bad": True}), ("search", "rules", {"dashed": True}), ("clock", "live"), ("inv", "up", {"dashed": True})],
    foot="dashed: proposed · red: what goes"),
    "The Jam’s rules and state live on the server and reach every phone over the live channel; the phone keeps the person’s own queue aside while they are in a Jam.")]
s2.append(anchor("c-start", "2.2 Starting, joining, leaving: one’s own music is set aside (" + rq("REQ-JAM-01") + ", 02, 03, 11, " + rq("REQ-JAM-14") + ")"))
s2.append(ul([
    "<b>Start a Jam</b> (the button) sends <code>POST jams</code> with no songs. <b>Start a Jam</b> in the ⋮ of a song, album or playlist sends exactly those songs (" + rq("REQ-JAM-11") + ").",
    "<b>Before</b> the Jam is created or joined, the phone pauses its own player where it is and writes the person’s own state (queue, place, position) to " + prop("own_queue_snapshot") + " on the phone; the server’s copy is written by the existing play-state sync before suspension (" + cite(A + "app/playback_sync.dart", 325, "onSuspensionChanged") + "). Nothing sounds until the Jam has a song.",
    "<b>Leaving or the end</b> restores the snapshot, paused, from the phone alone: no server is needed, and a phone reopened offline reads the snapshot at start (the snapshot is removed only after it is restored).",
]))
s2.append(ul([
    "<b>The ending list</b> (" + rq("REQ-JAM-14") + ", fixing F4 at the source): the server marks an entry " + prop("heard") + " when the Jam leaves it or ends after it played at least 5 s of it (from " + cite(S + "jam.py", 76, "def position_ms(state: State, now_ms: int) -> int:") +
    "), never when it was skipped as one nobody could play; and an entry added during the Jam carries " + prop("addedLive") + ". The ended page lists the heard entries in order under “Songs from this Jam”, then the added ones never reached under “Added, not played”, each once with its normal menu; a song only in the list the Jam began with, never heard, is not shown. "
    "With F1 fixed a plain Jam starts empty, so the phone’s own failed songs cannot be there in the first place.",
]))
s2.append(anchor("c-add", "2.3 Adding: the one Search, and words that say “the Jam” (" + rq("REQ-JAM-04") + ", 05, 06)"))
s2.append(ul([
    "“Add songs” opens Search in adding mode (the SRC page, 2.3); a tap sends <code>add</code> with <code>at: end</code> (" + cite(S + "jam.py", 29, "ADD_AT") + "), shows a tick and nothing else; Done returns to the Jam. The sheet is deleted.",
    "In a Jam the menus read “Add to Jam queue” and “Play next in the Jam” (<code>at: next</code>); albums and playlists read “Add to Jam queue”; every add confirms “Added to the Jam” or “Added 12 songs to the Jam”; the queue sheet is titled “Jam queue”. One words file holds them.",
]))
s2.append(anchor("c-page", "2.4 The Jam page and joining (" + rq("REQ-JAM-07") + ", 08, " + rq("REQ-JAM-10") + ")"))
s2.append(p("The page, top to bottom: listeners and host; the invitation; now playing and controls; <b>Next in the Jam</b> (the list, each row “added by &lt;name&gt;” or “added by you”, from " + cite(A + "data/jam/jam_models.dart", 168, "addedBy") +
            "); Add songs; Play on this phone; the host’s switches; the people; Leave or End Jam. The walk found the list missing while hosting (finding F-21, " + rq("REQ-JAM-08") + "): the page shows only the song playing; <b>Next in the Jam</b> is the same list for the host and for a guest. Joining asks first: “Play the music on this phone” or “Only control it”; the answer is the device’s <code>plays</code> flag the server already counts (" + cite(S + "jam.py", 117, 'd["plays"]') + ")."))
s2.append(anchor("c-invite", "2.5 Invitations: link, QR, code, friends, and the closed app (" + rq("REQ-JAM-09") + ", 18, 22, 23)"))
s2.append(ul([
    "<b>Link and QR:</b> <code>https://&lt;server&gt;/encore/jam/&lt;code&gt;</code>, the page the server already serves; the app registers that path like the join link, and the QR holds the link (the phone’s camera opens it, as on the ONB page). The typed code stays. The page gets <b>Share</b>, which hands the link with one sentence to the phone’s own share sheet (" + cite(A + "app/share_out.dart", 4, "Hands a text to the phone's own share sheet") + "), next to the code; today it has the code and its copy button only (" + cite(J + "jam_screen.dart", 379, "tooltip: 'Copy the code'") + "; walk finding F-22, " + rq("REQ-JAM-09") + ").",
    "<b>Friends:</b> " + prop("POST jams/{id}/invites {people}") + " adds a " + prop("jam_invite") + " notice to each friend (to that person only, once: the <code>dedupe</code> key is the invitation’s id), and records it in " + prop("jam_invite") + " (section 3). Accept joins; Decline answers " + prop("jam_invite_answer") + " to the host (“Sara declined”). A friend on another server is invited through the federation of the SRV page when the two servers are connected.",
    "<b>With the app closed</b>, decided (A-4, D-88): the inviter’s share link is the instant path; the app’s periodic check (15 minutes at best, Doze may defer it) posts the invitation if the person switched “Jam invitations” on; UnifiedPush wakes it sooner for those who run a distributor. The words never promise “at once”.",
    "<b>The notification</b> names the friend and the Jam, offers Accept and Decline, says “This Jam has ended” if it has, appears once per invitation, and belongs to “Jam invitations” (D-48 d), off until the person said yes once in the app.",
]))
s2.append(anchor("c-time", "2.6 In time on every phone (" + rq("REQ-JAM-15") + ")"))
s2.append(ul([
    "<b>Ready on add:</b> an <code>add</code> asks the server to make the song ready at once (the same work it does for the two ahead, " + cite(S + "jam.py", 90, "AHEAD") + "), and every playing phone starts fetching its first seconds on the <code>add</code> frame, not on the jump.",
    "<b>Start at a set time:</b> a jump or a play carries " + prop("startAt") + " in server time, set by the server to now + the lead: 600 ms when every sounding device reported the song ready, else the moment the first device reports ready + 600 ms (at most 3 s after the press). Each phone starts at <code>startAt</code> through its clock estimate (" +
    cite(A + "data/jam/jam_clock.dart", 80, "quickEvery") + "), then the existing seek and nudge rules keep it there.",
    "Measured again on the old and the new emulator and over the internet (the card’s acceptance); T3 ≤ 3 s, T4 ≤ 1 s.",
]))
s2.append(anchor("c-rights", "2.7 Host rights, moving and removing, limits (" + rq("REQ-JAM-12") + ", 13, " + rq("REQ-JAM-20") + ")"))
s2.append(ul([
    "A host switch " + prop("othersControl") + " (on by default) in the Jam’s state; when off, <code>play, pause, seek, jump, next, previous</code> from a guest are refused at the rights check (" + cite(S + "jam.py", 499, "if op in HOST_ONLY and of[\"role\"] != \"host\":") + ") with “The host lets guests add songs only.”; <code>add</code> stays open.",
    "<code>move</code> and <code>remove</code> (" + cite(S + "jam.py", 747, '"remove": _remove,') + "): any song for the host; a guest only the songs they added (the entry’s <code>addedBy</code>), else “Only the host can remove songs others added.” The Jam queue offers drag and swipe accordingly.",
    "Limits stay the code’s (" + cite(S + "jam.py", 20, "MAX_QUEUE = 500") + ", 32 people, 8 devices); a refused add keeps the person’s choice and says the server’s sentence.",
]))
s2.append(anchor("c-focus", "2.8 A call in another program (" + rq("REQ-JAM-16") + ")"))
s2.append(p("The Jam player asks Android for audio focus as music and treats a transient loss <b>with ducking allowed</b> (what a VoIP app’s voice usually asks) by lowering, not pausing; a real phone call (a full or transient loss without ducking) pauses. Proven only on a real phone with a call app (the card)."))
s2.append(anchor("c-reach", "2.9 Every way a server is reached (" + rq("REQ-JAM-24") + ")"))
s2.append(p("The live channel is one WebSocket (" + cite(S + "routes/live.py", 38, "async def live(") + "). The phone pings every 10 s; with no answer for 20 s, or when the upgrade is refused, the Jam page says “The Jam cannot stay connected through this address. Ask the Host to allow WebSockets.” and the strip of the ONB page says “Reconnecting to the Jam…”; after 60 s the phone leaves the Jam and gives back the person’s music (2.2), never a Jam that does nothing."))

s3 = [anchor("d-jam", "3.1 Data"), tbl(["Store", "Table", "Columns", "Change"], [
    ("encore.db", "<code>jam</code>, <code>jam_member</code>, <code>jam_operation</code> (" + cite(S + "migrations/0029_jam.sql", 3, "CREATE TABLE jam (") + ")", "the state is one JSON value per Jam", "+ <code>othersControl</code> inside the JSON; no column"),
    ("encore.db", prop("jam_invite"), "id TEXT PK; jam TEXT → jam CASCADE; from_person; to_person (or a peer person); created_at; answer TEXT NULL (accepted, declined); answered_at", "NEW"),
    ("encore.db", "<code>notification</code>", "kinds <code>jam_invite</code>, <code>jam_invite_answer</code>", "in the SRV page’s rebuild"),
    ("phone", prop("own_queue_snapshot"), "queue ids, index, position, shuffle, repeat, at", "NEW (one row per profile)"),
]), p("No phone, visitor or public address is stored with a Jam or an invitation (P3-34): devices are named by their id.")]

s4 = [anchor("i-jam", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who"], [
    ("<code>POST jams</code>", "<code>{songs?: [...]}</code> (empty for the button) → the Jam", "409 already in a Jam", "a signed-in person"),
    ("<code>POST jams/{id}/commands</code>", "add, move, remove, play, jump, … with <code>operationId</code> → the Jam (with " + prop("startAt") + ")", "403: “The host lets guests add songs only.” · 400: “The Jam's list is full.”", "a member"),
    (prop("POST jams/{id}/invites"), "<code>{people}</code> → <code>{invited}</code>", "403 not a friend", "a member"),
    (prop("POST jam-invites/{id}/answer"), "<code>{accept}</code> → the Jam or 204", "410: “This Jam has ended.”", "the invited person"),
]), h3("4.2 Live"), p("Existing frames, plus <code>startAt</code> on play and jump; <code>notification.new</code> for invitations."), h3("4.3 Outside"), p("A UnifiedPush distributor, opt-in, a message of no content.")]

q_start = seq2("tdj2", "Starting a Jam while a playlist plays", ["Person", "Phone", "Encore server"], [
    ("m", 0, 1, "Start a Jam"),
    ("self", 1, "pause own player; snapshot own queue"),
    ("m", 1, 2, "POST jams {} (no songs)"),
    ("m", 2, 1, "an empty Jam", True),
    ("note", 1, "silence until a song is added"),
    ("m", 0, 1, "Leave"),
    ("self", 1, "restore the snapshot, paused (no server needed)"),
])
q_invite = seq2("tdj3", "Inviting a friend whose app is closed", ["Host", "Encore server", "Friend's phone"], [
    ("m", 0, 1, "POST jams/{id}/invites {Sara}"),
    ("m", 1, 0, "invited", True),
    ("note", 0, "the share link, sent by any messenger, is the instant path"),
    ("alt", "UnifiedPush registered"),
    ("m", 1, 2, "a wake with no content"),
    ("else", "otherwise"),
    ("m", 2, 1, "periodic check: GET notifications (minutes late)"),
    ("end",),
    ("m", 2, 1, "Accept: POST jam-invites/{id}/answer"),
    ("m", 1, 0, "jam_invite_answer: Sara joined", True),
])
q_time = seq2("tdj4", "A song added and skipped to at once", ["Guest", "Encore server", "Phone A", "Phone B"], [
    ("m", 0, 1, "add (end)"),
    ("self", 1, "make it ready now"),
    ("m", 1, 2, "frame: add", True),
    ("m", 1, 3, "frame: add", True),
    ("note", 2, "A and B fetch the first seconds"),
    ("m", 0, 1, "jump"),
    ("m", 1, 2, "frame: jump, startAt = now + lead", True),
    ("m", 1, 3, "frame: jump, startAt", True),
    ("note", 3, "both start at startAt; seek/nudge keep them"),
])
s5 = [anchor("q-start", "5.1 Starting"), fig("dg-jam-start", "Diagram JA-2 · Starting a Jam while a playlist plays", q_start, "One’s own music pauses and is kept on the phone; leaving gives it back without the server."),
      anchor("q-invite", "5.2 An invitation"), fig("dg-jam-invite", "Diagram JA-3 · Inviting a friend whose app is closed", q_invite, "The link is instant; the notice reaches a closed app by UnifiedPush when set up, else by the periodic check, minutes late."),
      anchor("q-time", "5.3 Timing"), fig("dg-jam-time", "Diagram JA-4 · A song added and skipped to at once", q_time, "Phones fetch on add and start together at a time the server sets ahead.")]

m_own = sm("tdj5", "One's own music around a Jam", 940, 200, {
    "mine": (40, 70, 170, 50, "my music", "", "b b-acc"),
    "set": (380, 70, 190, 50, "set aside", "paused, snapshot kept", "b b-info"),
    "back": (720, 70, 180, 50, "given back", "paused where it was", "b b-acc"),
}, [
    ("mine", "r", "set", "l", "start or join a Jam", {"at": (295, 64)}),
    ("set", "r", "back", "l", "leave, end, or 60 s lost", {"at": (645, 64)}),
    ("back", "b", "mine", "b", "the person presses Play", {"via": [(810, 165), (125, 165)], "at": (465, 158), "dashed": True}),
])
m_join = sm("tdj6", "A device in a Jam", 940, 200, {
    "ask": (40, 70, 170, 50, "joining", "where is the sound?", "b b-info"),
    "plays": (380, 20, 190, 50, "plays here", "plays: true", "b b-acc"),
    "ctrl": (380, 130, 190, 50, "controls only", "plays: false", "b"),
}, [
    ("ask", "r-10", "plays", "l", "Play on this phone", {"via": [(295, 85), (295, 45)], "at": (295, 36)}),
    ("ask", "r+10", "ctrl", "l", "Only control it", {"via": [(295, 105), (295, 155)], "at": (295, 172)}),
    ("plays", "r", "ctrl", "r", "the switch", {"via": [(650, 45), (650, 155)], "at": (700, 100)}),
])
s6 = [anchor("m-own", "6.1 One’s own music"), fig("dg-jam-sm-own", "Diagram JA-5 · One’s own music around a Jam", m_own, "The person’s music is set aside on entering and given back, paused, on any way out."),
      anchor("m-join", "6.2 A device"), fig("dg-jam-sm-join", "Diagram JA-6 · A device in a Jam", m_join, "Joining asks where the sound comes from; the switch changes it later.")]

s7 = [tbl(["Question", "Answer"], [
    ("Rights", "The host’s switches and removals are checked on the server (" + cite(S + "jam.py", 499, "HOST_ONLY") + "); a guest removes only their own songs."),
    ("Invitations", "Only friends can be invited in the app; the notice goes to that person only; a wake carries no content."),
    ("Privacy (P3-34)", "No phone, visitor or public address is stored; the join code is kept as a keyed hash (" + cite(S + "migrations/0029_jam.sql", 2, "keyed hash") + ")."),
])]

s8 = [tbl(["Operation", "Budget", "Measured"], [
    ("T3: added, nobody has it, skipped to", "≤ 3 s on every phone", "3.9 s (old emulator, e14): misses"),
    ("T4: added a while ago, ready", "≤ 1 s", "1.5 s: misses"),
    ("A press", rq("REQ-NFR-11"), "—"),
    ("An invitation to a closed app", "minutes (periodic check); UnifiedPush: M-12", "—"),
])]

s9 = [ul(["A browser joins with the link (the server’s page), controls only (no playing in a browser in this baseline), and uses the same commands."])]

s10 = [anchor("t-jam", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-JAM-01/02/03", rq("REQ-JAM-01") + ", 02, 03", "empty start; pause; restore offline after a restart", prop("app/test/features/jam_own_music_test.dart")),
    ("TC-JAM-04", rq("REQ-JAM-04"), "adding mode; no field in features/jam", cite("app/test/architecture_test.dart")),
    ("TC-JAM-14", rq("REQ-JAM-14"), "server: heard after 5 s, never for a song skipped as unplayable; addedLive on an add; the ended page’s two lists; a walk of F-21 again", prop(T + "test_jam_heard.py") + ", " + prop("app/test/features/jam_ended_list_test.dart")),
    ("TC-JAM-12/13", rq("REQ-JAM-12") + ", 13", "guest refused when off; own-song removal", prop(T + "test_jam_rights.py")),
    ("TC-JAM-15", rq("REQ-JAM-15"), "startAt on both emulators; T3 and T4", "measurement"),
    ("TC-JAM-18/22/23", rq("REQ-JAM-18") + ", 22, 23", "one notice per invitation; decline told; ended Jam", prop(T + "test_jam_invites.py")),
    ("TC-JAM-24", rq("REQ-JAM-24"), "direct, Funnel, a proxy without WebSockets", "walk"),
])]

s11 = [anchor("o-jam", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "Empty start, own music set aside and given back", "the previous build"),
    ("2", "Adding mode and the words (with SRC)", "the previous build"),
    ("3", "The page’s list, joining asks, host rights", "the previous build; the switch defaults on"),
    ("4", "Ready on add and startAt; measure", "the previous image"),
    ("5", "Friend invitations, then the periodic check and UnifiedPush", "feature words"),
])]

s12 = [anchor("r-jam", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "A proxy that drops WebSockets leaves a Jam silent.", "The 20 s rule and its sentence; the walk through a proxy."),
    ("R2", "The lead of 600 ms may be short over mobile data.", "Measure over the internet; the lead is one constant."),
    ("R3", "Periodic checks are late on some makers’ phones.", "M-12; the share link stays the instant path."),
])]

disagree = []

decided = [
    "<b>One’s own music is kept on the phone</b> while in a Jam, so leaving needs no server.",
    "<b>Phones start a song at a time the server sets ahead</b>, and songs are made ready when added.",
    "<b>Guests may remove only their own songs</b>; “Let others change what’s playing” defaults on.",
    "<b>Invitations to a closed app follow A-4</b>: the share link, the periodic check, UnifiedPush opt-in.",
]

plain = ("<p>This page is about the Jam. Today starting a Jam takes your queue, the Jam has a second search, and a song added and skipped to is late. "
         "The design starts Jams empty, pauses your own music and gives it back exactly when you leave, adds songs with the real Search, shows the list of what comes next with who added it, "
         "lets you invite friends inside the app (the notice reaches a closed app a few minutes late, or at once if you share the link), and starts every phone at the same set time.</p>")

s2.append(anchor("c-tap", "2.10 A tap adds, and “Play now for everybody” (" + rq("REQ-JAM-25") + ", " + rq("REQ-JAM-26") + ")"))
s2.append(ul([
    "<b>A tap on a song adds it</b> to the Jam instead of cutting the music: the add command takes the place it is given (" + cite(S + "jam.py", 592, 'at = len(state["queue"]) if where == "end" else state["index"] + 1') + "), and only a start from the menu plays now (" + cite(S + "jam.py", 594, 'if where != "now":') + ").",
    "<b>“Play now for everybody”</b> is the deliberate start, from the song's menu, and obeys the host's switch (" + cite(S + "jam.py", 597, "_go_to(state, at, now_ms)") + ", " + cite(S + "jam.py", 32, "HOST_ONLY = frozenset") + ").",
]))
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["f-start", "c-start", "q-start"], "02": ["c-start", "q-start"], "03": ["c-start", "d-jam", "m-own"], "04": ["f-search", "c-add"], "05": ["c-add"],
     "06": ["f-search", "c-add"], "07": ["c-page"], "08": ["c-page"], "09": ["c-invite"], "10": ["c-page", "m-join"], "11": ["c-start"], "12": ["c-rights", "i-jam"],
     "13": ["c-rights"], "15": ["f-time", "c-time", "q-time"], "16": ["c-focus"], "18": ["c-invite", "q-invite", "d-jam"], "20": ["c-rights"], "22": ["c-invite", "q-invite"],
     "23": ["c-invite"], "24": ["c-reach", "r-jam"], "14": ["f-ended", "c-start", "t-jam"], "25": ["c-tap", "c-add"], "26": ["c-tap", "c-rights"]}
entries = {"REQ-JAM-" + k: v for k, v in E.items()}
rc = write_td_page(area="JAM", fname="td-jam.html", title="the Jam", lead="An empty start, your music set aside and given back, the one Search, invitations that reach a closed app, host rights, and every phone in time.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-JAM-14"])
sys.exit(rc)
