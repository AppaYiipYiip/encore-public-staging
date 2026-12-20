"""The engine of every replica design page (D-87): a Page holds its frames and screens; render() writes the page, lint() checks it.

Each gen/design_<area>.py builds frames with replica_frames.py and makes one Page; gen/replica_check.py measures the frames of every Page in a
browser and writes replica-check.json, which lint() reads (the build never opens a browser). Not named design_*.py: a library.
"""
import hashlib
import html
import json
import os
import re

import design_common as dc
import gen
import replica_frames as rf

CHECK = os.path.join(dc.HERE, "replica-check.json")
CAPS = os.path.join(dc.OUT, "design-captures")

TOL = 4.0   # dp: the 1:1 rule (the lead, 10 Dec 2026)
PIXEL_LOOK = 5.0   # % of the app's pixels off by more than 40: above it the page says to look (words and places can match while a colour does not)

API = dc.DEVICE_API36
A10 = dc.device_of(os.path.join(CAPS, "S-17", "long-top.json"))
WALK = "Encore build 183, the walker's Pixel 3a emulator (Android 10), the rig's test server, 10 Dec 2026"
EMU = "Encore build 183, the Android 16 emulator encore_api36, the rig's test server, 10 Dec 2026 (no dump: taken before the walker's tool)"

# Words a replica may show that are not in the app's code: the test server's library (rig/make_music.py) and what the walker made on it.
DATA_WORDS = set(dc.RIG["names"]) | {"Road trip", "riley", "Sunday drive", "sara", "RT", "SD"}
# Words that are Flutter's own, not the app's: BackButton's tooltip (MaterialLocalizations.backButtonTooltip, English).
SDK_WORDS = {"Back", "Scrim", "Dismiss"}   # BackButton's tooltip; a modal sheet's barrier and drag handle (MaterialLocalizations)


NARROW = 360.0   # dp: the narrowest phone the app supports; every target is also checked at this width (the lead's ruling 1, 10 Dec 2026)


def narrow(dev):
    return dict(dev, w=NARROW, name=dev["name"] + f", drawn {NARROW:g} dp wide")


def F(fid, screen, state, kind, dev, make, capture=None, dump=None, base=None, changes=(), note="", why_differs=""):
    """One frame. make is the frame's builder, make(fid, dev) -> html (a string is accepted for a frame of today only): a target is built a
    second time at 360 dp wide for the visual rules. why_differs is the one sentence the page owes when the picture differs from its capture
    by more than PIXEL_LOOK % (the lead's ruling 4)."""
    html_ = make(fid, dev) if callable(make) else make
    html360 = make(fid + "-360", narrow(dev)) if callable(make) and kind in ("target", "new") else None
    return {"fid": fid, "screen": screen, "state": state, "kind": kind, "dev": dev, "html": html_, "html360": html360, "capture": capture,
            "dump": dump, "base": base, "changes": list(changes), "note": note, "why_differs": why_differs}


def checked(f):
    """How a frame of today was checked: "1:1" only where a node check against a dump exists (it may still fail; the lint says so)."""
    return "node check" if f["dump"] else ("unchecked: capture without a dump" if f["capture"] else "unchecked: no capture")


def kit_hash():
    return hashlib.sha1(dc.kit_css().encode()).hexdigest()[:12]


def frame_hash(f):
    return hashlib.sha1((dc.kit_css() + f["html"] + (f["html360"] or "") + json.dumps(f["changes"], sort_keys=True)).encode()).hexdigest()[:12]


def measure_page(pages):
    """The page replica_check.py opens: the kit and every frame, unzoomed."""
    return ("<!DOCTYPE html><html><head><meta charset=utf-8>" + dc.style_block() + "<style>body{margin:0;background:#888}"
            ".dset{display:flex;flex-wrap:wrap;gap:40px;padding:40px}</style></head><body><div class='dset'>"
            + "".join(f["html"] + (f["html360"] or "") for pg in pages for f in pg.frames) + "</div></body></html>")


