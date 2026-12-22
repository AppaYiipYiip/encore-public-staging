from carry import *
import cards_new
import asbuilt

b = []
b.append(decided([
    "<strong>Slow scrolling in lists is owned by LST (REQ-LST-07) and by REQ-NFR-01 and 13</strong>, which apply to every list in this area (your library tabs, the artist page, a genre page, Recently played). This page does not repeat the number; it requires that these screens meet it.",
    "<strong>Home gets one new shelf, Friends</strong> (REQ-SOC-08), only for friends who share what they play. Everything else on Home, Library and the artist page is carried from the inventory.",
    "<strong>What's new is the one channel for news</strong> (ADR-R44: nothing reaches the phone's notification shade from it unless the person switched that on). A Jam invitation lands here (REQ-JAM-18; drawing J-6).",
    "<strong>No complaint of the owner's is on record about Home, genre pages, the artist page or credits</strong> in the words quoted in this baseline. They are carried, with a card each.",
]))
b.append(h2("1. The screens"))
b.append(screens_table(["S-10", "S-13", "S-14", "S-19", "S-21", "S-23", "S-24", "S-25"], {
    "S-10": "A Friends shelf (REQ-SOC-08) and the scrolling rule (REQ-NFR-01, 13).",
    "S-14": "The scrolling rule (REQ-NFR-01, 13; REQ-LST-07).",
    "S-24": "A Jam invitation card with Accept and Decline (REQ-JAM-18; drawing J-6).",
}))
b.append(h2("2. Every control"))
b.append(controls([
    K("The profile avatar (top left of Home)", "Z1", "Opens the profile menu (S-27)", "I", "S-27", "REQ-BRW-01", "EXISTS"),
    K("Shelves of Home: shortcuts, New from artists you play, your playlists", "Z4", "Each shelf opens its page; a tile is one tap", "L", "S-17, S-18, S-19", "REQ-BRW-01", "EXISTS"),
    K("Shelves of Home: Year in Music card", "Z4", "Opens the Year in Music cards", "S", "S-52", "REQ-BRW-01", "EXISTS"),
    K("Shelves of Home: Friends (new)", "Z4", "Shows only friends who share what they play; a tap opens the friend's profile; drawing B-1", "S", "S-26", "REQ-BRW-03", "PARTIAL"),
    K("Library tabs (Playlists, Albums, Artists, Downloads)", "Z4", "Switch the list; offline only what is on the phone stays unlit", "L", "S-17, S-18, S-19, S-16", "REQ-BRW-04", "EXISTS"),
    K("Library: sort and filter", "Z4", "Sort the list and filter it", "L", "The same list", "REQ-BRW-04", "EXISTS"),
    K("Artist page: Shuffle and the green Play", "Z6", "Play the artist's songs, in order or shuffled", "L", "Now playing", "REQ-BRW-05", "EXISTS"),
    K("Artist page: Popular, Songs, Albums, Appears on, Show all", "Z4", "List them. (read from the code) Show all, at the end of a section's heading, shows the rest of a long list in place and becomes Show less (drawing AR-1); it does not open a Discography page (S-21), which the app does not have. walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: on Super Simple Songs, Singles and EPs > Show all opened the section in place to every single and EP and its end word became \u201cShow less\u201d (<code>design-captures/S-21/singles-show-all.png</code>, <code>design-captures/S-21/singles-show-all.xml</code>)", "L", "S-18", "REQ-BRW-05, 06", "PARTIAL"),
    K("Recently played", "Z4", "Newest first, grouped by day; private listening is not listed", "L", "—", "REQ-BRW-07", "MISSING"),
    K("What's new: a card and its action", "Z4", "Shows news; tapping opens what it is about", "I", "S-50, S-18 and others", "REQ-BRW-08", "EXISTS"),
    K("What's new: Accept / Decline on an invitation (new)", "Z5", "An invitation can be answered here; drawing J-6. (read from the code) the app has no Accept or Decline text yet", "S", "The card is replaced by a line saying what happened", "REQ-BRW-08", "MISSING"),
    K("Show credits (song menu)", "Z10", "Opens the credits: artists, writers, source", "S", "S-25", "REQ-BRW-09", "MISSING"),
]))
b.append(h2("3. Requirements"))
b.append(C("REQ-BRW-01", "Home: what it shows, in what order", "MUST",
    "Home shall show a greeting and shortcuts, \"New from artists you play\", the person's playlists and a Year in Music card, in the states of the inventory (first use, loaded, loading, partial, offline, server away, another server, signed out, refreshing).",
    "EXISTS", BUILT,
    "Every state of S-10 is reached on the release candidate and matches its drawing.", "Walk + existing tests.", "inventory S-10; <code>docs/20</code>."))
