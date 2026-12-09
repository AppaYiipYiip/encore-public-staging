"""09-architecture.html: the technical design on one page (D-79 clause 3).

It is an overview with diagrams, NOT a second copy of docs/04, 17, 18 and 31-34: where those say it, this page links to them.
Everything here is a reading of those documents and of the code listing (module and table names), not something walked.
Diagrams are inline SVG drawn by the helpers below; every diagram has a plain-words version under it.
"""
from gen import *
from clients import CLIENTS, CLIENT_COLS
import html as _html


def esc(t):
    return _html.escape(t, quote=False)


# ---------------------------------------------------------------- SVG helpers
def svg_open(w, h, title, ident):
    return (f'<svg class="dg" viewBox="0 0 {w} {h}" role="img" aria-labelledby="{ident}-t" xmlns="http://www.w3.org/2000/svg">'
            f'<title id="{ident}-t">{esc(title)}</title>'
            f'<defs><marker id="{ident}-a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
            f'<path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs>')


def text(x, y, t, cls="", anchor="middle"):
    lines = t.split("|")
    out = []
    for i, l in enumerate(lines):
        out.append(f'<text x="{x}" y="{y + i * 14}" text-anchor="{anchor}" class="{cls}">{esc(l)}</text>')
    return "".join(out)


def box(x, y, w, h, label, sub="", cls="b"):
    lines = label.split("|")
    sl = sub.split("|") if sub else []
    total = len(lines) * 14 + len(sl) * 13
    y0 = y + (h - total) / 2 + 11
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" class="{cls}"/>']
    for i, l in enumerate(lines):
        out.append(f'<text x="{x + w / 2}" y="{y0 + i * 14}" text-anchor="middle" class="bt">{esc(l)}</text>')
    for i, l in enumerate(sl):
        out.append(f'<text x="{x + w / 2}" y="{y0 + len(lines) * 14 + i * 13}" text-anchor="middle" class="st">{esc(l)}</text>')
    return "".join(out)


def line(x1, y1, x2, y2, ident, dashed=False, arrow=True, both=False):
    c = "ln dash" if dashed else "ln"
    m = f' marker-end="url(#{ident}-a)"' if arrow else ""
    if both:
        m += f' marker-start="url(#{ident}-a)"'
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" class="{c}"{m}/>'


def seq(ident, title, parts, msgs, width=900):
    """A sequence diagram. parts = names; msgs = (from, to, text, dashed) or ("note", index, text)."""
    n = len(parts)
    margin = 90
    xs = [margin + i * (width - 2 * margin) / (n - 1) for i in range(n)]
    y = 58
    body = []
    rows = []
    for m in msgs:
        t = m[2].split("|")
        h = 14 * len(t) + 14
        rows.append((m, y, h))
        y += h + 4
    height = y + 16
    out = [svg_open(width, height, title, ident)]
    for i, name in enumerate(parts):
        out.append(f'<line x1="{xs[i]}" y1="44" x2="{xs[i]}" y2="{height - 8}" class="ll"/>')
        out.append(box(xs[i] - 70, 8, 140, 34, name, cls="b b-info"))
    for m, y0, h in rows:
        if m[0] == "note":
            wd = max(len(l) for l in m[2].split("|")) * 6.1 + 22
            x = min(max(xs[m[1]], wd / 2 + 6), width - wd / 2 - 6)
            out.append(f'<rect x="{x - wd / 2}" y="{y0}" width="{wd}" height="{h}" rx="4" class="note"/>')
            out.append(text(x, y0 + 14, m[2], "nt"))
        else:
            a, b = xs[m[0]], xs[m[1]]
            ty = y0 + 11
            out.append(text((a + b) / 2, ty, m[2], "mt"))
            ly = y0 + h - 4
            out.append(line(a, ly, b + (-6 if b > a else 6), ly, ident, dashed=m[3] if len(m) > 3 else False))
    out.append("</svg>")
    return "".join(out)


