"""Adds or replaces one verdict in verdicts-2026-12-10.json (Job 3 of the walk: what is really true today for a requirement marked UNKNOWN).

  python -I verdict.py JSON_FILE_WITH_ONE_OR_MORE_ENTRIES

Each entry: {req, item (the control or row of the page, as written there), page, proposed_today: EXISTS|PARTIAL|MISSING|WRONG|UNKNOWN,
what_you_did, what_you_saw, evidence: [...], why_still_unknown (only for UNKNOWN)}. An entry with the same req and item replaces the old one.
"""
import json
import os
import sys

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "verdicts-2026-12-10.json")
KINDS = {"EXISTS", "PARTIAL", "MISSING", "WRONG", "UNKNOWN"}
new = json.load(open(sys.argv[1], encoding="utf-8"))
new = new if isinstance(new, list) else [new]
data = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {
    "about": "Verdicts of the walk of 10 Dec 2026 (the walker) on the requirements whose Today is UNKNOWN or 'not walked': each says what was "
             "done on the rig (build 183 on the Android 10 emulator encore_nb_a10, the rig's Encore server and Navidrome 0.64.2), what was seen, "
             "and the evidence (captures under design-captures/, log lines, dump excerpts). Proposed only: the lead decides what the pages say.",
    "verdicts": []}
for e in new:
    assert e["proposed_today"] in KINDS, e
    assert e.get("why_still_unknown") or e["proposed_today"] != "UNKNOWN", e
    for k in ("req", "item", "page", "what_you_did", "what_you_saw", "evidence"):
        assert e.get(k), (k, e)
    data["verdicts"] = [v for v in data["verdicts"] if not (v["req"] == e["req"] and v["item"] == e["item"])] + [e]
data["verdicts"].sort(key=lambda v: (v["req"], v["item"]))
counts = {}
for v in data["verdicts"]:
    counts[v["proposed_today"]] = counts.get(v["proposed_today"], 0) + 1
data["counts"] = counts
json.dump(data, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
print("verdicts:", len(data["verdicts"]), counts)