b.append(C("REQ-BRW-02", "Home opens with no network", "MUST",
    "Home shall open to something usable with no network and with the server stopped, from the phone's own copy.",
    "UNKNOWN", "not audited by this baseline; the owner reports an app that sometimes shows nothing (REQ-ONB-10, REQ-PLR-03).",
    "REQ-NFR-02 and 15 are the acceptance; the cold start is timed with the server stopped and Wi-Fi on.", "Measurement (REQ-NFR-02).", "REQ-NFR-02, 15."))
b.append(C("REQ-BRW-03", "The Friends shelf shows only friends who share", "SHOULD",
    "A Friends shelf on Home shall show only friends who have chosen to share what they are listening to, with the song, and shall not appear when there are none.",
    "MISSING", "(read 10 Dec 2026) the shelf draws one card per friend who shares (<code>app/lib/features/people/friends_shelf.dart:10</code>), but on an Encore server its list is always empty by design (<code>app/lib/data/encore/encore_people.dart:87</code>: “Friend activity is not on an Encore server yet”); the shelf hides itself, so nothing shows. The new setting (REQ-SOC-06, 08) is MISSING too.",
    "See REQ-SOC-08.", "Test + walk.", "REQ-SOC-08; inventory S-53."))
b.append(C("REQ-BRW-04", "Your Library: tabs, sort and filter", "MUST",
    "Your Library shall keep its four tabs, sort and filter, an empty state per tab, offline (only what is on the phone is not greyed) and loading, and its lists shall meet REQ-NFR-01 and 13.",
    "EXISTS", BUILT + " Whether its lists meet the scrolling number is not measured (M-1 to M-3, REQ-LST-07).",
    "Every state of S-14; the scrolling measurement on a 1,000-song list.", "Walk + measurement.", "inventory S-14; REQ-NFR-01."))
b.append(C("REQ-BRW-05", "The artist page", "MUST",
    "The artist page shall keep Shuffle and the green Play under the name, credits of every artist on a song, new releases, Songs, Albums and Appears on; a catalogue artist shall show its Popular list; a Popular song the server cannot get shall be the grey row of REQ-SRC-05 and shall be left out of Play and Shuffle.",
    "EXISTS", BUILT,
    "The artist page of a library artist and of a catalogue artist; a song with two artists; a Popular song that cannot be had.", "Walk + existing tests.", "inventory S-19 (N-24, N-13; F12, F13)."))
b.append(C("REQ-BRW-06", "Genre and mood pages, discography", "SHOULD",
    "A genre or mood page and the \"Show all\" page of an artist shall keep their states (loading, loaded, empty, offline with its two-way sentence) and the same filter chips as the artist page.",
    "PARTIAL", "(read) the genre page exists with its two offline sentences (<code>genre_screen.dart</code>, <code>away_words.dart</code>), but one card (\"Could not load this genre\") serves a failure and a chart with nothing in it; the Discography page of S-21 does not exist on either artist page: on a catalogue artist Show all expands a release section in place (<code>artist_sections.dart</code>), and the library artist page has a Discography grid of its own albums with no Show all (<code>detail_screens.dart</code>). " + "walked 10-11 Dec 2026 on the rig, build 183, <code>gen/rig/verdicts-2026-12-10.json</code>: offline, a genre page says \u201cNot available right now. Browsing needs a connection.\u201d with a Back to Search button that goes back (<code>design-captures/S-13/offline.png</code>); online, Pop loads Top songs with pictures, but the phone asked Deezer itself because the rig server's catalogue is switched off (finding F-13), a song tap tries to play it and walks down the list on failure (YouTube is off on the rig), and Top artists and Top albums were not seen in the first two screens (<code>design-captures/S-13/pop.png</code>, <code>design-captures/S-13/pop-scrolled.png</code>, <code>design-captures/S-13/tap-catalogue-song-6s.png</code>); Show all and Show less on a catalogue artist work as drawn (<code>design-captures/S-21/singles-show-all.png</code>). The card stays PARTIAL: the failure card shared with an empty chart and the missing Discography page are code facts not contradicted.",
    "Each page in each state, including \"Browsing needs a connection\" and \"Browsing needs your server\".", "Walk.", "inventory S-13, S-21."))
b.append(C("REQ-BRW-07", "Recently played", "SHOULD",
    "Recently played shall list the person's history newest first, grouped by day, shall be empty with a sentence when there is none, and shall not list plays made in private listening.",
    "MISSING", "(read) no recently-played screen was found among the controls; the inventory marks it new.",
    "A day of plays appears grouped; with private listening on none is added.", "Test + walk.", "inventory S-23; REQ-ACC-06."))
