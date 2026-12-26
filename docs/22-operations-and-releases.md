# 22 — Running Encore for years: updates, freshness, backups, moving, capacity

> **In short.** How an installed server stays alive for years: `encore update` (a backup first; a version that does not start is undone by itself), a yt-dlp that updates itself behind a canary, nightly backups and a restore by hand, moving to another computer, health, capacity, scanning. Built: update with backup, the yt-dlp updater, backups and restore, away-from-home. Not built: the Update button, the admin Health page, and the operating-system updates and log cap promised in sections 5 and 8 (B-72).

Why: a Host installs Encore once and expects it to keep working for years without knowing anything about servers. None of this was
designed: the old stack updated by hand-run scripts, yt-dlp freshness depended on container restarts, and backups were an option.

## 1. Updating the server

* **`encore update`** (and the same action as an Update button with its way back in the admin: designed, not built; D-61, `15` §4):
  1. back up the databases (§3) and check the file it made → 2. pull the new image, and see whether it is new → 3. keep the program that was really running → 4. start it; the server runs its migrations (`18` §1) → 5. wait until it answers (up to 3 minutes) → 6. on failure, say so:
  the old deployment file and the running program are kept under their own names, and the backup of step 1 is named in `update-record.txt`. **Planned, not built:** pinned image versions
  and an automatic roll back to the previous images and the pre-update backup.
  * A backup that fails, or that cannot be trusted as a file (it does not open, misses a database, is empty or cut short, or holds a database older than the live one), stops the update before anything is changed, with one sentence saying what is wrong and what to do. `encore update --skip-backup` goes on without one, and then no way back with the data is offered.
  * The kept program is the image the running server container was started from (the last program that answered), never the tag in `.env` alone, and the backup is the exact archive this run made. Each update keeps them under its own names (`before-update-<time>-<id>`, `compose.yaml.before-update-<time>-<id>`) and writes the record complete into place before anything starts; a record that cannot be written stops the update.
  * An earlier way back is kept only while the update that made it has not finished: a `finished=yes` line is written last, and a successful update always leaves the record finished (also one with nothing new or with `--skip-backup`). A record from an older `encore` command has no line, and is kept unless the server answers stably from another program than the one it names.
  * A pull that brings the image already running is nothing new: the way back is not replaced, and a failure then says that nothing was changed instead of offering it - unless an earlier update left an unfinished way back, which is still offered (also with `--skip-backup`). The upkeep of backups never removes the archive the record names. A restore forgets the record (so it is not offered again) but never moves `ENCORE_IMAGE`/`ENCORE_TAG` and never removes the tag they name: after a way back, `.env` still names the kept program, and the next update says what to set when it sees such a tag.

**Updating from a server whose `encore` command is older than this fix (once).** Its first update would run the OLD command, which goes on when a backup fails and keeps the program the tag names (which may already be the new one). Run the new command out of the new image instead (`/opt/encore` is the install folder unless yours is elsewhere; the block is a subshell, so its `set -e` does not stay in your shell):

```bash
(
set -e
tmp="$(mktemp)"
trap 'rm -f "$tmp"' EXIT
sudo docker compose --project-directory /opt/encore pull encore-server
image="$(sudo docker compose --project-directory /opt/encore config --images encore-server)"
sudo docker run --rm --entrypoint cat "$image" /app/deploy/encore >"$tmp"
[ -s "$tmp" ]
bash -n "$tmp"
sudo bash "$tmp" update
)
```

* Releases: a **monthly** feature release, **hotfix** releases any time, never a breaking API change without the two-release overlap
  (`17` §1). Release notes in plain words.
* Optional "update automatically at night" (off by default; the Host chooses in the admin).

## 2. Keeping YouTube working (yt-dlp freshness) — the one part that cannot wait for a monthly release

