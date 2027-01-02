# 08 — Roadmap

> **In short.** The plan explained: one flat list (Now) and Later, how an item's needs and a drag work, what "done" means (`tasks/RELEASE-CANDIDATE.md` section 1 is the rule; anything less is "built, not walked"), why the list is in this order and how the estimate is computed. The list inside it is generated from `docs/roadmap/` by `tools/check_order.py --write`; never edit it by hand.

Task details: [`tasks/`](tasks/). **Time is the position in the one list in the next section (no phases, D-57); a task prefix such as P2 is only a topic.** Tasks that do not need each other can run in parallel (one agent each). An item is done only when it is walked **with evidence** (`07` §11).

Owner (2026-10-21): **everything goes into the first version**, even if the release waits months. So the full feature set (P4)
comes before the public release (P5); the core (P1–P3) comes first so those features stand on the new design.

## The plan (read this first)

*Written 2026-11-03 from a read of all 80 tasks (72 of them had no dependency written down), reviewed by the advisor. It first came as phases (M0 to M11). On 2026-11-04 the owner asked for **no phases or groups at all, one list where everything can be mixed** (D-57), so the phases are gone: the plan is one ordered list, and what each phase used to demand now sits on the items it constrains (see "What the old phases demanded").*

**Now and Later (D-58, owner 2026-11-04).** Android and the browser version come first: the server fully set up, a complete recommendation system, every feature and gimmick working. The server on ARM, the tablet, the iPhone and the TV are **Later**: future work to keep in mind, not to bother with now, and not counted in the estimate. Rules that keep Later possible while building Now are in `AGENTS.md`.

**A task id (P2-12) names a topic, never a time. Time is the position in the list.** Where each fact lives (one place each, so nothing can disagree):

| File | Holds | Who changes it |
|------|-------|----------------|
| `docs/tasks/P*.md` | what a task is, its size, and its needs: `* **Order.** Needs: P2-08 [d], P2-09 [i]. Why: ...` | agents, in the PR of the work |
| `docs/roadmap/order.json` | **Now** (`order`: the one list, the sequence of what is not walked yet) and **Later** (`later`: future work to keep in mind and not bother with, D-58); item ids only | **the owner**, by dragging on the board (a move carries what the item needs) |
| `docs/roadmap/status/<ID>.json` | `todo`, `built` (built, not walked) or `walked` (with its proof, a time and who) | agents only, with `python tools/roadmap.py mark`, in the PR of the work |
| `docs/roadmap/items.json` | plain-words titles, kinds, notes, `judge` flags, and the not-yet-accepted proposals (`tasks/PROPOSED.md`) | agents; the board adds an idea typed on it (`pending` until its row in `PROPOSED.md` exists) |
| `docs/roadmap/notes/<ITEM>/*.json` | the **conversation**: notes, details (how an item should turn out), the owner's checks and problem reports; one file per note, never edited | **anyone**: the board page (the owner), or `python tools/roadmap.py note` |
| `<clone>/.git/encore-working/` (never committed) | **Working now**: what each Claude session announced, and when it last said so; shared by every worktree on the computer | the Claude sessions: `python tools/roadmap.py start / update / done` |
| this file | the explanation; the tables are printed by `tools/check_order.py --table`, never committed | by hand |

A need is **`[d]` declared** in the task's own text, **`[i]` inferred** (technical: it cannot be built without it) or **`[p]` policy** (a rule the project chose, such as "the tablet only after the public release"). `tools/check_order.py` (it runs in CI) fails when an item comes *before* something it hard-needs, a task has no Order line, an id is missing or repeated, an entry of `order.json` is not an id, a status says walked without a proof, or the generated list is stale. A policy need only **warns**: the owner may drag past it knowingly.

