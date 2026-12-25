#!/usr/bin/env python3
"""The roadmap board: the shared memory of the owner, the AI agents (any Claude account) and the developers, as a page on the owner's own computer.
No cloud, no account: it works the same whichever Claude account is signed in.

    roadmap.bat                              # Windows: opens the board in its own window (no address bar)
    python tools/roadmap_board.py            # the same
    python tools/roadmap_board.py --tab      # a normal browser tab;  --no-open: just serve;  --port N;  --root PATH (another checkout)
    python tools/roadmap_board.py --open-file PATH --queue-dir PATH --usage-file PATH --wishes-file PATH --now-file PATH --working-file PATH   # where the wishes, the numbers, the page's freshness and the works lists are read

What it holds (each fact in ONE place, see tools/roadmap_plan.py, roadmap_notes.py, roadmap_work.py):
  * the plan: ONE flat list (no phases), its ORDER changed by dragging -> docs/roadmap/order.json
  * notes and details on every item, and a general thread        -> docs/roadmap/notes/<ITEM>/*.json  (one file per note; information, never commands)
  * ideas typed on the board (next N-id, straight into the list)  -> docs/roadmap/items.json, order.json
  * "Working now": the claims AI agents announce (inside .git, shared by all worktrees); the page only shows them
The page is for the owner only and always writes as the owner; AI agents and developers use `python tools/roadmap.py`.
Status and titles of existing items are read-only here: agents change them in their PRs.

Safe by construction: standard library only; bound to 127.0.0.1; refuses a request whose Host is not this server; a write needs the header `X-Roadmap: 1` (a web
page on another site cannot send it) and an Origin, when sent, that is this server; a save with an old version is refused (409); every note is shown as plain text
under a Content-Security-Policy that allows only this page's own script (so a crafted note cannot run anything); the picture book is served read-only under
/book/ from docs/requirements with a path guard and its own policy (connect-src 'none', form-action 'none': its pages can reach no API); one board at a time
(see roadmap_launch.py); a page opened over OLD code says so.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import roadmap_launch as launch  # noqa: E402
import roadmap_live as live  # noqa: E402
import roadmap_notes as rn  # noqa: E402
import roadmap_plan as rp  # noqa: E402
import roadmap_progress as pg  # noqa: E402
import roadmap_work as rw  # noqa: E402

TOOLS = Path(__file__).resolve().parent
PAGE = TOOLS / "roadmap_board.html"
CODE_FILES = ("roadmap_board.py", "roadmap_board.html", "roadmap_plan.py", "roadmap_notes.py", "roadmap_work.py", "roadmap_launch.py",
              "roadmap_progress.py", "roadmap_live.py")
DEFAULT_PORT = 8765
HOSTS = ("127.0.0.1", "localhost", launch.NAME)
MAX_BODY = 1_000_000          # a plan of a hundred items is a few kilobytes
HTTP_ROLES = ("owner",)       # the page is the owner's; agents and developers write with `python tools/roadmap.py`
BOOK = "docs/requirements"    # the picture book (atlas.html, the design pages, their images and scripts), served read-only at /book/
#: only web content the book uses: never .py, .pyc, .sh, .xml or .json that happen to sit in the same folder
BOOK_TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8",
              ".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
              ".svg": "image/svg+xml", ".ico": "image/x-icon", ".ttf": "font/ttf", ".otf": "font/otf", ".woff": "font/woff", ".woff2": "font/woff2"}
#: the book's pages keep their own scripts and inline styles, but they can reach nothing: no fetch/XHR/beacon (connect-src), no form (form-action).
#: That is what keeps a page under /book/ from writing to the board's API, which is on the same origin and cannot tell them apart by Origin.
BOOK_CSP = ("default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' data:; "
            "connect-src 'none'; object-src 'none'; media-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
#: What the owner asked for, the goals and the helpers' numbers, read fresh on every page load and never copied into the repository.
#: An argument or a setting (the environment) decides where; the defaults name no person.
ENV_OPEN, ENV_QUEUE, ENV_USAGE = "ENCORE_OPEN_FILE", "ENCORE_QUEUE_DIR", "ENCORE_USAGE_FILE"
ENV_WISHES, ENV_NOW, ENV_WORKING = "ENCORE_WISHES_FILE", "ENCORE_ROADMAP_NOW", "ENCORE_WORKING_FILE"
DEFAULT_OPEN = Path("local/trail/OPEN.md")        # under the checkout root; wishes.json and roadmap-now.json sit beside it
#: The helpers' work folder on this computer: D:/encore-work on Windows, the same layout under the home folder elsewhere,
#: because "D:/..." is a relative path on Linux and would silently land inside the checkout there.
WORK_FOLDER = Path("D:/encore-work") if os.name == "nt" else Path.home() / "encore-work"
DEFAULT_QUEUE = WORK_FOLDER / "queue"             # the helpers' work queue
DEFAULT_WORKING = WORK_FOLDER / "faults" / "FULLY-WORKING.md"   # the three lists of what fully works


def code_hash() -> str:
    """A fingerprint of the code and the page, so a board can tell when the files changed after it started."""
    h = hashlib.sha256()
    for name in CODE_FILES:
        try:
            h.update(name.encode() + b"\0" + (TOOLS / name).read_bytes().replace(b"\r\n", b"\n"))
        except OSError:
            h.update(name.encode() + b"\0missing")
    return h.hexdigest()[:16]


RUNNING_CODE = code_hash()
CODE_DATE = launch.code_date(TOOLS, CODE_FILES)          # when this code was last committed; lets a newer board replace an older one
STARTED = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
_STYLE = re.compile(r"<style>(.*?)</style>", re.S)
_SCRIPT = re.compile(r"<script>(.*?)</script>", re.S)


def page() -> tuple[bytes, str]:
    """The page and the Content-Security-Policy that goes with it: only the page's own inline script and style may run (by hash), nothing else, no network but this server."""
    text = PAGE.read_text(encoding="utf-8").replace("\r\n", "\n").replace("\r", "\n")

    def hashes(rx: re.Pattern) -> str:
        found = rx.findall(text)
        return " ".join("'sha256-" + base64.b64encode(hashlib.sha256(b.encode("utf-8")).digest()).decode() + "'" for b in found) or "'none'"

    csp = ("default-src 'none'; script-src " + hashes(_SCRIPT) + "; style-src " + hashes(_STYLE) +
           "; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
    return text.encode("utf-8"), csp


# ------------------------------------------------------------------------------------------------------------------ the picture book and the progress counts
def book_file(base: Path, raw: str) -> Path | None:
    """/book/<raw> as a file: None unless it is a plain relative path inside the picture book folder.
    No `..` (also after unquoting), no absolute path, no Windows drive or backslash, no empty or dotted segment; then the
    resolved path must still be under the folder (a symlink cannot lead out). The content type is checked by the caller."""
    rel = unquote(raw or "")
    if not rel.startswith("/"):
        return None
    rel = rel[1:] or "index.html"
    if "\x00" in rel or "\\" in rel:
        return None
    parts = rel.split("/")
    if any(not part or part in (".", "..") or part.endswith((".", " ")) or ":" in part for part in parts):
        return None
    root = base.resolve()
    target = base.joinpath(*parts).resolve()
    try:
        target.relative_to(root)
    except ValueError:
        return None
    return target if target.is_file() else None


def read_bugs(root: Path) -> dict:
    """docs/roadmap/progress/bugs.json: fixed = fixed or walked, proven = walked, dropped left out of the total, and the open
    high and medium faults by title. A missing file is `missing`, a broken one `bad`: never an exception on the board."""
    path = root / "docs/roadmap/progress/bugs.json"
    if not path.is_file():
        return {"state": "missing"}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))     # a Windows editor's BOM is not a mistake of the owner
    except (OSError, ValueError):
        return {"state": "bad"}
    bugs = data.get("bugs") if isinstance(data, dict) else None
    if not isinstance(bugs, list):
        return {"state": "bad"}
    fixed = proven = total = 0
    open_hard: list[dict] = []
    for b in bugs:
        if not isinstance(b, dict):
            continue
        status = b.get("status") if b.get("status") in ("open", "fixed", "walked", "dropped") else "open"
        if status == "dropped":
            continue
        total += 1
        fixed += status in ("fixed", "walked")
        proven += status == "walked"
        severity = b.get("severity") if b.get("severity") in ("high", "medium", "low") else "medium"   # an unknown word still shows
        if status == "open" and severity in ("high", "medium"):
            open_hard.append({"id": str(b.get("id") or ""), "title": str(b.get("title") or b.get("id") or "(no title)"), "severity": severity})
    open_hard.sort(key=lambda x: (0 if x["severity"] == "high" else 1, x["id"]))
    return {"state": "ok", "updated": str(data.get("updated") or ""), "fixed": fixed, "proven": proven, "total": total, "open_high_medium": open_hard}


