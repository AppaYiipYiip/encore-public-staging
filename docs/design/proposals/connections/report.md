# Connections: what else Encore could connect to

> **In short.** The ideas that fit Encore's rules, ranked. Every one is checked against the same rules: nothing needs buying or a paid account, a phone talks only to its own Encore server (outside services are called by the server, ADR-R38), no network address of a visitor or phone is stored, no 30-second previews, and distribution is GitHub only. Each entry says what already exists or is planned, the evidence (a page read on 22 Dec 2026, or "from memory, not checked"), what Encore would need, a rough size (small / medium / large) and the risks.

## Ranked top 5, and why

| # | Idea | Size | Why it ranks here |
|---|------|------|-------------------|
| 1 | **Home Assistant bridge** | Medium | One connection gives lights, routines, calendar, notifications and alerts, because Home Assistant already drives the house. Free and self-hosted, and everything runs on the server, so the thin-client rule holds. |
| 2 | **Scrobbling to ListenBrainz (and Last.fm)** | Medium | Already a wanted proposal (N-03), the server already records plays, and both services are free. It needs an opt-in and a token, nothing else. |
| 3 | **Android Auto** | Small to finish | Already planned (P4-12) and half built, and the car is where people actually listen. Ranked third because its distribution risk is real, not because it is less wanted. |
| 4 | **Discord "now playing" message** | Small | Cheap and social, and the version that fits the rules (a server webhook) is small. True Rich Presence would break the thin-client rule, so only the message is proposed. |
| 5 | **App shortcuts and a documented intent set (Tasker and the like)** | Small | No outside service at all: it makes the app a building block for the person's own automation. Ranked fifth because every exported intent is also a security door. |

## What already exists or is planned

| Idea | Today |
|------|-------|
| Android Auto and cars | **Planned and partly built.** P4-12 is on the board (Now); the browse tree and voice search are in the app; REQ-CLT-12 is PARTIAL; never tried in a car or Google's desktop head unit. |
| Scrobbling (ListenBrainz / Last.fm) | **Proposed only.** N-03, on Later; nothing built. |
| Host alerts (e-mail, webhook or ntfy) | **Proposed only.** N-04, on Later. |
| Casting to other speakers (Chromecast, Sonos, AirPlay) | **Planned.** P6-07, on Later. |
| A door for other players (OpenSubsonic) | **Decided.** A-5: off by default, after the first Android release. |
| Sleep timer | **Built** (PB-28): fades over 10 s, then pauses; "end of song" waits for the song. |
| Jam and friends across servers | **Planned.** P4-09 and P4-10. |
| Voice | Android's own request is half built; Alexa and Siri are decided no for now (A-6). |
| Discord, Home Assistant as an integration, Music Assistant, watches, Tasker, smart lights, calendar, game consoles | **Nothing.** Only mentioned in research or reviews. |

## The ideas

### 1. Home Assistant

