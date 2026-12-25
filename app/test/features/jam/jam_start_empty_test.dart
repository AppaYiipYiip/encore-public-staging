import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/jam/jam_clock.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_wiring.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/providers.dart'
    show enginePlaybackFacadeProvider;
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';
import '../../support/fake_http.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// A live channel that answers the clock at once.
class _Channel implements JamChannel {
  @override
  int get server => 1;

  final StreamController<LiveEvent> frames = StreamController.broadcast();
  final StreamController<bool> up = StreamController.broadcast();

  Future<void> close() async {
    await frames.close();
    await up.close();
  }

  @override
  Stream<LiveEvent> get events => frames.stream;
  @override
  Stream<bool> get connection => up.stream;
  @override
  bool isConnected = true;
  @override
  void keep(bool needed) {}
  @override
  void hurry() {}

  @override
  bool send(Map<String, Object?> message) {
    scheduleMicrotask(() => frames.add(LiveEvent('jam.clock',
        {'type': 'jam.clock', 't0': message['t0'], 'serverMs': 1000})));
    return true;
  }
}

/// P4-02 R1 and R2 (B-170): a new Jam is empty - nothing of the phone's own queue goes into it - and the phone's
/// own listening is only paused where it is, then given back paused at the same place when the person leaves.
void main() {
  late AppDatabase db;
  late ServerSession session;
  late FakeEncoreServer encore;
  late FakeJamServer server;
  late FakePlaybackFacade player;
  late _Channel channel;
  late ProviderContainer container;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    final serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home',
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: const Value('{"encore":true}'),
          createdAtMs: 0,
        ));
    final row = await (db.select(db.servers)
          ..where((s) => s.id.equals(serverId)))
        .getSingle();
    encore = FakeEncoreServer();
    session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: row,
        password: 'x',
        dio: fakeDio(encore.adapter));
    server = FakeJamServer();
    player = FakePlaybackFacade(const PlaybackSnapshot(
      track: NowPlayingTrack(id: 'sr_2', title: 'The person\'s own song'),
      isPlaying: true,
      position: Duration(seconds: 42),
    ));
    player.queueState = QueueSnapshot(items: [
      QueueItem(uid: 1, id: 'sr_1', title: 'First'),
      QueueItem(uid: 2, id: 'sr_2', title: 'Second'),
    ], currentIndex: 1);
    channel = _Channel();
    container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      sessionProvider.overrideWith((ref) async => session),
      enginePlaybackFacadeProvider.overrideWithValue(player),
      jamServerProvider.overrideWith((ref) async => server),
      jamChannelProvider.overrideWithValue(channel),
      jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
      jamClockProvider.overrideWithValue((send) => JamClockSync(
          send: send,
          quickEvery: const Duration(milliseconds: 1),
          every: const Duration(hours: 1))),
    ]);
    container.listen(jamControllerProvider, (_, __) {});
    container.listen(jamSpeakerProvider, (_, __) {});
  });

  tearDown(() async {
    container.dispose();
    await channel.close();
    await session.dispose();
    await db.close();
  });

  JamController controller() => container.read(jamControllerProvider.notifier);
  JamSession jam() => container.read(jamControllerProvider);

  /// The first song somebody adds: from here the Jam has the player.
  Future<void> firstSong() async {
    server.now = answerOf(snapshot(rev: 2, entries: const [1]));
    await controller().addSong((ref: 'sr_1', song: {'title': 'First in'}));
    await pumpEventQueue(times: 50);
  }

  test(
      'a new Jam is empty and leaves the own music playing; the first song takes the player, and the own queue is the same',
      () async {
    server.now = answerOf(snapshot(entries: const []));
    await controller().start();
    await pumpEventQueue(times: 50);

    expect(server.startedWith, isNull,
        reason: 'nothing of the phone\'s queue goes into a new Jam');
    expect(jam().inJam, isTrue);
    expect(jam().jam!.queue, isEmpty);
    expect(player.calls, isEmpty, reason: 'alone in an empty Jam');
    expect(player.snapshot.isPlaying, isTrue);

    await firstSong();
    expect(player.calls, contains('yield'),
        reason: 'the own player is stopped, keeping its place');
    expect([for (final i in player.queueState.items) i.id], ['sr_1', 'sr_2'],
        reason: 'the own queue is not changed or cleared');
    expect(player.queueState.currentIndex, 1);
    expect(player.snapshot.position, const Duration(seconds: 42));
  });

  test('leaving a Jam that was never used touches nothing', () async {
    server.now = answerOf(snapshot(entries: const []));
    await controller().start();
    await pumpEventQueue(times: 50);
    server.now = answerOf(null);
    await controller().leave();
    await pumpEventQueue(times: 50);

    expect(player.calls, isEmpty);
    expect(player.snapshot.isPlaying, isTrue);
  });

  test('a song picked in Search for the Jam is one a person added (H-phone-9)',
      () async {
    server.now = answerOf(snapshot(entries: const []));
    await controller().start();
    await pumpEventQueue(times: 50);

    final taken =
        await controller().addSong((ref: 'sr_9', song: {'title': 'Picked'}));

    expect(taken, isTrue);
    expect(server.sent.last.command.json,
        {'op': 'add', 'ref': 'sr_9', 'at': 'end', 'queued': true});
  });

  test(
      'leaving gives the person their own queue back, paused at the same place',
      () async {
    server.now = answerOf(snapshot(entries: const []));
    await controller().start();
    await pumpEventQueue(times: 50);
    await firstSong();

    server.now = answerOf(null);
    await controller().leave();
    await pumpEventQueue(times: 50);

    expect(jam().inJam, isFalse);
    expect(player.calls, contains('restorePaused(2, at=1)'));
    expect([for (final i in player.queueState.items) i.id], ['sr_1', 'sr_2']);
    expect(player.queueState.currentIndex, 1);
    expect(player.snapshot.position, const Duration(seconds: 42));
    expect(player.snapshot.isPlaying, isFalse, reason: 'back, but paused');
  });

  test(
      'leaving while the server does not answer still gives the person their own music back, paused',
      () async {
    server.now = answerOf(snapshot(entries: const []));
    await controller().start();
    await pumpEventQueue(times: 50);
    await firstSong();

    player.calls.clear();
    // The leave itself, then the look the app makes afterwards: both get no answer.
    server.replies
      ..add(Result.err(const NetworkFailure('No connection')))
      ..add(Result.err(const NetworkFailure('No connection')));
    await controller().leave();
    await pumpEventQueue(times: 50);

    expect(jam().inJam, isFalse);
    expect(player.calls, contains('restorePaused(2, at=1)'));
    expect([for (final i in player.queueState.items) i.id], ['sr_1', 'sr_2']);
    expect(player.queueState.currentIndex, 1);
    expect(player.snapshot.isPlaying, isFalse,
        reason: 'the person\'s music never starts by itself');
  });
}
