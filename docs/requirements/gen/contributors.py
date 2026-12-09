"""contributors.html: for a person who wants to help and has none of the context (D-79 clause 5, the owner's sixth message).

Plain words first. It links to the real documents and never restates the rules of CONTRIBUTING.md.
"""
from gen import *

b = []
b.append(decided([
    "<strong>This page exists because the owner asked for it</strong> (D-79, sixth message): once the requirements are written, someone who has none of the project's history should be able to read them, understand the final vision, and help. If you are that person, you are in the right place.",
    "<strong>You need no special knowledge to start reading.</strong> Section 1 is the product in plain words; section 2 says which page to open for what; section 3 teaches you to read a requirement; the rest is for when you want to change something.",
]))

b.append(h2("1. What Encore is, in plain words", "what"))
b.append(p("Encore is a <strong>free music server</strong> that someone installs on a spare computer at home, plus an <strong>Android app</strong>. It plays almost any song within about two seconds, keeps the music you love on your own disk so it never disappears, and lets family and friends use it too, with no subscription. The person who installs and looks after the server is called <strong>the Host</strong>; the people who just listen are <strong>listeners</strong> (the Host is one too). The product description is <code>docs/03-product.md</code>."))
b.append(p("Things Encore does that people compare with Spotify: search and play, playlists and likes, downloads for offline, a <strong>Jam</strong> (several people listening to one queue, in time), friends and profiles, bringing in a Spotify or YouTube playlist, a nearby speaker (several phones playing one song as one speaker). Things that are Encore's own: your music is yours, the server runs on your computer, and nobody can switch it off."))
b.append(p("<strong>Where the project is right now.</strong> The owner stopped writing code on 9 Dec 2026 (decision D-77) and asked for the whole product to be written down first, screen by screen, so that what is built next matches what was agreed. This folder is that writing. Nothing in it is approved yet: every page is a <em>draft</em> waiting for the owner's review."))

b.append(h2("2. Which page to open for what", "where"))
b.append('<div class="tablewrap">' + table(["You want to", "Open", "What you find"], [
    ("See every screen of the app and every page of the server", "<a href=\"atlas.html\">atlas.html</a>", "One row per screen: a picture of it today when we have one, the old drawing of it, the new drawing of what it should be, and the requirements it belongs to. Start here."),
    ("See every button and what it does", "<a href=\"controls-asbuilt.html\">controls-asbuilt.html</a>", "Every control the code has today, so nothing is forgotten."),
    ("Read what one part of the product should do", "the area pages in the left menu (15 of them)", "Numbered requirements, drawings of every state, what exists today, how each is tested."),
    ("Check that nothing falls between two pages", "<a href=\"traceability.html\">traceability.html</a>", "Every requirement against its tests and its screens."),
    ("Know how fast and how good it must be", "<a href=\"02-nfr.html\">02-nfr.html</a>", "Speed, reliability, devices, security: with measurements still owed."),
    ("See what Spotify, Apple Music, Jellyfin, Plex and others do", "<a href=\"08-research.html\">08-research.html</a>", "Each claim with the address it was read at and the date, and what could not be read."),
    ("See how the server and the clients fit together", "<a href=\"09-architecture.html\">09-architecture.html</a>", "Diagrams, the data, the technical design of each area, and what a browser, an iPhone, a television or a voice assistant would get."),
    ("See why a rule exists", "<code>docs/10-decisions-needed.md</code> (D-nn) and <code>docs/11-decision-log.md</code> (ADR-Rnn)", "Decisions with the owner's own words where there are any."),
]) + "</div>")

