"""The 'other controls found in the code, kept as built' appendix of an area page. Uses the same key rule as check.py (controls.key_of)."""
import html
import importlib.util
import json
import os
import re

import os as _os
HERE = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))  # docs/requirements
spec = importlib.util.spec_from_file_location("controls", HERE + "/controls.py")
ctl = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ctl)


def _text(fragment):
    return html.unescape(re.sub(r"<[^>]+>", " ", fragment))


def area_map():
    cov = open(HERE + "/02-coverage.html", encoding="utf-8").read()
    area_of = {}
    for sid, area in re.findall(r'<td class="id">((?:S|W)-\d+)</td>.*?<td><code>([A-Z]+)</code></td>', cov):
        area_of[sid] = area
    return area_of


def appendix(area, page_html, reqid, intro_extra=""):
    """page_html: everything the page says so far (the controls tables, cards, drawings); returns the appendix html (or '' if nothing is left)."""
    rows = json.load(open(HERE + "/controls-asbuilt.json", encoding="utf-8"))
    area_of = area_map()
    have = ctl.norm(_text(page_html))
    groups = {}
    for row in rows:
        for it in row["items"]:
            if it["kind"] not in ctl.BUTTONLIKE:
                continue
            sid = ctl.primary(row, it)
            if area_of.get(sid) != area:
                continue
            key = ctl.key_of(it["text"])
            if not key or key in have:
                continue
            groups.setdefault((row["file"].split("/")[-1], sid), []).append(it)
    if not groups:
        return ""
    n = sum(len(v) for v in groups.values())
    out = [f'<h2>Other controls found in the code, kept as built</h2>',
           f'<p>{n} more controls are in the code of this area\'s screens and are not changed by any card above. They are listed here so that none is forgotten; <a href="#{reqid}">{reqid}</a> keeps them as they are, and a control a person finds missing from this list is a hole to report. {intro_extra}</p>',
           '<div class="tablewrap"><table><tr><th>File : line</th><th>Screen</th><th>Kind</th><th>Words (<code>{…}</code> = filled in from data)</th><th>Requirement</th></tr>']
    for (f, sid), items in sorted(groups.items()):
        for it in items:
            out.append(f'<tr><td><code>{html.escape(f)}:{it["line"]}</code></td><td>{sid}</td><td>{it["kind"]}</td><td>{html.escape(it["text"])}</td><td><a href="#{reqid}">{reqid}</a></td></tr>')
    out.append('</table></div>')
    return "\n".join(out) + "\n"


def kept_card(area, num, screens, what="screens"):
    """The card that keeps the appendix's controls as built."""
    import sys
    sys.path.insert(0, _os.path.join(HERE, "gen"))
    from gen import req
    return req(f"REQ-{area}-{num:02d}", "The other controls of these screens stay as built", "MUST", "CARRIED",
               f"Every control of the {what} listed under \"Other controls found in the code\" shall keep doing what it does today; none is added, removed or reworded unless a card above says so.",
               ("EXISTS", "(read) the controls are in the code; see the list."),
               "The existing tests stay green and one walk of the screens on the release candidate finds each control working as before.",
               "Existing tests + walk.",
               source="Built earlier under the plan's own items; carried unchanged by the baseline.")
