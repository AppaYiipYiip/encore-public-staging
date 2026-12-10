"""td-brw.html: the technical design of browsing (REQ-BRW): Home offline, the Friends shelf, genre and discography pages, Recently
played, song credits, following artists. python td_brw.py (from gen/); exit 1 on a lint hole."""
import sys

from td_common import *  # noqa: F401,F403

A = "app/lib/"
S = "server/encore_server/encore_server/"
T = "server/encore_server/tests/"

faults = []
faults.append('<div class="td-fault" id="f-friends">' + h3("F1 · The Friends shelf asks a service an Encore server does not have (" + rq("REQ-BRW-03") + ", PARTIAL)") + p(
    "The shelf draws one card per friend who shares (" + cite(A + "features/people/friends_shelf.dart", 10, "List<Widget> friendsShelf") + "); its list comes from the older people service when there is one (" +
    cite(A + "features/people/people_providers.dart", 95, "peopleServiceProvider.future") + "), and on an Encore server it is always empty, by design: " +
    cite(A + "data/encore/encore_people.dart", 87, "const Result.ok(<FriendActivity>[])") + " (“Friend activity is not on an Encore server yet”: " + cite(A + "data/encore/encore_people.dart", 89, "Friend activity is not on an Encore server yet") +
    "). The shelf hides itself when empty, so nothing is wrong on screen; the feature simply does not exist on Encore. <b>Design:</b> the activity comes from the Encore server, under the visibility of " + rq("REQ-SOC-08") + " (2.3).") + "</div>")
faults.append('<div class="td-fault" id="f-releases">' + h3("F2 · Following an artist is stored but nothing comes of it (" + rq("REQ-BRW-11") + ", PARTIAL)") + p(
    "The server keeps a person’s follows (" + cite(S + "routes/library.py", 146, '@router.put("/follows/{artist_id}")') + ", kind <code>follow_artist</code>: " + cite(S + "migrations/0001_initial.sql", 75, "follow_artist") +
    "), and the bell knows a <code>release</code> kind, but nothing makes one (" + cite(S + "notifications.py", 20, "`release` and `jam` are made by their own services later") + "); the app has no Follow button and no Following list (a search of <code>app/lib</code> for follow finds none). <b>Design:</b> a release check on the server (2.6).") + "</div>")

s1 = [p("Code read on 10 Dec 2026 at <b>" + code_commit() + "</b>.")]
s1.append(covered_table([
    ("REQ-BRW-02", cite(A + "features/providers.dart", 176, "watchServerList(key)") + " (Home reads the phone’s copy)", links(("c-home", "2.2"), ("m-home", "6.1"), ("t-brw", "10"))),
    ("REQ-BRW-03", cite(A + "data/encore/encore_people.dart", 87, "const Result.ok(<FriendActivity>[])"), links(("f-friends", "F1"), ("c-friends", "2.3"), ("i-brw", "4"))),
    ("REQ-BRW-06", cite(A + "features/catalogue/genre_screen.dart", 152, "Could not load this genre") + ", " + cite(A + "features/catalogue/artist_sections.dart", 190, "Show all"), links(("c-genre", "2.4"), ("m-genre", "6.2"))),
    ("REQ-BRW-07", cite(A + "data/db/tables.dart", 332, "class PlayHistory extends Table") + ", " + cite(S + "library.py", 361, "def my_plays("), links(("c-recent", "2.5"), ("q-recent", "5.1"))),
    ("REQ-BRW-09", cite(S + "migrations/0001_initial.sql", 36, "artists") + " (the only credit there is)", links(("c-credits", "2.7"), ("d-brw", "3"))),
    ("REQ-BRW-11", cite(S + "routes/library.py", 146, "/follows/{artist_id}") + ", " + cite(S + "notifications.py", 21, "KINDS"), links(("f-releases", "F2"), ("c-follow", "2.6"), ("d-brw", "3"), ("q-release", "5.2"))),
    ("REQ-BRW-01", cite(A + "features/home/home_screen.dart", 55, "serverAlbumListProvider('server.recent')"), links(("c-home", "2.2"))),
    ("REQ-BRW-08", cite(S + "notifications.py", 61, '"notification.new"'), links(("c-follow", "2.6"))),
]))

