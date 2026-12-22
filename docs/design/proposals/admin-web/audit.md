# Completeness audit of the admin-web design

**What is audited:** `index.html` and `notes.md` in this folder (the browser side: installer, setup wizard, the Host's admin pages, join page, reset page), against the requirements baseline and the served code.

**Snapshot, because the design is still being extended by another agent:**

| File | Lines | Bytes | SHA-256 (first 16) | Written |
|---|---|---|---|---|
| `index.html` | 2620 non-empty | 240526 | `092D80E07ABD779D` | 22 Dec 2026 04:03 |
| `notes.md` | 344 | 32531 | `3FC1B4B08A731C53` | 22 Dec 2026 04:03 |

Sections added to `index.html` after that moment are not covered here. At the snapshot the proposal has 16 parts: ten admin pages, the narrow window, installing and first setup, age-restricted sign-in, friends on other servers, a coverage part, and phone echoes of every state. The design's own coverage list (`notes.md` §9) says 111 rows: 96 drawn, 13 missing, 2 out of scope. This audit goes behind those marks: a page counted drawn there may still be missing states here.

**Where I read:** `encore-live` (branch `task/REQ-baseline`): `docs/design/00-screen-inventory.md`, `docs/15`, `docs/35`, `docs/36`, `docs/10`, `docs/11`, `docs/17`, every `docs/requirements/req-*.html` that names a W- page or the Host, `02-nfr.html`, `index.html` and the coverage page; the served web code (`server/encore_server/encore_server/web/*.js`, `*.html`, `*.css`, `web.py`), the admin and setup routes, the join and Jam pages, the route table, `install.sh`, the `encore` command and `compose.yaml`; the old drawings' frame lists (`docs/design/directions/screens-server-and-browser.html`, W-01 to W-10). I did not run anything.

**Marks.**

* **drawn** — the page, its states and its actions are all in the proposal.
* **half drawn** — a page is there but states, actions or branches are missing.
* **missing** — nothing in the proposal.
* **P0** blocks a first-time Host from ending with a working, recoverable server. **P1** the owner asked for it, or a MUST requirement's whole page or action is absent, or a route exists with no page. **P2** a required state or detail of an existing page is absent, or a SHOULD is undrawn. **P3** polish, parked or future work.

**Counts:** 129 items: **1 drawn, 92 half drawn, 36 missing**. By priority: **3 P0, 59 P1, 54 P2, 13 P3**. By group: A 12, B 14, C 21, D 5, E 17, F 23, G 20, H 17.

---

## A. The screen inventory: W-01 to W-11 and T-01

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| A-01 | W-01 The installer wizard | `00-screen-inventory.md` W-01; `req-hst.html` REQ-HST-02; `docs/15` §2 | half drawn | Part 12 draws the install half (door, place, music branches, cards, stages, ready, resume, walls) and the owner form and recovery-key page as they are built today. Not drawn: the welcome with "Step n of 9" and its progress bar, a page for the server's name and colour (the owner form has neither), the music-folder page after the owner is made, "checking this computer", "songs you don't have" with the legal note and the background pace, the away-from-home steps, the phone pairing QR, the first invitation, "all set", and the "two keys to keep" page. No language picker either (`docs/15` says one). | P0 |
| A-02 | W-02 Admin: health | W-02; REQ-HST-03; REQ-VIS-08; REQ-HST-12, 13 | half drawn | Home is drawn at desktop and at 390, 820 and 1180 px. Missing: the failure state (the music server does not answer), a warning drawn as its own state, the disk budget and the biggest-song limit (REQ-HST-13), the statistics beyond one sketch (REQ-HST-12), the "Finish setting up" card (`docs/36` §2), the pause banner (REQ-ACC-11), and any line that says when this browser session ends (`admin/session` answers it; no page shows it). | P1 |
| A-03 | W-03 Admin: people and invitations | W-03; REQ-HST-04; REQ-SRV-15 | half drawn | Drawn: the list, the devices panel, the empty card, the invite sheet, the remove question, the sign-out question. Missing: the reset-password link result (part 15 draws the page but no states), changing a role or making an owner, a lock question, the per-person device route (drawn, no route exists), an invitation QR, a person's full menu, and the recent-invitation list as part of the page (it is drawn in a separate part 03). | P1 |
| A-04 | W-04 Admin: library, away from home, backups, updates | W-04; REQ-HST-05 | half drawn | Library and storage is drawn (new), Away with six states, Backups with four, Updates with four. Missing: restore progress, restore result and a refused restore (wrong key); deleting an old backup; checking that the saved backup key is the right one; an expired away key; the one-button away setup of REQ-ACC-14; an update check that failed; release notes; a rollback as its own action; and the library's empty, loading, scan-failed and scan-stopped states. | P1 |
| A-05 | W-05 Join page | W-05; REQ-HST-08 | half drawn | Part 15 draws a live invitation and the one dead page. Missing "the app is not installed" as its own state (it is folded into the live page), "the app opens", the no-address variant where no Open button can be offered, and a QR. | P2 |
| A-06 | W-06 The web player | W-06; REQ-HST-10 | missing | Nothing is drawn. Parked by REQ-HST-10 and P6; out of scope until it is un-parked. | P3 |
| A-07 | W-07 Admin: settings | W-07; REQ-HST-06; `docs/35` | half drawn | Settings is drawn with name, colour, time zone, add-on rows, a saved state and a cannot-honour state, and the lossless risk. Missing: the Advanced YouTube account entry row (part 13 draws the flow but Settings has no way into it), the pace of background requests, the highest quality away from home, the recommendations switch, "plays any song", the music server's own web page, lyrics, suggestions, the place backups go, the away address as Yours, an add-on's detail page with its health line and restart, the Yours form, and a check that fails. | P1 |
| A-08 | W-08 Admin: logs and diagnostics | W-08; REQ-HST-07 | half drawn | Drawn: filter chips, lines, versions, copy, empty, long, unreadable. Missing: the audit log ("what changed"), "Show older", the "Copied" answer, a download, a search by request id, the redaction layer's proof, and a line that shows what a real redacted line looks like. | P2 |
| A-09 | W-09 Admin: the pages the new rules change | W-09; `docs/36` §2; REQ-HST-05 | half drawn | Drawn: the restore question, the Update button, the away steps as a reading, the add-ons list, Storage, the risk text of lossless and of age-restricted songs. Missing: the restoring state, an add-on opened as Yours, an add-on check that fails, the wizard's two-keys page, the away page actually running the steps, and the budget and biggest-song questions. The restore question is drawn while the design recommends the terminal, which the requirement does not. | P1 |
| A-10 | W-10 Password reset page | W-10; REQ-HST-09 | half drawn | Part 15 draws a valid link and a dead link. Missing: the two passwords differ, a password refused for its length or for being the username, success and signed in, the link expiring after the page opened, and too many tries. The dead page's words ("This link did not work") differ from W-05's identical page that REQ-HST-09 names ("This invitation did not open"). | P1 |
| A-11 | W-11 Jam link page | W-11; REQ-JAM-09 | half drawn | Part 15 draws only "not a whole Jam link". Missing the whole link (Open in Encore plus the copy box) and the address-not-confirmed state of drawings JL-1 and JL-2. | P2 |
| A-12 | T-01 The terminal | T-01; `docs/15` §1 | missing | The command door's text screens are not designed in this proposal. The door card shows `encore install`, which is not a command. `docs/15` writes the output; no new drawing of it exists. | P2 |

## B. The Host's requirements (REQ-HST-01 to 14)

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| B-01 | REQ-HST-01 Every Host action is a button and a command | `req-hst.html` REQ-HST-01; D-61 | half drawn | The proposal shows buttons and a few copy lines (helper install, restore, funnel). There is no command for update, uninstall, autobackup, secure --check, recovery-key, start, stop, restart, addon, pair, discovery or youtube-cookies, and no page shows both doors of one action. | P1 |
| B-02 | REQ-HST-02 The installer wizard | REQ-HST-02 | half drawn | See A-01. The install half exists; the wizard half does not. | P0 |
| B-03 | REQ-HST-03 Health says what is wrong and what to do | REQ-HST-03 | half drawn | See A-02. Failure state missing; every row has no action. | P2 |
| B-04 | REQ-HST-04 People and invitations | REQ-HST-04 | half drawn | See A-03. | P1 |
| B-05 | REQ-HST-05 Library, away, backups, updates | REQ-HST-05 | half drawn | See A-04. Restore is a conflict: the requirement wants a button and its question first; the design recommends the terminal. The disabled-with-a-reason states of Restore and Update are missing. | P1 |
| B-06 | REQ-HST-06 Settings: the switches the app follows | REQ-HST-06 | half drawn | See A-07. Recommendations, the quality cap and Plays any song are not drawn; the name, colour and time zone are drawn but have no route. | P1 |
| B-07 | REQ-HST-07 Logs and diagnostics | REQ-HST-07 | half drawn | See A-08. | P2 |
| B-08 | REQ-HST-08 The join page | REQ-HST-08 | half drawn | See A-05. | P2 |
| B-09 | REQ-HST-09 The password reset page | REQ-HST-09 | half drawn | See A-10. | P1 |
| B-10 | REQ-HST-10 The web player is parked | REQ-HST-10 | missing | Out of scope; nothing drawn. | P3 |
| B-11 | REQ-HST-11 The other controls stay as built | REQ-HST-11 | half drawn | The eleven built controls are not all in the proposal (sign in, turn on and off, copy link, more, unlock, print, continue). No "kept as built" list. | P3 |
| B-12 | REQ-HST-12 How the server is used | REQ-HST-12 | half drawn | One sketch on Home. Missing the person's opt-in ("Let the Host see my listening"), the offline/online split, who is online now, the Jam record, and `encore stats` as the command door. | P2 |
| B-13 | REQ-HST-13 Disk budget, biggest song, installer reserve | REQ-HST-13 | half drawn | Three static rows with Change buttons on Library and storage; no question frames, no warning before full, no full sentence, and no reserve step in the installer. | P2 |
| B-14 | REQ-HST-14 Four widths | REQ-HST-14; D-93 | half drawn | Home at 390, 820 and 1180 px; phone echoes of every main admin page and of some install, Google and friends pages; tablet frames for six screens; four pages at 400 px. Missing 360, 600 and 1440 px, 200 % zoom, keyboard focus, and tablet for every other page. The phone layout is a bottom bar, while REQ-HST-14 says the side menu becomes a Menu button at the top. | P1 |

## C. The installer's decision tree (REQ-INS-01 to 21)

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| C-01 | REQ-INS-01 One tree, every branch resumable and skippable | `req-ins.html` REQ-INS-01 | half drawn | The main branches are drawn and the resume state is drawn. No question has a Skip, no "answer later from the admin" path is drawn, and no interruption-after-each-step state exists. | P1 |
| C-02 | REQ-INS-02 Two doors, one answer | REQ-INS-02; D-61 | half drawn | Only the door card. `encore install` is not a command (the `encore` command has no install subcommand; the real door is `sudo bash install.sh` or the published line). No flag list, no terminal frames, no page/flag/default table. | P1 |
| C-03 | REQ-INS-03 A Linux computer or any Docker machine | REQ-INS-03 | half drawn | One card and the walls. Missing the NAS branch (Unraid, TrueNAS, Synology), the compose file with every variable, and the page that lists them for somebody who skips the script. | P1 |
| C-04 | REQ-INS-04 A virtual machine from a ready image | REQ-INS-04 | half drawn | One card. Missing the first-boot console page (the link and code printed there), the Proxmox import steps and their pictures, the bridge, clock and disk walls, and the sentence that each machine makes its own secrets. | P1 |
| C-05 | REQ-INS-05 A Windows laptop | REQ-INS-05 | half drawn | One wall (virtualisation). Missing the whole program flow, the unsigned-program warning page ("More info, then Run anyway"), Docker Desktop's terms, the named WSL alternative, and the firewall, autostart and sleep questions, each after a yes. | P2 |
| C-06 | REQ-INS-06 A Raspberry Pi | REQ-INS-06 | half drawn | One wall. Missing the card-writing flow, the USB-disk step, the 32-bit refusal state, and what happens until an ARM image exists. | P2 |
| C-07 | REQ-INS-07 Coming from Plex | REQ-INS-07 | half drawn | Folder, M3U import and the ratings sentence are drawn. Missing the import progress and result (matched and unmatched entries listed), a link to how Plex users make M3U files, the no-M3U path, and a Plex that runs on another computer (a network path). | P1 |
| C-08 | REQ-INS-08 An existing Navidrome (Yours) | REQ-INS-08; `docs/35` | half drawn | Address, login, Check, the result, the will/will-never card and the password warning are drawn. Missing the check of the folder Encore needs for kept songs, the failure sentences (wrong password, old version, no songs, unreachable), the Yours card in admin Settings with its health line, the "password changed" state, and what uninstalling leaves. | P1 |
| C-09 | REQ-INS-09 Soulseek set up as one choice | REQ-INS-09 | half drawn | Risk, login, share choice, FLAC note and port note are drawn. Missing the connection test's result, one health line, the share-folder picker, a wrong-login state, where it is changed later in the admin, and what "one process" installs. | P1 |
| C-10 | REQ-INS-10 Soulseek's connection, honest about the router | REQ-INS-10 | half drawn | One static sentence about port 50300. Missing the three answers (connected; connected with the port closed, fewer sources; not connected with the reason) and the Advanced choice to publish the port, with the CGNAT or VPN sentence. | P2 |
| C-11 | REQ-INS-11 FLAC first, cost shown | REQ-INS-11; D-2 | half drawn | A static line "Lossless first Off ... about 1,200 songs fit". Missing the switch, the measured free space, the fallback sentence when only a lossy file exists, and "never replaces a song without asking". | P2 |
| C-12 | REQ-INS-12 Each source on or off alone | REQ-INS-12 | half drawn | Cards can be off, but no drawing shows the five cases (each source alone, and none). Several add-ons have no card at all. | P2 |
| C-13 | REQ-INS-13 Every wall has a sentence and a branch has a time | REQ-INS-13; M-14 | half drawn | Eight walls are drawn (space, Docker, port, folder, already installed, one Windows wall, Pi, setup code). Missing memory, internet, private image sign-in, Tailscale, Plex, Soulseek, Navidrome and the other Windows walls. No measured times are shown. | P1 |
| C-14 | REQ-INS-14 Update, remove and move | REQ-INS-14 | half drawn | Update is drawn on Updates. Remove appears only as a line inside the "already installed" wall. Moving to a new computer is not drawn at all, and there is no uninstall question or result. | P2 |
| C-15 | REQ-INS-15 Choose what you want, as cards | REQ-INS-15 | half drawn | Two pages of cards are drawn. Missing a Skip, the summary that Continue should show, the same card list in the terminal, and an on/off/greyed-with-a-reason state on every card. | P1 |
| C-16 | REQ-INS-16 The cards' rules | REQ-INS-16; D-87 | half drawn | Dependents are drawn under their parents (age under YouTube, real albums under pictures). But "Friends on other servers" is shown greyed while Away from home is off; the requirement says a dependent disappears and is switched off when its parent is off. Missing: the i-info page, the FLAC card, a risk page for the risky cards other than Soulseek and age, an all-off state, and the summary. | P1 |
| C-17 | REQ-INS-17 Nice animations | REQ-INS-17 | half drawn | One spinner. No motion design and no reduced-motion text state. | P3 |
| C-18 | REQ-INS-18 Real stages, honest time | REQ-INS-18; REQ-NFR-28 | half drawn | Stages, a percent, Stop and Keep going are drawn. Missing a failed stage with Try again and its log, the reduced-motion state, the Stop question, the terminal's lines, and the "about N minutes" rule after 10 s. | P1 |
| C-19 | REQ-INS-19 Soulseek asks before the yes | REQ-INS-19 | half drawn | The three sharing answers are drawn. The risk text misses what slskd does to non-sharers (low priority, queues, slots) and what each answer means legally; there is no folder picker, no "what is shared now", and no proof that off stops the network. | P2 |
| C-20 | REQ-INS-20 Age-restricted songs from YouTube | REQ-INS-20; D-84 | half drawn | Part 13 draws the admin pages well. Missing the installer's copy (REQ-INS-21 says the installer's page 2 shows the same), and a before/after playback state. | P1 |
| C-21 | REQ-INS-21 How the sign-in works | REQ-INS-21; D-84 | half drawn | Drawn: risk, the two ways in, the window, Done, signed in, refused. Missing: the installer copy; a cookies-file import page; the per-member permission control; the sign-out question; "the window did not open in 10 s"; "not reachable from another device"; the browser being fetched and removed; and the backup/log exclusion as a checkable state. | P1 |

