import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/connection.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/db_lease.dart';
import 'package:encore/data/sync/sync_engine.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:encore/playback/just_audio_backend.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:just_audio/just_audio.dart' as ja;

import '../support/fake_audio_backend.dart';
import '../support/fake_encore_server.dart';
import '../support/fake_subsonic_server.dart';
import '../support/reachability.dart';

/// One address behind which the music server and its Encore server answer.
class _OneDoor implements HttpClientAdapter {
  _OneDoor(this.music, this.encore);

  final FakeSubsonicServer music;
  final FakeEncoreServer encore;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    if (!options.uri.path.startsWith('/encore/')) {
      return music.adapter.fetch(options, requestStream, cancelFuture);
    }
    return encore.adapter.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

CatalogueTrack _track(String id, String title) => CatalogueTrack(
      id: id,
      title: title,
      artistName: 'Artist',
      artistId: 'ar-1',
      albumTitle: 'Album',
      albumId: 'al-1',
      duration: const Duration(minutes: 3),
    );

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

/// B-140: a song is played by what its own row is, not by the session's mode. On the first sign-in to a
/// full library the move takes minutes; a ref row exists while the session is still the plain one (the
/// commit that turns every row into a ref, and instant play ingesting a ref). Asked the plain way, the
/// music server gets a ref id it never made (the 3 Dec run: `/rest/stream?id=sr_...`, error 70) and
/// every tapped song fails.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late AppDatabase db;
  late InMemoryCredentialStore store;
  late FakeEncoreServer door;
  late FakeJustAudioBackend backend;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    store = InMemoryCredentialStore();
    door = FakeEncoreServer();
    backend = FakeJustAudioBackend();
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home',
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          createdAtMs: 0,
        ));
    await store.writePassword(serverId, 'x');
  });

  tearDown(() async {
    await db.close();
  });

  ProviderContainer open() {
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      credentialStoreProvider.overrideWithValue(store),
      clockProvider.overrideWithValue(FakeClock(DateTime.utc(2026, 12, 23))),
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
          dio: Dio()..httpClientAdapter = door.adapter,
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

  Future<PlaybackEngine?> startPlayer(ProviderContainer c) async {
    c.listen(playbackSyncProvider, (_, __) {});
    c.listen(equalizerServiceProvider, (_, __) {});
    c.listen(playbackFacadeProvider, (_, __) {});
    c.listen(enginePlaybackFacadeProvider, (_, __) {});
    final engine = await c.read(playbackEngineProvider.future);
    await pumpEventQueue(times: 200);
    return engine;
  }

  test(
      'a ref row plays from the Encore server even while the session is still the plain one',
      () async {
    final ref = door.addRef('Kept song', 'Artist');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: ref,
        title: 'Kept song',
        artist: const Value('Artist'),
        isRef: const Value(true),
        durationSec: const Value(200)));
    final row = await (db.select(db.tracks)..where((t) => t.id.equals(ref)))
        .getSingle();

    final engine = await startPlayer(open());
    await engine!.playTracks([row]);
    await pumpEventQueue(times: 200);

    expect(backend.sources, hasLength(1));
    final uri = backend.sources.single.uri;
    expect(uri.path, startsWith('/encore/stream/'),
        reason:
            'asked of the Encore server by ref, never of the music server with a ref id');
    expect(uri.queryParameters['id'], isNull,
        reason: 'the music-server way is /rest/stream?id=<ref>');
  });

  test('a plain song still plays from the music server', () async {
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: 'nd-1',
        title: 'Plain song',
        artist: const Value('Artist'),
        durationSec: const Value(200)));
    final row = await (db.select(db.tracks)..where((t) => t.id.equals('nd-1')))
        .getSingle();

    final engine = await startPlayer(open());
    await engine!.playTracks([row]);
    await pumpEventQueue(times: 200);

    expect(backend.sources, hasLength(1));
    expect(backend.sources.single.uri.queryParameters['id'], 'nd-1',
        reason: 'the music server is asked for its own id, as it always was');
  });

  test(
      'a catalogue song can be tapped and played while the phone is being moved onto the server',
      () async {
    // The server of a person with a full library: five songs, each with its file.
    for (var i = 0; i < 5; i++) {
      door.addRef('Song $i', 'Artist', album: 'Album', fileId: 's$i');
    }
    final music = FakeSubsonicServer()..seed(songCount: 5, albumCount: 1);
    final row = await (db.select(db.servers)
          ..where((s) => s.id.equals(serverId)))
        .getSingle();
    final session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: row,
        password: 'x',
        dio: Dio()..httpClientAdapter = _OneDoor(music, door));
    addTearDown(session.dispose);

    // The move is held at its point of no return, as a long move of a full library is.
    final lease = DbLease(db, owner: 'the background job');
    expect(await lease.tryAcquire(SyncEngine.leaseName(serverId)), isTrue);
    addTearDown(() => lease.release(SyncEngine.leaseName(serverId)));

    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      credentialStoreProvider.overrideWithValue(store),
      clockProvider.overrideWithValue(FakeClock(DateTime.utc(2026, 12, 23))),
      audioBackendProvider.overrideWithValue(backend),
      audioHandlerProvider
          .overrideWithValue(Future.value(EncoreAudioHandler())),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.wifi)),
      serverReachabilityProvider
          .overrideWith(() => ReachabilityFrom(() => ServerReachability.ok)),
      sessionProvider.overrideWith((ref) async => session),
      // The fetch service is not looked for over the network here: on an Encore server there is none to find.
      fetchProbeProvider.overrideWithValue((uri) async => null),
    ]);
    addTearDown(container.dispose);
    container.listen(activeServerProvider, (_, __) {});
    container.listen(activeServerIdProvider, (_, __) {});
    await startPlayer(container);

    // Home reads this in its first frame, before the server has answered: the answer must still reach it.
    expect(container.read(instantAvailableProvider), isFalse);

    await session.start();
    for (var i = 0; i < 300 && door.migrations == 0; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 20));
    }
    expect(door.migrations, greaterThan(0),
        reason: 'the move is under way: the migration was asked');

    var available = false;
    for (var i = 0; i < 500 && !available; i++) {
      await Future<void>.delayed(const Duration(milliseconds: 20));
      available = container.read(instantAvailableProvider);
    }
    expect(available, isTrue,
        reason:
            'a tap during the move must be able to play, not wait 12 s and fail');

    final service = await container.read(instantPlayServiceProvider.future);
    expect(service, isNotNull);
    final controller = container.read(instantControllerProvider.notifier);
    for (var i = 0; i < 5; i++) {
      await controller.play(_track('cat-$i', 'Song $i'));
      await pumpEventQueue(times: 200);
      expect(backend.sources, isNotEmpty, reason: 'song $i sounds');
      expect(backend.sources.last.uri.path, startsWith('/encore/stream/'),
          reason: 'song $i plays from the Encore server');
    }
  });
}