- **What the person gets:** the lights, scenes, notifications and routines of the house react to the music, because Home Assistant already runs them.
- **Evidence:** [Home Assistant's REST API](https://developers.home-assistant.io/docs/api/rest/), read 22 Dec 2026: it has endpoints to read states, call actions, fire events, render templates and read calendars, authenticated with a long-lived access token. [Music Assistant](https://music-assistant.io/), read 22 Dec 2026, shows Home Assistant as a player and automation hub.
- **What Encore would need:** an add-on (`docs/35`) holding Home Assistant's address and token. Encore sends a few events (now playing, paused, a Jam started) to Home Assistant, and Home Assistant calls a small token-protected Encore endpoint for play, pause and next. Both directions are server-side, so a browser client would get the same.
- **Size:** medium.
- **Risks:** the token is a secret and must be stored like one. Home Assistant stays in the house - never the public address. Encore sends what is playing, never who listened. Home Assistant being down must never slow playback.

### 2. Scrobbling to ListenBrainz or Last.fm

- **What the person gets:** the listening history in a service they choose, which also makes their suggestions there better.
- **Evidence:** [the ListenBrainz API](https://listenbrainz.readthedocs.io/en/latest/users/api/), read 22 Dec 2026: a user token in the `Authorization` header, at most one call per second, and a real User-Agent is required. Last.fm's API page would not load today: **from memory, not checked** (a free API key and account, requests signed with it).
- **What Encore would need:** a server add-on with a per-person token kept as a secret, a queue for when the service is down or refuses, and an opt-in switch per person. The plays already exist on the server (`POST plays`, `play_event`).
- **Size:** medium (N-03).
- **Risks:** listening history leaves the house - opt-in, per person, said in plain words. Free accounts only. Rate limits and a token that must never be logged or shown.

### 3. Android Auto (already planned)

- **What the person gets:** browse and play from the car screen, with voice search.
- **Evidence:** the repository: P4-12 (Now), REQ-CLT-12 PARTIAL, the browse tree in `app/lib/playback/library_browser.dart`, and the research note R-76 on Android's car guidelines (at most 4 tabs, about 3 levels, no typing while driving). B-26 carries the distribution risk.
- **What Encore would need:** finish the tree and walk it in a car or with Google's desktop head unit. Android Automotive (a car running Android) uses the same design.
- **Size:** small to verify what is built; medium for all of P4-12.
- **Risks:** Android Auto hides apps that were not installed from the Play Store unless a developer setting is on (B-26) - a real clash with GitHub-only distribution. A car must never ask the driver to read, type or sign in.

### 4. Discord "now playing"

- **What the person gets:** friends on Discord see what they are listening to.
- **Evidence:** [Discord's Rich Presence documentation](https://discord.com/developers/docs/rich-presence/overview), read 22 Dec 2026: presence is set by an app through the Discord Social SDK or the Embedded App SDK - it is not a status a server can set.
- **What Encore would need:** two possible shapes. True Rich Presence needs the phone app to talk to Discord's SDK, which breaks the thin-client rule (the phone would call an outside service). The shape that fits is the server posting a short "Now playing: song - artist" message to a Discord webhook the person creates. Only the webhook shape is recommended.
- **Size:** small for the webhook; large for true presence, and it needs a decision first.
- **Risks:** a webhook address is a secret. What a person listens to becomes public in that channel. Discord rate-limits, and the account is free but required.

### 5. App shortcuts and intents for Tasker and similar automation

- **What the person gets:** start a playlist or control playback from the launcher, a Tasker profile, a button or a car dock.
- **Evidence:** [Android app shortcuts](https://developer.android.com/develop/ui/views/launch/shortcuts), read 22 Dec 2026: static, dynamic and pinned shortcuts are each an intent; most launchers show four. [Tasker's intents guide](https://tasker.joaoapps.com/userguide/en/intents.html), read 22 Dec 2026: Tasker sends arbitrary intents and can receive broadcast intents only.
- **What Encore would need:** a short, documented set of intents and links (open Now playing, play, pause, next, open a playlist), and dynamic shortcuts for recent playlists. No outside service.
- **Size:** small.
- **Risks:** every exported intent is a door for any app on the phone; B-49 already found that the media browser answers any caller with no check. No login token may travel in a link, and nothing may work without being signed in.

### 6. Webhooks for the person running the server

- **What the person gets:** their own script, or Home Assistant, is told when the server is down, the disk is nearly full, YouTube is resting, a Jam starts or the song changes.
- **Evidence:** [Home Assistant's REST API](https://developers.home-assistant.io/docs/api/rest/), read 22 Dec 2026, is a ready receiver (fire an event, call an action). N-04 in the repository already proposes e-mail, a webhook or ntfy for server alerts.
- **What Encore would need:** an add-on with a URL and a secret, a few event types, and retries with a cap. The same events feed the Home Assistant bridge, so build one thing.
- **Size:** small to medium.
- **Risks:** the URL is a secret. What is sent leaves the server: only server and play state, never who listened. A dead receiver must never block the server, and no event may flood.

### 7. Watches (Wear OS)

- **What the person gets:** pause or skip from the wrist.
- **Evidence:** **from memory, not checked** - the Android Wear page did not load today: a watch shows media controls for the phone's playing session, and a standalone watch app would be its own player.
- **What Encore would need:** first, check what the watch already controls with no app. A standalone app is a separate client with its own sign-in and sync - large.
- **Size:** small (the check); large (an app).
- **Risks:** battery cost, a second client to keep in step, and a tiny screen that must still work at font scale 2.0 and with the system navigation.

### 8. Calendar and routines

- **What the person gets:** music that fits the day - quiet before a meeting, a morning list - without opening anything.
- **Evidence:** [Home Assistant's REST API](https://developers.home-assistant.io/docs/api/rest/), read 22 Dec 2026, lists calendar endpoints. Reading Android's own calendar is **from memory, not checked**.
- **What Encore would need:** either the phone's calendar with a permission and a few rules, or - better - Home Assistant's calendar driving it through the Home Assistant bridge. The second keeps the logic out of the phone.
- **Size:** medium.
- **Risks:** a calendar is very personal. Keep it on the phone or in the house, never send it to the server or an outside service, and say what is read.

### 9. Smart lights

- **What the person gets:** a room that dims when a Jam starts or a night playlist goes on.
- **Evidence:** [Philips Hue's developer site](https://developers.meethue.com/), read 22 Dec 2026: an API for the Hue bridge (and a separate Entertainment API for light shows). The bridge is hardware.
- **What Encore would need:** preferably the Home Assistant bridge above, with the light automation living in Home Assistant. A direct Hue add-on only for a house that already owns a bridge - never something that must be bought.
- **Size:** medium through Home Assistant; large for music-reactive lights.
- **Risks:** hardware, Hue's developer terms, and a light show needs a fast stream a home server may not keep up with. Start with one slow effect, not a show.

### 10. Music Assistant

- **What the person gets:** the music in the rest of the house's speakers, played by Music Assistant.
- **Evidence:** [Music Assistant's site](https://music-assistant.io/), read 22 Dec 2026: it unifies music sources and speakers, runs at home, and asks each streaming service for its own account. Encore is not among its sources.
- **What Encore would need:** point Music Assistant at the same music folder (no Encore work, but it loses Encore's knowledge of songs you do not own), or let it read Encore through the OpenSubsonic door once that exists (A-5). A real provider would be Music Assistant's own work.
- **Size:** small (the folder), medium (the OpenSubsonic door, already decided), large (a provider, and not ours).
- **Risks:** two programs scanning and writing one library; Music Assistant expects a Subsonic account; songs Encore does not own are not there.

### 11. Game consoles

- **What the person gets:** nothing worth the cost. Spotify is on PlayStation and Xbox because those companies made deals and run stores.
- **Evidence:** **from memory, not checked.**
- **What Encore would need:** a console app can only come through the console maker's program and store, which contradicts GitHub-only distribution (D-56), and developer kits cost money (D-86: nothing is bought).
- **Size:** not feasible; no work.
- **Risks:** none to take. A console household listens through the TV client (P6-03) or casting (P6-07) instead.

## Already covered elsewhere, so not proposed again

Casting to speakers (P6-07), the OpenSubsonic door for other players (A-5), friends and Jam across servers (P4-09, P4-10), Android Auto (P4-12), the home-screen widget (P4-22), voice (A-6; Android's own request only), and the sleep timer (built).
