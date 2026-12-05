import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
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

/// P2-09 rule 8a (B-175, the check of 5 Dec 2026): the wiring the app itself uses. A phone that sounds keeps its live channel when the
/// app leaves the screen; a quiet one lets it go.
class _Streams implements SourceResolver {
  @override
  Future<bool> isOnPhone(QueueItem item) async => false;
  @override
  Future<AudioSourceSpec> resolve(QueueItem item) async => AudioSourceSpec(
      uid: item.uid, uri: Uri.parse('https://srv/stream?id=${item.id}'));
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  test(
      'B-175: the app\'s own sound holds the session\'s live channel out of sight',
      () async {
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
    final encore = FakeEncoreServer()..hasPlaybackClaim = true;
    final song = encore.addRef('Long song', 'The Comets');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: song,
        title: 'Long song',
        artist: const Value('The Comets'),
        durationSec: const Value(200)));
    final session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: server,
        password: 'x',
        credentialStore: InMemoryCredentialStore(),
        dio: Dio()..httpClientAdapter = encore.adapter);
    await session.start();
    final engine = PlaybackEngine(
        backend: FakeAudioBackend(),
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
    addTearDown(() async {
      container.dispose();
      await engine.dispose();
      await session.dispose();
      await db.close();
    });
    await container.read(sessionProvider.future);
    container.listen(playbackSyncProvider, (_, __) {});
    await pumpEventQueue(times: 200);

    await engine.playTracks([
      await (db.select(db.tracks)..where((t) => t.id.equals(song))).getSingle()
    ]);
    await pumpEventQueue(times: 200);
    session.onBackground();

    expect(session.live!.isRunning, isTrue, reason: 'it sounds');
    await engine.pause();
    await pumpEventQueue(times: 200);
    expect(session.live!.isRunning, isFalse, reason: 'quiet, out of sight');
  });
}