b.append(h2("3. How to read a requirement", "read"))
b.append(p("Every requirement is a small card with the same parts, so you can skim many quickly. Open any area page to see them; <a href=\"req-jam.html#REQ-JAM-18\">REQ-JAM-18</a> (inviting a friend to a Jam) is a good one."))
b.append('<div class="tablewrap">' + table(["Part", "What it tells you"], [
    ("<code>REQ-JAM-18</code>", "The number. Areas have a three-letter code (JAM, PLR, SOC...). It never changes, so anyone can refer to it in a conversation or a pull request."),
    ("MUST / SHOULD / COULD", "How much it matters: without a MUST the product is not acceptable; a SHOULD is expected; a COULD is nice and can wait."),
    ("OWNER / REFERENCE / CARRIED / PROPOSAL", "Where it comes from. <strong>OWNER</strong>: the owner's own words are quoted. <strong>REFERENCE</strong>: what a product we compare with publishes, with its address and the date read. <strong>CARRIED</strong>: an earlier decision or drawing of the project. <strong>PROPOSAL</strong>: the advisor's idea; the owner has not said yes. A PROPOSAL is a question, not a rule."),
    ("Today", "What Encore does now: EXISTS, PARTIAL, MISSING, WRONG or UNKNOWN. <strong>\"read\" means somebody read the code; it does not mean somebody tried it on a phone.</strong> UNKNOWN is honest, not a gap in the work."),
    ("Acceptance", "The test in words: what a person would do and what they must see for this to count as done."),
    ("Verification", "How it is checked: a Test (a program), a Demonstration (a person tries it), an Inspection (a person reads), or an Analysis. It names a test case, <code>TC-AREA-nn</code>, that is written before the feature is built."),
    ("DRAFT, APPROVED, IMPLEMENTED, VERIFIED", "The life of a requirement. Today everything is DRAFT. Only the owner moves it to APPROVED. IMPLEMENTED and VERIFIED come after it is built and then checked by somebody who is not the builder."),
]) + "</div>")
b.append(h3("Words you will meet"))
b.append(ul([
    "<b>The Host</b>: the person who runs the server. <b>Listener</b>: everyone else. <b>Jam</b>: a shared listening session. <b>Ref</b> (song ref): the server's own identity for a song, so that the same song from two sources is one song.",
    "<b>Built, not walked</b>: the code exists and tests pass, but nobody has used it on a phone like a person would. The project never calls something finished before it is walked.",
    "<b>Golden</b>: a picture a test draws of a screen, kept in the repository and compared on every run, so an unwanted change in how a screen looks fails a test.",
    "<b>Gate</b> (G1 to G6): the owner's approval that lets the project move to the next phase (planning, analysis, design, implementation, testing, release, maintenance). The phases are on <a href=\"index.html\">the baseline's first page</a>.",
]))

b.append(h2("4. Where the code is for each area", "code"))
b.append(p("Folder names, read from the repository on 9 Dec 2026. The app is Flutter (Dart) under <code>app/lib/</code>; the server is Python under <code>server/encore_server/encore_server/</code>. The first column is the area page's code."))
b.append('<div class="tablewrap">' + table(["Area", "In the app", "In the server", "Tests"], [
    ("LST lists, PLY playlists", "<code>features/library</code>, <code>features/detail</code>", "<code>library.py</code>, <code>routes/playlists.py</code>", "<code>app/test</code>, <code>server/encore_server/tests</code>"),
    ("JAM", "<code>features/jam</code>", "<code>jam.py</code>, <code>jam_live.py</code>, <code>jam_store.py</code>, <code>jam_page.py</code>, <code>live.py</code>", "same"),
    ("PLR player", "<code>features/player</code>, <code>playback</code>", "<code>playback.py</code>, <code>media.py</code>", "same; goldens in <code>app/test/features/goldens</code>"),
    ("SRC search", "<code>features/search</code>, <code>features/catalogue</code>", "<code>catalogue.py</code>, <code>deezer.py</code>, <code>refs.py</code>", "same"),
    ("ONB first run, ACC accounts", "<code>features/onboarding</code>, <code>features/auth</code>", "<code>accounts.py</code>, <code>auth.py</code>, <code>routes/session.py</code>, <code>join_page.py</code>", "same"),
    ("SOC friends and profiles", "<code>features/people</code>, <code>features/profiles</code>, <code>features/news</code>", "<code>notifications.py</code>; the friends routes do not exist yet", "same"),
    ("DLD downloads", "<code>features/downloads</code>", "<code>keeper/</code>, <code>routes/keep.py</code>", "same"),
    ("GRP nearby speaker", "nothing yet", "nothing yet", "none"),
    ("BRW home and browse", "<code>features/home</code>, <code>features/library</code>, <code>features/year</code>", "<code>library.py</code>, <code>catalogue.py</code>", "same"),
    ("IMP import and requests", "<code>features/import</code>, <code>features/requests</code>", "<code>imports/</code>, <code>routes/imports.py</code>", "same"),
    ("HST the Host's pages", "(web pages, not the app)", "<code>routes/admin_site.py</code>, <code>routes/setup.py</code>, <code>web/</code>, <code>host_settings.py</code>, <code>health.py</code>, <code>backup.py</code>", "same"),
    ("SET settings", "<code>features/settings</code>", "<code>host_settings.py</code>", "same"),
    ("VIS visual quality", "<code>features/*</code> (every screen), <code>common/</code>", "<code>web/</code> (the admin and setup pages)", "same"),
    ("REC suggestions and shuffle", "<code>features/home</code>, <code>playback/queue_model.dart</code>, <code>features/settings</code>", "<code>addons/recommendations.py</code>, <code>catalogue.py</code>; the routes <code>recs/*</code> do not exist yet", "same"),
    ("INS installing", "(not in the app)", "<code>deploy/install.sh</code>, <code>deploy/encore</code>, <code>deploy/compose.yaml</code>, <code>routes/setup.py</code>, <code>owner_setup.py</code>", "same"),
    ("SRV, CLT", "<code>data</code>, <code>core</code>", "<code>api.py</code>, <code>db.py</code>, <code>routes/</code>, <code>migrations/</code>", "same"),
]) + "</div>")
b.append(p("The map is a first guide. An area's requirement cards say exactly which files they read (look for <code>(read)</code> in the Today line). If a name here is wrong, the folder wins."))

