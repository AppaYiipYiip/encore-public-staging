#!/usr/bin/env python3
"""progress.json: the owner's roadmap progress bars, every number counted from the files.

    python docs/requirements/gen/progress.py      (from anywhere; writes docs/requirements/progress.json)

Where each count comes from:
  * the pictures: atlas-shots/dates.json (one entry per picture, with its build) and the walker's
    sidecars under design-captures/ (app.build and app.commit);
  * the design pages: the Page objects of gen/design_*.py, imported exactly as design_index.py does;
  * the Host's pages: the frames of the admin-web proposal (docs/design/proposals/admin-web);
  * the requirement cards: check.py's own parser, so the count agrees with the checker;
  * the critics' harsh round: harsh-round.json, a hand-kept list of passed card and screen ids beside each
    approved count (an id that does not exist is ignored and named; a missing or broken file is 0, never a crash);
  * the picture book: atlas.html, for the design pages it links.
"Today's main" is main's tip commit, read with git; a build counts as today's only when its commit is
that very commit (strict: an older commit on main's history is an older build).

Nothing is typed by hand. Standard library only.
"""
import collections
import datetime
import glob
import importlib
import importlib.util
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)                                # docs/requirements
ROOT = os.path.dirname(os.path.dirname(OUT))               # the repository
sys.path.insert(0, HERE)

import design_common as dc                                # noqa: E402
import replica_page as rp                                 # noqa: E402

PROGRESS = os.path.join(OUT, "progress.json")
HARSH = os.path.join(OUT, "harsh-round.json")   # the critics' second-round passes, kept by hand


# ------------------------------------------------------------------ git: main's tip, and how far a build is behind it
def git(*args):
    try:
        return subprocess.run(["git"] + list(args), cwd=ROOT, capture_output=True, text=True)
    except OSError:
        return None


def main_commit():
    """origin/main's tip (the real main; a local main may be stale), else main, else HEAD: full hash, or ''."""
    for ref in ("origin/main", "main", "HEAD"):
        r = git("rev-parse", "--verify", ref)
        if r is not None and r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    return ""


def same_commit(a, b):
    return bool(a and b and (a.startswith(b) or b.startswith(a)))


def behind(commit, main):
    """How many commits main has that this build's commit does not, or None when it is not on main's history."""
    if not commit or not main:
        return None
    r = git("merge-base", "--is-ancestor", commit, main)
    if r is None or r.returncode != 0:
        return None
    r = git("rev-list", "--count", commit + ".." + main)
    try:
        return int(r.stdout)
    except (AttributeError, TypeError, ValueError):
        return None


# ------------------------------------------------------------------ the pictures
def commit_of(build):
    """'183 (ef59b21f)' -> 'ef59b21f'; a bare hash stays; None when there is no build."""
    if not build:
        return None
    s = str(build)
    m = re.search(r"\(([0-9a-f]{7,40})\)", s)
    if m:
        return m.group(1)
    return s if re.fullmatch(r"[0-9a-f]{7,40}", s) else None


def number_of(build):
    m = re.match(r"\s*(\d+)", str(build or ""))
    return m.group(1) if m else None


def picture_builds():
    """(screen -> set of build commits or None, commit -> set of build numbers).

    A screen's set holds None for a picture with no build (a golden test, a web page). The walker's
    sidecars count too, so a screen the atlas does not show is still seen as photographed.
    """
    by_screen = collections.defaultdict(set)
    by_commit = collections.defaultdict(set)

    def add(sid, build, commit):
        if not re.fullmatch(r"[SW]-\d+", sid or ""):
            return
        c = commit or commit_of(build)
        by_screen[sid].add(c)
        if c and number_of(build):
            by_commit[c].add(number_of(build))

    dates = {}
    p = os.path.join(OUT, "atlas-shots", "dates.json")
    if os.path.exists(p):
        dates = json.load(open(p, encoding="utf-8"))
    for path in glob.glob(os.path.join(OUT, "atlas-shots", "*--*")):
        fn = os.path.basename(path)
        sid = fn.split("--", 1)[0]
        e = dates.get(fn, {})
        add(sid, e.get("build"), None)
    for path in glob.glob(os.path.join(OUT, "design-captures", "**", "*.json"), recursive=True):
        if os.path.basename(path) == "index.json":
            continue
        folder = os.path.basename(os.path.dirname(path))
        if not re.fullmatch(r"[SW]-\d+", folder):
            continue
        try:
            d = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        app = d.get("app") or {}
        add(folder, app.get("build"), app.get("commit"))
    return by_screen, by_commit