def fig(ident, caption, svg, plain):
    return (f'<figure class="dgfig" id="{ident}">{svg}<figcaption><b>{caption}</b></figcaption></figure>\n'
            f'<p class="small"><b>In words:</b> {plain}</p>\n')


# ---------------------------------------------------------------- the diagrams
def d_context():
    w, h, i = 920, 430, "x1"
    o = [svg_open(w, h, "Who and what Encore talks to", i)]
    # people
    o.append(box(20, 30, 190, 70, "A listener", "phone app today;|browser, iOS, TV later", "b b-info"))
    o.append(box(20, 150, 190, 70, "The Host", "installs and runs the server;|uses its web pages", "b b-info"))
    o.append(box(20, 270, 190, 70, "Another listener's|Encore server", "a friend's own server|(friends across servers: planned)", "b b-dash"))
    # the server
    o.append(f'<rect x="300" y="20" width="330" height="340" rx="10" class="zone"/>')
    o.append(text(465, 42, "The Host's computer", "zt"))
    o.append(box(325, 60, 280, 150, "Encore server", "one Python 3.12 program, one port|accounts, library, playback, live channel,|search, imports, keeper, admin pages|encore.db (SQLite)", "b b-acc"))
    o.append(box(325, 235, 280, 80, "Navidrome", "the music server: files, scan, streaming|(not published; reached only through|the Encore server's gateway)", "b"))
    o.append(line(465, 210, 465, 235, i, both=True))
    # outside
    o.append(box(720, 30, 180, 60, "YouTube / YouTube Music", "where songs not on disk|come from", "b b-warn"))
    o.append(box(720, 110, 180, 50, "Deezer", "song and album facts, pictures", "b b-warn"))
    o.append(box(720, 180, 180, 50, "LRCLIB, MusicBrainz", "lyrics, tags", "b b-warn"))
    o.append(box(720, 250, 180, 60, "Tailscale Funnel", "the way in from outside|(the computer's own Tailscale)", "b b-warn"))
    # arrows
    o.append(line(210, 65, 325, 100, i, both=True))
    o.append(line(210, 185, 325, 150, i, both=True))
    o.append(line(210, 305, 325, 170, i, dashed=True, both=True))
    o.append(line(605, 90, 720, 60, i))
    o.append(line(605, 120, 720, 135, i))
    o.append(line(605, 150, 720, 205, i))
    o.append(line(720, 280, 605, 190, i, both=True))
    o.append(text(460, 395, "Clients talk only to their own Encore server; the server talks to everything outside it (ADR-R38).", "mt"))
    o.append(text(460, 413, "Dashed = planned or design only. Solid = exists on main (docs/04, read, not walked).", "nt"))
    o.append("</svg>")
    return "".join(o)


