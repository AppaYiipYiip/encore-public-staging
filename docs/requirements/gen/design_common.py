"""The design set (D-86): shared pieces, the drawing kit and the lint.

Every design page (design-<area>.html) is written by one gen/design_<area>.py, which builds an Area object and calls write();
gen/design_index.py imports every design_<area>.py, rewrites each page, lints all of them and writes design-index.html.

    python design_plr.py        (from gen/): one area page and its lint; exit 1 on any hole
    python design_index.py      (from gen/): every area page, the index, the whole lint; exit 1 on any hole

The lint (lint_area, lint_index) fails on: a screen of a rolled-out area without a rating row; a REDESIGN or KEEP+ without a
reason from the fixed list; a state the inventory lists for a screen without a target at C (and at X when the screen has a
browser form) or a written "n/a because"; a kept drawing that does not exist; a pin whose list item names no existing
requirement id; a colour in a drawing that is not one of the app's tokens (app/lib/design/tokens.dart); the word Spotify inside
a drawing; a cited file:line that does not exist; a redesigned built screen with no change to the built app written down.
Nothing in the counts is typed: design-index.html computes them from the Area objects.
"""
import collections
import colorsys
import glob
import hashlib
import html as _html
import os
import re

import gen
from gen import OUT, K, controls  # noqa: F401  (re-exported for the area scripts)
import atlas

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # the repository
APP = os.path.join(ROOT, "app")
TOKENS_DART = os.path.join(APP, "lib", "design", "tokens.dart")
WRITTEN = "10 Dec 2026"

BANNER = ("<strong>DRAFT · written by an agent on 10 Dec 2026 under D-86 · not reviewed by the owner.</strong> "
          "Nothing on this page is approved (D-77): a drawing here becomes the reference only when the owner approves its area. "
          "The drawings are made by <code>gen/design_*.py</code> and checked by the lint in <code>gen/design_common.py</code>; "
          "the counts are computed, never typed.")

# ------------------------------------------------------------------ the fixed lists
RATINGS = collections.OrderedDict([
    ("KEEP", "An existing drawing (a frame of the old design files or a requirement drawing) is the target as it stands, state by state."),
    ("KEEP+", "Keep, with changes: an existing drawing is the target for the arrangement; the states or parts named are redrawn on this page."),
    ("REDESIGN", "The target is drawn anew on this page: the existing drawings, or the built screen that has none, are not the target."),
    ("NEW", "Not built and never drawn: drawn here for the first time."),
])
REASONS = collections.OrderedDict([
    ("SPOTIFY", "Differs from the arrangement listeners know from Spotify with no stated reason (D-75); the source read is named, with its date."),
    ("RULE", "Breaks a rule of 03-design-method: colour tokens, plain words, 48 dp tap targets, text scale 0.85 to 2.0, a control under the phone's three-button bar, right-to-left."),
    ("WRONG", "A requirement card on the screen has Today = WRONG."),
    ("OWNER", "An owner report (D-80 to D-84 in docs/10)."),
    ("STATES", "States the inventory requires are not drawn."),
    ("NEVER", "Never drawn."),
])
# The order of the roll-out (the lead's order, 10 Dec 2026). PENDING may only shrink: an area leaves it when its page is written.
AREA_ORDER = ["PLR", "LST", "SRC", "BRW", "ONB", "ACC", "JAM", "SOC", "DLD", "IMP", "SET", "HST", "INS", "REC", "GRP", "VIS", "CLT"]
PENDING = ["PLR", "SRC", "BRW", "ONB", "ACC", "JAM", "SOC", "DLD", "IMP", "SET", "HST", "INS", "REC", "GRP", "VIS", "CLT"]
# The 18 cards written on 10 Dec 2026 from older task documents, with no drawing yet (the lead's list).
CARDS_10DEC = ["REQ-SOC-23", "REQ-SOC-24", "REQ-HST-12", "REQ-HST-13", "REQ-SRC-11", "REQ-SRC-12", "REQ-DLD-15", "REQ-DLD-16",
               "REQ-SRV-13", "REQ-SRV-14", "REQ-SRV-15", "REQ-PLR-16", "REQ-PLR-17", "REQ-PLR-18", "REQ-BRW-11", "REQ-IMP-09",
               "REQ-IMP-10", "REQ-SET-11"]
# The built screens with no picture of the app (the lead's list): drawn from their code, with path:line.
BUILT_NO_PICTURE = ["S-04", "S-13", "S-20", "S-61", "S-90", "S-91", "S-92", "S-93", "W-07", "W-08"]

# ------------------------------------------------------------------ tokens (read from the app, never typed here)
_TOK_NAMES = ["bg", "surface", "surfaceHigh", "outline", "onBg", "onBgMuted", "onBgFaint", "accent", "onAccent", "danger", "warning"]
CSS_NAME = {"bg": "bg", "surface": "surface", "surfaceHigh": "surface-high", "outline": "outline", "onBg": "on", "onBgMuted": "on-muted",
            "onBgFaint": "on-faint", "accent": "accent", "onAccent": "on-accent", "danger": "danger", "warning": "warning"}


def read_tokens():
    """{'dark': {name: (hex, alpha)}, 'light': {...}, 'amoled': hex, 'art': [hex x8]} from tokens.dart."""
    s = open(TOKENS_DART, encoding="utf-8").read()
    default_accent = re.search(r"kDefaultAccent = Color\(0x[0-9A-Fa-f]{2}([0-9A-Fa-f]{6})\)", s).group(1).lower()
    out = {}
    for theme in ("dark", "light"):
        i = s.index(f"factory EncoreColors.{theme}(")
        sig = s[i:s.index("{", s.index(")", i))]
        body = s[i:s.index(");", s.index("return EncoreColors(", i))]
        vals = {}
        for line in body.split("\n"):
            m = re.match(r"\s*(\w+): (.+),\s*$", line)
            if not m or m.group(1) not in _TOK_NAMES:
                continue
            name, expr = m.groups()
            cols = re.findall(r"Color\(0x[0-9A-Fa-f]{2}([0-9A-Fa-f]{6})\)", expr)
            alpha = re.search(r"alpha: ([0-9.]+)", expr)
            if name == "accent":
                m2 = re.search(r"accent = (?:const )?Color\(0x[0-9A-Fa-f]{2}([0-9A-Fa-f]{6})\)", sig)
                cols = [m2.group(1)] if m2 else [default_accent]
                if "kDefaultAccent" in sig:
                    cols = [default_accent]
            if name == "bg" and len(cols) == 2:
                out["amoled"] = cols[0].lower()
                cols = cols[1:]
            vals[name] = (cols[-1].lower(), float(alpha.group(1)) if alpha else 1.0)
        missing = [n for n in _TOK_NAMES if n not in vals]
        assert not missing, (theme, missing)
        out[theme] = vals
    hues = [float(x) for x in re.search(r"const hues = \[([^\]]+)\]", s).group(1).split(",")]
    sat = float(re.search(r"double saturation = ([0-9.]+)", s).group(1))
    light = float(re.search(r"double lightness = ([0-9.]+)", s).group(1))
    art = []
    for h in hues:
        r, g, b = colorsys.hls_to_rgb(h / 360.0, light, sat)
        art.append("%02x%02x%02x" % (round(r * 255), round(g * 255), round(b * 255)))
    out["art"] = art
    out["art_rule"] = (hues, sat, light)
    return out


