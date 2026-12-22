"""design-index.html: the front page of the design set (D-86). Rewrites every design-<area>.html, lints all of them, then writes the index.

    python design_index.py      (from gen/); exit 1 on any hole

Every number on the index is computed from the Area objects of gen/design_<area>.py; nothing is typed.
"""
import collections
import glob
import hashlib
import html
import importlib
import json
import os
import sys

import design_common as dc
import replica_page as rp
import gen

MODS = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(dc.HERE, "design_*.py"))
              if os.path.basename(p) not in ("design_common.py", "design_index.py"))


def load():
    """Area pages drawn before D-87 (a module with A) and replica pages (any module global that is a replica_page.Page, D-87)."""
    areas, pilots = [], []
    for m in MODS:
        mod = importlib.import_module(m)
        if hasattr(mod, "A"):
            areas.append(mod.A)
        pilots += [v for v in vars(mod).values() if isinstance(v, rp.Page) and v not in pilots]
    areas.sort(key=lambda a: dc.AREA_ORDER.index(a.code) if a.code in dc.AREA_ORDER else 99)
    return areas, pilots


CAPS = os.path.join(dc.OUT, "design-captures")
# Found while building the replicas (10 Dec 2026), for the lead to apply at the next merge (the lead's list, plus three of mine).
FINDINGS = [
    ("REQ-PLR-04 and REQ-PLR-07 say Today EXISTS: the build has less than they state.",
     "Read against now_playing_screen.dart and mini_player.dart while building the S-31 replica, 10 Dec 2026."),
    ("req-plr.html calls S-30's states “linked”: they are not.", "The walker's capture S-30/stuck-playing-after-skip.png."),
    ("Is the mini player's 1.2 text-scale clamp allowed? No card states it.", "mini_player.dart:74-75."),
    ("The home-screen widget needs the proposed S-97 inventory row; where its strip goes is S-90's decision.", "The PLR pilot, 10 Dec 2026."),
    ("The proposed “Clear queue” K row may repeat the existing “Queue: Clear” row.", "The inventory's K rows."),
    ("The dark generated cover on the walker's Android 10 emulator is that emulator's drawing, not the app's: the same playlist on "
     "the Android 16 emulator draws the code's gradient. Captures of GradientFallback on encore_nb_a10 differ in colour for that reason.",
     "design-captures/S-17/empty-reopened.png beside empty-reopened-api36.png (the walker, 10 Dec 2026)."),
    ("The capture S-31--emu-now-playing-playing-and-liked.webp shows the heart empty: its name says liked.", "design-assets/captures."),
    ("The three first captures (encore_api36, design-assets/captures) carry a 4 px green line round the edge: the emulator's, left "
     "out of the pixel comparison.", "replica_check.py pixel_diff masks a 2 dp edge."),
]
VISUAL = os.path.join(dc.HERE, "visual-check.json")


def captures_of(sid):
    d = os.path.join(CAPS, sid)
    return sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png")) if os.path.isdir(d) else []


def source_of(sid, pilots):
    """Where a screen's drawings come from (D-87; the lead, 10 Dec 2026): the look always from a capture of the real app; the older design
    files (docs/design/directions) only for a screen that is not built, as input for its states and words; else the cards alone."""
    for pl in pilots:
        if sid in pl.screens:
            return f'capture: replicas on <a href="{pl.page}#{sid}">{pl.page}</a>'
    caps = captures_of(sid)
    if dc.is_built(sid):
        return f"capture ({len(caps)} in design-captures/{sid})" if caps else "capture (built; awaiting the walker)"
    if any(v == sid for v in dc.OLD_SID.values()):
        return "directions (not built: the states and words intended, checked against the cards, redrawn in the replica kit)"
    return "card only (not built, never drawn)"


def built_word(sid, built=None):
    """The Status column: a screen whose redraw is proposed says that it is built and that the redraw is not."""
    b = dc.is_built(sid) if built is None else built
    if b and "redraw proposed:" in dc.INV[sid]["today"]:
        return "built (redraw proposed, not built yet)"
    return "built" if b else "not built"


