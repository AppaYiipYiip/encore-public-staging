from carry import *
import asbuilt

QP = "sometimes  when i open the app it doesnt show any songs or anything and askss me to close th eapp and re open it , like wtf"
b = []
b.append(decided([
    "<strong>The owner's \"it doesn't show any songs or anything\" is written here as a rule about what the app says when it has nothing to show</strong> (REQ-ONB-10): one sentence naming the cause and a button, never a blank screen. The cause itself is UNKNOWN and is investigated under PLR (REQ-PLR-03). The dead end \"close the app and open it again\" is REQ-PLR-01.",
    "<strong>Everything else is carried.</strong> Welcome, joining, signing in, the connection strip and the failed-edits and permission pages are specified state by state in the inventory and <code>docs/31</code>, <code>docs/32</code> and <code>docs/15</code>, and drawn. The owner has not complained about them in the words quoted in this baseline; each gets a card.",
    "<strong>One known conflict is flagged, not decided:</strong> the inventory says the Welcome screen still asks for an address, which <code>docs/15</code> A1 forbids (invitation or QR first, the typed address under \"Other ways to connect\"). The code today has both a pasted-link button and an \"Add another address\" button; whether the first screen still leads with an address field is not established by this reading (REQ-ONB-01 Today = UNKNOWN).",
    "<strong>New screens carried as COULD/SHOULD:</strong> Pick a server (a person on two servers) and Sign in on a TV with a code. The TV is parked (D-18), so the second is COULD.",
]))
b.append(h2("1. What the owner said, and what exists"))
b.append(callout('The owner, 9 Dec 2026: <em>"' + QP + '"</em>'))
b.append(h2("2. The screens"))
b.append(screens_table(["S-01", "S-02", "S-03", "S-04", "S-07", "S-08", "S-90", "S-91", "S-92", "S-93"], {
    "S-01": "Nothing new; REQ-ONB-01 asks whether the typed address still leads.",
    "S-07": "Specified here (REQ-ONB-05): the screen does not exist.",
    "S-90": "REQ-ONB-06 keeps the words; GRP and DLD use the same place for their own states.",
}))
b.append(h2("3. Every control"))
b.append(controls([
    ("Scan an invite / I have an invite link / Got a setup link? Paste it", "Join a server by QR or link; Paste reads the link the person copied", "S-02", "REQ-ONB-01", "EXISTS"),
    ("Other ways to connect: Add another address (for when you are away from home)", "Adds a typed address; shown under the other ways, never first", "S-71", "REQ-ONB-01", "EXISTS"),
    ("Join: I already have an account; Try again", "Switches to sign in; retries a failed join", "S-03", "REQ-ONB-02", "EXISTS"),
    ("Sign in; Use a different account", "Signs in; leaves the account this phone had", "S-04", "REQ-ONB-03", "EXISTS"),
    ("Pick a server (new)", "Lists a person's servers; a server that is away is greyed with a sentence", "Home", "REQ-ONB-05", "MISSING"),
    ("Dismiss (connection strip)", "Hides the strip; no Try again", "—", "REQ-ONB-06", "EXISTS"),
    ("Failed edits: Try all again, Try again, Let it go", "Retries or discards edits the server turned down", "—", "REQ-ONB-07", "EXISTS"),
    ("Permission prompts: Allow, Not now", "Say why before the system's question; \"Not now\" ends it with no second question", "System settings", "REQ-ONB-08", "EXISTS"),
    ("Follow the server? Cancel, Follow the server", "Asks before removing songs the server no longer lists", "—", "REQ-ONB-09", "EXISTS"),
    ("The nothing-to-show sentence and its button (new)", "Names the cause and offers Try again, Sign in, or Check your server", "S-90, S-71", "REQ-ONB-10", "MISSING"),
]))

b.append(h3("Welcome, found nearby (new)"))
b.append(controls([
    K("Found-nearby card: server name, Continue", "Z4", "Shown when a server answers the probe; Continue goes to joining or signing in", "S within 3 s of opening Welcome; the card appears when the answer arrives", "S-02 or Sign in", "REQ-ONB-13", "MISSING"),
    K("The line \"Looking on this Wi-Fi...\"", "Z4", "Tells the person the phone is looking; becomes the found card, a list of several, or \"No server found on this Wi-Fi\"", "I the line is there at once", "—", "REQ-ONB-13", "MISSING"),
    K("\"Other ways to connect\": scan an invitation, paste a link, type an address", "Z4", "Opens the three other ways; the typed address stays the last", "I", "S-01 forms", "REQ-ONB-01, 13", "EXISTS"),
]))