# ------------------------------------------------------------------ the lint (no browser: reads replica-check.json)
_NODE = re.compile(r'data-node="([^"]*)"(?:[^>]*?data-src="([^"]*)")?')
_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgb\([^)]*\)|hsl\([^)]*\)")


def _allowed_colours():
    ok = set(dc.RIG["covers"].values()) | {rf.backdrop(a, l) for a in rf.SWATCH for l in (0.30, 0.24)}
    ok |= {"rgb(255 255 255 / .9)", "rgb(255 255 255 / .15)", "rgb(0 0 0 / .35)", "rgb(255 255 255)",
           "rgb(0 0 0 / .54)"}   # the last: Material's modal barrier (Colors.black54), the scrim under a sheet
    return ok


def _strip_sys(h):
    return re.sub(r'<div class="sys".*?</div></div>|<div class="sys"[^>]*>.*?</div>', "", h, flags=re.S)


def lint(pg):
    P = []
    P += dc.kit_problems()
    allowed = _allowed_colours()
    for f in pg.frames:
        h = _strip_sys(f["html"])
        # every colour is a token variable, the app's own rule applied to a cover, or a declared constant of the code
        for c in _COLOUR.findall(h):
            if c not in allowed and not c.startswith("hsl("):
                P.append(f"{f['fid']}: colour {c} is not a token, a cover's colour or a constant the code writes")
        for c in re.findall(r"hsl\([^)]*\)", h):
            if not re.fullmatch(r"hsl\((158|200|262|320|12|38|96|226|186|228|290|348|40|66|124|254) (50|55)% (34|20)%\)", c):
                P.append(f"{f['fid']}: {c} is not one of GradientFallback's colours")
        # every string comes from the code it cites or from the test server's data
        for label, src in re.findall(r'data-node="([^"]*)"[^>]*?data-src="([^"]*)"', h):
            P += [f"{f['fid']}: {m}" for m in _string_problems(html.unescape(label), src, pg)]
        for m in re.finditer(r'<span class="ts-\w+[^"]*"([^>]*)>([^<]+)</span>', h):
            attrs, s = m.group(1), html.unescape(m.group(2))
            src = re.search(r'data-src="([^"]*)"', attrs)
            if not src:
                P.append(f"{f['fid']}: the text {s!r} cites no source")
            else:
                P += [f"{f['fid']}: {x}" for x in _string_problems(s, src.group(1), pg)]
        if f["kind"] == "target" and not f["changes"]:
            P.append(f"{f['fid']}: a target with no change listed")
        if f["kind"] in ("target", "new") and not f["html360"]:
            P.append(f"{f['fid']}: a {f['kind']} frame must be given as a builder, so it can be drawn and checked {NARROW:g} dp wide")
        if f["kind"] == "target" and (f["base"] not in pg.by_id or pg.by_id[f["base"]]["kind"] != "today"):
            P.append(f"{f['fid']}: its base {f['base']} is not a frame of today on this page")
        if f["capture"] and not os.path.exists(os.path.join(dc.OUT, f["capture"])):
            P.append(f"{f['fid']}: capture {f['capture']} is missing")
    # the measurements
    if not os.path.exists(CHECK):
        return P + ["replica-check.json is missing: run gen/replica_check.py"]
    R = json.load(open(CHECK, encoding="utf-8"))
    for f in pg.frames:
        r = R["frames"].get(f["fid"])
        if not r or r["hash"] != frame_hash(f):
            P.append(f"{f['fid']}: changed since it was measured: run gen/replica_check.py")
            continue
        for v in r["visual"]:
            if f["kind"] in ("target", "new") or v["rule"] in ("stand-in", "spill", "placeholder", "nav-icon", "row-actions"):
                P.append(f"{f['fid']}: visual rule {v['rule']}: {v['what']}")
        nc = r.get("nodecheck")
        if nc and (nc["missing"] or nc["extra"] or nc["off"]):
            P.append(f"{f['fid']}: node check {nc['matched']} of {nc['total']}: {len(nc['missing'])} missing, {len(nc['extra'])} extra, "
                     f"{len(nc['off'])} more than {TOL:g} dp off")
        for d in r.get("diff_unlisted") or []:
            P.append(f"{f['fid']}: a difference from its replica no change lists: {d}")
        if f["kind"] in ("target", "new"):
            if "visual_360" not in r:
                P.append(f"{f['fid']}: not checked {NARROW:g} dp wide: run gen/replica_check.py")
            for v in r.get("visual_360") or []:
                P.append(f"{f['fid']} at {NARROW:g} dp: visual rule {v['rule']}: {v['what']}")
        px = r.get("pixels")
        if px and px["off_40"] > PIXEL_LOOK and not f["why_differs"]:
            P.append(f"{f['fid']}: {px['off_40']:g}% of its pixels differ from the capture: the page owes one sentence why (why_differs)")
    return P + coverage(pg)


