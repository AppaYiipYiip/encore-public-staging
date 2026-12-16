"""atlas.html: every screen of the app, the Host's pages and the installer, once, with where its pictures are.

Per screen (from docs/design/00-screen-inventory.md): the name, the file, the classes (C phone, X browser, T tablet),
  1. TODAY: a real screenshot of the app as built, if a file `atlas-shots/<id>--<state>.webp` exists (else "not captured yet"),
  2. the OLD DRAWING: a deep link to every state in docs/design/directions/*.html (the viewer reads #screen=&state=&cls=),
  3. the requirement drawings of the area page (dr-X-n anchors).
Run through gen/build.py. Nothing here is typed by hand: add a screenshot file or a drawing and rebuild.
"""
import collections
import glob
import html
import os
import re

from gen import OUT, page, _DIR, _INV, _plain  # noqa: F401

SHOTS = os.path.join(OUT, "atlas-shots")
FILES = ["screens-first-run-and-settings.html", "screens-library-and-browse.html", "screens-player-together-and-more.html",
         "screens-server-and-browser.html", "a-cover-led.html"]
AREA_NAME = {}
AREA_PAGE = {}


def read(p):
    return open(p, encoding="utf-8").read()


def coverage():
    """screen id -> area code, from the generated coverage page; area code -> (name, page)."""
    cov = read(os.path.join(OUT, "02-coverage.html"))
    area_of = {}
    for tr in re.findall(r"<tr>(.*?)</tr>", cov, re.S):
        m = re.search(r'<td class="id">((?:S|W)-\d+)</td>', tr)
        a = re.search(r"<td><code>([A-Z]{3})</code></td>", tr)
        if m and a:
            area_of[m.group(1)] = a.group(1)
    return area_of


def inventory():
    rows = {}
    for line in read(_INV).split("\n"):
        m = re.match(r"^\| ((?:S|W)-\d+) \| (.*)$", line)
        if m:
            c = [x.strip() for x in m.group(2).split(" | ")]
            rows[m.group(1)] = c
    return rows


def old_drawings():
    """sid -> [(file, screen key, state, class)], first class C if the state has one."""
    d = collections.defaultdict(dict)
    for f in FILES:
        s = read(os.path.join(_DIR, f))
        for m in re.finditer(r'<figure class="fwrap" data-screen="([^"]+)" data-state="([^"]+)" data-cls="([A-Z]+)"[^>]*>\s*<figcaption class="flabel">((?:S|W)-\d+)', s):
            key, state, cls, sid = m.groups()
            k = (f, key, state)
            if k not in d[sid] or cls == "C":
                d[sid][k] = cls
    return d


def area_drawings(page_name):
    p = os.path.join(OUT, page_name)
    if not os.path.exists(p):
        return []
    s = read(p)
    out = []
    for m in re.finditer(r'<figure class="fig[^"]*" id="(dr-[A-Z]+-\d+)">.*?<figcaption><b>Drawing ([A-Z]+-\d+) · ([^<]*)</b>', s, re.S):
        out.append((m.group(1), m.group(2), re.sub(r"\.$", "", m.group(3)).strip()))
    return out



def shot_html(path, sid):
    """One picture with its caption: where it came from is part of the caption, so nobody mistakes a test picture for a walk."""
    fn = os.path.basename(path)
    state = fn.split("--")[1].rsplit(".", 1)[0]
    if state.startswith("golden-"):
        kind, label = "from the app's own test (the real screen code, made-up songs)", state[len("golden-"):]
    elif state.startswith("web-"):
        kind, label = "from a browser on a clean test server", state[len("web-"):]
    elif state.startswith("emu-"):
        kind, label = "from an emulator on a clean test server, build 183 (ef59b21f), made-up library", state[len("emu-"):]
    else:
        kind, label = "source not recorded", state
    label = label.replace("-", " ")
    return (f'<span class="shotbox"><a href="atlas-shots/{fn}"><img class="shot" loading="lazy" src="atlas-shots/{fn}" '
            f'alt="{sid}: {html.escape(label)}"></a><br><span class="small"><b>{html.escape(label)}</b><br>{kind}</span></span>')


def shots_for(sid):
    return sorted(glob.glob(os.path.join(SHOTS, f"{sid}--*.webp")) + glob.glob(os.path.join(SHOTS, f"{sid}--*.png")))