b.append(h2("4. Requirements"))

# ---------------------------------------------------------------- new drawings (D-82)
def _btn(txt, bg="#19E68C", fg="#000"):
    return f'<div style="margin-top:8px;background:{bg};color:{fg};border-radius:20px;padding:8px;text-align:center;font-weight:800;font-size:12px">{txt}</div>'


ph_found = phone(
    '<div style="text-align:center;padding:16px 14px 4px"><div style="font-size:22px;letter-spacing:2px;color:#19E68C">▮▮▮▮</div><div style="font-size:18px;font-weight:800">Welcome to Encore</div><div style="font-size:11px;color:var(--e-on-muted)">Your music, from your own server.</div></div>',
    '<div class="ph-card" style="margin:10px 12px;padding:12px;position:relative">' + pin(1, "right:-4px;top:-8px") +
    '<div style="font-size:10px;color:var(--e-on-muted)">Found on this Wi-Fi</div><div style="font-size:15px;font-weight:800">Maple Street</div>'
    '<div style="font-size:11px;color:var(--e-on-muted)">An Encore server</div>' + _btn("Continue") + '</div>',
    '<div style="padding:4px 14px;font-size:11px;color:var(--e-on-muted);position:relative">' + pin(2, "right:12px;top:-6px") + 'Looking on this Wi-Fi… <span style="color:#19E68C">a second server would be listed here</span></div>',
    '<div style="padding:12px 14px;position:relative">' + pin(3, "right:12px;top:6px") + '<div style="font-size:12px;font-weight:700;border-top:1px solid #2c2c33;padding-top:10px">Other ways to connect ⌄</div>'
    '<div style="font-size:11px;color:var(--e-on-muted);margin-top:4px">Scan an invitation · paste a link · type an address</div></div>')
ph_invite = phone(top("Invite someone", "×", ""),
    '<div class="ph-card" style="margin:8px 12px;padding:10px;font-size:11px;word-break:break-all">http://192.168.1.23:4540/encore/join/7K3-9QX…</div>',
    '<div style="padding:6px 14px;font-size:11px;position:relative">' + pin(4, "right:12px;top:-4px") + '<b>This link only works on your home Wi-Fi.</b><br><span style="color:var(--e-on-muted)">A friend who is away from home cannot open it. Your server needs an internet address.</span></div>',
    '<div style="padding:0 14px;position:relative">' + pin(5, "right:12px;top:-2px") + _btn("Set up away from home") + '<div style="font-size:10px;color:var(--e-on-muted);margin-top:6px;text-align:center">About 3 minutes · you sign in to Tailscale once · your friend installs nothing</div></div>',
    '<div style="padding:10px 14px;font-size:11px;color:var(--e-on-muted)">The command <code style="background:#26262c;color:#fff;padding:1px 5px;border-radius:4px">encore funnel on</code> does the same.</div>')

b.append(h3("New drawings (D-82)"))
b.append(frames([
    figure(ph_found, "<b>Drawing ON-D1 · The app finds the server by itself (S-01).</b> The Welcome page, on the same Wi-Fi as the server.", [
        (1, "The server is offered by name with one button; nothing is typed and no address is shown. <em>REQ-ONB-13</em>"),
        (2, "A line says it is looking; a second server would be listed beside the first; with none it says so. <em>REQ-ONB-13</em>"),
        (3, "An invitation, a QR, a link and a typed address stay, one tap away. <em>REQ-ONB-01, 13</em>")]),
    figure(ph_invite, "<b>Drawing ON-D2 · An invitation that works away from home (S-51 invitation).</b> What the owner sees when the server has no away address yet.", [
        (4, "Said before the link is sent (as built), in the order what is wrong, what fixes it. <em>REQ-ONB-15</em>"),
        (5, "A button, not a command: it does what <code>encore funnel on</code> does and says each step. <em>REQ-ACC-14</em>")]),
]))

