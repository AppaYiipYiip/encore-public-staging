# P4 — Full feature set (in the first version, owner 2026-10-21)

Goal: the features that make Encore more than a player, built **on the new design** (song refs, the Encore server modules, the
live channel), not as wrappers around the old one. Stories: US-60 … US-64 (`../03a`). Old code to learn from (not to copy blindly)
is in `server/legacy/` (`encore-recs`, `hub`, `encore-quality`) and the app's `lib/features/jam`, `lib/features/year`,
`packages/encore_session`; their old designs: `old docs/47` (recommendations), `30` (Jam), `46` (two-speed library), `35` (people
and activity).

---

## P4-01 — A listening profile and recommendations per person — Size L
* **Order.** Needs: P2-12 [i], P4-20 [d], P4-23 [p]. Why: smart shuffle changes the queue and the engine, so crossfade (P4-23, audit B-8) is done first (a rule of the plan, not a hard need); P4-20 chooses how suggestions are made (a ready-made engine or our own) before any of this is built; the candidate sources (similar artists via Deezer, MusicBrainz and ListenBrainz) are server-side lookups, and outside services go through the server (ADR-R38)..
* **Where it sits (2026-11-03).** Right after Jam (Discover): it is what makes daily use compelling for every user from the first day, which the cross-server features are not. The suggestions, smart shuffle (about one suggestion in five while shuffling, marked, one tap to keep or skip: `../20`), song radio, "New from artists you love" and "Not for me" are all in this task; following artists and the release notification are P4-18.
* **Why.** US-60; owner: "each one has his own … recommendation system profile tailored to him".
* **Context.** The old `encore-recs` built nightly lists from a copy of Navidrome's database plus MusicBrainz/ListenBrainz/Deezer
  (names only), 73 tests; it could not see plays of songs without files. Now every play (owned or not) is a `play_event` on a song
  ref (P2), so the profile sees everything. Navidrome 0.60+ has Instant Mix and `getSimilarSongs2` (free baseline).
* **Do.** Module `recs` in the Encore server: per-person profile (artist and tag weights from plays, completion, skips, likes,
  recency; private to the person; the Host sees only on/off and counts); candidate sources (similar artists via Deezer/MusicBrainz/
  ListenBrainz public data by *name only*, the person's own library, other songs on the server only if the person has played that
  artist); rows "Made for you", "Because you play X", "New from artists you love", "Deeper cuts"; song radio and smart shuffle;
  "Not for me" feedback; computed nightly + incrementally after 20 new plays; cached for offline. App: Home rows, radio, smart
  shuffle setting, "Not for me".
* **Don't.** Send any person's history to an outside service; let one person's taste shape another's rows.
* **Acceptance.** Unit tests on profile maths; journey: a new person imports a playlist and plays 20 songs → useful rows appear;
  two people with different tastes on two emulators get different rows; the owner rates his own Home after a week. Smart shuffle marks about one song in five as a suggestion with a one-tap keep or skip; song radio plays; "Not for me" on a suggested song or band removes it from that person's rows only.

