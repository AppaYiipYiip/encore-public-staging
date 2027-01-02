import 'dart:io';

import 'package:audio_service/audio_service.dart';
import 'package:encore/playback/download_engine_hold.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// N-40: a swipe with nothing ever played. audio_service 0.18.19 binds
/// AudioService at start; `enterPlayingState` (startForegroundService) runs
/// only when playing becomes true. On swipe the activity detaches,
/// `AudioServicePlugin.onDetachedFromActivity` unbinds, and a service that
/// was never started is destroyed. `AudioService.onDestroy` then calls
/// `disposeFlutterEngine()`. DownloadKeepAliveService has no engine, so the
/// quiet card can stay with no Dart behind it. Skipping Dart `stop()` in
/// `onTaskRemoved` does not start the media service.
class _AudioService018Swipe {
  bool started = false;
  bool engineAlive = true;

  void unbindActivity() {
    if (!started) engineAlive = false;
  }
}

void main() {
  late FakePlaybackFacade facade;
  late EncoreAudioHandler handler;

  setUp(() {
    DownloadEngineHold.held = false;
    facade = FakePlaybackFacade();
    handler = EncoreAudioHandler()..attach(facade);
  });

  tearDown(() => DownloadEngineHold.held = false);

  test(
      'a swipe with nothing ever played keeps Dart only if AudioService was started',
      () async {
    expect(facade.snapshot.track, isNull);
    expect(
        handler.playbackState.value.processingState, AudioProcessingState.idle,
        reason: 'nothing has played, so enterPlayingState never ran');

    DownloadEngineHold.held = true;
    await handler.onTaskRemoved();
    await pumpEventQueue();

    expect(
        handler.playbackState.value.processingState, AudioProcessingState.idle,
        reason:
            'skipping stop() on an idle handler does not start AudioService');

    final activity =
        File('android/app/src/main/kotlin/app/encore/player/MainActivity.kt')
            .readAsStringSync();
    final startAt = activity.indexOf('"start"');
    final stopAt = activity.indexOf('"stop"', startAt);
    expect(startAt, greaterThanOrEqualTo(0));
    expect(stopAt, greaterThan(startAt));
    final startPath = activity.substring(startAt, stopAt);

    final swipe = _AudioService018Swipe()
      ..started = startPath.contains('DownloadKeepAliveService.start') &&
          startPath.contains('AudioService::class.java') &&
          startPath.contains('startService');
    swipe.unbindActivity();

    expect(swipe.engineAlive, isTrue,
        reason:
            'a never-played swipe unbinds AudioService; unless it was started, onDestroy disposes the cached Flutter engine and the download manager dies');
  });
}
