import 'dart:async';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/playback_sync.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:encore/playback/source_resolver.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_audio_backend.dart';
import '../support/fake_encore_server.dart';

/// P2-09 rule 10a (B-171, the check of 5 Dec 2026): the real player and the real sync, a phone that is quiet while the person's tablet
/// plays. Every Play the person makes on the phone goes on where the music is, not where the phone's copy of it was last put.
class _Streams implements SourceResolver {
  @override
  Future<bool> isOnPhone(QueueItem item) async => false;
  @override
  Future<AudioSourceSpec> resolve(QueueItem item) async => AudioSourceSpec(
      uid: item.uid, uri: Uri.parse('https://srv/stream?id=${item.id}'));
}

void main() {
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  late AppDatabase db;
  late FakeEncoreServer server;
  late FakeAudioBackend backend;
  late PlaybackEngine player;
  late PlaybackSync sync;
  late StreamController<LiveEvent> events;
  late String song;
  late int serverId;
  late int now;

  EncoreApi api(String device) => EncoreApi(
        dio: Dio()..httpClientAdapter = server.adapter,
        baseUrl: () => Uri.parse('http://home.test:4540'),
        auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        deviceId: device,
      );

  Future<void> settle() => pumpEventQueue(times: 60);

  /// Time passes on the phone and on the server alike.
  void later(Duration time) {
    now += time.inMilliseconds;
    server.clockMs += time.inMilliseconds;
  }

  /// The tablet takes the music and says where it is.
  Future<void> tabletPlays(
      {required int positionMs,
      bool playing = true,
      bool heard = false}) async {
    final tablet = api('dv_tablet');
    final claim = (await tablet.claimPlayback(Duration.zero)).valueOrNull!;
    await tablet.putPlayback(EncorePlaybackState(
        ref: song,
        positionMs: positionMs,
        queue: [song],
        index: 0,
        context: 'playlist:evening',
        shuffle: false,
        repeat: 'off',
        playing: playing,
        rev: claim.state.rev,
        updatedAt: 0));
    if (heard) {
      events
          .add(LiveEvent('playback.changed', {'state': server.playbackState}));
    }
    await settle();
  }

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T',
        username: 'tester',
        endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
        capabilitiesJson: const Value('{"encore":true}'),
        createdAtMs: 0));
    server = FakeEncoreServer()
      ..clockMs = 10000000
      ..hasPlaybackClaim = true;
    song = server.addRef('Long song', 'The Comets');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: song,
        title: 'Long song',
        artist: const Value('The Comets'),
        durationSec: const Value(200)));
    backend = FakeAudioBackend();
    player = PlaybackEngine(
        backend: backend,
        resolver: _Streams(),
        store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
        lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids));
    events = StreamController<LiveEvent>.broadcast();
    now = 5000000;
    final phone = api('dv_phone');
    sync = PlaybackSync(
      player: player,
      api: () => phone,
      liveEvents: () => events.stream,
      lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids),
      ingest: (_) async {},
      revisions: MemoryPlaybackRevisionStore(),
      nowMs: () => now,
      steadyMs: () => now,
      suspended: () => false,
    );
  });

  tearDown(() async {
    await sync.dispose();
    await player.dispose();
    await events.close();
    await db.close();
  });

  /// A phone opened while the tablet plays at one minute: it shows the song there, quiet.
  Future<void> openedWhileTheTabletPlays({bool playing = true}) async {
    await tabletPlays(positionMs: 60000, playing: playing);
    await sync.start();
    await settle();
    expect(player.snapshot.track?.id, song);
    expect(player.snapshot.isPlaying, isFalse);
    expect(player.snapshot.position.inSeconds, 60);
  }

  int storedSeconds() => (server.playbackState['positionMs']! as int) ~/ 1000;

  test('Play on the quiet phone goes on where the music is, and says so',
      () async {
    await openedWhileTheTabletPlays();
    later(const Duration(seconds: 14));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 74);
    expect(server.playbackState['activeDevice'], 'dv_phone');
    expect(storedSeconds(), 74, reason: 'the shared place must not move back');
  });

  test('the headset button (play or pause, one key) does the same', () async {
    await openedWhileTheTabletPlays();
    later(const Duration(seconds: 14));

    await player.togglePlayPause();
    await settle();

    expect(backend.position.inSeconds, 74);
    expect(storedSeconds(), 74);
  });

  test('a phone that was just taken over goes on where the music is', () async {
    await sync.start();
    await player.playTracks([
      (await (db.select(db.tracks)..where((t) => t.id.equals(song)))
          .getSingle())
    ]);
    await settle();
    later(const Duration(seconds: 20));
    await tabletPlays(positionMs: 60000, heard: true);
    expect(player.snapshot.isPlaying, isFalse);
    later(const Duration(seconds: 10));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 70);
    expect(storedSeconds(), 70);
  });

  test(
      'right after a takeover, before the new holder has written, Play counts from when the old place was written',
      () async {
    await openedWhileTheTabletPlays();
    later(const Duration(seconds: 14));
    // A claim moves no place: the live word of it still names the old write, and carries no time of its own.
    await api('dv_laptop').claimPlayback(Duration.zero);
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await settle();

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 74);
  });

  test('a place the person chose on the quiet phone is kept', () async {
    await openedWhileTheTabletPlays();
    await player.seek(const Duration(seconds: 20));
    await settle();
    later(const Duration(seconds: 14));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 20);
  });

  test('where the other device has paused, Play goes on from its pause',
      () async {
    await openedWhileTheTabletPlays(playing: false);
    later(const Duration(seconds: 14));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 60);
  });

  test('the place never passes the end of the song', () async {
    await tabletPlays(positionMs: 190000);
    await sync.start();
    await settle();
    later(const Duration(seconds: 30));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 199);
  });
}
