#!/usr/bin/env python3
"""List every visible control of the app and the admin site, read from the code, and map it to a screen.

    python -I docs/requirements/controls.py            writes controls-asbuilt.json and controls-asbuilt.html
    python -I docs/requirements/controls.py --check    fails if either is stale (CI: Hygiene)

Why this exists (docs/requirements/index.html, D-77): "every button of the app and the server" is a claim until a machine
lists them. This reads the Dart sources of `app/lib/features` and the admin site's scripts, takes the words a person can see
or hear (button and menu labels, titles, tooltips, accessibility labels, snackbar text), and attaches each to the screen
whose file it is in (the "Today" column of docs/design/00-screen-inventory.md names the files). `check.py` then fails when a
screen of a *written* area has a button-like control that its area page neither describes nor marks "kept as is".

It is a reading of the source, not a run of the app: dynamic text shows as `{...}`, a control built from a list shows once,
and a control the scanner cannot see is a hole to be reported, not proof it is absent. Standard library only.
"""
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
APP = os.path.join(ROOT, "app", "lib", "features")
WEB = os.path.join(ROOT, "server", "encore_server", "encore_server", "web")
INVENTORY = os.path.join(ROOT, "docs", "design", "00-screen-inventory.md")

# The widget that owns a string decides what kind of control it is. First match, searched backwards from the string.
KINDS = [
    ("button", r"(FilledButton|TextButton|OutlinedButton|ElevatedButton|FilledButton\.tonal|IconButton|FloatingActionButton|ButtonSegment|SegmentedButton|CupertinoButton|_Pill\w*Button|\w*Button\()"),
    ("menu item", r"(PopupMenuItem|MenuItemButton|_MenuRow|_SheetRow|_Row\(|ListTile)"),
    ("switch", r"(SwitchListTile|Switch\(|CheckboxListTile|RadioListTile)"),
    ("chip", r"(ChoiceChip|FilterChip|ActionChip|InputChip|Chip\()"),
    ("tab", r"(\bTab\(|NavigationDestination|BottomNavigationBarItem)"),
    ("dialog", r"(AlertDialog|SimpleDialog|showDialog|showModalBottomSheet)"),
    ("message", r"(SnackBar|showSnack|toast|Toast)"),
]
TEXT_KEYS = ("Text(", "tooltip:", "semanticsLabel:", "semanticLabel:", "label:", "hintText:", "labelText:", "title:", "subtitle:", "child: Text(")
STR = re.compile(r"""r?(?:'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)")""")


def read(p):
    with open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def literals_after(src, pos):
    """The adjacent string literals starting at pos (Dart joins 'a' 'b'). Returns (text, end) or None."""
    out, i, n = [], pos, len(src)
    while i < n:
        m = re.compile(r"\s*").match(src, i)
        j = m.end()
        s = STR.match(src, j)
        if not s:
            break
        out.append(s.group(1) if s.group(1) is not None else s.group(2))
        i = s.end()
    if not out:
        return None
    return "".join(out), i


def clean(t):
    t = t.replace("\\'", "'").replace('\\"', '"').replace("\\n", " ").replace("\\u2019", "'")
    t = re.sub(r"\$\{[^}]*\}", "{…}", t)
    t = re.sub(r"\$[A-Za-z_][\w.]*", "{…}", t)
    return re.sub(r"\s+", " ", t).strip()


def kind_of(src, pos):
    window = src[max(0, pos - 420):pos]
    best, best_at = "text", -1
    for name, pat in KINDS:
        for m in re.finditer(pat, window):
            if m.start() > best_at:
                best, best_at = name, m.start()
    return best


def scan_dart(path):
    src = read(path)
    found, seen = [], set()
    for key in TEXT_KEYS:
        for m in re.finditer(re.escape(key) + r"\s*(?:const\s+)?(?=['\"r])", src):
            lit = literals_after(src, m.end())
            if not lit:
                continue
            text = clean(lit[0])
            if len(text) < 2 or not re.search(r"[A-Za-z]", text) or text.startswith("{…}") and len(text) < 6:
                continue
            line = src.count("\n", 0, m.start()) + 1
            k = kind_of(src, m.start())
            if key in ("tooltip:", "semanticsLabel:", "semanticLabel:"):
                k = "tooltip" if key == "tooltip:" else "accessibility label"
            if (line, text) in seen:
                continue
            seen.add((line, text))
            found.append({"line": line, "kind": k, "text": text})
    return sorted(found, key=lambda r: r["line"])


