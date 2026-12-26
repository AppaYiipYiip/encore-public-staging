# Third-party notices

Encore itself is GPL-3.0-or-later (`LICENSE`). It uses, ships or runs the components below. This is a summary; the full table, the outside
services and the checks that are still open are in [`docs/25-licences-and-third-party-terms.md`](docs/25-licences-and-third-party-terms.md).

## In the app

| Component | Licence |
|-----------|---------|
| Flutter and the Dart SDK | BSD-3-Clause |
| Dart packages listed in `app/pubspec.yaml` (audio, database, state, HTTP, notifications, downloads, QR, colours, secure storage, ...) | mostly MIT, BSD-3-Clause or Apache-2.0; the full licence text of every package is shown in the app under Settings, on Flutter's open-source licences page |
| `cryptography` (Dart) | Apache-2.0 |
| `multicast_dns` (Dart; looks for a server on this Wi-Fi, not used in the browser) | BSD-3-Clause |
| Figtree typeface (`app/assets/fonts`) | SIL Open Font Licence 1.1, text in `app/assets/fonts/OFL.txt` |
| SQLite for the browser app (`app/web/sqlite3.wasm`, the unchanged file of release `sqlite3-3.5.2` of github.com/simolus3/sqlite3.dart, SHA-256 `13d3f11d05b39ba0618a7115fb41640a5d48b6300f5d3f325f554b42bd6688a4`) | SQLite is public domain; the build and bindings are MIT |

## In the server

| Component | Licence |
|-----------|---------|
| FastAPI, Starlette, uvicorn | MIT, BSD-3-Clause, BSD-3-Clause |
| `pyrage` (Python; wraps the `rage` library, the age file format) | MIT |
| `cryptography` (Python) | Apache-2.0 or BSD-3-Clause |
| `zeroconf` (Python; announces this server on the local network) | LGPL-2.1-or-later |
| Pillow (cleans an uploaded picture before it is kept) | HPND (Historical Permission Notice and Disclaimer) |
| mutagen (audio tags) | GPL-2.0-or-later (compatible with GPL-3.0) |
| yt-dlp | The Unlicense |
| ytmusicapi | MIT |
| Deno (runs yt-dlp's challenges) | MIT |
| yt-dlp-ejs (yt-dlp's challenge scripts; includes meriyah and astring) | The Unlicense; ISC; MIT |
| brotli, certifi, pycryptodomex, requests, urllib3, websockets (yt-dlp's recommended companions) | MIT; MPL-2.0; BSD-2-Clause and public domain; Apache-2.0; MIT; BSD-3-Clause |
| Soul Over AI, the list the artists reported as AI start from (data, changed: matched to Deezer artist numbers, filtered, names removed) | CC BY 4.0, https://github.com/xoundbyte/soul-over-ai |
| FFmpeg (Debian package in the server image) | LGPL-2.1+ or GPL, depending on the Debian build; its source is available from Debian |

## Programs Encore talks to or can run beside, unmodified, as separate containers

| Program | Licence | How |
|---------|---------|-----|
| Navidrome | GPL-3.0 | the music server Encore builds on, talked to over HTTP |
| Lidarr | GPL-3.0 | optional, over HTTP |
| slskd | AGPL-3.0 | optional, over HTTP; unmodified; the install pulls the project's own image (`slskd/slskd`, pinned), which runs nothing until the Host turns it on. Source: https://github.com/slskd/slskd |
| Soularr | licence to be confirmed (open check in `docs/25`) | optional |
| Tailscale client | BSD-3-Clause | optional, for the public address |

Names such as Spotify, YouTube, Deezer, LRCLIB, MusicBrainz, Navidrome and Tailscale belong to their owners; they appear here and in the documents
only to say what Encore works with.
