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
PENDING = ["LST", "SRC", "BRW", "ONB", "ACC", "JAM", "SOC", "DLD", "IMP", "SET", "HST", "INS", "REC", "GRP", "VIS", "CLT"]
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
    return ("<style>\n.dset{" + ";".join(v) + "}\n" + _KIT_CSS + "</style>\n")


_KIT_CSS = """
.dset figure.dzfig{margin:0;width:376px}
.dset figure.dzfig.wide{width:896px;max-width:100%}
.dset figure.dzfig figcaption{font-size:13px;color:var(--muted);margin-top:8px}
.dset figure.dzfig figcaption b{color:var(--ink)}
.dset .dph{width:376px;height:812px;display:flex;flex-direction:column;background:var(--t-bg);color:var(--t-on);font-size:13px;border-color:var(--t-outline)}
.dset .dph.short{height:auto}
.dz-sb{height:24px;flex:none;display:flex;justify-content:space-between;padding:4px 14px 0;font-size:11px;color:var(--t-on-muted)}
.dz-body{flex:1;position:relative;overflow:hidden;min-height:0}
.dph.short .dz-body{flex:none}
.dz-nav3{height:48px;flex:none;display:flex;justify-content:space-around;align-items:center;color:var(--t-on-muted);font-size:15px;background:var(--t-bg);position:relative}
.dz-nav3 .lab{position:absolute;right:6px;bottom:2px;font-size:9px;color:var(--t-on-faint)}
.dz-tabs{height:56px;flex:none;display:flex;justify-content:space-around;align-items:center;background:var(--t-bg);color:var(--t-on-muted);font-size:11px;position:relative}
.dz-tabs span{display:flex;flex-direction:column;align-items:center;gap:2px}.dz-tabs b{color:var(--t-on)}
.dz-tabs i{font-style:normal;font-size:16px}
.dz-top{display:flex;align-items:center;gap:8px;padding:6px 12px;min-height:48px;position:relative}
.dz-top .t{flex:1;font-weight:700;font-size:16px}
.dz-top .c{flex:1;text-align:center}.dz-top .ov{font-size:10px;letter-spacing:.08em;color:var(--t-on-muted)}
.dz-ib{width:48px;height:48px;flex:none;display:inline-flex;align-items:center;justify-content:center;font-size:18px;color:var(--t-on);position:relative;border-radius:50%}
.dz-ib.sm{font-size:15px;color:var(--t-on-muted)}
.dz-ib.on{color:var(--t-accent)}.dz-ib.off{color:var(--t-on-faint)}
.dz-cov{display:inline-flex;align-items:center;justify-content:center;font-weight:800;color:var(--t-on);border-radius:4px;flex:none;position:relative}
.dz-cov.t0{background:var(--t-art-0)}.dz-cov.t1{background:var(--t-art-1)}.dz-cov.t2{background:var(--t-art-2)}.dz-cov.t3{background:var(--t-art-3)}
.dz-cov.t4{background:var(--t-art-4)}.dz-cov.t5{background:var(--t-art-5)}.dz-cov.t6{background:var(--t-art-6)}.dz-cov.t7{background:var(--t-art-7)}
.dz-cov.dim{opacity:.45}
.dz-row{display:flex;align-items:center;gap:12px;padding:6px 16px;min-height:56px;position:relative}
.dz-row .tx{flex:1;min-width:0}.dz-row .a{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dz-row .b{font-size:12px;color:var(--t-on-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.dz-row.cur .a{color:var(--t-accent);font-weight:700}.dz-row.grey .a,.dz-row.grey .b{color:var(--t-on-faint)}
.dz-row.lift{background:var(--t-surface-high);box-shadow:0 6px 16px rgb(0 0 0 / .5);border-radius:4px}
.dz-row .end{color:var(--t-on-muted);font-size:16px;width:48px;text-align:center;flex:none}
.dz-h{padding:14px 16px 4px;font-weight:700;font-size:14px;display:flex;justify-content:space-between;align-items:center;position:relative}
.dz-h .act{color:var(--t-accent);font-size:13px;font-weight:700;min-height:48px;display:inline-flex;align-items:center;padding:0 4px}
.dz-sub{padding:0 16px;color:var(--t-on-muted);font-size:12.5px;position:relative}
.dz-card{margin:8px 16px;background:var(--t-surface-high);border-radius:8px;padding:14px 16px;position:relative}
.dz-mini{margin:0 8px 6px;border-radius:8px;overflow:hidden;flex:none;position:relative;background:var(--t-art-0)}
.dz-mini .in{display:flex;align-items:center;gap:12px;height:56px;padding:0 0 0 8px}
.dz-mini .tt{font-weight:700;font-size:13px}.dz-mini .ss{font-size:11.5px;color:var(--t-on-muted)}
.dz-mini .ln{height:2px;background:rgb(255 255 255 / .15)}
.dz-mini .ln i{display:block;height:2px;background:var(--t-on);width:40%}
.dz-mini .ln.wait{background:repeating-linear-gradient(90deg,var(--t-warning) 0 6px,transparent 6px 11px)}.dz-mini .ln.wait i{display:none}
.dz-mini .ss.warn{color:var(--t-warning)}.dz-mini .ss.acc{color:var(--t-accent)}
.dz-strip{display:flex;align-items:center;gap:10px;background:var(--t-surface-high);padding:4px 4px 4px 16px;font-size:12px;flex:none;position:relative}
.dz-strip .ic{color:var(--t-warning)}.dz-strip .tx{flex:1}
.dz-line{display:flex;align-items:center;gap:8px;background:var(--t-surface-high);border-radius:8px;margin:0 8px 6px;padding:0 4px 0 12px;font-size:12.5px;color:var(--t-accent);flex:none;position:relative;min-height:48px}
.dz-line .tx{flex:1}.dz-line .act{font-weight:700;min-height:48px;display:inline-flex;align-items:center;padding:0 10px}
.dz-snack{position:absolute;left:8px;right:8px;bottom:8px;background:var(--t-surface-high);color:var(--t-on);border-radius:6px;padding:12px 14px;font-size:12.5px;display:flex;justify-content:space-between;gap:10px;box-shadow:0 4px 14px rgb(0 0 0 / .5);z-index:3}
.dz-snack .act{color:var(--t-accent);font-weight:700}
.dz-dim{position:absolute;inset:0;background:rgb(0 0 0 / .55);z-index:2}
.dz-sheet{position:absolute;left:0;right:0;bottom:0;background:var(--t-surface);border-radius:20px 20px 0 0;padding:8px 0 6px;z-index:3}
.dz-sheet .grab{width:36px;height:4px;border-radius:2px;background:var(--t-outline);margin:4px auto 8px}
.dz-sheet .st{font-weight:700;font-size:18px;padding:6px 16px 8px}
.dz-opt{display:flex;align-items:center;gap:16px;padding:6px 16px;min-height:52px;font-size:14px;position:relative;box-sizing:border-box}
.dz-opt .ic{width:24px;text-align:center;color:var(--t-on-muted)}.dz-opt.off{color:var(--t-on-faint)}.dz-opt.on{color:var(--t-accent)}
.dz-opt .two{display:flex;flex-direction:column}.dz-opt .two small{font-size:11.5px;color:var(--t-on-muted)}
.dz-np{padding:0 24px;position:relative}
.dz-art{width:312px;height:312px;border-radius:12px;font-size:84px;margin:8px auto}
.dz-tr{display:flex;align-items:center;justify-content:space-between;position:relative;padding:0 0}
.dz-play{width:72px;height:72px;border-radius:50%;background:var(--t-on);color:var(--t-bg);display:inline-flex;align-items:center;justify-content:center;font-size:28px;position:relative;flex:none}
.dz-play.ring{box-shadow:0 0 0 4px var(--t-bg),0 0 0 7px var(--t-on-muted)}
.dz-scrub{height:4px;border-radius:2px;background:var(--t-on-faint);margin:16px 0 6px;position:relative}
.dz-scrub i{position:absolute;left:0;top:0;bottom:0;background:var(--t-on);border-radius:2px}
.dz-scrub b{position:absolute;top:-5px;width:14px;height:14px;border-radius:50%;background:var(--t-on)}
.dz-scrub.wait{background:none;border-top:3px dashed var(--t-warning);height:0}
.dz-scrub.wait i{background:var(--t-warning);top:-3px;height:3px}.dz-scrub.wait b{background:var(--t-bg);border:2px solid var(--t-warning);top:-9px}
.dz-times{display:flex;justify-content:space-between;font-size:11px;color:var(--t-on-muted)}
.dz-lyr{background:var(--t-surface-high);border-radius:8px;height:188px;padding:16px;position:relative;margin-top:16px;overflow:hidden}
.dz-lyr .hd{display:flex;align-items:center;justify-content:space-between;height:28px;font-weight:700;font-size:13px}
.dz-lyr .ln{font-weight:800;font-size:16px;margin-top:6px}.dz-lyr .ln.soft{color:var(--t-on-muted)}
.dz-lyr .note{font-size:15px;color:var(--t-on-muted);margin-top:8px}.dz-lyr .note small{display:block;font-size:12px;margin-top:6px;color:var(--t-on-faint)}
.dz-chip{display:inline-flex;align-items:center;gap:6px;border-radius:999px;background:var(--t-surface-high);padding:0 12px;min-height:32px;font-size:12px;position:relative}
.dz-chip.on{background:var(--t-accent);color:var(--t-on-accent);font-weight:700}
.dz-chip.out{background:none;border:1px solid var(--t-outline)}
.dz-skel{height:18px;border-radius:6px;background:var(--t-surface-high);margin:14px 0}
.dz-tag{font-size:10px;font-weight:700;letter-spacing:.05em;color:var(--t-on-faint);text-transform:uppercase;padding:8px 16px 0}
.dz-label{position:absolute;left:-2px;top:-10px;background:var(--t-surface);color:var(--t-on-muted);font-size:10px;padding:1px 6px;border-radius:4px;z-index:4}
.dz-home{background:var(--t-surface);flex:1;position:relative}
.dz-wdg{background:var(--t-surface-high);border-radius:20px;margin:12px;padding:12px;display:flex;align-items:center;gap:12px;position:relative}
.dz-app{width:56px;height:56px;border-radius:14px;background:var(--t-outline);display:inline-block}
.dset .dzb{width:896px;max-width:100%;border:1px solid var(--t-outline);border-radius:10px;background:var(--t-bg);color:var(--t-on);overflow:hidden;font-size:12.5px;display:flex;flex-direction:column}
.dzb .bar{display:flex;gap:6px;align-items:center;padding:7px 10px;background:var(--t-surface);border-bottom:1px solid var(--t-outline);flex:none}
.dzb .bar i{width:9px;height:9px;border-radius:50%;background:var(--t-outline);display:inline-block}
.dzb .bar .url{margin-left:10px;flex:1;background:var(--t-bg);border-radius:12px;padding:2px 10px;color:var(--t-on-muted);font-size:11px}
.dzb .cols{display:flex;min-height:430px;flex:1}
.dzb .side{width:190px;flex:none;padding:10px 0;border-right:1px solid var(--t-outline);background:var(--t-bg)}
.dzb .side div{padding:7px 16px;color:var(--t-on-muted)}.dzb .side div.on{color:var(--t-on);font-weight:700}
.dzb .main{flex:1;padding:14px 18px;position:relative;min-width:0}
.dzb .panel{width:300px;flex:none;border-left:1px solid var(--t-outline);background:var(--t-surface);padding:12px 0;position:relative}
.dzb .pbar{display:flex;align-items:center;gap:14px;padding:8px 16px;background:var(--t-surface);border-top:1px solid var(--t-outline);min-height:72px;flex:none;position:relative}
.dzb .pbar .tx{width:210px}.dzb .pbar .mid{flex:1;display:flex;flex-direction:column;align-items:center;gap:4px}
.dzb .pbar .ctl{display:flex;gap:14px;align-items:center;font-size:15px}
.dzb .pbar .pp{width:36px;height:36px;border-radius:50%;background:var(--t-on);color:var(--t-bg);display:inline-flex;align-items:center;justify-content:center}
.dzb .pbar .sc{width:100%;max-width:420px;height:4px;border-radius:2px;background:var(--t-on-faint);position:relative}
.dzb .pbar .sc i{position:absolute;left:0;top:0;bottom:0;width:35%;background:var(--t-on);border-radius:2px}
.dzb .pbar .sc.wait{background:repeating-linear-gradient(90deg,var(--t-warning) 0 6px,transparent 6px 11px);height:3px}.dzb .pbar .sc.wait i{display:none}
.dzb .pbar .rt{display:flex;gap:12px;align-items:center;color:var(--t-on-muted);font-size:14px}
.dzb .pop{position:absolute;background:var(--t-surface-high);border-radius:8px;box-shadow:0 8px 24px rgb(0 0 0 / .6);padding:6px 0;z-index:4;width:300px}
.dzb .elsewhere{background:var(--t-accent);color:var(--t-on-accent);font-weight:700;font-size:12px;padding:4px 16px;text-align:right;flex:none}
.dzb .strip{display:flex;gap:10px;align-items:center;background:var(--t-surface-high);padding:6px 16px;font-size:12px;flex:none}
.dzb .strip .ic{color:var(--t-warning)}
.dz-rtl{direction:rtl}
"""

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
def sb():
    return '<div class="dz-sb"><span>9:41</span><span>▴ ◢ ▮</span></div>'


