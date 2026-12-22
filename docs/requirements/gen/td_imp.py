"""td-imp.html: the technical design of bringing music in and out (REQ-IMP): the first-run offer, the stalled import sentence, playlists that
follow their original, and exporting a playlist. python td_imp.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
IW = A + "features/import/import_watch.dart"

faults = []
faults.append('<div class="td-fault" id="f-stall">' + h3("F1 · A stalled import is known but never said, and forgotten at each start (" + rq("REQ-IMP-07") + ", PARTIAL)") + p(
    "The phone marks an import stalled after 30 minutes without change (" + cite(IW, 21, "kImportPatience = Duration(minutes: 30)") + ", " + cite(IW, 175, "stalled.add(i.id);") + ") and uses it only to drop the import from the download card; no sentence says it (no such words in the app). "
    "The time of the last change is the phone’s own memory (" + cite(IW, 166, "_changedAt[i.id] = now;") + "), so a restart starts the 30 minutes again. <b>Design:</b> count from the server’s <code>updated_at</code> (" + cite(S + "migrations/0003_imports.sql", 14, "updated_at INTEGER NOT NULL") + ") and say the sentence (2.3).") + "</div>")

faults.append('<div class="td-fault" id="f-match">' + h3("F2 · An imported song the Host already has is counted “not found”, shows no state, and fails when tapped (" + rq("REQ-IMP-03") + ", WRONG; walk F-23)") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 127, "F-23") + "): a CSV of four songs, three of them in the rig’s library with the same title, artist and album, imported; Your imports said “4 songs, 0 saved on your server, 4 not found”, and a tap on one of them spun and failed with a 502 although the same song plays from the library. "
    "<b>The causes, read in the code (not yet measured on a running server).</b> "
    "<b>1. The import describes each song and asks the song list for it by name and length.</b> " + cite(S + "imports/service.py", 218, "refs.resolve(conn, song, **fact)") + " finds the song’s record by its ids, then by artist and title with a length within three seconds (" + cite(S + "refs.py", 281, "SELECT * FROM song_ref WHERE norm_key = ? ORDER BY created_at") + ", " + cite(S + "keeper/placement.py", 39, "DURATION_TOLERANCE_MS = 3000") + "); a description that does not agree on the name key or the length makes a second, empty record of the same song. "
    "<b>2. A song counts as found only if its record already has a copy.</b> " + cite(S + "imports/service.py", 279, "def _first_state(ref") + " says “matched” only for a record with a video or a file on the music server; the card’s “saved” number counts only files (" + cite(S + "imports/service.py", 51, "SELECT COUNT(*) FROM import_entry e WHERE e.import = ? AND EXISTS") + "). A record made empty by (1) has neither, so it waits for a look-up. "
    "<b>3. With no look-up service on, waiting turns into “not found” at once</b> (" + cite(S + "imports/service.py", 190, "if self._finder is None:") + ", " + cite(S + "imports/service.py", 191, "SET state = 'not_found'") + "), and the song can then only be played from YouTube, which a server without it refuses (" + cite(S + "routes/media.py", 106, "This server cannot fetch songs from YouTube.") + "): the 502 of the tap. "
    "<b>Which of (1) is the true break</b> (the name key, or the length the file reader gives a CSV song) is the first thing test TC-IMP-11 measures; steps 2 and 3 are certain. "
    "<b>Design:</b> fix it at the source (2.6): matching against the library is its own step, before any look-up, for every source.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-IMP-01", cite(A + "app/share_intake.dart", 22, "class ShareIntake"), links(("c-first", "2.2"), ("m-first", "6.1"))),
    ("REQ-IMP-07", cite(IW, 21, "kImportPatience"), links(("f-stall", "F1"), ("c-stall", "2.3"), ("t-imp", "10"))),
    ("REQ-IMP-09", cite(S + "imports/readers.py", 48, "SPOTIFY_EMBED_LIMIT = 100"), links(("c-follow", "2.4"), ("d-imp", "3"), ("q-follow", "5.1"))),
    ("REQ-IMP-10", cite(A + "features/common/playlist_actions.dart", 1, ""), links(("c-export", "2.5"))),
    ("REQ-IMP-02", cite(S + "migrations/0003_imports.sql", 6, "source     TEXT NOT NULL CHECK"), links(("c-first", "2.2"))),
    ("REQ-IMP-03", cite(S + "imports/service.py", 279, "def _first_state(ref"), links(("f-match", "F2"), ("c-match", "2.6"), ("t-imp", "10"))),
]))

s2 = [fig("dg-imp-components", "Diagram IM-1 · Bringing music in and out", comp("tdi1", "Imports", [
    ("The phone", 10, 330, [("first", "Bring your music (proposed)", "after the first sign-in, once", "b b-dash"), ("watch", "import_watch.dart", "stalled after 30 min", "b b-warn"),
                            ("page", "Import page", "counts; the stall sentence", "b b-warn"), ("export", "Export (proposed)", "M3U, CSV, JSON", "b b-dash")]),
    ("The Encore server", 380, 330, [("imports", "imports/service.py", "the pipeline", "b b-acc"), ("readers", "imports/readers.py", "Spotify: 100 songs", "b b-acc"),
                                     ("follow", "FollowOriginal (proposed)", "nightly re-read", "b b-dash")]),
    ("Outside", 740, 190, [("sp", "Spotify / YouTube Music", "public pages", "b")]),
], [("first", "imports"), ("watch", "imports"), ("follow", "readers", {"dashed": True}), ("readers", "sp")], foot="dashed: proposed"),
    "Imports run on the server and read public pages; the phone watches them. Following the original re-reads the same page at night.")]
s2.append(anchor("c-first", "2.2 Bring your music, once (" + rq("REQ-IMP-01") + ")"))
s2.append(p("After the first sign-in of a profile, " + prop("BringYourMusicScreen") + " (S-06) offers Spotify and YouTube Music, each with: share from the other app (the share intake exists: " + cite(A + "app/share_intake.dart", 22, "class ShareIntake") + "), paste a link, and for Spotify the data file (the <code>file</code> source exists: " +
            cite(S + "migrations/0003_imports.sql", 6, "'file'") + "), and Skip. A profile flag " + prop("bringMusicOffered") + " is set when the screen is left either way; it never comes back unprompted (the Import page stays in Settings)."))
s2.append(anchor("c-stall", "2.3 An import that stopped changing (" + rq("REQ-IMP-07") + ")"))
s2.append(p("The import answer carries <code>updatedAt</code>; the watch counts 30 minutes from it, not from its own memory, so the state is the same after a restart and on every phone. Under the counts: “No change for 30 minutes. Your server may still be working.”, once, no notification; Stop stays beside it."))
s2.append(anchor("c-follow", "2.4 Follow the original (" + rq("REQ-IMP-09") + ")"))
s2.append(ul([
    "Each imported playlist has " + prop("import.follow") + " (on by default when the source is a public playlist); " + prop("FollowOriginal") + " re-reads followed sources once a night between 02:00 and 05:00 in the Host’s time zone (the setting exists for the admin Home), one source at a time at the import pace (" + rq("REQ-IMP-06") + ").",
    "New songs at the source are added at the end; songs removed at the source are removed <b>unless the person changed the playlist here since the last read</b> (the playlist’s change log says so), in which case a notice asks “3 songs left the original. Remove them here too?”.",
    "A quiet line on the playlist: “3 new songs from the original”. The page says plainly that Spotify shows at most 100 songs of a playlist to a reader without an account (" + cite(S + "imports/readers.py", 48, "SPOTIFY_EMBED_LIMIT = 100") + ").",
]))
s2.append(anchor("c-export", "2.5 Export a playlist (" + rq("REQ-IMP-10") + ")"))
s2.append(p("The playlist’s menu (" + cite(A + "features/common/playlist_actions.dart", 1, "") + ") gains Export: the phone writes the file itself from its database, M3U (<code>#EXTINF</code> with length, artist and title, then the server’s song address without a signature), CSV (title, artist, album, length, ISRC) or JSON (the same plus <code>kind</code>), and hands it to the share sheet. No server work; the account’s own export is P3-09."))

s2.append(anchor("c-match", "2.6 Match imported songs to what the server has, and show each song’s state (" + rq("REQ-IMP-03") + ")"))
s2.append(ul([
    "<b>One matching step, before any look-up.</b> When an import’s songs are described, each is looked up in the Host’s own library by the song list’s own rule (ids, then artist, title and length, " + cite(S + "refs.py", 281, "norm_key = ?") + "); a song with a copy on the music server is “matched” and “saved” at once. The rule is the one rule of " + cite(S + "refs.py", 292, "def find(") + ", not a second copy in the importer (a second rule would drift from the first).",
    "<b>Not found is said only after a look-up was tried.</b> A song not in the library and with no look-up service on stays “waiting for a source” with its own words, not “not found”, because nothing was searched (" + cite(S + "imports/service.py", 191, "SET state = 'not_found'") + " is replaced by a state of its own, " + prop("no_source") + ", which the counts show as “not found here yet”).",
    "<b>Each row of the imported playlist shows its state</b> (saved, looking, not found), from the same entry state the counts use (" + cite(S + "imports/service.py", 321, "def entries(") + "; the phone’s card reads the counts at " + cite(A + "features/import/encore_import_screen.dart", 353, "not found") + "); a song not found is grey with its words and a tap says why without trying the next songs (the same rule as " + rq("REQ-SRC-05") + ").",
    "<b>Compatibility:</b> the entry states stay the three that exist plus one; an older phone shows the new one as “not found”.",
]))

s3 = [anchor("d-imp", "3.1 Data"), tbl(["Store", "What", "Change"], [
    ("encore.db", "<code>import</code> (" + cite(S + "migrations/0003_imports.sql", 3, "CREATE TABLE import (") + ")", "+ " + prop("follow INT NOT NULL DEFAULT 0") + ", " + prop("last_read_at INT") + ", " + prop("source_hash TEXT")),
    ("phone", prop("bringMusicOffered"), "a profile setting"),
]), p("Rollback: the image back with the backup; an older server ignores nothing new. Nothing about a phone’s address is stored (P3-34).")]

s4 = [anchor("i-imp", "4.1 Routes"), tbl(["Route", "What", "Errors"], [
    ("<code>GET imports</code> (existing)", "+ <code>updatedAt</code>, <code>follow</code>", "—"),
    (prop("PATCH imports/{id}"), "<code>{follow}</code>", "404 · 400: “Only a public playlist can be followed.”"),
]), h3("4.2 Outside calls"), p("The public page of the followed playlist, once a night, from the server.")]

q_follow = seq2("tdi2", "A followed playlist changes at its source", ["FollowOriginal", "Source page", "Encore server", "Person"], [
    ("m", 0, 1, "read (night window)"),
    ("m", 1, 0, "songs", True),
    ("m", 0, 2, "diff with the last read"),
    ("alt", "the person did not change it here"),
    ("self", 2, "add new, remove gone"),
    ("else", "the person changed it here"),
    ("m", 2, 3, "notice: remove 3 songs here too?", True),
    ("end",),
])
s5 = [anchor("q-follow", "5.1 Following"), fig("dg-imp-follow", "Diagram IM-2 · A followed playlist changes at its source", q_follow, "The server applies the source’s changes unless the person edited the playlist; then it asks.")]

m_first = sm("tdi3", "Bring your music", 940, 170, {
    "signin": (40, 60, 170, 50, "first sign-in", "", "b"),
    "offer": (380, 60, 190, 50, "the offer", "Spotify · YouTube Music", "b b-info"),
    "done": (720, 60, 170, 50, "never again", "flag set", "b b-acc"),
}, [
    ("signin", "r", "offer", "l", "flag not set", {"at": (295, 54)}),
    ("offer", "r", "done", "l", "an import started, or Skip", {"at": (645, 54)}),
])
s6 = [anchor("m-first", "6.1 The offer"), fig("dg-imp-sm-first", "Diagram IM-3 · Bring your music", m_first, "Shown once per profile, after the first sign-in.")]

s7 = [tbl(["Question", "Answer"], [
    ("What leaves the server", "Only the public page’s address, read like any visitor."),
    ("Export", "Written on the phone; the song addresses carry no signature or login."),
    ("Privacy (P3-34)", "No phone, visitor or public address is stored; imports keep the source address, which is a public page."),
])]
s8 = [tbl(["Operation", "Budget", "Measured"], [("Export 1,000 songs", "J · under 2 s", "—"), ("The nightly re-read", "background, at the import pace", "—")])]
s9 = [ul(["A browser offers paste a link and the data file (no share intake); export downloads the file."])]
s10 = [anchor("t-imp", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-IMP-01", rq("REQ-IMP-01"), "shown once", prop("app/test/features/bring_your_music_test.dart")),
    ("TC-IMP-07", rq("REQ-IMP-07"), "sentence from updatedAt across a restart; no notification", cite("app/test/features/import_watch_test.dart")),
    ("TC-IMP-09", rq("REQ-IMP-09"), "add, remove, ask when edited here", prop(T + "test_follow_original.py")),
    ("TC-IMP-03", rq("REQ-IMP-03"), "a CSV of songs the library has: all matched and saved, tapped one plays; a song in no library shows its state and its words", prop(T + "test_import_matches_library.py")),
    ("TC-IMP-11", rq("REQ-IMP-03"), "the measurement of F2: the same four songs through the file reader, the name key and the length of each, before and after", prop(T + "test_import_matches_library.py")),
    ("TC-IMP-10", rq("REQ-IMP-10"), "20 lines for 20 songs", prop("app/test/features/playlist_export_test.dart")),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The stall sentence; export", "the previous build"), ("2", "Bring your music", "the previous build"), ("3", "Follow the original (server, then the switch)", "the image back")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "A source page changes its shape and the nightly read fails quietly.", "A failed read leaves the playlist as it is and says “Could not read the original last night.”")])]

decided = ["<b>The stall counts from the server’s time</b>, so every phone and every restart agree.",
           "<b>Following removes source removals only when the person did not edit here</b>; otherwise it asks.",
           "<b>Export is written by the phone</b> from its own copy."]
plain = ("<p>This page is about bringing music in and out. A new person is offered, once, to bring their playlists from Spotify or YouTube Music. "
         "An import that stops moving now says so in one sentence. An imported playlist can follow its original every night, and any playlist can be exported to a file.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-IMP-01": ["c-first", "m-first"], "REQ-IMP-07": ["f-stall", "c-stall", "t-imp"], "REQ-IMP-09": ["c-follow", "d-imp", "q-follow"], "REQ-IMP-10": ["c-export"], "REQ-IMP-03": ["f-match", "c-match", "t-imp"], "REQ-IMP-02": ["c-first"]}
rc = write_td_page(area="IMP", fname="td-imp.html", title="bringing music in and out", lead="The first-run offer, the stalled import said once, playlists that follow their original, and export.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=[], touched_exists=["REQ-IMP-02"])
sys.exit(rc)