def read_bars(root: Path) -> dict:
    """docs/requirements/progress.json: one bar per entry ({key, label, done, total, note}); total 0 means "not planned" and the
    page shows only the note. Missing or broken: a short state, never an exception."""
    path = root / BOOK / "progress.json"
    if not path.is_file():
        return {"state": "missing", "bars": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {"state": "bad", "bars": []}
    raw = data.get("bars") if isinstance(data, dict) else None
    if not isinstance(raw, list):
        return {"state": "bad", "bars": []}
    bars = []
    for b in raw:
        if not isinstance(b, dict):
            continue
        label, done, total = b.get("label"), b.get("done"), b.get("total")
        if not isinstance(label, str) or not label.strip():
            continue
        if isinstance(done, bool) or isinstance(total, bool) or not isinstance(done, int) or not isinstance(total, int) or done < 0 or total < 0:
            continue
        bars.append({"key": str(b.get("key") or ""), "label": label.strip(), "done": min(done, total), "total": total, "note": str(b.get("note") or "")})
    return {"state": "bad" if raw and not bars else "ok", "generated": str(data.get("generated") or ""), "bars": bars}


def _fingerprint(path: Path):
    """What a file holds and when it changed, to tell a real rewrite from a script that did nothing; None when absent."""
    try:
        st = path.stat()
        return (st.st_mtime_ns, st.st_size, hashlib.sha256(path.read_bytes()).hexdigest())
    except OSError:
        return None


def count_bars(root: Path, script: Path | None = None, now: datetime | None = None) -> dict:
    """Counts the picture book's numbers again with the book's own script (docs/requirements/gen/progress.py, the one
    counter of requirements and drawings) and records the moment in progress.json, so the page can say when the numbers
    were counted. The moment is stamped only when the script really rewrote the file and it reads back whole; the write is
    a temp file in the same folder and one os.replace, so the page never reads half of it.
    Returns {bars, generated, output}. Raises a sentence-carrying error when it cannot count."""
    root = Path(root)
    script = (script or (root / BOOK / "gen" / "progress.py")).resolve()
    try:
        script.relative_to(root.resolve())
    except ValueError:
        raise ValueError(f"the counting script must be inside the checkout it counts: {script} is not under {root}") from None
    if not script.is_file():
        raise FileNotFoundError(f"no counting script at {script}: the picture book is not in this checkout")
    path = root / BOOK / "progress.json"
    before = _fingerprint(path)
    try:
        run = subprocess.run([sys.executable, str(script)], cwd=str(root), capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=600, creationflags=launch.NO_WINDOW)
    except subprocess.TimeoutExpired:
        raise RuntimeError("the counting script took more than 10 minutes; it was stopped") from None
    if run.returncode != 0:
        lines = (run.stderr or run.stdout or "").strip().splitlines()
        raise RuntimeError(f"the counting script failed ({run.returncode}): {lines[-1] if lines else 'no words'}")
    if _fingerprint(path) == before:
        raise RuntimeError(f"the counting script finished but did not rewrite {path}; nothing was stamped")
    counted = read_bars(root)
    if counted["state"] != "ok":
        raise RuntimeError(f"{path} is not the picture book's progress file (one object with 'bars'); nothing was stamped")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    when = now or datetime.now()
    if when.tzinfo is None:
        when = when.astimezone()
    data["generated"] = when.isoformat(timespec="seconds")
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)                       # one step: a reader sees the old file or the new one, never half
    finally:
        if tmp.exists():
            tmp.unlink()
    return {"bars": len(data["bars"]), "generated": data["generated"], "output": run.stdout}


