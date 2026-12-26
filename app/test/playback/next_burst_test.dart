import 'dart:async';

import 'package:audio_service/audio_service.dart' show PlaybackState;
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:flutter_test/flutter_test.dart';

import 'playback_engine_test.dart' show Harness;

/// Next or Previous pressed again and again: only the song the presses end on is asked for.
const _settle = Duration(milliseconds: 100);

Future<Harness> _playing({int tracks = 12}) async {
  final h = await Harness.start(tracks: tracks, skipSettle: _settle);
  await h.engine.playTracks(h.tracks);
  h.backend.emitPosition(const Duration(seconds: 1));
  await h.settle();
  h.resolver.asked.clear();
  h.prepared.clear();
  return h;
}

/// Past the half second (here [_settle]) and everything it releases.
Future<void> _rest() async {
  await Future<void>.delayed(_settle * 3);
  await pumpEventQueue();
}

void main() {
  test('a burst of Next asks only for the first, the last and what follows it',
      () async {
    final h = await _playing();
    // The first press is on its own: the next song was ready, it plays at once.
    final presses = <Future<void>>[h.engine.skipNext()];
    await h.settle();
    expect(h.currentId, 't2');
    expect(h.backend.state.playing, isTrue);
    for (var i = 0; i < 6; i++) {
      presses.add(h.engine.skipNext());
      await h.settle();
    }
    expect(h.currentId, 't8', reason: 'every press shows its song at once');
    expect(h.resolver.asked, isEmpty, reason: 'none has settled yet');
    await Future.wait(presses);
    await _rest();
    expect(h.resolver.asked, unorderedEquals(['t8', 't9']));
    expect(h.window, ['t8', 't9']);
    expect(h.backend.state.playing, isTrue);
    expect(h.prepared, [
      ['t9', 't10']
    ]);
    await h.dispose();
  });

  test('the presses do not queue up behind a load that hangs', () async {
    final h = await _playing();
    h.backend.seekGate = Completer<void>();
    unawaited(h.engine.skipNext());
    await h.settle();
    h.backend.seekGate = null;
    h.backend.setSourcesGate = Completer<void>();
    for (var i = 0; i < 4; i++) {
      unawaited(h.engine.skipNext());
      await h.settle();
    }
    await _rest();
    expect(h.resolver.asked, contains('t6'));
    expect(h.resolver.asked, isNot(contains('t4')));
    h.resolver.asked.clear();
    // Next again while that load still hangs: it is not waited for.
    h.backend.setSourcesGate = Completer<void>();
    unawaited(h.engine.skipNext());
    await _rest();
    expect(h.currentId, 't7');
    expect(h.resolver.asked, contains('t7'));
    await h.dispose();
  });

  test('one Next on its own asks for a song that was not ready at once',
      () async {
    final h = await Harness.start(skipSettle: _settle);
    final held = h.resolver.hold('t2');
    await h.engine.playTracks(h.tracks);
    await h.settle();
    expect(h.window, ['t1']);
    h.resolver.asked.clear();
    final next = h.engine.skipNext();
    await h.settle();
    expect(h.resolver.asked, contains('t2'), reason: 'no half second here');
    held.complete();
    await next;
    expect(h.window.first, 't2');
    expect(h.backend.state.playing, isTrue);
    await h.dispose();
  });

  test('what the old song says during a burst moves nothing on', () async {
    final h = await _playing();
    for (var i = 0; i < 3; i++) {
      unawaited(h.engine.skipNext());
      await h.settle();
    }
    h.backend.emitPosition(const Duration(minutes: 2));
    h.backend.emitState(const BackendState(
        playing: true, processing: BackendProcessing.completed));
    await h.settle();
    expect(h.currentId, 't4');
    expect(h.engine.snapshot.position, Duration.zero);
    await _rest();
    expect(h.currentId, 't4');
    expect(h.window.first, 't4');
    await h.dispose();
  });

  test('a burst of Previous asks only for the song it ends on', () async {
    final h = await _playing();
    await h.engine.jumpToQueueIndex(9);
    await _rest();
    h.resolver.asked.clear();
    for (var i = 0; i < 5; i++) {
      unawaited(h.engine.skipPrevious());
      await h.settle();
    }
    await _rest();
    expect(h.currentId, 't5');
    // The first press is loaded at once, with nothing behind it yet.
    expect(h.resolver.asked, unorderedEquals(['t9', 't5', 't6']));
    await h.dispose();
  });

  test('a pause in the middle of a burst wins', () async {
    final h = await _playing();
    for (var i = 0; i < 4; i++) {
      unawaited(h.engine.skipNext());
      await h.settle();
    }
    await h.engine.pause();
    await _rest();
    expect(h.currentId, 't5');
    expect(h.backend.state.playing, isFalse);
    await h.engine.play();
    expect(h.window.first, 't5');
    expect(h.backend.state.playing, isTrue);
    await h.dispose();
  });

  test('a burst past the end leaves the last song; Play starts the list over',
      () async {
    final h = await _playing(tracks: 4);
    for (var i = 0; i < 6; i++) {
      unawaited(h.engine.skipNext());
    }
    await _rest();
    expect(h.currentId, 't4');
    expect(h.backend.state.playing, isFalse);
    expect(h.window.first, 't4');
    await h.engine.play();
    await h.settle();
    expect(h.currentId, 't1');
    await h.dispose();
  });

  test('a song tapped in the middle of a burst is loaded at once', () async {
    final h = await _playing();
    for (var i = 0; i < 4; i++) {
      unawaited(h.engine.skipNext());
      await h.settle();
    }
    await h.engine.jumpToQueueIndex(8);
    expect(h.currentId, 't9');
    expect(h.window.first, 't9');
    await _rest();
    expect(h.resolver.asked, unorderedEquals(['t9', 't10']));
    await h.dispose();
  });

  test('the notification keeps saying playing through a burst', () async {
    final h = await _playing();
    final handler = EncoreAudioHandler()..attach(h.engine);
    await h.settle();
    final said = <PlaybackState>[];
    final sub = handler.playbackState.listen(said.add);
    for (var i = 0; i < 5; i++) {
      unawaited(handler.skipToNext());
      await h.settle();
    }
    await _rest();
    expect(said, isNotEmpty);
    expect(said.where((s) => !s.playing), isEmpty);
    await sub.cancel();
    await h.dispose();
  });
}
