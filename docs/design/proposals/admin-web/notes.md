# The admin site, designed: the Host's pages

> **In short.** The admin site is one person's tool: the Host runs Encore for a household or a few friends and is not a programmer. This proposal keeps the four pages that exist (Home, People, Away from home, Backups), redraws them, and draws the pages the requirements already name but no page shows yet: Library and storage, Imports and downloads, Logs, Settings and Updates. Every claim about today cites the file and line it was read from; every drawing in `index.html` carries one of the marks **BUILT TODAY**, **REDRAWN**, **NOT BUILT / NEW** or **NOT BUILT**.

## 1. Who the Host is

The Host is the person who owns this server: they made the owner account when the server was set up (`server/encore_server/encore_server/web/admin.js:25`), and they are the only role that may open these pages (`docs/21-security-privacy-and-roles.md:13`; every admin route checks it: `server/encore_server/encore_server/routes/admin_health.py:97`).

* **Not a programmer.** The project's own rule is that the Host never needs a terminal: every Host action is a button on a page *and* an `encore` command (D-61; `AGENTS.md:22`; `docs/36-installer-helper-and-admin-site.md:1-3`). They may have installed Encore by clicking (`docs/36-installer-helper-and-admin-site.md:104-113`) or run one line a friend gave them.
* **A person at a PC, sometimes in a narrow window.** The admin is PC-only today (`docs/tasks/P6-later.md:21`, D-18), but it must still work in a narrow window (`docs/requirements/req-hst.html:260-266`, REQ-HST-14), and the owner asked for different window sizes (`docs/requirements/req-hst.html:262`).
* **One owner, maybe two.** Another owner can be invited (`server/encore_server/encore_server/web/people.js:39`), so "you" is not always the only person who sees this.
* **What they know and do not know:** they know Wi-Fi, the family's phones, "backup". They do not know add-ons, manifests, job ids, HTTP codes, ports, or what a `host_setting` is. The pages must never make them learn those.
* **What they are afraid of:** losing the accounts, playlists and likes; a stranger getting in; the server being broken while they are away; a phone that will not connect. Privacy matters too: an owner never sees what anybody listens to (`docs/21-security-privacy-and-roles.md:21-27`).

## 2. The jobs they come to do, most often first

This order is a judgement from the requirements, the owner's reports and the pages that exist; it is not measured usage (there is no statistics page yet: REQ-HST-12 is missing, `docs/requirements/req-hst.html:240-245`).

| # | The job, in the Host's words | Where it lands | How often | Done means |
|---|---|---|---|---|
| 1 | "Is everything all right?" | Home | every visit | one sentence, and either nothing to do or the one thing to do |
| 2 | "Did the songs someone asked for arrive?" | Imports and downloads | while a library is being filled | a number that moves, and a reason for anything stuck |
| 3 | "Is the disk filling up? What is on it?" | Library and storage | monthly, or on a warning | used and free in words, and one thing to free space |
| 4 | "Let someone in; cut a phone off" | People (invitations, devices) | when somebody joins or loses a phone | the person is in the list or the device is signed out |
| 5 | "Is my stuff safe?" | Backups | rarely, but high stakes | the last backup, when, and how big |
| 6 | "Can we listen when we are out?" | Away from home | once, then when the key nears its end | the address works or the page says exactly what is missing |
| 7 | "Make it behave the way I want" | Settings | first days, then rarely | the switch is saved, or the page says why not |
| 8 | "Get the new version" | Updates | on a release note | the new version runs, or it went back by itself |
| 9 | "Something broke: what happened?" | Logs | only when something is wrong | one plain line to read or send |

## 3. The information architecture

```
Overview        Home
Your people     People            (invitations and a person's devices live inside)
Your music      Library and storage
                Imports and downloads
This server     Backups
                Updates
                Away from home
                Settings
Help            Logs
                ── Sign out
```

One page per job. Invitations are not a page of their own: they belong to People, where the person list is (they are made, listed and cancelled by the same routes, `server/encore_server/encore_server/routes/people.py:83-100`). A person's devices open inside their row. Restore lives inside Backups. Versions appear both in Updates (what runs and what can be got) and in Logs (what to send with a bug report).

**Rules every page follows.**

