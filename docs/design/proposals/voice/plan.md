# Voice on Android: "Hey Google, play X on Encore"

*The design plan for REQ-CLT-05 and REQ-CLT-10. It changes no code. Written on branch `design/voice`, 22 Dec 2026.*

## 1. What is asked

* **REQ-CLT-05** (SHOULD, PROPOSAL): a spoken request for a song, album, artist or playlist by name starts it in Encore, through Encore's own search; "play music on Encore" resumes; a name Encore cannot find is said in one sentence (`docs/requirements/req-clt.html:151` to `:159`).
* **REQ-CLT-10** (COULD, PROPOSAL): the whole dialogue - what plays, what is shown, what is never done (`req-clt.html:193` to `:201`; the table at `:102` to `:114`).
* The media session it rides on is REQ-PLR-12 (`req-plr.html:277`); the search it must reuse is REQ-SRC-01, 02 and 06 (`req-src.html:42`, `:50`, `:82`); the car's tree and voice search is REQ-CLT-12 (`req-clt.html:212`).

The owner's words: "we could also consider the 'alexa play x song ' or idk" (D-79). The advisor decided no assistant beyond Android's for now (A-6, D-88), so Alexa and Siri are out of this plan.

## 2. What the app does today

The route exists, and it works on the phone's own copy:

* Encore declares the media browser service the assistant talks to: `AudioService`, exported, with the `android.media.browse.MediaBrowserService` filter (`app/android/app/src/main/AndroidManifest.xml:98` to `:105`). It accepts every caller (`audio_service-0.18.19/.../AudioService.java:817` to `:821`, in the pub cache).
* The Android side of `audio_service` advertises `ACTION_PLAY_FROM_SEARCH` on the session (`AudioService.java:92`) and forwards `onPlayFromSearch` to Dart (`AudioService.java:932` to `:935`; `AudioServicePlugin.java:691` to `:695`).
* Dart: `EncoreAudioHandler.playFromSearch` (`app/lib/playback/encore_audio_handler.dart:475` to `:485`) asks `_browser.search(query)` and throws the request's `extras` away. It plays `facade.playTracks(request.tracks, ...)` from index 0 (`:480` to `:484`), so the whole match list (up to 30) is queued and the first plays.
* When nothing is found it returns in silence (`encore_audio_handler.dart:479`): no sentence, and what was playing keeps playing.
* `prepareFromSearch` is not overridden: `BaseAudioHandler`'s no-op (`audio_service.dart:3062` to `:3063`) is what runs, so the announcement cannot be used to warm anything.
* The search behind it is `DbLibraryBrowser.search` (`app/lib/playback/library_browser.dart:267` to `:305`): FTS over the phone's mirror of the library (`SearchDao`, `app/lib/data/db/search_dao.dart:84` to `:100`), then an exact artist check by `toLowerCase()` (`library_browser.dart:278` - not the app's fold), then albums, then artists, then `null` (`:304`). It never asks the server.
* The FTS index is `unicode61 remove_diacritics 2` (`app/lib/data/db/app_database.dart:128`), which is **not** the app's one fold; REQ-SRC-06 records that Hindi, Thai, Japanese and Chinese fail because of it (`req-src.html:86`).

So today, a "play from search" for Encore either queues and plays the first local FTS match, or does nothing at all - silently - and it never uses what kind of thing was named.

Measured on the rig emulator (`encore_api36`, build 183 installed, 22 Dec 2026): Encore's session was active (`tag=media-session, package=app.encore.player`) with `actions=3670015` (`0x37FFFF`). That mask contains `ACTION_PLAY_FROM_SEARCH` (2048), `ACTION_PREPARE_FROM_SEARCH` (65536) and `ACTION_SET_SHUFFLE_MODE` (2097152) (the values: `developer.android.com/reference/android/support/v4/media/session/PlaybackStateCompat`, fetched 22 Dec 2026). The session was `PAUSED` on "Blue Static" by Marlow Park.

## 3. How a spoken request reaches a media app now (late December 2026)