TOK = read_tokens()
ALLOWED_HEX = set()
for _th in ("dark", "light"):
    for _n, (_hx, _a) in TOK[_th].items():
        ALLOWED_HEX.add(_hx)
ALLOWED_HEX.add(TOK["amoled"])
ALLOWED_HEX.update(TOK["art"])


def _rgba(hx, a):
    r, g, b = int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)
    return f"#{hx}" if a >= 1 else f"rgb({r} {g} {b} / {a:.2f})"


def style_block():
    """The page's own CSS: the dark tokens as variables (generated from tokens.dart), the drawing kit, the sizes of C and X."""
    v = [f"--t-{CSS_NAME[n]}:{_rgba(*TOK['dark'][n])}" for n in _TOK_NAMES]
    v += [f"--t-art-{i}:#{hx}" for i, hx in enumerate(TOK["art"])]
    return ("<style>\n.dset{" + ";".join(v) + "}\n" + kit_css() + "</style>\n")


# ------------------------------------------------------------------ the inventory
_INV_TEXT = open(gen._INV, encoding="utf-8").read()


def inventory():
    """sid -> dict(name, today, states_cell, classes, raw); a states cell that holds ' | ' is rejoined (S-12)."""
    rows = collections.OrderedDict()
    for line in _INV_TEXT.split("\n"):
        m = re.match(r"^\| ((?:S|W)-\d+) \| (.*)$", line)
        if not m:
            continue
        cells = [c.strip() for c in m.group(2).rstrip().rstrip("|").split(" | ")]
        name, today = cells[0], cells[1]
        star = cells[-1] if cells[-1] in ("★", "") else ""
        body = cells[2:-1] if star or cells[-1] == "" else cells[2:]
        classes = body[-1]
        states = " | ".join(body[:-1])
        rows[m.group(1)] = dict(name=_plain(name), today=today.replace("`", ""), states_cell=states, classes=classes)
    return rows


def _plain(t):
    return re.sub(r"\*\*|`", "", t).strip()


def _strip_parens(s):
    out, depth = [], 0
    for ch in s:
        if ch == "(":
            depth += 1
            continue
        if ch == ")":
            depth = max(0, depth - 1)
            continue
        if depth == 0:
            out.append(ch)
    return "".join(out)


def parse_states(cell):
    """The states of an inventory cell: parentheses dropped, a bold passage cut to its head, split on commas and semicolons."""
    t = cell.replace("`", "")

    def bold(m):
        x = _strip_parens(m.group(1))
        x = re.split(r"[.:]\s", x, maxsplit=1)[0]
        return "§" + x.strip(" .,;") + "§"
    t = re.sub(r"\*\*(.+?)\*\*", bold, t)
    t = _strip_parens(t)
    out = []
    for part in re.split(r",\s*|;\s*", t):
        part = re.sub(r"\s+", " ", part.replace("§", "")).strip(" .;")
        if part:
            out.append(part)
    return out


def cell_hash(cell):
    return hashlib.sha1(cell.encode("utf-8")).hexdigest()[:10]


# Where parse_states cannot read a cell (a long prose passage), the states are written here by hand, tied to the hash of the cell:
# when the inventory row changes, the hash changes and the lint fails until this list is read again. Reviewed 10 Dec 2026.
STATE_OVERRIDES = {
    "S-12": ("8314f3f38c", ["L", "P", "loaded", "no results", "O", "a song the server already knows it cannot get",
                            "also showing results for a spelling the person did not type", "U", "X"]),
    "S-16": ("3233160f84", ["E", "loaded", "D", "storage full", "the two stages", "the wait where the phone's reason wins",
                            "Stop and Resume where Retry stands", "stopping", "stopped with the files kept",
                            "a stopped list when the app is opened again", "a song that something else interrupted"]),
    "S-90": ("6d38606a05", ["O", "U", "W", "Jam reconnecting", "dismissed or gone after 5 s"]),
    "S-95": ("f4511d2e45", ["starting", "both stages", "only the server so far", "an import with no Download", "YouTube resting",
                            "waiting for a connection", "several downloads", "over", "over with songs that did not come",
                            "an import stopped elsewhere", "the app closed", "the lock screen", "a Download the person stopped",
                            "an import stopped elsewhere while the Download of its playlist goes on",
                            "an import that stalled and then finished while the person was away"]),
    "S-96": ("a5017d36bc", ["the sheet while songs are coming", "the sheet of a stopped download", "the question before Remove"]),
}


def states_of(sid, inv=None):
    inv = inv or INV
    cell = inv[sid]["states_cell"]
    if sid in STATE_OVERRIDES:
        return list(STATE_OVERRIDES[sid][1])
    return parse_states(cell)


def needs_x(sid, inv=None):
    inv = inv or INV
    return "X" in inv[sid]["classes"]


def is_built(sid, inv=None):
    inv = inv or INV
    t = inv[sid]["today"].strip().lower()
    return not (t.startswith("new") or "not built" in t[:80])


INV = inventory()
AREA_OF = atlas.coverage()          # sid -> area code, from the coverage page


def _old_all():
    """(file, key, state) -> {classes}, for every frame of the old design files; and sid of each."""
    d = collections.defaultdict(set)
    sid_of = {}
    for f in atlas.FILES:
        s = open(os.path.join(gen._DIR, f), encoding="utf-8").read()
        for m in re.finditer(r'<figure class="fwrap" data-screen="([^"]+)" data-state="([^"]+)" data-cls="([A-Z]+)"[^>]*>\s*<figcaption class="flabel">((?:S|W)-\d+)', s):
            key, st, cls, sid = m.groups()
            d[(f, key, st)].add(cls)
            sid_of[(f, key, st)] = sid
    return d, sid_of


OLD, OLD_SID = _old_all()


def _req_ids():
    ids = set()
    for name in os.listdir(OUT):
        if not name.endswith(".html") or name.startswith("design-"):
            continue
        s = open(os.path.join(OUT, name), encoding="utf-8").read()
        ids.update(re.findall(r'<div class="req" id="(REQ-[A-Z]+-\d+)">', s))
        ids.update(re.findall(r'<tr id="(REQ-[A-Z]+-\d+)">', s))
    return ids


REQ_IDS = _req_ids()


def _req_drawings():
    """page -> {drawing id: figure html} of the requirement pages (dr- anchors)."""
    out = {}
    for name in sorted(os.listdir(OUT)):
        if not name.endswith(".html") or name.startswith("design-"):
            continue
        s = open(os.path.join(OUT, name), encoding="utf-8").read()
        figs = {}
        for m in re.finditer(r'<figure class="fig[^"]*" id="dr-([A-Za-z]+-\d+)">(.*?)</figure>', s, re.S):
            figs[m.group(1)] = m.group(2)
        if figs:
            out[name] = figs
    return out


REQ_DRAWINGS = _req_drawings()


def shots(sid):
    return [os.path.basename(x) for x in atlas.shots_for(sid)]


