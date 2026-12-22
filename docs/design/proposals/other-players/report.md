# Other players and other music servers

**Design only (D-77): no code, no setting changed.** This is a research and design report, read from the code at `f77b390c` on branch `design/players` (22 Dec 2026) and from the public documentation named at the end. No Subsonic client, Jellyfin server or Plex server was installed or run for it.

## The short answer

**1. Other player apps: yes, and it mostly works already.** Any app that speaks the Subsonic or OpenSubsonic API can reach Encore today, because Encore passes the music server's `/rest` API through unchanged. The work is not to build a player: it is to make this a supported door with one password per player that can be revoked, and to write down what such a player cannot do (friends, Jam, imports, Encore's likes and playlists, Encore downloads). That is exactly what requirement REQ-CLT-07 already proposes.

**2. Encore on top of Jellyfin: a real project, worth doing later.** Encore depends on Navidrome in every layer (login, people, song ids, scan, stream, covers, paths, backup, the `/rest` door, setup). A small adapter interface can separate them. Jellyfin is the only other server worth attaching: it is free, open source, has a documented API and real user accounts. Plex is not a good backend for Encore: its identity is a Plex account, some music features need Plex Pass, and its server is proprietary.

**3. Jellyfin or Plex client apps talking to Encore: do not write a second server.** Jellyfin music clients (Finamp, Jellify, Feishin) are a feasible target, and Navidrome already implements the Jellyfin API they need (experimental, off by default). The cheap path is to expose that existing door behind Encore's own guarded switch, not to write a Jellyfin server inside Encore. Plex apps cannot be served this way: they find servers through plex.tv and expect a real Plex account and server.

### What you would get

| You asked | Today | With the recommended work |
|---|---|---|
| Use another player app with Encore | Works by accident with a music-server login. A plain password or API key is refused away from home. Encore's likes, Jam and imports are not there. | A supported "other players" door: your library and playback in many apps, one password per player you can revoke, and a page that says what is missing. |
| Use Encore with Plex or Jellyfin | Not supported. Encore installs its own Navidrome beside them (that already works). | Jellyfin: attach to the one you run, no second music server, after the adapter. Plex: still beside, not instead. |
| Use Jellyfin or Plex apps | Jellyfin apps only if the music server's experimental Jellyfin API is exposed (it is not today). Plex apps: no. | Jellyfin apps: a possible later switch. Plex apps: no. |

## How the pieces fit today

Encore is a front door, not the library. The music server (Navidrome, pinned `deluan/navidrome:0.64.2` in `server/encore_server/deploy/compose.yaml:9-10`) scans the Host's files, keeps the accounts and passwords, and answers the Subsonic API. The Encore server (`server/encore_server/encore_server/`) holds the songs-as-references database, catalogue, keeper, imports, people, Jam, playback and live channel. The gateway is one port: `/encore/*` is Encore's own API; everything else goes to the music server (`gateway.py:1-7`, `api.py:452-460`). Only Encore publishes a port; the music server is reached through it, never directly (`compose.yaml:4-5`, `:71-72`).

That shape is why the owner's question has three different answers. A third-party player can use the music server's half today. Encore's own half is invisible to it. And whether Encore can sit on a different music server depends on how much of the music server's job Encore borrows.

---

## A. Other player apps connecting to Encore today

### What passes, what is added, what is refused

The gateway keeps no list of Subsonic methods. After normalising the path, any `/rest/<plain name>` (any method name, `GET`/`HEAD`/`POST`/`PUT`/`PATCH`/`DELETE`/`OPTIONS`) is passed to the music server with its query, body, `Range` and headers (`gateway.py:63`, `gateway.py:213-267`; proved in `server/encore_server/tests/test_gateway.py:83-130`).

