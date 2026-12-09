from carry import *

b = []
b.append(decided([
    "<strong>This is design for other clients, not building for them</strong> (D-79). The owner asked that a server feature work on Android and also be thought through for a browser, iOS and Android TV, and that a voice request such as \"Alexa, play x\" be considered. Nothing in this area is built or scheduled except the Android voice request, which the app may already half do (REQ-CLT-05). It amends D-18 (phone and PC only) at the design level only: parking a platform is not the same as forgetting it when the contract is designed.",
    "<strong>The rule that makes all of it cheap is one rule:</strong> a client talks only to its own Encore server, through one contract (ADR-R38, REQ-CLT-01). If that holds, a browser, a television or an iPhone is a new front end. If a feature is built with a step only an Android app can take, every later client pays for it. The cards below list the Android-only steps found so far and say what removes each.",
    "<strong>iOS needs things the owner cannot provide</strong> (a Mac and an Apple developer account; nobody on the project is known to have either, and D-59 says the owner is not a coder), so it is written as a design and a list of prerequisites, never as a task. A television client is parked by D-18; its quality bar is written from Google's own list so that nothing built now makes it impossible.",
    "<strong>Three decisions are owed and none blocks anything</strong>: how a closed app is woken (A-4, on the SRV page), whether to officially support other music players through an OpenSubsonic-compatible door (A-5), and whether voice assistants beyond Android's are wanted at all (A-6).",
]))
b.append(h2("1. The Android-only steps found in a read of the code", "android-only"))
b.append(p("A reading, not an audit. Each row is a place where something that should be the same for every client names Android."))
b.append('<div class="tablewrap">' + table(["Where", "What it assumes", "What removes it", "Requirement"], [
    ("<code>join_page.py</code>, <code>jam_page.py</code>", "The page a friend opens from an invitation link offers \"Open in Encore\" with the Android package name; the Jam link does the same", "A page that chooses what to offer by the visitor's system (open the app, open a browser player, show how to get the app)", "REQ-CLT-01"),
    ("<code>config.py</code> (where a friend gets the app)", "The address given to a friend names \"the Android app\"; D-40 (there is no store) is open", "A per-platform list of where to get a client; Android's file today, the browser player later", "REQ-CLT-01"),
    ("<code>notifications.py</code> and the background job", "Notices are listed to be fetched by the Android app's periodic job; there is no registration of a device for a wake-up", "A device registration with a provider chosen per client (Firebase or the project's relay, UnifiedPush, Web Push, Apple's service); decision A-4", "REQ-SRV-12, REQ-CLT-08"),
    ("The Jam's clock and the nearby speaker's", "Each client has to do its own clock correction and its own radio", "The correction rule written once (REQ-JAM-15) so every client implements the same thing; the radio stays Android's", "REQ-JAM-15, REQ-GRP-15"),
]) + "</div>")

b.append(h2("2. Requirements", "requirements"))
b.append(P("REQ-CLT-01", "One contract for every client, and no step only Android can take", "MUST",
    "Every feature the server offers shall be reachable through the server's one API (<code>docs/17</code>) by a client that is not the Android app; a media element shall need no header (signed addresses); where a step today names Android (section 1), a card shall say what removes it; a feature built from now on shall list, in its card, what a browser, an iOS app and a television client need from the server.",
    "PARTIAL", "(read) ADR-R38 states the rule and lists the outside calls the phone still made on 23 Oct 2026; the signed stream address is built; the four Android-only steps of section 1 were found. <strong>Seen on 9 Dec 2026 (build 183, an emulator on a clean test server with the catalogue and YouTube switched off on the server):</strong> the search of the app still returned real-world songs and artists while the server logged no catalogue request, so the phone asks an outside service for search itself (docs/17 says nothing in the app calls the catalogue routes yet). The phone traffic was not captured, so the destination is not known.",
    "A script written from <code>docs/17</code> alone (no app code) signs in, lists the library, searches, plays a song through its signed address, edits a playlist, joins a Jam and presses play; section 1 is empty or every row has a card.",
    "Conformance script (tooling) + inspection of the route table, <code>TC-CLT-01</code>.",
    "The owner's fifth message asks for the server to be thought through for a browser, iOS and Android TV as well as Android (D-79). The rule is ADR-R38's; making it a checkable script and listing the Android-only steps are the advisor's.",
    reuse="ADR-R38; the signed addresses of <code>docs/17</code> section 1."))