# ------------------------------------------------------------------ targets of a state
class Ref:
    """A target of one state at one class: kind is 'own' (a drawing of this page), 'old' (a frame of the old design files),
    'req' (a requirement drawing) or 'na' (not applicable, with the reason)."""

    def __init__(self, kind, **kw):
        self.kind = kind
        self.__dict__.update(kw)

    def html(self, area):
        if self.kind == "own":
            return f'<a href="#dr-{self.id}">{self.id}</a>'
        if self.kind == "old":
            short_ = self.file.replace("screens-", "").replace(".html", "")
            return (f'<a href="../design/directions/{self.file}#screen={self.key}&amp;state={self.state}&amp;cls={self.cls}">old {short_}: '
                    f'{self.key}/{self.state} ({self.cls})</a> <span class="small">kept</span>')
        if self.kind == "req":
            return f'<a href="{self.page}#dr-{self.id}">{self.id}</a> <span class="small">kept</span>'
        return f'<span class="small"><b>n/a</b> because {self.why}</span>'


def own(did):
    return Ref("own", id=did)


def old(file, key, state, cls="C"):
    return Ref("old", file=file, key=key, state=state, cls=cls)


def reqdr(page, did):
    return Ref("req", page=page, id=did)


def na(why):
    return Ref("na", why=why)


# ------------------------------------------------------------------ an area
_REF = re.compile(r"@([a-z][a-z0-9_]*)@")


class Area:
    def __init__(self, code, name, lead):
        self.code = code
        self.name = name
        self.lead = lead
        self.page = f"design-{code.lower()}.html"
        self.ratings = collections.OrderedDict()   # sid -> dict
        self.targets = collections.OrderedDict()   # (sid, state) -> dict(C=Ref, X=Ref, extra=card or None, note)
        self.drawings = collections.OrderedDict()  # did -> dict(html, caption, pins, wide, sid)
        self.changes = collections.defaultdict(list)  # sid -> [(cite, words)]
        self.needs = []                            # (label, statement, why, screens)
        self.inv_rows = []                         # (proposed id, name, why, card)
        self.deferred = []                         # (card, area, screen, why)
        self.amend = []                            # (what, why): existing drawings or cards this set contradicts
        self.decided = []
        self.sections = collections.OrderedDict()  # sid -> list of html parts (drawings in order, notes)
        self.extra_surfaces = []                   # (title, card, [did], words)
        self.cards_drawn = collections.OrderedDict()   # card -> where (for CARDS_10DEC tracking)
        self.control_rows = []                     # K rows of new controls
        self.notes = collections.defaultdict(list)
        self.names = {}                            # a variable name of the area script -> drawing id, for @name@ in the text

    def resolve(self, text, prefix=""):
        """@name@ -> a link to that drawing (prefix: the page, when the text is shown on another page). An unknown name is left for the lint."""
        def sub(m):
            did = self.names.get(m.group(1))
            return f'<a href="{prefix}#dr-{did}">{did}</a>' if did else m.group(0)
        return _REF.sub(sub, str(text))

    # --- rating
    def rate(self, sid, rating, target, reasons=(), checked=None, built=None):
        """reasons: [(CODE, evidence html)]; checked: what was looked at and is not a reason (said so, so it is not mistaken for one);
        built: (True or False, evidence) when the inventory's Today column is out of date (it says new for a screen that is built)."""
        self.ratings[sid] = dict(rating=rating, target=target, reasons=list(reasons), checked=checked, built=built)

    def built(self, sid):
        b = self.ratings.get(sid, {}).get("built")
        return b[0] if b else is_built(sid)

    def state(self, sid, st, C=None, X=None, card=None, need=None, note=None):
        """One state of a screen. A state the inventory does not list needs the card that asks for it (card=REQ id) or a proposed card
        of 'Cards this design needs' (need=its label)."""
        self.targets[(sid, st)] = dict(C=C, X=X, card=card, need=need, note=note)

    def change(self, sid, cite, words):
        self.changes[sid].append((cite, words))

    def need(self, label, statement, why, screens):
        self.needs.append((label, statement, why, screens))

    def drawing(self, did, html_, caption, pins, sid, wide=False):
        assert did not in self.drawings, did
        self.drawings[did] = dict(html=html_, caption=caption, pins=pins, wide=wide, sid=sid)
        self.sections.setdefault(sid, []).append(("fig", did))
        return did

    def note(self, sid, html_):
        self.sections.setdefault(sid, []).append(("note", html_))

    # --- rendering
    def figure_html(self, did):
        d = self.drawings[did]
        li = "".join(f"<li><b>{n}</b>{t}</li>" for n, t in d["pins"])
        cls = "fig dzfig wide" if d["wide"] else "fig dzfig"
        return (f'<figure class="{cls}" id="dr-{did}">\n{d["html"]}\n<figcaption><b>Drawing {did} · {d["caption"]}</b></figcaption>\n'
                f'<ol class="pinlist">{li}</ol>\n</figure>\n')


# ------------------------------------------------------------------ the drawing kit (C: 360 dp phone with the three-button bar; X: 880 dp window)
# ------------------------------------------------------------------ the replica kit (D-87)
# A replica is the app's screen rebuilt in HTML from the app's own code: the app's font (Figtree, bundled in app/assets/fonts), the
# Material icons it names (Flutter's icon font cut down by gen/kit_assets.py), the text styles of app/lib/design/theme.dart, the colours
# of tokens.dart, and the sizes written in the Dart widgets (each element cites its file:line in data-src). It is laid out the way the
# widgets lay out (rows, columns, paddings), never placed at the coordinates of a capture: the capture only checks it.
# Every element the phone's accessibility tree would list carries data-node (its label, as the dump would give it); every other visible
# part a change may touch carries data-part. gen/replica_check.py measures both in a browser and compares them with the capture's dump.
import json  # noqa: E402

ASSETS = os.path.join(OUT, "design-assets")
KIT = json.load(open(os.path.join(ASSETS, "kit.json"), encoding="utf-8"))
ICONS = KIT["icons"]
THEME_DART = os.path.join(APP, "lib", "design", "theme.dart")
APP_LIB = os.path.join(APP, "lib")


def _app_icons():
    names = set()
    for dirpath, _, files in os.walk(APP_LIB):
        for f in files:
            if f.endswith(".dart"):
                names.update(re.findall(r"\bIcons\.([a-z_0-9]+)\b", open(os.path.join(dirpath, f), encoding="utf-8", errors="replace").read()))
    return sorted(names)


def kit_problems():
    """The icon font is stale when app/lib names an icon it does not hold (run gen/kit_assets.py)."""
    used = _app_icons()
    P = [f"kit: Icons.{n} is used in app/lib but is not in design-assets/kit.json; run gen/kit_assets.py" for n in used if n not in ICONS]
    if hashlib.sha1("\n".join(used).encode()).hexdigest()[:12] != KIT["made_from_app_icons"] and not P:
        P.append("kit: the icons app/lib uses changed since design-assets/kit.json was made; run gen/kit_assets.py")
    return P


def _read_spacing():
    s = open(TOKENS_DART, encoding="utf-8").read()
    out = {}
    for cls in ("Space", "Radii"):
        body = s[s.index(f"abstract final class {cls}"):]
        body = body[:body.index("}")]
        out[cls] = {n: float(v) for n, v in re.findall(r"static const double (\w+) = ([0-9.]+);", body)}
    return out


SPACING = _read_spacing()
SP, RAD = SPACING["Space"], SPACING["Radii"]


