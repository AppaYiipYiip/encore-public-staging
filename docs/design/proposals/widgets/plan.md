# P4-22 home-screen widget: build plan

**PROPOSED, NOT BUILT.** This is the plan that goes with [index.html](index.html). REQ-PLR-17 is a **COULD** and still **DRAFT** in the requirements baseline; the coding freeze (D-77) holds until the owner approves the design. Nothing here is started.

## What exists today

- **The media session.** `app/lib/playback/encore_audio_handler.dart` mirrors the player into `MediaItem` (title, artist, album, `artUri`) and `PlaybackState` (previous, play or pause, next; seek; queue index). The lock screen and Android Auto already use it.
- **The player state.** `PlaybackSnapshot` in `app/lib/features/player/playback_facade.dart` carries the track, `isPlaying`, `isLoading`, position, duration, `hasNext`, `hasPrevious`, `sourceName` and `isStartPressed`.
- **What survives a kill.** `app/lib/playback/playback_state_store.dart` saves the queue and the position in `sync_state`.
- **The cover.** The cover cache resolves a cover id to a cached file; the media session attaches it as `artUri`.
- **The native side.** `MainActivity` holds a few small channels; the audit found no widget code (REQ-PLR-17, read 20 Dec 2026).
- **The drawing.** PL-5 in `docs/requirements/req-plr.html` and this proposal.

## The shape (for approval)

1. **One provider, four responsive layouts.** `EncoreWidgetProvider`, resizable from 2×2 to 4×4, default 4×2. Sizes: 2×2, 4×1, 4×2, 4×4 (see the page for what each holds).
2. **Native layout, Dart data.** Jetpack Glance draws the widget; `home_widget` carries the state and the cover from the app to the native side. Flutter does not draw inside the widget.
3. **The media session is the only control path.** The buttons are `PendingIntent`s that send media keys; the existing `MediaButtonReceiver` / `AudioService` handles them. No second player, no second session.
4. **No periodic work.** `updatePeriodMillis` is 0. No WorkManager job. The widget never contacts the server, the database or the network.
5. **Encore's colours.** The widget follows the app's light or dark theme; it does not take Material You's wallpaper colour. The outer radius is the launcher's (`system_app_widget_background_radius`, at most 28 dp), the inner radius is that minus 8 dp.
6. **The cover is a bitmap, downsampled.** One small PNG in the app's shared widget folder, decoded at the widget's real pixel size in the provider. No content-URI permission dance with every launcher.

## The state the widget reads

A small, versioned `WidgetState`, written by the app and read by the provider:

```
v, signedIn, connection (ok | offline | serverAway | wrongServer),
playing, loading, hasNext, hasPrevious,
track { id, title, artist, album, coverKey }, playingElsewhere { name },
theme (light | dark), updatedAt
```

Rules:

- **No secrets, no server address, no account name.** Only what the lock screen already shows, plus the connection word and the theme.
- **Written on change only:** a track change, play or pause, loading, a connection change, a session change, a theme change. Debounced by 500 ms; the last write wins.
- **Progress at most every 30 s while a song plays**, and only because the media service is already awake. No position writes when paused.
- **On sign-out** the track is cleared and the signed-out state is written.

## Data flow when the app is not running

1. **The launcher draws the last `RemoteViews`.** It is a cached view tree in the launcher's process; no Encore code runs for it.
2. **A tap on play, pause, previous or next** is a `PendingIntent` to the widget's action receiver, which sends the media key to the media session.
3. **If the media service is alive** (music playing, or paused in the background), the command is handled at once and the app's publisher writes the new state.
4. **If the app process was killed**, Android may start the media playback service for a user-initiated media key (the foreground-service rules are measured on each version, not assumed). The service restores the queue from `PlaybackStateStore`, starts, and the publisher then updates the widget.
5. **A tap on the cover or title** is a `PendingIntent` to `MainActivity`, on the Now playing route. The app starts like it does from its icon.
6. **After a force-stop**, Android cancels the app's pending intents and will not run the receiver. Nothing happens on the transport buttons; the widget keeps its last words. The cover tap starts the app normally. This is the limit the drawing records as an open question.
7. **Signed out or never opened:** no transport controls. The whole card opens the app (sign in, or choose music).
8. **The widget never asks the server anything.** It shows what the app last wrote; after a force-stop that may be stale, which is the open question.

## Slices

