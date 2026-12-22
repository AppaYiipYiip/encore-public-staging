"""roadmap-rework.html: the PROPOSAL for reworking the roadmap from the requirements (D-85, the owner's twelfth message).

Direction of work: from a requirement to a work item, never the other way round. Everything that can be computed is computed from the generated area pages and from the board
(docs/roadmap/*.json); everything that needs reading is a hand-written row below, and this script FAILS THE BUILD when
  * an open or Later board item has no row,
  * a row names a requirement that does not exist,
  * a requirement that still needs work (Today is not EXISTS) belongs to no workstream.
It never writes the board: the order of the board and its page are the owner's alone, and no area is marked APPROVED here (D-77).
"""
import glob
import json
import os
import re
import sys
from gen import *

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))      # docs
_BOARD = os.path.join(_ROOT, "roadmap")
items = json.load(open(os.path.join(_BOARD, "items.json"), encoding="utf-8"))
order = json.load(open(os.path.join(_BOARD, "order.json"), encoding="utf-8"))
status = json.load(open(os.path.join(_BOARD, "status.json"), encoding="utf-8"))

# ---------------------------------------------------------------- the requirement cards, read back from the generated area pages
cards = {}
for f in sorted(glob.glob(os.path.join(OUT, "req-*.html"))):
    s = open(f, encoding="utf-8").read()
    for part in s.split('<div class="req" id="')[1:]:
        rid = part[:part.index('"')]
        title = re.sub(r"<[^>]+>", "", re.search(r'class="title">(.*?)</span>', part, re.S).group(1))
        m = re.search(r'class="pill m-(\w+)"', part)
        t = re.search(r'class="pill p-(\w+)"', part)
        today = re.search(r"<dt>(?:Today|As [^<]*)</dt><dd>(.*?)</dd>", part, re.S)
        st = re.search(r'class="pill s-(\w+)"', today.group(1)) if today else None
        cards[rid[4:]] = dict(id=rid[4:], title=title, must=(m.group(1) if m else "?"), tag=(t.group(1) if t else "?"), today=(st.group(1) if st else "unknown"),
                              page=os.path.basename(f))
for _fn in ("02-nfr.html", "06-integration-release.html", "07-maintenance.html"):
    _s = open(os.path.join(OUT, _fn), encoding="utf-8").read()
    for _m in re.finditer(r'<tr id="(REQ-[A-Z]+-\d+)">(.*?)</tr>', _s, re.S):
        _tds = re.findall(r"<td[^>]*>(.*?)</td>", _m.group(2), re.S)
        if len(_tds) < 7:
            continue
        _k = _m.group(1)[4:]
        _stmt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", _tds[1])).strip()
        _mu = re.search(r'class="pill m-(\w+)"', _tds[2])
        _tg = re.search(r'class="pill p-(\w+)"', _tds[3])
        _st = re.search(r'class="pill s-(\w+)"', _tds[6])
        cards[_k] = dict(id=_k, title=_stmt[:110] + ("…" if len(_stmt) > 110 else ""), must=(_mu.group(1) if _mu else "?"), tag=(_tg.group(1) if _tg else "?"),
                         today=(_st.group(1) if _st else "unknown"), page=_fn)
WORK = {k: c for k, c in cards.items() if c["today"] != "exists"}


def area(k):
    return k.split("-")[0]


# ---------------------------------------------------------------- the workstreams (the order is the proposal; the gates are the owner's, 5 Nov 2026)
WS = {
    "0": ("0", "Faults in what is built, and what is built but not walked", "before everything (D-74)",
          "Every requirement whose Today is WRONG, the three-button report (REQ-NFR-22), and the walks the board still owes. A person never meets these again."),
    "1": ("1", "A player that never strands a person: playback, offline and downloads", "Gate 1: you try the app on your own phone",
          "Playing, retrying, the queue, offline, downloads and the connection messages do what their cards say, walked on the old and the new phone."),
    "2": ("2", "The screens used every day: Home, Search, Library, Import, Settings", "Gate 1",
          "Home is never half empty, search and the artist page fill their pages, import and settings say what they do."),
    "3": ("3", "Install and first run, and the owner's section", "Gate 2: you install your real server yourself, by clicking",
          "The installer's cards, the Host's pages, the owner's part of the app and the connection stack, proven on a fresh computer."),
    "4": ("4", "Friends, invitations and Jam", "Gate 3: you invite your friend and jam with them",
          "A friend joins from an invitation, Jam starts empty, adds songs through the one Search, and friends see what they agreed to."),
    "5": ("5", "Suggestions, shuffle and Year in Music", "after the gates",
          "The Home made for you, the kinds of shuffle, Not for me, mixes and radios, and the Year in Music."),
    "6": ("6", "Later: nearby speaker, other clients, other platforms", "Later (D-58)",
          "Written so that nothing built now makes them impossible; not scheduled."),
    "M": ("M", "The numbers: speed, quality and limits (02-nfr)", "runs beside every workstream",
          "Every number has a measured value on a real phone and what the others publish beside it; a requirement is accepted only against a number that exists."),
    "R": ("R", "Release and upkeep", "before the public release",
          "Rebuilding, updating with a rollback, keeping dependencies fresh, the first release: the requirements of the release and maintenance pages."),
}
_ONB_W1 = {"ONB-03", "ONB-06", "ONB-09", "ONB-10", "ONB-16"}
_SRV_W4 = {"SRV-05", "SRV-09", "SRV-10", "SRV-11", "SRV-12"}


