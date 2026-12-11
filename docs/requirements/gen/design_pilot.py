"""design-pilot.html: the replica pilot (D-87): the playlist page (S-17) and Now playing (S-31) as 1:1 replicas of build 183, and one
redesigned state of each.

    python design_pilot.py      (from gen/): writes the page and runs its lint; exit 1 on any hole
    python replica_check.py     (from gen/, by hand; needs Playwright and Edge): measures every frame in a browser, compares it with
                                the capture's dump, the target with its replica, runs the visual rules; writes gen/replica-check.json

The build never opens a browser: this page's lint reads replica-check.json and fails when it is stale (a frame changed since it was
measured) or when a measured rule fails. What is checked is written on the page.
"""
import hashlib
import html
import json
import os
import re
import sys

import design_common as dc
import gen
import replica_frames as rf

PAGE = "design-pilot.html"
CHECK = os.path.join(dc.HERE, "replica-check.json")
CAPS = os.path.join(dc.OUT, "design-captures")
TOL = 4.0   # dp: the 1:1 rule (the lead, 10 Dec 2026)
PIXEL_LOOK = 5.0   # % of the app's pixels off by more than 40: above it the page says to look (words and places can match while a colour does not)

API = dc.DEVICE_API36
A10 = dc.device_of(os.path.join(CAPS, "S-17", "long-top.json"))
WALK = "Encore build 183, the walker's Pixel 3a emulator (Android 10), the rig's test server, 10 Dec 2026"
EMU = "Encore build 183, the Android 16 emulator encore_api36, the rig's test server, 10 Dec 2026 (no dump: taken before the walker's tool)"
ROAD_TRIP = [("Salt Wind", "Quiet Harbor", "Low Tide", True), ("Old Pier", "Quiet Harbor", "Low Tide", True),
             ("Gulls at Six", "Quiet Harbor", "Low Tide", True), ("Net and Rope", "Quiet Harbor", "Low Tide", True)]
# The order of the covers in the mosaic is the playlist's (most songs first, then first seen: MosaicLayout.pickCovers); the walker's
# capture shows it, and MosaicLayout.compute puts the five tiles where the capture has them.
ROAD_TRIP_COVERS = ["Slow Light", "Night Market", "Low Tide", "Paper Boats", "Salt and Cedar"]
MINI = ("Dawn Signal", "Marlow Park", "Slow Light", False, 0.73)   # the walker's mini player: the dump's progress bar says 73

# Words a replica may show that are not in the app's code: the test server's library (rig/make_music.py) and what the walker made on it.
DATA_WORDS = set(dc.RIG["names"]) | {"Road trip", "riley", "Sunday drive", "sara", "RT", "SD"}
# Words that are Flutter's own, not the app's: BackButton's tooltip (MaterialLocalizations.backButtonTooltip, English).
SDK_WORDS = {"Back"}


def F(fid, screen, state, kind, dev, html_, capture=None, dump=None, base=None, changes=(), note="", taps=()):
    return {"fid": fid, "screen": screen, "state": state, "kind": kind, "dev": dev, "html": html_, "capture": capture, "dump": dump,
            "base": base, "changes": list(changes), "note": note}


