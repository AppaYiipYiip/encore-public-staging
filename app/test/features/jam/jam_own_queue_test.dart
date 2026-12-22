import 'dart:async';

import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../playback/playback_engine_test.dart' show Harness;
import '../../support/fake_jam_server.dart';

/// P4-02 R2 on the real player: the person's own listening is only paused where it is while a Jam has the player, and comes back -
/// paused, at the same song, place, order and name - when the Jam ends or this phone leaves. A Jam song is never kept as the person's.
class _Songs implements JamSongPlayer {
  _Songs(this.h);

  final Harness h;

  /// What the real SessionJamSongPlayer does with a Jam song: the library's row goes into the engine under the Jam's own source.
  @override
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached}) async {
    final track = h.tracks[entry.entry - 1];
    reached?.call();
    if (playing) {
      await h.engine.playTracks([track], sourceName: 'Jam', sourceId: 'jam');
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
  var rev = 0;

  Future<void> settle() => pumpEventQueue(times: 60);

  setUp(() async {
    h = await Harness.start();
    system = StreamController();
    rev = 0;
    speaker = JamSpeaker(
      facade: h.engine,
      songs: _Songs(h),
      send: (_) async => true,
      positionNowMs: () => 0,
      clockReady: () => true,
      notify: (_) {},
      ownSpeed: () => 1,
      interruptions: system.stream,
      periodic: (_, __) => _Never(),
      later: (_, __) => _Never(),
    )..attach();
  });

  tearDown(() async {
    speaker.dispose();
    await system.close();
    await h.dispose();
  });

  Future<void> jam({required bool playing, bool playsHere = true}) async {
    rev++;
    await speaker.onSession(inJam(snapshot(
        rev: rev,
        playing: playing,
        anchorMs: rev,
        devices: [device('pn_me', 'dv_me', plays: playsHere)])));
    await settle();
  }

  /// The person was listening on this phone: three songs from an album, on the second, 42 seconds in, with shuffle and repeat on.
  Future<void> listening() async {
    await h.engine.playTracks(h.tracks.sublist(0, 3),
        startIndex: 1, sourceName: 'The Walk', sourceId: 'al3');
    h.engine.toggleShuffle();
    h.engine.setRepeat(RepeatKind.all);
    h.backend.emitPosition(const Duration(seconds: 42));
    await settle();
    expect(h.engine.snapshot.isPlaying, isTrue);
    expect(h.engine.snapshot.position, const Duration(seconds: 42));
  }

  /// What the person's player holds, as the app shows it.
  String held() {
    final q = h.engine.queue;
    final s = h.engine.snapshot;
    return '${[for (final i in q.items) i.id].join(',')} at ${q.currentIndex}'
        ' shuffle=${s.shuffle} repeat=${s.repeat.name}';
  }

  test(
      'the person\'s list comes back paused, at its song and place, with its name, order and repeat',
      () async {
    await listening();
    final before = held();

    await jam(playing: true);
    expect(h.engine.snapshot.sourceId, 'jam',
        reason: 'the Jam has the player while it lasts');

    await speaker.onSession(const JamSession());
    await settle();

    final back = h.engine.snapshot;
    expect(back.isPlaying, isFalse, reason: 'back, but paused');
    expect(h.backend.state.playing, isFalse,
        reason: 'the person\'s music never starts by itself');
    expect(back.track?.id, h.tracks[1].id, reason: 'the same song');
    expect(back.position, const Duration(seconds: 42),
        reason: 'the same place');
    expect(back.sourceName, 'The Walk',
        reason: 'the player still says what it was playing from');
    expect(back.sourceId, 'al3');
    expect(held(), before,
        reason: 'the same list in the same order, still shuffled, repeat kept');
  });

  test('the place is where the song had got to when the Jam took the player',
      () async {
    await listening();
    // The song plays on. Nothing else about the player changes, so its snapshot is not built again.
    h.backend.emitPosition(const Duration(seconds: 90));
    await settle();

    await jam(playing: true);
    await speaker.onSession(const JamSession());
    await settle();

    expect(h.engine.snapshot.position, const Duration(seconds: 90));
  });

  test('a place chosen while the player was not loaded is kept too', () async {
    await h.engine.restorePausedQueue(
        [QueueItem.fromTrack(h.tracks[1], uid: 1)],
        currentIndex: 0,
        position: const Duration(seconds: 5),
        shuffle: false,
        repeat: RepeatKind.off);
    await h.engine.seek(const Duration(seconds: 120)); // the bar is dragged
    await settle();

    await jam(playing: true);
    await speaker.onSession(const JamSession());
    await settle();

    expect(h.engine.snapshot.position, const Duration(seconds: 120));
  });

  test(
      'with nothing of the person\'s before, the Jam\'s song is not left as theirs',
      () async {
    expect(h.engine.queue.items, isEmpty);
    await jam(playing: true);
    expect(h.engine.queue.items, isNotEmpty,
        reason: 'the Jam put its song into the player');

    await speaker.onSession(const JamSession());
    await settle();

    expect(h.engine.queue.items, isEmpty,
        reason: 'nothing was the person\'s before the Jam');
    expect(h.engine.snapshot.track, isNull);
    expect(h.engine.snapshot.sourceId, isNot('jam'));
  });

  test(
      'turning this phone off as a speaker and on again keeps the person\'s place',
      () async {
    await listening();
    final before = held();

    await jam(playing: true);
    await jam(playing: true, playsHere: false); // handed to another phone
    await jam(playing: true); // and back

    await speaker.onSession(const JamSession());
    await settle();

    expect(held(), before);
    expect(h.engine.snapshot.position, const Duration(seconds: 42));
    expect(h.engine.snapshot.isPlaying, isFalse);
  });

  test('leaving and rejoining at once gives the same list back, not the Jam\'s',
      () async {
    await listening();
    final before = held();

    await jam(playing: true);
    await speaker.onSession(const JamSession());
    await settle();
    await jam(playing: true);
    await speaker.onSession(const JamSession());
    await settle();

    expect(held(), before);
    expect(h.engine.snapshot.track?.id, h.tracks[1].id);
    expect(h.engine.snapshot.isPlaying, isFalse);
  });
}
