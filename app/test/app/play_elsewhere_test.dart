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

/// P2-09 rules 10a and 10b (B-171, the checks of 5 Dec 2026): the real player and the real sync, a phone that is quiet while the person's
/// tablet plays. Every Play the person makes on the phone goes on where the music is, not where the phone's copy of it was last put; a
/// phone that is not hearing the live channel asks the server before it sounds.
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

  /// How the phone reaches the server; a test may put one without a device id in its place.
  late EncoreApi phone;

  /// Whether the live channel is connected, and the two-second limits of the questions asked before a Play (rule 10b).
  late bool lineUp;
  late List<void Function()> deadlines;

  EncoreApi api(String? device) => EncoreApi(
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
    lineUp = true;
    deadlines = [];
    phone = api('dv_phone');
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
      lineUp: () => lineUp,
      timer: (after, then) {
        if (after != const Duration(seconds: 2)) return Timer(after, then);
        // Held for the test to fire: no test waits two real seconds.
        final held = Timer(const Duration(hours: 1), () {});
        deadlines.add(() {
          if (!held.isActive) return;
          held.cancel();
          then();
        });
        return held;
      },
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

  // Rule 10b (B-171, the second half): out of sight the live channel is closed, so what this phone last heard may be long wrong.

  /// A phone that showed the tablet's song and then stopped hearing anything.
  Future<void> deafAfterOpening() async {
    await openedWhileTheTabletPlays();
    lineUp = false;
  }

  int claimsOfThePhone() =>
      server.claims.where((c) => c.device == 'dv_phone').length;

  /// What this phone wrote after the first [before] writes the server took.
  Map<String, Object?> firstWriteAfter(int before) =>
      server.playbackWrites[before];

  Future<String> anotherSong() async {
    final other = server.addRef('Other song', 'The Comets');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: other,
        title: 'Other song',
        artist: const Value('The Comets'),
        durationSec: const Value(200)));
    return other;
  }

  Future<void> tabletMovesOnTo(String other,
      {required int positionMs, bool playing = true}) async {
    final tablet = api('dv_tablet');
    final claim = (await tablet.claimPlayback(Duration.zero)).valueOrNull!;
    await tablet.putPlayback(EncorePlaybackState(
        ref: other,
        positionMs: positionMs,
        queue: [song, other],
        index: 1,
        context: 'playlist:evening',
        shuffle: false,
        repeat: 'off',
        playing: playing,
        rev: claim.state.rev,
        updatedAt: 0));
  }

  test('unheard: the other device paused since, so Play starts at its pause',
      () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000, playing: false);
    later(const Duration(minutes: 3));
    final writes = server.playbackWrites.length;

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 80);
    expect(player.snapshot.isPlaying, isTrue);
    expect(claimsOfThePhone(), 1);
    expect((firstWriteAfter(writes)['positionMs']! as int) ~/ 1000, 80,
        reason: 'the first thing said carries the server\'s place');
    expect(storedSeconds(), 80);
  });

  test('unheard: still playing there, so Play goes on from where it has got to',
      () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 70000);
    later(const Duration(seconds: 12));

    await player.togglePlayPause();
    await settle();

    expect(backend.position.inSeconds, 82);
    expect(storedSeconds(), 82);
  });

  test('unheard: a holder silent for ten minutes is not counted on', () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 70000);
    later(const Duration(minutes: 10));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 70);
  });

  test('unheard: the other device went on to another song, so Play plays that',
      () async {
    final other = await anotherSong();
    await deafAfterOpening();
    await tabletMovesOnTo(other, positionMs: 30000);
    later(const Duration(seconds: 5));
    final writes = server.playbackWrites.length;

    await player.play();
    await settle();

    expect(player.snapshot.track?.id, other);
    expect(player.snapshot.isPlaying, isTrue);
    expect(backend.position.inSeconds, 35);
    expect(firstWriteAfter(writes)['ref'], other);
    expect((firstWriteAfter(writes)['positionMs']! as int) ~/ 1000, 35);
  });

  test('unheard, but nothing happened elsewhere: this phone\'s pause stands',
      () async {
    await sync.start();
    await player.playTracks([
      (await (db.select(db.tracks)..where((t) => t.id.equals(song)))
          .getSingle())
    ]);
    await settle();
    await player.seek(const Duration(seconds: 25));
    await player.pause();
    await settle();
    lineUp = false;
    later(const Duration(minutes: 3));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 25);
    expect(player.snapshot.isPlaying, isTrue);
  });

  test('unheard: this phone\'s own pause, then the other device went on',
      () async {
    // Shown the tablet's minute first, then taken over and paused here, further on.
    await openedWhileTheTabletPlays();
    await player.play();
    await settle();
    await player.seek(const Duration(seconds: 100));
    await player.pause();
    await settle();
    lineUp = false;
    later(const Duration(minutes: 3));
    await tabletPlays(positionMs: 130000, playing: false);
    later(const Duration(seconds: 5));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 130);
    expect(storedSeconds(), 130);
  });

  test('unheard: a place the person chose on the quiet phone is still kept',
      () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000);
    await player.seek(const Duration(seconds: 20));
    await settle();
    later(const Duration(seconds: 5));

    await player.play();
    await settle();

    expect(backend.position.inSeconds, 20);
  });

  test(
      'no answer in time: it plays what it holds, and the late answer moves nothing',
      () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000, playing: false);
    server.claimGate = Completer<void>();

    final pressed = player.play();
    await settle();
    expect(player.snapshot.isPlaying, isFalse, reason: 'it asks first');
    expect(player.snapshot.isLoading, isTrue);
    deadlines.single();
    await pressed;
    await settle();
    expect(player.snapshot.isPlaying, isTrue);
    expect(backend.position.inSeconds, 60);

    server.claimGate!.complete();
    server.claimGate = null;
    await settle();

    expect(backend.position.inSeconds, 60);
    expect(player.snapshot.isPlaying, isTrue);
    expect(server.playbackState['activeDevice'], 'dv_phone');
    expect(storedSeconds(), 60);
  });

  test(
      'a read stuck ahead of the question: the wait is still bounded, and its late answer replaces nothing while the song loads',
      () async {
    final other = await anotherSong();
    await deafAfterOpening();
    await tabletMovesOnTo(other, positionMs: 80000, playing: false);
    server.playbackGate = Completer<void>();
    unawaited(sync.refresh());
    await settle();
    backend.setSourcesGate = Completer<void>();

    final pressed = player.play();
    await settle();
    deadlines.single();
    await settle();
    // The read's answer arrives while the song is still loading.
    server.playbackGate!.complete();
    server.playbackGate = null;
    await settle();
    backend.setSourcesGate!.complete();
    backend.setSourcesGate = null;
    await pressed;
    await settle();

    expect(player.snapshot.isPlaying, isTrue);
    expect(player.snapshot.track?.id, song);
    expect(backend.position.inSeconds, 60);
    expect(claimsOfThePhone(), 1);
  });

  test('a pause pressed while the server is asked: it stays quiet', () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000);
    server.claimGate = Completer<void>();

    final pressed = player.play();
    await settle();
    await player.pause();
    server.claimGate!.complete();
    await pressed;
    await settle();

    expect(player.snapshot.isPlaying, isFalse);
    expect(backend.calls, isNot(contains('play')));
    // It shows where the music had got to, and the others are not told this phone is playing.
    expect(player.snapshot.position.inSeconds, 80);
    expect(server.playbackState['playing'], isFalse);
    expect(storedSeconds(), 80);
  });

  test('the headset key twice while asked: the second press means pause',
      () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000);
    server.claimGate = Completer<void>();

    final first = player.togglePlayPause();
    await settle();
    await player.togglePlayPause();
    server.claimGate!.complete();
    await first;
    await settle();

    expect(player.snapshot.isPlaying, isFalse);
    expect(claimsOfThePhone(), 1);
  });

  test('Play twice while asked: one question, one start', () async {
    await deafAfterOpening();
    await tabletPlays(positionMs: 80000, playing: false);
    server.claimGate = Completer<void>();

    final first = player.play();
    await settle();
    final second = player.play();
    await settle();
    server.claimGate!.complete();
    await Future.wait([first, second]);
    await settle();

    expect(backend.position.inSeconds, 80);
    expect(claimsOfThePhone(), 1);
  });

  test('with the server out of reach it plays at once', () async {
    await deafAfterOpening();
    server.online = false;

    await player.play();
    await settle();

    expect(player.snapshot.isPlaying, isTrue);
    expect(backend.position.inSeconds, 60);
  });

  test(
      'while a claim cannot be made yet, a write still learns the newer revision and gets through',
      () async {
    phone = api(null);
    await openedWhileTheTabletPlays(playing: false);
    await player.play();
    await settle();
    await player.pause();
    await settle();
    await tabletPlays(positionMs: 90000, playing: false);
    later(const Duration(seconds: 5));
    int puts() => server.calls['PUT /encore/api/v1/playback'] ?? 0;
    final before = puts();

    await player.seek(const Duration(seconds: 30));
    await settle();

    expect(puts() - before, lessThanOrEqualTo(2));
    expect(storedSeconds(), 30);
  });

  test('with the live channel connected nobody is asked before the sound',
      () async {
    await openedWhileTheTabletPlays();
    server.claimGate = Completer<void>();

    await player.play();
    await settle();

    expect(player.snapshot.isPlaying, isTrue);
    expect(deadlines, isEmpty);
    server.claimGate!.complete();
    server.claimGate = null;
    await settle();
  });
}
