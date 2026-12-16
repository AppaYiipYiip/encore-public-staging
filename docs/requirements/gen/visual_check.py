"""The visual check (D-87) over the drawings made before the replica method: every phone drawing of the area pages (docs/requirements/req-*.html)
and every frame of the older design files (docs/design/directions/*.html). Run by hand; needs Playwright with Microsoft Edge:

    python visual_check.py          (from gen/) writes gen/visual-check.json, which design_index.py lists as "Drawings that fail the visual check"

The rules are measured in the browser, never judged by eye:
  cut       a string that does not fit its box: cut sideways, or cut top or bottom by a box under three of its lines tall (a box
            that tall is a list that goes on, as a phone's does)
  spill     something that reaches past the side of the phone's frame
  pin       a numbered pin that sits on the drawing's content (a pin belongs in the margin, with a leader line)
  stand-in  a character standing in for an icon (bars, three dots, arrows, a heart drawn as text)
  nav       a bottom bar whose entries are words without an icon
  name      a placeholder name ("Made for you 1", "Song 2", "Lorem")
A tile cut by the side of a row is exempt (the peek pattern) only when the row really scrolls sideways and at least 30 % of the tile shows
(the lead's ruling, 10 Dec 2026); otherwise it is a cut.
Not machine-checked here: "at most one main action per list row" (a row's actions are not marked in these files).
Not named design_*.py, so build.py never runs it.
"""
import glob
import hashlib
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
REQ = os.path.dirname(HERE)
DIRECTIONS = os.path.normpath(os.path.join(REQ, "..", "design", "directions"))
OUT = os.path.join(HERE, "visual-check.json")
STANDINS = "▮▯☰⋮⋯‹›◫☁♥♡✓✕✔✖▶◀⏸⏭⏮↻⇄★☆●○■□▲△▼▽"

JS = r"""
([sel, idOf, STANDINS]) => {
  const out = [];
  const frames = [...document.querySelectorAll(sel)];
  const PH = /\b(Song|Artist|Album|Playlist|Mix|Made for you|Track|Title|User)\s?\d+\b|\b(Lorem|ipsum|placeholder|TBD|XXX)\b/i;
  const isScroll = (a) => /scroll|auto/.test(getComputedStyle(a).overflowY) || /\bscroll\b/.test(a.className || '');
  // the peek pattern (the lead's ruling 5, 10 Dec 2026): a tile cut by the side of a row is exempt only when the row really scrolls
  // sideways (overflow-x auto or scroll, and more content than it shows) and at least 30 % of the cut tile is visible
  const peek = (e, a) => {
    const as = getComputedStyle(a);
    if (!/auto|scroll/.test(as.overflowX) || a.scrollWidth <= a.clientWidth + 1) return false;
    let tile = e; const q = a.getBoundingClientRect();
    while (tile.parentElement && tile.parentElement !== a && tile.parentElement.getBoundingClientRect().width < q.width - 1) tile = tile.parentElement;
    const t = tile.getBoundingClientRect();
    return t.width > 0 && (Math.min(t.right, q.right) - Math.max(t.left, q.left)) / t.width >= 0.3;
  };
  let peeks = 0;
  for (const f of frames) {
    const fig = f.closest('figure');
    const id = new Function('f', 'fig', idOf)(f, fig);
    const fr = f.getBoundingClientRect(); const k = fr.width / (f.offsetWidth || fr.width) || 1;
    const fails = []; peeks = 0;
    const add = (rule, ev) => { if (fails.filter(x => x.rule === rule).length < 4) fails.push({rule, evidence: ev}); };
    const own = (e) => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    for (const e of f.querySelectorAll('*')) {
      if (e.closest('svg') || e.classList.contains('pin') || e.closest('.sb,.status,[aria-hidden=true]') && !own(e)) continue;
      const r = e.getBoundingClientRect(); if (r.width < 1 || r.height < 1) continue;
      const cs = getComputedStyle(e); if (cs.visibility === 'hidden' || cs.opacity === '0') continue;
      const t = own(e);
      if (t) {
        if (e.scrollWidth > e.clientWidth + 1 && cs.overflowX !== 'visible')
          add('cut', `"${t.slice(0, 60)}" needs ${Math.round(e.scrollWidth)} px, its box is ${Math.round(e.clientWidth)} px`);
        for (let a = e.parentElement; a && a !== f.parentElement; a = a.parentElement) {
          const as = getComputedStyle(a); if (as.overflow === 'visible' && a !== f) continue;
          const q = a.getBoundingClientRect();
          const side = r.left < q.left - 1 || r.right > q.right + 1;
          // cut top or bottom: only by a box under three lines tall (a cut line of words); a taller box is a list that goes on, as on a phone
          const vert = (r.top < q.top - 1 || r.bottom > q.bottom + 1) && r.bottom > q.top && r.top < q.bottom && q.height < 3 * r.height;
          if (side && r.left < q.right && r.right > q.left && a !== f && peek(e, a)) { peeks++; break; }
          if ((side && r.left < q.right && r.right > q.left) || (vert && a !== f && !isScroll(a)))
            { add('cut', `"${t.slice(0, 60)}" is cut by ${a === f ? 'the frame' : (a.className ? 'the box .' + String(a.className).split(' ')[0] : 'its box')} (${side ? 'side' : 'top or bottom'})`); break; }
          if (a === f) break;
        }
        for (const ch of STANDINS) if (t.includes(ch)) { add('stand-in', `"${t.slice(0, 40)}" draws ${ch} where an icon belongs`); break; }
        if (PH.test(t)) add('name', `"${t.slice(0, 60)}" is a placeholder name`);
      }
      if (getComputedStyle(f).overflow === 'visible' && (r.left < fr.left - 1 || r.right > fr.right + 1) && !e.closest('.pin'))
        add('spill', `${e.tagName.toLowerCase()}${e.className ? '.' + String(e.className).split(' ')[0] : ''} reaches ${Math.round(Math.max(fr.left - r.left, r.right - fr.right) / k)} px past the frame`);
    }
    for (const p of f.querySelectorAll('.pin')) {
      const pr = p.getBoundingClientRect();
      const fr2 = f.getBoundingClientRect();
      const inside = pr.left >= fr2.left && pr.right <= fr2.right && pr.top >= fr2.top && pr.bottom <= fr2.bottom;
      let on = null;
      for (const e of f.querySelectorAll('*')) {
        if (e === p || e.contains(p) || p.contains(e) || e.classList.contains('pin')) continue;
        if (!own(e) && !/cover|img|art|ico/.test(e.className || '')) continue;
        const r = e.getBoundingClientRect();
        if (r.width < 1 || r.height < 1) continue;
        if (pr.left < r.right && pr.right > r.left && pr.top < r.bottom && pr.bottom > r.top) { on = own(e) || e.className; break; }
      }
      if (on) add('pin', `pin ${p.textContent.trim()} covers "${String(on).slice(0, 40)}"`);
      else if (inside) add('pin', `pin ${p.textContent.trim()} sits inside the phone, not in the margin`);
    }
    for (const nav of f.querySelectorAll('.ph-nav, nav, .navbar, .bnav')) {
      const items = [...nav.children].filter(c => c.textContent.trim());
      const bare = items.filter(c => !c.querySelector('svg, img, .ic, .mi'));
      if (items.length >= 3 && bare.length) add('nav', `the bottom bar's ${bare.map(c => '"' + c.textContent.trim() + '"').join(', ')} have words and no icon`);
    }
    out.push({id, peeks, caption: (fig && fig.querySelector('figcaption') ? fig.querySelector('figcaption').textContent.trim().slice(0, 120) : ''), fails});
  }
  return out;
}
"""