s2 = [fig("dg-brw-components", "Diagram B-1 · Browsing", comp("tdb1", "Browsing", [
    ("The phone", 10, 330, [("home", "HomeScreen", "shelves from the phone's copy", "b b-acc"), ("friends", "friends_shelf.dart", "empty on Encore (F1)", "b b-warn"),
                            ("genre", "genre_screen + artist_sections", "one card for two states", "b b-warn"), ("recent", "Recently played (proposed)", "plays, newest first, by day", "b b-dash"),
                            ("follow", "Follow, Following (proposed)", "artist page, Library", "b b-dash")]),
    ("The Encore server", 370, 330, [("lib", "routes/library.py", "follows, likes, saved", "b b-acc"), ("plays", "GET me/plays", "the person's history", "b b-acc"),
                                     ("activity", "activity (proposed)", "what a friend plays, if shared", "b b-dash"), ("releases", "release check (proposed)", "follows → the bell", "b b-dash"),
                                     ("news", "notifications.py", "the bell", "b b-acc")]),
    ("Outside", 730, 200, [("cat", "Catalogue (Deezer)", "an artist's releases", "b")]),
], [("recent", "plays"), ("follow", "lib"), ("friends", "activity", {"dashed": True}), ("releases", "cat", {"dashed": True}), ("releases", "news", {"dashed": True})],
    foot="dashed: proposed · orange: what is partial"),
    "Home and most pages read the phone’s own copy; the history, the follows and the bell are on the server. Friend activity and the release check are the new server pieces.")]
s2.append(anchor("c-home", "2.2 Home with no network (" + rq("REQ-BRW-02") + ")"))
s2.append(p("Every shelf of Home reads the phone’s database (the server’s lists are kept as ids: " + cite(A + "features/providers.dart", 176, "watchServerList(key)") + "; the albums by id: " + cite(A + "features/providers.dart", 183, "watchAlbumsByIds(ids)") +
            "). So Home with the server stopped depends on one thing: that the library’s repository exists, which is the root the player’s page found behind “no songs” (H1 to H3 of " + rq("REQ-PLR-03") + ", " +
            cite(A + "app/providers.dart", 107, "final libraryRepositoryProvider") + "). Home is not designed again here; it gets the timed cold start of " + rq("REQ-NFR-02") + " with the server stopped, and the proof tests of the player’s page."))
s2.append(anchor("c-friends", "2.3 The Friends shelf from Encore (" + rq("REQ-BRW-03") + ")"))
s2.append(p(prop("GET friends/activity") + " answers, for each friend whose setting lets this person see their listening (" + rq("REQ-SOC-08") + ", through the one visibility function of " + rq("REQ-SRV-05") + "), the song now playing and when it started. "
            "The server already knows each person’s playing song (<code>playback_state</code>) and does not store anything new for it. The phone’s Encore people API (" + cite(A + "data/encore/encore_people.dart", 86, "friends() async") +
            ") calls it instead of answering empty, and <code>sharesListening</code> becomes true when the server lists " + prop("friend-activity") + ". The 30-second look while the shelf is visible stays (" + cite(A + "features/people/people_providers.dart", 172, "Duration(seconds: 30)") + ")."))
