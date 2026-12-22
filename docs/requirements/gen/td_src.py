"""td-src.html: the technical design of Search (REQ-SRC): every script found like Latin, one search with an adding mode, a typo rule for
songs and albums too, and the fix of a wrong version. python td_src.py (from gen/); exit 1 on a lint hole."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"

faults = []
faults.append('<div class="td-fault" id="f-scripts">' + h3("F1 · The phone’s own search misses words in several scripts (" + rq("REQ-SRC-06") + ", WRONG)") + p(
    "The offline index is SQLite full-text search with the <code>unicode61</code> tokenizer (" + cite(A + "data/db/app_database.dart", 209, "unicode61 remove_diacritics 0") + "), and the query is cut into words by the shared fold’s own rule (" + cite(A + "domain/search_text.dart", 93, "List<SearchUnit> searchUnits(String word)") + "): a vowel sign stays with its base, and a script written without spaces (Thai, Japanese, Chinese) is cut into units a person can point at. "
    "The project wrote this down as tests skipped on purpose (" + cite("app/test/data/db/search_scripts_gap_test.dart", 7, "Audit B-84") + "); they now run (" + cite("app/test/data/db/search_scripts_gap_test.dart", 8, "SRC-06 fixed it, so they run") + "). "
    "The phone has the server’s one fold for every alphabet (" + cite(A + "domain/text_fold.dart", 31, "String textFold(String text)") + ", twin of " + cite(S + "textnorm.py", 165, "def fold(text: str)") +
    "). Arabic and Cyrillic are folded by it; whether the index finds them as the card asks is the card’s own test.") + "</div>")
faults.append('<div class="td-fault" id="f-jam-search">' + h3("F2 · The Jam has a second search (" + rq("REQ-SRC-08") + ", MISSING)") + p(
    "“Add songs” in a Jam opens the app’s one Search in adding mode (" + cite(A + "features/jam/jam_screen.dart", 244, "no search of the Jam's own") + ", " + cite(A + "features/jam/jam_screen.dart", 247, "context.go('/search');") +
    "), not a search of its own; Search is one screen (" + cite(A + "features/search/search_screen.dart", 72, "const SearchScreen({super.key});") + "). <b>Design:</b> the mode is the one Search’s; the sheet is gone (2.3).") + "</div>")

faults.append('<div class="td-fault" id="f-own">' + h3("F3 · The person’s own song loses to the catalogue (" + rq("REQ-SRC-02") + ")") + p(
    "Walked on build 183 (" + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 77, "F-14") + "): the library’s own “Twinkle Twinkle Little Star” did not appear for “twinkle” or “little star”; every row was the catalogue’s, asked by the phone itself. Its cause is not proven (the library half may have missed, or the catalogue rows may have pushed it out). <b>Design:</b> the library’s rows are drawn first under their own header and are never replaced or moved by catalogue rows; a catalogue row that is a library song is dropped; and the catalogue moves behind the server (the REC page’s F1), so with the Host’s switch off no catalogue row exists at all. TC-SRC-02 searches the rig for its own song by two words and expects it first.") + "</div>")
faults.append('<div class="td-fault" id="f-grey">' + h3("F4 · A song the server cannot get is not grey, is tried twice, and pulls the next songs down with it (" + rq("REQ-SRC-05") + ", WRONG; walk F-20)") + p(
    "The walk (finding F-20 of 10 Dec 2026, in the walker’s findings file on the walk branch) tapped a catalogue song on a server with YouTube off: “Couldn’t play”, then the next song and the next, six 502 answers in four seconds. <b>The causes, read, on both sides.</b> "
    "<b>The server knows before any tap and does not say it.</b> Its answer to “which of these can you not get” is only what a source once refused and it remembered (" + cite(S + "missing.py", 9, 'Only a "no" that was ANSWERED is remembered.') +
    "): a song it has not seen answers nothing, and one it has seen answers only that memory (" + cite(S + "refs.py", 679, "if row is None or conn.execute") + "), even while no source can fetch any song at all. "
    "<b>The server then calls a lasting state a passing one.</b> With YouTube off, a stream is refused as " + cite(S + "routes/media.py", 106, "This server cannot fetch songs from YouTube.") +
    " with the code <code>source_unreachable</code>, which the server declares retryable (" + cite(S + "errors.py", 22, '"source_unreachable": (502,') + "); the phone gives up at once only on a <code>song_unavailable</code> that is not retryable (" +
    cite(A + "data/encore/stream_refusal.dart", 27, "bool get permanent => code == 'song_unavailable' && !retryable;") + "). "
    "<b>So the phone retries, then moves on.</b> After asking why (" + cite(A + "playback/playback_engine.dart", 2066, "final refusal = await _refusalFor(item);") + ") it tries the same song once more (" + cite(A + "playback/playback_engine.dart", 2072, "if (_retried.add(item.uid))") +
    "), then says “Couldn’t play” and starts the next song, stopping only at three failures in a row (" + cite(A + "playback/playback_engine.dart", 2108, "_consecutiveFailures >= maxConsecutiveFailures") + ", " + cite(A + "playback/playback_engine.dart", 82, "this.maxConsecutiveFailures = 3") +
    "): three songs, two tries each, the six answers of the walk. The grey row itself is built (" + cite(A + "features/catalogue/catalogue_widgets.dart", 145, "kNotAvailableWords") + ") and waits for a verdict the server never gives here.") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. The EXISTS rows touched follow the four open ones.")]
s1.append(covered_table([
    ("REQ-SRC-06", cite(A + "data/db/app_database.dart", 209, "unicode61") + ", " + cite(A + "domain/search_text.dart", 141, "String? searchMatch(String input)"), links(("f-scripts", "F1"), ("c-index", "2.2"), ("d-src", "3"), ("q-search", "5.1"), ("t-src", "10"))),
    ("REQ-SRC-08", cite(A + "features/jam/jam_screen.dart", 247, "context.go('/search');"), links(("f-jam-search", "F2"), ("c-mode", "2.3"), ("q-adding", "5.2"), ("m-mode", "6.1"))),
    ("REQ-SRC-11", cite(A + "domain/artist_typo.dart", 3, "The rule, in one sentence") + " (artists only)", links(("c-typo", "2.4"), ("t-src", "10"))),
    ("REQ-SRC-12", cite(S + "refmerge.py", 288, "def _merge_pair(") + " (merges duplicates; no choice by a person)", links(("c-version", "2.5"), ("d-src", "3"), ("i-src", "4"), ("q-version", "5.3"), ("m-version", "6.2"))),
    ("REQ-SRC-01", cite(A + "features/providers.dart", 527, "final searchResultsProvider"), links(("q-search", "5.1"))),
    ("REQ-SRC-02", cite(S + "routes/catalogue.py", 81, "def catalogue_search("), links(("q-search", "5.1"))),
    ("REQ-SRC-04", cite(A + "domain/search_text.dart", 141, "searchMatch"), links(("c-index", "2.2"))),
    ("REQ-SRC-09", cite(A + "features/search/search_results.dart", 737, "label: const Text('In your library')") + " (a row tag, not a filter)", links(("c-chips", "2.7"), ("t-src", "10"))),
    ("REQ-SRC-05", cite(S + "routes/refs.py", 82, '@router.post("/refs/unavailable")') + ", " + cite(A + "features/catalogue/catalogue_widgets.dart", 145, "kNotAvailableWords"), links(("f-grey", "F4"), ("c-grey", "2.6"), ("i-src", "4"), ("q-grey", "5.4"), ("t-src", "10"))),
]))

s2 = [fig("dg-src-components", "Diagram R-1 · Search", comp("tdr1", "Search", [
    ("The phone", 10, 330, [("screen", "SearchScreen", "one search, adding mode built", "b b-acc"), ("jam", "jam_screen.dart", "opens Search in adding mode", "b b-acc"),
                            ("rank", "search_rank + artist_typo", "scores; typo scan for artists", "b b-acc"), ("dao", "search_dao + FTS5", "unicode61 remove_diacritics 0", "b b-warn"),
                            ("fold", "text_fold.dart", "the server's fold, twin", "b b-acc")]),
    ("The Encore server", 370, 320, [("cat", "routes/catalogue.py", "catalogue search", "b b-acc"), ("tn", "textnorm.py", "the one fold", "b b-acc"),
                                     ("merge", "refmerge.py", "duplicates merged, tombstones", "b b-acc"), ("replace", "replace a version (proposed)", "a person's choice, undoable", "b b-dash")]),
    ("Outside", 720, 210, [("deezer", "Catalogue (Deezer)", "via the server", "b"), ("yt", "YouTube", "the chosen version's audio", "b b-warn")]),
], [("screen", "rank"), ("jam", "dao", {"bad": True}), ("rank", "dao"), ("dao", "fold", {"dashed": True}), ("screen", "cat"), ("cat", "deezer"), ("replace", "merge", {"dashed": True}), ("replace", "yt", {"dashed": True})],
    foot="dashed: proposed · red: what goes"),
    "Search on the phone asks its own index first and the server’s catalogue second; the Jam opens the same search in adding mode, and the index uses the fold the rest of the app shares with the server.")]
s2.append(anchor("c-index", "2.2 The offline index on the shared fold (" + rq("REQ-SRC-06") + ")"))
s2.append(ul([
    "Each indexed row gets " + prop("search_text") + ": its title, artist and album passed through " + cite(A + "domain/text_fold.dart", 31, "textFold") + " and cut by its word rule (" + cite(A + "domain/text_fold.dart", 52, "List<String> textWords(String folded)") + "), the same as the server’s " + cite(S + "textnorm.py", 174, "def words(folded: str)") + ".",
    "For scripts written without spaces between words (Thai, Lao, Khmer, Myanmar, Chinese, Japanese), " + prop("search_text") + " also holds every two-character piece of such a run, so a word inside a title is found by its pieces (the usual way full-text indexes handle these scripts without a dictionary).",
    "The FTS tables index " + prop("search_text") + " with the plain <code>unicode61</code> tokenizer and <code>remove_diacritics 0</code> (the fold already removed the marks); " + cite(A + "domain/search_text.dart", 141, "searchMatch") + " folds and cuts what is typed with the same two functions. One rule for the index, the query and the server.",
    "The tests once skipped on purpose (" + cite("app/test/data/db/search_scripts_gap_test.dart", 8, "SRC-06 fixed it, so they run") + ") now run; a Cyrillic and an Arabic case join them (the card’s acceptance).",
    "Right-to-left layout of the results is the app’s general direction support (" + rq("REQ-NFR-23") + "); the card’s walk checks it in an Arabic locale.",
]))
s2.append(anchor("c-mode", "2.3 One search, with an adding mode (" + rq("REQ-SRC-08") + ")"))
s2.append(p(prop("SearchScreen({SearchMode mode = SearchMode.browse})") + " with " + prop("SearchMode.adding(caller)") + ": the bar of drawing J-2 above the field (“Adding to the Jam”, Done), and a tap on a result calls the caller’s " + prop("onPick(track)") +
            " instead of playing (" + rq("REQ-JAM-05") + "). Everything else (the index, the catalogue, the scripts, the typo rule, grey rows) is the same code. The Jam’s “Add songs” opens Search in that mode; " + cite(A + "features/jam/jam_screen.dart", 247, "context.go('/search');") +
            " is the one path, and a source rule in the architecture test (a <code>TextField</code> with a search hint outside <code>features/search</code> fails) keeps a second search from coming back."))
s2.append(anchor("c-typo", "2.4 A letter or two wrong, for songs and albums too (" + rq("REQ-SRC-11") + ")"))
s2.append(p("The rule exists and is written in one sentence for artists (" + cite(A + "domain/artist_typo.dart", 3, "The rule, in one sentence") + "): from 5 letters one edit (wrong, missing, extra, swapped), from 9 letters two, below 5 none (" +
            cite(A + "domain/artist_typo.dart", 21, "typoMinLetters = 5") + "). It scans artist names only because they are few. <b>Design:</b> the same rule for album names (a library has thousands at most: the same scan, " + prop("AlbumTypoIndex") +
            "), and for song titles a two-step search: the index first; when it finds nothing for a word of 5 or more letters, the scan runs over the titles of the person’s own songs (" + prop("TitleTypoIndex") + ", built once per sync, kept in memory as folded keys). "
            "Typo answers rank below every exact answer, as artists already do. The share of the mistype list that must pass is set by the first measurement, as the card says."))
s2.append(anchor("c-version", "2.5 A wrong version can be fixed (" + rq("REQ-SRC-12") + ")"))
s2.append(ul([
    "<b>Wrong song?</b> in the song menu asks " + prop("GET refs/{sr}/alternatives") + ": up to 5 catalogue recordings of the same artist and title (other versions first), from the catalogue module the server already has (" + cite(S + "routes/catalogue.py", 81, "def catalogue_search(") + "). Each plays in full through the usual path (D-64: never a preview).",
    "<b>Choosing one</b> calls " + prop("POST refs/{sr}/replace {with}") + ": the server makes or finds the chosen song’s reference and moves everything that points at the old one onto it with the merge’s own machinery (the columns it re-points: " + cite(S + "refmerge.py", 56, "FOREIGN_KEY_COLUMNS = frozenset(") + "; the tombstone that folds the old id: " + cite(S + "migrations/0011_ref_merge.sql", 10, "CREATE TABLE ref_merge") + ").",
    "<b>Undo for the Host</b>: unlike a merge of duplicates, a replacement records every row it moved in " + prop("ref_replacement") + " (section 3), so the Host can put each back; a row changed since is listed, not overwritten (the filing journal’s rule of the SRV page).",
    "<b>Downloads</b> of the old version are replaced on Wi-Fi by the phone’s ordinary download sync (the files feed changes the song’s file).",
    "<b>The Host edits a song</b> (title, artist, album, picture) through " + prop("PATCH admin/refs/{sr}") + ", written through the filing journal with <code>set_by = person</code>, which no rule changes afterwards (" + rq("REQ-SRV-13") + ").",
]))

s2.append(anchor("c-grey", "2.6 What the server cannot get is grey before a tap, and one failure stops (" + rq("REQ-SRC-05") + ")"))
s2.append(ul([
    "<b>The server says it before a tap (the source of the fault).</b> <code>POST refs/unavailable</code> (" + cite(S + "routes/refs.py", 82, '@router.post("/refs/unavailable")') + ") answers two kinds of “no”: the remembered refusal it answers today, and a <b>computed</b> one, " +
    prop("no_source") + ", for every song it does not keep while no source of songs is on (YouTube off, or a server that fetches nothing). The computed one is a reading of the server’s settings at the moment of the question, never stored, so the rule “only an answered no is remembered” stays true; "
    "it is answered for a catalogue song the server has never seen too, still without making a reference. It carries the server’s sentence, “This song is not on your server, and your server does not get songs from the internet.”, and a <code>retryAfter</code> ten minutes on, so a phone asks again and a Host who switches YouTube on sees the grey go within ten minutes, at once on the phone that reads the server’s new state (" +
    cite(A + "features/settings/encore_play_section.dart", 40, "youtubeState == 'off'") + " already reads it). An older phone needs nothing new: it already greys a row with any verdict it is given (" + cite(A + "data/encore/encore_instant.dart", 88, "_api.unavailable(") + ").",
    "<b>The stream says the same thing in the same words.</b> With no source on, a stream of a song the server does not keep is refused as <code>song_unavailable</code> with the reason " + prop("no_source") + ", not retryable, instead of <code>source_unreachable</code> (" +
    cite(S + "routes/media.py", 105, "if svc.youtube is None:") + "; “off” is exactly that missing source: " + cite(S + "api.py", 249, "if youtube is None and settings.youtube:") + ", " + cite(S + "routes/common.py", 339, '{"state": "off", "resumesInSec": 0}') + "); <code>source_unreachable</code> keeps its meaning, a source that is on and did not answer. A phone of today then stops retrying at once (" + cite(A + "data/encore/stream_refusal.dart", 27, "bool get permanent") + "): the server change alone halves the walk’s six answers.",
    "<b>The phone stops the cascade after one failure.</b> A grey row is never tried: a tap says the server’s sentence and changes nothing, and moving on in a list passes over grey songs, as Spotify passes over songs it cannot play. "
    "A song that fails with a refusal in words is not tried twice. When the person tapped that song, or the refusal is server-wide (" + prop("no_source") + "), the player stops on it with the sentence, paused, Next still there; "
    "while listening unattended, a refusal of one song moves on once, and a second failure in a row stops (two in a row instead of three, " + cite(A + "playback/playback_engine.dart", 82, "maxConsecutiveFailures = 3") + "). A failure with no answer (the network) keeps the quiet retry and the wait for the server of the player page.",
]))

s2.append(anchor("c-chips", "2.7 Filter chips on the results (" + rq("REQ-SRC-09") + ", MISSING)"))
s2.append(p("Walked on build 183 (the rig verdicts of 10 Dec 2026): the results page has no chip. The only “In your library” in the code is a tag at the end of an owned catalogue row (" + cite(A + "features/search/search_results.dart", 737, "label: const Text('In your library')") + "), and the search page’s own “In your library” is a section title of the empty page (" + cite(A + "features/search/search_screen.dart", 311, "SectionHeader(title: 'In your library')") + "). <b>Design:</b> " + prop("SearchFilterBar") + " (a row of chips above the results: All, Songs, Artists, In your library) in " + prop(A + "features/search/search_filters.dart") + "; the choice is a view of the results already loaded, never a second query, so it works offline; chips are announced to a screen reader with their chosen state; more chips can be added by one entry of a list without changing the page. Nothing is stored about the choice beyond the visit."))

s3 = [anchor("d-src", "3.1 Tables"), tbl(["Store", "Table", "Columns", "Change"], [
    ("phone", "<code>tracks</code>, <code>albums</code>, <code>artists</code> + their FTS tables (" + cite(A + "data/db/app_database.dart", 212, "CREATE VIRTUAL TABLE IF NOT EXISTS track_fts") + ")", "+ " + prop("search_text TEXT") + "; the FTS tables index it", "drift v12+: add the column, fill it in batches of 500 at the first start, drop and re-create the three FTS tables and their triggers"),
    ("encore.db", "<code>ref_merge</code> (" + cite(S + "migrations/0011_ref_merge.sql", 10, "CREATE TABLE ref_merge") + ")", "old_id UNIQUE; into_id; at; norm_key; …", "+ " + prop("reason TEXT") + " (<code>duplicate</code> | <code>replaced</code>)"),
    ("encore.db", prop("ref_replacement"), "seq PK; replacement TEXT; table_name TEXT; row_id TEXT; column TEXT; old_ref TEXT; new_ref TEXT; at INT; undone_at INT NULL", "NEW"),
]), h3("3.2 Steps"), tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1 · phone", "the search column and the rebuilt index (a first start of a large library may take seconds: shown as “Getting search ready” on Search only)", "the previous build (the index is rebuilt from the tables)", "—"),
    ("M2 · server", "<code>ref_merge.reason</code> and <code>ref_replacement</code>", "the image back with the backup", "folds the old id as for any merge"),
]), p("Nothing here stores an address of a phone or a visitor (P3-34). Recent searches stay on the phone, as built.")]

s4 = [anchor("i-src", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who", "Repeat safe"], [
    ("<code>GET catalogue/search</code> (" + cite(S + "routes/catalogue.py", 81, "def catalogue_search(") + ")", "<code>q</code> → tracks, albums, artists", "503 source_busy while the catalogue rests", "a signed-in person", "yes"),
    (prop("GET refs/{sr}/alternatives"), "→ up to 5 recordings <code>{id, title, artist, album, lengthMs, version}</code>", "404 · 503 source_busy", "a signed-in person", "yes"),
    (prop("POST refs/{sr}/replace"), "<code>{with}</code> → <code>{ref, moved}</code>", "404 · 409 conflict: “This song was already replaced. Here is the one it became.”", "a signed-in person (every member: the card says “for everybody”)", "yes (a second call answers the 409 with the survivor)"),
    (prop("POST admin/replacements/{id}/undo"), "→ <code>{restored, skipped}</code>", "404 · 409 when already undone", "the Host", "yes"),
    (prop("PATCH admin/refs/{sr}"), "<code>{title?, artist?, album?, picture?}</code> → the song", "400: “A title cannot be empty.”", "the Host", "yes"),
    ("<code>POST refs/unavailable</code> (built; " + cite(S + "routes/refs.py", 82, '@router.post("/refs/unavailable")') + ")", "<code>{songs}</code> or <code>{ids}</code> → one verdict or <code>null</code> per song; NEW: the computed " + prop("no_source") + " verdict for every song not kept while no source is on", "400", "a signed-in person", "yes (a read)"),
    ("<code>GET media/stream</code> (built)", "with no source on, a song not kept → 404 <code>song_unavailable</code>, reason " + prop("no_source") + ", not retryable (was 502 <code>source_unreachable</code>, retryable)", "—", "a signed-in person", "yes"),
]), h3("4.2 Live channel"), p("No new message: a replacement reaches every device through <code>library.changed</code> and the files feed."),
    h3("4.3 Outside calls"), p("The catalogue (Deezer) for alternatives, and YouTube for the chosen version’s audio: both from the server only (ADR-R38), paced by the existing gates (" + rq("REQ-SRV-06") + ").")]

q_search = seq2("tdr2", "Typing a word in a script with no spaces", ["Person", "Search (phone)", "Phone index", "Encore server"], [
    ("m", 0, 1, "types 東京 (Tokyo)"),
    ("self", 1, "textFold, textWords, two-character pieces"),
    ("m", 1, 2, "MATCH on search_text"),
    ("m", 2, 1, "the songs whose title holds 東京", True),
    ("alt", "online"),
    ("m", 1, 3, "GET catalogue/search?q=…"),
    ("m", 3, 1, "catalogue results, below the library's", True),
    ("else", "offline"),
    ("self", 1, "hint: Search your music; no catalogue row"),
    ("else", "nothing found, a word of 5+ letters"),
    ("self", 1, "typo scan: artists, albums, titles"),
    ("end",),
])
q_adding = seq2("tdr3", "Adding a song to a Jam from Search", ["Jam screen", "Search (adding mode)", "Jam"], [
    ("m", 0, 1, "push Search(mode: adding(jam))"),
    ("self", 1, "bar: Adding to the Jam · Done"),
    ("m", 1, 2, "tap: onPick(track) → add at the end"),
    ("alt", "the Jam refuses (ended, full)"),
    ("m", 2, 1, "the Jam's sentence", True),
    ("end",),
    ("m", 1, 0, "Done: back to the Jam", True),
])
q_version = seq2("tdr4", "Replacing a wrong version", ["Person", "Encore server", "Catalogue", "Other devices"], [
    ("m", 0, 1, "GET refs/{sr}/alternatives"),
    ("m", 1, 2, "same artist and title"),
    ("m", 2, 1, "recordings", True),
    ("m", 1, 0, "up to 5, each playable in full", True),
    ("m", 0, 1, "POST refs/{sr}/replace {with}"),
    ("self", 1, "move likes, entries, plays, keeps; journal each row;|tombstone old → new"),
    ("m", 1, 3, "library.changed; the files feed", True),
    ("alt", "the Host undoes it"),
    ("self", 1, "put back each row not changed since"),
    ("end",),
])
q_grey = seq2("tdr7", "A list on a server with YouTube off", ["Person", "Phone", "Encore server"], [
    ("m", 1, 2, "POST refs/unavailable {songs}"),
    ("self", 2, "not kept + no source on → no_source|(computed, not stored)"),
    ("m", 2, 1, "verdicts with the sentence", True),
    ("self", 1, "grey rows: Not available on your server"),
    ("m", 0, 1, "taps a grey song"),
    ("m", 1, 0, "the sentence; nothing starts", True),
    ("alt", "a song with no verdict fails while playing"),
    ("m", 1, 2, "why? (the failed stream)"),
    ("m", 2, 1, "song_unavailable, not retryable", True),
    ("self", 1, "no second try; tapped → stop with the sentence"),
    ("end",),
])
s5 = [anchor("q-search", "5.1 Searching"), fig("dg-src-search", "Diagram R-2 · Typing a word in a script with no spaces", q_search,
      "The phone folds and cuts what is typed exactly as it folded and cut the library, so a word inside a title is found in every script; the catalogue answers below; the typo scan runs only when nothing was found."),
      anchor("q-adding", "5.2 Adding to a Jam"), fig("dg-src-adding", "Diagram R-3 · Adding a song to a Jam from Search", q_adding,
      "The Jam opens the one Search in its adding mode; a tap adds instead of playing; a refusal says the Jam’s sentence."),
      anchor("q-version", "5.3 A wrong version"), fig("dg-src-version", "Diagram R-4 · Replacing a wrong version", q_version,
      "A person picks the right recording from five, the server moves everything onto it for everybody, and the Host can undo it."),
      anchor("q-grey", "5.4 A song the server cannot get"), fig("dg-src-grey", "Diagram R-7 · A list on a server with YouTube off", q_grey, "The server says what it cannot get before a tap; a grey song is never tried; a refusal in words is not tried twice.")]

m_mode = sm("tdr5", "Search's modes", 940, 180, {
    "browse": (60, 60, 200, 50, "browse", "a tap plays", "b b-acc"),
    "adding": (600, 60, 220, 50, "adding (caller)", "a tap adds; bar J-2", "b b-info"),
}, [
    ("browse", "r-10", "adding", "l-10", "a caller pushes Search in adding mode", {"at": (430, 68)}),
    ("adding", "l+10", "browse", "r+10", "Done, Back, or the caller ends (the Jam ends)", {"at": (430, 112)}),
])
m_version = sm("tdr6", "A song's version", 940, 200, {
    "orig": (40, 70, 170, 50, "as filed", "", "b"),
    "replaced": (380, 70, 190, 50, "replaced", "tombstone old → new", "b b-acc"),
    "undone": (720, 70, 170, 50, "undone", "rows put back", "b"),
}, [
    ("orig", "r", "replaced", "l", "a person chooses another", {"at": (295, 64)}),
    ("replaced", "r", "undone", "l", "the Host undoes", {"at": (645, 64)}),
    ("undone", "b", "orig", "b", "is the original again", {"via": [(805, 170), (125, 170)], "at": (465, 164), "dashed": True}),
])
s6 = [anchor("m-mode", "6.1 Search’s modes"), fig("dg-src-sm-mode", "Diagram R-5 · Search’s modes", m_mode, "Search is browsing unless a caller asks for adding; leaving the mode always returns to browsing."),
      anchor("m-version", "6.2 A song’s version"), fig("dg-src-sm-version", "Diagram R-6 · A song’s version", m_version, "A replacement can be undone once; the undo leaves alone what somebody changed since.")]

s7 = [tbl(["Question", "Answer"], [
    ("Roles", "Any member may replace a version (it changes the song for everybody, as the card says) and every replacement is listed for the Host, who alone can undo it and edit a song’s details."),
    ("Privacy (P3-34)", "No address of a phone or a visitor is stored; what a person typed is never sent to the server for the library part (the phone’s own index), and the catalogue question carries only the words."),
    ("Logged", "A replacement logs the two ref ids and the person’s id, never titles; the catalogue’s log lines carry the route pattern only (" + cite(S + "request_id.py", 6, "route=/encore/api/v1/...") + ")."),
])]

s8 = [tbl(["Operation", "Budget", "Where the time goes", "Measured"], [
    ("A key typed, the library part", rq("REQ-NFR-07") + ": ≤ 50 ms for the phone’s own library", "one FTS query; the fold of a few words", "not run (the app has no timing span for search, per the NFR row)"),
    ("The typo scan", "within the same 50 ms", "artists (exists), albums and titles in memory as folded keys", "artists: “a few milliseconds” per its own comment, not re-measured"),
    ("The first start after the index change", "J · shown on Search only", "folding every row once (about 20 µs a text, per " + cite(A + "domain/artist_typo.dart", 15, "about 20 microseconds") + ")", "estimated, not measured: 10,000 songs × 3 texts ≈ 0.6 s"),
    ("Alternatives", "S · 2 s home, 4 s away", "one catalogue question", "—"),
])]

s9 = [ul(["A browser has no copy of the library index: it asks " + prop("GET library/search?q=") + " on the server, which folds with " + cite(S + "textnorm.py", 165, "def fold(text: str)") + " (the same rule by construction), then <code>catalogue/search</code>.",
          "The adding mode is a page state of the browser’s Search; alternatives and replace are the same routes."])]

s10 = [anchor("t-src", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-SRC-06", rq("REQ-SRC-06"), "the skipped script tests pass as they stand; Cyrillic and Arabic cases; the shared fold fixture", cite("app/test/data/db/search_scripts_gap_test.dart") + ", " + cite("app/test/domain/text_fold_test.dart")),
    ("TC-SRC-08", rq("REQ-SRC-08"), "inspection rule: no search field outside features/search; a widget test of adding mode (shared with TC-JAM-04)", cite("app/test/architecture_test.dart") + ", " + prop("app/test/features/search_adding_mode_test.dart")),
    ("TC-SRC-09", rq("REQ-SRC-09"), "widget test: the chips narrow a results list and say their state to a screen reader; offline they still work; a walk on the results of \"marlow\"", prop("app/test/features/search_filters_test.dart")),
    ("TC-SRC-11", rq("REQ-SRC-11"), "a table of real mistypes over artists, albums and titles", cite("app/test/domain/artist_typo_test.dart") + ", " + prop("app/test/domain/title_typo_test.dart")),
    ("TC-SRC-12", rq("REQ-SRC-12"), "server: a replacement moves likes, entries, plays and keeps; the undo; a two-phone walk", prop(T + "test_replace_version.py")),
    ("TC-SRC-05", rq("REQ-SRC-05"), "server: with YouTube off, every song not kept answers no_source (and a kept one nothing), unseen catalogue songs included, nothing stored; the stream answers song_unavailable; phone: a grey row is never tried, a tapped refusal stops after one failure, a walk of F-20 again", prop(T + "test_unavailable_no_source.py") + ", " + cite("app/test/playback/playback_engine_test.dart")),
])]

s11 = [anchor("o-src", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "The index on the shared fold (M1): the skipped tests pass", "the previous build"),
    ("2", "Search’s adding mode; the Jam’s sheet removed (with JAM)", "the previous build"),
    ("3", "The typo rule for albums and titles", "the previous build"),
    ("4", "Alternatives and replace (M2), then the Host’s edit", "the image back with the backup"),
    ("0", "What the server cannot get: the computed verdict and the stream’s code (server, first), then the phone’s one-failure stop (" + rq("REQ-SRC-05") + ")", "the image back; the previous build"),
])]

s12 = [anchor("r-src", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "Two-character pieces may make the index of a large library in those scripts big.", "Measure the database size with a generated 10,000-song library in Japanese."),
    ("R2", "A typo scan over titles may answer the wrong song in a large library.", "The mistype table at 10,000 songs; typo answers rank below every exact one."),
    ("R3", "A replacement by one member changes the song for everybody, which a member may not expect.", "The confirm sheet says so in words; the Host’s list and undo."),
])]

disagree = [
    disagreement_row(doc("docs/17-api-and-sync-contract.md", "§ Songs the server cannot get (N-13)"), "Three remembered reasons (not_found, removed, age_restricted); a 502 <code>source_unreachable</code> is never remembered; the stream refuses a remembered song with 404 <code>song_unavailable</code>.", cite(S + "routes/media.py", 106, "This server cannot fetch songs from YouTube.") + ": with YouTube off the stream answers 502 <code>source_unreachable</code>, retryable, and <code>refs/unavailable</code> says nothing", rq("REQ-SRC-05"), "The baseline: a fourth reason, no_source, computed from the server’s settings and never stored (so “never remembered” stays true), on <code>refs/unavailable</code> and on the stream as 404 <code>song_unavailable</code>; an additive change (a newer server may say more, as the phone already reads). docs/17 to be updated with the code."),
    disagreement_row(doc("docs/33-playback-sources-states-and-failures.md", "§3, PB-25"), "A failure: one quiet retry, then the next song; three failures in a row stop.", cite(A + "playback/playback_engine.dart", 82, "this.maxConsecutiveFailures = 3") + " as written; the walk saw six failures in four seconds",
                     rq("REQ-SRC-05"), "The baseline: a refusal in words is not retried; a tapped or server-wide one stops at once; two in a row stop (2.6). docs/33 PB-25 to be updated with the code."),
]

decided = [
    "<b>The offline index uses the fold the phone already shares with the server</b>, plus two-character pieces for scripts written without spaces.",
    "<b>Search gains a mode instead of a copy</b>; the Jam’s sheet is deleted and an architecture rule keeps a second search out.",
    "<b>The artists’ typo rule is reused unchanged for albums and titles</b> (5 letters: one edit; 9: two), titles only when the index found nothing.",
    "<b>Any member may replace a wrong version; only the Host undoes</b>; every moved row is journalled so the undo is exact.",
    "<b>The server says what it cannot get before a tap</b>, a computed no_source while no source is on, and the stream uses the same code; the phone never tries a grey song and stops after one failure in words.",
]

plain = ("<p>This page is about Search. Two things are wrong: the phone’s own search does not find words in several alphabets (Hindi, Thai, Japanese, Chinese: the project already knew and wrote it down as tests waiting for the fix), "
         "and the Jam has its own second search instead of using the real one.</p><p>The design makes the phone’s search fold text the same way the rest of the app and the server already do, opens the real Search in an “adding” mode from the Jam, "
         "extends the “a letter or two wrong” rule that already works for artists to albums and songs, and adds “Wrong song?” to replace a wrong version for everybody, with an undo for you.</p><p>A walk found a third fault: on a server that does not get songs from the internet, a song it cannot get is not grey, and a tap tries it twice and then the next songs. The server will say beforehand which songs it cannot get, and the phone will stop after one failure, with the server’s sentence.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-SRC-06": ["f-scripts", "c-index", "d-src", "q-search", "t-src"], "REQ-SRC-08": ["f-jam-search", "c-mode", "q-adding", "m-mode"],
           "REQ-SRC-11": ["c-typo", "t-src"], "REQ-SRC-12": ["c-version", "d-src", "i-src", "q-version", "m-version"],
           "REQ-SRC-05": ["f-grey", "c-grey", "i-src", "q-grey", "t-src"], "REQ-SRC-01": ["q-search"], "REQ-SRC-02": ["f-own", "q-search"], "REQ-SRC-04": ["c-index"], "REQ-SRC-09": ["c-chips", "t-src"]}
rc = write_td_page(area="SRC", fname="td-src.html", title="Search", lead="Every alphabet found like Latin, one Search with an adding mode, the typo rule for songs and albums, and a wrong version that can be fixed.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-SRC-01", "REQ-SRC-02", "REQ-SRC-04"])
sys.exit(rc)