b.append(h2("5. How to help, now and later", "help"))
b.append(h3("Now, while the freeze lasts"))
b.append(p("The owner's rule (D-77) is: no new feature and no change of how anything behaves until the area's requirements are approved. What is allowed, and useful:"))
b.append(ul([
    "<b>Read a page and say what is wrong.</b> A requirement that is unclear, that contradicts another, that wants something nobody would use, or that misses something you expected from Spotify or Jellyfin. Say it in a pull request comment or an issue, naming the requirement number.",
    "<b>Fix a Today mark.</b> Most say \"read\". If you run the app and a mark is wrong, tell us which number and what you saw.",
    "<b>Take a measurement</b> from the list at the bottom of <a href=\"02-nfr.html\">02-nfr.html</a> (M-1 to M-11). Numbers replace opinions.",
    "<b>Add a picture</b> to the atlas: a real screenshot of a screen, taken on an emulator against a <em>test</em> server with made-up accounts and freely licensed music, never anybody's real library or account.",
    "<b>Write or improve a test</b> for what is already built, or a tool (a conformance script, a measurement), because tooling is allowed.",
]))
b.append(h3("Later, when an area is APPROVED"))
b.append(ol := "<ol><li>Pick a requirement whose status is APPROVED. Ask first on the pull request list if somebody has it.</li>"
         "<li>Read its card, its drawings and the state tables it names, and the diagram in <a href=\"09-architecture.html\">09-architecture.html</a> that touches it.</li>"
         "<li>Write its test case first (the card names it); watch it fail.</li>"
         "<li>Build the smallest change that passes. If the card or a drawing is wrong, change the page in the same pull request and say so, instead of building something else.</li>"
         "<li>Run the checks, then open a draft pull request that says what you proved and what you did <b>not</b> check. The rules and the commands are in <a href=\"../../CONTRIBUTING.md\">CONTRIBUTING.md</a> and <a href=\"../guides/getting-started-for-developers.md\">the setup guide</a>.</li></ol>\n")
b.append(h3("The rules that do not move"))
b.append(ul([
    "Never commit a password, key, token, cookie, personal data or an APK. The repository is public; use your GitHub no-reply address.",
    "Never touch anybody's real server or account. Tests run against test servers you made.",
    "Never weaken or skip a test to make it pass.",
    "A security problem is not a pull request: read <code>SECURITY.md</code>.",
]))
b.append(h3("If you use an AI coding agent"))
b.append(p("Point it at <a href=\"../../AGENTS.md\">AGENTS.md</a> and at the area page, and have a person read every line of what it produced before the pull request is opened. A change nobody read is not reviewed."))

b.append(h2("6. If something here confuses you", "confused"))
b.append(p("That is a fault in the page, not in you. Say which page and which sentence and we will fix the page. The point of this baseline is that a person with no history can read it and know what to build."))
page("contributors.html", "contributors", "For contributors", "For anyone who wants to help",
     "Start here if you have none of the project's history: what Encore is, which page shows what, how to read a requirement, where the code is, how to help.",
     "<strong>DRAFT 0.1 · 9 Dec 2026.</strong> Written for people who are new. The folder names in section 4 were read from the repository and not every one was opened.",
     "".join(b))
print("contributors written")