def ws_of(c):
    k = c["id"]
    a = area(k)
    if k == "SRV-13":
        return "0"          # the filing faults the board records (N-34 and its family): known faults in built things go first (D-74)
    if c["today"] == "wrong":
        return "0"
    if a == "NFR":
        return "M"
    if a in ("MNT", "REL"):
        return "R"
    if a in ("PLR", "DLD", "LST", "PLY") or k in _ONB_W1:
        return "1"
    if a in ("BRW", "SRC", "IMP", "VIS", "SET"):
        return "2"
    if a == "ONB":
        return "4" if k == "ONB-15" else "3"
    if a == "SRV":
        return "4" if k in _SRV_W4 else "3"
    if a in ("INS", "HST", "ACC") or k == "CLT-01":
        return "3"
    if a in ("JAM",) or (a == "SOC" and k not in ("SOC-21", "SOC-22")):
        return "4"
    if a == "REC" or k in ("SOC-21", "SOC-22"):
        return "5"
    return "6"          # GRP, the other CLT cards


for c in WORK.values():
    c["ws"] = ws_of(c)

# ---------------------------------------------------------------- the hand-read rows
# code: KEEP (stays, covered by the cards named) / SPLIT (too big: becomes slices named by cards) / FAULT (a fault in what is built; goes first) / OWNER (a step only the owner can take)
#       PROCESS (engineering, no product card) / MEASURE (becomes a number in 02-nfr) / GAP (no requirement yet: write one or drop it) / GAPF (a GAP that is a fault in what is built)
#       OBSOLETE (probably no longer true: verify, then close) / DONE (the baseline did what the item says: close it) / LATER (stays in Later) / CHECK (probably covered: confirm when the card is read)
# "X-*" in the card list means every card of that area that still needs work.
OPEN = [
    ("P4-02", "SPLIT", "4", ["JAM-*"], "Jam has 24 cards. Three are the owner's own words and WRONG (JAM-01, 04, 06): they go first (workstream 0). The rest become slices: adding songs, the Jam page, then invitations."),
    ("N-55", "PROCESS", "-", [], "How a release is tested (docs 06). No product card."),
    ("P5-01", "OWNER", "-", [], "Making the release key is the owner's step; Claude gives exact steps when it is time."),
    ("P5-02", "KEEP", "3", ["ONB-09"], "The app says an update is needed (ONB-09); the server side of updating is INS-14."),
    ("P0-09", "PROCESS", "-", [], "The first slice is written (the contributors page here and CONTRIBUTING). Left: one command for a full test setup."),
    ("N-56", "KEEP", "4", ["SOC-23"], "Playlists two people of one server both edit: SOC-23, written from docs/tasks/N-56."),
    ("P4-03", "KEEP", "4", ["SOC-05", "SOC-06", "SOC-08", "SOC-12", "BRW-03"], "What a friend is listening to, only if they agreed."),
    ("P4-19", "CLOSED", "-", ["SRV-10"], "Refused by the owner (D-86: nothing is bought). Friends on other servers get the same free reviewer-attacker pass and the advisor's review before Gate 3."),
    ("P4-09", "KEEP", "4", ["SOC-03", "SOC-04", "SOC-07", "SOC-12", "SRV-10"], "Friends on other servers, with the three levels of consent."),
    ("P4-08", "KEEP", "3", ["CLT-01", "SRV-10"], "The phone talks only to its own server (the one contract)."),
    ("P4-10", "SPLIT", "4", ["JAM-24", "SOC-07", "SOC-09"], "Jam across servers and playing a friend's playlist. Sharing as a link is N-01, which has no card."),
    ("N-23", "KEEP", "2", ["SRC-11"], "Search forgives a wrong letter: SRC-11; the rule for close enough is set from a measured list."),
    ("N-34", "FAULT", "0", ["SRV-13"], "Albums losing songs to Songs without an album: SRV-13, a fault in what is built; goes first."),
    ("N-26", "FAULT", "0", ["SRV-13"], "Imported songs filed under the uploading channel: SRV-13."),
    ("N-40", "KEEP", "1", ["DLD-15", "DLD-01"], "A download that stops when the app closes: DLD-15, written from the board; read, not run."),
    ("N-42", "KEEP", "2", ["IMP-07"], "The card says an import that stopped changing says so once."),
    ("N-48", "FAULT", "0", ["SRV-13"], "Songs the album pass held back: SRV-13."),
    ("P0-16", "CLOSED", "-", [], "Checks run on the public repository: the Hygiene workflow ran on 10 Dec 2026 and succeeded at 04:11 UTC (read with gh). Two later runs failed on a document-map rule that was fixed in the same hour."),
    ("N-14", "MEASURE", "2", ["LST-04"], "The artist page waiting two seconds becomes a number in 02-nfr and a measurement."),
    ("N-17", "KEEP", "3", ["HST-05"], "Rebuild library shows the music at once; Last sync tells the truth."),
    ("P2-12", "FAULT", "0", ["REC-01"], "REC-01 is WRONG: search and suggestions are made in the app, not on the server."),
    ("N-33", "KEEP", "2", ["VIS-05", "BRW-06"], "Play all for an artist the library does not hold."),
    ("N-28", "FAULT", "0", ["SRV-13"], "The artist of a channel-only upload: SRV-13."),
    ("N-30", "KEEP", "2", ["VIS-12", "CLT-01"], "Catalogue pictures come through the server; VIS-12 says where every picture comes from."),
    ("P2-15", "KEEP", "2", ["BRW-08"], "What's new is the one channel (BRW-08); the server's own check for new releases has no card."),
    ("P4-18", "KEEP", "2", ["BRW-11", "SET-06"], "Follow artists and a release notification, opt-in: BRW-11."),
    ("N-16", "PROCESS", "2", ["SRC-01", "SRC-02"], "The acceptance test of search: 40 real searches."),
    ("P1-18", "PROCESS", "1", ["PLR-12", "PLR-02"], "A walk on a real phone: calls, headphones, a full phone, a long pause."),
    ("P1-19", "KEEP", "3", ["SRV-14", "HST-07"], "A request id on every request: SRV-14."),
    ("P3-35", "MEASURE", "3", ["HST-05"], "How fast new music shows becomes a number in 02-nfr."),
    ("P0-13", "PROCESS", "-", [], "Replaced by the walks of the release candidate (rule D-74)."),
    ("P0-14", "OWNER", "-", [], "Gate 1: the owner tries the app on their phone."),
    ("N-18", "KEEP", "3", ["ACC-14", "HST-05"], "Away from home as a button; the command over a plain ssh session."),
    ("P3-26", "CLOSED", "-", [], "Written while the code was private. The repository is public (gh repo view says PUBLIC, 10 Dec 2026)."),
    ("P3-29", "MEASURE", "3", ["SRV-04"], "One slow request or hiccup cannot hurt everyone: a reliability rule and number for 02-nfr."),
    ("P3-20", "DONE", "-", ["INS-12", "INS-15", "INS-16"], "Add-ons built in, bring your own, or off: designed; the cards are INS-12, 15, 16."),
    ("P3-21", "DONE", "-", ["INS-02"], "Two doors to the same installation: INS-02."),
    ("P3-22", "DONE", "-", ["INS-15", "INS-16", "INS-18"], "The drawn setup pages for the new rules are drawn (INS drawings); the owner's approval is the review of the INS page."),
    ("P3-25", "KEEP", "3", ["INS-01", "INS-02", "HST-01"], "The small helper behind the buttons and the command."),
    ("P3-27", "KEEP", "3", ["INS-14"], "A release channel that moves only when someone decides."),
    ("P2-24", "KEEP", "3", ["ONB-09"], "App and server tell each other their versions."),
    ("P2-27", "KEEP", "3", ["ONB-09", "SRV-08"], "After a restore phones and server agree; one slice with P2-16."),
    ("P3-14", "KEEP", "3", ["INS-14", "HST-05"], "Updates that undo themselves."),
    ("P3-16", "KEEP", "3", ["HST-09"], "The password reset page."),
    ("N-05", "KEEP", "3", ["HST-05"], "Back up the music files with a button."),
    ("P3-11", "KEEP", "3", ["INS-08"], "An existing Navidrome is used, never changed."),
    ("P3-23", "SPLIT", "3", ["INS-*"], "The biggest build: the INS page has 21 cards. Slices by branch of the decision tree, each walked on a fresh computer (Linux, Docker, a virtual machine), then the add-on cards (INS-15 to 21)."),
    ("P3-06", "SPLIT", "3", ["HST-01", "HST-05", "HST-09", "VIS-08", "VIS-09", "VIS-10"], "The Host's pages: a button for everything, the welcome page, the Home that says what to do."),
    ("P3-07", "KEEP", "3", ["INS-13"], "Proof that a fresh computer installs from the guide, also on a slow line (measurement M-row)."),
    ("P3-18", "OWNER", "-", [], "Gate 2: the owner installs their real server by clicking."),
    ("P1-20", "PROCESS", "-", ["SET-09"], "Every word in one place: the base of the language work (N-41)."),
    ("P3-03", "KEEP", "3", ["SRV-15"], "Each phone holds its own key: SRV-15, written from the older documents on 10 Dec 2026."),
    ("P2-14", "FAULT", "0", ["PLR-14", "PLR-15"], "Lyrics from your own server: PLR-14 and PLR-15 are WRONG. The item's scope is these two cards."),
    ("P2-23", "KEEP", "3", ["CLT-01"], "One written rulebook that every client and the server follow."),
    ("P2-20", "KEEP", "3", ["SRV-15"], "The app keeps only a device key, never the password: SRV-15."),
    ("P2-19", "KEEP", "3", ["ONB-13", "ONB-14"], "The app finds the server without typing."),
    ("P2-10", "KEEP", "3", ["ONB-01", "ONB-15", "IMP-01"], "Sign in by invitation and bring your own music."),
    ("P3-10", "KEEP", "3", ["ONB-01", "ACC-03"], "Add a device by QR (ONB-01); see this phone and the others and sign one out (ACC-03)."),
    ("P5-07", "KEEP", "4", ["ONB-15"], "The install guide for a friend; the invitation carries everything."),
    ("P6-01", "DONE", "-", ["CLT-02", "CLT-09"], "The browser drawings are drawn (CLT-1 to 5); approval is the review of the CLT page."),
    ("P6-02", "LATER", "6", ["CLT-02"], "The browser version."),
    ("P4-23", "KEEP", "1", ["PLR-16"], "Crossfade (a COULD): the riskiest player extra; a one-page comparison before any code."),
    ("P4-12", "KEEP", "6", ["PLR-12", "CLT-05"], "The car's browse tree keeps its states (PLR-12, not walked in a car); voice on Android is CLT-05 (UNKNOWN: not tried)."),
    ("P4-22", "KEEP", "1", ["PLR-17"], "A home-screen widget (a COULD): drawn and approved first."),
    ("P4-04", "KEEP", "3", ["INS-11"], "Lossless audio: FLAC first, with its cost shown."),
    ("P4-20", "KEEP", "5", ["REC-04", "REC-23"], "Choose how suggestions are made: a ladder, each rung optional, the Host can switch off."),
    ("P4-01", "SPLIT", "5", ["REC-*"], "28 cards. Slices: the profile and shelves, the kinds of shuffle, radio, Not for me and blocking, the controls a person has over it."),
    ("P4-05", "KEEP", "5", ["SOC-21", "SOC-22"], "Year in Music."),
    ("N-54", "KEEP", "3", ["HST-12"], "Statistics for the Host, without watching anyone: HST-12, written from docs/tasks/N-54; one question to the owner stays open on the card."),
    ("P4-07", "KEEP", "1", ["PLR-10"], "Control one device from another."),
    ("P0-10", "PROCESS", "-", [], "Check that every library we use may legally be used."),
    ("P2-18", "KEEP", "1", ["ONB-03"], "A changed or expired sign-in is handled calmly."),
    ("P3-13", "KEEP", "3", ["HST-13", "ACC-13"], "The Host's storage budget and biggest-song limit: HST-13, written from the owner's own words of 3 Nov 2026; the notice when space is low is ACC-13."),
    ("P3-15", "PROCESS", "-", ["SRV-04"], "A security check of everything reachable from the internet, before the first friend."),
    ("P3-19", "CLOSED", "-", [], "Refused by the owner (D-86: nothing is bought). Security is checked the free way: a reviewer-attacker pass on every change to permanent data or security, and the advisor's review before each gate."),
    ("P3-24", "OWNER", "-", [], "Gate 3: the owner invites their friend and jams with them."),
    ("P3-12", "KEEP", "4", ["ONB-15", "JAM-09", "JAM-18"], "A friend's first week: the acceptance walk of Gate 3."),
    ("P4-21", "SPLIT", "1", ["PLY-12", "PLY-13", "PLY-14"], "Sort, drag and picture have cards; aliases, pins and folders have none."),
    ("P2-05", "KEEP", "2", ["IMP-06", "IMP-07"], "Importing has a stop button, progress and correct counts."),
    ("P2-07", "PROCESS", "-", [], "Remove leftover old code and a duplicate screen: after the freeze."),
    ("P2-13", "KEEP", "1", ["DLD-16"], "Downloads in the right format; stale files replaced: DLD-16."),
    ("P2-21", "SPLIT", "1", ["PLY-14"], "Picture has a card; description and select-many have none."),
    ("P2-06", "KEEP", "2", ["IMP-02", "IMP-09"], "Spotify import and Liked Songs: IMP-02; the 100-song limit of Spotify is said plainly (IMP-09)."),
    ("P2-17", "KEEP", "2", ["IMP-09", "IMP-03"], "Imported playlists that follow the original: IMP-09."),
    ("P4-15", "KEEP", "2", ["BRW-06", "BRW-07", "BRW-09"], "Genre pages, recently played, credits."),
    ("P2-16", "KEEP", "3", ["SRV-08", "ONB-09"], "The library repairs itself after a restore; one slice with P2-27."),
    ("P3-08", "KEEP", "3", ["INS-14", "SRV-08"], "Move the server to another computer; restores tested."),
    ("P3-09", "SPLIT", "4", ["ACC-07", "REC-19", "SOC-12"], "Delete your account and the privacy rules have cards; export your data has none."),
    ("P4-17", "KEEP", "4", ["SOC-15"], "Compare taste with a friend (COULD)."),
    ("P4-14", "KEEP", "2", ["SRC-12"], "Wrong song? and the Host's fixes: SRC-12 (the older text says previews; D-64 overrules it)."),
    ("P1-12", "KEEP", "2", ["SET-09", "VIS-11"], "Big text, right-to-left, screen reader: today a COULD, and the owner wants Arabic first: raise it."),
    ("P1-14", "MEASURE", "2", ["SET-03"], "Less syncing, less battery: a number in 02-nfr."),
    ("P4-06", "PROCESS", "-", [], "Replaced by the walks of the release candidate."),
    ("P5-03", "PROCESS", "-", [], "Many phones and five days without Spotify: the five-day rule."),
    ("P5-04", "MEASURE", "2", [], "Opens in under 0.7 s becomes a number in 02-nfr with its reference."),
    ("P5-09", "CLOSED", "-", [], "Refused by the owner (D-86: nothing is bought); the repository has been public since 13 Nov 2026 and is checked the free way."),
    ("P5-06", "PROCESS", "R", [], "The code is public (confirmed). No release exists yet (gh release list is empty on 10 Dec 2026): the first release, a file on GitHub, remains."),
    ("P5-08", "KEEP", "2", ["SET-11", "SET-08"], "What's new and help: SET-11."),
    ("N-09", "KEEP", "2", ["VIS-09", "VIS-10", "ONB-01"], "A first run that feels designed: VIS-09 and VIS-10 are WRONG today."),
    ("N-01", "KEEP", "4", ["SOC-24", "PLR-11"], "Share as a link: SOC-24; the Share button exists (PLR-11)."),
    ("N-02", "KEEP", "2", ["IMP-10"], "Export a playlist as a file: IMP-10."),
]
LATER = [
    ("P3-17", "LATER", "6", ["INS-06"], "Raspberry Pi and other ARM computers."),
    ("P6-08", "LATER", "6", [], "Tablet drawings (D-18: phone and PC only)."),
    ("N-03", "LATER", "6", [], "ListenBrainz and Last.fm: no card."),
    ("N-04", "KEEP", "3", ["ACC-13", "SET-06"], "Told when the server is down, full or blocked: the owner is told (ACC-13); promote when the owner section is built."),
    ("N-06", "LATER", "6", [], "Podcasts and audiobooks: no card."),
    ("P6-07", "LATER", "6", [], "Casting to other speakers: no card (the nearby speaker, GRP, is a different thing)."),
    ("P4-11", "LATER", "6", [], "Tablet version."),
    ("P6-03", "LATER", "6", ["CLT-03"], "Android TV."),
    ("P4-16", "LATER", "3", [], "Profiles for several people on one device: no card says it yet (ACC-05 is the household page); written when it is scheduled."),
    ("P6-04", "LATER", "6", ["CLT-04"], "iPhone without Apple's store."),
    ("P6-05", "LATER", "6", ["CLT-04"], "iPhone version."),
    ("P6-06", "LATER", "6", ["CLT-04"], "iPhone from GitHub."),
    ("P2-11", "CLOSED", "-", [], "Closed on the board: no old installs exist."),
    ("P4-13", "LATER", "-", [], "Shelved."),
    ("P5-05", "LATER", "-", [], "The website, the name and the legal texts: no card."),
    ("P1-13", "LATER", "1", ["PLR-18"], "One volume and the same loudness: the owner's own volume report of 21 Oct 2026 is behind it, so the card questions leaving it in Later."),
    ("N-07", "LATER", "-", [], "A better logo."),
    ("N-08", "LATER", "2", ["VIS-01"], "A fresh visual design: VIS-01 to 12 say what must be true (VIS-02, 04, 05, 08, 09 are WRONG today and are in workstream 0); a redesign is one way, decided after the review of the VIS page."),
    ("P0-15", "PROCESS", "-", [], "A plugin that will stop a future Flutter from building."),
    ("P3-36", "LATER", "2", ["IMP-06"], "Saving a playlist says how long is left: no card."),
    ("P3-37", "KEEP", "3", ["INS-14"], "Updating the server says what it did."),
    ("N-29", "LATER", "-", ["SRV-06"], "YouTube Music as a second source: no card."),
    ("N-36", "PROCESS", "-", [], "Delete a one-time repair."),
    ("N-37", "LATER", "2", ["IMP-03"], "Fix an imported playlist by reading its link again: no card."),
    ("N-41", "KEEP", "2", ["SET-09", "SRC-06"], "The app speaks Arabic first: the owner's wish; SET-09 is a COULD today: raise it."),
    ("N-50", "LATER", "-", [], "A song's year from a measured rule: no card yet; written when it is scheduled."),
    ("N-51", "LATER", "-", [], "Single-only songs filed under their single: no card."),
    ("N-52", "LATER", "-", [], "Kept uploads that are the wrong song: no card."),
    ("N-53", "CLOSED", "-", [], "The board says built (status) and still lists it in Later: take it out of Later."),
    ("P4-25", "KEEP", "4", ["JAM-09", "JAM-24"], "Join a friend's Jam without a server of your own."),
    ("P4-26", "KEEP", "4", ["JAM-08"], "Motion that shows who is listening."),
]
CODE_WORDS = {
    "KEEP": ("Keep", "stays; the requirement cards named are the definition of done"),
    "SPLIT": ("Split", "too big: becomes slices named by cards"),
    "FAULT": ("Fault", "a fault in what is built, written as a WRONG card: goes first"),
    "GAPF": ("Gap, and a fault", "a fault in what is built that no card describes yet: a card is written first"),
    "GAP": ("Gap", "no requirement yet: write a card, or drop the item"),
    "OWNER": ("Owner", "a step only the owner can take"),
    "PROCESS": ("Process", "engineering, no product card needed"),
    "MEASURE": ("Measure", "becomes a number in 02-nfr and a measurement"),
    "OBSOLETE": ("Obsolete?", "probably no longer true: verify, then close"),
    "DONE": ("Done by the baseline", "the baseline did what the item says: close it"),
    "LATER": ("Later", "stays in Later"),
    "CLOSED": ("Close", "closed on evidence found on 10 Dec 2026: take it off the board"),
}
BUILT_GROUPS = [
    (["P0-01", "P0-06", "P0-07", "P0-08", "P0-11", "P0-12", "P0-16", "P1-06", "P3-01", "P3-31"], "PROCESS", [], "Engineering process or structure: no product card. The tools of P1-06 produce the measurements of 02-nfr."),
    (["P1-23"], "FAULT", ["PLR-14", "PLR-15"], "The Lyrics card is there; lyrics from a song's own files never arrive, and the phone asks an outside service itself."),
    (["P1-08"], "FAULT", ["PLR-01", "PLR-02", "PLR-03"], "The owner reported a dead end on 9 Dec: PLR-01 is WRONG, PLR-02 and 03 are not met."),
    (["P2-22", "P2-29"], "FAULT", ["DLD-01", "DLD-02", "DLD-08"], "Built, but the owner's reports are the cards DLD-01 and DLD-02 (one notice with a reason; nothing posted about the past): both WRONG."),
    (["P3-04"], "CONFLICT", ["INS-20", "INS-21"], "It removed Firefox and the Google sign-in from the server. D-84 asks for a real browser window on the server for the age-restricted add-on: a separate, opt-in, removable component. The default install stays as P3-04 made it."),
    (["P2-08", "P2-09"], "NOT WALKED", ["PLR-10"], "Built, not walked: first in the plan by the owner's own rule (D-74)."),
    (["P3-28"], "OWNER STEP", ["ACC-14"], "Away from home with real music: waits for the owner's three songs on mobile data."),
    (["P1-01"], "KEEP", ["NFR-05", "NFR-04"], "Start in about 2 seconds; measured 349 ms to audible on an emulator (not a phone)."),
    (["P1-04"], "KEEP", ["NFR-06"], "The next songs are prepared."),
    (["P1-02"], "KEEP", ["DLD-09"], "Playing first; limits only when keeping."),
    (["P1-03", "P2-26"], "KEEP", ["SRV-06"], "YouTube is asked gently and a hiccup does not fail a song for good."),
    (["P1-05", "P2-04"], "KEEP", ["IMP-03", "IMP-02"], "Imported playlists play the same video and import in seconds."),
    (["P1-09", "N-19", "N-20"], "KEEP", ["DLD-14", "PLY-11"], "Offline: no skipping, greyed songs, a downloaded song plays at once."),
    (["P1-10", "P1-26", "N-15"], "KEEP", ["VIS-12", "VIS-03"], "Pictures: offline, a thumbnail for an imported song, artists the server has none for."),
    (["P1-11"], "KEEP", ["PLR-12"], "Playback resumes after the phone closes the app."),
    (["P1-24"], "KEEP", ["PLR-11"], "A Share button on the full player."),
    (["P1-15", "P1-16", "P1-17"], "KEEP", ["ONB-06", "SRC-04"], "The app and search say when they are offline, from one reachability state."),
    (["P1-21"], "KEEP", ["PLR-02"], "Playing a finished list again works."),
    (["P1-22"], "KEEP", ["PLR-05"], "The full player uses the whole screen."),
    (["P1-25"], "KEEP", ["PLR-10"], "The device the sound comes out of."),
    (["P1-27"], "KEEP", ["PLR-05"], "No 30-second preview anywhere (D-64)."),
    (["P2-01", "P2-02", "N-11", "N-27", "N-31", "N-35", "N-38", "N-43", "N-44", "N-45", "N-47", "N-49", "N-53", "P3-30", "P3-33"], "KEEP", ["SRV-03", "SRV-07"], "The server's data and correctness: a song is one entry, clean-ups, no re-download, merges only on a listed file. Engineering; the cards state the rules."),
    (["P2-03"], "KEEP", ["SRC-03"], "Playing is not saving; owned and catalogue songs look the same."),
    (["P2-25", "N-46"], "KEEP", ["SRC-06"], "Names in Arabic, Russian, Korean and Japanese are told apart and found."),
    (["P2-28"], "KEEP", ["LST-09"], "A waiting edit is never undone on the screen."),
    (["P3-02", "P3-05"], "KEEP", ["INS-03", "INS-02"], "One-command install; the package for Intel and AMD computers."),
    (["P3-32"], "KEEP", ["IMP-06"], "A big import does not starve a small one."),
    (["P3-34"], "KEEP", ["SRV-04"], "The music server's own door stays shut to visitors."),
    (["N-10", "N-24"], "KEEP", ["BRW-05"], "Songs by several artists; Play all and Shuffle on an artist."),
    (["N-12"], "KEEP", ["PLR-08"], "Go to artist offers every artist of the song."),
    (["N-13", "P1-07"], "KEEP", ["SRC-05", "SRC-02"], "Search marks what the server cannot find and shows one clear best result."),
    (["N-21"], "KEEP", ["SRC-03"], "The top result has the same three buttons."),
    (["N-22"], "KEEP", ["BRW-01"], "Tapping the open tab again returns to its first page."),
    (["N-25", "N-32"], "KEEP", ["PLY-03"], "Search inside a playlist and inside Liked Songs."),
    (["N-39"], "KEEP", ["DLD-08"], "A cancelled download stays cancelled."),
    (["P4-24"], "KEEP", ["SET-03"], "One Data saver switch."),
]
_built_seen = {}
for _ids, _code, _refs, _note in BUILT_GROUPS:
    for _i in _ids:
        _built_seen[_i] = _built_seen.get(_i, 0) + 1
