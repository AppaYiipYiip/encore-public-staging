"""Page generator for the requirements baseline (kept outside the repository on purpose: the pages are the source, not this).

Strings are raw HTML fragments written by the author; avoid a bare & or <.
"""
import os
import re

import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
_REQ = _os.path.dirname(_HERE)            # docs/requirements
_DOCS = _os.path.dirname(_REQ)            # docs
OUT = _REQ
PRIO = {"MUST": "m-must", "SHOULD": "m-should", "COULD": "m-could"}
SRC = {"OWNER": "p-owner", "REFERENCE": "p-ref", "CARRIED": "p-carried", "PROPOSAL": "p-prop"}
TODAY = {"EXISTS": "s-exists", "PARTIAL": "s-partial", "MISSING": "s-missing", "WRONG": "s-wrong", "UNKNOWN": "s-unknown"}


def pill(cls, txt):
    return f'<span class="pill {cls}">{txt}</span>'


def today_pill(t):
    return pill(TODAY[t], t)


_DATE = re.compile(r"\d{1,2}(?:-\d{1,2})? (?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec) 20\d\d")


def today_label(text):
    """The label of a card's state line: a real date from its own text, never the word "Today" (which goes stale)."""
    m = _DATE.search(text or "")
    if not m:
        return "As recorded (no date given)"
    if (text or "").lstrip().startswith("(read "):
        return f"As read on {m.group(0)}"
    return f"As recorded on {m.group(0)}"


# ---------- approvals
# The advisor's rulings of 22 Dec 2026 on the area pages (R3; local/trail/advisor-rulings-2026-12-22.md).
# The advisor approves in the owner's place: the owner, 22 Dec 2026, "you dont need my yes. you need the advisor's yes .
# he s the project owner not me". The same rulings are recorded in index.html section 6, and check.py fails when a card's
# pill and that table disagree. Pages edited by hand carry their pills directly; this is for the generated ones.
APPROVED_EXCEPT = {
    "PLR": {"REQ-PLR-04", "REQ-PLR-07", "REQ-PLR-12", "REQ-PLR-16", "REQ-PLR-17", "REQ-PLR-18",
            "REQ-PLR-19", "REQ-PLR-20", "REQ-PLR-21"},
    "SRC": {"REQ-SRC-06", "REQ-SRC-09", "REQ-SRC-11", "REQ-SRC-12"},
    "SRV": {"REQ-SRV-05", "REQ-SRV-09", "REQ-SRV-10", "REQ-SRV-11", "REQ-SRV-12", "REQ-SRV-16"},
    "ONB": {"REQ-ONB-03", "REQ-ONB-05", "REQ-ONB-06", "REQ-ONB-11", "REQ-ONB-14"},
    "ACC": {"REQ-ACC-05", "REQ-ACC-07", "REQ-ACC-12", "REQ-ACC-14"},
    "DLD": {"REQ-DLD-05", "REQ-DLD-07", "REQ-DLD-09", "REQ-DLD-10", "REQ-DLD-11", "REQ-DLD-13", "REQ-DLD-16",
            "REQ-DLD-17", "REQ-DLD-18", "REQ-DLD-19"},
    "BRW": {"REQ-BRW-03", "REQ-BRW-06", "REQ-BRW-09", "REQ-BRW-11"},
    "IMP": {"REQ-IMP-05", "REQ-IMP-08", "REQ-IMP-09", "REQ-IMP-10"},
    "SET": {"REQ-SET-03", "REQ-SET-04", "REQ-SET-06", "REQ-SET-07", "REQ-SET-09", "REQ-SET-11"},
    "VIS": {"REQ-VIS-01", "REQ-VIS-02", "REQ-VIS-09", "REQ-VIS-10", "REQ-VIS-12"},
    "HST": {"REQ-HST-05", "REQ-HST-10", "REQ-HST-12", "REQ-HST-13"},
    "INS": {"REQ-INS-04", "REQ-INS-05", "REQ-INS-06", "REQ-INS-07", "REQ-INS-08", "REQ-INS-09",
            "REQ-INS-10", "REQ-INS-11", "REQ-INS-17", "REQ-INS-19", "REQ-INS-20", "REQ-INS-21"},
}
APPROVED_ONLY = {  # pages ruled NOT YET: only these are approved
    "SOC": {"REQ-SOC-14", "REQ-SOC-17"},
    "REC": {"REQ-REC-01"},
    "GRP": set(),
    "CLT": {"REQ-CLT-01"},
}