b.append(C("REQ-ONB-01", "Welcome: invitation or QR first", "MUST",
    "The Welcome screen shall lead with an invitation (scan a QR or paste a link) or with a server this phone found nearby; the typed address shall be under \"Other ways to connect\" and never first.",
    "UNKNOWN", "the inventory says the code asks for an address first (docs/15 A1 forbids it); the controls scan shows a pasted-link button and an \"Add another address\" button; which comes first was not walked.",
    "A fresh install: the first screen offers scan or paste; the typed address is one step away; with a server nearby, the screen names it.",
    "Walk on a fresh install + widget test.", "<code>docs/15</code> section 2 (A1); inventory S-01."))
b.append(C("REQ-ONB-02", "Join an invitation", "MUST",
    "An invitation shall show \"Join &lt;server&gt;, invited by &lt;name&gt;\", ask for a name and a password, and handle: not the server that invited you, a code expired or used, offline, success.",
    "EXISTS", BUILT,
    "Each listed state is reached once on the release candidate and shows its sentence.",
    "Walk + existing tests.", "inventory S-02; <code>docs/32</code>."))
b.append(C("REQ-ONB-03", "Sign in and sign in again", "MUST",
    "Signing in shall handle a wrong password, offline, another server and a code from another device; when a session ends, \"Sign in again\" shall keep the phone's library and offer \"Use a different account\".",
    "PARTIAL", "(read) the sign-in controls exist; \"a code from another device\" was not found in the controls scan.",
    "Each listed state is reached and shows its sentence; the code from another device is <strong>UNKNOWN</strong> (the inventory lists it; the code has no control for it): whether it is wanted is the owner's to say.",
    "Walk + tests.", "inventory S-03, S-04; <code>docs/32</code>."))
b.append(C("REQ-ONB-04", "A rejected sign-in explains the reason", "SHOULD",
    "A refused sign-in shall say whether the password is wrong, the account is gone, or the server is another server, in one calm sentence each.",
    "EXISTS", "(read) <code>login_problem.dart</code>.",
    "The three causes show three sentences.", "Existing tests.", "inventory S-03; REQ-NFR-17."))
b.append(C("REQ-ONB-05", "Pick a server", "SHOULD",
    "A person who is a member of two servers shall be able to pick which one this phone shows, with a server that is away greyed and explained.",
    "MISSING", "(read) the screen does not exist (inventory: new).",
    "Two accounts on two servers: the picker lists both; the away one says so; picking switches Home at once, from the local database.",
    "Test + walk.", "inventory S-07; <code>docs/31</code> O-3."))
b.append(C("REQ-ONB-06", "The connection strip: one calm sentence per outage", "MUST",
    "Every outage shall be said once, in one calm sentence, in the same place on every screen (offline, server away, another server answers, Jam reconnecting), with a cross to dismiss it, gone by itself after 5 s, and no Try again.",
    "EXISTS", "(read) <code>connection_banner.dart</code>; not walked.",
    "Each outage shows its sentence once and clears itself.", "Walk + existing tests.", "inventory S-90; <code>docs/31</code> CN-1; D-45; REQ-NFR-17."))
b.append(C("REQ-ONB-07", "Failed edits can be retried or let go", "SHOULD",
    "An edit the server turned down shall be listed with Try again and Let it go, singly and for all.",
    "EXISTS", "(read) <code>failed_edits.dart</code>.",
    "One failed edit is listed and retried or dropped.", "Existing tests.", "inventory S-91; <code>docs/34</code>."))
b.append(C("REQ-ONB-08", "A permission is asked once, with a sentence before it", "MUST",
    "A permission (notifications, camera, storage) shall be asked once, after a sentence saying why; \"Not now\" or a refusal shall end it with no second question, and the app shall say how to allow it later.",
    "EXISTS", "(read) <code>download_notifications_prompt.dart</code>; the camera and storage prompts were not found separately.",
    "Refuse once: no second prompt; the page shows how to allow it.", "Walk on Android 12 and 16.", "inventory S-92; D-52."))
b.append(C("REQ-ONB-09", "An update that is needed, and a server that shrank", "SHOULD",
    "When the app is too old for the server, or the server too old for the app, the app shall say which; when the server lists far fewer songs than before it shall keep the phone's library and ask before following.",
    "PARTIAL", "(read) the shrink notice exists (<code>shrink_notice.dart</code>); the update-needed screen is partly built.",
    "The two update states and the shrink question each show their sentence and a way forward.", "Walk + tests.", "inventory S-93; <code>docs/31</code>."))