* **One main action in the page's header, one per card in the body.** Home has none (it is read: `docs/requirements/req-hst.html:42`); People has *Invite someone*; Backups has *Back up now*; Library has *Check for new songs*.
* **No dead ends.** If a thing can only be done at the computer, the page says the exact command, offers *Copy*, and says why (two doors, D-61; `docs/36-installer-helper-and-admin-site.md:1-3`).
* **A warning is not a wall.** A page keeps working and keeps its words when one part fails (`server/encore_server/encore_server/web/home.js:83-85` is today's model).
* **Nothing is hidden without its words.** Today's narrow rule hides table columns (`.pt-h`, a row's small text: `server/encore_server/encore_server/web/admin.css:184-193`), which REQ-HST-14 forbids: a row becomes one card with every word on it (`docs/requirements/req-hst.html:260-266`).
* **Counts, never titles or listening.** (`docs/21-security-privacy-and-roles.md:21-29`; `server/encore_server/encore_server/health.py:301-319`.)
* **No network address on Logs** (`docs/requirements/req-hst.html:128`; `docs/21-security-privacy-and-roles.md:29`). The server's own away address is on Away from home because it is the Host's own (`server/encore_server/encore_server/web/away.js:72`).
* **A destructive thing asks first, and the question says what is deleted and what stays.** Cancel is what the keyboard finds first (`server/encore_server/encore_server/web/dom.js:83-105`; the model is `server/encore_server/encore_server/web/people.js:76-106`).
* **Plain words.** No ids, no "job", no "409", no "manifest", no "CSP". A refusal is the server's own sentence (`server/encore_server/encore_server/web/api.js:48-53`).

**At 400 px (a narrow window on the PC).** The rail becomes a top bar: the brand, a *Menu* button, and the current page's name. The menu opens the grouped list as a sheet. Nothing in the page is dropped: tables become cards, buttons keep their words, the primary action stays at the top of the page. This is drawn in `index.html` for Home, People, Backups and Settings.

## 4. Every page: the data it needs, and whether the server has it

The admin API registered today is the list in `server/encore_server/tests/fixtures/route_table.txt:75-85` (eleven routes). `docs/17-api-and-sync-contract.md:72` is the contract: it marks each admin route built or planned. "Provided" below means a route the page can call today.

### 4.1 Home and health

| Data | Where it is today | Provided? |
|---|---|---|
| the summary, the "needs you" items and one row per part | `GET admin/health` (`routes/admin_health.py:95-99`; drawn by `web/home.js:70-82`; shape `docs/17-api-and-sync-contract.md:72`) | **Yes** |
| the facts behind the rows (music server, YouTube, disk, backup, helper, people, today) | `routes/admin_health.py:50-92`; words in `health.py:80-326` | **Yes** |
| last backup and away-key end (facts only the computer knows) | `data/host-status.json`, read in `routes/admin_health.py:86`, used in `health.py:231-271` and `:152-204` | **Yes** |
| restart the music server from the page | the helper action exists (`routes/admin_helper.py:136-140`) but no page calls it; Home tells the Host to run `sudo encore restart` (`health.py:99`) | **Route yes, page no** |
| the statistics card (hours, people, Jams, most played, the 3-people rule) | missing; only "today" counts (`health.py:309-319`) | **No** (REQ-HST-12) |
| a disk budget and a biggest-song limit | only free space and the floor (`health.py:206-229`; `config.py:105`); no route | **No** (REQ-HST-13) |

States drawn: all good, needs you, loading, the page did not load, a fact too early to tell (`health.py:295-299`), a stale computer report (`health.py:87-90`).

### 4.2 People and their devices