# ------------------------------------------------------------------------------------------------------------------ what the owner asked for, and the helpers' numbers
def owner_paths(root: Path, open_file=None, queue_dir=None, usage_file=None, wishes_file=None, now_file=None, working_file=None,
                env: dict | None = None) -> tuple[Path, Path, Path, Path, Path, Path]:
    """Where the wish list, the queue numbers, the page's freshness and the three works lists are read: an argument, else
    a setting (the environment), else the default (all local, never in the repository). A relative path is under the
    checkout root. No person's name is in the code."""
    env = os.environ if env is None else env
    root = Path(root)

    def under(value) -> Path:
        p = Path(value)
        return p if p.is_absolute() else root / p

    op = under(open_file or env.get(ENV_OPEN) or DEFAULT_OPEN)
    qd = under(queue_dir or env.get(ENV_QUEUE) or DEFAULT_QUEUE)
    us = under(usage_file or env.get(ENV_USAGE) or (qd / "usage.csv"))
    wf = under(wishes_file or env.get(ENV_WISHES) or (op.parent / "wishes.json"))
    nf = under(now_file or env.get(ENV_NOW) or (op.parent / "roadmap-now.json"))
    kf = under(working_file or env.get(ENV_WORKING) or DEFAULT_WORKING)
    return op, qd, us, wf, nf, kf


#: every state a wish can have, in the words a person reads (never the stored word itself)
WISH_STATES = {"not-started": "thinking", "being-drawn": "thinking", "drawn": "drawn",
               "being-coded": "being coded", "in-app": "in the app", "tested": "tried"}
#: the picture kinds the page may show, by suffix (the only files ever served)
PICTURE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg"}
#: the numbers of the daily score; a missing one is shown as "not measured yet", never as 0
SCORE_KEYS = ("serious_faults_morning", "serious_faults_now", "steps_passing", "steps_total")
#: things that must never reach the wishes and goals card: internal ids, PR numbers, file names and commit hashes
BAD_IN_PLAIN = (
    ("an item id", re.compile(r"\b[A-Z]\d{1,2}(?:-\d{1,3})?[a-z]?\b|\b[A-Z]-\d{1,3}\b")),      # G1, F1-F12, R1, P4-26, B-25, D4
    ("a pull request number", re.compile(r"(?:\bPR\s*)?#\d+\b", re.I)),
    ("a file name", re.compile(r"\b[\w.-]+\.(?:py|dart|json|md|html|ps1|sh|ya?ml|txt|png|jpe?g)\b", re.I)),
    ("a folder path", re.compile(r"\b[\w.-]+[\\/][\w.-]+")),
    ("a commit hash", re.compile(r"\b[0-9a-f]{7,40}\b")),
)


def plain_problems(text: str) -> list[str]:
    """What in this text a non-coder cannot use: internal ids, PR numbers, file names, paths, commit hashes.
    Empty when it is plain words. It never changes the text; the caller refuses it or the test fails."""
    return [name for name, rx in BAD_IN_PLAIN if rx.search(text or "")]


def _picture(value) -> Path | None:
    """A picture named by the wish list: an absolute path to an existing PNG or JPEG. Anything else is no picture."""
    text = str(value or "").strip()
    if not text:
        return None
    p = Path(text)
    if not p.is_absolute() or p.suffix.lower() not in PICTURE_TYPES or not p.is_file():
        return None
    return p


def _count(value) -> int | None:
    """A whole number of a daily score, or None: a missing number is "not measured yet", never 0."""
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 0 else None


def read_wishes(path: Path) -> dict:
    """wishes.json: what the owner asked for, the goal of the day with its score, and the goals, read at each page load
    and never copied into the repository. Every shown sentence is plain words: an entry that carries an internal id, a
    PR number, a file name or a commit hash is refused (counted, never shown). A missing number of the score is None
    ("not measured yet"), never 0. A missing or broken file is a short state, never an exception; a picture is kept
    only when it is an existing PNG or JPEG named in the file."""
    path = Path(path)
    empty = {"state": "missing", "updated": "", "goal": "", "score": {"date": "", **{k: None for k in SCORE_KEYS}},
             "wishes": [], "goals": [], "release": {}, "install": [], "refused": 0}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return empty
    except OSError:
        return {**empty, "state": "bad"}
    try:
        data = json.loads(text)
    except ValueError:
        return {**empty, "state": "bad"}
    if not isinstance(data, dict) or not isinstance(data.get("wishes"), list):
        return {**empty, "state": "bad"}
    goal = str(data.get("goal") or "").strip()
    if plain_problems(goal):
        goal = ""
    raw_score = data.get("score") if isinstance(data.get("score"), dict) else {}
    score = {"date": str(raw_score.get("date") or "").strip()}
    for key in SCORE_KEYS:
        score[key] = _count(raw_score.get(key))          # None: not measured yet, never 0
    wishes, goals, refused = [], [], 0
    for w in data["wishes"]:
        if not isinstance(w, dict):
            refused += 1
            continue
        state, parked = w.get("state"), w.get("parked") is True
        wish = str(w.get("wish") or "").strip()
        nxt, who = str(w.get("next") or "").strip(), str(w.get("who") or "").strip()
        if state not in WISH_STATES or not wish or any(plain_problems(t) for t in (wish, nxt, who)):
            refused += 1
            continue
        pic = _picture(w.get("picture"))
        wishes.append({"wish": wish, "asked": str(w.get("asked") or "").strip(), "state": state,
                       "state_words": WISH_STATES[state] + (", parked by you" if parked else ""),
                       "parked": parked, "next": nxt, "who": who,
                       "picture": str(pic) if pic else "", "picture_url": f"/wish/picture/{len(wishes)}" if pic else ""})
    goals = []
    raw_goals = data.get("goals")
    for g in raw_goals if isinstance(raw_goals, list) else []:
        if not isinstance(g, dict):
            refused += 1
            continue
        goal_text, now_text = str(g.get("goal") or "").strip(), str(g.get("now") or "").strip()
        if not goal_text or plain_problems(goal_text) or plain_problems(now_text):
            refused += 1
            continue
        goals.append({"goal": goal_text, "now": now_text})
    release = {}
    raw_release = data.get("release")
    if isinstance(raw_release, dict):
        rel_goal, rel_now = str(raw_release.get("goal") or "").strip(), str(raw_release.get("now") or "").strip()
        conditions = []
        for c in raw_release.get("conditions") if isinstance(raw_release.get("conditions"), list) else []:
            if not isinstance(c, dict):
                continue
            text, state = str(c.get("condition") or "").strip(), str(c.get("state") or "").strip()
            if text and state and not plain_problems(text) and not plain_problems(state):
                conditions.append({"condition": text, "state": state})
        if rel_goal and not plain_problems(rel_goal) and not plain_problems(rel_now):
            parked = str(raw_release.get("parked") or "").strip()
            release = {"goal": rel_goal, "now": rel_now, "parked": parked if not plain_problems(parked) else "", "conditions": conditions}
    install = []
    for i in data.get("install") if isinstance(data.get("install"), list) else []:
        if not isinstance(i, dict):
            continue
        way, works = str(i.get("way") or "").strip(), str(i.get("works") or "").strip()
        if way and works and not plain_problems(way) and not plain_problems(works):
            install.append({"way": way, "works": works})
    return {"state": "ok", "updated": str(data.get("updated") or ""), "goal": goal, "score": score, "wishes": wishes,
            "goals": goals, "release": release, "install": install, "refused": refused}


