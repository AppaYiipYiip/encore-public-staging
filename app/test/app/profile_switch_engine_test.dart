import 'dart:async';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/connection.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:encore/playback/just_audio_backend.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:just_audio/just_audio.dart' as ja;

import '../support/fake_audio_backend.dart';
import '../support/fake_encore_server.dart';
import '../support/reachability.dart';

/// A profile change (join, Switch user, sign out) rebuilds `playbackEngineProvider`,
/// which disposes the old engine. `relinkQueueProvider` used to be rebuilt in the
/// same flush and relink that disposed engine, so `PlaybackEngine._run` failed
/// with `StateError('Bad state: engine disposed')` where nobody handled it.
/// These tests build the app's own providers and change the profile for real.
///
/// The real engine provider asks for a [JustAudioBackend]; the platform player
/// is not available in a test. This stand-in keeps the backend seam
/// ([FakeAudioBackend]) and answers the concrete class's extra members, so the
/// app's own `playbackEngineProvider` can be built and disposed for real.
class FakeJustAudioBackend extends FakeAudioBackend
    implements JustAudioBackend {
  @override
  ja.AndroidEqualizer? get equalizer => null;
  @override
  set equalizer(ja.AndroidEqualizer? _) {}
  @override
  ja.AndroidLoudnessEnhancer? get loudness => null;
  @override
  set loudness(ja.AndroidLoudnessEnhancer? _) {}
  @override
  Future<void> warmUp() async {}
  @override
  Future<void> setLoudnessBoost(double db) async {}
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late AppDatabase db;
  late InMemoryCredentialStore store;
  late Map<int, FakeEncoreServer> doors;
  late FakeJustAudioBackend backend;
  late int firstId;
  late int secondId;

  Future<int> addServer(String name) async {
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: name,
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: const Value('{"encore":true}'),
          createdAtMs: 0,
        ));
    await store.writePassword(id, 'x');
    doors[id] = FakeEncoreServer();
    return id;
  }

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    store = InMemoryCredentialStore();
    doors = {};
    backend = FakeJustAudioBackend();
    firstId = await addServer('First');
    secondId = await addServer('Second');
  });

  tearDown(() async {
    await db.close();
  });

  ProviderContainer open() {
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      credentialStoreProvider.overrideWithValue(store),
      clockProvider.overrideWithValue(FakeClock(DateTime.utc(2026, 12, 22))),
      audioBackendProvider.overrideWithValue(backend),
      audioHandlerProvider
          .overrideWithValue(Future.value(EncoreAudioHandler())),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.wifi)),
      serverReachabilityProvider
          .overrideWith(() => ReachabilityFrom(() => ServerReachability.ok)),
      sessionProvider.overrideWith((ref) async {
        final row = await ref.watch(activeServerProvider.future);
        if (row == null) return null;
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: row,
          password: 'x',
          credentialStore: store,
          dio: Dio()..httpClientAdapter = doors[row.id]!.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        return session;
      }),
    ]);
    addTearDown(container.dispose);
    container.listen(activeServerProvider, (_, __) {});
    container.listen(activeServerIdProvider, (_, __) {});
    return container;
  }

  /// Runs [body] with everything it throws asynchronously collected, and
  /// returns what was collected (what the phone's log would show).
  Future<List<Object>> collectErrors(Future<void> Function() body) async {
    final errors = <Object>[];
    await runZonedGuarded(body, (error, stack) {
      errors.add(error);
    });
    return errors;
  }

  /// The row the join writes (ServerSetupService.save): a new profile, made
  /// the one in use, with no Encore mark yet - the phone has not looked at the
  /// server since.
  Future<int> joinServer(String name) async {
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: name,
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: const Value('{"openSubsonic":true}'),
          createdAtMs: 0,
          lastUsedAtMs: Value(DateTime.now().millisecondsSinceEpoch),
        ));
    await store.writePassword(id, 'x');
    doors[id] = FakeEncoreServer();
    return id;
  }

  /// The player of the profile in use, with the sync layer and the equaliser
  /// watching it, as the app starts them.
  Future<PlaybackEngine?> startPlayer(ProviderContainer c) async {
    c.listen(playbackSyncProvider, (_, __) {});
    c.listen(equalizerServiceProvider, (_, __) {});
    c.listen(playbackFacadeProvider, (_, __) {});
    c.listen(enginePlaybackFacadeProvider, (_, __) {});
    final engine = await c.read(playbackEngineProvider.future);
    await pumpEventQueue(times: 200);
    return engine;
  }

  test('switching the active profile leaves no unhandled error behind',
      () async {
    final errors = await collectErrors(() async {
      final c = open();
      await startPlayer(c);

      await c.read(switchProfileProvider)(secondId);
      await pumpEventQueue(times: 1000);
    });

    expect(errors, isEmpty,
        reason: errors.map((e) => '${e.runtimeType}: $e').join('\n---\n'));
  });

  test('joining a second server leaves no unhandled error behind', () async {
    final errors = await collectErrors(() async {
      final c = open();
      final player = await startPlayer(c);

      // Music is playing on the first profile.
      final ref = doors[firstId]!.addRef('Long song', 'The Comets');
      await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: firstId,
          id: ref,
          title: 'Long song',
          artist: const Value('The Comets'),
          durationSec: const Value(200)));
      final row = await (db.select(db.tracks)..where((t) => t.id.equals(ref)))
          .getSingle();
      await player!.playTracks([row]);
      await pumpEventQueue(times: 200);
      expect(backend.calls, contains('play'));

      await joinServer('Joined');
      await pumpEventQueue(times: 2000);
    });

    expect(errors, isEmpty,
        reason: errors.map((e) => '${e.runtimeType}: $e').join('\n---\n'));
  });
}