def visual_section():
    """The drawings made before D-87 that break a measured rule (gen/visual_check.py writes visual-check.json; run by hand, it needs a browser)."""
    if not os.path.exists(VISUAL):
        return "<p>Not run yet: gen/visual_check.py.</p>\n"
    R = json.load(open(VISUAL, encoding="utf-8"))
    root = os.path.dirname(dc.OUT)
    stale = [p for p, v in R["pages"].items() if not os.path.exists(os.path.join(root, p)) or hashlib.sha1(open(os.path.join(root, p), "rb").read()).hexdigest()[:12] != v["hash"]]
    tot = sum(v["figures"] for v in R["pages"].values())
    bad = sum(len(v["failing"]) for v in R["pages"].values())
    rule_n = collections.Counter(x["rule"] for v in R["pages"].values() for f in v["failing"] for x in {y["rule"]: y for y in f["fails"]}.values())
    out = [gen.p(f"gen/visual_check.py measured {tot} drawings in a browser: every phone drawing of the area pages and every frame of the older "
                 f"design files (docs/design/directions). <b>{bad} fail</b> at least one rule ("
                 + ", ".join(f"{k}: {n}" for k, n in rule_n.most_common()) + "). The rules: <i>cut</i> a string that does not fit its box, or cut "
                 "by a box under three of its lines tall; <i>spill</i> past the side of the frame; <i>pin</i> on the content or inside the phone "
                 "(pins belong in the margin with a leader line); <i>stand-in</i> a character drawn where an icon belongs; <i>nav</i> a bottom bar "
                 "of words with no icons; <i>name</i> a placeholder name. Every drawing below is replaced by a replica-based drawing when its area "
                 "is rolled out. At most four findings of each rule are shown per drawing."
                 + (f" <b>Stale:</b> {len(stale)} page(s) changed since the check ran ({', '.join(stale)}): run gen/visual_check.py again." if stale else ""))]
    for page, v in R["pages"].items():
        if not v["failing"]:
            continue
        href = page[len("requirements/"):] if page.startswith("requirements/") else "../" + page
        rows = []
        for f in v["failing"]:
            fid = f["id"] or "?"
            link = f'<a href="{href}#{fid}">{html.escape(fid)}</a>' if page.startswith("requirements/") and f["id"] else html.escape(fid)
            rows.append((link, "<br>".join(f'<span class="zn">{x["rule"]}</span> {html.escape(x["evidence"])}' for x in f["fails"])))
        out.append(gen.h3(f'<a href="{href}">{html.escape(page)}</a>: {len(v["failing"])} of {v["figures"]} drawings fail'))
        out.append('<div class="tablewrap">' + gen.table(["Drawing", "Rule broken, with what was measured"], rows) + "</div>")
    return "".join(out)


def lint_counts(c, homes):
    """The Counts table must add up and agree with the screens listed below it: the four ratings are every rated screen, the rated
    and the waiting are every screen of the inventory, and the parts of a cell count are its total."""
    P = []
    tally = {r: c["r_" + r] for r in dc.RATINGS}
    if sum(tally.values()) != c["rated"]:
        P.append(f"design-index counts: {tally} sums to {sum(tally.values())}, not the {c['rated']} screens rated")
    if c["rated"] + c["waiting"] != c["screens"]:
        P.append(f"design-index counts: {c['rated']} rated + {c['waiting']} waiting is {c['rated'] + c['waiting']}, "
                 f"not the {c['screens']} screens listed")
    if c["c_cells"] + c["x_cells"] != c["cells"]:
        P.append(f"design-index counts: {c['c_cells']} at C + {c['x_cells']} at X is not the {c['cells']} state cells")
    if c["own"] + c["kept"] + c["na"] + c["holes"] != c["cells"]:
        P.append(f"design-index counts: {c['own']} drawn + {c['kept']} kept + {c['na']} n/a + {c['holes']} holes "
                 f"is not the {c['cells']} state cells")
    if c["c_drawings"] + c["x_drawings"] != c["drawings"]:
        P.append(f"design-index counts: {c['c_drawings']} phone + {c['x_drawings']} browser drawings is not the {c['drawings']} drawings")
    for sid in homes:
        if sid not in dc.INV:
            P.append(f"design-index counts: {sid} is rated but is not in the inventory")
    return P