s2.append(anchor("c-genre", "2.4 Genre, mood and discography pages (" + rq("REQ-BRW-06") + ")"))
s2.append(ul([
    "The genre page splits its one failure card (" + cite(A + "features/catalogue/genre_screen.dart", 152, "Could not load this genre") + ") into two states: <b>failed</b> (a sentence and Try again) and <b>empty</b> (“Nothing in this genre yet”), and keeps its two away sentences (" + cite(A + "features/common/away_words.dart", 32, "Browsing needs a connection.") + ").",
    "A " + prop("DiscographyScreen") + " (drawing S-21) replaces the in-place expansion of a catalogue artist (" + cite(A + "features/catalogue/artist_sections.dart", 190, "Show all") + ") and gives the library artist’s grid a Show all: one page, filter chips as the artist page, the same four states.",
]))
s2.append(anchor("c-recent", "2.5 Recently played (" + rq("REQ-BRW-07") + ")"))
s2.append(p("A " + prop("RecentlyPlayedScreen") + " lists the phone’s own plays (" + cite(A + "data/db/tables.dart", 332, "class PlayHistory extends Table") + "), merged with the server’s history pages (" + cite(S + "library.py", 361, "def my_plays(") +
            ") for plays made on the person’s other devices, newest first, grouped by day in the phone’s time zone. A play made with private listening on is never recorded in the first place (" + cite(A + "app/playback_providers.dart", 150, "isPrivate: () => ref.read(settingsProvider).privateListening") +
            "), so the list needs no filter of its own. Empty: “Songs you play show up here.”"))
s2.append(anchor("c-follow", "2.6 Follow artists, and hear about new releases (" + rq("REQ-BRW-11") + ")"))
s2.append(ul([
    "<b>Phone:</b> a Follow button on both artist pages, calling the existing " + cite(S + "routes/library.py", 146, "/follows/{artist_id}") + " through the outbox (so it works offline); a Following list in Your Library; a shelf “New from artists you follow” on Home.",
    "<b>Server:</b> " + prop("ReleaseCheck") + ", a daily background errand: for each artist anybody follows (deduplicated across people), it asks the catalogue for releases newer than the last one seen, paced by the catalogue’s existing gate, and adds a <code>release</code> item to the bell of each follower (" + cite(S + "notifications.py", 49, "if kind not in KINDS") + ", once per release by the <code>dedupe</code> key).",
    "<b>Privacy:</b> the catalogue is asked about an artist, never about a person: who follows whom is never sent out (the card’s rule). One question per artist whatever the number of followers.",
    "<b>Notification:</b> the category “New music from artists you follow”, off by default (ADR-R44), wakes the phone only through the route of " + rq("REQ-SRV-12") + "; until then the item waits in the bell.",
]))
s2.append(anchor("c-credits", "2.7 Song credits (" + rq("REQ-BRW-09") + ")"))
s2.append(p("Today a song carries its artists, album artist, ISRC and catalogue ids (" + cite(S + "migrations/0001_initial.sql", 33, "CREATE TABLE song_ref") + "), and its source (" + cite(S + "migrations/0014_ref_artist_facts.sql", 19, "uploader") +
            "). " + prop("GET refs/{sr}/credits") + " answers what is known (performers, the album artist, the source: the user’s file, YouTube’s uploader, the catalogue), plus writers and producers when the catalogue has them for the ISRC, cached in " + prop("ref_credit") + "; each part not known says “Not known”. The screen is S-25."))

s3 = [anchor("d-brw", "3.1 Tables"), tbl(["Store", "Table", "Columns", "Change"], [
    ("encore.db", "<code>library_item</code> (kind follow_artist)", "person; kind; target; …", "none"),
    ("encore.db", prop("release_seen"), "artist TEXT PK (catalogue id); last_release_id TEXT; last_release_at INT; checked_at INT", "NEW"),
    ("encore.db", prop("ref_credit"), "ref TEXT (no foreign key, a cache); role TEXT (writer, producer, performer); name TEXT; source TEXT; fetched_at INT; PK (ref, role, name)", "NEW"),
    ("phone", "<code>PlayHistory</code> (" + cite(A + "data/db/tables.dart", 332, "class PlayHistory") + ")", "id; serverId; trackId; playedAtMs; listenedMs; source", "none"),
]), h3("3.2 Steps"), tbl(["Step", "What", "Rollback", "An older app"], [
    ("M1", "<code>release_seen</code>, <code>ref_credit</code> (the next free numbers at merge); the janitor lists <code>ref_credit.ref</code> as keeping nothing alive", "the image back with the backup", "sees release items in the bell as plain notices"),
]), p("Never stored: a phone’s or a visitor’s address (P3-34). The release check stores artists and releases, never who asked.")]

