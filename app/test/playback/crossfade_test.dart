import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/factories.dart';
import 'playback_engine_test.dart' show Harness;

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

  test('Next during a fade ends on the next song once', () async {
    final h = await Harness.start(tracks: 3);
    await h.engine.setCrossfadeSeconds(6);
    await h.engine.playTracks([
      trackRow('t1', album: 'Night Drive', albumId: 'alb-night'),
      trackRow('t2', album: 'Paper Kites', albumId: 'alb-paper'),
      trackRow('t3', album: 'Low Tide', albumId: 'alb-tide'),
    ]);
    await h.settle();

    expect(h.window, ['t1'],
        reason: 'a pair that will fade is not in the gapless window');

    h.backend
        .emitPosition(const Duration(minutes: 3) - const Duration(seconds: 5));
    await h.settle();
    expect(h.backend.isCrossfading, isTrue);

    await h.engine.skipNext();
    await h.settle();

    expect(h.engine.snapshot.track!.id, 't2');
    expect(h.backend.isCrossfading, isFalse);
    expect(h.backend.state.playing, isTrue);
    expect(h.backend.volume, greaterThan(0),
        reason: 'never playing while silent');
    expect(h.engine.snapshot.track!.id, isNot('t3'));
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