def scan_js(path):
    found = []
    for n, line in enumerate(read(path).split("\n"), 1):
        if not re.search(r'el\("(button|a|input|label|select|option|h1|h2|h3|summary)"|aria-label|placeholder|textContent|\.title\s*=', line):
            continue
        kind = "button" if 'el("button"' in line else "link" if 'el("a"' in line else "heading" if re.search(r'el\("h[123]"', line) else "text"
        for m in re.finditer(r'"((?:[^"\\]|\\.)+)"|`((?:[^`\\]|\\.)+)`', line):
            t = clean(m.group(1) or m.group(2))
            if len(t) < 3 or re.fullmatch(r"[a-z-]+", t) and " " not in t:
                continue  # class names, attribute names, types
            if t in ("button", "true", "false") or t.startswith(("http", "/", ".", "#")):
                continue
            found.append({"line": n, "kind": kind, "text": t})
    return found


# Files the inventory does not name. Added by hand when the area page that owns the feature is written; a file with no screen
# at all (a helper) is listed with an empty list so that it is a decision, not an oversight.
EXTRA = {
    "login_problem.dart": ["S-03", "S-04"], "adding_music_help.dart": ["S-06", "S-60"],
    "artist_sections.dart": ["S-19", "S-21"], "catalogue_screens.dart": ["S-18", "S-19", "S-21"],
    "catalogue_widgets.dart": ["S-18", "S-19", "S-21"], "collection_menu.dart": ["S-17", "S-18"],
    "open_artist.dart": [], "widgets.dart": ["S-12", "S-15", "S-17", "S-18", "S-23"],
    "detail_screens.dart": ["S-15", "S-17", "S-18", "S-19"], "playlist_find.dart": ["S-15", "S-17"],
    "download_notifications_prompt.dart": ["S-92", "S-95"], "download_providers.dart": ["S-16", "S-96"],
    "download_status.dart": ["S-16", "S-96"], "import_card.dart": ["S-60", "S-20"],
    "imported_playlist_screen.dart": ["S-20"], "tap_play.dart": [], "add_songs_sheet.dart": ["S-50"],
    "news_screen.dart": ["S-24"], "notifications_screen.dart": ["S-24"], "friends_shelf.dart": ["S-51", "S-53"],
    "output_row.dart": ["S-36", "S-50"], "scrubber.dart": ["S-31"], "download_service_sheet.dart": ["S-61"],
    "request_ui.dart": ["S-61"], "requests_screen.dart": ["S-61"], "data_saver_line.dart": ["S-72"],
    "encore_play_section.dart": ["S-72"], "invite_someone.dart": ["S-51"], "playback_settings_screen.dart": ["S-72"],
    "sign_out.dart": ["S-27", "S-28"],
    "admin.html": ["W-02"], "admin.js": ["W-02"], "home.js": ["W-02"], "people.js": ["W-03"], "away.js": ["W-04"],
    "backups.js": ["W-04"], "setup.html": ["W-01"], "setup.js": ["W-01"],
}


# A file that holds several screens' controls: line ranges (inclusive) -> the screen the control belongs to. The FIRST screen of a file (or the
# item's own) is the one whose area page must account for the control (check.py).
OVERRIDES = {
    "settings_screens.dart": [(1, 323, ["S-70"]), (324, 517, ["S-72"]), (518, 699, ["S-96"]), (700, 10**6, ["S-74"])],
}


#: The kinds a person presses or answers. check.py fails when a written area page does not account for one of these in its screens.
BUTTONLIKE = ("button", "menu item", "tooltip", "chip", "link", "dialog", "message")


def norm(s):
    return re.sub(r"\s+", " ", s.replace("\u2019", "'").replace("\u2026", "...")).strip().lower()


def key_of(text):
    """The longest literal stretch of a control's words (placeholders and interpolations cut out), lower case; None when there is none."""
    t = re.sub(r"\$\{[^}]*(\}|$)|\$\w+|\{[^}]*\}", "|", text)
    parts = [norm(p) for p in t.split("|")]
    parts = [p for p in parts if len(p) >= 4]
    return max(parts, key=len) if parts else None


def primary(row, item):
    """The screen whose area page must account for the control: the item's own, else the first screen of its file."""
    ids = item.get("screens") or row["screens"]
    return ids[0] if ids else None


def screens_of_files():
    """basename -> [S-nn / W-nn] from the inventory's Today column, plus EXTRA."""
    inv = read(INVENTORY)
    out = {}
    for m in re.finditer(r"^\| ((?:S|W)-\d+) \|(.*)$", inv, re.M):
        sid, rest = m.group(1), m.group(2)
        for f in re.findall(r"`(?:[\w./-]*/)?([\w]+\.(?:dart|js|html))`", rest):
            out.setdefault(f, [])
            if sid not in out[f]:
                out[f].append(sid)
    for f, ids in EXTRA.items():
        out.setdefault(f, [])
        for i in ids:
            if i not in out[f]:
                out[f].append(i)
    return out