def d_containers():
    w, h, i = 920, 360, "x2"
    o = [svg_open(w, h, "What runs on the Host's computer", i)]
    o.append(f'<rect x="20" y="20" width="880" height="300" rx="10" class="zone"/>')
    o.append(text(460, 42, "One computer (any spare PC; Docker is hidden from the Host)", "zt"))
    o.append(f'<rect x="40" y="60" width="480" height="240" rx="8" class="zone2"/>')
    o.append(text(280, 80, "Container: encore-server (published port 4533)", "zt"))
    o.append(box(60, 95, 140, 56, "Host pages", "setup wizard,|admin pages", "b b-acc"))
    o.append(box(215, 95, 150, 56, "API and live channel", "/encore/api/v1,|/encore/live", "b b-acc"))
    o.append(box(380, 95, 120, 56, "gateway", "/encore/* here;|/rest/ to Navidrome", "b b-acc"))
    o.append(box(60, 170, 140, 56, "library, playback", "playlists, likes,|queue, jams", "b"))
    o.append(box(215, 170, 150, 56, "catalogue, sources", "search, YouTube|resolve and proxy", "b"))
    o.append(box(380, 170, 120, 56, "keeper, imports", "background work", "b"))
    o.append(box(60, 242, 440, 44, "encore.db  (SQLite, one file, /data)", "", "b b-info"))
    o.append(box(570, 62, 150, 50, "Tailscale", "on the computer, not|a container: Funnel", "b b-warn"))
    o.append(box(570, 130, 150, 60, "Container: Navidrome", "not published;|its own database", "b"))
    o.append(box(570, 220, 150, 60, "/music (the Host's folder)", "kept songs in /music/Encore/|mounted into both containers", "b b-info"))
    o.append(box(750, 130, 130, 70, "Optional: Lidarr,|slskd, Soularr", "quality tier", "b b-dash"))
    o.append(line(570, 90, 500, 112, i, both=True))
    o.append(line(500, 135, 570, 155, i, both=True))
    o.append(line(645, 190, 645, 220, i, both=True))
    o.append(line(500, 205, 570, 240, i))
    o.append(text(460, 340, "From the same picture in docs/04 section 1. Funnel publishes only the Encore server's port; the server's gateway passes on the music server's /rest/ part.", "nt"))
    o.append("</svg>")
    return "".join(o)


def d_layers():
    w, h, i = 920, 470, "x3"
    o = [svg_open(w, h, "One contract between every client and the server", i)]
    o.append(text(460, 22, "Clients: only the first row exists today", "zt"))
    cl = [("Android app", "built", "b b-acc"), ("Browser player", "design", "b b-dash"), ("iOS app", "design", "b b-dash"),
          ("Android TV app", "design", "b b-dash"), ("Voice: assistant", "Android: half there", "b b-dash"), ("Other music players", "A-5", "b b-dash")]
    cw = 138
    for k, (n, s, c) in enumerate(cl):
        o.append(box(20 + k * (cw + 10), 36, cw, 50, n, s, c))
        o.append(line(20 + k * (cw + 10) + cw / 2, 86, 460, 140, i, dashed=(k != 0)))
    o.append(f'<rect x="120" y="140" width="680" height="110" rx="8" class="zone2"/>')
    o.append(text(460, 160, "THE CONTRACT (docs/17): the only thing a client may rely on", "zt"))
    o.append(box(135, 172, 200, 62, "REST under /encore/api/v1", "86 routes built; JSON;|device token on every call", "b b-acc"))
    o.append(box(350, 172, 200, 62, "Signed addresses", "/encore/stream, /encore/cover:|a media element needs no header", "b b-acc"))
    o.append(box(565, 172, 220, 62, "Live channel (WebSocket)", "/encore/live: events make it faster,|never needed to be correct", "b b-acc"))
    o.append(line(460, 250, 460, 282, i))
    o.append(f'<rect x="20" y="282" width="880" height="110" rx="8" class="zone"/>')
    o.append(text(460, 302, "Server modules (docs/04 section 2): one process", "zt"))
    mods = ["accounts", "library", "playback", "jam", "catalogue", "sources", "keeper", "imports", "people", "admin"]
    for k, m_ in enumerate(mods):
        o.append(box(32 + k * 86, 316, 78, 34, m_, "", "b"))
    o.append(box(32, 358, 400, 28, "encore.db (SQLite)", "", "b b-info"))
    o.append(box(448, 358, 440, 28, "Navidrome (files, streaming) through the gateway", "", "b b-info"))
    o.append(text(460, 420, "A feature is finished for a client only when it is a route or an event of the contract.", "mt"))
    o.append(text(460, 438, "A step that only the Android app can take is a defect in this picture (REQ-CLT-01, the list is in req-clt.html section 1).", "nt"))
    o.append("</svg>")
    return "".join(o)


