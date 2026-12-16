"""Measures the replica frames of every replica page (replica_page.Page in a gen/design_*.py) in a browser and writes gen/replica-check.json (D-87). Run by hand after a frame changes:

    python replica_check.py [PNG_DIR]       (from gen/; needs Playwright with Microsoft Edge; PNG_DIR: where to save each frame as a picture)

For every frame: the place of every element marked data-node (what the phone's accessibility tree lists) and data-part, in dp, cut to what is
visible; the visual rules; for a frame whose capture has a uiautomator dump, the node check (every labelled or tappable node of the app in the
dump against the replica's, by words, within 4 dp); for a target, every difference from its replica that its changes do not list.
Not named design_*.py, so build.py never runs it: the build only reads the file it writes (replica_page.lint).
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

import design_index as di
import replica_page as dp

TOL = dp.TOL
STANDINS = "▮▯☰⋮⋯‹›◫☁♥♡✓✕✔✖▶◀⏸⏭⏮↻⇄★☆●○■□▲△▼▽…"
PLACEHOLDER = re.compile(r"\b(Song|Artist|Album|Playlist|Mix|Made for you|Track|Title|Name|User)\s?\d+\b|\b(Lorem|ipsum|placeholder|TBD|XXX)\b", re.I)

MEASURE_JS = r"""
(fid) => {
  const f = document.getElementById(fid); const fr = f.getBoundingClientRect();
  const r4 = (r) => [r.left - fr.left, r.top - fr.top, r.right - fr.left, r.bottom - fr.top].map(v => Math.round(v * 100) / 100);
  function clip(el) {
    const r = el.getBoundingClientRect(); let L = r.left, T = r.top, R = r.right, B = r.bottom; let by = null;
    for (let a = el.parentElement; a && a !== f.parentElement; a = a.parentElement) {
      const cs = getComputedStyle(a);
      if (cs.overflow !== 'visible' || a === f) {
        const q = a.getBoundingClientRect();
        const nL = Math.max(L, q.left), nT = Math.max(T, q.top), nR = Math.min(R, q.right), nB = Math.min(B, q.bottom);
        if ((nL > L + .5 || nT > T + .5 || nR < R - .5 || nB < B - .5) && !by) by = a.dataset.scroll ? 'scroll' : (a === f ? 'frame' : 'box');
        L = nL; T = nT; R = nR; B = nB;
      }
    }
    return {clip: [L - fr.left, T - fr.top, R - fr.left, B - fr.top].map(v => Math.round(v * 100) / 100), full: r4(r), by: by};
  }
  const vis = (c) => c.clip[2] - c.clip[0] > 0.5 && c.clip[3] - c.clip[1] > 0.5;
  const nodes = [], parts = [], visual = [];
  for (const e of f.querySelectorAll('[data-node]')) { const c = clip(e); if (vis(c)) nodes.push({label: e.dataset.node, ...c, enabled: e.dataset.enabled !== 'false'}); }
  for (const e of f.querySelectorAll('[data-part]')) { const c = clip(e); if (vis(c)) parts.push({label: e.dataset.part, ...c}); }
  // a string cut by its own box (an ellipsis), or a box cut by anything that is not a scroll view: the frame, a card
  for (const e of f.querySelectorAll('[class*="ts-"]')) {
    if (e.closest('.sys')) continue;
    const c = clip(e); if (!vis(c)) continue;
    if (e.scrollWidth > e.clientWidth + 1) visual.push({rule: 'cut-off', what: `"${e.textContent}" does not fit its line (ellipsis)`, at: c.clip});
    else if (c.by === 'frame' || c.by === 'box') visual.push({rule: 'cut-off', what: `"${e.textContent}" is cut by the ${c.by === 'frame' ? 'frame' : 'box round it'}`, at: c.clip});
  }
  for (const e of f.querySelectorAll('*')) {
    if (e.closest('.sys')) continue;
    const r = e.getBoundingClientRect(); if (r.width < .5 || r.height < .5) continue;
    const c = clip(e);
    if (c.by === 'frame' && !e.parentElement.closest('[data-scroll]')) visual.push({rule: 'spill', what: `${e.tagName.toLowerCase()}.${e.className || ''} ${e.dataset.node || e.dataset.part || ''} reaches past the frame`, at: c.full});
  }
  const walker = document.createTreeWalker(f, NodeFilter.SHOW_TEXT);
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    const p = t.parentElement; if (p.closest('.mi') || p.closest('.sys')) continue;
    const s = t.textContent; for (const ch of STANDINS) if (s.includes(ch)) visual.push({rule: 'stand-in', what: `"${s.trim()}" uses ${ch} where an icon belongs`});
    if (PLACEHOLDER.test(s)) visual.push({rule: 'placeholder', what: `"${s.trim()}" is a placeholder name`});
  }
  for (const nav of f.querySelectorAll('[data-part="navigation-bar"]')) for (const d of nav.querySelectorAll('[data-node]'))
    if (!d.querySelector('.mi') || !d.textContent.trim()) visual.push({rule: 'nav-icon', what: `the bar's "${d.dataset.node}" lacks an icon or a label`});
  for (const row of f.querySelectorAll('[data-row]')) { const n = row.querySelectorAll('[data-node]').length; if (n > 0) visual.push({rule: 'row-actions', what: `a row holds ${n + 1} actions`}); }
  return {nodes, parts, visual};
}
""".replace("STANDINS", json.dumps(STANDINS)).replace("PLACEHOLDER", "/" + PLACEHOLDER.pattern.replace("/", "\\/") + "/i")


def dump_nodes(path, dpr):
    """The app's nodes a person or a screen reader meets: those with words, and those that take a tap. Bounds in dp; the first line of the
    words is the label (Flutter joins a button's words to its children's with new lines)."""
    out = []
    for n in ET.parse(path).iter("node"):
        if n.get("package") != "app.encore.player":
            continue
        words = (n.get("content-desc") or n.get("text") or "").strip()
        if not words and n.get("clickable") != "true":
            continue
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", n.get("bounds")))
        if x2 <= x1 or y2 <= y1:
            continue
        out.append({"label": words.split("\n")[0], "words": words, "bounds": [round(v / dpr, 2) for v in (x1, y1, x2, y2)],
                    "enabled": n.get("enabled") == "true"})
    return out


def node_check(dump, nodes):
    used, matched, missing, off = set(), [], [], []
    for d in dump:
        best, bd = None, None
        for i, n in enumerate(nodes):
            if i in used or n["label"] != d["label"]:
                continue
            diff = max(abs(a - b) for a, b in zip(n["clip"], d["bounds"]))
            if bd is None or diff < bd:
                best, bd = i, diff
        if best is None:
            missing.append(d)
            continue
        used.add(best)
        rec = {"label": d["label"], "dump": d["bounds"], "replica": nodes[best]["clip"], "diff": round(bd, 2)}
        (matched if bd <= TOL else off).append(rec)
    extra = [{"label": n["label"], "replica": n["clip"]} for i, n in enumerate(nodes) if i not in used]
    total = len(dump) + len(extra)
    return {"matched": len(matched), "total": total, "missing": missing, "extra": extra, "off": off, "ok": matched}


def target_diff(base, tgt, changes):
    """Every difference between a target and its replica (elements by label and order, bounds in dp) that no change explains."""
    def keyed(items):
        seen, out = {}, {}
        for it in items:
            k = it["label"]
            seen[k] = seen.get(k, 0) + 1
            out[f"{k}#{seen[k]}"] = it
        return out
    unlisted = []
    for kind in ("nodes", "parts"):
        B, T = keyed(base[kind]), keyed(tgt[kind])
        names_added = {x for c in changes for x in c.get(f"{kind}_added", [])}
        names_removed = {x for c in changes for x in c.get(f"{kind}_removed", [])}
        names_resized = {x for c in changes for x in c.get(f"{kind}_resized", []) + c.get(f"{kind}_moved", [])}
        shifts = [c["shift"] for c in changes if c.get("shift")]
        for k in B.keys() - T.keys():
            if k.split("#")[0] not in names_removed:
                unlisted.append(f"{kind[:-1]} {k} is gone")
        for k in T.keys() - B.keys():
            if k.split("#")[0] not in names_added:
                unlisted.append(f"{kind[:-1]} {k} is new")
        for k in B.keys() & T.keys():
            b, t = B[k]["full"], T[k]["full"]
            if max(abs(x - y) for x, y in zip(b, t)) <= 0.5:
                continue
            if k.split("#")[0] in names_resized:
                continue
            ok = False
            for s in shifts:
                anchor = next((v["full"] for kk, v in keyed(base["nodes"]).items() if kk.split("#")[0] == s["below"]), None)
                if anchor and b[1] >= anchor[3] - 0.5 and all(abs((y - x) - d) <= 0.5 for x, y, d in zip(b, t, (0, s["dy"], 0, s["dy"]))):
                    ok = True
            if not ok:
                unlisted.append(f"{kind[:-1]} {k} moved from {b} to {t}")
    return unlisted


def pixel_diff(shot, capture, dev):
    """The share of the picture's pixels that differ from the capture by more than 40 in a colour channel, the phone's own bars left out
    (they are the phone's, drawn only so the frame reads as one). The node check compares words and places; this catches a wrong colour."""
    from PIL import Image, ImageChops
    cap = Image.open(capture).convert("RGB")
    rep = Image.open(shot).convert("RGB").resize(cap.size, Image.LANCZOS)
    k = cap.size[1] / dev["h"]
    top, bottom = round(dev["top"] * k), cap.size[1] - round(dev["bottom"] * k)
    edge = round(2 * k)   # the emulator's own thin line round the first three captures
    box = (edge, top, cap.size[0] - edge, bottom)
    d = ImageChops.difference(rep.crop(box), cap.crop(box))
    bands = d.split()
    worst = ImageChops.lighter(ImageChops.lighter(bands[0], bands[1]), bands[2])
    hist = worst.histogram()
    n = sum(hist)
    return {"off_40": round(sum(hist[41:]) / n * 100, 1), "note": "share of the app's pixels (the phone's bars left out) off by more than 40"}


def main(png_dir=None):
    global PAGES, FRAMES
    PAGES = di.load()[1]
    FRAMES = [f for pg in PAGES for f in pg.frames]
    from playwright.sync_api import sync_playwright
    page_path = os.path.join(dp.dc.OUT, "_replica_check.html")
    with open(page_path, "w", encoding="utf-8") as fh:
        fh.write(dp.measure_page(PAGES))
    out = {"about": "Written by gen/replica_check.py; read by replica_page.lint. Bounds in dp from the frame's top left.", "tolerance_dp": TOL, "frames": {}}
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel="msedge")
            pg = b.new_page(viewport={"width": 1400, "height": 1000})
            pg.goto("file:///" + page_path.replace("\\", "/"))
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(400)
            for f in FRAMES:
                m = pg.evaluate(MEASURE_JS, f["fid"])
                rec = {"hash": dp.frame_hash(f), "kind": f["kind"], **m}
                if f["html360"]:
                    rec["visual_360"] = pg.evaluate(MEASURE_JS, f["fid"] + "-360")["visual"]
                if f["dump"]:
                    rec["nodecheck"] = node_check(dump_nodes(os.path.join(dp.dc.OUT, f["dump"]), f["dev"]["dpr"]), m["nodes"])
                out["frames"][f["fid"]] = rec
                if png_dir or f["capture"]:
                    pp = b.new_page(viewport={"width": 1400, "height": 1000}, device_scale_factor=f["dev"]["dpr"])
                    pp.goto("file:///" + page_path.replace("\\", "/"))
                    pp.evaluate("document.fonts.ready")
                    pp.wait_for_timeout(300)
                    shot = os.path.join(png_dir or os.path.dirname(page_path), f["fid"] + ".png")
                    pp.locator(f"#{f['fid']}").screenshot(path=shot)
                    pp.close()
                    if f["capture"]:
                        rec["pixels"] = pixel_diff(shot, os.path.join(dp.dc.OUT, f["capture"]), f["dev"])
                    if not png_dir:
                        os.remove(shot)
            b.close()
    finally:
        os.remove(page_path)
    for f in FRAMES:
        if f["kind"] == "target":
            out["frames"][f["fid"]]["diff_unlisted"] = target_diff(out["frames"][f["base"]], out["frames"][f["fid"]], f["changes"])
    with open(dp.CHECK, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
        fh.write("\n")
    for fid, r in out["frames"].items():
        nc = r.get("nodecheck")
        s = f"node check {nc['matched']}/{nc['total']} (missing {len(nc['missing'])}, extra {len(nc['extra'])}, off {len(nc['off'])})" if nc else "no dump"
        print(f"{fid}: {s}; visual {len(r['visual'])}; unlisted differences {len(r.get('diff_unlisted') or [])}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