def build_words(by_commit, main):
    """'build 183 (ef59b21f) 2 commits behind, build 162 (b575189) 96 behind', computed."""
    rows = []
    for commit, nums in by_commit.items():
        d = behind(commit, main)
        rows.append((d if d is not None else 10 ** 6, f"build {'/'.join(sorted(nums))} ({commit[:8]}) "
                     + (f"{d} commits behind" if d is not None else "not on main's history")))
    return ", ".join(w for _, w in sorted(rows)) or "none"


def shot_bars(by_screen, by_commit, main):
    screens = [s for s in dc.INV if s.startswith("S-")]
    pictured = [s for s in screens if s in by_screen]
    today = [s for s in pictured if any(same_commit(c, main) for c in by_screen[s] if c)]
    older = [s for s in pictured if s not in today and any(by_screen[s])]
    no_build = len(pictured) - len(today) - len(older)
    dists = [d for d in (behind(c, main) for c in by_commit) if d is not None]
    span = f"{min(dists)} to {max(dists)} commits behind main" if dists else "distance unknown"
    return [
        dict(key="screens_today", label="Screens photographed from a build of today's main",
             done=len(today), total=len(screens),
             note=f"Only a picture whose build commit is main's tip counts; every picture is from an older commit ({span}), so none counts."),
        dict(key="screens_older", label="Screens photographed from older builds",
             done=len(older), total=len(screens),
             note=f"A screen with a picture from any build that is not main's tip: {build_words(by_commit, main)}; "
                  + (f"{no_build} screen(s) have only pictures with no build and count in neither bar." if no_build else "every pictured screen has a build.")),
    ]


def states_bar():
    seen = set()
    for path in glob.glob(os.path.join(OUT, "atlas-shots", "*--*")):
        sid, rest = os.path.basename(path).split("--", 1)
        if not re.fullmatch(r"[SW]-\d+", sid):   # NB-*: the navigation bar itself, not a screen
            continue
        state = rest.rsplit(".", 1)[0]
        if state.endswith("+gesture"):
            state = state[:-len("+gesture")]
        seen.add((sid, state))
    total = sum(len(dc.states_of(s)) for s in dc.INV)
    return dict(key="states_photographed", label="States photographed", done=len(seen), total=total,
                note=f"One per state group in the atlas (a swipe-gesture twin folded in); its names are not the "
                     f"inventory's, so this is {len(seen)} picture groups against the inventory's {total} states, not a "
                     f"matched count, and the walker's raw captures are not added on top.")