def is_approved(rid):
    """Whether the advisor's rulings of 22 Dec 2026 approve this requirement."""
    area = rid.split("-")[1]
    if area in APPROVED_ONLY:
        return rid in APPROVED_ONLY[area]
    if area in APPROVED_EXCEPT:
        return rid not in APPROVED_EXCEPT[area]
    return False


def status_pill(rid):
    return pill("p-approved", "APPROVED") if is_approved(rid) else pill("p-draft", "DRAFT")


def req(rid, title, prio, src, stmt, today, accept, verify, why=None, source=None, reuse=None, ruling=None):
    """today = (STATE, 'text'). ruling = the advisor's ruling when the card is not approved and is only marked (Later, TV out, Friends)."""
    area = rid.split("-")[1]
    num = rid.split("-")[2]
    parts = [f'<div class="req" id="{rid}"><header><span class="id">{rid}</span><span class="title">{title}</span>'
             f'{pill(PRIO[prio], prio)}{pill(SRC[src], src)}{status_pill(rid)}</header>',
             f'<div class="stmt">{stmt}</div>', "<dl>"]
    if ruling:
        parts.append(f"<dt>Ruling of 22 Dec 2026</dt><dd><p>{ruling}</p></dd>")
    if source:
        parts.append(f"<dt>Source</dt><dd><p>{source}</p></dd>")
    if why:
        parts.append(f"<dt>Why</dt><dd><p>{why}</p></dd>")
    if reuse:
        parts.append(f"<dt>Reuse check</dt><dd><p>{reuse}</p></dd>")
    parts.append(f"<dt>{today_label(today[1])}</dt><dd><p>{today_pill(today[0])} {today[1]}</p></dd>")
    parts.append(f"<dt>Acceptance</dt><dd><p>{accept}</p></dd>")
    tc = f"TC-{area}-{num}"
    if tc not in verify:
        verify = f"{verify}, <code>{tc}</code>"
    parts.append(f"<dt>Verification</dt><dd><p>{verify}</p></dd>")
    parts.append("</dl></div>")
    return "\n".join(parts) + "\n"


ZONES = {"Z1": "top bar, left", "Z2": "top bar, title", "Z3": "top bar, right", "Z4": "the page", "Z5": "end of a row", "Z6": "action row under a cover",
         "Z7": "mini player", "Z8": "tab bar", "Z9": "player transport", "Z10": "bottom sheet", "Z11": "dialog or snackbar"}
CLASSES = {"I": "Instant", "L": "On the phone", "S": "Asks the server", "J": "Long job"}


def K(control, zone, does, takes, leads, reqs, today):
    """A control row with the two columns REQ-NFR-18 and 19 ask for: zone Z1..Z11 and class I, L, S or J (check.py enforces them)."""
    assert zone in ZONES and takes[0] in CLASSES, (control, zone, takes)
    return {"control": control, "zone": zone, "does": does, "takes": takes, "leads": leads, "reqs": reqs, "today": today}


def _controls_zoned(rows):
    out = ['<div class="tablewrap"><table class="controls">']
    out.append("<tr><th>Control</th><th>Where</th><th>What it does</th><th>Takes</th><th>Leads to / changes</th><th>Requirement</th><th>Status</th></tr>")
    for r in rows:
        takes = r["takes"]
        cls = takes[0]
        extra = takes[1:].strip()
        out.append(f'<tr><td><strong>{r["control"]}</strong></td><td><span class="zn">{r["zone"]}</span> {ZONES[r["zone"]]}</td><td>{r["does"]}</td>'
                   f'<td><span class="zn">{cls}</span> {CLASSES[cls]}{" · " + extra if extra else ""}</td><td>{r["leads"]}</td><td>{r["reqs"]}</td><td>{today_pill(r["today"])}</td></tr>')
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def controls(rows, caption=None):
    """rows: (control, what it does, where it leads / what changes, requirement ids, today STATE, kept?), or K(...) rows with Where and Takes."""
    if rows and isinstance(rows[0], dict):
        return _controls_zoned(rows)
    out = ['<div class="tablewrap"><table class="controls">']
    out.append("<tr><th>Control</th><th>What it does</th><th>Leads to / changes</th><th>Requirement</th><th>Status</th></tr>")
    for r in rows:
        control, does, leads, reqs, today = r[:5]
        out.append(f"<tr><td><strong>{control}</strong></td><td>{does}</td><td>{leads}</td><td>{reqs}</td><td>{today_pill(today)}</td></tr>")
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def states(rows):
    out = ['<div class="tablewrap"><table><tr><th>State</th><th>What the person sees</th><th>Requirement</th><th>Drawn</th></tr>']
    for st, shown, rq, drawn in rows:
        out.append(f"<tr><td>{st}</td><td>{shown}</td><td>{rq}</td><td>{drawn}</td></tr>")
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def tests(rows):
    out = ["<table><tr><th>Test</th><th>Proves</th><th>How</th></tr>"]
    for tc, proves, how in rows:
        out.append(f"<tr><td>{tc}</td><td>{proves}</td><td>{how}</td></tr>")
    out.append("</table>")
    return "\n".join(out) + "\n"