BUILT_ROWS = {}
for _ids, _code, _refs, _note in BUILT_GROUPS:
    for _i in _ids:
        BUILT_ROWS[_i] = (_code, _refs, _note)

# ---------------------------------------------------------------- the lint: the build fails rather than printing a plan with holes
errs = []
open_ids = [i for i in order["order"] if i not in status]
later_ids = list(order["later"])
have = {r[0] for r in OPEN} | {r[0] for r in LATER}
for i in open_ids + later_ids:
    if i not in have:
        errs.append(f"board item {i} has no row")
for r in OPEN + LATER:
    if r[0] not in items:
        errs.append(f"row {r[0]} is not a board item")
    for ref in r[3]:
        if ref.endswith("-*"):
            if not any(area(k) == ref[:-2] for k in cards):
                errs.append(f"{r[0]}: no area {ref}")
        elif ref not in cards:
            errs.append(f"{r[0]}: requirement {ref} does not exist")
    if r[1] not in CODE_WORDS:
        errs.append(f"{r[0]}: unknown code {r[1]}")
for _i in status:
    if _i not in BUILT_ROWS:
        errs.append(f"built or walked item {_i} has no row")
for _i, _n in _built_seen.items():
    if _n > 1:
        errs.append(f"built item {_i} is in {_n} groups")
    if _i not in status:
        errs.append(f"{_i} is in a built group but is not built or walked on the board")