def d_play():
    return seq("x4", "Playing a song that is not downloaded",
               ["Client", "Encore server", "YouTube", "Navidrome"],
               [(0, 1, "POST refs/prepare (the next 1 to 3 songs)", False),
                (1, 2, "find the upload and its address, ahead", False),
                (0, 1, "GET refs/{sr}/stream-url", False),
                (1, 0, "a signed address:|/encore/stream/{sr}?p&e&sig", True),
                (0, 1, "GET that address (Range, no header needed)", False),
                (1, 2, "GET the audio (address cached about 5 h, paced)", False),
                (2, 1, "audio bytes", True),
                (1, 0, "the same bytes, proxied", True),
                ("note", 3, "A kept song: the client asks|/rest/stream through the gateway;|Navidrome sends the file")])


def d_jam():
    return seq("x5", "A Jam: joining, the clock, a press",
               ["Phone A (host)", "Encore server", "Phone B"],
               [(0, 1, "POST jams (start)", False),
                (2, 1, "POST jams/join (code, today)", False),
                (1, 0, "jam.state {state, rev}", True),
                (1, 2, "jam.state {state, rev}", True),
                (2, 1, "jam.clock {t0} (socket)", False),
                (1, 2, "jam.clock {t0, serverMs}", True),
                ("note", 2, "B works out its offset to the|server's clock (NTP-style)"),
                (0, 1, "POST jams/{jm}/commands (play)", False),
                (1, 2, "jam.state {rev + 1}, to A and B", True),
                ("note", 1, "Both phones act at the server's moment,|corrected by their own offset (REQ-JAM-15)")])


def d_invite():
    return seq("x6", "A Jam invitation reaching a closed app (a proposal, not built)",
               ["Phone A (host)", "A's server", "B's server", "Wake provider", "Phone B (closed)"],
               [(0, 1, "invite friend B", False),
                (1, 2, "invitation, signed|(only if B is on another server)", False),
                ("note", 2, "Is A muted by B? (REQ-SOC-19)|If yes: store it, make no sound"),
                (2, 3, "wake: no names, no titles (A-4)", False),
                (3, 4, "wake-up", True),
                (4, 2, "GET notifications (its own server)", False),
                (2, 4, "the invitation, with who and what", True),
                ("note", 4, "Shows one notification:|Accept or Decline (REQ-JAM-23)"),
                (4, 2, "Accept: POST jams/join", False)], width=940)