def decided(items, intro=None):
    words = intro or ("<strong>Decided for you by the advisor. Nothing here needs an answer now: say at your review if you disagree.</strong> "
                      "These stay tagged PROPOSAL until you have said yes.")
    out = [f'<div class="callout warn"><p>{words}</p>']
    out.append("<ol>")
    for t in items:
        out.append(f"<li>{t}</li>")
    out.append("</ol></div>")
    return "\n".join(out) + "\n"


# ---------- drawings
def phone(*parts):
    return '<div class="phone"><div class="status"><span>9:41</span><span>▮▮▮</span></div>' + "".join(parts) + "</div>"


def top(title, left="‹", right="⋮"):
    return f'<div class="ph-top"><span class="ico">{left}</span><span class="t">{title}</span><span class="ico">{right}</span></div>'


def head(t):
    return f'<div class="ph-head">{t}</div>'


def sub(t, left=False):
    st = ' style="text-align:left;padding:0 12px"' if left else ""
    return f'<div class="ph-sub"{st}>{t}</div>'


def card(inner, extra=""):
    return f'<div class="ph-card"{(" style=" + chr(34) + extra + chr(34)) if extra else ""}>{inner}</div>'


def btn(t, alt=False, pin=None):
    return f'<div class="ph-btn{" alt" if alt else ""}">{pin or ""}{t}</div>'


def row(a, b="", cls="", m="⋮", pinhtml=""):
    return (f'<div class="ph-row {cls}">{pinhtml}<div class="ph-cover"></div><div class="tx"><div class="a">{a}</div>'
            f'<div class="b">{b}</div></div><span class="m">{m}</span></div>')


def chips(items, on=0):
    return '<div class="ph-chips">' + "".join(f'<span class="ph-chip{" on" if i == on else ""}">{c}</span>' for i, c in enumerate(items)) + "</div>"


def find(t):
    return f'<div class="ph-find">⌕ {t}</div>'


def banner(t):
    return f'<div class="ph-banner">{t}</div>'


def nav(active=0):
    names = ["Home", "Search", "Library"]
    return '<div class="ph-nav">' + "".join((f"<b>{n}</b>" if i == active else f"<span>{n}</span>") for i, n in enumerate(names)) + "</div>"


def mini(t, s):
    return f'<div class="ph-mini"><div class="cover"></div><div style="flex:1"><div style="font-weight:700;font-size:11.5px">{t}</div><div style="font-size:10px;color:var(--e-on-muted)">{s}</div></div><span>⏸</span></div>'


def sheet(title, opts, extra=""):
    o = "".join(f'<div class="opt {c}">{t}</div>' for t, c in opts)
    return f'<div class="ph-sheet"><div class="grab"></div>{title}{o}{extra}</div>'


def pin(n, pos="right:-2px;top:-8px"):
    return f'<b class="pin" style="{pos}">{n}</b>'


def circle_avatar(txt, size=40, bg="#3b6b57"):
    return f'<div style="width:{size}px;height:{size}px;border-radius:50%;background:{bg};display:grid;place-items:center;font-weight:800;font-size:{size//2.4:.0f}px;flex:none">{txt}</div>'


def browser(url, side, active, *main):
    """a desktop wireframe: side = list of menu names, active = the one that is on, main = html parts (use .rowx, .note, .abtn)."""
    sd = "".join(f'<div class="on">{n}</div>' if n == active else f"<div>{n}</div>" for n in side)
    return (f'<div class="browser"><div class="bar"><i></i><i></i><i></i><span class="url">{url}</span></div>'
            f'<div class="side">{sd}</div><div class="main">' + "".join(main) + '</div><div style="clear:both"></div></div>')


