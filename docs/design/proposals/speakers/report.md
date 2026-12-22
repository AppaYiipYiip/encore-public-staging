# Speakers, voice and alarms: research and proposal

Read 22 Dec 2026. Research and design only; nothing here is built. Web search was refused in this session (no credit), so every outside claim below was read on the official page linked beside it when that page could be fetched; claims I could not check are marked **remembered, not checked**.

**Parked (the owner, 22 Dec 2026): a one-day idea, not to be worked on now.** It is a nice extra, not a need: do not build it unless it can be as good as the alarm the friend already has. Nothing below is planned work.

## One screen

* **The friend's alarm is not a "last liked" feature.** A smart speaker's alarm plays a sound, a station, or a song/playlist from a music service the platform has integrated. If the alarm points at **Liked Songs**, and that list is newest-first, the first song heard is the last one liked. No platform has an alarm that asks a service for "her newest like".
* **No self-hosted service can be an alarm source today.** Alexa's music alarms belong to the Music Skill API, which is invitation-only. (Lead's note: an older Amazon blog post announced self-service for US skills; which is current was not settled. The advice below does not depend on it.) Google's Clock app offers songs only from YouTube Music, Pandora, Spotify and Calm. Apple's alarm uses Apple's sounds and Apple Music (page not readable; remembered).
* **The only route that can wake her with her last liked song from Encore is Encore's own alarm on the Android phone**, through the phone or a paired Bluetooth speaker. No partner, no central service, and it works with the server down when the song is downloaded. Recommended first.
* **"Alexa, play X on Encore" is possible only as a skill.** A private skill per Host is a long console project, not a Host setting. One public skill for thousands of servers needs a central service this project will not run. The Music Skill API is partner-only and cannot carry YouTube audio.
* **Without voice:** Bluetooth to an Echo works today with no code. The app already shows the current output and opens Android's own switcher (`app/lib/features/player/output_row.dart:94-119`, `app/android/app/src/main/kotlin/app/encore/player/MainActivity.kt:240-265`); it speaks no casting protocol.
* **Through other software:** Music Assistant's OpenSubsonic provider passes Encore's `/rest` gateway (every call it makes is a plain `/rest` call), but from the internet it must use token sign-in, and playlist edits it makes are not read back by Encore v1.

---

## 1. The friend's alarm: what is really set up

### Alexa

An alarm is an Echo feature, set in the Alexa app or by voice. A **music alarm** is an alarm whose sound is a song, station or playlist from an integrated music service. Amazon's Music Skill API page says a music skill can "integrate your service with Alexa features like music alarms, multi-room music, and more" ([Amazon: Understand the Music Skill API](https://developer.amazon.com/en-US/docs/alexa/music-skills/understand-the-music-skill-api.html), last updated 10 Sep 2024).

There is no "last liked" alarm. The likely explanation is that the alarm plays a list: if it is Spotify's Liked Songs, and that list is newest-first, the newest like plays first (Spotify's ordering is **remembered, not checked**). Another possibility is a routine that plays a playlist. Which one her Echo does cannot be known without her setup.

**Can a service that is not a partner be the source?** No.