def _read_text_styles():
    """theme.dart's TextTheme. A letter spacing the app leaves out keeps Material 3's (ThemeData merges the two; kit.json records the SDK's)."""
    s = open(THEME_DART, encoding="utf-8").read()
    body = s[s.index("return TextTheme("):]
    body = body[:body.index(");")]
    m3 = KIT["m3_letter_spacing"]["values"]
    out = {}
    for name, size, w, h, ls, col in re.findall(
            r"(\w+): s\((\d+), FontWeight\.w(\d+)(?:, h: (\d+))?(?:, ls: ([-0-9.]+))?(?:, color: c\.(\w+))?\)", body):
        out[name] = {"size": float(size), "weight": int(w), "height": float(h), "ls": float(ls) if ls else m3[name], "colour": col or "onBg"}
    assert len(out) == 12, sorted(out)
    return out


TEXT = _read_text_styles()


def _px(v):
    return f"{v:.2f}".rstrip("0").rstrip(".") + "px"


def kit_css():
    """@font-face for the app's own files, one class per text style of theme.dart, and the few layout classes the replicas share."""
    faces = [("Regular", 400), ("Medium", 500), ("SemiBold", 600), ("Bold", 700), ("ExtraBold", 800)]
    css = [f"@font-face{{font-family:Figtree;src:url(design-assets/fonts/Figtree-{n}.ttf) format('truetype');font-weight:{w};font-display:block}}"
           for n, w in faces]
    css.append("@font-face{font-family:EncoreIcons;src:url(design-assets/fonts/MaterialIcons-subset.otf) format('opentype');font-display:block}")
    for name, t in TEXT.items():
        css.append(f".rk .ts-{name}{{font-family:Figtree;font-size:{_px(t['size'])};font-weight:{t['weight']};line-height:{_px(t['height'])};"
                   f"letter-spacing:{_px(t['ls'])};color:var(--t-{CSS_NAME[t['colour']]})}}")
    css.append("""
.rk{position:relative;overflow:hidden;font-family:Figtree;color:var(--t-on);background:var(--t-bg);-webkit-font-smoothing:antialiased;flex:none;
  text-rendering:geometricPrecision;font-kerning:normal}
.rk *{box-sizing:border-box}
.rk .mi{font-family:EncoreIcons;font-weight:400;font-style:normal;line-height:1;display:inline-flex;align-items:center;justify-content:center;flex:none;
  overflow:hidden;white-space:nowrap}
.rk .t1{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.rk .row{display:flex;flex-direction:row;align-items:center}
.rk .col{display:flex;flex-direction:column}
.rk .fx{flex:1 1 0;min-width:0}
.rk .ib{display:flex;align-items:center;justify-content:center;flex:none;border-radius:999px}
.rk .sys{position:absolute;left:0;right:0;pointer-events:none;z-index:9}
.rk .sys .clock{position:absolute;left:21px;font:500 15px/20px sans-serif;letter-spacing:.2px}
.rk .handle{position:absolute;left:50%;transform:translateX(-50%);border-radius:2px}
.rk a.tap{color:inherit;text-decoration:none;display:contents}
.rk a.tap:hover > *{outline:2px solid var(--t-accent);outline-offset:-2px}
""")
    return "\n".join(css) + "\n"


def tok(name, alpha=None):
    """A token as CSS; with alpha, the token at that opacity (what Flutter's withValues(alpha:) gives)."""
    v = f"var(--t-{CSS_NAME.get(name, name)})"
    return v if alpha is None else f"color-mix(in srgb, {v} {alpha * 100:g}%, transparent)"


def _attrs(node=None, part=None, src=None, tap=None):
    a = ""
    if node is not None:
        a += f' data-node="{_html.escape(node, quote=True)}"'
    if part is not None:
        a += f' data-part="{_html.escape(part, quote=True)}"'
    if src is not None:
        a += f' data-src="{_html.escape(src, quote=True)}"'
    return a


def icon(name, size=24, colour="onBg", src=None, part=None, style=""):
    """Flutter's Icon: a size x size box, the glyph of the icon font at font-size size."""
    if name not in ICONS:
        raise KeyError(f"Icons.{name} is not in design-assets/kit.json (run gen/kit_assets.py)")
    col = colour if colour.startswith(("var(", "color-mix(", "rgb(")) else tok(colour)
    return (f'<span class="mi" data-icon="{name}"{_attrs(part=part, src=src)} style="font-size:{_px(size)};width:{_px(size)};height:{_px(size)};'
            f'color:{col};{style}">&#x{ICONS[name]};</span>')


def text(s, style, src, colour=None, node=True, one_line=True, align=None, weight=None, extra="", part=None, tag="span"):
    """A Text widget with a theme.dart style. node=True: the phone's accessibility tree lists it (data-node is the string)."""
    st = ""
    if colour:
        st += f"color:{colour if colour.startswith(('var(', 'color-mix(', 'rgb(')) else tok(colour)};"
    if align:
        st += f"text-align:{align};"
    if weight:
        st += f"font-weight:{weight};"
    st += extra
    cls = f"ts-{style}" + (" t1" if one_line else "")
    sty = f' style="{st}"' if st else ""
    return f'<{tag} class="{cls}"{_attrs(node=s if node is True else (node or None), part=part, src=src)}{sty}>{_html.escape(s)}</{tag}>'


def icon_button(name, tooltip, src, size=24, colour="onBg", disabled=False, tap=None, extra="", inner_extra=""):
    """Material 3 IconButton: padding 8 round the icon, at least kMinInteractiveDimension square (the tap target the theme pads to).
    The tooltip is what the accessibility tree says. A disabled one draws its icon in onSurface at 0.38 (Material 3's default)."""
    box = max(KIT["constants"]["values"]["kMinInteractiveDimension"], size + 16)
    col = tok("onBg", 0.38) if disabled else colour
    inner = icon(name, size, col) + inner_extra
    el = f'<span class="ib"{_attrs(node=tooltip, src=src)} data-enabled="{"false" if disabled else "true"}" style="width:{_px(box)};height:{_px(box)};{extra}">{inner}</span>'
    return tappable(el, tap)


def tappable(inner, tap=None):
    """tap: a frame id on the same page, or "page.html#frame" for a frame on another design page."""
    return f'<a class="tap" href="{tap if "#" in tap else "#" + tap}">{inner}</a>' if tap else inner


# The phones the replicas are drawn for: the phone of each capture. The walker's captures carry their phone in <state>.json (size in pixels,
# density, status bar and navigation bar in pixels: read here, never typed). The first three captures (design-assets/captures, Android 16
# emulator encore_api36: config.ini says 1080 x 2400 pixels at 420 dpi) carry none: their bars are measured on the picture (the cover of S-31
# starts 317 px down = 128 px of status bar + 189 px of the app's own layout; the app's content stops 63 px above the bottom).
DEVICE_API36 = {"name": "Android 16 emulator encore_api36 (1080 x 2400 pixels, 420 dpi, gesture navigation)", "dpr": 2.625,
                "w": 1080 / 2.625, "h": 2400 / 2.625, "top": 128 / 2.625, "bottom": 63 / 2.625, "buttons": False}
DEVICE = DEVICE_API36


