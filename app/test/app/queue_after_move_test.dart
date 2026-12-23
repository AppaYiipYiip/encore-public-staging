import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_upgrade.dart';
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

/// B-146: a phone is moved onto an Encore server while the player holds a queue of the music server's songs.
class _Asked implements SourceResolver {
  final List<String> ids = [];
  @override
  Future<bool> isOnPhone(QueueItem item) async => false;
  @override
  Future<AudioSourceSpec> resolve(QueueItem item) async {
    ids.add(item.id);
    return AudioSourceSpec(
        uid: item.uid, uri: Uri.parse('https://srv/stream?id=${item.id}'));
  }
}

class _Session extends Notifier<ServerSession?> {
  @override
  ServerSession? build() => null;
  void becomes(ServerSession session) => state = session;
}

final _session = NotifierProvider<_Session, ServerSession?>(_Session.new);

void main() {
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  late AppDatabase db;
  late FakeEncoreServer server;
  late int serverId;
  late FakeAudioBackend backend;
  late _Asked asked;
  late List<String> refs;

  PlaybackEngine engine() => PlaybackEngine(
      backend: backend,
      resolver: asked,
      store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
      lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids));

  Future<Map<String, Object?>> saved(String key) async =>
      (jsonDecode((await SyncStateStore(db, serverId).get(key))!) as Map)
          .cast();

  Future<List<Object?>> savedIds() async =>
      ((await saved('playback.state'))['queue'] as Map)['ids'] as List;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T',
        username: 'tester',
        endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
        capabilitiesJson: const Value('{"encore":true}'),
        createdAtMs: 0));
    server = FakeEncoreServer();
    backend = FakeAudioBackend();
    asked = _Asked();
    refs = [];
    for (final n in ['a', 'b', 'c', 'd']) {
      refs.add(server.addRef('Song $n', 'Artist',
          album: 'Album', fileId: 'nd-$n', meta: {'albumId': 'al-1'}));
      await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: 'nd-$n',
          title: 'Song $n',
          artist: const Value('Artist'),
          album: const Value('Album'),
          albumId: const Value('al-1'),
          durationSec: const Value(200)));
    }
  });

  tearDown(() => db.close());

  Future<PlaybackEngine> playing() async {
    final playing = engine();
    addTearDown(playing.dispose);
    final rows = await (db.select(db.tracks)
          ..orderBy([(t) => OrderingTerm.asc(t.id)]))
        .get();
    await playing.playTracks(rows);
    await playing.seek(const Duration(seconds: 40));
    await pumpEventQueue();
    return playing;
  }

  Future<void> move() async => (await EncoreUpgrade(
          db: db,
          api: EncoreApi(
              dio: Dio()..httpClientAdapter = server.adapter,
              baseUrl: () => Uri.parse('http://home.test:4540'),
              auth: () => const {}),
          serverId: serverId,
          ownerName: 'tester',
          pendingEdits: () async => 0).move(becomeEncore: () async {}))
      .getOrThrow();

  test('the move renames the saved place in the song too', () async {
    await playing();
    await move();
    expect(await savedIds(), refs);
    expect((await saved('playback.progress'))['id'], refs.first);
  });

  /// A song only the queue names: no ref, no file, no like, no pin.
  Future<void> queueOnlySong() =>
      db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: 'nd-queue',
          title: 'Queued Only',
          artist: const Value('Artist'),
          album: const Value('Album'),
          albumId: const Value('al-1'),
          durationSec: const Value(200)));

  test(
      'a song only in the queue keeps its entry when the player saves after the move',
      () async {
    await queueOnlySong();
    final player = await playing();
    await move();
    // What the app does once the session is Encore: the player takes the refs.
    await player.relinkSongs();
    final ids = [for (final i in player.queue.items) i.id];
    expect(ids, hasLength(5));
    expect(ids, contains(startsWith('sr_')));
    await player.dispose();

    final next = engine();
    addTearDown(next.dispose);
    await next.restore();

    expect(next.queue.items.map((i) => i.id), ids);
  });

  test(
      'a song only in the queue is not lost when the app ends before the relink',
      () async {
    await queueOnlySong();
    final player = await playing();
    await move();
    // The app is killed (or ends) before the relink: the player saves the queue it still holds, under the old id.
    await player.dispose();

    final next = engine();
    addTearDown(next.dispose);
    await next.restore();

    expect(next.queue.items.map((i) => i.id), hasLength(5));
  });

  test(
      'the song that sounds goes on, and from then on the queue names the refs: what is asked for, shown and saved',
      () async {
    final player = await playing();
    final before = await SyncStateStore(db, serverId).get('playback.state');
    await move();
    // The player writes what it holds over what the move had renamed (its own delayed save).
    await SyncStateStore(db, serverId).set('playback.state', before);
    backend.calls.clear();
    asked.ids.clear();

    await player.relinkSongs();

    expect(
        backend.calls.where((c) => c.startsWith('setSources') || c == 'stop'),
        isEmpty);
    expect(player.snapshot.track?.id, refs.first);
    expect(player.queue.items.map((i) => i.id), refs, reason: 'what is shown');
    expect(await savedIds(), refs);
    expect((await saved('playback.progress'))['id'], refs.first);
    await player.skipNext();
    await player.skipNext();
    await pumpEventQueue();
    expect(asked.ids, isNotEmpty);
    expect(asked.ids.where((id) => !refs.contains(id)), isEmpty);
  });

  test(
      'a queue saved under the old ids (the app ended before the player heard of the move) comes back whole, at its place',
      () async {
    final player = await playing();
    final oldState = await SyncStateStore(db, serverId).get('playback.state');
    await player.dispose();
    await move();
    await SyncStateStore(db, serverId).set('playback.state', oldState);
    // The place in the song, saved later than the queue.
    await SyncStateStore(db, serverId)
        .set('playback.progress', jsonEncode({'id': 'nd-a', 'ms': 55000}));

    final next = engine();
    addTearDown(next.dispose);
    await next.restore();

    expect(next.queue.items.map((i) => i.id), refs);
    expect(next.snapshot.position, const Duration(seconds: 55));
  });

  test('the player hears of it as soon as the session is an Encore one',
      () async {
    final player = await playing();
    await move();
    final row = await (db.select(db.servers)
          ..where((s) => s.id.equals(serverId)))
        .getSingle();
    final encore = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: row,
        password: 'x',
        dio: Dio()..httpClientAdapter = server.adapter);
    addTearDown(encore.dispose);
    final container = ProviderContainer(overrides: [
      playbackEngineProvider.overrideWith((ref) async => player),
      sessionProvider.overrideWith((ref) async => ref.watch(_session)),
    ]);
    addTearDown(container.dispose);
    container.listen(relinkQueueProvider, (_, __) {});
    await pumpEventQueue();
    expect(player.queue.items.first.id, 'nd-a');

    container.read(_session.notifier).becomes(encore);
    await pumpEventQueue(times: 200);

    expect(player.queue.items.map((i) => i.id), refs);
  });
}
