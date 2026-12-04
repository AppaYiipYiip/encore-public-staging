import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_sync.dart';
import 'package:encore/data/sync/sync_engine.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_encore_server.dart';
import '../support/fake_subsonic_server.dart';

/// B-140: a phone that talked to a plain music server meets an Encore server. Its rows become refs and the profile becomes an Encore one in
/// ONE step: refs behind a plain session play nothing, and a sync the old way would put the old rows back and retire every ref.
class _OneDoor implements HttpClientAdapter {
  _OneDoor(this.music, this.encore);

  final FakeSubsonicServer music;
  final FakeEncoreServer encore;
  bool encoreInstalled = false;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    if (!options.uri.path.startsWith('/encore/')) {
      return music.adapter.fetch(options, requestStream, cancelFuture);
    }
    if (!encoreInstalled) {
      return Future.value(ResponseBody.fromString(
          jsonEncode({
            'error': {'code': 'not_found'}
          }),
          404,
          headers: {
            Headers.contentTypeHeader: ['application/json'],
          }));
    }
    return encore.adapter.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

const _oldList = 'AbCdEfGhIjKlMnOpQrStUv';
const _newList = 'pl_22222222222222222222222222';

void main() {
  late AppDatabase db;
  late FakeEncoreServer encore;
  late _OneDoor door;
  late int serverId;
  late ServerSession session;

  Future<ServerRow> row() =>
      (db.select(db.servers)..where((s) => s.id.equals(serverId))).getSingle();

  Future<ServerSession> signedIn() async => ServerSession.create(
      verifyAddresses: false,
      db: db,
      server: await row(),
      password: 'x',
      dio: Dio()..httpClientAdapter = door);

  Future<bool> isEncore() async =>
      (jsonDecode((await row()).capabilitiesJson) as Map)['encore'] == true;

  /// Songs by kind: how many rows are refs and how many are the music server's, and how many are marked removed.
  Future<(int, int, int)> songs() async {
    final rows = await db.select(db.tracks).get();
    return (
      rows.where((r) => r.isRef && r.deletedAtMs == null).length,
      rows.where((r) => !r.isRef && r.deletedAtMs == null).length,
      rows.where((r) => r.deletedAtMs != null).length,
    );
  }

  Future<String?> state(String key) => SyncStateStore(db, serverId).get(key);

  Future<void> until(Future<bool> Function() done) async {
    for (var i = 0; i < 300 && !await done(); i++) {
      await Future<void>.delayed(const Duration(milliseconds: 20));
    }
  }

  /// A phone with months on the plain music server: six songs, an old playlist with a download pin.
  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'Home',
        username: 'tester',
        endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
        createdAtMs: 0));
    final music = FakeSubsonicServer()..seed(songCount: 6, albumCount: 2);
    encore = FakeEncoreServer();
    door = _OneDoor(music, encore);
    session = await signedIn();
    expect(await session.sync.run(), isA<SyncCompleted>());
    expect(await songs(), (0, 6, 0));
    await db.into(db.playlists).insert(PlaylistsCompanion.insert(
        serverId: serverId,
        id: _oldList,
        name: 'Gym',
        owner: const Value('tester'),
        songCount: const Value(0)));
    await db.into(db.pins).insert(PinsCompanion.insert(
        serverId: serverId,
        targetType: 'playlist',
        targetId: _oldList,
        createdAtMs: 1));
    // The same address now answers as an Encore server that keeps those songs.
    final refs = [
      for (var i = 0; i < 6; i++)
        encore.addRef('Song $i', 'Alcest',
            album: 'Album ${i % 2}',
            fileId: 's$i',
            meta: {'albumId': 'al${i % 2}'})
    ];
    encore.addPlaylist(_newList, 'Gym', [refs.first], sourceId: 'nd:$_oldList');
    door.encoreInstalled = true;
  });

  tearDown(() async {
    await session.dispose();
    await db.close();
  });

  /// The first look finds the Encore server and moves the phone, while the library cannot be pulled yet.
  Future<void> movedWithoutALibrary() async {
    encore.failChanges = true;
    await session.start();
    await until(isEncore);
  }

  test(
      'the rows and the profile move in one step: a pull that fails afterwards leaves an Encore phone, never refs behind a plain one',
      () async {
    await movedWithoutALibrary();

    expect(await isEncore(), isTrue);
    expect(await songs(), (6, 0, 0));
    expect(await state(EncoreSync.movedKey), '1');
  });

  test(
      'the session from before the move never syncs the old way again, whoever asks it',
      () async {
    await movedWithoutALibrary();

    expect(await session.sync.run(force: true), isA<SyncBusy>());
    expect(await session.sync.probe(), isA<ProbeBusy>());
    expect(await songs(), (6, 0, 0),
        reason: 'no old row back beside the refs, no ref retired');
  });

  test(
      'nor does that session fetch a playlist or deliver an edit the old way after the move',
      () async {
    await movedWithoutALibrary();
    await db.into(db.outbox).insert(OutboxCompanion.insert(
        serverId: serverId,
        kind: 'star',
        payloadJson: '{"songIds":["sr_x"]}',
        createdAtMs: 1));
    final asked = door.music.adapter.requests.length;

    expect((await session.sync.refreshPlaylist(_oldList)).isOk, isTrue);
    expect(await session.outbox.flush(), 0);

    expect(door.music.adapter.requests.length, asked,
        reason: 'the music server is not asked or told anything');
    expect((await db.select(db.outbox).get()).single.status, 'pending',
        reason: 'it waits for the Encore way of delivering it');
  });

  test(
      'killed after the move: the next start is an Encore one, and its syncing finishes the move however often the pull fails first',
      () async {
    await movedWithoutALibrary();
    await session.dispose();

    session = await signedIn();
    expect(session.encoreApi, isNotNull);
    expect(await session.sync.run(force: true), isA<SyncFailed>());
    expect(await state(EncoreSync.doneKey), isNull);

    encore.failChanges = false;
    expect(await session.sync.run(force: true), isA<SyncCompleted>());

    expect((await db.select(db.playlists).get()).map((p) => p.id), [_newList]);
    expect((await db.select(db.pins).get()).single.targetId, _newList);
    expect((await state(EncoreSync.doneKey), await state(EncoreSync.movedKey)),
        ('1', null));
    expect((await songs()).$2, 0);
  });

  test(
      'a move that fails before its point of no return changes nothing, and the old way goes on',
      () async {
    encore.failMigration = true;
    await session.start();
    await until(() async => session.upgrade.value.failure != null);

    expect(await isEncore(), isFalse);
    expect(await songs(), (0, 6, 0));
    expect(await session.sync.run(force: true), isA<SyncCompleted>());
  });
}