#: the three lists of what fully works, as a person reads them (the file's own words are never shown: no ids, no file names)
WORK_GROUPS = (("app", ("app", "phone", "android")), ("server", ("server",)), ("browser", ("browser", "web")))
WORK_MEDIA = re.compile(r"\.(?:png|jpe?g|gif|webp|mp4|webm|mkv|mov|mp3|m4a|wav|ogg)\b", re.I)
WORK_PROOF = re.compile(r"\b(?:proof|picture|screenshot|photo|recording|video|recorded)\b", re.I)
WORK_CHECKED = re.compile(r"\bcheck(?:ed)?\s*[:=]?\s*(?:yes|done|ok|✓|true)\b", re.I)
WORK_UNCHECKED = re.compile(r"\bcheck(?:ed)?\s*[:=]?\s*(?:no|not yet|todo|false)\b", re.I)
WORK_STATE = re.compile(r"\s[-–]\s(works?|broken|not tried|not built)\b", re.I)
WORK_STATE_WORDS = {"works": "works", "broken": "does not work", "not-tried": "not tried", "not-built": "not built"}
#: the separate check of the three lists, a file beside the list; its line names the same counts as the list itself
CHECK_NAME = "FULLY-WORKING-CHECK.md"
FW_CHECK = re.compile(r"FW-checked:\s*(.+)$", re.I | re.M)
FW_PAIR = re.compile(r"\b([ABC])\s+(\d+)\s*/\s*(\d+)\b")
WORK_LETTER = {"A": "app", "B": "server", "C": "browser"}


def _working_state(text: str) -> str:
    """The state the file itself gives a line: works, broken, not-tried or not-built; "" when it gives none."""
    m = WORK_STATE.search(text)
    if not m:
        return ""
    word = m.group(1).lower()
    return {"works": "works", "broken": "broken", "not tried": "not-tried", "not built": "not-built"}.get(word, "")


def _plain_title(text: str) -> str:
    """A line's title as a person reads it: ids, hashes, model names and file names go, word by word."""
    words = _claim_text(text, {}).split()
    return " ".join(w for w in words if not any(rx.search(w) for _, rx in BAD_IN_PLAIN))


def _working_line(text: str) -> dict | None:
    """One step of the works file: its plain title, the state the file gives it in plain words, whether it has a
    picture, recording or walk record as proof, and whether a separate check is recorded. None for a heading, an
    empty line, a table rule or an introduction that is not a step."""
    s = text.strip()
    if not s or s.startswith("#"):
        return None
    if s.startswith("|"):
        cells = [c.strip() for c in s.strip("|").split("|")]
        if not cells or all(set(c) <= set("-: ") for c in cells if c):
            return None
        title = cells[0]
    else:
        s = s[1:].strip() if s[0] in "-*+" else s
        title = re.split(r"\s+[|–-]\s+", s, maxsplit=1)[0]
    state = _working_state(text)
    has_proof = bool(WORK_MEDIA.search(text) or WORK_PROOF.search(text) or re.search(r"`[^`]+`", text))
    checked = bool(WORK_CHECKED.search(text)) and not WORK_UNCHECKED.search(text)
    if not re.match(r"^\d+[.)]\s", title) and not (state or has_proof or checked):
        return None                                  # an introduction, not a step
    title = _plain_title(title)
    if not title:
        return None
    return {"title": title, "state": state, "state_words": WORK_STATE_WORDS.get(state, ""),
            "proof": has_proof, "checked": checked}


def read_working(path: Path) -> dict:
    """FULLY-WORKING.md: the three lists (app, server, browser) of what fully works, each line with its proof and its
    separate check. A group's number is shown only when the separate check (FULLY-WORKING-CHECK.md beside the list)
    has a line FW-checked: A x/y, B x/y, C x/y that agrees with the list's own counts and its number of lines;
    otherwise it is None ("not measured yet"), never 0 and never a guess. A missing or broken file is a short state;
    nothing here is ever copied into the repository."""
    path = Path(path)
    groups = {key: {"works": None, "total": None, "lines": []} for key, _ in WORK_GROUPS}
    try:
        text = path.read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return {"state": "missing", "groups": groups}
    except OSError:
        return {"state": "bad", "groups": groups}
    current = None
    for line in text.splitlines():
        if line.strip().startswith("#"):
            name = line.strip().lstrip("#").strip().lower()
            current = next((key for key, words in WORK_GROUPS if any(w in name for w in words)), None)
            continue
        if current is None:
            continue
        row = _working_line(line)
        if row is not None:
            groups[current]["lines"].append(row)
    stated = _works_counts(text)                     # the list's own counts at its top
    try:
        checked = _fw_checked((path.parent / CHECK_NAME).read_text(encoding="utf-8-sig"))
    except OSError:
        checked = {}                                 # no separate check written: not measured yet
    for key, g in groups.items():
        g["total"] = len(g["lines"])
        pair = checked.get(key)
        # a number only when the separate check exists, agrees with the list's counts and its number of lines
        g["works"] = pair[0] if pair and stated.get(key) == pair and pair[1] == g["total"] else None
    return {"state": "ok", "groups": groups}