s4 = [anchor("i-brw", "4.1 Routes"), tbl(["Route", "Request → answer", "Errors", "Who", "Repeat safe"], [
    ("<code>PUT|DELETE follows/{artist}</code> (" + cite(S + "routes/library.py", 146, "/follows/{artist_id}") + ")", "→ the item", "401", "the person", "yes"),
    ("<code>GET me/plays</code> (" + cite(S + "routes/playlists.py", 127, '@router.get("/me/plays")') + ")", "<code>limit, cursor</code> → <code>{items, nextCursor}</code>", "401", "the person (never another’s)", "yes"),
    (prop("GET friends/activity"), "→ <code>[{person, name, song, startedAt}]</code> for friends who share with this person", "401", "a signed-in person", "yes"),
    (prop("GET refs/{sr}/credits"), "→ <code>{performers, albumArtist, writers?, producers?, source}</code>", "404", "a signed-in person", "yes"),
]), h3("4.2 Live channel"), p("No new message: a release arrives as <code>notification.new</code>."),
    h3("4.3 Outside calls"), p("The catalogue: an artist’s releases (daily, per followed artist) and a song’s credits by ISRC (once, cached). Never a person’s name or follows.")]

q_recent = seq2("tdb2", "Opening Recently played", ["Person", "Phone", "Encore server"], [
    ("m", 0, 1, "open Recently played"),
    ("self", 1, "the phone's own plays, by day"),
    ("m", 1, 0, "first rows (no network needed)", True),
    ("alt", "online"),
    ("m", 1, 2, "GET me/plays (pages)"),
    ("m", 2, 1, "plays from the other devices", True),
    ("self", 1, "merge by (time, id); no duplicate"),
    ("else", "offline"),
    ("self", 1, "this phone's plays only; one line says so"),
    ("end",),
])
q_release = seq2("tdb3", "A new release from a followed artist", ["Release check", "Catalogue", "notifications", "Phone"], [
    ("self", 0, "daily: artists anybody follows (deduplicated)"),
    ("m", 0, 1, "releases of artist X newer than last seen"),
    ("alt", "a new one"),
    ("m", 1, 0, "release R", True),
    ("m", 0, 2, "add(release) for each follower, dedupe R"),
    ("m", 2, 3, "notification.new (open app); wake later (SRV-12)", True),
    ("else", "the catalogue rests or refuses"),
    ("self", 0, "stop; try at the next run (nothing remembered as seen)"),
    ("end",),
])
s5 = [anchor("q-recent", "5.1 Recently played"), fig("dg-brw-recent", "Diagram B-2 · Opening Recently played", q_recent, "The phone’s own plays show at once; the other devices’ plays join when the server answers."),
      anchor("q-release", "5.2 A new release"), fig("dg-brw-release", "Diagram B-3 · A new release from a followed artist", q_release,
      "Once a day the server asks the catalogue about each followed artist, never about a person, and puts one item in each follower’s bell.")]

