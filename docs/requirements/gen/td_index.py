"""td-index.html: the index of the technical design. Every number on it is computed: the coverage from the td-*.html pages on disk (the JSON
block each carries, and the lint run again on each), the requirement counts from the requirement pages, the migration numbers, the schema
version, the error codes and the feature words from the code. python td_index.py (from gen/), after the area pages; exit 1 on a hole."""
import json
import os
import re
import sys

from td_common import *  # noqa: F401,F403

S = "server/encore_server/encore_server/"
A = "app/lib/"
D17 = "docs/17-api-and-sync-contract.md"
D18 = "docs/18-data-model-and-migration.md"

# The order the areas are written in (the lead's, 10 Dec 2026); the playlist page holds two areas (LST and PLY) and gets one td page.
ORDER = [("PLR", "td-plr.html", ["PLR"]), ("SRV", "td-srv.html", ["SRV"]), ("LST", "td-lst.html", ["LST", "PLY"]), ("SRC", "td-src.html", ["SRC"]),
         ("BRW", "td-brw.html", ["BRW"]), ("DLD", "td-dld.html", ["DLD"]), ("ONB", "td-onb.html", ["ONB"]), ("ACC", "td-acc.html", ["ACC"]),
         ("JAM", "td-jam.html", ["JAM"]), ("SOC", "td-soc.html", ["SOC"]), ("IMP", "td-imp.html", ["IMP"]), ("SET", "td-set.html", ["SET"]),
         ("HST", "td-hst.html", ["HST"]), ("INS", "td-ins.html", ["INS"]), ("REC", "td-rec.html", ["REC"]), ("GRP", "td-grp.html", ["GRP"]),
         ("VIS", "td-vis.html", ["VIS"]), ("CLT", "td-clt.html", ["CLT"]), ("NFR", "td-nfr.html", ["NFR"]), ("REL", "td-rel.html", ["REL"]),
         ("MNT", "td-mnt.html", ["MNT"])]


def td_pages() -> list[dict]:
    out = []
    for name in sorted(f for f in os.listdir(REQ_DIR) if f.startswith("td-") and f.endswith(".html") and f != "td-index.html"):
        s = open(os.path.join(REQ_DIR, name), encoding="utf-8").read()
        m = re.search(r'<script type="application/json" id="td-data">(.*?)</script>', s, re.S)
        if not m:
            continue
        data = json.loads(m.group(1).replace("<\\/", "</"))
        data["holes"] = lint_page(name, area=data["area"], extra=data.get("extra", []))
        out.append(data)
    return out


def area_counts(areas: list[str]) -> tuple[int, int]:
    reqs = requirements()
    ids = [i for i in reqs if i.split("-")[1] in areas]
    return len(ids), sum(1 for i in ids if reqs[i]["today"] != "EXISTS")


def facts() -> dict:
    files = git_files()
    mig = sorted(f for f in files if re.match(re.escape(S) + r"migrations/\d{4}_.*\.sql$", f))
    nums = [int(os.path.basename(f)[:4]) for f in mig]
    dup = sorted({n for n in nums if nums.count(n) > 1})
    db_lines = file_lines(A + "data/db/app_database.dart")
    schema_line = next(i for i, l in enumerate(db_lines, 1) if "int get schemaVersion" in l)
    schema = int(re.search(r"=>\s*(\d+)", db_lines[schema_line - 1]).group(1))
    snaps = sorted((f for f in files if re.match(r"app/drift_schemas/drift_schema_v\d+\.json$", f)), key=lambda f: int(re.search(r"v(\d+)", f).group(1)))
    err = file_lines(S + "errors.py")
    codes_at = next(i for i, l in enumerate(err, 1) if l.startswith("CODES"))
    codes = []
    for l in err[codes_at:]:
        m = re.match(r'\s+"(\w+)": \((\d+), "(.*)", (True|False)\),', l)
        if not m:
            break
        codes.append(m.groups())
    common = file_lines(S + "routes/common.py")
    feat_at = next(i for i, l in enumerate(common, 1) if l.startswith("FEATURES = ["))
    features = re.findall(r'"([\w-]+)"', common[feat_at - 1])
    keep_at = next(i for i, l in enumerate(common, 1) if l.startswith("KEEP_FEATURES = ["))
    cat_at = next(i for i, l in enumerate(common, 1) if l.startswith("CATALOGUE_FEATURES = ["))
    routes = [l for l in file_lines("server/encore_server/tests/fixtures/route_table.txt") if l.strip() and not l.startswith("#")]
    init = file_lines("server/encore_server/encore_server/__init__.py")
    api_at = next(i for i, l in enumerate(init, 1) if l.startswith("API_VERSION"))
    api_version = re.search(r'"(.*)"', init[api_at - 1]).group(1)
    return {"mig": mig, "last": max(nums), "next": max(nums) + 1, "dup": dup, "schema": schema, "schema_line": schema_line, "snaps": snaps,
            "codes": codes, "codes_at": codes_at, "features": features, "feat_at": feat_at, "keep_at": keep_at, "cat_at": cat_at,
            "routes": len(routes), "api_version": api_version, "api_at": api_at}