def _works_counts(text: str) -> dict[str, tuple[int, int]]:
    """The list's own counts at its top: 'A works: 6 of 25' -> {"app": (6, 25)}, and B and C alike."""
    out = {}
    for letter, key in WORK_LETTER.items():
        m = re.search(rf"^{letter} works:\s*(\d+)\s*of\s*(\d+)\s*$", text, re.I | re.M)
        if m:
            out[key] = (int(m.group(1)), int(m.group(2)))
    return out


def _fw_checked(text: str) -> dict[str, tuple[int, int]]:
    """The separate check's line 'FW-checked: A 6/25, B 9/21, C 7/19', one pair per group; {} when it is not there."""
    m = FW_CHECK.search(text or "")
    if not m:
        return {}
    return {WORK_LETTER[letter]: (int(x), int(y)) for letter, x, y in FW_PAIR.findall(m.group(1))}


def read_live(root: Path, now_file=None, now: datetime | None = None, runner=subprocess.run) -> dict:
    """How fresh this page is, in plain words: when it was last brought up to date, the line when it is
    behind main (main has had roadmap rows for over 15 minutes that the page lacks, or they cannot be merged),
    or when the last fetch failed so it could not check. The checkout says what it can by itself; a
    refresher's saved answer (roadmap-now.json) adds the merge and fetch results."""
    answer = live.status(root, now=now, runner=runner)
    kept = live.saved(now_file) if now_file else {}
    fetch_failed = False
    if kept and kept.get("head") and kept.get("head") == answer.get("head"):
        answer["checked_at"] = str(kept.get("checked_at") or "")
        if kept.get("merge") == "conflict":
            answer["behind"] = True
            answer["why"] = str(kept.get("why") or "main and the page change the same words")
        if kept.get("fetch") == "failed":
            fetch_failed = True
            answer["fetch"] = "failed"
            answer["why"] = str(kept.get("why") or "main could not be fetched just now")
    hhmm = live.hm(answer.get("updated_at", ""))
    if fetch_failed:
        answer["line"] = ("This page is behind, and could not check just now for newer changes."
                          if answer.get("behind") else "Could not check just now for newer roadmap changes.")
        answer["quiet"] = "could not check just now"
    else:
        answer["line"] = ("This page is behind: last brought up to date at " + (hhmm or "an unknown time")) if answer.get("behind") else ""
        answer["quiet"] = ("brought up to date at " + hhmm) if hhmm else "brought up to date: not known here"
    return answer


def read_queue(queue_dir: Path, runner=subprocess.run) -> dict:
    """The helpers' queue as `python q.py status` prints it: done, in work, waiting. Only status is ever run, never
    next/finish/fail (those take and close jobs). No console window on Windows. Missing or broken: a short state."""
    script = Path(queue_dir) / "q.py"
    if not script.is_file():
        return {"state": "missing"}
    try:
        r = runner([sys.executable, str(script), "status"], cwd=str(queue_dir), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=60, creationflags=launch.NO_WINDOW)
    except (OSError, subprocess.SubprocessError):
        return {"state": "bad"}
    first = (r.stdout or "").strip().splitlines()[:1]
    counts = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", first[0] if first else "")}
    if r.returncode != 0 or not {"todo", "doing", "done"} <= set(counts):
        return {"state": "bad"}
    return {"state": "ok", "waiting": counts["todo"], "working": counts["doing"], "done": counts["done"]}


#: the windows of usage.csv in the owner's words, in the order they are shown
USAGE_LABELS = (("Claude", "five_hour", "Claude session"), ("Claude", "seven_day", "Claude week"),
                ("OpenCode", "go_rolling", "OpenCode session"), ("OpenCode", "go_weekly", "OpenCode week"),
                ("OpenCode", "go_monthly", "OpenCode month"))


def read_usage(path: Path) -> dict:
    """How much of Claude and OpenCode is used: the newest line of each window in usage.csv, and when it was read.
    One pass over the file keeping only the newest line per window (it grows all day, every few minutes)."""
    if not Path(path).is_file():
        return {"state": "missing", "rows": [], "read_at": ""}
    newest: dict[tuple[str, str], tuple[str, int]] = {}
    read_at = ""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            for line in f:
                parts = [p.strip() for p in line.split(",")]
                if len(parts) < 4 or not parts[0]:
                    continue
                stamp, name, window, used = parts[0], parts[1], parts[2], parts[3]
                read_at = max(read_at, stamp)
                try:
                    percent = max(0, min(100, int(float(used))))
                except ValueError:
                    continue
                key = (name, window)
                if key not in newest or stamp >= newest[key][0]:
                    newest[key] = (stamp, percent)
    except OSError:
        return {"state": "bad", "rows": [], "read_at": ""}
    rows = [{"label": label, "percent": newest[(name, window)][1]} for name, window, label in USAGE_LABELS if (name, window) in newest]
    return {"state": "ok" if rows else "empty", "rows": rows, "read_at": read_at}


#: model and helper names mean nothing to the person reading the page: never shown
MODEL_WORDS = re.compile(r"\b(?:claude|sonnet|opus|haiku|subq|gpt|qwen|deepseek|kimi|gemini|llama|mistral|codex|chatgpt)\b", re.I)
_CLAIM_ID = re.compile(r"\b(?:P\d+-\d+[a-z]?|N-\d+)\b")
_HEX = re.compile(r"\b[0-9a-f]{7,40}\b")
_PARENS = re.compile(r"\([^()]*\)")


def _claim_text(text: str, titles: dict[str, str]) -> str:
    """An agent's own sentence in plain words: item ids become their titles (an unknown id goes), model names go,
    commit hashes go. Only ever shown as text."""
    text = _PARENS.sub(" ", text or "")
    for ident, title in sorted(titles.items(), key=lambda kv: -len(kv[0])):
        text = re.sub(rf"(?<![\w-]){re.escape(ident)}(?![\w-])", title, text)
    text = _CLAIM_ID.sub(" ", text)
    text = MODEL_WORDS.sub(" ", text)
    text = _HEX.sub(" ", text)
    return " ".join(text.split())


