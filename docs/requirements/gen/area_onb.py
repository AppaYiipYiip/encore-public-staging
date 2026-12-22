from carry import *
import asbuilt
import holes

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
    K("Got a setup link? Paste it", "Z4", "Reads the clipboard: an invitation opens Join, a setup link fills in the form, anything else shows a snackbar", "I the clipboard is read on the phone", "Join (S-02), or the form", "REQ-ONB-01", "EXISTS"),
    K("Scan an invite / I have an invite link", "Z4", "(read from the code) neither label is in the Welcome page's code and the app has no scanner library (<code>qr_flutter</code> only draws a code); REQ-ONB-01 asks for scan or paste", "L the camera is read on the phone", "Join (S-02)", "REQ-ONB-01", "MISSING"),
    K("Other ways to connect: Add another address (for when you are away from home)", "Z4", "Shows a second address field under the first; the heading \"Other ways to connect\" is the design (REQ-ONB-01, 13), the button is as built", "I", "The second address field", "REQ-ONB-01", "EXISTS"),
    K("Join: I already have an account", "Z4", "Goes to the Welcome page to sign in with a name and a password; off while the account is being made", "I", "S-01", "REQ-ONB-02", "EXISTS"),
    K("Join: Try again", "Z4", "Asks the server about the invitation again; shown only when the server could not be reached", "S", "The Join form, or the same sentence", "REQ-ONB-02, 16", "EXISTS"),
    K("Sign in", "Z4", "(read from the code, Sign in again) sends the new password; the phone's music, playlists and downloads stay as they are", "S", "Home, with the session renewed", "REQ-ONB-03", "UNKNOWN"),
    K("Use a different account", "Z4", "(read from the code, Sign in again) asks, then signs this account out", "L", "The Welcome page", "REQ-ONB-03", "UNKNOWN"),
    K("The Sign in again card on Home", "Z4", "The card that should replace the library when the server has ended the phone\u2019s session; <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> after the server ended the session it never appeared: Home showed the cached library, the profile menu said Connected, and the phone went on sending its old token until the server answered 429 to every call; signing the device out from another device did not show it either, the phone quietly made itself a new session (<code>design-captures/S-10/session-ended-shows-cache.png</code>, <code>design-captures/S-27/menu-owner-session-ended.png</code>, <code>design-captures/S-72/sync-now-after-server-sign-out.png</code>; findings F-02, F-03, F-24)", "I", "Sign in again", "REQ-ONB-03", "WRONG"),
    K("Servers (a row in the profile menu, with two servers or more)", "Z10", "Opens the list of this person's servers; the old drawings of S-07 draw it as a page of cards", "I", "S-07", "REQ-ONB-05", "MISSING"),
    K("A server in the list: pick it", "Z4", "Shows that server's library at once, from the phone's own copy; the server is asked behind it", "L", "Home of that server", "REQ-ONB-05", "MISSING"),
    K("A server that is away (the greyed row)", "Z4", "Stays in the list and says what still works; picking it shows its downloaded songs", "L", "Home, offline", "REQ-ONB-05", "MISSING"),
    K("Dismiss (connection strip)", "Z3", "The cross at the right end of the strip across the top of the page, above the top bar (picture S-31, waiting for the server: \"Can't reach your server.\"); hides the strip, there is no Try again", "I", "—", "REQ-ONB-06", "EXISTS"),
    K("The connection strip (tab pages): its sentence", "Z3", "One calm sentence, \u201cYou\u2019re offline. Downloaded music still plays.\u201d, with a Dismiss cross; <strong>walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>:</strong> on Now playing the strip sat at the top; on Home, about 3 s after Wi-Fi and data went off, the same sentence showed in one slim row above the mini player with a cross, and was gone a few seconds later (said once). The server-away and other-server sentences were not tried (<code>design-captures/S-90/strip-no-internet.png</code>, <code>design-captures/S-31/offline-paused.png</code>, <code>design-captures/S-10/offline.png</code>, <code>design-captures/S-17/offline-top.png</code>)", "I", "\u2014", "REQ-ONB-06", "EXISTS"),
    K("Failed edits: Try all again", "Z5", "(read from the code) at the end of the heading row, shown only with two failed edits or more; retries them all", "S", "Each edit leaves the list when the server accepts it", "REQ-ONB-07", "UNKNOWN"),
    K("Failed edits: Try again", "Z5", "(read from the code) the round arrow at the end of one edit's row; retries that edit", "S", "The edit leaves the list or stays with its reason", "REQ-ONB-07", "UNKNOWN"),
    K("Failed edits: Let it go", "Z5", "(read from the code) the cross at the end of one edit's row; forgets that edit", "L", "The edit leaves the list; the list shows the server's truth", "REQ-ONB-07", "UNKNOWN"),
    K("Permission prompts: Allow", "Z4", "(read from the code, download progress) the full-screen sentence, then the system's own question", "L the system answers", "Back to the download", "REQ-ONB-08", "UNKNOWN"),
    K("Permission prompts: Not now", "Z4", "(read from the code) ends the question; there is no second question", "I", "Back to the download", "REQ-ONB-08", "UNKNOWN"),
    K("Follow the server? Follow the server", "Z4", "(read from the code) a text button under the notice \"Your server lists far fewer songs than before\"; asks first", "I", "The question below", "REQ-ONB-09", "UNKNOWN"),
    K("Follow the server? Cancel", "Z11", "(read from the code) closes the question; the phone's library stays as it was", "I", "—", "REQ-ONB-09", "UNKNOWN"),
    K("Follow the server? Follow the server (the question's button)", "Z11", "(read from the code) asks the server for a full pass; songs it no longer lists disappear from this phone", "S", "A shorter library", "REQ-ONB-09", "UNKNOWN"),
    K("Nothing to show: Connect to a server (drawing O-1)", "Z4", "Opens the Welcome page; shown when the phone has no server", "I", "S-01", "REQ-ONB-10", "MISSING"),
    K("Nothing to show: Check your server (drawing O-2)", "Z4", "Asks the server and says what it answered", "S", "Home, or the same sentence with the reason", "REQ-ONB-10", "MISSING"),
    K("Nothing to show: Try again (drawing O-3)", "Z4", "Asks for the library again; shown after 3 seconds of a first sync that has not finished", "S", "The library, as it arrives", "REQ-ONB-10", "MISSING"),
    K("Nothing to show: Rebuild from the server; Details (drawing O-4)", "Z4", "Throws away the phone's unreadable copy and fetches the library again; Details says what could not be read", "J", "The library, rebuilt", "REQ-ONB-10", "MISSING"),
]))

