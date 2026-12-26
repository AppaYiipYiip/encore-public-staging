# Encore

**A self-hosted music server and Android app for your own music files, songs you haven't saved yet, and listening with family and friends — no subscription.**

> **Early development (`0.1.0`):** Encore is young and not publicly released yet. Core server and app features are implemented and covered by automated tests, while there is no public app or server-image download yet and recent changes are still awaiting end-to-end phone walks (see [`CHANGELOG.md`](CHANGELOG.md)).

[What it does today](#what-it-does-today) · [Pictures](#pictures) · [How to install](#how-to-install) · [What is not finished](#what-is-not-finished) · [How to help](#how-to-help)

---

## What it does today

* **Your files and missing songs in one library:** Runs a Python/FastAPI server ([`server/encore_server`](server/encore_server)) in front of [Navidrome](https://www.navidrome.org) so you can play your own music, stream songs you don't own yet via YouTube (`yt-dlp` with bundled Deno challenge support), and keep liked or saved tracks under `Encore/` without touching your existing folders.
* **Offline downloads and live sync:** Downloads songs, albums, and playlists to the Android app ([`app/`](app)) with stop, resume, retry, and cover art, and syncs likes, playlists, and play history across your devices over a live WebSocket (`/encore/live`).
* **Playlist imports and multi-script search:** Imports playlists from YouTube Music or Spotify links (and data-export files), matches accents and non-Latin scripts (including Arabic, Cyrillic, Korean, and Japanese), fetches server-side lyrics via LRCLIB, and resolves artist photos on the server.
* **Browser setup and feature cards:** Sets up the owner account in a browser with a one-time setup code, lets you toggle capabilities on cards (`Songs from YouTube`, `Pictures and search`, `Lyrics from the internet`, `Real albums`, `Suggestions`, and optional `Soulseek` lossless copies via `slskd`), manage people and invite links, run `age`-encrypted backups with a recovery key, and enable away-from-home access via Tailscale Funnel (`encore funnel on`).
* **Multi-device handoff, Jam, and stats:** Supports paused-position handoff, single-device playback takeover, server-backed **Jam** listening sessions, and **Year in Music** listening stats (server and core app code are built and awaiting end-to-end phone walks).

## Pictures

*Server admin and feature setup cards in the browser (sample setup data):*

| Features | Using it & away from home |
|---|---|
| ![Encore server feature cards showing toggles for Songs from YouTube, Pictures and search, Lyrics from the internet, and Real albums](docs/images/server-features.png) | ![Encore server settings cards showing Away from home, Backups, Suggestions, and music server web page toggle](docs/images/server-using-it.png) |

*Year in Music cards on Android (sample data — preview of full-screen cards currently in review; `main` currently renders a summary list):*

| Listening overview | Year summary |
|---|---|
| <img src="docs/images/year-overview.png" alt="Year in Music overview card showing 421 minutes listened with sample data" width="280"> | <img src="docs/images/year-summary.png" alt="Year in Music summary card showing sample top song and artists" width="280"> |

## How to install

### Server (Linux)

You need a fresh **Ubuntu Server or Debian** machine or VM with a **64-bit Intel/AMD (`x86_64`)** processor, **2 GB+ RAM**, **6 GB free** for Encore, **10 GB+ free** on your music disk, and an internet connection. The installer prompts before installing Docker.

> **Pre-release image note:** The container image (`ghcr.io/appayiipyiip/encore-server`) is currently private until the public release (`P5-06`).

* **With package access:** Sign in with `gh auth login --scopes read:packages` and run [`server/encore_server/deploy/install.sh`](server/encore_server/deploy/install.sh) by following [`docs/guides/install-test.md`](docs/guides/install-test.md).
* **From source:** Build the server image from [`server/encore_server/Dockerfile`](server/encore_server/Dockerfile) using [`docs/guides/getting-started-for-developers.md`](docs/guides/getting-started-for-developers.md) (see the `install-e2e` job in [`.github/workflows/server.yml`](.github/workflows/server.yml)).

### Android app

There is **no public APK or app store listing yet**. Build a debug APK from [`app/`](app) with Flutter **3.47.7** (see [`docs/guides/getting-started-for-developers.md`](docs/guides/getting-started-for-developers.md)), or install a test APK and invite link shared by someone hosting your server ([`docs/guides/friend.md`](docs/guides/friend.md)).

## What is not finished

Encore is in early (`0.1.0`) development:

* **Phone walks & mobile-data proof:** Recent changes in [`CHANGELOG.md`](CHANGELOG.md) are **built, not walked** end-to-end on real phones, and away-from-home Tailscale Funnel streaming has not yet been walked over mobile data.
* **Public release & updates:** No signed public APK releases, in-app self-updater, or public GHCR server image yet.
* **Features & platforms in progress:**
  * Phone UI for server-side recommendations (`Made for you` / `Suggestions` exists on the server; app screens come later).
  * Browser/web player, full-screen Year in Music cards, iOS, TV, tablet layouts, and ARM64 servers (such as Raspberry Pi).
  * Crossfade, home-screen widget, Android Auto verification, cross-server friends/Jams, and one-step update rollback.
  * Finishing the thin-client migration so search/cover lookups no longer call Deezer from the phone ([`PRIVACY.md`](PRIVACY.md)).

## How to help

* **Report a bug or suggest an idea:** Open a [Bug report](.github/ISSUE_TEMPLATE/bug.yml) or [Feature request](.github/ISSUE_TEMPLATE/feature.yml) issue — maintainers copy reports onto the project roadmap board ([`docs/roadmap/`](docs/roadmap)).
* **Fix a known fault or tidy docs:** Check open pull requests and [`docs/tasks/AUDIT-BUILT-2026-11-05.md`](docs/tasks/AUDIT-BUILT-2026-11-05.md) for issues already identified in built code.
* **Contribute code:** Read [`CONTRIBUTING.md`](CONTRIBUTING.md), set up your environment with [`docs/guides/getting-started-for-developers.md`](docs/guides/getting-started-for-developers.md), follow [`AGENTS.md`](AGENTS.md), and open a draft pull request from your fork.

## Repository layout

| Folder | What lives here |
|---|---|
| [`app/`](app) | Flutter Android app |
| [`server/encore_server/`](server/encore_server) | Encore Python server, tests, installer, and `encore` CLI |
| [`server/legacy/`](server/legacy) | Older separate services being retired; do not build new work here |
| [`tools/`](tools) | Check gate (`check.ps1`), doc/roadmap checks, emulator journey scripts |
| [`docs/`](docs) | Product specs, architecture, roadmap, tasks, and guides — start at [`docs/README.md`](docs/README.md) |

## Privacy, history, and licence

* **Your server, your responsibility:** Encore is built to play music you own or have the right to use. Optional YouTube lookup (`ENCORE_YOUTUBE=0` turns it off) and optional add-ons like Soulseek (`slskd`) run from the Host's server under the Host's responsibility. What leaves your server and phone is documented in [`PRIVACY.md`](PRIVACY.md). Names like Spotify, YouTube, Deezer, LRCLIB, Navidrome, Soulseek, and Tailscale belong to their owners and are used only to describe compatibility.
* **Public history note:** Encore started in a private repo; this repository carries that history scrubbed of personal details (with old PR/issue references referring to that archive and commit hashes mapped in [`docs/evidence/commit-map-2026-11-13.txt`](docs/evidence/commit-map-2026-11-13.txt)).
* **Licence:** GPL-3.0-or-later ([`LICENSE`](LICENSE)). Third-party notices are summarized in [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) and detailed in [`docs/25-licences-and-third-party-terms.md`](docs/25-licences-and-third-party-terms.md).
