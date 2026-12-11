"""The 'Clients' row of every area (D-79): what the server's contract gives a browser, an iOS app, an Android TV app and a voice assistant.

One source for the row on each area page and the matrix on 09-architecture.html. This is DESIGN FOR those clients, not building for them.
State words: ready = the server's contract already carries it and nothing in it is Android-only; work = server or contract work is needed first;
own = the client has to do it itself (a client-side rule, no server part); no = does not apply on that client, said so.
Every cell is a reading of docs/04, 17, 31 to 34 and the code listing, not a walked fact.
"""
CLIENT_COLS = ["Browser", "iOS", "Android TV", "Voice assistant"]

CLIENTS = {
    "LST": [("ready", "The lists come from the API; a browser lists them the same way. Scrolling is the client's own job."),
            ("ready", "Same API. Needs its own scrolling profile (the Android numbers say nothing about iOS)."),
            ("own", "Same data; every row needs a focus state and D-pad paging, not a swipe."),
            ("ready", "\"Play my playlist X\": the name is looked up through search, not through the list screen.")],
    "JAM": [("ready", "The live channel is a WebSocket, which a browser speaks. The clock correction is client logic every client must repeat (REQ-JAM-15)."),
            ("own", "Same channel; the invitation link today names the Android package (join_page.py, jam_page.py), so each platform needs its own \"Open in Encore\"."),
            ("own", "Can listen and press; typing a code is replaced by a code shown on the screen and entered on a phone."),
            ("no", "A voice assistant does not run a Jam; it can start the Jam's playback on a device (REQ-CLT-05).")],
    "PLR": [("ready", "The browser's Media Session covers lock-screen style controls; the stream address is signed so a media element needs no header (ADR-R38)."),
            ("own", "Needs its own lock-screen and Siri integration; the queue and position are the server's (playback.py)."),
            ("own", "Centre pause, left and right rewind and fast-forward (R-17); playback must stop the screen going ambient."),
            ("ready", "The handler already implements play-from-search (REQ-CLT-05); whether the assistant reaches it is not known.")],
    "SRC": [("ready", "Search is on the server (ADR-R38 table: the last phone-side catalogue calls are being moved)."),
            ("ready", "Same."),
            ("own", "On-screen keyboard is slow on a TV: voice or a phone as the keyboard."),
            ("ready", "The spoken words are the query.")],
    "ONB": [("ready", "A browser is opened at the server's own address; no discovery is needed."),
            ("own", "Needs the local-network permission for discovery; a link or QR works without it."),
            ("work", "Sign-in by a code shown on the TV and entered on a phone needs a server route; the phone's S-03 mentions \"a code from another device\" but no control for it was found."),
            ("no", "Not applicable; the device is already signed in.")],
    "ACC": [("ready", "Device tokens are per device; a browser is a device like any other (revocable)."),
            ("ready", "Same tokens."),
            ("work", "A TV has no keyboard: see sign-in by code under ONB."),
            ("work", "A voice assistant acts as the signed-in person on that device only; account linking would be new (REQ-CLT-06).")],
    "SOC": [("ready", "Profiles, friends and visibility are server routes (REQ-SRV-05, 09, 10); a browser shows them."),
            ("ready", "Same routes; a push for an invitation needs the delivery decision A-4."),
            ("own", "Read-only profiles are enough on a TV."),
            ("no", "Not applicable.")],
    "DLD": [("no", "A browser keeps no offline downloads (P6-02); it streams."),
            ("own", "Files and covers are kept by the client; the rules (what is kept, never a file between servers) are the server's."),
            ("no", "No offline downloads; a TV is online."),
            ("no", "Not applicable.")],
    "GRP": [("no", "Not possible: a browser cannot discover nearby phones or open the radio links."),
            ("own", "A different radio stack from Android's (no Nearby Connections); phones of the two systems can only meet over the second transport, a local network or hotspot (REQ-GRP-15)."),
            ("no", "A TV could be an output later; not designed."),
            ("no", "Not applicable.")],
    "BRW": [("ready", "Home, genres and the library are the API's."),
            ("ready", "Same."),
            ("own", "Needs shelves with focus movement."),
            ("ready", "\"Play something I like\" is a library query.")],
    "IMP": [("ready", "A browser can upload a file or paste a link; the server reads and matches (ADR-R38)."),
            ("own", "Receiving a link from the system share sheet is a client feature (a share extension)."),
            ("no", "Not applicable."),
            ("no", "Not applicable.")],
    "HST": [("ready", "The Host's pages are web pages: the browser is their client."),
            ("no", "The Host does not administer from an iPhone's app; the web pages work in its browser."),
            ("no", "Not applicable."),
            ("no", "Not applicable.")],
    "SET": [("own", "Settings are stored on the client; a browser has its own set."),
            ("own", "Its own set; the notification channels are Android's and iOS has its own rules."),
            ("own", "A short set (account, output, language)."),
            ("no", "Not applicable.")],
    "SRV": [("ready", "The contract of docs/17; the signed address makes media elements work without headers."),
            ("work", "Push needs a provider (decision A-4); the join and Jam pages name the Android package today."),
            ("work", "Sign-in by code (see ONB)."),
            ("work", "Account linking and a public address if Alexa is wanted (REQ-CLT-06).")],
    "REC": [("ready", "Suggestions, radio and the mixes are made on the server and sent as lists, so a browser draws them like any list; a shuffle of a list the browser holds is its own rule (REQ-REC-11)."),
            ("ready", "Same lists. The shuffle rule is written once and every client repeats it."),
            ("own", "Rows of mixes need focus and D-pad paging; \"Not for me\" needs a button reachable without a touchscreen."),
            ("work", "\"Play a radio from this song\" works only through server-side search (REQ-REC-01, REQ-CLT-05).")],
    "VIS": [("own", "A browser client draws the same cover colours and cards from the same rules; the rules are written once (REQ-VIS-03)."),
            ("own", "Same rules, its own drawing code."),
            ("own", "Needs larger type and focus rings; the colour rule is shared."),
            ("no", "Not applicable.")],
    "INS": [("own", "The installer's pages are already web pages (W-01); a Windows or Mac installer program is a different thing and is written here as a design."),
            ("no", "Not applicable: an installer runs on the server's computer."),
            ("no", "Not applicable."),
            ("no", "Not applicable: nobody installs a server by voice.")],
    "CLT": [("work", "The design is in this area; nothing is built."),
            ("work", "Needs a Mac, an Apple account and push through a relay; not planned."),
            ("work", "Parked by D-18; the design is here."),
            ("work", "Android first (REQ-CLT-05), the others as COULD.")],
}


def clients_html(code, heading=True):
    rows = CLIENTS.get(code)
    if not rows:
        return ""
    cells = "".join(f'<td><span class="pill c-{s}">{s}</span> {t}</td>' for s, t in rows)
    head = "".join(f"<th>{c}</th>" for c in CLIENT_COLS)
    h = ('<h3 id="clients">Other clients (D-79: design for them, not build for them)</h3>' if heading else "")
    return (h + '<div class="tablewrap"><table><tr>' + head + "</tr><tr>" + cells + "</tr></table></div>\n"
            '<p class="small"><b>ready</b>: the server\'s contract already carries it. <b>work</b>: contract or server work first. <b>own</b>: the client does it itself. <b>no</b>: does not apply there. '
            'A reading of the documents and the code listing, not walked. The whole matrix: <a href="09-architecture.html#clients">09-architecture</a>.</p>\n')