b.append(P("REQ-ONB-10", "Nothing to show says why, and offers a button", "MUST",
    "When the app opens and the library is empty, still loading for more than 3 s, or unreadable, the screen shall say in one sentence which of these it is (no server found, the server is away, the first sync has not finished, the phone's data could not be read) and shall offer the one button that fits (Check your server, Sign in, Try again); it shall never show a blank screen.",
    "UNKNOWN", "the owner reports a screen with no songs (build 179); the cause is not found (REQ-PLR-03); whether any path today shows nothing without a sentence is not audited.",
    "TC-ONB-10: with each of the four causes injected on a copy of the owner's data, the page shows its sentence and button within 3 s; with songs present no such sentence appears.",
    "Test + walk on a copy of the owner's data.",
    "The owner, 9 Dec 2026: \"sometimes when i open the app it doesnt show any songs or anything\". The three seconds, the four causes and the buttons are the advisor's; REQ-NFR-03 and 14 are the numbers and the principle this applies."))
b.append(C("REQ-ONB-11", "Sign in on a television with a code", "COULD",
    "A television (later) shall show a short code that a signed-in phone confirms, so that nobody types a password with a remote.",
    "MISSING", "(read) the screen does not exist (inventory: new); television is parked (D-18).",
    "A code is shown, waiting, signed in or expired, drawn at class T; nothing is built before television is un-parked.",
    "Later; demonstration.", "inventory S-08; D-18, ADR-R42."))

b.append(O("REQ-ONB-13", "The app finds a server on the same Wi-Fi by itself", "MUST",
    "A person who opens Encore for the first time on the same Wi-Fi as their server shall be offered that server by its name, without typing an address or knowing what one is; an invitation (link or QR) stays the first way in and a typed address stays under Other ways to connect.",
    "MISSING", "(read) not built: the Welcome page (picture S-01) offers a pasted setup link and a typed address; the app has no discovery library (<code>pubspec.yaml</code>); ADR-R40 (23 Oct 2026) decided it and only its first part shipped (the server's key and the checked probe); the old drawing of \"this phone found a server nearby\" was never built. The built owner phone showed the server only because it had been signed in before.",
    "On a clean phone on the same Wi-Fi as a test server, the Welcome page shows the server by name within 3 s (class S) of opening and one tap goes to sign-in or joining; with two servers it lists both; with none it says nothing was found on this Wi-Fi and keeps the invitation and the typed address; on another network nothing is offered.",
    "A walk on the rig with the server in each way of running (REQ-ONB-14), <code>TC-ONB-13</code>.",
    "The owner (D-82): \"the app automaticaly detects server in network is not yet setup ?\"; on 23 Oct 2026 (ADR-R40): a non-technical user will not know what an IP address is, and in Plex and other media apps the server is detected automatically on the same Wi-Fi. They are right: it is not built.",
    reuse="ADR-R40; <code>endpoint_resolver.dart</code> (the race of addresses); the checked probe."))
b.append(P("REQ-ONB-14", "A server lets itself be found, in every way it can be installed", "MUST",
    "The server shall answer a discovery probe from a phone on the same network with its name, its key and its port and nothing else (no account names, no library data, no address of any other device), by two ways at once: a small answer on a fixed UDP port that the container publishes, as Jellyfin does (<a href=\"08-research.html#R-40\">R-40</a>), and mDNS where the server runs on the host's own network; a server that cannot be found either way shall say so on its admin Home with what to change, never silently; the phone shall send the probe only from the Welcome page and when the server could not be reached (REQ-ONB-06), and shall never store another device's address.",
    "MISSING", "(read) the server has <code>/info</code> with a challenge and a key (ADR-R40) and no discovery answer; <code>encore.local</code> was planned for the browser wizard only. Docker's own pages say host networking exists on Linux and, from Docker Desktop 4.34, as an opt-in that works on TCP and UDP only, and are silent on whether broadcast or multicast from a container on the default bridge network reaches the home network (<a href=\"08-research.html#R-39\">R-39</a>); forum reports say Jellyfin's UDP discovery fails on a bridge unless the port is published, unconfirmed (R-40). Which way works where is <strong>not known</strong> (M-19).",
    "TC-ONB-14: on a Linux container with the port published, Docker Desktop on Windows, a virtual machine and a host-network container, a phone on the same Wi-Fi gets an answer within 2 s with exactly the name, the key and the port, and a phone on mobile data gets none; the way that fails on a platform is not offered there by the installer (REQ-INS-16).",
    "Measurement M-19 on each of the four, then a test, <code>TC-ONB-14</code>.",
    "Needed because the Welcome page cannot find a server that a container hides. The two ways, the fixed port and what the answer may hold are the advisor's; Jellyfin's design is the reference; the rule that no address is kept follows P3-34. An iOS app would need the system's permission to look for devices on the local network; not read (D-79: iOS is designed for, not built).",
    reuse="ADR-R40; the server's <code>/info</code>; the installer's helper on Windows and Mac (<code>docs/36</code>)."))