def figure(phone_html, caption, pins):
    li = "".join(f"<li><b>{n}</b>{t}</li>" for n, t in pins)
    cls = "fig wide" if phone_html.startswith('<div class="browser"') else "fig"
    _m = re.search(r"Drawing ([A-Z]+-[0-9]+)", caption)
    fid = f' id="dr-{_m.group(1)}"' if _m else ""
    _r = re.search(r"Drawing ([A-Z]+-[A-Z]?[0-9]+)", caption)
    if _r and _r.group(1) in D87_REJECTED:
        caption = D87_STAMP + caption
    return f'<figure class="{cls}"{fid}>\n{phone_html}\n<figcaption>{caption}</figcaption>\n<ol class="pinlist">{li}</ol>\n</figure>\n'


# D-87 (owner, 10 Dec 2026): a drawing must be a 1:1 copy of the app. The sketches below were made before that rule;
# the target look of every screen is the design set (design-index.html). The five drawings the owner showed are stamped.
D87_NOTE = ('<p class="small d87note" style="border-left:3px solid #e0a030;padding:4px 8px;margin:6px 0">'
            '<strong>Sketches, not the app’s look (D-87).</strong> These drawings show what a requirement asks; they were made before the owner’s rule that a drawing is a 1:1 copy of the app. '
            'The look of every screen is being redrawn from captures of the real app in the design set; where the two differ, the design set is the target.</p>\n')
D87_REJECTED = {"REC-1", "REC-2", "REC-3", "INS-D1", "P-1"}
D87_STAMP = ('<span style="display:inline-block;background:#b3261e;color:#fff;font-weight:700;font-size:11px;padding:1px 6px;border-radius:4px;margin-right:6px">'
             'Rejected by the owner (D-87), being redrawn</span>')


def frames(figs):
    return D87_NOTE + '<div class="frames">\n' + "\n".join(figs) + "</div>\n"


# ---------- page
_CLIENT_PAGE = {"req-playlist.html": "LST", "req-jam.html": "JAM", "req-plr.html": "PLR", "req-src.html": "SRC", "req-onb.html": "ONB", "req-acc.html": "ACC",
                "req-soc.html": "SOC", "req-dld.html": "DLD", "req-grp.html": "GRP", "req-brw.html": "BRW", "req-imp.html": "IMP", "req-hst.html": "HST",
                "req-set.html": "SET", "req-srv.html": "SRV", "req-clt.html": "CLT", "req-rec.html": "REC", "req-ins.html": "INS", "req-vis.html": "VIS"}


def page(fname, title, crumb, h1, lead, banner_text, body):
    code = _CLIENT_PAGE.get(fname)
    if code:
        from clients import clients_html
        mark = "</ol></div>" + chr(10)          # the end of the first Decided box
        i = body.find(mark)
        if i >= 0:
            i += len(mark)
            body = body[:i] + clients_html(code) + body[i:]
    head_ = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Encore requirements: {title}</title>