def nav3():
    return '<div class="dz-nav3"><span>◀</span><span>●</span><span>■</span><span class="lab">three-button bar</span></div>'


def tabs(active=0):
    names = [("⌂", "Home"), ("⌕", "Search"), ("▤", "Your Library")]
    return '<div class="dz-tabs">' + "".join(
        (f"<span><i>{i}</i><b>{n}</b></span>" if k == active else f"<span><i>{i}</i>{n}</span>") for k, (i, n) in enumerate(names)) + "</div>"


def dphone(*body, bottom="", tabs_at=None, nav=True, h=None, extra_cls=""):
    """A phone at C: status bar, the page, then the bottom stack (strip, lines, mini player, tab bar) and the three-button bar."""
    st = f' style="height:{h}px"' if h else ""
    t = tabs(tabs_at) if tabs_at is not None else ""
    return (f'<div class="phone dph {extra_cls}"{st}>{sb()}<div class="dz-body">{"".join(body)}</div>{bottom}{t}'
            f'{nav3() if nav else ""}</div>')


def dshort(*body, h=300, nav=False):
    """A cut-off phone for a state that is one card, strip or sheet; the three-button bar is drawn when nav=True."""
    return f'<div class="phone dph short" style="height:{h}px">{sb()}<div class="dz-body" style="height:{h - 24 - (48 if nav else 0) - 16}px">{"".join(body)}</div>{nav3() if nav else ""}</div>'