def device_of(capture_json):
    """The phone a walker capture was taken on, from its .json."""
    d = json.load(open(capture_json, encoding="utf-8"))["device"]
    k = d["px_per_dp"]
    return {"name": f'{d["profile"]}, Android {d["android"].split()[0]} ({d["screen_px"][0]} x {d["screen_px"][1]} pixels, {d["density_dpi"]} dpi, '
                    f'{d["nav_bar"]})', "dpr": k, "w": d["screen_px"][0] / k, "h": d["screen_px"][1] / k, "top": d["status_bar_px"] / k,
            "bottom": (d["screen_px"][1] - d["nav_bar_top_px"]) / k, "buttons": "three-button" in d["nav_bar"]}


def system_bars(clock, dark_icons=False, device=DEVICE):
    """The phone's own status bar (clock, Wi-Fi, signal, battery) and its navigation (a gesture handle, or the three buttons): drawn so the frame
    reads as the phone; never measured, never part of a check."""
    col = "rgb(0 0 0 / .87)" if dark_icons else "rgb(255 255 255 / .95)"
    t = device["top"]
    icons = "".join(f'<span class="mi" style="font-size:16px;width:16px;height:16px;color:{col}">&#x{ICONS[n]};</span>'
                    for n in ("wifi", "signal_cellular_4_bar", "battery_full"))
    top = (f'<div class="sys" style="top:0;height:{_px(t)};color:{col}"><span class="clock" style="top:{_px((t - 20) / 2)}">{clock}</span>'
           f'<span class="row" style="position:absolute;right:12px;top:{_px((t - 16) / 2)};gap:2px">{icons}</span></div>')
    b = device["bottom"]
    if device.get("buttons"):
        mid = b / 2
        glyphs = (f'<span style="position:absolute;left:22%;top:{_px(mid - 8)};width:0;height:0;border-top:8px solid transparent;'
                  f'border-bottom:8px solid transparent;border-right:14px solid {col}"></span>'
                  f'<span style="position:absolute;left:50%;top:{_px(mid - 8)};margin-left:-8px;width:16px;height:16px;border-radius:8px;background:{col}"></span>'
                  f'<span style="position:absolute;right:22%;top:{_px(mid - 7)};width:14px;height:14px;border-radius:1px;background:{col}"></span>')
        bot = f'<div class="sys" style="bottom:0;height:{_px(b)};background:rgb(0 0 0 / .5)">{glyphs}</div>'
    else:
        bot = (f'<div class="sys" style="bottom:0;height:{_px(b)}"><span class="handle" '
               f'style="bottom:{_px(b / 2 - 2)};width:108px;height:4px;background:{col}"></span></div>')
    return top + bot


def frame(fid, inner, background="var(--t-bg)", clock="12:00", dark_icons=False, device=DEVICE, note=""):
    """One replica frame at the phone's size in dp (1 CSS pixel = 1 dp)."""
    return (f'<div class="rk rf" id="{fid}" data-frame="{fid}" style="width:{_px(device["w"])};height:{_px(device["h"])};background:{background}">'
            f'{inner}{system_bars(clock, dark_icons, device)}</div>')


def dart_hash(text_):
    """GradientFallback's seed (cover_art.dart:338-339): fold(7, a * 31 + b) in Dart's 64-bit integers, which wrap."""
    h = 7
    for ch in text_.encode("utf-16-le")[::2]:
        h = (h * 31 + ch) & 0xFFFFFFFFFFFFFFFF
    if h >= 1 << 63:
        h -= 1 << 64
    return h


def monogram(text_):
    """cover_art.dart:378-393: the first letter or digit of the first two words, upper case."""
    words = [w for w in text_.split() if re.search(r"\w", w)]
    first = [re.search(r"[^\W_]", w).group(0).upper() for w in words[:2]]
    return "".join(first)


def gradient_fallback(label, side, radius, part="cover", src="app/lib/features/common/cover_art.dart:337-376"):
    """GradientFallback: two HSL colours from the label's hash, top-left to bottom-right, and the monogram in Figtree 800 at 0.38 of the side."""
    hues = [158.0, 200.0, 262.0, 320.0, 12.0, 38.0, 96.0, 226.0]
    hue = hues[abs(dart_hash(label.strip())) % 8]
    a = f"hsl({hue:g} 50% 34%)"
    b = f"hsl({(hue + 28) % 360:g} 55% 20%)"
    letters = monogram(label)
    # the letters are a Text: the accessibility tree lists them (the walker's dump of S-17 has content-desc "RT" for "Road trip")
    return (f'<div{_attrs(part=part, src=src)} style="width:{_px(side)};height:{_px(side)};border-radius:{_px(radius)};overflow:hidden;'
            f'background:linear-gradient(to bottom right,{a},{b});display:flex;align-items:center;justify-content:center">'
            f'<span{_attrs(node=letters, src="app/lib/features/common/cover_art.dart:362-371")} '
            # the TextStyle inherits the rest of the page's default style (Material's DefaultTextStyle is bodyMedium), its line height too:
            # the walker's dump measured "RT" 132 dp tall at a font size of 92 dp, which is bodyMedium's 20/14
            f'style="font:800 {_px(side * 0.38)}/{TEXT["bodyMedium"]["height"] / TEXT["bodyMedium"]["size"]:.4f} Figtree;'
            f'letter-spacing:{_px(TEXT["bodyMedium"]["ls"])};color:rgb(255 255 255 / .9)">{_html.escape(letters)}</span></div>')


def rig_cover(album, side, radius=0, part="cover", src=None):
    """The cover file the test server's song carries (docs/requirements/gen/rig/make_music.py:38-46): one colour, the album's initials in
    Arial Bold at 220 of 600 pixels, white, centred."""
    col = RIG["covers"][album]
    letters = "".join(w[0] for w in album.split()[:2])
    return (f'<div{_attrs(part=part, src=src or "docs/requirements/gen/rig/make_music.py:38-46")} style="width:{_px(side)};height:{_px(side)};'
            f'border-radius:{_px(radius)};overflow:hidden;background:{col};display:flex;align-items:center;justify-content:center">'
            f'<span style="font:700 {_px(side * 220 / 600)}/1 Arial,sans-serif;color:rgb(255 255 255)">{letters}</span></div>')


def _read_rig():
    """The test server's library (gen/rig/make_music.py): every name a replica may show, and each album's cover colour."""
    import ast
    path = os.path.join(HERE, "rig", "make_music.py")
    tree = ast.parse(open(path, encoding="utf-8").read())
    lib = colours = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            if node.targets[0].id == "LIB":
                lib = ast.literal_eval(node.value)
            elif node.targets[0].id == "COLOURS":
                colours = ast.literal_eval(node.value)
    names, covers = set(), {}
    for k, ((artist, album, _year, _genre), songs) in enumerate(lib.items()):
        names.update([artist, album, *songs])
        r, g, b = colours[k % len(colours)]
        covers[album] = f"rgb({r} {g} {b})"
    return {"names": names, "covers": covers, "path": "docs/requirements/gen/rig/make_music.py"}


RIG = _read_rig()


_HEX = re.compile(r"(?<![&\w])#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![0-9a-zA-Z])")
_NAMED = re.compile(r"(?:color|background(?:-color)?|border(?:-[a-z]+)?|fill|stroke)\s*:[^;\"]*\b(white|black|red|green|blue|gray|grey|yellow|orange|pink|purple|silver|navy|teal|lime|maroon|olive|aqua|fuchsia)\b", re.I)
_CITE = re.compile(r"((?:app|server|docs|tools)/[\w./-]+\.(?:dart|py|html|js|sh|json|yaml|yml)|[\w-]+\.(?:dart|py)):(\d+)(?:-(\d+))?")