# ------------------------------------------------------------------ the critics' second, harsh round
def harsh_round(card_ids, screen_ids):
    """(passed card ids, passed screen ids, a note): what the critics' harsh second round passed.

    The list is kept by hand in docs/requirements/harsh-round.json:
    {"explanation": "...", "cards": ["REQ-..."], "screens": ["S-.."]}.
    An id that does not exist is ignored and named on the output. A missing or broken file means none
    passed and is said in the note: it never stops the roadmap page.
    """
    name = os.path.basename(HARSH)
    try:
        with open(HARSH, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return set(), set(), f"{name} is missing: 0 passed."
    except (OSError, ValueError) as e:
        return set(), set(), f"{name} cannot be read ({e}): 0 passed."
    if not isinstance(data, dict):
        return set(), set(), f"{name} is broken (it is not a JSON object): 0 passed."
    cards, screens = data.get("cards", []), data.get("screens", [])
    if not isinstance(cards, list) or not isinstance(screens, list):
        return set(), set(), f'{name} is broken ("cards" and "screens" must be lists of ids): 0 passed.'
    for kind, ids, known in (("card", cards, card_ids), ("screen", screens, screen_ids)):
        unknown = sorted({i for i in ids if isinstance(i, str)} - known)
        not_ids = [i for i in ids if not isinstance(i, str)]
        if unknown:
            print(f"{name}: ignoring {kind} ids that do not exist: " + ", ".join(unknown))
        if not_ids:
            print(f"{name}: ignoring {kind} entries that are not ids: " + ", ".join(repr(i) for i in not_ids))
    passed_cards = {i for i in cards if isinstance(i, str) and i in card_ids}
    passed_screens = {i for i in screens if isinstance(i, str) and i in screen_ids}
    return passed_cards, passed_screens, f"{name} lists {len(passed_cards)} card(s) and {len(passed_screens)} screen(s) that passed."


def passed_bar(bar, what, passed, counted, file_note,
               rule="A screen counts when its drawing is in the bar above and its id is in harsh-round.json."):
    """The "passed the harsh round" bar beside an approved bar: the same total, and only ids that exist count."""
    return dict(key=bar["key"] + "_harsh",
                label=f"{what} that passed the harsh round",
                done=len(set(counted) & passed),
                total=bar["total"],
                note=("The critics' second, harsh round is a stricter review after the first one: it asks whether a card "
                      f"or a drawing is right. {rule} {file_note}"))


# ------------------------------------------------------------------ the design set
def design_pages():
    """Every replica Page, imported as design_index.py does (design_common and design_index excluded)."""
    mods = sorted(os.path.basename(p)[:-3] for p in glob.glob(os.path.join(HERE, "design_*.py"))
                  if os.path.basename(p) not in ("design_common.py", "design_index.py"))
    pilots = []
    for m in mods:
        mod = importlib.import_module(m)
        pilots += [v for v in vars(mod).values() if isinstance(v, rp.Page) and v not in pilots]
    return pilots


def width_class(dev):
    """C under 600 dp, M 600 to 839, X 840 and up (ADR-R42); no T device exists in the kit."""
    w = dev["w"]
    return "C" if w < 600 else ("M" if w < 840 else "X")


def design_bars(pilots, passed_screens, file_note):
    screens = [s for s in dc.INV if s.startswith("S-")]
    targets = [f for pg in pilots for f in pg.frames if f["kind"] == "target"]
    phone = {f["screen"] for f in targets if width_class(f["dev"]) == "C"}
    medium = {f["screen"] for f in targets if width_class(f["dev"]) == "M"}
    tv = {f["screen"] for f in targets if width_class(f["dev"]) == "X" and f["dev"]["w"] >= 900 and f["dev"]["h"] < 700}
    areas = sorted({pg.area for pg in pilots if pg.area})
    rated = {s for pg in pilots for s in pg.screens}
    area_word = ", ".join(areas) if areas else "none"
    phone_bar = dict(key="design_phone", label="Screens with a phone design drawing (a target)", done=len(phone), total=len(screens),
                     note=f"A target is the drawn change over a replica of the built app; {len(areas)} of {len(dc.AREA_ORDER)} areas have a "
                          f"design page ({area_word}), so most screens have no drawing at all.")
    tablet_bar = dict(key="design_tablet", label="Screens with a tablet design drawing (a target)", done=len(medium), total=len(screens),
                      note="REQ-CLT-11 (SHOULD, still a draft) asks for every screen at tablet width; no drawing is made at 600 dp or wider.")
    foldable_bar = dict(key="design_foldable", label="Screens with a foldable design drawing (a target)", done=len(medium), total=len(screens),
                        note="REQ-CLT-11 asks for every width and posture; a foldable uses the same medium layout as a small tablet, and none is drawn.")
    tv_bar = dict(key="design_tv", label="TV screens drawn", done=len(tv), total=3,
                  note="Parked (D-18, D-58): REQ-CLT-03 (COULD, still a draft) asks for Home, Now playing and sign-in on a TV, and the "
                       "Host's pages never run on one (D-93, 22 Dec).")
    # A widget and an Android Auto tab have no card or screen id, so harsh-round.json cannot name them: no passed bar.
    return [
        phone_bar, passed_bar(phone_bar, "Phone drawings", passed_screens, phone, file_note),
        dict(key="design_screens_rated", label="Screens rated in the design set", done=len(rated), total=len(dc.INV),
             note="A screen counts once when any design page rates it; the rating says what to do with the screen, not that a drawing is done."),
        tablet_bar, passed_bar(tablet_bar, "Tablet drawings", passed_screens, medium, file_note),
        foldable_bar, passed_bar(foldable_bar, "Foldable drawings", passed_screens, medium, file_note),
        dict(key="design_widget", label="Home-screen widgets drawn (small and wide)", done=0, total=2,
             note="REQ-PLR-17 (COULD, still a draft) asks for a small and a wide widget, drawn and approved before building; neither is drawn."),
        dict(key="design_android_auto", label="Android Auto screens designed (its four tabs)", done=0, total=4,
             note="REQ-CLT-12 (SHOULD, still a draft) asks for a short tree with four tabs (Home, Playlists, Library, Downloaded); the tree is not drawn."),
        tv_bar, passed_bar(tv_bar, "TV drawings", passed_screens, tv, file_note),
    ]


# ------------------------------------------------------------------ the Host's browser pages
def host_bars():
    files = sorted(glob.glob(os.path.join(OUT, "..", "design", "proposals", "admin-web", "*.html")))
    c = collections.Counter()
    for path in files:
        s = open(path, encoding="utf-8").read()
        for m in re.finditer(r'<div class="([^"]*\b(?:frame|phone)\b[^"]*)"', s):
            cls = m.group(1)
            if "frame-cap" in cls:
                continue
            if "tablet" in cls:
                c["tablet"] += 1
            elif "phone" in cls or "narrow" in cls:
                c["phone"] += 1
            else:
                c["pc"] += 1
    total = sum(c.values())
    how = (f"Frames in the {len(files)} admin-web proposal pages: one drawing of a page or state at one width, so a page "
           f"drawn in many states counts many times; a 400 px narrow-window frame counts as phone (under 600 px, D-94).")
    return [
        dict(key="host_phone", label="Host's browser pages drawn at phone width", done=c["phone"], total=total, note=how),
        dict(key="host_tablet", label="Host's browser pages drawn at tablet width", done=c["tablet"], total=total, note=how),
        dict(key="host_pc", label="Host's browser pages drawn at PC width", done=c["pc"], total=total, note=how),
    ]


# ------------------------------------------------------------------ the requirement cards
def requirements():
    """Every requirement card and row, parsed by check.py's own parser (so the count agrees with the checker)."""
    spec = importlib.util.spec_from_file_location("reqcheck", os.path.join(OUT, "check.py"))
    check = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(check)
    reqs = []
    for name in sorted(f for f in os.listdir(OUT) if f.endswith(".html")):
        src = open(os.path.join(OUT, name), encoding="utf-8").read()
        reqs += check.parse_cards(name, src)
        reqs += check.parse_rows(name, src)
    return reqs


def cards_bar(reqs, passed_cards, file_note):
    approved_bar = dict(key="cards_approved", label="Requirement cards approved",
                        done=sum(1 for r in reqs if r["status"] == ["APPROVED"]), total=len(reqs),
                        note="A card counts only when its own status pill says APPROVED (check.py's parser is used); every card is DRAFT.")
    return [approved_bar, passed_bar(approved_bar, "Requirement cards", passed_cards, {r["id"] for r in reqs}, file_note,
                                     rule="A card counts when its id is in harsh-round.json.")]


# ------------------------------------------------------------------ the picture book
def linked_design_pages():
    pages = sorted(os.path.basename(p) for p in glob.glob(os.path.join(OUT, "design-*.html")))
    atlas_path = os.path.join(OUT, "atlas.html")
    atlas = open(atlas_path, encoding="utf-8").read() if os.path.exists(atlas_path) else ""
    linked = [p for p in pages if p in atlas]
    return dict(key="design_pages_linked", label="Design pages linked from the picture book (atlas.html)", done=len(linked),
                total=len(pages), note=f"The design-*.html pages in docs/requirements: {', '.join(pages) or 'none'}; the atlas links "
                                       f"{'none of them' if not linked else ', '.join(linked)}.")


# ------------------------------------------------------------------ write
def bars():
    main = main_commit()
    by_screen, by_commit = picture_builds()
    pilots = design_pages()
    reqs = requirements()
    passed_cards, passed_screens, harsh_note = harsh_round({r["id"] for r in reqs}, set(dc.INV))
    return (shot_bars(by_screen, by_commit, main) + [states_bar()]
            + design_bars(pilots, passed_screens, harsh_note) + host_bars()
            + cards_bar(reqs, passed_cards, harsh_note) + [linked_design_pages()])


def main():
    b = bars()
    doc = {"generated": datetime.date.today().isoformat(), "bars": b}
    with open(PROGRESS, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
        f.write("\n")
    for x in b:
        print(f'{x["key"]}: {x["done"]} of {x["total"]}')
    print(f"written: {os.path.relpath(PROGRESS, ROOT)}")


if __name__ == "__main__":
    main()