## D. The Google/YouTube sign-in across the areas

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| D-01 | Advanced YouTube account row on Settings | `req-dld.html` REQ-DLD-05; W-07 | half drawn | The row is not drawn on Settings; the flow lives in part 13. Switching off and deleting, and clearing the remembered age-check refusals, are only sentences. | P1 |
| D-02 | Drawing D-4, the Host's page | `req-dld.html` D-4 | half drawn | The page frame in part 13 has no Settings entry point, but the risk text and the way to the sign-in are there. | P1 |
| D-03 | An age-restricted song in the app | `req-dld.html` D-5; REQ-INS-21 (7) | missing | The admin page says what the app will say, but the app-side state is not drawn anywhere in this proposal (it belongs to the app design; listed so it is not forgotten). | P2 |
| D-04 | Who may play 18+ songs | REQ-INS-21 (8) | half drawn | One line "only me" and one sentence. No control to allow a member one by one, no confirmation, no state for a member who is refused. | P1 |
| D-05 | The cookies-file fallback | REQ-INS-21 (6) | half drawn | A row and a command. No file picker page, no repeated warning, no success or failure, no delete. | P2 |

## E. The add-on model (`docs/35`)

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| E-01 | Songs you don't have (youtube) | `35` §2 | half drawn | A Settings row. No health line, no rest state of its own, no account page except part 13. | P1 |
| E-02 | Pictures, search and artist pages (catalogue) | `35` §2 | half drawn | A card in the installer only; no Settings row. | P2 |
| E-03 | Real albums (album-pass) | `35` §2 | half drawn | A card. No risk page, though "a stamp is permanent". | P2 |
| E-04 | Music server (runs / yours) | `35` §2 | half drawn | Yours is drawn in the installer only; no admin card and no health line. | P1 |
| E-05 | The music server's own web page | `35` §2 | half drawn | A card. No risk page. | P2 |
| E-06 | Higher-quality songs (lossless) | `35` §2 | half drawn | The risk dialog is drawn. No Yours state, no health, no FLAC cost, no Soulseek connection state. | P1 |
| E-07 | Away from home | `35` §2 | half drawn | The page is drawn. No Yours state (an address the Host already has), no add-on card, no on/off, no "Set up" button (REQ-ACC-14 asks for one). | P1 |
| E-08 | Where backups go | `35` §2 | half drawn | The Backups page is drawn. No Yours place (a mounted folder), no off switch, no card in Settings. | P2 |
| E-09 | Friends on other servers (federation) | `35` §2 | drawn | Part 14 draws setup, the off page, requests, connected servers, block and disconnect, and the failures. (It is not built.) | P2 |
| E-10 | Update by itself at night (auto-update) | `35` §2 | half drawn | A switch on Updates that says it is changed on the computer; no page where it can be changed. | P2 |
| E-11 | Lyrics | `35` §2 | half drawn | A card only. | P3 |
| E-12 | Suggestions (recommendations) | `35` §2 | half drawn | A card only; no settings. | P2 |
| E-13 | Rule 1: the risk text before on, again when its version changes | `35` §1 | half drawn | Risk is drawn for lossless, Soulseek and age. Missing for real albums, the music web page, the away address. No "the words changed, read them again" question. | P1 |
| E-14 | Rule 2: off is safe, a planned add-on is a grey line | `35` §1 | half drawn | Several add-ons have no row at all, so their off or later state is not shown. | P2 |
| E-15 | Rule 3: Yours never changes what it points to | `35` §1 | half drawn | The sentence is in the installer's Navidrome frame. No admin Yours form, health line or removal. | P1 |
| E-16 | Rule 4: two doors | `35` §1 | half drawn | See B-01. | P1 |
| E-17 | Rule 5: a restart says so and offers the button | `35` §1 | missing | No restart banner or button anywhere, though `POST admin/restart` exists. | P1 |