def coverage(pg):
    """Every inventory state of every screen of the page has frames, or n/a with its reason; every screen of the area is on the page.
    While the area is still pending (design_common.PENDING), what is owed is listed on the page and does not fail the build."""
    P = []
    if pg.area:
        for sid, a in dc.AREA_OF.items():
            if a == pg.area and sid not in pg.screens:
                P.append(f"{sid}: a screen of {pg.area} with no rating on this page")
    for sid, S in pg.screens.items():
        if sid not in dc.INV:
            P.append(f"{sid}: not in the inventory")
            continue
        for st in dc.states_of(sid):
            v = S["states"].get(st)
            if v is None:
                P.append(f"{sid}: inventory state {st!r} has no frame and no n/a reason")
            elif isinstance(v, str) and not v.startswith("n/a: "):
                P.append(f"{sid}: state {st!r}: a reason must start with 'n/a: '")
        for st, v in S["states"].items():
            if isinstance(v, str):
                continue
            for x in v:
                if x not in pg.by_id:
                    P.append(f"{sid}, {st}: frame {x} does not exist")
                elif pg.by_id[x]["screen"] != sid:
                    P.append(f"{sid}, {st}: frame {x} belongs to {pg.by_id[x]['screen']}")
            if not any(pg.by_id.get(x, {}).get("kind") == "today" for x in v) and not any(pg.by_id.get(x, {}).get("kind") == "new" for x in v):
                P.append(f"{sid}, {st}: no frame of today (a target is drawn beside the replica it changes)")
    placed = {x for S in pg.screens.values() for v in S["states"].values() if not isinstance(v, str) for x in v}
    for f in pg.frames:
        if f["fid"] not in placed:
            P.append(f"{f['fid']}: in no state of any screen")
    return P


def owed(pg):
    return coverage(pg) if pg.area in dc.PENDING else []


def _lint_fails(pg):
    """What fails the build: everything lint() finds, less the coverage still owed by an area that is pending."""
    o = set(owed(pg))
    return [p for p in lint(pg) if p not in o]


def _string_problems(s, src, pg):
    """A string is the code's own (every word of it is in the cited lines, or is data of the test server), or it fails."""
    if src.startswith("(the change"):
        src = ""
    words = set()
    for m in dc._CITE.finditer(src):
        hits = dc._resolve(m.group(1))
        if len(hits) != 1:
            return [f"{src}: the cited file does not exist, or the name is not one file"]
        path = hits[0]
        lines = open(path, encoding="utf-8").read().split("\n")
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        if b > len(lines):
            return [f"{src}: line {b} is past the end of the file"]
        words |= set(re.findall(r"[A-Za-z]+", " ".join(lines[a - 1:b])))
    data = set()
    for d in DATA_WORDS | pg.data_words | (SDK_WORDS if "Flutter" in src else set()):
        data |= set(re.findall(r"[A-Za-z]+", d))
    left = [w for w in re.findall(r"[A-Za-z]+", s) if w not in words and w not in data and not re.fullmatch(r"\d+|min|songs?", w)]
    return [f"{s!r}: {', '.join(sorted(set(left)))} not in {src or 'any cited line'} nor in the test server's data"] if left else []


