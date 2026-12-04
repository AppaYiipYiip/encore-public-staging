import 'dart:async';

import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../playback/playback_engine_test.dart' show Harness;
import '../../support/fake_jam_server.dart';

/// A Jam that pauses and starts again, on the real player over a platform player that behaves around a call as the phone's does (B-142,
/// B-150): what is heard, and whether a song had to be loaded again.

class _Songs implements JamSongPlayer {
  _Songs(this.h);

  final Harness h;

  @override
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached}) async {
    final track = h.tracks[entry.entry - 1];
    reached?.call();
    if (playing) {
      await h.engine.playTracks([track]);
      await h.engine.seek(at());
    } else {
      await h.engine.restorePausedQueue([QueueItem.fromTrack(track, uid: 1)],
          currentIndex: 0,
          position: at(),
          shuffle: false,
          repeat: RepeatKind.off,
          context: 'jam');
    }
    return true;
  }

  @override
  Future<void> prepare(List<JamEntry> entries) async {}
}

class _Never implements Timer {
  @override
  void cancel() {}
  @override
  bool get isActive => true;
  @override
  int get tick => 0;
}

void main() {
  late Harness h;
  late JamSpeaker speaker;
  late StreamController<JamInterruption> system;
  late int where; // where the Jam says the song is
  var rev = 0;

  Future<void> settle() => pumpEventQueue(times: 60);

  setUp(() async {
    h = await Harness.start();
    system = StreamController();
    where = 0;
    rev = 0;
    speaker = JamSpeaker(
      facade: h.engine,
      songs: _Songs(h),
      send: (_) async => true,
      positionNowMs: () => where,
      clockReady: () => true,
      notify: (_) {},
      ownSpeed: () => 1,
      interruptions: system.stream,
      monotonicMs: () => 100000,
      periodic: (_, __) => _Never(),
      later: (_, __) => _Never(),
    )..attach();
  });

  tearDown(() async {
    speaker.dispose();
    await system.close();
    await h.dispose();
  });

  Future<void> jam(
      {required bool playing, required int at, int index = 0}) async {
    where = at;
    rev++;
    await speaker.onSession(inJam(snapshot(
        rev: rev, playing: playing, anchorMs: rev, posMs: at, index: index)));
    await settle();
  }

  /// The Jam plays and this phone's player has got to [ms].
  Future<void> playingAt(int ms) async {
    await jam(playing: true, at: 0);
    h.backend.emitPosition(Duration(milliseconds: ms));
    await settle();
    expect(h.backend.state.playing, isTrue);
  }

  /// The system tells the platform player first, then the Jam (one event, in that order).
  Future<void> callBegins() async {
    h.backend.beginInterruption();
    system.add(JamInterruption.began);
    await settle();
  }

  Future<void> callEnds() async {
    await h.backend.endInterruption();
    system.add(JamInterruption.ended);
    await settle();
  }

  int loads() => h.backend.setSourcesCount;

  test('a paused Jam keeps the song loaded: the next start is only a play',
      () async {
    await playingAt(20000);
    final before = loads();
    h.backend.calls.clear();

    await jam(playing: false, at: 20100);
    expect(h.backend.state.playing, isFalse);
    await jam(playing: true, at: 20100);

    expect(h.backend.state.playing, isTrue);
    expect(loads(), before, reason: 'nothing had to be fetched again');
    expect(h.backend.calls, isNot(contains('stop')));
  });

  test('a place dragged to while paused is reached without loading again',
      () async {
    await playingAt(20000);
    final before = loads();
    await jam(playing: false, at: 20100);

    await jam(playing: false, at: 90000);
    expect(h.backend.position, const Duration(milliseconds: 90000));
    expect(h.backend.state.playing, isFalse);
    await jam(playing: true, at: 90000);

    expect(h.backend.state.playing, isTrue);
    expect(loads(), before);
  });

  test(
      'a song chosen while the Jam is paused is loaded then: the start is only a start',
      () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);

    await jam(playing: false, at: 0, index: 1);
    expect(h.backend.state.playing, isFalse);
    expect(h.engine.snapshot.track?.id, h.tracks[1].id);
    final before = loads();
    h.backend.calls.clear();
    await jam(playing: true, at: 0, index: 1);

    expect(h.backend.state.playing, isTrue);
    expect(loads(), before);
    expect(h.backend.calls.where((c) => c.startsWith('seek')), isEmpty,
        reason: 'it stands where the Jam starts it');
  });

  test(
      'a Jam joined while paused: the song is ready, and silent until it starts',
      () async {
    await jam(playing: false, at: 45000);
    expect(h.backend.state.playing, isFalse);
    expect(h.backend.sources, isNotEmpty);
    final before = loads();
    h.backend.calls.clear();

    await jam(playing: true, at: 45000);

    expect(h.backend.state.playing, isTrue);
    expect(loads(), before);
    expect(h.backend.calls.where((c) => c.startsWith('seek')), isEmpty,
        reason: 'it was loaded where the Jam stands');
    expect(h.engine.snapshot.position, const Duration(milliseconds: 45000));
  });

  test('a call during a paused Jam: nothing sounds when it ends', () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);

    await callBegins();
    await callEnds();
    expect(h.backend.state.playing, isFalse);

    await jam(playing: true, at: 30000);
    expect(h.backend.state.playing, isTrue);
    expect(h.engine.snapshot.position, const Duration(milliseconds: 30000));
  });

  test('the Jam pauses during a call: nothing sounds when it ends', () async {
    await playingAt(20000);

    await callBegins();
    await jam(playing: false, at: 20100);
    await callEnds();

    expect(h.backend.state.playing, isFalse);
  });

  test(
      'a call that reaches the player just before the Jam pauses, and the Jam just after: silent after it',
      () async {
    await playingAt(20000);

    h.backend.beginInterruption(); // the player is paused and remembers
    await jam(playing: false, at: 20100); // the Jam does not know of the call
    system.add(JamInterruption.began);
    await settle();
    await callEnds();

    expect(h.backend.state.playing, isFalse);
  });

  test(
      'another app takes the sound for good during a paused Jam: silent until asked for',
      () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);

    await callBegins(); // and never ends
    await jam(playing: true, at: 20100);
    expect(h.backend.state.playing, isFalse);
    await speaker.resumeHere();
    await settle();
    expect(h.backend.state.playing, isTrue);
  });

  test(
      'a stream that dies in a paused Jam starts nothing; the next start loads it at the Jam\'s place',
      () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);
    final before = loads();

    h.backend.failCurrent();
    await settle();
    expect(h.backend.state.playing, isFalse);
    expect(loads(), before);

    await jam(playing: true, at: 45000);
    expect(h.backend.state.playing, isTrue);
    expect(loads(), before + 1);
    expect(h.engine.snapshot.position, const Duration(milliseconds: 45000));
  });

  test('a paused Jam never leaves this phone sounding', () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);
    await h.backend
        .play(); // something outside the Jam started the platform player
    await settle();

    await jam(playing: false, at: 50000);

    expect(h.backend.state.playing, isFalse);
  });

  test('a song that fails right after a start is tried again', () async {
    await playingAt(20000);
    await jam(playing: false, at: 20100);
    await jam(playing: true, at: 20100);
    final before = loads();

    h.backend.failCurrent();
    await settle();

    expect(loads(), before + 1);
    expect(h.backend.state.playing, isTrue);
  });
}