## F. Routes and features with no page (read in the code)

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| F-01 | The admin sign-in page and its states | `web/admin.js:16-49`; W-02 control | half drawn | One frame. Missing wrong password, a locked person, a member refused ("Only the owner"), an ended session, signed out, and the server not answering. "Not here" is drawn. | P1 |
| F-02 | The setup code gate | `web/setup.js`; `routes/setup.py`; W-01 | half drawn | One wall, and the owner form and recovery key (part 12). Not drawn: the page where a code is typed, the wait after wrong codes, and the state after the owner exists. | P1 |
| F-03 | The recovery-key page | `web/setup.js:49-76`; `docs/36` §6 | half drawn | The page is drawn in part 12. Missing the print state, the "I saved it" state (the box and the dimmed Continue are static), and the help for a lost key. | P1 |
| F-04 | The page of the owner's two keys | W-09 state 11; `docs/15:9` | missing | Neither built nor drawn in the new proposal. The installer's terminal step prints the backup key, but a Host who never opens a terminal can miss it, and then their backups cannot be opened. | P0 |
| F-05 | The "Finish setting up" steps | `docs/36` §2 point 3 | missing | The `setup_step` progress and the Home card are described, but `setup_step` is not in the code and no page is drawn. | P1 |
| F-06 | `POST admin/restart` | `routes/admin_helper.py:136-140` | missing | A route with a page-level action and no page. Home only says to run the command. | P2 |
| F-07 | `POST people/{id}/reset` | `routes/people.py:148-151` | half drawn | Part 15 draws the page. Missing the result state, the once-only link, its one-hour end, and the rate limit. | P1 |
| F-08 | `GET`/`PUT admin/addons` | `routes/admin_addons.py` | half drawn | Settings rows. No Yours, health, restart or risk-text version. | P1 |
| F-09 | An owner-wide device list and sign-out | REQ-SRV-15; `routes/session.py` (own devices only) | half drawn | Drawn in People, but no route exists for another person's devices. Only the signed-in person's own list is built. | P1 |
| F-10 | `admin/settings` | `docs/17` group admin | half drawn | Name, colour and time zone are drawn; there is no route. | P1 |
| F-11 | `admin/storage` | `docs/17` group admin | half drawn | Storage rows are drawn; no route and no budget question. | P2 |
| F-12 | `admin/library` and the scan | `docs/17` group admin | half drawn | The page and the scan state are drawn; no route. | P2 |
| F-13 | `admin/logs` | `docs/17` group admin | half drawn | The page is drawn; no route and no redaction layer. | P2 |
| F-14 | `admin/updates` and apply/rollback | `docs/17` group admin | half drawn | The page is drawn; no route. | P2 |
| F-15 | `admin/jobs/{id}` | `docs/17` group admin; `docs/36` §1 | missing | No page follows a long job, and no live `admin.job` state is drawn. | P2 |
| F-16 | When this browser session ends | `routes/admin_site.py:25-52` | missing | The route answers it and the page never shows it (the design's notes say "Yes, not shown"). | P2 |
| F-17 | The restore route | `docs/17`; `docs/36` §3 | missing | Deliberately no route. The design draws a Restore button anyway and recommends the terminal; the conflict must be decided. | P1 |
| F-18 | Changing my own password in the admin | `routes/people.py:163-191` | missing | No admin page (the app has one). Suggestion, not a numbered requirement. | P3 |
| F-19 | My own browser sessions | `routes/session.py:126-163` | missing | No admin page lists the signed-in browsers or ends one. | P2 |
| F-20 | Reading the audit log | `audit.py`; `docs/17` | missing | The server writes audit lines; no route or page reads them. | P2 |
| F-21 | Pause keeping songs and imports | REQ-ACC-11 | missing | No route and no page control; the web admin is where the pause would be seen. | P2 |
| F-22 | Owner notices | REQ-ACC-13 | missing | No admin bell or notice page. | P2 |
| F-23 | A QR of an invitation | `notes.md` §4.3 | missing | The join page takes a link; no QR is made on the web page. | P3 |

## G. Host actions in the installer and the `encore` command

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| G-01 | `encore update` | `deploy/encore:1126`; `docs/36` §3 | half drawn | The Update button is drawn on Updates, but no helper action or route exists, and the command is not beside it. | P1 |
| G-02 | `encore uninstall` | `deploy/encore:1137` | missing | No page and no question that says what is kept. | P2 |
| G-03 | `encore autobackup on` or `off` | `deploy/encore:1130` | missing | No switch; the Backups page assumes nightly backups. | P2 |
| G-04 | `encore secure --check` | `deploy/encore:1131`; `docs/21:49` | missing | No page to check the saved backup key. | P1 |
| G-05 | `encore recovery-key` | `deploy/encore:1136` | missing | No page (the wizard's key page is F-04). | P1 |
| G-06 | `encore reset-password` | `deploy/encore:1135` | half drawn | Only the sign-in hint. No page, though this is the owner's own way back in. W-10 is a different link (for one person). | P2 |
| G-07 | `encore start` / `stop` | `deploy/encore:1123-1124` | missing | No page. | P3 |
| G-08 | `encore logs` | `deploy/encore:1122` | half drawn | The Logs page is drawn; no route. | P2 |
| G-09 | `encore status` | `deploy/encore:1121` | half drawn | Home shows health, but not the command's own status lines (version, addresses, music folder, last backup). | P3 |
| G-10 | `encore funnel on`, `off` or `status` | `deploy/encore:1127` | half drawn | The Away page is drawn with the switch and the command. | P2 |
| G-11 | `encore helper install` | `deploy/encore:937` | half drawn | Shown as a command in the walls; no button. | P3 |
| G-12 | `encore apply` / restart | `deploy/encore:1134` | missing | No page. | P2 |
| G-13 | `encore pair` | `docs/15` §1b; ADR-R40 | missing | No phone-pairing QR page in the new design (the Ready page's QR is the setup link). | P1 |
| G-14 | `encore discovery on` or `off` | ADR-R40 D2 | missing | No switch for "show this server on my home network". | P2 |
| G-15 | `encore youtube-cookies import FILE` | REQ-INS-21 (6) | missing | Only a command line in part 13. | P2 |
| G-16 | `encore firstboot` and the appliance console | `docs/36` §5 | missing | No design of the console menu or the printed setup line. | P2 |
| G-17 | Docker Compose for a NAS | REQ-INS-03 | missing | No page with the variables. | P1 |
| G-18 | The Windows installer program | REQ-INS-05 | missing | Only a wall. | P2 |
| G-19 | The Proxmox/appliance guide with pictures | `docs/36` §5; P3-07 | missing | No steps or pictures. | P2 |
| G-20 | Moving to a new computer | REQ-INS-14; `docs/22` | missing | No flow at all. | P2 |

## H. What the other products have (Jellyfin, Plex, Navidrome, Home Assistant)

Provenance: **(read)** means I read it today on an official page (Jellyfin's container installation and setup-wizard walkthrough, Navidrome's installation page, Home Assistant's installation and onboarding pages, Plex's installation support article). **(memory)** means I did not read it today and it may be out of date.

| # | Item | Source | Status | What exactly is missing | Priority |
|---|---|---|---|---|---|
| H-01 | Platform and install method (read) | Jellyfin container page; Navidrome installation; HA installation; Plex installation | half drawn | The installer draws the places. Missing the NAS/compose page, the Windows details and the Pi details. | P1 |
| H-02 | A first-run wizard with steps and a language (read) | Jellyfin wizard; HA onboarding | half drawn | No language choice, and the setup wizard is half missing (A-01). | P1 |
| H-03 | Restore from a backup during onboarding (read) | HA onboarding | missing | No "I have a backup" or "I am moving from another server" at first run; a restore is terminal-only. | P1 |
| H-04 | A browsable media-folder picker with validation (read) | Jellyfin wizard | half drawn | The music page is one text field; no browse, no disk list, no "add another folder", no content check. | P1 |
| H-05 | A network or remote-access step (read) | Jellyfin wizard networking | half drawn | The away card is there, but no test from outside and no address check. | P1 |
| H-06 | Discovered devices and servers (read) | HA onboarding | missing | Server discovery exists for phones (ADR-R40), but no admin page shows what was found. | P2 |
| H-07 | Users, roles and per-user permissions (memory) | Jellyfin, Plex, HA | half drawn | The People page has roles and lock; no per-person permissions and no per-person devices. | P1 |
| H-08 | Sessions and devices with sign-out (memory) | Plex, HA, Jellyfin | half drawn | The device list is drawn without a route. | P1 |
| H-09 | Logs and a support bundle (memory) | Jellyfin, HA | half drawn | Logs drawn; no audit log, no support bundle, no redaction proof. | P2 |
| H-10 | Updates with a channel and a rollback (memory) | HA, Jellyfin | half drawn | Updates drawn; no channel choice, no rollback action. | P2 |
| H-11 | Backups with restore (read) | HA onboarding; Jellyfin plugin (memory) | half drawn | Restore is a conflict; no restore state. | P1 |
| H-12 | An add-on or integration catalogue (read) | HA onboarding; Jellyfin plugins (memory) | half drawn | Rows and a few detail pages; no catalogue, no Yours. | P1 |
| H-13 | API keys (memory) | Jellyfin | missing | Not a requirement; suggestion. | P3 |
| H-14 | Scheduled tasks (memory) | Jellyfin | missing | Not a requirement; suggestion. | P3 |
| H-15 | Theme and branding (memory) | HA, Jellyfin | half drawn | Name and colour drawn; no theme choice. | P3 |
| H-16 | Languages (read) | Jellyfin wizard; HA onboarding | missing | No language choice in the design; `docs/15` mentions one. | P2 |
| H-17 | System controls: restart, stop, console (memory) | Jellyfin, HA | half drawn | Restart has a route and no page; stop and console are missing. | P2 |

---

## The 15 most serious gaps

1. **The setup wizard after the installer is only partly designed (A-01, B-02).** Part 12 ends at "Ready" with a link to the first-run page, and now draws the owner form and the recovery key. It does not draw the welcome with its progress, the server's name and colour, the music folder, "checking this computer", the sources page, the away-from-home steps, the first invitation, "all set", or the page of the two keys. REQ-HST-02 and the "install by clicking" gate of D-61 still cannot be reviewed whole.
2. **The page of the two keys is absent (F-04, A-09).** The backup key and the recovery key are shown once and kept nowhere. The new proposal has no page that shows them, and the built setup shows only the recovery key. The installer's terminal step prints the backup key, but a Host who installs and stays in the browser can miss it, and then their backups cannot be opened.
3. **The Google sign-in for age-restricted songs exists in the admin only (C-20, C-21, D-01, D-04, D-05).** The owner asked for it; part 13 is a good admin drawing. Missing: the installer's copy, a cookies-file import page, the per-member permission control, the sign-out question, the failure states, and the "who may play" rule that protects a minor.
4. **The pages for people who already have a library are half drawn (C-07, C-08, E-04, E-15).** Plex and Navidrome have a frame each, but their checks, failures, Yours state in the admin, health line, folder check and uninstall promise are missing. These are exactly the people the owner named.
5. **Soulseek set up together with Encore is a frame, not a flow (C-09, C-10, C-19, E-06).** No connection result, no health line, no share-folder picker, no failure, no later change, and the risk text does not say what nonsharers meet.
6. **The add-on model has only one of its three states drawn across the admin (E-01 to E-17).** Yours, health, restart, the risk-text version and most settings are missing; Settings is a list of rows, not the manifest's typed settings.
7. **A person's devices cannot be managed from the admin (A-03, F-09).** The design draws the page and the sign-out question, but no owner route exists and REQ-SRV-15 says a lost phone is cut off from the admin. The design stops at the drawing.
8. **Restore is drawn against the requirement (A-04, B-05, F-17).** REQ-HST-05 and W-09 want Restore as a button after a question; the design draws the question and then recommends the terminal. There is no restoring state and no page to check the saved backup key (G-04).
9. **The four widths and keyboard use are not met (B-14).** The proposal now has phone echoes of the main pages and tablet frames for six screens, but no 360, 600 or 1440 px, no 200 % zoom, no focus states, and the phone layout uses a bottom bar where REQ-HST-14 says a Menu button at the top.
10. **The second door is not designed and the command is wrong (C-02, B-01, G-17).** The door card says `encore install`, which does not exist; there are no terminal frames; and the NAS/compose page with its variables is nowhere.
11. **The "checking this computer" step is entirely absent (A-01, B-03).** Internet speed, YouTube reachable, storage, clock: a whole wizard page of `docs/15`, and the facts Home later shows, has no drawing.
12. **The music-folder page is one text field (C-03, H-04).** No disk list, browse, "no music yet", another disk, almost-full warning, or the existing-server state in the same place.
13. **The card pages lack Skip and the summary, and one rule is broken (C-15, C-16).** "Friends on other servers" is shown greyed while Away from home is off, where REQ-INS-16 says it disappears and is switched off. There is no Skip either, though REQ-INS-01 says every question can be skipped.
14. **Home is missing the failure state and the Host's numbers (A-02, B-12, B-13).** No failure row, no disk budget or biggest-song question, statistics only as a sketch, no "Finish setting up", no pause, no session end.
15. **Updates and Logs are pages the server cannot feed yet (A-08, F-13, F-14, G-01).** Updates cannot check or apply from the page; Logs has no audit log, no "Show older", no redaction design. Both are drawn as if the routes existed.

---

## Things nobody has written a requirement for (suggestions, clearly marked)

These are **not** requirements. Some are named in prose (`docs/15`, `docs/36`, ADR-R40) without a numbered REQ id; most are my suggestions from the other products or from the code. Each is marked with where it came from.

**Installer and first run**

* A language choice on the installer and the admin. (`docs/15` §2 says a language picker; no numbered requirement. Jellyfin and Home Assistant both have it - read.)
* "I have a backup" or "I am moving from another computer" at first run, with a restore. (Home Assistant's onboarding has it - read. Encore's restore is terminal-only today.)
* A summary of what will be installed, with a way back to each choice. (REQ-INS-16 says Continue shows a summary; no drawing or route.)
* "Cancel this installation and remove what I started", after a failed install.
* A page for the phone pairing QR (`encore pair`) separate from the setup link.
* A switch for "show this server on my home network" (mDNS), which ADR-R40 D2 names for the wizard and the admin but no page draws.
* A Docker-compose page for NAS users with every variable, its default, and a copy button. (REQ-INS-03 asks for the installation; the page is a suggestion.)
* A Proxmox/appliance guide with one picture per wall, and a Windows page that names the WSL alternative and Docker Desktop's terms. (REQ-INS-04, 05 ask for the checks; the guide's pictures are prose in `docs/36` §5.)
* A "move to a new computer" flow. (REQ-INS-14 names moving; nothing is drawn.)

**Admin pages**

* A "Finish setting up" checklist on Home. (`docs/36` §2 describes it; `setup_step` is not even in the code.)
* A page that says when this browser session ends and can sign out the other browsers. (`admin/session` and `me/devices` exist.)
* An owner's account page: change my password, my devices, my recovery key.
* An audit-log page: "what changed, who, when". (`audit_log` is written; no read route.)
* A support bundle: one button that copies or downloads the logs, the versions and the request ids.
* A page that follows a long job and can leave it running. (`admin/jobs/{id}` is planned.)
* A search over settings and logs.
* A pause for keeping songs and imports, with Resume, on the admin as well as the app. (REQ-ACC-11 says the web admin shows the pause; no control is written.)
* Owner notices in the admin (the app's bell has no admin equivalent). (REQ-ACC-13.)
* A QR of an invitation on the web page.
* A Restart Encore button. (`admin/restart` exists, no page.)
* A "check my backup key" button. (`encore secure --check` exists.)
* Deleting an old backup.
* A release-channel choice (stable/beta) and a version history.
* The downgrade-guard message when the database is newer than the code. (`docs/36` §8 names the need.)
* A "connect by code" flow for friends on other servers, and a blocked-servers list. (Part 14 draws accept, decline, disconnect and block.)
* A page for the server's address, port and discovery settings. (ADR-R40; `ENCORE_HOME_URL` is written by the installer.)

**Quality and access**

* Right-to-left drawings of the admin and installer. (The design method asks for RTL, `00-screen-inventory.md`; no numbered HST requirement names it.)
* A print drawing of the recovery-key page. (The built page prints; the design has no print state.)
* A light-theme drawing. (`admin.css` supports dark and light; every frame is dark.)
* Focus states for keyboard use on every page. (REQ-NFR-29 asks for keyboard use; the design draws no focus.)

**Server and operations**

* A channel and a signed update (P3-27) with its page.
* A page for the storage budget's warning before it is full. (REQ-HST-13.)
* A page for what the music server's own web page exposes, with its risk text. (`docs/35` §2.)

---

## Conflicts and questions for the advisor

1. **Restore.** REQ-HST-05 and W-09 want a button and a question; `docs/36` §3 keeps it at the terminal because the backup key's secret half must not pass through the server. The proposal draws the question and recommends the terminal. One of the two documents must change.
2. **Away from home.** REQ-ACC-14 wants one "Set up away from home" button that does what `encore funnel on` does, with steps, an estimate and a Stop. `docs/36` §3 and the Away page's own comment forbid a page from installing or signing in. The proposal follows `docs/36` and says the W-09 wish is an open decision.
3. **A-3.** Part 13 says A-3 is "still open in part"; `req-dld.html` says A-3 is closed by D-84 and REQ-INS-21 is the design. The words should agree.
4. **Widths.** REQ-HST-14 names four widths and a top Menu button under 600 px; D-93 adds tablet portrait and landscape for every page. The proposal now has phone echoes and some tablet frames, but not every page at every width, and it draws a bottom bar on a phone.
5. **The command door.** `encore install` is not a command. The real doors are the published install line and `sudo bash install.sh`.
6. **A dependent card.** Friends on other servers is drawn greyed while Away from home is off; REQ-INS-16 says it disappears and is switched off.
7. **The dead link.** The reset page's dead state has different words from the join page's; REQ-HST-09 says a dead link shows W-05's page.
8. **The narrow section against itself.** Part 11 says the rail becomes a top bar with a Menu button; the new phone frames use a bottom navigation bar.
9. **notes.md §8.** Part 15 says the complete list of browser pages is in `notes.md` §8; the list is §9 (§8 is the width rule). The reference is off by one.
10. **The coverage list marks more as drawn than has a frame.** `notes.md` §9 marks "Setup: away from home", "Setup: all set" and "Setup: add-ons" as drawn. I found no setup-wizard frame for the away page or the all-set page (the friends setup frame exists, and the add-on cards exist as installer pages). Either the frames are added or those marks should say missing.

---

## What I could not read

* `docs/45*`, named in the design's notes as the admin design, is not in this checkout or anywhere in the workspace.
* The design was still being written while I audited it. My snapshot is the hash above; anything added after it is not in this report.
* The real pictures of the admin at four widths are being taken by the 10 Dec walk; where a state is claimed by a walk and not by a picture, I did not see the picture.