b.append(h3("Connect and Join (drawings ON-1 to ON-3)"))
b.append(controls([
    K("Connect: the button while it works", "Z4", "Shows each step (Looking for your server…, Reaching Home…, Looking at your library…, Saving…); the fields are locked meanwhile", "S", "Home (a first sign-in) or the sentence of a refusal", "REQ-ONB-16", "EXISTS"),
    K("Connect: a refused sign-in, an address that does not answer", "Z4", "One red sentence above the button; what was typed stays", "S", "The same page", "REQ-ONB-04, 16", "PARTIAL"),
    K("Connect: another server answers at the address", "Z4", "The service has the sentence; the page replaces it with the one for an address that does not answer", "S", "The same page", "REQ-ONB-16", "WRONG"),
    K("Connect: an address that cannot be used (ON-2)", "Z4", "A sentence under the address field before anything is sent; as built it says \"(host is not a private address)\"", "I", "The same page", "REQ-ONB-16", "PARTIAL"),
    K("Join: Join", "Z4", "Makes the account (Making your account…), then signs in (Signing you in…)", "S", "Home", "REQ-ONB-02", "EXISTS"),
    K("Join: the account is made and the first sign-in failed (ON-3)", "Z4", "Says the account exists and to tap I already have an account; the way on is a text button as built", "S", "The Welcome page", "REQ-ONB-02, 16", "PARTIAL"),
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
    '<div style="padding:0 14px;position:relative">' + pin(5, "right:12px;top:-2px") + _btn("Away from home: what to do") + '<div style="font-size:10px;color:var(--e-on-muted);margin-top:6px;text-align:center">Opens the page that shows the command, the address and a check · Tailscale is set up at the computer · your friend installs nothing</div></div>',
    '<div style="padding:10px 14px;font-size:11px;color:var(--e-on-muted)">The command <code style="background:#26262c;color:#fff;padding:1px 5px;border-radius:4px">encore funnel on</code> does the same.</div>')

b.append(h3("New drawings (D-82)"))
b.append(frames([
    figure(ph_found, "<b>Drawing ON-D1 · The app finds the server by itself (S-01).</b> The Welcome page, on the same Wi-Fi as the server.", [
        (1, "The server is offered by name with one button; nothing is typed and no address is shown. <em>REQ-ONB-13</em>"),
        (2, "A line says it is looking; a second server would be listed beside the first; with none it says so. <em>REQ-ONB-13</em>"),
        (3, "An invitation, a QR, a link and a typed address stay, one tap away. <em>REQ-ONB-01, 13</em>")]),
    figure(ph_invite, "<b>Drawing ON-D2 · An invitation that works away from home (S-51 invitation).</b> What the owner sees when the server has no away address yet.", [
        (4, "Said before the link is sent (as built), in the order what is wrong, what fixes it. <em>REQ-ONB-15</em>"),
        (5, "Opens the page that shows the command, the address, a check and the switch; nothing is installed or signed in from the app (D-94(2)). <em>REQ-ACC-14</em>")]),
]))

b.append(h3("Connect and Join: the states no old drawing shows (10 Dec 2026)"))
b.append(p("The old drawings (<code>docs/design/directions</code>) already show Join in every state, Sign in (wrong password, the server not answering, another server answering), Sign in again, Pick a server, Sign in on a TV (the six-digit code, five minutes, the phone's side) and Update needed (the app too old, the server too old). They are kept as drawn. Three states of the code have no drawing anywhere and are drawn here; the table after them lists every sentence the two pages can say, read from the code, and where it differs from a drawing."))
b.append(holes.ON_FRAMES)
b.append(holes.ONB_SENTENCES)
b.append(holes.JO_FRAMES)
b.append(h3("The connection strip, drawn from the code (10 Dec 2026)"))
b.append(p("The old drawing S-90 puts the strip at the top of every page and gives it buttons (Try again, Your server) and a Jam state. The code (the app wins, D-43) has <strong>four sentences, one cross, no button</strong>, and puts the strip in <strong>two places</strong>: a row above the mini player and the tab bar on every tab page and the pages opened from them (<code>shell.dart</code>), and across the top of Now playing (<code>now_playing_screen.dart</code>; picture S-31). Pages outside the tabs, such as Settings, have none. The card REQ-ONB-06 and REQ-NFR-17 say the same place on every screen; that is not what the code does, so the card is PARTIAL until it is decided which place is the one: either the card is changed to say the two places, or the code is changed to one place. Neither is decided here."))
b.append(holes.ONB_STRIP)
b.append(holes.ONB_SENTENCES2)
b.append(holes.ONB_STRIP_CONTROLS)
b.append(h3("Sign in again, Pick a server, Update needed and Sign in on a TV (10 Dec 2026)"))
b.append(p("The old drawings of S-04, S-07, S-08 and S-93 (<code>docs/design/directions</code>) stay as history until the owner approves this page (D-77). They are drawn again here with their pins and their controls. <strong>Only Sign in again is in the code</strong> (read in <code>login_problem.dart</code>, not walked). <em>Your servers</em> (S-07), <em>Update Encore</em> (S-93) and the television code (S-08) are the old drawings' words and have no screen in the app: they are PROPOSAL, Today MISSING (REQ-ONB-05, 09, 11). A &ldquo;Sign in with a code from another device&rdquo; button on the sign-in page (S-03) is likewise not in the code; the television frames show the same code mechanism."))
b.append(holes.SI_FRAMES)
b.append(holes.SRV_FRAMES)
b.append(holes.TV_FRAMES)
b.append(holes.SI_CONTROLS)

b.append(C("REQ-ONB-01", "Welcome: invitation or QR first", "MUST",
    "The Welcome screen shall lead with an invitation (scan a QR or paste a link) or with a server this phone found nearby; the typed address shall be under \"Other ways to connect\" and never first.",
    "WRONG", "(read 10 Dec 2026) the Welcome page shows a “Got a setup link? Paste it” button (<code>app/lib/features/onboarding/connect_screen.dart:236</code>) and directly under it the address field (<code>app/lib/features/onboarding/connect_screen.dart:247</code>): typing an address comes first, which docs/15 A1 forbids. The app can draw a QR code but cannot read one, and nothing looks for a server nearby (REQ-ONB-13).",
    "A fresh install: the first screen offers scan or paste; the typed address is one step away; with a server nearby, the screen names it.",
    "Walk on a fresh install + widget test.", "<code>docs/15</code> section 2 (A1); inventory S-01."))
b.append(C("REQ-ONB-02", "Join an invitation", "MUST",
    "An invitation shall show \"Join &lt;server&gt;, invited by &lt;name&gt;\", ask for a name and a password, and handle: not the server that invited you, a code expired or used, offline, success. Under the username field one line says: \"Others here see this name. A nickname is fine, and you can change what they see later.\" (the second half only in a build where the change exists)",
    "EXISTS", BUILT + " #262 (read on <code>main</code>, not walked): a retry finishes a join that was half made, the invitation survives a refresh, and the name and password lock once the account exists.",
    "Each listed state is reached once on the release candidate and shows its sentence.",
    "Walk + existing tests.", "inventory S-02; <code>docs/32</code>."))
b.append(C("REQ-ONB-03", "Sign in and sign in again", "MUST",
    "Signing in shall handle a wrong password, offline and another server; when a session ends, \"Sign in again\" shall keep the phone's library and offer \"Use a different account\". The code from another device is not in the first version: television is parked (REQ-ONB-11).",
    "WRONG", "walked 10 Dec 2026 on the rig, build 183, <code>gen/rig/measurements/2026-12-10-walk-findings.txt</code> F-02, F-03: after the server ended the phone\u2019s session, the app never showed Sign in again; it kept the cached Home, sent the old music-server token on every call, and the server counted those as wrong guesses until it refused every device behind the same address (429); the menu said Connected and showed a wrong server name. On 11 Dec, signing the phone\u2019s device out from another device did not end it either: the phone quietly made itself a new session (F-24, <code>design-captures/S-72/sync-now-after-server-sign-out.png</code>). (read) the sign-in controls exist. Since then fixed on <code>main</code> (read, not walked): #251 makes the menu and the server card say Sign in again when the login is refused (F-03); #252 makes a phone the server signed out keep its key and say so instead of signing itself in again (F-24), and allows one device sign-in at a time.",
    "Each of the three states (a wrong password, offline, another server) is reached once on the release candidate and shows one calm sentence, keeps what was typed and offers only the buttons of its drawing; a session the server ended shows Sign in again, keeps the library and offers Use a different account; no screen of the first version offers a code from another device.",
    "Walk + tests.", "inventory S-03, S-04; <code>docs/32</code>."))
b.append(C("REQ-ONB-04", "A rejected sign-in explains the reason", "SHOULD",
    "A refused sign-in shall say whether the password is wrong, the account is gone, or the server is another server, in one calm sentence each.",
    "EXISTS", "(read) <code>login_problem.dart</code>.",
    "The three causes show three sentences.", "Existing tests.", "inventory S-03; REQ-NFR-17."))
b.append(C("REQ-ONB-05", "Pick a server", "SHOULD",
    "A person who is a member of two servers shall be able to pick which one this phone shows, with a server that is away greyed and explained.",
    "MISSING", "(read) the screen does not exist (inventory: new).",
    "Two accounts on two servers: the picker lists both; the away one says so; picking switches Home at once, from the local database.",
    "Test + walk.", "inventory S-07; <code>docs/31</code> O-3.",
    ruling="Later: not in the first version (the advisor, 22 Dec 2026). The card stays as it is."))
b.append(C("REQ-ONB-06", "The connection strip: one calm sentence per outage", "MUST",
    "Every outage (offline, the server away, another server answers, Jam reconnecting) shall be said once, in one calm sentence, with a cross to dismiss it, gone by itself after 5 s, and no Try again. Its place is fixed by the kind of page: above the mini player on tab pages, across the top on full-screen pages, the same words everywhere, and none on Settings pages. This is how REQ-NFR-17's \"the same place on every screen\" is read (the advisor's ruling of 22 Dec 2026): the same place for the same kind of page, not one place for all.",
    "PARTIAL", "(read) <code>connection_banner.dart</code> holds the four sentences, a cross and no Try again, and says each once for 5 seconds; it is in the two places the card now states: on tab pages a row above the mini player and the tab bar (<code>shell.dart</code>), on Now playing at the top (picture S-31); on pages outside the tabs, Settings among them, it is absent, as the card says for Settings, while other full-screen pages were not walked. The \"Jam reconnecting\" case is not in the strip: the Jam page has its own card. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: the offline sentence was seen at the top of Now playing and, on Home, in one slim row above the mini player, said once and gone after a few seconds; the server-away and other-server sentences were not tried (<code>design-captures/S-90/strip-no-internet.png</code>, <code>design-captures/S-17/offline-top.png</code>).",
    "For each of the four outages on the release candidate: its sentence appears once, in the place above for that page (a tab page, a full-screen page, a Settings page), with a cross and no Try again, and is gone within 5 s; one screenshot per outage and page kind.",
    "Walk + existing tests.", "inventory S-90; <code>docs/31</code> CN-1; D-45; REQ-NFR-17."))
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
    "PARTIAL", "(read) the shrink notice exists (<code>shrink_notice.dart</code>); no screen says the app is too old: the server sends <code>minAppVersion</code> (<code>routes/info.py</code>) and the app reads it into its model (<code>encore_models.dart</code>), and nothing else uses it; the only \"needs an update\" sentence in the app is the Import page's row for the song service. The old drawings of S-93 (<code>docs/design/directions</code>: a page with one button, \"Update Encore\") are the design.",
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
    "Later; demonstration.", "inventory S-08; D-18, ADR-R42.",
    ruling="Television is out (the advisor, 22 Dec 2026; D-18): the card stays as it is."))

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
    reuse="ADR-R40; the server's <code>/info</code>; the installer's helper on Windows and Mac (<code>docs/36</code>).",
    ruling="Waits for measurement M-19 (the advisor, 22 Dec 2026): the card stays as it is until the measurement says which way works where."))
