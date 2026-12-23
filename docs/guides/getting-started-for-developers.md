# Getting started as a developer (read this first)

For a person or a coding agent who has never seen this repository and wants to change something today. It is a map and a first hour, not the
rules: the rules are in `AGENTS.md` and `docs/30-engineering-guide.md`, and this page links to them instead of repeating them. Facts that change
(what is built, what is open) are linked, not copied; the one dated snapshot is the last section.

## 1. What Encore is, in one minute

* A **Flutter Android app** (Riverpod for state, Drift/SQLite for the local library, just_audio for playback) and **one Python server**
  (FastAPI, SQLite) that sits in front of a **Navidrome** music server. People install the server on any spare computer with one script
  (`server/encore_server/deploy/install.sh`); the app signs in to it.
* **Songs are references, not files.** A song is a `song reference` (`sr_…`): metadata plus zero or more files. The app plays a reference
  instantly by asking the server for a signed stream address; the server's *keeper* downloads and stores the songs a person keeps. A better
  file later is just a new file attached to the same reference. (`docs/04-architecture.md`.)
* **Clients are thin.** The app talks only to its own Encore server; the server talks to YouTube and every other outside service, so a
  web or desktop client can exist later (`docs/11-decision-log.md`, ADR-R38). Two calls from the app to outside hosts (Deezer, LRCLIB)
  still exist and are being removed; a test holds them at a baseline that may go down, never up (`app/test/architecture_test.dart`, §6 below).
* **Local first, live second.** The app works offline from its own database; changes go through an outbox to the server; the server pushes
  changes to the person's other devices over one websocket (`/encore/live`). (`docs/17-api-and-sync-contract.md`.)
* YouTube is the weak point and is handled with care: pacing, a rest when YouTube refuses, a canary, and a yt-dlp that updates itself.
  You may never burst requests at it (§7).

## 2. Where things are

| Path | What |
|------|------|
| `app/` | The Flutter project root: run every `flutter` / `dart` command here |
| `server/encore_server/` | The one server (`encore_server/` code, `tests/`, `deploy/` = installer and the `encore` command, `pyproject.toml`) |
| `server/legacy/*` | Older services, tested only when their own folder changes (D-44); do not build on them |
| `tools/` | `check.ps1` (the one command that proves a change), `env.ps1` (toolchain paths), `check_rows.py` (the state-table ratchet), `journeys/` (drive an emulator), `hooks/` (the pre-commit hook) |
| `docs/` | The plan and the source of truth. Start at `docs/README.md` |
| `docs/tasks/` | One file per phase with the task list; `AUDIT-BUILT-2026-11-05.md` lists the faults found in what is built; `RELEASE-CANDIDATE.md` says what "passed" means |
| `docs/guides/` | How-tos: this page, `install-test.md` (install on a fresh machine), `dev-gotchas.md` (traps met on this project), `friend.md` |
| `docs/evidence/` | Measurements and walk records, one file each (`c01`…), written when something is proved |
| `.github/workflows/` | `app.yml`, `server.yml`, `docs.yml`, `goldens.yml`, `server-image.yml` (builds and publishes the server image), `emulator-walk.yml` (a walk of the app on an Android emulator) |

## 3. What you need

The project is developed on Windows with PowerShell 5.1; CI runs on Linux, and `.github/workflows/app.yml` and `server.yml` are the exact
commands it runs. **The helper scripts (`tools/*.ps1`) and the pre-commit hook need Windows PowerShell**: on Linux or macOS you can run
CI's commands directly, but the hook cannot run there yet (audit B-167). What follows is for a Windows computer with nothing installed for
this project. Plan for about 30 GB of free disk. With less than 16 GB of memory, do not build the app while an emulator runs. Put
Flutter and the Android SDK under `C:\dev` (`tools/env.ps1` expects them there); the JDK may stay where its installer puts it, as long
as `JAVA_HOME` points to it. Install from these sources and do not upgrade any version.