def cov(label, tint=0, size=48, dim=False, fs=None):
    fs = fs or max(11, size // 3)
    return f'<span class="dz-cov t{tint}{" dim" if dim else ""}" style="width:{size}px;height:{size}px;font-size:{fs}px">{label}</span>'


def trow(a, b="", tint=0, label="SL", end="⋮", cls="", pinhtml="", size=48):
    return (f'<div class="dz-row {cls}">{pinhtml}{cov(label, tint, size)}<div class="tx"><div class="a">{a}</div><div class="b">{b}</div></div>'
            f'<span class="end">{end}</span></div>')


def head(t, act="", pinhtml=""):
    a = f'<span class="act">{act}</span>' if act else ""
    return f'<div class="dz-h">{pinhtml}<span>{t}</span>{a}</div>'


def top(title="", left="‹", right="", center=None, pinhtml=""):
    mid = center if center is not None else f'<span class="t">{title}</span>'
    r = f'<span class="dz-ib">{right}</span>' if right else '<span style="width:48px"></span>'
    return f'<div class="dz-top">{pinhtml}<span class="dz-ib">{left}</span>{mid}{r}</div>'


def mini(title, sub, state="playing", tint=0, pinhtml="", sub_cls="", line="", label=None):
    icon = {"playing": "⏸", "paused": "▶", "buffer": "⏸"}.get(state, "▶")
    ring = ' style="box-shadow:0 0 0 2px var(--t-on-muted);border-radius:50%"' if state == "buffer" else ""
    ln = line or ('<div class="ln wait"><i></i></div>' if state == "waiting" else '<div class="ln"><i></i></div>')
    lab = f'<span class="dz-label">{label}</span>' if label else ""
    return (f'<div class="dz-mini" style="background:var(--t-art-{tint})">{lab}{pinhtml}<div class="in">{cov("SL", tint, 40)}'
            f'<div style="flex:1;min-width:0"><div class="tt">{title}</div><div class="ss {sub_cls}">{sub}</div></div>'
            f'<span class="dz-ib"{ring}>{icon}</span></div>{ln}</div>')


def strip(text, icon="☁", pinhtml=""):
    return f'<div class="dz-strip">{pinhtml}<span class="ic">{icon}</span><span class="tx">{text}</span><span class="dz-ib sm">✕</span></div>'


def line(text, action, icon="◫", pinhtml=""):
    return f'<div class="dz-line">{pinhtml}<span>{icon}</span><span class="tx">{text}</span><span class="act">{action}</span></div>'


def snack(text, action="", pinhtml=""):
    a = f'<span class="act">{action}</span>' if action else ""
    return f'<div class="dz-snack">{pinhtml}<span>{text}</span>{a}</div>'


def dsheet(title, opts, pinhtml="", head_html=""):
    """opts: [(icon, words, cls, pinhtml)]; words may hold '<small>' for a second line."""
    rows = []
    for o in opts:
        icon, words, cls = o[0], o[1], (o[2] if len(o) > 2 else "")
        ph = o[3] if len(o) > 3 else ""
        w = f'<span class="two">{words}</span>' if "<small>" in words else f"<span>{words}</span>"
        rows.append(f'<div class="dz-opt {cls}">{ph}<span class="ic">{icon}</span>{w}</div>')
    t = f'<div class="st">{title}</div>' if title else ""
    return f'<div class="dz-dim"></div><div class="dz-sheet">{pinhtml}<div class="grab"></div>{head_html}{t}{"".join(rows)}</div>'


def chip(t, cls="", pinhtml=""):
    return f'<span class="dz-chip {cls}">{pinhtml}{t}</span>'


def label(t):
    return f'<span class="dz-label">{t}</span>'


def browser(url, main, side_on="", side=("Home", "Search", "Your Library", "—", "Liked Songs", "Road trip", "Late night"), bar="", panel="",
            top_html="", pop=""):
    """A window at X (880 dp): the side list (Z8), the page, an optional panel on the right (Z10), the player bar across the bottom (Z7, Z9)."""
    sd = "".join((f'<div class="on">{n}</div>' if n == side_on else f"<div>{n}</div>") for n in side)
    pn = f'<div class="panel">{panel}</div>' if panel else ""
    return (f'<div class="dzb"><div class="bar"><i></i><i></i><i></i><span class="url">{url}</span></div>{top_html}'
            f'<div class="cols"><div class="side">{sd}</div><div class="main">{main}{pop}</div>{pn}</div>{bar}</div>')


def pbar(title="Dawn Signal", artist="Marlow Park", state="playing", tint=0, pinhtml="", wait=False, extra_right=""):
    pp = "⏸" if state == "playing" else "▶"
    sc = '<div class="sc wait"><i></i></div>' if wait else '<div class="sc"><i></i></div>'
    return (f'<div class="pbar">{pinhtml}<div class="tx" style="display:flex;gap:10px;align-items:center">{cov("SL", tint, 48)}'
            f'<div><div style="font-weight:700">{title}</div><div style="color:var(--t-on-muted);font-size:11.5px">{artist}</div></div>'
            f'<span style="color:var(--t-on-muted)">♡</span></div>'
            f'<div class="mid"><div class="ctl"><span>⤮</span><span>⏮</span><span class="pp">{pp}</span><span>⏭</span><span>⟲</span></div>'
            f'<div style="display:flex;gap:8px;align-items:center;width:100%;justify-content:center;font-size:10.5px;color:var(--t-on-muted)">'
            f'<span>0:04</span>{sc}<span>3:41</span></div></div>'
            f'<div class="rt">{extra_right}<span>♪≡</span><span>☰</span><span>🔈︎ ▬▬</span></div></div>')


# ------------------------------------------------------------------ the lint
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
             "small", "br", "ol", "ul", "li", "table", "tr", "th", "td", "figure", "figcaption", "style", "script", "img", "sup"}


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
    out = ['<div class="tablewrap"><table class="dz-rate"><tr><th>Screen</th><th>Today</th><th>Pictures</th><th>Rating</th><th>Target</th>'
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