for _i, (_code, _refs, _note) in BUILT_ROWS.items():
    for _r in _refs:
        if _r not in cards:
            errs.append(f"built item {_i}: requirement {_r} does not exist")
for c in WORK.values():
    if c["ws"] not in WS:
        errs.append(f"{c['id']} is in no workstream")
if errs:
    print("roadmap_rework: " + "; ".join(errs[:20]))
    sys.exit(1)


def expand(refs):
    out = []
    for ref in refs:
        if ref.endswith("-*"):
            out += sorted(k for k in WORK if area(k) == ref[:-2])
        else:
            out.append(ref)
    return out


mapped = set()
for r in OPEN + LATER:
    mapped |= set(expand(r[3]))
unmapped = sorted(k for k in WORK if k not in mapped)
main_work = {k: c for k, c in WORK.items() if c["ws"] not in ("M", "R")}
unmapped_main = [k for k in unmapped if k in main_work]
n_numbers = sum(1 for c in WORK.values() if c["ws"] == "M")
n_upkeep = sum(1 for c in WORK.values() if c["ws"] == "R")


def rlink(k):
    c = cards[k]
    return f'<a href="{c["page"]}#REQ-{k}">{k}</a>'


def today(c):
    return f'<span class="pill s-{c["today"]}">{c["today"].upper()}</span>'