YouTube changes often; a stale yt-dlp breaks "play anything" for every Host the same day.
* The image ships the newest yt-dlp at its build time (not pinned; rebuilt from scratch every week by CI, and each build's run page says which version it carries).
  The server also keeps a **runtime copy** in `/data/tools/yt-dlp/` that it updates itself (**built, P3-08b; decision and reasons: `11` ADR-R39**): a daily check of
  PyPI at a random time; only releases **older than 24 hours** (protects against a broken or malicious release); the wheel's sha256 must match PyPI's; stored beside the
  current one; a **canary** must pass before anything changes. The canary runs in a child process with the new wheel first on its path, through the server's own
  `YoutubeSource` (same format selector, same fast client), on one fixed, long-lived video that is not music (Blender Foundation's open film "Big Buck Bunny"; the first choice, YouTube's first upload, is not playable on the song path), and reads 64 KB of audio. It is a look-up like any other: it takes the pacer's
  turn, does not run while the server rests, is counted, and a refusal during it starts the rest; at most four runs a day. On a pass a pointer file is written and the
  server **restarts itself, but only once nothing has gone through it for a minute and never by force**; Docker starts it again on the new copy (`/info` says which
  version runs and which waits). On a fail the server stays on its copy; if the running copy fails the same canary, YouTube is the problem, the release stays eligible
  and the state is `degraded`. Every use of yt-dlp follows the pointer (the playlist reader runs `python -m yt_dlp`, not a `yt-dlp` command). `ENCORE_AUTO_TOOLS=0` switches it off.
  Run for real on the dev VM, including the failure drills: `evidence/README.md#c04`.
* If every copy fails the canary, the admin Home says "Songs from YouTube are not working right now; Encore will try again every
  hour", and the app says the same when a catalogue song fails.
* The same rule is meant for `ytmusicapi` and the PO-token provider (if enabled) (not built: the first slice is yt-dlp only).
* **The JavaScript engine** (Deno) and yt-dlp's solver scripts (`yt-dlp-ejs`) come with the image, in the versions its yt-dlp asks for
  (`yt-dlp[default,deno]`), and move with the weekly rebuild. After a self-update whose scripts differ, yt-dlp fetches the fitting ones from its
  GitHub releases and checks them against the hashes it carries. The canary's video needs no engine, so it does not notice a broken one.

## 3. Backups and restore

| What | When | Where | Size |
|------|------|-------|------|
| `encore.db` and Navidrome's database, each copied with SQLite's online backup (a throwaway container of the Encore image, one run per database, each checked with SQLite's integrity check), plus a copy of `.env` and `manifest.txt`, in one `encore-backup-<time>.tar.gz.age` (**locked** to the install's backup key; a plain `.tar.gz` only when the install has no backup key yet, and it says so). The server's own identity key (`11` ADR-R40) lives inside `encore.db`, so it is in the archive | nightly at about 03:30 (up to ten minutes later by chance; a systemd timer the installer switches on; `encore autobackup on\|off\|status`), the newest 7 are kept | `/opt/encore/backups` on the same disk (default, mode 700, files 600) or the folder `ENCORE_BACKUP_DIR` in `.env` names (another disk, a share) | MBs |
| Music files | never automatically (Host's choice, ADR-077) | — | GBs |
* `encore backup` makes one now; `encore restore <file>` (asks for the backup key of a locked one, or `--key-file F`) checks it, asks, stops the servers, **sets the current files aside** in `before-restore-<time>/` (never deletes them),
  puts the two databases back, starts again and waits until the server answers. The decision and its reasons: `11` ADR-R37; run on real machines, including a move to another
  computer: `evidence/README.md#c02`. A backup is also taken before every `encore update`.
* **Planned, not built:** CI that restores a real backup every night on a fresh server and compares counts (today restore was proved by hand, `evidence/README.md#c02`).
* Backups contain secrets (`.env` holds the music server's administrator login and its password key; `encore.db` the server's private identity key): they are **locked** (`21` §4) and stored with owner-only permissions; the secret half of the backup key is the Host's, kept on no computer of the install. A restore puts the backup's password key back in `.env` (the accounts in the copy are locked with it); one made before keys existed carries none and the install keeps its own (the music server locks the accounts again with it). **Going back after an update needs TWO things together:** the program that was running and the databases of the backup made first. `encore update` keeps the image the running server container was started from under a tag of its own (`before-update-<time>-<id>`) BEFORE it starts the new one, with its own copy of the deployment file (the pull moves the tag `main`, so the old deployment file alone starts the NEW program again, which migrates the restored data forward once more), writes `update-record.txt` (when, which version, which image and file, which backup; `finished=yes` last), and keeps an earlier way back only while the update that made it has not finished. A backup that failed or cannot be trusted stops the update before it starts (section 1; `--skip-backup` goes on without one, and then no way back with the data is offered). The upkeep of backups never removes the archive the record names, and a successful restore forgets the record (it is not offered again) but never moves `ENCORE_IMAGE`/`ENCORE_TAG` or removes the tag they name. When the new version does not start, do what its way-back sentence says: it names the image and tag to set in `.env`, the deployment file to copy back and the backup to restore. The accounts of an install that had no password key were locked with the new key at the update, which is one more reason the databases must come back with the program. An older program on the data of a newer one is refused (`18`). **The automatic version (P3-14, built in the `encore` command):** just before the new version starts, with the two servers stopped, their databases, `.env` and the deployment file are copied into `.update-undo/` (the backup cannot serve: a locked one needs a key that is not on the computer). If the new version does not start, does not keep answering, or the music server refuses the new password key, the old program, data and settings are put back, what the new version left is set aside in `failed-update-<time>/` with its log, and the admin Home says so until an update works. It does not do this after `--skip-backup`, or while an earlier update is unfinished; a power cut during an update is not recovered by itself (the way back by hand stays). An update is protected from the second one after this: the first is still run by the old command. **Planned, not built:** the admin warning when the backup folder is on
  a share others can read.

## 4. Moving to a new computer

Today: `encore backup` → copy the file **and the music folder** (the music is not in the backup, nor the songs Encore kept in `Encore/` inside it) → on the new computer install
Encore, then `encore restore <file>` (same Encore version or newer; the install-time password is replaced by the original one; a device sign-in made on the old computer is still accepted). The public address
(Tailscale) is set up again on the new computer with `encore funnel on`. **Planned, not built:** `encore backup --full` (databases + settings, optionally a list of the music
folders) and the installer's `--restore <file>` option in one step; a guide page with screenshots (P5).

## 5. Health and problems

* The admin Home shows each part (music server, YouTube, away-from-home address, disk, backups, updates) as OK / needs you / broken, in
  words, with the action.
* Owners also get an in-app notice on their phone for "needs you" items (disk 90 % full, backups failing, the Tailscale sign-in on the server's computer running out,
  YouTube not working for 24 h).
* Logs: no personal data (`21` §2); `encore logs` shows the last hour in plain text. Docker's own logs of both services are capped and rotated (3 files of 10 MB each, `deploy/compose.yaml`).

## 6. Capacity: what a Host's machine can carry (to measure in X-8 and P3-07, then print on the website)

| Machine | Expected (to verify) |
|---------|----------------------|
| Raspberry Pi 4 (4 GB) / 2-vCPU VM | 5 people streaming at once, 1 import being matched, background YouTube look-ups 2 to 6 s apart at the default (the Host's average is 3 to 8 s, 4 by default, D-67; an hourly cap is not built, see `04` §5), search ≤ 1 s |
| Mini-PC / old laptop (4 cores) | 20+ streaming, 3 imports, everything else comfortable |
| Away from home | limited by the Host's **upload**: about 1 listener per 150 kbit/s (Opus 128 + overhead); the wizard prints the number (`15` page 4) |
The keeper, the loudness measurer (P1-13) and recommendations run as **background** work that yields to people playing (`04` §10).

**Measured, 5 Nov 2026, for the owner's target of 1 to 20 people on one server (or more):** `docs/tasks/AUDIT-BUILT-2026-11-05.md` (B-10, B-18, B-19) has the numbers. With 20 simulated phones the server answers about 320 calls a second (one Python process is the limit), but **today's code lets some calls wait 2.5 s at the 95th percentile and up to 12 s**, because every signed-in call takes the database's write lock and SQLite does not queue waiting callers fairly; a drafted fix (held, not applied) brings that to 135 ms and 175 ms. The measuring tool is `server/encore_server/tests/bench/bench_users.py` on the branch `held/server-db-lock`. **Not measured:** audio streaming, YouTube look-ups, a large import running at the same time (X-8).

## 7. Scanning without storms

Navidrome rescans when files change. The keeper writes many files during an import, so: write each file to a temporary name and rename
it into place; batch kept files and ask Navidrome for **one** scan per batch (or rely on its file watcher: **verified on 0.64.2**, the log shows "Watcher: Scan completed" with a selective rescan of the changed
folder in 0.2–0.4 s); never trigger a full scan for one song.

**The Encore server follows the music server's scan (P3-35, audit B-60).** The music server finds new files; the Encore server must then make a song ref and a file row for each (`scanner.link_library`) before a phone can like, queue or download them. That link used to run only on an hourly timer, so music reached the app anywhere from 0 to 60 minutes after the music server had it (47 in the audit: where the tick fell, scan ended 03:01, link 03:48). Now (`link_plan.py`, `scanner.LibraryLinker`): the link looks at the music server's scan status every 30 s (one small request; every 5 s while a scan runs) and runs once when a scan has **finished** and its `count` or `lastScan` is not the one the last complete pass began with (the music server does not move `lastScan` for a scheduled scan that changed nothing, checked 21 Oct 2026, `26` H38). **The hourly tick stays** (`ENCORE_SCAN_EVERY_MIN`, 0 switches the link off): it is the safety net for what a status cannot say, and it alone runs the errands (the finders, the purges, the janitor), because the finders ask the catalogue from the Host's address and themselves start scans: a pass after every scan would make a loop. **Rules that bound the cost and the risk:** a pass after a scan **only adds** (new refs, new file rows, refreshed columns) and never removes a file row: a disk that is not mounted for a minute makes the music server finish a scan with no songs, and a pass that pruned on that answer would empty every file link within a minute (B-40, P3-33 still open); removals keep the hourly tick, which P3-33 will guard. No pass starts while the music server reports a scan (its answer is partial; the tick waits for the scan to end and runs anyway after 3 hours; the errands that run just before the tick may start a scan of their own, as they always did). A pass is no sooner than 60 s after the last pass ended **and** no sooner than 9 times as long as the last pass took, so passes take a tenth of the time at the most (a person copying an album makes a scan end every few seconds: one pass follows the last); the wait before a pass is therefore about 30 s of looking plus the floor, **within about two minutes** of the scan's end for a library of a few thousand songs.

**What a pass costs** (measured 15 Nov 2026 on a Windows PC, in-process, a fake music server answering at once, nothing changed since the last pass; this is the Encore server's side only): 7,200 songs 0.7 s, 50,000 songs 11 s and 200,000 songs 147 s before migration 0017, which gave `song_file` an index on the music server's id (each page of 500 ids used to read the whole table, so the cost grew with the square of the library). **With the index: 7,200 songs 0.2 s, 50,000 songs 2.1 s, 200,000 songs 7.8 s** (0.04 ms a song, the same at every size), and a first pass that makes 200,000 new refs 73 s (188 s before). The music server's side (a page of 500 songs is one `search3` call with an offset: 400 calls for 200,000 songs) is **not measured**; the floor above is what keeps it affordable whatever it costs. A first scan of a big library is waited for, not linked in pieces (200,000 files at the audit's 26 files a second is about two hours): the link follows when the scan ends.

**The phone learns of new files at once (P3-35).** When a library pass inserts file rows, or the keeper (or a higher-quality copy) attaches a file, the server sends `files.changed` to every connected device, at most once every 15 s. The app, while it is open, pulls `library/files` and upserts artists and albums without waiting for `libraryPassGap`. That refresh only adds: it does not retire albums or artists, so a music disk that is briefly missing cannot empty a small library. Removals stay with the ordinary library pass. The cheap probe still does not pull the files feed. A phone in the background is not woken: it hears on the next open, or on the usual full sync.

**When the music server has not scanned for five minutes**, the Encore server asks it for a **quick** scan (`startScan` with `fullScan=false`), never a full one, never while a scan is running, and never more often than every five minutes. A local folder's watcher already scans within seconds, so `lastScan` stays fresh and this ask does not run. A network share that delivers no file events is found within minutes instead of at the music server's hourly schedule. A Host-only "scan now" button and `encore scan` (slice 3) still need a drawing and are not built.

## 8. The host machine itself

**Not built (register B-72): the installer does neither today.** Target: the installer offers (default yes) automatic security updates of the operating system (`unattended-upgrades` on Debian/Ubuntu) and
sets the clock to sync (NTP). Encore starts on boot (container restart policies). Power cuts: SQLite in WAL mode, files written by
rename, so nothing half-written is ever served.
