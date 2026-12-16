"""td-soc.html: the technical design of friends and sharing (REQ-SOC): friend links on one server and across servers, the Friends list,
profiles with private content, mute and block, collaborative playlists, sharing links, Year in Music as cards. python td_soc.py."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
D13 = "docs/13-devices-jam-and-friends-across-servers.md"
M1 = S + "migrations/0001_initial.sql"

faults = []
faults.append('<div class="td-fault" id="f-none">' + h3("F1 · No friend exists anywhere; the people list is for owners only (" + rq("REQ-SOC-01") + ", " + rq("REQ-SOC-02") + ")") + p(
    "The server has no friend link; the list of people answers the owner only (" + cite(S + "routes/people.py", 129, "require_owner(p)") + "); the Friends shelf on an Encore server is always empty by design (" + cite(A + "data/encore/encore_people.dart", 87, "const Result.ok(<FriendActivity>[])") +
    "). Everything on this page is new, built on the SRV page’s visibility function, notices, pictures and server-to-server channel.") + "</div>")
faults.append('<div class="td-fault" id="f-year">' + h3("F2 · Year in Music is a scrolling list (" + rq("REQ-SOC-21") + ", PARTIAL)") + p(
    "The screen is one list of figures (" + cite(A + "features/year/year_screen.dart", 28, "body: ListView(") + ") over a pure calculator (" + cite(A + "domain/year_in_music.dart", 1, "Year in Music") + "), which stays; the cards are new (2.9).") + "</div>")

faults.append('<div class="td-fault" id="f-role">' + h3("F3 · “Can invite” changes nothing and says nothing (" + rq("REQ-SOC-13") + ", WRONG; walk F-19)") + p(
    "The walk (finding F-19 of 10 Dec 2026, in the walker’s findings file on the walk branch) tapped <b>Can invite</b> on a member: nothing changed and nothing was said. <b>The cause, read:</b> the phone has three roles, owner, “can invite” and guest (" +
    cite(A + "data/people/people_client.dart", 14, "inviter('inviter', 'Can invite')") + "), the roles of the older people service, and the menu offers all three (" + cite(A + "features/people/people_screen.dart", 243, "for (final role in PersonRole.values)") +
    "), as does the invitation dialog (" + cite(A + "features/people/invite_dialog.dart", 132, "value: PersonRole.inviter") + "). The Encore server has two, owner and member (" + cite(S + "accounts.py", 551, "A role is owner or member.") +
    ", " + doc("docs/18-data-model-and-migration.md", "§1, person") + "), changed by one route, " + cite(S + "routes/people.py", 133, '@router.patch("/people/{person_id}")') + ". On an Encore server the phone’s client turns every role but owner into member (" +
    cite(A + "data/encore/encore_people.dart", 66, "role == PersonRole.owner ? 'owner' : 'member'") + ") and sends that PATCH (" + cite(A + "data/encore/encore_api.dart", 654, "_send('PATCH', '/people/$id'") +
    "): for a member it changes nothing, and the page says a sentence only for a failure or a given success text (" + cite(A + "features/people/people_screen.dart", 47, "failure?.message ?? done") + "), which a role change does not give. "
    "The older service’s client sends a PUT instead (" + cite(A + "data/people/people_client.dart", 455, "_send('PUT', '/people/${_segment(user)}'") + "), which the Encore server answers, like any unknown address of its own whatever the method, with 404 not_found (" +
    cite(S + "gateway.py", 215, 'if path.startswith("encore/") or path == "encore":') + "); the walk saw that 404 in the server’s log. The walk of 10-11 Dec 2026 (the walker’s verdicts file, REQ-SOC-13) reports that the phone sent a PUT, which is the older service’s client; reading still says the Encore client is the one chosen whenever the session is an Encore one: " +
    cite(A + "features/people/people_providers.dart", 94, "if (encore != null) return encore;") + "); both end with nothing changed and nothing said. The same silent change happens to an invitation: an unknown role becomes member without a word (" +
    cite(S + "accounts.py", 367, 'role_name = role if role in ("member", "owner") else "member"') + ").") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. The shared server pieces (visibility, notices, pictures, the channel between servers) are designed on the SRV page and only used here.")]
s1.append(covered_table([
    ("REQ-SOC-01", na("no friend link in the server or the app"), links(("f-none", "F1"), ("c-link", "2.2"), ("d-soc", "3"), ("q-local", "5.1"), ("m-link", "6.1"))),
    ("REQ-SOC-02", cite(S + "routes/people.py", 129, "require_owner(p)"), links(("c-link", "2.2"), ("i-soc", "4"))),
    ("REQ-SOC-03", na("no code between servers"), links(("c-remote", "2.3"), ("q-remote", "5.2"))),
    ("REQ-SOC-04", na("S-57 does not exist"), links(("c-list", "2.4"))),
    ("REQ-SOC-05", na("S-26 does not exist"), links(("c-profile", "2.5"))),
    ("REQ-SOC-06", na("no setting exists"), links(("c-profile", "2.5"), ("d-soc", "3"))),
    ("REQ-SOC-07", na("no server-to-server call"), links(("c-remote", "2.3"), ("c-profile", "2.5"))),
    ("REQ-SOC-08", cite(A + "features/people/friends_shelf.dart", 10, "List<Widget> friendsShelf"), links(("c-profile", "2.5"))),
    ("REQ-SOC-09", cite(M1, 81, "CREATE TABLE playlist ("), links(("c-playlist", "2.7"))),
    ("REQ-SOC-10", na("no picture route; designed on the SRV page"), links(("c-profile", "2.5"))),
    ("REQ-SOC-11", na("not built"), links(("c-say-no", "2.6"), ("d-soc", "3"))),
    ("REQ-SOC-12", na("none of the three consents exists"), links(("c-remote", "2.3"), ("s7-soc", "7"))),
    ("REQ-SOC-15", na("not built"), links(("c-taste", "2.10"))),
    ("REQ-SOC-16", na("data shapes designed here carry a kind"), links(("c-kind", "2.11"))),
    ("REQ-SOC-18", na("no mute"), links(("c-say-no", "2.6"), ("m-mute", "6.2"))),
    ("REQ-SOC-19", na("no mute"), links(("c-say-no", "2.6"), ("d-soc", "3"))),
    ("REQ-SOC-20", na("an on-off switch only, in the design"), links(("c-remote", "2.3"))),
    ("REQ-SOC-21", cite(A + "features/year/year_screen.dart", 28, "ListView("), links(("f-year", "F2"), ("c-year", "2.9"))),
    ("REQ-SOC-22", cite(A + "domain/year_in_music.dart", 1, "Year in Music"), links(("c-year", "2.9"))),
    ("REQ-SOC-23", cite(M1, 86, "collaborative INTEGER NOT NULL DEFAULT 0") + ", " + cite(M1, 99, "added_by"), links(("c-collab", "2.8"), ("d-soc", "3"))),
    ("REQ-SOC-24", cite(A + "app/share_out.dart", 4, "Hands a text to the phone's own share sheet"), links(("c-share", "2.12"))),
    ("REQ-SOC-14", cite(A + "domain/year_in_music.dart", 1, "Year in Music"), links(("c-year", "2.9"))),
    ("REQ-SOC-13", cite(S + "routes/people.py", 133, '@router.patch("/people/{person_id}")') + "; " + cite(A + "features/people/people_screen.dart", 243, "PersonRole.values"), links(("f-role", "F3"), ("c-role", "2.13"), ("i-soc", "4"), ("t-soc", "10"))),
]))

s2 = [fig("dg-soc-components", "Diagram SO-1 · Friends and sharing", comp("tdso1", "Friends", [
    ("The phone", 10, 330, [("friends", "Friends S-57 (proposed)", "requests, friends; local first", "b b-dash"), ("profile", "Profile S-26 (proposed)", "only what is allowed", "b b-dash"),
                            ("people", "PeopleScreen", "owners only today", "b b-warn"), ("year", "Year in Music", "a list today; cards", "b b-warn")]),
    ("This Encore server", 380, 330, [("links", "friend links (proposed)", "ask, accept, remove, block, mute", "b b-dash"), ("vis", "visibility (SRV page)", "one function", "b b-dash"),
                                      ("news", "notifications", "friend_request, accepted", "b b-acc"), ("fed", "federation (SRV page)", "signed, pinned, off by default", "b b-dash")]),
    ("Another Encore", 740, 190, [("peer", "A friend's server", "its own consent", "b")]),
], [("friends", "links", {"dashed": True}), ("profile", "vis", {"dashed": True}), ("links", "news"), ("fed", "peer", {"dashed": True})],
    foot="dashed: proposed · orange: what changes"),
    "Friend links and what each person allows live on that person’s own server; a friend on another server is reached only through the signed channel, with three consents.")]
s2.append(anchor("c-link", "2.2 A friend link on one server (" + rq("REQ-SOC-01") + ", " + rq("REQ-SOC-02") + ")"))
s2.append(ul([
    prop("friend_link") + " (section 3) holds one row per pair, <code>asked</code> then <code>friends</code>; asking writes a " + prop("friend_request") + " notice to the other, accepting a " + prop("friend_accepted") + " notice (the kinds of the SRV page).",
    "Ending it deletes the row; every visibility answer is computed at each request from the row, so nothing shared survives the next request; phones drop the friend at their next sync (the change log carries a <code>friend</code> item).",
    "People of the same server see each other’s name and picture (" + prop("GET people/directory") + ", members included, unlike " + cite(S + "routes/people.py", 128, "def list_people(") + "), with “Ask to be friends” on each row; a Host switch " + prop("people-see-each-other") + " (on by default) hides it.",
]))
s2.append(anchor("c-remote", "2.3 A friend on another server (" + rq("REQ-SOC-03") + ", 07, 12, 20)"))
s2.append(ul([
    "<b>Three consents</b> (" + doc(D13, "§4") + ", D-69): the Host’s switch (off by default), the person’s own switch (" + prop("me.acrossServers") + ", off by default), and the two people. With the Host’s switch off no request goes out or is answered (the federation routes answer 404).",
    "<b>The code:</b> " + prop("POST friends/codes") + " makes a one-time code good for one day, shown as a QR or a link <code>https://&lt;server&gt;/encore/friend/&lt;code&gt;?id=&lt;key&gt;</code>. The other person opens it; their server checks the first server’s key, pins it in " + prop("peer_server") + " and sends a signed friend request. Nobody can be found by name on another server.",
    "<b>What crosses:</b> only the parts set to Friends, asked by signed request of the friend’s server; never a library, history or a playlist not set to Friends (" + rq("REQ-SOC-07") + ").",
    "<b>Allow-list</b> (" + rq("REQ-SOC-20") + "): with " + prop("federation.allowList") + " set, a server not on it is refused with “This server only connects to servers its Host chose.”; the admin pages list the servers its people are connected to.",
]))
s2.append(anchor("c-list", "2.4 The Friends list (" + rq("REQ-SOC-04") + ")"))
s2.append(p("S-57 reads " + prop("Friends") + " rows the phone keeps from sync (requests first, with “on this server” or the other server’s name; then friends with picture, name and their song when shared), searchable by name locally; it opens in under 1 s with the server stopped. A friend of another server shows “last known”."))
s2.append(anchor("c-profile", "2.5 Profiles, private content, pictures, listening (" + rq("REQ-SOC-05") + ", 06, 08, 10)"))
s2.append(ul([
    "<b>Settings</b> (" + prop("profile_visibility") + " of the SRV page): what I am listening to, what I played recently, my top artists, and each playlist, each Only me, Friends or Everyone on this server; <b>all start as Only me</b>.",
    "<b>The profile</b> " + prop("GET people/{id}/profile") + " answers the header always (to people who can reach the person) and each part either filled or <code>{locked: true}</code>; the phone draws a lock, never an absence.",
    "<b>Listening</b> (" + rq("REQ-SOC-08") + "): the song from <code>playback_state</code> (" + cite(M1, 116, "CREATE TABLE playback_state") + ") only when the part is Friends and private listening is off; the shelf of the BRW page uses the same answer; a tap plays the song through the viewer’s own server.",
    "<b>Picture</b> (" + rq("REQ-SOC-10") + "): the phone shrinks the photo to 1024 px before sending; the server keeps a WebP of 256 px and at most 100 KB (the SRV page, 2.8).",
]))
s2.append(anchor("c-say-no", "2.6 Remove, block, report, mute (" + rq("REQ-SOC-11") + ", 18, 19)"))
s2.append(ul([
    "<b>Remove</b> deletes the link. <b>Block</b> writes " + prop("person_block") + ": the blocked person’s requests are refused without a word, they disappear from People, and they see nothing shared; unblock is in Settings. <b>Report</b> (same server) adds a notice to the Host with the two names only.",
    "<b>Mute</b> writes " + prop("friend_mute") + " with <code>until</code> (5 min, 1 h, or NULL for good) on the server, so it holds on every device. While it lasts, notices from that friend are added already read (no sound, no badge, no phone notification) and wait in Invitations until they expire; the friend is not told; nothing else changes.",
]))
s2.append(anchor("c-playlist", "2.7 A friend’s playlist (" + rq("REQ-SOC-09") + ")"))
s2.append(p("A playlist set to Friends opens read-only as “by Sara” on the playlist page (S-17 in a read-only mode) with Play, Shuffle and Save a copy. Its songs are song references; the viewer’s own server resolves and fetches them (D-16): no file passes between servers except as the song of a live Jam."))
s2.append(anchor("c-collab", "2.8 Playlists people edit together (" + rq("REQ-SOC-23") + ")"))
s2.append(p("The bones exist: a playlist has a <code>collaborative</code> flag (" + cite(M1, 86, "collaborative") + "), each entry its <code>added_by</code> (" + cite(M1, 99, "added_by") + "), and the change log already lets a member read the owner’s rows (" + cite(S + "library.py", 494, "a member of a collaborative playlist reads its owner's rows") + "). "
            "New: " + prop("playlist_member") + " (who may edit) and " + prop("playlist_invite") + " (a 7-day link from “Invite collaborators”); the maker removes a member and a member leaves; only the maker renames or deletes. Offline edits go through the outbox as today; two people’s additions both stay (entries are added, never replaced)."))
s2.append(anchor("c-year", "2.9 Year in Music as cards (" + rq("REQ-SOC-21") + ", 22, " + rq("REQ-SOC-14") + ")"))
s2.append(p("The calculator stays; " + prop("YearCards") + " draws ten full-screen cards (the minutes; the top song; the top artist; the top five albums; genres; listener type with the hours; busiest day and streak; new to you; first and latest song; closing with Share), colours from the person’s own covers. Right tap or swipe: next; left: back; hold: still; ×: leave; never by itself. Share renders the closing card to an image for the phone’s share sheet. Only the person’s own listening is used, as built."))
s2.append(anchor("c-taste", "2.10 Taste match (" + rq("REQ-SOC-15") + ")"))
s2.append(p("Both opt in (" + prop("taste_optin") + "); the server computes the overlap of the two people’s top artists and songs on request and stores nothing; a withdrawal removes the opt-in row and the next request answers nothing."))
s2.append(anchor("c-kind", "2.11 Not every item is a song (" + rq("REQ-SOC-16") + ")"))
s2.append(p("Every shape designed here (a profile’s parts, activity, a shared playlist’s entries) carries " + prop("kind") + " (<code>song</code> today) and a <code>label</code>, so a podcast episode can be listed and drawn with its own label later."))
s2.append(anchor("c-share", "2.12 Sharing a song, album or playlist (" + rq("REQ-SOC-24") + ")"))
s2.append(p(prop("POST shares {kind, id}") + " returns <code>https://&lt;server&gt;/encore/s/&lt;code&gt;</code>: the app opens it; a person without the app sees a page with the title and artist only (like the invitation page); it carries no password and no phone address. The phone hands it to the system share sheet (" + cite(A + "app/share_out.dart", 4, "Hands a text") + ")."))

s2.append(anchor("c-role", "2.13 Two roles, one route, every outcome in words (" + rq("REQ-SOC-13") + ")"))
s2.append(ul([
    "<b>The roles are owner and member</b>, the server’s and the data model’s (" + cite(S + "accounts.py", 550, 'if role not in ("owner", "member"):') + "). “Can invite” is not a role of Encore: the People menu and the invitation dialog offer only these two. "
    "The list comes from the server: <code>GET people</code> also answers " + prop("roles") + " (<code>[\"owner\", \"member\"]</code>), so a role added later appears on phones without a new app, and a server that does not send it is read as those two.",
    "<b>One route.</b> A role is changed only by <code>PATCH people/{id} {role}</code> (" + cite(S + "routes/people.py", 133, '@router.patch("/people/{person_id}")') + "), through the Encore client (" +
    cite(A + "data/encore/encore_api.dart", 654, "_send('PATCH', '/people/$id'") + "). The older people service’s client and its probe are removed (" + cite(A + "data/people/people_client.dart", 455, "_send('PUT'") +
    "), decided here (ADR-R38: the phone talks to its own Encore server only); the older service’s data is migrated by the Encore server (" + doc("docs/18-data-model-and-migration.md", "§4, step 2") + "). The Friends shelf, the other reader of that client, gets its activity from the Encore server too (the BRW page, F1).",
    "<b>Every outcome is a sentence.</b> A change says “Sara is now an owner.” or “Sara is now a member.”; asking for the role a person already has says “Sara is already a member.” (the server answers the person unchanged and the phone compares); "
    "a refusal says the server’s own sentence (" + cite(S + "accounts.py", 551, "A role is owner or member.") + ", the last owner: “A server needs at least one owner who is not locked out.”). "
    "A write the server does not have (an older server, or a newer app) answers 404 today from the gateway’s one rule for unknown addresses (" + cite(S + "gateway.py", 215, 'if path.startswith("encore/")') +
    "); the phone says “This server cannot do that yet. Update Encore on the server.” for a 404 or 405 on a write, never nothing.",
    "<b>An invitation with an unknown role is refused</b> with 400 “A role is owner or member.” instead of becoming member without a word (" + cite(S + "accounts.py", 367, "else \"member\"") + "); the phone no longer sends one.",
]))

s3 = [anchor("d-soc", "3.1 Tables (all NEW, one migration with the next free number)"), tbl(["Table", "Columns"], [
    (prop("friend_link"), "a TEXT, b TEXT (a &lt; b; a local person or <code>peer:&lt;server&gt;:&lt;person&gt;</code>); state asked | friends; asked_by; created_at; PK (a, b)"),
    (prop("friend_code"), "code_hash PK; person; expires_at; used_at"),
    (prop("person_block"), "person; blocked; at; PK (person, blocked)"),
    (prop("friend_mute"), "person; muted; until INT NULL; PK (person, muted)"),
    (prop("playlist_member"), "playlist → playlist CASCADE; person; added_at; PK (playlist, person)"),
    (prop("playlist_invite"), "code_hash PK; playlist; expires_at (7 days)"),
    (prop("share_link"), "code PK; kind; target; person; created_at"),
    (prop("taste_optin"), "person PK; at"),
]), p("Rollback: the image back with the backup; an older app sees no friends. Never stored: a phone’s, a visitor’s or a public address, a prefix or a hash (P3-34); a peer person is named by server key and id.")]

s4 = [anchor("i-soc", "4.1 Routes (all proposed)"), tbl(["Route", "What", "Errors"], [
    ("<code>GET people/directory</code>", "names and pictures of the server’s people", "404 when the Host hid it"),
    ("<code>POST friends/{person}</code> · <code>PUT …/accept</code> · <code>DELETE …</code>", "ask, accept, remove", "409: “You already asked.” · silent 204 when blocked"),
    ("<code>POST friends/codes</code> · <code>POST friends/codes/{code}/use</code>", "a one-day code; using it", "403: “This server does not connect to other servers.” · 410: “This code has expired.”"),
    ("<code>PUT people/{id}/block</code> · <code>PUT friends/{id}/mute {minutes|null}</code>", "block; mute", "—"),
    ("<code>GET people/{id}/profile</code>", "header and parts, locked or filled", "404 for a stranger"),
    ("<code>PUT me/visibility</code>", "the four parts", "400"),
    ("<code>POST playlists/{id}/invites</code> · <code>DELETE playlists/{id}/members/{p}</code>", "collaborators", "403 not the maker"),
    ("<code>POST shares</code> · <code>GET /encore/s/{code}</code>", "a share link; its page", "404"),
    ("<code>GET people</code> (built) + " + prop("roles") + " · <code>PATCH people/{id} {role}</code> (built)", "the roles the server has; change a role (" + rq("REQ-SOC-13") + ")", "400: “A role is owner or member.” · 409: “A server needs at least one owner who is not locked out.” · an unknown role on <code>POST invites</code>: 400, no longer member"),
]), h3("4.2 Live"), p("<code>notification.new</code> for requests; the change log’s <code>friend</code> items."), h3("4.3 Outside"), p("Only the friend’s Encore server, signed, with all three consents.")]

q_local = seq2("tdso2", "Two people on one server become friends", ["Ana", "Encore server", "Sara"], [
    ("m", 0, 1, "POST friends/sara"),
    ("self", 1, "friend_link asked; notice friend_request"),
    ("m", 1, 2, "notification.new", True),
    ("m", 2, 1, "PUT friends/ana/accept"),
    ("m", 1, 0, "friend_accepted", True),
    ("alt", "Sara blocked Ana before"),
    ("m", 1, 0, "204, nothing happens (not told)", True),
    ("end",),
])
q_remote = seq2("tdso3", "A friend on another server", ["Ana", "Server A", "Server B", "Ben"], [
    ("m", 0, 1, "POST friends/codes"),
    ("m", 1, 0, "QR or link (one day)", True),
    ("m", 3, 2, "opens the link: use code"),
    ("alt", "B's Host or Ben did not allow it"),
    ("m", 2, 3, "“This server does not connect to other servers.”", True),
    ("end",),
    ("m", 2, 1, "GET /info: key; pin it"),
    ("m", 2, 1, "signed friend request"),
    ("m", 1, 0, "friend_request", True),
])
s5 = [anchor("q-local", "5.1 On one server"), fig("dg-soc-local", "Diagram SO-2 · Two people on one server become friends", q_local, "A request and an acceptance, each a notice; a block makes the request vanish silently."),
      anchor("q-remote", "5.2 Across servers"), fig("dg-soc-remote", "Diagram SO-3 · A friend on another server", q_remote, "A one-day code, a pinned key, a signed request, and three consents.")]

m_link = sm("tdso4", "A friend link", 940, 200, {
    "none": (40, 70, 150, 50, "none", "", "b"),
    "asked": (330, 70, 170, 50, "asked", "a notice to the other", "b b-info"),
    "friends": (640, 70, 170, 50, "friends", "parts set to Friends", "b b-acc"),
}, [
    ("none", "r", "asked", "l", "ask", {"at": (260, 64)}),
    ("asked", "r", "friends", "l", "accept", {"at": (570, 64)}),
    ("friends", "b", "none", "b", "remove or block (at once)", {"via": [(725, 165), (115, 165)], "at": (420, 158), "dashed": True}),
])
m_mute = sm("tdso5", "A mute", 940, 180, {
    "loud": (60, 60, 180, 50, "not muted", "", "b b-acc"),
    "muted": (600, 60, 220, 50, "muted", "notices arrive read, silent", "b b-warn"),
}, [
    ("loud", "r-10", "muted", "l-10", "5 min · 1 h · for good", {"at": (420, 68)}),
    ("muted", "l+10", "loud", "r+10", "the time passes, or Unmute", {"at": (420, 112)}),
])
s6 = [anchor("m-link", "6.1 A friend link"), fig("dg-soc-sm-link", "Diagram SO-4 · A friend link", m_link, "Nothing is shared before both agree; removing or blocking stops sharing at the next request."),
      anchor("m-mute", "6.2 A mute"), fig("dg-soc-sm-mute", "Diagram SO-5 · A mute", m_mute, "A mute changes only how notices arrive; the friend is not told.")]

s7 = [anchor("s7-soc", "7.1 Rules"), tbl(["Question", "Answer"], [
    ("Consent", "Three levels for other servers (Host, person, both people), each off by default; on one server, both people."),
    ("Defaults", "Every part starts Only me (" + rq("REQ-SOC-06") + "); the header (name, picture) is shown to people who can reach the person."),
    ("Across servers", "Signed requests, pinned keys, no directory; only parts set to Friends cross; never files (D-16)."),
    ("Privacy (P3-34)", "No phone, visitor or public address is stored with a link, code, share or profile; reports name the two people only."),
])]

s8 = [tbl(["Operation", "Budget", "Measured"], [
    ("Friends list, server stopped", "≤ 1 s (" + rq("REQ-NFR-03") + ")", "—"),
    ("A new request appears online", "≤ 5 s", "—"),
    ("A friend’s song on the shelf", "≤ 10 s (30 s poll today, lowered while visible)", "—"),
])]

s9 = [ul(["A browser shows the same Friends list, profiles and settings through the same routes; Year in Music cards are a page of the browser client too."])]

s10 = [anchor("t-soc", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-SOC-01/02", rq("REQ-SOC-01") + ", 02", "ask, accept, remove; directory for members", prop(T + "test_friends.py")),
    ("TC-SOC-03/07/12/20", rq("REQ-SOC-03") + ", 07, 12, 20", "two servers: consents, code, allow-list, only Friends parts cross", prop(T + "test_federation_friends.py")),
    ("TC-SOC-05/06", rq("REQ-SOC-05") + ", 06", "locked parts shown as locked; defaults Only me", prop(T + "test_profile_visibility.py")),
    ("TC-SOC-11/18/19", rq("REQ-SOC-11") + ", 18, 19", "block silent; mute on every device", prop(T + "test_block_mute.py")),
    ("TC-SOC-21/22", rq("REQ-SOC-21") + ", 22", "cards and gestures", prop("app/test/features/year_cards_test.dart")),
    ("TC-SOC-23", rq("REQ-SOC-23"), "two editors offline, both additions kept", prop(T + "test_collaborative.py")),
    ("TC-SOC-13", rq("REQ-SOC-13"), "the menu and the dialog show the server’s roles only; each outcome (changed, already, refused, 404) shows its sentence; no PUT is ever sent; the server refuses an unknown invitation role; a walk of F-19 again", cite("app/test/features/people/people_screen_test.dart") + ", " + prop(T + "test_people_roles.py")),
])]

s11 = [anchor("o-soc", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("0", "Roles: two from the server, one route, every outcome in words; the older people client removed (" + rq("REQ-SOC-13") + ", before slice 1)", "the previous build and image"),
    ("1", "Friend links on one server, the directory, the Friends list", "the image back; feature word off"),
    ("2", "Profiles, visibility, pictures, listening (with SRV 2.5, 2.8)", "feature word"),
    ("3", "Block, report, mute", "the image back"),
    ("4", "Year in Music cards", "the previous build"),
    ("5", "Collaborative playlists; share links", "feature words"),
    ("6", "Across servers (with SRV 2.7), allow-list; taste match", "the Host’s switch, off by default"),
])]

s12 = [anchor("r-soc", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "A friend link to another server that stops answering leaves a stale friend.", "“Last known” on the list; the link stays until removed."),
    ("R2", "Spam requests from people of the same server.", "Block is silent; the Host can hide the directory."),
])]

decided = [
    "<b>Every visibility starts at Only me</b>; the header always shows.",
    "<b>A mute is kept on the server</b> and turns notices into already-read ones; the friend is not told.",
    "<b>Collaborative playlists build on the existing flag and added_by</b>, with a member table and a 7-day invitation.",
    "<b>Across servers: three consents, a one-day code, pinned keys</b>, an optional allow-list.",
    "<b>Encore has two roles, owner and member</b>, listed by the server; “can invite” is not one; one route changes a role and every outcome is a sentence.",
]

plain = ("<p>This page is about friends and sharing, which do not exist yet. You will ask someone on your server to be friends in one tap, or a friend on another server with a one-time code; "
         "each of you chooses what the other sees (everything starts private, shown with a lock). You can remove, block or mute a friend. Playlists can be edited together, songs and playlists shared as links, and Year in Music becomes a set of full-screen cards.</p><p>One thing that exists is wrong: in People, “Can invite” changes nothing and says nothing, because Encore has two roles, owner and member. The menu will offer only the roles the server has, and every change will say what happened.</p>")

disagree = [
    disagreement_row("Card " + rq("REQ-HST-04") + " (Statement)", "The Host invites “a guest, another owner, or someone who can invite”.", cite(S + "accounts.py", 551, "A role is owner or member.") + "; the data model has owner and member",
                     "two roles", "The code and docs/18: owner and member; a role that may invite without owning would be a new requirement (LATER), not a fix."),
    disagreement_row("Card " + rq("REQ-SOC-13") + " (Today)", "“the app sends PUT /people/{id} with role inviter”.", cite(A + "data/encore/encore_people.dart", 66, "'owner' : 'member'") + ": on an Encore server the Encore client sends PATCH with member; the PUT is the older client’s",
                     "WRONG", "The code: WRONG either way; which client sent the rig’s request is not settled by reading, and the design removes both causes (2.13)."),
]

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["f-none", "c-link", "d-soc", "q-local", "m-link"], "02": ["c-link", "i-soc"], "03": ["c-remote", "q-remote"], "04": ["c-list"], "05": ["c-profile"], "06": ["c-profile", "d-soc"],
     "07": ["c-remote", "c-profile"], "08": ["c-profile"], "09": ["c-playlist"], "10": ["c-profile"], "11": ["c-say-no", "d-soc"], "12": ["c-remote", "s7-soc"], "15": ["c-taste"],
     "16": ["c-kind"], "18": ["c-say-no", "m-mute"], "19": ["c-say-no", "d-soc"], "20": ["c-remote"], "21": ["f-year", "c-year"], "22": ["c-year"], "23": ["c-collab", "d-soc"],
     "24": ["c-share"], "14": ["c-year"], "13": ["f-role", "c-role", "i-soc", "t-soc"]}
entries = {"REQ-SOC-" + k: v for k, v in E.items()}
rc = write_td_page(area="SOC", fname="td-soc.html", title="friends and sharing", lead="Friends on one server and across servers, profiles with private parts, mute and block, playlists edited together, share links, and Year in Music as cards.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-SOC-14"])
sys.exit(rc)
