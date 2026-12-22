"""td-rec.html: the technical design of suggestions (REQ-REC): the server makes every list (the thin-client fault first), the
profile, the ladder of sources, what can be played, shelves, radio, the three shuffle states, Not for me and Block, privacy, cost and
the measurement of quality. python td_rec.py (from gen/)."""
import sys

from td_common import *  # noqa: F401,F403

S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"
A = "app/lib/"
AT = "app/test/"
WALK = "030984a041a7a4f321b114eb79cd61904d3f14d8"
CAP = "docs/requirements/design-captures/S-12/results-twinkle-catalogue-off.json"

faults = []
faults.append('<div class="td-fault" id="f-thin">' + h3("F1 · The phone asks the catalogue itself (" + rq("REQ-REC-01") + ")") + p(
    "The app keeps its own client to the outside catalogue for a plain music server (" + cite(A + "data/catalogue/plain_catalogue.dart", 14, "final client = DeezerClient();") + "); on an Encore server every catalogue reader on the phone uses the server’s own client (" +
    cite(A + "features/requests/request_providers.dart", 66, "return CachedCatalogueClient(") + "), and a background sync of an Encore session asks nothing outside (" + cite(A + "app/background_sync.dart", 97, "the phone asks nothing outside from an") +
    "), although the server already answers the same questions (" + cite(S + "routes/catalogue.py", 80, '@router.get("/catalogue/search")') + ") and honours the Host’s switch (" + cite(S + "config.py", 90, "catalogue: bool = True") +
    "). So with the catalogue off on the server, Search still showed real-world results (the walker’s capture " + branch(WALK, CAP) + ", build 183; the walker’s finding " + cite("docs/requirements/gen/rig/measurements/2026-12-10-walk-findings.txt", 71, "F-13") + " says the artist page shows the catalogue’s 43 albums too). This breaks ADR-R38 and the Host’s choice; it is fixed before any suggestion is built, because every rung 3 call must go through the server.") + "</div>")
faults.append('<div class="td-fault" id="f-stub">' + h3("F2 · Suggestions are a stub that is always off (" + rq("REQ-REC-23") + ")") + p(
    "The add-on exists with the default “runs” and a state that is always off (" + cite(S + "addons/recommendations.py", 13, "running=lambda settings: OFF,") + ", " + cite(S + "addons/recommendations.py", 14, 'planned="P4-05"') +
    "); no <code>recs/</code> route exists. Plays are stored (" + cite(S + "migrations/0001_initial.sql", 105, "CREATE TABLE play_event (") + ") and nothing reads them for taste.") + "</div>")