| Slice | What | Proposed files | Tests | Done when |
|-------|------|----------------|-------|-----------|
| **S0** | Approval of this drawing and REQ-PLR-17's design | this page, `plan.md` | none | The owner approves; no code |
| **S1** | The state bridge: model, mapper, debounced publisher, cover file | `app/lib/features/widgets/widget_state.dart`, `widget_publisher.dart`, `widget_bridge.dart`, `widget_wiring.dart` | Dart unit: every state, the debounce, no position writes, the cover lifecycle, a no-op off Android | The app writes the state on the emulator; no widget yet |
| **S2** | The native shell: provider, info XML, four Glance layouts, theme resources, Figtree in `res/font`, previews | `app/android/.../widget/EncoreWidgetProvider.kt`, `WidgetStateStore.kt`, `res/xml/encore_widget_info.xml`, `res/values/...` | Robolectric or Glance test at each reference size; golden screenshots of the static states | Each size draws the right layout with invented data |
| **S3** | The controls: media-key pending intents, open-app intents, disabled states, updates from Dart | `WidgetActionReceiver.kt`, the provider, the Dart publisher | Native tests of each intent; device: pause and resume with the app closed | The acceptance's button half passes on one phone |
| **S4** | Every state and stress case: offline, signed out, long titles, RTL, non-Latin, 200 % text, light | layouts and tests | Goldens per size and state; the text-overflow assertions | No clipped text in the golden set |
| **S5** | The measured pass: acceptance, TalkBack, battery, Android versions | evidence in the PR | the walks below | The PR has the numbers and the walk records |

## Battery cost

The widget adds **no wakeups**. Its only work rides on the app's existing playback state and the launcher's binder.

| Event | Cost | Bound |
|-------|------|-------|
| Idle, app dead | none | no `updatePeriodMillis`, no jobs |
| Track change | one `RemoteViews` build + one binder call; the cover decoded once | one cover at a time, downsampled |
| Play, pause, loading | one build + binder | debounced 500 ms |
| Progress while playing | one small build at most every 30 s | only while the media service is already awake |
| Button tap | one media key | no extra wake lock beyond playback |
| Connection or theme change | one build | rare |

Measured against the phone's own counter (`dumpsys batterystats`): 30 minutes of the same playlist, at the same volume and network, with the widget placed and removed. The report gives mAh and % for each, and the wakeup count. Acceptance for the plan: no measurable difference when nothing plays, and within noise of the media session's own cost while it does. The progress line is the first thing to drop if it is not.

## Tests

- **Dart unit:** the state mapper for every state; the debounce; no position key written except the 30 s progress; the cover file is replaced, never accumulated; the bridge is a no-op on web and iOS.
- **Native unit:** each size inflates its layout at the reference dp; the title clamps to 1 or 2 lines with an ellipsis; each tappable has a `contentDescription`; each `PendingIntent` targets the right component; a disabled control stays in place; the empty, offline and signed-out words are present.
- **Goldens:** 4 sizes × playing, paused, loading, nothing, offline, signed out, long title, RTL, non-Latin, light, 200 %.
- **Device walks:** the acceptance of REQ-PLR-17 on a phone (title and cover within 2 s; pause and resume with the app closed; next skips; the cover opens the player), then offline, signed out, another device plays, a Bluetooth headset, and the app killed by the system. Repeat on Android 10, 12, 14 and 16 if the phones are available; the launcher is named in the record.
- **TalkBack:** every target reads its label; the widget reads "Now playing: title, artist".
- **Regression:** one media session only (`dumpsys media_session`), the lock screen and Android Auto unchanged, the existing app tests green.

## Risks and open questions

- **Force-stop:** the widget cannot observe it; the last words stay (see Q1 on the page). Accepted wording needs the owner.
- **Media keys from a dead app:** the foreground-service rules differ by version; measured, not assumed.
- **Launchers:** Samsung's and Pixel's differ in radius, resize steps and bitmap budget; both are in the walk.
- **The 4×4 cover memory:** about 1 MB at 3× as RGB_565 before downsampling; the Android 17 ceiling is checked.
- **RTL in Glance/RemoteViews:** some views do not mirror; the golden set proves it.
- **Figtree in `res/font`:** the licence is already recorded; the widget must not fetch a font.
- **The progress line:** kept only if its cost is in the budget.

## Not in this task

iOS widget, lock-screen widget (the system's media controls are there), a Quick Settings tile (none is planned; Android's own media controls already sit in Quick Settings), Android Auto, TV or tablet widgets, Wear OS, user-configurable widget settings. Each needs its own drawing and its own requirement.
