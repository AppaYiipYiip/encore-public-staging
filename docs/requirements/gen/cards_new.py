"""Requirement cards added after the owner's fifth message (D-79), kept in one module so that the area scripts only call them.

SOC-18 to 20 (mute a friend, what a mute does, an allow-list of servers), SRV-12 (how a message reaches a closed app, decision A-4).
The Jam cards JAM-22 to 24 live in req-jam.html (that page is edited by hand).
"""
from gen import *

OWNER5 = "The owner, 9 Dec 2026 (fifth message)"


def soc_cards():
    out = []
    out.append(req("REQ-SOC-18", "A friend can be muted for 5 minutes, an hour or for good", "MUST", "OWNER",
        "A person shall be able to mute a friend for 5 minutes, for an hour, or for good (until they unmute them), because a friend can spam them with invitations.",
        ("MISSING", "(read) the friend's menu in the design offers Remove and Block; no mute exists in the code or the inventory."),
        "From a friend's menu choose Mute: a sheet offers 5 minutes, an hour, for good. Choose 5 minutes; the friend invites to a Jam; no notification is shown; after 5 minutes the next invitation notifies again. Choose for good; restart the app: still muted; Unmute in the list of muted friends ends it.",
        "Walk on two phones + server test of the clock, <code>TC-SOC-18</code>.",
        source=OWNER5 + ': "the ability to mute a friend if they are spammers, mute for 5min, an hour , forever idk man".'))
    out.append(req("REQ-SOC-19", "What a mute does, and where it is kept", "MUST", "PROPOSAL",
        "A mute shall be kept on the server, so that it holds on every device and every client of the person; while it lasts, the muted friend's invitations and notices shall make no sound, notification or badge and shall wait quietly in the person's invitations list, where they expire as they would anyway; the friend shall not be told; a mute shall not end the friendship (that is Remove), hide the person from the friend or stop the friend seeing what the person shares (that is Block).",
        ("MISSING", "(read) nothing exists."),
        "Mute a friend on phone 1; the friend invites; phone 2 of the same person shows no notification either; the invitation is in the list on both; the friend's own screens show no difference from before.",
        "Server rules test + two-phone walk, <code>TC-SOC-19</code>.",
        why="The owner asked to be able to mute (REQ-SOC-18). Keeping it on the server (so it follows the person to a browser or a television later, D-79), letting the invitation wait rather than vanish, not telling the friend, and the line between mute, Remove and Block are the advisor's. WhatsApp mutes for 8 hours, 1 week or always and keeps the messages (<a href=\"08-research.html#R-18\">R-18</a>); Discord has a duration list (<a href=\"08-research.html#R-19\">R-19</a>): the owner's three durations are used and no other is added."))
    out.append(req("REQ-SOC-20", "A Host can allow only chosen servers", "COULD", "PROPOSAL",
        "A Host who has switched connections between servers on (REQ-SOC-12) shall be able to restrict them to a list of servers they name, and to see which servers their people are connected to.",
        ("MISSING", "(read) the design of <code>docs/13</code> section 4 has an on-off switch only."),
        "With a list of one server: a friend request from a server not on the list is refused with a sentence; one from the listed server goes through; removing a server from the list cuts its friendships at once.",
        "Test (two-server rig + a third server).",
        why="Funkwhale, which federates music servers, gives its admins an on-off switch and an allow-list (<a href=\"08-research.html#R-09\">R-09</a>). A Host who wants friends across servers but not with the world needs the list; whether it is wanted at all is for the owner to say, hence COULD."))
    return "".join(out)


def srv_cards():
    out = []
    out.append(req("REQ-SRV-12", "A message can reach a closed app without exposing its content", "SHOULD", "PROPOSAL",
        "A person's own server shall be able to wake a closed app to say that something is waiting (a Jam invitation, a friend request), carrying no names, titles or other content; the app shall then fetch what is waiting from its own server; the ways of waking are those of decision A-4 (the share link, the app\u2019s periodic check, UnifiedPush; no service run by the project); the server shall store only what waking needs (a registration for the device, never an address of the phone: the P3-34 convention).",
        ("MISSING", "(read) <code>notifications.py</code> only lists notices to be fetched; <code>docs/23</code> section 4 says there is no push service by design and that an invitation waits until the app is opened; self-hosted UnifiedPush is listed there as Later."),
        "Close the app on phone B; trigger an invitation: B shows the notification within a time set by measurement M-12 (no figure exists yet, so none is promised here); a capture of what leaves the server for the wake shows no name and no title; with the Host's switch off nothing is sent.",
        "Test (server) + two-phone walk + a capture of the wake message, <code>TC-SRV-12</code>.",
        why="The owner wants an invitation notification when the app is closed (REQ-JAM-22), which <code>docs/23</code> section 4 and ADR-R44 ruled out (\"no central service, by design\"). Home Assistant says push is the one feature that sends content outside the user's instance and offers a connection of its own as the alternative (<a href=\"08-research.html#R-13\">R-13</a>); UnifiedPush needs a second app (<a href=\"08-research.html#R-12\">R-12</a>). Waking with no content and fetching from the person's own server keeps what the design protects. <strong>Which wake route is used is the owner's decision (A-4), because one of them is a service the project runs.</strong>"))
    return "".join(out)