b.append(C("REQ-BRW-08", "What's new is the one channel for news", "MUST",
    "What's new (the bell) shall be the one place for news (a release by an artist you play, an invitation used, an import finished, a Jam invitation); nothing in it shall reach the phone's notification shade unless the person switched that on; a card for something that no longer applies shall say so.",
    "EXISTS", BUILT + " The Jam invitation card is MISSING (REQ-JAM-18).",
    "Each kind of news appears once; with the notification switch off nothing reaches the shade.", "Walk + existing tests.", "inventory S-24; ADR-R44."))
b.append(C("REQ-BRW-09", "Song credits", "COULD",
    "\"Show credits\" in the song menu shall open the song's artists, writers and source, saying which parts are not known.",
    "MISSING", "(read) the screen does not exist (inventory: new).",
    "A song with full credits and one with partial credits each show what is known.", "Test + walk.", "inventory S-25."))
b.append(asbuilt.kept_card("BRW", 10, "home and browse screens"))
import holes
b.append(holes.BRW)
b.append(h3("Genre, Show all, Recently played and Song credits, drawn (10 Dec 2026)"))
b.append(p("The genre page and Show all are read from the code (<code>genre_screen.dart</code>, <code>artist_sections.dart</code>), not walked. <strong>Recently played (S-23) and Song credits (S-25) have no screen in the app</strong>; they are the old drawings' words drawn again as PROPOSAL, with Today MISSING (REQ-BRW-07, 09). The old drawings (<code>docs/design/directions</code>) stay as history until the owner approves this page (D-77)."))
b.append(holes.BRW_FRAMES)
b.append(holes.NEW_FRAMES)
b.append(holes.BRW_CONTROLS)
b.append(h3("Following an artist and a release notice, drawn (20 Dec 2026)"))
b.append(p("The artist page (S-19) and What's new (S-24) exist in the app; the Follow chip, the release item and the notification category are new. Read from the code, not walked. The drawings are sketches, not the app's look (D-87)."))
fa_artist = short(top("Aurora", "‹", "⋮"),
    '<div class="ph-hero">' + circle_avatar("A", 84, "#6b4b3b") + '<div class="ph-h1">Aurora</div><div class="ph-sub">4 albums</div></div>',
    '<div class="ph-actions"><span class="ph-chip" style="position:relative">' + pin(1, "right:-6px;top:-10px") + 'Follow</span><span style="flex:1"></span><span class="ph-chip">Shuffle</span><span class="ph-play">▶</span></div>',
    head("Popular"), row("Runaway", "Aurora · 4:08", "", "⋮"), row("The Seed", "Aurora · 4:26", "", "⋮"),
    head("Discography"), row("All My Demons Greeting Me as a Friend", "2016", "", ""),
    h=430)
fa_following = short(top("Aurora", "‹", "⋮"),
    '<div class="ph-hero">' + circle_avatar("A", 84, "#6b4b3b") + '<div class="ph-h1">Aurora</div><div class="ph-sub">4 albums</div></div>',
    '<div class="ph-actions"><span class="ph-chip on" style="position:relative">' + pin(1, "right:-6px;top:-10px") + 'Following ✓</span><span style="flex:1"></span><span class="ph-chip">Shuffle</span><span class="ph-play">▶</span></div>',
    head("Popular"), row("Runaway", "Aurora · 4:08", "", "⋮"), row("The Seed", "Aurora · 4:26", "", "⋮"),
    head("Discography"), row("All My Demons Greeting Me as a Friend", "2016", "", ""),
    h=430)
fa_bell = short(top("What's new", "‹", ""),
    head("New"),
    '<div class="ph-card" style="position:relative">' + pin(1, "right:-6px;top:-8px") + '<div style="font-weight:700;font-size:12.5px">Aurora has new music</div><div style="font-size:11px;color:var(--e-on-muted)">&ldquo;The Gods We Can Touch&rdquo; (album) is out and not on your server yet. Tap to see it and request it.</div></div>',
    head("Earlier"),
    '<div class="ph-card" style="position:relative">' + pin(2, "right:-6px;top:-8px") + '<div style="font-weight:700;font-size:12.5px">Sara joined your server</div><div style="font-size:11px;color:var(--e-on-muted)">With the invitation you made.</div></div>',
    h=330)
