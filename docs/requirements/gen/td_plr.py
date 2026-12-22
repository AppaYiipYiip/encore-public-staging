"""td-plr.html: the technical design of the player (REQ-PLR, with REQ-NFR-22 and the server parts the player needs: streaming, lyrics,
the queue made ready ahead, the one device that plays). The pilot of the td pages: python td_plr.py (from gen/); exit 1 on a lint hole."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
BR = "22bf4b257b749413953580e8720ae24a8f7b5e56"  # the held branch task/P2-14-lyrics-on-the-server

D04 = "docs/04-architecture.md"
D17 = "docs/17-api-and-sync-contract.md"
D18 = "docs/18-data-model-and-migration.md"
D21 = "docs/21-security-privacy-and-roles.md"
D23 = "docs/23-downloads-formats-lyrics-notifications.md"
D33 = "docs/33-playback-sources-states-and-failures.md"
D35 = "docs/35-add-ons.md"
D11 = "docs/11-decision-log.md"

# ------------------------------------------------------------------------------------------------ the known faults
faults = []
faults.append('<div class="td-fault" id="f-lyrics-id">' + h3("F1 · Lyrics from the song’s own file never arrive (" + rq("REQ-PLR-14") + ", WRONG)") + p(
    "The chain, read in the code: the phone’s song table keeps the Encore id as the song’s id (" + cite(A + "data/encore/encore_writer.dart", 45, "id: ref.id") +
    ") and the music server’s own id in a separate column (" + cite(A + "data/encore/encore_writer.dart", 48, "fileId: Value(file?.navidromeSongId)") + ", " +
    cite(A + "data/db/tables.dart", 159, "TextColumn get fileId") + "). The lyrics repository asks the music server with the song’s id (" +
    cite(A + "data/repos/lyrics_repository.dart", 123, "server.getLyricsBySongId(musicServerId)") + "), which is the <code>sr_</code> id; the gateway passes " +
    "<code>/rest/</code> calls on unchanged (" + cite(S + "gateway.py", 234, "path = where[1:]") + "), so the music server is asked about an id it has never seen and answers " +
    "error 70. The repository then asks LRCLIB from the phone (" + cite(A + "data/repos/lyrics_repository.dart", 159, "// 2. The web, by the kind of server this is") + ") and, when LRCLIB has nothing, " +
    "stores a <code>none</code> (" + cite(A + "data/repos/lyrics_repository.dart", 181, "await _storeNone(trackId)") + ") that is believed for a day (" +
    cite(A + "data/repos/lyrics_repository.dart", 44, "_negativeTtl = Duration(days: 1)") + "). <b>Fix at the source:</b> the one place that knows which file a song has is the " +
    "Encore server (<code>song_file.navidrome_song_id</code>, " + cite(S + "migrations/0001_initial.sql", 61, "navidrome_song_id") + "), so the server answers lyrics by song " +
    "reference (section 4, " + prop("GET /encore/api/v1/refs/{sr}/lyrics") + "); until a server has that route, the phone asks with the music server’s id (slice 2). " +
    "The wrong <code>none</code> rows already on phones are purged once (section 3, step M3). The walker saw exactly this on build 183: the server answers the .lrc by the music server’s id and “data not found” by the <code>sr_</code> id, and the card says “No lyrics” (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 42, "F-07") + ").") + "</div>")
faults.append('<div class="td-fault" id="f-lyrics-outside">' + h3("F2 · The phone asks LRCLIB itself (" + rq("REQ-PLR-15") + ", WRONG; ADR-R38)") + p(
    "The phone builds its own LRCLIB client (" + cite(A + "app/web_lyrics_wiring.dart", 11, "LrcLibWebLyrics(LrcLibClient())") + ", base address " +
    cite(A + "data/api/lrclib_client.dart", 13, "baseUrl: 'https://lrclib.net/api'") + "). The add-on <code>lyrics</code> exists only as a line that always reports off (" +
    cite(S + "addons/lyrics.py", 13, 'running=switch("lyrics"),') + ", planned as P2-14), so the Host’s off switch cannot stop the phone. The app’s own architecture test already " +
    "counts this as a known violation (" + cite("app/test/architecture_test.dart", 120, "'lib/data/api/lrclib_client.dart': 1") + "). A server half was written and held on a branch: " +
    branch(BR, S + "lyrics.py", "LRCLIB only, no file lyrics") + ". <b>Design:</b> port it, put the file first, and remove the phone’s client at the trigger of section 11.") + "</div>")
faults.append('<div class="td-fault" id="f-dead-end">' + h3("F3 · The player that did not start is a dead end (" + rq("REQ-PLR-01") + ", WRONG; " + rq("REQ-PLR-02") + ")") + p(
    "When the engine’s one future fails, the facade tries again (3 tries, 1 s apart: " + cite(A + "features/player/deferred_playback_facade.dart", 39, "A start that fails is tried again") + "), then keeps the failure as a state (" + cite(A + "features/player/deferred_playback_facade.dart", 110, "PlaybackStartFailure? get startFailure", label="DeferredPlaybackFacade.startFailure") +
    ") that the mini player and Now playing show with a Try again (" + cite(A + "features/player/deferred_playback_facade.dart", 115, "startFailureChanges") + "); the commands that waited are let go against a silent stand-in (" + cite(A + "features/player/deferred_playback_facade.dart", 218, "_releaseWaiting(NoopPlaybackFacade())") +
    "). Three more facts make a retry harder than it looks: the media session is ONE future made once at start (" +
    cite(A + "app/bootstrap.dart", 68, "_initAudioService()") + ", handed in as a value: " + cite(A + "app/bootstrap.dart", 80, "audioHandlerProvider.overrideWithValue(handler)") +
    "), Riverpod’s own retry is switched off (" + cite(A + "app/bootstrap.dart", 74, "retry: (retryCount, error) => null") + "), and the engine waits for that session before it " +
    "exists (" + cite(A + "app/playback_providers.dart", 89, "await ref.watch(audioHandlerProvider)") + "). A second, silent path: a missing server id gives a stand-in with no word at all (" +
    cite(A + "features/providers.dart", 61, "engine ?? NoopPlaybackFacade()") + "). The notice itself travels on a broadcast stream (" +
    cite(A + "features/player/deferred_playback_facade.dart", 104, "StreamController<PlaybackNotice>", end=105) + "): a notice said before anybody listens is lost. " +
    "<b>Design:</b> a start that is a state, not a notice; three tries; a media session that no longer holds the sound hostage (sections 2, 5, 6).") + "</div>")
faults.append('<div class="td-fault" id="f-no-songs">' + h3("F4 · “It doesn’t show any songs or anything” (" + rq("REQ-PLR-03") + ", cause not found)") + p(
    "Read, not run: the library screens and the engine share one root. The library’s repository exists only once the active profile row is read from the phone’s database (" +
    cite(A + "app/providers.dart", 107, "final libraryRepositoryProvider") + ", " + cite(A + "app/providers.dart", 108, "activeServerProvider).value") + "), and the engine waits for the id of " +
    "the same row (" + cite(A + "app/playback_providers.dart", 74, "activeServerIdProvider.future") + "; " + cite(A + "app/providers.dart", 80, "final activeServerIdProvider") +
    "). <b>Hypothesis H1 (not proven):</b> when the database does not open, or its first query fails, both are empty at once: no songs (the repository is null and every list is the empty stream) " +
    "AND the dead-end notice. It would explain both halves of the owner’s report with one cause. H2: no profile row is marked in use (a switch interrupted). H3: a first sync not finished. " +
    "Each gets a test that makes it happen (TC-PLR-03, section 10); none is claimed as the cause before its test reproduces the report.") + "</div>")
faults.append('<div class="td-fault" id="f-bars">' + h3("F5 · A button under the system bar (" + rq("REQ-NFR-22") + ", WRONG on the owner’s word, not reproduced)") + p(
    "The one place in the player that changes how the system bars are drawn: the Lyrics screen switches to edge-to-edge when it opens (" +
    cite(A + "features/player/lyrics_screen.dart", 66, "SystemUiMode.edgeToEdge") + ") and its <code>dispose</code> never switches back (" +
    cite(A + "features/player/lyrics_screen.dart", 69, "void dispose()", end=74) + "). On the two emulators measured the app already drew edge to edge, so nothing changed; on a phone " +
    "that does not (the owner’s, Samsung’s own bar), the screens opened after Lyrics may be laid out under the bar. <b>Design:</b> the screen remembers the mode it found and gives it back " +
    "(section 2, " + prop("SystemUiScope") + "); every screen of the player keeps its controls inside <code>SafeArea</code> as Now playing already does (" +
    cite(A + "features/player/now_playing_screen.dart", 104, "SafeArea(") + ").") + "</div>")

# ------------------------------------------------------------------------------------------------ section 1
faults.append('<div class="td-fault" id="f-heads">' + h3("F6 · The queue is one Next up list (" + rq("REQ-PLR-07") + ", WRONG)") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 56, "F-09") + "): a song added with Play next sits at the top of one list with no “Next in queue” header, and the playlist’s songs are not headed “Next from Road trip”; the sheet draws one label (" + cite(A + "features/player/queue_sheet.dart", 97, "_Label(upNext.isEmpty ? words.nothingQueued : 'Next up'),") + "). <b>Design:</b> the queue model already knows which items were added by hand (Play next, Add to queue) and which come from the source; the sheet draws three sections, Now playing, Next in queue (the hand-added items, removable and reorderable) and Next from &lt;source name&gt;, and suggestions under their own header when Smart Shuffle is on (the REC page).") + "</div>")
s1 = [p("Code read on 10 Dec 2026; the last commit that changed <code>server/</code> or <code>app/</code> is <b>" + code_commit() + "</b> (the owner reported on build 179, " +
        "<code>9805c26</code>). Every requirement of the player whose Today is not EXISTS has a row, and so does REQ-NFR-22 (taken on here because its one lead is the Lyrics screen). " +
        "The EXISTS rows at the end are the ones this design touches; the others (REQ-PLR-08, 09, 11, 13) are left as built.")]
s1.append(covered_table([
    ("REQ-PLR-01", cite(A + "features/player/deferred_playback_facade.dart", 110, "PlaybackStartFailure? get startFailure"), links(("f-dead-end", "F3"), ("c-start", "2.3"), ("q-start", "5.4"), ("m-start", "6.1"))),
    ("REQ-PLR-02", cite(A + "features/player/deferred_playback_facade.dart", 39, "A start that fails is tried again") + "; three tries, then a Try again", links(("c-start", "2.3"), ("q-start", "5.4"), ("m-start", "6.1"), ("t-plr", "10"))),
    ("REQ-PLR-03", cite(A + "app/providers.dart", 107, "final libraryRepositoryProvider") + ", " + cite(A + "app/playback_providers.dart", 74, "activeServerIdProvider.future"), links(("f-no-songs", "F4"), ("c-start", "2.3"), ("r-plr", "12"))),
    ("REQ-PLR-14", cite(A + "data/repos/lyrics_repository.dart", 123, "server.getLyricsBySongId(musicServerId)") + ", " + cite(A + "data/encore/encore_writer.dart", 45, "id: ref.id"), links(("f-lyrics-id", "F1"), ("c-lyrics", "2.2"), ("d-lyrics", "3"), ("i-lyrics", "4"), ("q-lyrics-new", "5.3"), ("m-lyrics", "6.2"))),
    ("REQ-PLR-15", cite(A + "app/web_lyrics_wiring.dart", 11, "LrcLibWebLyrics(LrcLibClient())") + ", " + cite(S + "addons/lyrics.py", 13, 'running=switch("lyrics"),'), links(("f-lyrics-outside", "F2"), ("c-lyrics", "2.2"), ("i-lyrics", "4"), ("o-plr", "11"))),
    ("REQ-NFR-22", cite(A + "features/player/lyrics_screen.dart", 66, "SystemUiMode.edgeToEdge"), links(("f-bars", "F5"), ("c-bars", "2.6"), ("t-plr", "10"))),
    ("REQ-PLR-10", cite(A + "features/player/output_row.dart", 131, "Another phone or a browser", end=133), links(("c-devices", "2.5"))),
    ("REQ-PLR-16", cite(A + "playback/just_audio_backend.dart", 94, "ja.ConcatenatingAudioSource? _playlist") + " (one gapless player)", links(("c-extras", "2.7"), ("r-plr", "12"))),
    ("REQ-PLR-17", "nothing (a search of <code>app/lib</code>, <code>app/android</code> and the app’s package list for <code>AppWidgetProvider</code>, <code>appwidget</code>, <code>home_widget</code> and <code>Glance</code> finds none)", links(("c-extras", "2.7"), ("r-plr", "12"))),
    ("REQ-PLR-18", cite(A + "playback/replay_gain.dart", 33, "GainPlan planReplayGain({") + ", " + cite(A + "playback/audio_backend.dart", 119, "Future<void> setVolume(double volume)"), links(("c-extras", "2.7"), ("d-lyrics", "3"), ("r-plr", "12"))),
    ("REQ-PLR-04", cite(A + "features/player/mini_player.dart", 17, "swipe left/right = skip"), links(("c-start", "2.3"))),
    ("REQ-PLR-05", cite(A + "features/player/now_playing_screen.dart", 581, "kLyricsCardHeight = 188"), links(("c-start", "2.3"), ("c-lyrics", "2.2"))),
    ("REQ-PLR-06", cite(A + "features/player/lyrics_screen.dart", 28, "currentLyricsProvider"), links(("c-lyrics", "2.2"), ("m-lyrics", "6.2"))),
    ("REQ-PLR-07", cite(A + "app/playback_providers.dart", 178, "prepareAhead: (upcoming)"), links(("c-stream", "2.4"), ("q-play", "5.1"))),
    ("REQ-PLR-12", cite(A + "app/playback_providers.dart", 231, "handler.attach("), links(("c-start", "2.3"), ("m-start", "6.1"))),
    ("REQ-PLR-19", cite(A + "playback/playback_engine.dart", 2108, "_consecutiveFailures >= maxConsecutiveFailures"), links(("c-fail", "2.8"), ("q-play", "5.1"))),
    ("REQ-PLR-20", cite(A + "playback/playback_engine.dart", 1040, "Future<void> skipNext() => _run"), links(("c-fail", "2.8"), ("t-plr", "10"))),
    ("REQ-PLR-21", cite(A + "app/playback_sync.dart", 1030, "Future<void> _yield()"), links(("c-fail", "2.8"), ("q-claim", "5.5"))),
]))

# ------------------------------------------------------------------------------------------------ section 2
def d_components():
    w, h, i = 940, 500, "tdp1"
    o = [svg_open(w, h, "The player's components: as built and proposed", i)]
    o.append('<rect x="10" y="10" width="430" height="448" rx="10" class="zone"/>')
    o.append(text(225, 30, "The phone (Flutter)", "zt"))
    left = [("Screens", "mini player, Now playing,|Lyrics, queue, devices", "b"),
            ("PlayerStart (proposed)", "starting, ready, ready without|lock screen, failed (stage)", "b b-dash"),
            ("JamPlaybackFacade", "the screens' one handle;|in a Jam, the Jam's", "b b-acc"),
            ("DeferredPlaybackFacade", "today: one try, then silent (F3)", "b b-warn"),
            ("PlaybackEngine", "queue, window of two (gapless),|failures PB-25, waits PB-F7", "b b-acc"),
            ("SourceResolver", "a file on the phone, else|a signed address", "b b-acc")]
    for n, (a, b, c) in enumerate(left):
        o.append(box(25, 42 + n * 62, 190, 52, a, b, c))
    right = [("Media session", "audio_service: lock screen, car|(proposed: attached later)", "b b-warn"),
             ("PlaybackSync", "PUT playback, claim, heartbeat|15 s; the live channel", "b b-acc"),
             ("StreamAddresses", "one signed address per song,|kept until 10 min before its end", "b b-acc"),
             ("Prepare ahead", "the next 2 songs (1 under|Data saver)", "b b-acc"),
             ("LyricsRepository", "a cache; today: music server|by the sr_ id (F1)", "b b-warn"),
             ("LrcLibClient", "today: the phone asks|LRCLIB itself (F2)", "b b-bad")]
    for n, (a, b, c) in enumerate(right):
        o.append(box(235, 42 + n * 62, 190, 52, a, b, c))
    o.append(box(25, 412, 400, 36, "Phone database (drift v11)", "tracks, lyrics, sync_state, downloads", "b b-info"))
    o.append('<rect x="480" y="10" width="300" height="448" rx="10" class="zone"/>')
    o.append(text(630, 30, "The Encore server (Python)", "zt"))
    srv = [("routes/playback.py + playback.py", "state with rev; claim (newest start wins)", "b b-acc"),
           ("live.py (/encore/live)", "playback.changed, device.takeover", "b b-acc"),
           ("routes/keep.py, routes/media.py", "stream-url; /encore/stream (signed)", "b b-acc"),
           ("routes/refs.py + prepare.py", "refs/prepare: the next 1-3 songs", "b b-acc"),
           ("lyrics service + route (proposed)", "the song's file first, then LRCLIB|if the add-on runs", "b b-dash"),
           ("gateway.py", "/rest/ passed on unchanged", "b")]
    for n, (a, b, c) in enumerate(srv):
        o.append(box(495, 42 + n * 62, 270, 52, a, b, c))
    o.append(box(495, 412, 270, 36, "encore.db", "playback_state, song_file, lyrics (proposed)", "b b-info"))
    o.append(box(810, 104, 120, 50, "YouTube", "search, extract, bytes", "b b-warn"))
    o.append(box(810, 214, 120, 60, "Music server", "stream.view,|getLyricsBySongId", "b"))
    o.append(box(810, 398, 120, 44, "LRCLIB", "lyrics (outside)", "b b-warn"))
    cy = lambda n: 42 + n * 62 + 26
    o.append(path([(425, cy(1) - 8), (460, cy(1) - 8), (460, cy(0)), (495, cy(0))], i))
    o.append(path([(425, cy(1) + 8), (470, cy(1) + 8), (470, cy(1)), (495, cy(1))], i))
    o.append(path([(425, cy(2)), (495, cy(2))], i))
    o.append(path([(425, cy(3)), (495, cy(3))], i))
    o.append(path([(425, cy(4) - 8), (495, cy(4) - 8)], i, dashed=True))
    o.append(path([(425, cy(4) + 8), (460, cy(4) + 8), (460, cy(5)), (495, cy(5))], i))
    o.append(path([(425, cy(5)), (448, cy(5)), (448, 472), (900, 472), (900, 442)], i, cls="bad"))
    o.append(path([(765, cy(2) - 8), (790, cy(2) - 8), (790, 129), (810, 129)], i))
    o.append(path([(765, cy(2) + 8), (800, cy(2) + 8), (800, 234), (810, 234)], i))
    o.append(path([(765, cy(4) - 8), (790, cy(4) - 8), (790, 254), (810, 254)], i, dashed=True))
    o.append(path([(765, cy(4) + 8), (790, cy(4) + 8), (790, 420), (810, 420)], i, dashed=True))
    o.append(path([(765, cy(5)), (870, cy(5)), (870, 274)], i))
    o.append(text(674, 488, "today the phone asks LRCLIB itself (F2): this line goes (slice 6)", "nt bad-t"))
    o.append(text(225, 488, "dashed: proposed · orange: where the faults are", "nt"))
    o.append("</svg>")
    return "".join(o)

s2 = [fig("dg-plr-components", "Diagram P-1 · The player’s components", d_components(),
          "On the phone the screens talk to one handle, the Jam-aware facade, which wraps the deferred facade, which wraps the engine. The engine asks the resolver for a file or a signed "
          "address and keeps the queue; the sync tells the server where the person is. On the server, four built pieces serve the player (the signed audio, the songs made ready, the "
          "playback state and the live channel); the lyrics service is the new one. Today the phone asks LRCLIB itself (the line from the repository to LRCLIB): that line goes.")]
s2.append(h3("2.1 As built (read)"))
s2.append(tbl(["Piece", "Where", "What it is responsible for"], [
    ("The engine", cite(A + "playback/playback_engine.dart", 68, "class PlaybackEngine implements PlaybackFacade"), "The queue, a window of two sources on one gapless player, the failure rules of " + doc(D33, "§3") + " (one quiet retry, three in a row stop: " + cite(A + "playback/playback_engine.dart", 379, "int _consecutiveFailures = 0") + "), the wait for a server that does not answer, the sleep timer’s 10 s fade (" + cite(A + "playback/playback_engine.dart", 391, "_fadeWindow = Duration(seconds: 10)") + "), the load deadline of 12 s (" + cite(A + "playback/playback_engine.dart", 83, "loadTimeout = const Duration(seconds: 12)") + ")."),
    ("Its provider", cite(A + "app/playback_providers.dart", 73, "final playbackEngineProvider"), "Builds the engine once per server id: waits for the media session, builds the resolver (Encore server: one signed address per song, " + cite(A + "app/playback_providers.dart", 128, "s.streams.forRef(id)") + "), restores the saved queue (" + cite(A + "app/playback_providers.dart", 216, "await engine.restore()") + "), attaches the media session (" + cite(A + "app/playback_providers.dart", 231, "handler.attach(") + ")."),
    ("The deferred facade", cite(A + "features/player/deferred_playback_facade.dart", 56, "class DeferredPlaybackFacade implements PlaybackFacade"), "Lets the screens open before the engine is ready; commands wait for it. One try; on failure a silent stand-in (F3)."),
    ("The Jam-aware facade", cite(A + "features/providers.dart", 99, "final playbackFacadeProvider"), "The screens’ only handle; in a Jam it sends presses to the Jam."),
    ("The resolver", cite(A + "playback/source_resolver.dart", 86, "Future<AudioSourceSpec> resolve(QueueItem item)"), "Direct address, else a finished download, else a stream address at the network’s quality (" + cite(A + "playback/source_resolver.dart", 101, "Future<Uri> _streamUri") + "); <code>ServerNotAnswering</code> when no address proved itself (" + cite(A + "playback/source_resolver.dart", 21, "class ServerNotAnswering") + ")."),
    ("Signed addresses", cite(A + "data/encore/signed_addresses.dart", 17, "class StreamAddresses"), "One address per song, asked once and kept until 10 minutes before it ends (" + cite(A + "data/encore/signed_addresses.dart", 21, "margin = const Duration(minutes: 10)") + "); the quality rides on it (" + cite(A + "data/encore/signed_addresses.dart", 70, "Uri withQuality(") + ")."),
    ("Prepare ahead", cite(A + "app/playback_providers.dart", 178, "prepareAhead: (upcoming)"), "Tells the server the next two songs (one under Data saver: " + cite(A + "app/playback_providers.dart", 52, "prepareAheadSongs") + ") that will be streamed."),
    ("The sync", cite(A + "app/playback_sync.dart", 101, "heartbeat = const Duration(seconds: 15)"), "Writes the state on pause, seek and song change and every 15 s while playing; claims the one-device lease; a holder counts as playing for 45 s (" + cite(A + "app/playback_sync.dart", 72, "holderFreshFor = Duration(seconds: 45)") + ")."),
    ("Lyrics", cite(A + "data/repos/lyrics_repository.dart", 18, "class LyricsRepository"), "Cache, then the music server by the song’s id, then LRCLIB (F1, F2); warmed for the playing and the next song (" + cite(A + "features/player/lyrics_prefetch.dart", 12, "lyricsPrefetchProvider") + ") and for downloads (" + cite(A + "features/downloads/lyrics_for_downloads.dart", 19, "lyricsForDownloadsProvider") + "); the screen gives up after 12 s (" + cite(A + "features/player/lyrics_screen.dart", 24, "Duration(seconds: 12)") + ")."),
    ("The signed address route", cite(S + "routes/keep.py", 152, "/refs/{ref_id}/stream-url"), "Signs <code>/encore/stream/{sr}?p&amp;e&amp;sig</code> for the person, 6 hours (" + cite(S + "auth.py", 382, "STREAM_URL_TTL_S = 6 * 3600") + ")."),
    ("The audio route", cite(S + "routes/media.py", 76, "def stream(ref_id: str"), "Checks the signature and that the person may still listen (" + cite(S + "routes/media.py", 87, "valid_stream_signature(") + "), serves the kept file as the server’s own account (" + cite(S + "routes/media.py", 96, "svc.music.open_stream(") + "), else YouTube (" + cite(S + "routes/media.py", 108, "svc.youtube.open(") + "); refusals mapped by " + cite(S + "routes/media.py", 65, "def _stream_error") + "."),
    ("Prepare", cite(S + "prepare.py", 89, "def handle(self, item: WorkItem)"), "Does what a play does up to the first byte, politely: nothing for a kept or known-missing song, nothing while YouTube rests (" + cite(S + "prepare.py", 107, "resting_for() > 0") + "), at most 40 songs an hour (" + cite(S + "prepare.py", 37, "PER_HOUR = 40") + "). The stream address is kept 3000 s (" + cite(S + "sources/youtube/stream.py", 133, "info_ttl_s: float = 3000.0") + ")."),
    ("Playback state", cite(S + "playback.py", 69, "def put_state("), "One state per person with a revision; a stale write is a conflict (" + cite(S + "playback.py", 76, 'raise ApiError("conflict"') + "); only the holder of the lease is written as playing (" + cite(S + "playback.py", 103, 'playing = bool(body.get("playing", False))') + "); the newest start wins a claim (" + cite(S + "playback.py", 148, 'current["activeSince"] > started') + ")."),
    ("Live channel", cite(S + "live.py", 103, "def publish("), "Tells a person’s other devices: <code>playback.changed</code> (" + cite(S + "routes/playback.py", 44, '"playback.changed"') + "), <code>device.takeover</code> (" + cite(S + "routes/playback.py", 64, '"device.takeover"') + ")."),
]))
s2.append(anchor("c-lyrics", "2.2 Lyrics: one source of truth, on the server (proposed)"))
s2.append(ul([
    "<b>" + cite(S + "lyrics.py", 1, "Lyrics on the server") + "</b>, ported from " + branch(BR, S + "lyrics.py") + " (its rules are kept: the exact question, then a search; synced beats plain; a length more than "
    "<code>max(3, length/50)</code> seconds off is another version; a sheet of the song’s own details is no lyrics; a miss asked again after 1 h, 6 h, 1 day, 7 days; one question however many "
    "people ask). <b>New, first:</b> the song’s own file, asked of the music server as the server’s own account by the file’s id, before anything outside (" + rq("REQ-PLR-14") + ").",
    "<b>" + prop("NavidromeClient.lyrics(song_id)") + "</b> in " + cite(S + "navidrome.py", 27, "class NavidromeClient") + ": one call of <code>getLyricsBySongId</code> through the existing " +
    cite(S + "navidrome.py", 50, "def _call(self, method", label="_call") + ", answering the structured lines or nothing. The music server is asked at its internal address, never through the gateway.",
    "<b>" + cite(S + "routes/lyrics.py", 1, "Lyrics of a song through this server") + "</b>: the route of section 4, registered like the other route modules, with its line in " + cite(T + "fixtures/route_table.txt", 35, "refs/{ref_id}/stream-url", label="route_table.txt") + " (the route-table test fails otherwise).",
    "<b>The add-on</b> " + cite(S + "addons/lyrics.py", 13, 'running=switch("lyrics"),') + " reports <code>runs</code> from a setting (" + prop("Settings.lyrics") + ", the pattern of the catalogue’s switch): it governs only the OUTSIDE source; a song’s own file is always read.",
    "<b>The feature word</b> " + prop("lyrics") + " joins " + cite(S + "routes/common.py", 65, "FEATURES = [") + ": a phone that finds it asks the server and nobody else.",
    "<b>On the phone</b>, " + cite(A + "data/repos/lyrics_repository.dart", 18, "class LyricsRepository") + " gets one server source, " + prop("EncoreApi.lyrics(refId)") +
    " (called as the device, " + cite(A + "data/encore/encore_api.dart", 272, "asDevice(") + "), and keeps its cache for offline and downloads. The LRCLIB client is used only while the server does not list the word (section 11).",
]))
s2.append(anchor("c-start", "2.3 The player’s start: a state with three tries (proposed)"))
s2.append(ul([
    "<b>" + prop(A + "features/player/player_start.dart") + "</b>: " + prop("PlayerStart") + " holds one value, " + prop("PlayerStartState") + " = <code>starting</code> | <code>retrying(n)</code> | "
    "<code>ready</code> | <code>readyWithoutSession</code> | <code>failed(stage, error)</code>, readable at any moment (a late listener sees the last value; the broadcast notice of F3 is replaced).",
    "<b>Stages</b>, each named in the log line and in Details: <code>database</code> (the profile row), <code>engine</code> (build), <code>restore</code> (the saved queue), <code>session</code> (the media session). "
    "A stage that throws is tried again after 1 s, three tries in all (" + rq("REQ-PLR-02") + "); the third failure is <code>failed</code>.",
    "<b>The media session stops holding the sound hostage:</b> the engine is built without awaiting it (today " + cite(A + "app/playback_providers.dart", 89, "await ref.watch(audioHandlerProvider)") +
    "); the session is attached when it arrives (" + cite(A + "app/playback_providers.dart", 231, "handler.attach(") + "). If it never arrives, the state is <code>readyWithoutSession</code>: music plays while Encore is open "
    "and one sentence says the lock-screen controls are not there. The session future becomes re-makeable: " + prop("AudioSessionHolder") + " replaces the single future of " + cite(A + "app/bootstrap.dart", 68, "_initAudioService()") +
    " (whether audio_service can be started a second time in one process is risk R1).",
    "<b>A damaged saved queue never stops the player:</b> today only two kinds of error discard it (" + cite(A + "playback/playback_engine.dart", 435, "on TypeError") + ", " +
    cite(A + "playback/playback_engine.dart", 437, "on FormatException") + "); any error in <code>restore</code> discards it, logs it, and the player starts empty.",
    "<b>Try again</b> re-runs the failed stages without closing the app (invalidating the engine’s provider chain: " + cite(A + "features/providers.dart", 65, "DeferredPlaybackFacade(") +
    " takes a function that starts the engine, not one future). <b>Details</b> opens Diagnostics on the startup log. The mini player (" + rq("REQ-PLR-04") + ") and Now playing (" + rq("REQ-PLR-05") +
    ") show " + prop(A + "features/player/start_failure_card.dart") + " (drawings PL-1, PL-2 of the area page). The words “close the app” leave the app’s strings; a new source rule, " + prop("no_close_the_app rule") + ", beside the existing rules of " +
    cite("app/test/architecture_test.dart", 112, "no client code calls an outside service itself", label="architecture_test.dart") + ", keeps them out.",
    "<b>The silent stand-in for “no server”</b> (" + cite(A + "features/providers.dart", 61, "engine ?? NoopPlaybackFacade()") + ") stays, but it is the state <code>noServer</code>, which the screens already explain (first run, ONB).",
]))
s2.append(anchor("c-stream", "2.4 Streaming, the queue made ready, the device that plays (kept as built)"))
s2.append(p("Nothing changes in these pieces for the player’s requirements; they are written here because the player depends on them and section 5 draws their failure paths. "
            "Two small proposals: the quiet retry after an expired address (" + doc(D33, "PB-F9, G-2") + ") asks for a NEW signed address: today the cache hands back the address it holds until 10 minutes before its end (" +
            cite(A + "data/encore/signed_addresses.dart", 41, "known.expiresAt.isAfter(_clock().add(margin))") + ") and nothing removes a song’s address when the server refuses it, "
            "so a 401 must evict it: " + prop("StreamAddresses.forget(refId)") + ", the way picture tickets already are (" + cite(A + "data/encore/signed_addresses.dart", 185, "The server refused (401) an address") + "); and the refusal sentence of a busy source reaches the notice (" + doc(D33, "G-3") + ")."))
s2.append(anchor("c-devices", "2.5 Devices (" + rq("REQ-PLR-10") + ", PARTIAL)"))
s2.append(p("The sheet keeps its words; “Another phone or a browser … is not built yet” (" + cite(A + "features/player/output_row.dart", 133, "is not built yet") + ") stays true until board item P4-07. "
            "The contract that P4-07 will use is already planned in " + doc(D17, "§3 (devices: Connect)") + ": <code>GET devices</code>, <code>POST devices/{dv}/command</code>, <code>PUT devices/{dv}</code>, and the live "
            "messages <code>device.command</code> and <code>device.state</code> (" + doc(D17, "§4") + "). The columns it needs already exist on the server’s <code>device</code> table (<code>available</code>, "
            "<code>shared</code>, <code>always_ready</code>, <code>volume</code>: " + cite(S + "migrations/0001_initial.sql", 25, "available", end=28) + "). No design beyond this until P4-07 is approved."))
s2.append(anchor("c-bars", "2.6 The system bars (" + rq("REQ-NFR-22") + ")"))
s2.append(p(prop("SystemUiScope") + ": a small helper the Lyrics screen uses instead of calling <code>SystemChrome</code> itself: it reads the mode in force when the screen opens, sets edge-to-edge, and puts the "
            "first mode back in <code>dispose</code>. Every other player screen keeps its controls inside <code>SafeArea</code> (Now playing " + cite(A + "features/player/now_playing_screen.dart", 104, "SafeArea(") +
            ", Lyrics " + cite(A + "features/player/lyrics_screen.dart", 196, "SafeArea(") + ", the sheets " + cite(A + "features/player/sleep_timer_sheet.dart", 61, "SafeArea(") + ")."))
s2.append(anchor("c-extras", "2.7 Crossfade, the widget, one loudness (COULD and SHOULD; designed to their constraints only)"))
s2.append(tbl(["Requirement", "Constraint read in the code", "Shape of the design", "Decided before code by"], [
    (rq("REQ-PLR-16") + " crossfade", "One gapless player over one list of sources (" + cite(A + "playback/just_audio_backend.dart", 17, "ConcatenatingAudioSource") + "); the engine’s window of two and the prepare-ahead assume it; the backend seam has one volume (" + cite(A + "playback/audio_backend.dart", 119, "Future<void> setVolume(double volume)") + ").",
     "A second player slot behind the same seam (" + prop("AudioBackend.crossfadeTo") + "): the next source starts on slot B while slot A’s volume falls; gapless stays the rule when the next song is the same album’s next track; Next, seek and a lost connection during a fade end the fade at once. The sleep timer’s fade is the precedent.",
     "A one-page decision (the card asks for it), then a spike measured on both emulators."),
    (rq("REQ-PLR-17") + " home-screen widget", "No widget code exists; the media session already publishes the song with its cover (" + cite(A + "playback/encore_audio_handler.dart", 234, "artUri: cover") + ") and the three buttons (" + cite(A + "playback/encore_audio_handler.dart", 255, "MediaControl.skipToPrevious", end=257) + ").",
     "An Android widget that reads the media session (no server call, no second player); its words for nothing playing, offline and never opened come from the drawings.", "The drawings (the card: drawn and approved before built)."),
    (rq("REQ-PLR-18") + " one loudness", "The gain is planned from tags (" + cite(A + "playback/replay_gain.dart", 33, "GainPlan planReplayGain({") + "), an untagged song gets 0 dB (" + cite(A + "playback/replay_gain.dart", 40, "double untaggedDb = 0") + "), a boost up to 9 dB (" + cite(A + "playback/replay_gain.dart", 41, "double maxBoostDb = 9") + "); the server has a column for loudness (" + cite(S + "migrations/0001_initial.sql", 65, "loudness_lufs") + ") that nothing measures (only the merge copies it: " + cite(S + "refmerge.py", 442, "loudness_lufs") + ").",
     "The server measures a kept file once (" + prop("keeper loudness errand") + ", ffmpeg’s EBU R128 meter, background pool) and serves " + prop("file.loudnessLufs") + "; the phone uses it where tags are missing. The player’s volume is only ever attenuation for gain and fades, never a second control the person sees.", "The first measurement of five rig songs (the card’s figure)."),
]))

# ------------------------------------------------------------------------------------------------ section 3
s3 = [anchor("d-lyrics", "3.1 Every table touched")]
s3.append(tbl(["Store", "Table", "Columns that matter (types, keys)", "Written by", "Read by", "Change"], [
    ("encore.db", "<code>playback_state</code> (" + cite(S + "migrations/0001_initial.sql", 116, "CREATE TABLE playback_state") + "; <code>active_since</code> " + cite(S + "migrations/0028_playback_active_since.sql", 2, "active_since") + ")", "person TEXT PK; ref TEXT; position_ms INT; queue TEXT (json, ≤ 2000 refs: " + cite(S + "playback.py", 20, "MAX_QUEUE = 2000") + "); idx; shuffle; repeat; playing; active_device; active_since; rev; updated_at", "PUT playback, claim", "GET playback, the live event", "none"),
    ("encore.db", "<code>song_file</code> (" + cite(S + "migrations/0001_initial.sql", 58, "CREATE TABLE song_file") + ")", "ref → song_ref; navidrome_song_id TEXT (indexed, migration 0017); loudness_lufs REAL (unused); preferred INT", "the keeper, the library link", "the audio route, the proposed lyrics service", "none (loudness written later, REQ-PLR-18)"),
    ("encore.db", prop("lyrics"), "ref TEXT PK (no foreign key, like <code>ref_recheck</code>); kind TEXT CHECK synced | plain | instrumental | none; body TEXT (synced: json [{ms, text}]; plain: the text); source TEXT file | lrclib | NULL; file_id TEXT (the music server’s id the file answer came from); fetched_at INT; retry_at INT NULL; misses INT DEFAULT 0", "the lyrics service", "the lyrics route", "NEW, step M1"),
    ("phone (drift)", "<code>tracks</code> (" + cite(A + "data/db/tables.dart", 104, "class Tracks extends Table") + ")", "(serverId, id) PK; id = the ref id for an Encore server (" + cite(A + "data/db/tables.dart", 155, "BoolColumn get isRef") + "); fileId TEXT NULL (" + cite(A + "data/db/tables.dart", 159, "TextColumn get fileId") + "); rg* gains (" + cite(A + "data/db/tables.dart", 129, "rgTrackGain") + "); audioKey", "the files feed (" + cite(A + "data/encore/encore_writer.dart", 87, "Future<void> upsertRefs(") + ")", "the resolver, lyrics, gain", "none; the writer also clears a song’s lyrics when its file changes (step M4)"),
    ("phone (drift)", "<code>lyrics</code> (" + cite(A + "data/db/tables.dart", 343, "class Lyrics extends Table") + ")", "(serverId, trackId) PK (" + cite(A + "data/db/tables.dart", 356, "{serverId, trackId}") + "); kind TEXT (the comment says synced | plain, " + cite(A + "data/db/tables.dart", 348, "`synced` | `plain`") + ", the code also writes none); body; source; offsetMs; fetchedAtMs", "the lyrics repository", "Now playing, Lyrics", "step M3: + retryAtMs; the wrong none rows purged"),
    ("phone (drift)", "<code>sync_state</code>, keys <code>playback.state</code>, <code>playback.progress</code>, <code>playback.remoteRevision</code> (" + doc(D33, "PB-30, PB-32") + ")", "(serverId, key) PK; value TEXT", "the engine, the sync", "restore at start", "none; a value that cannot be read is discarded whatever the error (2.3)"),
]))
s3.append(h3("3.2 Migration steps, each with its rollback and what an older app sees"))
s3.append(tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1 · server", cite(S + "migrations/0030_lyrics.sql", 6, "CREATE TABLE lyrics (") + ": <code>CREATE TABLE lyrics (...)</code> as above. The branch’s " + branch(BR, S + "migrations/0009_lyrics.sql") +
     " cannot be used as it is: its number is taken on main by " + cite(S + "migrations/0009_saved_album_ref.sql") + ".",
     "Restore the pre-update backup with the old image: an older server refuses a database that ran a step it does not know, before it reads anything (" + doc(D18, "§1") + "). Rehearsed on a copy, never on VM 108.", "Sees nothing: the table is read only by the new route."),
    ("M2 · server", "No schema: the janitor lists <code>lyrics.ref</code> among the names that keep no song alive (" + cite(S + "ref_janitor.py", 108, "NOT_POINTERS") + ") and deletes the row of a song it retires, as it does for " +
     cite(S + "ref_janitor.py", 201, "DELETE FROM ref_recheck") + "; the merge deletes the row of the song merged away. The schema test that lists every column naming a song (" +
     cite(T + "test_ref_janitor.py", 545, "NOT_POINTERS") + ") fails until this is done.", "Code only: the previous image.", "Nothing."),
    ("M3 · phone, drift v13", cite(A + "data/db/app_database.dart", 49, "schemaVersion => 12") + ": <code>ALTER TABLE lyrics ADD COLUMN retry_at_ms INTEGER NULL</code>; then <code>DELETE FROM lyrics WHERE kind = 'none'</code> (the wrong “none” answers kept under <code>sr_</code> ids; a real none is asked again once). Today the schema is 11 (" + cite(A + "data/db/app_database.dart", 49, "schemaVersion => 12") + "); a case in " + cite("app/test/data/db/migration_test.dart") + ".",
     "None on the phone (Android refuses an older build over a newer one without removing the app and its downloads). The way back is the server: without the feature word the app uses the slice-2 path.", "An older app keeps its v11 table; it never meets v12."),
    ("M4 · phone, no schema", "When the files feed changes a song’s <code>fileId</code> or <code>audioKey</code>, " + prop("EncoreWriter.upsertRefs clears lyrics") + " deletes that song’s lyrics row in the same transaction (one SELECT of the old values per page of at most 500).", "The previous build.", "Nothing."),
]))
s3.append(p("<b>What is never stored:</b> no person, no address and no device in the lyrics table (a song’s lyrics are the same for everybody); nothing about a failed start leaves the phone except what the person sends from Diagnostics."))

# ------------------------------------------------------------------------------------------------ section 4
s4 = [anchor("i-lyrics", "4.1 Routes")]
s4.append(p("The error shape is the one of " + cite(S + "errors.py", 55, "def body(self, request_id") + ": <code>{error: {code, message, retryable, retryAfterMs, details, requestId}}</code>; the sentence below is the one the person sees."))
s4.append(tbl(["Route", "Request → answer", "Errors (code: the sentence)", "Who may call", "Repeat safe"], [
    ("<code>GET /encore/api/v1/refs/{sr}/stream-url</code> (" + cite(S + "routes/keep.py", 152, "/refs/{ref_id}/stream-url") + ")", "→ <code>{url, expiresAt}</code>; url = <code>/encore/stream/{sr}?p&amp;e&amp;sig</code>, 6 h; an old id signs its survivor",
     "401 unauthorized: “Sign in again.” · 404 not_found: “That song is not known to this server.”", "a signed-in person", "yes (a read; a new signature each time)"),
    ("<code>GET|HEAD /encore/stream/{sr}?p&amp;e&amp;sig[&amp;maxBitRate&amp;format&amp;estimateContentLength]</code> (" + cite(S + "routes/media.py", 76, "def stream(ref_id: str") + ")", "Range → the audio, passed on as it arrives",
     "401 unauthorized: “This song address has expired. Ask the app to play it again.” (" + cite(S + "routes/media.py", 90, "This song address has expired") + ") · 400 validation: “That is not a quality this server offers.”, “That is not an audio format this server offers.” · 502 source_unreachable: “This server cannot fetch songs from YouTube.” (YouTube switched off) · a refusal of the source keeps <b>the source’s own sentence</b> under the mapped code (" + cite(S + "routes/media.py", 65, "def _stream_error") + "): 404 song_unavailable with reason not_found | removed | age_restricted; 503 source_busy with retryAfterMs; 504 upstream_timeout; 502 source_unreachable",
     "whoever holds the address, while the person it names may still listen", "yes"),
    ("<code>POST /encore/api/v1/refs/prepare</code> (" + cite(S + "routes/refs.py", 40, "/refs/prepare") + ")", "<code>{ids: 1..3}</code> → <code>{accepted}</code> at once; the work is background", "400 validation: “Send between 1 and 3 songs.”", "a signed-in person", "yes"),
    ("<code>POST /encore/api/v1/refs/lookup</code> (" + cite(S + "routes/refs.py", 58, "/refs/lookup") + ")", "<code>{ids: 1..100}</code> → <code>{items}</code> (the saved queue drawn again)", "400 validation: “Send between 1 and 100 song ids.”", "a signed-in person", "yes"),
    ("<code>GET</code> / <code>PUT /encore/api/v1/playback</code> (" + cite(S + "routes/playback.py", 31, '"/playback"') + ")", "PUT <code>{rev, ref?, queue?, positionMs?, index?, shuffle?, repeat?, playing?, context?}</code> → <code>{state}</code>",
     "409 conflict: “That changed on another device. Here is how it is now.” (details: state, serverTime) · 400 validation: “Say which revision of the playback state this is based on (rev).”, “The song must be a song ref.”, “The queue is a list of up to 2000 song refs.”, “The position, the index or the repeat mode is not valid.”, “The context is a short text.” (" + cite(S + "playback.py", 74, "Say which revision") + " to " + cite(S + "playback.py", 106, "The context is a short text.") + ")", "a signed-in person", "GET yes; PUT only with the same rev"),
    ("<code>POST /encore/api/v1/playback/claim</code> (" + cite(S + "routes/playback.py", 48, "/playback/claim") + ")", "<code>{startedAgoMs?}</code> → <code>{state, claimed}</code>", "400 validation: “Only a signed-in device can take over playback.”, “startedAgoMs is the number of milliseconds since the person started this listening.”", "a signed-in DEVICE", "yes (the newest start wins)"),
    ("<code>GET /rest/getLyricsBySongId</code> through the gateway (" + cite(S + "gateway.py", 224, 'where == "/rest"') + "), the app’s call " + cite(A + "data/api/opensubsonic/opensubsonic_client.dart", 495, "getLyricsBySongId(String id)"), "today’s path; slice 2 sends the music server’s id; slice 4 stops using it on a server that lists <code>lyrics</code>",
     "the music server’s own codes (70: not found)", "a music-server login", "yes"),
    (prop("GET /encore/api/v1/refs/{sr}/lyrics[?refresh=1]"), "→ <code>{kind: synced|plain|instrumental|none, lines?: [{ms, text}], text?, source: file|lrclib|null, retryAfterMs?, serverTime}</code>; <code>refresh</code> is passed on at most once a minute per song (else the record is answered)",
     "401 unauthorized: “Sign in again.” (a revoked device: “This device is not signed in any more. Sign in again.”) · 404 not_found: “That song is not known to this server.” · 502 source_unreachable with its OWN sentence, “The lyrics service did not answer. Try again in a moment.” (the default sentence names YouTube: " + cite(S + "errors.py", 22, '"source_unreachable"') + ")",
     "a signed-in person, as a device (Bearer)", "yes (a read)"),
    ("<code>GET /encore/api/v1/info</code>", "<code>features[]</code> + " + prop("lyrics"), "—", "anyone", "yes"),
]))
s4.append(h3("4.2 The live channel"))
s4.append(tbl(["Message", "Direction", "When", "Change"], [
    ("<code>playback.changed {state}</code>", "server → the person’s other devices", "after a PUT and a claim that took the lease (" + cite(S + "routes/playback.py", 62, '"playback.changed"') + ")", "none"),
    ("<code>device.takeover {by, name}</code>", "server → the device that lost the lease", "a claim (" + cite(S + "routes/playback.py", 64, '"device.takeover"') + ")", "none"),
    ("<code>hello</code>, <code>ping</code>", "server → device", "after auth; every 25 s (" + cite(S + "routes/live.py", 126, '"ping"') + ")", "none"),
    ("(none for lyrics)", "—", "lyrics are pulled and cached; nothing about them is pushed", "none: the design adds no message"),
]))
s4.append(h3("4.3 Calls to the outside (made by the server only; ADR-R38)"))
s4.append(tbl(["Service", "What is asked", "What leaves the house", "As built → designed"], [
    ("YouTube", "search, extract, bytes (" + cite(S + "sources/youtube/stream.py", 133, "info_ttl_s") + ")", "the song’s description; the Host’s address", "unchanged"),
    ("The music server (inside the house)", "<code>stream.view</code> (" + cite(S + "navidrome.py", 65, "def open_stream(") + "), " + prop("getLyricsBySongId by the server") + "", "nothing leaves the house", "lyrics: phone through the gateway → server as its own account"),
    ("LRCLIB", "<code>/api/get</code> then <code>/api/search</code>: artist, title, album, length", "those four values and the Host’s address; never a person, a device, a ref id", "phone → server, only while the add-on runs"),
]))

# ------------------------------------------------------------------------------------------------ section 5
q_play = seq2("tdp2", "Tap to sound for a song that is not downloaded", ["Player (engine)", "StreamAddresses", "Encore server", "Music server", "YouTube"], [
    ("self", 0, "resolve: no direct address, no file|on the phone (DefaultSourceResolver)"),
    ("m", 0, 1, "forRef(sr)"),
    ("alt", "an address with more than 10 min left is kept"),
    ("m", 1, 0, "that address (no round trip)", True),
    ("else", "else"),
    ("m", 1, 2, "GET refs/{sr}/stream-url"),
    ("m", 2, 1, "{url, expiresAt} (6 h)", True),
    ("end",),
    ("m", 0, 2, "GET /encore/stream/{sr}?p&e&sig  (Range)"),
    ("alt", "the server keeps a file of the song"),
    ("m", 2, 3, "stream.view as its own account (Range)"),
    ("m", 3, 2, "audio bytes", True),
    ("else", "no file: YouTube (address kept 3000 s, else search + extract)"),
    ("m", 2, 4, "the stream"),
    ("m", 4, 2, "audio bytes", True),
    ("end",),
    ("m", 2, 0, "the bytes, as they arrive", True),
    ("alt", "failure: no network, or the server does not answer"),
    ("x", 0, 2, "ServerNotAnswering"),
    ("self", 0, "a tap: refused in words (PB-F5); a song|that was playing waits, asked again (PB-F7)"),
    ("else", "the server refuses the song"),
    ("m", 2, 0, "404 song_unavailable / 503 source_busy / 504 / 502", True),
    ("self", 0, "asked why once (PB-F11): final → next song;|else one quiet retry, then next (PB-25)"),
    ("else", "the address expired (paused for more than 6 h)"),
    ("m", 2, 0, "401 This song address has expired.", True),
    ("self", 0, "proposed: forget the address, ask a new one|on the quiet retry (G-2)"),
    ("end",),
])
q_lyrics_now = seq2("tdp3", "Lyrics today (the fault F1, F2)", ["Lyrics card", "LyricsRepository", "Gateway (Encore)", "Music server", "LRCLIB"], [
    ("m", 0, 1, "load(trackId = sr_…)"),
    ("self", 1, "a cached none younger than a day → none"),
    ("m", 1, 2, "/rest/getLyricsBySongId?id=sr_… (music-server login)"),
    ("m", 2, 3, "passed on unchanged"),
    ("x", 3, 2, "error 70: data not found"),
    ("m", 2, 1, "error 70", True),
    ("m", 1, 4, "from the phone: get, then search"),
    ("alt", "LRCLIB knows the song"),
    ("m", 4, 1, "lines", True),
    ("else", "it does not"),
    ("m", 4, 1, "nothing", True),
    ("self", 1, "store none, believed for a day"),
    ("end",),
    ("m", 1, 0, "lines, or No lyrics for this song", True),
])
q_lyrics_new = seq2("tdp4", "Lyrics, designed", ["Lyrics card / screen", "LyricsRepository", "Encore server: lyrics", "Music server", "LRCLIB"], [
    ("m", 0, 1, "load(sr)"),
    ("alt", "a fresh answer is on the phone"),
    ("m", 1, 0, "cached lines (no round trip)", True),
    ("else", "else"),
    ("m", 1, 2, "GET refs/{sr}/lyrics  (Bearer)"),
    ("alt", "the record is fresh and its file did not change"),
    ("m", 2, 1, "{kind, lines | text, source, retryAfterMs}", True),
    ("else", "due: the song's own file first"),
    ("m", 2, 3, "getLyricsBySongId(navidrome_song_id), own account"),
    ("m", 3, 2, "structured lines (.lrc next to it, or embedded)", True),
    ("alt", "the file has none, and the add-on lyrics runs"),
    ("m", 2, 4, "get / search: artist, title, album, length"),
    ("m", 4, 2, "synced, plain or nothing", True),
    ("else", "LRCLIB does not answer (10 s)"),
    ("x", 2, 4, "timeout or refusal"),
    ("self", 2, "not a miss: keep the old record; none kept → 502"),
    ("end",),
    ("self", 2, "store the record (source, file_id, retry_at)"),
    ("m", 2, 1, "the answer", True),
    ("end",),
    ("self", 1, "store it for offline (retryAtMs for a none)"),
    ("m", 1, 0, "lines, or the none state", True),
    ("end",),
    ("alt", "the server is away, or the phone is offline"),
    ("m", 1, 0, "what is cached, else the offline state of S-32", True),
    ("else", "the server does not list the word lyrics (older server)"),
    ("m", 1, 3, "slice-2 path: getLyricsBySongId(fileId) via the gateway"),
    ("end",),
])
q_start = seq2("tdp5", "The player's start, designed", ["App start", "PlayerStart (proposed)", "Phone database", "Engine", "Media session"], [
    ("m", 0, 1, "start (the first frame is not held)"),
    ("m", 1, 2, "the profile in use"),
    ("m", 2, 1, "server id", True),
    ("m", 1, 3, "build the engine; restore the saved queue"),
    ("alt", "restore throws (a damaged saved queue)"),
    ("self", 3, "discard it, log it, start empty"),
    ("end",),
    ("m", 1, 4, "start the session; attach it when it is there"),
    ("alt", "a stage throws (database, engine)"),
    ("self", 1, "wait 1 s, try again; 3 tries; each logged|with its stage"),
    ("else", "the third try failed"),
    ("m", 1, 0, "failed(stage): card PL-1 / PL-2, Try again, Details", True),
    ("else", "only the media session failed"),
    ("x", 1, 4, "session did not start"),
    ("m", 1, 0, "readyWithoutSession: music plays while Encore is open", True),
    ("end",),
    ("m", 1, 0, "ready", True),
])
q_claim = seq2("tdp6", "One device at a time, and a stale write", ["Phone A (plays)", "Encore server", "Phone B"], [
    ("m", 2, 1, "POST playback/claim {startedAgoMs: 0}"),
    ("alt", "B's start is the newest"),
    ("m", 1, 2, "{state, claimed: true}", True),
    ("m", 1, 0, "device.takeover {by, name}  (live)", True),
    ("self", 0, "pauses: Playing on <B>, with Play here"),
    ("else", "the same, but A's live channel is down"),
    ("self", 0, "while it sounds, A reads GET playback every 5 s|(rule 8a) and takes a takeover from the answer"),
    ("else", "A's start is newer (B resumed by itself)"),
    ("m", 1, 2, "{state, claimed: false}", True),
    ("end",),
    ("m", 2, 1, "PUT playback {rev, ref, queue, positionMs}"),
    ("alt", "rev is stale"),
    ("m", 1, 2, "409 conflict {state, serverTime}", True),
    ("self", 2, "the newer snapshot wins|(the marker rule, docs/17 §5)"),
    ("end",),
    ("m", 1, 0, "playback.changed {state}", True),
])
s4.append(p("A walk finding changes two of these as built (the SRC page, 2.6, " + rq("REQ-SRC-05") + "): with no source of songs on, the stream of a song the server does not keep answers 404 <code>song_unavailable</code> with the reason no_source, not retryable, instead of 502 <code>source_unreachable</code>; and the failure rule becomes: a refusal in words is never retried, a tapped or server-wide one stops at once, and two failures in a row stop instead of three. The rows above and Diagram P-2 show the code as built until that slice lands."))
s5 = [anchor("q-play", "5.1 Tap to sound (built), with its failure paths")]
s5.append(fig("dg-plr-play", "Diagram P-2 · Tap to sound for a song that is not downloaded", q_play,
              "The engine asks for a signed address (kept on the phone for most of six hours), then plays it; the server serves its own file or YouTube’s bytes. The frames below are the failure paths of "
              + "the failure matrix: no network or a silent server (the song waits, nothing is skipped), a refusal (asked why once), an expired address (the proposal: ask a new one)."))
s5.append(anchor("q-lyrics-now", "5.2 Lyrics today"))
s5.append(fig("dg-plr-lyrics-now", "Diagram P-3 · Lyrics today", q_lyrics_now,
              "The phone asks the music server with an id it does not know, gets “not found”, asks LRCLIB itself, and keeps a “none” for a day when LRCLIB has nothing: a song with its own lyrics file shows none."))
s5.append(anchor("q-lyrics-new", "5.3 Lyrics, designed"))
s5.append(fig("dg-plr-lyrics-new", "Diagram P-4 · Lyrics, designed", q_lyrics_new,
              "The phone asks only its server. The server reads the song’s own file first, then (if the Host allows it) LRCLIB once for everybody, and keeps the answer. A failed outside look is not "
              + "remembered as “none”. Offline, the phone shows what it kept; an older server is asked the old way with the right id."))
s5.append(anchor("q-start", "5.4 The player’s start, designed"))
s5.append(fig("dg-plr-start", "Diagram P-5 · The player’s start", q_start,
              "The start reads the profile, builds the engine and restores the queue; the media session is attached when it is ready instead of holding everything up. A failed stage is tried again "
              + "twice; after the third failure the person sees one sentence and Try again. If only the lock-screen part failed, the music still plays."))
s5.append(anchor("q-claim", "5.5 One device at a time (built)"))
s5.append(fig("dg-plr-claim", "Diagram P-6 · One device at a time, and a stale write", q_claim,
              "The newest start wins the music; the device that loses it is told and shows Play here. A write based on an old revision is refused with the current state, so two devices never overwrite each other. A phone whose live channel is down reads the state every 5 s while it sounds (" + cite(A + "app/playback_sync.dart", 135, "final Duration deafAsk") + ")."))
s5.append(p("<b>Another server answers</b> (an address that is not the person’s server): the phone only sends a login or a token to an address that proved the server’s key (" +
            cite(A + "app/playback_providers.dart", 122, "isVerified") + ", ADR-R40); until then the tap waits a round trip and, when nothing proves itself, the song is not tried (" +
            cite(A + "playback/source_resolver.dart", 21, "class ServerNotAnswering") + "). The lyrics call goes through the same session, so it inherits the rule."))

# ------------------------------------------------------------------------------------------------ section 6
m_start = sm("tdp7", "The player's start (proposed)", 940, 330, {
    "starting": (40, 110, 150, 60, "starting", "stages: database, engine,|restore, session", "b b-info"),
    "retrying": (330, 20, 170, 50, "retrying (n of 3)", "1 s between tries", "b b-warn"),
    "failed": (650, 20, 170, 50, "failed (stage)", "card PL-1 / PL-2", "b b-bad"),
    "nosession": (330, 200, 180, 56, "ready without session", "music plays while open;|no lock-screen controls", "b b-warn"),
    "ready": (650, 200, 170, 56, "ready", "", "b b-acc"),
}, [
    ("starting", "t-30", "retrying", "l", "a stage throws", {"via": [(85, 45)], "at": (200, 38)}),
    ("retrying", "b-40", "starting", "r-12", "after 1 s, if n < 3", {"via": [(375, 128)], "at": (282, 121)}),
    ("retrying", "r", "failed", "l", "the third failure", {"at": (575, 38)}),
    ("failed", "b", "starting", "r+12", "Try again (or a new launch)", {"via": [(735, 152)], "at": (560, 146)}),
    ("starting", "b", "nosession", "l", "only the session failed", {"via": [(115, 228)], "at": (222, 221)}),
    ("starting", "b-50", "ready", "b", "every stage done", {"via": [(65, 285), (735, 285)], "at": (400, 279)}),
    ("nosession", "r", "ready", "l", "the session attached later", {"dashed": True, "at": (580, 221)}),
], [(470, 318, "A new state: no row of docs/33 covers it. Proposed row PB-46, “the player did not start”, for docs/33 section 3, with this machine.")])
m_lyrics = sm("tdp8", "A song's lyrics record on the server (proposed)", 940, 340, {
    "norecord": (30, 150, 130, 46, "no record", "", "b"),
    "asking": (240, 150, 170, 46, "asking", "the file, then LRCLIB", "b b-info"),
    "synced": (560, 40, 160, 40, "synced", "found with times", "b b-acc"),
    "plain": (560, 110, 160, 40, "plain", "found, text only", "b b-acc"),
    "instr": (560, 180, 160, 40, "instrumental", "marked so", "b b-acc"),
    "none": (560, 250, 160, 46, "none", "found nowhere; retry_at", "b b-warn"),
}, [
    ("norecord", "r", "asking", "l", "a client asks", {"at": (200, 166)}),
    ("asking", "r-14", "synced", "l", "", {"via": [(500, 159), (500, 60)]}),
    ("asking", "r-4", "plain", "l", "", {"via": [(510, 169), (510, 130)]}),
    ("asking", "r+6", "instr", "l", "", {"via": [(520, 179), (520, 200)]}),
    ("asking", "r+16", "none", "l", "", {"via": [(490, 189), (490, 273)]}),
    ("none", "b", "asking", "b+30", "retry_at passed (1 h, 6 h, 1 day, 7 days)", {"via": [(640, 318), (355, 318)], "at": (500, 312)}),
    ("synced", "t", "asking", "t", "the song’s file changed (any record), or a plain one is 14 days old", {"via": [(640, 18), (325, 18)], "at": (482, 12), "dashed": True}),
    ("asking", "b-40", "norecord", "b", "LRCLIB failed and nothing was kept: 502, no record", {"via": [(285, 236), (95, 236)], "at": (190, 252), "dashed": True}),
], [(830, 130, "A record also goes back|to asking when the song’s|preferred file is another one|(its file_id differs).", "nt"),
    (830, 220, "The phone keeps what it|was told and asks again|after retryAfterMs.", "nt")])
m_player = sm("tdp9", "The player's states (docs/33 section 3)", 940, 390, {
    "notstarted": (20, 40, 150, 50, "did not start", "PB-46 (proposed)", "b b-bad"),
    "noq": (20, 160, 120, 44, "no queue", "PB-20", "b"),
    "loading": (220, 160, 120, 44, "loading", "PB-21", "b b-info"),
    "playing": (440, 160, 120, 44, "playing", "PB-22", "b b-acc"),
    "waiting": (700, 50, 150, 44, "waiting", "PB-23, PB-F7", "b b-warn"),
    "failed": (700, 160, 150, 44, "a song failed", "PB-25", "b b-bad"),
    "paused": (440, 280, 120, 44, "paused", "PB-24", "b"),
    "ended": (700, 280, 150, 44, "the queue ended", "PB-26", "b"),
}, [
    ("notstarted", "b", "noq", "t", "Try again", {"dashed": True, "at": (102, 130), "anchor": "start"}),
    ("noq", "r", "loading", "l", "a tap", {"at": (180, 176)}),
    ("loading", "r", "playing", "l", "the audio runs", {"at": (390, 176)}),
    ("playing", "b-20", "paused", "t-20", "pause, a call", {"at": (474, 246), "anchor": "end"}),
    ("paused", "t+20", "playing", "b+20", "Play", {"at": (526, 246), "anchor": "start"}),
    ("playing", "t", "waiting", "l", "the network or the server gone", {"via": [(500, 72)], "at": (600, 66)}),
    ("waiting", "t", "loading", "t", "back: carries on", {"via": [(775, 24), (280, 24)], "at": (530, 18)}),
    ("playing", "r-8", "failed", "l-8", "an error, network up", {"at": (630, 168)}),
    ("playing", "r+14", "ended", "l", "the last song ends", {"via": [(640, 196), (640, 302)], "at": (646, 260), "anchor": "start"}),
    ("ended", "b", "loading", "b+0", "Play: from the top", {"via": [(775, 345), (280, 345)], "at": (530, 340)}),
    ("failed", "r", "loading", "b-40", "a quiet retry, or the next song", {"via": [(880, 182), (880, 370), (240, 370)], "at": (560, 365)}),
])
s6 = [anchor("m-start", "6.1 The player’s start (new)")]
s6.append(fig("dg-plr-sm-start", "Diagram P-7 · The player’s start", m_start,
              "Starting either ends ready, or tries again up to three times and then shows the failure with Try again; when only the lock-screen part failed, the music plays anyway and the lock screen "
              + "joins later if it can. No row of the playback state table covers this today; it is proposed as PB-46."))
s6.append(anchor("m-lyrics", "6.2 A song’s lyrics record (new, server)"))
s6.append(fig("dg-plr-sm-lyrics", "Diagram P-8 · A song’s lyrics record", m_lyrics,
              "A record is asked for, found (synced, plain, instrumental) or not (none, asked again on a growing pause). A plain answer is looked at again after two weeks; a change of the song’s "
              + "file sends it back to asking. A failed outside look leaves no record, so it is never mistaken for “none”. The phone’s states are those of S-32 (" + rq("REQ-PLR-06") + ")."))
s6.append(anchor("m-player", "6.3 The player’s states (built; the rows of docs/33)"))
s6.append(fig("dg-plr-sm-player", "Diagram P-9 · The player’s states", m_player,
              "The engine’s states as " + doc(D33, "§3") + " writes them, with the proposed “did not start” beside them. Every arrow is a row of " + doc(D33, "§3 and §4") + " with its test; none changes in this design."))

# ------------------------------------------------------------------------------------------------ section 7
s7 = [tbl(["Question", "Answer in this design"], [
    ("Who may do what", "Every route of section 4 is a signed-in person’s (a member or the Host); the claim is a signed-in DEVICE’s. A Jam guest seat and a remote friend reach none of them (" + doc(D21, "§1") + "). The Host gets no extra right: lyrics and playback are not admin routes."),
    ("Device keys (" + rq("REQ-SRV-15") + ")", "The new lyrics route is called as the device (Bearer token: " + cite(A + "data/encore/encore_api.dart", 294, "'Authorization': 'Bearer $token'") + "), never with the music server’s login in the address as ordinary calls still are today (" + cite(A + "data/encore/encore_api.dart", 66, "..._auth()") + "). The server accepts both kinds of login (" + cite(S + "routes/common.py", 150, "bearer_token(") + ", " + cite(S + "routes/common.py", 185, "subsonic_credentials(") + "); this route adds no new use of the second."),
    ("Signed audio", "An address names the person and an end time and is signed by the server’s key (" + cite(S + "auth.py", 402, "def sign_stream(") + "); a person who is removed or locked stops listening at the next request (" + cite(S + "auth.py", 332, "def person_may_listen") + ")."),
    ("Addresses (the P3-34 convention, " + rq("REQ-NFR-30") + ")", "Nothing here stores a phone’s, a visitor’s or a public address, nor a prefix or a hash of one. LRCLIB sees the Host’s address (as YouTube does); before this design it saw every phone’s."),
    ("What is logged", "The access log writes the route’s pattern, never the address asked (" + cite(S + "request_id.py", 7, "never the address as it was asked") + "). The lyrics service logs the ref id and the outcome (found in the file, found outside, none, failed), <b>never a title or an artist</b>: the Host never sees what members listen to (" + doc(D21, "§2") + "). A failed start is logged on the phone with its stage and error; Diagnostics shows it and never a password (" + rq("REQ-NFR-34") + ")."),
    ("The add-on switch", "Off: no lyrics request leaves the house, from the server or from the phone (" + rq("REQ-PLR-15") + "); the songs’ own files are still read (they leave nothing outside)."),
])]

# ------------------------------------------------------------------------------------------------ section 8
s8 = [p("Classes and numbers from " + rq("REQ-NFR-18") + " (I instant ≤ 100 ms; L on the phone ≤ 1 s; S asks the server: 2 s at home, 4 s away, a skeleton after 300 ms, a sentence after 10 s; J a long job) "
        "and the rows " + rq("REQ-NFR-04") + " to " + rq("REQ-NFR-09") + ". Measured values are those the rows already hold; nothing new was measured for this page.")]
s8.append(tbl(["Operation", "Class and budget", "Where the time goes", "Measured today"], [
    ("Tap → sound, a song the server keeps", "S · " + rq("REQ-NFR-04") + ": ≤ 0.7 s home, 1.5 s away, 3 s hard", "a kept address (0 round trips) or one round trip for stream-url; the server opens the file as its own account; the player’s first buffer", "349 ms median, 553 ms worst (12 taps, Android 10 emulator, server on the same PC)"),
    ("Tap → sound, a song not on the server", "S/J · " + rq("REQ-NFR-05") + ": ≤ 2 s p50, 4 s p95, 10 s hard", "YouTube search 0.5–2 s + extraction 1.3–2.5 s (" + doc(D04, "§4") + "), then bytes", "server first bytes 2.4–2.6 s; phone side not measured"),
    ("Next to a song made ready", "S · " + rq("REQ-NFR-06") + ": ≤ 1 s, 3 s hard", "the address kept 3000 s on the server; prepared when the current song is audible", "1.5 s in a Jam"),
    ("Lyrics card filled", "L · " + rq("REQ-PLR-14") + ": ≤ 1 s on opening", "the card asks for it the first time too: one round trip to the server, which reads the song’s file through the music server inside the house; usually a cache hit afterwards (prefetched for the playing and the next song). LRCLIB is asked only when the file has none, and that song is outside the 1 s (the server waits up to 10 s for it)", "not measured; the screen gives up after 12 s today (" + cite(A + "features/player/lyrics_screen.dart", 24, "Duration(seconds: 12)") + "), proposed 10 s (Decided for you)"),
    ("The player’s start", "L · the screens are never held and never empty without a reason (" + rq("REQ-NFR-03") + ", " + rq("REQ-NFR-14") + "); a failure is shown after at most three tries", "3 × (stage time + 1 s); the media session no longer on the path", "not measured"),
    ("Try again (start)", "L · ≤ 1 s plus the stages", "the stages again", "—"),
    ("Another device stops", "S · " + rq("REQ-NFR-09") + ": ≤ 2 s, 5 s hard", "a claim, then the live event", "emulator checks (evidence e10); never walked on two real phones"),
    ("Resume elsewhere", "S · " + rq("REQ-NFR-08") + ": within 1 s of the paused place", "the state written on pause; read at start and on return", "emulator checks (e10); the two-device walk J-09 has no record yet"),
]))

# ------------------------------------------------------------------------------------------------ section 9
s9 = [ul([
    "<b>Audio:</b> a browser’s <code>&lt;audio&gt;</code> plays the same signed <code>/encore/stream/{sr}</code> address with Range; it needs no header, which is why the address is signed (" + doc(D17, "§1") + "). Quality is the same query values.",
    "<b>Made ready ahead:</b> the same <code>POST refs/prepare</code>; a Jam needs none (the server prepares the songs that follow itself: " + cite(S + "routes/jam.py", 72, "prepare.ask(") + ").",
    "<b>Lyrics:</b> the same <code>GET refs/{sr}/lyrics</code> with the device token; the browser follows <code>lines[].ms</code> against the element’s <code>currentTime</code>. This is why the parsing of LRC files moves to the server: a browser could not ask LRCLIB the way the phone does today, and should not.",
    "<b>The one device that plays:</b> the same claim, state and live messages; a browser tab is a device (login with <code>deviceKind</code>).",
    "<b>A start that failed:</b> the rule (a sentence and a way forward, never “close and open again”) is the client’s duty; a browser’s media element reports its own error, and the same words apply. The server has nothing phone-only here.",
    "<b>What a browser does itself:</b> gapless and crossfade (Web Audio), the lock screen (the Media Session API), the equalizer (filters). Loudness: the same <code>file.loudnessLufs</code> once the server serves it. A home-screen widget has no browser equivalent.",
    "<b>Same origin:</b> a browser client is served by the Encore server itself (" + rq("REQ-CLT-02") + "), so no cross-origin rule is needed for any of these calls.",
])]

# ------------------------------------------------------------------------------------------------ section 10
s10 = [anchor("t-plr", "10.1 Each test case, its level and its file")]
s10.append(tbl(["Test", "Proves", "Level", "File (existing or proposed)"], [
    ("TC-PLR-01", rq("REQ-PLR-01"), "widget test with the start made to fail; a source search (inspection) for “close the app”; a walk", cite("app/test/features/deferred_playback_facade_test.dart") + " (new cases); a rule in " + cite("app/test/architecture_test.dart")),
    ("TC-PLR-02", rq("REQ-PLR-02"), "unit: a start that fails twice, then three times; a media session that fails alone; Try again; three log entries", prop("app/test/features/player_start_test.dart") + "; must be shown RED on " + code_commit().split(" ")[0] + " first"),
    ("TC-PLR-03", rq("REQ-PLR-03"), "integration: H1 a database whose first query throws, H2 no profile marked in use, H3 a first sync not finished: the library still shows its songs, or says why in its own place", prop("app/test/app/start_with_broken_database_test.dart") + "; then a reproduction on a COPY of the owner’s data (never VM 108)"),
    ("TC-PLR-04, 05, 12, 13", rq("REQ-PLR-04") + ", " + rq("REQ-PLR-05") + ", " + rq("REQ-PLR-12") + ", " + rq("REQ-PLR-13"), "existing widget and golden tests + the failure card in both screens + a walk", cite("app/test/features/mini_player_theme_test.dart") + ", " + cite("app/test/features/now_playing_layout_test.dart") + ", " + cite("app/test/playback/audio_handler_test.dart")),
    ("TC-PLR-06", rq("REQ-PLR-06"), "existing tests of the states", cite("app/test/features/lyrics_deadline_test.dart") + ", " + cite("app/test/features/lyrics_controls_test.dart")),
    ("TC-PLR-07", rq("REQ-PLR-07"), "existing", cite("app/test/features/queue_sleep_test.dart") + ", " + cite(T + "test_prepare.py")),
    ("TC-PLR-10", rq("REQ-PLR-10"), "existing + copy review of the sheet", cite(A + "features/player/output_row.dart", 131, "Another phone or a browser")),
    ("TC-PLR-14", rq("REQ-PLR-14"), "unit: the id the repository sends (fileId for a kept song; the server route when listed); server: the file is read first, by its music-server id, and a file change re-asks; walk: the rig song with a sidecar file", cite("app/test/data/repos/lyrics_repository_test.dart") + " (new cases); " + cite(T + "test_lyrics.py", 1, "Lyrics on the server") + " (28 tests, plus the file cases); " + cite("docs/requirements/gen/rig/make_lyrics_song.py")),
    ("TC-PLR-15", rq("REQ-PLR-15"), "unit: the architecture rule with the LRCLIB entry removed from its baseline (at the trigger); server: add-on off asks nothing outside; walk: a traffic capture", cite("app/test/architecture_test.dart", 120, "'lib/data/api/lrclib_client.dart': 1") + "; " + cite(T + "test_lyrics.py", 1, "Lyrics on the server")),
    ("TC-PLR-16", rq("REQ-PLR-16"), "engine tests with a fake two-slot backend; an audio capture on both emulators", cite("app/test/playback/playback_engine_test.dart")),
    ("TC-PLR-17", rq("REQ-PLR-17"), "a walk on the new phone", "none in code (a walk record in docs/evidence)"),
    ("TC-PLR-18", rq("REQ-PLR-18"), "unit: the gain from a measured loudness; server: the errand writes loudness_lufs; a loudness measurement of five rig songs", cite("app/test/playback/replay_gain_test.dart") + ", " + prop(T + "test_loudness.py")),
    ("TC-NFR-22", rq("REQ-NFR-22"), "widget: the system-UI channel mocked, the mode found is put back on close; profile walks at text scale 2.0 with the three-button bar", prop("app/test/features/lyrics_system_ui_test.dart")),
]))

# ------------------------------------------------------------------------------------------------ section 11
s11 = [anchor("o-plr", "11.1 Slices, in order (known faults first; each one PR with its tests, red first)")]
s11.append(tbl(["#", "Slice", "Needs", "Compatibility", "How to switch back"], [
    ("0", "Proof tests only: TC-PLR-02 red on main, the three hypotheses of TC-PLR-03", "nothing", "—", "—"),
    ("1", "The player’s start (2.3): PlayerStart, three tries, the session no longer on the path, a damaged queue discarded, the card, Details; “close the app” gone", "slice 0 red", "phone only", "the previous build"),
    ("2", "Lyrics, phone, the id at the source: the music server is asked with <code>fileId</code> for a kept Encore song; drift v13 (M3) purges the wrong none rows", "—", "any server", "the previous build (the purge is harmless)"),
    ("3", "Lyrics, server: the service (file first), the route, M1, M2, the add-on switch, the feature word, the route table", "—", "an older app keeps its old path", "the add-on off stops outside asks; the image back with the backup (M1)"),
    ("4", "Lyrics, phone, on the server: the route when <code>lyrics</code> is listed, retryAtMs, M4; LRCLIB from the phone only when the word is missing", "slices 2, 3", "new app + old server: slice-2 path", "the server’s word: without it the phone falls back"),
    ("5", "The system bars (2.6)", "—", "phone only", "the previous build"),
    ("6", "<b>Stop-gap removal:</b> the phone’s LRCLIB client and its baseline entry go. <b>Trigger:</b> two app releases after a server that lists <code>lyrics</code> reached the owner’s server (" + doc(D17, "§1, Versions") + "). <b>Cost until then:</b> one outside client stays in the app. Reminder: the baseline line of the architecture test.", "slice 4 shipped twice", "a plain music server (no Encore) keeps only the files’ own lyrics afterwards", "—"),
    ("7+", "Devices (P4-07), crossfade, the widget, loudness: each after its decision page or drawing (2.5, 2.7)", "owner approval", "—", "—"),
]))
s11.append(p("Every server step is rehearsed on a copy with a backup and a snapshot before it reaches the owner’s server (" + rq("REQ-REL-07") + "); walks go to VM 109, never VM 108."))

# ------------------------------------------------------------------------------------------------ section 12
s12 = [anchor("r-plr", "12.1 Risks")]
s12.append(tbl(["#", "Risk", "What would prove it (or remove it)"], [
    ("R1", "audio_service may refuse a second start in the same process, so Try again could not bring the lock screen back.", "An integration test on both emulators where the first start throws (a builder that throws once) and the second is asked; if it is refused, <code>readyWithoutSession</code> is the answer until the next launch, and the card says so in words that do not ask to close the app."),
    ("R2", "The cause of “no songs” is none of H1 to H3.", "TC-PLR-03 on a copy of the owner’s data with the startup log kept; if none reproduces, the design keeps REQ-PLR-03 as an outcome rule and the search goes on (the card stays PARTIAL)."),
    ("R3", "The music server may answer embedded lyrics differently from a sidecar file (only a sidecar was measured).", "A rig song with lyrics embedded in its tags, asked by id as the server will ask."),
    ("R4", "LRCLIB may change or go; it is free and keyless today.", "Nothing to buy (D-86): with it gone, lyrics come from the files only and the add-on says so; the server is the one place to change."),
    ("R5", "Putting the system-bar mode back may fight Android 15’s enforced edge-to-edge.", "TC-NFR-22 on the Android 16 emulator in gesture mode and on the Android 10 one in three-button mode."),
    ("R6", "A crossfade needs two players, which the gapless window and the prepare-ahead assume away.", "The decision page of REQ-PLR-16 and a measured spike; until then the feature is not started."),
    ("R7", "A widget may need a native part the project has not had (Kotlin).", "A one-day spike on the new phone, after the drawings."),
    ("R8", "Measuring loudness costs CPU on small servers (a Raspberry Pi).", "Time the meter on five songs on the slowest supported machine; run it in the background pool only."),
    ("R9", "The engine provider’s chain, invalidated by Try again, may rebuild more than the engine (the Jam facade).", "The test of slice 1 counts the rebuilds and checks that a playing Jam is not touched (a failed start has no Jam)."),
]))

# ------------------------------------------------------------------------------------------------ disagreements (first rows of the table on td-index)
disagree = [
    disagreement_row(doc(D04, "§2 (sources/youtube) and §5"), "The stream’s address is cached “~5 h”.", cite(S + "sources/youtube/stream.py", 133, "info_ttl_s: float = 3000.0") + " (50 minutes); " + cite(S + "prepare.py", 6, "most of an hour"),
                     "no number", "The code: 3000 s is what runs and what " + doc(D17, "§5") + " already says (“most of an hour”); docs/04 is corrected when the area is approved."),
    disagreement_row(doc(D04, "§4 (the diagram)"), "A song with a server file is fetched by the phone as <code>GET /rest/stream?id=…</code> through the gateway.", cite(A + "app/playback_providers.dart", 121, "s.encoreApi != null", end=125) + ": on an Encore server every song gets a signed <code>/encore/stream/{sr}</code>; the server serves its own file (" + cite(S + "routes/media.py", 94, "navidromeSongId", end=96) + ")",
                     rq("REQ-NFR-31") + ", " + rq("REQ-SRV-15") + " (no music-server login on the phone)", "The code: it is the thin-client shape the baseline asks for. The same picture is repeated in 09-architecture’s diagram X-4, which the lead owns."),
    disagreement_row(doc(D33, "§1, under the table"), "“Not built: preparing the next catalogue songs ahead so that Next is instant (P1-04).”", cite(S + "routes/refs.py", 40, "/refs/prepare") + ", " + cite(S + "prepare.py", 89, "def handle(self, item: WorkItem)") + ", " + cite(A + "app/playback_providers.dart", 178, "prepareAhead: (upcoming)"),
                     rq("REQ-NFR-06"), "The code: built (P1-04); docs/33 §5 and docs/17 §5 already describe it."),
    disagreement_row(doc(D33, "PB-2"), "A library song streams through “<code>_streamUri</code>; gateway.py” (the gateway is " + cite(S + "gateway.py") + ").", cite(S + "routes/media.py", 94, "navidromeSongId", end=96) + " (the Encore server serves its kept file behind the signed address)", rq("REQ-NFR-31"), "The code (as the docs/04 row above); the gateway path is the plain music server’s."),
    disagreement_row(doc(D18, "§2"), "“Drift, schema 7”.", cite(A + "data/db/app_database.dart", 49, "schemaVersion => 12"), "—", "The code: 12; this design adds 13 (M3)."),
    disagreement_row(doc(D23, "§3"), "The server finds lyrics: (1) embedded tags and the .lrc next to the file, (2) LRCLIB.", "Main has no server lyrics (" + cite(S + "addons/lyrics.py", 13, 'running=switch("lyrics"),') + "); the held " + branch(BR, S + "lyrics.py") + " asks LRCLIB only",
                     rq("REQ-PLR-14") + ", " + rq("REQ-PLR-15"), "docs/23 and the baseline: the file first, then LRCLIB; the branch is ported with the file added."),
    disagreement_row(doc(D17, "§3 (catalogue / songs, planned)"), "<code>GET refs/{sr}/lyrics</code> “built on a branch, held until the release-candidate walk”.", "Not on main; the branch’s " + branch(BR, S + "migrations/0009_lyrics.sql") + " collides with main’s " + cite(S + "migrations/0009_saved_album_ref.sql"),
                     rq("REQ-PLR-15"), "The route name is kept; the migration is renumbered 0030 (M1) and the route moves to its own module (the routes were split after the branch)."),
    disagreement_row(doc(D33, "§3 (the player’s states)"), "No row for a player that did not start.", cite(A + "features/player/deferred_playback_facade.dart", 110, "PlaybackStartFailure? get startFailure") + ": the state exists in the code, with a Try again", rq("REQ-PLR-01") + ", " + rq("REQ-PLR-02"),
                     "The baseline: a new row PB-46 with the machine of 6.1."),
]

decided = [
    "<b>Lyrics come from the Encore server only</b>, on <code>GET refs/{sr}/lyrics</code> (the name docs/17 already plans), by porting the held branch " + branch(BR, S + "lyrics.py") + " and putting the song’s own file first, asked by the server as its own account. Why: the server is the one place that knows which file a song has (F1), and a browser could not do what the phone does (ADR-R38).",
    "<b>The lyrics table has no foreign key</b>, like <code>ref_recheck</code>: it is a cache, it keeps no song alive, and the janitor and the merge drop its rows (M2). A foreign key would make the merge re-point a cache.",
    "<b>The add-on <code>lyrics</code> switches only the outside source.</b> A song’s own file is always read: it sends nothing out of the house.",
    "<b>The phone’s LRCLIB client stays only while its server does not list <code>lyrics</code></b>, then goes two app releases later (slice 6, trigger and cost written). Consequence said plainly: a phone on a plain music server (no Encore) keeps only the lyrics its files carry afterwards.",
    "<b>Slice 2 fixes the id on the phone first</b> (the music server’s id for a kept song), so the owner’s lyrics work before the server route exists; it stays correct afterwards for an older server.",
    "<b>The media session no longer holds the sound hostage</b>: when only the lock-screen part fails, music still plays while the app is open and one sentence says what is missing (risk R1 decides whether it can come back without a new launch).",
    "<b>Any error while restoring the saved queue discards it</b> (today only two kinds do): a damaged queue must never stop the player.",
    "<b>A failed start is a state the screens read, not a one-time notice</b>, so a screen that opens late still sees it.",
    "<b>New routes are called as the device</b> (Bearer), never with the music-server login in the address.",
    "<b>The lyrics service logs ids and outcomes, never titles or artists.</b>",
    "<b>Crossfade, the widget and one loudness are designed to their constraints only</b>; each waits for the decision page or drawing its card asks for.",
    "<b>The Lyrics screen gives back the system-bar mode it found</b>; nothing else of the player touches the bars.",
    "<b>The lyrics screen’s deadline becomes 10 s instead of 12 s</b>, with “Looking for lyrics…” from 300 ms: the class S rule of " + rq("REQ-NFR-18") + " (a skeleton after 300 ms, a sentence with Try again after 10 s), which the screen’s 12 s overshoots.",
]

plain = ("<p>This page says how the player is built and how it should change, for someone who will write the code. Four things are wrong today and come first: "
         "<b>lyrics that a song’s own file carries never show</b> (the phone asks with the wrong number), <b>the phone asks an outside lyrics site itself</b> (it should only ever talk to your server), "
         "<b>a player that fails to start says “close the app and open it again”</b> and never tries again, and <b>a button may sit under the phone’s bottom bar</b> after the Lyrics screen.</p>"
         "<p>The fixes: your server looks up lyrics (the song’s own file first, then the outside site once for everybody, only if you allow it); the player tries three times by itself, then shows "
         "a calm sentence with Try again; the music plays even if the lock-screen part fails; the Lyrics screen puts the bars back as it found them. Nothing here is bought, nothing is built yet, "
         "and everything is a proposal until you say yes.</p>")

s2.append(anchor("c-fail", "2.8 Failure after failure, fast Next, and one device at a time (" + rq("REQ-PLR-19") + ", 20, 21)"))
s2.append(ul([
    "<b>Three failures in a row stop the player</b> with one sentence, the queue and place kept (" + cite(A + "playback/playback_engine.dart", 2108, "_consecutiveFailures >= maxConsecutiveFailures") + ", " + cite(A + "playback/playback_engine.dart", 2112, "Playback stopped: several tracks in a row failed.") + ").",
    "<b>Fast Next presses are queued</b> one after another, so none is lost or applied twice (" + cite(A + "playback/playback_engine.dart", 1040, "Future<void> skipNext() => _run") + ").",
    "<b>The queue and place come back paused</b> (" + cite(A + "playback/playback_engine.dart", 431, "Loads the saved queue (paused)") + "), and another device's start makes this one stop and say where it plays (" + cite(A + "app/playback_sync.dart", 1030, "Future<void> _yield()") + ").",
]))
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {
    "REQ-PLR-01": ["f-dead-end", "c-start", "q-start", "m-start"],
    "REQ-PLR-02": ["c-start", "q-start", "m-start", "t-plr"],
    "REQ-PLR-03": ["f-no-songs", "c-start", "r-plr"],
    "REQ-PLR-14": ["f-lyrics-id", "c-lyrics", "d-lyrics", "i-lyrics", "q-lyrics-new", "m-lyrics"],
    "REQ-PLR-15": ["f-lyrics-outside", "c-lyrics", "i-lyrics", "o-plr"],
    "REQ-NFR-22": ["f-bars", "c-bars", "t-plr"],
    "REQ-PLR-10": ["c-devices"],
    "REQ-PLR-16": ["c-extras", "r-plr"],
    "REQ-PLR-17": ["c-extras", "r-plr"],
    "REQ-PLR-18": ["c-extras", "d-lyrics", "r-plr"],
    "REQ-PLR-04": ["c-start"], "REQ-PLR-05": ["c-start", "c-lyrics"], "REQ-PLR-06": ["c-lyrics", "m-lyrics"], "REQ-PLR-07": ["f-heads", "c-stream", "q-play"], "REQ-PLR-12": ["c-start", "m-start"],
    "REQ-PLR-19": ["c-fail", "q-play"], "REQ-PLR-20": ["c-fail", "t-plr"], "REQ-PLR-21": ["c-fail", "q-claim"],
}
rc = write_td_page(area="PLR", fname="td-plr.html", title="the player", lead="How the player is built and how it should change: the start that must never be a dead end, lyrics from the "
                   "server, streaming, the queue made ready, the one device that plays. Pilot of the technical design (D-86).",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=["REQ-NFR-22"], disagreements=disagree,
                   touched_exists=["REQ-PLR-04", "REQ-PLR-05", "REQ-PLR-06", "REQ-PLR-07", "REQ-PLR-12"])
sys.exit(rc)