def _resolve(path):
    p = os.path.join(ROOT, path)
    if os.path.exists(p):
        return [p]
    if "/" in path:
        return []
    hits = glob.glob(os.path.join(APP, "lib", "**", path), recursive=True) + glob.glob(os.path.join(ROOT, "server", "**", path), recursive=True)
    return hits


def colour_problems(fragment):
    probs = []
    for m in _HEX.finditer(fragment):
        hx = m.group(1).lower()
        if len(hx) == 3:
            hx = "".join(c * 2 for c in hx)
        if len(hx) == 8:
            hx = hx[:6]
        if hx not in ALLOWED_HEX:
            probs.append(f"colour #{m.group(1)} is not a token")
    if re.search(r"\b(?:rgba?|hsla?)\(", fragment):
        probs.append("a colour written as rgb()/hsl() (use a token variable)")
    for m in _NAMED.finditer(fragment):
        probs.append(f"a named colour '{m.group(1)}' (use a token variable)")
    return probs


def lint_area(A, page_html):
    P = []

    def bad(msg):
        P.append(f"{A.page}: {msg}")

    for m in sorted(set(_REF.findall(page_html))):
        bad(f"@{m}@ names no drawing of the page")
    for did in sorted(set(re.findall(rf"\bD{A.code}-\d+\b", re.sub(r"<(script|style)[^>]*>.*?</\1>", "", page_html, flags=re.S)))):
        if did not in A.drawings:
            bad(f"{did} is named but no drawing has that id")
    P.extend(f"{A.page}: {m}" for m in tag_problems(page_html))
    if "DRAFT · written by an agent on 10 Dec 2026 under D-86" not in page_html:
        bad("the DRAFT banner is missing")
    mine = [s for s, a in AREA_OF.items() if a == A.code]
    for sid in mine:
        if sid not in A.ratings:
            bad(f"{sid}: no rating row")
    for sid, r in A.ratings.items():
        if AREA_OF.get(sid) != A.code:
            bad(f"{sid}: rated here but the coverage page gives it to {AREA_OF.get(sid)}")
        if r["rating"] not in RATINGS:
            bad(f"{sid}: rating {r['rating']} is not one of {list(RATINGS)}")
        for code, ev in r["reasons"]:
            if code not in REASONS:
                bad(f"{sid}: reason {code} is not one of {list(REASONS)}")
            if len(gen._re.sub(r"<[^>]+>", "", ev)) < 25:
                bad(f"{sid}: reason {code} has no evidence written")
        kinds = [t[c].kind for (s2, st), t in A.targets.items() if s2 == sid and st in states_of(sid) for c in ("C", "X") if t[c] is not None]
        if r["rating"] == "KEEP" and any(k == "own" for k in kinds):
            bad(f"{sid}: KEEP means every state of the inventory keeps an existing drawing (or is n/a); this one draws some: KEEP+ or REDESIGN")
        if r["rating"] == "KEEP+" and not any(k in ("old", "req") for k in kinds):
            bad(f"{sid}: KEEP+ keeps an existing drawing for at least one state of the inventory; none is kept: REDESIGN")
        if r["rating"] in ("KEEP+", "REDESIGN") and not r["reasons"]:
            bad(f"{sid}: {r['rating']} needs at least one reason code")
        built = A.built(sid)
        if r.get("built") and len(r["built"][1]) < 20:
            bad(f"{sid}: a built status that differs from the inventory needs its evidence")
        drawn_before = any(OLD_SID.get(k) == sid for k in OLD)
        if r["rating"] == "NEW" and (built or drawn_before):
            bad(f"{sid}: NEW is for a screen that is not built and never drawn")
        if not built and not drawn_before and r["rating"] != "NEW":
            bad(f"{sid}: not built and never drawn, so the rating is NEW")
        if built and r["rating"] in ("KEEP+", "REDESIGN") and not A.changes.get(sid):
            bad(f"{sid}: a built screen rated {r['rating']} needs its changes to the built app written down")
        # states
        for st in states_of(sid):
            t = A.targets.get((sid, st))
            if not t:
                bad(f"{sid}: state '{st}' has no target")
                continue
            if t["C"] is None:
                bad(f"{sid}: state '{st}' has no target at C")
            if needs_x(sid) and t["X"] is None:
                bad(f"{sid}: state '{st}' has no target at X (the screen has a browser form)")
        if needs_x(sid):
            xs = [t["X"] for (s2, _), t in A.targets.items() if s2 == sid and t["X"] is not None]
            if xs and all(x.kind == "na" for x in xs):
                bad(f"{sid}: the screen has a browser form, so at least one state needs an X drawing")
    inv_states = {sid: set(states_of(sid)) for sid in A.ratings}
    for (sid, st), t in A.targets.items():
        if sid not in A.ratings:
            bad(f"{sid}: a state is given for a screen with no rating row")
            continue
        if st not in inv_states[sid] and not t["card"] and not t["need"]:
            bad(f"{sid}: state '{st}' is not in the inventory, so it needs the card that asks for it (or a proposed card)")
        if t["card"] and t["card"] not in REQ_IDS:
            bad(f"{sid}: state '{st}' names {t['card']}, which no page defines")
        if t["need"] and t["need"] not in [n[0] for n in A.needs]:
            bad(f"{sid}: state '{st}' names the proposed card '{t['need']}', which is not under Cards this design needs")
        for cls in ("C", "X"):
            ref = t[cls]
            if ref is None:
                continue
            if ref.kind == "own" and ref.id not in A.drawings:
                bad(f"{sid} '{st}' {cls}: drawing {ref.id} is not on this page")
            if ref.kind == "old":
                classes = OLD.get((ref.file, ref.key, ref.state))
                if not classes or ref.cls not in classes:
                    bad(f"{sid} '{st}' {cls}: old frame {ref.file} {ref.key}/{ref.state} ({ref.cls}) does not exist")
                elif OLD_SID.get((ref.file, ref.key, ref.state)) != sid:
                    bad(f"{sid} '{st}' {cls}: old frame {ref.key}/{ref.state} is labelled {OLD_SID.get((ref.file, ref.key, ref.state))}")
            if ref.kind == "req":
                fig = REQ_DRAWINGS.get(ref.page, {}).get(ref.id)
                if fig is None:
                    bad(f"{sid} '{st}' {cls}: requirement drawing {ref.page}#dr-{ref.id} does not exist")
                else:
                    for pr in colour_problems(fig.split("<figcaption>")[0]):
                        bad(f"{sid} '{st}' {cls}: kept drawing {ref.id} breaks the token rule ({pr}); redraw it here")
            if ref.kind == "na" and len(ref.why) < 25:
                bad(f"{sid} '{st}' {cls}: an n/a needs its reason written")
    used = {t[c].id for t in A.targets.values() for c in ("C", "X") if t[c] is not None and t[c].kind == "own"}
    surf = {d for _, _, ds, _ in A.extra_surfaces for d in ds}
    for did in A.drawings:
        if did not in used and did not in surf:
            bad(f"drawing {did} is the target of no state and of no extra surface")
    # figures on the page
    figs = re.findall(r'<figure class="fig dzfig[^"]*" id="dr-([A-Z]+-\d+)">(.*?)</figure>', page_html, re.S)
    if len(figs) != len(A.drawings):
        bad(f"{len(figs)} drawings on the page, {len(A.drawings)} declared")
    for did, body in figs:
        drawing, _, rest = body.partition("<figcaption>")
        for pr in colour_problems(drawing):
            bad(f"drawing {did}: {pr}")
        if re.search(r"spotify", body, re.I):
            bad(f"drawing {did}: the word Spotify is inside a drawing")
        shown = sorted(set(int(n) for n in re.findall(r'<b class="pin"[^>]*>(\d+)</b>', drawing)))
        listed = []
        for n, item in re.findall(r"<li><b>(\d+)</b>(.*?)</li>", rest, re.S):
            listed.append(int(n))
            ids = gen._re.findall(r"REQ-[A-Z]{2,4}-\d{2}", item)
            if not ids:
                bad(f"drawing {did}: pin {n} names no requirement id")
            for i in ids:
                if i not in REQ_IDS:
                    bad(f"drawing {did}: pin {n} names {i}, which no page defines")
        if shown != sorted(set(listed)):
            bad(f"drawing {did}: pins drawn {shown} differ from pins listed {sorted(set(listed))}")
        if not shown:
            bad(f"drawing {did}: has no pin")
    # references and citations anywhere on the page
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", page_html, flags=re.S)
    for ref in sorted(set(re.findall(r"REQ-[A-Z]{2,4}-\d{2}", text))):
        if ref not in REQ_IDS:
            bad(f"{ref} is named but no page defines it")
    plain = _html.unescape(re.sub(r"<[^>]+>", "", text))
    for m in _CITE.finditer(plain):
        path, a, b = m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))
        hits = _resolve(path)
        if len(hits) != 1:
            bad(f"cited {path}:{a}: {'no such file' if not hits else 'more than one file has that name, give the folder'}")
            continue
        n = sum(1 for _ in open(hits[0], encoding="utf-8", errors="replace"))
        if b > n or a < 1:
            bad(f"cited {path}:{a}{'-' + str(b) if b != a else ''}: the file has {n} lines")
    for sid, items in A.changes.items():
        for cite, words in items:
            if cite and not _resolve(cite.split(":")[0]):
                bad(f"{sid}: change cites {cite}, which does not exist")
    for label_, statement, why, screens in A.needs:
        if re.search(r"REQ-[A-Z]{2,4}-\d{2}", label_):
            bad(f"'{label_}': a proposed card must not look like an existing id")
    for card, area, screen, why in A.deferred:
        if card not in REQ_IDS:
            bad(f"deferred {card} does not exist")
        if area not in AREA_ORDER:
            bad(f"deferred {card} to an unknown area {area}")
    for sid in STATE_OVERRIDES:
        if cell_hash(INV[sid]["states_cell"]) != STATE_OVERRIDES[sid][0] and AREA_OF.get(sid) == A.code:
            bad(f"{sid}: the inventory's states changed since STATE_OVERRIDES was written: read it again")
    return P