faults.append('<div class="td-fault" id="f-tap">' + h3("F3 · A tap on a song of a shuffled list reshuffles the rest (" + rq("REQ-REC-13") + ")") + p(
    "A tap plays the list again through the queue’s <code>replace</code> with the shuffle kept on (" + cite(A + "playback/playback_engine.dart", 744, "_queue.replace(items,", 745) + "), and <code>replace</code> draws a new random order for every song after the tapped one (" +
    cite(A + "playback/queue_model.dart", 227, "if (_shuffle) {", 234) + "). The card says UNKNOWN; the reading says WRONG (correction for the lead).") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>. Audio analysis is not built now, decided (A-8, D-88); the music server’s plugin route is the designed later add-on.")]
s1.append(covered_table([
    ("REQ-REC-01", cite(A + "data/catalogue/deezer_client.dart", 15, "api.deezer.com"), links(("f-thin", "F1"), ("c-thin", "2.2"))),
    ("REQ-REC-02", cite(S + "migrations/0001_initial.sql", 105, "CREATE TABLE play_event ("), links(("c-profile", "2.3"), ("d-rec", "3"))),
    ("REQ-REC-03", na("nothing computes a recent or a long-term taste yet"), links(("c-profile", "2.3"))),
    ("REQ-REC-04", na("no ladder of sources exists on the server"), links(("c-ladder", "2.4"))),
    ("REQ-REC-05", cite(S + "config.py", 90, "catalogue: bool = True"), links(("c-ladder", "2.4"))),
    ("REQ-REC-06", na("no filter of what can be played exists for suggestions"), links(("c-playable", "2.5"))),
    ("REQ-REC-07", na("Home has no suggestion shelves today"), links(("c-shelves", "2.6"), ("q-night", "5.1"))),
    ("REQ-REC-08", na("no suggestion carries a reason today"), links(("c-shelves", "2.6"))),
    ("REQ-REC-09", na("no mix page exists; the playlist page is reused"), links(("c-shelves", "2.6"))),
    ("REQ-REC-10", cite(A + "playback/queue_model.dart", 461, "List<int> _shuffled(List<int> input) {"), links(("c-shuffle", "2.8"), ("m-shuffle", "6.1"))),
    ("REQ-REC-11", cite(A + "playback/queue_model.dart", 461, "_shuffled"), links(("c-shuffle", "2.8"))),
    ("REQ-REC-12", na("there is no Smart Shuffle yet"), links(("c-shuffle", "2.8"), ("m-sugg", "6.2"))),
    ("REQ-REC-13", cite(A + "playback/playback_engine.dart", 745, "shuffle: shuffle || _queue.shuffle"), links(("f-tap", "F3"), ("c-shuffle", "2.8"))),
    ("REQ-REC-14", na("no radio exists; the song menu has no Go to radio"), links(("c-radio", "2.7"), ("q-radio", "5.2"))),
    ("REQ-REC-15", na("no radio exists to continue"), links(("c-radio", "2.7"))),
    ("REQ-REC-16", na("there is no Not for me and no recs/feedback route"), links(("c-feedback", "2.9"))),
    ("REQ-REC-17", cite(A + "app/playback_providers.dart", 357, "With [isPrivate] true"), links(("c-feedback", "2.9"), ("s-rec", "7"))),
    ("REQ-REC-18", na("the first-run artist picks are not built"), links(("c-profile", "2.3"))),
    ("REQ-REC-19", na("nothing is made, so nothing is shared yet"), links(("s-rec", "7"))),
    ("REQ-REC-20", na("nothing exists to measure (M-13)"), links(("c-cost", "2.10"))),
    ("REQ-REC-21", cite(S + "scheduler.py", 92, "class Scheduler:"), links(("c-cost", "2.10"), ("q-night", "5.1"))),
    ("REQ-REC-22", na("the phone keeps no shelves today"), links(("c-shelves", "2.6"))),
    ("REQ-REC-23", cite(S + "addons/recommendations.py", 13, "running=lambda settings: OFF,"), links(("f-stub", "F2"), ("c-thin", "2.2"))),
    ("REQ-REC-24", na("decided (A-8, D-88): no audio analysis now"), links(("c-ladder", "2.4"))),
    ("REQ-REC-25", na("no measurement of quality exists yet"), links(("c-eval", "2.11"))),
    ("REQ-REC-26", cite(A + "features/common/widgets.dart", 406, "class ShufflePlayButtons"), links(("c-shuffle", "2.8"), ("m-shuffle", "6.1"))),
    ("REQ-REC-27", na("there is no block and no hidden artist"), links(("c-feedback", "2.9"))),
    ("REQ-REC-28", na("there is no block and no hidden artist"), links(("c-feedback", "2.9"))),
    ("REQ-REC-29", na("there is no Not for me sheet"), links(("c-feedback", "2.9"))),
    ("REQ-REC-30", na("no suggestion note exists to be said once"), links(("c-notes", "2.12"))),
]))

s2 = [fig("dg-rec-components", "Diagram RC-1 · Suggestions", comp("tdrc1", "Suggestions", [
    ("Phone", 10, 330, [("shelf", "Home shelves (cache)", "open with no server", "b b-warn"), ("shuf", "QueueModel + ShuffleMode", "off · shuffle · smart", "b b-warn"),
                        ("cat", "EncoreCatalogueClient (proposed)", "replaces DeezerClient", "b b-warn"), ("fb", "Not for me / Block sheet", "Undo 5 s", "b b-dash")]),
    ("The Encore server", 380, 350, [("recs", "recs/ (proposed)", "profile · ladder · shelves · radio", "b b-dash"), ("sched", "scheduler.py", "kind suggest, background pool", "b b-acc"),
                                     ("catal", "catalogue.py", "cached for everybody", "b b-acc"), ("db", "encore.db", "play_event + taste tables", "b b-acc")]),
    ("Outside", 770, 170, [("nd", "Navidrome", "getSimilarSongs", "b"), ("dz", "the catalogue", "only when on", "b")]),
], [("shelf", "recs"), ("cat", "catal"), ("recs", "nd"), ("catal", "dz")], foot="recs/ reads and writes encore.db and is started by the scheduler · dashed: proposed · orange: what changes on the phone"),
    "Every list is made on the server; the phone only asks its own server and keeps the last answer.")]
s2.append(anchor("c-thin", "2.2 The thin client first (" + rq("REQ-REC-01") + ", " + rq("REQ-REC-23") + ")"))
s2.append(ul([
    "A new " + cite(A + "data/catalogue/encore_catalogue_client.dart", 18, "class EncoreCatalogueClient implements CatalogueClient") + " implements the same <code>CatalogueClient</code> over the server’s existing routes (<code>catalogue/search</code>, <code>catalogue/artists/{id}</code>, <code>catalogue/albums/{id}</code>, <code>catalogue/genres</code>); the provider at " + cite(A + "features/requests/request_providers.dart", 50, "final catalogueClientProvider =") + " and the background sync use it; <code>DeezerClient</code> is deleted from the app, and " + prop(AT + "no_outside_calls_test.dart") + " fails when any file under <code>app/lib</code> names an outside host.",
    "When the server lists no <code>catalogue</code> feature, the phone shows library results only and the one line “Search finds songs on your server only.”",
    "The add-on’s state reads a setting " + prop("ENCORE_SUGGESTIONS") + " (default on) instead of <code>OFF</code>; " + cite(S + "routes/info.py", 55, '"features": [') + " lists " + prop("suggestions") + " when on; off removes shelves, Go to radio and the third shuffle state from every app, and deletes nothing learned.",
]))
s2.append(anchor("c-profile", "2.3 The profile (" + rq("REQ-REC-02") + ", 03, 18)"))
s2.append(p("Made per person by " + prop(S + "recs/profile.py") + " only from that person’s own rows: plays (" + cite(S + "migrations/0001_initial.sql", 105, "play_event") + "), likes, saved albums, followed artists, playlists, Not for me and the first-run picks, with the weights of docs/20 §1 (−10 a hidden song; +2 a picked artist). Two readings by exponential decay: recent (half-life 30 days) and long-term (one year); artist and genre affinity; adventurousness = the share of the last 90 days’ plays on artists first heard in that window. Fewer than 20 plays: “Just starting out” shelves from the picks, the likes and the library’s most played artists; no plays on the server: “Start with something” from the library’s artists. Deleting a person deletes the profile (foreign keys with <code>ON DELETE CASCADE</code>)."))
s2.append(anchor("c-ladder", "2.4 The ladder of sources (" + rq("REQ-REC-04") + ", 05, 24)"))
s2.append(tbl(["Rung", "Source", "When", "Outside call"], [
    ("1", "the library: tags, same session, same album and artist, own past not played for months", "always", "none"),
    ("2", "Navidrome’s similar songs (" + cite(S + "navidrome.py") + " gains <code>similar_songs(id)</code> over <code>getSimilarSongs</code>)", "when it answers within 2 s", "Navidrome’s own (ListenBrainz by default, R-26)"),
    ("3", "the catalogue’s related artists and their top songs, through " + cite(S + "catalogue.py", 702, '"top", f"/artist/{artist_id}/top"') + " plus a proposed <code>related</code> call, cached 30 days for everybody", "catalogue on", "artist names only"),
    ("4", "audio analysis", "decided (A-8, D-88): not now; later through the music server’s plugin route", "none"),
]))
s2.append(p("Catalogue off or no internet: rungs 1 and 2 only, every list says “Made from your library”, and a test asserts no outside request was opened."))
s2.append(anchor("c-playable", "2.5 What can be played (" + rq("REQ-REC-06") + ")"))
s2.append(p(prop(S + "recs/playable.py") + " keeps an item only if it is in the library (a file the music server has) or the YouTube add-on is on and the song already resolved; an item that could be obtained (Soulseek on and the person may ask) goes only to the row “Not in your library yet” with Ask for this; anything else is dropped. A shuffle or a radio never holds an item of the last kind."))
s2.append(anchor("c-shelves", "2.6 Shelves, reasons, mixes, the phone’s copy (" + rq("REQ-REC-07") + ", 08, 09, 22)"))
s2.append(ul([
    "Order and refresh: Made for you (2–6 mixes of 30, ~40 % new, nightly), Because you play X (the three latest artists, nightly), New from artists you love (daily, one bell entry per release, no phone notification unless switched on: the BRW page’s ReleaseCheck), Rediscover and Deeper cuts (weekly), Not in your library yet. No song in two shelves; at most two by one artist in a row of ten.",
    "Each item carries <code>reason</code> (" + prop("{kind, artist?, months?}") + "); the phone turns it into the sentence under the title, in the secondary colour, the same on every surface.",
    "A mix opens the playlist page (S-17) read-only: a four-cover collage, “Made for you 1” and its main artists, “changes tonight”, Play, Shuffle, Save as playlist (copies today’s songs), Not for me on each row.",
    "The phone keeps the last answer in " + prop("rec_shelf_cache") + " (drift) with its <code>made_at</code>, and draws it with no server; radio and Smart Shuffle say they need the server.",
]))
s2.append(anchor("c-radio", "2.7 Radio (" + rq("REQ-REC-14") + ", " + rq("REQ-REC-15") + ")"))
s2.append(p("Go to radio on a song, album or artist menu calls " + prop("GET recs/radio?seed=KIND:ID") + "; the server answers the first 10 within 2 s (rung 1 first, the rest added when they come) and 40 more in a second call; at five left the phone asks " + prop("GET recs/radio?seed=…&amp;after=CURSOR") + " for twenty more. The server keeps the last 100 songs of that radio so none repeats within 100. The place reads “Radio · Marlow Park”."))
s2.append(anchor("c-shuffle", "2.8 Three shuffle states (" + rq("REQ-REC-10") + ", 11, 12, 13, 26)"))
s2.append(ul([
    "The queue’s boolean becomes " + prop("enum ShuffleMode { off, shuffle, smart }") + "; the button (" + cite(A + "features/common/widgets.dart", 406, "class ShufflePlayButtons") + ", " + cite(A + "features/player/now_playing_screen.dart", 456, "Icons.shuffle_rounded") + ") steps off → shuffle → smart with a one-line message; two states when suggestions are off. The state is kept per list in " + prop("list_shuffle_state") + ". The media session maps smart to its shuffle-all mode.",
    "<b>Fewer repeats</b> (default; Standard under Settings, Playback): five orders from <code>_shuffled</code>, each scored by the sum over songs played in the last 7 days (from the phone’s " + cite(A + "data/db/tables.dart", 332, "class PlayHistory extends Table") + ") of <code>(n − position) / n</code>; the lowest score wins. Offline, and every client repeats the rule.",
    "<b>Smart</b>: on a list of at least 10, the phone asks " + prop("GET recs/smart?list=ID") + " and places one suggestion after every four songs, each marked with a sparkle and “Suggested” in the queue, Now playing and the notification; Add to &lt;list&gt; keeps it; Not for me removes it; a skip under 30 s counts −1. Not in a Jam, not offline, not on a short list.",
    "<b>A tap while shuffled</b> (F3): the engine calls a new " + prop("QueueModel.playNow(orderIndex)") + " that moves the tapped song to the cursor and keeps every other position, instead of <code>replace</code>.",
]))
s2.append(anchor("c-feedback", "2.9 Not for me, Block, and what the person controls (" + rq("REQ-REC-16") + ", 17, 27, 28, 29)"))
s2.append(ul([
    "The sheet (on suggested rows only): This song; This artist; Block this artist; each with one line and Undo for 5 s. On the person’s own rows the song menu says Don’t suggest this.",
    "Block: set from the artist page, a song’s menu and the sheet; never in any suggestion; in the person’s own lists a blocked artist’s songs show “Blocked”, greyed, and are skipped by Play, Next and shuffle, with Play anyway; a tap on purpose elsewhere plays. Unblock on the artist’s banner and Settings, Suggestions, Blocked artists.",
    "Settings, Privacy: Show suggestions; Suggestions you hid; Reset what suggestions know (asks first; keeps plays, likes, playlists); the outside services asked in the last run and what each learns.",
    "Private listening already sends nothing (" + cite(A + "app/playback_providers.dart", 357, "With [isPrivate] true") + "), so a private play cannot feed the profile.",
]))
s2.append(anchor("c-cost", "2.10 Cost and schedule (" + rq("REQ-REC-20") + ", " + rq("REQ-REC-21") + ")"))
s2.append(p("The pass is a scheduler kind " + prop("suggest") + " in the background pool, after <code>measure</code> (" + cite(S + "scheduler.py", 92, "class Scheduler:") + "): it never runs while a person waits. Nightly at 03:00 local, after 20 new plays, and once at start or wake when " + prop("recs_run.at") + " is older than 24 h (a laptop or a Pi that slept). Budget: 2 s of processor per person for 10,000 plays on a Pi 4 (M-13), at most 100 outside calls per person per night through the catalogue’s budget."))
s2.append(anchor("c-eval", "2.11 How we know it is good (" + rq("REQ-REC-25") + ")"))
s2.append(p(prop("tools/rec_eval.py") + " replays made-up histories (and real ones only with each person’s consent): recommend from history up to day d, count the next week’s plays found in the shelves (hit rate at 30) against a “related artists only” baseline; the target is 20 % better. Online, the share of shown items played 30 s or saved, per shelf, as counts on the HST usage page (rule of three)."))
s2.append(anchor("c-notes", "2.12 Notes said once (" + rq("REQ-REC-30") + ")"))
s2.append(p("A " + prop("NoteLedger") + " on the phone keyed by cause (server unreachable, suggestions off, block in a Jam) shows each sentence once, clears it when the cause goes, never as a phone notification, read by TalkBack as one sentence."))

s3 = [anchor("d-rec", "3.1 Data"), tbl(["Table", "Columns", "Change"], [
    (prop("taste"), "person, horizon (recent|long), kind (artist|genre), key, weight, made_at", "NEW, migration " + prop("0030_suggestions.sql")),
    (prop("rec_shelf"), "person, shelf, made_at, items (JSON with reasons)", "NEW"),
    (prop("rec_feedback"), "person, target (song ref|artist), kind (not_song|not_artist|block), at", "NEW"),
    (prop("rec_radio"), "person, seed, cursor, last_100 (JSON)", "NEW"),
    (prop("recs_run"), "person, at, plays_since, calls", "NEW"),
    ("person settings", prop("suggestionsShown") + ", " + prop("shuffleStyle"), "two keys"),
    ("phone (drift)", prop("rec_shelf_cache") + ", " + prop("list_shuffle_state"), "schema +1"),
]), p("Every table has <code>person … ON DELETE CASCADE</code>. Rollback: the tables are dropped by the down step and nothing else reads them. An older app sees the new feature word and ignores it. No phone, visitor or public address is stored; <code>play_event.device</code> is not read by the profile (P3-34).")]
s4 = [anchor("i-rec", "4.1 Routes"), tbl(["Route", "Answer", "Refusals"], [
    (prop("GET recs/home"), "{shelves:[{id, title, made_at, items:[{song, reason}]}], madeFromLibrary}", "404 “Suggestions are off on this server.”; 403 “You switched suggestions off.”"),
    (prop("GET recs/radio?seed=&amp;after="), "{items, cursor}", "404 as above; 404 “That song is not on this server.”"),
    (prop("GET recs/smart?list="), "{items}", "409 “Smart Shuffle needs a list of at least 10 songs.”"),
    (prop("POST recs/feedback") + " · " + prop("DELETE recs/feedback/{id}"), "{id}", "400 “Say what is not for you: a song or an artist.”"),
    (prop("POST recs/reset"), "{}", "—"),
]), h3("Outside calls"), p("Only by the server: Navidrome’s similar songs, and the catalogue (artist names only) when on.")]
q_night = seq2("tdrc2", "The pass and Home", ["Scheduler", "recs/", "encore.db", "catalogue", "Phone"], [
    ("m", 0, 1, "suggest(person): nightly, 20 plays, or missed"),
    ("m", 1, 2, "read own rows; write taste"),
    ("alt", "catalogue on"),
    ("m", 1, 3, "related artists (cached 30 days)"),
    ("else", "off or no internet"),
    ("self", 1, "rungs 1 and 2: Made from your library"),
    ("end",),
    ("m", 1, 2, "rec_shelf (only what can be played)"),
    ("m", 4, 1, "GET recs/home"),
    ("m", 1, 4, "shelves with reasons; the phone keeps them", True),
])
q_radio = seq2("tdrc3", "Go to radio", ["Person", "Phone", "recs/"], [
    ("m", 0, 1, "Go to radio on a song"),
    ("m", 1, 2, "GET recs/radio?seed=song:ID"),
    ("alt", "server unreachable"),
    ("m", 1, 0, "A radio needs your server, and it cannot be reached.", True),
    ("end",),
    ("m", 2, 1, "10 now, 40 next", True),
    ("note", 1, "five left: ask for twenty more"),
])
s5 = [anchor("q-night", "5.1 The pass"), fig("dg-rec-night", "Diagram RC-2 · The pass and Home", q_night, "The pass runs in the background pool; with the catalogue off it uses the library alone."),
      anchor("q-radio", "5.2 Radio"), fig("dg-rec-radio", "Diagram RC-3 · Go to radio", q_radio, "The first sound within 2 s; the radio refills itself.")]
m_shuffle = sm("tdrc4", "The shuffle button", 940, 190, {
    "off": (40, 70, 160, 50, "off", "the list's order", "b"),
    "sh": (380, 70, 180, 50, "shuffle", "Fewer repeats or Standard", "b b-info"),
    "smart": (720, 70, 180, 50, "Smart Shuffle", "1 in 5 suggested", "b b-acc"),
}, [
    ("off", "r", "sh", "l", "tap", {"at": (290, 64)}),
    ("sh", "r", "smart", "l", "tap (suggestions on)", {"at": (640, 64)}),
    ("smart", "b", "off", "b", "tap", {"via": [(810, 165), (120, 165)], "at": (465, 158)}),
])
m_sugg = sm("tdrc5", "A suggestion in the queue", 940, 190, {
    "q": (40, 70, 170, 50, "Suggested", "sparkle + reason", "b b-info"),
    "kept": (380, 70, 170, 50, "kept", "added to the list", "b b-acc"),
    "gone": (720, 70, 170, 50, "removed", "Not for me / skip < 30 s", "b"),
}, [
    ("q", "r", "kept", "l", "Add to the list", {"at": (295, 64)}),
    ("q", "b", "gone", "b", "Not for me (Undo 5 s)", {"via": [(125, 165), (805, 165)], "at": (465, 158)}),
])
s6 = [anchor("m-shuffle", "6.1 The button"), fig("dg-rec-sm-shuffle", "Diagram RC-4 · The shuffle button", m_shuffle, "Three states, one tap each; two when suggestions are off."),
      anchor("m-sugg", "6.2 A suggestion"), fig("dg-rec-sm-sugg", "Diagram RC-5 · A suggestion in the queue", m_sugg, "A suggestion is kept or removed in place.")]
s7 = [anchor("s-rec", "7.1 Privacy"), tbl(["Question", "Answer"], [
    ("Whose plays make a profile", "Only that person’s; never another person’s."),
    ("What the Host sees", "Whether suggestions are on, and counts (rule of three)."),
    ("What leaves the server", "Artist names asked of the catalogue, cached for everybody 30 days; the privacy text says “Deezer learns that someone at this server likes an artist, not who”."),
    ("Private listening", "Sends nothing (built), so it feeds nothing."),
    ("Privacy (P3-34)", "No phone, visitor or public address is stored or used."),
])]
s8 = [tbl(["Operation", "Budget", "Class"], [("Home shelves open", "from the phone’s copy within REQ-NFR-02", "I"), ("Radio first sound", "≤ 2 s", "L"), ("The pass", "≤ 2 s CPU per 10,000 plays on a Pi 4 (M-13)", "S")])]
s9 = [ul(["A browser client asks the same <code>recs/</code> routes and repeats the Fewer repeats rule; it never asks the catalogue itself (ADR-R38)."])]
s10 = [anchor("t-rec", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-REC-01", rq("REQ-REC-01"), "no outside host named in app/lib; catalogue off means library only", prop(AT + "no_outside_calls_test.dart")),
    ("TC-REC-02", rq("REQ-REC-02") + ", 03", "profiles from made-up histories", prop(T + "test_recs_profile.py")),
    ("TC-REC-05", rq("REQ-REC-05"), "no outside request with the catalogue off", prop(T + "test_recs_offline.py")),
    ("TC-REC-11", rq("REQ-REC-11") + ", 13", "Fewer repeats score; a tap keeps the order", cite(AT + "playback/queue_model_test.dart")),
    ("TC-REC-15", rq("REQ-REC-15"), "no repeat within 100", prop(T + "test_recs_radio.py")),
    ("TC-REC-25", rq("REQ-REC-25"), "hit rate beats the baseline by 20 %", prop("tools/rec_eval.py")),
])]
s11 = [tbl(["#", "Slice", "Undo"], [("1", "The phone’s catalogue through the server (F1)", "the previous app"), ("2", "A tap keeps the shuffle (F3); three states; Fewer repeats", "Standard style"),
                                   ("3", "Profile, ladder, shelves, the pass", "ENCORE_SUGGESTIONS=0"), ("4", "Radio, Smart Shuffle", "the same switch"), ("5", "Not for me, Block, privacy page", "the down migration")])]
