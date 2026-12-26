# Install Encore on a fresh computer (the install test)

> **This is the command door (D-61).** A button installer is the other door (P3-23, designed in P3-21); until it exists this is the only way in, and gate 2 (P3-18) waits for the button door. It also needs a GitHub login while the image is private (audit B-1; P3-26 decides what a person without one does).

This is the guide for the first real install, done the way a user would do it. It is an **install test**, not the daily-driver release:
the rest of the setup wizard after your account, going back after an update in one step, and ARM computers are not built yet (list at
the bottom). The admin pages, backups and restore are built and are part of it. Things that go wrong are what this test is for: write
down what you see, even small things.

## What you need

* A **fresh computer or VM with Ubuntu Server or Debian**, 64-bit Intel/AMD, **2 GB memory or more**, **6 GB free where Encore is installed and 10 GB free on the
  disk that holds your music**, on the internet. Nothing else has to be installed; the installer asks before it installs anything. On a computer below a limit the installer stops at the very start, before it
  installs anything, and says in one sentence what is short, for example "This computer has 1024 MB of memory; Encore needs at least 2 GB." or "There is 4 GB of free space on the disk that holds your music
  (/srv/music); Encore needs at least 10 GB there, because it stops keeping songs when less is free." (`deploy/install.sh`; the same goes for a system that is not Ubuntu or Debian or a computer that is not 64-bit Intel/AMD).
* Your **GitHub login** (the Encore download is private for now, so the installer signs in as you).
* About **10 to 15 minutes**, nearly all of it downloads (about 330 MB, plus Docker if it has to be installed): on a quick line it is 5 to 6 minutes, on a slow
  one longer. The measured times are in the table at the end.

## The steps

**1. Sign in to GitHub on that computer.** In its terminal:

```
sudo apt-get update && sudo apt-get install -y gh
gh auth login --scopes read:packages
```