b.append(P("REQ-CLT-02", "A browser client: the design", "COULD",
    "A browser client shall be a front end on the same contract: the screens whose class is X in the inventory, with no offline downloads (a browser streams), notifications by Web Push, and the Host's pages unchanged.",
    "MISSING", "(read) <code>docs/design/00-screen-inventory.md</code> draws class X for most screens; REQ-HST-10 parks the web player; no browser client exists. The Host's pages are web pages today.",
    "The class X drawings exist for every screen a browser shows (they do: see the atlas); a browser build is a later plan, not part of this baseline's schedule.",
    "Inspection of the drawings, <code>TC-CLT-02</code>.",
    "Written because the owner asked that a server feature also be thought through for a browser (D-79); that it is COULD and design-only is the advisor's.",
    reuse="The class X drawings in <code>docs/design/directions</code>."))
b.append(P("REQ-CLT-03", "An Android TV client: the design", "COULD",
    "A television client shall reach every control with a D-pad and show which one has focus, need no touchscreen, pause and resume on the centre press, rewind and fast-forward on left and right, keep the screen from going ambient while it plays, and sign in by a code shown on the screen and entered on a phone.",
    "MISSING", "(read) nothing exists; D-18 parks it. The sign-in by code needs a server route (REQ-ONB, REQ-ACC).",
    "A drawing of Home, Now playing and sign-in for a 10-foot screen with the focus drawn; the code route listed in <code>docs/17</code> as planned.",
    "Inspection of the drawings and the route list, <code>TC-CLT-03</code>.",
    "The owner asked for Android TV to be thought through (D-79). The list is Google's own quality list for TV apps (<a href=\"08-research.html#R-17\">R-17</a>), read from a search summary; which items apply to a music app is the advisor's reading."))
b.append(P("REQ-CLT-04", "An iOS client: the design and its prerequisites", "COULD",
    "An iOS client shall use the same contract; it needs a Mac and an Apple developer account, the local-network permission for discovery, background audio and the lock-screen controls, a share extension for links, a wake-up through Apple's push service (REQ-SRV-12, A-4), and the Siri media intent for a spoken request.",
    "MISSING", "(read) nothing exists; nobody on the project is known to have a Mac or an Apple account (D-59: the owner is not a coder).",
    "The prerequisites are listed; no task is created.",
    "Inspection, <code>TC-CLT-04</code>.",
    "The owner asked for iOS to be thought through (D-79). That it is written as a list of prerequisites and never a task is the advisor's, because nobody is known to hold the prerequisites.",
    reuse="The Siri media intent and its limits are in <a href=\"08-research.html#R-15\">R-15</a>."))
b.append(P("REQ-CLT-05", "\"Play x on Encore\" by voice on Android", "SHOULD",
    "A spoken request to the phone's assistant to play a song, album, artist or playlist by name shall start it in Encore, through Encore's own search on the server; a request with no name (\"play music on Encore\") shall resume what was playing; a name Encore cannot find shall be said in one sentence.",
    "UNKNOWN", "(read) <code>encore_audio_handler.dart</code> implements <code>playFromSearch</code>; whether Google Assistant reaches it, and what it does with the spoken words, was not tried.",
    "On a real phone with the assistant: \"play &lt;a song in the library&gt; on Encore\" plays it; \"play music on Encore\" resumes; a name that does not exist gets the sentence; the same on the emulator with the Android command that sends the same request.",
    "Demonstration on a real phone + a test of the handler with a search query, <code>TC-CLT-05</code>.",
    "The owner asked that voice requests be considered (D-79). Android documents this as the standard way for a media app (<a href=\"08-research.html#R-14\">R-14</a>); the three behaviours are that page's, the sentence is the advisor's.",
    reuse="<code>playFromSearch</code> already exists in the handler."))
b.append(P("REQ-CLT-06", "Alexa and Siri: only if wanted", "COULD",
    "Alexa shall be supported only after a decision (A-6): it needs a public HTTPS address that checks the request signature, account linking by OAuth with a certificate from an approved authority, and certification with test credentials; Siri needs the iOS app first (REQ-CLT-04).",
    "MISSING", "(read) nothing exists.",
    "No work is done before the decision; the costs are on this page.",
    "Inspection, <code>TC-CLT-06</code>.",
    "The owner floated \"alexa play x song or idk\" (D-79). The costs are Amazon's and Apple's own rules (<a href=\"08-research.html#R-16\">R-16</a>, <a href=\"08-research.html#R-15\">R-15</a>), read from search summaries; making it a decision is the advisor's."))