def _frames():
    out = []
    # ---- S-17
    tap17 = {"mini": "f-S-31-playing"}
    out.append(F("f-S-17-empty", "S-17", "E", "today", A10,
                 rf.playlist("f-S-17-empty", A10, "Road trip", "riley", "empty", "2:27", playing=MINI, tap=tap17),
                 capture="design-captures/S-17/empty-with-mini-player.png", dump="design-captures/S-17/empty-with-mini-player.xml",
                 note="A playlist the person just made: no songs yet. The capture's generated cover is almost black (rgb 20 20 22) with grey letters, "
                      "where the code draws a green gradient (GradientFallback, hue 96 for this name); the Android 16 capture of the same state "
                      "(design-assets/captures/S-17--emu-playlist-empty.webp) draws the gradient. Not explained yet: see the report."))
    out.append(F("f-S-17-loaded", "S-17", "loaded", "today", A10,
                 rf.playlist("f-S-17-loaded", A10, "Road trip", "riley", "loaded", "2:30", songs=ROAD_TRIP, count=23, minutes=5,
                             albums_for_mosaic=ROAD_TRIP_COVERS, playing=MINI, tap=tap17),
                 capture="design-captures/S-17/long-top.png", dump="design-captures/S-17/long-top.xml",
                 note="23 songs: Low Tide's four downloaded (the tick), then 19 not downloaded."))
    out.append(F("f-S-17-loading", "S-17", "L (songs not on the phone yet)", "today", A10,
                 rf.playlist("f-S-17-loading", A10, "Road trip", "riley", "loading", "2:30", count=23, playing=MINI, tap=tap17),
                 note="No capture: built from the code (detail_screens.dart:481-502). The walker could not hold the page in this state."))
    out.append(F("t-S-17-loading", "S-17", "L (songs not on the phone yet)", "target", A10,
                 rf.playlist("t-S-17-loading", A10, "Road trip", "riley", "skeleton", "2:30", count=23, playing=MINI, tap=tap17),
                 base="f-S-17-loading",
                 changes=[{"parts_removed": ["spinner"], "parts_added": ["placeholder-rows"],
                           "what": "The spinner under the header becomes rows of the real row height with no words, as many as fit (at most 8).",
                           "why": "WRONG: REQ-PLY-08 (Today WRONG: one spinner, detail_screens.dart:498-501)."}]))
    # ---- S-31
    tap31 = {}
    out.append(F("f-S-31-paused", "S-31", "paused", "today", API,
                 rf.now_playing("f-S-31-paused", API, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56", tap=tap31),
                 capture="design-assets/captures/S-31--emu-now-playing.webp",
                 note="The last song of the queue, at its start: Next is greyed. No lyrics for this song."))
    out.append(F("f-S-31-playing", "S-31", "playing", "today", API,
                 rf.now_playing("f-S-31-playing", API, "Dawn Signal", "Marlow Park", "Slow Light", "0:04", "0:14", 4 / 14, True, False, True, "8:57", tap=tap31),
                 capture="design-assets/captures/S-31--emu-now-playing-playing-and-liked.webp",
                 note="The capture's file name says liked; the picture shows the heart empty, so the replica draws it empty."))
    out.append(F("t-S-31-paused", "S-31", "paused", "target", API,
                 rf.now_playing("t-S-31-paused", API, "Blue Static", "Marlow Park", "Slow Light", "0:00", "0:14", 0.0, False, False, False, "8:56",
                                artist_tap_48=True, tap=tap31),
                 base="f-S-31-paused",
                 changes=[{"nodes_resized": ["Marlow Park"], "nodes_moved": ["Add to Liked Songs"], "shift": {"below": "Marlow Park", "dy": 26},
                           "what": "The artist's name becomes a 48 dp tap target (the name is centred in it, 13 dp lower than today); the title "
                                   "row is 26 dp taller, so the heart, centred on it, sits 13 dp lower, and everything under the row moves down "
                                   "26 dp: on this phone the Lyrics card peeks 26 dp less.",
                           "why": "RULE: 48 dp tap targets (03-design-method). Today the tap target is the name's own 22 dp line "
                                  "(now_playing_screen.dart:360-391: an InkWell round the Text)."}]))
    return out


FRAMES = _frames()
BY_ID = {f["fid"]: f for f in FRAMES}
SCREENS = {
    "S-17": {"rating": "KEEP+", "reasons": [("WRONG", "REQ-PLY-08: the songs-loading state is one spinner (detail_screens.dart:498-501).")],
             "states": {"E": ["f-S-17-empty"], "loaded": ["f-S-17-loaded"], "L (songs not on the phone yet)": ["f-S-17-loading", "t-S-17-loading"]}},
    "S-31": {"rating": "KEEP+", "reasons": [("RULE", "The artist's name is a 22 dp tap target (now_playing_screen.dart:360-391).")],
             "states": {"paused": ["f-S-31-paused", "t-S-31-paused"], "playing": ["f-S-31-playing"]}},
}


def kit_hash():
    return hashlib.sha1(dc.kit_css().encode()).hexdigest()[:12]


def frame_hash(f):
    return hashlib.sha1((dc.kit_css() + f["html"] + json.dumps(f["changes"], sort_keys=True)).encode()).hexdigest()[:12]


def measure_page():
    """The page replica_check.py opens: the kit and every frame, unzoomed."""
    return ("<!DOCTYPE html><html><head><meta charset=utf-8>" + dc.style_block() + "<style>body{margin:0;background:#888}"
            ".dset{display:flex;flex-wrap:wrap;gap:40px;padding:40px}</style></head><body><div class='dset'>"
            + "".join(f["html"] for f in FRAMES) + "</div></body></html>")


# ------------------------------------------------------------------ the lint (no browser: reads replica-check.json)
_NODE = re.compile(r'data-node="([^"]*)"(?:[^>]*?data-src="([^"]*)")?')
_COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgb\([^)]*\)|hsl\([^)]*\)")