def d_states():
    w, h, i = 920, 300, "x7"
    o = [svg_open(w, h, "State machines: a mute and a person in a Jam", i)]
    o.append(text(230, 20, "A mute (REQ-SOC-18, 19: a proposal)", "zt"))
    o.append(box(20, 70, 120, 50, "Not muted", "", "b b-acc"))
    o.append(box(320, 60, 150, 70, "Muted", "5 minutes, an hour|or for good", "b"))
    o.append(line(140, 84, 320, 84, i))
    o.append(text(230, 76, "Mute, then pick one of three", "nt"))
    o.append(line(320, 108, 140, 108, i, dashed=True))
    o.append(text(230, 128, "the time runs out, or Unmute", "nt"))
    o.append(text(230, 175, "Nothing else changes: the friendship stays,", "nt"))
    o.append(text(230, 190, "the friend is not told, what they share is still", "nt"))
    o.append(text(230, 205, "shown. Ending a friendship is Remove; hiding", "nt"))
    o.append(text(230, 220, "both ways is Block (REQ-SOC-19).", "nt"))
    o.append(text(690, 20, "A person's place in a Jam (docs/17 section 4)", "zt"))
    o.append(box(500, 60, 90, 40, "Invited", "", "b"))
    o.append(box(665, 60, 100, 40, "In the Jam", "", "b b-acc"))
    o.append(box(830, 60, 80, 40, "Not in it", "", "b"))
    o.append(line(590, 80, 665, 80, i))
    o.append(line(765, 80, 830, 80, i))
    o.append(text(627, 118, "Accept", "nt"))
    o.append(text(797, 118, "left, removed|or signed out", "nt"))
    o.append(text(700, 150, "Decline: the person is back to not in it, the host is told.", "nt"))
    o.append(text(700, 185, "The Jam itself ends for everyone when:", "bt"))
    o.append(text(700, 203, "the host left (host_left),", "nt"))
    o.append(text(700, 218, "six hours with nobody using it (idle).", "nt"))
    o.append(text(700, 242, "Each event tells the others why (jam.ended {id, why}).", "nt"))
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- the page
b = []
b.append(decided([
    "<strong>This page is the technical layout the owner asked for</strong> (D-79: \"not only we design the visual layout but also the technical layout, diagrams and such\"). It joins the pictures of the screens (the atlas) to how the server and the clients fit together, so that a person who builds a feature knows what it touches.",
    "<strong>It is an overview, not a second copy.</strong> The full text lives in <code>docs/04</code> (architecture), <code>docs/17</code> (the API), <code>docs/18</code> (data) and <code>docs/31</code> to <code>34</code> (the state tables). Where this page and those disagree, those win and this page is wrong: say so.",
    "<strong>Everything here is read from documents and from the module and table names, not walked.</strong> What is a proposal says so. The diagrams are drawn by <code>docs/requirements/gen/architecture.py</code>; edit that file, then run <code>gen/build.py</code>.",
]))
b.append(h2("1. The picture in four diagrams", "diagrams"))
b.append(h3("1.1 Context: who and what Encore talks to"))
b.append(fig("dg-context", "Diagram X-1 · Context", d_context(),
             "A listener's phone and the Host's browser talk to one Encore server on the Host's computer. That server talks to Navidrome (its music), to YouTube, Deezer, lyrics and tag services (everything outside), and, when a friend is on another server, to that server. Remote access is the computer's own Tailscale Funnel."))
b.append(h3("1.2 Containers: what runs on the Host's computer"))
b.append(fig("dg-containers", "Diagram X-2 · What runs where", d_containers(),
             "Two containers by default: the Encore server (one process, one published port, one SQLite file) and Navidrome (not published). The Host's music folder is mounted into both. Tailscale runs on the computer itself and publishes only the Encore server's port, which is where the gateway sits. Lidarr, slskd and Soularr are optional extras for a higher-quality tier."))
b.append(h3("1.3 Layers: the one contract"))
b.append(fig("dg-layers", "Diagram X-3 · One contract for every client", d_layers(),
             "Every client, built or not, reaches the server through the same three things: the REST routes, the signed addresses for pictures and audio, and the live channel. Below them are the server's modules and its stores. This is the rule that makes a browser, a television or an iPhone a new front end rather than a new server (ADR-R38, REQ-CLT-01)."))
b.append(h3("1.4 Sequences and states"))
b.append(fig("dg-play", "Diagram X-4 · Playing a song that is not downloaded", d_play(),
             "The client asks the server to get the next songs ready, then asks for a signed address, then plays it with a normal media element. The server fetches from YouTube (or, for a kept song, the client asks the gateway for the file from Navidrome). Source: docs/04 section 4 and docs/17."))
b.append(fig("dg-jam", "Diagram X-5 · A Jam", d_jam(),
             "The host starts a Jam, a friend joins, the server sends the whole Jam state to both after every change and answers each phone's clock question. A press is one request; its result reaches everyone as an event. Source: docs/17 section 4 and docs/13. REQ-JAM-15 decides how fast."))
b.append(fig("dg-invite", "Diagram X-6 · A Jam invitation reaching a closed app (proposal)", d_invite(),
             "The only new piece is the wake: a message with no content that makes a closed app ask its own server what is waiting. Whether it goes through a relay run by the project, UnifiedPush or the app's own connection is decision A-4 (REQ-SRV-12). A muted friend's invitation is stored and makes no sound."))
