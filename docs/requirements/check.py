#!/usr/bin/env python3
"""Lint the requirements baseline and rebuild its traceability page.

    python -I docs/requirements/check.py            lint + rebuild traceability.html
    python -I docs/requirements/check.py --check    lint only; fails if traceability.html is stale

What it checks (docs/requirements/04-implementation-rules.html, check E2):
  * every requirement has a unique id (REQ-<AREA>-<nn>), a priority, exactly one source tag,
    a state, an acceptance, a verification method and a test case id (TC-<AREA>-<nn>);
  * every REQ-/TC- reference anywhere in the pages points at a requirement that exists;
  * every screen of docs/design/00-screen-inventory.md is on the coverage page;
  * every page in the navigation (req.js) exists and every local link in a page resolves;
  * the APPROVED pills on the pages and the approvals table of index.html section 6 agree: a card is approved
    exactly when the advisor's ruling of 22 Dec 2026 approves it (the owner approves through the advisor; the
    owner's words are quoted there).

Standard library only. Nothing in the pages is a secret; nothing here reads the network.
"""
import html
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
INVENTORY = os.path.join(HERE, "..", "design", "00-screen-inventory.md")
SOURCES = {"p-owner": "OWNER", "p-ref": "REFERENCE", "p-carried": "CARRIED", "p-prop": "PROPOSAL"}
PRIOS = {"m-must": "MUST", "m-should": "SHOULD", "m-could": "COULD"}
TODAYS = {"s-exists": "EXISTS", "s-partial": "PARTIAL", "s-missing": "MISSING",
          "s-wrong": "WRONG", "s-unknown": "UNKNOWN"}
STATUSES = {"p-draft": "DRAFT", "p-approved": "APPROVED"}
ID_RE = re.compile(r"REQ-[A-Z]{2,4}-\d{2}")
TC_RE = re.compile(r"TC-[A-Z]{2,4}-\d{2}")

problems = []
AREA_NAMES = {"NFR": "Speed, quality and limits", "LST": "Lists", "PLY": "Playlists", "JAM": "Jam",
              "REL": "Integration and release", "MNT": "Maintenance"}


def bad(page, rid, msg):
    problems.append(f"{page}: {rid or '-'}: {msg}")