b.append(P("REQ-ONB-15", "An invitation carries everything a friend needs, and the friend installs nothing", "MUST",
    "An invitation (link and QR) shall carry the server's key, every address the server has (home first, then away if set) and the one-time code, and joining shall store them all, so that the phone works at home and away with nothing typed; the friend shall never be asked to install Tailscale or any other program when the Host uses the away address Encore sets up; when the Host has no away address the invitation shall say so before it is sent (as built) and link to the away-from-home page of REQ-ACC-14, which shows the command, the address and a check.",
    "PARTIAL", "(read, <code>invite_dialog.dart</code>) the link made carries <b>one</b> address, the one the owner's phone is connected to; with no internet address the dialog says \"This link only works on your home Wi-Fi\" and tells the owner to run <code>encore funnel on</code> on the server computer: a command and no button, against D-61; after signing in, the phone learns the server's other addresses (the dialog's own comment; <code>learnedAddresses</code> in <code>session.dart</code>). Not walked with a friend away from home.",
    "TC-ONB-15: with the away address set, a link made at home opens on a phone on mobile data, joins, and works at home and away afterwards with nothing installed; with it unset the dialog links to the away-from-home page of REQ-ACC-14 and shows no command of its own; with the phone away from home, the link says in one sentence that the admin pages open only at home, and opens nothing.",
    "A walk with a second phone on mobile data, <code>TC-ONB-15</code>.",
    "The owner (D-82) asked: \"me inviting a friend would automatically give them ip address of server and tailscale stuff ?\" As built the answer is half: one address is carried, the rest is learned after sign-in, and the away address needs a command. Carrying every address and pointing the invitation at the away-from-home page are the advisor's; the home-versus-away rule is D-61's, and D-94(2) says the page never signs in for the Host.",
    reuse="The invitation dialog; <code>learnedAddresses</code>; ADR-R25 (the away address, <code>docs/35</code> add-on <code>away</code>).",
    ruling="Approved as changed. With no away address the invitation says so before it is sent and links to the Away from home page (REQ-ACC-14); it shows no command and never signs in anywhere."))