# ------------------------------------------------------------------ the page
def _css():
    return """<style>
.dset > input[name=dmode]{position:absolute;opacity:0;pointer-events:none}
.dset .pmode{display:flex;gap:10px;align-items:center;margin:8px 0 16px;font-size:14px}
.dset .pmode label{border:1px solid var(--line);border-radius:999px;padding:6px 14px;cursor:pointer}
#dm-today:checked ~ .pmode label[for=dm-today], #dm-target:checked ~ .pmode label[for=dm-target]{background:var(--ink);color:var(--paper)}
.dset .trio{display:flex;gap:18px;align-items:flex-start;flex-wrap:wrap;margin:10px 0 26px}
.dset .cell{zoom:.72;position:relative}
.dset .cell h4{margin:0 0 6px;font-size:16px}
.dset .cell .capimg{display:block;border:1px solid var(--line)}
.dset .cell .ovimg{position:absolute;left:0;top:0;opacity:.5;display:none;pointer-events:none;z-index:20}
.dset .stblock .ovt:checked ~ .trio .ovimg{display:block}
.dset .nocap{border:1px dashed var(--line);display:flex;align-items:center;justify-content:center;text-align:center;padding:20px;font-size:18px;color:var(--muted)}
#dm-target:checked ~ .pilot .only-today{display:none}
#dm-today:checked ~ .pilot .only-target{display:none}
.dset .score{font-size:13px;margin:4px 0}
</style>"""


_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def captured(capture):
    """The date of a capture, from its sidecar .json line ("... 2026-12-10"): "captured 10 Dec 2026", or "" when there is none."""
    if not capture:
        return ""
    side = os.path.splitext(os.path.join(dc.OUT, capture))[0] + ".json"
    if not os.path.exists(side):
        return ""
    m = re.search(r"\b(20\d\d)-(\d\d)-(\d\d)\b", json.load(open(side, encoding="utf-8")).get("line", ""))
    if not m:
        return ""
    return f"captured {int(m.group(3))} {_MONTHS[int(m.group(2)) - 1]} {m.group(1)}"


def _frame_cell(f, R):
    r = (R.get("frames") or {}).get(f["fid"], {})
    nc = r.get("nodecheck")
    score = (f'node check: {nc["matched"]} of {nc["total"]} nodes within {TOL:g} dp' if nc else
             (checked(f) if f["kind"] == "today" else f'{f["kind"]}: visual rules at {f["dev"]["w"]:.1f} and {NARROW:g} dp'))
    px = r.get("pixels")
    if px:
        flag = " <b>(look: the picture differs, see the note)</b>" if px["off_40"] > PIXEL_LOOK else ""
        score += f'; pixels off by more than 40: {px["off_40"]:g}%{flag}' 
    head = {"today": "As built (replica of a capture, dated)", "target": "Target", "new": "New (not built)"}[f["kind"]]
    cap_date = captured(f["capture"]) if f["kind"] == "today" else ""
    if cap_date:
        head += f' · {cap_date}'
    ov = (f'<img class="ovimg" src="{f["capture"]}" width="{f["dev"]["w"]:.2f}" height="{f["dev"]["h"]:.2f}" alt="">' if f["capture"] else "")
    return (f'<div class="cell"><h4>{head} <code>{f["fid"]}</code></h4><p class="score">{score}</p>'
            f'<div style="position:relative">{f["html"]}{ov}</div></div>')