b.append(fig("dg-states", "Diagram X-7 · A mute, and a person in a Jam", d_states(),
             "A mute has three durations and ends by time or by Unmute. A person in a Jam is invited, in it, or not in it; the Jam ends for everyone when the host leaves or six hours pass unused."))

b.append(h2("2. The data, in one table", "data"))
b.append(p("The names below are the tables the server's migrations create (<code>server/encore_server/encore_server/migrations/</code>); a later migration may have changed one, so <code>docs/18</code> is the reference. The right-hand column is what the baseline adds. <strong>The names of new things are working labels</strong>, not decisions; the schema is written when the area is approved."))
b.append('<div class="tablewrap">' + table(["Domain", "Tables today", "What the baseline adds (proposal)"], [
    ("People and devices", "person, device, invite, reset_code, recovery_key, login_vouch, audit_log", "profile fields and visibility (REQ-SOC-06); a friendship with its state (REQ-SOC-01 to 05); a mute with an end time (REQ-SOC-18, 19); a device's wake registration, never a phone address (REQ-SRV-12)"),
    ("Songs", "song_ref, song_file, ref_gone, ref_merge, ref_recheck, file_log, artist_picture", "nothing"),
    ("Library", "library_item, playlist, playlist_entry, saved_album_ref, play_event, change_log", "a visibility per playlist (REQ-SOC-06); a playlist's picture (REQ-PLY-14, 15)"),
    ("Playback and Jam", "playback_state, jam, jam_member, jam_operation", "invitations to a Jam (REQ-JAM-18); a decline event"),
    ("Work and imports", "work_item, work_item_person, import, import_entry", "nothing"),
    ("Settings and plumbing", "setting, host_setting, notification, idempotency_key", "a Jam-invitation notification (the list has a <code>jam</code> kind and nothing creates one: REQ-JAM-22)"),
]) + "</div>")

b.append(h2("3. Technical design of each area", "areas"))
b.append(p("One row per area: what on the server it uses, what it stores, the sequence or state diagram that matters, and where the full text is. <strong>Server pieces named here are module and route names read from the listing and <code>docs/17</code>.</strong> \"New\" means the area's requirements need something that does not exist."))
rows = [
    ("LST · lists", "library.py, playlists.py; routes <code>playlists</code>, <code>likes</code>, <code>library/changes</code>", "playlist, playlist_entry, library_item, change_log", "Delta sync by cursor (docs/17); scroll speed is the client's", "docs/17 §3, 32"),
    ("JAM", "jam.py, jam_live.py, jam_store.py, live.py, jam_page.py; routes <code>jams</code>, <code>jams/*</code>; live events <code>jam.state</code>, <code>jam.ended</code>, <code>jam.clock</code>", "jam, jam_member, jam_operation", "X-5, X-6, X-7", "docs/13, 17 §4, 33"),
    ("PLR · player", "playback.py, media.py, keep.py (<code>refs/{sr}/stream-url</code>)", "playback_state, play_event", "X-4", "docs/04 §4, 17"),
    ("SRC · search", "catalogue.py, deezer.py, refs.py; routes <code>catalogue/*</code>, <code>refs/*</code>", "song_ref", "Search then resolve a ref, then X-4", "docs/04 §4, 17 §3"),
    ("ONB · first run", "info.py, people.py (<code>auth/join</code>), join_page.py", "invite, person, device", "Link or QR, then join; New: sign-in by a code from another device (TV)", "docs/04 §7, 23"),
    ("ACC · accounts", "session.py, auth.py, accounts.py", "person, device, login_vouch, recovery_key, reset_code", "Sign-in, device token, revoke", "docs/17 §3, 31"),
    ("SOC · friends", "New: friends and profile routes (planned in docs/17); federation for other servers (planned)", "New: friendship, visibility, mute", "X-6, X-7", "docs/13 §4 to 5, 17"),
    ("DLD · downloads", "keep.py, keeper/; routes <code>keep/*</code>", "song_file, work_item", "Keep a song, then the phone copies it", "docs/33"),
    ("GRP · nearby speaker", "Mostly the phones' radios; the server supplies the signed address and the shared clock (REQ-GRP-15)", "nothing", "Feasibility measurements first (REQ-GRP)", "req-grp.html"),
    ("BRW · home, browse", "library.py, catalogue.py (genres); recommendations are planned", "library_item, play_event", "Home is built from the library and the plays", "docs/32"),
    ("IMP · import", "imports/, imports.py", "import, import_entry, work_item", "Read a link or file, match, keep", "docs/17 §3, 04 §2"),
    ("HST · the Host", "admin pages, setup wizard, host_settings.py, health.py, backup.py", "host_setting, setting, audit_log", "Install and day-to-day on the Host's pages and the <code>encore</code> command", "docs/04 §7, 36"),
    ("SET · settings", "The client keeps its own; the Host's are the server's", "host_setting (Host); the client's own store", "Collects options the other areas create", "docs/32"),
    ("SRV · platform", "api.py, db.py, notifications.py (in people.py's group), live.py, ref_janitor.py", "all", "X-3; wake: X-6", "docs/04, 17, 18, 21, 22, 24"),
    ("CLT · other clients", "No server piece of its own: it is the rule that the contract is enough", "nothing", "X-3", "req-clt.html"),
]
b.append('<div class="tablewrap">' + table(["Area", "Server pieces (read)", "Data", "Diagram or sequence", "Full text"], rows) + "</div>")