* A custom skill plays audio only while it is invoked (AudioPlayer, [interface reference](https://developer.amazon.com/en-US/docs/alexa/custom-skills/audioplayer-interface-reference.html), last updated 6 Sep 2024). It can set **reminders** that Alexa speaks ([Reminders overview](https://developer.amazon.com/en-US/docs/alexa/smapi/alexa-reminders-overview.html), last updated 30 Oct 2025), not music alarms.
* A music skill can be an alarm source, but only an Amazon-invited partner can publish one (section 3).
* A scheduled **routine** can call a custom task of a skill ([custom tasks in routines](https://developer.amazon.com/en-US/docs/alexa/custom-skills/integrate-custom-task-with-alexa-routines.html), read 22 Dec 2026, beta). That is a timed action, not an alarm (no snooze, no ringing over silence); whether the routine action may start AudioPlayer playback was not checked.

### Google (Nest Hub, phone Clock, Samsung Clock)

On a Pixel or Android phone, the Clock app's alarm sound can be a device sound, your own file, or **"a song from YouTube Music, Pandora, Spotify, or Calm"** ([Google: set, cancel or snooze alarms](https://support.google.com/pixelphone/answer/2840926), read 22 Dec 2026). There is no "last liked" option; you pick a song or list, and it plays from its start (or shuffle). The same model applies to a Nest Hub with music services linked in the Google Home app (**remembered, not checked**; no page was read). Samsung Clock was **not checked**; in any case there is no public way for an app to register itself as an alarm-source provider, so a self-hosted service cannot be one.

### Apple

On iPhone the alarm sound can be an Apple sound or a song from the Apple Music library; a HomePod alarm plays Apple Music (**remembered, not checked**). I found the official guide page ([Set an alarm](https://support.apple.com/guide/iphone/set-an-alarm-iph2909d3a74/ios)) but its text is loaded dynamically and could not be read. No third-party music service can register as an alarm source on iOS.

**Conclusion.** The same experience is not available from Encore on any of the three speakers. The reproducible version is route 2 below.

---

## 2. Encore's own alarm on the Android phone (recommended)

### What it does

The person sets an alarm in Encore (a time, then days). At that time the phone plays the **newest liked song**, not the top of a playlist.

* **Newest liked:** the first row of the local liked list, which is already ordered by `starred_at_ms` newest first (`app/lib/data/repos/library_repository.dart:450-456`; exposed as `likedTracksProvider` at `app/lib/features/providers.dart:202-203`). The list is synced, so the choice is right even offline.
* **Offline and server down:** playback uses a downloaded copy first and only then a stream (`app/lib/playback/source_resolver.dart:7,30-31,74-89`; the copy is found by `downloads_repository.localPathFor`, `app/lib/data/repos/downloads_repository.dart:787-792`). The alarm never needs the server to fire.
* **If the song is not downloaded:** stream it when the server is reachable. If not, try the next liked song that *is* downloaded. If none is, play a bundled alarm tone and show one sentence ("Your newest liked song is not on this phone. Connect, or download Liked Songs."). An alarm must always ring.
* **Fade-in:** start quiet and rise over about 30 s. Reuse `AudioBackend.setVolume` (`app/lib/playback/audio_backend.dart:108-109`) and the fade code already used at the end of a song (`app/lib/playback/playback_engine.dart:391,1297-1326`).
* **Alarm sound, not music sound:** a session with the alarm usage, so it uses the phone's alarm volume and is allowed through Do Not Disturb's default "alarms" setting. Today the app declares itself a music player (`app/lib/app/bootstrap.dart:97-100`), which is right for songs and wrong for an alarm.
* **Snooze and stop:** actions in the notification (10 minutes, or 5/10/15), a "Stop" that ends the sound, and an alarm screen with the cover, the title, "Liked yesterday" and "Open in Encore".
* **Bluetooth speaker:** a connected Bluetooth speaker is simply one output of the phone. Whether the *alarm* stream goes there is the phone's decision and differs by maker. The app can show where it will play with the same output service it has (`app/lib/app/audio_output.dart:55-63`; `MainActivity.kt:70-86`), but must not promise it; this needs a real walk.

### Android 12 to 16: the exact-alarm permission

* Android 12 introduced `SCHEDULE_EXACT_ALARM`. Check `canScheduleExactAlarms()`, ask with `ACTION_REQUEST_SCHEDULE_EXACT_ALARM`, and listen for `ACTION_SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED` ([Android: schedule alarms](https://developer.android.com/develop/background-work/services/alarms/schedule), last updated 16 Dec 2026).
* From **Android 14**, the permission is **denied by default** for newly installed apps targeting Android 13+; without it `setExact()`, `setExactAndAllowWhileIdle()` and `setAlarmClock()` throw ([Android 14: exact alarms denied by default](https://developer.android.com/about/versions/14/changes/schedule-exact-alarms), last updated 3 Mar 2026).
* Do **not** declare `USE_EXACT_ALARM`: it is for calendar and alarm-clock apps and is checked against store policy (same page). Encore is a music app with an alarm; it asks the person instead.
* Use `setAlarmClock()` for an alarm the person set: the system shows it as an alarm clock and delivers it through Doze.
* `POST_NOTIFICATIONS` (Android 13+) is already declared (`app/android/app/src/main/AndroidManifest.xml:16`) and asked for (`app/lib/app/notifications.dart:80-91`).
* `USE_FULL_SCREEN_INTENT` lets the alarm screen show over the lock screen; on Android 14+ it can be refused. The fallback is a heads-up notification with Snooze/Stop ([time-sensitive notifications](https://developer.android.com/develop/ui/views/notifications/time-sensitive), last updated 16 Dec 2026).
* The media foreground service is already declared (`AndroidManifest.xml:10-11,98-105`; [service types](https://developer.android.com/develop/background-work/services/fgs/service-types), last updated 16 Dec 2026), and an exact alarm is one of the cases where it may start from the background ([background start restrictions](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start), last updated 16 Dec 2026).
* Re-arm after a reboot with a boot receiver that only reschedules, never plays. Android 15 tightened starting some service types from boot (**remembered, not checked**).
* Some phone makers' battery savers still delay background work. `setAlarmClock()` is the strongest request; ask for "unrestricted" only after a walk shows it is needed.
* Android 16: I found no alarm-specific change on the all-apps behaviour page (checked 22 Dec 2026).

### What only the owner can test

The alarm overnight on his phone (accuracy, Doze, the lock screen, Do Not Disturb, alarm volume), the sound through an Echo used as a Bluetooth speaker, and his phone maker's battery settings. An emulator cannot prove any of these.

### Slices (PR-sized)

1. **M - wake and ring.** One alarm stored on the phone, the exact-alarm permission flow with a plain explanation when refused, an alarm receiver and boot re-arm, a notification with Snooze/Stop, and a bundled tone. This proves the wake path on a real phone before any song is involved.
2. **M - the newest liked song.** Resolve it from the local list; play the downloaded copy or stream; fade-in; the alarm audio session; the fallbacks (next downloaded liked song, then tone) with one sentence.
3. **S - alarm settings.** Repeat days, several alarms, snooze length, and what plays (newest liked, Liked Songs in order, one chosen song).
4. **S - the alarm's screen.** Cover, title, "Liked <when>", Open Encore, and the output line; the full-screen intent with the notification fallback.
5. **S, mostly a walk.** Bluetooth speaker routing, the phone maker's battery page, and the "not downloaded" journey.

---

## 3. "Alexa, play X on Encore" and what is allowed

### The real ways today

| Way | Who may use it | What a person says | Limit |
|---|---|---|---|
| Custom skill with AudioPlayer | Any free Amazon developer account; test privately or publish after certification | "Alexa, ask *Encore* to play *Dire Straits*", or "Alexa, open *Encore*" | Needs an HTTPS endpoint with a certificate that checks Alexa's request signature ([AudioPlayer](https://developer.amazon.com/en-US/docs/alexa/custom-skills/audioplayer-interface-reference.html), 6 Sep 2024) |
| Music Skill API | Amazon-invited music partners, then certification | "Alexa, play *Dire Straits* on *Encore*" | Invitation, US public distribution, catalog metadata, permission to stream ([Music Skill API](https://developer.amazon.com/en-US/docs/alexa/music-skills/understand-the-music-skill-api.html), 10 Sep 2024) |
| Name-free interaction | The NFI toolkit: only Alexa Smart Properties hidden skills, not Skill Store skills | "Alexa, play *Dire Straits*" (no skill name) | Preview; the skill must already be published with a good record; routing takes up to eight weeks ([name-free interaction](https://developer.amazon.com/en-US/docs/alexa/custom-skills/understand-name-free-interaction-for-custom-skills.html), last updated 28 Nov 2023) |
| Account linking | Any custom skill that needs the person's account | (a one-time sign-in in the Alexa app) | OAuth 2.0 authorization-code grant, HTTPS on port 443, a mobile-friendly login page, the redirect carrying `state` and `code` ([account-linking requirements](https://developer.amazon.com/en-US/docs/alexa/account-linking/requirements-account-linking.html), read 22 Dec 2026) |

Name-free "Alexa, play X" cannot be counted on by a normal skill. A person can always use the invocation name.

### Certification and terms (including YouTube audio)

A public custom skill must pass certification and Amazon's policy: it may not infringe third-party intellectual property, and permission must be shown when asked ([policy requirements](https://developer.amazon.com/en-US/docs/alexa/custom-skills/policy-requirements-for-an-alexa-skill.html), last updated 1 May 2024). A music skill additionally needs "permission to stream the content that your skill or service makes available to users" (Music Skill API page, 10 Sep 2024).

Encore plays two kinds of audio: the Host's library, and audio fetched from YouTube. For YouTube audio there is no permission to give: `docs/25-licences-and-third-party-terms.md:40` records that YouTube's Terms do not allow downloading except through YouTube's own features (marked "verify the current text"; I could not read YouTube's Terms page - it is script-rendered). Amazon's requirement cannot be met for that audio, so a music skill for Encore could only offer the library, and would still need Amazon's invitation and a weekly catalog upload.

### Can one published skill serve thousands of home servers without a service of ours?

**No.** A skill has one endpoint address, and every user's requests go there. To reach a thousand different home servers, that endpoint must know which server belongs to which account: a directory or relay, which is a central service run by us, holding server addresses (forbidden), with 24/7 cost and privacy exposure. The audio could still stream from each Host's server directly, but the control path would be ours.

The only self-hosted alternative is **one private skill per Host**, pointed at their own HTTPS address. That is many skills, not one.

### Could a Host set up a private skill?

Technically yes. The steps: an Amazon developer account; a custom skill in the Alexa developer console; an invocation name and intents; the endpoint set to the Host's HTTPS address (Tailscale Funnel gives one) with signature checking; optional account linking; build; enable it on the Echo of the same Amazon account (the tester's email must match the device's account: [beta testing](https://developer.amazon.com/en-US/docs/alexa/custom-skills/skills-beta-testing-for-alexa-skills.html), last updated 30 Oct 2025).

Is it realistic for a non-programmer? **No.** Music Assistant's enthusiast Alexa support lists what even that takes: a second piece of software, your own web address with a valid certificate, an Amazon developer account, Amazon credentials plus two-factor codes, and a skill created in the console over HTTPS 443 ([Music Assistant: Alexa](https://music-assistant.io/player-support/alexa/), fetched 22 Dec 2026). That is a tinkerer's weekend before Encore's own service exists.

---

## 4. Without any voice work

### Bluetooth to an Echo (works today)

**Remembered, not checked** (no official help page was readable): say "Alexa, pair" (or in the Alexa app: Devices, the Echo, Bluetooth, Pair a New Device); pair the Echo in the phone's Bluetooth settings; say "Alexa, switch to Bluetooth" if it does not switch by itself; play in Encore. The Echo becomes the phone's speaker for everything, and "Alexa, disconnect Bluetooth" ends it. No Encore code is needed: the output row already names the Bluetooth device (`app/lib/app/audio_output.dart:10`; `MainActivity.kt:74-82`).

### Picking a speaker inside the app

Today: the output chip opens Encore's Devices sheet, which has "This phone" and Android's own switcher; "Your other devices" is a disabled placeholder for P4-07 (`app/lib/features/player/output_row.dart:62-140`; `MainActivity.kt:240-265`).

| Route | What it needs | Cost or prohibition |
|---|---|---|
| Alexa / Echo | A skill or Bluetooth; there is no open local protocol | Music Assistant says it plainly: "Amazon does not let anything play to an Echo the way it lets you play to a Chromecast or a Sonos" ([MA Alexa](https://music-assistant.io/player-support/alexa/), fetched 22 Dec 2026) |
| Google Cast | The Cast SDK in the app; the Default Media Receiver needs no receiver app of our own ([Cast overview](https://developers.google.com/cast/docs/overview), last updated 18 Sep 2024) | Free SDK, but Google Play services on the phone, a Google dependency in the app, and the speaker must reach a signed media URL |
| Sonos | Sonos' official music/control APIs are a partner programme; local UPnP control is unofficial | **Remembered, not checked** (the Sonos developer page is script-rendered): no official self-host route, and local control can break |
| DLNA / UPnP | The app becomes a control point; the speaker fetches the URL | Free and open, but Music Assistant warns that implementations are so inconsistent that "some players will work great and others will simply not work at all" ([MA DLNA](https://music-assistant.io/player-support/dlna/), fetched 22 Dec 2026) |
| AirPlay | Apple's protocol and MFi licensing; HomePod and Apple devices receive it | **Remembered, not checked** (the Apple AirPlay page is script-rendered): an Android sender is not sanctioned, and MFi is not bought (D-86) |

Nothing in this table is bought, and no route exposes the Host's address.

---

## 5. Through software a self-hoster already runs

* **Home Assistant.** There is no official Subsonic integration (its page answers 404, checked 22 Dec 2026). Home Assistant does have Cast, Sonos, DLNA, Alexa and Music Assistant integrations (pages exist; checked 22 Dec 2026). The HA Music Assistant integration connects HA to an MA server, and MA players appear as `media_player` entities ([HA: Music Assistant](https://www.home-assistant.io/integrations/music_assistant/), read 22 Dec 2026).
* **Music Assistant.** Its Subsonic provider supports OpenSubsonic servers and is "tested against Gonic and Navidrome but should work with any implementation" ([MA: Subsonic](https://music-assistant.io/music-providers/subsonic/), fetched 22 Dec 2026). It signs in with a username and password, an API token, or "legacy auth" (same page); the code defaults legacy auth off, so it uses the token login (`u`, `t`, `s`) ([MA OpenSubsonic provider source](https://github.com/music-assistant/server/blob/dev/music_assistant/providers/opensubsonic/sonic_provider.py), read 22 Dec 2026, lines 205-214).
* **Against Encore's gateway.** The gateway passes every `/rest/<name>` call to the music server (`server/encore_server/encore_server/gateway.py:61-63,213-249`). MA's provider calls only `/rest` names: ping, getOpenSubsonicExtensions, getArtists, getAlbumList, getAlbum, getArtist, getSong, search, getCoverArt, getStreamUrl, getStarred, star/unstar, getPlaylists, getPlaylist, create/updatePlaylist, getLyrics, getLyricsBySongId, getBookmarks, create/deleteBookmark, getInternetRadioStations, getPodcasts, getNewestPodcasts, getPodcastEpisode, getTopSongs, getSimilarSongs, getSonicSimilarTracks (same source, read 22 Dec 2026).
* **What we do not pass:** nothing by path. What is refused: from the internet, a plain password (`p=` or `p=enc:`) or an API key - only the token login (`server/encore_server/encore_server/routes/common.py:218-238`; `docs/21-security-privacy-and-roles.md:41`); multipart form bodies (`gateway.py:94-104`); and the music server's own web page and `/api` (`gateway.py:163-177`), which MA does not use. MA with username and password and legacy auth off satisfies the token rule.
* **What the music server does not implement** is Navidrome's answer, not the gateway's: MA probes podcasts and turns them off if unsupported (`sonic_provider.py:245-255`), and uses lyrics and sonic similarity only when the extension list announces them (`:228-237`). Bookmarks, radio and similar songs depend on the server. The core library and playback calls are the ones the Encore app already uses through this gateway (`app/lib/data/api/opensubsonic/opensubsonic_client.dart`; `docs/requirements/td-plr.html` for getLyricsBySongId).
* **One warning.** MA creates and updates playlists through `/rest`. Those edits land in Navidrome, and Encore v1 does not read edits made in other apps back (`docs/04-architecture.md:94`); stars are mirrored, playlists can drift.
* **Others.** Any Subsonic/OpenSubsonic player (Symfonium, Feishin, DSub) can use `/rest` today by accident. That is exactly the OpenSubsonic door of REQ-CLT-07 and decision A-5: a documented extra, off by default, after the first Android release, through Encore's own signed-in door (`docs/requirements/req-clt.html`, decided 10 Dec 2026). Android Auto and car media already go through the app's media session (`app/lib/playback/encore_audio_handler.dart:475-485`; `app/lib/playback/library_browser.dart:45`).

---

## 6. Recommendation

**First: Encore's own alarm on the phone** (section 2; slices 1 to 5, about two to three M plus three S). It is the only route that can play the newest liked song from Encore, works with any Bluetooth speaker, needs no partner or central service, and keeps working when the server is down. Only the owner can test it overnight.

**Second: what already works.** Walk and document Bluetooth to a speaker (no code), then make the OpenSubsonic door official: it already passes Music Assistant's calls through `/rest`; write down the login rule, add a Host switch, and test MA against a real Encore server. This gives speakers through software people already run, with no casting stack of our own.

**Never:** a public Alexa skill that relays to Hosts' servers (a central service, stored addresses, certification, and no rights for YouTube audio); Alexa music alarms (partner-only); AirPlay from Android (Apple licensing); an official Sonos integration (partner programme).

**Not now:** a Google Cast sender (only helps Cast speakers, adds Google to the app); a DLNA control point (free but inconsistent). Keep both as later COULD items behind a decision, like A-5.

## What I could not check

* Web search was refused (payment), so I fetched official pages directly; the pages that are script-rendered could not be read.
* Remembered only: Echo Bluetooth steps, the consumer music-alarm screens, Spotify's Liked Songs ordering, Nest Hub and HomePod alarms, Samsung Clock, Sonos' local control and Apple's AirPlay licensing. Each is marked above.
* The YouTube Terms page could not be read; Encore's own record of them is `docs/25` line 40.