def plain_claim(claim: dict, items: dict) -> dict:
    """"Working now" as a reader sees it: plain titles and "helpers", never an id, a hash, a branch name, a PR
    number or a model name."""
    titles = {i: str(it.get("title") or i) for i, it in items.items()}
    by = str(claim.get("by") or "")
    return {**claim,
            "by": "helpers" if MODEL_WORDS.search(by) or "helper" in by.lower() else by.strip(),
            "doing": _claim_text(str(claim.get("doing") or ""), titles),
            "state": _claim_text(str(claim.get("state") or ""), titles),
            "branch": "", "pr": ""}


# ------------------------------------------------------------------------------------------------------------------ the state
def board_state(root: Path = rp.ROOT, wdir: Path | None = None, now: datetime | None = None, runner=subprocess.run,
                open_file=None, queue_dir=None, usage_file=None, wishes_file=None, now_file=None, working_file=None) -> dict:
    p = rp.load(root)
    errors, warnings = rp.validate(p)
    est = rp.estimates(p)
    notes, note_problems = rn.read_all(root)
    note_problems += rn.cross_check(notes)
    nsum = rn.summary(notes)
    empty = {"count": 0, "details": 0, "waiting": [], "last": ""}
    items: dict[str, dict] = {}
    for t in set(p.tasks) | set(p.items):
        meta = p.items.get(t, {})
        items[t] = {
            "id": t,
            "title": rp.title_of(p, t),
            "kind": meta.get("kind", "feature"),
            "note": meta.get("note", ""),
            "proposal": bool(meta.get("proposal")),
            "pending": bool(meta.get("pending")),          # an idea typed on the board, its write-up not yet written
            "from": meta.get("from", ""),
            "size": rp.size_of(p, t),
            "days": rp.agent_days(rp.size_of(p, t)),
            "state": rp.state_of(p, t),                    # derived: todo, built, reopened (the owner reported a problem) or walked (proven, or his word on an item only he can finish)
            "evidence": rp.evidence_of(p, t),
            "owner_check": ({"at": p.owner_checks[t]["at"], "body": p.owner_checks[t]["body"]} if t in p.owner_checks else None),
            "problem": ({"at": p.problems[t]["at"], "body": p.problems[t]["body"]} if t in p.problems else None),
            "can_finish": meta.get("kind") == "owner" and rp.state_of(p, t) != "walked",        # "I did this": only for what only he can finish
            "can_judge": bool(meta.get("judge")),                                               # "I checked it": his own judgement is part of the acceptance
            "why": rp.why_of(p, t) or "",
            "owner_step": str(p.status.get(t, {}).get("owner_step") or "") if rp.waits_on_owner(p, t) else "",   # built, and the one step left is his
            "needs": [{"id": n, "mark": m, "title": p.items.get(n, {}).get("title", n)} for n, m in rp.needs_of(p, t)],
            "est": est["items"].get(t),
            "notes": nsum.get(t, empty),
        }
    for t, it in items.items():                       # an item only the owner can do carries its pinned "what to do" (the latest detail note), shown in pink on its row
        if it["kind"] == "owner" and it["state"] != "walked":
            det = [n for n in rn.thread(notes, t) if n.get("type") == "detail"]
            it["what_to_do"] = det[-1]["body"] if det else ""
    claims = [plain_claim(c, items) for c in rw.list_claims(root, now=now, wdir=wdir)]
    pending = rw.git_pending(root, runner=runner)
    counts = est["counts"]
    bugs = read_bugs(root)
    progress = {
        "built": {"done": counts["done"] + counts["built"], "total": counts["all"]},   # built or walked, of all in Now
        "proven": {"done": counts["done"], "total": counts["all"]},                     # walked only
        "waiting": [t for t in rp.flat_ids(p.order) + rp.flat_ids(p.later) if items.get(t, {}).get("state") == "built"],
        "bugs": bugs,
    }
    # the plain-words numbers at the very top: every one computed (see roadmap_progress.py), never typed by hand
    headline = {
        "finished": {"done": counts["done"], "total": counts["all"]},     # walked, as the board defines done
        "waiting": counts["built"],                                       # built, not walked yet
        "tried": pg.tried_split(rp.evidence_of(p, t) for t in set(p.status) | p.owner_done if rp.state_of(p, t) == "walked"),
        "history": pg.finished_history(root, now=now, runner=runner),
        "pages": pg.read_pages(root),
        "faults": {"open": bugs["total"] - bugs["fixed"] if bugs["state"] == "ok" else None,
                   "fixed_this_week": pg.faults_fixed_this_week(root, now=now, runner=runner)},
        "changed": pg.changed_since_yesterday(root, now=now, runner=runner),
    }
    book = {"atlas": (root / BOOK / "atlas.html").is_file(), "designs": (root / BOOK / "design-index.html").is_file()}
    open_path, queue_path, usage_path, wishes_path, now_path, working_path = owner_paths(root, open_file, queue_dir, usage_file, wishes_file, now_file, working_file)
    top = {"wishes": read_wishes(wishes_path), "queue": read_queue(queue_path, runner=runner), "usage": read_usage(usage_path),
           "working": read_working(working_path)}
    live_now = read_live(root, now_path, now=now, runner=runner)
    state = {
        "board": "encore-roadmap",
        "code": RUNNING_CODE,
        "stale": code_hash() != RUNNING_CODE,
        "started": STARTED,
        "root": str(root),
        "branch": rw.git_branch(root, runner=runner),
        "pending": pending,
        "version": p.version,
        "order": p.order,
        "later": p.later,
        "items": items,
        "total": est["total"],
        "counts": est["counts"],
        "constants": {"S": rp.SIZE_DAYS["S"], "M": rp.SIZE_DAYS["M"], "L": rp.SIZE_DAYS["L"], "rate": rp.RATE, "slowdown": list(rp.SLOWDOWN), "builtRemaining": rp.BUILT_REMAINING},
        "errors": errors,
        "warnings": warnings,
        "board_thread": nsum.get(rn.BOARD, empty),
        "note_problems": note_problems,
        "working": {"claims": claims, "staleHours": rw.STALE_HOURS},
        "top": top,
        "live": live_now,
        "progress": progress,
        "headline": headline,
        "book": book,
    }
    # one fingerprint of everything a person can see, so the page re-draws only when something changed (hours quiet tick on their own)
    watch = [state["version"], {k: (v["title"], v["state"], v["size"], v["pending"], v["notes"], v["evidence"], v["owner_step"]) for k, v in sorted(items.items())}, state["board_thread"],
             [(c["id"], c["updated"], c["status"]) for c in claims], pending, state["stale"], note_problems, errors, warnings, progress, headline, book, top, live_now]
    state["stamp"] = hashlib.sha256(json.dumps(watch, sort_keys=True, default=str).encode()).hexdigest()[:12]
    return state