| Data | Where it is today | Provided? |
|---|---|---|
| everybody: name, role, locked, last signed in, device count, invited by | `GET people` (`routes/people.py:127-130`; `accounts.py:508-531`); drawn by `web/people.js:168-258` | **Yes** |
| lock or unlock a person | `PATCH people/{id}` (`routes/people.py:133-138`; `web/people.js:108-115`) | **Yes** |
| remove a person, with what is deleted and what stays | `DELETE people/{id}` (`routes/people.py:141-145`; the sheet `web/people.js:76-106`) | **Yes** |
| a password-reset link for somebody | `POST people/{id}/reset` (`routes/people.py:148-151`; `accounts.py:587-602`) | **Route yes, page no** |
| a person's devices: name, kind, app version, last seen | only the signed-in person's own: `GET me/devices` (`routes/session.py:126-148`); no owner route exists (`route_table.txt:75-85`) | **No** |
| sign out one device of somebody else | only your own: `DELETE me/devices/{dv}` (`routes/session.py:151-163`); the rail's Sign out ends this browser (`web/admin.js:62-67`, `web/api.js:63-70`) | **No** |
| how long this browser stays signed in | `GET admin/session` (`routes/admin_site.py:25-52`; limits `auth.py:355-363`) | **Yes, not shown** |

Needed for the drawn page: `GET admin/people/{id}/devices` and `DELETE admin/people/{id}/devices/{dv}` (owner-only, 404 to the public, an audit line), returning the same shape as `me/devices` plus the person. The device table already has all the columns (`routes/session.py:129-147`).

### 4.3 Invitations

| Data | Where it is today | Provided? |
|---|---|---|
| make one: who for, member or owner, the code once, seven days | `POST invites` (`routes/people.py:83-88`; `accounts.py:365-384`); the sheet `web/people.js:33-74` | **Yes** |
| the link to send | built from `GET server`'s addresses (`web/people.js:6-16`; `routes/info.py:57-65`) | **Yes** |
| list them: open, used, expired, revoked, who used it | `GET invites` (`routes/people.py:91-94`; `accounts.py:386-410`) | **Yes**, but the page shows only the open ones (`web/people.js:237`) |
| cancel one | `DELETE invites/{id}` (`routes/people.py:97-100`; `accounts.py:412-419`) | **Yes** |
| a QR code of the link | the join page takes a link (`routes/people.py:232-255`); no QR is made | **No** |

### 4.4 Away from home

| Data | Where it is today | Provided? |
|---|---|---|
| the address, the key's end, what Tailscale says, whether the helper is there | `GET admin/away` (`routes/admin_helper.py:101-119`; drawn by `web/away.js:61-125`) | **Yes**, with a helper |
| switch the address on or off | `POST admin/away/on` / `off` (`routes/admin_helper.py:122-133`) | **Yes** |
| install Tailscale, sign in, paste a key | deliberately not a page action: `routes/admin_helper.py:1-8`; `docs/36-installer-helper-and-admin-site.md:88` | **No, by design** |
| "run the steps again" as W-09 draws it | `docs/design/00-screen-inventory.md:123` | **Needs a decision** (see §6) |
| check the address from outside | no route; the key's end comes from `host-status.json` (`routes/admin_helper.py:116`) | **No** |

### 4.5 Backups and restore

| Data | Where it is today | Provided? |
|---|---|---|
| the list: when, size, pool, locked | `GET admin/backups` (`routes/admin_helper.py:77-91`; drawn by `web/backups.js:59-110`) | **Yes**, with a helper (a calm sentence without one) |
| make one now | `POST admin/backups` (`routes/admin_helper.py:94-98`; `web/backups.js:112-125`) | **Yes** with a helper, 503 without |
| restore | no route: `routes/admin_helper.py:7`; `docs/36-installer-helper-and-admin-site.md:72-73`; none in `route_table.txt:75-85` | **No**: `sudo encore restore FILE` |
| check that the saved backup key is the right one | `encore secure --check` at the computer (`docs/21-security-privacy-and-roles.md:49`) | **No page** |
| delete an old backup | no route | **No** |

### 4.6 Library and storage

| Data | Where it is today | Provided? |
|---|---|---|
| free space and the floor | Home only (`health.py:206-229`; `routes/admin_health.py:78-79`) | **Partly** |
| files the music server did not list (looks empty / partly missing) | Home row (`health.py:107-124`); `op library --check` (`ops/cli.py:115-125`) | **Partly**, no page |
| the music folders, song counts, what Encore kept and its size, "songs nobody saved", a scan with progress | no admin route; planned `GET admin/library` and `POST admin/library/scan` (`docs/17-api-and-sync-contract.md:72`) | **No** |
| the room Encore may use, the free space it leaves, the biggest song | no route; today only `ENCORE_MIN_FREE_GB` (`config.py:105`, `:148`); the biggest song is fixed (`docs/requirements/req-hst.html:255`) | **No** |
| tidy up / remove what nobody saved | no route | **No** |