## P4-02 — Jam on the live channel — Size L
* **Order.** Needs: P2-08 [d], P2-09 [d], P3-18 [p], P3-28 [d], P4-23 [p]. Why: crossfade (P4-23, audit B-8) changes the engine that a Jam also drives, so it is done first (a rule of the plan, not a hard need); D-61 (replaces D-53): the invitation comes AFTER Jam, so Jam can no longer wait for the first friend. It is walked through the owner's real address (the setup is gate 2, P3-18).
* **D-53 is replaced by D-61 (`10`, owner 2026-11-05): the setup pages and a button installer come BEFORE Jam and before any friend. The Order line below still shows the old order until the three-gates draft is applied (PR #151, after its hidden needs are added); do not plan from the old order.**
* **Order (D-61, owner 2026-11-05, replaces D-53).** The setup pages (P3-06) come BEFORE Jam, and Jam comes before the invitation (gate 3, P3-24). **First step: check ADR-083's recorded Tailscale Funnel limits against two listeners at the bitrate used for a Jam** (an owner on a PC browser and a friend on a phone, each on its own connection); if the limits do not hold, say so on the board before building.
* **Why.** US-61; finding C8 (today the Jam wraps every play).
* **Context.** `packages/encore_session` (Jam engine, 145 tests) and the Dart hub worked end to end on two emulators (old journeys
  E-60, E-63) and had real bugs only two real phones found (B48, B49). Field-test expectation: the Jam *is* the normal player.
* **Design.** `../13` section 5 (joining, clock, where each phone gets audio). This task builds the same-server Jam; P4-10 adds
  people on other servers on top of it, so keep descriptors and grants in mind from the start.
* **Acceptance (D-61).** The owner's PC browser and a phone, each on its own internet connection, through the away-from-home address, stay in step for a whole session, smooth, with seek, pause and a song change from either side.
* **Do.** Module `jam` in the Encore server on `/encore/live` (or keep the Dart hub as a sidecar if porting `encore_session` costs
  more than it saves — decide with a one-page comparison in the PR first). In the app, a Jam is a **session layer** that the normal
  player follows while in a Jam; outside a Jam the player has no Jam code on its path. Catalogue songs work in a Jam (each phone
  streams by song ref; the host's next songs are prepared).
* **Acceptance.** The old two-phone Jam journeys rewritten for the new design pass on two emulators, plus: leave/rejoin, host hands
  the speaker over, a catalogue song in the Jam, a network drop on one phone.
* **Audit B-20.** The app's Jam client targets the old hub on port 8703, which the shipped product does not run, and the Encore server has no Jam module. Decide first where the hub lives (the protocol, reducer and clock of `packages/encore_session` ported to the server, or the existing Dart hub run behind the server's own websocket); two implementations of one protocol must never exist at once.

### P4-02 · Requirements (the owner, 5 Dec 2026; D-75, D-76)

Spotify's side was read on 5 December 2026: [its support page on Jam](https://support.spotify.com/us/article/jam/) and
[the Jam announcement](https://newsroom.spotify.com/2023-09-26/spotify-jam-personalized-collaborative-listening-session-free-premium-users/).
The owner's screenshots may be older than that. Spotify publishes neither what happens to the host's own queue when a Jam starts nor what
a tap on a song does inside one; one of the screenshots shows "Next from:" a playlist inside a Jam, so on R1 the owner asks for something
else than Spotify appears to do. **No Jam code for these before the owner has been shown them (promised 5 December).** "Today" was read in
the code, not walked.

| # | Must | From | Today | Already there, to be used | Proof |
|---|------|------|-------|---------------------------|-------|
| R1 | A new Jam is its own empty list. Nothing of my queue, playlist or current song goes into it; my own music is left alone while the Jam has no song and nobody else in it, then pauses; a song somebody adds starts | D-76 ("the jam session should be separate and clear"); opening the Jam page changes nothing that plays (26 Dec 2026) | Nothing of the phone's queue, playlist or current song enters a new Jam: it starts empty. Opening the Jam page makes it | opening the Jam page | A playlist plays, I open Jam: my song plays on; a friend joins: it stops, and the list is empty (B-170) |
| R2 | My own queue is left alone and is back, paused at my place, when I leave or the Jam ends | US-61; D-76 | In the app: while a Jam has the player, the phone's own list, song, place, name and how it played are kept and given back paused when it leaves or the Jam ends, also when the server does not answer at that moment (`features/jam/jam_speaker.dart`); during a Jam the phone writes nothing of its own play state (`app/playback_sync.dart` `onSuspensionChanged`). Never watched on a phone. The app killed during a Jam and opened afterwards offline comes back on the person's own queue and place (a test over the real database store; never watched); a queue already overwritten by the old bug is not recovered. The list comes back in the order it was playing, so turning Shuffle off after a Jam no longer gives the order from before the shuffle | resume on another device (P2-08) | Playlist at song 5, start a Jam, play three Jam songs, leave: song 5, same place, paused. Again offline at the moment of leaving, and with the app closed and opened offline |
| R3 | Songs are added with the app's one Search and Library. "Add songs" opens it, marked "Adding to the Jam"; a tap there adds to the Jam's queue (as "Add to Jam queue" does) and replaces nothing | D-76 ("we already own a entire search page"); where an added song goes is the person's own queue's rule (H-phone-9) | The app's one Search, in the Jam's adding mode. In the Library a song is added with its menu or a swipe; a plain tap there is an ordinary tap (it plays in the Jam). Open: whether the Library gets the adding mode too | the Search tab and the Library | "Add songs" lands on Search; adding never changes the song that plays; the second search is gone (B-169) |
| R4 | In a Jam every way of adding says the Jam: "Add to Jam queue", "Play next in the Jam", afterwards "Added to the Jam"; also the swipe, and whole albums and playlists | D-76 ("there was only add to queue . it should be different right ?") | The Jam's words in every menu, swipe and message, from one rule (`features/common/queue_words.dart`) | the existing menus | A widget test for each place, in and out of a Jam; seen on a phone (B-168) |
| R5 | "Start a Jam" in the three dots of a song, an album and a playlist | Spotify's support page. What such a Jam starts with is **asked of the owner**; recommended: with what I pressed it on, while the plain button starts empty (R1) | Not there: only the Jam page's button | the existing menus; `start` of `POST jams` | From a playlist's three dots: the Jam holds that playlist and nothing else |
| R6 | The host can switch off "Let others change what's playing": guests then only add songs | Spotify's support page | Not there: everybody plays, pauses, skips, seeks, adds and removes a song they added; the host alone clears and moves the queue and removes anybody's song, and output, volume, people, new code, closing and end are the host's (`jam.py` `HOST_ONLY`) | the Jam page's switches | Switched off: a guest's pause, skip and drag are refused in words, adding works; server tests and two phones |
| R7 | Every song in the Jam's list shows who added it | Spotify's announcement | Only the song that plays, on the Jam page (`features/jam/jam_screen.dart`); the queue names nobody | the queue sheet | Two people add a song each: both names in the list |
| R8 | The Jam page shows what plays, what comes next and who added it, Add songs, invite, the people, leave or end | the owner's screenshot of Spotify (may be old); our proposal | The code, a card for the playing song, the people, leave or end. What comes next is behind the player | drawing S-50, changed first | Widget test; walked |
| R9 | Invite with a link and a QR code | Spotify's support page | A code to type or copy. The server's page for a link is built; the app's half is not written | the lobby design below | the lobby design's checks |
| R10 | Joining asks where the sound comes from: this phone too, or only control | Spotify's support page (join in person or remote) | Joining always plays on this phone; changed afterwards by a switch | the "Play on this phone" switch | Join and choose "only control": this phone stays silent |

Kept as it is: a tap on a song while in a Jam (outside R3) plays that one song now for everybody (R6 limits who may); removing one person,
leaving, ending. Not taken from Spotify: asking for a Jam in messages (we have none), listening activity in messages, starting by holding
phones together, automatic Jams on speakers, removing everybody without ending.

Order inside P4-02: R2 is checked in the P2-08 and P2-09 walk; then the faults B-168 to B-170 (R4, R3, R1); then R5 to R10.

### P4-02 · Where the Jam lives (audit B-20; the one-page comparison, 3 Dec 2026)

Drafted by a read-only Codex research pass over `main` 9d50338; the claims marked (read) were checked by the lead.

**Decision (lead, on the owner's behalf, D-59; reversible until the first slice merges): the Jam moves into the Encore server and is the only authoritative Jam. No Dart hub runs beside it.**

| | Python Jam in the Encore server | The old Dart hub run beside it |
|---|---|---|
| Friends on other servers (P4-09, P4-10) | the program that must own state, clock, signing, relay and grants also owns the Jam | every state, action and clock message is proxied between two programs, or federation is written twice |
| A stranger who installs it | one program, one port, one update, one log | a second runtime, its supervision, a bridge protocol, version skew between the two |
| Security | the device token, revocation and gateway the server already has | the old hub signs in with the music server's login in the address and needs a trusted bridge |
| Effort | higher at the start: port the reducer and its tests, replace the transport | looks smaller until the bridge, the sign-in and the life cycle are built |
| A browser client later | one API and one live channel for every client | does not help: the old transport is not the product's |

**What exists (read).** The app's Jam screens and player layer, and the pure session rules in `packages/encore_session` (commands, snapshots with revisions, clock estimate, drift). The app's Jam client talks to the old hub's own addresses; `/encore/live` today ignores everything a device sends after signing in; the server has no Jam module.

**Slices.** (1) The rules in `encore_server/jam.py` with the old reducer's cases as a shared table of tests; nothing routed, no feature advertised. (2) `routes/jam.py` (create, join, leave, commands, snapshot over HTTP; state and clock ping on `/encore/live`), `docs/17`, the route table. (3) The queue holds `sr_` refs from the start, each entry with its own id, who added it, and a portable song description for P4-10. (4) The app switches over in one step and the old discovery (`/hub`, port 8703) goes. (5) Walk on two emulators: create, join, seek, pause, change song, leave and rejoin, hand over the speaker, a catalogue song, a network drop on one phone.

**Risks.** The rules drifting during the port (one shared table of cases, plus random command sequences); the wrong song (no matching by title and artist any more: refs); a person mistaken for a device (the speaker is a `dv_` device from the start); clock and buffering over two real networks (needs real phones); the relay turning a guest's phone into the host server's client (it must not).

### P4-02 · Ready for any client (D-69, D-70): part of the acceptance

A browser, a television and an iPhone come later and must need nothing new from the server:
* the live channel signs in with its first message (never a header: a browser cannot send one on a websocket);
* every Jam action is an HTTP call, and its result also arrives as a live event;
* a member and the speaker are `dv_` devices of any kind; no rule depends on the kind;
* the clock is measured with messages on the live channel;
* the song's address serves a format each intended client can play. Which formats a browser plays is checked on real browsers when the format is chosen, not assumed.

### P4-02 · The contract (draft of 3 Dec 2026, revised the same day after a read-only attack on it; to be proved by slice 1; nothing here is built)

**One rule above all (D-69, D-70):** a client talks to its own server, over HTTP and the live channel it already has, with its device token. No rule below reads the kind of client; a client says what it **can** do.

**Who is in a Jam.** The member is a **person**; each of the person's **devices attaches** itself. A person joins with the code from one device; another device of the same person attaches without a code (`POST jams/{jm}/me`). Detaching the last device makes the person leave; the host person leaving ends the Jam. **At most one of a person's attached devices has `plays`** (D-72): attaching with `plays`, or turning it on, turns it off on that person's other one. A lost connection detaches nothing. Only attached devices receive the Jam. Every person and device is named with its server from the start (`{"server": "<server id>", "id": "pn_…"}`), so a guest from another server (`P4-10`) is not a new shape.

**The snapshot.** The whole Jam, always whole.

```json
{"id": "jm_…", "rev": 12, "transportRev": 9, "ended": false, "closed": false,
 "members": [{"person": {"server": "…", "id": "pn_…"}, "name": "Nina", "role": "host",
              "devices": [{"device": {"server": "…", "id": "dv_…"}, "name": "Nina's phone",
                           "plays": true, "ready": true, "can": {"nudge": true, "volume": true}}]}],
 "queue": [{"entry": 7, "ref": "sr_…", "addedBy": {"server": "…", "id": "pn_…"},
            "song": {"title": "…", "artists": ["…"], "album": "…", "durationMs": 201000,
                     "isrc": null, "mbid": null, "ytmVideoId": null, "origin": {"server": "…", "ref": "sr_…"}}}],
 "index": 0, "playing": true, "anchor": {"serverMs": 0, "posMs": 0}, "repeat": "off",
 "output": {"mode": "everyone"}, "volume": 100}
```

* `rev` orders snapshots **of one `jm_` only**. A client moves to another Jam only on the answer of a call it made or on `GET jams/current`, and ignores states of any other Jam.
* `entry` numbers are given once and **never used again** in that Jam, also after a restart.
* `anchor`: at **this server's** time `serverMs` the current song was at `posMs`; while `playing` the position is `posMs + (now − serverMs)`. A server that relays a Jam to its own devices rewrites `serverMs` into its own clock and `ref` into its own ref of the song; `song.origin` never changes.
* `output`: `{"mode": "everyone"}` (each attached device with `plays` makes sound) or `{"mode": "one", "device": {…}}` (one room: only that device). Only an attached device with `plays` and `ready` can be chosen. If it detaches, is revoked or stops being ready, the Jam **pauses** and returns to `everyone`. `volume` (0–100) is the gain of that one output where the device `can` set it; it never promises the system volume.

**HTTP, under `/encore/api/v1`, device token only.** Every call and every command is checked (signed in, not revoked, not locked, a member) **inside the same transaction** that changes the Jam.

| Call | Does | Refusals |
|---|---|---|
| `POST jams` `{"plays": true, "ready": true, "can": {…}, "start": {"refs": [up to 500], "index": 0, "posMs": 0, "playing": false}?}` | starts a Jam; `start` is exactly what the client says it shows (no reading of the stored playback state, so nothing races) | already in a Jam (named); more than 500 refs |
| `POST jams/join` `{"code": "…", "plays": true, "ready": true, "can": {…}}` | joins by code | one sentence for unknown, ended, closed, full or removed; a wait after too many tries (429, `retryAfterMs`) |
| `GET jams/current` | the Jam this **person** is in, who is asking (`you`) and whether this device is attached; every Jam answer carries the three; asked after every reconnect | |
| `POST jams/{jm}/me` · `PUT jams/{jm}/me` `{"plays", "ready", "can"}` · `DELETE jams/{jm}/me` | attach · change · detach this device (`DELETE …/me?everywhere=true`: the person leaves with every device of theirs, what "Leave Jam" does) | not a member |
| `POST jams/{jm}/commands` `{"operationId", "baseRev", "command": {"op": …}}` | one command; answers the new snapshot | not attached; only the host; no such entry; queue full; this `operationId` was used for something else |

**Codes** are 10 characters of the setup alphabet (about 49 bits), shown as `XXXXX-XXXXX`, in the QR and the link too; read without case or dashes; stored only as a keyed hash. Tries are limited per device, per address and for the whole server. The host can make a new code or close the Jam to newcomers; the snapshot's `codeRev` (absent at first) counts the new ones, so that no device goes on showing a dead code. A good code is taken over one's own Jam that holds no song and nobody else: that one ends, on every device (26 Dec 2026). A removed person cannot come back to that Jam, with any code.

**Commands.** `play`, `pause`, `seek {entry, posMs}`, `next {entry}`, `previous {entry}`, `jump {entry}`, `add {ref, at: end|next|now, queued?}`, `remove {entry}`, `clearAfter {entry}` (everything after the current song, which it names), `move {entry, after: <entry> | null}`, `setRepeat {mode}`, `ended {entry}`, `cannot {entry}`; host only: `output`, `setVolume {level}`, `kick {person}`, `newCode`, `closed {closed}`, `end` (over for everybody).

* **A late press never wins.** `transportRev` is the revision of the last change of what plays or where. `play`, `pause`, `seek`, `next`, `previous` and `jump` change nothing when `baseRev < transportRev` (the answer is the snapshot). Queue changes name entries and a place after an entry, never an index, so they apply whatever arrived first; one that names an entry that is gone changes nothing.
* **Repeats are harmless.** `(jm, device, operationId)` with a hash of the command and the revision it produced is stored in the same transaction (the newest 5,000 of a Jam are kept): the same body again answers the current snapshot; another body is refused.
* `add` takes a ref of this server; a catalogue song is turned into one first (`POST refs/resolve`, as playing does).
* **Where an added song goes (H-phone-9).** `queued: true` with `at: end` means a person added it: it goes behind the current song and the added ones that wait directly after it, ahead of the rest of the list. `next` goes right behind the current song. `queued: false` with `at: end` is a list that is still arriving: the true end, unmarked. `at: end` with no `queued` is an app from before the flag: the true end as before, and marked (a list still arriving from such an app is marked too). The mark holds its turn only while no unmarked song of a list stands before it: in a Jam that holds a list, such a song stays at the end and later adds from updated apps play before it. The entry keeps the mark (`queued` on it, absent otherwise); `next` and `now` entries have it too, and so has a song the host moves in ahead of a marked one that waits. It is a flag and not a fourth `at` value so that the pairings stay as before: a server from before it ignores the key and puts the song at the end (it would refuse an unknown `at`), and an app from before it sends `end` alone and keeps its order.
* `ended {entry}` moves the queue once, however many devices say it, and **not on stale news**: when `baseRev < transportRev` it changes nothing unless the server's own position is within 2 s of the song's end (a speaker that finished just as somebody sought back must not skip the song). `cannot {entry}` is a device saying it has no audio for the current entry; when every device that makes sound has said it, the Jam skips it.

**Repeats are slice 2's:** the table of `(jm, device, operationId, command hash, resulting revision)` belongs to the route's transaction; the rules of slice 1 keep none of it.

**What a command does** (the rules of `packages/encore_session`'s reducer, which become the shared table of tests): `previous` after 3 s, or on the first song, restarts it; removing the current song puts the next one in its place from the start (the first, if it was last); the end of the queue stops on the last song, ready to replay, unless repeat is `all`; `ended` with repeat `one` starts it again; `add now` inserts after the current song and plays it; `add end` with `queued` goes behind the marked songs that wait directly after the current one; adding to an empty queue makes it the current song, and a person's add starts it (R1: nothing plays until somebody adds a song), while a list still arriving (`queued: false`) does not.

**Live channel.** To attached devices: `{"type": "jam.state", "state": …}` after every change and once after `hello`; `{"type": "jam.ended", "id": "jm_…", "why": "host_left" | "removed" | "idle"}` to a device the Jam is over for while its channel stays open (a sign-out, revocation, lock or new password closes the channel with 4401 instead: that is its notice, and it is sent nothing more of the Jam). On `resync` a Jam client asks `GET jams/current`. From the client, the only new message: `{"type": "jam.clock", "t0": <client ms>}`, answered `{"type": "jam.clock", "t0": <same>, "serverMs": …}`. A browser session that has expired is found on these messages as on opening: the device is detached and the channel closed (4401).

**Staying in step (the client's part).** No sound before three clock samples; five at the start, then one every 10 s while playing; samples are thrown away on reconnect or when the device's clock jumps. Offset: median, slow round trips dropped (the old estimator). More than 250 ms off: seek; otherwise change speed by at most 2 %, or only seek where the device cannot (`can.nudge` false). A person may set a delay for a speaker whose lateness no software sees (Bluetooth, a television). A browser that may not start sound without a tap says so (`ready: false`) until tapped. **If the server is away:** the current song plays to its end, then the device stops and says why.

**Audio.** Each device that makes sound asks its own server for the song's address (`GET refs/{sr}/stream-url`) and for the next one ahead of time. No device ever gets another server's address. Removing somebody ends their membership and updates at once; it does not recall an address already given to a person of this server, who may play those songs anyway (guests from other servers get grants instead, `P4-09`).

**Life.** Stored in the database; survives a restart. A Jam ends when the host leaves, or after six hours in which no command arrived **and** it was not playing on a connected device. A revoked, locked or removed device or person leaves at once. The code dies with the Jam.

**With the rest of playback.** While attached, a device does not write the person's resume bookmark (`P2-08`) and nothing restores one over it; for "one device at a time" (`P2-09`) a device that is a speaker of a Jam (attached, `plays`, `ready` and in the output, the Jam playing or
paused) holds the person's lease.

**"Ready for any client" read against this:** the channel signs in with its first message; every action is an HTTP call whose result arrives as `jam.state`; no rule reads a device's kind, only what it says it can; the clock is measured on the channel; which audio formats a browser can play is verified in `P6-02`, not assumed.


### P4-02 · Slice 1: the rules (3 Dec 2026; the lead's design, reviewed by the advisor before the code)

`server/encore_server/encore_server/jam.py`: pure and deterministic (no database, the clock passed in), and a shared table of cases
(`tests/fixtures/jam_cases.json`) that another client can run too. No route, no migration, no feature advertised; the old Dart package and
the app stay as they are until slice 4.

* **Kept beside the snapshot, never sent:** `nextEntry` (a number is never given twice), the removed persons, the devices that said
  `cannot` for the current entry, and how many songs in a row were skipped because nobody could play them. People and devices are keyed by
  **(server, id)**, never by id alone.
* `rev` goes up by one on every change. `transportRev` becomes that `rev` when what plays or where changed: play, pause, seek, next,
  previous, jump, add now, an add into an empty queue, removing the current entry, advancing on `ended` or `cannot`, a change of output,
  and the fall back to "everyone". Not for repeat, volume, an add at the end or next, a move, joining or closing.
* `play`, `pause`, `seek`, `next`, `previous` and `jump` change nothing when `baseRev < transportRev`. Queue changes apply whatever
  `baseRev` says. `seek`, `next` and `previous` name an entry and change nothing when it is not the current one.
* An entry number never given: refused. One given and since removed: nothing changes.
* **Who sounds** (`sounding`, used by the rules and, from slice 2, by the one-device lease of `P2-09`): mode "everyone", every attached
  device with `plays` and `ready`; mode "one", that device only.
* `cannot {entry}` counts only from a device that sounds. When every sounding device has said it, the Jam skips (repeat "one" does not
  hold a song nobody can play). The same is judged again when a device leaves or stops sounding. After as many skips in a row as the queue
  has songs, it pauses. `ended`, or a person's transport command, starts that count afresh. With nobody sounding, nothing is skipped.
* The output device leaving, or no longer playing or ready: **pause**, then "everyone".
* `add` takes the ref and the song's description (the route makes both); the rules bound the sizes (500 songs, 32 people).
* Nothing is assumed or let in on trust: a device says `plays` and `ready` (a browser that may not start sound yet says `ready: false`);
  text that cannot be encoded, a description that is not plain JSON, and a length that is not a positive whole number are refused (the
  review of 3 Dec 2026).
* Refusals are stable codes; the route words them, and **must answer unknown, ended, closed, full and removed with one same sentence**
  when somebody tries a code.

### P4-02 · Slice 2a and 2b: storage, routes and the live channel (3 Dec 2026; the lead's design with the advisor, before the code)

Two pull requests. **2a** stores Jams and adds the HTTP calls; **2b** adds the live channel (`jam.state` to attached devices, `jam.ended`
before a removed person stops receiving, `jam.clock`, the 4401 on an expired browser session, idle expiry). The `jam` feature is listed in
`info` only at the end of 2b: no client may start using half a Jam (today's app looks for the old hub and ignores these routes).

**2a:**
* **Device token only**, enforced by the route (not the music server's login with a device header, which proves nothing about the device);
  every change re-checks, inside its own transaction, that the device is not revoked and the person not locked.
* **Storage (migration 0029):** `jam` (id, the rules' state as JSON, the keyed hash of the join code or nothing, made, last command, ended),
  `jam_member` (jam, person; **a person is in one Jam at most**) kept in step with the state on every write, `jam_operation` (jam, device,
  operationId, hash of the command, resulting revision): a repeat of the same body answers the current snapshot, another body under the
  same id is refused.
* **The server describes the songs** from its own rows; a client sends refs only. People and devices are named with this server's id; any
  other server id is refused (federation is off, D-69).
* **Join codes:** 10 characters of the setup alphabet, shown `XXXXX-XXXXX`, stored only as an HMAC under the server's own stored secret
  (it survives a restart, as Jams do); tries limited per device, per address and for the whole server, in memory only (no address is ever
  stored, P3-34). **Unknown, ended, closed, full and removed answer with one same sentence and status.**
* **The one-device lease (P2-09):** a device that becomes a speaker of a Jam (attached, `plays`, `ready` and in the output, the Jam playing
  or paused) claims it, in the same transaction, whichever path made it one (a press, a join, somebody else's device leaving the one room, a
  sign-out); one function writes a Jam and does it. **A Jam with no song has no speaker** and takes nobody's lease (the Jam page makes one); the first song does. A person alone in their own Jam who adds that song makes the device they add it on the speaker. The previous holder is told after the commit. A claim by another device of a person
  whose Jam device plays turns that device's `plays` off. Tests: A plays
  alone, B joins as a speaker, A is told; A presses Play alone, B's speaker stops.
* **Bounded, whoever asks:** at most 8 devices of one person in a Jam; 240 changes a minute from one device; an ended Jam is deleted with its
  members, its remembered commands and its code; a sign-out looks only at that person's Jam.
* **Reading writes nothing** (`GET jams/current`), unless somebody in the Jam may not be in it any more.
* **For 2b (the review):** only a command that changed the Jam counts against the six idle hours; a press that changes nothing must not.
* **Whoever is signed out leaves at once:** a revoked device, a locked or removed person, a new password. The same check runs inside every
  Jam change, so a revocation made by a command-line tool in another process is caught at the next call.

**2b (the lead's design, before the code):**
* **One writer tells.** `_save` records in `Told` the new snapshot for every attached device of this server, and the ending; `tell` sends
  them after the commit, so a press, a correction, playing alone and a sign-out all reach the others by the same line. Frames carry
  `jam.snapshot` only, to each device by name (never "all of a person's devices").
* **`jam.ended {id, why}`**: `host_left` or `idle` to every device that was attached, `removed` to the devices of a person who is out while
  the Jam goes on; never to the device that asked (its answer says it). A sign-out, revocation, lock or new password closes the channel
  first (4401), which is that device's notice: it is sent nothing more.
* **After `hello`** an attached device is sent `jam.state`. The channel is registered before the Jam is read, so no change falls between.
* **`jam.clock`** is answered with the server's time **at once** (an answer carries one time of the server: whatever it waited for would spoil
  every measurement), at most 60 messages a minute per connection, messages over 200 characters ignored. Beside the answer, one check at a
  time re-reads the device: signed out, revoked, locked or a browser session past its limit closes the channel (4401), and the device leaves
  the Jam. A clock message does not count as the browser being used.
* **Six idle hours.** `command_at` is the last time the Jam was used: a command that changed it, or a look, at most once an hour, that found
  it playing on a connected speaker. A watch looks every minute and ends a Jam unused for six hours (`idle`).
* **Signed in now is one rule** (not revoked, the person not locked, a browser within its limits), asked by signing in, the live channel and
  a Jam. Whoever a Jam finds signed out (a command-line tool, a browser's time limit: nothing else tells the server) is taken out **and their
  live channel is closed**.
* **Cost.** A change makes ONE copy of the state and ONE encoding of it, whoever it goes to; a slow device has at most one `jam.state` of a
  Jam waiting (the newest replaces it: states are whole and numbered); the idle watch takes the write lock only when it has something to write.
* **Pace:** 240 changes a minute for a **person** (not per device: every change is now sent to everybody). Every message a device sends on
  the channel counts against 60 a minute (past it, closed with 4429); the server reads no frame above 16 KB.
* Then `info` lists `jam`.

### P4-02 · Slice 4: the app (the lead's design with the advisor, 4 Dec 2026, before the code)

**Three pull requests.** **4s** (server, additive): the commands `end` and `clearAfter`. **4a** (app, additive, nothing wired): the data
layer. **4b** (app, one step): the switch, and the old hub's parts deleted.

**4s: two commands the drawn screens need.**
* `end` (the host only): the Jam is over for everybody, whatever devices the host has attached ("End Jam for everybody"; leaving from one
  of two devices only detaches it). Others are told `host_left`.
* `clearAfter {entry}`: removes every entry after the current one, which `entry` names ("Clear" in the queue; one command, not one per song:
  a long list would pass the 240 changes a minute). Nothing changes when `entry` is not the current one any more.

**4a: the data layer.**
* The Jam's calls on `EncoreApi` go out with **this device's token** (`Authorization: Bearer`, from `EncoreDevice`; signed in again once on a
  401). Every other call today carries the music server's login with a device header, which every Jam route refuses by design; a test holds
  the app to the bearer path. **No reducer in the app** (B-20: one implementation of the rules): the server's answer
  and `jam.state` are the only truth; the one local state is a scrubber being dragged.
* **Real fixtures:** a server test writes real snapshots and frames to `app/test/fixtures/server/jam-*.json` (`ENCORE_WRITE_FIXTURES=1`); the
  app's parser and its idea of "who sounds" are tested against them.
* **One socket:** `EncoreLive` gets `send` (false while not connected); `jam.*` events go to the Jam layer; `resync` and every reconnect ask
  `GET jams/current`; close 4429 waits long before connecting again.
* **The clock** (`clock.dart`, `drift.dart` move into the app): five samples at the start, then one every 10 s while playing; thrown away on a
  reconnect or when the phone's clock jumps (the wall clock moved by another amount than a monotonic `Stopwatch`, which also times each round
  trip). No sound before three, so **the samples are taken before starting or joining** (the server answers any signed-in device).

**4b: the switch.**
* **This device sounds** when it is in `sounding(state)`: attached, `plays`, `ready`, and in the output.
* **Everybody who joins hears it.** Starting or joining attaches with `plays: true` (this is the change from the old one-speaker Jam: friends
  in two places both listen). "Play on this phone" turns it off for one device (two people in one room); the host can choose one device.
  Another device of a person already in the Jam is offered "Your Jam is on <device>" and attaches as a remote.
* **A speaker follows the Jam and never moves it.** It plays the current entry's ref and sends only `ended {entry}`, and `cannot {entry}` when
  it has no audio (the server skips when every speaker has said it). Staying in step: drift is measured only while the engine says it plays
  and is not buffering, and not for a few seconds after its own seek (a lagging engine must give one seek, not a run of them: tested); more than
  250 ms off, it seeks itself, otherwise it changes its speed by at most 2 % (`can.nudge`). While attached the person's speed setting is not
  applied (1.0 plus the nudge); leaving restores it. The engine holds one entry (a queue would move on by itself); the next two are prepared
  (`refs/prepare`) and their addresses fetched ahead.
* **When the Jam says paused, the speaker pauses and keeps the song loaded**, so that the next start is heard at once (B-150; a player is
  moved to a dragged place with a seek, never dropped; a song chosen or joined while paused is loaded then, silently). **While a call or another app has this phone it gives the player up instead**
  (`yieldPlayback`): `pause` does nothing to a player the call has already paused, which would sound again after the call (B-142). It does
  the same when a call arrives in a paused Jam, since the call may have found the player still playing as the pause arrived. This rests on
  how `just_audio` 0.9.46 keeps its "play again after the interruption" flag (only a pause of a playing player, a play or a stop clears
  it): an upgrade of the library means checking the model in `fake_audio_backend.dart` again. Tested on the real engine over that model
  (`jam_resume_test.dart`).
* **An interruption silences this phone only**, and is read from its own signals (the audio session's interruption begin and end, and
  "becoming noisy"), never from "the engine is not playing" (loading, buffering, a song's end and the speaker's own moves look the same).
  The media session drives the Jam-aware player, not the engine: a press on the lock screen or a headset is a command to the Jam. After a call
  the phone comes back and seeks to the anchor. After unplugged headphones it stays silent. While silent for either reason it shows "Paused on
  this phone" with the way back: another app that takes the sound for good never says that it ended.
  Nothing is sent for either: `ready: false` keeps its one meaning, a device that cannot start sound without a tap (sent for a one-room
  output it would pause the Jam and drop the output to everyone for good).
* **A speaker that is silent with no signal to say why is started again**, after 3 s and then after 6, 12 and 24 s, never at the end of a
  song. A song the player refused (no connection, no download) is not a loaded song. The engine gives its player up in the order it was
  asked: a play asked after `yieldPlayback` is never given up with the old song.
* **No answer is not "no".** A server that could not be asked whether it keeps Jams is asked again (after 15 s, 30 s, then every minute, and
  when the network or the live channel changes); one that said yes is not asked again, so a change of network cannot take Jam away.
* **While the clock samples are taken again** (a reconnect, a new channel) the last estimate tells the time, and the phone's wall clock when
  there is none or the phone slept since; sound still waits for three samples, also after a call or "Play here again".
* **A new live channel to the same server carries the Jam on** (a session is built again after a server update, an address edit or signing in
  again): the phone keeps sounding, the new channel is listened to and the server asked. Another server, or signed out: the Jam is forgotten.
* **One-device lease:** `PlaybackSync` is suspended while **this device is attached** (not merely while the person is in a Jam). A Jam speaker
  claims nothing itself; losing the lease arrives as `plays: false` in the Jam: one stop, no restart.
* **The person's other device** is not attached and is sent nothing of what happens in the Jam. On `device.takeover` or `playback.changed`
  it asks `GET jams/current`; a person in a Jam is shown "Your Jam is on <device>" instead of "Playing on <device>" (whose "Play here" would
  resume the old song and silence the Jam). **It is told when the Jam is over for its person** (`jam.ended`, to every device of theirs but
  the one that asked: it ended, they were removed, or they left with their last attached device) and stops offering it, without an ended page.
  It was not told before (walk of 4 Dec 2026, B-148). An offer the server refuses is taken back too, and an end heard while the app is
  asking is not undone by the older answer.
* **Commands** never wait in the offline outbox (a press while not connected says so). `can.volume` is false until volume is built. One
  `operationId` per press, a retry repeats it with the same body; `baseRev` is the revision on screen when pressed; `seek`,
  `next`, `previous` name the current entry; a move names `after: entry | null`; an unchanged answer to a late press is not an error.
* **Songs are refs** (`refs/resolve` reads and writes the server's own database only, so a whole queue can be resolved at a start). A library row that is a ref is added as it is; other rows and catalogue songs go through `refs/resolve` first (also a
  song tapped in Search during a Jam). A speaker plays the library row of that ref, else streams the ref. Starting a Jam carries what is
  playing: the queue's refs (at most 500), index, position, playing.
* **The ended screen** is drawn from the last state the app held (the server keeps nothing). "Added by" is shown for somebody still in the
  Jam and left out for somebody who has gone.
* **Built (4 Dec 2026), not walked.** Left out and to be added: the QR and the share link of the lobby, "On another server" (P4-10). The
  volume of one room is not built. (Liking from the ended page was left out here and built since: "The ended page", below.)
* **Gating:** `info.features` has `jam`; the hub probe is gone. The code field takes the ten characters of the setup alphabet, any case, the
  dash optional (the drawn six digits are older: the app wins, D-43; `S-50` notes updated).
* **Deleted in the same step:** `packages/encore_session` (protocol and reducer; clock and drift moved), `server/legacy/hub` if nothing ships
  it, `JamClient` with its probe, port 8703, `/hub` and the event-stream reader, with every mention (pubspec, CI, `tools/check.ps1`,
  `server/legacy/reference/compose.yaml`, `AGENTS.md`, `README.md`, `docs/05`, `docs/13` V4, the getting-started guide, the docs map, `31` O-9,
  `33` PB-6). The server test that accounted for every old Dart reducer test (and the table's `old` and `dropped` fields) goes with them: the
  table is then the one description of the rules.
* **Walk (after 4b, `e`, not the owner's):** Android 16 and Android 10 emulators against a test server on `main`: create and join; a guest
  pauses, seeks, skips; leave and rejoin; remove; the host ends it; one phone's network drops; the same person plays alone on a second device;
  a catalogue song. Positions read from the media session and logs.
* **Walk so far (4 Dec 2026).** Builds 167 and 168 found what the tests had not: Jam was not offered on a freshly set-up phone, and the phone
  that started a Jam went silent and stayed silent. **Build 169 (of `1743042e`) walked the list above on an Android 16 and an Android 10
  emulator against a test server: both faults gone**; players within 3 ms of each other after joining although the emulators' clocks differ
  by 108 s; a call, a headset-button press and a song added from the catalogue behaved. It found one fault (a phone offering "Your Jam is on
  ..." was never told the Jam was over, B-148) and two small ones (the sheet that adds songs stayed open over an ended Jam; a joiner saw the
  code without its dash). Fixed, and **seen fixed on build 170**, where "Only this phone plays" worked but did not tell the quiet phone why
  (B-151, fixed since, not walked). Press-to-change time measured: play after a pause is too slow (B-150), the next piece of work. The record
  is `evidence` e12. Seen and meant: a Jam goes on playing when no phone sounds in it (a person who plays their own song elsewhere leaves
  their phones as remotes).

### P4-02 · The ended page: keeping the songs (4 Dec 2026, the lead's design with the advisor; built, not walked; checked on emulators, `evidence` e15)

The drawn frame (`S-50` ended) with the app's own rows, from the last state the phone held; the server gains nothing.

* **Songs listed:** those the Jam played, in the list's order, each once: the entries up to where it stood, and any this phone saw as the
  current song after that (a Jam that repeats has come round). **Not the rest of the list**: a Jam can start with 500 songs nobody heard.
  It cannot be exact: a song jumped over is listed, and one played after a repeat came round while this phone could not hear is not. Before
  this the page listed the whole list.
* **Liking is not a thing of the Jam.** A row is a song of the app: tap plays it, swipe right adds it to the queue, swipe left likes it, "..."
  or a long press opens the song's menu, and a liked song carries the mark. A phone that played the song has its row; any other makes it
  from the server at the first thing done with it, and says so when the server does not give it. A row that had been retired is asked for
  again (liked as it was, it stayed out of Liked Songs), and an id the server merged since answers as the song that stayed (the speaker
  takes the same step). A song on another person's server is `P4-10`'s to give a row to (`13` §5).
* **"You listened together for N minutes":** timed by this phone from the person's own start or join. **Left out when it cannot be true:** the
  app was started in the middle of the Jam, nobody else was ever in it, it ended because nobody used it for six hours, or it was under a
  minute. An end the phone learns after it could not hear counts only to where it stopped hearing.
* "Back to Home" closes the page. The rows show no length of the song (the app's rows never do, D-43).

### P4-02 · The lobby: a share link and a QR code (design, 4 Dec 2026; slice 1 built, the rest not)

Drawn (`S-50` lobby): the code, "Share link", "Copy code"; "the QR and the code are the two ways in, the link is the third"; "Nobody else
has joined yet."

**The link:** `<address>/encore/jam/<CODE>?id=<server key>`. The address is chosen as an invitation's is (`EncorePeopleApi.invitationAddress`:
one that works away from home first); the code as it is shown (`XXXXX-XXXXX`); the key the phone has pinned for its server (`P3-34`,
ADR-R40). A link without a well-formed key is not a Jam link.

**In the lobby** (the drawn state only; once somebody has joined, the code card and "Share link" stay and no QR is added): shown to whoever
holds the code, the QR of the link, "Share link" (the system's share sheet with "Join my Jam on Encore: <link>"; with none, the link is
copied) and "Copy code". A phone that does not hold the code (the host after the app was restarted, the host's other device: the server
keeps only a hash) keeps what it was given; without it, it says the code is on the device that made it and offers "Make a new code" ("A new code stops the old one working."), never making one by itself; the new code brings its QR and link; links made before it are refused at
"Join" with the server's own answer. Link and QR only when the server lists the feature `jam-link` (an older one has no page for the link) and the key is known;
otherwise the code alone, as now. When the address does not work away from home, say exactly that: inside Encore the link works anywhere (it
is a key and a code, and opens no connection to the address); only a tap or a scan that goes through the browser needs the address.

**Opening it in the app** (tapped, shared to Encore, or pasted into the "Jam code" field): a parser of its own (`jam_link.dart`), asked
before the shared text is taken for a playlist to import. Pasted into the field, the link must be read **before the field's length limit**
(an input formatter ahead of it: the field takes 11 characters and would cut a link to its first letters): a link of this server becomes
its code, any other leaves the field as it was and says why. The key is matched against **the keys pinned for the accounts saved on the
phone** (each account's row holds its server's `serverId`), so nothing is asked of a network and a server that is away decides nothing; the
app **never connects to the link's address** for a Jam of its own server and **never joins by itself** (a link must not make a phone sound
or enter a group):
* the key is the server of the account in use: the Jam page with the code filled in; the person presses "Join". In a Jam already, the
  Jam page opens; "leave it first" is said only when the code the phone holds is known and differs;
* the key is another account saved on this phone: say which server it is and that switching to it comes first;
* any other key: "That Jam is on another Encore server. Joining it from yours is not possible yet." (`P4-10`: the link already carries the
  address, the key and the code);
* nobody signed in: the first screen says that joining needs an account on that server, and to ask the sender for an invitation (a guest
  without one is `P4-25`);
* the app just started: wait until the saved accounts have been read, as an invitation does;
* a code that is wrong or over: the server's own answer to "Join", as for a typed one.
Android: `/encore/jam/` joins both intent filters of the invitations (https and http, any host); `MainActivity` already hands a tapped
link on as shared text.

**Opening it in a browser** (Android 12 and later opens a self-hosted link there): `GET` and `HEAD /encore/jam/{code}`, public.
* **It looks nothing up.** Every code of the right shape gets the same page, so there is nothing to guess against, and a chat app that
  fetches a preview learns and uses up nothing. The key in the link must be this server's own (it is public in `/info`, so
  comparing it is no look-up): a code of another shape, a missing key or another server's gets one fixed "not found" page that names nothing.
* It says: this is a link to a Jam on <server name>; "Open in Encore" (the same `intent://` button as the invitation page); the link to copy
  into Encore; joining needs an account on this server. No person, no song, nothing about the Jam.
* The invitation page's headers (`join_page.HEADERS`: not cached, no referrer, not indexed, no script), the name escaped, the key repeated
  only when it is this server's, the origin taken as that page takes it. **No rate limit of its own**: it does no look-up, and where Docker
  hides addresses one bucket would be everybody's.
* The public door lets it through as it does the invitation page (read in the code: Funnel hands on the whole port, `/encore/...` is this
  server's own, `gateway.py`); register it like `join_page`, outside the API prefix and before the music server's catch-all. The server's
  access log is off; nothing else may write the path.
* The server lists `jam-link` in `/info`; `docs/21` section 3 names the path, in the same change.
* **Proofs of slice 1:** the page is byte for byte the same for a live code, an ended one and one that never existed, and a look-up put in
  makes that test fail; no log line holds the path or the code, on a failing request too (the request log writes the route's pattern only,
  `request_id.py`).

**Accepted:** a Jam link shows the server's address to everyone in the chat it is sent to, and to the chat's preview service. That is wider
than an invitation, which goes to one person; the host shares it on purpose, and the code in it ends with the Jam.

**Slices:** (1) the server page, the feature and their tests; (2) the app: the lobby, the parser, the opening cases, the manifest; (3) both
emulators: the link opened with `am start -a android.intent.action.VIEW`, the browser page, the QR read from a screenshot. **Not in this:**
one room's volume, the browser client, Jams across servers.

### P4-02 · The voice-call evening (owner, 4 Dec 2026; US-66)

Friends talk in another program (the owner's example: Discord) while one smokes with a phone, one plays a game in front of a television and
one drives with Android Auto, all in one Jam. What this adds to the Jam's work, none of it done:

* **Speed, measured.** From the press to the change on every other device; targets in US-66. Measured on two emulators on one network (e12):
  pause and next are inside the target; play after a pause was not (B-150): fixed, seen at 13 to 20 ms on build 171 and, after a skip made while paused, at 60 to 91 ms on build
  173 (e13); a dragged position depends on the phone. Still to measure:
  two real internet connections, the pressing finger to its own screen (which waits for the server's answer), a song the server has not made
  ready yet.
* **A voice call in another program on the same phone.** A request to turn the music down is ignored (right). A request for the sound itself
  is treated as a phone call: this phone goes quiet until it ends. Which of the two the common call programs make has to be seen on a real
  phone before anything is changed.
* **The car.** The Jam in Android Auto, on the desktop head unit (with P4-12): the buttons act on the Jam; what choosing a song in the car's
  browse list does during a Jam has never been looked at.
* **The television** has no app yet (D-70: after the phone and the server); nothing in the Jam's contract may assume a phone.

### P4-02 · How long until it sounds: sources, qualities and networks (the owner's questions, 4 Dec 2026)

The owner asked how long a song takes in each of these cases, and for the odd ones too. **One row per case; a result is a measurement with
its record, never a guess.** Targets are the lead's proposals (US-66; `07` J-03 for a Next). "Today" says whether the case can happen in
what is built.

| # | Case | Today | How it is measured | Target | Result |
|---|---|---|---|---|---|
| T1 | A song the server does not have, tapped for the first time by anybody, no Jam | built: search at YouTube, the stream's address, the first bytes, the phone's buffer | server log and first byte; phone `play.tap->playing` | heard in ≤ 3 s | server: first bytes after 2.4 to 2.6 s; on a phone without a Jam not measured (`e14`) |
| T2 | The same after the server made it ready (next in a queue; asked within about 50 minutes) | built | same | ≤ 1 s | server: first bytes after 0.14 to 0.55 s (`e14`) |
| T3 | In a Jam: add a song nobody has and skip to it at once | built | press to every phone sounding | ≤ 3 s, all together | **3.9 s on the old Android emulator: misses** (`e14`) |
| T4 | In a Jam: skip to a song added a while ago (made ready) | built | same | ≤ 1 s | 5.1 s, not made ready (B-157), fixed: **1.5 s** on the old Android emulator (`e14`) |
| T5 | A song the server holds as a file | built | `e13` | ≤ 0.5 s | 0.2 to 0.4 s after a skip (`e12`); 0.7 s for a lossless file (`e14`) |
| T6 | One phone has the song downloaded, the other streams it (one server) | built | press to each phone sounding | both ≤ 1 s, in step | not measured |
| T7 | One person's server has the song, the other's does not | **not built (P4-10)**: each home server finds its own source (`13` §5) | with P4-10 | P4-10 acceptance | not possible yet |
| T8 | The same song as FLAC for one and low quality for another (one server) | built: each phone streams at its own setting (Wi-Fi default Original, mobile data Opus 160) | server: first byte and rate for FLAC as it is, FLAC to Opus 160 and 48, a kept Opus file; phones: load time and in step | ≤ 1 s, in step | old emulator: as it is 0.7 s, made Opus 160 0.6 s, each within 40 ms of the Jam; side by side not measured (`e14`) |
| T9 | Two different copies on two servers (a rip and an upload, a radio edit, a video with an intro) | **not built (P4-10)**; the rule drawn is a length within ±1.5 s (`13` H2), which an intro of the same total length passes | with P4-10 | in step within 0.25 s, or the person is told | not possible yet |
| T10 | A copy from Soulseek and one from the usual way | a file is a file: only codec, bit rate, length and intro matter. **Getting one from Soulseek is not built (P4-04)** and takes minutes, never inside a Jam's wait | with P4-04 (a quality upgrade swaps the file under a song while a Jam may be playing it) | P4-04 acceptance | not possible yet |
| T11 | Through Tailscale (the Funnel address) | built; a computer at home measured first bytes 0.2 to 0.4 s and about 7 Mbit/s in all (`e09`). A phone on mobile data was never measured (P3-28, the owner's step) | added delay of 50, 150 and 300 ms round trip on the test server | press to change ≤ 0.7 s away | with delay added: a press costs one round trip, a new song's first bytes two (`e14`); Tailscale on a phone not measured |

**Odd cases (asked for by the owner; the list is the advisor's).** *Now* can be tried on emulators; *phone* needs a real phone; the rest wait
for the item named.

| # | Case | Can be tried | Seen (`e14`) |
|---|---|---|---|
| O1 | A friend's phone in a pocket: app in the background, screen off for 10 minutes or more, Android's power saving forced on: stays in step, hears presses, keeps the live channel | now | failed (deaf once off screen, B-156), **fixed**: paused in a pocket on Android 16, play followed in 10 ms |
| O2 | The system kills the app in the middle of a Jam; opened again it comes back into the Jam, in step | now | passes: back in the Jam about 7 s after reopening |
| O3 | Two phones press Next within a tenth of a second: one skip | now | passes: five double presses, one skip each |
| O4 | Somebody adds 50 songs quickly: the queue's limit, 240 changes a minute, the server's pace at YouTube | now | passes: 60 adds in 1.5 s, all taken |
| O5 | Five phones make the same new song ready: one look-up at YouTube, not five | now | failed (a search per phone), fixed (B-155) |
| O6 | A phone leaves Wi-Fi for mobile data in the middle of a FLAC: the quality is chosen only when a song is loaded, so the data goes on at FLAC | now | no break; the rest comes as FLAC over mobile data; presses still heard |
| O7 | A friend on their own Wi-Fi elsewhere, with an account on this server, streams Original (FLAC) through the Host's upload; several such friends fill it (`e09`: about 7 Mbit/s in all) | now | not measured; by calculation about seven friends on FLAC fill the line of `e09` |
| O8 | The live channel moves from the home address to the away address during a Jam | now | not measured (needs an away address) |
| O9 | A slow, uneven line (the clock's samples assume the way there takes as long as the way back); a car in a tunnel: gone for 30 s, back slow | now (added delay) | tunnel: 22 s deaf after it (B-158), **fixed**: sound 3.8 s after the network; slow, uneven line not measured |
| O10 | A song of a few seconds; a two-hour song and a jump near its end | now | passes; a speaker now says a song ended within 0.1 s of its own end (B-159: the 5 s file after 4.9 to 5.2 s, `e14`) |
| O11 | A live or gapless album: the Jam's player holds one song, so there is a gap between songs | now | the gap is not measured; each song's end was cut too, fixed (B-159, `e14`) |
| O12 | One phone plays a file with its loudness levelled, another a YouTube stream: different loudness | now | not measured (emulators are not heard) |
| O13 | A file the phone cannot decode, sent as it is (high-resolution FLAC or ALAC on an old phone): only that phone goes quiet, and says so | now | a 24-bit 192 kHz FLAC plays on the old emulator |
| O14 | The keeper finishes saving a song while a Jam is streaming it: the next load is the file; is the place in it the same | P4-04 / keeper | - |
| O15 | A guest's server in another country cannot play the adder's YouTube upload | P4-10 | - |
| O16 | A voice call in another program on the same phone (Discord): is the music silenced or turned down; does a Bluetooth headset fall back to call quality; does the call pick the music up | phone | - |
| O17 | Bluetooth earbuds or a car add 0.1 to 0.3 s the app cannot see; Android Auto in the car (P4-12) | phone | - |

## P4-03 — Friend activity — Size M
* **Order.** Needs: none.
* **Why.** US-62.
* **Do.** Opt-in per person (off by default); "what my friends who share are playing now / recently"; on the live channel; the Host
  sees nothing unless they are a friend who shares.
* **Acceptance.** Two emulators: sharing on → the other sees it ≤ 2 s; off → disappears at once.

## P4-04 — Quality tier on song refs — Size L
* **Order.** Needs: none.
* **Why.** US-63; owner decision D-4; default D-12 (off until the Host switches it on).
* **Context.** The old `encore-quality` (139 tests) wired Lidarr 3.1 + slskd + Soularr, proved one album end to end in 13 s on a
  private Soulseek network; the real network found nothing for four obscure albums; Lidarr needs the artist monitored and the album
  marked after the refresh (8.5 min refresh for a 126-release artist); its "upgrade map" exists only because file ids changed. With
  song refs, an upgrade is just a new `file_id`.
* **Do.** Module `quality` + an optional compose profile (Lidarr, slskd, Soularr; no published ports; nothing shared to the network);
  admin switch with plain-words risk text; upgrade only kept songs (D-3 rules); attach the better file to the same song ref; keep the
  old file 14 days for a way back.
* **Acceptance.** On the dev VM (private Soulseek network as before): a kept song is upgraded to FLAC and its likes, playlist places, **A Jam that is playing the song (T10, O14):** the upgrade does not move anybody's place in it by more than 0.25 s, or it waits until the song is in no live Jam.
  downloads and resume position are unchanged; switching the tier off stops all network activity of the three programs.
* **D-61.** The lossless sources are an add-on of the model of the add-ons document that P3-20 writes (to be numbered 35): off by default with its plain risk text, switched on by a button or by `encore`, and either run by Encore or pointed at the person's own containers. Do not design a second switch here.

## P4-05 — Year in Music from the server's play history — Size S
* **Order.** Needs: none.
* **Why.** US-64; today it reads Navidrome's scrobbles, which miss plays of songs without files (old bug B46).
* **Do.** Read `play_event` from the Encore server; keep the screen; add songs played from YouTube.
* **Acceptance.** The numbers match an independent count from the database for one test person.

## P4-06 — Walk the whole app again — Size M
* **Order.** Needs: P4-02 [p], P4-07 [p], P4-09 [p], P4-10 [p], P4-01 [p], P4-04 [p], P6-02 [p]. Why: the walk covers US-60 to US-64 and the new journeys and, from 2026-11-04, the browser version (P6-02), so it follows the features it walks; it is the last task of the feature set..
* **Do.** All journeys of `../07` §7 plus the new ones for US-60 … US-64 on profiles A–C and two emulators; fix S1/S2.
* **Acceptance.** No open S1/S2; the QA report lists what was not run and why.

## P4-07 — Encore Connect: your devices, handover and remote volume — Size L
* **Order.** Needs: P2-08 [d], P2-09 [d], P4-23 [p]. Why: crossfade (P4-23) changes the player's engine, which this item also changes, so it is done first (audit B-8; a rule of the plan, not a hard need).
* **Why.** Owner: "increase the sound of the music playing on the tablet from my phone, as long as it's the same account … play/pause".
  US-70, US-71; design `../13` §2; risks H1, H5, H6, H10, H15.
* **Context.** The player's "Devices" button opened Android's output switcher; D-28 took it out on 2026-10-30, so this task adds Encore's own sheet to an empty place (the old call was `AudioOutput.showSwitcher()` in
  `now_playing_screen.dart`). `audio_service` 0.18.19 supports remote playback info (`androidPlaybackInfo` with
  `RemoteAndroidPlaybackInfo`, callbacks `androidSetRemoteVolume`, `androidAdjustRemoteVolume`). P2-08/P2-09 give playback state
  and the active-device lease.
* **Do.** Server: device registry, device state (playing, position, volume, available), commands with revisions over `/encore/live`,
  transfer. App: Devices sheet (this phone + other devices, greyed when unavailable with the reason), transfer at the same second,
  remote controls (play/pause/next/prev/seek/queue/like/volume slider), media session in remote mode so the hardware volume keys and
  the system volume panel control the active remote device; on the target, a platform channel applies `AudioManager` media volume and
  reports changes (buttons, system panel). "Always ready to play" setting with a persistent notification. Spike first: H10 (setting
  volume from the background on Android 15/16).
* **Acceptance.** J-16, J-17 on two emulators (phone profile A, tablet profile E) at home and through the public address.
* **Owner, 7 Nov 2026 (D-66):** "pick where to play this music: a Bluetooth device, headphones, the phone speaker, a browser, or another phone (both connected to the same account, you can test it with the real phone and the emulator)". The first two sections of the Devices sheet are split: **This phone** is `P1-25`, **Your other devices** is this task, in the same sheet. A first test needs only two apps on one account (the A35 and an emulator); a browser device needs the web client, which is not planned in Now. The owner may want this nearer the top of the list than position 76: his to move on the board.

## P4-08 — Home-server relay: the app only talks to its own server — Size M
* **Order.** Needs: P4-09 [i]. Why: the relay is the layer through which the home server calls the other server, and its acceptance is a capture of a cross-server Jam, which needs P4-09 and P4-10..
* **Why.** Owner: one person, one account; no second account in the app (`../13` section 3, ADR-R17).
* **Do.** In the Encore server, a relay layer: cross-server features (friends, activity, Jam, shared songs) are requested by the app
  from its own server, which calls the other server and returns or streams the result. The app never stores another server's address
  or token. Remove any multi-account idea from the app.
* **Acceptance.** A network capture of a guest phone during a cross-server Jam shows connections only to its own server.

## P4-09 — Connecting with people on other servers (federation core) — Size L
* **Order.** Needs: P0-09 [d], P4-03 [d], P4-19 [d].
* **Before it merges (2026-11-03).** An ultrareview (`/code-review ultra`, run by the owner) of the signed server-to-server code: it is the riskiest code in the plan.
* **Why.** Owner: "how can I add a friend who is on a different server" / "maybe servers communicating with each other? opt in?".
  US-72, `../13` section 4, H8, ADR-R16. Opt-in at two levels: the Host's switch (D-13) and both people accepting.
* **Do.** Server identity (key pair, `/.well-known/encore`), signed server-to-server requests, friend links via one-time QR/link codes,
  friends list in the app (same-server and other-server friends together), remove friend, the Host's switch "Allow friends from other
  servers", rate limits per remote server. Friend activity (P4-03) and Jam invitations work for both kinds of friends.
* **Acceptance.** Two servers (dev VM + a second clean VM, both with public addresses): people on each become friends by QR in
  ≤ 30 s; removing the friendship stops all sharing at once; a forged request (wrong signature) is refused (test).

### P4-09 · Holes in the sketch of `13` sections 4 and 5, to close before any code (review of 3 Dec 2026)

A read-only Codex attack on the design; the blockers were checked by the lead against the texts and the code.

| Rank | Hole | What closes it (proposal) |
|---|---|---|
| Blocker | A friend code carries a server address that our server then calls, with no rule for what it may call (server-side request forgery) | the code is an HTTPS host name only (no address literal, port, path); no redirects, no proxy settings from the environment, every resolved address checked to be public, including the one connected to |
| Blocker | "Keys are pinned on first contact": whoever stands in the middle at first contact chooses the key, and there is no rule for a lost or changed key | the code carries the server id (derived from its public key, `identity.py`); a changed key is a different server: sharing stops until the two people connect again |
| Blocker | The "Jam grant" that lets the other server fetch audio has no audience, expiry, size limit or revocation; today's stream address binds only person, song and a six-hour expiry (`auth.sign_stream`) and must not be reused | a grant bound to one peer server, one Jam, one queue entry and a byte budget, minutes long, every request signed, checked again while streaming |
| Blocker | `13` H3 says a guest whose own server is offline cannot join; P4-10's acceptance says such a guest still hears every song through grants | decide which; the relay model supports only H3 (or the guest seat of D-15) |
| Major | Signed requests are named but not what is signed, the replay window, or how two versions agree | RFC 9421 with Ed25519 over method, path, query, body digest, date, nonce and recipient; nonces kept until they expire; versions listed in the discovery answer |
| Major | Limits "per remote server" do not hold against many new servers, long waits, transcodes or cache growth | limits per peer and in all, on streams, bytes and cache |
| Major | What the other Host can learn and keep is not written down; a forwarded address header must never identify a peer | the peer is identified by its signature only; retention and log rules in `21` |
| Major | Removing a friend must stop what is already running | revocation checked inside a running stream, not only at its start |

**Proposed slices, each with its own tests:** safe discovery only; signing, pinning, replay and versions; friend request and removal between two servers; Jam control across servers without audio (the guest server asks the host server and waits for the answer: no server-to-server websocket, so it works through Funnel and plain proxies); audio grants; only then sharing and shared playlists, with their own permissions.

**Ready for any client and opt-in (D-69, D-70), part of the acceptance:** a new install and an updated one come up with friends on other servers **off**; while off, every server-to-server route answers as an unknown route and the server calls no other server. Nothing in the protocol depends on the kind of device behind either server. The setup drawing that shows the switch preselected is redrawn first.

## P4-10 — Jam across servers, sharing, collaborative playlists — Size L
* **Order.** Needs: P4-02 [d], P4-09 [d].
* **Playlists both can edit** among people of one server come first, as N-56 (D-76); this item adds members on other servers.
* **Why.** Owner: "jam with him songs I have on my server, he has on his server, none of us have". US-73, U5, U6, `../13` §5, H2–H4,
  H7, H9, H24.
* **Do.** A guest's home server joins the Jam on the host's server (server-to-server; a Jam code is enough, no friendship needed) and
  relays it to its own phones; a Jam-only guest seat for people with no Encore server if the owner keeps D-15; portable song
  descriptors in the Jam queue; each home server finds the audio for its phones (own file → own YouTube source with the adder's
  video id → the other server's Jam-scoped grant, cached only for the Jam, transcoded Opus 96–128);
  the ±1.5 s version rule; per-phone offset reporting; the Host's switch for cross-server Jams. Share a song/playlist as a link
  (resolved on the receiver's server); collaborative playlists with members on the same or other servers.
* **Acceptance.** J-18 passes; a guest whose own server is offline cannot join and is told why (`13` H3, D-70); a song the guest's server cannot get itself plays through the host's grant; the host's upload use is shown. **Timing (the owner, 4 Dec 2026; P4-02's table T7, T9, O15):** from a press to the change on a phone of the other server ≤ 0.7 s; a song only the other server has is heard within 3 s of the press; a copy whose length or start does not match the adder's is told apart or the person is told; a song the guest's server cannot get because of its country is said and played through the grant.

## P4-11 — Tablets and large screens — Size M (un-parked by D-54)
* **Order.** Needs: P5-06 [p], P6-02 [d], P6-08 [d]. Why: the tablet reuses the large-screen layouts that the browser player (P6-02) builds (D-58); the layouts are drawn first (D-43), which is P6-08; and docs/tasks/P6-later.md says the tablet layouts need "the phone app proven in daily use", which is the public release..
* **Un-parked (2026-11-03, D-54, amending D-18).** It is the first of the three last items (tablet, then TV, then iPhone).
* **Why.** U1: the owner uses a tablet; Android 16 ignores orientation/resizability locks on screens ≥ 600 dp for apps targeting SDK 36.
* **Do.** Adaptive layout: navigation rail, list + detail panes, player as a side panel in landscape; keyboard and mouse basics.
* **Acceptance.** Profile E and a landscape tablet emulator: every screen usable in both orientations and split-screen; screenshots in the PR.

## P4-12 — Android Auto: browse your music and play by voice from the car screen — Size S
* **Order.** Needs: none. Why: U2. **Split 7 Nov 2026 (roadmap grooming, the owner said yes): this item was four unrelated features in one Large task (Android Auto, the home-screen widget, crossfade, the Data saver switch); it keeps Android Auto, the widget is P4-22, crossfade is P4-23, the Data saver switch is P4-24. They differ in size, in risk and in what must be decided first, so each is walked and marked on its own; the friend gate (P3-24) waits for all four.** Reduced on 2026-11-05 (D-61): the owner asked for these before his friend is invited.
* **What exists (audit, `AUDIT-BUILT-2026-11-05.md` feasibility table).** The browse tree and `playFromSearch` (voice search) are already in `playback/encore_audio_handler.dart`; the car app description is declared in the manifest. Never tried in a car or on the desktop head unit.
* **Decide first.** (1) D-18 parked car frames; the owner's request of 5 Nov (D-61) asks for Android Auto before the invitation, so write that down in `10` when this is started. (2) **The distribution risk (audit B-26):** Android Auto hides apps that were not installed from the Play Store unless the phone's Android Auto developer setting "Unknown sources" is on, which collides with GitHub-only distribution (D-56): say in the install guide (P5-07) what a person does, or accept that the car screen needs that setting, and write which.
* **Do.** Walk the browse tree and voice search in Google's desktop head unit (DHU) and, if the owner has a car, in the car; fix what that shows; add what the install guide must say.
* **Acceptance.** In the desktop head unit: browse Home, Library and Playlists with big touch targets, start a song from the list and by voice ("play Fairuz"), see the cover and title, pause and skip from the car screen, and the same on the owner's car if there is one; the install guide says the Unknown-sources step.
* **Size.** S for the code, the rest is the two decisions.

## P4-22 — A home-screen widget: what is playing, with play, pause and next — Size M
* **Order.** Needs: none. Why: U3. Split out of P4-12 on 7 Nov 2026. The audit found no widget code at all (the Kotlin side is `MainActivity.kt`, small channels only), no drawing (D-43: drawn before built), and no conflict with any rule.
* **Do.** (0) **Drawn first** and approved by the owner: a small widget (cover, title, play and pause) and a wide one (cover, title, artist, previous, play and pause, next), in the app's look (`16`); what the widget shows when nothing is playing, when the phone is offline and when the app has never been opened. (1) An `AppWidgetProvider`, the layout and a plugin such as `home_widget`; (2) the current song, cover and state come from the audio handler (it runs in the app's own process, so the state is readable); the buttons send media commands and open the app on a tap on the cover.
* **Acceptance.** On the A35: add the widget to the home screen; start a song; the widget shows its title and cover within 2 s and its button pauses and resumes the song with the app closed; next skips; a tap on the cover opens the player; after the app is force-stopped the widget shows its empty state in words, not a blank box.
* **Size.** M.

## P4-23 — Crossfade between songs, with gapless kept — Size L
* **Order.** Needs: none. Why: U7. Split out of P4-12 on 7 Nov 2026. **The riskiest of the four (audit B-8):** the player is one `just_audio` player on one gapless `ConcatenatingAudioSource`, and the engine's window and index logic (`_expectedIndex`, the next-song preparation of P1-04) assume exactly that. A crossfade needs a second player overlapped with the first, which changes how the next song is prepared and how skip, seek and the end of a list behave: a real risk to "the player never gets stuck" (P1-08). **Do it before the features that add more engine behaviour (Jam P4-02, Connect P4-07, smart shuffle P4-01), not after: those three carry a policy need on this item.**
* **Do.** A setting "Crossfade" (off, or 1 to 12 seconds; off by default; gapless between the songs of one album stays gapless, as in Spotify); decide with a one-page comparison first (a second player against a fade at the audio-focus level) and write the choice in the PR; the sleep timer's existing 10-second fade is reused for the curve.
* **Acceptance.** On the A35 and an emulator: two songs with a 6 s crossfade: the audio track is sampled and the outgoing volume falls while the incoming rises, without a gap or a jump; Next, Previous, seek, pause and a lost network during the fade leave the player in a state it says (J-07 and the rapid-Next run still pass; no PLAYING-while-silent); off means the same gapless behaviour as today (a test pins it); the song list's end and repeat-one do not crossfade a song into itself.
* **Size.** L, with real risk.

## P4-24 — One Data saver switch for slow or metered connections — Size S
* **Order.** Needs: none. Why: U9. Split out of P4-12 on 7 Nov 2026. **Decide first what the switch means:** "Data saver" is already one of the quality levels (Opus 48 kbps, `domain/audio_quality.dart`, chosen in Settings > Playback), so the planned single switch may only duplicate it. Proposed meaning: one switch that, when on and only while the phone is on mobile data, caps streaming and new downloads at the Data saver level, stops preparing the songs after the next one on the phone's side, loads small pictures, and syncs less often (P1-14 "Less syncing" holds the sync half; do them together or say which half is which).
* **Do.** The switch in Settings (one line, with the plain words of what it does); nothing changes while it is off or while the phone is on Wi-Fi. **Three effects sit behind the switch** (streaming and new downloads at Data saver quality, only the next song prepared on the phone, small pictures only); the fourth, syncing less, is P1-14's: it is always on there, behind no switch. **Drawn:** S-72 Playback (one line under the two quality rows) and Downloads and storage, C and X, in the states off, on while on Wi-Fi, on while on mobile data. The switch is a cap, never a second quality choice: the person's own choices are not overwritten and come back when it goes off. One stored setting and one derived value, "Data saver is in force" (switch on AND the phone on mobile data), read by every consumer (quality, downloads, pictures, prepare-ahead); none of them asks the network on its own.
* **Acceptance.** Measured with the phone's own per-app data counter on mobile data: with the switch on, a four-minute song streams in about 1.5 MB or less (48 kbps), and a Home page of pictures loads in less than half the bytes (the idle sync moving less is P1-14's acceptance, not this switch's); with it off, or on Wi-Fi, the numbers equal today's.
* **Size.** S.

## P4-13 — Problem reports and battery-saver guidance — Size M
* **Order.** Needs: none.
* **Why.** U15, H12.
* **Do.** Opt-in crash/problem reports stored on the Host's own server (stack trace, app version, device model, Android version, last
  20 log lines without personal data), an admin "Problems" page with export; detect aggressive battery savers by manufacturer and show
  a one-time guide.
* **Acceptance.** A forced crash on the emulator appears in the admin within 1 minute; nothing is sent anywhere else (network capture).
* **Idea to engineer first (owner, 2026-10-22): a message to the server owner, for any user of any server.** A person types a note in the app
  (a problem, a request "please add this album", a question); it goes to the server he signed in to and the owner sees it in an inbox in Your
  server, with a live-channel nudge; the technical details are an opt-in tick; the owner can answer in the app. It replaces "message him on
  WhatsApp" only where the owner is not somebody you can message, so it is worth building when a server has more than a few people. Open: spam
  and abuse limits per account, what the owner may read (never listening, R33), whether answers are shared. A share-sheet-only version was
  built and put on hold (`parked/in-app-report`, ADR-R35): it did not need a server, but it did not help anybody who can already message the owner.

## P4-14 — "Wrong song?" and the Host's metadata fixes (server + app + admin) — Size M
* **Order.** Needs: P2-12 [i]. Why: the alternatives and previews of the "Wrong song?" sheet come from the catalogue module..
* **Why.** `../19` §5, H23: wrong versions will happen and today nothing can fix them.
* **Do.** The "Wrong song?" sheet with up to 5 alternatives and previews; server-wide apply with history and Host undo; re-keep the chosen
  version as a new file (likes stay); Admin → Music: edit a ref's title/artist/album/cover, recent fixes, duplicates.
* **Acceptance.** A live version replaced by the studio version keeps its likes, playlist places and downloads (which update on Wi-Fi).

## P4-15 — Browse, history and playlist details (app + server) — Size M
* **Order.** Needs: P2-17 [d].
* **Why.** `../27` §1: holes in "Find music" and "Organise".
* **Do.** Browse: charts of the server's country (Deezer charts), moods and genres, editorial playlists (public YouTube Music/Spotify
  editorial lists imported with "Follow the original", P2-17); a full **Recently played** screen from `play_event`; playlist descriptions.
* **Acceptance.** Browse is never empty on a brand-new server; Recently played matches the server's history for a test person.

## P4-17 — Compare tastes (opt-in on both sides) — Size M
* **Order.** Needs: P4-09 [d].
* **Why.** US-65 (owner, 2026-10-24: *"a listening-habits comparison between users of the same server, and between friends; but sometimes I don't want to share what I listen to, so it should be opt-in"*). Later: after the owner has used the app daily.
* **Do.** Server: a per-person switch `taste_sharing` (off by default) and a match computed from the plays of the two people who have **both** switched it on: artists and genres they share, a score, a shared playlist (the pattern is Spotify's Blend); listening marked private is excluded; withdrawing deletes the match at once. App: the switch in Settings > Privacy (one sentence on what is shared), the screen S-54 (`design/00`), and nothing at all for a person who has not agreed. Across servers only when the server allows connecting with other servers (P4-09).
* **Acceptance.** Two emulators: both off, nothing appears anywhere; one on, the other sees nothing and the first sees "waiting for <name>"; both on, the match shows within 5 s; one withdraws, it disappears on both within 2 s and the server holds no copy; a private play never changes the match (a test with a model: Hypothesis, `ADR-R41` T3).

## P4-16 — Profiles on a shared device (tablet, TV, a family phone) — Size L
* **Order.** Needs: P4-11 [d], P3-03 [d].
* **Why.** Owner, 2026-10-22: *"In a shared tablet, Android TV, same app, same server, multiple users, we should implement switching users,
  after signing in I mean: you can leave the session, someone else signs in, but it is a trusted device, no need to sign out."* And: offline mode
  showed every download "mine or not".
* **Design.** A device can hold several **profiles**, one per person who signed in on it. A profile is what a server row already is: the person's
  account on a server, their library, their downloads, their queue, their credentials in secure storage. Today the app opens the lowest server id;
  this task makes the active profile a choice.
  * **Trusted device** (a switch in Settings, on by default on tablets and TVs, off on phones): the app opens on *Who's listening?* with the
    profiles' names and pictures, "Add someone" (sign in, or join with an invitation/QR) and "Guest" (one session that leaves nothing behind).
    Picking a profile needs no password on a trusted device (it is the sign-in that was done once); an optional 4-digit PIN per profile guards it.
  * **Switch user** from anywhere (the profile picture in Home and Settings): stops the player of the old profile (or hands the queue to the new
    one if it asks), swaps the session, keeps everything of the old profile exactly as it was.
  * **Leave the session** (the old "sign out" without deleting): returns to the picker; removing a profile and its downloads is a separate, asked step.
  * Downloads, queue, history, covers cache keys and Jam state are per profile; the files of a download live in the profile's folder; the library
    scope "mine" is therefore automatically the active profile's. A TV shows only what is on it or on the server for that profile.
  * Server side: nothing new is required (each profile is a person with its own device token); the owner can see a device's profile names in
    the device list.
* **Don't.** Share one login between people; keep a password on a trusted device after sign-in (device token only); mix two profiles' downloads.
* **Acceptance.** J-18 (new): two people on one emulator, each with their own playlists and downloads; switching takes ≤ 2 s; offline each sees only
  their downloads; the second person's sign-out/removal leaves the first's data; the picker works with the TV remote (D-pad focus) on the tablet AVD.
* **Depends on.** P2-02 (the session is per server row already), P3-03 (device tokens, so no password stays); sizes of the picker for tablets: P4-11.

## P4-18 — Follow artists, and a notification when one of them releases something — Size S
* **Order.** Needs: P2-15 [i]. Why: the new-release alerts that this task shows come from the server-side check that P2-15 builds (ADR-R38 moves the check off the phone)..
* **Why.** The owner, 2026-11-03: "a notification when an artist I follow releases a song". The server already keeps a person's follows (`PUT/DELETE follows/{artistId}`, `17`), and the phone already has a new-release check and the in-app bell, but the check calls Deezer from the phone (an ADR-R38 debt, removed by P2-12 and P2-15) and following an artist is not a finished feature. "Follow artists" used to be a line of P4-12; it moved here because Discover needs it.
* **Do.** Follow and unfollow on the artist page and a Following list; a "New from artists you follow" shelf on Home; a new-release item in the bell (What's new); one opt-in phone notification category, "New music from artists you follow" (ADR-R44 allows at most two opt-in categories; this one and Jam invitations); nothing is sent for artists a person merely played, only for the ones followed.
* **Don't.** Send a person's follows or history to an outside service; post a phone notification by default (ADR-R44, D-52).
* **Acceptance.** Following an artist whose release shows up in the server's daily check gives a bell item within the check interval; the phone notification appears only when the category is on; unfollowing stops it; two people with different follows get different items.
* **Size.** S.

## P4-19 — Start Claude's deep security review before friends on other servers merge (owner) — Size S
* **Order.** Needs: none.
* **Owner's step (D-59).** One command typed by him (`/code-review ultra`, billed): the riskiest code of the plan (signed server-to-server requests) is reviewed before it merges. Claude writes the code on a branch first and tells him the exact command when it is time; P4-09 merges only after. Today: nothing to do yet.
* **Acceptance.** The review ran on the federation branch and every finding is fixed or accepted in writing.
* **Size.** S (his time, not counted).

## P4-20 — Choose how suggestions are made: a ready-made engine or our own (study) — Size S
* **Order.** Needs: P2-12 [i]. Why: suggestions need candidate sources that are server-side lookups, and the study uses them.
* **Why.** The owner wants a complete recommendation system: "implement one or use one that is already made". The advisor decides from numbers, not from taste (D-59).
* **Do.** Compare, on the owner's real plays and on the labelled set, at least: (1) a ready-made source of recommendations that the server can ask (for example ListenBrainz's), (2) an open-source recommender library run inside the server, (3) our own similar-artist and taste-profile model of P4-01. Measure: how many useful rows a new person gets in the first 20 songs, how different two people's rows are, what each needs to run on a small home server (memory, time), and what it sends outside (the server makes every outside call; no person's history leaves it). Write the numbers in an evidence file.
* **Acceptance.** An evidence file with the comparison and a one-paragraph decision by the advisor; P4-01's Do text names the chosen approach.
* **Size.** S.

## P4-21 — Library polish (split out of P4-12) — Size M
* **Order.** Needs: none. Why: P4-12 was one Large task for nine small ones. The owner (5 Nov 2026) asked for Android Auto, the home-screen widget, crossfade and the Data saver switch before his friend is invited; the rest of the list can come after.
* **Do.** Search aliases and transliteration and search history; library sort, filter, pins, folders and custom covers; Liked Songs download with new likes following. Start from `29-spotify-gap-review.md`.
* **Acceptance.** Each sub-task has its own journey; the owner compares side by side with Spotify on his phone and lists gaps.
* **Size.** M.

## P4-25 — Join a Jam with no server of your own — Size M
* **Order.** Needs: P4-10 [d]. Why: D-15 and D-70: the guest seat is the one case where a stranger's device talks to the Host's server, so it comes after the server-to-server Jam and has its own threat model.
* **Do.** The Jam-only guest seat of `13` section 5: no account, no library, gone when the Jam ends; off unless the Host allows it.
* **Acceptance.** A phone with no account joins one Jam by its code, hears every song, and nothing of it remains on the server afterwards; with the Host's switch off the code is refused in words.

## P4-26 — Jam: who is listening, drawn and in motion — Size M
* **Order.** Needs: P4-02 [i]. Why: it decorates the Jam page; the Jam itself comes first (the owner, 4 Dec 2026: for later).
* **Today.** The Jam page says "Jam · N listening" and lists the people with a letter in a circle. Nothing moves and nothing depends on the number. `16` already wants everybody's faces around the cover, "added by" on each song, the song's colour shared by everyone and one quiet celebration when a Jam starts: not built.
* **Do.** Draw first (`design/directions`): **two** people (a couple: two faces joined around the cover), **a few** (three to about six: a ring), **a crowd** (a ring and the rest as a number); somebody joining or leaving, adding a song or skipping shows who did it; each person's colour or picture. Then build, in the phone app first and so that a browser or TV can draw the same from the same Jam state. Keep to `16`: cheap, only while visible, still with "Remove animations" or the battery saver.
* **Acceptance.** Two, four and nine people each look like their own case on an old and a new Android; with "Remove animations" on, nothing moves and nothing is missing; the owner looks at the drawings before it is built and at the result after.