A4 = [
    "A-4",
    "How a closed app is woken for a Jam invitation (REQ-SRV-12, REQ-JAM-22)",
    "<strong>Decided by the advisor, 10 Dec 2026 (D-88, under D-86/D-87); the owner may overrule.</strong> No relay run by the project and no Firebase key inside a Host\u2019s server: either would be a central service the project pays for and keeps running (D-86; <code>docs/23</code> section 4). "
    "(1) <strong>The inviter\u2019s share link</strong>, sent through any messenger, is the instant way, and the invitation screen offers it first. "
    "(2) <strong>The app\u2019s own periodic check</strong> is the safety net: Android runs periodic work at most every 15 minutes and may defer it further to save battery, so a notification on this path is minutes late, said honestly. "
    "(3) <strong>UnifiedPush</strong>, for people who run a distributor app (ntfy and the like): seconds, opt-in, with a sentence in Settings. "
    "Options not taken: (a) a relay run by the project (money, uptime, abuse, a central service); (c) a standing connection (battery; several phone makers stop such apps).",
    "The advisor (decided)",
]


# ---------------------------------------------------------------- cards for board items the owner asked for that the baseline did not yet carry (10 Dec 2026, from the roadmap rework)
# Each is written from the board item and its older task document (docs/tasks); none is a read of today's code, so Today is MISSING only where the board and the document both say "not built",
# and UNKNOWN otherwise.
def gap_cards(code):
    out = []
    if code == "SOC":
        out.append(req("REQ-SOC-23", "Playlists that people on one server both edit", "SHOULD", "PROPOSAL",
            "Whoever made a playlist shall be able to let other people of the same server add songs to it, remove them and change the order; \"Invite collaborators\" in the playlist's menu shall give a link that works for 7 days; the maker shall be able to remove a person and a person shall be able to leave; only the maker renames or deletes it; each song shall show who added it; a change made without a connection shall be kept when it returns, and both people's additions shall stay; and only that playlist shall be shared, never the library, likes or other playlists.",
            ("MISSING", "(from <code>docs/tasks/N-56-shared-playlists.md</code>, 5 Dec 2026, not re-read today) a playlist belongs to one person and another person's id is answered as not found; the server's table has a <code>collaborative</code> column that nothing sets and there are no members."),
            "Two accounts, two phones: each adds, removes and reorders and both see it; the link opens on the other phone and the playlist is in their library, and after 7 days or when withdrawn it is refused in words; a removed person's phone loses the playlist and is told; each song row says who added it; two people adding offline both keep their songs; a member's request for anything else of the maker's is refused.",
            "Server tests of the rules, a widget test of the song row, a two-phone walk, <code>TC-SOC-23</code>.",
            source="The owner, 5 Dec 2026, as the task document quotes: \"how about shared playlists, where is that going ?\" (after D-68, 3 Dec: a friend asks for Jam and for playlists both can edit); Spotify's collaborative playlists, <a href=\"https://support.spotify.com/us/article/collaborative-playlists/\">its support page</a>, read 5 Dec 2026 by the task's author.",
            why="Two people on one server need none of the machinery of friends on other servers (P4-10); the work is small and the owner asked. Reactions on songs are not taken now.",
            reuse="The playlist page and its edit operations, the way invitations to a server already travel as links, the outbox of the phone (CF-13 in docs/34)."))
    elif code == "HST":
        out.append(req("REQ-HST-12", "Whoever runs the server sees how it is used, without watching anyone", "SHOULD", "PROPOSAL",
            "The Host's admin pages shall show, without names and always: hours played per day, week and month; how many people listened; Jams held, Jam minutes in all and people per Jam; the server's most played songs and artists. A figure made from plays shall be shown only when at least 3 different people are behind it, and below that the page shall say why. A person shall appear by name only when they switched on \"Let the Host see my listening\" in their own app (off by default, and the app says exactly what is shown). One function of the server shall do the counting, the admin page shall draw it, and <code>encore stats</code> shall print it (a button and a command, D-61). A short record shall be kept when a Jam ends.",
            ("MISSING", "(from <code>docs/tasks/N-54-host-statistics.md</code>, read in the code on 4 Dec 2026, not re-read today) the server keeps each play (person, song, time, length, device, context) but not whether it came from a download; it keeps no Jam history (a Jam's row is deleted when it ends); a Jam play is only partly marked."),
            "On a test server the figures match its plays counted by hand; no route gives the Host a figure about a person who has not switched sharing on; nothing made from fewer than 3 people is shown without a name; switching sharing off removes the person from the page; export and account deletion include the Jam records.",
            "Privacy tests on the server, a count compared with a hand count, <code>TC-HST-12</code>.",
            source="The owner, 4 Dec 2026 (as the task document records it): a statistics page for the admin in the manner of Jellystat, who plays music, who uses Jam a lot, offline and online, Jam figures too, on the admin pages and not in the app; the privacy rule is docs/21 and D-73.",
            why="The Host's rule is that they never see members' libraries or listening; a page of named listening would break it, so names are an opt-in of the person. <strong>Decided by the advisor (D-88; the owner may overrule):</strong> &ldquo;offline and online&rdquo; is read at face value, both ways: plays from downloads against plays streamed (the phone says which with each play from the day it is built; earlier plays are shown as &ldquo;not known&rdquo;, never guessed), and who is online now (from the devices\u2019 last seen, which exists).",
            reuse="The Health page's play count (to be brought under the 3-person rule), the plays kept for suggestions and the Year in Music, <code>encore stats</code> (P3-08)."))
    elif code == "SRC":
        out.append(req("REQ-SRC-11", "Search finds the band even when a letter or two is wrong", "SHOULD", "PROPOSAL",
            "Search shall still show the song, album or artist a person meant when one or two letters are wrong, among the first results, for songs, albums and artists alike; what counts as close enough shall be a plain rule written here before it is built, set from a list of real mistypes.",
            ("PARTIAL", "(read 10 Dec 2026) a one-letter typo rule exists for artists only (<code>app/lib/domain/artist_typo.dart:3</code>, five letters or more: <code>app/lib/domain/artist_typo.dart:21</code>); albums and song titles have none."),
            "A list of real mistyped names (for example the owner's \"Landmvrks\") is typed on the rig; the intended result is on the first screen. The share of the list that must pass is a number to set from the first measurement (measurement owed), not guessed here.",
            "A table-driven test over the list and a walk, <code>TC-SRC-11</code>.",
            source="Owner report, 13 Nov 2026 (as the board item N-23 records it): playing Landmvrks took many tries because a letter or two were mistyped; search should guess, or still show the result.",
            why="A wrong letter should cost one glance, not many tries; Spotify's search forgives typos (no figure is published for how many).",
            reuse="The search the app already has (SRC-01 to 05)."))
    elif code == "DLD":
        out.append(req("REQ-DLD-15", "A download keeps going after the app is closed", "SHOULD", "PROPOSAL",
            "Once a person has started a download, it shall go on to the end when they swipe the app away or the phone sleeps, within what Android allows without a standing notification beyond the one the person already sees (DLD-01), and the person shall be told in words when the system stopped it.",
            ("PARTIAL", "(read 10 Dec 2026) the manager hands the system at most four files at a time (<code>app/lib/data/downloads/download_manager.dart:45</code>) and feeds the rest from the app's own process; the only background entry point syncs and posts alerts, never the manager (<code>app/lib/app/background_sync.dart:45</code>). The four in flight finish after the app is swiped away; the rest wait until it is opened again (MISSING beyond four). A file cut halfway restarts from zero (<code>app/lib/data/downloads/background_downloader_transport.dart:116</code>, <code>allowPause: false</code>)."),
            "On two phones (one old, one new): start a 40-song download, swipe the app away; the rest of the songs arrive without opening the app; when the system kills the work, the next opening says so in one sentence.",
            "A walk on both emulators and one phone, <code>TC-DLD-15</code>.",
            source="Board item N-40 (found 16 Nov 2026, read not run).",
            why="A person who starts a long download and puts the phone in a pocket expects it to finish; Spotify's downloads continue in the background.",
            reuse="The download manager and its notification card (DLD-08)."))
    elif code == "SRV":
        out.append(req("REQ-SRV-13", "A song is filed under its real album and performer, and a wrong filing is never permanent", "MUST", "PROPOSAL",
            "Every song shall be filed under the performer and the album it belongs to, not under the channel it was uploaded from or an album of another release; a filing made by a rule shall be marked as made by a rule and shall be undoable; a rule that changes many songs shall first show the list of what it would change (a dry run) on a copy of the library, and be applied only after that list was read; and nothing a person filed by hand shall be changed by a rule.",
            ("PARTIAL", "(read 10 Dec 2026) the album pass fills only an empty album or the music server's placeholder and never a filing someone made (<code>server/encore_server/encore_server/album_pass.py:7</code>); a dry run reads a copy and writes nothing (<code>server/encore_server/encore_server/album_dryrun.py:1</code>); the Host can switch the pass off (<code>server/encore_server/encore_server/config.py:97</code>). What a song held before a filing is not kept, so a filing by a rule cannot be undone: the switch's own test says “a stamp is permanent” (<code>server/encore_server/tests/test_album_pass_switch.py:6</code>). The repair of existing files (slice 5) is not built."),
            "A dry run on a copy of the owner's library lists every song a rule would move; the owner or the advisor reads it; applying it moves exactly those; undo restores them; a song with a hand-made filing is not in the list.",
            "A dry-run test on a copy, a rule test with the incident's five songs, <code>TC-SRV-13</code>.",
            source="Board items N-34 (real albums stop losing songs to &ldquo;Songs without an album&rdquo;), N-26 (imported songs filed under the performer), N-48 (songs the album pass held back), N-28 (the artist of a channel-only upload); <code>docs/tasks/P2-songs-as-references.md</code>.",
            why="A permanent wrong filing on the library the owner uses daily is the worst kind of fault: invisible and hard to undo (the 25 Nov incident).",
            reuse="The album pass, the song references, the dry-run habit of the incident's fix."))
    return "".join(out)


