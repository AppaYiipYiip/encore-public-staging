# Ideas: what the next roadmap rework could add

> **In short.** A brainstorm, not a plan. Nothing here is scope, approved or scheduled: the board is the plan, and the coding freeze (D-77, with the fault-only round of D-91) holds. I read what already exists first, then thought from two sides - a person who listens every day and has friends, and the Host who runs the server for them - and then cut hard. The ten I would keep come first.

Written 22 Dec 2026 in a design worktree (`design/ideas`). Read first: `docs/03-product.md`, `docs/03a-user-stories.md`, every decision in `docs/10-decisions-needed.md`, `docs/13-devices-jam-and-friends-across-servers.md`, `docs/14-usability-and-hidden-risks.md`, `docs/16-look-and-feel.md`, `docs/20-recommendations-design.md`, `docs/27-story-map.md`, the roadmap's items and order, the requirement pages of `docs/requirements/` (by each requirement's id and title), `docs/tasks/PROPOSED.md`, and the code named in each entry.

Rules I kept: nothing is bought (D-86); no 30-second previews (D-64); a client talks only to its own server (ADR-R38, REQ-NFR-31); no network address is stored (P3-34); distribution is GitHub only (D-56). Left out because it is already planned or already being worked on: the admin site redesign, Plex/Jellyfin, TV, web and desktop designs, voice commands, home-screen widgets, and every idea already on the board or in the baseline.

## What people praise and complain about elsewhere

Web search was refused in this session (the tool asks for payment), so review sites and forums could not be read. A claim I could check on an official page or Wikipedia carries its link; the rest says "from memory, not checked".

