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
        "A person's own server shall be able to wake a closed app to say that something is waiting (a Jam invitation, a friend request), carrying no names, titles or other content; the app shall then fetch what is waiting from its own server; the way of waking is decision A-4; the server shall store only what waking needs (a registration for the device, never an address of the phone: the P3-34 convention).",
        ("MISSING", "(read) <code>notifications.py</code> only lists notices to be fetched; <code>docs/23</code> section 4 says there is no push service by design and that an invitation waits until the app is opened; self-hosted UnifiedPush is listed there as Later."),
        "Close the app on phone B; trigger an invitation: B shows the notification within a time set by measurement M-12 (no figure exists yet, so none is promised here); a capture of what leaves the server for the wake shows no name and no title; with the Host's switch off nothing is sent.",
        "Test (server) + two-phone walk + a capture of the wake message, <code>TC-SRV-12</code>.",
        why="The owner wants an invitation notification when the app is closed (REQ-JAM-22), which <code>docs/23</code> section 4 and ADR-R44 ruled out (\"no central service, by design\"). Home Assistant says push is the one feature that sends content outside the user's instance and offers a connection of its own as the alternative (<a href=\"08-research.html#R-13\">R-13</a>); UnifiedPush needs a second app (<a href=\"08-research.html#R-12\">R-12</a>). Waking with no content and fetching from the person's own server keeps what the design protects. <strong>Which wake route is used is the owner's decision (A-4), because one of them is a service the project runs.</strong>"))
    return "".join(out)


A4 = [
    "A-4",
    "How a closed app is woken for a Jam invitation (REQ-SRV-12, REQ-JAM-22)",
    "(a) <strong>A small relay the project runs</strong>: each server posts a content-free wake to it and it forwards to Google's push (and Apple's later); the invitation still travels only between the two servers and the phone. Works for a stranger with nothing extra installed, instantly. <em>Costs:</em> the project runs a public service (money, uptime, abuse), depends on Google, and it breaks the written rule \"no central service, by design\" (<code>docs/23</code> section 4). "
    "(b) <strong>UnifiedPush</strong>: a distributor app (for example ntfy) on the phone and a push server of the Host's choice. <em>Costs:</em> a second app and setup, so only for people who want it; no project service. "
    "(c) <strong>The app keeps its own connection open</strong> (a standing notification). <em>Costs:</em> battery, and several phone makers stop such apps. "
    "(d) <strong>A periodic check</strong> (today's background job). <em>Costs:</em> minutes to hours late: an invitation arrives after the Jam. "
    "<strong>Advisor's pick (yours to overrule):</strong> (a) as the default, designed so that the relay's address is a setting, a Host can run their own or switch it off, and (b) and (c) are the fallbacks; (d) stays as the safety net. If you will not have a service run by the project, the honest answer is (b) plus (c) and a note that some phones will be late.",
    "The owner",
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
            why="The Host's rule is that they never see members' libraries or listening; a page of named listening would break it, so names are an opt-in of the person. <strong>Open, does not hold the work:</strong> does &ldquo;offline and online&rdquo; mean songs played from downloads against streamed (the phone then reports it with each play; unknown for plays before it) or who is online now (the devices' last seen already answers it)?",
            reuse="The Health page's play count (to be brought under the 3-person rule), the plays kept for suggestions and the Year in Music, <code>encore stats</code> (P3-08)."))
    elif code == "SRC":
        out.append(req("REQ-SRC-11", "Search finds the band even when a letter or two is wrong", "SHOULD", "PROPOSAL",
            "Search shall still show the song, album or artist a person meant when one or two letters are wrong, among the first results, for songs, albums and artists alike; what counts as close enough shall be a plain rule written here before it is built, set from a list of real mistypes.",
            ("UNKNOWN", "The board records the item as pending (N-23); the search code was not read for this card."),
            "A list of real mistyped names (for example the owner's \"Landmvrks\") is typed on the rig; the intended result is on the first screen. The share of the list that must pass is a number to set from the first measurement (measurement owed), not guessed here.",
            "A table-driven test over the list and a walk, <code>TC-SRC-11</code>.",
            source="Owner report, 13 Nov 2026 (as the board item N-23 records it): playing Landmvrks took many tries because a letter or two were mistyped; search should guess, or still show the result.",
            why="A wrong letter should cost one glance, not many tries; Spotify's search forgives typos (no figure is published for how many).",
            reuse="The search the app already has (SRC-01 to 05)."))
    elif code == "DLD":
        out.append(req("REQ-DLD-15", "A download keeps going after the app is closed", "SHOULD", "PROPOSAL",
            "Once a person has started a download, it shall go on to the end when they swipe the app away or the phone sleeps, within what Android allows without a standing notification beyond the one the person already sees (DLD-01), and the person shall be told in words when the system stopped it.",
            ("UNKNOWN", "(read by a helper on 16 Nov 2026 in the background_downloader library and this repository, not run) the copy to the phone is driven by the app's own process; the manager feeds the system at most 4 files; the only background entry point syncs and runs alerts but never the manager; if the person swipes the app away, the files in flight finish and nothing starts the rest until the app is opened again."),
            "On two phones (one old, one new): start a 40-song download, swipe the app away; the rest of the songs arrive without opening the app; when the system kills the work, the next opening says so in one sentence.",
            "A walk on both emulators and one phone, <code>TC-DLD-15</code>.",
            source="Board item N-40 (found 16 Nov 2026, read not run).",
            why="A person who starts a long download and puts the phone in a pocket expects it to finish; Spotify's downloads continue in the background.",
            reuse="The download manager and its notification card (DLD-08)."))
    elif code == "SRV":
        out.append(req("REQ-SRV-13", "A song is filed under its real album and performer, and a wrong filing is never permanent", "MUST", "PROPOSAL",
            "Every song shall be filed under the performer and the album it belongs to, not under the channel it was uploaded from or an album of another release; a filing made by a rule shall be marked as made by a rule and shall be undoable; a rule that changes many songs shall first show the list of what it would change (a dry run) on a copy of the library, and be applied only after that list was read; and nothing a person filed by hand shall be changed by a rule.",
            ("UNKNOWN", "Written from the board items N-34, N-26, N-48 and N-28 and the incident of 25 Nov 2026 on the owner's real server (five wrong permanent album stamps, undone), not from a read of today's code. The slices that were built are recorded on the board; the repair of existing songs was not built because it needs a live dry run."),
            "A dry run on a copy of the owner's library lists every song a rule would move; the owner or the advisor reads it; applying it moves exactly those; undo restores them; a song with a hand-made filing is not in the list.",
            "A dry-run test on a copy, a rule test with the incident's five songs, <code>TC-SRV-13</code>.",
            source="Board items N-34 (real albums stop losing songs to &ldquo;Songs without an album&rdquo;), N-26 (imported songs filed under the performer), N-48 (songs the album pass held back), N-28 (the artist of a channel-only upload); <code>docs/tasks/P2-songs-as-references.md</code>.",
            why="A permanent wrong filing on the library the owner uses daily is the worst kind of fault: invisible and hard to undo (the 25 Nov incident).",
            reuse="The album pass, the song references, the dry-run habit of the incident's fix."))
    return "".join(out)
