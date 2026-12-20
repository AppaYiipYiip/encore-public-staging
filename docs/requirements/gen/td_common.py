"""td_common: what every technical-design page (td-*.html) shares: the template of twelve sections, the citation helpers, two diagram helpers
(a sequence with failure frames, a state machine) and THE LINT.

A td page is written by gen/td_<area>.py through `write_td_page(...)`, which builds the page with `gen.page()` and then lints it; any hole is
printed and the script exits 1. td_index.py reads the pages back from disk (the JSON block each page carries), so its counts are computed, never typed.

Rules the helpers enforce (the lint fails otherwise):
  * a file is cited with cite(path, line, expect): the path must be in `git ls-files`, the line inside the file, and `expect` a piece of that line;
  * a name that does not exist yet is written with prop(name): it is shown as **proposed**, and a proposed PATH must NOT exist;
  * code that exists only on a branch is cited with branch(sha, path): `git cat-file -e sha:path` must succeed;
  * an older document is cited with doc(path, where): the path must be tracked;
  * a requirement is linked with rq(id): the id must exist on a requirement page;
  * a bare file name in <code> that did not go through a helper is a hole;
  * every one of the twelve sections is present, and a section that does not apply says "n/a because ..." with a reason;
  * every requirement of the area whose Today is not EXISTS (and every extra one the page takes on) has a design entry that links to an
    anchor of this page that exists.

Standard library only. Run a td script from gen/ (python td_plr.py); build.py is not changed (the lead registers the pages).
"""
from __future__ import annotations

import html
import importlib.util
import json
import os
import re
import subprocess
import sys

from gen import page, h2, h3, p, ul, table, callout  # noqa: F401  (re-exported for the td scripts)
from diagrams import svg_open, text, box, line, esc, fig  # noqa: F401

HERE = os.path.dirname(os.path.abspath(__file__))
REQ_DIR = os.path.dirname(HERE)
REPO = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=HERE, capture_output=True, text=True, check=True).stdout.strip()

DRAFT_BANNER = ("<strong>DRAFT · technical design · written by an agent on 10 Dec 2026 under D-86 · not reviewed by the owner · nothing here is approved "
                "(D-77: no code until an area is approved).</strong> The code is the truth about what is built: every <code>path:line</code> below was read "
                "on 10 Dec 2026 at the code commit the page names and is checked by the lint; a name marked <span class=\"td-tag\">proposed</span> does not exist yet.")

SECTIONS = [
    ("s1", "1. Requirements covered, and the files that serve them today"),
    ("s2", "2. Components and their responsibilities"),
    ("s3", "3. Data"),
    ("s4", "4. Interfaces"),
    ("s5", "5. Sequences, with the failure paths"),
    ("s6", "6. State machines"),
    ("s7", "7. Security and privacy"),
    ("s8", "8. Speed budget"),
    ("s9", "9. How a browser client uses the same operations"),
    ("s10", "10. Tests"),
    ("s11", "11. Rollout and undo"),
    ("s12", "12. Open risks, and what would prove each"),
]

# ---------------------------------------------------------------- git and the requirement index
_FILES = None
_LINES: dict[str, list[str]] = {}


def git_files() -> set[str]:
    global _FILES
    if _FILES is None:
        out = subprocess.run(["git", "ls-files"], cwd=REPO, capture_output=True, text=True, check=True, encoding="utf-8").stdout
        _FILES = set(out.split("\n")) - {""}
    return _FILES


def file_lines(path: str) -> list[str]:
    if path not in _LINES:
        with open(os.path.join(REPO, path), encoding="utf-8", errors="replace") as f:
            _LINES[path] = f.read().split("\n")
    return _LINES[path]