b.append(P("REQ-ONB-16", "Connect and Join say what is wrong in words a stranger knows", "SHOULD",
    "Every refusal on the Welcome page and on the Join page shall be one sentence with a mark and words, shall keep what the person typed, shall name no product the person has not been told about, shall say that another server answers when another server answers, and shall offer Try again only where trying again can help; an address that cannot be used shall be refused under its field before anything is sent; a Join whose account was made but whose first sign-in failed shall say so and offer the way on as a button.",
    "PARTIAL", "(read, <code>connect_screen.dart</code>, <code>join_screen.dart</code>, <code>server_setup_service.dart</code>) the refusals are sentences and what was typed stays; the sentence for an address that does not answer says to check the address, the server and the phone's network (#268 changed it; it named Tailscale before); the sentence for another server answering is made by the service and replaced by the page, so it is never shown (<code>_explain</code> matches every network failure first); the https refusal says \"is not a private address\"; the way on after a failed first sign-in is a text button. Not walked.",
    "TC-ONB-16: each sentence of the table is reached on the rig with an injected fault (a wrong password, a stopped server, a second server at the address, an address without https, a used invitation, a server that makes the account and then refuses the first sign-in); each shows its sentence, keeps the typed values and offers only the buttons drawn.",
    "Walk on the rig with injected faults, plus widget tests of the page's sentences.",
    "The words are the advisor's, from reading the code; the old drawings of S-02 and S-03 (<code>docs/design/directions</code>) already say &ldquo;Can't reach your server. Are you on the same Wi-Fi as your server?&rdquo; and &ldquo;Another server answers at this address, not yours. Your password was not sent to it.&rdquo;, which the app does not. REQ-NFR-17 is the rule for words; D-61 is why a stranger is not told a product's name.",
    reuse="The two pages and the setup service as they are; only the page's <code>_explain</code> and the sentences change."))