Choose *GitHub.com*, *HTTPS*, *Login with a web browser*. It shows a one-time code and a link: open the link on any device, type the code,
approve. (`read:packages` is the permission to download Encore's image.)

Already signed in with a token that may read packages (a script or a CI runner, where `GH_TOKEN` is set)? Skip `gh auth login`: the
commands below use that sign-in (`install.sh` reads `GH_TOKEN` or `GHCR_TOKEN` when it is in its environment). A GitHub Actions token
is not enough on its own: it can download the image, but it cannot say whose token it is, so a workflow signs Docker in to `ghcr.io` itself.

**2. Download the installer and run it.**

```
gh api -H "Accept: application/vnd.github.raw" "repos/AppaYiipYiip/encore-public-staging/contents/server/encore_server/deploy/install.sh?ref=main" > install.sh
sudo bash install.sh
```

(The repository is `encore-public-staging` for now; GitHub forwards the address after a rename.)

(It uses the GitHub login from step 1: the person who typed `sudo`. **The installer keeps that sign-in for the image** (root's Docker login for `ghcr.io`), because `encore update` needs it while the image is private. To remove it: `sudo docker logout ghcr.io` and `gh auth logout`; after that `encore update` cannot download until you sign in again.)

It asks, in this order:

| Question | What to answer |
|----------|----------------|
| What should this server be called? | Anything; people you invite see it. |
| Where is your music? | A folder with your music (Encore never changes your files; songs you keep from the web are saved in a folder called `Encore/` inside it), or press Enter for `/srv/music` and add music later. |
| Install Docker? (only if it is missing; **asked last**, after the music folder) | Yes. Docker is what runs Encore. It takes a minute or two, so stay until it is done. |

Then it downloads Encore, starts it and ends by showing a **link and a setup code** (the next step), the commands for looking after the server, and what `encore funnel on` is for (optional; it needs a free Tailscale account). It prints no QR code: the one it used to print opened the music server's own page in a phone's browser and the app cannot scan it; a code that carries an Encore setup link comes with the pairing link (AUDIT F16).

**Save the backup key it shows on the way.** Before the first backup, the installer prints **Your backup key** and a line that starts with `AGE-SECRET-KEY-1`. That key locks every backup: it is shown only this once, and Encore does not keep it, so put it in a password manager or write it on paper and keep it safe now. Without it a backup cannot be opened - by you or by anybody - and it cannot be made again. `encore restore FILE` asks for it, and `sudo encore secure --check` asks you to paste it and tells you whether the one you saved is the right one.

**3. Make your account, in a browser.** Open the link the installer printed (like `http://192.168.1.23:4533/setup?code=7KQ-4MZ`) in a browser on the same network: a computer, or the phone itself. If the link does not open, go to the same address without `?code=...` and type the setup code. Choose your name, a username and a password (8 or more characters); *Create my account* shows your **recovery key** once (five groups of letters and digits): write it down or print the page, it is how you get back in if you forget your password (`sudo encore reset-password YOURUSERNAME` on that computer asks for it; `sudo encore recovery-key` makes a new one). Then you land in the admin pages signed in. The code is only for this step and stops working once your account exists; `sudo encore status` shows the link again while it is still to do. (For an install nobody sits at, `--owner NAME` makes the account in the installer instead.)

**4. Sign in on the Encore app.** On a phone on the same Wi-Fi: Encore app, *Connect*, the address the installer printed (like `192.168.1.23:4533`),
the username and password you just made. Your library arrives in a few seconds.

**How Encore sees visitors.** The installer checks the address it shares on your network. Once two signed-in devices have connected, open the admin Home page (or run `encore status`) to see whether they reached Encore through this computer's own address. That is a warning, not a broken install: the music server's own web page and sign-in remain shut. Docker Desktop on Windows or macOS, rootless Docker and Podman can hide individual visitors behind the computer's own network address, so Encore cannot separate a password guesser from your family by address there. It does not keep anyone's address. If that warning matters for a router port-forward or another reverse proxy, run native Docker on Linux, or use `encore funnel on`: the Tailscale/Funnel path forwards the visitor address and Encore treats its away address as public.

**5. Try the things that matter.**

* Search for a song you do not have and play it (it streams from the web in a few seconds; playing does not save it).
* Like a song, make a playlist; then open the app on a second phone with the same login: they show up there within a couple of seconds.
* *Your server > Invite someone* makes a link. (On the home network only until step 6 is done; the dialog says so.)
* Import a playlist from Spotify or YouTube Music: **a short one, 10 songs or fewer**, please. Many look-ups in a row get your home internet
  address refused by YouTube for a day.

**6. Use it away from home (optional, needs your Tailscale login).**

```
encore funnel on
```

It installs Tailscale if the computer has none, shows a link to sign in, and then gives you an `https://…ts.net` address that works from
anywhere. On an Encore server the signed-in phone learns that address from the server by itself when the app next starts, and invitation links
use it (close and open Encore again; if you run a plain music server, add the address under *Your server > Add an address*). Your Tailscale account must have
HTTPS and Funnel switched on (https://login.tailscale.com/admin/dns): if not, the command says so. **This step ran for real once, on 2026-11-03** (`docs/evidence/c05`): the command installed Tailscale, printed a sign-in link, and the public address answered; a phone on mobile data has not been tried. Tell me exactly what it printed.

## Looking after it

```
encore status                  is it running, at which address
encore logs                    what the server says (Ctrl-C to stop)
encore update                  the newest version (a backup is made first)
encore backup                  a copy of your accounts, playlists and likes, now (also made every night)
encore restore FILE            put such a copy back (it asks for the backup key you saved; what is there now is set aside, not deleted); you type  restore  to confirm, or add --yes in a script, and --key-file FILE when no terminal can ask for the key
encore music-backup to FOLDER  pick where a copy of your music goes (a second disk)
encore music-backup            copy new and changed music there (nothing is ever deleted)
encore move pack [FOLDER]      moving: your music and a locked backup, into that folder
encore move restore FOLDER     on the new computer, after installing Encore there
encore uninstall               remove Encore; your music and Encore's data stay
encore uninstall --everything  remove Encore's data too (never your music); --yes in a script
```

Music you add to your folder later is picked up by itself: the music server scans every hour and Encore links what it finds right after.
`sudo encore restart` makes both look at once.

Backups are in `/opt/encore/backups` (the newest 7, readable by the administrator only; each holds a login that Encore needs, so keep copies
private). They are locked with the backup key you saved: the file alone is not enough, `encore restore` needs that key to open one. Your **music** is not in them: it is your own folder, which Encore reads and never changes (the songs it keeps from the web are added in the `Encore/` folder inside it). A backup is also what moves Encore to another
computer: copy the backup file **and your music folder** (with the `Encore/` folder inside it, where songs Encore kept are), install Encore there
pointing at that folder, then `encore restore FILE` (with the backup key). `encore uninstall --everything` also deletes the backups, so copy them away first if you want to keep them.

Running the installer again is safe: what is there is kept and brought up to date.

**Songs from YouTube keep working by themselves.** The part of Encore that fetches songs from YouTube (yt-dlp) breaks now and then when YouTube changes.
Once a day the server looks for a newer version, tries it on one open film (it asks YouTube for the film's sound and reads 64 KB of it; that counts as one of the
server's look-ups) and, only if that works, switches to it. The switch is a restart of about 2 seconds, and it happens only after **a full minute in which nothing is
playing, downloading or being worked on**; phones reconnect by themselves. It never happens while somebody is listening, and at most once per new version.
`encore logs` says what it did (`encore logs | grep yt-dlp`). To turn it off (you want to choose versions yourself, or the server has no internet except
for songs), add the line `ENCORE_AUTO_TOOLS=0` to `/opt/encore/.env` and run `encore update`; Encore then uses the yt-dlp that came with the image.

## If something goes wrong

If the window is closed or the connection drops, the install carries on by itself; if the power goes or you press Ctrl-C, run the same two lines again:
the installer notices that your account was not made yet and shows the link and the setup code again (or, with `--owner`, asks only for your username and password). Every message says what to do. The full record of an install is `/var/log/encore-install.log` (only the administrator can read it, so  `sudo cat /var/log/encore-install.log`; it never contains a password). Send me that
file and what you saw. To start over completely: `encore uninstall --everything`, then step 2 again.

## What is not in this test

* The rest of the browser setup wizard after your account: the installer asks the server's name, the music folder and Docker in the terminal, and the pages for the music folder, the line test, the add-ons, away from home and the first invitation (`docs/36` section 2) are not built yet.
* Going back after an update in one step: `encore update` keeps the program that was running and a backup, and says what to do if the new one does not start (`docs/22` section 3), but nothing puts it back for you.
* ARM computers (Raspberry Pi): the image is for 64-bit Intel/AMD only.
* `encore.local`: use the numbers address the installer prints.
* What is still open in phases P3 to P5 of `docs/tasks`.

The decisions behind what is here are `docs/11-decision-log.md`, ADR-R19 to R32.

## Measured on a clean VM (Ubuntu 26.04, 2 vCPU, 3 GB)

See the table filled in by the proof runs: `docs/evidence/README.md#c01`.