def must(c):
    return f'<span class="pill m-{c["must"]}">{c["must"].upper()}</span>'


# ---------------------------------------------------------------- the page
n_open = len(open_ids)
n_later = len(later_ids)
n_nosize = sum(1 for i in items if not items[i].get("size"))
n_bts = sum(1 for i in open_ids if items[i]["title"].startswith("Behind the scenes"))
n_work = len(WORK)
counts = {t: sum(1 for c in WORK.values() if c["today"] == t) for t in ("wrong", "missing", "partial", "unknown")}
gapf = [r for r in OPEN + LATER if r[1] in ("GAP", "GAPF")]
oblt = [r for r in OPEN + LATER if r[1] in ("OBSOLETE", "DONE", "CLOSED")]

b = []
b.append(decided([
    "<strong>This is a proposal, not a new roadmap.</strong> The owner said the current roadmap is &ldquo;not that good&rdquo; and asked that, when the documentation is done, it is reviewed and reworked (D-85). The order of the board and its page are the owner's alone, so nothing here is written to the board: <code>order.json</code> and <code>items.json</code> are untouched.",
    "<strong>It is written against the DRAFT baseline.</strong> No area is approved. Approving an area is the owner's step (D-77); the advisor does not approve areas. Until then every row below can change.",
    "<strong>The direction is from the requirement to the work, not the other way round.</strong> Every requirement whose Today is not EXISTS belongs to exactly one workstream; the build of this page fails if one does not. Every open item of the board has a row; the build fails if one does not.",
]))