A scan is a long job: the answer is `{job}` and the page follows it (`docs/36-installer-helper-and-admin-site.md:19`; the job route is planned, `docs/17-api-and-sync-contract.md:72`).

### 4.7 Imports and downloads

| Data | Where it is today | Provided? |
|---|---|---|
| imports of the signed-in person, their entries, stop one | `routes/imports.py:31-56` (person-scoped) | **Only your own, no page** |
| how far keeping a download is, for many lists at once | `POST keep/progress` (`routes/keep.py:63-74`), watched by a device (`routes/keep.py:123-139`) | **Only your own, no page** |
| the server's queue as a whole (what waits, what runs, why one is stuck) | the scheduler has it; no route | **No** |
| stop or retry somebody's import or download as the Host | no admin route (`routes/imports.py:54-56` is the person's own; `routes/keep.py:103-121`) | **No** |

What a Host may see is counts and the server's own failure sentences, never titles tied to a person (`docs/21-security-privacy-and-roles.md:21-29`).

### 4.8 Logs

| Data | Where it is today | Provided? |
|---|---|---|
| the server's recent lines, filtered by part | no admin route; planned `GET admin/logs` (`docs/17-api-and-sync-contract.md:72`); the command is `encore logs` (`server/encore_server/deploy/encore:5`, `:1122`) | **No page** |
| a redaction layer (no address, password, token, signed link, title tied to a person) | not found in the server code (search for `redact`/`redaction`: nothing); required by `docs/36-installer-helper-and-admin-site.md:59` and `docs/21-security-privacy-and-roles.md:29` | **No** |
| copy for support, with the versions | client-side once the lines exist; `GET info` already carries `serverVersion` and the tools (`routes/info.py:38-54`) | **Partly** (versions) |
| what changed (the audit log) | written by operations (`audit.py:20`); no read route | **No** |

### 4.9 Settings

| Data | Where it is today | Provided? |
|---|---|---|
| the add-ons list and changing one | `GET`/`PUT admin/addons` (`routes/admin_addons.py:27-51`; `ops/addon.py:39-80`; the model `addons/model.py:16-40`) | **Route yes, page no** |
| the server's name | `ENCORE_SERVER_NAME` (`config.py:64`, `:125`); no route (planned `admin/settings`, `docs/17-api-and-sync-contract.md:72`) | **No** |
| the server's colour | no server field found; needs a Host setting and a route | **No** |
| the time zone ("today" counts) | `ENCORE_TIME_ZONE` (`config.py:79`, `:133`); no route | **No** |
| the YouTube state and its rest | `GET info` (`routes/info.py:50`), public; no admin-specific route needed to read it | **Yes to read** |
| the risk text and its version before a risky switch | `addons/model.py:34-36`; returned by the add-ons list (`ops/addon.py:22-30`) | **Yes** |
| restart after a change | `POST admin/restart` (`routes/admin_helper.py:136-140`) | **Yes** |

### 4.10 Updates

| Data | Where it is today | Provided? |
|---|---|---|
| what runs | `GET info` `serverVersion` (`routes/info.py:43`) | **Yes to read** |
| whether a newer version exists | `host-status.json` has `update.available` (`docs/36-installer-helper-and-admin-site.md:47`), but no page reads it (`health.py:231-271` reads only the backup and the away key) | **No** |
| update now, with a way back | no route; the helper list leaves it out until the release channel and the rollback exist (`docs/36-installer-helper-and-admin-site.md:73`); the command is `sudo encore update` | **No** |
| update by itself at night | the add-on exists (`addons/__init__.py:30`, `addons/auto_update.py`) and is changed on the computer | **No page** |

## 5. What needs server work, in the order I would build it

