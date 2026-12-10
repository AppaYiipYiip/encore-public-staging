"""td-lst.html: the technical design of long lists and the playlist page (REQ-LST and REQ-PLY, one page: both live on req-playlist.html).
python td_lst.py (from gen/); exit 1 on a lint hole."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
DS = A + "features/detail/detail_screens.dart"
D34 = "docs/34-conflicts-and-offline-edits.md"

faults = []
faults.append('<div class="td-fault" id="f-scroll">' + h3("F1 · Scrolling a playlist is slow again (" + rq("REQ-LST-01") + ", " + rq("REQ-LST-02") + ", " + rq("REQ-LST-07") + "; cause not proven)") + p(
    "One list engine draws every song list (" + cite(DS, 124, "class _TrackList extends ConsumerWidget") + "), lazily (" + cite(DS, 173, "SliverList.builder(") + "), so length alone should not cost. "
    "What each event costs was read, not measured: the list watches the whole playback snapshot, the whole set of downloaded ids and the playability function (" + cite(DS, 153, "ref.watch(playbackSnapshotProvider)", end=155) +
    "), so a song change, a pause, a finished download or a sync rebuilds every visible row; each row then watches two providers of its own (" + cite(DS, 231, "songMarksCheckProvider(stretch)", end=232) +
    ") and its swipe handler watches the playback facade, the session and the same mark again (" + cite(A + "features/common/track_swipe.dart", 57, "ref.watch(playbackFacadeProvider)", end=60) +
    "). The page also rebuilds the list of all songs and sums every duration on each build (" + cite(DS, 395, "ref.watch(playlistEntriesProvider(playlistId))", end=397) + ", " + cite(DS, 417, "tracks.fold<int>") +
    "). Nothing was recorded before the earlier fix, so a return of the slowness cannot be shown either (" + rq("REQ-LST-07") + "). <b>Design:</b> measure first with a stored baseline (2.2), then narrow every watch to the row that needs it (2.3).") + "</div>")
faults.append('<div class="td-fault" id="f-skeleton">' + h3("F2 · A spinner on an empty page while songs load (" + rq("REQ-PLY-08") + ", WRONG)") + p(
    "While the songs are not on the phone the page shows one centred spinner under the header (" + cite(DS, 500, "Center(child: CircularProgressIndicator())") + "). <b>Design:</b> placeholder rows of the real row height, dimmed Play and Shuffle, the count from the playlist row (2.4).") + "</div>")
faults.append('<div class="td-fault" id="f-queue">' + h3("F3 · Playing a list longer than 2,000 songs is never saved on the server (found while reading for " + rq("REQ-LST-06") + ")") + p(
    "The phone sends the whole queue (" + cite(A + "app/playback_sync.dart", 1350, "queue: [for (final item in queue.items) item.id]") + "); the server refuses more than 2,000 (" +
    cite(S + "playback.py", 83, "The queue is a list of up to {MAX_QUEUE} song refs.") + "), and the phone counts a validation refusal as final (" + cite(A + "app/playback_sync.dart", 819, "why.code == 'validation'") +
    "). Read, not run: Liked Songs of 10,000 or a 5,000-song playlist would never be resumed on another device (" + rq("REQ-NFR-08") + "). <b>Design:</b> the phone sends a window of the queue with its offset and the list it came from (2.5).") + "</div>")

faults.append('<div class="td-fault" id="f-cannot">' + h3("F4 · A song whose file is gone is retried for 8 s, then skipped with no word (" + rq("REQ-PLY-04") + ", WRONG)") + p(
    "The walker moved a song’s file away (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 31, "F-05") + "): the phone asked the stream 12 times in about 8 s, each answered 502, then played the next song with no word, and the row stayed as it was. The server cannot tell a missing file from any other refusal: the music server’s answer is folded into one “no song” (" +
    cite(S + "navidrome.py", 99, "the music server had no song %s to stream") + "), and the engine retries every server failure on its delays (" + cite(A + "playback/playback_engine.dart", 89, "this.serverRetryDelays = const [") +
    "). The row already knows two of the four looks (" + cite(A + "features/common/playability.dart", 62, "const String kNotAvailableWords = 'Not available on your server';") + "); the red “failed just now” look is not built. <b>Fix at the source:</b> the server checks the song’s file when the music server refuses and answers " + prop("410 file_missing") +
    " “The file of this song is missing on your server.”, marking the file missing so every phone learns it at its next sync; the engine never retries a 410, turns the row red with that sentence, and says the skip in one line (“Skipped Rain on Tin: its file is missing.”).") + "</div>")

PLY_OPEN = [r for r in area_reqs("PLY") if today_of(r) != "EXISTS"]

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. One page for both areas of " + rq("REQ-LST-01", "the playlist page") + ": LST (how every long list behaves) and PLY (the playlist page itself). The EXISTS rows touched follow.")]
s1.append(covered_table([
    ("REQ-LST-01", cite(DS, 173, "SliverList.builder("), links(("f-scroll", "F1"), ("c-measure", "2.2"), ("c-rows", "2.3"), ("t-lst", "10"))),
    ("REQ-LST-02", cite(DS, 154, "ref.watch(playbackSnapshotProvider)"), links(("f-scroll", "F1"), ("c-rows", "2.3"), ("q-event", "5.1"))),
    ("REQ-LST-04", cite(A + "features/common/cover_art.dart", 154, "memCacheWidth: CoverArtResolver.bucket(px)"), links(("c-covers", "2.6"), ("t-lst", "10"))),
    ("REQ-LST-06", cite(DS, 396, "playlistEntriesProvider"), links(("f-queue", "F3"), ("c-long", "2.5"), ("d-lst", "3"))),
    ("REQ-LST-07", cite(A + "core/perf.dart", 18, "class PerfMonitor"), links(("c-measure", "2.2"), ("m-ratchet", "6.2"), ("o-lst", "11"))),
    ("REQ-PLY-08", cite(DS, 500, "CircularProgressIndicator()"), links(("f-skeleton", "F2"), ("c-skeleton", "2.4"), ("m-page", "6.1"))),
    ("REQ-PLY-12", "nothing (the Library’s own sort: " + cite(A + "features/library/library_screen.dart", 34, "enum LibrarySort") + ")", links(("c-sort", "2.7"), ("d-lst", "3"))),
    ("REQ-PLY-13", cite(S + "library.py", 256, "def reorder(") + " and " + cite(A + "data/encore/encore_api.dart", 603, "reorder(String playlistId") + ", never called", links(("c-drag", "2.8"), ("q-drag", "5.2"), ("i-lst", "4"))),
    ("REQ-PLY-14", cite(S + "migrations/0001_initial.sql", 85, "cover") + " (a text column, no upload)", links(("c-pic", "2.9"), ("i-lst", "4"))),
    ("REQ-PLY-15", "nothing (playlists are their owner’s only)", links(("c-vis", "2.10"), ("d-lst", "3"), ("i-lst", "4"))),
    ("REQ-LST-03", cite(A + "features/instant/song_marks.dart", 72, "kSongMarksPerAsk = 100"), links(("c-rows", "2.3"))),
    ("REQ-LST-05", cite(DS, 431, "PageStorageKey"), links(("c-long", "2.5"))),
    ("REQ-PLY-05", cite(DS, 195, "playLibraryTracks(ref, tracks,"), links(("c-long", "2.5"))),
    ("REQ-PLY-04", cite(A + "features/common/playability.dart", 62, "kNotAvailableWords"), links(("f-cannot", "F4"), ("c-cannot", "2.9"))),
    ("REQ-PLY-09", cite(DS, 466, "if (tracks.isEmpty && playlist.songCount == 0)"), links(("c-empty", "2.10"))),
]))

s2 = [fig("dg-lst-components", "Diagram L-1 · What a playlist page is made of", comp("tdl1", "What a playlist page is made of", [
    ("The page (Flutter)", 10, 300, [("page", "PlaylistScreen", "header, action row, list", "b b-warn"), ("list", "_TrackList", "the one list engine", "b b-warn"),
                                     ("row", "_MarkedRow + TrackSwipe + TrackTile", "per-row watches (S1)", "b b-warn"), ("perf", "PerfMonitor", "frame timings, spans", "b b-acc"),
                                     ("bench", "scroll benchmark (proposed)", "stored figures, ratchet", "b b-dash")]),
    ("Phone data", 330, 280, [("entries", "playlistEntriesProvider", "all entries in memory", "b b-warn"), ("window", "entry window (proposed)", "keyset pages from drift", "b b-dash"),
                              ("marks", "songMarks / libraryMark", "one ask per 100 rows", "b b-acc"), ("outbox", "Outbox", "playlist edits (Subsonic today)", "b")]),
    ("The server", 630, 300, [("pl", "routes/playlists.py", "CRUD, entries, order", "b b-acc"), ("lib", "library.reorder", "fractional positions", "b b-acc"),
                              ("plvis", "visibility, picture (proposed)", "with SRV and SOC", "b b-dash"), ("pb", "playback.py", "queue ≤ 2,000 refs", "b b-warn")]),
], [("page", "entries"), ("page", "window", {"dashed": True}), ("row", "marks"), ("bench", "perf", {"dashed": True}), ("outbox", "pl"), ("pl", "lib"), ("outbox", "plvis", {"dashed": True})],
    foot="dashed: proposed · orange: suspects and faults"),
    "The page draws one list; every row watches several things; the page holds all entries in memory. The proposals: a stored benchmark, a window of entries from the phone’s database, and the playlist’s picture and visibility on the server.")]
s2.append(anchor("c-measure", "2.2 Measure first, and keep the figures (" + rq("REQ-LST-07") + ")"))
s2.append(ul([
    "<b>A benchmark</b>, " + prop("app/integration_test/scroll_benchmark_test.dart") + ", run in profile mode on the two emulators of the test matrix and on a phone: it opens a generated playlist of 100, 1,000, 5,000 and 10,000 songs (the rig makes them: " + cite("docs/requirements/gen/rig/make_scroll_library.py") + "), flings it for 10 s, and fires, one at a time, a skip, a pause, a like, a finished download and a sync.",
    "<b>The figures</b> come from the frame timings the app already collects (" + cite(A + "core/perf.dart", 75, "void _onTimings(List<ui.FrameTiming> timings)") + "): p50, p90 and the worst build and raster time per list length and per event; written as one JSON per run under " + prop("docs/evidence/perf/") + " with the build, the device and the data.",
    "<b>The ratchet</b>, " + prop("tools/perf_ratchet.py") + ": a build more than 10 % worse than the best stored figure on any value, or outside " + rq("REQ-NFR-01") + ", fails, and the candidate is not handed to anybody.",
    "<b>The bisect the card asks for</b> uses the same benchmark on builds from before and after the two commits it names; the three figure sets are the first stored baseline.",
]))
s2.append(anchor("c-rows", "2.3 Every row watches only what it shows (" + rq("REQ-LST-01") + ", " + rq("REQ-LST-02") + ")"))
s2.append(ul([
    "The list stops watching the snapshot, the downloaded set and the playability (" + cite(DS, 153, "ref.watch(playbackSnapshotProvider)", end=155) + "). Each row asks narrow, keyed questions: " + prop("isCurrentTrackProvider(id)") + " (a <code>select</code> on the track id and playing flag), " + prop("isDownloadedProvider(id)") + " and " + prop("playableProvider(id)") + ": a song change rebuilds two rows, not forty.",
    "The swipe handler takes the mark its row already has instead of watching it again (" + cite(A + "features/common/track_swipe.dart", 60, "libraryMarkProvider(track.markKey)") + "), and reads the facade and the session only when a swipe happens (<code>ref.read</code> at the gesture).",
    "The page’s song list and total time come from a provider that recomputes when the entries change, not on every build (" + cite(DS, 417, "tracks.fold<int>") + ").",
    "The asking of the server stays as built: one question per 100 built rows (" + cite(A + "features/instant/song_marks.dart", 72, "kSongMarksPerAsk = 100") + ", " + rq("REQ-LST-03") + ").",
]))
s2.append(anchor("c-skeleton", "2.4 Loading: the frame and placeholder rows (" + rq("REQ-PLY-08") + ")"))
s2.append(p("While the entries are not on the phone, the list area draws " + prop("TrackTileSkeleton") + " rows of the exact row height (as many as fill the screen), Play and Shuffle dimmed and disabled, and the count from the playlist row the phone already has. The spinner of " +
            cite(DS, 500, "CircularProgressIndicator()") + " goes. When the first page of entries arrives the placeholders are replaced in place: nothing moves."))
s2.append(anchor("c-long", "2.5 Ten thousand songs, and a queue the server can keep (" + rq("REQ-LST-06") + ")"))
s2.append(ul([
    "<b>A window of entries:</b> " + prop("playlistEntryWindowProvider(playlistId, from, count)") + " reads 200 entries at a time from the phone’s database by position (a keyset query on the existing order), and the list asks for the window the viewport needs; the header’s count and total time are one aggregate query (" + prop("playlistTotalsProvider") + ").",
    "<b>A tap still plays the whole list</b> (" + rq("REQ-PLY-05") + "): the engine receives the list by reference (the playlist and the place), and reads further windows as the queue advances, instead of a copy of every song.",
    "<b>The server’s queue:</b> the phone sends at most 2,000 ids, a window around the current song, with " + prop("queueOffset") + " (the window’s first place in the whole list) and the context it already sends (the playlist). Another device rebuilds the whole list from its own copy of the playlist and the offset; a device without it plays the window. The server keeps its cap (" + cite(S + "playback.py", 20, "MAX_QUEUE = 2000") + ").",
    "<b>The place is kept</b> as built (" + cite(DS, 431, "PageStorageKey") + ", " + rq("REQ-LST-05") + ").",
]))
s2.append(anchor("c-covers", "2.6 Rows first, pictures after (" + rq("REQ-LST-04") + ")"))
s2.append(p("Covers are already decoded at the tile’s size (" + cite(A + "features/common/cover_art.dart", 154, "memCacheWidth: CoverArtResolver.bucket(px)") + "). The row draws its text and a placeholder tile of fixed size in its first frame; the cover fades in over it. During a fast fling, " +
            "Flutter’s own <code>Scrollable.recommendDeferredLoadingForContext</code> defers starting new decodes until the fling slows. Whether decodes burst today is what the benchmark’s empty-cache run measures."))
s2.append(anchor("c-sort", "2.7 Sort (" + rq("REQ-PLY-12") + ", waits for the owner’s question 2 and its drawing)"))
s2.append(p("Shape only: Custom order, Title, Artist, Album, Date added; the same option again reverses (not Custom order). The choice is kept per playlist on this phone in " + prop("playlist_view") + " (drift: serverId, playlistId, sort, descending). Sorting is a query on the phone (the entries already carry title, artist, album and the time added); Find in playlist and a tap work on the sorted order. Dragging (2.8) only in Custom order."))
s2.append(anchor("c-drag", "2.8 Re-order by dragging (" + rq("REQ-PLY-13") + ")"))
s2.append(ul([
    "<b>The server is ready:</b> " + cite(S + "routes/playlists.py", 117, "def reorder_playlist(") + " puts the listed entries in the places they hold now, so a song another device added meanwhile stays where it is (" + cite(S + "library.py", 257, "Puts the listed entries in this order") + "); positions are fractional for this purpose (" + cite(S + "migrations/0001_initial.sql", 93, "Positions are fractional") + "). The phone’s call exists and is unused (" + cite(A + "data/encore/encore_api.dart", 603, "reorder(String playlistId") + ").",
    "<b>The phone:</b> a drag handle in Custom order on an editable playlist (the queue’s drag is the precedent: " + cite(A + "features/player/queue_sheet.dart", 104, "ReorderableListView.builder(") + "); the move is applied to the phone’s copy at once and queued as " + prop("OutboxKind.playlistReorder") + " carrying the entry ids in their new order, sent with " + cite(A + "data/encore/encore_api.dart", 603, "reorder(") + ". Today’s playlist edits go through the music server’s protocol (" + cite(A + "data/sync/outbox.dart", 38, "playlistUpdate = 'playlist.update'") + "); the move uses the Encore route because only it knows entry ids.",
    "<b>Two devices:</b> the server’s rule above is the conflict rule; " + doc(D34, "") + " gains its row (both moves are kept, in the order the server received them).",
]))
s2.append(anchor("c-pic", "2.9 A playlist’s picture (" + rq("REQ-PLY-14") + ")"))
s2.append(p("The same picture path as a profile’s (" + rq("REQ-SRV-11") + "): " + prop("PUT playlists/{pl}/picture") + " takes an image, the server’s ffmpeg makes a WebP of at most 512 px on the long side (the card’s number), stores it, and sets the existing <code>cover</code> column (" +
            cite(S + "migrations/0001_initial.sql", 85, "cover") + ") to the picture’s versioned id; <code>DELETE</code> clears it and the mosaic returns. The phone shrinks an 8 MB photo before sending (to at most 1,600 px) and needs a picker: the free, BSD-licensed <code>image_picker</code> package (gallery and camera), a new dependency the card already implies; nothing bought."))
s2.append(anchor("c-vis", "2.10 Who may see a playlist (" + rq("REQ-PLY-15") + ")"))
s2.append(p("A column " + prop("playlist.visibility") + " (<code>me</code> | <code>friends</code> | <code>server</code>, default <code>me</code>), changed by " + prop("PATCH playlists/{pl} {visibility}") + " (the route exists: " + cite(S + "routes/playlists.py", 1, "") + "); every read of another person’s playlist asks the one visibility function of the SRV page (" + rq("REQ-SRV-05") + "). The page shows the choice in words under the header."))

s2.append(anchor("c-cannot", "2.9 A song that cannot play, said on its row (" + rq("REQ-PLY-04") + ")"))
s2.append(tbl(["Situation", "Look", "Words in place of the artist", "Who knows it"], [
    ("offline, not downloaded", "grey", "Not downloaded", "the phone (built)"),
    ("the server cannot get it", "grey", "Not available on your server", "the server, at sync (built)"),
    ("the file is missing (410)", "red", "The file is missing on your server", "the stream answer, then the sync (F4)"),
    ("failed just now, may pass", "red", "the failure’s own sentence", "the engine, until the next success"),
]))
s2.append(anchor("c-empty", "2.10 An empty playlist shows its action on the first screen (" + rq("REQ-PLY-09") + ")"))
s2.append(p("The walker saw Find songs below the first screen on a 392 × 807 dp phone (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 65, "F-12") + "; the empty state is at " + cite(DS, 466, "if (tracks.isEmpty && playlist.songCount == 0)") + "). The empty state is drawn with the header collapsed to its small height and the button above the sentence: “Find songs” first, then one line “Or use ⋮ on a song and choose Add to playlist.” The VIS page’s checker holds the rule that an empty state’s action is inside the first screen."))

s3 = [anchor("d-lst", "3.1 Tables"), tbl(["Store", "Table", "Columns", "Change"], [
    ("encore.db", "<code>playlist</code> (" + cite(S + "migrations/0001_initial.sql", 81, "CREATE TABLE playlist") + ")", "id; owner; name; cover TEXT; collaborative; created_at; updated_at; deleted_at", "+ " + prop("visibility TEXT NOT NULL DEFAULT 'me'") + " (M1); cover holds a picture id"),
    ("encore.db", "<code>playlist_entry</code> (" + cite(S + "migrations/0001_initial.sql", 94, "CREATE TABLE playlist_entry") + ")", "id; playlist; position REAL (fractional); ref; added_by; at; deleted_at; index (playlist, position)", "none"),
    ("encore.db", prop("playlist_picture"), "playlist TEXT PK → playlist CASCADE; file; version; bytes; at", "NEW (M2)"),
    ("encore.db", "<code>playback_state</code>", "queue ≤ 2,000", "+ " + prop("queue_offset INTEGER NOT NULL DEFAULT 0") + " (M3)"),
    ("phone", prop("playlist_view"), "(serverId, playlistId) PK; sort TEXT; descending INT", "NEW, drift v12+ (M4)"),
    ("phone", "entries (the existing table)", "read by window instead of whole", "an index on (playlist, position) if the drift table lacks it (checked in M4)"),
]), h3("3.2 Steps"), tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1", "add <code>playlist.visibility</code> (default <code>me</code>: today’s meaning)", "the image back with the backup (no step down)", "never sees the field; its playlists stay its own"),
    ("M2", "the picture table", "as M1", "sees the cover id it cannot fetch: shows the mosaic"),
    ("M3", "<code>queue_offset</code> (default 0: today’s meaning)", "as M1", "sends no offset: 0"),
    ("M4", "drift: <code>playlist_view</code>", "the previous build", "—"),
]), p("No address of a phone or a visitor is stored by anything on this page (P3-34).")]

s4 = [anchor("i-lst", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who", "Repeat safe"], [
    ("<code>PUT playlists/{pl}/order</code> (" + cite(S + "routes/playlists.py", 117, "def reorder_playlist(") + ")", "<code>{entryIds}</code> → <code>{cursor}</code>", "400: “Send entryIds as a list.” · 404 · 403 when not the owner", "the owner (collaborators: with SOC)", "yes (the same order twice changes nothing)"),
    ("<code>PATCH playlists/{pl}</code>", "+ <code>{visibility}</code>", "400: “Choose Only me, Friends or Everyone on this server.”", "the owner", "yes"),
    (prop("PUT playlists/{pl}/picture") + " · " + prop("DELETE …/picture"), "image → <code>{cover}</code>", "413 · 400 (as the profile picture)", "the owner", "yes"),
    ("<code>PUT playback</code>", "+ " + prop("queueOffset"), "400 when the window is over 2,000 (unchanged)", "the person", "with the same rev"),
]), h3("4.2 Live channel"), p("No new message: an order, a picture and a visibility change reach the person’s other devices as <code>library.changed</code> and the sync that follows."),
    h3("4.3 Outside calls"), na("nothing on this page calls a service outside the house: pictures are converted by the server’s own ffmpeg, and the lists read the phone’s database.")]

q_event = seq2("tdl2", "A song changes while the list scrolls", ["Engine", "Providers", "Visible rows (40)", "Frame"], [
    ("m", 0, 1, "snapshot: track B now"),
    ("alt", "today"),
    ("m", 1, 2, "_TrackList rebuilds: every visible row"),
    ("self", 2, "40 rows × (mark, swipe watches, tile)"),
    ("x", 2, 3, "a long frame (suspect)"),
    ("else", "designed"),
    ("m", 1, 2, "isCurrentTrack(A) false, isCurrentTrack(B) true"),
    ("self", 2, "two rows rebuild"),
    ("m", 2, 3, "within the frame budget", True),
    ("end",),
])
q_drag = seq2("tdl3", "Dragging a song, with another device", ["Phone A", "Outbox", "Encore server", "Phone B"], [
    ("self", 0, "drop: the phone's copy is in the new order at once"),
    ("m", 0, 1, "playlist.reorder {entryIds}"),
    ("alt", "online"),
    ("m", 1, 2, "PUT playlists/{pl}/order"),
    ("self", 2, "the listed entries take the places they hold now"),
    ("m", 2, 3, "library.changed → sync: the new order", True),
    ("else", "offline"),
    ("self", 1, "kept; sent when the network is back"),
    ("else", "the server refuses (not the owner, deleted)"),
    ("m", 2, 1, "403 / 404", True),
    ("m", 1, 0, "Your change was not saved. The list shows what the server has. (REQ-LST-09)", True),
    ("end",),
])
s5 = [anchor("q-event", "5.1 An event while scrolling"), fig("dg-lst-event", "Diagram L-2 · A song changes while the list scrolls", q_event,
      "Today a song change rebuilds every visible row; the design rebuilds the two rows whose state changed. The benchmark measures both."),
      anchor("q-drag", "5.2 Dragging"), fig("dg-lst-drag", "Diagram L-3 · Dragging a song, with another device", q_drag,
      "The move shows at once, waits in the outbox when offline, and is placed by the server among what other devices did meanwhile; a refusal says so and the list returns to the server’s order.")]

m_page = sm("tdl4", "The playlist page (docs/design states)", 940, 250, {
    "L": (30, 100, 150, 46, "L · loading", "frame + placeholder rows", "b b-info"),
    "P": (250, 100, 150, 46, "P · partly loaded", "rows on the phone show", "b b-info"),
    "Loaded": (480, 100, 150, 46, "loaded", "P-1", "b b-acc"),
    "E": (480, 10, 150, 46, "E · empty", "Find songs", "b"),
    "X": (480, 190, 150, 46, "error", "Couldn't load, Try again", "b b-bad"),
    "O": (730, 100, 150, 46, "O · offline", "grey Not downloaded", "b b-warn"),
}, [
    ("L", "r", "P", "l", "first window", {"at": (215, 94)}),
    ("P", "r", "Loaded", "l", "all shown rows", {"at": (440, 94)}),
    ("L", "t", "E", "l", "no entries", {"via": [(105, 33)], "at": (290, 27)}),
    ("L", "b", "X", "l", "the server fails", {"via": [(105, 213)], "at": (290, 207)}),
    ("X", "t", "L", "b+30", "Try again", {"via": [(555, 170), (135, 170)], "at": (340, 164), "dashed": True}),
    ("Loaded", "r", "O", "l", "network lost", {"at": (680, 94)}),
])
m_ratchet = sm("tdl5", "A build against the stored figures", 940, 200, {
    "run": (30, 80, 170, 46, "benchmark run", "profile build, same phone", "b b-info"),
    "pass": (380, 20, 170, 46, "within 10 %", "and inside NFR-01", "b b-acc"),
    "fail": (380, 140, 170, 46, "worse", "not handed to anybody", "b b-bad"),
    "best": (720, 20, 170, 46, "new best", "stored as the limit", "b b-acc"),
}, [
    ("run", "r-10", "pass", "l", "compare", {"via": [(290, 93), (290, 43)], "at": (290, 37)}),
    ("run", "r+10", "fail", "l", "compare", {"via": [(290, 113), (290, 163)], "at": (290, 180)}),
    ("pass", "r", "best", "l", "better than the best", {"at": (635, 37)}),
])
s6 = [anchor("m-page", "6.1 The playlist page"), fig("dg-lst-sm-page", "Diagram L-4 · The playlist page", m_page,
      "The states of the screen inventory: loading becomes partly loaded, then loaded; an empty playlist and an error have their own words; offline greys what cannot play. The spinner state disappears."),
      anchor("m-ratchet", "6.2 The ratchet"), fig("dg-lst-sm-ratchet", "Diagram L-5 · A build against the stored figures", m_ratchet,
      "Every candidate build is measured; worse than the best by more than 10 % stops it; better becomes the new limit.")]

s7 = [tbl(["Question", "Answer"], [
    ("Roles", "Only a playlist’s owner re-orders it, changes its picture or who may see it (the server checks: " + cite(S + "library.py", 259, "_own_playlist(conn, person, playlist_id)") + "); reading another person’s playlist asks visibility (" + rq("REQ-SRV-05") + ")."),
    ("Privacy (P3-34)", "Nothing here stores or logs a phone’s, a visitor’s or a public address. The benchmark’s figures name the build and the device model, never a person."),
    ("Logged", "A refused edit is logged with the playlist id and the request id; never a playlist’s name or a song’s title."),
])]

s8 = [tbl(["Operation", "Budget", "Where the time goes", "Measured"], [
    ("Fling at 100 to 10,000 songs", rq("REQ-NFR-01") + "; p90 at 5,000 within 10 % of 100 (" + rq("REQ-LST-01") + ")", "build of the rows coming into view; picture decodes", "not measured (F1)"),
    ("An event while flinging", "no frame over 33 ms at 60 Hz (" + rq("REQ-LST-02") + ")", "the rows that watch the changed state", "not measured"),
    ("Opening a 10,000-song playlist", "first rows ≤ 300 ms p50 (" + rq("REQ-NFR-03") + ", " + rq("REQ-LST-06") + ")", "one window query and the totals query", "not measured"),
    ("A drag", "I · ≤ 100 ms on the phone; the server’s order within " + rq("REQ-NFR-10"), "the phone’s copy, then the outbox", "—"),
    ("A picture shown on this phone", "≤ 3 s (" + rq("REQ-PLY-14") + ")", "the phone’s shrink, the upload, the server’s conversion", "not measured"),
])]

s9 = [ul(["A browser draws the same list with a virtual scroller and the same narrow subscriptions (the API is the same: entries, order, picture, visibility).",
          "The drag is <code>PUT playlists/{pl}/order</code> with the entry ids; a picture is an upload of the same route.",
          "The queue window and its offset are the same fields of <code>PUT playback</code>."])]

s10 = [anchor("t-lst", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-LST-01, 02, 07", rq("REQ-LST-01") + ", " + rq("REQ-LST-02") + ", " + rq("REQ-LST-07"), "profile benchmark on two emulators and a phone; stored figures; the ratchet", prop("app/integration_test/scroll_benchmark_test.dart") + ", " + prop("tools/perf_ratchet.py") + ", " + cite("app/test/core/perf_test.dart")),
    ("TC-LST-02 (unit)", rq("REQ-LST-02"), "a widget test counts row rebuilds on a song change: 2, not every visible row", prop("app/test/features/track_list_rebuilds_test.dart")),
    ("TC-LST-04", rq("REQ-LST-04"), "a golden of a row before and after its cover: same height; the benchmark with an empty picture cache", prop("app/test/features/track_tile_cover_test.dart")),
    ("TC-LST-06", rq("REQ-LST-06"), "a 10,000-song playlist in a test database: the window query, the totals, the first rows; a server test: a 5,000-song queue saved as a window with its offset", cite("app/test/data/perf/db_perf_test.dart") + ", " + cite(T + "test_api.py")),
    ("TC-PLY-08", rq("REQ-PLY-08"), "a widget test: no spinner; placeholder rows of the row’s height; Play disabled", prop("app/test/features/playlist_loading_test.dart")),
    ("TC-PLY-12, 13", rq("REQ-PLY-12") + ", " + rq("REQ-PLY-13"), "after the drawings: sort and reverse; drag → outbox → server order; a move against another device’s add", prop("app/test/features/playlist_reorder_test.dart")),
    ("TC-PLY-14", rq("REQ-PLY-14"), "server: ≤ 512 px WebP; two-phone demonstration", prop(T + "test_playlist_picture.py")),
    ("TC-PLY-15", rq("REQ-PLY-15"), "server route rules per relation; a two-account walk", prop(T + "test_visibility.py")),
])]

s11 = [anchor("o-lst", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "The benchmark and the first stored figures (the bisect of the card): no product change", "—"),
    ("2", "Narrow watches (2.3) and the placeholder rows (2.4); the ratchet must show the gain", "the previous build"),
    ("3", "Entry windows and the queue window with its offset (server M3 first, then the phone)", "the image back with the backup; an older phone sends no offset"),
    ("4", "Drag (the outbox kind) — after the owner’s question 2 and its drawing", "the previous build"),
    ("5", "Picture and visibility, with SRV-11 and SOC", "the image back with the backup"),
])]

s12 = [anchor("r-lst", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "The cause of the slowness is none of the suspects (for instance the phone’s graphics, or the picture decoder).", "The benchmark’s timeline (build versus raster time) on the owner’s phone model; if raster dominates, the rows are not the cause."),
    ("R2", "Reading windows from the phone’s database may stutter while flinging fast.", "The benchmark at 10,000 with windows of 200; a larger window if a frame misses."),
    ("R3", "A device that rebuilds a queue from its own copy of a playlist may differ from the device that played it (an entry added in between).", "A test with an add between the two reads; the offset points into the server’s order, which both share after a sync."),
    ("R4", "The emulators’ figures may not predict the owner’s phone.", "The same benchmark on a real phone once, kept as its own baseline (never compared across devices)."),
])]

disagree = [
    disagreement_row("Card " + rq("REQ-PLY-13") + " (Acceptance)", "“Not written until … the server operation for moving an entry exists in docs/17.”", cite(S + "routes/playlists.py", 117, "def reorder_playlist(") + " is built and listed in the route table; " + cite(A + "data/encore/encore_api.dart", 603, "reorder(") + " exists",
                     "MISSING (the phone side)", "The code: the server half exists; only the phone’s drag and its outbox kind are missing. The card’s condition is met."),
    disagreement_row(doc("docs/17-api-and-sync-contract.md", "§5"), "“a supplied queue has at most 2,000 song refs”.", cite(A + "app/playback_sync.dart", 1350, "queue: [for (final item in queue.items) item.id]") + ": the phone sends every song; a longer queue is refused and the phone treats it as final",
                     rq("REQ-LST-06") + " (10,000 songs), " + rq("REQ-NFR-08"), "The baseline: a window with its offset (2.5)."),
]

decided = [
    "<b>One page for LST and PLY</b> (both on the playlist page of the requirements).",
    "<b>Measure before changing anything</b>: a profile benchmark with stored figures and a 10 % ratchet; the bisect of the card becomes the first baseline.",
    "<b>Every row watches only its own state</b>; the list stops watching the whole snapshot and the downloaded set.",
    "<b>Entries are read in windows of 200 from the phone’s database</b>; totals by one aggregate query.",
    "<b>The queue sent to the server is a window of at most 2,000 around the current song with its offset</b>; the server’s cap stays.",
    "<b>Dragging uses the server’s existing re-order route and a new outbox kind</b>, because only Encore knows entry ids.",
    "<b>A playlist picture uses the profile picture’s path</b> (ffmpeg on the server, 512 px) and the free <code>image_picker</code> package on the phone.",
    "<b>Visibility defaults to Only me</b>, which is what every playlist is today.",
]

plain = ("<p>This page is about long lists, and the playlist page. Scrolling a playlist is slow again on your phone; nobody kept measurements the first time it was fixed, so this time the design measures first and keeps the figures, "
         "and a new version that is slower than the best one is not given to you. The likely cause, read in the code, is that every row redraws when anything changes (a new song, a download, a like); the fix makes only the rows that changed redraw.</p>"
         "<p>It also fixes the spinner shown while a playlist loads (rows appear in place instead), finds that a playlist longer than 2,000 songs can never be resumed on another device (and fixes it), "
         "and sketches sorting, dragging songs, a playlist picture and who may see a playlist, each waiting for its drawing or your answer.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {
    "REQ-LST-01": ["f-scroll", "c-measure", "c-rows", "t-lst"], "REQ-LST-02": ["f-scroll", "c-rows", "q-event"], "REQ-LST-04": ["c-covers", "t-lst"],
    "REQ-LST-06": ["f-queue", "c-long", "d-lst"], "REQ-LST-07": ["c-measure", "m-ratchet", "o-lst"], "REQ-PLY-08": ["f-skeleton", "c-skeleton", "m-page"],
    "REQ-PLY-12": ["c-sort", "d-lst"], "REQ-PLY-13": ["c-drag", "q-drag", "i-lst"], "REQ-PLY-14": ["c-pic", "i-lst"], "REQ-PLY-15": ["c-vis", "d-lst", "i-lst"],
    "REQ-LST-03": ["c-rows"], "REQ-LST-05": ["c-long"], "REQ-PLY-05": ["c-long"],
    "REQ-PLY-04": ["f-cannot", "c-cannot"], "REQ-PLY-09": ["c-empty"],
}
rc = write_td_page(area="LST", fname="td-lst.html", title="long lists and the playlist page", lead="Scrolling that stays smooth at any length and stays fixed, the loading state, ten thousand songs, sorting, dragging, a playlist’s picture and who may see it.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=PLY_OPEN, disagreements=disagree,
                   touched_exists=["REQ-LST-03", "REQ-LST-05", "REQ-PLY-05"])
sys.exit(rc)