| | What happens | Evidence |
|---|---|---|
| Added by Encore | Nothing of the Subsonic API. The gateway only sets `X-Forwarded-For`, `X-Forwarded-Proto` and `X-Request-Id`, strips hop-by-hop headers, and keeps `Range`/`Content-Length`/`Content-Encoding`. A `HEAD` that carries a login is judged by a `GET ping` of the same login. | `gateway.py:181-211`, `gateway.py:250-319` |
| Always refused | The music server's `/auth/createAdmin`, in any spelling. | `gateway.py:71-76`, `gateway.py:218-219` |
| Refused unless the Host switched it on and the visitor is proved at home | The music server's web page, sign-in and `/api`. | `gateway.py:248-249`, `routes/common.py:307-317` |
| Refused from the internet | Any call with no login, a plain password (`p=`, `p=enc:`), an API key, two kinds of secret or a repeated login name, a multipart body, or a token/salt of a shape Encore's apps do not make. | `routes/common.py:218-232`, `gateway.py:224-233`, `tests/test_home_subsonic_guard.py:404-416`, `tests/test_public_edge.py:362-369` |
| At home | A call with no login reaches the music server unchecked (it decides); `p=` works; wrong logins are counted and slowed; a locked account is not checked here. | `routes/common.py:332-380`, `subsonic_guard.py:1-11` |

The Subsonic API that arrives is Navidrome's: Subsonic 1.16.1 plus OpenSubsonic, with its own extensions and its own "not implemented" list (`https://www.navidrome.org/docs/developers/subsonic-api/`, read 22 Dec 2026; the page shows 0.65.0, while Encore pins 0.64.2). Navidrome's documentation says a client can call `getOpenSubsonicExtensions` before login to learn what the server supports. Through Encore's public address that call is refused today because it carries no login (`tests/test_public_edge.py:362-369`).

### What a player gets today

A player that logs in with a music-server account (`u`, `t`, `s`) gets the music server's library through Encore: artists, albums, songs, genres, playlists, search; streams and downloads with Range and transcoding; cover art; the lyrics the music server has (Encore's deployment asks for `.lrc` and embedded lyrics, `compose.yaml:22`); stars, ratings, scrobble and the shared play queue; internet radio and scan status. Two things are switched off in Encore's own deployment, not by the gateway: sharing (`compose.yaml:19`) and people editing their own music-server account (`:18`). The full list of what the pinned music server supports is in its own documentation, not in Encore's code.

There are many such apps. Navidrome's app directory lists **149 apps** across Android, iOS, Windows, Linux, macOS, FreeBSD, web, Docker, tvOS and other platforms, and says "Any app that supports the OpenSubsonic API works with Navidrome" (`https://www.navidrome.org/apps/`, read 22 Dec 2026). Examples across that directory and the older Subsonic gallery (`https://www.subsonic.org/pages/apps.jsp`, read 22 Dec 2026): Symfonium, Ultrasonic, DSub, Substreamer, Feishin, Supersonic and Amperfy for phones and desktops, Jamstash and SubFire for the browser, MusicBee and iSub/play:Sub among others. Encore passes Navidrome's API, so these are the addressable apps, but **which of them actually work through Encore has not been walked**; the guards below decide it.

### What it misses, exactly