<link rel="stylesheet" href="req.css">
</head>
<body>
<div class="layout"><main>
<p class="small"><a href="index.html">Baseline</a> › Written areas › {crumb}</p>
<h1>{h1}</h1>
<p class="lead">{lead}</p>
<div class="banner">{banner_text}</div>
'''
    tail = '</main></div>\n<script src="req.js"></script>\n</body>\n</html>\n'
    with open(os.path.join(OUT, fname), "w", encoding="utf-8", newline="\n") as f:
        f.write(head_ + body + tail)


def h2(t, id_=None):
    return f'<h2{(" id=" + chr(34) + id_ + chr(34)) if id_ else ""}>{t}</h2>\n'


def h3(t):
    return f"<h3>{t}</h3>\n"


def p(t):
    return f"<p>{t}</p>\n"


def callout(t, kind=""):
    return f'<div class="callout {kind}"><p>{t}</p></div>\n'


def ul(items):
    return "<ul>" + "".join(f"<li>{i}</li>" for i in items) + "</ul>\n"


def table(headers, rows):
    out = ["<table><tr>" + "".join(f"<th>{h}</th>" for h in headers) + "</tr>"]
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    out.append("</table>")
    return "\n".join(out) + "\n"


# ---------- screens table: every screen of an area, its states (the inventory's words) and where it is already drawn
import collections as _c
import re as _re

_DIR = _os.path.join(_DOCS, "design", "directions")
_INV = _os.path.join(_DOCS, "design", "00-screen-inventory.md")
_DRAWN = None


def _drawn():
    global _DRAWN
    if _DRAWN is None:
        d = _c.defaultdict(lambda: _c.defaultdict(list))
        for f in ["screens-first-run-and-settings.html", "screens-library-and-browse.html", "screens-player-together-and-more.html",
                  "screens-server-and-browser.html", "a-cover-led.html"]:
            s = open(_DIR + "/" + f, encoding="utf-8").read()
            for m in _re.finditer(r'<figure class="fwrap" data-screen="([^"]+)" data-state="([^"]+)" data-cls="([A-Z]+)"[^>]*>\s*<figcaption class="flabel">((?:S|W)-\d+)', s):
                d[m.group(4)][f].append(f"{m.group(2)} ({m.group(3)})")
        _DRAWN = d
    return _DRAWN


def _plain(t):
    t = _re.sub(r"\*\*|`", "", t)
    return t.replace("<", "&lt;").replace(">", "&gt;")


_REDRAW_MARK = _re.compile(r"\[redraw proposed:[^\]]*\]")


def cell_is_built(cell):
    """Whether an inventory Today cell means the screen exists.

    A '[redraw proposed: ...]' marker is about the redraw, not the screen: its words are removed first, so
    'not built yet' inside it does not make a built screen look unbuilt.
    """
    t = _REDRAW_MARK.sub("", cell or "").strip().lower()
    return not (t.startswith("new") or "not built" in t[:60])


def screens_table(ids, notes=None):
    """notes: {sid: html} what this page changes on the screen (drawing / card), shown in the last column."""
    notes = notes or {}
    inv = open(_INV, encoding="utf-8").read()
    rows = {}
    for line in inv.split("\n"):
        m = _re.match(r"^\| ((?:S|W)-\d+) \| (.*)$", line)
        if m:
            cells = [c.strip() for c in m.group(2).split(" | ")]
            rows[m.group(1)] = cells
    out = ['<div class="tablewrap"><table><tr><th>Screen</th><th>States the inventory lists</th><th>Already drawn (design files)</th><th>This page changes</th></tr>']
    for sid in ids:
        cells = rows[sid]
        name = _plain(cells[0])
        states = cells[2] if len(cells) > 2 else ""
        states = _plain(states)
        if len(states) > 520:
            states = states[:520].rsplit(" ", 1)[0] + " … (the rest is in the inventory)"
        dr = _drawn().get(sid)
        if dr:
            parts = []
            for f, lst in dr.items():
                short = f.replace("screens-", "").replace(".html", "")
                parts.append(f'<a href="../design/directions/{f}">{short}</a>: {len(lst)} frames')
            drawn = "<br>".join(parts)
        else:
            drawn = '<span class="pill s-missing">no drawing</span>'
        out.append(f'<tr><td class="id">{sid}</td><td><strong>{name[:140]}</strong><br><span class="small">{states}</span></td><td>{drawn}</td><td>{notes.get(sid, "nothing: kept as drawn")}</td></tr>')
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def short(*parts, h=250):
    """A phone cut off after h px: for a state that is one banner, card or sheet, so that it is drawn without repeating a whole screen."""
    return f'<div class="phone" style="height:{h}px"><div class="status"><span>9:41</span><span>▮▮▮</span></div>' + "".join(parts) + "</div>"


def stateframe(phone_html, title, words, reqs):
    return figure(phone_html, f"<b>{title}</b> {words} <em>{reqs}</em>", [])


# ---------- the status of a screen that is built but drawn again (D-89, D-90)
_REDRAW_STYLE = ("border-left:4px solid #e0a030;background:rgba(224,160,48,.12);"
                 "font-size:12.5px;padding:8px;margin:6px 0")


def redraw_status(built_today, why, decision_id):
    """The line above a redrawn drawing: what is built today, where the redraw is, and that it is not built yet (D-89, D-90)."""
    return ('<p class="small" style="' + _REDRAW_STYLE + '">'
            f'<strong>BUILT TODAY</strong>: {built_today} '
            f'<strong>REDRAWN HERE</strong>: {why} '
            '<strong>THE REDRAWN VERSION IS NOT BUILT YET.</strong> '
            f'(decision {decision_id})</p>\n')


def proposal_status(text):
    """The same line for drawings of a page that does not exist at all (the Host's Settings and Logs)."""
    return ('<p class="small" style="' + _REDRAW_STYLE + '">'
            f'<strong>NOT BUILT AT ALL</strong>: {text}</p>\n')