class BoardServer(ThreadingHTTPServer):
    daemon_threads = True
    # ONE board per port. Python's default (SO_REUSEADDR) is only about restarting quickly on Linux and macOS; on WINDOWS the same option lets a second server bind a port
    # that is already taken, so an old board and a new one would share it silently (proved by test_a_second_start_opens_the_running_board_but_never_starts_another).
    # There the port is taken exclusively instead, which also keeps another program from claiming it while the board runs.
    allow_reuse_address = sys.platform != "win32"

    def server_bind(self) -> None:
        if sys.platform == "win32":
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    root: Path
    wdir: Path
    open_file: object
    queue_dir: object
    usage_file: object
    wishes_file: Path
    now_file: object
    working_file: object


def make_server(root: Path, port: int, open_file=None, queue_dir=None, usage_file=None, wishes_file=None, now_file=None, working_file=None) -> BoardServer:
    class Handler(BaseHTTPRequestHandler):
        server_version = "EncoreRoadmap/2"
        server: BoardServer

        def log_message(self, fmt: str, *args: object) -> None:  # quiet
            pass

        def _host_ok(self) -> bool:
            host, _, port_s = (self.headers.get("Host") or "").lower().partition(":")
            if host not in HOSTS:
                return False
            return (port_s == str(self.server.server_address[1])) if port_s else self.server.server_address[1] == 80

        def _origin_ok(self) -> bool:
            """A write from another page is refused: the Origin, when a browser sends one, must be this server.
            (A page under /book/ is the same origin, so this is not what stops IT: its Content-Security-Policy is.)"""
            origin = self.headers.get("Origin")
            if origin is None:
                return True
            o = urlsplit(origin)
            return o.scheme in ("http", "https") and o.netloc.lower() == (self.headers.get("Host") or "").lower()

        def _send(self, code: int, body: bytes, ctype: str, csp: str | None = None, opener: str | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", csp or "default-src 'none'; frame-ancestors 'none'")
            if opener:
                self.send_header("Cross-Origin-Opener-Policy", opener)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: object) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _state(self) -> dict:
            return board_state(root, wdir=self.server.wdir, open_file=self.server.open_file, queue_dir=self.server.queue_dir,
                               usage_file=self.server.usage_file, wishes_file=self.server.wishes_file, now_file=self.server.now_file,
                               working_file=self.server.working_file)

        def do_GET(self) -> None:  # noqa: N802
            if not self._host_ok():
                return self._json(403, {"error": "this server answers only on this computer"})
            url = urlsplit(self.path)          # a query string (a cache-buster, a bookmark) is ignored, except where an endpoint reads one
            try:
                if url.path in ("/", "/index.html"):
                    body, csp = page()
                    return self._send(200, body, "text/html; charset=utf-8", csp)
                if url.path == "/api/hello":
                    return self._json(200, {"board": "encore-roadmap", "code": RUNNING_CODE, "code_date": CODE_DATE, "root": str(root), "pid": os.getpid(), "started": STARTED})
                if url.path == "/api/state":
                    return self._json(200, self._state())
                if url.path == "/api/notes":
                    item = (parse_qs(url.query).get("item") or [""])[0]
                    if not rn.ITEM_RE.match(item):
                        return self._json(400, {"error": "ask for one item: /api/notes?item=P3-12"})
                    notes, _ = rn.read_all(root)
                    view = rn.thread(notes, item)
                    waiting = {n["id"]: n["waiting_for"] for n in rn.waiting(notes, item)}
                    return self._json(200, {"item": item, "notes": [{**n, "waiting_for": waiting.get(n["id"], [])} for n in view]})
                if url.path.startswith("/wish/picture/"):
                    return self._wish_picture(url.path[len("/wish/picture/"):])
                if url.path == "/book" or url.path.startswith("/book/"):
                    return self._book(url.path[len("/book"):])
            except Exception:  # noqa: BLE001 - a broken file must not kill the board; the page says so
                return self._json(500, {"error": "the board could not read the plan files (details in the console window)"})
            self._json(404, {"error": "not found"})

        def _wish_picture(self, raw: str) -> None:
            """One picture the wish list names, by its place in the list: only an existing PNG or JPEG named in
            wishes.json is ever served, and no path comes from the request."""
            try:
                n = int(raw)
            except ValueError:
                return self._json(404, {"error": "not found"})
            wishes = read_wishes(self.server.wishes_file)
            rows = wishes.get("wishes") or []
            picture = Path(rows[n]["picture"]) if wishes.get("state") == "ok" and 0 <= n < len(rows) and rows[n].get("picture") else None
            ctype = PICTURE_TYPES.get(picture.suffix.lower()) if picture else None
            if picture is None or ctype is None or not picture.is_file():
                return self._json(404, {"error": "not found"})
            try:
                body = picture.read_bytes()
            except OSError:
                return self._json(404, {"error": "not found"})
            self._send(200, body, ctype)

        def _book(self, raw: str) -> None:
            """The picture book, read-only: only a file under docs/requirements with a web content type, with its own policy."""
            target = book_file(root / BOOK, raw or "/")
            ctype = BOOK_TYPES.get(target.suffix.lower()) if target else None
            if target is None or ctype is None:
                return self._json(404, {"error": "not found"})
            try:
                body = target.read_bytes()
            except OSError:
                return self._json(404, {"error": "not found"})
            # COOP: a window the book opens is cut off from it, so it cannot be scripted back into the board either
            self._send(200, body, ctype, BOOK_CSP, opener="same-origin")

        def do_POST(self) -> None:  # noqa: N802
            # Read the body FIRST, even when the request is about to be refused: answering without reading it makes some clients see a reset connection.
            try:
                n = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                n = 0
            if n > MAX_BODY:
                self.close_connection = True
                return self._json(413, {"error": "too large"})
            raw = self.rfile.read(n) if n else b""
            if not self._host_ok():
                return self._json(403, {"error": "this server answers only on this computer"})
            if not self._origin_ok():
                return self._json(403, {"error": "this write comes from another page, not from the board"})
            if self.headers.get("X-Roadmap") != "1":
                return self._json(403, {"error": "missing the X-Roadmap header"})
            path = urlsplit(self.path).path
            try:
                payload = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "not JSON"})
            if not isinstance(payload, dict):
                return self._json(400, {"error": "not an object"})
            try:
                if path == "/api/order":
                    code, body = rp.apply_order(root, payload)
                    return self._json(code, body)
                if path == "/api/move":                      # a drag: the item lands where it was dropped and what it needs (or what needs it) is carried along
                    code, body = rp.apply_move(root, payload)
                    return self._json(code, body)
                if path == "/api/notes":
                    return self._json(*self._note(payload))
                if path == "/api/ideas":
                    return self._json(*self._idea(payload))
                if path == "/api/check":
                    return self._json(*self._check(payload))
            except rn.NoteError as e:
                return self._json(400, {"error": str(e)})
            except Exception:  # noqa: BLE001
                return self._json(500, {"error": "the board could not write (details in the console window)"})
            self._json(404, {"error": "not found"})

        # -- writes from the page: always as the owner (the page is his); the label is not a login, see roadmap_notes.py
        def _who(self, payload: dict) -> tuple[str, str]:
            role, by = payload.get("role"), payload.get("by") or "Owner"
            if role not in HTTP_ROLES or not isinstance(by, str):
                raise rn.NoteError("this page writes only as the owner; AI agents and developers use `python tools/roadmap.py`")
            return role, by

        def _known(self) -> set[str]:
            p = rp.load(root)
            return set(p.tasks) | set(p.items)

        def _note(self, payload: dict) -> tuple[int, dict]:
            role, by = self._who(payload)
            to = payload.get("to") or []
            if not isinstance(to, list):
                raise rn.NoteError("`to` is a list of roles")
            for k in ("item", "body", "type"):
                if k in payload and not isinstance(payload[k], str):
                    raise rn.NoteError(f"`{k}` must be text")
            note = rn.add(root, payload.get("item", ""), role, by, payload.get("body", ""), payload.get("type", "note"), to,
                          payload.get("reply_to") or None, payload.get("replaces") or None, self._known())
            return 200, {"ok": True, "note": note}

        def _check(self, payload: dict) -> tuple[int, dict]:
            self._who(payload)
            vals = [payload.get(k, "") for k in ("item", "action", "body")]
            if not all(isinstance(v, str) for v in vals):
                raise rn.NoteError("item, action and body must be text")
            return 200, {"ok": True, **rp.owner_action(root, vals[0], vals[1], vals[2])}

        def _idea(self, payload: dict) -> tuple[int, dict]:
            _, by = self._who(payload)
            vals = [payload.get(k, "") for k in ("title", "note", "kind", "size")]
            position = payload.get("position", "end")
            if not all(isinstance(v, str) for v in vals) or not isinstance(position, str):
                raise rn.NoteError("title, note, kind, size and position must be text")
            return 200, {"ok": True, "idea": rp.add_idea(root, vals[0], vals[1], vals[2], vals[3], by, position)}

    srv = BoardServer(("127.0.0.1", port), Handler)
    srv.root, srv.wdir = root, rw.work_dir(root)
    paths = owner_paths(root, open_file, queue_dir, usage_file, wishes_file, now_file, working_file)
    srv.open_file, srv.queue_dir, srv.usage_file = paths[0], paths[1], paths[2]
    srv.wishes_file, srv.now_file, srv.working_file = paths[3], paths[4], paths[5]
    return srv