HTML_TAGS = {"html", "head", "meta", "title", "link", "body", "main", "div", "p", "a", "h1", "h2", "h3", "span", "b", "i", "em", "code", "strong",
             "small", "br", "ol", "ul", "li", "table", "tr", "th", "td", "figure", "figcaption", "style", "script", "img", "sup",
             "h4", "input", "label", "thead", "tbody"}


def tag_problems(page_html):
    """A word in angle brackets that is not an HTML tag (“<title> by <artist>”) breaks the page: a browser hides everything after a second <title>."""
    P = []
    for t in sorted(set(re.findall(r"<([a-zA-Z][a-zA-Z0-9-]*)", page_html))):
        if t.lower() not in HTML_TAGS:
            P.append(f"<{t}> is not an HTML tag: write &lt;{t}&gt;")
    if len(re.findall(r"<title>", page_html)) != 1:
        P.append("<title> appears more than once: a browser hides the page after the second one; write &lt;title&gt;")
    return P


def check_overrides():
    """Every hand-written state list is tied to the inventory cell it was read from."""
    return [f"STATE_OVERRIDES {sid}: hash {h} differs from the inventory cell's {cell_hash(INV[sid]['states_cell'])}"
            for sid, (h, _) in STATE_OVERRIDES.items() if cell_hash(INV[sid]["states_cell"]) != h]


# ------------------------------------------------------------------ the page of an area
def _reasons_html(r):
    if not r["reasons"]:
        return '<span class="small">none needed</span>'
    return "<br>".join(f'<span class="zn">{c}</span> {ev}' for c, ev in r["reasons"])


def rating_table(A):
    out = ['<div class="tablewrap"><table class="dz-rate"><tr><th>Screen</th><th>Status</th><th>Pictures</th><th>Rating</th><th>Target</th>'
           '<th>Reasons (the fixed list) and evidence</th><th>Changes to the built app</th></tr>']
    for sid, r in A.ratings.items():
        inv = INV[sid]
        sh = shots(sid)
        oldn = sum(1 for k in OLD if OLD_SID.get(k) == sid)
        pics = (f'{len(sh)} screenshot{"s" if len(sh) != 1 else ""}' if sh else "no screenshot") + f'<br>{oldn} old frame{"s" if oldn != 1 else ""}'
        built = "built" if A.built(sid) else "not built"
        if r.get("built"):
            built += f" ({r['built'][1]}; the inventory's Today column says otherwise)"
        chk = f'<br><span class="small">Looked at and not a reason: {r["checked"]}</span>' if r.get("checked") else ""
        nch = len([c for c in A.changes.get(sid, []) if not c[1].startswith("No change")])
        chg = f'<a href="#changes-{sid}">{nch}</a>' if A.changes.get(sid) else str(nch)
        out.append(f'<tr id="rate-{sid}"><td class="id"><a href="#{sid}">{sid}</a><br><span class="small">{_html.escape(inv["name"][:80])}</span></td>'
                   f'<td><span class="small">{built}: <code>{_html.escape(inv["today"][:90])}</code></span></td><td><span class="small">{pics}</span></td>'
                   f'<td><span class="zn">{r["rating"]}</span></td><td><span class="small">{r["target"]}</span></td>'
                   f'<td><span class="small">{_reasons_html(r)}{chk}</span></td><td class="num">{chg}</td></tr>')
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def state_table(A, sid):
    out = ['<div class="tablewrap"><table><tr><th>State</th><th>C · phone, 360 dp</th>' + ("<th>X · browser, 880 dp</th>" if needs_x(sid) else "") + "<th>Note</th></tr>"]
    inv = states_of(sid)
    keys = [st for (s2, st) in A.targets if s2 == sid]
    order = [st for st in inv] + [st for st in keys if st not in inv]
    for st in order:
        t = A.targets.get((sid, st))
        if not t:
            out.append(f'<tr><td>{st}</td><td colspan="3"><span class="pill s-missing">hole</span></td></tr>')
            continue
        name = st if st in inv else f'{st} <span class="small">(from {t["card"] or "proposed: " + t["need"]})</span>'
        c = t["C"].html(A) if t["C"] else '<span class="pill s-missing">hole</span>'
        x = (t["X"].html(A) if t["X"] else '<span class="pill s-missing">hole</span>') if needs_x(sid) else None
        out.append(f"<tr><td>{name}</td><td>{c}</td>" + (f"<td>{x}</td>" if x is not None else "") + f'<td><span class="small">{t["note"] or ""}</span></td></tr>')
    out.append("</table></div>")
    return "\n".join(out) + "\n"