| Gap | Why it is missing | Smallest fix | Size |
|---|---|---|---|
| **Catalogue songs** (search YouTube/Deezer, play something not kept) | A Subsonic player only sees files the music server scanned. A catalogue song has no file; Encore streams it itself (`routes/media.py:76-113`). | A real Encore Subsonic facade mapping song refs to `/encore/stream`. That is a second contract, not a small fix. | L |
| **Imports** | They live only on Encore's API (`routes/imports.py:31-54`). | None in Subsonic. Say so on the door's page. | - |
| **Likes and playlists sync** | Encore keeps `library_item` and its own playlists; the music server keeps stars and its own playlists. The promised one-way mirror (Encore to the music server) is not built. | Build the one-way mirror. Read-back from other apps stays out (v1 says so). | M |
| **Jam** | It is Encore's (`routes/jam.py:82-175`, the live channel). A Subsonic app has no Jam concept. | None. A Jam link is a web page. | - |
| **Lyrics** | A player gets the music server's lyrics only. Encore's lyrics add-on is off and not built (`addons/lyrics.py:13-14`); the Encore app itself still asks the music server for lyrics over `/rest` (`app/lib/data/repos/lyrics_repository.dart:108-143`). | Move the app's lyrics to `/encore` first (P2-20, P2-14), then decide whether the door serves them. | M |
| **Device keys** | The door knows the music server's logins, not Encore's device tokens (`auth.py:283-290`, `gateway.py:230`). A third-party app is not a device in Encore and cannot be revoked from Encore. | Per-player app passwords, listed and revoked on the Account page (the REQ-CLT-07 design). | M |
| **Away from home** | Only `u`, `t`, `s` is accepted; `p=`/`p=enc:` and `apiKey` are refused (`routes/common.py:218-229`). Navidrome recommends API keys. | The app-password door, or accept API keys at the public door under the same guard. | S-M |
| **Encore downloads** | Subsonic `download` works for library files, but Encore's managed download and offline state are the app's. | None. Say so. | - |
| **Plays in Year in Music** | Plays from other apps are recorded by the music server, not in Encore's `play_event` (stated in `docs/17-api-and-sync-contract.md:93`). | An optional one-time import of the music server's scrobbles (needs an admin read of `/api/scrobble` measured first). | M |
| **A locked account at home** | The lock is checked at the public door (`routes/common.py:241-246`) but not in `HomeLoginGuard.begin` (`routes/common.py:340-362`), so a locked person can still use `/rest` at home. | Check the lock in the home guard too. | S |

Two more limits are by design and worth saying on the page: all people share one music library in the music server, so a player sees the Host's whole shared library; and the player's stars and playlists are the music server's, not the person's Encore library.

### What the baseline already decided

REQ-CLT-07 is COULD, PROPOSAL, DRAFT and UNKNOWN: "a person shall be able to use an existing OpenSubsonic player against their Encore server for the library and playback, knowing that friends, Jams, likes sync and downloads of Encore do not exist there; the Host shall be able to switch it off" (`docs/requirements/req-clt.html`, `#REQ-CLT-07`). The advisor decided A-5: a documented door, off by default, after the first Android release, through Encore's own signed-in door only (`docs/10-decisions-needed.md:113`). The technical design proposes `ENCORE_OTHER_PLAYERS` (off), `/encore/subsonic/`, per-player app passwords made on the Account page (`POST me/app-passwords`, `DELETE me/app-passwords/{id}`), a 403 when off, and forwards to the music server as that person's account (`docs/requirements/td-clt.html` section 2.5, and the decided list at its line 39).

One design gap: the proposed door does not close the existing `/rest` pass-through. It cannot while the Encore app still makes `/rest` calls (`app/lib/data/api/opensubsonic/opensubsonic_client.dart:69-80`, `:112`, used for lyrics and in plain-Navidrome mode) and P2-20 is not done. P2-20's own table lists every call and what replaces it (`docs/tasks/P2-songs-as-references.md:675-697`), and the decision says in Encore mode the app should hold only the device token (`docs/11-decision-log.md:511`). So the switch can honestly govern the new supported door, while the old pass-through stays as it is until P2-20. That should be written on the page rather than implied.

Also, the design says the door "forwards to the music server as that person's music-server account". Encore never keeps a person's password, so this needs a stored upstream credential. The clean way: when a person makes an app password, Encore checks their music-server password once, makes a fixed salt and token (`md5(password + salt)`), stores that token encrypted, and forwards it. The alternative - proxy as the administrator - lends admin rights and was rejected in P2-19 (`docs/11-decision-log.md:511`). Navidrome API keys are the smaller option: they are per-player, revocable, and already accepted by the music server.

---

## B. Encore on top of Plex or Jellyfin as the music library

### Every place the server depends on the music server

