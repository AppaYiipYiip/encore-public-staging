import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_sync.dart';
import 'package:encore/data/encore/encore_upgrade.dart';
import 'package:encore/data/sync/db_lease.dart';
import 'package:encore/data/sync/sync_engine.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';

/// A phone that has talked to a plain music server for months moves onto an Encore server (docs/18 section 4): nothing the person has is
/// lost, and every id that named a song names the server's ref afterwards.
void main() {
  late AppDatabase db;
  late FakeEncoreServer server;
  late EncoreApi api;
  late int serverId;
  var pending = 0;

  const legacyPlaylist = 'AbCdEfGhIjKlMnOpQrStUv';
  const newPlaylist = 'pl_22222222222222222222222222';

  setUp(() async {
    pending = 0;
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'tester', endpointsJson: '[]', createdAtMs: 0));
    server = FakeEncoreServer();
    api = EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
    );
  });

  tearDown(() => db.close());

  EncoreUpgrade upgrade({Duration waitForSync = const Duration(seconds: 20)}) =>
      EncoreUpgrade(
          db: db,
          api: api,
          serverId: serverId,
          ownerName: 'tester',
          pendingEdits: () async => pending,
          waitForSync: waitForSync);

  Future<void> legacySong(String id, String title,
          {bool starred = false,
          int? rating,
          String? albumId = 'al-1',
          String? artist = 'Artist'}) =>
      db.into(db.tracks).insert(TracksCompanion.insert(
            serverId: serverId,
            id: id,
            title: title,
            artist: Value(artist),
            album: const Value('Album'),
            albumId: Value(albumId),
            durationSec: const Value(200),
            starredAtMs: Value(starred ? 1700000000000 : null),
            userRating: Value(rating),
          ));

  Future<TrackRow?> track(String id) =>
      (db.select(db.tracks)..where((t) => t.id.equals(id))).getSingleOrNull();

  /// The phone of a person with three songs of the music server, one liked, a playlist of two, a download, a listen, a pin and a queue.
  Future<({String a, String b, String c})> arrange() async {
    final a = server.addRef('Song A', 'Artist',
        album: 'Album', fileId: 'nd-a', meta: {'albumId': 'al-1'});
    final b = server.addRef('Song B', 'Artist',
        album: 'Album', fileId: 'nd-b', meta: {'albumId': 'al-1'});
    final c = server.addRef('Song C', 'Artist',
        album: 'Album', fileId: 'nd-c', meta: {'albumId': 'al-1'});
    await legacySong('nd-a', 'Song A', starred: true);
    await legacySong('nd-b', 'Song B');
    await legacySong('nd-c', 'Song C');
    await db.into(db.playlists).insert(PlaylistsCompanion.insert(
        serverId: serverId,
        id: legacyPlaylist,
        name: 'Gym',
        owner: const Value('tester'),
        songCount: const Value(2)));
    for (final (i, id) in ['nd-b', 'nd-a'].indexed) {
      await db.into(db.playlistEntries).insert(PlaylistEntriesCompanion.insert(
          serverId: serverId,
          playlistId: legacyPlaylist,
          position: i,
          trackId: id));
    }
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
        serverId: serverId,
        trackId: 'nd-b',
        state: const Value(2),
        localPath: const Value('/x/b.opus'),
        bytes: const Value(1000),
        updatedAtMs: 0));
    await db.into(db.playHistory).insert(PlayHistoryCompanion.insert(
        serverId: serverId,
        trackId: 'nd-a',
        playedAtMs: 5,
        listenedMs: const Value(100000)));
    await db.into(db.pins).insert(PinsCompanion.insert(
        serverId: serverId,
        targetType: 'playlist',
        targetId: legacyPlaylist,
        createdAtMs: 1));
    await db.into(db.pins).insert(PinsCompanion.insert(
        serverId: serverId,
        targetType: 'album',
        targetId: 'al-1',
        createdAtMs: 2));
    await db.into(db.pins).insert(PinsCompanion.insert(
        serverId: serverId,
        targetType: 'track',
        targetId: 'nd-c',
        createdAtMs: 3));
    await SyncStateStore(db, serverId).set(
      'playback.state',
      jsonEncode({
        'queue': {
          'items': [
            {'uid': 1, 'id': 'nd-a', 'title': 'Song A'},
            {'uid': 2, 'id': 'nd-c', 'title': 'Song C'},
          ],
          'index': 1,
        },
        'positionMs': 4000,
      }),
    );
    // What the Encore server holds after it read the person's stars and playlists from the music server.
    server.otherDeviceLikes(a);
    server.addPlaylist(newPlaylist, 'Gym', [b, a],
        sourceId: 'nd:$legacyPlaylist');
    server.migrationReport = {
      'likes': 1,
      'albums': 0,
      'artists': 0,
      'playlists': 1,
      'entries': 2,
      'unmatched': 0
    };
    return (a: a, b: b, c: c);
  }

  test(
      'every id that named a song names the ref afterwards, and nothing the person has is lost',
      () async {
    final refs = await arrange();

    final report = (await upgrade().run()).getOrThrow();

    expect(server.migrations, 1);
    expect(report.songsMoved, 3);
    // the songs: the ref's id, the music server's id as the file
    final a = (await track(refs.a))!;
    expect((a.isRef, a.fileId, a.albumId), (true, 'nd-a', 'al-1'));
    expect(a.starredAtMs, isNotNull);
    expect(await track('nd-a'), isNull);
    // the playlist: the server's, with the same songs in the same order, and its pin followed it
    expect(
        (await db.select(db.playlists).get())
            .map((p) => (p.id, p.name, p.songCount)),
        [(newPlaylist, 'Gym', 2)]);
    final entries = await (db.select(db.playlistEntries)
          ..orderBy([(e) => OrderingTerm.asc(e.position)]))
        .get();
    expect(entries.map((e) => e.trackId), [refs.b, refs.a]);
    final pins = {
      for (final p in await db.select(db.pins).get())
        '${p.targetType}:${p.targetId}'
    };
    expect(pins, {'playlist:$newPlaylist', 'album:al-1', 'track:${refs.c}'});
    // the download, the listening
    expect(
        (await db.select(db.downloads).get())
            .map((d) => (d.trackId, d.localPath)),
        [(refs.b, '/x/b.opus')]);
    expect(
        (await db.select(db.playHistory).get())
            .map((h) => (h.trackId, h.listenedMs)),
        [(refs.a, 100000)]);
    // the saved queue
    final queue =
        jsonDecode((await SyncStateStore(db, serverId).get('playback.state'))!)
            as Map;
    expect([
      for (final i in (queue['queue'] as Map)['items'] as List) (i as Map)['id']
    ], [
      refs.a,
      refs.c
    ]);
    expect((queue['queue'] as Map)['index'], 1);
    expect(await upgrade().isDone(), isTrue);
  });

  test(
      'a song the server does not know by its file is found by what it is called',
      () async {
    final a = server.addRef('Song A', 'Artist', album: 'Album', fileId: 'nd-a');
    await legacySong('nd-a', 'Song A');
    await legacySong('nd-gone', 'A Song Whose File Was Deleted', starred: true);
    await db.into(db.playlistEntries).insert(PlaylistEntriesCompanion.insert(
        serverId: serverId,
        playlistId: legacyPlaylist,
        position: 0,
        trackId: 'nd-gone'));
    await db.into(db.playlists).insert(PlaylistsCompanion.insert(
        serverId: serverId, id: legacyPlaylist, name: 'Old'));

    final report = (await upgrade().run()).getOrThrow();

    expect(report.songsResolved, 1);
    final rows = await (db.select(db.tracks)
          ..where((t) => t.title.equals('A Song Whose File Was Deleted')))
        .get();
    expect(rows.single.id, startsWith('sr_'));
    expect(rows.single.isRef, isTrue);
    expect(rows.single.fileId, isNull, reason: 'it plays from the server now');
    expect(rows.single.starredAtMs, isNotNull);
    expect(a, startsWith('sr_'));
  });

  test(
      'songs nothing of the person\'s points at are dropped; the server\'s pull brings back what exists',
      () async {
    server.addRef('Kept', 'Artist', fileId: 'nd-k');
    await legacySong('nd-k', 'Kept');
    await legacySong('nd-x', 'Nobody uses me');

    final report = (await upgrade().run()).getOrThrow();

    expect(await track('nd-x'), isNull);
    expect(report.songsDropped, greaterThanOrEqualTo(1));
    expect((await db.select(db.tracks).get()).map((t) => t.title), ['Kept'],
        reason: 'the files feed gives it back as a ref');
  });

  test(
      'two files of one recording become one song, and the download that is on the phone is kept',
      () async {
    final ref = server.addRef('Twin', 'Artist', fileId: 'nd-1');
    server.attachFile(ref, 'nd-2');
    await legacySong('nd-1', 'Twin');
    await legacySong('nd-2', 'Twin');
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
        serverId: serverId,
        trackId: 'nd-2',
        state: const Value(2),
        localPath: const Value('/x/twin.opus'),
        updatedAtMs: 0));

    (await upgrade().run()).getOrThrow();

    expect(
        await (db.select(db.tracks)..where((t) => t.title.equals('Twin')))
            .get(),
        hasLength(1));
    expect(
        (await db.select(db.downloads).get())
            .map((d) => (d.trackId, d.localPath)),
        [(ref, '/x/twin.opus')]);
  });

  test(
      'it does not start while changes are still waiting to be sent the old way, and changes nothing',
      () async {
    await arrange();
    pending = 2;

    final result = await upgrade().run();

    expect(result.failureOrNull, isA<NetworkFailure>());
    expect(server.migrations, 0);
    expect(await track('nd-a'), isNotNull);
    expect(await upgrade().isDone(), isFalse);
  });

  test(
      'a server that cannot be reached half way leaves the phone as it was, and running again finishes',
      () async {
    await arrange();
    server.online = false;

    expect((await upgrade().run()).isErr, isTrue);
    expect(await track('nd-a'), isNotNull, reason: 'nothing was moved');
    expect(await db.select(db.playlists).get(), hasLength(1));

    server.online = true;
    (await upgrade().run()).getOrThrow();
    expect(await track('nd-a'), isNull);
  });

  test('B-140: if the phone cannot become an Encore one, not one row has moved',
      () async {
    final refs = await arrange();

    final result = await upgrade()
        .move(becomeEncore: () async => throw StateError('cannot be written'));

    expect(result.isErr, isTrue);
    expect(await track('nd-a'), isNotNull);
    expect(await track(refs.a), isNull);
    expect((await db.select(db.downloads).get()).single.trackId, 'nd-b');
    expect(await SyncStateStore(db, serverId).get(EncoreSync.movedKey), isNull);
  });

  test(
      'B-140: an edit made while the songs were being matched holds the move back, and nothing is changed',
      () async {
    final refs = await arrange();
    final running = DbLease(db, owner: 'the background job');
    expect(await running.tryAcquire(SyncEngine.leaseName(serverId)), isTrue);
    final moving = upgrade().move(becomeEncore: () async {});
    await Future<void>.delayed(const Duration(milliseconds: 500));
    await db.into(db.outbox).insert(OutboxCompanion.insert(
        serverId: serverId,
        kind: 'playlist.create',
        payloadJson: '{"name":"New","songIds":["nd-a"],"localId":"local-1"}',
        createdAtMs: 1));
    await running.release(SyncEngine.leaseName(serverId));

    expect((await moving).isErr, isTrue);
    expect(await track('nd-a'), isNotNull);
    expect(await track(refs.a), isNull);
  });

  test(
      'B-145: the playlists of a large library are pages behind its likes: their pins still follow them',
      () async {
    await arrange();
    server.changesPageSize = 1;

    (await upgrade().run()).getOrThrow();

    final pins = {
      for (final p in await db.select(db.pins).get())
        '${p.targetType}:${p.targetId}'
    };
    expect(pins, contains('playlist:$newPlaylist'));
  });

  test(
      'a playlist that never reached any server is not thrown away with the old ones',
      () async {
    await arrange();
    await db.into(db.playlists).insert(PlaylistsCompanion.insert(
        serverId: serverId, id: 'local-1', name: 'Only on this phone'));

    (await upgrade().run()).getOrThrow();

    expect((await db.select(db.playlists).get()).map((p) => p.id).toSet(),
        {newPlaylist, 'local-1'});
  });

  test('B-140: the move waits for a sync that is running, then makes its step',
      () async {
    final refs = await arrange();
    final running = DbLease(db, owner: 'the background job');
    expect(await running.tryAcquire(SyncEngine.leaseName(serverId)), isTrue);

    var became = false;
    final moving = upgrade().move(becomeEncore: () async => became = true);
    await Future<void>.delayed(const Duration(milliseconds: 700));
    expect((became, await track('nd-a') != null), (false, true));

    await running.release(SyncEngine.leaseName(serverId));
    expect((await moving).isOk, isTrue);
    expect((became, await track(refs.a) != null), (true, true));
  });

  test('B-140: a sync that does not end: the move gives up and changes nothing',
      () async {
    await arrange();
    final running = DbLease(db, owner: 'the background job');
    expect(await running.tryAcquire(SyncEngine.leaseName(serverId)), isTrue);

    final result = await upgrade(waitForSync: const Duration(milliseconds: 400))
        .move(becomeEncore: () async {});

    expect(result.isErr, isTrue);
    expect(await track('nd-a'), isNotNull);
  });

  test(
      'a song only in the saved queue or a single-song pin is kept, and both name a ref afterwards',
      () async {
    // Neither song has a file on the server, a like, a playlist, a download or a listen: the queue and the pin are the only things that name them.
    await legacySong('nd-queued', 'Queued Only');
    await legacySong('nd-pinned', 'Pinned Only');
    final queue = QueueModel()
      ..replace([
        QueueItem(uid: 1, id: 'nd-queued', title: 'Queued Only'),
        QueueItem(uid: 2, id: 'nd-never', title: 'Not on this phone'),
      ], startIndex: 0);
    final store = SyncStateStore(db, serverId);
    await DbPlaybackStateStore(store)
        .save(PersistedPlayback(queue: queue.toJson(), positionMs: 4000));
    await store.set(
        'playback.progress', jsonEncode({'id': 'nd-queued', 'ms': 4000}));
    await db.into(db.pins).insert(PinsCompanion.insert(
        serverId: serverId,
        targetType: 'track',
        targetId: 'nd-pinned',
        createdAtMs: 1));

    (await upgrade().run()).getOrThrow();

    final saved = (jsonDecode((await store.get('playback.state'))!)
        as Map)['queue'] as Map;
    final ids = (saved['ids'] as List).cast<String>();
    expect(ids, hasLength(2), reason: 'no queue entry is removed');
    expect(saved['cursor'], 0);
    final queued = await track(ids.first);
    expect(queued, isNotNull, reason: 'the queued song is not deleted');
    expect((queued!.title, queued.isRef), ('Queued Only', true));
    expect((jsonDecode((await store.get('playback.progress'))!) as Map)['id'],
        ids.first);
    final pin = (await db.select(db.pins).get()).single;
    final pinned = await track(pin.targetId);
    expect(pinned, isNotNull, reason: 'the pinned song is not deleted');
    expect((pinned!.title, pinned.isRef), ('Pinned Only', true));
  });

  test('a song the server cannot describe does not stop the move, and is kept',
      () async {
    // An untagged file (no artist) and a song with no title: `refs/resolve` refuses the whole request for either, so they are never
    // sent. They stay, with the queue entries that name them.
    await legacySong('nd-noartist', 'No Artist', artist: null);
    await legacySong('nd-notitle', '', artist: 'Artist');
    final queue = QueueModel()
      ..replace([
        QueueItem(uid: 1, id: 'nd-noartist', title: 'No Artist'),
        QueueItem(uid: 2, id: 'nd-notitle', title: 'No Title'),
      ], startIndex: 0);
    final store = SyncStateStore(db, serverId);
    await DbPlaybackStateStore(store)
        .save(PersistedPlayback(queue: queue.toJson(), positionMs: 0));

    final report = (await upgrade().run()).getOrThrow();

    expect(await track('nd-noartist'), isNotNull);
    expect(await track('nd-notitle'), isNotNull);
    expect(
        (((jsonDecode((await store.get('playback.state'))!) as Map)['queue']
            as Map)['ids'] as List),
        ['nd-noartist', 'nd-notitle']);
    expect(report.songsDropped, 0);
  });

  test('a waiting edit names the ref afterwards, and its song is not deleted',
      () async {
    await legacySong('nd-liked', 'Liked Only');
    // A like the old server turned down: it stays parked, naming the song, until the person retries it.
    await db.into(db.outbox).insert(OutboxCompanion.insert(
        serverId: serverId,
        kind: 'star',
        payloadJson: jsonEncode({
          'songIds': ['nd-liked']
        }),
        createdAtMs: 1,
        status: const Value('failed')));

    (await upgrade().run()).getOrThrow();

    final row = (await db.select(db.outbox).get()).single;
    final id = (((jsonDecode(row.payloadJson) as Map)['songIds'] as List).single
        as String);
    final song = await track(id);
    expect(song, isNotNull, reason: 'the song the edit names is not deleted');
    expect((song!.title, song.isRef), ('Liked Only', true));
  });

  test(
      'a liked or rated song the server cannot name survives the move, with its mark',
      () async {
    // No artist, so the server cannot be asked about them; the like and the rating are the only things that make them the person's.
    await legacySong('nd-liked', 'Liked Untagged', starred: true, artist: null);
    await legacySong('nd-rated', 'Rated Untagged', rating: 4, artist: null);

    final report = (await upgrade().run()).getOrThrow();

    expect((await track('nd-liked'))?.starredAtMs, isNotNull);
    expect((await track('nd-rated'))?.userRating, 4);
    expect(report.songsDropped, 0);
  });

  test(
      'a liked song whose ref comes back with an empty id survives, with its like',
      () async {
    await legacySong('nd-liked', 'Liked Song', starred: true);
    server.answerEmptyId = true; // a server fault: the answer names no ref

    final report = (await upgrade().run()).getOrThrow();

    final row = await track('nd-liked');
    expect(row, isNotNull);
    expect(row!.starredAtMs, isNotNull);
    expect(report.songsMoved, 0);
  });

  test('running it again after it finished changes nothing', () async {
    final refs = await arrange();
    (await upgrade().run()).getOrThrow();
    final before = (await db.select(db.playlistEntries).get())
        .map((e) => (e.playlistId, e.position, e.trackId))
        .toList();

    (await upgrade().run()).getOrThrow();

    expect(
        (await db.select(db.playlistEntries).get())
            .map((e) => (e.playlistId, e.position, e.trackId))
            .toList(),
        before);
    expect(await track(refs.a), isNotNull);
  });
}