def build():
    area_of = coverage()
    inv = inventory()
    drawn = old_drawings()
    cov = read(os.path.join(OUT, "02-coverage.html"))
    # area table: code, name, page
    areas = re.findall(r'<td><code>([A-Z]+)</code></td>\s*<td><strong>([^<]+)</strong>', cov)
    if not areas:
        areas = []
    names = {}
    for code, n1, n2 in re.findall(r"""\('([A-Z]{3})', (?:'([^']+)'|"([^"]+)"),""", read(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cov.py"))):
        names[code] = n1 or n2
    order = list(names)
    pages = {c: ("req-playlist.html" if c == "LST" else "req-jam.html" if c == "JAM" else f"req-{c.lower()}.html") for c in order}

    n_shots = 0
    body = []
    body.append('<h2>How to read this page</h2>\n<ul>\n'
                '<li><strong>One row per screen.</strong> The row says what the screen is called, which file draws it today, and where its pictures are. Click an area to jump to it.</li>\n'
                '<li><strong>Today</strong> is a picture of the app as built, the one-to-one copy, not a redrawing. Each picture says where it came from: <em>from the app\'s own test</em> (the real screen code with made-up songs) or <em>from an emulator on a clean test server</em>. A cell that says <em>built, not captured yet</em> means the screen exists and nobody has taken its picture yet; <em>not built</em> means there is nothing to take. The page says so rather than hiding it.</li>\n'
                '<li><strong>Old drawing</strong> opens the design file the project used before this baseline, on that exact screen and state (one link per state). Those drawings are older than the app in places: <em>where the drawing and a screenshot differ, the requirement card of the area says which one is the target</em> (the earlier rule "the app wins" was replaced by D-77).</li>\n'
                '<li><strong>Requirement drawings</strong> are the pictures on the area page, drawn only for what a requirement changes or adds (the number is the figure\'s name, for example J-7).</li>\n'
                '</ul>\n')
    chips = " ".join(f'<a class="chip" href="#area-{c}">{c} · {html.escape(names[c])}</a>' for c in order if any(a == c for a in area_of.values()))
    body.append(f'<p class="chips">{chips}</p>\n')
    totals = collections.Counter()
    for code in order:
        sids = sorted([s for s, a in area_of.items() if a == code])
        pg = pages[code]
        exists = os.path.exists(os.path.join(OUT, pg))
        body.append(f'<h2 id="area-{code}">{code} · {html.escape(names[code])}</h2>\n')
        if exists:
            body.append(f'<p>Requirements and drawings: <a href="{pg}">{pg}</a>.</p>\n')
        if not sids:
            body.append("<p>This area has no screens of its own (it is the platform under the others).</p>\n")
            continue
        dr = area_drawings(pg) if exists else []
        if dr:
            body.append('<p class="small">Requirement drawings on that page: ' + " · ".join(f'<a href="{pg}#{i}" title="{html.escape(t)}">{n}</a>' for i, n, t in dr) + "</p>\n")
        body.append('<div class="tablewrap"><table><tr><th>Screen</th><th>Today (screenshot of the app)</th><th>Old drawing (one link per state)</th><th>States the inventory lists</th></tr>\n')
        for sid in sids:
            c = inv[sid]
            name = _plain(c[0])
            src = c[1].replace("`", "") if len(c) > 1 else ""
            states = _plain(c[2]) if len(c) > 2 else ""
            if len(states) > 360:
                states = states[:360].rsplit(" ", 1)[0] + " …"
            classes = c[3] if len(c) > 3 else ""
            sh = shots_for(sid)
            if sh:
                totals["shots"] += len(sh)
                cell = " ".join(shot_html(x, sid) for x in sh)
            else:
                notbuilt = src.strip().lower().startswith("new") or "not built" in src.lower()[:60]
                if notbuilt:
                    cell = '<span class="pill s-unknown">not built: nothing to capture</span>'
                    totals["no_shot_notbuilt"] += 1
                else:
                    cell = '<span class="pill s-missing">built, not captured yet</span>'
                    totals["no_shot_built"] += 1
            od = drawn.get(sid)
            if od:
                links = []
                for (f, key, state), cls in sorted(od.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2])):
                    links.append(f'<a href="../design/directions/{f}#screen={key}&amp;state={state}&amp;cls={cls}">{html.escape(state)}</a>')
                totals["drawn"] += 1
                oldcell = " · ".join(links)
            else:
                oldcell = '<span class="pill s-missing">no old drawing</span>'
                totals["no_old"] += 1
            body.append(f'<tr><td class="id" id="{sid}">{sid}</td><td><strong>{name[:150]}</strong><br><span class="small"><code>{html.escape(src[:120])}</code> · classes {html.escape(classes)}</span><br><span class="small">{cell}</span></td>'
                        f'<td>{oldcell}</td><td><span class="small">{html.escape(states)}</span></td></tr>\n')
        body.append("</table></div>\n")
    summary = (f'{totals["drawn"] + totals["no_old"]} screens: {totals["drawn"]} have an old drawing, {totals["no_old"]} do not; '
               f'{totals["shots"]} pictures of the app as built are in this page (for {len(set(os.path.basename(x).split("--")[0] for x in glob.glob(os.path.join(SHOTS, "*--*"))))} screens); '
               f'of the screens with no picture, {totals["no_shot_built"]} are built and not captured yet, and {totals["no_shot_notbuilt"]} are not built, so there is nothing to capture.')
    body.insert(1, f'<div class="callout"><p><strong>Counts (rebuilt every time):</strong> {summary}</p></div>\n')
    page("atlas.html", "all screens, with pictures", "All screens, with pictures", "All screens, with pictures",
         "Where every screen of the app, the Host's pages and the installer is drawn, and what the app really shows today.",
         "<strong>Built from the inventory, the old design files and the screenshots by <code>gen/atlas.py</code>; nothing is typed by hand.</strong> "
         "A picture is either <b>from the app's own test</b> (the real screen code drawn with made-up songs; the test fails if the screen changes, so it is the app as built, but nobody has walked it) or <b>from an emulator on a clean test server</b>. Never from anybody's real library or account. A screen with no picture says so: nothing is faked.",
         "".join(body))
    print("atlas written:", summary)


if __name__ == "__main__":
    build()