# second batch: the remaining open board items with no card, carried from their older documents in docs/tasks (written under D-75, before the baseline). Same rule as above:
# Today comes from what the older document says, dated, and is never a fresh read of the code.
_OLD = "<code>docs/tasks/%s</code>"


def more_cards(code):
    out = []
    if code == "PLR":
        out.append(req("REQ-PLR-16", "Crossfade between songs, with gapless kept", "COULD", "PROPOSAL",
            "A setting Crossfade shall offer off or 1 to 12 seconds, off by default; songs of one album that are gapless shall stay gapless; and Next, Previous, seek, pause and a lost connection during a fade shall leave the player in a state it says.",
            ("MISSING", "(from " + _OLD % "P4-full-feature-set.md" + " P4-23, an audit of 7 Nov 2026, not re-read today) the player is one gapless player on one list of sources; the next-song preparation assumes exactly that; no crossfade exists."),
            "Two songs with a 6 second crossfade on both emulators: the audio is sampled and the outgoing volume falls while the incoming rises, without a gap or a jump; the rapid-Next run and the interruption tests still pass.",
            "An audio capture on both emulators and the existing player tests, <code>TC-PLR-16</code>.",
            source="Board item P4-23; the older document says &ldquo;as in Spotify&rdquo;.",
            why="The riskiest of four player extras: it needs a second player or a fade at audio-focus level, to be decided on one page before any code.",
            reuse="The sleep timer's existing 10-second fade."))
        out.append(req("REQ-PLR-17", "A home-screen widget: what is playing, with play, pause and next", "COULD", "PROPOSAL",
            "A small widget (cover, title, play and pause) and a wide one (cover, title, artist, previous, play and pause, next) shall work with the app closed; each shall say in words what it shows when nothing is playing, when the phone is offline and when the app was never opened; they shall be drawn and approved before they are built.",
            ("MISSING", "(from " + _OLD % "P4-full-feature-set.md" + " P4-22, an audit of 7 Nov 2026, not re-read today) no widget code and no drawing exist."),
            "On a phone: add the widget, start a song; within 2 seconds it shows the title and cover and its button pauses and resumes the song with the app closed; next skips; a tap on the cover opens the player; after the app is force-stopped the widget shows an empty state in words, not a blank box.",
            "A walk on the new phone, <code>TC-PLR-17</code>.",
            source="Board item P4-22.", why="Part of what a person expects from a music app on a phone.", reuse="The media session the lock screen already uses (PLR-12)."))
        out.append(req("REQ-PLR-18", "One volume, and the same loudness for every song", "SHOULD", "PROPOSAL",
            "The volume the person hears shall follow the phone's own volume control and never be a second, hidden one; songs shall sound about equally loud, using the loudness tags where they exist and measuring where they do not; a song without a tag shall not be left louder or quieter than its neighbours.",
            ("UNKNOWN", "(from " + _OLD % "P1-instant-play-and-worst-bugs.md" + " P1-13, written 21 Oct 2026, not re-read today) the app plans a gain from replay-gain tags, cuts through the player's internal volume and boosts up to +9 dB through a loudness enhancer; an untagged song gets 0 dB; on the reference server 2 of 182 random songs had tags."),
            "Five songs from the rig, some tagged, some not, played in a row: the measured loudness of each differs by no more than a figure to be set from the first measurement; the phone's volume slider and the app's volume agree.",
            "A loudness measurement of the played audio on an emulator, <code>TC-PLR-18</code>.",
            source="The owner's volume report, 21 Oct 2026 (old finding F12: the volume was &ldquo;not in sync with my phone's slider, sometimes works&rdquo;, repeated), as the older document quotes it; board item P1-13, today in Later.",
            why="An owner-reported fault; the board keeps it in Later, which this card questions (the rework page).",
            reuse="<code>replay_gain.dart</code> and the loudness values the server may already hold (<code>song_file.loudness_lufs</code>)."))
    elif code == "BRW":
        out.append(req("REQ-BRW-11", "Follow artists, and be told when one releases something", "SHOULD", "PROPOSAL",
            "A person shall be able to follow and unfollow an artist from the artist page and see a Following list; Home shall have a shelf New from artists you follow; a new release shall be an item in the bell (What's new); one opt-in phone notification category, New music from artists you follow, shall exist and be off by default; the server shall do the checking; a person's follows shall never be sent to an outside service.",
            ("PARTIAL", "(read 20 Dec 2026) the server keeps a person's followed artists and the phone can send a follow: <code>server/encore_server/encore_server/routes/library.py:146</code> to 153 is PUT and DELETE of <code>/follows/{artist_id}</code>, stored as a <code>follow_artist</code> row (<code>server/encore_server/encore_server/migrations/0001_initial.sql:75</code>) and sent back in the change feed (<code>server/encore_server/encore_server/library.py:491</code>, <code>:525</code>); the phone's client has both calls (<code>app/lib/data/encore/encore_api.dart:568</code> to 572) and delivers them from the outbox (<code>app/lib/data/encore/encore_delivery.dart:52</code>, <code>:58</code>). No screen follows: <code>setArtistStarred</code> is defined (<code>app/lib/data/sync/outbox.dart:554</code>) and nothing calls it, and the artist page's action row has Shuffle and Play and no Follow (<code>app/lib/features/detail/detail_screens.dart:742</code>, <code>app/lib/features/catalogue/catalogue_screens.dart:529</code> to 557) - no Follow button and no Following list. Home's shelf <b>New from artists you play</b> picks new albums of the artists in the person's own music set (<code>app/lib/features/home/home_screen.dart:77</code> to 80, <code>:136</code> to 141), a set that holds followed artists as starred ones (<code>app/lib/data/repos/library_repository.dart:404</code> to 406, written from the server's follows in <code>app/lib/data/encore/encore_writer.dart:189</code> to 195); the shelf is broader than follows and lists only albums already on the server (<code>app/lib/features/providers.dart:379</code> to 382), and it is named for play, not follow. A new-release check exists on the phone, for the artists a person plays most, not the ones they follow: <code>app/lib/data/alerts/alerts_service.dart:313</code> reads <code>topArtists</code>, asks the catalogue at <code>:326</code> and <code>:344</code>, and posts a phone notification at <code>:382</code>; the phone calls Deezer itself (<code>app/lib/app/background_sync.dart:90</code>, <code>app/lib/data/catalogue/deezer_client.dart:15</code>), which breaks ADR-R38 (a client talks only to its own server) - a finding, not fixed here. The bell can show a release (<code>app/lib/features/news/news_screen.dart:107</code>) but nothing on the server makes one: its kinds are in <code>server/encore_server/encore_server/notifications.py:21</code>, and only an invitation used (<code>server/encore_server/encore_server/accounts.py:484</code>) and a finished import (<code>server/encore_server/encore_server/imports/service.py:411</code>) push. There is no notification category New music from artists you follow: the three switches are New on your server, New releases you do not have and Imports and requests (<code>app/lib/features/settings/notifications_screen.dart:34</code>, <code>:45</code>, <code>:58</code>), all off by default (<code>app/lib/features/settings/settings_controller.dart:275</code> to 277)."),
            "Following an artist whose release shows up in the server's daily check gives a bell item within the check interval; the phone notification appears only when the category is on; unfollowing stops it; two people with different follows get different items.",
            "Server tests and a two-phone walk, <code>TC-BRW-11</code>.",
            source="The owner, 3 Nov 2026, as the older document quotes: \"a notification when an artist I follow releases a song\"; ADR-R44 allows at most two opt-in notification categories (this one and Jam invitations); board item P4-18.",
            why="It is what makes a person come back; the notification stays opt-in.", reuse="The server's follows route and the release check of P2-15 (BRW-08 is the channel)."))
    elif code == "SRC":
        out.append(req("REQ-SRC-12", "A wrong version can be fixed", "SHOULD", "PROPOSAL",
            "When a song is the wrong version (a live cut for the studio song, a cover), a person shall be able to choose Wrong song? and see up to 5 alternatives from the catalogue, each playable in full (never a 30-second preview, D-64); choosing one shall replace it for everybody on the server with a history and an undo for the Host; likes, playlist places and downloads of the old one shall move to the new one; the Host shall be able to edit a song's title, artist, album and picture.",
            ("MISSING", "(from " + _OLD % "P4-full-feature-set.md" + " P4-14, citing docs/19 H23, not re-read today) wrong versions will happen and nothing can fix them."),
            "A live version replaced by the studio version keeps its likes, playlist places and downloads (which update on Wi-Fi); the Host sees the change in a list and can undo it.",
            "Server tests and a two-phone walk, <code>TC-SRC-12</code>.",
            source="Board item P4-14; the older document says &ldquo;alternatives and previews&rdquo;: the word previews is overruled by D-64.",
            why="Without it a wrong version stays wrong for everyone.", reuse="The catalogue module (P2-12) and the re-keep of a chosen version."))
    elif code == "DLD":
        out.append(req("REQ-DLD-16", "Downloads come in the right format, and an out-of-date file is replaced", "SHOULD", "PROPOSAL",
            "A download shall be in a format fit for the phone and the person's chosen quality; it shall be written to a temporary file, checked and renamed; a download killed halfway shall resume; a downloaded song that the server has upgraded or fixed shall be replaced on the phone on the next Wi-Fi without ever being unplayable; and Liked Songs and playlists marked for download shall stay in sync offline.",
            ("UNKNOWN", "(from " + _OLD % "P2-songs-as-references.md" + " P2-13, citing docs/23, not re-read today) the item is still open on the board."),
            "A song upgraded on the server is replaced on the phone on the next Wi-Fi; a download killed at 50 % resumes; Liked Songs stays in sync offline.",
            "Server and engine tests and a walk, <code>TC-DLD-16</code>.",
            source="Board item P2-13.", why="Without it a fixed song stays broken on the phone.", reuse="The download manager and its manifest."))
    elif code == "IMP":
        out.append(req("REQ-IMP-09", "An imported playlist can follow the original", "COULD", "PROPOSAL",
            "Each imported playlist shall have a switch Follow the original (on by default for public playlists); the server shall re-read it daily in the night window, add new songs, and remove songs that were removed at the source unless the person changed the playlist here (then ask); a quiet line shall say &ldquo;3 new songs from the original&rdquo;; it shall say plainly that Spotify gives at most 100 songs.",
            ("MISSING", "(from " + _OLD % "P2-songs-as-references.md" + " P2-17, citing docs/26, not re-read today) imports go stale; the item is open on the board."),
            "A real public playlist that changes during a week stays in step; a person's own additions are never removed.",
            "A week-long rig run with a public playlist, <code>TC-IMP-09</code>.",
            source="Board item P2-17.", why="Following public and editorial playlists for free is a reason to leave Spotify.", reuse="The import pipeline and its night window."))
        out.append(req("REQ-IMP-10", "A playlist can leave with the person", "COULD", "PROPOSAL",
            "A person shall be able to export a playlist as a file (M3U, CSV or JSON) from its menu, and shall be able to leave with their data (the account's own export is a separate card, P3-09).",
            ("MISSING", "(from the board item N-02 and <code>docs/tasks/PROPOSED.md</code>) none exists."),
            "Export a playlist of 20 songs: the file opens in a text editor and holds 20 lines with title and artist.",
            "A widget test and a file check, <code>TC-IMP-10</code>.",
            source="Board item N-02: portability a stranger expects before trusting a new app.", why="Leaving must be possible.", reuse="The playlist's menu."))
    elif code == "SOC":
        out.append(req("REQ-SOC-24", "Share a song, album or playlist as a link", "COULD", "PROPOSAL",
            "A person shall be able to share a song, album or playlist as a link that opens in Encore (and a page for people without the app, like the invitation page); the link shall carry no password and no address of the person's phone; a person who is not a member of the server shall see only what the sharer chose.",
            ("PARTIAL", "(read 10 Dec 2026) the full player's Share button sends the song's name and artist and, for a song whose YouTube video is known, a music.youtube.com address (<code>app/lib/features/player/share_text.dart:8</code> to 15); nothing opens in Encore, and albums and playlists cannot be shared."),
            "A link made on phone 1 opens the song in Encore on phone 2 of the same server, and a page in a browser for someone without the app that says what it is and how to get it.",
            "A walk on two phones and a browser, <code>TC-SOC-24</code>.",
            source="Board item N-01 (<code>docs/tasks/PROPOSED.md</code>): the invitation page already shows how; no outside service is needed.", why="Sharing is how a music app spreads.", reuse="The invitation page (HST-08) and the invitation links."))
    elif code == "SET":
        out.append(req("REQ-SET-11", "What's new after an update, and help inside the app", "SHOULD", "PROPOSAL",
            "After an update the app shall show one card What's new with three lines from the release notes; Settings shall have Help with short answers (how songs reach you, away from home, downloads, Jams, privacy) that link to the guides, and Report a problem from the same place; the answers shall be written in the screen checklist's plain words and reviewed by the owner.",
            ("MISSING", "(read 20 Dec 2026) no card is shown at the first start of a new version: the app keeps no last-seen version and reads no release notes, and <code>app/assets</code> holds only fonts, with no <code>whats_new.json</code> (<code>app/pubspec.yaml:76</code>). The What's new page that exists lists news from the server, not the release notes (<code>app/lib/features/news/news_screen.dart:12</code>), and the bell on Home opens it (<code>app/lib/features/home/home_screen.dart:256</code>). Settings has no Help page: its list is Playback, Downloads &amp; storage, Library &amp; sync, Privacy &amp; your music, Import music, Lyrics, Appearance and About &amp; credits (<code>app/lib/features/settings/settings_screens.dart:76</code> to 120), and the only help is &ldquo;How does this work?&rdquo; in a song's menu, which opens the adding-music help sheet (<code>app/lib/features/catalogue/adding_music_help.dart:152</code>). There is no Report a problem entry: About &amp; credits holds the version, the open-source licences and Diagnostics only (<code>app/lib/features/settings/settings_screens.dart:694</code> to 726), and Diagnostics can copy its report (<code>app/lib/features/settings/diagnostics_screen.dart:167</code>)."),
            "After installing a newer build the card shows once; the five help answers read in plain words to someone who has never seen the app.",
            "A walk and a review by the owner, <code>TC-SET-11</code>.",
            source="Board item P5-08.", why="A stranger has no one to ask.", reuse="BRW-08 (the What's new channel) and the About page."))
    elif code == "HST":
        out.append(req("REQ-HST-13", "The Host sets how much disk Encore may use, and the biggest song, and the server says when it is full", "SHOULD", "PROPOSAL",
            "The Host shall be able to set a budget of disk space for Encore's music and a biggest-song limit; the app shall show a person plainly when the server is full or a song is over the limit, in words, instead of a song failing; and the installer shall offer to reserve the space.",
            ("PARTIAL", "(read 10 Dec 2026) only a floor is wired (<code>server/encore_server/encore_server/api.py:198</code>): under <code>ENCORE_MIN_FREE_GB</code> (default 10) the keeper stops and retries every 30 minutes (<code>server/encore_server/encore_server/keeper/keeper.py:263</code>). The keeper's limits for one file are 250 MB and 150 minutes (<code>server/encore_server/encore_server/keeper/keeper.py:123</code>, <code>server/encore_server/encore_server/keeper/keeper.py:124</code>), not 45 minutes and 80 MB (45 minutes was the old playing limit: <code>server/encore_server/encore_server/sources/youtube/stream.py:3</code>). There is no budget, and the Host learns of a full disk from a failed song."),
            "On a test server with a small budget, keeping songs until the budget is reached shows the Host a warning before it is full, and a person who asks for one more song is told in one sentence that the server is full; a song over the biggest-song limit says so; the budget and the limit are visible in the Host's settings and in the app's Your server page.",
            "A server test with a small budget and a walk on a phone, <code>TC-HST-13</code>.",
            source="The owner, 3 Nov 2026, as the older document quotes: \"reserve 100 GB for Encore's music so we do not run out of space\"; board item P3-13; audit B-93.",
            why="Friends will fill a shared disk, and a stranger cannot be asked to make a placeholder file by hand.",
            reuse="The floor that exists, the Free space line of the owner's section (ACC-10), the owner's notice when disk space is low (ACC-13)."))
        out.append(req("REQ-HST-14", "The Host’s pages fit every window: a phone’s browser, half a screen, a laptop, a wide monitor", "MUST", "OWNER",
            "The setup pages and the admin pages shall be laid out for four widths and drawn at each: <strong>under 600 px</strong> (a phone’s browser: the side menu becomes a Menu button at the top; a table becomes one card per row, its most important column first; no column is hidden without its words being reachable on the card); <strong>600 to 839 px</strong> (half a screen, a small tablet: the menu is a narrow rail of icons, each with its name written under it, never shown only on hover); <strong>840 to 1439 px</strong> (a laptop: the side menu with words and one column of content); <strong>1440 px and up</strong> (a wide monitor: the content keeps a readable width and the health summary sits beside the page instead of above it). At every width nothing scrolls sideways except a wide table on purpose, every action is reachable by keyboard, and the page still works at the browser’s 200 % zoom (the reflow rule of the web’s accessibility guidelines: content reflows at 320 px without scrolling in two directions).",
            ("PARTIAL", "(read 10 Dec 2026) <code>server/encore_server/encore_server/web/admin.css</code> has two width rules: under 820 px the side rail becomes a wrapping row at the top and some columns are hidden (<code>.sp</code>, <code>.srv</code>, <code>.pt-h</code>, a row’s small text), under 520 px the numbers go two by two; the content is at most 880 px wide. Hidden columns lose their words on a narrow window. Pictures at the four widths are being taken by the walk of 10 Dec 2026."),
            "TC-HST-14: every admin and setup page opened at 360, 600, 840 and 1440 px and at 200 % zoom on a 1280 px window: no sideways scrolling, nothing cut off, every word a wide window shows is reachable at 360 px, every control reachable with the Tab key in order; the four drawings of each page in the design set match.",
            "Captures at four widths with a scripted browser and an inspection, <code>TC-HST-14</code>.",
            source="The owner, 10 Dec 2026 (D-87): \"admin page think about different size windows\".",
            why="The Host may open the admin from a phone in the kitchen or a monitor at a desk; hiding a column on a narrow window hides the Host’s information.",
            reuse="The two rules of admin.css; the tokens of tokens.css; the design method’s widths (03-design-method)."))
    elif code == "SRV":
        out.append(req("REQ-SRV-14", "Every request carries an id, so a failure can be followed from the phone to the server", "SHOULD", "PROPOSAL",
            "Every request from the app shall carry a request id and a device id; the server shall read them, put them in its structured log lines and return the request id in the error body; no title, password, token or signed address shall ever reach a log line.",
            ("MISSING", "(read 10 Dec 2026) the server half is built: it reads <code>X-Request-Id</code> and <code>X-Device-Id</code> when they are plain, makes an id otherwise, writes it with the route's pattern only (<code>server/encore_server/encore_server/request_id.py:6</code>), passes it to the music server (<code>server/encore_server/encore_server/gateway.py:266</code>) and names it in every error body (<code>server/encore_server/encore_server/errors.py:55</code>). The app half is missing: nothing under <code>app/lib</code> sends or keeps a request id, so a failure on the phone cannot be found in <code>encore logs</code>."),
            "A song that fails to play shows the same request id in the app's Diagnostics and in <code>encore logs</code>; a test pins the log fields and that no secret reaches a line.",
            "A server test and a walk, <code>TC-SRV-14</code>.",
            source="Board item P1-19; docs/30: a bug report without request ids is incomplete.", why="A failure on a stranger's server cannot otherwise be followed.", reuse="The Diagnostics screen (SET-08) and HST-07."))

        out.append(req("REQ-SRV-15", "Each phone holds its own key, never the person's password", "MUST", "PROPOSAL",
            "In Encore mode every call the app makes shall go to the Encore server with a long-lived device key that belongs to that phone, is stored hashed on the server, and can be cancelled from the app and from the admin; the phone shall never store the person's password or the music server's login, and a lost phone shall be cut off by cancelling its key alone. A pairing link, a code on a television and a browser client shall each give a device a key and no password.",
            ("WRONG", "(read 10 Dec 2026) the server gives each phone its own key, <code>server/encore_server/encore_server/auth.py:294</code>, keeps only its SHA-256 (<code>server/encore_server/encore_server/auth.py:298</code>) and lets the person cancel it (<code>server/encore_server/encore_server/routes/session.py:151</code>); but the phone still keeps the person's password (<code>app/lib/data/auth/credential_store.dart:26</code>), reads it at every start (<code>app/lib/app/providers.dart:119</code>) and signs its ordinary Encore calls with the music-server login (<code>app/lib/data/encore/encore_api.dart:49</code>). The gateway adds no trusted header (<code>server/encore_server/encore_server/gateway.py:5</code>): that path is a proposal of the technical design (td-srv 2.2), not something to reuse."),
            "On a phone paired in Encore mode, a capture of its traffic shows no password and no music-server login in any request; cancelling its key in the admin refuses its next request in words and leaves the other phones signed in; the key is not recoverable from the server's database.",
            "A traffic capture on the phone, a server test of the key's hashing and cancelling, <code>TC-SRV-15</code>.",
            source="Board items P3-03 and P2-20; ADR-R38 (clients talk only to their own server); the older documents reject resetting the person's music-server password at pairing, because it silently changes the owner's own password.",
            why="A stolen or lost phone must not hold the keys to the whole account, and a browser or a television client cannot hold a music-server password at all (D-79).",
            reuse="The pairing link and code, the live channel (which already sends a device token), the device key the server already issues and hashes (auth.py)."))
    return "".join(out)