def lint_index(areas, pilots=()):
    P = []
    codes = [a.code for a in areas] + [pg.area for pg in pilots if pg.area and pg.area not in dc.PENDING]
    homes = collections.Counter(sid for pg in pilots for sid in pg.screens) + collections.Counter(sid for a in areas for sid in a.ratings)
    for sid, n in homes.items():
        if n > 1:
            P.append(f"design-index: {sid} is rated on {n} pages (one screen, one home)")
    fids = collections.Counter(f["fid"] for pg in pilots for f in pg.frames)
    for fid, n in fids.items():
        if n > 1:
            P.append(f"design-index: frame id {fid} is used on {n} pages (they share replica-check.json)")
    for c in codes:
        if c in dc.PENDING:
            P.append(f"design-index: {c} has a page but is still listed as pending in design_common.PENDING")
        if c not in dc.AREA_ORDER:
            P.append(f"design-index: {c} is not in design_common.AREA_ORDER")
    for c in dc.PENDING:
        if c not in dc.AREA_ORDER:
            P.append(f"design-index: pending area {c} is not in AREA_ORDER")
    missing = [c for c in dc.AREA_ORDER if c not in codes and c not in dc.PENDING]
    for c in missing:
        P.append(f"design-index: {c} is neither written nor pending (PENDING may only shrink when a page exists)")
    rated = {sid for a in areas for sid in a.ratings} | {sid for pg in pilots for sid in pg.screens}
    for sid, area in dc.AREA_OF.items():
        if area not in dc.PENDING and sid not in rated:
            P.append(f"design-index: {sid} ({area}) has no rating row")
    for sid in dc.INV:
        if sid not in dc.AREA_OF:
            P.append(f"design-index: {sid} is in the inventory but the coverage page gives it no area")
    return P


def homes_of(areas, pilots):
    """sid -> the one page that rates it: dict(page, rating, area or pilot, row). The index lists every screen once, and its Counts
    table is read from this, never from a separate tally."""
    homes = {}
    for pg in pilots:
        for sid, S in pg.screens.items():
            homes[sid] = dict(page=pg.page, rating=S["rating"], pilot=pg, row=S)
    for a in areas:
        for sid, r in a.ratings.items():
            homes[sid] = dict(page=a.page, rating=r["rating"], area=a, row=r)
    return homes


STATE_KEYS = ("cells", "c_cells", "x_cells", "own", "kept", "na", "holes", "extra_states", "pins", "changes",
              "c_drawings", "x_drawings")


def replica_summary(pg):
    """One replica page's counters, in design_common.summarise's keys: one cell per inventory state (a replica page draws the
    phone form, C), a state with frames is drawn here, a state with a written n/a is n/a, a missing one is a hole; every frame is
    a drawing."""
    s = collections.Counter()
    for sid, S in pg.screens.items():
        inv = dc.states_of(sid)
        for st in inv:
            v = S["states"].get(st)
            s["cells"] += 1
            s["c_cells"] += 1
            if v is None:
                s["holes"] += 1
            elif isinstance(v, str):
                s["na"] += 1
            else:
                s["own"] += 1
        s["extra_states"] += sum(1 for st, v in S["states"].items() if st not in inv and not isinstance(v, str))
    s["pins"] = 0
    s["changes"] = sum(1 for f in pg.frames if f["kind"] == "target" for ch in f["changes"] if not ch["what"].startswith("No change"))
    s["x_drawings"] = sum(1 for f in pg.frames if f["dev"]["w"] >= 840)  # X is expanded: 840 dp and up (ADR-R42)
    s["c_drawings"] = len(pg.frames) - s["x_drawings"]
    return s