def code_commit() -> str:
    """The last commit that changed the code (server/ or app/): what 'read on 10 Dec 2026' read."""
    return subprocess.run(["git", "log", "-1", "--format=%h %cs", "--", "server", "app"], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def _load_check():
    spec = importlib.util.spec_from_file_location("req_check", os.path.join(REQ_DIR, "check.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_REQS = None


def requirements() -> dict[str, dict]:
    """Every requirement, read with check.py's own parsers (so this lint and check.py agree on what a requirement is): id -> {page, title, today}."""
    global _REQS
    if _REQS is None:
        chk = _load_check()
        found = {}
        for name in sorted(f for f in os.listdir(REQ_DIR) if f.endswith(".html") and not f.startswith("td-")):
            s = open(os.path.join(REQ_DIR, name), encoding="utf-8").read()
            for r in chk.parse_cards(name, s) + chk.parse_rows(name, s):
                found[r["id"]] = {"page": r["page"], "title": r["title"], "today": (r["today"] or ["?"])[0]}
        _REQS = found
    return _REQS


def area_reqs(area: str) -> list[str]:
    ids = [i for i in requirements() if i.split("-")[1] == area]
    return sorted(ids, key=lambda i: int(i.split("-")[2]))


# ---------------------------------------------------------------- inline helpers
TODAY_CLS = {"EXISTS": "s-exists", "PARTIAL": "s-partial", "MISSING": "s-missing", "WRONG": "s-wrong", "UNKNOWN": "s-unknown"}


def today_of(rid: str) -> str:
    return requirements()[rid]["today"]


def today_pill(rid: str) -> str:
    t = today_of(rid)
    return f'<span class="pill {TODAY_CLS.get(t, "")}">{t}</span>'


def rq(rid: str, label: str | None = None) -> str:
    """A link to a requirement where it is defined (a card or a table row)."""
    r = requirements().get(rid)
    href = f'{r["page"]}#{rid}' if r else f"#missing-{rid}"
    return f'<a href="{href}">{label or rid}</a>'


def cite(path: str, line_no: int | None = None, expect: str | None = None, end: int | None = None, label: str | None = None) -> str:
    """A citation of a tracked file, optionally of a line (and a range up to [end]); [expect] is a piece of text that line holds."""
    shown = path + (f":{line_no}" if line_no else "") + (f"-{end}" if end else "")
    attrs = f' data-path="{html.escape(path, quote=True)}"'
    if line_no:
        attrs += f' data-line="{line_no}"'
    if end:
        attrs += f' data-end="{end}"'
    if expect is not None:
        attrs += f' data-expect="{html.escape(expect, quote=True)}"'
    c = f'<code class="td-cite"{attrs}>{html.escape(shown)}</code>'
    return f'<code class="td-label">{html.escape(label)}</code> ({c})' if label else c


def prop(name: str) -> str:
    """A name (file, class, function, table, column, route, feature word) that does not exist yet."""
    return f'<code class="td-prop">{html.escape(name)}</code> <span class="td-tag">proposed</span>'


def branch(sha: str, path: str, note: str = "") -> str:
    """Code that exists only on a branch (not on this checkout)."""
    return (f'<code class="td-branch" data-sha="{sha}" data-path="{html.escape(path, quote=True)}">{html.escape(path)}</code> '
            f'<span class="td-tag br">on branch, commit {sha[:8]}{(", " + note) if note else ""}</span>')


def doc(path: str, where: str = "") -> str:
    """An older document of the repository (docs/04, 17, 18, 31-34 ...): shown as 'docs/NN §x', linked."""
    short = path
    m = re.match(r"docs/(\d\d)-", path)
    if m:
        short = f"docs/{m.group(1)}"
    rel = "../" + path[len("docs/"):] if path.startswith("docs/") else "../../" + path
    return f'<a class="td-doc" data-path="{html.escape(path, quote=True)}" href="{rel}">{html.escape(short)}{(" " + html.escape(where)) if where else ""}</a>'


def na(reason: str) -> str:
    return f'<p class="td-na">n/a because {reason}</p>\n'


def tag(t: str, cls: str = "") -> str:
    return f'<span class="td-tag {cls}">{t}</span>'


def anchor(aid: str, title: str) -> str:
    return f'<h3 id="{aid}">{title}</h3>\n'


def plain_box(t: str) -> str:
    return f'<div class="callout ok td-plain"><p><strong>What this page says, in plain words.</strong></p>{t}</div>\n'


def decided_box(items: list[str]) -> str:
    return ('<div class="callout warn" id="decided"><p><strong>Decided for you (by the agent, on the rules of D-86: nothing bought, the advisor decides while '
            'the owner is away).</strong> Each is a PROPOSAL until the owner says yes; say at the review if you disagree.</p><ol>'
            + "".join(f"<li>{t}</li>" for t in items) + "</ol></div>\n")


def tbl(headers: list[str], rows: list, cls: str = "td") -> str:
    out = [f'<div class="tablewrap"><table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in headers) + "</tr>"]
    for r in rows:
        out.append("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>")
    out.append("</table></div>\n")
    return "\n".join(out)


# ---------------------------------------------------------------- diagrams
EXTRA_CSS = """
<style>
.td-tag { display:inline-block; font-size:10.5px; font-weight:700; padding:1px 6px; border-radius:999px; border:1px solid #c9a227; color:#7a5d00; background:#fff6d6; vertical-align:middle; }
.td-tag.br { border-color:#7c6bd6; color:#3b2c99; background:#efeaff; }
.td-tag.bad { border-color:#c0392b; color:#8e1d12; background:#fde8e5; }
.td-tag.ok { border-color:#2e8b57; color:#145a32; background:#e3f5ea; }
code.td-prop { border-bottom:1px dashed #c9a227; }
.td-na { color:var(--muted); font-style:italic; }
.td-plain p { max-width: 80ch; }
table.td td { vertical-align: top; }
table.td code { overflow-wrap: anywhere; word-break: break-word; }
table.td td:first-child { white-space: nowrap; }
.td-fault { border-left:5px solid var(--bad); background:var(--bad-soft); padding:8px 14px; margin:10px 0; border-radius:0 8px 8px 0; }
.td-fault h3 { margin-top:4px; }
svg.dg .b-bad { fill:#fde8e5; stroke:#c0392b; }
svg.dg .frame { fill:none; stroke:#8a8a96; stroke-width:1; stroke-dasharray:4 3; }
svg.dg .frame-tab { fill:#ececf0; stroke:#8a8a96; stroke-width:1; }
svg.dg .ft { font-size:11px; font-weight:700; fill:#4a4a55; }
svg.dg .bad-t { fill:#8e1d12; }
svg.dg .self { stroke: var(--ink); stroke-width:1.2; fill:none; }
svg.dg .lbl { paint-order: stroke; stroke:#fff; stroke-width:4px; stroke-linejoin:round; }
svg.dg .ln.bad { stroke:#c0392b; }
</style>
"""


def seq2(ident: str, title: str, parts: list[str], steps: list, width: int = 940) -> str:
    """A sequence diagram with failure frames.

    steps:  ("m", a, b, "text", dashed?)    a message from lane a to lane b (dashed = an answer)
            ("x", a, b, "text")             a message that fails (red)
            ("self", a, "text")             work a lane does by itself
            ("note", a, "text")             a note over lane a
            ("alt", "text") / ("else", "text") / ("end",)   a frame around the steps between (failure paths), may nest
    Text may hold "|" for a new line.
    """
    n = len(parts)
    margin = 95
    xs = [margin + i * (width - 2 * margin) / (n - 1) for i in range(n)]
    y = 58
    rows = []
    stack = []
    frames = []
    depth = 0
    for s in steps:
        k = s[0]
        if k == "alt":
            stack.append({"y0": y, "label": s[1], "elses": [], "depth": depth})
            depth += 1
            y += 22
            continue
        if k == "else":
            stack[-1]["elses"].append((y, s[1]))
            y += 20
            continue
        if k == "end":
            f = stack.pop()
            depth -= 1
            f["y1"] = y + 4
            frames.append(f)
            y += 10
            continue
        t = (s[3] if k in ("m", "x") else s[2]).split("|")
        h = 14 * len(t) + (14 if k in ("m", "x") else 10)
        if k == "self":
            h += 8
        rows.append((s, y, h))
        y += h + 4
    height = y + 16
    o = [svg_open(width, height, title, ident)]
    for i, name in enumerate(parts):
        o.append(f'<line x1="{xs[i]:.1f}" y1="44" x2="{xs[i]:.1f}" y2="{height - 8}" class="ll"/>')
        o.append(box(xs[i] - 78, 8, 156, 34, name, cls="b b-info"))
    for f in frames:
        inset = 8 * f["depth"]
        x0, x1 = 12 + inset, width - 12 - inset
        o.append(f'<rect x="{x0}" y="{f["y0"]}" width="{x1 - x0}" height="{f["y1"] - f["y0"]}" rx="4" class="frame"/>')
        lw = len(f["label"]) * 6.2 + 16
        o.append(f'<rect x="{x0}" y="{f["y0"]}" width="{lw:.0f}" height="17" class="frame-tab"/>')
        o.append(f'<text x="{x0 + 6}" y="{f["y0"] + 12.5}" class="ft">{esc(f["label"])}</text>')
        for ey, et in f["elses"]:
            o.append(f'<line x1="{x0}" y1="{ey + 2}" x2="{x1}" y2="{ey + 2}" class="frame"/>')
            o.append(f'<text x="{x0 + 6}" y="{ey + 15}" class="ft">{esc(et)}</text>')
    for s, y0, h in rows:
        k = s[0]
        if k == "note":
            t = s[2]
            wd = max(len(l) for l in t.split("|")) * 6.1 + 22
            x = min(max(xs[s[1]], wd / 2 + 6), width - wd / 2 - 6)
            o.append(f'<rect x="{x - wd / 2:.1f}" y="{y0}" width="{wd:.1f}" height="{h}" rx="4" class="note"/>')
            o.append(text(x, y0 + 14, t, "nt"))
        elif k == "self":
            a = xs[s[1]]
            t = s[2]
            if a > width * 0.6:  # a lane on the right: the loop and its words go to the left
                o.append(f'<path d="M{a:.1f},{y0 + 6} h-26 v{h - 10} h20" class="self" marker-end="url(#{ident}-a)"/>')
                o.append(text(a - 32, y0 + 16, t, "mt", anchor="end"))
            else:
                o.append(f'<path d="M{a:.1f},{y0 + 6} h26 v{h - 10} h-20" class="self" marker-end="url(#{ident}-a)"/>')
                o.append(text(a + 32, y0 + 16, t, "mt", anchor="start"))
        else:
            a, b = xs[s[1]], xs[s[2]]
            t = s[3]
            cls = "mt bad-t" if k == "x" else "mt"
            o.append(text((a + b) / 2, y0 + 11, t, cls))
            ly = y0 + h - 4
            dashed = bool(s[4]) if (k == "m" and len(s) > 4) else False
            o.append(line(a, ly, b + (-6 if b > a else 6), ly, ident, dashed=dashed))
            if k == "x":
                cx = b + (-14 if b > a else 14)
                o.append(f'<text x="{cx:.1f}" y="{ly + 4}" text-anchor="middle" class="bt bad-t">✕</text>')
    o.append("</svg>")
    return "".join(o)


def _port(states, spec):
    """A point on a box's side: "t", "b", "l", "r", optionally with an offset along the side ("b-20", "r+12")."""
    key, side = spec
    x, y, bw, bh = states[key][:4]
    m = re.match(r"([tblr])([+-]\d+)?$", side)
    s_, off = m.group(1), int(m.group(2) or 0)
    if s_ == "t":
        return x + bw / 2 + off, y
    if s_ == "b":
        return x + bw / 2 + off, y + bh
    if s_ == "l":
        return x, y + bh / 2 + off
    return x + bw, y + bh / 2 + off


def path(points, ident, dashed=False, cls=""):
    d = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in points)
    c = ("ln dash" if dashed else "ln") + (" " + cls if cls else "")
    return f'<path d="{d}" class="{c}" fill="none" marker-end="url(#{ident}-a)"/>'


def sm(ident: str, title: str, w: int, h: int, states: dict, edges: list, notes: list | None = None) -> str:
    """A state machine drawn with explicit routes (no automatic layout: the labels must not overlap).
    states: key -> (x, y, w, h, label, sub, cls).
    edges: (from, side, to, side, label, opts): a side is "t", "b", "l" or "r" with an optional offset ("b-20");
    opts: via = [(x, y), ...] corner points, at = (x, y) where the label sits, anchor = start|middle|end, dashed = True."""
    o = [svg_open(w, h, title, ident)]
    for k, (x, y, bw, bh, label, sub, cls) in states.items():
        o.append(box(x, y, bw, bh, label, sub, cls))
    for a, sa, b, sb, label, *rest in edges:
        opts = rest[0] if rest else {}
        pts = [_port(states, (a, sa)), *opts.get("via", []), _port(states, (b, sb))]
        o.append(path(pts, ident, dashed=opts.get("dashed", False)))
        if label:
            lx, ly = opts.get("at", ((pts[0][0] + pts[-1][0]) / 2, (pts[0][1] + pts[-1][1]) / 2 - 5))
            o.append(text(lx, ly, label, "nt lbl", anchor=opts.get("anchor", "middle")))
    for (x, y, t, *more) in notes or []:
        o.append(text(x, y, t, more[0] if more else "nt", anchor=more[1] if len(more) > 1 else "middle"))
    o.append("</svg>")
    return "".join(o)


def comp(ident: str, title: str, zones: list, edges: list, w: int = 940, foot: str = "") -> str:
    """A component diagram from a plan: zones = [(title, x, width, [(key, label, sub, cls), ...])], boxes stacked in each zone;
    edges = [(from, to, opts)] with opts dashed / bad / label: drawn as elbows between the facing sides."""
    pos = {}
    bottom = 0
    for zt, zx, zw, boxes in zones:
        y = 42
        for key, label, sub, cls in boxes:
            pos[key] = (zx + 12, y, zw - 24, 50, label, sub, cls)
            y += 60
        bottom = max(bottom, y)
    h = bottom + (34 if foot else 16)
    o = [svg_open(w, h, title, ident)]
    for zt, zx, zw, boxes in zones:
        o.append(f'<rect x="{zx}" y="10" width="{zw}" height="{bottom - 8}" rx="10" class="zone"/>')
        o.append(text(zx + zw / 2, 30, zt, "zt"))
    for key, (x, y, bw, bh, label, sub, cls) in pos.items():
        o.append(box(x, y, bw, bh, label, sub, cls))
    lane = {}
    for a, b, *rest in edges:
        opts = rest[0] if rest else {}
        ax, ay, aw, ah = pos[a][:4]
        bx, by, bw, bh = pos[b][:4]
        if bx > ax + aw:
            sx, ex = ax + aw, bx
        elif bx + bw < ax:
            sx, ex = ax, bx + bw
        else:  # the same column: along the left side
            sx = ex = ax
        n = lane.get((round(sx), round(ex)), 0)
        lane[(round(sx), round(ex))] = n + 1
        sy = ay + ah / 2 + (n % 3 - 1) * 8
        ey = by + bh / 2 + (n % 3 - 1) * 8
        if sx == ex:
            pts = [(sx, sy), (sx - 10 - 5 * n, sy), (sx - 10 - 5 * n, ey), (ex, ey)]
        else:
            mx = (sx + ex) / 2 + (n % 3 - 1) * 8
            pts = [(sx, sy), (mx, sy), (mx, ey), (ex, ey)]
        o.append(path(pts, ident, dashed=opts.get("dashed", False), cls="bad" if opts.get("bad") else ""))
        if opts.get("label"):
            o.append(text((sx + ex) / 2, min(sy, ey) - 4, opts["label"], "nt lbl"))
    if foot:
        o.append(text(w / 2, h - 12, foot, "nt"))
    o.append("</svg>")
    return "".join(o)


# ---------------------------------------------------------------- the page and its lint
def disagreement_row(document: str, says: str, code: str, baseline: str, follows: str) -> dict:
    """One row of the table "Where the older documents disagree" (collected by td_index.py from every td page)."""
    return {"document": document, "says": says, "code": code, "baseline": baseline, "follows": follows}


def write_td_page(*, area: str, fname: str, title: str, lead: str, plain: str, decided: list[str], faults: str, sections: dict[str, str],
                  entries: dict[str, list[str]], extra_reqs: list[str], disagreements: list[dict], touched_exists: list[str]) -> int:
    """Builds td-<area>.html and lints it. [entries]: requirement id -> the anchors of this page where its design is.
    [extra_reqs]: requirements of other areas this page takes on (each must have an entry too). Returns the exit code (0 or 1)."""
    body = [EXTRA_CSS, plain_box(plain), decided_box(decided)]
    body.append(h2("0. Known faults first", "faults"))
    body.append(faults)
    for sid, stitle in SECTIONS:
        body.append(f'<h2 id="td-{sid}">{stitle}</h2>\n')
        body.append(sections.get(sid, ""))
    body.append(h2("Where this page disagrees with the older documents", "td-disagree"))
    body.append(p("These rows are also collected on <a href=\"td-index.html#disagree\">the index of the technical design</a>, with every other area's."))
    body.append(disagreement_table(disagreements))
    data = {
        "area": area,
        "page": fname,
        "title": title,
        "entries": entries,
        "extra": extra_reqs,
        "touched_exists": touched_exists,
        "disagreements": disagreements,
        "na": [sid for sid, _ in SECTIONS if 'class="td-na"' in sections.get(sid, "")[:400]],
        "commit": code_commit(),
    }
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    body.append(f'<script type="application/json" id="td-data">{blob}</script>\n')
    page(fname, f"technical design: {title}", f"Technical design › {title}", f"Technical design: {title}", lead, DRAFT_BANNER, "".join(body))
    problems = lint_page(fname, area=area, extra=extra_reqs)
    return report(fname, problems)


def disagreement_table(rows: list[dict]) -> str:
    return tbl(["Document and section", "What it says", "What the code says (read)", "What the baseline says", "Which one the design follows, and why"],
               [(r["document"], r["says"], r["code"], r["baseline"], r["follows"]) for r in rows])


def report(fname: str, problems: list[str]) -> int:
    if problems:
        print(f"{fname}: {len(problems)} hole(s):")
        for x in problems:
            print("  " + x)
        return 1
    print(f"{fname}: lint ok")
    return 0


_PATHLIKE = re.compile(r"^[\w./-]+\.(?:py|dart|sql|json|ya?ml|sh|ps1|toml|md|txt|kt|kts|xml|html|js|css)(?::\d+(?:-\d+)?)?$")


def lint_page(fname: str, *, area: str | None, extra: list[str]) -> list[str]:
    s = open(os.path.join(REQ_DIR, fname), encoding="utf-8").read()
    body = re.sub(r"<script[^>]*>.*?</script>", "", s, flags=re.S)
    problems: list[str] = []
    files = git_files()
    reqs = requirements()

    # 1. citations of tracked files
    for m in re.finditer(r'<code class="td-cite"([^>]*)>', body):
        attrs = dict((k, html.unescape(v)) for k, v in re.findall(r'data-(\w+)="([^"]*)"', m.group(1)))
        path = attrs.get("path", "")
        if path not in files:
            problems.append(f"cite: {path} is not in git ls-files")
            continue
        lines = file_lines(path)
        if "line" in attrs:
            n = int(attrs["line"])
            end = int(attrs.get("end", n))
            if not (1 <= n <= len(lines)) or not (n <= end <= len(lines)):
                problems.append(f"cite: {path}:{n}{('-' + str(end)) if end != n else ''} is outside the file ({len(lines)} lines)")
                continue
            exp = attrs.get("expect")
            if exp is None:
                problems.append(f"cite: {path}:{n} has no expect= text (a line citation must say what the line holds)")
            elif not any(exp in lines[i - 1] for i in range(n, end + 1)):
                problems.append(f"cite: {path}:{n}{('-' + str(end)) if end != n else ''} does not hold {exp!r}")
    # 2. proposed paths must not exist
    for m in re.finditer(r'<code class="td-prop">([^<]*)</code>', body):
        name = html.unescape(m.group(1)).split(" ")[0]
        if "/" in name and _PATHLIKE.match(name) and name.split(":")[0] in files:
            problems.append(f"prop: {name} is marked proposed but exists in git ls-files: cite it instead")
    # 3. branch code
    for m in re.finditer(r'<code class="td-branch" data-sha="([0-9a-f]+)" data-path="([^"]*)">', body):
        sha, path = m.group(1), html.unescape(m.group(2))
        ok = subprocess.run(["git", "cat-file", "-e", f"{sha}:{path}"], cwd=REPO, capture_output=True).returncode == 0
        if not ok:
            problems.append(f"branch: {path} does not exist in commit {sha}")
    # 4. documents
    for m in re.finditer(r'class="td-doc" data-path="([^"]*)"', body):
        if html.unescape(m.group(1)) not in files:
            problems.append(f"doc: {m.group(1)} is not tracked")
    # 5. stray file names in <code> that did not go through a helper
    for m in re.finditer(r"<code>([^<]*)</code>", body):
        t = html.unescape(m.group(1)).strip()
        if _PATHLIKE.match(t):
            problems.append(f"stray: <code>{t}</code> names a file without cite()/prop()/branch(): say which it is")
    # 6. every REQ id exists
    text_only = re.sub(r"<[^>]+>", " ", body)
    for rid in sorted(set(re.findall(r"REQ-[A-Z]{2,4}-\d{2}", text_only))):
        if rid not in reqs:
            problems.append(f"req: {rid} is cited but defined on no requirement page")
    # 7. anchors
    ids = set(re.findall(r'id="([^"]+)"', body))
    for href in re.findall(r'href="#([^"]+)"', body):
        if href not in ids:
            problems.append(f"anchor: #{href} is linked but not on the page")
    # 8. the twelve sections
    if area is not None:
        for sid, stitle in SECTIONS:
            m = re.search(rf'<h2 id="td-{sid}">.*?</h2>(.*?)(?=<h2 |$)', body, re.S)
            if not m:
                problems.append(f"section: '{stitle}' is missing")
                continue
            content = re.sub(r"<[^>]+>", " ", m.group(1)).strip()
            if len(content) < 40:
                problems.append(f"section: '{stitle}' is empty (write it, or say n/a because ... with the reason)")
            na_m = re.search(r'class="td-na">n/a because (.*?)</p>', m.group(1), re.S)
            if na_m and len(re.sub(r"<[^>]+>", "", na_m.group(1)).strip()) < 20:
                problems.append(f"section: '{stitle}' says n/a without a reason")
    # 9. design entries: every non-EXISTS requirement of the area, and every extra one
    if area is not None:
        blob = re.search(r'<script type="application/json" id="td-data">(.*?)</script>', s, re.S)
        data = json.loads(blob.group(1).replace("<\\/", "</")) if blob else {"entries": {}}
        entries = data.get("entries", {})
        wanted = [r for r in area_reqs(area) if reqs[r]["today"] != "EXISTS"] + list(extra)
        for rid in wanted:
            if rid not in reqs:
                problems.append(f"entry: {rid} is taken on but does not exist")
                continue
            anchors = entries.get(rid) or []
            if not anchors:
                problems.append(f"entry: {rid} (Today {reqs[rid]['today']}) has no design entry")
            for a in anchors:
                if a not in ids:
                    problems.append(f"entry: {rid} points at #{a}, which is not on the page")
            if f'id="td-{rid}"' not in body:
                problems.append(f"entry: {rid} has no row in section 1 (id td-{rid})")
    return problems


def covered_table(rows: list[tuple[str, str, str]]) -> str:
    """Section 1's table: (requirement id, files that serve it today, the design entry links). Each row carries id="td-<REQ>"."""
    out = ['<div class="tablewrap"><table class="td"><tr><th>Requirement</th><th>Status</th><th>What serves it today (read)</th><th>Where its design is</th></tr>']
    for rid, today_files, design in rows:
        title = html.escape(requirements()[rid]["title"])
        out.append(f'<tr id="td-{rid}"><td>{rq(rid)}<br><span class="small">{title}</span></td><td>{today_pill(rid)}</td><td>{today_files}</td><td>{design}</td></tr>')
    out.append("</table></div>\n")
    return "\n".join(out)


def links(*anchors: tuple[str, str]) -> str:
    return ", ".join(f'<a href="#{a}">{t}</a>' for a, t in anchors)


if __name__ == "__main__":
    # a smoke run: the requirement index and the git listing load
    print(len(requirements()), "requirements;", len(git_files()), "tracked files; code at", code_commit())
    sys.exit(0)
