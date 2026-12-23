import 'dart:async';

import 'package:audio_service/audio_service.dart';
import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/connection.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:encore/playback/source_resolver.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_audio_backend.dart';
import '../support/fake_encore_server.dart';
import '../support/reachability.dart';

/// The app's own sentence for a song it could not get from the server: the one
/// the end of a long wait says, never when the server has just answered.
const String serverAwayWords =
    "Can't reach your server yet. Check your connection and try again.";

/// P2-09 rules 8a and 10b (B-175 and B-171, the checks of 5 Dec 2026): the wiring the app itself uses, from its providers to a real
/// session and player. A phone that sounds keeps its live channel when the app leaves the screen; a Play on a phone whose channel is
/// not connected asks the server before it sounds.
class _Streams implements SourceResolver {
  @override
  Future<bool> isOnPhone(QueueItem item) async => false;
  @override
  Future<AudioSourceSpec> resolve(QueueItem item) async => AudioSourceSpec(
      uid: item.uid, uri: Uri.parse('https://srv/stream?id=${item.id}'));
}

/// The phone's own way to the server, which a test can close (the person's other device keeps its own).
class _Link implements HttpClientAdapter {
  _Link(this.inner);

  final HttpClientAdapter inner;
  bool open = true;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    if (!open) {
      throw DioException.connectionError(
          requestOptions: options, reason: 'the way is closed');
    }
    return inner.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

/// The app's playback wiring around a signed-in phone and a fake server.
class _App {
  _App._(
      this.db,
      this.serverId,
      this.encore,
      this.session,
      this.backend,
      this.engine,
      this.container,
      this.song,
      this.link,
      this._reach,
      this.clock);

  final AppDatabase db;
  final int serverId;
  final FakeEncoreServer encore;
  final ServerSession session;
  final FakeAudioBackend backend;
  final PlaybackEngine engine;
  final ProviderContainer container;
  final String song;
  final _Link link;
  final List<ServerReachability> _reach;

  /// The player's time, moved by a test to see a long wait.
  final FakeClock clock;

  /// What the app has just found out about reaching its server.
  Future<void> reach(ServerReachability found) async {
    _reach[0] = found;
    container.invalidate(serverReachabilityProvider);
    container.read(serverReachabilityProvider);
    await pumpEventQueue(times: 50);
  }

