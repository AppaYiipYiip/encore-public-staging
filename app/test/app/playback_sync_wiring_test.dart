import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:encore/playback/source_resolver.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_audio_backend.dart';
import '../support/fake_encore_server.dart';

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

/// The app's playback wiring around a signed-in phone and a fake server.
class _App {
  _App._(this.db, this.serverId, this.encore, this.session, this.backend,
      this.engine, this.container, this.song);

  final AppDatabase db;
  final int serverId;
  final FakeEncoreServer encore;
  final ServerSession session;
  final FakeAudioBackend backend;
  final PlaybackEngine engine;
  final ProviderContainer container;
  final String song;

  static Future<_App> start({Future<void> Function(_App app)? before}) async {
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
    final session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: server,
        password: 'x',
        credentialStore: store,
        dio: Dio()..httpClientAdapter = encore.adapter);
    await session.start();
    final backend = FakeAudioBackend();
    final engine = PlaybackEngine(
        backend: backend,
        resolver: _Streams(),
        store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
        lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids));
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      activeServerIdProvider.overrideWith((ref) => Stream.value(serverId)),
      playbackEngineProvider.overrideWith((ref) async => engine),
      sessionProvider.overrideWith((ref) async => session),
      relinkQueueProvider.overrideWith((ref) {}),
    ]);
    final app =
        _App._(db, serverId, encore, session, backend, engine, container, song);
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
  Future<void> tabletPausesOn(String ref, int positionMs) async {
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
        playing: false,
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
    expect(app.session.live?.isConnected ?? false, isFalse);
    final writes = app.encore.playbackWrites.length;

    await app.engine.play();
    await pumpEventQueue(times: 200);

    expect(app.engine.snapshot.track?.id, other);
    expect(app.engine.snapshot.isPlaying, isTrue);
    expect(app.backend.position.inSeconds, 30);
    expect(app.encore.playbackWrites[writes]['ref'], other);
    expect(app.encore.playbackWrites[writes]['positionMs'], 30000);
    expect(app.encore.playbackState['ref'], other);
    expect(app.encore.playbackState['activeDevice'], 'dv_phone');
  });
}
