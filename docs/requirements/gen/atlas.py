"""atlas.html: every screen of the app, the Host's pages and the installer, once, with where its pictures are.

Per screen (from docs/design/00-screen-inventory.md): the name, the file, the classes (C phone, X browser, T tablet),
  1. TODAY: a real screenshot of the app as built, if a file `atlas-shots/<id>--<state>.webp` exists (else "not captured yet"),
  2. the TARGET: the design set's target drawing (D-87 replica pages, gen/design_<area>.py), shown as itself (its HTML,
     scaled), with a link to it on its page; "target not drawn yet" when no design page has one for the screen,
  3. the OLD DRAWING: a deep link to every state in docs/design/directions/*.html (the viewer reads #screen=&state=&cls=),
  4. the requirement drawings of the area page (dr-X-n anchors).
Run through gen/build.py. Nothing here is typed by hand: add a screenshot file or a drawing and rebuild.
"""
import collections
import datetime
import glob
import html
import json
import os
import re

from gen import OUT, page, _DIR, _INV, _plain, cell_is_built  # noqa: F401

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


TARGET_WIDTH = 150   # px: a target drawing is scaled to the width of one shot box, so today and target sit side by side


def design_targets():
    """screen id -> the target drawings the design set holds for it, from every gen/design_<area>.py.

    A target is a frame of a replica page (D-87): the app's screen drawn from its code with only its listed changes, so it is
    shown as itself, never as a screenshot of it. A "new" frame is a drawing of a screen that is not built: it is the target too.
    The design modules are imported here, not at the top: design_common imports this module, so this module must be fully loaded
    before a design page is imported.
    """
    import glob as _glob
    import importlib
    import sys
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import replica_page as rp
    out = collections.defaultdict(list)
    seen = set()
    for path in sorted(_glob.glob(os.path.join(here, "design_*.py"))):
        name = os.path.basename(path)[:-3]
        if name in ("design_common", "design_index"):
            continue
        mod = importlib.import_module(name)
        for v in vars(mod).values():
            if not isinstance(v, rp.Page) or v.page in seen:
                continue
            seen.add(v.page)
            for f in v.frames:
                if f["kind"] in ("target", "new"):
                    out[f["screen"]].append(dict(page=v.page, fid=f["fid"], state=f["state"], kind=f["kind"],
                                                html=f["html"], dev=f["dev"]))
    return dict(out)


def target_html(t):
    """One target drawing, scaled to a shot box, its state named, and a link to it at full size on its design page."""
    w, h = t["dev"]["w"], t["dev"]["h"]
    box = TARGET_WIDTH if w < 840 else TARGET_WIDTH * 2   # a browser form (X, 840 dp and up) twice as wide, to stay readable
    inner = box - 2   # the box's 1px border on each side is not part of the drawing: scale to the room inside it, or its edge is cut
    s = inner / w
    word = "target" if t["kind"] == "target" else "new drawing (not built)"
    # the frame's own taps point at its design page, so every link in this page still resolves (check.py)
    drawing = re.sub(r'href="#([^"]+)"', lambda m: f'href="{t["page"]}#{m.group(1)}"', t["html"])
    return (f'<span class="shotbox" style="width:{box}px">'
            f'<span style="display:block;box-sizing:content-box;width:{inner}px;height:{h * s:.1f}px;overflow:hidden;border:1px solid var(--line);'
            f'border-radius:6px">'
            f'<span class="dset" style="display:block;width:{w:.2f}px;transform:scale({s:.4f});transform-origin:0 0;pointer-events:none">'
            f'{drawing}</span></span>'
            f'<br><span class="small"><b>{html.escape(t["state"])}</b><br>{word}: '
            f'<a href="{t["page"]}#{html.escape(t["fid"])}">open the drawing</a><br><code>{html.escape(t["fid"])}</code></span></span>')


GESTURE = "+gesture"
ORIGINS = ("phone", "emu", "golden", "web")
DATES = {}


def load_dates():
    p = os.path.join(SHOTS, "dates.json")
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def origin_of(state):
    for o in ORIGINS:
        if state.startswith(o + "-"):
            return o
    return None


def date_line(entry):
    """The caption's date, build and redaction note, all from the registry."""
    d = entry.get("taken")
    if d:
        day = datetime.date.fromisoformat(d)
        word = "added" if entry.get("taken_source", "").startswith("added") else "taken"
        out = [f"{word} {day.day} {day.strftime('%b')} {day.year}"]
    else:
        out = ["date not recorded"]
    if entry.get("build"):
        out.append("build " + entry["build"])
    if entry.get("redacted"):
        out.append("personal details covered")
    return " · ".join(out)


NAV_WORDS = {"three-button": "with the three buttons", "two-button": "with the two-button bar",
             "gesture": "without buttons (swipe gestures)"}


def nav_label(path):
    """The navigation version a picture shows, in words, from its registry entry's nav field (dates.json)."""
    return NAV_WORDS.get(DATES.get(os.path.basename(path), {}).get("nav"), "")