b.append(h2("1. What is wrong with the board today (read off the board and the baseline)", "wrong"))
b.append(ul([
    f"<strong>It was written before the requirements.</strong> The baseline now has {len(cards)} written requirements (cards on the area pages, and rows of the speed-and-quality, release and maintenance pages): {n_work} of them still need work (WRONG {counts['wrong']}, MISSING {counts['missing']}, PARTIAL {counts['partial']}, UNKNOWN {counts['unknown']}); {len(unmapped_main)} of the {len(main_work)} that belong to workstreams 0 to 6 are named by no open board item (section 5); {n_numbers} rows of the speed-and-quality page and {n_upkeep} of the release and maintenance pages are workstreams M and R by themselves.",
    f"<strong>{n_nosize} of the {len(items)} items have no size</strong>, and {n_bts} of the {n_open} open ones are called &ldquo;Behind the scenes&rdquo;: a person reading the list cannot tell what changes for them.",
    "<strong>Items are projects, not outcomes.</strong> Jam is one item (P4-02) and the Jam page has 24 cards, three of them the owner's own words and WRONG today; the installer is one item (P3-23) and the install page has 21 cards.",
    f"<strong>Some items are no longer true.</strong> {len(oblt)} can be closed (section 4): the repository is public and its checks run, the add-on and setup designs are written, the browser drawings are drawn, N-53 is built but still in Later.",
    ("<strong>No open item is left without a requirement.</strong>" if not gapf else f"<strong>{len(gapf)} open items still have no requirement</strong> ({', '.join(r[0] for r in gapf)}).") + " On 10 Dec 2026 cards were written for the ones the owner had asked for or that older task documents held (SOC-23, 24, HST-12, 13, SRC-11, 12, DLD-15, 16, SRV-13, 14, 15, PLR-16 to 18, BRW-11, IMP-09, 10, SET-11). The faults in what is built are in workstream 0 (N-34 and its family on SRV-13, the lyrics, the dead end, the download notices), under the owner's own rule D-74.",
]))