def _allowed_colours():
    ok = set(dc.RIG["covers"].values()) | {rf.backdrop(a, l) for a in rf.SWATCH for l in (0.30, 0.24)}
    ok |= {"rgb(255 255 255 / .9)", "rgb(255 255 255 / .15)", "rgb(0 0 0 / .35)", "rgb(255 255 255)"}
    return ok


def _strip_sys(h):
    return re.sub(r'<div class="sys".*?</div></div>|<div class="sys"[^>]*>.*?</div>', "", h, flags=re.S)


def lint():
    P = []
    P += dc.kit_problems()
    allowed = _allowed_colours()
    for f in FRAMES:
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
            P += [f"{f['fid']}: {m}" for m in _string_problems(html.unescape(label), src)]
        for m in re.finditer(r'<span class="ts-\w+[^"]*"([^>]*)>([^<]+)</span>', h):
            attrs, s = m.group(1), html.unescape(m.group(2))
            src = re.search(r'data-src="([^"]*)"', attrs)
            if not src:
                P.append(f"{f['fid']}: the text {s!r} cites no source")
            else:
                P += [f"{f['fid']}: {x}" for x in _string_problems(s, src.group(1))]
        if f["kind"] == "target" and not f["changes"]:
            P.append(f"{f['fid']}: a target with no change listed")
        if f["capture"] and not os.path.exists(os.path.join(dc.OUT, f["capture"])):
            P.append(f"{f['fid']}: capture {f['capture']} is missing")
    # the measurements
    if not os.path.exists(CHECK):
        return P + ["replica-check.json is missing: run gen/replica_check.py"]
    R = json.load(open(CHECK, encoding="utf-8"))
    for f in FRAMES:
        r = R["frames"].get(f["fid"])
        if not r or r["hash"] != frame_hash(f):
            P.append(f"{f['fid']}: changed since it was measured: run gen/replica_check.py")
            continue
        for v in r["visual"]:
            if f["kind"] == "target" or v["rule"] in ("stand-in", "spill", "placeholder", "nav-icon", "row-actions"):
                P.append(f"{f['fid']}: visual rule {v['rule']}: {v['what']}")
        nc = r.get("nodecheck")
        if nc and (nc["missing"] or nc["extra"] or nc["off"]):
            P.append(f"{f['fid']}: node check {nc['matched']} of {nc['total']}: {len(nc['missing'])} missing, {len(nc['extra'])} extra, "
                     f"{len(nc['off'])} more than {TOL:g} dp off")
        for d in r.get("diff_unlisted") or []:
            P.append(f"{f['fid']}: a difference from its replica no change lists: {d}")
    return P


def _string_problems(s, src):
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
    for d in DATA_WORDS | (SDK_WORDS if "Flutter" in src else set()):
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


def _frame_cell(f, R):
    r = (R.get("frames") or {}).get(f["fid"], {})
    nc = r.get("nodecheck")
    score = (f'node check: {nc["matched"]} of {nc["total"]} nodes within {TOL:g} dp' if nc else
             ("node check: no dump for this capture" if f["capture"] else "node check: no capture"))
    px = r.get("pixels")
    if px:
        flag = " <b>(look: the picture differs, see the note)</b>" if px["off_40"] > PIXEL_LOOK else ""
        score += f'; pixels off by more than 40: {px["off_40"]:g}%{flag}' 
    head = "Today (replica)" if f["kind"] == "today" else "Target"
    ov = (f'<img class="ovimg" src="{f["capture"]}" width="{f["dev"]["w"]:.2f}" height="{f["dev"]["h"]:.2f}" alt="">' if f["capture"] else "")
    return (f'<div class="cell"><h4>{head} <code>{f["fid"]}</code></h4><p class="score">{score}</p>'
            f'<div style="position:relative">{f["html"]}{ov}</div></div>')


