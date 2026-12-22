import 'dart:io';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:drift_dev/api/migrations_native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:sqlite3/sqlite3.dart';

import '../../generated_migrations/schema.dart';

/// SRC-06, the review's hostile half: a real v11 file upgraded (and upgraded
/// again), a kill left over, rows full of NULLs, emoji, lone marks, quotes and
/// enormous titles, and every search input that FTS5 would read as syntax.
void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late SchemaVerifier verifier;
  late Directory folder;

  setUpAll(() async {
    verifier = SchemaVerifier(GeneratedHelper());
    folder = await Directory.systemTemp.createTemp('src06_review');
  });
  tearDownAll(() => folder.delete(recursive: true));

  /// A v11 database file with the review's rows, made by `VACUUM INTO` from
  /// the frozen v11 schema (a real file, so it can be opened twice).
  Future<File> v11File(String name) async {
    final schema = await verifier.schemaAt(11);
    final raw = schema.rawDatabase;
    raw.execute("INSERT INTO servers (id, name, username, endpoints_json, "
        "capabilities_json, created_at_ms) VALUES (1, 'S', 'u', '[]', '{}', 0)");
    const long = 10000;
    final rows = <List<String?>>[
      ['plain', 'Back in Black', 'AC/DC', 'Back in Black'],
      ['arabic', 'مَرْحَبًا بالعالم', 'فيروز', 'مكتبة'],
      ['emoji', '🎵 song 🎵', null, null],
      ['quotes', 'He said "hi" and it\'s *fine*', 'NEAR(artist)', 'AND OR NOT'],
      ['marks', 'a\u0301 \u0e48\u064e lone marks', '\u0301', null],
      ['nulls', 'Only a title', null, null],
      ['long', 'Ab ${'x' * long}', 'Artist ${'y' * 500}', null],
      ['japanese', '夜に駆ける', 'YOASOBI', null],
      ['chinese', '我的中国心', 'Artist', null],
      ['thai', 'เพลงรัก ของเรา', 'Artist', null],
    ];
    for (final row in rows) {
      raw.execute(
        'INSERT INTO tracks (server_id, id, title, artist, album) VALUES (1, ?, ?, ?, ?)',
        row,
      );
    }
    raw.execute(
        "INSERT INTO artists (server_id, id, name) VALUES (1, 'ar-1', 'فيروز')");
    raw.execute(
        "INSERT INTO albums (server_id, id, name, artist) VALUES (1, 'al-1', 'مكتبة', 'فيروز')");
    final file = File('${folder.path}/$name.sqlite');
    raw.execute('VACUUM INTO ?', [file.path]);
    return file;
  }

  Future<void> expectHealthy(AppDatabase db) async {
    expect(await db.select(db.tracks).get(), hasLength(10));
    final indexed = await db
        .customSelect('SELECT count(*) AS n FROM track_fts')
        .getSingle()
        .then((r) => r.read<int>('n'));
    expect(indexed, 10, reason: 'one index row per song, never two');
    final dao = SearchDao(db);
    expect(
        [for (final t in await dao.tracks(1, 'black').get()) t.id], ['plain']);
    expect(await dao.tracks(1, 'مرحبا').get(), isNotEmpty);
    expect(await dao.tracks(1, '駆ける').get(), isNotEmpty);
    expect(await dao.tracks(1, '中国').get(), isNotEmpty);
    expect(await dao.tracks(1, 'รัก').get(), isNotEmpty);
    expect((await dao.artists(1, 'فيروز').get()).single.id, 'ar-1');
    expect((await dao.albums(1, 'مكتبه').get()).single.id, 'al-1');
    // A hostile query on the real upgraded library is answered, not thrown.
    for (final input in _hostile) {
      await dao.tracks(1, input).get();
      await dao.albums(1, input).get();
      await dao.artists(1, input).get();
      await dao.playlistEntryPositions(1, 'p', input).get();
      await dao.likedTrackIds(1, input).get();
    }
  }

  test('a real v11 file upgrades and opens again with no duplicate index row',
      () async {
    final file = await v11File('twice');
    final first = AppDatabase(NativeDatabase(file));
    await expectHealthy(first);
    await first.close();

    final second = AppDatabase(NativeDatabase(file));
    await expectHealthy(second);
    await second.close();
  });

  test('a kill during the v12 migration leaves a file the next open repairs',
      () async {
    final file = await v11File('killed');
    // What a kill after part of onUpgrade leaves: some triggers and the track
    // index gone, the version still 11 (the migration transaction never
    // committed its last statement).
    final raw = sqlite3.open(file.path);
    raw.execute('DROP TRIGGER IF EXISTS tracks_fts_ai');
    raw.execute('DROP TRIGGER IF EXISTS tracks_fts_au');
    raw.execute('DROP TABLE IF EXISTS track_fts');
    expect(raw.select('PRAGMA user_version').single.values.single, 11);
    raw.close();

    final db = AppDatabase(NativeDatabase(file));
    await expectHealthy(db);
    await db.close();
  });

  test('a second connection stopped while dropping the old index loses nothing',
      () async {
    final file = await v11File('raced');
    // The app's connection upgrades the file...
    final app = AppDatabase(NativeDatabase(file));
    await expectHealthy(app);
    await app.close();
    // ...while the background job's connection had already read version 11 (the
    // new number is written only when the app's whole open is done), so it runs
    // the same upgrade over the finished index and stops at its last drop: a
    // view in the table's place makes that one statement fail, as a kill there
    // would leave it never run.
    final raw = sqlite3.open(file.path);
    raw.execute('PRAGMA user_version = 11');
    raw.execute('ALTER TABLE search_meta RENAME TO search_meta_kept');
    raw.execute('CREATE VIEW search_meta AS SELECT * FROM search_meta_kept');
    raw.close();
    final job = AppDatabase(NativeDatabase(file));
    await expectLater(job.select(job.tracks).get(),
        throwsA(predicate((e) => '$e'.contains('DROP VIEW'))),
        reason: 'the upgrade stopped at the drop of search_meta');
    await job.close();
    final after = sqlite3.open(file.path);
    after.execute('DROP VIEW search_meta');
    after.execute('ALTER TABLE search_meta_kept RENAME TO search_meta');
    after.execute('PRAGMA user_version = 12'); // what the app had written
    after.close();

    final next = AppDatabase(NativeDatabase(file));
    await expectHealthy(next);
    await next.close();
  });

  test('a kill during the index rebuild is finished by the next open',
      () async {
    final file = await v11File('half');
    final first = AppDatabase(NativeDatabase(file));
    await expectHealthy(first);
    // What a kill inside `_refreshSearchIndex`'s transaction leaves: its work
    // rolled back, so the index is one wrong entry and the revision is absent.
    await first.customStatement(
        "INSERT INTO track_fts(track_fts) VALUES('delete-all')");
    await first.customStatement(
        "INSERT INTO track_fts(rowid, title) VALUES (1, 'zzz')");
    await first.customStatement('DELETE FROM search_meta');
    await first.close();

    final again = AppDatabase(NativeDatabase(file));
    await expectHealthy(again);
    expect(await SearchDao(again).tracks(1, 'zzz').get(), isEmpty);
    await again.close();
  });
}

/// What FTS5 reads as syntax (or as an empty query), plus marks, emoji and
/// absurd lengths: none may reach the index as an expression that throws.
final _hostile = [
  '',
  ' ',
  '"',
  '*',
  '-',
  'AND',
  'OR',
  'NOT',
  'NEAR',
  'NEAR(x)',
  'NEAR(a b, 2)',
  '(',
  ')',
  ':',
  'title:foo',
  '^a',
  'a^',
  "'",
  '--',
  'a:',
  '((((',
  '"unterminated',
  'AND AND',
  'a NEAR/2 b',
  'a AND b OR NOT c',
  '-a +b',
  '"a b"',
  'a*',
  '!!!',
  '\u0301',
  '\u0e48',
  '\u064e',
  '🎵',
  // A thousand characters, as a paste can be, in scripts of each shape.
  'a' * 1000,
  '夜' * 1000,
  'م' * 1000,
  'ก' * 1000,
  '" ' * 500,
  '🎵' * 1000,
  'word ' * 200,
];
