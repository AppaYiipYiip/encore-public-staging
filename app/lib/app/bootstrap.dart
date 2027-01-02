import 'dart:async';

import 'package:audio_service/audio_service.dart';
import 'package:audio_session/audio_session.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/image_cache.dart';
import '../core/logger.dart';
import '../core/perf.dart';
import '../data/auth/join_handoff.dart';
import '../data/auth/platform_credential_store.dart'
    if (dart.library.js_interop) '../data/auth/platform_credential_store_web.dart';
import '../data/db/open_database.dart'
    if (dart.library.js_interop) '../data/db/open_database_web.dart';
import '../features/jam/jam_providers.dart' show jamForegroundProvider;
import '../features/settings/settings_controller.dart';
import '../playback/encore_audio_handler.dart';
import '../playback/just_audio_backend.dart';
import 'app.dart';
import 'media_service.dart';
import 'playback_providers.dart';
import 'providers.dart';

/// App entry. Order is deliberate (R-03, startup budget):
///
/// 1. open the local database (background isolate) - no network
/// 2. `runApp` immediately; Home renders from the DB
/// 3. the media session starts in the background (`AudioService.init`) and the
///    playback engine is built once the server id is known
/// 4. the network session starts after the first frame (see `EncoreApp`)
Future<void> bootstrap() async {
  WidgetsFlutterBinding.ensureInitialized();
  final perf = PerfMonitor.instance..start();
  perf.begin('app.bootstrap->firstFrame');
  WidgetsBinding.instance.addPostFrameCallback((_) {
    perf.end('app.bootstrap->firstFrame');
  });

  scrubConsole();
  FlutterError.onError = (details) {
    Log.error('flutter', details.exceptionAsString(), null, details.stack);
    FlutterError.presentError(details);
  };
  PlatformDispatcher.instance.onError = (error, stack) {
    Log.error('platform', 'Unhandled error', error, stack);
    return true;
  };

  ImageCacheConfig.configure();

  // The saved settings, before the first frame: the right theme from frame one,
  // and "private listening" already on for music that starts at once (B17).
  // A few milliseconds, measured by the span below; failing to read them only
  // means the defaults and the older async load.
  perf.begin('settings.preload');
  AppSettings? settings;
  try {
    settings =
        SettingsController.fromPrefs(await SharedPreferences.getInstance());
  } on PlatformException catch (error) {
    Log.warn('settings', 'preferences could not be read at start-up', error);
  }
  perf.end('settings.preload');

  final db = openAppDatabase();
  // The invitation page may have just made this browser's account: take the device before the first frame, so Home opens signed in.
  await takeJoinHandoff(db, platformCredentialStore());
  unawaited(_configureAudioSession());
  final backend = JustAudioBackend();
  final handler = _initAudioService();

  runApp(
    ProviderScope(
      // Riverpod 3 retries failing providers by default; our providers surface
      // failures themselves, and silent retry loops would hide them.
      retry: (retryCount, error) => null,
      overrides: [
        initialSettingsProvider.overrideWithValue(settings),
        databaseProvider.overrideWithValue(db),
        credentialStoreProvider.overrideWithValue(platformCredentialStore()),
        tabSignInProvider.overrideWithValue(platformTabSignIn()),
        audioBackendProvider.overrideWithValue(backend),
        audioHandlerProvider.overrideWithValue(handler),
        jamForegroundProvider.overrideWithValue((held) {
          if (defaultTargetPlatform != TargetPlatform.android) return;
          unawaited(handler
              .then((h) => h.holdForeground(held, sendMediaServiceSettings)));
        }),
      ],
      child: const EncoreApp(),
    ),
  );
}

/// Declares the app as a music player to the system: media volume stream,
/// "music" content type (Bluetooth / car routing, Do Not Disturb rules) and
/// the focus rules that make a call or a navigation prompt pause or duck the
/// music and let it resume afterwards. `just_audio` applies these attributes
/// to ExoPlayer and handles the interruption events itself.
Future<void> _configureAudioSession() async {
  try {
    final session = await AudioSession.instance;
    await session.configure(const AudioSessionConfiguration.music());
  } on Object catch (error) {
    Log.warn('audio', 'audio session was not configured', error);
  }
}

Future<EncoreAudioHandler> _initAudioService() {
  perfSpan('audioService.init');
  return AudioService.init<EncoreAudioHandler>(
    builder: EncoreAudioHandler.new,
    config: mediaServiceConfig(),
  ).whenComplete(() => PerfMonitor.instance.end('audioService.init'));
}

@visibleForTesting
void perfSpan(String name) => PerfMonitor.instance.begin(name);