def shot_html(path, sid, older=False):
    """One picture with its caption: where it came from is part of the caption, so nobody mistakes a test picture for a walk."""
    fn = os.path.basename(path)
    state = fn.split("--", 1)[1].rsplit(".", 1)[0]
    if state.endswith(GESTURE):
        state = state[:-len(GESTURE)]
    origin = origin_of(state)
    if origin == "golden":
        kind, label = "from the app's own test (the real screen code, made-up songs)", state[len("golden-"):]
    elif origin == "web":
        kind, label = "from a browser on a clean test server", state[len("web-"):]
    elif origin == "emu":
        kind, label = "from an emulator on a clean test server, made-up library", state[len("emu-"):]
    elif origin == "phone":
        kind, label = "from the owner's phone (Samsung Galaxy A35, Android 16)", state[len("phone-"):]
    else:
        kind, label = "source not recorded", state
    label = label.replace("-", " ")
    tags = ""
    nav = nav_label(path)
    if nav:
        tags += f'<br><span class="small"><b>{html.escape(nav)}</b></span>'
    if older:
        tags += '<br><span class="small"><b>older emulator picture, to be replaced</b></span>'
    return (f'<span class="shotbox"><a href="atlas-shots/{fn}"><img class="shot" loading="lazy" src="atlas-shots/{fn}" '
            f'alt="{sid}: {html.escape(label)}"></a><br><span class="small"><b>{html.escape(label)}</b><br>{html.escape(kind)}<br>'
            f'{html.escape(date_line(DATES.get(fn, {})))}</span>{tags}</span>')


def empty_box(text):
    """The same slot as a picture, dashed, saying what is not captured."""
    return ('<span class="shotbox"><span style="display:inline-block;box-sizing:border-box;width:150px;min-height:267px;'
            'border:1px dashed #9a9aa3;border-radius:6px;margin:4px 0 0;padding:10px;text-align:center;color:#6b6b73;font-size:13px;">'
            f'{html.escape(text)}</span></span>')


def shots_for(sid):
    return sorted(glob.glob(os.path.join(SHOTS, f"{sid}--*.webp")) + glob.glob(os.path.join(SHOTS, f"{sid}--*.png")))


def groups_for(sid):
    """state (without +gesture) -> {"base": path, "gesture": path} for one screen, phone pictures first."""
    groups = {}
    for p in shots_for(sid):
        state = os.path.basename(p).split("--", 1)[1].rsplit(".", 1)[0]
        gesture = state.endswith(GESTURE)
        if gesture:
            state = state[:-len(GESTURE)]
        groups.setdefault(state, {})["gesture" if gesture else "base"] = p
    rank = {o: i for i, o in enumerate(ORIGINS)}
    return dict(sorted(groups.items(), key=lambda kv: (rank.get(origin_of(kv[0]), 99), kv[0])))