b.append(h2("4. What each kind of client gets", "clients"))
b.append(p("The same row appears on every area page; here it is all together. <strong>Design for these clients, not building for them</strong> (D-79; D-18 stays in force for what is built). State words: <b>ready</b>, the contract already carries it; <b>work</b>, server or contract work first; <b>own</b>, the client does it itself; <b>no</b>, does not apply there."))
head = "".join(f"<th>{c}</th>" for c in CLIENT_COLS)
area_names = {"LST": "Lists", "JAM": "Jam", "PLR": "Player", "SRC": "Search", "ONB": "First run", "ACC": "Accounts", "SOC": "Friends", "DLD": "Downloads",
              "GRP": "Nearby speaker", "BRW": "Home and browse", "IMP": "Import", "HST": "The Host", "SET": "Settings", "SRV": "Server platform", "CLT": "Other clients"}
out = ['<div class="tablewrap"><table class="matrix"><tr><th>Area</th>' + head + "</tr>"]
for code, cells in CLIENTS.items():
    out.append(f"<tr><th>{area_names.get(code, code)} ({code})</th>" + "".join(f'<td><span class="pill c-{s}">{s}</span> {t}</td>' for s, t in cells) + "</tr>")
out.append("</table></div>")
b.append("".join(out))
b.append(p("The Android-only steps found in the code today, and what removes each, are in <a href=\"req-clt.html#android-only\">req-clt.html section 1</a>."))

b.append(h2("5. What is not decided here", "open"))
b.append(ul([
    "<b>How a closed app is woken</b> (A-4, on the SRV page). It changes diagram X-6 and nothing else.",
    "<b>Whether other music players are supported</b> through an OpenSubsonic-compatible door (A-5).",
    "<b>Whether voice assistants beyond Android's are wanted</b> (A-6).",
    "<b>Table and route names for the new things.</b> They are written when their area is approved, in <code>docs/17</code> and <code>docs/18</code>, not here.",
]))
page("09-architecture.html", "technical design", "Technical design", "Technical design: how it fits together",
     "The diagrams behind the screens: what runs where, the one contract every client uses, the sequences that matter, the data, and what each kind of client gets.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · nothing here is approved.</strong> An overview read from <code>docs/04</code>, <code>17</code>, <code>18</code> and the code listing, not walked. Where it disagrees with those documents, they win.",
     "".join(b))
print("architecture written")
