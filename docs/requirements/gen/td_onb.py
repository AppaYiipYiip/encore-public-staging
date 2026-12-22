"""td-onb.html: the technical design of getting in (REQ-ONB): Welcome with the invitation first, finding a server on the same Wi-Fi,
invitations that carry every address, words a stranger knows, one connection strip, update and empty states. python td_onb.py."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
CS = A + "features/onboarding/connect_screen.dart"

faults = []
faults.append('<div class="td-fault" id="f-words">' + h3("F1 · The sentence “another server answers” is made and then thrown away (" + rq("REQ-ONB-16") + ", PARTIAL)") + p(
    "The setup service says it in words (" + cite(A + "data/auth/server_setup_service.dart", 190, "Another server answers at") + ") but as a plain network failure; the Welcome page replaces every network failure by its own sentence, which names a product the person was never told about (" +
    cite(CS, 218, "NetworkFailure() => \"Can't reach", 219) + "), and the second address field is pre-filled with “Away from home” (" + cite(CS, 70, "TextEditingController(text: 'Away from home')") + "). "
    "<b>Design:</b> the service returns a failure of its own kind for a wrong server, and the page passes the service’s sentence through (2.6).") + "</div>")
faults.append('<div class="td-fault" id="f-first">' + h3("F2 · The typed address is the first thing on Welcome; there is no way to scan (" + rq("REQ-ONB-01") + ", WRONG)") + p(
    "The page shows a “Got a setup link? Paste it” button (" + cite(CS, 259, "Got a setup link? Paste it") + ") and directly under it the address field (" + cite(CS, 270, "labelText: 'Server address'") +
    "); the app can draw a QR code (<code>qr_flutter</code>) but not read one, and nothing looks for a server nearby (" + rq("REQ-ONB-13") + ").") + "</div>")
faults.append('<div class="td-fault" id="f-version">' + h3("F3 · “Your app is too old” is never said (" + rq("REQ-ONB-09") + ", PARTIAL)") + p(
    "The server sends <code>minAppVersion</code> (" + cite(S + "routes/info.py", 52, '"minAppVersion": MIN_APP_VERSION') + "), the app reads it into its model (" + cite(A + "data/encore/encore_models.dart", 644, "final String minAppVersion;") + ") and nothing uses it.") + "</div>")

faults.append('<div class="td-fault" id="f-ended">' + h3("F4 · An ended session never says Sign in again, and the stale phone locks out its home address (" + rq("REQ-ONB-03") + ", WRONG)") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 15, "F-02") + ", " + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 22, "F-03") + "): after the server ended the device, the app kept the cached Home, sent the old music-server login on every call until the server refused every device behind that address, and the menu said “Connected” with a wrong name. The name is a placeholder written at sign-in (" + cite(A + "core/server_name.dart", 5, "const defaultServerName = 'My music server';") + ") although the server’s own name is in the answer the phone already asked (" + cite(S + "routes/info.py", 54, '"name": svc.settings.server_name,') + "). <b>Design:</b> the first 401 that says the device is not signed in stops every call of that account and opens S-04 with the library kept (the NFR page’s F4); “Connected” is shown only after a call answered 2xx; sign-in saves the name from <code>GET info</code>, never a placeholder. <b>Also walked on 11 Dec (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 136, "F-24") + "):</b> signing the phone out from another of its owner’s devices answered 200, yet the phone went on working and, a few seconds later, made itself a new device session, because the server takes the music server’s login as proof of who asks (" + cite(S + "request_id.py", 26, "(the music server's login is what proves who asks)") + "). <b>Fix:</b> a device the owner signed out is remembered as signed out; the same login does not open a new session for it, and the phone shows Sign in again.") + "</div>")
s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-ONB-01", cite(CS, 259, "Got a setup link? Paste it"), links(("f-first", "F2"), ("c-welcome", "2.2"), ("m-welcome", "6.1"))),
    ("REQ-ONB-03", cite(A + "app/session.dart", 62, "List<ServerEndpoint> learnedAddresses"), links(("c-signin", "2.5"))),
    ("REQ-ONB-05", cite(A + "app/providers.dart", 72, "final activeServerProvider"), links(("c-pick", "2.7"))),
    ("REQ-ONB-06", cite(A + "app/shell.dart", 46, "const ConnectionBanner(),") + ", " + cite(A + "features/player/now_playing_screen.dart", 109, "const ConnectionBanner(),"), links(("c-strip", "2.8"), ("m-strip", "6.2"))),
    ("REQ-ONB-09", cite(A + "data/encore/encore_models.dart", 644, "minAppVersion"), links(("f-version", "F3"), ("c-update", "2.9"))),
    ("REQ-ONB-10", cite(A + "app/providers.dart", 107, "final libraryRepositoryProvider"), links(("c-empty", "2.10"), ("t-onb", "10"))),
    ("REQ-ONB-11", na("television is parked (D-18): the design reuses the pairing of the SRV page"), links(("c-signin", "2.5"))),
    ("REQ-ONB-13", cite(CS, 270, "Server address") + " (no discovery)", links(("c-find", "2.3"), ("q-find", "5.1"))),
    ("REQ-ONB-14", cite(S + "routes/info.py", 37, '@router.get("/info")') + " (no discovery answer)", links(("c-find", "2.3"), ("d-onb", "3"), ("i-onb", "4"), ("q-find", "5.1"))),
    ("REQ-ONB-15", cite(A + "features/people/invite_dialog.dart", 189, "This link only works on your home Wi-Fi."), links(("c-invite", "2.4"), ("q-invite", "5.2"))),
    ("REQ-ONB-16", cite(A + "data/auth/server_setup_service.dart", 190, "Another server answers at"), links(("f-words", "F1"), ("c-words", "2.6"))),
    ("REQ-ONB-02", cite(A + "domain/invite_link.dart", 39, "final String? serverId;"), links(("c-invite", "2.4"))),
]))

s2 = [fig("dg-onb-components", "Diagram O-1 · Getting in", comp("tdo1", "Getting in", [
    ("The phone", 10, 340, [("welcome", "connect_screen.dart (Welcome)", "address first today", "b b-warn"), ("join", "join_screen.dart", "invitation", "b b-acc"),
                            ("find", "Nearby finder (proposed)", "UDP probe + Android NSD", "b b-dash"), ("setup", "server_setup_service.dart", "checks the key; words", "b b-warn"),
                            ("strip", "ConnectionBanner", "two places today", "b b-warn")]),
    ("The Encore server", 390, 310, [("info", "GET /info", "key, challenge, minAppVersion", "b b-acc"), ("disc", "discovery answer (proposed)", "UDP 4533 + mDNS", "b b-dash"),
                                     ("inv", "invites", "one-time codes", "b b-acc"), ("addr", "home and away addresses", "ENCORE_HOME_URL, ENCORE_AWAY_URL", "b b-acc")]),
    ("Outside", 740, 190, [("msg", "Any messenger", "carries the link", "b"), ("cam", "The phone's camera", "reads the QR, opens the link", "b")]),
], [("find", "disc", {"dashed": True}), ("setup", "info"), ("join", "inv"), ("welcome", "setup")],
    foot="dashed: proposed · orange: where the faults are · the camera and the messenger hand the link to Join"),
    "Welcome and Join talk to the server’s /info and invitations; finding a server nearby is new on both sides; the camera that reads a QR is the phone’s own.")]
s2.append(anchor("c-welcome", "2.2 Welcome: the invitation first (" + rq("REQ-ONB-01") + ")"))
s2.append(ul([
    "Order on the page: (1) a server found on this Wi-Fi, by name, when there is one (2.3); (2) “Open your invitation”, which says: “Open the link you were sent, or point your camera at the QR code”; (3) “Paste a link”; (4) “Other ways to connect”, folded, holding the typed address.",
    "<b>A QR is read by the phone’s own camera</b>, not by a scanner inside Encore: the QR holds the invitation’s https link, which the app already opens (" + cite("app/android/app/src/main/AndroidManifest.xml", 80, 'android:scheme="https"') + "). No camera permission, no new library (D-86).",
]))
s2.append(anchor("c-find", "2.3 Finding a server on the same Wi-Fi (" + rq("REQ-ONB-13") + ", " + rq("REQ-ONB-14") + ")"))
s2.append(ul([
    "<b>Server, way 1: a UDP answer</b> on the same port number as the API, <code>4533/udp</code>, which the compose file publishes beside the TCP port (" + cite("server/encore_server/deploy/compose.yaml", 110, '"${ENCORE_PORT:-4533}:4533"') + "): a datagram <code>ENCORE?1</code> is answered with " +
    "<code>{\"v\":1,\"name\":…,\"key\":…,\"port\":…}</code> and nothing else (no account, no library, no other device). A container on the default bridge receives a broadcast only through the published port (R-40, measurement M-19).",
    "<b>Server, way 2: mDNS</b> <code>_encore._tcp</code> with the same three fields, only when the server runs on the host’s own network (host networking, a virtual machine, a plain install), with the Python <code>zeroconf</code> library (free, MIT/LGPL).",
    "<b>Neither works:</b> the admin Home says so and what to change (“Publish port 4533/udp” or “Use host networking”); the installer does not offer a way that fails on its platform (" + rq("REQ-INS-16") + ").",
    "<b>Phone:</b> " + prop("NearbyFinder") + " sends the datagram to the broadcast address of the Wi-Fi with Dart’s own <code>RawDatagramSocket</code> and asks Android’s built-in <code>NsdManager</code> for <code>_encore._tcp</code> through a small platform channel; it listens 2 s; it runs only on Welcome and when the server could not be reached (" + rq("REQ-ONB-06") + "). A found server is then checked like a typed one (the key and challenge of /info) before it is offered.",
    "<b>Nothing is kept</b> of what answered except the server the person picks; the server logs no probe and keeps no address of a phone (P3-34).",
]))
s2.append(anchor("c-invite", "2.4 An invitation carries everything (" + rq("REQ-ONB-15") + ")"))
s2.append(ul([
    "The link’s host is the <b>away</b> address when the Host has one (so it opens anywhere), and the link carries the home address as " + prop("h=") + " and the server key as <code>id=</code> (" + cite(A + "domain/invite_link.dart", 37, "The key of the server that made the invitation") + "); with no away address the host is the home address.",
    "Joining stores both addresses at once; the phone no longer waits for the first sign-in to learn the other (" + cite(A + "app/session.dart", 62, "learnedAddresses") + " stays as the update path).",
    "No away address: the dialog keeps its sentence (" + cite(A + "features/people/invite_dialog.dart", 189, "This link only works on your home Wi-Fi.") + ") and replaces the command it gives today (" + cite(A + "features/people/invite_dialog.dart", 208, "encore funnel on") + ") with the button of " + rq("REQ-ACC-14") + ".",
    "The friend installs nothing: the away address Encore sets up is an ordinary https address.",
]))
s2.append(anchor("c-signin", "2.5 Sign in, sign in again, a code from another device (" + rq("REQ-ONB-03") + ", " + rq("REQ-ONB-11") + ")"))
s2.append(p("The four refusals (wrong password, offline, another server, a code) follow 2.6. “Use a code from another device” is the pairing of the SRV page (Quick Connect, docs/32 AC-8): this phone shows six digits, a signed-in device of the same person approves, this phone receives its own key. "
            "“Sign in again” keeps the phone’s library and offers “Use a different account”. A television (" + rq("REQ-ONB-11") + ") uses the same pairing when it is un-parked; nothing is built for it now."))
s2.append(anchor("c-words", "2.6 Words a stranger knows (" + rq("REQ-ONB-16") + ")"))
s2.append(tbl(["Case", "Sentence (under the field or the button)", "Buttons"], [
    ("an address that cannot be used (checked before sending)", "“That is not an address Encore can use. It looks like 192.168.1.20:4533 or https://music.example.org.”", "—"),
    ("nothing answers", "“Can’t reach your server. Are you on the same Wi-Fi as your server?”", "Try again"),
    ("another server answers (" + prop("WrongServerFailure") + ")", "“Another server answers at this address, not yours. Your password was not sent to it.”", "—"),
    ("wrong name or password", "“The username or the password was not accepted.”", "—"),
    ("http on an address that is not at home", "“This address needs https, or must be on your home Wi-Fi.”", "—"),
    ("a used or expired invitation", "“This invitation was already used or has expired. Ask for a new one.”", "—"),
    ("the account was made, the first sign-in failed", "“Your account is ready, but signing in did not work yet.”", "Sign in (a button, not a text link)"),
]))
s2.append(p("What was typed stays. The pre-filled product name goes from the second address’s label (" + cite(CS, 55, "Tailscale") + "): it reads “Away from home”, as the link path already sets it."))
s2.append(anchor("c-pick", "2.7 Pick a server (" + rq("REQ-ONB-05") + ")"))
s2.append(p("A " + prop("ServerPicker") + " lists the phone’s server rows (each with its own library in the one database); each is asked <code>/info</code> once, and one that does not answer is grey with “Away: Encore plays what you downloaded from it.” Picking sets the active server (" +
            cite(A + "app/providers.dart", 72, "activeServerProvider") + "): Home changes at once from the local data, no network needed."))
s2.append(anchor("c-strip", "2.8 One strip, one place (" + rq("REQ-ONB-06") + ")"))
s2.append(p("The strip is hosted once, in the app’s root builder, at the top under the system bar, over every route (tabs, Now playing, pages outside the tabs); the two copies in " + cite(A + "app/shell.dart", 46, "ConnectionBanner") + " and " +
            cite(A + "features/player/now_playing_screen.dart", 109, "ConnectionBanner") + " go. A fifth cause, “Reconnecting to the Jam…”, comes from the Jam’s connection state, and the Jam page’s own card goes. Each cause is said once, a cross dismisses it, it leaves after 5 s, never Try again."))
s2.append(anchor("c-update", "2.9 An update that is needed (" + rq("REQ-ONB-09") + ")"))
s2.append(ul([
    "<b>App too old:</b> when the app’s version is below <code>minAppVersion</code>, a page (drawing S-93): “This server needs a newer Encore.” and one button, “Update Encore”, opening the release page on GitHub (D-56). Downloaded music still plays from Your Library.",
    "<b>Server too old:</b> when <code>apiVersion</code>’s major number is below the app’s, the same page says “Your server needs an update. Tell the person who runs it.”; the Host sees the update on the admin Home.",
    "<b>A server that shrank</b> keeps its built question (" + cite(A + "features/settings/shrink_notice.dart", 1, "") + ").",
]))
s2.append(anchor("c-empty", "2.10 Nothing to show says why (" + rq("REQ-ONB-10") + ")"))
s2.append(tbl(["Cause (" + prop("EmptyReason") + ")", "How it is known", "Sentence", "Button"], [
    ("no server", "no server row", "“Encore is not connected to a server yet.”", "Connect"),
    ("the server is away", "the resolver found no address (" + cite(A + "data/sync/endpoint_resolver.dart", 51, "class EndpointResolver") + ") and nothing is downloaded", "“Your server is not answering. Music you download plays without it.”", "Check your server"),
    ("the first sync is not finished (more than 3 s)", "the sync state has no completed sync", "“Getting your library for the first time…” with the count so far", "—"),
    ("the phone’s data could not be read", "the library repository failed (" + cite(A + "app/providers.dart", 107, "final libraryRepositoryProvider") + ")", "“Encore could not read its data on this phone.”", "Try again; then Sign in"),
]))
s2.append(p("Shown on Home and Your Library in place of an empty list. The fourth cause is the root the player’s page investigates (" + rq("REQ-PLR-03") + "); this page makes it visible, never blank."))

s3 = [anchor("d-onb", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("server", "no table; the discovery answer reads the name and key already kept", "a UDP listener and an mDNS record at start"),
    ("compose", cite("server/encore_server/deploy/compose.yaml", 110, '"${ENCORE_PORT:-4533}:4533"'), "+ <code>\"${ENCORE_PORT:-4533}:4533/udp\"</code>"),
    ("phone", "the server row’s endpoints (both addresses from the link)", "none (the endpoints list exists)"),
]), p("Never stored: the address of a phone that probed, of a visitor, or of any device that answered and was not picked (P3-34).")]

s4 = [anchor("i-onb", "4.1 Interfaces"), tbl(["Interface", "Request → answer", "Errors", "Who"], [
    ("<code>GET /info</code> (" + cite(S + "routes/info.py", 37, '@router.get("/info")') + ")", "<code>challenge</code> → key, signature, name, <code>apiVersion</code>, <code>minAppVersion</code>", "400 validation", "anyone"),
    (prop("UDP 4533: ENCORE?1"), "→ <code>{v, name, key, port}</code>, one datagram, to the sender only", "no answer when discovery is off", "anyone on the same network"),
    (prop("mDNS _encore._tcp"), "TXT: <code>v, name, key</code>; SRV: the port", "—", "anyone on the same network"),
    ("The invitation link", "<code>https://&lt;away or home&gt;/encore/join/&lt;code&gt;?id=&lt;key&gt;&amp;h=&lt;home&gt;</code>", "a used code: the sentence of 2.6", "whoever has the link"),
]), h3("4.2 Outside calls"), p("None: discovery stays on the home network; the invitation travels by whatever messenger the Host chooses.")]

q_find = seq2("tdo2", "A first start on the same Wi-Fi as the server", ["Person", "Welcome", "Encore server"], [
    ("m", 0, 1, "opens Encore for the first time"),
    ("m", 1, 2, "UDP ENCORE?1 to the Wi-Fi broadcast; NSD _encore._tcp"),
    ("m", 2, 1, "{name, key, port}", True),
    ("m", 1, 2, "GET /info?challenge=…"),
    ("m", 2, 1, "the key signs the challenge", True),
    ("m", 1, 0, "“Found on this Wi-Fi: Marwa’s music”", True),
    ("alt", "nothing answers in 2 s"),
    ("m", 1, 0, "invitation first; the typed address under Other ways", True),
    ("end",),
])
q_invite = seq2("tdo3", "A friend joins from mobile data", ["Host's phone", "Messenger", "Friend's phone", "Encore server"], [
    ("note", 0, "no away address: the dialog shows the button of ACC-14 first"),
    ("m", 0, 1, "link: https://away/encore/join/CODE?id=KEY&h=home"),
    ("m", 1, 2, "the friend taps it (or the camera reads the QR)"),
    ("m", 2, 3, "GET /info (away): the key matches id"),
    ("m", 2, 3, "POST auth/join"),
    ("m", 3, 2, "the device key", True),
    ("self", 2, "store home and away; works in both"),
])
s5 = [anchor("q-find", "5.1 Finding the server"), fig("dg-onb-find", "Diagram O-2 · A first start on the same Wi-Fi as the server", q_find, "The phone asks the network once, checks the answer’s key like any address, and offers the server by name."),
      anchor("q-invite", "5.2 Joining from anywhere"), fig("dg-onb-invite", "Diagram O-3 · A friend joins from mobile data", q_invite, "The link opens on the away address and carries the home one; the friend’s phone works in both places without typing anything.")]

m_welcome = sm("tdo4", "The Welcome page", 940, 210, {
    "look": (30, 80, 160, 50, "looking", "2 s, on this Wi-Fi", "b b-info"),
    "found": (330, 20, 220, 50, "found", "the server by name first", "b b-acc"),
    "none": (330, 140, 220, 50, "nothing found", "invitation first", "b"),
    "check": (700, 80, 200, 50, "checking", "the key; then sign in or join", "b b-info"),
}, [
    ("look", "r-10", "found", "l", "an answer, key checked", {"via": [(260, 95), (260, 45)], "at": (260, 36)}),
    ("look", "r+10", "none", "l", "2 s, nothing", {"via": [(260, 115), (260, 165)], "at": (260, 182)}),
    ("found", "r", "check", "l-10", "tap", {"via": [(625, 45), (625, 95)], "at": (625, 36)}),
    ("none", "r", "check", "l+10", "a link, a paste or an address", {"via": [(625, 165), (625, 115)], "at": (625, 182)}),
])
m_strip = sm("tdo5", "The connection strip", 940, 200, {
    "ok": (40, 70, 150, 50, "nothing shown", "", "b"),
    "shown": (380, 70, 220, 50, "one sentence", "top of every screen", "b b-warn"),
    "quiet": (740, 70, 170, 50, "quiet", "this cause is said", "b"),
}, [
    ("ok", "r", "shown", "l", "a cause lasts a few seconds", {"at": (285, 64)}),
    ("shown", "r", "quiet", "l", "5 s, or the cross", {"at": (670, 64)}),
    ("quiet", "b", "ok", "b", "the cause ends (a new cause shows again)", {"via": [(825, 165), (115, 165)], "at": (470, 158), "dashed": True}),
])
s6 = [anchor("m-welcome", "6.1 Welcome"), fig("dg-onb-sm-welcome", "Diagram O-4 · The Welcome page", m_welcome, "A found server comes first; with none, the invitation; every way ends at the same key check."),
      anchor("m-strip", "6.2 The strip"), fig("dg-onb-sm-strip", "Diagram O-5 · The connection strip", m_strip, "Each cause is said once in one place; it never offers Try again.")]

s7 = [tbl(["Question", "Answer"], [
    ("Discovery answer", "Only the name, the key and the port; never an account, the library or another device. A false answer cannot steal a password: the phone checks the key’s signature of its challenge before anything is sent (ADR-R40)."),
    ("Invitation", "Carries the server’s own addresses and a one-time code, never a password."),
    ("Privacy (P3-34)", "The server keeps no address of a probing phone; the phone keeps no address of a device it did not pick."),
])]

s8 = [tbl(["Operation", "Budget", "Measured"], [
    ("A server found on Welcome", "S · within 3 s of opening (the card)", "M-19 on the four ways of running"),
    ("Nothing to show says why", "the sentence within 3 s", "TC-ONB-10"),
])]

s9 = [ul(["A browser cannot send UDP or mDNS: it is opened at the server’s own address (or encore.local where mDNS works), so it needs no finding; the invitation link opens the browser’s Join page when the app is not installed."])]

s10 = [anchor("t-onb", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-ONB-01", rq("REQ-ONB-01"), "the order of Welcome", prop("app/test/features/welcome_order_test.dart")),
    ("TC-ONB-06", rq("REQ-ONB-06"), "one strip on a page outside the tabs", prop("app/test/features/connection_strip_test.dart")),
    ("TC-ONB-09", rq("REQ-ONB-09"), "app too old; server too old", prop("app/test/features/update_needed_test.dart")),
    ("TC-ONB-10", rq("REQ-ONB-10"), "each cause injected shows its sentence", prop("app/test/features/empty_reason_test.dart")),
    ("TC-ONB-13/14", rq("REQ-ONB-13") + ", " + rq("REQ-ONB-14"), "the answer has exactly three fields; M-19 on four platforms", prop(T + "test_discovery.py")),
    ("TC-ONB-15", rq("REQ-ONB-15"), "a link made at home joins from mobile data", "walk"),
    ("TC-ONB-16", rq("REQ-ONB-16"), "each sentence of 2.6", prop("app/test/features/connect_words_test.dart")),
])]

s11 = [anchor("o-onb", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "Words and the wrong-server failure; the strip in one place; update and empty states", "the previous build"),
    ("2", "Welcome order; the invitation with both addresses", "the previous build (an old link still works)"),
    ("3", "Discovery: the server’s answer, then the phone’s finder (after M-19)", "a Host switch turns the answer off"),
    ("4", "Pick a server; a code from another device (after the SRV pairing)", "the previous build"),
])]

s12 = [anchor("r-onb", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "A broadcast may not reach a container on Docker Desktop.", "M-19 on the four ways; the installer offers only what works there."),
    ("R2", "Some Wi-Fi networks (guest networks, client isolation) block broadcast.", "The page then says nothing was found and keeps the invitation first."),
])]

disagree = []

decided = [
    "<b>A QR is read by the phone’s own camera</b>: it holds the https link the app already opens; no scanner, no permission.",
    "<b>Discovery uses the API’s port number over UDP</b> (4533/udp) plus mDNS where it works; the phone uses Dart sockets and Android’s own NSD, no library.",
    "<b>The invitation’s link is on the away address when there is one</b>, carrying the home address.",
    "<b>The strip lives once at the top of every screen</b>; the Jam’s reconnecting joins it.",
]

plain = ("<p>This page is about getting into Encore. Today the Welcome page asks for an address first, cannot find a server on the same Wi-Fi, names a product a stranger does not know, and an invitation carries only one address. "
         "The design puts the invitation first (the phone’s own camera reads the QR), lets the server answer a question on the home network so the app can offer it by name, puts both addresses in the invitation, rewrites the refusals in plain words, "
         "keeps one connection sentence in one place, and says why when there is nothing to show.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-ONB-01": ["f-first", "c-welcome", "m-welcome"], "REQ-ONB-03": ["f-ended", "c-signin"], "REQ-ONB-05": ["c-pick"], "REQ-ONB-06": ["c-strip", "m-strip"],
           "REQ-ONB-09": ["f-version", "c-update"], "REQ-ONB-10": ["c-empty", "t-onb"], "REQ-ONB-11": ["c-signin"], "REQ-ONB-13": ["c-find", "q-find"],
           "REQ-ONB-14": ["c-find", "d-onb", "i-onb", "q-find"], "REQ-ONB-15": ["c-invite", "q-invite"], "REQ-ONB-16": ["f-words", "c-words"], "REQ-ONB-02": ["c-invite"]}
rc = write_td_page(area="ONB", fname="td-onb.html", title="getting in", lead="The invitation first, a server found on the same Wi-Fi, invitations with every address, plain refusals, one connection strip, and an empty screen that says why.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-ONB-02"])
sys.exit(rc)