b.append(P("REQ-CLT-07", "Other music players can play the library (OpenSubsonic)", "COULD",
    "If decision A-5 is yes, a person shall be able to use an existing OpenSubsonic player against their Encore server for the library and playback, knowing that friends, Jams, likes sync and downloads of Encore do not exist there; the Host shall be able to switch it off.",
    "UNKNOWN", "(read) the gateway passes the music server's <code>/rest/</code> to the internet (<code>docs/04</code> section 9, <code>gateway.py</code>); whether an Encore device token or a music-server login is accepted there, and which OpenSubsonic extensions the music server offers, was not read.",
    "With the option on, a third-party player connects with a login, lists the library and plays a song; with it off the request is refused with a sentence.",
    "Walk with one open-source player on a test server, <code>TC-CLT-07</code>.",
    "OpenSubsonic is a documented, extensible contract that existing players speak (<a href=\"08-research.html#R-11\">R-11</a>); whether to support it officially is the advisor's question to the owner (A-5)."))
b.append(P("REQ-CLT-08", "A closed app or page is woken in the way its platform allows", "SHOULD",
    "A wake-up shall use the provider of the client: Firebase or the project's relay or UnifiedPush on Android, Web Push for a browser, Apple's service for iOS, nothing for a television; the content is never in the wake (REQ-SRV-12).",
    "MISSING", "(read) nothing exists.",
    "A device registers with a provider; the server wakes it with no content; the client fetches. Per provider, the same test as REQ-SRV-12.",
    "Test per provider, <code>TC-CLT-08</code>.",
    "Follows from REQ-SRV-12 and the owner's wish that an invitation reach a closed app (REQ-JAM-22); the provider list is the standard set of each platform."))

b.append(h2("3. Decisions owed", "decisions"))
b.append(table(["#", "Decision", "Options read so far", "Decides"], [
    ["A-5", "Support other music players through an OpenSubsonic-compatible door? (REQ-CLT-07)",
     "(a) <strong>No, leave it unmentioned</strong>: nothing to maintain; the gateway may let some players through by accident. (b) <strong>Yes, as a documented extra</strong> with a Host switch: many existing players for iOS, TV and desktop work at once for the library and for playback, with no friends, Jams or sync; the cost is a second contract to keep compatible and to secure (REQ-NFR-32). <strong>Advisor's pick (yours to overrule):</strong> (b), written as COULD, after the first Android release; first find out what the gateway lets through today.",
     "The owner"],
    ["A-6", "Voice assistants beyond Android's (REQ-CLT-06)",
     "(a) <strong>No</strong>. (b) <strong>Alexa</strong>: a public HTTPS address, request-signature checks, account linking and certification for each language: weeks of work and a service to keep running. (c) <strong>Siri</strong>: only with an iOS app. <strong>Advisor's pick (yours to overrule):</strong> (a) until there is an iOS app or a request from friends; Android's voice request (REQ-CLT-05) is the cheap one and is wanted first.",
     "The owner"],
]))
b.append(h2("4. Test cases owed", "tests"))
b.append(tests([
    ("TC-CLT-01", "REQ-CLT-01", "A conformance script written from docs/17 (tooling, allowed under the freeze) + inspection of the route table"),
    ("TC-CLT-02 to 04", "REQ-CLT-02 to 04", "Inspection of the drawings and of the prerequisites list"),
    ("TC-CLT-05", "REQ-CLT-05", "Demonstration on a real phone with the assistant + a handler test with a search query"),
    ("TC-CLT-06, 07", "REQ-CLT-06, 07", "Inspection; a walk with one open-source player"),
    ("TC-CLT-08", "REQ-CLT-08", "Per provider, after decision A-4"),
]))
page("req-clt.html", "Other clients and voice (REQ-CLT)", "Other clients and voice",
     "Other clients and voice: a browser, iOS, Android TV, voice assistants, other players",
     "How the server's one contract serves clients that are not the Android app, and what a spoken request needs. Design for them, not building for them.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> This area has no screens of its own; the classes of screen for a browser and a television are the inventory's drawings. \"Today\" means the code was read, not walked.",
     "".join(b))
print("clt written")
