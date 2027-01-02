import 'dart:async';

import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/replay_gain.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/factories.dart';
import 'playback_engine_test.dart' show Harness;

const _nearEnd = Duration(minutes: 2, seconds: 55);

void main() {
  test(
      'off keeps gapless: the next song stays in the window and advances without a reload',
      () async {
    final h = await Harness.start(tracks: 3);
    await h.engine.playTracks([
      trackRow('t1', album: 'Night Drive', albumId: 'alb-night'),
      trackRow('t2', album: 'Paper Kites', albumId: 'alb-paper'),
      trackRow('t3', album: 'Low Tide', albumId: 'alb-tide'),
    ]);
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't1');
    expect(h.window, ['t1', 't2']);
    expect(h.backend.calls.where((c) => c.startsWith('crossfadeTo')), isEmpty);

    h.backend.finishCurrent();
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.window, ['t2', 't3']);
    expect(h.backend.setSourcesCount, 1, reason: 'no reload, truly gapless');
    expect(h.backend.isCrossfading, isFalse);
    await h.dispose();
  });

  test('a gapless album pair is not faded, even when crossfade is on',
      () async {
    final h = await Harness.start(tracks: 3);
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', album: 'Night Drive', albumId: 'alb-night'),
      trackRow('t2', album: 'Night Drive', albumId: 'alb-night'),
      trackRow('t3', album: 'Night Drive', albumId: 'alb-night'),
    ]);
    await h.settle();

    expect(h.window, ['t1', 't2'],
        reason: 'same album stays on the gapless window');

    h.backend
        .emitPosition(const Duration(minutes: 3) - const Duration(seconds: 5));
    await h.settle();

    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.calls.where((c) => c.startsWith('crossfadeTo')), isEmpty);

    h.backend.finishCurrent();
    await h.settle();
    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.setSourcesCount, 1);
    await h.dispose();
  });

  /// Three songs of three albums, six seconds of crossfade, the first playing
  /// five seconds before its end: a fade is running into the second.
  Future<Harness> fading({Completer<void>? incomingGate}) async {
    final h = await Harness.start(tracks: 3);
    h.replayGain =
        const ReplayGainSettings(mode: ReplayGainMode.track, allowBoost: true);
    h.backend.incomingGate = incomingGate;
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', albumId: 'alb-1', rgTrackGain: -6),
      trackRow('t2', albumId: 'alb-2', rgTrackGain: -3),
      trackRow('t3', albumId: 'alb-3'),
    ]);
    await h.settle();
    expect(h.window, ['t1'],
        reason: 'a pair that will fade is not in the gapless window');
    h.backend.emitPosition(_nearEnd);
    await h.settle();
    return h;
  }

  int fades(Harness h) =>
      h.backend.calls.where((c) => c.startsWith('crossfadeTo')).length;

  int uidOf(Harness h, String id) =>
      h.engine.debugQueue.items.firstWhere((i) => i.id == id).uid;

  test('Next during a fade plays the next song at its own volume', () async {
    final h = await fading();
    expect(h.backend.isCrossfading, isTrue);

    await h.engine.skipNext();
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.incomingPlaying, isFalse);
    expect(h.backend.state.playing, isTrue);
    expect(h.backend.volume, closeTo(0.708, 0.001),
        reason: "t2's own level (-3 dB), not t1's and not silence");
    await h.dispose();
  });

  test('the next song fades in at its own level and takes over with it',
      () async {
    final h = await fading();

    h.backend.finishCurrent();
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    expect(h.backend.volume, closeTo(0.708, 0.001));
    await h.dispose();
  });

  test('a next song that cannot load leaves this one alone, then gets its turn',
      () async {
    final h = await Harness.start(tracks: 3);
    h.backend.failIncomingLoad = true;
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', albumId: 'alb-1'),
      trackRow('t2', albumId: 'alb-2'),
    ]);
    await h.settle();

    for (var ms = 0; ms < 2000; ms += 500) {
      h.backend.emitPosition(_nearEnd + Duration(milliseconds: ms));
      await h.settle();
    }

    expect(h.engine.snapshot.track!.id, 't1');
    expect(h.backend.setSourcesCount, 1, reason: 't1 is not loaded again');
    expect(h.notices, isEmpty);
    expect(fades(h), 1, reason: 'asked for once, not at every tick');

    h.backend.finishCurrent();
    await h.settle();
    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    expect(h.backend.state.playing, isTrue);
    await h.dispose();
  });

  test('a next song with no address is not asked for at every tick', () async {
    final h = await Harness.start(tracks: 3);
    h.resolver.noAddress.add('t2');
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', albumId: 'alb-1'),
      trackRow('t2', albumId: 'alb-2'),
    ]);
    await h.settle();
    int asked() => h.resolver.asked.where((id) => id == 't2').length;

    h.backend.emitPosition(_nearEnd);
    await h.settle();
    final once = asked();
    for (var ms = 500; ms < 2500; ms += 500) {
      h.backend.emitPosition(_nearEnd + Duration(milliseconds: ms));
      await h.settle();
    }

    expect(asked(), once);
    expect(h.engine.snapshot.track!.id, 't1');
    expect(h.backend.setSourcesCount, 1);
    await h.dispose();
  });

  test('a next song that fails during the overlap leaves this one to its end',
      () async {
    final h = await fading();

    h.backend.failIncoming();
    await h.settle();
    h.backend.emitPosition(_nearEnd + const Duration(seconds: 1));
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't1');
    expect(h.backend.setSourcesCount, 1, reason: 't1 is not loaded again');
    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.volume, closeTo(0.501, 0.001));
    expect(h.notices, isEmpty);
    expect(fades(h), 1);

    h.backend.finishCurrent();
    await h.settle();
    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    // Now it is the song that plays, and its failure is judged as one.
    h.backend.failCurrent();
    await h.settle();
    expect(h.backend.setSourcesCount, 3, reason: 'one quiet retry of t2');
    expect(h.engine.snapshot.track!.id, 't2');
    await h.dispose();
  });

  test('a call during a fade silences both, and the fade comes back after it',
      () async {
    final h = await fading();

    h.backend.beginInterruption();
    await h.settle();

    expect(h.backend.state.playing, isFalse);
    expect(h.backend.incomingPlaying, isFalse);
    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.volume, closeTo(0.501, 0.001));

    await h.backend.endInterruption();
    await h.settle();
    h.backend.emitPosition(_nearEnd + const Duration(seconds: 1));
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't1');
    expect(fades(h), 2);
    expect(h.backend.incomingPlaying, isTrue);
    await h.dispose();
  });

  test('headphones pulled while the next song loads: nothing starts', () async {
    final gate = Completer<void>();
    final h = await fading(incomingGate: gate);

    h.backend.unplugHeadphones();
    await h.settle();
    gate.complete();
    await h.settle();

    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.incomingPlaying, isFalse);
    expect(h.backend.state.playing, isFalse);
    await h.dispose();
  });

  test(
      'a next song still loading when this one ends is loaded, not skipped over',
      () async {
    final h = await fading(incomingGate: Completer<void>());

    h.backend.finishCurrent();
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    expect(h.backend.state.playing, isTrue);
    await h.dispose();
  });

  test('Next does not wait for a next song that is still loading', () async {
    final h = await fading(incomingGate: Completer<void>());

    await h.engine.skipNext().timeout(const Duration(seconds: 2));
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.currentUid, uidOf(h, 't2'));
    await h.dispose();
  });

  test('another song put next during a fade: the old one does not take over',
      () async {
    final h = await fading();

    await h.engine.playNext(trackRow('t9', albumId: 'alb-9'));
    await h.settle();

    expect(h.backend.incoming?.uid, isNot(uidOf(h, 't2')));
    h.backend.finishCurrent();
    await h.settle();
    expect(h.engine.snapshot.track!.id, 't9');
    expect(h.backend.currentUid, uidOf(h, 't9'));
    await h.dispose();
  });

  test('repeat-one does not fade a song into itself', () async {
    final h = await Harness.start(tracks: 2);
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', album: 'Night Drive', albumId: 'alb-night'),
      trackRow('t2', album: 'Paper Kites', albumId: 'alb-paper'),
    ]);
    h.engine.setRepeat(RepeatKind.one);
    await h.settle();

    h.backend
        .emitPosition(const Duration(minutes: 3) - const Duration(seconds: 5));
    await h.settle();

    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.calls.where((c) => c.startsWith('crossfadeTo')), isEmpty);
    expect(h.engine.snapshot.track!.id, 't1');
    await h.dispose();
  });
}