s12 = [tbl(["#", "Risk", "What would prove it"], [("R1", "Library-only shelves feel thin on a 22-song library.", "TC-REC-18 on the rig shows at least one non-empty shelf."),
                                                 ("R2", "The pass is too slow on a Pi.", "M-13 under 2 s per 10,000 plays.")])]
disagreements = [disagreement_row("docs/20 §2 (cold start)", "country charts from the catalogue first", "nothing built", "the library first, charts only when the catalogue is on", "the baseline")]
decided = ["<b>The phone’s catalogue questions go to the server first</b> (F1), before any suggestion is built.",
           "<b>A tap in a shuffled list moves that song to now</b> and keeps every other position.",
           "<b>The pass is a background-pool scheduler kind</b> that makes up a missed night at start.",
           "<b>Audio analysis is not built now</b>, decided (A-8, D-88)."]
plain = ("<p>This page is about suggestions: Made for you, radio, Smart Shuffle, and saying “not for me”. Today the phone asks an outside catalogue by itself, which it must not; that is fixed first. "
         "Then the server makes a taste profile per person from only that person’s plays, builds lists from the library first and outside help only when the Host allows it, and says why each song was suggested. "
         "The shuffle button gets three states. A person can hide a song, hide an artist, or block one.</p>")
sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
E = {"01": ["f-thin", "c-thin"], "02": ["c-profile", "d-rec"], "03": ["c-profile"], "04": ["c-ladder"], "05": ["c-ladder"], "06": ["c-playable"], "07": ["c-shelves", "q-night"], "08": ["c-shelves"],
     "09": ["c-shelves"], "10": ["c-shuffle", "m-shuffle"], "11": ["c-shuffle"], "12": ["c-shuffle", "m-sugg"], "13": ["f-tap", "c-shuffle"], "14": ["c-radio", "q-radio"], "15": ["c-radio"],
     "16": ["c-feedback"], "17": ["c-feedback", "s-rec"], "18": ["c-profile"], "19": ["s-rec"], "20": ["c-cost"], "21": ["c-cost", "q-night"], "22": ["c-shelves"], "23": ["f-stub", "c-thin"],
     "24": ["c-ladder"], "25": ["c-eval"], "26": ["c-shuffle", "m-shuffle"], "27": ["c-feedback"], "28": ["c-feedback"], "29": ["c-feedback"], "30": ["c-notes"]}
entries = {"REQ-REC-" + k: v for k, v in E.items()}
rc = write_td_page(area="REC", fname="td-rec.html", title="suggestions", lead="The thin-client fault first, then the profile, the ladder of sources, shelves, radio, three shuffle states, Not for me and Block.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagreements, touched_exists=[])
sys.exit(rc)
