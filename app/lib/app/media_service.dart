import 'package:audio_service/audio_service.dart';
import 'package:audio_service_platform_interface/audio_service_platform_interface.dart';
import 'package:flutter/foundation.dart';

import '../design/tokens.dart';
import 'branding.dart';

/// How the phone's media service is set up. A pause leaves the foreground, as a rule: paused music holds no service, its notification can be
/// swiped away and the phone may sleep.
AudioServiceConfig mediaServiceConfig({bool leaveForegroundOnPause = true}) =>
    AudioServiceConfig(
      androidNotificationChannelId: 'app.encore.player.playback',
      androidNotificationChannelName: '${AppBranding.name} playback',
      // White bars on transparent (the launcher mipmap is opaque, which the
      // status bar paints as a white square). Kept by res/raw/keep.xml.
      androidNotificationIcon: 'drawable/ic_stat_encore',
      androidNotificationOngoing: false,
      androidStopForegroundOnPause: leaveForegroundOnPause,
      notificationColor: kDefaultAccent,
      preloadArtwork: true,
      androidBrowsableRootExtras: const {
        'android.media.browse.SEARCH_SUPPORTED': true,
        'android.media.browse.CONTENT_STYLE_SUPPORTED': true,
        'android.media.browse.CONTENT_STYLE_BROWSABLE_HINT': 2, // grid
        'android.media.browse.CONTENT_STYLE_PLAYABLE_HINT': 1, // list
      },
    );

/// Tells the running media service whether a pause may leave the foreground (B-156: a speaker of a Jam holds it). **What holding costs**:
/// the notification and the library's wake lock (taken with the foreground, given back only with it), also while paused, until the phone
/// leaves the Jam or the Jam ends (one left unused is ended by the server after 6 h).
///
/// audio_service has no call for this one setting, so what it was started with is sent again with that one changed. **This rests on
/// audio_service 0.18.19**, where settings sent again only replace the old ones (`AudioServicePlugin.java`, "configure"): an upgrade of the
/// library means reading that again.
Future<void> sendMediaServiceSettings(bool leaveForegroundOnPause) =>
    AudioServicePlatform.instance.configure(ConfigureRequest(
        config: mediaServiceMessage(mediaServiceConfig(
            leaveForegroundOnPause: leaveForegroundOnPause))));

/// [config] the way the library passes it on (it keeps its own way of doing this to itself; a test holds the two to be the same).
@visibleForTesting
AudioServiceConfigMessage mediaServiceMessage(AudioServiceConfig config) =>
    AudioServiceConfigMessage(
      androidResumeOnClick: config.androidResumeOnClick,
      androidNotificationChannelId: config.androidNotificationChannelId,
      androidNotificationChannelName: config.androidNotificationChannelName,
      androidNotificationChannelDescription:
          config.androidNotificationChannelDescription,
      notificationColor: config.notificationColor,
      androidNotificationIcon: config.androidNotificationIcon,
      androidShowNotificationBadge: config.androidShowNotificationBadge,
      androidNotificationClickStartsActivity:
          config.androidNotificationClickStartsActivity,
      androidNotificationOngoing: config.androidNotificationOngoing,
      androidStopForegroundOnPause: config.androidStopForegroundOnPause,
      artDownscaleWidth: config.artDownscaleWidth,
      artDownscaleHeight: config.artDownscaleHeight,
      fastForwardInterval: config.fastForwardInterval,
      rewindInterval: config.rewindInterval,
      preloadArtwork: config.preloadArtwork,
      androidBrowsableRootExtras: config.androidBrowsableRootExtras,
    );