| Tool | Version | How to get it | Why |
|------|---------|---------------|-----|
| Git | recent | `winget install --id Git.Git -e`, then `git config --global core.longpaths true` | the code |
| `gh` (GitHub CLI) | recent | `winget install --id GitHub.cli -e`, then `gh auth login` (a free GitHub account) | your fork and pull requests |
| Flutter | **3.47.7** (the version CI uses; `flutter-version` in `app.yml`) | unzip [flutter_windows_3.47.7-stable.zip](https://storage.googleapis.com/flutter_infra_release/releases/stable/windows/flutter_windows_3.47.7-stable.zip) (about 2 GB) so that `C:\dev\flutter\bin\flutter.bat` exists | the app |
| JDK | 17 or newer (CI uses 17) | `winget install --id EclipseAdoptium.Temurin.17.JDK -e`; set your user variable `JAVA_HOME` to it | the Android build |
| Android SDK | platform 36, build-tools 36.0.0, NDK 28.2.13676358, CMake 3.22.1 | "Command line tools only" from <https://developer.android.com/studio>, unpacked so that `C:\dev\android-sdk\cmdline-tools\latest\bin\sdkmanager.bat` exists; the rest below. Android Studio itself is optional | the Android build, the emulator |
| Python | **3.12, exactly** (the song keys are pinned to Unicode 15.0.0 = Python 3.12 = the server image: the server refuses to start, and the tests refuse to run, on 3.13) | `winget install --id astral-sh.uv -e`, then `uv python install 3.12` | the server |
| Docker Desktop | recent | `winget install --id Docker.DockerDesktop -e` (administrator, a restart, its own licence) | only for the integration tests and for running a server |

Gradle, the Android Gradle plugin and Kotlin are downloaded by the first build.

```powershell
cd C:\dev\android-sdk\cmdline-tools\latest\bin
.\sdkmanager.bat "platform-tools" "platforms/android-36" "build-tools/36.0.0" "ndk/28.2.13676358" "cmake/3.22.1" "emulator" "system-images/android-36/google_apis/x86_64"
[Environment]::SetEnvironmentVariable('ANDROID_HOME', 'C:\dev\android-sdk', 'User')
[Environment]::SetEnvironmentVariable('ANDROID_SDK_ROOT', 'C:\dev\android-sdk', 'User')
C:\dev\flutter\bin\flutter.bat config --android-sdk C:\dev\android-sdk
C:\dev\flutter\bin\flutter.bat doctor --android-licenses          # read the licences and accept them yourself
.\avdmanager.bat create avd -n encore_api36 -k "system-images;android-36;google_apis;x86_64" -d pixel_6
```

* The emulator needs virtualisation: the Windows feature "Windows Hypervisor Platform", with virtualisation enabled in the computer's
  firmware. A real Android phone with USB debugging works too. Android Auto is only needed for work on the car screen.
* If Flutter says plugins need symlink support, turn on Developer Mode (Windows Settings, search "developer").
* **The repository is public; the ready-made server image is not yet.** To run a server you build it from the source: CI's job
  `install-e2e` in `server.yml` shows how.

## 4. Your first hour

```powershell
cd C:\dev
gh repo fork AppaYiipYiip/encore-public-staging --clone ; cd encore-public-staging
gh api user --jq '"\(.id)+\(.login)@users.noreply.github.com"'      # your GitHub no-reply address: the repository is public
git config user.email "<that address>"
git config core.hooksPath tools/hooks          # the pre-commit hook runs the quick gate on code commits
. .\tools\env.ps1                              # toolchain on the path (dot-source it)

# the app: generate code, format, analyze, every test
powershell -NoProfile -ExecutionPolicy Bypass -File tools\check.ps1     # the first run is slow; later: add -Quick (it skips folders)

# the server
cd server\encore_server
uv venv --python 3.12 .venv ; .\.venv\Scripts\Activate.ps1
uv pip install -e ".[youtube,dev]"
ruff check . ; ruff format --check . ; mypy encore_server ; pytest      # what CI runs (check.ps1 -Server runs only the legacy services)

# build the app and try it on the emulator
cd ..\..
powershell -NoProfile -ExecutionPolicy Bypass -File tools\clean-flutter.ps1     # before every APK build
cd app ; flutter build apk --debug --target-platform android-x64
adb install -r build\app\outputs\flutter-apk\app-debug.apk
```

* Debug builds need no signing key. A `--release` build needs the release signing key in `app/android/key.properties`; for a test-only file that must not be handed out, pass `-PencoreTestBuild=true` (see `dev-gotchas.md`, Building and testing).

The repository is named `encore-public-staging` for now. When it is renamed, GitHub redirects this address to the new one.

* The Drift code (`app_database.g.dart`) is not committed: `check.ps1` generates it (`dart run build_runner build --delete-conflicting-outputs`).
* `pytest` is configured with `pythonpath = ["."]` so it works from any folder; the tests use fakes and do not need Docker or the internet.
  The integration suite does need Docker: `docker compose -f tests/integration/compose.yaml up --build --abort-on-container-exit --exit-code-from tests`.
* **Golden (screen picture) files are only ever updated by the `goldens` workflow**, never from a developer's machine: the pictures differ
  between Windows and Linux. If they fail only on your computer, say so in your pull request. See `docs/guides/dev-gotchas.md`.
* To see the whole thing as a user does you need a running server (above) and the app pointed at its address.
  `docs/guides/install-test.md` installs from the published image, which only the maintainers can fetch today.
  `server/encore_server/compose.dev.yaml` is older: its header describes the setup of the first weeks, so check it before relying on it.
* How far these steps are proven: CI runs the tests on a clean Linux machine on every change, and the versions above are those of a
  Windows PC that builds the app. A Windows computer with nothing installed has not been tried: if a step is wrong, fixing this page is a
  good first pull request.

## 5. How a change goes (the short version of `docs/06` and `AGENTS.md`)

0. **From outside the project:** read `CONTRIBUTING.md`: work from your own fork, open a draft pull request, a maintainer merges.
1. **Find the task** in `docs/tasks/` (faults in what is built: `docs/tasks/AUDIT-BUILT-2026-11-05.md`). One task, one branch: `task/<id>-<slug>` (docs-only changes: `docs/<slug>`).
2. **Answer the ten questions** in `docs/30-engineering-guide.md` §0 before writing code. If you cannot, stop and ask.
3. **Test first, with the change.** Never weaken a test to make it pass; a skipped test needs an issue number. For a bug fix, make the
   test fail on the old code first (the project checks its own tests this way: break the code on purpose and see the test go red).
4. **Small commits**, message `area: what changed for a person`. Push at least every hour. Open a **draft PR on the first push**.
5. **CI** must be green on the PR: the job names are in the workflows; wait for every check and poll them by run id, do not assume.
6. **Merge** (maintainers) by squash, pinned to the head commit you reviewed (`gh pr merge N --squash --match-head-commit <sha>`), never with `--admin`,
   and only after a second pair of eyes (never the author) has re-run the acceptance criteria. After the merge, `main`'s own run must be
   green before the next step.
7. **"Passed" has a strict meaning**: a row of the plan passes only when walked as a person on the release-candidate pair (the published
   image and the app built from the same commit, on a clean machine, to the end state). Until then the word is **"built, not walked"**
   (`docs/tasks/RELEASE-CANDIDATE.md` §1). Use that vocabulary in PRs.

## 6. Where the truth lives, and how not to be misled

* **Current state and what is next:** `python tools/roadmap.py brief --role agent` (the board); `docs/README.md` is the map of every document. **Decisions waiting for the owner:** `docs/10`.
  **Decisions made and why, with the options compared:** `docs/11` (ADR-R1…). Older documents (anything before the 2026-10-21 reset) are
  history: read one only when a task links it.
* **The state tables `docs/31`-`34`** (ways to join and play, states, failures, conflicts) are enforced by `tools/check_rows.py`: a "Built"
  row must name a test or list one that exists. **Rule: when you touch a state, update its row.**
* **Ratchets** (`docs/30` §5): a rule with a *baseline* of known violations. A new violation fails the test; a baseline entry that has been
  fixed also fails until you delete it from the baseline, so it cannot creep back. The goal of every baseline is empty. The app's rules,
  including "no client calls an outside host" (two known calls today: Deezer and LRCLIB), are in `app/test/architecture_test.dart`.
* **Ids repeat across documents; always read an id together with its file name.** The table of what every prefix means (`D-`, `ADR-R`, `P`, `B-` with a hyphen and `B` without, `F`, `CN`, `PB`, `CF`, `S-` and the rest) is in `docs/README.md`, "What the ids mean". Two of the guide's own: `c0n` = an evidence section in `docs/evidence/README.md`; `b11` = the walk record of the release-candidate pair (it does not exist yet).
* **A doc can promise what the code does not do.** An audit on 3 Nov 2026 found several (the API inventory, "never run" sentences, states
  marked built without a test). If a document and the code disagree, the code is the fact: fix the document in the same PR and say so.
* **Plain words on screens meant for listeners** (no "Navidrome", "Subsonic", "codec", "port"). Every tappable widget has a semantics
  label; every screen works at font scale 2.0 and with 3-button navigation.

## 7. Safety rules (these have been broken before)

* **Never print, log, paste or screenshot a password or a token.** Never commit a login file, `.env`, key or APK. The hook refuses them.
  On a test device, type passwords with `python -I tools/journeys/ui.py typefile <login file>`.
* **YouTube:** live tests are small and spaced, never bursts or scripted floods; tests of code use fakes (the owner's ruling of 14 Nov
  2026 removed the per-run cap); stop at the first "confirm you are not a bot". The owner's home address was refused once for a day. Do not point a loop at it.
* **No outside calls from a client** (YouTube, Deezer, lyrics, covers): the server does that (ADR-R38).
* **Do not touch the owner's homelab or anything outside this repository's own test machine** (`docs/06` §8). Remote machines that run
  Encore for real people are changed only with the owner's word, and a backup comes first (`encore backup`).
* **Ask the strongest model you have** before a hard-to-undo choice and again before calling a multi-step task done (`docs/30` §3).

## 8. Where the state is (it is not in this guide)

Nothing here says how far the work is, because that goes stale in days. The state is `python tools/roadmap.py brief --role agent`. The open problems are the register `docs/tasks/AUDIT-BUILT-2026-11-05.md`; for one item, `python tools/roadmap.py notes ITEM` (the pinned detail notes come first); what was proved, and on which setup, is `docs/evidence/README.md`. What the 3 November 2026 snapshot that stood here said is in git: `git log -p -- docs/guides/getting-started-for-developers.md`.

## 9. When you are stuck

Read `docs/guides/dev-gotchas.md` first (Windows and PowerShell 5.1 traps, building and testing, goldens, driving the emulator, Docker on
Linux hosts, Navidrome facts that surprised us). Then `docs/30` §2 ("if you see this in a diff, stop"). Then ask: file an issue with what you
saw, what you expected, and the command you ran.
