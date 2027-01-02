import 'package:audio_service/audio_service.dart';
import 'package:encore/playback/download_engine_hold.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// N-40: a swipe with nothing playing stops the media service, and
/// audio_service then destroys the cached Flutter engine. The download
/// manager lives in that isolate, so a playlist copy would die even if the
/// native keep-alive service stayed. While a playlist copy is held, the
/// swipe must leave the media service (and so the engine) alone.
void main() {
  late FakePlaybackFacade facade;
  late EncoreAudioHandler handler;

  setUp(() {
    DownloadEngineHold.held = false;
    facade = FakePlaybackFacade();
    handler = EncoreAudioHandler()..attach(facade);
  });

  tearDown(() => DownloadEngineHold.held = false);

  Future<void> paused() async {
    facade.emit(samplePlaying(isPlaying: false));
    await pumpEventQueue();
  }

  test(
      'a swipe with nothing playing stops the media service when no download is held',
      () async {
    await paused();
    expect(handler.playbackState.value.processingState,
        isNot(AudioProcessingState.idle));

    await handler.onTaskRemoved();
    await pumpEventQueue();

    expect(
        handler.playbackState.value.processingState, AudioProcessingState.idle,
        reason:
            'stopping the media service is what lets audio_service destroy the engine');
  });

  test(
      'a swipe with a playlist download running and nothing playing does not stop the media service',
      () async {
    DownloadEngineHold.held = true;
    await paused();
    expect(handler.playbackState.value.processingState,
        isNot(AudioProcessingState.idle));

    await handler.onTaskRemoved();
    await pumpEventQueue();

    expect(handler.playbackState.value.processingState,
        isNot(AudioProcessingState.idle),
        reason:
            'stopping the media service destroys the cached Flutter engine, and the download manager lives in that isolate');
    expect(facade.calls, isNot(contains('pause')),
        reason: 'the swipe must not pause a player that was already paused');
  });
}