def render(pg):
    R = json.load(open(CHECK, encoding="utf-8")) if os.path.exists(CHECK) else {"frames": {}}
    b = [dc.style_block(), _css(), '<div class="dset">\n']
    b.append('<input type="radio" name="dmode" id="dm-today" checked><input type="radio" name="dmode" id="dm-target">'
             '<div class="pmode"><label for="dm-today"><b>As built</b>: the capture beside its replica</label>'
             '<label for="dm-target"><b>Target</b>: the replica beside the target</label></div>\n')
    b.append('<div class="pilot">')
    b.append(gen.h2("What this page is", "what"))
    b.append(gen.ul([
        "A <b>replica</b> is the app's screen rebuilt from its Dart code with the app's own font, icons, text styles, colours and sizes; each "
        "element names the file and line it comes from. Click an element's outline to follow a tap where the frame it leads to exists.",
        f"The <b>node check</b>: every element the phone's accessibility tree lists (the walker's uiautomator dump) must be in the replica with the "
        f"same words and the same place within {TOL:g} dp, and the replica may list nothing the dump does not. A capture with no dump has no score.",
        "A <b>target</b> is the replica with only the changes listed under it; the lint fails on any other difference.",
        "Tick <i>overlay</i> under a state to lay the capture over the replica at half strength. Each frame also gives the share of the app's "
        f"pixels that differ from the capture by more than 40 in a colour channel: words and places can match while a colour does not, so above "
        f"{PIXEL_LOOK:g}% the page says to look.",
        "Where the look comes from (D-87; the owner asked whether the older design files can be the starting point): the look of a built screen "
        "always comes from a capture of the real app; the older design files (docs/design/directions) are used only for screens that are not "
        "built, as input for their states and words, checked against the cards and redrawn in this kit.",
        f"The phone of each frame is the capture's: {html.escape(A10['name'])} ({A10['w']:.1f} x {A10['h']:.1f} dp) for the walker's captures, "
        f"{html.escape(API['name'])} ({API['w']:.1f} x {API['h']:.1f} dp) for the first three captures (no dump). A check within 4 dp needs the "
        f"capture's own width; every target and every new drawing is drawn a second time {NARROW:g} dp wide, the narrowest phone the app supports, "
        "and the visual rules run on it too (the lead's ruling, 10 Dec 2026).",
        "A frame marked <i>unchecked: no capture</i> is built from the code alone and counted as such; “1:1” is claimed only where a node "
        "check against the walker's dump passed.",
    ]))
    for sid, S in pg.screens.items():
        inv = dc.INV[sid]
        b.append(gen.h2(f"{sid} · {html.escape(inv['name'][:90])}", sid))
        b.append(gen.table(["Rating", "Reasons"], [(f'<span class="zn">{S["rating"]}</span>',
                                                    "<br>".join(f'<span class="zn">{c}</span> {html.escape(w)}' for c, w in S["reasons"]))]))
        rows = []
        inv_states = dc.states_of(sid)
        for st in inv_states + [k for k in S["states"] if k not in inv_states]:
            v = S["states"].get(st)
            name = html.escape(st) + ("" if st in inv_states else " (not an inventory state)")
            if v is None:
                rows.append((name, "—", "none (the lint fails)"))
            elif isinstance(v, str):
                rows.append((name, html.escape(v), "—"))
            else:
                fr = [pg.by_id[x] for x in v if x in pg.by_id]
                how = "; ".join(sorted({checked(x) for x in fr if x["kind"] == "today"} | ({"new: not built"} if any(x["kind"] == "new" for x in fr) else set())))
                rows.append((name, how, ", ".join(f'<a href="#{x["fid"]}">{x["fid"]}</a>' for x in fr)))
        b.append(gen.table(["State", "How the drawing is checked", "Frames"], rows))
        for st, v in S["states"].items():
            if isinstance(v, str):
                continue
            fr = [pg.by_id[x] for x in v if x in pg.by_id]
            for today in [x for x in fr if x["kind"] in ("today", "new")]:
                target = next((x for x in fr if x["kind"] == "target" and x["base"] == today["fid"]), None)
                b.append(gen.h3(f"{sid}, {html.escape(st)}" + ("" if len([x for x in fr if x["kind"] in ("today", "new")]) == 1 else f" ({today['fid']})")))
                cap_word = (f" Capture: {WALK if today['dev'] is A10 or today['dev'].get('name') == A10['name'] else EMU}." if today["capture"] else "")
                b.append(gen.p(html.escape(today["note"]) + cap_word
                               + (f" <b>Why the picture differs:</b> {html.escape(today['why_differs'])}" if today["why_differs"] else "")))
                ov_id = "ov-" + today["fid"]
                b.append('<div class="stblock">' + (f'<input type="checkbox" class="ovt" id="{ov_id}"><label for="{ov_id}"> overlay the capture at 50%</label>'
                                                    if today["capture"] else ""))
                if today["kind"] == "new":
                    cap = (f'<div class="cell only-today"><h4>Capture</h4><div class="nocap" style="width:{today["dev"]["w"]:.0f}px;height:300px">'
                           "Not built: there is nothing to capture. The drawing is new, from the cards (and the older design files where they "
                           "drew this state), in the replica kit.</div></div>")
                elif today["capture"]:
                    cap = (f'<div class="cell only-today"><h4>Capture</h4><p class="score"><a href="{today["capture"]}">{today["capture"]}</a></p>'
                           f'<img class="capimg" src="{today["capture"]}" width="{today["dev"]["w"]:.2f}" height="{today["dev"]["h"]:.2f}" alt="capture"></div>')
                else:
                    cap = (f'<div class="cell only-today"><h4>Capture</h4><div class="nocap" style="width:{today["dev"]["w"]:.0f}px;height:300px">'
                           "Unchecked: no capture of this state yet. The replica is built from the code only.</div></div>")
                tgt = (f'<div class="only-target">{_frame_cell(target, R)}</div>' if target else
                       f'<div class="cell only-target"><h4>Target</h4><div class="nocap" style="width:{today["dev"]["w"]:.0f}px;height:300px">'
                       + ("The new drawing is the target." if today["kind"] == "new" else "No change listed: the target is the replica as it stands.")
                       + "</div></div>")
                b.append(f'<div class="trio">{cap}{_frame_cell(today, R)}{tgt}</div></div>')
                if target:
                    b.append(gen.table(["Change to the built app", "Why"], [(html.escape(c["what"]), html.escape(c["why"])) for c in target["changes"]]))
    if pg.findings:
        b.append(gen.h2("Findings for the lead", "findings"))
        b.append(gen.table(["Finding", "Evidence"], [(html.escape(x), html.escape(y)) for x, y in pg.findings]))
    probs = _lint_fails(pg)
    still = owed(pg)
    if still:
        b.append(gen.h2("Still owed (the area is being rolled out)", "owed"))
        b.append(gen.p(f"{len(still)} item(s): the area stays pending until none is left. " + "<br>".join(html.escape(p) for p in still)))
    b.append(gen.h2("Lint result", "result"))
    b.append(gen.p("ok: no hole." if not probs else "<br>".join(html.escape(p) for p in probs)))
    b.append("</div></div>\n")
    return "".join(b), probs


def write(pg):
    body, probs = render(pg)
    gen.page(pg.page, pg.title, "Designs", pg.h1, pg.lead, dc.BANNER, body)
    probs += [f"{pg.page}: {m}" for m in dc.tag_problems(open(os.path.join(dc.OUT, pg.page), encoding="utf-8").read())]
    return probs


class Page:
    """One design page: its file, its words, its frames (made with F) and its screens (rating, reasons, state -> frame ids)."""

    def __init__(self, page, title, h1, lead, frames, screens, data_words=(), findings=(), area=None):
        self.page, self.title, self.h1, self.lead, self.area = page, title, h1, lead, area
        self.frames, self.screens = frames, screens
        self.by_id = {f["fid"]: f for f in frames}
        self.data_words = set(data_words)
        self.findings = list(findings)

    def lint(self):
        return _lint_fails(self)

    def write(self):
        return write(self)

    def main(self):
        import sys
        probs = self.write()
        if probs:
            print(f"{len(probs)} hole(s)")
            for p in probs:
                print("  " + p)
            sys.exit(1)
        print(f"{self.page}: {len(self.frames)} frames ({sum(f['kind'] == 'target' for f in self.frames)} targets)")
        print("ok")