def summary(areas, pilots, homes):
    """Every number of the Counts table: the state counters of both page kinds, and the screen counters from the homes the index
    lists (so a rated screen is never counted twice and a screen with no home is never counted as rated)."""
    c = collections.Counter()
    for a in areas:
        s = dc.summarise(a)
        for k in STATE_KEYS:
            c[k] += s[k]
    for pg in pilots:
        s = replica_summary(pg)
        for k in STATE_KEYS:
            c[k] += s[k]
    c["screens"] = len(dc.INV)
    c["rated"] = len(homes)
    c["waiting"] = c["screens"] - c["rated"]
    for r in dc.RATINGS:
        c["r_" + r] = sum(1 for h in homes.values() if h["rating"] == r)
    # a screen with no page yet is owed one drawing per inventory state (the replica pages draw the phone form)
    c["owed"] = sum(len(dc.states_of(sid)) for sid in dc.INV if sid not in homes)
    c["drawings"] = c["c_drawings"] + c["x_drawings"]
    c["cards"] = sum(len(a.needs) for a in areas)
    return c


def build():
    areas, pilots = load()
    probs = []
    for a in areas:
        probs += dc.write(a)
    for pl in pilots:
        probs += pl.write()
    probs += lint_index(areas, pilots)
    homes = homes_of(areas, pilots)
    # a hand-read state list fails only in a rolled-out area; in a pending one it is re-read when that area is written
    for sid, (h, _) in dc.STATE_OVERRIDES.items():
        if dc.cell_hash(dc.INV[sid]["states_cell"]) != h and dc.AREA_OF.get(sid) not in dc.PENDING:
            probs.append(f"design-index: STATE_OVERRIDES {sid}: the inventory's states changed; read them again")
    sums = {a.code: dc.summarise(a) for a in areas}
    tot = summary(areas, pilots, homes)
    probs += lint_counts(tot, homes)
    by_area = collections.defaultdict(list)
    for sid, a in dc.AREA_OF.items():
        by_area[a].append(sid)

    b = [dc.style_block(), '<div class="dset">\n']
    b.append(gen.h2("Counts (computed when this page was written)", "counts"))
    b.append(gen.table(["What", "Number"], [
        ("Screens in the inventory", tot["screens"]),
        ("Screens rated (a rating on an area page or a replica page)",
         f'{tot["rated"]} of {tot["screens"]}; {tot["waiting"]} wait for a rating'),
        ("KEEP / KEEP+ / REDESIGN / NEW", " / ".join(str(tot["r_" + r]) for r in dc.RATINGS)),
        ("State cells required by the inventory in the rated screens (one per state on a replica page; an area page also counts X "
         "for a browser form)",
         f'{tot["cells"]} ({tot["c_cells"]} at C, {tot["x_cells"]} at X)'),
        ("… drawn on a design page / kept from an existing drawing / n/a with the reason written / holes",
         f'{tot["own"]} / {tot["kept"]} / {tot["na"]} / {tot["holes"]}'),
        ("States on a page that the inventory does not list, with their target", tot["extra_states"]),
        ("State cells still owed by the screens with no page yet (at least; one per inventory state)", tot["owed"]),
        ("Drawings (phone C / browser X) and pins", f'{tot["drawings"]} ({tot["c_drawings"]} / {tot["x_drawings"]}); {tot["pins"]} pins'),
        ("Changes to the built app written down", tot["changes"]),
        ("Cards this design needs (proposed, no id)", tot["cards"]),
        ("Lint", "ok, no hole" if not probs else f"{len(probs)} hole(s): see the end of this page"),
    ]))
    b.append(gen.h2("Replica pages (D-87)", "pilot"))
    b.append(gen.p("The owner rejected drawings made with a drawing kit (D-87): the designs are replicas of the real app, rebuilt from its code "
                   "and checked against captures of build 183 (every element of the phone's accessibility tree, by words and place within 4 dp), "
                   "and a target is the replica plus only the changes written under it. The lead accepted the pilot on 10 Dec 2026 and the "
                   "areas are rolled out in the lead's order, one page each. "
                   "The owner asked whether the older design files (docs/design/directions, 64 screens) can be the starting point: the look of a built "
                   "screen always comes from a capture of the real app; the older files are input only for screens that are not built (what was "
                   "intended: the states and the words), checked against the cards and redrawn in the replica kit. The column “Source of its "
                   "drawings” below says which applies to each screen. A frame with no capture is built from the code alone and counted "
                   "as <i>unchecked</i>; “1:1” is claimed only where a node check passed."))
    R = json.load(open(rp.CHECK, encoding="utf-8")) if os.path.exists(rp.CHECK) else {"frames": {}}
    rows = []
    for pl in pilots:
        if not pl.area:
            continue
        today = [f for f in pl.frames if f["kind"] == "today"]
        ok = sum(1 for f in today if (R["frames"].get(f["fid"], {}).get("nodecheck") or {}).get("missing") == []
                 and not R["frames"][f["fid"]]["nodecheck"]["extra"] and not R["frames"][f["fid"]]["nodecheck"]["off"])
        inv = sum(len(dc.states_of(sid)) for sid in pl.screens)
        done = sum(1 for sid, S in pl.screens.items() for st in dc.states_of(sid) if st in S["states"])
        rows.append((f'<a href="{pl.page}">{pl.page}</a>', pl.area, len(pl.screens), f"{done} of {inv}", len(today),
                     ok, sum(1 for f in today if not f["capture"]), sum(1 for f in today if f["capture"] and not f["dump"]),
                     sum(1 for f in pl.frames if f["kind"] == "target"), sum(1 for f in pl.frames if f["kind"] == "new"),
                     len(rp.owed(pl)) or "none"))
    b.append(gen.table(["Page", "Area", "Screens rated", "Inventory states drawn (or n/a with its reason)", "Frames as built", "1:1 (node check passed)",
                        "Unchecked: no capture", "Unchecked: capture without a dump", "Targets", "New (not built)", "Still owed"], rows)
             if rows else "<p>None yet.</p>\n")
    b.append(gen.h2("Findings for the lead", "findings"))
    b.append(gen.p("What the rollout found that the requirement pages or the walker should know; the lead applies them at the next merge."))
    b.append(gen.table(["Finding", "Evidence"], [(html.escape(x), html.escape(y)) for x, y in FINDINGS]
                       + [(html.escape(x) + f' (<a href="{pl.page}#findings">{pl.page}</a>)', html.escape(y)) for pl in pilots for x, y in pl.findings]))
    b.append(gen.h2("Areas", "areas"))
    rows = []
    for c in dc.AREA_ORDER:
        sids = sorted(by_area.get(c, []))
        a = next((x for x in areas if x.code == c), None)
        pg = next((x for x in pilots if x.area == c), None)
        if pg:
            inv = sum(len(dc.states_of(sid)) for sid in pg.screens)
            done = sum(1 for sid, S in pg.screens.items() for st in dc.states_of(sid) if st in S["states"])
            rows.append((c, f'<a href="{pg.page}">{pg.page}</a>', len(sids), len(pg.screens), f"{done} of {inv} (replica frames or n/a)",
                         len(pg.frames), sum(len(f["changes"]) for f in pg.frames if f["kind"] == "target"),
                         "written" if c not in dc.PENDING else "being rolled out"))
        elif a:
            s = sums[c]
            rows.append((c, f'<a href="{a.page}">{a.page}</a>', len(sids), s["rated"], f'{s["cells"] - s["holes"]} of {s["cells"]}',
                         f'{len(a.drawings)}', s["changes"], "written"))
        else:
            rows.append((c, "—", len(sids), 0, "—", "—", "—", "pending (not rolled out yet)"))
    b.append(gen.table(["Area", "Page", "Screens", "Rated", "State cells with a target", "Drawings", "Changes to the built app", "State"], rows))

    b.append(gen.h2("Every screen of the inventory", "screens"))
    rows = []
    rating_of = {sid: (a, a.ratings[sid]) for a in areas for sid in a.ratings}
    for sid, inv in dc.INV.items():
        area = dc.AREA_OF.get(sid, "?")
        h = homes.get(sid)
        if h and "pilot" in h:
            S = h["row"]
            rows.append((f'<a href="{h["page"]}#{sid}">{sid}</a>', html.escape(inv["name"][:70]), area, f'<span class="zn">{S["rating"]}</span>',
                         " ".join(f'<span class="zn">{c}</span>' for c, _ in S["reasons"]), built_word(sid)))
        elif h:
            a, r = h["area"], h["row"]
            codes = " ".join(f'<span class="zn">{c}</span>' for c, _ in r["reasons"]) or "—"
            rows.append((f'<a href="{a.page}#{sid}">{sid}</a>', html.escape(inv["name"][:70]), area, f'<span class="zn">{r["rating"]}</span>', codes,
                         built_word(sid, a.built(sid))))
        else:
            rows.append((sid, html.escape(inv["name"][:70]), area, '<span class="small">not rated yet: the area is pending</span>', "—",
                         built_word(sid)))
    rows = [r + (source_of(r[0].split('>')[1].split('<')[0] if r[0].startswith("<a") else r[0], pilots),) for r in rows]
    b.append('<div class="tablewrap">' + gen.table(["Screen", "Name", "Area", "Rating", "Reasons", "Status", "Source of its drawings"], rows) + "</div>")
    b.append(gen.h2("Drawings that fail the visual check", "visualfail"))
    b.append(visual_section())

    b.append(gen.h2("The cards written on 10 Dec 2026 from older task documents", "cards10"))
    rows = []
    for card in dc.CARDS_10DEC:
        where = None
        for a in areas:
            if card in a.cards_drawn:
                where = f'{a.resolve(a.cards_drawn[card], a.page)} (<a href="{a.page}">{a.page}</a>)'
        rows.append((card, where or '<span class="small">pending: its area is not rolled out yet</span>'))
    b.append(gen.table(["Card", "Where it is drawn, or why it has no screen of its own"], rows))

    b.append(gen.h2("Built screens that have no picture of the app", "nopicture"))
    rows = []
    for sid in dc.BUILT_NO_PICTURE:
        a = rating_of.get(sid)
        rows.append((sid, html.escape(dc.INV[sid]["name"][:80]), dc.AREA_OF.get(sid), f'<a href="{a[0].page}#{sid}">drawn from its code</a>' if a else "pending"))
    b.append(gen.table(["Screen", "Name", "Area", "State"], rows))

    b.append(gen.h2("Cards this design needs (for the lead)", "needs"))
    b.append(gen.p("Behaviours a drawing shows that no card states. None is an id: the lead writes each card, or refuses it and the drawing changes."))
    rows = [(f"{lbl} ({a.code})", a.resolve(st, a.page), a.resolve(why, a.page), ", ".join(sc)) for a in areas for lbl, st, why, sc in a.needs]
    b.append(gen.table(["Proposed", "Statement", "Why", "Screens"], rows) if rows else "<p>None.</p>\n")
    inv_rows = [tuple(a.resolve(c, a.page) for c in r) for a in areas for r in a.inv_rows]
    if inv_rows:
        b.append(gen.h3("Inventory rows this design needs"))
        b.append(gen.table(["Proposed", "Screen", "Why", "Card"], inv_rows))
    am = [(f"{a.resolve(w, a.page)} ({a.code})", a.resolve(y, a.page)) for a in areas for w, y in a.amend]
    if am:
        b.append(gen.h3("Existing drawings and cards the design pages contradict"))
        b.append(gen.table(["What", "Why"], am))

    b.append(gen.h2("The fixed lists", "codes"))
    b.append(gen.table(["Rating", "Meaning"], list(dc.RATINGS.items())))
    b.append(gen.table(["Reason code", "Meaning"], list(dc.REASONS.items())))
    b.append(gen.p("A REDESIGN and a KEEP+ need at least one reason code, and every code names its evidence. A KEEP needs none; its changes to the built app "
                   "are still written when the build differs from the kept drawing. NEW is only for a screen that is not built and has no frame in the old design files."))

    b.append(gen.h2("The colours a drawing may use", "tokens"))
    rows = []
    for n in dc._TOK_NAMES:
        hx, a_ = dc.TOK["dark"][n]
        lh, la = dc.TOK["light"][n]
        rows.append((f"<code>{n}</code>", f"<code>--t-{dc.CSS_NAME[n]}</code>", f"#{hx}" + (f" at {a_:.2f}" if a_ < 1 else ""), f"#{lh}" + (f" at {la:.2f}" if la < 1 else "")))
    hues, sat, light = dc.TOK["art_rule"]
    rows.append(("cover tints (<code>tintFor</code>)", "<code>--t-art-0</code> to <code>--t-art-7</code>",
                 ", ".join("#" + h for h in dc.TOK["art"]), f"hues {', '.join(str(int(h)) for h in hues)}; saturation {sat}, lightness {light}"))
    b.append(gen.p("Read from <code>app/lib/design/tokens.dart</code> each time the pages are written. The drawings are in the dark theme, the app's default. "
                   "The lint fails on any other colour in a drawing: a hex value, an rgb() or hsl() value, or a named colour."))
    b.append(gen.table(["Token", "Variable", "Dark", "Light"], rows))

    b.append(gen.h2("How the lint works", "lint"))
    b.append(gen.ul([
        "Every screen of an area that has a page has a rating row; the areas still to roll out are listed in <code>design_common.PENDING</code>, which may only shrink.",
        "Every state the inventory lists for a screen has a target at C, and at X when the screen's classes include X (the browser client, REQ-CLT-02): a drawing on the page, "
        "a frame of the old design files that exists and is labelled with that screen, a requirement drawing that exists and uses only the tokens, or n/a with the reason written. "
        "A screen with a browser form has at least one X drawing. Where the inventory's states cell is prose, the states are written in <code>STATE_OVERRIDES</code>, tied to a hash of the cell.",
        "Every pin of a drawing is listed under it, and every list item names a requirement id that a page defines.",
        "No colour outside the tokens and no word Spotify inside a drawing (the rating rows may name it: they compare arrangements).",
        "Every <code>file:line</code> cited on a page exists; every redesigned built screen has its changes to the built app written down.",
        "Nothing is typed: the counts above and on each page are computed by <code>gen/design_index.py</code>.",
    ]))
    b.append(gen.h2("Lint result", "result"))
    b.append(gen.p("ok: no hole." if not probs else "<br>".join(html.escape(p) for p in probs)))
    b.append("</div>\n")
    gen.page("design-index.html", "Designs: the index", "Designs", "Designs: every screen, every state",
             "The design set D-86 asks for: every screen of the inventory rated Keep, Redesign or New against a fixed list of reasons, every state drawn at "
             "the phone's size and, where the screen has one, the browser's, or a written reason it does not apply. Area pages are written one at a time, the player first.",
             dc.BANNER, "".join(b))
    probs += [f"design-index.html: {m}" for m in dc.tag_problems(open(os.path.join(dc.OUT, "design-index.html"), encoding="utf-8").read())]
    return probs, tot


if __name__ == "__main__":
    probs, tot = build()
    if probs:
        print(f"{len(probs)} hole(s)")
        for p in probs:
            print("  " + p)
        sys.exit(1)
    print(f"design-index: {tot['rated']} screens rated, {tot['cells']} state cells ({tot['own']} drawn, {tot['kept']} kept, {tot['na']} n/a), "
          f"{tot['drawings']} drawings, {tot['changes']} changes")
    print("ok")