def read(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return f.read()


def pills(fragment):
    found = re.findall(r'class="pill ([a-z0-9-]+)"', fragment)
    return found


def text_of(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def title_of(fragment):
    m = re.search(r'<span class="title">(.*?)</span>', fragment, re.S)
    return text_of(m.group(1)).strip() if m else ""


def parse_cards(page, src):
    """Requirement cards: <div class="req" id="REQ-..."> ... </div> (the area pages)."""
    out = []
    for m in re.finditer(r'<div class="req" id="(REQ-[A-Z]+-\d+)">(.*?)</dl></div>', src, re.S):
        rid, body = m.group(1), m.group(2)
        head = body.split("</header>")[0]
        p = pills(head)
        src_tags = [SOURCES[c] for c in p if c in SOURCES]
        prio = [PRIOS[c] for c in p if c in PRIOS]
        status = [STATUSES[c] for c in p if c in STATUSES]
        dl = body.split("</header>", 1)[1]
        dts = {text_of(a).strip(): b for a, b in re.findall(r"<dt>(.*?)</dt><dd>(.*?)</dd>", dl, re.S)}
        today_dd = dts.get("Today") or next((b for a, b in dts.items() if a.startswith("As ")), "")
        today = [TODAYS[c] for c in pills(today_dd) if c in TODAYS]
        ver = dts.get("Verification", "")
        out.append(dict(id=rid, page=page, title=title_of(head), prio=prio, source=src_tags,
                        full=text_of(re.sub(r"<dt>Source</dt><dd>.*?</dd>", "", body, flags=re.S)),  # the owner's own words may name the advisor
                        status=status, today=today,
                        has_acc=bool(text_of(dts.get("Acceptance", "")).strip()),
                        has_ver=bool(text_of(ver).strip()),
                        tc=TC_RE.findall(text_of(ver)),
                        screens=sorted(set(re.findall(r"\b[SW]-\d{2}\b", text_of(dl))))))
    return out


def parse_rows(page, src):
    """Requirement rows: <tr id="REQ-..."> with the 7 columns of the table pages."""
    out = []
    for m in re.finditer(r'<tr id="(REQ-[A-Z]+-\d+)">(.*?)</tr>', src, re.S):
        rid, body = m.group(1), m.group(2)
        cells = re.findall(r"<td[^>]*>(.*?)</td>", body, re.S)
        if len(cells) < 7:
            bad(page, rid, f"row has {len(cells)} cells, expected 7 (id, statement, pri, source, acceptance, verify, today)")
            continue
        p_src = pills(cells[3])
        p_today = pills(cells[6])
        title = text_of(cells[1]).strip()
        p_status = [STATUSES[c] for c in pills(body) if c in STATUSES]
        out.append(dict(id=rid, page=page, title=title[:110], full=text_of(body),
                        prio=[PRIOS[c] for c in pills(cells[2]) if c in PRIOS],
                        source=[SOURCES[c] for c in p_src if c in SOURCES],
                        status=p_status or ["DRAFT"],  # a row without a pill is a draft; approvals are also on index.html
                        today=[TODAYS[c] for c in p_today if c in TODAYS],
                        has_acc=bool(text_of(cells[4]).strip()),
                        has_ver=bool(text_of(cells[5]).strip()),
                        tc=TC_RE.findall(text_of(cells[5])),
                        screens=[]))
    return out


STRICT_PAGES = {"req-rec.html", "req-ins.html"}  # new areas: no control may lack its zone and class (REQ-NFR-18, 19)
BASELINE = os.path.join(HERE, "controls-where-baseline.json")


def zone_ratchet(pages):
    """Every row of a control table names a zone (Z1..Z11) and a response class (I, L, S, J) (REQ-NFR-18, 19).

    A ratchet, not a switch: the older area pages still have rows without them, counted per page in controls-where-baseline.json;
    the count of a page may only go down (lower the number with `--write-baseline` when you fill rows), a strict page may have none missing.
    """
    import json
    missing = {}
    total = 0
    for name in pages:
        s = read(name)
        n = 0
        for table in re.findall(r'<table class="controls">(.*?)</table>', s, re.S):
            for tr in re.findall(r"<tr>(.*?)</tr>", table, re.S)[1:]:
                total += 1
                if not (re.search(r"\bZ(?:[1-9]|1[01])\b", tr) and re.search(r'<span class="zn">[ILSJ]</span>', tr)):
                    n += 1
        if n:
            missing[name] = n
    if "--write-baseline" in sys.argv:
        with open(BASELINE, "w", encoding="utf-8", newline="\n") as f:
            json.dump(missing, f, indent=1, sort_keys=True)
            f.write("\n")
    base = json.load(open(BASELINE, encoding="utf-8")) if os.path.exists(BASELINE) else {}
    for name, n in sorted(missing.items()):
        if name in STRICT_PAGES:
            bad(name, None, f"{n} control(s) without a zone and a class (REQ-NFR-18, 19): use K(...) rows")
        elif n > base.get(name, 0):
            bad(name, None, f"{n} controls lack a zone and a class, the baseline allows {base.get(name, 0)}: new rows must use K(...) (REQ-NFR-18, 19)")
    done = total - sum(missing.values())
    print(f"controls with a zone and a class: {done} of {total} (the rest are in the baseline and may only go down)")


def main():
    check_only = "--check" in sys.argv
    pages = sorted(f for f in os.listdir(HERE) if f.endswith(".html"))
    reqs = []
    for name in pages:
        s = read(name)
        reqs += parse_cards(name, s)
        reqs += parse_rows(name, s)

    # --- per-requirement lint
    seen = {}
    for r in reqs:
        rid = r["id"]
        if not ID_RE.fullmatch(rid):
            bad(r["page"], rid, "id is not REQ-<AREA>-<nn>")
        if rid in seen:
            bad(r["page"], rid, f"duplicate id (also on {seen[rid]})")
        seen[rid] = r["page"]
        if len(r["prio"]) != 1:
            bad(r["page"], rid, "needs exactly one priority (MUST/SHOULD/COULD)")
        if len(r["source"]) != 1:
            bad(r["page"], rid, f"needs exactly one source tag, has {r['source']}")
        if r["source"] == ["OWNER"] and "advisor" in r["full"].lower():
            bad(r["page"], rid, "tagged OWNER but the text mentions the advisor: a number or rule the advisor chose makes it PROPOSAL "
                "(split it: an OWNER core and a PROPOSAL detail), see 02-requirements-method.html")
        if len(r["status"]) != 1:
            bad(r["page"], rid, "needs exactly one status pill")
        if len(r["today"]) < 1:
            bad(r["page"], rid, "needs a state (EXISTS/PARTIAL/MISSING/WRONG/UNKNOWN)")
        if not r["has_acc"]:
            bad(r["page"], rid, "acceptance is empty")
        if not r["has_ver"]:
            bad(r["page"], rid, "verification is empty")
        if not r["tc"]:
            bad(r["page"], rid, "no test case id (TC-<AREA>-<nn>)")
        else:
            area = rid.split("-")[1]
            if not any(tc.split("-")[1] == area for tc in r["tc"]):
                bad(r["page"], rid, f"needs a test case of its own area (TC-{area}-nn); other areas' cases may be added")

    # --- the approvals table of index.html section 6 and the pills on the pages say the same thing
    def approval_rows():
        s = read("index.html")
        m = re.search(r'<h2 id="approvals".*?</h2>(.*?)(?=<h2|</main>)', s, re.S)
        rows = []
        for tr in re.findall(r"<tr>(.*?)</tr>", m.group(1), re.S) if m else []:
            cells = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            link = re.search(r'<a href="([^"#]+\.html)">', cells[0]) if cells else None
            if len(cells) == 4 and link:
                rows.append(dict(page=link.group(1), ruling=text_of(cells[1]).strip(),
                                 date=text_of(cells[2]).strip(), by=text_of(cells[3]).strip()))
        return rows

    rows = approval_rows()
    if not rows:
        bad("index.html", None, "section 6 has no approvals table (the ruling of each area page)")
    approved_by_table = {}
    for row in rows:
        page = row["page"]
        if page in approved_by_table:
            bad("index.html", page, "is ruled on twice in section 6")
            continue
        on_page = {r["id"] for r in reqs if r["page"] == page}
        if not on_page:
            bad("index.html", page, "the approvals table names a page with no requirements")
            continue
        if row["date"] != "22 Dec 2026":
            bad("index.html", page, "the approval does not carry the date 22 Dec 2026")
        if "advisor" not in row["by"].lower():
            bad("index.html", page, "the approval does not say it was the advisor's")
        named = set(ID_RE.findall(row["ruling"]))
        for unknown in sorted(named - on_page):
            bad("index.html", page, f"the ruling names {unknown}, which is not on that page")
        ruling = row["ruling"]
        if ruling.startswith("APPROVED EXCEPT"):
            expected = on_page - named
        elif ruling.startswith("NOT YET"):
            expected = named & on_page
        elif ruling.startswith("APPROVED"):
            expected = on_page
        else:
            bad("index.html", page, f'the ruling is not APPROVED, APPROVED EXCEPT or NOT YET: "{ruling[:70]}"')
            continue
        approved_by_table[page] = expected
    for page in sorted({r["page"] for r in reqs} - set(approved_by_table)):
        bad("index.html", page, "has requirements but no row in the approvals table")
    for r in reqs:
        actual = "APPROVED" in r["status"]
        if r["page"] in approved_by_table:
            expected = r["id"] in approved_by_table[r["page"]]
            if expected and not actual:
                bad(r["page"], r["id"], "the approvals table approves it but it has no APPROVED pill")
            if actual and not expected:
                bad(r["page"], r["id"], "it has an APPROVED pill but the approvals table does not approve it")
        elif actual:
            bad(r["page"], r["id"], "it has an APPROVED pill but its page has no row in the approvals table")

    # --- no question is left for a newcomer (D-87: "lets do all the thinking now"; D-88). Only the gate steps and the release key stay
    #     the owner's (approval is the advisor's since 22 Dec 2026); every other decision is taken and says so (the owner may overrule).
    open_re = re.compile(r"decisions? owed|is decision A-\d+|owed \(A-\d+\)|Open, does not hold the work|whose mechanism is owed", re.I)
    for name in pages:
        s = read(name)
        for m in open_re.finditer(s):
            bad(name, None, f"a decision is still left open (\"{m.group(0)}\"): decide it with the advisor and record it (D-88)")
        for m in re.finditer(r"<td>The owner</td></tr>", s):
            bad(name, None, "a decision table still says the owner decides: decide it with the advisor (D-88), or move it to the owner's steps")

    # --- references resolve
    defined = set(seen)
    for name in pages:
        s = read(name)
        body = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", s, flags=re.S)
        for ref in sorted(set(ID_RE.findall(body))):
            if ref not in defined:
                bad(name, ref, "referenced but not defined on any page")

    # --- navigation and local links
    js = read("req.js")
    for p in re.findall(r"'([\w.-]+\.html)'", js):
        if not os.path.exists(os.path.join(HERE, p)):
            bad("req.js", p, "navigation lists a page that does not exist")
    for name in pages:
        s = read(name)
        ids_in_page = set(re.findall(r'id="([^"]+)"', s))
        for href in re.findall(r'<a href="([^"]+)"', s):
            if href.startswith(("http", "mailto:", "..", "#")):
                if href.startswith("#") and href[1:] not in ids_in_page:
                    bad(name, href, "anchor not found on the page")
                continue
            target, _, frag = href.partition("#")
            tp = os.path.join(HERE, target)
            if not os.path.exists(tp):
                bad(name, href, "link target does not exist")
            elif frag and f'id="{frag}"' not in read(target):
                bad(name, href, "anchor not found on the target page")

    # --- every screen of the inventory is on the coverage page
    cov = read("02-coverage.html")
    inv = open(INVENTORY, encoding="utf-8").read()
    screens = sorted(set(re.findall(r"^\| ((?:S|W)-\d+) \|", inv, re.M)))
    for sid in screens:
        if f'<td class="id">{sid}</td>' not in cov:
            bad("02-coverage.html", sid, "screen of the inventory is missing from the coverage page")
    for sid in set(re.findall(r'<td class="id">((?:S|W)-\d+)</td>', cov)):
        if sid not in screens:
            bad("02-coverage.html", sid, "coverage lists a screen the inventory does not have")

    # --- every control of the code is accounted for on the page of the area that owns its screen (once that page is written)
    import importlib.util, json
    spec = importlib.util.spec_from_file_location("controls", os.path.join(HERE, "controls.py"))
    ctl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ctl)
    asbuilt = json.loads(read("controls-asbuilt.json"))
    area_of, page_of = {}, {}
    for sid, area, href in re.findall(r'<td class="id">((?:S|W)-\d+)</td>.*?<td><code>([A-Z]+)</code></td>.*?<td>.*?(?:<a href="(req-[\w-]+\.html)">)?', cov):
        area_of[sid] = area
    for tr in re.findall(r"<tr>.*?</tr>", cov, re.S):
        m1 = re.search(r'<td class="num">\d+</td><td><strong>.*?</strong><br><code>([A-Z]+)</code></td>', tr, re.S)
        m2 = re.search(r'<a href="(req-[\w-]+\.html)">', tr)
        if m1 and m2:
            page_of[m1.group(1)] = m2.group(1)
    page_text = {a: ctl.norm(text_of(read(h))) for a, h in page_of.items()}
    unaccounted = 0
    for row in asbuilt:
        for it in row["items"]:
            if it["kind"] not in ctl.BUTTONLIKE:
                continue
            sid = ctl.primary(row, it)
            area = area_of.get(sid)
            key = ctl.key_of(it["text"])
            if area in page_text and key and key not in page_text[area]:
                unaccounted += 1
                bad(page_of[area], f'{row["file"].split("/")[-1]}:{it["line"]}',
                    f'control not accounted for on the page of area {area} (screen {sid}): "{it["text"][:70]}" -- add it to the controls table or the kept-as-built list')

    # --- traceability page
    order = ["NFR", "LST", "PLY", "JAM", "REL", "MNT"]  # the order of the planning page; unknown areas last
    reqs.sort(key=lambda r: (order.index(r["id"].split("-")[1]) if r["id"].split("-")[1] in order else 99,
                             r["id"].split("-")[1], int(r["id"].split("-")[2])))
    areas = {}
    for r in reqs:
        areas.setdefault(r["id"].split("-")[1], []).append(r)
    counts = {k: sum(1 for r in reqs if r["today"] and r["today"][0] == k) for k in TODAYS.values()}
    by_src = {v: sum(1 for r in reqs if r["source"] == [v]) for v in SOURCES.values()}
    by_prio = {v: sum(1 for r in reqs if r["prio"] == [v]) for v in PRIOS.values()}
    out = ['''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Encore requirements: traceability</title>
<link rel="stylesheet" href="req.css">
</head>
<body>
<div class="layout"><main>
<p class="small"><a href="index.html">Baseline</a> › Traceability</p>
<h1>Traceability: every requirement, one line</h1>
<p class="lead">Generated by <code>python -I docs/requirements/check.py</code>; do not edit by hand. A requirement is traced when it has a source, a screen or area, an acceptance and a test case. The columns "Built" and "Verified" are empty until implementation and testing happen: nothing is implemented under the freeze (D-77).</p>
<div class="banner"><strong>GENERATED from the pages as they are. APPROVED is the advisor's ruling of 22 Dec 2026 (in the owner's place); nothing is IMPLEMENTED or VERIFIED yet.</strong></div>''']
    out.append("<h2>Totals</h2><table><tr><th>Requirements</th><th>By priority</th><th>By source</th><th>By state</th></tr><tr>")
    out.append(f"<td class=\"num\">{len(reqs)}</td>")
    out.append("<td>" + ", ".join(f"{k} {v}" for k, v in by_prio.items()) + "</td>")
    out.append("<td>" + ", ".join(f"{k} {v}" for k, v in by_src.items()) + "</td>")
    out.append("<td>" + ", ".join(f"{k} {v}" for k, v in counts.items()) + "</td></tr></table>")
    out.append('<p class="small">PROPOSAL means a number or rule in the requirement is the advisor\'s; the advisor decides it in the owner\'s place (22 Dec 2026) and the owner may overrule. A high PROPOSAL count is expected in a first draft; it is the review list.</p>')
    pill_of = {v: k for k, v in {**SOURCES, **PRIOS, **TODAYS}.items()}
    for area, rs in areas.items():
        out.append(f'<h2 id="{area}">{AREA_NAMES.get(area, area)} <span class="small">({area})</span></h2><div class="tablewrap"><table><tr><th>ID</th><th>Requirement</th><th>Pri</th><th>Source</th><th>State</th><th>Test</th><th>Page</th><th>Status</th><th>Built</th><th>Verified</th></tr>')
        for r in rs:
            title = html.escape(r["title"] or "")
            out.append(
                f'<tr><td class="id"><a href="{r["page"]}#{r["id"]}">{r["id"]}</a></td><td>{title}</td>'
                f'<td><span class="pill {pill_of.get(r["prio"][0], "")}">{r["prio"][0] if r["prio"] else "?"}</span></td>'
                f'<td><span class="pill {pill_of.get(r["source"][0], "")}">{r["source"][0] if r["source"] else "?"}</span></td>'
                f'<td><span class="pill {pill_of.get(r["today"][0], "")}">{r["today"][0] if r["today"] else "?"}</span></td>'
                f'<td>{", ".join(r["tc"]) or "—"}</td><td><a href="{r["page"]}">{r["page"]}</a></td>'
                f'<td>{r["status"][0] if r["status"] else "?"}</td><td>—</td><td>—</td></tr>')
        out.append("</table></div>")
    out.append('</main></div>\n<script src="req.js"></script>\n</body>\n</html>\n')
    new = "\n".join(out)
    path = os.path.join(HERE, "traceability.html")
    if check_only:
        old = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
        if old != new:
            bad("traceability.html", None, "is stale: run `python -I docs/requirements/check.py`")
    else:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)

    zone_ratchet(pages)

    print(f"{len(reqs)} requirements in {len(areas)} areas; {len(screens)} screens in the inventory")
    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems:
            print("  " + p)
        return 1
    print("ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