m_home = sm("tdb4", "Home at a cold start", 940, 200, {
    "start": (30, 70, 150, 50, "app starts", "", "b"),
    "shown": (330, 20, 200, 50, "shelves from the copy", "no network needed", "b b-acc"),
    "fresh": (680, 20, 200, 50, "refreshed", "the sync arrived", "b b-acc"),
    "none": (330, 120, 200, 50, "no repository", "PLR-03 H1 to H3", "b b-bad"),
}, [
    ("start", "r-10", "shown", "l", "the profile row is read", {"via": [(255, 85), (255, 45)], "at": (255, 38)}),
    ("start", "r+10", "none", "l", "the database fails", {"via": [(255, 105), (255, 145)], "at": (255, 162)}),
    ("shown", "r", "fresh", "l", "server answers", {"at": (605, 38)}),
])
m_genre = sm("tdb5", "A genre page", 940, 190, {
    "loading": (30, 70, 150, 46, "loading", "skeleton", "b b-info"),
    "loaded": (330, 10, 150, 46, "loaded", "", "b b-acc"),
    "empty": (330, 70, 150, 46, "empty", "nothing yet", "b"),
    "failed": (330, 130, 150, 46, "failed", "Try again", "b b-bad"),
    "away": (650, 70, 220, 46, "away", "needs a connection / your server", "b b-warn"),
}, [
    ("loading", "r-10", "loaded", "l", "answer", {"via": [(255, 83), (255, 33)], "at": (255, 27)}),
    ("loading", "r", "empty", "l", "no items", {"at": (295, 86)}),
    ("loading", "r+10", "failed", "l", "error", {"via": [(255, 103), (255, 153)], "at": (255, 170)}),
    ("empty", "r", "away", "l", "network lost (any state)", {"at": (565, 87), "dashed": True}),
])
s6 = [anchor("m-home", "6.1 Home at a cold start"), fig("dg-brw-sm-home", "Diagram B-4 · Home at a cold start", m_home, "Home needs only the phone’s copy; the one way it shows nothing is the missing repository the player’s page investigates."),
      anchor("m-genre", "6.2 A genre page"), fig("dg-brw-sm-genre", "Diagram B-5 · A genre page", m_genre, "Failed and empty become two states with their own words; away keeps its two sentences.")]

s7 = [tbl(["Question", "Answer"], [
    ("Roles", "A person reads only their own plays (the server takes the person from the key: " + cite(S + "routes/playlists.py", 131, "The person is the token's") + "); friend activity only as each friend allows (" + rq("REQ-SOC-08") + ")."),
    ("Privacy (P3-34)", "No address of a phone or a visitor is stored. The release check asks about artists only; credits by ISRC only."),
    ("Logged", "The release check logs counts (artists asked, releases found), never a person or a title."),
])]

s8 = [tbl(["Operation", "Budget", "Where the time goes", "Measured"], [
    ("Home with the server stopped", rq("REQ-NFR-02") + " (cold start)", "the database open and the shelf queries", "not measured with the server stopped"),
    ("Recently played", "L · first rows ≤ 300 ms (" + rq("REQ-NFR-03") + ")", "one local query", "—"),
    ("Friend activity", "S", "one read of playback states", "—"),
    ("Release check", "J · daily, background", "one catalogue question per followed artist, at the catalogue gate’s pace", "—"),
])]

s9 = [ul(["A browser’s Home asks the server for the shelves it cannot keep locally (the same lists by id); Recently played is <code>GET me/plays</code> alone; follows, activity and credits are the same routes."])]

s10 = [anchor("t-brw", "10.1 Tests"), tbl(["Test", "Proves", "Level", "File"], [
    ("TC-BRW-02", rq("REQ-BRW-02"), "cold start timed with the server stopped; a widget test with no network", prop("app/test/features/home_offline_test.dart")),
    ("TC-BRW-03", rq("REQ-BRW-03"), "server: activity only for friends who share; the shelf hides when empty", prop(T + "test_friend_activity.py")),
    ("TC-BRW-06", rq("REQ-BRW-06"), "widget tests of the five states; the discography page", prop("app/test/features/genre_states_test.dart")),
    ("TC-BRW-07", rq("REQ-BRW-07"), "a day of plays grouped; private listening adds none; the merge has no duplicate", prop("app/test/features/recently_played_test.dart")),
    ("TC-BRW-09", rq("REQ-BRW-09"), "full and partial credits", prop(T + "test_credits.py")),
    ("TC-BRW-11", rq("REQ-BRW-11"), "server: one question per artist whatever the followers; one item per release per follower; nothing about a person sent out", prop(T + "test_release_check.py")),
])]