1. **People: a person's devices, and signing one out** (`GET`/`DELETE admin/people/{id}/devices/{dv}`). Small, and it is the page's most-used power after invitations.
2. **Library and storage**: `GET admin/library`, `POST admin/library/scan`, `GET`/`PUT admin/storage`, and the job route `GET admin/jobs/{id}`.
3. **Imports and downloads**: an admin-wide read of imports and the keep queue, with stop and retry.
4. **Logs**: `GET admin/logs` together with the redaction layer, never before it.
5. **Settings**: `GET admin/settings`, `PUT admin/settings/{key}` (name, colour, time zone), and the add-ons page on the routes that already exist.
6. **Backups: restore** only after the decision in §6.
7. **Updates**: after P3-27 (a channel) and P3-14 (rollback), with the helper actions they need.

## 6. Open decisions, with my recommendation

1. **Restore as a button (REQ-HST-05; `docs/design/00-screen-inventory.md:123`; `docs/15-setup-and-first-run-on-paper.md:254`) or at the terminal (`docs/36-installer-helper-and-admin-site.md:72-73`).** The backup key's secret half is kept nowhere, and the server parses untrusted data from YouTube and the music server (`docs/36-installer-helper-and-admin-site.md:75-77`). **My recommendation:** keep restore at the computer for now; the page shows the exact command, what it will ask for, and a *Copy* button, with a checklist of the backup key. Only revisit if the key can be typed straight into the helper over the local socket, with a design that says why that is safe.
2. **Away from home: the page running the steps (W-09) or never showing a sign-in link (`docs/36-installer-helper-and-admin-site.md:88`).** **My recommendation:** the page keeps installing and signing in at the computer, with the exact command to copy; it checks the state and switches the Funnel. No sign-in link on a page, ever.
3. **The narrow window: hide columns (`admin.css:184-193`) or keep every word (REQ-HST-14, `docs/requirements/req-hst.html:260-266`).** **My recommendation:** keep every word, as cards. The requirement is explicit.
4. **Invitations that are used, expired or revoked.** The server returns them (`accounts.py:386-410`) and the page hides them (`people.js:237`). **My recommendation:** show a short *Recent invitations* list with their state, because "did my link work?" is a Host question.
5. **Home's statistics card (REQ-HST-12) and the disk budget (REQ-HST-13).** They are requirements, not drawn by this proposal beyond one sketch at the end of Home's section in `index.html`; they deserve their own design pass with the privacy rule (at least three people, a name only with consent).

## 7. What I read

The current pages and their scripts (`server/encore_server/encore_server/web/*.js`, `admin.css`, `tokens.css`), the admin routes (`routes/admin_site.py`, `admin_health.py`, `admin_helper.py`, `admin_addons.py`, `people.py`, `session.py`, `setup.py`, `imports.py`, `keep.py`, `info.py`), the route table (`server/encore_server/tests/fixtures/route_table.txt`), `docs/15`, `docs/17`, `docs/21`, `docs/36`, `docs/design/00-screen-inventory.md`, `docs/requirements/req-hst.html`, `req-srv.html`, `req-ins.html`, `02-nfr.html`, and the W-screen drawings in `docs/design/directions/screens-server-and-browser.html`.

`docs/45*` (named in the brief as the admin design) is not in this worktree nor anywhere in the workspace, so it could not be read; `docs/36` §2 and the W-screen drawings carry the same ground.

## 8. The width rule (owner, 22 Dec 2026)

The owner's rule: the Host's browser pages are designed for **PC and phone and tablet**. The admin is still used on a PC (D-18, `docs/tasks/P6-later.md:21`), but a phone or a tablet must not lose a word.

