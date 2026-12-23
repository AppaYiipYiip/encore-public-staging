import 'dart:async';

import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../playback/playback_engine_test.dart' show FakeResolver;
import '../support/fake_audio_backend.dart';
import '../support/fake_jam_server.dart';

/// What the real `SessionJamSongPlayer` does with a Jam's song (jam_song_player.dart): the
/// library's row goes into the engine under the Jam's own source, replacing what the player held.
class _JamSongs implements JamSongPlayer {
  _JamSongs(this._engine, this._song);

  final PlaybackFacade _engine;
  final TrackRow _song;

  @override
  Future<bool> load(
    JamEntry entry, {
    required Duration Function() at,
    required bool playing,
    void Function()? reached,
  }) async {
    reached?.call();
    if (playing) {
      await _engine.playTracks([_song], sourceName: 'Jam', sourceId: 'jam');
    } else {
      await _engine.restorePausedQueue(
        [QueueItem.fromTrack(_song, uid: 1)],
        currentIndex: 0,
        position: at(),
        shuffle: false,
        repeat: RepeatKind.off,
        context: 'jam',
      );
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

/// P4-02 R2: a Jam may take the player, but a kill during it must not leave the Jam's song (or
/// its place) in the person's store as theirs. This is the real save and restore: the engine's
/// own store in the database, then a new engine instance over the same database.
void main() {
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  late AppDatabase db;
  late int serverId;
  late List<TrackRow> tracks;

  PlaybackEngine engine() => PlaybackEngine(
        backend: FakeAudioBackend(),
        resolver: FakeResolver(),
        store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
        lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids),
      );

  DbPlaybackStateStore store() =>
      DbPlaybackStateStore(SyncStateStore(db, serverId));

  /// The Jam takes the player and loads its song into it, as a speaker does.
  Future<JamSpeaker> jamOn(PlaybackEngine player, TrackRow song,
      {int atMs = 0}) async {
    final speaker = JamSpeaker(
      facade: player,
      songs: _JamSongs(player, song),
      send: (_) async => true,
      positionNowMs: () => atMs,
      clockReady: () => true,
      notify: (_) {},
      ownSpeed: () => 1,
      periodic: (_, __) => _Never(),
      later: (_, __) => _Never(),
    )..attach();
    await speaker.onSession(
      inJam(
        snapshot(
          playing: true,
          entries: const [1],
          devices: [device('pn_me', 'dv_me')],
        ),
      ),
    );
    await pumpEventQueue(times: 60);
    return speaker;
  }

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(
          ServersCompanion.insert(
            name: 'T',
            username: 'tester',
            endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
            capabilitiesJson: const Value('{"encore":true}'),
            createdAtMs: 0,
          ),
        );
    for (final n in ['a', 'b', 'c', 'd']) {
      await db.into(db.tracks).insert(
            TracksCompanion.insert(
              serverId: serverId,
              id: 'nd-$n',
              title: 'Song $n',
              artist: const Value('Artist'),
              album: const Value('Album'),
              durationSec: const Value(200),
            ),
          );
    }
    tracks = await (db.select(
      db.tracks,
    )..orderBy([(t) => OrderingTerm.asc(t.id)]))
        .get();
  });

  tearDown(() => db.close());

  test(
      'after a kill during a Jam the queue that comes back is the person\'s own, not the Jam\'s song',
      () async {
    final first = engine();
    addTearDown(first.dispose);
    // The person listens to an album, on its second song, 42 seconds in.
    await first.playTracks(
      tracks.sublist(0, 3),
      startIndex: 1,
      sourceName: 'The Walk',
      sourceId: 'al3',
    );
    await first.seek(const Duration(seconds: 42));
    await pumpEventQueue();

    final speaker = await jamOn(first, tracks[3]);
    addTearDown(speaker.dispose);

    // What the store holds while the Jam has the player: still the person's own list and place.
    final saved = await store().load();
    expect(
      saved!.queue['ids'],
      ['nd-a', 'nd-b', 'nd-c'],
      reason: 'the Jam\'s song is not saved as the person\'s queue',
    );
    expect(saved.queue['cursor'], 1, reason: 'still on the song I was on');
    expect(saved.sourceId, 'al3', reason: 'still what I was playing from');
    expect(saved.positionMs, 42000, reason: 'still at my place');
    final progress = await store().loadProgress();
    expect(progress!.itemId, 'nd-b');
    expect(progress.positionMs, 42000);

    // The app is killed: nothing of the Jam's way back (`_release`) runs.
    speaker.dispose();
    await first.dispose();

    // The app opens again, offline: the start path is the engine's restore over the same database.
    final next = engine();
    addTearDown(next.dispose);
    await next.restore();
    await pumpEventQueue();

    expect(
      next.queue.items.map((i) => i.id),
      ['nd-a', 'nd-b', 'nd-c'],
      reason: 'P4-02 R2: my own queue comes back',
    );
    expect(next.queue.currentIndex, 1, reason: 'at the song I was on');
    expect(
      next.snapshot.sourceName,
      'The Walk',
      reason: 'the player still says what I was playing from',
    );
    expect(
      next.snapshot.position,
      const Duration(seconds: 42),
      reason: 'at the place I was',
    );
  });

  test('a Jam moving the player does not move the person\'s saved place',
      () async {
    final first = engine();
    addTearDown(first.dispose);
    await first.playTracks(
      tracks.sublist(0, 3),
      startIndex: 1,
      sourceName: 'The Walk',
      sourceId: 'al3',
    );
    await first.seek(const Duration(seconds: 42));
    await pumpEventQueue();

    // The Jam plays the very song the person was on: only the place tells them apart.
    final speaker = await jamOn(first, tracks[1], atMs: 7000);
    addTearDown(speaker.dispose);
    await first.seek(const Duration(seconds: 7));
    await pumpEventQueue();

    final progress = await store().loadProgress();
    expect(progress!.itemId, 'nd-b');
    expect(
      progress.positionMs,
      42000,
      reason: 'the Jam\'s place is not saved as the person\'s',
    );

    speaker.dispose();
    await first.dispose();

    final next = engine();
    addTearDown(next.dispose);
    await next.restore();
    await pumpEventQueue();
    expect(
      next.snapshot.position,
      const Duration(seconds: 42),
      reason: 'P4-02 R2: back at my place, not the Jam\'s',
    );
  });

  test(
      'with nothing of the person\'s before the Jam, a kill during it brings nothing of the Jam back',
      () async {
    final first = engine();
    addTearDown(first.dispose);
    final speaker = await jamOn(first, tracks[3]);
    addTearDown(speaker.dispose);

    expect(await store().load(), isNull,
        reason: 'the Jam\'s song is not saved as the person\'s queue');
    expect(await store().loadProgress(), isNull, reason: 'nor its place');

    speaker.dispose();
    await first.dispose();

    final next = engine();
    addTearDown(next.dispose);
    await next.restore();
    await pumpEventQueue();
    expect(next.queue.items, isEmpty);
    expect(next.snapshot.track, isNull,
        reason: 'nothing of the Jam is left as mine');
  });
}