- **Spotify.** Praised for anything playing at once and for a song following you from phone to laptop; complained about for recommendations that repeat, shuffle that feels rigged and prices that rise (from memory, not checked). The documented complaints on Wikipedia are about artist pay, a 10,000-song library limit (removed in 2020), playlist practices and security: [Criticism of Spotify](https://en.wikipedia.org/wiki/Criticism_of_Spotify) (read 22 Dec 2026).
- **YouTube Music.** It was meant to reach Google Play Music's features, and Wikipedia records that "as of 2024 this has not been achieved"; the free tier has no background playback or offline music except podcasts: [YouTube Music](https://en.wikipedia.org/wiki/YouTube_Music) (read 22 Dec 2026). People praise the catalogue and that it comes with YouTube Premium (from memory, not checked).
- **Apple Music.** Praised for sound quality, lyrics and a library that matches what you own; complained about for a slow app, the Windows program and recommendations that ignore what you like (from memory, not checked - no page of it was read).
- **Plexamp.** Praised for the player's craft: gapless, Sweet Fades, loudness levelling, UltraBlur backgrounds, visualizers, mixes and "On This Day". Its own page shows that downloads, lyrics, the equalizer, radio and more are Plex Pass features: [plex.tv/plexamp](https://www.plex.tv/plexamp/) (read 22 Dec 2026). The paywall is what its users complain about (from memory, not checked).
- **Symfonium.** Praised for polish, deep customisation, many sources (local, Plex, Jellyfin, Subsonic/Navidrome, cloud), offline listening and Hi-Res audio; its page quotes a Plexamp user: "This is so much nicer and more user friendly than PA." It is a one-time purchase with a free trial: [symfonium.app](https://symfonium.app/) (read 22 Dec 2026). The complaint it earns is that it has a setting for everything (my reading of the page, not a quote).
- **Navidrome.** Praised for being light enough for a Raspberry Pi, handling ~900K songs and speaking OpenSubsonic so many clients work: [navidrome.org](https://www.navidrome.org/) (read 22 Dec 2026). Its FAQ shows what users ask for and do not get: folder browsing, uploads, tag editing, and Discover Weekly without community plugins: [Navidrome FAQ](https://www.navidrome.org/docs/faq/) (read 22 Dec 2026).

What I take from the six: people love speed, a player that feels like theirs, and a server that runs on junk. They complain when a basic is missing, when the good part is behind a paywall, and when the app is cleverer than they are. Encore's plan already answers most of that (`docs/03-product.md` §3). What is left is the human half.

## Two sides, thought separately

### A person who listens daily and has friends

Their day: a song on the way to work, a playlist at dinner, a friend's link at night. What they say about the apps they use: "it remembers where I was", "search knows what I mean", "the mix is mine". What they say when it goes wrong: "my queue vanished", "I can't find that song again", "I lost the Jam's list", "it asked me a question I don't understand".

Encore already plans the big things for them: resume anywhere, one device at a time, Jam on any device, friends across servers, shared playlists, recommendations, Year in Music, imports, downloads. So I looked for the small things that keep a moment: the list a Jam made, a request sent on a bad line, a song found by a line I remember, and knowing what a friend can see of me.

Cut without mercy: anything that is a second app inside the app (chat, a feed, a marketplace), anything that turns listening into a score, and anything that asks the listener to configure.

### The Host, who runs it for family and friends and is not a programmer

Their day is not the admin page. It is a worry in the background: is it on, is it full, who is using it, will my line be flagged, will my friend's account outlive the friendship, what if an update breaks it, what if the house burns down with the only backup.

They do not want a dashboard; they want one sentence and one button - exactly what D-61 asks for. Encore already plans two doors for every Host action, updates that undo themselves, restores that are tested, a health page, away-from-home setup, invitations and storage limits. What is left is time (quiet hours, planned restarts), an end to a guest seat, a bin for mistakes, and a copy that leaves the house.

Cut: anything that asks the Host to read logs, edit a file, or receive a notification for every event. A Host who is blamed by the family when the music stops is a Host who turns it off.

## The top 10

### 1. A request sent on a bad line arrives by itself

- **In one sentence.** When a request cannot be sent, it stays in a small queue and goes out when the server is reachable again, like a playlist edit already does.
- **Helps.** A listener on a weak or shared line - the target user in many countries.
- **Today instead.** The row is marked failed and the person must notice and tap Retry, or forget it: the intent is kept (`request_service.dart:31`) but nothing sends it later.
- **Size.** S.
- **Builds on.** The local-first record in `app/lib/data/requests/request_service.dart:31` and the retry loop of `app/lib/data/sync/outbox.dart:49`.
- **Biggest risk.** A request sent twice when the first answer was lost; the backend needs one idempotency key per request, or the person gets two orders.
- **Needs the owner?** No.

### 2. Find a song by a line of its lyrics

- **In one sentence.** Search can look inside the lyrics the phone already keeps, so "the line about the rain" finds the song.
- **Helps.** Anyone who remembers words, not titles - often the case with songs in another language or from a Jam.
- **Today instead.** They search a title or artist they half-remember, or open songs one by one.
- **Size.** M.
- **Builds on.** `app/lib/data/db/search_dao.dart:78` (FTS5 with prefix matching and bm25 ranking), the lyrics table `app/lib/data/db/tables.dart:343`, `app/lib/data/repos/lyrics_repository.dart:15`, and the track index it sits beside: `app/lib/data/db/app_database.dart:131`.
- **Biggest risk.** Most songs have no lyrics until played, so it looks broken at first; it must say "searched the lyrics I have" and fill itself in as songs play.
- **Needs the owner?** No.

### 3. Keep the Jam

- **In one sentence.** When a Jam ends, its list can be kept as a playlist, with who added each song.
- **Helps.** Friends who spent an evening building a list together.
- **Today instead.** The list is gone - "It ends for everybody and the list is gone" (`jam_screen.dart:301`) - so people screenshot it or rebuild it.
- **Size.** S.
- **Builds on.** The Jam's server state and its one writer `server/encore_server/encore_server/jam_store.py:209`, the refs of its songs in `app/lib/features/jam/jam_songs.dart:62`, and the existing playlist writer.
- **Biggest risk.** Whose playlist it is: one copy for each person who asks, or one shared list? I would make one playlist per person who asks, with the adders' names in the description.
- **Needs the owner?** No.

### 4. Pass the aux

- **In one sentence.** The person who started a Jam can hand it to someone else, so the music keeps going when they leave or their phone dies.
- **Helps.** Friends in a Jam - above all the host whose phone is charging in the kitchen.
- **Today instead.** The host is fixed (`jam.py:358`), and when the host leaves the Jam ends for everybody (`jam.py:297`), so the host's phone is passed around.
- **Size.** S.
- **Builds on.** The host role in `server/encore_server/encore_server/jam.py:358` and the host-only rule in `jam_store.py:44`.
- **Biggest risk.** Two hosts for a moment; it needs one ordered hand-over revision, like the playback lease.
- **Needs the owner?** No.

### 5. A year ago today

- **In one sentence.** One card on Home says what you were playing a year ago today and plays it in a tap.
- **Helps.** A daily listener with a long history - the one who says "I forgot this song".
- **Today instead.** History is only read at the end of the year (Year in Music), so nothing brings an old favourite back.
- **Size.** S.
- **Builds on.** The play history `app/lib/data/encore/encore_play_history.dart:10`, the year/month figures in `app/lib/domain/year_in_music.dart:144`, and the Home shelf slot `app/lib/features/home/home_screen.dart:130`.
- **Biggest risk.** It is empty for the first year, and a "memory" made of one play is noise; it needs a threshold (played twice, or liked) and a quiet hide when there is nothing.
- **Needs the owner?** No.

### 6. See me as a friend sees me

- **In one sentence.** A preview of your own profile at each sharing level, drawn from the same rules the server uses, so you know what a friend can see before you wonder.
- **Helps.** Anyone who flips the privacy switches and then asks a friend "can you see this?".
- **Today instead.** They guess, or ask the friend to look.
- **Size.** S.
- **Builds on.** The profile screen `app/lib/features/people/people_screen.dart:18`, the visibility class `server/encore_server/encore_server/peer_visibility.py:21`, and the three consent levels of REQ-SOC-12.
- **Biggest risk.** A preview drawn differently from the real profile lies; it must be generated from the same rules, not redrawn by hand.
- **Needs the owner?** No.

### 7. A seat with an end date

- **In one sentence.** The Host can invite someone for a set time - a week, a month - and the account ends by itself, with warnings first.
- **Helps.** The Host with a visitor, a cousin staying over, or a friend's trial.
- **Today instead.** The account lives for ever and the Host must remember to remove it; or they hesitate to invite at all.
- **Size.** M.
- **Builds on.** Invitations `server/encore_server/encore_server/accounts.py:365` and the people list `accounts.py:509`.
- **Biggest risk.** What happens to the music the guest saved and the playlists they made. Deleting it is a promise that must be made before, not after; keeping it for ever is a quiet lie about expiry.
- **Needs the owner?** Yes, one sentence: when a guest seat ends, is their saved music kept for them, handed to the Host, or deleted?

### 8. Quiet hours for the server's chores

- **In one sentence.** Imports, keeping songs and downloads pause in the hours the Host picks (say, 18:00 to 22:00), so the family's line is not busy when everyone is home.
- **Helps.** The Host on a shared or metered line.
- **Today instead.** The pace is one number in `.env` (D-67) for the whole day, and changing it is a terminal job - which D-61 says a Host should never need.
- **Size.** S.
- **Builds on.** The scheduler `server/encore_server/encore_server/scheduler.py:92` and the Host's settings `server/encore_server/encore_server/host_settings.py:26`.
- **Biggest risk.** Songs look stuck; every screen that shows progress must say "waiting until 07:00", and a song someone tapped is never held.
- **Needs the owner?** No.

### 9. A bin for what you deleted

- **In one sentence.** A playlist deleted by mistake waits in a bin for 30 days and comes back in one tap.
- **Helps.** Everyone - and the Host, who today has only a whole-server restore for one wrong tap.
- **Today instead.** Delete is final at once: the server keeps a small tombstone but not the list (`tombstone_purge.py:16`), and a restore rolls the whole server back.
- **Size.** M.
- **Builds on.** The tombstones and the janitor's rule `server/encore_server/encore_server/tombstone_purge.py:16`, `server/encore_server/encore_server/ref_janitor.py:7`.
- **Biggest risk.** A "deleted" playlist that still lives somewhere contradicts the privacy promise; it must cover playlists and likes only, never accounts, and the privacy text must say it.
- **Needs the owner?** Yes, one sentence: does "delete" keep meaning "gone at once" for playlists, or is 30 days in a bin acceptable?

### 10. Tell the house before a restart

- **In one sentence.** When the Host updates or restarts the server, every app shows a calm "Encore restarts in a minute", and the music does not just stop.
- **Helps.** The Host (no more "what did you do?" from the family) and everyone listening.
- **Today instead.** An update restarts the server and playback simply stops; the family asks the Host what happened.
- **Size.** S.
- **Builds on.** The live channel `server/encore_server/encore_server/live.py:103` and `app/lib/data/encore/encore_live.dart:65`, the notifications `app/lib/data/alerts/alerts_service.dart:80`, and the scheduler `scheduler.py:92`.
- **Biggest risk.** One more notification people switch off; it must be rare, only for planned work, and never for a crash (a crash cannot announce itself).
- **Needs the owner?** No.

## More ideas, one line each

For the listener:

- A share link that starts at the second I am on ("listen from 1:32").
- A now-playing picture to send a friend: cover, title, one lyric line, made on the phone.
- A private note on a song ("our first dance") that search can find.
- Follow a friend's playlist read-only, so their additions arrive (editing together is N-56).
- Save tonight's queue as a playlist in one tap.
- The history of a shared playlist: who added, who removed.
- Karaoke view: big lyrics, one tap to nudge a line that runs early or late.
- A "versions" sheet for one song - studio, live, remix - from the refs the server already merges.
- Clean-up for my own playlists: duplicate entries, songs the server cannot get.
- A sleep timer that resumes in the morning where it stopped.
- A wake-up alarm that plays a playlist.
- Download the Jam while it runs, for the ride home.

For the Host:

- A monthly one-page letter: who joined, what was requested, what broke - nothing about what anyone played.
- A note from the Host to every phone ("the server is off tonight").
- One-click "attach a new disk", with a space estimate before anything moves.
- Restore one playlist from a backup, with a preview of what changes.
- A safe-mode start when an update or an add-on breaks the server.
- A test account the Host can play as before inviting a friend.
- A "what did I lose" list after a restore.
- The small database backup copied nightly to a second disk (N-05 is the music).
- A kids' bedtime that pauses their profile at a set time.

For both:

- A duplicate-songs report for the whole server, with one-tap merges (the merge repair already knows pairs).
- "Why is this song not playing?" in one sheet: the server's verdict, the reason in words, one button (the failure codes exist in `docs/33-playback-sources-states-and-failures.md`).

## Rejected, and why

- **Chat inside a Jam.** A second chat to moderate, and friends already talk on Discord or WhatsApp - the Jam was designed around a call in another program (US-66).
- **A public directory of servers or people, "find a random friend".** The model is a code from someone you know (D-13, D-69); a directory is an abuse and privacy surface that needs moderation the project does not have.
- **Trending across all Encore servers.** It means collecting what people play - the opposite of "nothing leaves the server" (`docs/03-product.md` §6, PRIVACY.md), even in aggregate.
- **Finding a song by humming or recording it.** It needs audio analysis and probably an outside service; heavy, wrong on a Pi, and not what this server is for.
- **Import from a screenshot.** OCR mistakes cost more to repair than pasting a link, and the app already takes links and data exports.
- **Points, streaks and badges.** They push people to play for a number; Year in Music already celebrates them without pressure.
- **30-second previews while a song loads.** Refused by the owner (D-64).
- **A DJ that replaces the queue in normal listening.** Smart shuffle is planned; taking the choice away from the listener is the wrong direction.
- **Paid themes or cosmetics.** Nothing is bought, by anybody (D-86), and the music is the art (`docs/16-look-and-feel.md`).

## What I could not verify

- Review-site and forum sentiment for Spotify, YouTube Music and Apple Music: web search was refused and no review page could be fetched. Those lines are marked "from memory, not checked".
- Whether a Jam host can already be changed in the app: the server has a fixed host role and I found no transfer route, but I did not run a Jam.
- Whether a failed request is already retried by something else: the service keeps a failed row for Retry, and I found no automatic retry, but I did not trace every caller.