* **PC, 1280 px (and wider):** the side rail with words; content in one column up to about 1000 px. Above 1440 the health summary may sit beside the page (REQ-HST-14, `docs/requirements/req-hst.html:260-266`).
* **Tablet, 820 px portrait:** a 78 px rail of icons with their names under them (the requirement's 600-839 rule). The page keeps one column and every word.
* **Tablet, 1180 px landscape:** the 236 px rail with words again, and the same page as the PC.
* **Phone, 390 px:** a bar at the bottom with Home, People, Music and More; **More holds every other page**, grouped as the rail is, plus Sign out. Nothing is only in a menu that cannot reach it.
* **Phone rules the drawings follow:** no hidden words or columns (a table becomes cards, one per row, with the column's meaning written on the card); touch targets at least 48 px; dialogs become sheets that fit above the keyboard, with their actions always visible; a long address wraps inside its own box (`word-break: break-all`) or scrolls inside that box only; nothing scrolls sideways.
- **What differs from the PC, per task:** reading Home is the same page; inviting, locking, removing and signing out a device all work on a phone; making a backup works, but **putting one back needs the server computer**, so the phone says so and gives the command to copy rather than a dead button; the away-from-home switch works (it is the server's), but installing Tailscale and signing in are at the computer; copying a log for support is the phone's natural act; updating from a phone works but the page warns that the server goes away for a minute, so it offers to wait and come back.
* **What is drawn:** the phone layout of every main admin screen and of the install, Google sign-in and friends flows, and tablet frames for Home, People, Backups, Settings, the install running page and the friends page. The rest of the states are PC only; the same page markup is what makes a phone frame one line, so the gap is mechanical, not a new design.

## 9. Every browser page, and what this proposal covers

The list is built from `docs/design/00-screen-inventory.md:113-125` (W-01 to W-11), `docs/15-setup-and-first-run-on-paper.md:242-258`, `docs/36-installer-helper-and-admin-site.md:21-60`, every requirement page that names a W-screen or the Host (`req-hst.html`, `req-ins.html`, `req-dld.html`, `req-srv.html`, `02-nfr.html`), the code in `server/encore_server/encore_server/web/`, and the old drawings in `docs/design/directions/screens-server-and-browser.html`.

Words: **drawn** (a frame exists in `index.html`), **missing** (named by a source, not drawn), **out of scope** (not the browser/admin side, or nothing in this baseline builds it). Widths: PC 1280, P phone 390, T tablet 820/1180.

| # | Page or state | Required by | Status | Widths |
|---|---|---|---|---|
| 1 | Install: the door (buttons or command) | REQ-INS-01, 02 | drawn | PC |
| 2 | Install: where it runs (Linux/NAS, VM, Windows, Pi) | REQ-INS-03 to 06 | drawn | PC |
| 3 | Install: your music (none, folder, existing server, Plex) | REQ-INS-07, 08 | drawn | PC, P |
| 4 | Install: an existing music server, checked | REQ-INS-08 | drawn | PC |
| 5 | Install: coming from Plex | REQ-INS-07 | drawn | PC |
| 6 | Install: choice cards, page 1 | REQ-INS-15, 16 | drawn | PC, P |
| 7 | Install: choice cards, page 2 | REQ-INS-16 | drawn | PC |
| 8 | Install: Soulseek set-up (risk, login, sharing, port, FLAC) | REQ-INS-09 to 11, 19 | drawn | PC |
| 9 | Install: the stages, with motion and an honest time | REQ-INS-17, 18 | drawn | PC, T |
| 10 | Install: ready | INS-1 | drawn | PC |
| 11 | Install: stopped, and started again | REQ-INS-01 | drawn | PC |
| 12 | Setup: the owner account | REQ-HST-02 | drawn | PC |
| 13 | Setup: the recovery key | REQ-HST-02, `docs/36` §6 | drawn | PC |
| 14 | Setup: name, colour and time zone | `docs/15` §2 | missing | - |
| 15 | Setup: away from home | `docs/15` §2 | drawn | PC |
| 16 | Setup: add-ons | REQ-INS-16 | drawn | PC |
| 17 | Setup: friends on other servers | D-13, D-69 | drawn | PC |
| 18 | Setup: invite the first person | `docs/15` §2 | missing | - |
| 19 | Setup: all set / finish setting up | `docs/36` §2 | drawn | PC |
| 20 | Home: "Finish setting up" card | `docs/36`:44 | missing | - |
| 21 | Wall: no space | REQ-INS-13 | drawn | PC |
| 22 | Wall: no Docker | REQ-INS-13 | drawn | PC |
| 23 | Wall: the address is taken | REQ-INS-13 | drawn | PC |
| 24 | Wall: the folder cannot be read | REQ-INS-13 | drawn | PC |
| 25 | Wall: run again on an existing install | REQ-INS-01 | drawn | PC |
| 26 | Wall: Windows (virtualisation, WSL 2, Docker Desktop, memory) | REQ-INS-05 | drawn (one of four) | PC |
| 27 | Wall: Raspberry Pi today | REQ-INS-06 | drawn | PC |
| 28 | Wall: the setup link is wrong or used | H36 | drawn | PC |
| 29 | Windows download warning (unsigned program) | REQ-INS-05 | missing | - |
| 30 | VM console: the first-boot link | REQ-INS-04 | missing | - |
| 31 | Update, remove, move (the pages) | REQ-INS-14 | missing (Updates drawn) | PC |
| 32 | Sign in to the admin | W-02 entry | drawn | PC |
| 33 | Sign in: wrong password | `web/admin.js:42-45` | missing | - |
| 34 | Sign in: the session ended | W-02 | missing | - |
| 35 | Not here (public request) | W-02, `docs/21`:39 | drawn | PC |
| 36 | Home: all good | W-02, REQ-HST-03 | drawn | PC, P |
| 37 | Home: needs you (a warning) | W-02 | drawn | PC, P |
| 38 | Home: a failure | W-02 | drawn | PC, P |
| 39 | Home: too early to tell | W-02 | drawn | PC, P |
| 40 | Home: loading | W-02 | drawn | PC, P |
| 41 | Home: it did not load | W-02 | drawn | PC, P |
| 42 | Home: a stale computer report | `health.py`:87-90 | drawn | PC, P |
| 43 | Home: statistics | REQ-HST-12 | drawn (sketch) | PC |
| 44 | Home: disk budget and biggest song | REQ-HST-13 | missing | - |
| 45 | People: loaded | W-03, REQ-HST-04 | drawn | PC, P, T |
| 46 | People: empty | W-03 | drawn | PC |
| 47 | People: invite someone | W-03 | drawn | PC |
| 48 | People: invitation made (the link once) | W-03 | drawn | PC |
| 49 | Invitations: waiting | W-03 | drawn | PC |
| 50 | Invitations: used, expired, cancelled | `accounts.py`:386-410 | drawn | PC |
| 51 | People: remove, with what stays | W-03 | drawn | PC |
| 52 | People: sign out one device (confirm) | REQ-SRV-15 | drawn | PC |
| 53 | People: a person's devices | REQ-SRV-15 | drawn (needs server) | PC |
| 54 | People: lock and unlock | REQ-HST-04 | missing (state shown, menu not) | - |
| 55 | People: send a password link | AC-6, AC-24 | drawn | PC |
| 56 | Away from home: on | W-04 | drawn | PC, P |
| 57 | Away: not set up | W-04 | drawn | PC |
| 58 | Away: the key is ending | W-04 | drawn | PC |
| 59 | Away: the helper is missing | W-04 | drawn | PC |
| 60 | Away: Tailscale signed out | W-04 | drawn | PC |
| 61 | Away: loading | W-04 | drawn | PC |
| 62 | Away: it did not load | W-04 | drawn | PC |
| 63 | Backups: loaded | W-04 | drawn | PC, P, T |
| 64 | Backups: no helper | W-04 | drawn | PC |
| 65 | Backups: no backup yet | W-04 | drawn | PC |
| 66 | Backups: working | W-04 | drawn | PC |
| 67 | Backups: no room | W-04 | drawn | PC |
| 68 | Backups: restore, the question | W-09, REQ-HST-05 | drawn (proposal) | PC |
| 69 | Library and storage: loaded | W-04, W-09 | drawn | PC, P |
| 70 | Library: scanning | W-04 | drawn | PC |
| 71 | Library: a folder cannot be read | W-04 | drawn | PC |
| 72 | Library: tidy up, the question | W-09 | drawn | PC |
| 73 | Imports and downloads: loaded | W-04 | drawn | PC, P |
| 74 | Imports: nothing coming in | W-04 | drawn | PC |
| 75 | Imports: stop, the question | W-04 | drawn | PC |
| 76 | Logs: loaded | W-08 | drawn | PC, P |
| 77 | Logs: empty | W-08 | drawn | PC |
| 78 | Logs: a long log | W-08 | drawn | PC |
| 79 | Logs: it could not be read | W-08 | drawn | PC |
| 80 | Settings: loaded | W-07 | drawn | PC, P, T |
| 81 | Settings: saved | W-07 | drawn | PC |
| 82 | Settings: a switch the server cannot honour | W-07 | drawn | PC |
| 83 | Settings: a risky add-on, read first | `docs/35` rule 1 | drawn | PC |
| 84 | Updates: a newer version | W-04, W-09 | drawn | PC, P |
| 85 | Updates: up to date | W-04 | drawn | PC |
| 86 | Updates: updating | W-04 | drawn | PC |
| 87 | Updates: rolled back | W-04 | drawn | PC |
| 88 | Updates: update now, the question | W-09 | drawn | PC |
| 89 | Friends: the setup step | D-13, D-69 | drawn | PC |
| 90 | Friends: off | D-69 | drawn | PC, P |
| 91 | Friends: connected servers and requests | D-13 | drawn | PC, P, T |
| 92 | Friends: no public address | ADR-R16 | drawn | PC |
| 93 | Friends: the other server does not answer | ADR-R16 | drawn | PC |
| 94 | Friends: a wrong or old code | ADR-R16 | drawn | PC |
| 95 | Friends: blocked or too old a version | ADR-R16 | drawn | PC |
| 96 | Age-restricted: the card, off | REQ-DLD-05 | drawn | PC |
| 97 | Age-restricted: the risk and the two ways in | REQ-INS-20, 21, A-3 | drawn | PC, P |
| 98 | Age-restricted: the sign-in window | REQ-INS-21 | drawn | PC, P |
| 99 | Age-restricted: signed in | REQ-INS-21 | drawn | PC, T |
| 100 | Age-restricted: refused or expired | REQ-INS-21 | drawn | PC |
| 101 | Age-restricted: sign out and delete (confirm) | REQ-INS-21 | missing | - |
| 102 | Age-restricted: who may play, per person | REQ-INS-21 (8) | missing (mentioned) | - |
| 103 | Join page: a live invitation | W-05 | drawn | P |
| 104 | Join page: the one dead page | W-05 | drawn | P |
| 105 | Join page: the app is not installed / opens the app | W-05 | drawn (one page says both) | P |
| 106 | Reset page: a valid link | W-10 | drawn | P |
| 107 | Reset page: a dead link | W-10 | drawn | P |
| 108 | Jam link page: not a whole link | W-11 | drawn | P |
| 109 | Jam link page: a whole link | W-11 | missing | - |
| 110 | The web player | W-06 | out of scope (nothing in this baseline builds it) | - |
| 111 | The app's join and download pages | W-05 | out of scope (the app) | - |

**Counts:** 111 rows: **96 drawn, 13 missing, 2 out of scope**. Of the 96 drawn, 29 are drawn at phone width (390 px) and 6 also at tablet width; 67 are PC only. On top of the hand-placed frames, §16 of `index.html` echoes **every state strip and every dialog** at 390 px from the PC content, so no state is left without a phone layout in the rendering even where this table's Widths column says PC. The table is the honest state after this pass: the PC set covers the flows named, the phone and tablet echoes exist for the main screens and the install/Google/friends flows, and every remaining width is mechanical work on the same markup, not a new design.

## 10. What I could not verify

* Nothing was rendered against a real server: every claim is read from the code and the docs.
* Phone and tablet frames are re-layouts of the PC content by the same CSS, checked as pictures, never walked on a device.
* `docs/45*` is absent (above). The old design files are HTML drawings; they were read, not rebuilt.
* Whether Google lets a remotely shown browser sign in (M-20) and whether the tablet/phone widths are enough for the Host are open questions, not verified here.

**Measured width check (22 Dec 2026).** The document was rendered at 1280, 820 and 390 px and audited for sideways scrolling and hidden overflow. At 1280: document width 1,249 of 1,264 (no sideways scroll). At 820: 789 of 804. At 390: 390 of 390. Outside the drawing wrappers (which are scaled to fit on purpose), no element has content hidden by its own box: 0 at each width. Every mock also fits its own design width (1280, 820 or 390), so no frame clips its content.

* **390** was rendered through a 390 px iframe because Chrome on Windows cannot open a window narrower than 500 px; the inner page is a true 390 px viewport.
* **Not checked:** 360 px (the requirement's phone test), 200 % zoom, real touch, a keyboard walk, and the pictures on a real Android or iPhone browser. The 390 phone frames are a design, not a walk.