def main() -> int:
    pages = td_pages()
    by_page = {d["page"]: d for d in pages}
    f = facts()
    reqs = requirements()
    body = [EXTRA_CSS]
    body.append(plain_box(
        "<p>The technical design says, area by area, how each requirement will be built: which parts of the phone and the server change, which tables and messages, what happens "
        "when something fails, how it is tested and how a change is undone. This page is the index: which areas are written, what is left, the places where older documents say "
        "something the code does not do, and the rules every area shares (how the database changes, how errors look, how an older app keeps working with a newer server).</p>"
        "<p>Everything here is a draft written by an agent; nothing is approved and nothing is built from it until you approve an area (D-77).</p>"))
    body.append(decided_box([
        "<b>One technical-design page per requirement area</b>, in the order the lead gave; the playlist page holds two areas (LST and PLY) and gets one page, " + prop("td-lst.html") + ", that covers both.",
        "<b>A server migration number is taken when the change merges, not when it is designed</b>: each page names its step as “the next free number” (today " + f"{f['next']:04d}" +
        "); a branch that waited renumbers before it merges (the held lyrics branch collided with main’s 0009, " + rq("REQ-PLR-15") + ").",
        "<b>Every change of the API is additive</b> and announced by a word in <code>features[]</code>; nothing is removed until two app releases after its replacement reached the owner’s server, with the trigger and the cost written (the rule of " + doc(D17, "§1, Versions") + ").",
        "<b>New routes are called as the device</b> (a Bearer token); the music-server login in the address stays accepted for what already uses it and is used by nothing new (" + rq("REQ-SRV-15") + ").",
        "<b>A route whose refusal is not about YouTube gives its own sentence</b>: the default sentences of two codes name YouTube.",
    ]))
    body.append(h2("How to read a technical-design page", "how"))
    body.append(ul([
        "Each page opens with the area’s <b>known faults</b> (WRONG first), then twelve sections in a fixed order: " + ", ".join(t for _, t in SECTIONS) + ". A section that does not apply says “n/a because …”.",
        "Code is cited as <code>path:line</code>. The lint opens every cited file and checks that the line is inside it and holds the text the page relies on; a page with a wrong citation is not written.",
        "A name marked " + tag("proposed") + " does not exist yet; the lint fails if a proposed file in fact exists. Code that only exists on a branch carries " + tag("on branch, commit …", "br") + " and is checked in that commit.",
        "Every requirement of the area whose Today is not EXISTS has a row in section 1 that links to the places of its design; the lint fails if one is missing.",
        "Diagrams: a sequence draws its failure paths in dashed frames (<i>alt</i> / <i>else</i>); a red line with ✕ is a call that fails. A state machine names the rows of docs/31 to 34 it belongs to.",
    ]))

    # ---------------------------------------------------------------- coverage
    body.append(h2("Coverage, computed", "cov"))
    rows = []
    written = 0
    cov_sum = 0
    want_sum = 0
    for code, fname, areas in ORDER:
        total, open_ = area_counts(areas)
        d = by_page.get(fname)
        if d:
            written += 1
            wanted = list(dict.fromkeys([r for r in reqs if r.split("-")[1] in areas and reqs[r]["today"] != "EXISTS"] + d.get("extra", [])))
            covered = sum(1 for r in wanted if d["entries"].get(r))
            cov_sum += covered
            want_sum += len(wanted)
            lint = tag("lint ok", "ok") if not d["holes"] else tag(f"{len(d['holes'])} hole(s)", "bad")
            rows.append((f'<a href="{fname}">{fname}</a>', " + ".join(areas), str(total), str(open_), f"{covered} of {len(wanted)}",
                         ", ".join(rq(r) for r in d.get("extra", [])) or "—", str(len(d.get("touched_exists", []))), ", ".join(d.get("na", [])) or "none", d["commit"], lint))
        else:
            rows.append((prop(fname), " + ".join(areas), str(total), str(open_), "not written", "—", "—", "—", "—", "—"))
    total_open = sum(area_counts(a)[1] for _, _, a in ORDER)
    body.append(p(f"{written} of {len(ORDER)} pages written. {len(reqs)} requirements in all, {total_open} of them not EXISTS (each needs a design entry). "
                  "“Covered” counts the requirements of the page’s areas that are not EXISTS, plus the ones it takes on from other areas, that have a design entry."))
    holes = sum(len(d["holes"]) for d in pages)
    body.append(p(f"In all: <b>{cov_sum} of {want_sum}</b> design entries written (a requirement taken on by a second page counts on that page too); "
                  f"{sum(len(d.get('disagreements', [])) for d in pages)} disagreements recorded by the pages; {holes} lint hole(s) across every page."))
    body.append(tbl(["Page", "Areas", "Requirements", "Not EXISTS", "Covered", "Taken on from other areas", "EXISTS rows touched", "Sections n/a", "Code read at", "Lint"], rows))

    # ---------------------------------------------------------------- disagreements
    body.append(h2("Where the older documents disagree with the code or the baseline", "disagree"))
    body.append(p("One table for every area: each row was found while writing an area page and is checked there (its citations are linted on this page too). "
                  "The older documents are not changed now: each is corrected when its area is approved, in the same pull request as the code (docs/30)."))
    own = [
        dict(area="cross-area", **disagreement_row(doc(D17, "§1 (Errors)"),
             "The phone may send <code>X-Request-Id</code>, “so a failure is followed from the phone’s Diagnostics to <code>encore logs</code> by that one id”.",
             "The server half is built (" + cite(S + "request_id.py", 86, "headers.get(DEVICE_HEADER)") + ") and says itself that the app’s half does not exist yet (" +
             cite(S + "request_id.py", 27, "before the app's half of P1-19 exists") + "); a search of <code>app/lib</code> finds no request id; the module’s opening line says “The phone sends X-Request-Id” (" +
             cite(S + "request_id.py", 3, "The phone sends `X-Request-Id`") + ")",
             rq("REQ-SRV-14") + " (MISSING)", "The baseline: the app half is designed on the SRV page; the opening line of the module is corrected with it.")),
    ]
    all_rows = [dict(area=d["area"], **r) for d in pages for r in d.get("disagreements", [])] + own
    body.append(tbl(["Area", "Document and section", "What it says", "What the code says (read)", "What the baseline says", "Which one the design follows, and why"],
                    [(r["area"], r["document"], r["says"], r["code"], r["baseline"], r["follows"]) for r in all_rows]))
    body.append(p(f"{len(all_rows)} rows."))

    # ---------------------------------------------------------------- cross-area pieces
    body.append(h2("What every area shares", "shared"))
    body.append(anchor("mig", "The migration plan"))
    mig_last = f["mig"][-1]
    body.append(ul([
        f"<b>Server.</b> {len(f['mig'])} numbered steps are on this checkout, the last {cite(mig_last)}; the next free number is <b>{f['next']:04d}</b>"
        + (f"; numbers used twice: {', '.join(str(n) for n in f['dup'])}" if f["dup"] else "; no number is used twice") +
        ". Each step runs once, in order, and is recorded in <code>schema_migrations</code> (" + cite(S + "db.py", 120, "CREATE TABLE IF NOT EXISTS schema_migrations") + "). A copy of the database is made before a step runs, and a failed step restores it (" + cite(S + "db.py", 4, "a failed migration restores it") + ").",
        "<b>There is no step down.</b> An older server refuses data made by a newer one, in words, before it reads anything (" + cite(S + "db.py", 135, "made by a newer version of Encore") + ", " +
        cite(S + "db.py", 138, "encore restore FILE") + "). So the way back from a server change is: the previous image AND the backup made before the update. Every page’s “Rollout and undo” says this for its steps; every step is rehearsed on a copy of real data first (" + rq("REQ-REL-07") + "), never on VM 108.",
        "<b>A step only adds</b> (a table, a nullable column, an index) unless its page says otherwise and why; an added table that names a song must be classified for the janitor and the merge (" + cite("server/encore_server/tests/test_ref_janitor.py", 545, "NOT_POINTERS") + ").",
        f"<b>Phone.</b> The database is at schema <b>{f['schema']}</b> (" + cite(A + "data/db/app_database.dart", f["schema_line"], "schemaVersion") + f"); {len(f['snaps'])} frozen snapshots ("
        + cite(f["snaps"][0]) + " to " + cite(f["snaps"][-1]) + ") and an upgrade test for each (" + cite("app/test/data/db/migration_test.dart") +
        "). The next is " + str(f["schema"] + 1) + ". Android will not put an older app over a newer one without removing it (and its downloads), so a phone change is undone by the next build, and a server feature word decides which path the phone takes.",
        "<b>Numbers claimed so far by the written pages</b> (each is “the next free” at merge, see Decided for you): the player’s lyrics table is written (" + cite(S + "migrations/0030_lyrics.sql", 1, "Lyrics on the server") + ") and the phone is at v" + str(f["schema"]) + " (" + cite(A + "data/db/app_database.dart", f["schema_line"], "schemaVersion") + "), with the lyrics table in its snapshot (" + cite("app/drift_schemas/drift_schema_v12.json", 1865, '"name": "lyrics"') + "); the player’s M3 asks for v" + str(f["schema"] + 1) + ".",
    ]))
    body.append(anchor("api", "API conventions"))
    body.append(ul([
        "Every Encore call is under <code>/encore/api/v1</code> (the phone’s prefix: " + cite(A + "data/encore/encore_api.dart", 59, "_prefix = '/encore/api/v1'") + "); audio and pictures are the two signed addresses outside it; the music server’s own <code>/rest/</code> is passed on by the gateway (" + cite(S + "gateway.py", 224, 'where == "/rest"') + ").",
        f"The route table has {f['routes']} lines (" + cite("server/encore_server/tests/fixtures/route_table.txt") + "); a test compares it with the registered routes, so a new route is a new line in the same change.",
        "Who is asking: a device token (" + cite(S + "routes/common.py", 150, "bearer_token(") + ") or the music-server login with the device header (" + cite(S + "routes/common.py", 185, "subsonic_credentials(") + "). New routes: the token only.",
        "Ids: a song is a reference <code>sr_…</code>; the music server’s id of a file is never sent to a phone as a song’s id (the lyrics fault F1 of the player is what happens when the two are mixed).",
        "Live channel: <code>/encore/live</code>; events only make things faster, a client is always correct from the routes alone (" + doc(D17, "§4") + ").",
        "Never an address of a phone, a visitor or the public internet is stored, nor a prefix or a hash of one (P3-34, " + rq("REQ-NFR-30") + "); the access log writes the route’s pattern, never the address asked.",
    ]))
    body.append(anchor("err", "The error format"))
    body.append(p("One shape for every error, written by " + cite(S + "errors.py", 55, "def body(self, request_id") + ": <code>{error: {code, message, retryable, retryAfterMs, details, requestId}}</code>. "
                  f"The list of codes is closed ({len(f['codes'])} today, " + cite(S + "errors.py", f["codes_at"], "CODES") + "); a new code needs a change of " + doc(D17, "§2") + ". "
                  "<code>message</code> is a sentence a person may read as it is; a route gives its own sentence wherever the default would be wrong for it."))
    body.append(tbl(["Code", "Status", "Default sentence", "Trying again can help"], [(f"<code>{c}</code>", st, html.escape(m), "yes" if r == "True" else "no") for c, st, m, r in f["codes"]]))
    body.append(anchor("ver", "Versions, and an older app with a newer server"))
    body.append(ul([
        f"<code>GET info</code> carries <code>apiVersion</code> (today “{f['api_version']}”, " + cite("server/encore_server/encore_server/__init__.py", f["api_at"], "API_VERSION") + ") and <code>features[]</code>: "
        + ", ".join(f"<code>{w}</code>" for w in f["features"]) + " (" + cite(S + "routes/common.py", f["feat_at"], "FEATURES = [") + "), plus the words of a server that keeps songs (" + cite(S + "routes/common.py", f["keep_at"], "KEEP_FEATURES") + ") and of the catalogue (" + cite(S + "routes/common.py", f["cat_at"], "CATALOGUE_FEATURES") + ").",
        "<b>A newer app with an older server</b> (" + rq("REQ-REL-03") + "): each new behaviour is behind a feature word; without the word the app keeps its previous path and, where the person would miss something, says in one sentence what that server lacks. It never tries a route to find out.",
        "<b>An older app with a newer server</b>: changes are additive, so an older app sees nothing new; an old path a newer app no longer uses stays served until the removal trigger of its page.",
        "<b>A breaking change</b> is a new <code>/v2</code> while <code>/v1</code> keeps working for two app releases (" + doc(D17, "§1, Versions") + "); none of the written pages needs one.",
    ]))
    body.append(anchor("log", "What is logged"))
    body.append(p("Ids and outcomes, never a title, an artist, a password, a token or a signed address (" + rq("REQ-NFR-34") + "); the request id ties a phone’s failure to the server’s line once the app sends it (" + rq("REQ-SRV-14") + ")."))

    page("td-index.html", "technical design: index", "Technical design", "Technical design: the index",
         "Which areas are designed, what every area shares, and where the older documents disagree with the code. Every number is computed.", DRAFT_BANNER, "".join(body))
    problems = lint_page("td-index.html", area=None, extra=[])
    for d in pages:
        for h in d["holes"]:
            problems.append(f"{d['page']}: {h}")
    return report("td-index.html", problems)


if __name__ == "__main__":
    sys.exit(main())