def sha(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:12]


def main():
    from playwright.sync_api import sync_playwright
    pages = [(p, "div.phone", "return fig ? fig.id : ''") for p in sorted(glob.glob(os.path.join(REQ, "req-*.html")))]
    pages += [(p, ".frame", "return fig ? (fig.dataset.screen + ' / ' + fig.dataset.state + ' / ' + fig.dataset.cls) : ''")
              for p in sorted(glob.glob(os.path.join(DIRECTIONS, "*.html")))]
    result = {"about": "Written by gen/visual_check.py; listed by design_index.py. Each page's hash says what was checked.", "pages": {}}
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        pg = b.new_page(viewport={"width": 1400, "height": 1000})
        for path, sel, id_of in pages:
            pg.goto("file:///" + path.replace("\\", "/"))
            pg.wait_for_timeout(700)
            # the older design files show one frame at a time: show them all, and stop their animations
            pg.evaluate("""() => { for (const e of document.querySelectorAll('[hidden]')) e.removeAttribute('hidden');
                                    const s = document.createElement('style'); s.textContent = '*{animation:none!important;transition:none!important}';
                                    document.head.appendChild(s); }""")
            pg.wait_for_timeout(300)
            figs = pg.evaluate(JS, [sel, id_of, STANDINS])
            rel = os.path.relpath(path, os.path.dirname(REQ)).replace("\\", "/")
            result["pages"][rel] = {"hash": sha(path), "figures": len(figs), "peeks_exempt": sum(x["peeks"] for x in figs),
                                    "failing": [{k: v for k, v in x.items() if k != "peeks"} for x in figs if x["fails"]]}
            print(f"{rel}: {len(figs)} drawings, {len(result['pages'][rel]['failing'])} fail")
        b.close()
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(result, fh, indent=1, sort_keys=True, ensure_ascii=False)
        fh.write("\n")


if __name__ == "__main__":
    main()
