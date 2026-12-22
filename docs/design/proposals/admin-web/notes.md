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