  static Future<_App> start(
      {Future<void> Function(_App app)? before,
      Duration loadTimeout = const Duration(seconds: 12)}) async {
    final db = AppDatabase(NativeDatabase.memory());
    final serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'Home',
        username: 'tester',
        endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
        capabilitiesJson: const Value('{"encore":true}'),
        createdAtMs: 0));
    final server = await (db.select(db.servers)
          ..where((s) => s.id.equals(serverId)))
        .getSingle();
    final encore = FakeEncoreServer()
      ..clockMs = 10000000
      ..hasPlaybackClaim = true;
    final song = await addSong(db, serverId, encore, 'Long song');
    final store = InMemoryCredentialStore();
    await store.writeSecret(
        'encore.device.$serverId', EncoreDevice.encode('ed_saved', 'dv_phone'));
    final link = _Link(encore.adapter);
    final session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: server,
        password: 'x',
        credentialStore: store,
        dio: Dio()..httpClientAdapter = link);
    await session.start();
    final backend = FakeAudioBackend();
    final reach = [ServerReachability.ok];
    final clock = FakeClock(DateTime.utc(2026, 12, 1, 9));
    final engine = PlaybackEngine(
        backend: backend,
        resolver: _Streams(),
        store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
        lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids),
        loadTimeout: loadTimeout,
        reachability: () => reach[0],
        recheck: () async => reach[0],
        // A test moves the clock; the retry timer must not run in between.
        serverRetryDelays: const [Duration(hours: 1)],
        clock: clock);
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      activeServerIdProvider.overrideWith((ref) => Stream.value(serverId)),
      serverReachabilityProvider
          .overrideWith(() => ReachabilityFrom(() => reach[0])),
      playbackEngineProvider.overrideWith((ref) async {
        ref.listen(serverReachabilityProvider, (_, __) {});
        tryWhatWaitedWhenTheServerIsBack(ref, engine);
        return engine;
      }),
      sessionProvider.overrideWith((ref) async => session),
      relinkQueueProvider.overrideWith((ref) {}),
    ]);
    final app = _App._(db, serverId, encore, session, backend, engine,
        container, song, link, reach, clock);
    addTearDown(() async {
      container.dispose();
      await engine.dispose();
      await session.dispose();
      await db.close();
    });
    await before?.call(app);
    await container.read(sessionProvider.future);
    container.listen(playbackSyncProvider, (_, __) {});
    await pumpEventQueue(times: 200);
    return app;
  }

  static Future<String> addSong(AppDatabase db, int serverId,
      FakeEncoreServer encore, String title) async {
    final id = encore.addRef(title, 'The Comets');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: id,
        title: title,
        artist: const Value('The Comets'),
        durationSec: const Value(200)));
    return id;
  }

  /// The person's tablet takes the music and says, paused, where it is.
  Future<void> tabletPausesOn(String ref, int positionMs) =>
      _tablet(ref, positionMs, playing: false);

  /// The person's tablet takes the music and plays.
  Future<void> tabletPlaysOn(String ref, int positionMs) =>
      _tablet(ref, positionMs, playing: true);

  Future<void> _tablet(String ref, int positionMs,
      {required bool playing}) async {
    final tablet = EncoreApi(
        dio: Dio()..httpClientAdapter = encore.adapter,
        baseUrl: () => Uri.parse('http://home.test:4540'),
        auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        deviceId: 'dv_tablet');
    final claim = (await tablet.claimPlayback(Duration.zero)).valueOrNull!;
    await tablet.putPlayback(EncorePlaybackState(
        ref: ref,
        positionMs: positionMs,
        queue: [ref],
        index: 0,
        context: 'playlist:evening',
        shuffle: false,
        repeat: 'off',
        playing: playing,
        rev: claim.state.rev,
        updatedAt: 0));
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  test(
      'B-175: the app\'s own sound holds the session\'s live channel out of sight',
      () async {
    final app = await _App.start();

    await app.engine.playTracks([
      await (app.db.select(app.db.tracks)..where((t) => t.id.equals(app.song)))
          .getSingle()
    ]);
    await pumpEventQueue(times: 200);
    app.session.onBackground();

    expect(app.session.live!.isRunning, isTrue, reason: 'it sounds');
    await app.engine.pause();
    await pumpEventQueue(times: 200);
    expect(app.session.live!.isRunning, isFalse, reason: 'quiet, out of sight');
  });

  test(
      'B-171: with its channel not connected the app\'s own Play asks first, and what it says first is what it found',
      () async {
    final app =
        await _App.start(before: (app) => app.tabletPausesOn(app.song, 60000));
    expect(app.engine.snapshot.position.inSeconds, 60);
    final other =
        await _App.addSong(app.db, app.serverId, app.encore, 'Other song');
    await app.tabletPausesOn(other, 30000);
    // The fake server's clock moves only when it is asked something, while the phone measures how long
    // ago the person pressed Play in real time. A minute between the tablet's claim and the press (as in
    // real life) keeps the press the newer start however slowly a busy machine answers it.
    app.encore.clockMs += 60000;
    expect(app.session.live?.isConnected ?? false, isFalse);
    final writes = app.encore.playbackWrites.length;

    await app.engine.play();
    // Wait for the write itself, with a bound, not for a number of event-loop turns.
    final deadline = DateTime.now().add(const Duration(seconds: 10));
    while (app.encore.playbackWrites.length == writes) {
      if (DateTime.now().isAfter(deadline)) {
        fail('no playback write within 10 s');
      }
      await pumpEventQueue(times: 20);
    }

    expect(app.engine.snapshot.track?.id, other);
    expect(app.engine.snapshot.isPlaying, isTrue);
    expect(app.backend.position.inSeconds, 30);
    expect(app.encore.playbackWrites[writes]['ref'], other);
    expect(app.encore.playbackWrites[writes]['positionMs'], 30000);
    expect(app.encore.playbackState['ref'], other);
    expect(app.encore.playbackState['activeDevice'], 'dv_phone');
  });

  /// e19 row 14: a headset Play on a phone whose way to the server is closed (it does not know yet), never heard; the tablet then has the
  /// music; the way opens again.
  for (final tabletPlaying in [true, false]) {
    test(
        'B-176: a Play that never sounded is over once the tablet has had the music since '
        '(${tabletPlaying ? 'it plays' : 'it paused'}): nothing sounds, nothing is claimed or written',
        () async {
      final app = await _App.start(
          before: (app) => app.tabletPausesOn(app.song, 60000),
          loadTimeout: const Duration(milliseconds: 100));
      app.link.open = false;
      app.backend.setSourcesGate = Completer<void>();
      unawaited(app.engine.play());
      await Future<void>.delayed(const Duration(milliseconds: 400));
      await pumpEventQueue(times: 200);
      expect(app.engine.snapshot.isPlaying, isFalse);
      await app.reach(ServerReachability.serverAway);
      final other =
          await _App.addSong(app.db, app.serverId, app.encore, 'Other song');
      if (tabletPlaying) {
        await app.tabletPlaysOn(other, 30000);
      } else {
        await app.tabletPausesOn(other, 30000);
      }
      app.encore.clockMs += 5;
      final claims = app.encore.claims.length;
      final writes = app.encore.playbackWrites.length;
      final calls = app.backend.calls.length;

      app.link.open = true;
      app.backend.setSourcesGate = null;
      await app.reach(ServerReachability.ok);
      await Future<void>.delayed(const Duration(milliseconds: 400));
      await pumpEventQueue(times: 200);

      expect(app.backend.calls.skip(calls), isNot(contains('play')));
      expect(app.engine.snapshot.isPlaying, isFalse);
      expect(app.encore.claims.skip(claims), isEmpty);
      expect(app.encore.playbackWrites.skip(writes), isEmpty);
      expect(app.encore.playbackState['activeDevice'], 'dv_tablet');
      expect(app.encore.playbackState['ref'], other);
      expect(app.engine.snapshot.track?.id, other);
      expect(app.engine.snapshot.position.inSeconds, 30);
    });
  }

  test(
      'B-176: a phone that holds the music and loses its server in the middle of a song carries on when it is back',
      () async {
    final app = await _App.start();
    await app.engine.playTracks([
      await (app.db.select(app.db.tracks)..where((t) => t.id.equals(app.song)))
          .getSingle()
    ]);
    await pumpEventQueue(times: 200);
    await app.engine.seek(const Duration(seconds: 40));
    await pumpEventQueue(times: 200);
    expect(app.encore.playbackState['activeDevice'], 'dv_phone');

    app.link.open = false;
    await app.reach(ServerReachability.serverAway);
    app.backend.failCurrent();
    await pumpEventQueue(times: 200);
    expect(app.engine.snapshot.isPlaying, isFalse);
    final claims = app.encore.claims.length;
    app.link.open = true;
    await app.reach(ServerReachability.ok);
    await Future<void>.delayed(const Duration(milliseconds: 300));
    await pumpEventQueue(times: 200);

    expect(app.engine.snapshot.isPlaying, isTrue);
    expect(app.backend.calls.lastWhere((c) => c.startsWith('setSources')),
        contains('+40s'));
    expect(app.encore.claims, hasLength(claims));
    expect(app.encore.playbackState['activeDevice'], 'dv_phone');
    expect(app.encore.playbackState['playing'], isTrue);
  });

  test(
      'B-176: where nothing happened elsewhere, the Play that waited still plays when the server is back',
      () async {
    final app = await _App.start(
        before: (app) => app.tabletPausesOn(app.song, 60000),
        loadTimeout: const Duration(milliseconds: 100));
    // The tablet paused a minute before the press (the fake server's clock stands still by itself).
    app.encore.clockMs += 60000;
    app.link.open = false;
    app.backend.setSourcesGate = Completer<void>();
    unawaited(app.engine.play());
    await Future<void>.delayed(const Duration(milliseconds: 400));
    await pumpEventQueue(times: 200);
    await app.reach(ServerReachability.serverAway);

    app.link.open = true;
    app.backend.setSourcesGate = null;
    await app.reach(ServerReachability.ok);
    await Future<void>.delayed(const Duration(milliseconds: 400));
    await pumpEventQueue(times: 200);

    expect(app.engine.snapshot.isPlaying, isTrue);
    expect(app.engine.snapshot.track?.id, app.song);
    expect(app.backend.position.inSeconds, 60);
    expect(app.encore.playbackState['activeDevice'], 'dv_phone');
  });

  test(
      "B-177: with its song still loading, a Play on a quiet phone is said to Android as playing, through the app's own providers",
      () async {
    final app =
        await _App.start(before: (app) => app.tabletPausesOn(app.song, 60000));
    final front = app.container.read(playbackFacadeProvider);
    await pumpEventQueue(times: 100);
    final handler = EncoreAudioHandler()..attach(app.engine);
    handler.driveThrough(front);
    addTearDown(handler.detach);
    await pumpEventQueue(times: 100);
    expect(handler.playbackState.value.playing, isFalse);
    final load = app.backend.setSourcesGate = Completer<void>();

    unawaited(handler.play());
    await pumpEventQueue(times: 200);

    expect(handler.playbackState.value.playing, isTrue);
    expect(handler.playbackState.value.processingState,
        AudioProcessingState.buffering);
    expect(app.engine.snapshot.isPlaying, isFalse);
    app.backend.setSourcesGate = null;
    load.complete();
    await pumpEventQueue(times: 200);
    expect(app.engine.snapshot.isPlaying, isTrue);
    expect(handler.playbackState.value.playing, isTrue);
  });

  test(
      "B-177: a song chosen from the queue is never written at the old song's place while it loads",
      () async {
    final app = await _App.start();
    final other =
        await _App.addSong(app.db, app.serverId, app.encore, 'Other song');
    final third =
        await _App.addSong(app.db, app.serverId, app.encore, 'Third song');
    Future<TrackRow> row(String id) =>
        (app.db.select(app.db.tracks)..where((t) => t.id.equals(id)))
            .getSingle();
    await app.engine
        .playTracks([await row(app.song), await row(other), await row(third)]);
    await pumpEventQueue(times: 200);
    app.backend.emitPosition(const Duration(seconds: 90));
    await pumpEventQueue(times: 50);
    final writes = app.encore.playbackWrites.length;
    final load = app.backend.setSourcesGate = Completer<void>();

    final chosen = app.engine.jumpToQueueIndex(2);
    await pumpEventQueue(times: 200);
    app.backend.setSourcesGate = null;
    load.complete();
    await chosen;
    await pumpEventQueue(times: 200);

    final after = app.encore.playbackWrites.sublist(writes);
    expect(after.where((w) => w['ref'] == third), isNotEmpty);
    expect(
        after.where(
            (w) => w['ref'] == third && (w['positionMs'] as int) >= 89000),
        isEmpty);
  });

  group('PB-F7: the ten-minute wait, through the app\'s own wiring', () {
    /// Plays the app's song, then makes [away] the state and fails the stream:
    /// the song waits, as a person's outage makes it wait.
    Future<void> waitOnTheSong(_App app, ServerReachability away,
        {required List<PlaybackNotice> notices}) async {
      app.engine.notices.listen(notices.add);
      final row = await (app.db.select(app.db.tracks)
            ..where((t) => t.id.equals(app.song)))
          .getSingle();
      await app.engine.playTracks([row]);
      await pumpEventQueue(times: 200);
      expect(app.engine.snapshot.isPlaying, isTrue);
      await app.reach(away);
      app.backend.failCurrent();
      await pumpEventQueue(times: 200);
      expect(app.engine.snapshot.isPlaying, isFalse, reason: 'it waits');
    }

    /// The outage is over: the provider announces the new state, as the app's
    /// listener expects.
    Future<void> back(_App app) async {
      await app.reach(ServerReachability.ok);
      await Future<void>.delayed(const Duration(milliseconds: 300));
      await pumpEventQueue(times: 200);
    }

    test('the server back after nine minutes starts the waiting song',
        () async {
      final app = await _App.start();
      await waitOnTheSong(app, ServerReachability.serverAway,
          notices: <PlaybackNotice>[]);
      final loads = app.backend.setSourcesCount;

      app.clock.advance(const Duration(minutes: 9));
      await back(app);

      expect(app.engine.snapshot.isPlaying, isTrue);
      expect(app.backend.setSourcesCount, loads + 1);
    });

    test('the server back after eleven minutes leaves it paused, and says so',
        () async {
      final app = await _App.start();
      final notices = <PlaybackNotice>[];
      await waitOnTheSong(app, ServerReachability.serverAway, notices: notices);
      final loads = app.backend.setSourcesCount;

      app.clock.advance(const Duration(minutes: 11));
      await back(app);

      expect(app.backend.state.playing, isFalse);
      expect(app.backend.setSourcesCount, loads,
          reason: 'nothing is loaded by itself');
      expect(app.engine.startOnItsWay, isFalse);
      expect(notices.map((n) => n.message), isNot(contains(serverAwayWords)),
          reason: 'the server has just answered: no untrue words');
    });
  });
}