b.append(asbuilt.kept_card("ONB", 12, "first-run and connection screens"))
b.append(holes.ONB)
b.append(h2("5. State table"))
b.append(states([
    ("Welcome: searching / found one / found several / found none / scanning / pairing code / typed address", "existing drawings of S-01", "REQ-ONB-01", "linked"),
    ("Join: every state of the inventory", "existing drawings of S-02", "REQ-ONB-02", "JO-1 to JO-3, ON-3"),
    ("Sign in / sign in again: every state", "existing drawings of S-03, S-04", "REQ-ONB-03, 04", "S-04: SI-1, SI-2; S-03: ON-1, ON-2 and the sentences above; sign in with a code from another device is not in the app (TV-1 to TV-3)"),
    ("Pick a server: one / two / a server away", "existing drawings of S-07", "REQ-ONB-05", "PK-1, PK-2 (PROPOSAL)"),
    ("Connection strip: every outage", "existing drawings of S-90", "REQ-ONB-06", "ST-1, ST-2 and the sentence table"),
    ("Nothing to show: four causes", "one sentence and the one button that fits, per cause", "REQ-ONB-10", "O-1 to O-4"),
    ("Connect: working / an address that cannot be used", "ON-1, ON-2 (no old drawing)", "REQ-ONB-16", "drawn"),
    ("Join: the account is made and the first sign-in failed", "ON-3 (the old drawings show success only)", "REQ-ONB-02, 16", "drawn"),
    ("Sign in on a TV: code shown / waiting / expired / signed in", "existing drawings of S-08 (the TV and the phone)", "REQ-ONB-11", "TV-1 to TV-3 (PROPOSAL)"),
    ("Update needed: the app too old / the server too old", "existing drawings of S-93", "REQ-ONB-09", "UP-1, UP-2 (PROPOSAL)"),
]))
b.append(h2("6. Test cases owed"))
b.append(tests([
    ("TC-ONB-01 to 09, 11", "REQ-ONB-01 to 09, 11", "Existing tests plus a fresh-install walk of every state in the inventory on profiles A and B; each drawing SI-1 to TV-3 reproduced from a fake state, its sentence compared with the drawing"),
    ("TC-ONB-10", "REQ-ONB-10", "Four injected causes on a copy of the owner's data"),
    ("TC-ONB-16", "REQ-ONB-16", "Each sentence of the Connect and Join table reached with an injected fault on the rig"),
    ("TC-ONB-13 to 15", "REQ-ONB-13 to 15", "Walks on the rig in each way of running the server and with a second phone on mobile data; measurement M-19"),
]))
b.append(asbuilt.appendix("ONB", "".join(b), "REQ-ONB-12"))
page("req-onb.html", "First run, connecting and messages (REQ-ONB)", "First run and connecting",
     "First run, connecting, signing in and every outage message",
     "Welcome, joining an invitation, signing in, the connection strip, failed edits, permissions and updates. Carried from the inventory and <code>docs/15</code>, <code>31</code>, <code>32</code>, with one new rule from the owner's report: the app never shows a blank screen without saying why.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-01</code> to <code>S-04</code>, <code>S-07</code>, <code>S-08</code>, <code>S-90</code> to <code>S-93</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("onb written")