| Concern | Code, with lines | What it assumes |
|---|---|---|
| Deployment | `deploy/compose.yaml:9-10` (Navidrome image), `:37` (health), `:47-53` (Encore's admin login), `:72` (port) | A Navidrome container beside Encore |
| Settings | `config.py:61` (`http://navidrome:4533`), `:103-104` (admin user/password), `:122`, `:146-147` | Navidrome's address and an administrator |
| Person login | `auth.py:75-126` (`NavidromeVerifier`, `:118` calls `/rest/{method}`), `api.py:274` | A Subsonic login can be checked with `ping`/`getUser` |
| Accounts and roles | `navidrome_admin.py:26-42` (`/auth/login`), `:120-126` (`/api/user`), `accounts.py:27`, `:347`, `:449`, `:473`, `:636-641`, `:680-681`, `:570-583` (delete the music-server user), `setup.py:106-150`, `owner_setup.py:67`, `library.py:28-40` | Encore creates, resets and deletes the music server's users; passwords live there |
| Song ids | `migrations/0001_initial.sql:5` (`navidrome_user`), `:61` (`navidrome_song_id`), `migrations/0017_song_file_by_music_server_id.sql`, `refs.py:130`, `:155` (`navidromeSongId` in the API), `:676-781`; about fifteen modules query the column | Every file is identified by the music server's song id |
| Scan | `navidrome.py:130-141`, `keeper/keeper.py:402-453`, `scanner.py:381-384`, `api.py:334` | Encore can ask it to scan and read the scan state |
| Library listing | `navidrome.py:50-61` (`/rest/{method}.view`), `:143-162` (`search3`), `:164-167` (`getSong`), `:169-182` (`getArtists`), `:184-189` (all songs); `scanner.py:112-148` | Paged Subsonic search is the library |
| Stream and files | `navidrome.py:65-110` (`/rest/stream`), `routes/media.py:94-104`; the app in plain mode `app/lib/playback/source_resolver.dart:101-108`, `app/lib/app/playback_providers.dart:121-128` | A kept song is played through the music server as the server's own account |
| Covers | `navidrome.py:112-125` (`/rest/getCoverArt`); app `session.dart:725-730` | Cover ids are the music server's |
| Lyrics | App `lyrics_repository.dart:108-143` (`getLyricsBySongId`); the server add-on is off (`addons/lyrics.py:13-14`) | The music server has the lyrics |
| Real paths | `real_paths.py:4-8`, `:58-59`, `:98-129`, `navidrome_admin.py:131-145` | The Subsonic path is built from tags; the native API knows the real one |
| Migration and history | `migration.py:30-43`, `:98`; `routes/people.py:215-222`; app `play_history_client.dart:10-19` (`/api/scrobble`) | People can bring their Navidrome stars, playlists and plays over |
| Backup | `backup.py:38`, `:251-252` | Encore backs up `navidrome.db` |
| The `/rest` door | `gateway.py:63`, `:213-322`, `api.py:452-460` | Third-party Subsonic players need the music server's API |
| Docs and decisions | `docs/04-architecture.md:47`, `:93-95`, `:201`, `:208`; `docs/21-security-privacy-and-roles.md:41`, `:47`; `docs/35-add-ons.md:32`; ADR-R24 and ADR-R25 (`docs/11-decision-log.md:195-213`) | The music server is Navidrome and holds the passwords |

The add-on model already has the right shape: `music-server` allows *Encore runs it* or *Yours* (`addons/music_server.py:7-14`, `docs/35-add-ons.md:32`), and P3-11 is the task "use a music server you already run" (`docs/tasks/P3-one-server-and-install.md:127-134`). But P3-11's words are Navidrome only (address, administrator login, read the music folders, write `Encore/`), and the add-on manifest has no field for *which* music server it is. That is the extension point.

### What the adapter would look like

```python
class MusicBackend(Protocol):
    kind: str                       # "navidrome" | "jellyfin" | "plex"
    speaks: set[str]                # {"subsonic"}, {"jellyfin"}, {"plex"}

    # who is asking
    def check_password(self, user: str, password: str) -> bool: ...
    def check_token(self, user: str, token: str, salt: str) -> bool: ...   # only if "subsonic"
    def is_admin(self, user: str) -> bool: ...

    # the accounts Encore makes for people (not possible on Plex)
    def create_user(self, name: str, display: str, password: str) -> str: ...
    def set_password(self, name: str, password: str) -> None: ...
    def delete_user(self, name: str) -> None: ...

    # the library
    def songs(self, offset: int, size: int) -> list[Song] | None: ...
    def find_song(self, *, artist: str, title: str, album: str | None,
                  relative_path: str | None, size: int | None) -> str | None: ...
    def get_song(self, song_id: str) -> Song | None: ...
    def artists(self) -> list[Artist] | None: ...
    def stream(self, song_id: str, range_header: str | None, *,
               max_bit_rate: int | None = None, fmt: str | None = None) -> Upstream | None: ...
    def cover(self, cover_id: str, size: int | None) -> tuple[bytes, str] | None: ...
    def scan(self, *, full: bool = False) -> bool: ...
    def scan_status(self) -> ScanStatus | None: ...
    def real_paths(self, song_ids: list[str]) -> dict[str, str]: ...

    # what the front door may pass to other players (sections A and C)
    def player_paths(self) -> PlayerPaths: ...   # /rest, /jellyfin, the web page
```

Today's classes map one-to-one: `NavidromeClient` is library, media and scan (`navidrome.py:27`); `NavidromeVerifier` is identity (`auth.py:75`); `NavidromeAdmin` is accounts and paths (`navidrome_admin.py:54`). A capability set (can create users, speaks Subsonic, has a Jellyfin API, has lyrics) lets the add-on manifest, `GET info` and the pages say what the attached server can do instead of failing at the first missing call.

### What Jellyfin and Plex offer

| | Jellyfin | Plex |
|---|---|---|
| Licence | GPL-2.0, free software (`https://github.com/jellyfin/jellyfin`, read 22 Dec 2026) | Proprietary (Jellyfin's README calls Plex proprietary, same page, 22 Dec 2026) |
| Money | "no premium licenses or features" (same README) | Plex Pass and Remote Watch Pass exist; Plexamp is free but many music features need Plex Pass (`https://www.plex.tv/plexamp/`, `https://www.plex.tv/plex-pass/`, read 22 Dec 2026) |
| Identity | Local users with passwords, administrators, API keys (`/Users/AuthenticateByName`, `MediaBrowser` header; described in `https://www.navidrome.org/docs/developers/jellyfin-api/`, read 22 Dec 2026) | Plex account; server token `X-Plex-Token`; a plex.tv token for discovery and claiming (`https://plexapi.dev/authentication.md`, read 22 Dec 2026) |
| API | Documented OpenAPI at `https://api.jellyfin.org` (linked by Jellyfin's docs, 22 Dec 2026); an official Kotlin SDK exists | Documented at `https://developer.plex.tv/` and community OpenAPI at `https://plexapi.dev/` (both read 22 Dec 2026) |
| Library, stream, cover, scan | Yes: `/Items`, `/Audio/{id}/universal` and `/stream`, `/Items/{id}/Images/...`, `/Library/Refresh` (as described in Navidrome's page, 4 Dec 2026) | Library sections, metadata, transcode decisions and timeline are documented; a direct music stream endpoint was not verified from the pages read |
| Lyrics | `/Audio/{id}/Lyrics` (Navidrome's page, 4 Dec 2026) | A Plex Pass feature in Plexamp (`plex.tv/plexamp`, 22 Dec 2026); API support not verified |
| What it forbids | Nothing for Encore's use; it is a separate process, so GPL-2.0 does not mix with Encore's GPL-3.0-or-later (`README.md:48`, `https://github.com/jellyfin/jellyfin`) as long as no code is copied | Encore cannot be the identity provider, cannot create or reset Plex accounts, and cannot ship or modify the server |

The licensing point is a design rule: talk to Jellyfin over HTTP and never copy its code into Encore (GPL-2.0 and GPL-3.0-or-later are not compatible for that).

### Work in pull-request slices

1. **B1 (M): the interface and the Navidrome adapter.** Extract `MusicBackend`, `MusicPeople`, `MusicMedia`, `MusicScan`, `MusicPaths` and implement them with today's Navidrome classes. No visible change; the whole existing server test suite must pass unchanged.
2. **B2 (S): neutral names.** Add `music_server_song_id` and `musicServerSongId` beside `navidrome_song_id`/`navidromeSongId` (the API writes the old name at `refs.py:155` and the app reads it), migrate the data, keep both in the API for one version, then retire the old. Same for `person.navidrome_user`. This is the owner's "no easy choice that costs the future" rule; it is small only if done now.
3. **B3 (L): the Jellyfin adapter.** Identity (password check and admin), people (create/reset/delete), library (`/Items`, `/Artists`), media (universal stream, images), scan (`/Library/Refresh`, scheduled tasks), real paths (the item's own path), lyrics. Integration tests against a Jellyfin container.
4. **B4 (M): attach a Jellyfin you already run.** The *Yours* add-on with a server kind, the wizard page, health, no Navidrome container, and a backup sentence (Encore backs up its own database; the attached server keeps its own).
5. **B5 (M): what players do on a Jellyfin backend.** There is no `/rest` upstream. Either Jellyfin's own clients talk to Jellyfin directly, or Encore proxies `/jellyfin` behind its door (section C). Decide before the walk.
6. **B6 (M): walk the P2 journeys on Jellyfin**, update `docs/04`, `docs/17`, `docs/18`, `docs/21`, `docs/35` and the add-on manifest.
7. **B7 (L, later): Plex, or a written no.** A read-only *Yours* adapter (browse, stream, cover) is possible with a token; a full backend is not, because Encore's people are Plex accounts.

Jellyfin is six slices, roughly 13 to 18 working days before the walk (S is up to a day, M is 2-3, L is 4-5, `docs/README.md:77`). Plex is a separate decision that should not be bundled with it.

---

## C. Jellyfin or Plex client apps talking to Encore

### Jellyfin clients

A Jellyfin music client asks for a login (`/Users/AuthenticateByName`), the libraries (`/UserViews`), items (`/Items`), images, audio (`/Audio/{id}/universal` or `/stream`), lyrics, playback reports (`/Sessions/Playing*`), favourites, playlists and a WebSocket. Navidrome's Jellyfin API page describes every one of those with the exact endpoints it implements, and says its tested clients are **Finamp, Jellify and Feishin** (`https://www.navidrome.org/docs/developers/jellyfin-api/`, `.../usage/features/jellyfin/`, read 22 Dec 2026, last modified 4 Dec 2026). Jellyfin's own client list covers Android, iOS, Android TV, Roku, WebOS, Tizen, Xbox, Kodi and desktop (`https://jellyfin.org/downloads/clients`, read 22 Dec 2026).

So "Encore pretends to be a Jellyfin server" is **feasible**, and the cheapest version is not to write it: the music server already has it behind `Jellyfin.Enabled` (off by default, `/jellyfin`). Encore could expose that path through its gateway behind the same app-password door as section A. That is a small-to-medium gateway change, not a new server.

But: it is **not REQ-CLT-07**, which is about OpenSubsonic. It would need its own requirement and a decision; it inherits the same limits (no Encore likes, Jam, imports or downloads); it is experimental and may change; and the pinned Navidrome 0.64.2 may not have this feature at all (`Jellyfin.Enabled` is described in the current documentation, whose examples are 0.65.0). It is also redundant if Encore's backend becomes Jellyfin (section B): then Jellyfin clients can talk to Jellyfin itself.

### Plex clients

Plex apps do not just talk to a server address. They sign in to a Plex account, discover servers through plex.tv, and receive a token (`https://plexapi.dev/authentication.md`, read 22 Dec 2026). Plexamp expects a Plex Media Server and offers some features only with Plex Pass (`https://www.plex.tv/plexamp/`, read 22 Dec 2026). To serve Plex clients, Encore would have to be a Plex server registered to a Plex account - effectively impersonating Plex's cloud - with a proprietary protocol and no licence to do so. **Not feasible, and not worth it.** The same apps already reach the library through their own Plex server; Encore is beside Plex, not instead.

### Recommendation

Do nothing for Plex clients. For Jellyfin clients: do the OpenSubsonic door first (REQ-CLT-07; it serves the largest set of apps across every platform). If Jellyfin clients are still wanted afterwards, add a separate requirement for exposing the music server's Jellyfin API through the same guarded door, and only then decide. Never expose the music server's own page (P3-34).

---

## Where this touches the baseline and the tasks

* **REQ-CLT-07** stays COULD/PROPOSAL/DRAFT; this report adds evidence and exact gaps, and changes no requirement.
* **P3-11** stays "an existing Navidrome". Jellyfin and Plex would be new board items after it, not a redefinition of it.
* **P3-05's "try beside an existing setup"** (`docs/tasks/P3-one-server-and-install.md:59-67`) is satisfied today by running beside Plex/Jellyfin with its own Navidrome. Attaching instead is section B.
* **P2-20** is the blocker for ever closing `/rest` to third-party apps, because the Encore app still uses it (`docs/tasks/P2-songs-as-references.md:675-697`).
* **P4-04** (the higher-quality source as an add-on) keeps its own switch and manifest entry; nothing here adds a second switch or changes its states.
* **D-77** holds: this is a proposal, not an approved requirement, and no code changed.

## Sources

Web pages, all read on 22 Dec 2026 (a date in brackets is the page's own last-modified date where it shows one, else the day it was read):

* `https://opensubsonic.netlify.app/` and `https://opensubsonic.netlify.app/docs` - OpenSubsonic API and extensions [12 Nov 2026].
* `https://www.subsonic.org/pages/api.jsp` - Subsonic API 1.16.1; `https://www.subsonic.org/pages/apps.jsp` - the app gallery.
* `https://www.navidrome.org/docs/developers/subsonic-api/` - Navidrome's Subsonic/OpenSubsonic support [3 Dec 2026].
* `https://www.navidrome.org/docs/developers/jellyfin-api/` and `https://www.navidrome.org/docs/usage/features/jellyfin/` - Navidrome's Jellyfin API and the clients it tests [4 Dec 2026].
* `https://www.navidrome.org/apps/` - 149 apps [22 Dec 2026].
* `https://jellyfin.org/docs/general/clients/`, `https://jellyfin.org/downloads/clients`, `https://github.com/jellyfin/jellyfin`, `https://api.jellyfin.org` - Jellyfin's docs, clients, GPL-2.0 licence and API reference.
* `https://developer.plex.tv/`, `https://plexapi.dev/authentication.md`, `https://www.plex.tv/plexamp/`, `https://www.plex.tv/plex-pass/` - Plex's API, token model, Plexamp and Plex Pass.

## What I could not verify

* **No app was run.** Which Subsonic/OpenSubsonic clients actually work through Encore, and which break, is from the code and API documentation, not a walk with a phone.
* **The pinned Navidrome 0.64.2.** Its exact OpenSubsonic extension list, and whether it has the Jellyfin API, are from the current (0.65.0) documentation, not from the pinned server.
* **Jellyfin's API reference.** `api.jellyfin.org` could not be rendered from this machine (it is a JavaScript page). Endpoint names come from Navidrome's Jellyfin API page, which links each one to `api.jellyfin.org`.
* **Plex's music API.** Whether Plex serves lyrics or original music files through its public API was not verified; the pages read document library, metadata, transcode decisions and timeline.
* **No Jellyfin or Plex server was installed or tested**, so everything in sections B and C about them is from documentation and API pages, not from a running server.