b.append(h2("2. The proposed order", "order"))
b.append(p("Faults first (D-74), then the owner's three gates in their order (own phone, install by clicking, invite a friend and jam). Inside a workstream the cards are listed MUST first. "
           "<strong>Why Jam is not fourth any more:</strong> its three WRONG cards are in workstream 0 and go first; the rest of Jam needs a friend to join, which is Gate 3, after the installer of Gate 2."))
rows = []
for k, (code, name, gate, done) in WS.items():
    cs = [c for c in WORK.values() if c["ws"] == k]
    mu = sum(1 for c in cs if c["must"] == "must")
    its = sorted({r[0] for r in OPEN + LATER if r[2] == k})
    rows.append((f"<strong>{code}</strong>", f"<strong>{name}</strong><br>{done}", gate, f"{len(cs)} cards ({mu} MUST)", ", ".join(its) or "—"))
b.append('<div class="tablewrap">' + table(["#", "Workstream and what done means", "Gate", "Requirement cards still to do", "Board items it takes in"], rows) + "</div>")
b.append(p("Items marked <code>-</code> in the tables are not product work: the owner's steps, process, obsolete items. Measurements run beside everything (02-nfr, measurements M-1 to M-20), because a number must exist before a card can be accepted."))

b.append(h2("3. The workstreams, card by card", "cards"))
for k, (code, name, gate, done) in WS.items():
    cs = sorted((c for c in WORK.values() if c["ws"] == k), key=lambda c: ({"must": 0, "should": 1, "could": 2}.get(c["must"], 3), c["id"]))
    b.append(h3(f"Workstream {code}: {name}"))
    b.append(p(f"<em>{gate}.</em> {done}"))
    rows = [(rlink(c["id"]), c["title"], must(c), today(c), c["tag"].upper().replace("PROP", "PROPOSAL").replace("REF", "REFERENCE")) for c in cs]
    b.append('<div class="tablewrap">' + table(["Card", "What", "Weight", "Status", "Source"], rows) + "</div>")
    if k == "0":
        b.append(p("Also in this workstream and not cards: the three-button navigation report (REQ-NFR-22, on the NFR page), the walks of P2-08 and P2-09, the owner's step P3-28, and the board items marked <em>Gap, and a fault</em> in section 4."))