def _option(argv: list[str], name: str) -> str | None:
    """The value after --name, or None (a missing value is a start error, not a silent default)."""
    if name not in argv:
        return None
    try:
        return argv[argv.index(name) + 1]
    except IndexError:
        raise SystemExit(f"{name} needs a path after it") from None


def main(argv: list[str]) -> int:
    port = DEFAULT_PORT
    if "--port" in argv:
        port = int(argv[argv.index("--port") + 1])
    root = Path(argv[argv.index("--root") + 1]).resolve() if "--root" in argv else rp.ROOT      # another checkout (a developer's clone, or a scratch copy to try things on)
    open_file, queue_dir, usage_file = _option(argv, "--open-file"), _option(argv, "--queue-dir"), _option(argv, "--usage-file")
    wishes_file, now_file = _option(argv, "--wishes-file"), _option(argv, "--now-file")
    working_file = _option(argv, "--working-file")
    try:
        srv = make_server(root, port, open_file=open_file, queue_dir=queue_dir, usage_file=usage_file, wishes_file=wishes_file, now_file=now_file, working_file=working_file)
    except OSError:
        other = launch.probe(port)
        verdict, message = launch.decide_when_port_is_taken(other, code_hash(), port, CODE_DATE)
        print(message)
        if verdict == "replace" and launch.stop_board(other, port):
            end = time.monotonic() + 10
            while True:
                try:
                    srv = make_server(root, port, open_file=open_file, queue_dir=queue_dir, usage_file=usage_file, wishes_file=wishes_file, now_file=now_file, working_file=working_file)        # the older board is gone: this one takes the port
                    break
                except OSError:
                    if time.monotonic() > end:
                        print("The older board has stopped, but the port is still busy; start the board again in a moment.")
                        return 1
                    time.sleep(0.5)
        else:
            if other is not None and "--no-open" not in argv:     # never leave the person with only a message
                print("Opened as:", launch.open_board(port, app_window="--tab" not in argv))
            return 0 if other is not None else 1
    print("Encore roadmap board is running.")
    print("Leave this window open while you use the board; close it (or press Ctrl+C) when you are done.")
    print(f"For a bookmark: http://{launch.NAME}:{port}/    Reading and writing: {root}")
    if "--no-open" not in argv:
        threading.Timer(0.6, lambda: print("Opened as:", launch.open_board(port, app_window="--tab" not in argv))).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