def build():
    fmap = screens_of_files()
    files = []
    for root, _, names in os.walk(APP):
        for n in sorted(names):
            if n.endswith(".dart"):
                files.append(os.path.join(root, n))
    for n in sorted(os.listdir(WEB)):
        if n.endswith((".js", ".html")):
            files.append(os.path.join(WEB, n))
    rows = []
    for p in sorted(files):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        items = scan_js(p) if p.endswith(".js") else scan_dart(p) if p.endswith(".dart") else []
        if p.endswith(".html"):
            for n, line in enumerate(read(p).split("\n"), 1):
                for t in re.findall(r">([^<>{}]{3,}?)<", line):
                    items.append({"line": n, "kind": "text", "text": clean(t)})
        if not items:
            continue
        base = os.path.basename(p)
        folder = rel.split("/")[3] if rel.startswith("app/lib/features/") else "admin site"
        file_screens = list(fmap.get(base, []))
        for lo, hi, ids in OVERRIDES.get(base, []):
            for it in items:
                if lo <= it["line"] <= hi:
                    it["screens"] = ids
            for i in ids:
                if i not in file_screens:
                    file_screens.append(i)
        if base in OVERRIDES:
            file_screens = [i for i in file_screens if any(i in ids for _, _, ids in OVERRIDES[base])]
        rows.append({"file": rel, "feature": folder, "screens": file_screens, "decided": base in fmap or base in OVERRIDES, "items": items})
    return rows


def render(rows):
    total = sum(len(r["items"]) for r in rows)
    mapped = sum(len(r["items"]) for r in rows if r["screens"] or r.get("decided"))
    out = ['''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Encore requirements: every control, as built</title>
<link rel="stylesheet" href="req.css">
</head>
<body>
<div class="layout"><main>
<p class="small"><a href="index.html">Baseline</a> › Analysis › As-built controls</p>
<h1>Every control, as built (read from the code)</h1>
<p class="lead">Generated by <code>python -I docs/requirements/controls.py</code>; do not edit by hand. It lists the words a person can see or hear on the app's screens and on the admin site, file by file, so that "every button" is checked and not claimed. The area pages describe what each control <em>should</em> do; this page is what the code <em>contains today</em>.</p>
<div class="banner"><strong>A reading of the source, not a run of the app.</strong> Text built from data shows as <code>{…}</code>. A control that is generated from a list shows once. The scanner can miss a control, so a missing row is a hole to report, not proof of absence. '''
               + f'{total} strings in {len(rows)} files; {mapped} of them are in a file the screen inventory maps to a screen.</div>']
    out.append('<p class="small">Kinds: button, menu item, switch, chip, tab, dialog, message (a snackbar or toast), tooltip, accessibility label, text (a plain visible string). Files that the inventory does not name appear under "not mapped": the area page that owns the feature adds the mapping when it is written.</p>')
    for r in rows:
        sc = ", ".join(r["screens"]) or ("no screen of its own (a helper)" if r.get("decided") else "not mapped")
        out.append(f'<h3 id="{html.escape(r["file"])}"><code>{html.escape(r["file"].replace("app/lib/features/", ""))}</code> <span class="small">· {html.escape(sc)}</span></h3>')
        out.append('<div class="tablewrap"><table><tr><th>Line</th><th>Kind</th><th>Words</th></tr>')
        for it in r["items"]:
            out.append(f'<tr><td class="num">{it["line"]}</td><td>{it["kind"]}</td><td>{html.escape(it["text"])}</td></tr>')
        out.append('</table></div>')
    out.append('</main></div>\n<script src="req.js"></script>\n</body>\n</html>\n')
    return "\n".join(out)


def main():
    rows = build()
    js = json.dumps(rows, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    page = render(rows)
    paths = {"controls-asbuilt.json": js, "controls-asbuilt.html": page}
    if "--check" in sys.argv:
        bad = 0
        for name, new in paths.items():
            p = os.path.join(HERE, name)
            old = read(p).replace("\r\n", "\n") if os.path.exists(p) else ""
            if old != new:
                print(f"{name} is stale: run `python -I docs/requirements/controls.py`")
                bad += 1
        return 1 if bad else 0
    for name, new in paths.items():
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
    total = sum(len(r["items"]) for r in rows)
    print(f"{total} strings in {len(rows)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