s11 = [anchor("o-brw", "11.1 Slices"), tbl(["#", "Slice", "Undo"], [
    ("1", "Recently played and the genre states (phone only)", "the previous build"),
    ("2", "Follow and Following on the phone (the server routes exist)", "the previous build"),
    ("3", "The release check (M1) and the Home shelf", "the image back with the backup; a Host switch stops the errand"),
    ("4", "Friend activity (with SOC) and credits", "feature words"),
])]

s12 = [anchor("r-brw", "12.1 Risks"), tbl(["#", "Risk", "What would prove it"], [
    ("R1", "Many followed artists make many catalogue questions a day.", "Count follows on a copy of the owner’s data; the gate paces them; spread over the day."),
    ("R2", "The catalogue may not have writers for most songs.", "Ask for 50 rig ISRCs once and count; the screen says Not known."),
])]

disagree = [disagreement_row("Card " + rq("REQ-BRW-03") + " (Today)", "“friends_shelf.dart exists and talks to the older people service”.", cite(A + "data/encore/encore_people.dart", 87, "const Result.ok(<FriendActivity>[])") + ": on an Encore server it is always empty by design",
                             "SHOULD", "The code: the shelf only works with the older service; on Encore the feature is MISSING behind it.")]

decided = [
    "<b>Home is not redesigned</b>: it already reads the phone’s copy; its one way to show nothing is the player page’s root cause, investigated there.",
    "<b>Friend activity comes from the playback state the server already keeps</b>, filtered by the one visibility function; nothing new is stored.",
    "<b>Recently played merges the phone’s plays with the server’s history</b>; private listening needs no filter because such plays are never recorded.",
    "<b>The release check asks about each followed artist once a day, never about a person</b>, and writes to the bell; the notification waits for the wake route.",
    "<b>Credits come from what the song carries plus the catalogue by ISRC</b>, cached; the rest says Not known.",
]

plain = ("<p>This page is about Home, the genre and artist pages, Recently played, song credits and following artists. Home already works from the phone’s own copy, so it opens without a network unless the deeper start-up problem of the player page strikes. "
         "The Friends shelf only works with an older add-on server and is always empty on Encore; following an artist is saved but nothing comes of it. The design adds the missing server pieces (what a friend plays, a daily check for new releases), "
         "Recently played, a discography page, and credits, each using what already exists where it can.</p>")

sections = {"s1": "".join(s1), "s2": "".join(s2), "s3": "".join(s3), "s4": "".join(s4), "s5": "".join(s5), "s6": "".join(s6), "s7": "".join(s7),
            "s8": "".join(s8), "s9": "".join(s9), "s10": "".join(s10), "s11": "".join(s11), "s12": "".join(s12)}
entries = {"REQ-BRW-02": ["c-home", "m-home", "t-brw"], "REQ-BRW-03": ["f-friends", "c-friends", "i-brw"], "REQ-BRW-06": ["c-genre", "m-genre"],
           "REQ-BRW-07": ["c-recent", "q-recent"], "REQ-BRW-09": ["c-credits", "d-brw"], "REQ-BRW-11": ["f-releases", "c-follow", "d-brw", "q-release"],
           "REQ-BRW-01": ["c-home"], "REQ-BRW-08": ["c-follow"]}
rc = write_td_page(area="BRW", fname="td-brw.html", title="browsing", lead="Home offline, the Friends shelf from Encore, genre and discography pages, Recently played, credits, and following artists.",
                   plain=plain, decided=decided, faults="".join(faults), sections=sections, entries=entries, extra_reqs=[], disagreements=disagree,
                   touched_exists=["REQ-BRW-01", "REQ-BRW-08"])
sys.exit(rc)
