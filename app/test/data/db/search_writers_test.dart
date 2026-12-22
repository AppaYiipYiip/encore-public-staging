import 'dart:io';

import 'package:drift/drift.dart';
import 'package:drift/native.dart';
import 'package:encore/data/api/opensubsonic/models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/encore/encore_writer.dart';
import 'package:encore/data/sync/library_writer.dart';
import 'package:flutter_test/flutter_test.dart';

/// SRC-06: every writer of `tracks`, `albums` and `artists` feeds the search
/// index, and a writer that forgets is impossible: the FTS triggers call the
/// fold, and no Dart code writes the FTS tables itself.
///
/// The list of writers of those three tables (grep of `lib/`, 22 Dec 2026):
/// * writes the indexed text: `LibraryWriter.upsertTracks/_Albums/_Artists`,
///   `EncoreWriter.upsertRefs`;
/// * writes other columns only (the triggers ignore them): `linkSongsToListedArtists`
///   and `tombstoneUnseen` (tracks), `dropUnused`/`applyGone`/`applyLikes`
///   (tracks), `applySets` (albums, artists), `SyncEngine._reconcileStars`
///   (all three), `Outbox._setStarred` (all three), the album colour
///   (`artwork_color.dart`), the ref re-pointing (`encore_upgrade.dart`,
///   `encore_merge.dart`), and the deletes of a merge and an upgrade;
/// * `playlists` and `playlist_entries` have no full-text table, so their
///   writers (`sync_engine.dart`, `playlist_mutations.dart`,
///   `encore_mutations.dart`, `encore_writer.dart`) feed nothing.
void main() {
  late AppDatabase db;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home server',
          username: 'marwa',
          endpointsJson: '[]',
          createdAtMs: 0,
        ));
  });
  tearDown(() => db.close());

  Future<List<String>> found(String typed) async =>
      [for (final t in await SearchDao(db).tracks(serverId, typed).get()) t.id];

  test('a raw SQL insert is indexed (the trigger, not a Dart writer)',
      () async {
    await db.customStatement(
      'INSERT INTO tracks (server_id, id, title, artist) VALUES (?, ?, ?, ?)',
      [serverId, 'raw', 'مكتبة', 'فيروز'],
    );

    expect(await found('مكتبه'), ['raw']);
  });

  test('a drift insert, update and delete keep the index in step', () async {
    await db.into(db.tracks).insert(
        TracksCompanion.insert(serverId: serverId, id: 't1', title: '夜に駆ける'));

    expect(await found('ける'), ['t1']);

    await (db.update(db.tracks)..where((t) => t.id.equals('t1')))
        .write(const TracksCompanion(title: Value('我的中国心')));
    expect(await found('ける'), isEmpty);
    expect(await found('中国'), ['t1']);

    await (db.delete(db.tracks)..where((t) => t.id.equals('t1'))).go();
    expect(await found('中国'), isEmpty);
  });

  test('LibraryWriter.upsertTracks feeds the index, and re-upserts it',
      () async {
    final writer = LibraryWriter(db);
    await writer.upsertTracks(serverId, 1, [
      const SsSong(
          id: 's1', title: 'Мой ёжик', artist: 'Кино', album: 'Звезда'),
    ]);

    expect(await found('ежик'), ['s1']);

    await writer.upsertTracks(serverId, 1, [
      const SsSong(id: 's1', title: 'เพลงรัก ของเรา', artist: 'Кино'),
    ]);
    expect(await found('ежик'), isEmpty);
    expect(await found('รัก'), ['s1']);
  });

  test('LibraryWriter.upsertAlbums and upsertArtists feed the index', () async {
    final writer = LibraryWriter(db);
    await writer.upsertAlbums(serverId, 1, [
      const SsAlbum(id: 'al1', name: 'مكتبة', artist: 'فيروز'),
    ]);
    await writer.upsertArtists(serverId, 1, [
      const SsArtist(id: 'ar1', name: 'فيروز'),
    ]);

    expect(
        (await SearchDao(db).albums(serverId, 'مكتبه').get()).single.id, 'al1');
    expect((await SearchDao(db).artists(serverId, 'فيروز').get()).single.id,
        'ar1');
  });

  test('EncoreWriter.upsertRefs feeds the index', () async {
    await EncoreWriter(db, serverId, ownerName: 'tester').upsertRefs([
      EncoreRef.fromJson({
        'id': 'sr_${'a' * 26}',
        'title': '夜に駆ける',
        'artists': ['YOASOBI'],
        'album': '我的中国心',
      }),
    ]);

    expect(await found('ける'), ['sr_${'a' * 26}']);
    expect(await found('中国'), ['sr_${'a' * 26}']);
  });

  test('nothing in lib/ writes the FTS tables except the database', () {
    // The one way to bypass the fold triggers would be to write the FTS
    // tables directly. This scan fails on a new such write.
    final direct = RegExp(
      r'''(INSERT|UPDATE|DELETE)\s+(OR\s+\w+\s+)?(INTO|FROM)\s+["']?(track|album|artist)_fts''',
      caseSensitive: false,
    );
    final offenders = <String>[];
    final root = Directory('lib');
    for (final entity in root.listSync(recursive: true)) {
      if (entity is! File || !entity.path.endsWith('.dart')) continue;
      final path = entity.path.replaceAll('\\', '/');
      if (path.endsWith('app_database.dart')) continue;
      for (final line in entity.readAsLinesSync()) {
        if (line.trimLeft().startsWith('//')) continue;
        if (direct.hasMatch(line)) offenders.add('$path: $line');
      }
    }
    expect(offenders, isEmpty,
        reason: 'write the content table; the trigger owns the index');
  });
}