def pair_html(state, group, sid, has_phone):
    """One state: a phone picture beside its swipe-gesture twin, or the box that says the twin is missing."""
    origin = origin_of(state)
    base, gesture = group.get("base"), group.get("gesture")
    if base is None:
        return shot_html(gesture, sid) if gesture else ""
    if origin == "web":
        return shot_html(base, sid)
    if origin == "golden":
        return shot_html(base, sid) + empty_box("Swipe-gesture version: not captured (this picture comes from the app's own test)")
    left = shot_html(base, sid, older=(origin == "emu" and has_phone))
    right = (shot_html(gesture, sid) if gesture
             else empty_box("Swipe-gesture version: not captured yet"))
    return left + right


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
    DATES.update(load_dates())
    targets = design_targets()
    body = []
    if targets:
        import design_common as dc
        body.append(dc.style_block())
    body.append('<h2>How to read this page</h2>\n<ul>\n'
                '<li><strong>One row per screen.</strong> The row says what the screen is called, which file draws it now, and where its pictures are. Click an area to jump to it.</li>\n'
                '<li><strong>The app as built</strong> is a picture of the app, the one-to-one copy, not a redrawing. Each picture is dated and says where it came from: <em>from the app\'s own test</em> (the real screen code with made-up songs), <em>from an emulator on a clean test server</em>, or <em>from the owner\'s phone</em>. A phone picture is shown beside the swipe-gesture version of the same state when it exists; a dashed box says when it is not captured yet (a picture from the app\'s own test has no gesture version). A cell that says <em>built, not captured yet</em> means the screen exists and nobody has taken its picture yet; <em>not built</em> means there is nothing to take. The page says so rather than hiding it.</li>\n'
                '<li><strong>Old drawing</strong> opens the design file the project used before this baseline, on that exact screen and state (one link per state). Those drawings are older than the app in places: <em>where the drawing and a screenshot differ, the requirement card of the area says which one is the target</em> (the earlier rule "the app wins" was replaced by D-77).</li>\n'
                '<li><strong>Target drawing</strong> is the design set&rsquo;s drawing of what the screen should become, shown as the drawing itself (its own HTML, scaled down) and not as a screenshot of it. <em>Open the drawing</em> goes to it at full size on its design page, where the changes it makes are listed under it. The design pages are drafts until the advisor approves them, so a target here is not an approval. <em>target not drawn yet</em> means no design page has one for that screen. A target is neither a picture of today nor a walk.</li>\n'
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
        body.append('<div class="tablewrap"><table><tr><th>Screen</th><th>The app as built (screenshots, each dated)</th><th>Target drawing (the design set, drawn)</th><th>Old drawing (one link per state)</th><th>States the inventory lists</th></tr>\n')
        for sid in sids:
            c = inv[sid]
            name = _plain(c[0])
            src = c[1].replace("`", "") if len(c) > 1 else ""
            states = _plain(c[2]) if len(c) > 2 else ""
            if len(states) > 360:
                states = states[:360].rsplit(" ", 1)[0] + " …"
            classes = c[3] if len(c) > 3 else ""
            groups = groups_for(sid)
            has_phone = any(origin_of(s) == "phone" for s in groups)
            if re.search(r"(^|[\s,])C($|[\s,])", classes):
                totals["phone_screens"] += 1
                if has_phone:
                    totals["phone_photographed"] += 1
            if groups:
                totals["shots"] += sum(len(g) for g in groups.values())
                for state, g in groups.items():
                    taken_on = origin_of(state)
                    if taken_on in ("phone", "emu"):
                        totals["pair_states_" + taken_on] += 1
                        if g.get("base") and g.get("gesture"):
                            totals["pair_both_" + taken_on] += 1
                cell = " ".join(pair_html(state, g, sid, has_phone) for state, g in groups.items())
            else:
                notbuilt = not cell_is_built(src)
                if notbuilt:
                    cell = '<span class="pill s-unknown">not built: nothing to capture</span>'
                    totals["no_shot_notbuilt"] += 1
                else:
                    cell = '<span class="pill s-missing">built, not captured yet</span>'
                    totals["no_shot_built"] += 1
            if "redraw proposed:" in src:
                cell = '<span class="pill s-partial">built today · redraw proposed, NOT BUILT YET</span> ' + cell
            tg = targets.get(sid, [])
            if tg:
                tcell = " ".join(target_html(t) for t in tg)
                totals["target_screens"] += 1
                totals["targets"] += len(tg)
                if groups:
                    totals["both"] += 1
            else:
                tcell = '<span class="pill s-missing">target not drawn yet</span>'
                totals["no_target"] += 1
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
                        f'<td>{tcell}</td><td>{oldcell}</td><td><span class="small">{html.escape(states)}</span></td></tr>\n')
        body.append("</table></div>\n")
    screen_shots = [x for x in glob.glob(os.path.join(SHOTS, "*--*")) if not os.path.basename(x).startswith("NB-")]
    summary = (f'{totals["drawn"] + totals["no_old"]} screens: {totals["drawn"]} have an old drawing, {totals["no_old"]} do not; '
               f'{totals["targets"]} target drawings on {totals["target_screens"]} screens ({totals["both"]} of those also show today\'s picture, '
               f'{totals["target_screens"] - totals["both"]} have no picture of today), and {totals["no_target"]} screens say target not drawn yet; '
               f'{totals["shots"]} pictures of the app as built are in this page (for {len(set(os.path.basename(x).split("--")[0] for x in screen_shots))} screens); '
               f'of the screens with no picture, {totals["no_shot_built"]} are built and not captured yet, and {totals["no_shot_notbuilt"]} are not built, so there is nothing to capture. '
               f'Pictures with both navigation versions (buttons and gestures): {totals["pair_both_phone"]} of {totals["pair_states_phone"]} from the owner\'s phone, '
               f'{totals["pair_both_emu"]} of {totals["pair_states_emu"]} from an emulator. '
               f'Screens photographed on the owner\'s phone: {totals["phone_photographed"]} of {totals["phone_screens"]} phone screens.')
    body.insert(1, f'<div class="callout"><p><strong>Counts (rebuilt every time):</strong> {summary}</p></div>\n')
    nb = sorted(glob.glob(os.path.join(SHOTS, "NB-*--*.webp")) + glob.glob(os.path.join(SHOTS, "NB-*--*.png")))
    if nb:
        body.append('<h2 id="nav-bar">The navigation bar itself</h2>\n')
        body.append('<p>These pictures measure the phone\'s navigation bar against the app\'s controls; they are not screens, '
                    'so each stands alone: nothing is paired, no "not captured yet" box is drawn, and they are not in the counts above.</p>\n')
        body.append('<p>' + " ".join(shot_html(p, os.path.basename(p).split("--")[0]) for p in nb) + '</p>\n')
    page("atlas.html", "all screens, with pictures", "All screens, with pictures", "All screens, with pictures",
         "Where every screen of the app, the Host's pages and the installer is drawn, and what the app really shows.",
         "<strong>Built from the inventory, the old design files and the screenshots by <code>gen/atlas.py</code>; nothing is typed by hand.</strong> "
         "A picture is <b>from the app's own test</b> (the real screen code drawn with made-up songs; the test fails if the screen changes, so it is the app as built, but nobody has walked it), <b>from an emulator on a clean test server</b>, or <b>from the owner's phone</b>. Never from anybody's real library or account. A screen with no picture says so: nothing is faked.",
         "".join(body))
    print("atlas written:", summary)


if __name__ == "__main__":
    build()