def render():
    R = json.load(open(CHECK, encoding="utf-8")) if os.path.exists(CHECK) else {"frames": {}}
    b = [dc.style_block(), _css(), '<div class="dset">\n']
    b.append('<input type="radio" name="dmode" id="dm-today" checked><input type="radio" name="dmode" id="dm-target">'
             '<div class="pmode"><label for="dm-today"><b>Today</b>: the capture beside its replica</label>'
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
        f"{html.escape(API['name'])} ({API['w']:.1f} x {API['h']:.1f} dp) for the first three. Not 360 dp: a check within 4 dp needs the capture's own width.",
    ]))
    for sid, S in SCREENS.items():
        inv = dc.INV[sid]
        b.append(gen.h2(f"{sid} · {html.escape(inv['name'][:90])}", sid))
        b.append(gen.table(["Rating", "Reasons"], [(f'<span class="zn">{S["rating"]}</span>',
                                                    "<br>".join(f'<span class="zn">{c}</span> {html.escape(w)}' for c, w in S["reasons"]))]))
        rows = []
        for st in dc.states_of(sid):
            hit = next((k for k in S["states"] if k == st or k.split(" ")[0] == st), None)
            if hit:
                fr = [BY_ID[x] for x in S["states"][hit]]
                src = "capture" if any(x["capture"] for x in fr) else "code only (no capture)"
                rows.append((html.escape(st), src, ", ".join(f'<a href="#{x["fid"]}">{x["fid"]}</a>' for x in fr)))
            else:
                rows.append((html.escape(st), "awaiting capture", "—"))
        for k in S["states"]:
            if not any(k == st or k.split(" ")[0] == st for st in dc.states_of(sid)):
                fr = [BY_ID[x] for x in S["states"][k]]
                rows.append((html.escape(k) + " (not an inventory state)", "capture" if any(x["capture"] for x in fr) else "code only",
                             ", ".join(f'<a href="#{x["fid"]}">{x["fid"]}</a>' for x in fr)))
        b.append(gen.table(["State (inventory)", "Source of the drawing", "Frames"], rows))
        for st, fids in S["states"].items():
            fr = [BY_ID[x] for x in fids]
            today = next(x for x in fr if x["kind"] == "today")
            target = next((x for x in fr if x["kind"] == "target"), None)
            b.append(gen.h3(f"{sid}, {html.escape(st)}"))
            b.append(gen.p(html.escape(today["note"]) + (f" Capture: {WALK if today['dev'] is A10 else EMU}." if today["capture"] else "")))
            ov_id = "ov-" + today["fid"]
            b.append('<div class="stblock">' + (f'<input type="checkbox" class="ovt" id="{ov_id}"><label for="{ov_id}"> overlay the capture at 50%</label>'
                                                if today["capture"] else ""))
            cap = (f'<div class="cell only-today"><h4>Capture</h4><p class="score"><a href="{today["capture"]}">{today["capture"]}</a></p>'
                   f'<img class="capimg" src="{today["capture"]}" width="{today["dev"]["w"]:.2f}" height="{today["dev"]["h"]:.2f}" alt="capture"></div>'
                   if today["capture"] else
                   f'<div class="cell only-today"><h4>Capture</h4><div class="nocap" style="width:{today["dev"]["w"]:.0f}px;height:300px">'
                   "No capture of this state yet: the replica is built from the code only.</div></div>")
            tgt = (f'<div class="only-target">{_frame_cell(target, R)}</div>' if target else
                   f'<div class="cell only-target"><h4>Target</h4><div class="nocap" style="width:{today["dev"]["w"]:.0f}px;height:300px">'
                   "No change listed: the target is the replica as it stands.</div></div>")
            b.append(f'<div class="trio">{cap}{_frame_cell(today, R)}{tgt}</div></div>')
            if target:
                b.append(gen.table(["Change to the built app", "Why"], [(html.escape(c["what"]), html.escape(c["why"])) for c in target["changes"]]))
    probs = lint()
    b.append(gen.h2("Lint result", "result"))
    b.append(gen.p("ok: no hole." if not probs else "<br>".join(html.escape(p) for p in probs)))
    b.append("</div></div>\n")
    return "".join(b), probs


def write():
    body, probs = render()
    gen.page(PAGE, "Designs: the replica pilot", "Designs", "Replica pilot: the playlist page and Now playing",
             "Two screens of build 183 rebuilt one to one from their code and checked against captures of the real app (D-87), with one "
             "redesigned state each. The method every area page will follow once the lead has reviewed this one.", dc.BANNER, body)
    probs += [f"{PAGE}: {m}" for m in dc.tag_problems(open(os.path.join(dc.OUT, PAGE), encoding="utf-8").read())]
    return probs


PILOT = {"page": PAGE, "screens": SCREENS, "frames": FRAMES, "write": write}

if __name__ == "__main__":
    probs = write()
    if probs:
        print(f"{len(probs)} hole(s)")
        for p in probs:
            print("  " + p)
        sys.exit(1)
    print(f"design-pilot: {len(FRAMES)} frames ({sum(f['kind'] == 'target' for f in FRAMES)} targets)")
    print("ok")
