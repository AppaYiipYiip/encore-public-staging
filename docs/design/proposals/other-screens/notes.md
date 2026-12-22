# Other screens: what exists and what is worth doing next

A design inventory, 22 Dec 2026, of every design in this repository for something that is not the phone app: TV, browser and desktop, tablet, foldable, car, iPhone, voice. It approves nothing and changes no code. The gallery with a small copy of each design is [index.html](index.html); this file is the recommendation.

## What exists, with paths

* **The old drawing set** (history since D-79, 9 Dec 2026): five files in `docs/design/directions/` hold 763 frames: C 338, **X 289**, **T 128**, **M 4**, **P 4**. The X frames cover 51 screens, the T frames 25. The only tablet frames are four of S-05 (Who is listening) and the only car frames are four of S-94 (Car display), both in `screens-first-run-and-settings.html`. They were drawn 24-25 Oct 2026 and are stale against the app (`directions/index.html` lists the known differences).
* **The web player**: one frame of its own, **W-06 Home**, in `docs/design/directions/screens-server-and-browser.html`. Its caption claims every app screen exists at class X (S-10 to S-52); the X frames are that claim's evidence. `docs/design/README.md` lists it as parked.
* **The Host's pages**: the same file draws the installer (W-01), admin (W-02 to W-04, W-07 to W-09), the join page (W-05) and the reset page (W-10), as X and C frames. The installer and part of the admin are built; W-07 to W-10 are not.
* **Three dropped directions** exist only in git history: `b-quiet-editorial.html` and `c-warm-home.html` (deleted 24 Oct 2026, commit `d6aa9873`) and `screens-review-2026-10-31.html` (deleted 31 Oct 2026, commit `ba59dc7d`, D-43). The first drew C, X and T frames.
* **The current baseline** is phone-only: `docs/requirements/design-lst.html` and `design-plr.html` (10 Dec 2026) have 0 frames at X or T; `docs/requirements/atlas.html` pictures the phone app and the Host's pages in a browser.
* **The newest other-client drawings**: `docs/requirements/req-clt.html` CLT-1 to CLT-5 (three browser, two TV), `req-onb.html` TV-1 to TV-3 (TV sign-in), and the Host's pages in `req-hst.html`, `req-ins.html` and `req-vis.html`.

## What I recommend drawing next

1. **Finish the browser layouts first (P6-01, then P6-02).** They are the base of everything else: P6-03 (TV) needs P6-02, and P6-08 (tablet) needs P6-01 (`docs/tasks/P6-platforms.md`). The old X frames are 51 screens drawn before the app settled, and the new replica kit has none. Start with the three screens the CLT area already sketches (Home, Your Library, Now playing, `req-clt.html` CLT-1 to CLT-3) and the W-06 anchor, drawn as replicas in the new kit.
2. **Draw the tablet and foldable layouts now (D-87, design only).** REQ-CLT-11 is written: width classes, rail, second pane, tabletop, nothing on the hinge. It is the same layout work as the browser's, so drawing it once serves both; building stays parked (D-18, D-48 a, D-58).
3. **TV after the browser, not before.** Re-check the 128 old T frames against the new baseline when P6-03 starts; they are history and some are certainly wrong. The one TV-specific flow worth keeping in view is the TV sign-in by code (S-08, drawn as TV-1 to TV-3 in `req-onb.html` and in `screens-first-run-and-settings.html`), which the TV client will need.
4. **Car: one drawing only.** The car draws the screens itself; what Encore designs is the browse tree (REQ-CLT-12). One drawing of the tree is cheap and worth having; anything beyond it waits.
5. **iPhone: do P6-04's check first.** There is no drawing at all, and a "no" (an install outside Apple's store is not possible for most people) is a result; drawing before that answer would be waste.
6. **Do not draw** a native desktop app (the PC surface is the browser installer/admin, D-18) or an admin on a TV (D-18). The phone app's small owner section is D-81, not a TV admin.

## What a browser player needs from the server

The thin-client rule is the whole list: the browser talks only to its own Encore server (ADR-R38, `docs/11-decision-log.md`), so every outside call the phone makes must already be a server route.

* **The same origin serves the player.** The Encore server serves the browser app itself from its own address (`docs/tasks/P6-platforms.md`, P6-02). Today `server/encore_server/encore_server/web.py` serves only the admin site under `/encore/web/`, with a strict CSP (`web.py:30-43`); its own docstring says the web player "is the app built for the browser and has its own" policy (`web.py:6`).
* **A device key, never a password.** `docs/17-api-and-sync-contract.md` section 1: `Authorization: Bearer <device token>`. The sign-in route returns `deviceToken` (`server/encore_server/encore_server/routes/session.py:82`), and a browser session is a device of kind `web` that ends after 12 hours unused or 7 days (`docs/17`, admin/setup row; `server/encore_server/encore_server/auth.py:354`). REQ-SRV-15 says a browser client gets a device a key and no password (`docs/requirements/req-srv.html`).
* **Signed media addresses.** A browser's `<audio>` and `<img>` cannot set a header, so streams and covers use the signed `?sig=` address (`docs/17`, "Signed addresses"; `p`, `e`, `sig`; 6 hours for a song, 7 days for a cover: `auth.py` `STREAM_URL_TTL_S`, `COVER_PASS_TTL_S`). The routes are `/encore/stream/{sr}` and `/encore/cover/{id}` (`docs/17`, the route table).
* **The live channel.** `/encore/live`, authenticated by the device token in the first message (`server/encore_server/encore_server/routes/live.py:39`; `docs/17` section 4).
* **One API contract, no client-side outside calls.** Search, catalogue, lyrics, covers and song resolving stay on the server (`catalogue.py`, `deezer.py`, `lyrics` via the server; ADR-R38). A browser cannot read Deezer at all (D-51: no cross-origin permission).
* **Web Push, not the phone's job.** A closed page is woken by Web Push where the platform gives it (`docs/requirements/req-clt.html`, REQ-CLT-08). Today `notifications.py` lists notices for the Android app's periodic fetch.
* **What a tab cannot do:** no offline library and no background downloads (P6-02; `docs/design/00-screen-inventory.md` S-16 is class C only for that reason). The local database on the web needs WASM SQLite and special response headers, and 9 app files import `dart:io` (`docs/tasks/AUDIT-BUILT-2026-11-05.md`, the browser-version row).

## What stays parked by decision

* **The TV, tablet, car and iPhone builds**: D-18 (phone and PC only), D-48 a (tablet layouts parked), D-58 (Later until Android and the browser are complete), D-70 (browser, TV and iPhone after the Jam block). D-87 amends D-18 for *design* of foldables, tablets and Android Auto, not for building them.
* **The admin on a phone or TV**: D-18. The quick, reversible owner actions in the phone app are D-81 (REQ-ACC-09 to 13).
* **A native desktop app**: none is planned; the PC surface is the installer and admin in a browser (D-18).
* **The web player's build**: P6-01 and P6-02 are in Now in the board order (`docs/roadmap/order.json`), while D-70 (3 Dec) said the browser comes after the Jam block. The board order is the owner's and may change; a design inventory does not decide it.