b.append(h2("4. Every open and Later item of the board, one by one", "items"))
b.append(p("Read by hand, one row each. The code says what is proposed; the cards say what covers it. Every row was settled by reading the cards or by looking at the facts (the repository, the checks, the code): none is left as a question for the owner except the rows marked Owner."))
b.append('<div class="tablewrap">' + table(["Code", "Meaning"], [(f"<strong>{CODE_WORDS[c][0]}</strong>", CODE_WORDS[c][1]) for c in CODE_WORDS]) + "</div>")


def item_rows(lst):
    out = []
    for i, code, ws, refs, note in lst:
        reqs = ", ".join(rlink(x) for x in expand(refs)[:14]) + (" …" if len(expand(refs)) > 14 else "") if refs else "—"
        if code in ("GAP", "GAPF") and older.get(i):
            note += " Older written requirements, to fold into a card or drop: " + ", ".join(f"<code>{x}</code>" for x in older[i]) + "."
        out.append((f'<code style="white-space:nowrap">{i}</code>', items[i]["title"].replace("Behind the scenes: ", ""), f"<strong>{CODE_WORDS[code][0]}</strong>", ws if ws != "-" else "—", reqs, note))
    return out


b.append(h3(f"Open: {n_open} items, in the board's own order"))
byid = {r[0]: r for r in OPEN}
b.append('<div class="tablewrap">' + table(["Item", "Title", "Proposed", "WS", "Cards", "Reading"], item_rows([byid[i] for i in open_ids])) + "</div>")
b.append(h3(f"Later: {n_later} items"))
byl = {r[0]: r for r in LATER}
b.append('<div class="tablewrap">' + table(["Item", "Title", "Proposed", "WS", "Cards", "Reading"], item_rows([byl[i] for i in later_ids])) + "</div>")

b.append(h3("What is already built or walked"))
_bc = {}
for _i, (_code, _refs, _note) in BUILT_ROWS.items():
    _bc[_code] = _bc.get(_code, 0) + 1
b.append(p(f"All {len(status)} items marked built or walked on the board, read one by one (10 Dec 2026): " + ", ".join(f"{n} {c.lower()}" for c, n in sorted(_bc.items(), key=lambda x: -x[1])) +
           ". <strong>Fault</strong> rows go first (workstream 0); <strong>Conflict</strong> says what changed since; <strong>Not walked</strong> are built but never walked on a release-candidate pair. A card named in a Keep row defines what the item must still do; whether it does is confirmed when its area is reviewed."))
_rows = []
for _i in status:
    _code, _refs, _note = BUILT_ROWS[_i]
    _rows.append((f'<code style="white-space:nowrap">{_i}</code>', items[_i]["title"].replace("Behind the scenes: ", ""), status[_i]["state"] if isinstance(status[_i], dict) else status[_i], f"<strong>{_code.title()}</strong>", ", ".join(rlink(x) for x in _refs) or "—", _note))
b.append('<div class="tablewrap">' + table(["Item", "Title", "Board", "Proposed", "Cards", "Reading"], _rows) + "</div>")

b.append(h2("5. Requirements that no open board item names", "unmapped"))
b.append(p(f"{len(unmapped_main)} of the {len(main_work)} requirements of workstreams 0 to 6 that still need work are named by no open item. They join the workstream shown, as new items or as slices of an existing one. This list is the main reason the board needs reworking. (The {n_numbers} rows of 02-nfr and the {n_upkeep} of release and maintenance are workstreams M and R: a measurement or an upkeep job, not a board item each.)"))
rows = [(rlink(k), cards[k]["title"], must(cards[k]), today(cards[k]), WS[cards[k]["ws"]][0]) for k in unmapped_main]
b.append('<div class="tablewrap">' + table(["Card", "What", "Weight", "Status", "WS"], rows) + "</div>")

b.append(h2("6. What this changes for the owner, and what is theirs to do", "owner"))
b.append('<div class="callout warn"><p><strong>Your part, in four small steps (nothing here needs you to code):</strong></p><ol>'
         "<li>Open this page and read section 2, the table of workstreams (0 to 6, and M and R which run beside them). Say in the chat <strong>&ldquo;yes&rdquo;</strong>, or name the workstream you want moved or removed.</li>"
         "<li>Read section 4 only for the rows marked <em>Owner</em> (the three gates and the release key): they are steps only you can take. Every other row was settled by the advisor by reading the cards or checking the facts; overrule any row by saying so.</li>"
         "<li>Approve areas one at a time when you are ready: open the area page from the left menu, read the yellow box at the top, and say in the chat &ldquo;approve&rdquo; and the area's name, or &ldquo;not yet&rdquo;. Nothing is coded until an area is approved (D-77).</li>"
         "<li>Only after that does the advisor change the board (your <code>order.json</code>) and open a pull request for you to look at. It will not be changed before.</li></ol></div>")
b.append(p("<strong>What the advisor did not do:</strong> change the board, mark any area approved, or start any code. <strong>What this proposal cannot know:</strong> how long each slice takes (no measurements exist for building), and the owner's priorities beyond the three gates they already gave."))

page("roadmap-rework.html", "roadmap rework", "Roadmap rework (proposal)", "Roadmap rework: a proposal, written from the requirements",
     "Every requirement that still needs work is placed in one workstream, in the order of the owner's three gates, and every open item of the board is read once.",
     "<strong>PROPOSAL · against the DRAFT baseline of 10 Dec 2026 · nothing here is approved and the board is not changed.</strong> The advisor wrote it on the owner's order (D-85); the owner decides.",
     "".join(b))
print("roadmap-rework written:", n_open, "open,", n_later, "later,", n_work, "to do,", len(unmapped_main), "of", len(main_work), "unmapped in ws 0-6")
