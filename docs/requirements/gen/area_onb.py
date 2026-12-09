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
b.append(h2("4. Requirements"))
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
]))
b.append(asbuilt.appendix("ONB", "".join(b), "REQ-ONB-12"))
page("req-onb.html", "First run, connecting and messages (REQ-ONB)", "First run and connecting",
     "First run, connecting, signing in and every outage message",
     "Welcome, joining an invitation, signing in, the connection strip, failed edits, permissions and updates. Carried from the inventory and <code>docs/15</code>, <code>31</code>, <code>32</code>, with one new rule from the owner's report: the app never shows a blank screen without saying why.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> Screens: <code>S-01</code> to <code>S-04</code>, <code>S-07</code>, <code>S-08</code>, <code>S-90</code> to <code>S-93</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("onb written")