| Claim | Source and date | Confirmed? |
|---|---|---|
| A media app is reached through its **media session / media browser service**: the assistant performs transport-control calls, including `playFromSearch`; it does not need App Actions for music. | [Google Assistant and media apps](https://developer.android.com/media/implement/assistant), fetched 22 Dec 2026 | Official, current |
| The `onPlayFromSearch` query and extras are the app's input; extras exist for album, artist, genre, playlist, title (on Android Auto and Automotive OS); an empty query means "play music" and the app should resume or play something. | Same page, fetched 22 Dec 2026; `MediaStore` reference for the extras' names | Official, current |
| If the app supports `ACTION_PREPARE_*`, the assistant calls prepare first, before it speaks its announcement; an app's `PlaybackState` error code and message are reported to the person by the assistant. | Same page, fetched 22 Dec 2026 | Official, current |
| "Some systems require" an activity `intent-filter` for `android.media.action.MEDIA_PLAY_FROM_SEARCH` as legacy support. | Same page, fetched 22 Dec 2026 | Official, current |
| **Gemini** is the assistant in cars (Android Automotive, Android Auto), and the guidance above applies to it when it is the default assistant. | Same page, note, fetched 22 Dec 2026 | Official, for cars |
| On phones, Google Assistant was ended and replaced by Gemini: Assistant support for mobile ended 28 Sep 2026, the switch option was removed, and Android 8 and older plus cars kept Assistant for a while. | [Wikipedia: Google Assistant](https://en.wikipedia.org/wiki/Google_Assistant), last edited 18 Dec 2026, citing [9to5Google, 28 Sep 2026](https://9to5google.com/2026/09/28/google-assistant-gemini-android/) and [Android Police, 29 Sep 2026](https://www.androidpolice.com/the-google-assistant-kill-off-has-arrived/) | **Secondary - not confirmed on an official Google page in this session** |
| **App Actions / `shortcuts.xml`** still exist and are described with Google Assistant; the built-in-intent reference has no music or media intent (the categories are health, travel, communications, productivity, shopping, social, finance, games, food, transportation, common); capabilities are registered by uploading the app to the Play Console. | [App Actions overview](https://developer.android.com/guide/app-actions/overview), [BII reference](https://developer.android.com/reference/app-actions/built-in-intents), fetched 22 Dec 2026 | Official, current (docs still say Assistant) |
| Many App Actions intents were deprecated on 26 Feb 2024; Web inventory and Foreground App Actions were dropped. | [App Actions release notes](https://developer.android.com/develop/devices/assistant/release-notes), fetched 22 Dec 2026 | Official |
| The `PlaybackStateCompat` media constants are deprecated in favour of Media3, but they are the legacy API the system session still speaks. | [PlaybackStateCompat reference](https://developer.android.com/reference/android/support/v4/media/session/PlaybackStateCompat), fetched 22 Dec 2026 | Official |
| `MediaStore.EXTRA_MEDIA_PLAYLIST` is deprecated since API 31. | [MediaStore reference](https://developer.android.com/reference/android/provider/MediaStore), fetched 22 Dec 2026 | Official |
| **Samsung Bixby**: the developer centre is alive (footer "Copyright 2026 Samsung"), but no guide for a music app to receive "play X on <app>" was found. | [bixbydevelopers.com](https://bixbydevelopers.com/), fetched 22 Dec 2026 | **Unconfirmed** |

What follows for Encore: the assistant route is the media session, which the app already has. App Actions is not a route for music (no music intent), and it needs a Play Store listing, which Encore does not have (D-56: GitHub only). The legacy activity intent is a *second* door that is useful for testing and for systems that still send it.

## 4. The design

### 4.1 One request, one resolver

```
assistant ── playFromSearch(query, extras) ──▶ EncoreAudioHandler
                                                   │  adapter: extras → VoiceRequest
                                                   ▼
                                             VoiceResolver ──▶ PlaybackFacade
                                                   │
                                                   └──▶ outcome: played / one sentence
```

* **`VoiceRequest`** is assistant-neutral: the raw `query`, an optional `title`, `artist`, `album`, `playlist`, `genre`, a `focus` (song, artist, album, playlist, genre, unknown) and `shuffle`. The Android adapter (`fromPlayFromSearch`) is the only place that knows `MediaStore.EXTRA_MEDIA_*` keys. A later Alexa or Siri adapter fills the same model; the server's "play X on a device" request (D-58 rule 5) is the same shape.
* **`VoiceResolver`** is a plain Dart class, no widgets: it reads the library database, the downloads, the active server's reachability, and calls the `PlaybackFacade`. It is wired into the handler the way the browser and artwork already are (`encore_audio_handler.dart:121` to `:137`; `app/lib/app/playback_providers.dart:103`, `:218`).
* The handler stays thin: `playFromSearch` builds the request, calls the resolver, and publishes the outcome. `prepareFromSearch` resolves and keeps the answer for the matching `playFromSearch` (same query and extras), so the work happens while the assistant speaks.

### 4.2 Matching: one fold for every language

Every comparison of names goes through the app's own fold: `searchKey` (`app/lib/domain/search_rank.dart:28`) over `normalizeForMatch` (`app/lib/domain/text_match.dart:40`), which is `textFold` (`app/lib/domain/text_fold.dart:31`) plus the app's looser Latin reading. There is no per-language table and no `toLowerCase()` (the current artist check at `library_browser.dart:278` is replaced).

1. Fold the query and the extras.
2. Strip only the app's own words, in the app's own vocabulary: a leading "shuffle", a trailing "on encore", "my" before a place name. Fixed phrases ("liked songs", "downloaded") are understood in English until the app is translated; a person's song, artist, album or playlist name works in any script the fold handles.
3. Gather candidates: FTS for tracks, artists and albums (`search_dao.dart:84`, `:146`, `:164`); every playlist (there are few) compared by folded words; the app's places (`Liked Songs`, `Downloaded`, `Recently played`, `library_browser.dart:73` to `:80`).
4. Score with the search page's own scale: `songMatch` (`search_rank.dart:89`), `artistMatch` (`:154`), `albumMatch` (`:167`), a playlist score in the same range, and `pickTop` (`:215`) across kinds. A kind the extras name wins over an unnamed kind of the same score.
5. "by" needs no table: `songMatch` already reads "artist title" in either order; a leading/trailing " by " is dropped only when the other side matches a real artist name.
6. If nothing matches and the server is reachable, the same query can be offered to the server's catalogue search (REQ-SRC-02) - a later slice, because starting a catalogue stream lives in the UI's instant-play controller, not in the handler.

**The known limit, said plainly:** for scripts the FTS tokenizer cannot cut (Thai, Japanese, Chinese, Hindi with vowel signs), the phone's index is already wrong today (REQ-SRC-06, `req-src.html:86`). Voice must not fix that with a language hack. The proper slice is a folded scan fallback with a measured budget, which also helps the Search page; until it lands, such names may not match. That is a dependency, not a design choice.

### 4.3 What plays for each request

| You say | Resolver does | Reused code |
|---|---|---|
| "Play music on Encore" (empty) | Resume the restored queue with `play()`. Nothing to resume: the most recent list. No history: Liked Songs shuffled. No songs at all: the empty sentence. | `playback_facade.dart:412` to `:413`; `BrowseIds.recent` |
| "Play <song>" | Rank the song candidates; queue them and start the best. | `songMatch`, `playTracks` (`playback_facade.dart:361`) |
| "Play <album>" | Its tracks in order. | `_tracksOf('album:…')`, `library_browser.dart:220` |
| "Play <artist>" | All the artist's songs, shuffled (the artist page's Play). | `artistTracks`, `playTracks(shuffle: true)` |
| "Play my playlist <name>" | The playlist in its order. | `_tracksOf('playlist:…')` |
| "Play my liked songs" | Liked Songs in order; "play something I like" is shuffled. | `watchLikedTracks` |
| "Shuffle <artist>" | As "play <artist>", with shuffle on. | `playTracks(shuffle: true)` |
| "Pause", "Next", "Previous", "Shuffle on" | Already the session's commands. | `encore_audio_handler.dart:348`, `:360`, `:363`, `:375` |
| A name not found | Play nothing, change nothing, say one sentence. | new |
| Anything while the server is away | Match only downloaded songs; if the named one is not downloaded, the offline sentence. | `downloads_repository.dart:770`, `:787` |
| A setting, invitation, block, sign-out | Nothing at all. | the resolver has only play, pause and shuffle |

A radio ("play a radio from X", REQ-REC-14) is left out of these slices; it is a separate card.

### 4.4 The sentences

* Not found: `I could not find "<name>" in your Encore library.`
* Offline: `Your server cannot be reached, so only downloaded music can play.`
* Empty library: `Your Encore library is empty. Add some music first.`

They are shown twice, from one outcome: as the `PlaybackState` error (`ERROR_CODE_APP_ERROR` = 1, the message) so the assistant can report it (the official page says it does), and as a snackbar through the app's one messenger (`app/lib/app/app.dart:43`, `:83` to `:89`; `playbackNoticesProvider`, `app/lib/features/providers.dart:139`) when the UI is up. The app has no translations today, so the sentences are English; a translated app adds them to its own string table, not to the matcher.

### 4.5 What is never done

No setting, invitation, block, download, like, playlist edit or account change; the resolver only calls `playTracks`, `play`, `pause` and `toggleShuffle`. On a miss, nothing is stopped or paused: the sentence is the only effect. The spoken query is never written to a log or to analytics (a query can name a private playlist); only the outcome and the time are logged.

## 5. The slices

Each slice is a branch from `main`, a draft PR, tests with the change, and the emulator proof below. No slice changes a setting's behaviour.

| # | After it, a person can | Where | Tests |
|---|---|---|---|
| **S1** | Say "play <song>" and hear it; say "play music on Encore" and resume; a wrong name gets the sentence and the music does not change. | `app/lib/playback/voice/voice_request.dart`, `voice_intent.dart`, `voice_resolver.dart`; `encore_audio_handler.dart:475`; `playback_providers.dart` | Parser table; resolver with a seeded database; handler test replacing `audio_handler_test.dart:212` and `:288` |
| **S2** | Say "play my liked songs", "play <album>", "play <artist>", "play my playlist <name>", "shuffle <artist>"; `prepareFromSearch` pre-resolves. | the same folder; `encore_audio_handler.dart:475` | one row per line of 4.3; a prepare then play test |
| **S3** | With the server away: a downloaded match plays; a not-downloaded one shows the offline sentence; nothing else changes. | `voice_resolver.dart`; `downloads_repository.dart:770`, `:787` | resolver tests with a fake reachability; a walk with the server stopped |
| **S4** | The legacy intent reaches Encore (so the `adb` command is real), with focus/artist/album/playlist/title extras, and the same resolver answers. | `AndroidManifest.xml:38` to `:96`; `MainActivity.kt:106` to `:124`; a new channel to Dart | extras table; an emulator `am start` proof for each row |
| **S5** | Names in scripts the FTS index cannot cut still match, with a measured budget. | `voice_resolver.dart`; a shared folded-candidate helper used by Search too | Arabic, Cyrillic, Hindi, Thai, Japanese, Chinese seeds; a stopwatch test |

S1 is the smallest end-to-end answer. S4 is what makes the `am start` command in 6.2 reach Encore; before it, the command tests whatever app owns the filter. S5 depends on the REQ-SRC-06 decision and is written as a proposal, not assumed.

## 6. Testing

### 6.1 Unit and handler tests (`app/test`)

A parser table: empty; one word; "artist title"; "title by artist"; "play my liked songs"; "shuffle <artist>"; "play my playlist <name>"; a query with "on Encore"; punctuation; "The"; an accented name typed without its accents; an edition suffix; and the same names in Arabic, Cyrillic, Hindi, Thai, Japanese and Chinese.

A resolver table on a seeded database: each row of 4.3; a miss leaves the facade's calls empty except the sentence; offline keeps only downloaded ids; a playlist named like a song; a song named like an artist.

Handler tests extend `app/test/playback/audio_handler_test.dart:212` ("voice search plays the best match") and `:288` ("does nothing, quietly" - which must become "says the sentence").

### 6.2 The emulator, with exact commands

The rig AVD has build 183 installed and a library. The adb commands were checked on `encore_api36` on 22 Dec 2026.

The legacy intent - **after S4**; today it resolves to YouTube Music and YouTube (measured: `cmd package query-activities -a android.media.action.MEDIA_PLAY_FROM_SEARCH`), and Encore declares no activity for it:

```
adb shell am start -a android.media.action.MEDIA_PLAY_FROM_SEARCH --es query 'Blue Static'
adb shell am start -a android.media.action.MEDIA_PLAY_FROM_SEARCH --es query 'Slow Light' \
  --es android.intent.extra.focus 'vnd.android.cursor.item/album' --es android.intent.extra.album 'Slow Light'
adb shell am start -a android.media.action.MEDIA_PLAY_FROM_SEARCH --es query 'Road trip' \
  --es android.intent.extra.focus 'vnd.android.cursor.item/playlist'
adb shell am start -a android.media.action.MEDIA_PLAY_FROM_SEARCH
```

From PowerShell, the quotes are eaten twice; the form that worked is `--es query "'Blue Static'"` (PowerShell sends the single quotes to the device shell, which makes one extra).

Forced to Encore's own activity - works today without a filter, and proves S4's parsing once MainActivity reads it (today it is ignored, measured: the session stayed `PAUSED`, `error=null`):

```
adb shell am start -n app.encore.player/.MainActivity -a android.media.action.MEDIA_PLAY_FROM_SEARCH --es query "'Blue Static'"
```

The assistant's real route (the media-session callback) cannot be sent by `cmd media_session`: on the emulator it dispatches only play, pause, play-pause, mute, headsethook, stop, next, previous, rewind, record and fast-forward (measured, 22 Dec 2026). Use the documented Media Controller Test app instead ([MCT](https://developer.android.com/media/optimize/mct), fetched 22 Dec 2026): build/install its controller client, allow its notification access, choose Encore, select Search, type the query (`adb shell input text 'Blue%sStatic'`), press Play. Its verification test "Play From Search" is the closest thing to the assistant without the assistant.

The transport and the session state:

```
adb shell cmd media_session dispatch play
adb shell cmd media_session dispatch pause
adb shell cmd media_session dispatch next
adb shell cmd media_session dispatch previous
adb shell dumpsys media_session | findstr /C:"app.encore.player" /C:"state=PlaybackState"
```

The session dump is where a miss's `error=` and the sentence are read, and where a cold start is timed (`adb logcat -c` first, then the app's own `voice` log line without the query).

### 6.3 What only a real phone with an assistant proves

* That Gemini (or Bixby, on a Samsung phone) actually offers Encore and sends "play X on Encore" to it - the app is chosen, the request arrives, and which extras arrive on a phone (the official extras list is for cars).
* What the assistant says: its confirmation, and whether it speaks Encore's error message or only shows it.
* The owner's language, accent and the names as he says them.
* Android Auto's voice search and its extras.
* That a cold start from the assistant sounds within 2 s (the handler waits up to 10 s for the library and the player today, `encore_audio_handler.dart:23`).

## 7. What is certain, what is not, what is the owner's

**Certain (read in the code or measured):** the session route exists and advertises play-from-search; today's handler searches the phone's copy, ignores extras and is silent on a miss; the legacy intent does not reach Encore; the assistant talks to media apps through the media session; no music App Action exists.

**Not certain:** whether Gemini on a phone still routes third-party media play requests (documented only for cars); whether it sends extras on a phone; whether it speaks the sentence; whether Bixby does any of this; whether the owner's phone has Gemini at all; how well non-Latin names match until S5.

**Only the owner can test:** a real phone with the assistant (Gemini, and Bixby if his phone is a Samsung), in his language, and a car if he wants Android Auto. He also decides whether the sentences stay English until the app is translated.

## 8. Sources

All fetched on 22 Dec 2026:

* [Google Assistant and media apps](https://developer.android.com/media/implement/assistant) - official; no page date shown.
* [Media Controller Test](https://developer.android.com/media/optimize/mct) - official.
* [App Actions overview](https://developer.android.com/guide/app-actions/overview), [built-in intents](https://developer.android.com/reference/app-actions/built-in-intents), [release notes](https://developer.android.com/develop/devices/assistant/release-notes) - official.
* [PlaybackStateCompat](https://developer.android.com/reference/android/support/v4/media/session/PlaybackStateCompat), [MediaStore](https://developer.android.com/reference/android/provider/MediaStore) - official.
* [Wikipedia: Google Assistant](https://en.wikipedia.org/wiki/Google_Assistant) (last edited 18 Dec 2026) - secondary, for the phone switch only.
* [Bixby Developer Center](https://bixbydevelopers.com/) - Samsung's own site; no media guide found.