b.append(P("REQ-ONB-15", "An invitation carries everything a friend needs, and the friend installs nothing", "MUST",
    "An invitation (link and QR) shall carry the server's key, every address the server has (home first, then away if set) and the one-time code, and joining shall store them all, so that the phone works at home and away with nothing typed; the friend shall never be asked to install Tailscale or any other program when the Host uses the away address Encore sets up; when the Host has no away address the invitation shall say so before it is sent (as built) and offer the button of REQ-ACC-14, not a command to type.",
    "PARTIAL", "(read, <code>invite_dialog.dart</code>) the link made carries <b>one</b> address, the one the owner's phone is connected to; with no internet address the dialog says \"This link only works on your home Wi-Fi\" and tells the owner to run <code>encore funnel on</code> on the server computer: a command and no button, against D-61; after signing in, the phone learns the server's other addresses (the dialog's own comment; <code>learnedAddresses</code> in <code>session.dart</code>). Not walked with a friend away from home.",
    "TC-ONB-15: with the away address set, a link made at home opens on a phone on mobile data, joins, and works at home and away afterwards with nothing installed; with it unset the dialog shows the button of REQ-ACC-14 and no command.",
    "A walk with a second phone on mobile data, <code>TC-ONB-15</code>.",
    "The owner (D-82) asked: \"me inviting a friend would automatically give them ip address of server and tailscale stuff ?\" As built the answer is half: one address is carried, the rest is learned after sign-in, and the away address needs a command. Carrying every address and replacing the command with a button are the advisor's; the home-versus-away rule is D-61's.",
    reuse="The invitation dialog; <code>learnedAddresses</code>; ADR-R25 (the away address, <code>docs/35</code> add-on <code>away</code>)."))

b.append(asbuilt.kept_card("ONB", 12, "first-run and connection screens"))
import holes
b.append(holes.ONB)
b.append(h2("5. State table"))
b.append(states([
    ("Welcome: searching / found one / found several / found none / scanning / pairing code / typed address", "existing drawings of S-01", "REQ-ONB-01", "linked"),
    ("Join: every state of the inventory", "existing drawings of S-02", "REQ-ONB-02", "linked"),
    ("Sign in / sign in again: every state", "existing drawings of S-03, S-04", "REQ-ONB-03, 04", "linked"),
    ("Pick a server: one / two / a server away", "existing drawings of S-07", "REQ-ONB-05", "linked"),
    ("Connection strip: every outage", "existing drawings of S-90", "REQ-ONB-06", "linked"),
    ("Nothing to show: four causes", "not drawn", "REQ-ONB-10", "O-1 to O-4"),
]))
b.append(h2("6. Test cases owed"))
b.append(tests([
    ("TC-ONB-01 to 09, 11", "REQ-ONB-01 to 09, 11", "Existing tests plus a fresh-install walk of every state in the inventory on profiles A and B"),
    ("TC-ONB-10", "REQ-ONB-10", "Four injected causes on a copy of the owner's data"),
    ("TC-ONB-13 to 15", "REQ-ONB-13 to 15", "Walks on the rig in each way of running the server and with a second phone on mobile data; measurement M-19"),
]))
b.append(asbuilt.appendix("ONB", "".join(b), "REQ-ONB-12"))
page("req-onb.html", "First run, connecting and messages (REQ-ONB)", "First run and connecting",
     "First run, connecting, signing in and every outage message",
     "Welcome, joining an invitation, signing in, the connection strip, failed edits, permissions and updates. Carried from the inventory and <code>docs/15</code>, <code>31</code>, <code>32</code>, with one new rule from the owner's report: the app never shows a blank screen without saying why.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-01</code> to <code>S-04</code>, <code>S-07</code>, <code>S-08</code>, <code>S-90</code> to <code>S-93</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("onb written")