def changes_html(A, sid):
    items = A.changes.get(sid, [])
    if not items:
        return ""
    li = "".join(f"<li>{('<code>' + c + '</code>: ') if c else ''}{w}</li>" for c, w in items)
    return f'<h3 id="changes-{sid}">Changes to the built app ({sid})</h3>\n<ol>{li}</ol>\n'


def needs_table(rows):
    if not rows:
        return "<p>None.</p>\n"
    return gen.table(["Proposed (no id yet)", "Statement, one sentence", "Why the drawing needs it", "Screens"],
                     [(lbl, st, why, ", ".join(sc)) for lbl, st, why, sc in rows])


def render(A, lint_lines=None):
    b = [style_block(), '<div class="dset">\n']
    if A.decided:
        b.append('<h2 id="decided">Decided for you</h2>\n<div class="callout warn"><p><strong>Choices the designs agent made under D-86, with the reason; '
                 'the owner or the lead may overrule any of them.</strong></p><ol>' + "".join(f"<li>{d}</li>" for d in A.decided) + "</ol></div>\n")
    b.append(gen.h2("1. The rating of every screen of the area", "ratings"))
    b.append(gen.p("One row per screen of the inventory that the coverage page gives to this area. The ratings and the reason codes are the fixed lists of "
                   '<a href="design-index.html#codes">the index</a>; a reason always names its evidence (a screenshot of the atlas, a card, a rule, a file and line read on 10 Dec 2026).'))
    b.append(rating_table(A))
    n = 2
    for sid in A.ratings:
        b.append(f'<h2 id="{sid}">{n}. {sid} · {_html.escape(INV[sid]["name"][:110])}</h2>\n')
        n += 1
        r = A.ratings[sid]
        b.append(f'<p><span class="zn">{r["rating"]}</span> {r["target"]}</p>\n')
        b.append(state_table(A, sid))
        figs = []
        for kind, x in A.sections.get(sid, []):
            if kind == "fig":
                figs.append(A.figure_html(x))
            else:
                if figs:
                    b.append(gen.frames(figs))
                    figs = []
                b.append(x)
        if figs:
            b.append(gen.frames(figs))
        b.append(changes_html(A, sid))
    if A.extra_surfaces:
        b.append(gen.h2(f"{n}. Surfaces that have no inventory row", "surfaces"))
        n += 1
        for title, card, dids, words in A.extra_surfaces:
            b.append(gen.h3(f"{title} ({card})"))
            b.append(gen.p(words))
            b.append(gen.frames([A.figure_html(d) for d in dids]))
    if A.control_rows:
        b.append(gen.h2(f"{n}. New controls these drawings add", "controls"))
        n += 1
        b.append(gen.p("Only controls that no area page lists yet; a control that already has a row is named in its pin, not repeated. Where and Takes follow REQ-NFR-18 and 19."))
        b.append(gen.controls(A.control_rows))
    b.append(gen.h2(f"{n}. Cards this design needs", "needs"))
    n += 1
    b.append(gen.p("Behaviours a drawing shows that no card states yet. They are not ids: the lead writes the card (or refuses it) and the drawing follows."))
    b.append(needs_table(A.needs))
    if A.inv_rows:
        b.append(gen.h3("Inventory rows this design needs"))
        b.append(gen.table(["Proposed", "Screen", "Why", "Card"], A.inv_rows))
    if A.deferred:
        b.append(gen.h3("Cards of this area drawn in another area"))
        b.append(gen.table(["Card", "Drawn with", "Screen", "Why"], A.deferred))
    if A.amend:
        b.append(gen.h3("Existing drawings and cards this page contradicts (for the lead)"))
        b.append(gen.table(["What", "Why"], A.amend))
    b.append(gen.h2(f"{n}. The lint", "lint"))
    b.append(gen.p(lint_lines or "Run <code>python gen/design_" + A.code.lower() + ".py</code>; it prints <code>ok</code> or every hole."))
    b.append("</div>\n")
    return "".join(b)


def write(A):
    """Writes the page, then lints the written page; returns the problems (an empty list is a clean page)."""
    body = A.resolve(render(A))
    gen.page(A.page, f"Designs: {A.name} ({A.code})", f"Designs › {A.name}", f"Designs: {A.name}", A.lead, BANNER, body)
    html_ = open(os.path.join(OUT, A.page), encoding="utf-8").read()
    probs = lint_area(A, html_)
    summary = summarise(A)
    line_ = (f"Lint run when this page was written: <strong>{'ok, no hole' if not probs else str(len(probs)) + ' hole(s)'}</strong>. "
             f"{summary['rated']} screens rated; {summary['cells']} state cells required ({summary['c_cells']} at C, {summary['x_cells']} at X), "
             f"{summary['own']} drawn on this page, {summary['kept']} kept from an existing drawing, {summary['na']} n/a with the reason; "
             f"{len(A.drawings)} drawings, {summary['pins']} pins; {summary['changes']} changes to the built app.")
    if probs:
        line_ += "<br>" + "<br>".join(_html.escape(p) for p in probs[:60])
    body = A.resolve(render(A, line_))
    gen.page(A.page, f"Designs: {A.name} ({A.code})", f"Designs › {A.name}", f"Designs: {A.name}", A.lead, BANNER, body)
    return probs


def summarise(A):
    s = collections.Counter()
    s["rated"] = len(A.ratings)
    for sid in A.ratings:
        for st in states_of(sid):
            t = A.targets.get((sid, st))
            for cls in (["C", "X"] if needs_x(sid) else ["C"]):
                s["cells"] += 1
                s[cls.lower() + "_cells"] += 1
                ref = t[cls] if t else None
                if ref is None:
                    s["holes"] += 1
                elif ref.kind == "own":
                    s["own"] += 1
                elif ref.kind in ("old", "req"):
                    s["kept"] += 1
                else:
                    s["na"] += 1
    for (sid, st), t in A.targets.items():
        if t["card"] or t["need"]:
            s["extra_states"] += 1
    s["pins"] = sum(len(d["pins"]) for d in A.drawings.values())
    s["changes"] = sum(1 for items in A.changes.values() for c in items if not c[1].startswith("No change"))
    for r in A.ratings.values():
        s["r_" + r["rating"]] += 1
    s["x_drawings"] = sum(1 for d in A.drawings.values() if d["wide"])
    s["c_drawings"] = sum(1 for d in A.drawings.values() if not d["wide"])
    return s


def main(A):
    import sys
    probs = write(A)
    if probs:
        print(f"{A.page}: {len(probs)} hole(s)")
        for p_ in probs:
            print("  " + p_)
        sys.exit(1)
    s = summarise(A)
    print(f"{A.page}: {s['rated']} screens, {s['cells']} state cells ({s['own']} drawn, {s['kept']} kept, {s['na']} n/a), {len(A.drawings)} drawings")
    print("ok")