b.append(frames([
    figure(fa_artist, "<b>Drawing B-2 · The artist page, not following (S-19).</b> The page exists in the app (<code>detail_screens.dart</code>, <code>catalogue_screens.dart</code>); the Follow chip is new. Read from the code, not walked.", [
        (1, "Follow (new): the chip writes through the outbox, so it works offline and holds on every phone; the server stores it. <em>REQ-BRW-11</em>")]),
    figure(fa_following, "<b>Drawing B-3 · The artist page, following (S-19).</b> The same page with the chip on; no Following list exists to go with it.", [
        (1, "Following ✓ (new): a tap unfollows and the chip goes back to Follow. <em>REQ-BRW-11</em>")]),
    figure(fa_bell, "<b>Drawing B-4 · What's new with a release from a followed artist (S-24).</b> The bell exists (<code>news_screen.dart</code>); the release item is new: nothing on the server makes one today.", [
        (1, "The release (new): who, what, and that your server does not have it; a tap opens the release. <em>REQ-BRW-11</em>"),
        (2, "An item the server makes today, for comparison (an invitation used). <em>REQ-BRW-08</em>")]),
]))
b.append(h3("Following and the release notice: every control (the Follow chip, the Following chip, the release item and the category are new)"))
b.append(controls([
    K("Artist page: Follow", "Z6", "A chip in the action row under the cover (drawing B-2); follows the artist on your server through the outbox", "I", "The chip becomes Following ✓; the server is told behind it", "REQ-BRW-11", "MISSING"),
    K("Artist page: Following ✓", "Z6", "The same chip, on (B-3); a tap unfollows", "I", "The chip becomes Follow; the server is told behind it", "REQ-BRW-11", "MISSING"),
    K("What's new: a release item", "Z4", "A card in the bell (B-4): the artist, the release and that your server does not have it; a tap opens the release", "I", "The release's page", "REQ-BRW-11", "MISSING"),
    K("Settings › Notifications: New music from artists you follow", "Z4", "An opt-in switch, off by default (not drawn); the closest today is New releases you do not have, which watches the artists you play most", "L", "The phone's notification of a release", "REQ-BRW-11", "MISSING"),
]))
b.append(cards_new.more_cards("BRW"))
b.append(h2("4. State table"))
b.append(states([
    ("Home: every state of S-10", "existing drawings of S-10", "REQ-BRW-01", "linked"),
    ("Library: every tab, empty, offline, loading", "existing drawings of S-14", "REQ-BRW-04", "linked"),
    ("Artist: every state", "existing drawings of S-19", "REQ-BRW-05", "linked"),
    ("Genre, discography, recently played, credits", "existing drawings of S-13, S-21, S-23, S-25 (words not built are marked as such); drawn again here from the code", "REQ-BRW-06 to 09", "GN-1 to GN-3, AR-1, RP-1, RP-2, CR-1, CR-2"),
    ("What's new: empty / loaded / a notification that no longer applies", "existing drawings of S-24; the invitation card is J-6", "REQ-BRW-08", "linked"),
    ("The Friends shelf", "not drawn", "REQ-BRW-03", "B-1"),
]))
b.append(h2("5. Test cases owed"))
b.append(tests([
    ("TC-BRW-01, 04", "REQ-BRW-01, 04", "Walk of every state; scrolling measurement M-1 to M-3 on the Library lists"),
    ("TC-BRW-02", "REQ-BRW-02", "Cold-start timing with the server stopped (REQ-NFR-02)"),
    ("TC-BRW-03", "REQ-BRW-03", "See TC-SOC-08"),
    ("TC-BRW-11", "REQ-BRW-11", "Server tests and a two-phone walk"),
    ("TC-BRW-05 to 09", "REQ-BRW-05 to 09", "Existing tests plus a walk; credits and recently played are new tests; each drawing GN-1 to CR-2 reproduced from a fake state, its sentence compared with the drawing"),
]))
b.append(asbuilt.appendix("BRW", "".join(b), "REQ-BRW-10"))
page("req-brw.html", "Home, browse and library (REQ-BRW)", "Home and browse",
     "Home, library, artist, genres, recently played, news and credits",
     "The pages a person browses: Home, Your Library, the artist page, genre pages, the discography, recently played, What's new and song credits. Carried from the inventory; the changes are a Friends shelf on Home and a Jam invitation in What's new.",
     "<strong>DRAFT 0.1 · 9 Dec 2026 · the advisor's rulings of 22 Dec 2026 are on the cards (index.html section 6).</strong> Screens: <code>S-10</code>, <code>S-13</code>, <code>S-14</code>, <code>S-19</code>, <code>S-21</code>, <code>S-23</code>, <code>S-24</code>, <code>S-25</code>. \"Today\" means the code was read for controls, not walked.",
     "".join(b))
print("brw written")