**The local board is the project's shared memory** (for the owner and every Claude session; developers read the same files). Double-click `roadmap.bat` in the workspace folder (or run `python tools/roadmap_board.py`): it opens in its own window with no address bar (a bookmark address, `http://roadmap.localhost:8765/`, also works). It is a page on your own computer, no cloud and no account, so it works the same whichever Claude account you are signed in to, and it is **the owner's**: it always writes as him. It shows **Working now** (what Claude announced; a claim quiet for 8 hours is flagged "may have stopped"), **Waiting for you** (questions to you, and Claude's ideas that need your yes), **Add an idea** (it goes straight into the list), a progress line, and the **one list**: drag an item (or use the arrows), see each item's size in Claude working days and a live "ready around working day X to Y", open any item to write **details** and notes, and press **its buttons** (below). It refuses a drop that breaks a hard need and warns about a policy need. At the start of a session a Claude session turns any uncommitted change under `docs/roadmap/` into a documentation PR before anything else; the command every session starts with is `python tools/roadmap.py brief`. Formats, rules and the trust model: `docs/roadmap/README.md`.

### What "done" means (and who checks it)

Every row has a mark: **empty = not done; half = built but not proven yet; a tick = done, with its proof on the row; a red "!" = the owner reported a problem**. Done items stay in the same list, greyed at the top (a switch hides them). The word is the owner's own definition of pass, and `tasks/RELEASE-CANDIDATE.md` section 1 is the rule (which server each row needs, and what stays `built`). Anything less is `built`, "built, not walked", however well it was tested. Process tasks are walked by their own check, which is what the proof names.

* **Claude marks** an item with `python tools/roadmap.py mark ITEM built|walked --evidence "..."` in the PR of the work. `walked` refuses a missing proof, takes the item out of `order.json` in the same step, regenerates the lists in this file in that same step (so there is no second command and no stale-list failure in CI), and cites the owner's own check when there is one.
* **The owner's buttons never prove an engineering item** (he is not the tester): *I did this* only on an item that needs him (protect `main`, the keystore): his word is the proof; *I checked it* only where his own judgement is part of the acceptance (`judge`): recorded, cited when Claude proves the item; *It doesn't work* on anything built or done: it reopens the item at the front of the list (never before something it needs) and leaves Claude a note waiting; *Not done after all* takes a check back. They write **notes**, and the state shown is derived from `status.json` plus those notes, so `status.json` keeps one writer.

### Why the list is in this order

* **Gates (D-61), in the order D-95 gives them.** The owner's three thresholds are pink items: P0-14 (he tries the app), P3-18 (he installs by clicking), P3-24 (he invites his friend and they jam). Everything the friend-ready list needs is a need of P3-24, so the order of the list is the order of the road.
* **The advisor's order (D-95).** Faults, then the lists and the player, then joining and Jam, then the friend build, the installer and the Host's pages, then friends on other servers, suggestions and the rest. Jam comes before the installer; friends on other servers after it.
* **Notification when an artist you follow releases something** has three parts: the server's daily check (P2-15, it replaces the phone calling Deezer), the follow and the shelf (P4-18) and the phone notification, which stays **opt-in** (ADR-R44; D-52 allows the one exception for download progress only).
* **"Not for me"** is part of P4-01 (`POST recs/feedback`, `17`): a person's dislike changes only that person's rows.
* **Design before building, on Android first** (D-43): the phone's drawings exist; the large-screen drawings are the first large-screen task (P6-01), drawn by the planning agent and approved by the owner before any code. The browser is built from the same Flutter code (D-55), so the tablet and the TV reuse its layouts later (D-58).
* **The iPhone is last, and it is the only item whose feasibility is decided outside the project.** The app is distributed on GitHub only (D-56): there is no App Store or TestFlight, so an iPhone version can only be installed by sideloading, which P6-04 verifies before any code; a "no" is a result, not a delay.

The conditions of the twelve phases the first draft had (history, D-57), and the sweep of 3 Nov that found the tasks P0-11 to P0-13, P1-15, P2-23, P3-14 to P3-16, P4-18 and P6-01 to P6-07, are in git (`git show a7693a2:docs/08-roadmap.md`); every condition that mattered now sits on the item it constrains.

### How long (the method, so it can be recomputed)

* **Size to effort (an assumption, only a way to compare tasks):** S = 1, M = 3, L = 7 Claude Code working days for **one** agent. The plan never defined them before.
* **Speed (measured):** this repository's first commit (2026-10-21) is "initial import of the app, server and docs", so three of the tasks that look done (P1-08 player never stuck, P1-09 offline, P1-11 resume after a kill) came in with the import and are **left out**. The 15 tasks finished by new work add up to 51 Claude-days over the 10 weekdays from 21 Oct to 3 Nov: **about 5.1 Claude-days per weekday for the whole team** (`RATE` in `tools/roadmap_plan.py`). Sensitivity: counted from 14 Oct, when the earlier project started, it would be about 3.9, which would push the total toward 20 to 40 weeks. An earlier draft of this page said the first guess ("agents times a factor") was too pessimistic; that was based on a speed that counted the moved-in tasks, and it was wrong. Recompute when a large item lands (`gh pr list --state merged`).
* **Slowdown (a stated judgement):** the first two weeks were the greenfield part, with several agents in parallel and the owner away for long stretches. What is left needs the owner (the signing key, the real server, the hardware), real devices (Jam on two phones, a TV, iPhones), outside gates and Claude's weekly usage limit, which has stopped the work twice already (1 Nov and 3 Nov). So elapsed time is the base speed times **1.5 to 3**.
* **A floor for one big task:** one L task cannot be split across agents, so an item is never shorter than its longest chain of needs in Claude-days (a lone L is at least 7 working days; Android TV was wrongly shown as 2 to 3). The estimate is the larger of the chain and the speed-based figure.
* **Built but not walked** costs a quarter of its size (the walk and the fixes it finds); a **reopened** item costs the same (a fix and a new walk); **walked** costs nothing.
* **Not in the numbers:** external waits and the owner's own steps (making the key, installing the real server), which are named on the items that need him.
* **Result:** an item's "ready around working day X to Y" is cumulative in the order of the list, so dragging an item changes everything after it. The total adds up the **whole list**, parked items included (before 2026-11-04 the parked ones were left out: that is why the total grew). **Never a date.**

### The plan (printed from the data)

The tables are not committed here: their counts, estimates and states change with every mark, which made every open pull request conflict. Print them from the data with `python -I tools/check_order.py --table` (order, Later, and Done with its proofs), or open the board (`roadmap.bat`). The data: `docs/roadmap/order.json`, `items.json` and `status/`.

## The topics (what each task prefix is about, not when)

**History.** This is the original plan in seven phases (P0 to P6). Since 2026-11-04 (D-57) there are no phases or groups: the prefixes are only topics, every "exit" below is now enforced on the items (see "What the old phases demanded" above), and the effort figures are superseded by "How long".

| Topic (the old phase) | Goal in one line | Why it came in this order (history) |
|-------|------------------|-------------------|
| **P0 Reset** | A clean, safe, honest repository and process | Everything later lands in it; secrets and the old project's leftovers leave before anything is pushed again |
| **P1 Instant play, stop the worst bugs** | A song you don't own plays in ~2–3 s; the player never gets stuck; offline and covers work | The core promise is broken today (38 s); the fixes are reusable in the new design |
| **P2 Songs as references (the new library)** | Like/playlist/import/resume any song, owned or not; imports in seconds; one device at a time | Removes the root cause of the spaghetti (C3); delivers resume-anywhere and single-device playback |
| **P3 One server, one-command install** | One Encore server program, one port, device logins, published images, installer + browser wizard | Makes Encore installable by strangers and maintainable by agents |
| **P4 Full feature set** | Recommendations per person, Jam (also across servers), friends on other servers, your devices with remote volume, one account per person with servers talking to each other, quality tier, Year in Music, Spotify-class extras | Owner: everything in the first version |
| **P5 Public release** | Signed APK with updates, full device matrix, field test, going public (website and name when the owner wants) | The first public version |
| **P6 Later** | iOS, web/desktop client, devices remote control, localisation, "Encore OS" image | After the first public version |

## P0 — Reset (no product changes)

Tasks: P0-01 secrets out of git · P0-02 homelab out · P0-03 workspace clutter · P0-04 the new repository (clean tree, new layout,
nothing of the old project) · P0-05 rename, re-icon, licence · P0-06 CI for app and server · P0-07 GitHub set-up · P0-08 agent files ·
P0-09 environments as code · P0-10 licence inventory and checks.
**Old phase exit (history; the items enforce it now):** the new repo `encore` on GitHub with `main` protected, CI green on the moved code, no secret or binary in history
(`gitleaks` clean), no trace of the old project's name in the repository, the old repo renamed `old-repo` and archived.

## P1 — Instant play, stop the worst bugs

Tasks: P1-01 lean resolver · P1-02 stream first, limits only for keeping, fault flags · P1-03 two pools + YouTube pacing/back-off ·
P1-04 prepare (top result, page, queue) · P1-05 imported songs use their known video id · P1-06 measurement spans + harness ·
P1-07 search: Top result and one list · P1-08 the player never gets stuck · P1-09 offline without skipping (one calm strip, no permanent banner) ·
P1-10 covers everywhere, offline too · P1-11 resume after a hard kill; media-session position · P1-12 accessibility, insets, big
text, device-profile tests, small UX fixes · P1-13 one volume, consistent loudness · P1-14 stop the sync storm.
**Old phase exit (history; the items enforce it now):** journeys J-02, J-03 (owned part), J-06, J-07, J-08, J-10, J-11 pass on profiles A and B on TYPICAL; J-02 also on SLOW
within the hard limits; no S1 open in the player, search, offline or covers.

## P2 — Songs as references (the new library)

Tasks: P2-01 Encore server skeleton + song refs + library API · P2-02 the app's data layer on song refs · P2-03 play ≠ save,
keep-on-save and keep-on-repeat, albums/playlists play through catalogue songs · P2-04 imports in seconds · P2-05 import stop,
progress, consistent counts · P2-06 Spotify beyond 100 songs · P2-07 remove homelab portal code and the second import screen ·
P2-08 playback state and resume anywhere · P2-09 one device at a time · P2-10 invite-first sign-in and "Bring your music" ·
P2-11 migrate today's installs · P2-12 catalogue: search, matching, duplicates · P2-13 downloads, formats, manifest ·
P2-14 lyrics on the server · P2-15 notifications without push · P2-16 self-describing, self-healing library ·
P2-17 "Follow the original" playlists · P2-18 a changed or expired login is a normal event · P2-19 find your server (a key, the server's own addresses, a first screen without an IP address) · P2-20 Encore mode: the app holds only the device token. Design: `17`, `18`, `19`, `23`, `26`.
**Old phase exit (history; the items enforce it now):** J-01, J-03, J-04, J-05, J-09, J-12 pass; a like on a catalogue song survives the song being kept, re-tagged and moved
(integration test); migration from an existing install keeps every like and playlist (test on a copy of CT 104's database).

## P3 — One server, one-command install

Tasks: P3-01 people, sources, keeper, admin moved into the Encore server; the gateway as the only door · P3-02 published multi-arch
images · P3-03 device tokens, the gateway signs requests to Navidrome, one-way mirror · P3-04 remove Docker-socket control, Firefox,
Google sign-in · P3-05 install script, `encore.local`, `encore` CLI · P3-06 setup wizard and admin pages · P3-07 clean-machine proof ·
P3-08 updates with rollback, yt-dlp freshness, backups, moving computers · P3-09 security and privacy as written ·
P3-10 devices, settings and the Host's safety nets · P3-11 the Tinkerer's door · P3-12 the first outside user. Design: `15`, `21`, `22`, `26`.
**Old phase exit (history; the items enforce it now):** J-14 passes on a fresh Ubuntu 26.04 VM (x86) and on an ARM64 machine or VM, in ≤ 15 min; one published port; the admin
Health page explains every state in plain words.
**Split (D-53, owner 2026-11-03):** the x86 install is proved (`evidence/c01`, `c06`) and what the first outside user needs from P3 comes first; the ARM64 proof and the admin Health page (P3-06, the browser setup wizard and admin pages, PC-only) come later, after Jam and Discover. The first friends use the terminal installer and the app.

## P4 — Full feature set

Tasks: P4-01 listening profile and recommendations per person · P4-02 Jam on the live channel · P4-03 friend activity ·
P4-04 quality tier on song refs · P4-05 Year in Music from the server's play history · P4-06 the whole app walked again ·
P4-07 Encore Connect (devices, handover, remote volume) · P4-08 home-server relay (the app only talks to its own server) ·
P4-09 connecting with people on other servers (federation core) · P4-10 Jam across servers, sharing, collaborative playlists · P4-11 tablets and large screens (parked, D-18) ·
P4-12 Spotify-class extras · P4-13 problem reports and battery-saver guidance · P4-14 "Wrong song?" and metadata fixes · P4-15 Browse, history and playlist details · P4-16 profiles on a shared device · P4-17 compare tastes (US-65, opt-in).
Design: `13`, `14`, `16`, `19`, `20`.
**Order (D-53, owner 2026-11-03; wording corrected after the order analysis): Jam (P4-02) goes first among the features and ahead of P3-06.** Its prerequisites are the device model (P2-08, P2-09) and a public address walked on mobile data (check 2 of P3-12). The catalogue, lyrics and find-my-server work run in parallel and are not prerequisites. Discover (P4-01, with smart shuffle and "Not for me") follows it.
**Decided (advisor, 2026-11-01, reversible, D-48 a): D-18 holds everywhere.** Tablet-specific layouts are parked: P4-11 stays in `tasks/P4-full-feature-set.md` marked parked and is listed in `tasks/P6-later.md`; `03`, `03a` US-75, `14` U1 and ADR-R42 point 5 say so. The phone layout scales on a large screen (Android 16 shows it stretched anyway, `14` U1) until a tablet layout is asked for.
**Old phase exit (history; the items enforce it now):** US-60 … US-64 and US-70 … US-76 pass as journeys (incl. J-15 … J-20 of `14` section 3) on profiles A and B with two people on two emulators; recommendations judged by the owner
on his own account after a week of listening ("does Home know me?"); the quality tier upgrades a kept song on the dev VM without
moving any like, playlist entry or resume position.

## P5 — Public release

Tasks: P5-01 release signing key and CI signing · P5-02 in-app update check · P5-03 full device matrix + 5-day field test (owner +
one friend) · P5-04 cold start ≤ 0.7 s mid-range · P5-05 website, name, legal texts (**when the owner wants**; not now) ·
P5-06 go public (repo, images, first release) · P5-07 Android developer verification and the install guide (parked, D-17) · P5-08 what's new and in-app help.
**Old phase exit (history; the items enforce it now):** every promise N1–N11 (`03` §4) measured on SLOW and TYPICAL and on two real phones; the owner does not open Spotify for
5 days.

## P6 — Later

iOS · web/desktop client (the API is ready from P2) · casting to Chromecast/TV speakers · localisation (French, Arabic first) ·
flashable "Encore OS" image (if Hosts struggle to install Linux).

## Rough size and parallelism

**Superseded (2026-11-03):** these numbers were never recalibrated. The calibrated method is in "How long" at the top of this file, and every item's range is in `tools/check_order.py --table`.

| Topic | Parallel lanes | Rough effort |
|-------|----------------|--------------|
| P0 | 2 (repo/GitHub; CI) | 1–2 days |
| P1 | 3 (server resolver P1-01..05; player/offline P1-08..11; UI/search/a11y P1-07, P1-12) | 4–6 days |
| P2 | 2 (server P2-01, P2-04, P2-08/09; app P2-02, P2-03, P2-10) | 8–12 days |
| P3 | 2 (server consolidation; install/wizard) | 6–8 days |
| P4 | 4 (recommendations + extras; devices + accounts; federation + Jam + friends; quality tier + Year in Music; tablet parked) | 25–35 days |
| P5 | 2 | 4–6 days + 5-day field test |
