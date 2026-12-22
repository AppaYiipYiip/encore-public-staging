# Encore

**A free music server you install on any spare computer, plus an Android app that plays almost any song instantly, keeps the music you
love on your own disk, and lets your family and friends listen too. No subscription.**

> Status: early development (version 0.x). The server and app work for a small group of testers; the public release is not out yet.

**Want to change something?** Read [`docs/guides/getting-started-for-developers.md`](docs/guides/getting-started-for-developers.md) first: a map of the repository, your first hour, and how a change goes.

## What it does

* Plays your own music files from your own server (powered by [Navidrome](https://www.navidrome.org)).
* Plays songs you don't have yet, in about two seconds, and keeps the ones you save.
* Brings your playlists over from Spotify or YouTube Music in seconds.
* Picks up a song at the same second on another device, and one device plays at a time (built, still being proven). Controlling one device from another is planned.
* Listen together with friends on your server (Jam: built, still being proven and being changed); with friends who run their own Encore server it is planned.
* Works away from home without opening router ports (Tailscale Funnel: proved once on a test server, see `docs/evidence/c05`; not yet from a phone on mobile data).

## Install it

You need a fresh computer or VM with **Ubuntu Server or Debian**, a **64-bit Intel/AMD** processor, **2 GB of memory or more**, **6 GB free where Encore is installed** and **10 GB free on the disk that holds your music**, and an internet connection. Nothing else has to be installed: the installer asks before it installs Docker. (ARM computers such as a Raspberry Pi are not supported yet.)

Follow [`docs/guides/install-test.md`](docs/guides/install-test.md) step by step: it signs in to GitHub (the server image is private for now), downloads and runs the installer, makes your account in a browser, and connects the app.

**The Android app has no public download yet** - no store listing and no release file. The person who runs your server sends you the app file and an invitation link (see [`docs/guides/friend.md`](docs/guides/friend.md)), or you build it from [`app/`](app) with Flutter.

## How it is organised

| Folder | What it is |
|--------|-----------|
| [`app/`](app) | The Android app (Flutter) |
| [`server/`](server) | The Encore server: `server/encore_server` is the one program; `server/legacy/` still holds the older separate services (see the roadmap) |
| [`tools/`](tools) | Developer scripts: the check gate, emulator journeys, measurements |
| [`docs/`](docs) | Product, design, architecture, roadmap, tasks. **Start with [`docs/README.md`](docs/README.md)** |

## Working on Encore

Read [`CONTRIBUTING.md`](CONTRIBUTING.md): setting up a computer, how a change goes, and what to give a coding agent. The rules for
everyone who changes the repository, people and coding agents alike, are in [`AGENTS.md`](AGENTS.md).

## About this repository

This repository was first developed in private. Its public history is that private history with personal details (names, addresses, machine
paths) replaced, so the commit hashes differ from the private copy; `docs/evidence/commit-map-2026-11-13.txt` maps old hashes to new ones.
Pull request and issue numbers written in the documents (`#212`, `PR #248`, ...) before the first public release refer to that private
archive, not to this repository.

**What Encore does and what it leaves to you.** Encore plays music you own or have the right to use. The optional "songs you don't have
yet" source reads from YouTube and is switched on by default (`ENCORE_YOUTUBE=0` turns it off); fetching audio from a service can be against that
service's terms, and the Host who runs a server is responsible for what it fetches. What leaves your server, and when, is listed in
[`PRIVACY.md`](PRIVACY.md). Names such as Spotify, YouTube, Deezer, Navidrome and Tailscale belong to their owners and are used only to say what
Encore works with; Encore is not affiliated with them.

## Licence

GPL-3.0-or-later, see [`LICENSE`](LICENSE). Third-party components and their licences: [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md) (summary) and
[`docs/25-licences-and-third-party-terms.md`](docs/25-licences-and-third-party-terms.md) (the full table and the checks still open).
