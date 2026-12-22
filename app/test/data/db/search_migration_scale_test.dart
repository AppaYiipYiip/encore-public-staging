import 'package:drift/drift.dart' show Variable, driftRuntimeOptions;
import 'package:drift_dev/api/migrations_native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../generated_migrations/schema.dart';

/// SRC-06 on a library the size people have: what the first open after the
/// upgrade costs, and what it must not lose.
///
/// 20,000 generated songs (the owner's library is about 3,000; the offline
/// search budget of docs/00 is written for 50,000), 2,000 albums and 500
/// artists, in a real v11 database. The measured span is `AppDatabase` open
/// plus one query: the migration drops the raw-text index and writes the
/// fold's index for every row in one transaction.
void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  test('20,000 songs: every row kept, every row indexed, time reported',
      () async {
    const songs = 20000;
    const albums = 2000;
    const artists = 500;
    const titles = [
      'مَرْحَبًا بالعالم',
      'Мой ёжик',
      '夜に駆ける',
      '我的中国心',
      'เพลงรัก ของเรา',
      'संगीत की दुनिया',
      'Tiếng Việt',
      'Καλημέρα',
      '사랑해',
    ];

    final verifier = SchemaVerifier(GeneratedHelper());
    final schema = await verifier.schemaAt(11);
    final raw = schema.rawDatabase;
    raw.execute("INSERT INTO servers (id, name, username, endpoints_json, "
        "capabilities_json, created_at_ms) VALUES (1, 'S', 'u', '[]', '{}', 0)");
    final song = raw.prepare('INSERT INTO tracks '
        '(server_id, id, title, artist, album) VALUES (1, ?, ?, ?, ?)');
    for (var i = 0; i < songs; i++) {
      song.execute([
        'tr-$i',
        '${titles[i % titles.length]} song $i',
        '${titles[i % titles.length]} artist $i',
        '${titles[i % titles.length]} album $i',
      ]);
    }
    song.close();
    final album = raw.prepare(
        'INSERT INTO albums (server_id, id, name, artist) VALUES (1, ?, ?, ?)');
    for (var i = 0; i < albums; i++) {
      album.execute(['al-$i', '${titles[i % titles.length]} $i', 'فيروز']);
    }
    album.close();
    final artist = raw
        .prepare('INSERT INTO artists (server_id, id, name) VALUES (1, ?, ?)');
    for (var i = 0; i < artists; i++) {
      artist.execute(['ar-$i', '${titles[i % titles.length]} artist $i']);
    }
    artist.close();

    final watch = Stopwatch()..start();
    final db = AppDatabase(schema.newConnection());
    // The first query opens the database: migration, index rebuild, then this.
    final rows = await db
        .customSelect('SELECT count(*) AS n FROM tracks')
        .getSingle()
        .then((r) => r.read<int>('n'));
    watch.stop();

    // ignore: avoid_print
    print('SRC-06 migration: $songs songs, $albums albums, $artists artists '
        'in ${watch.elapsedMilliseconds} ms');

    expect(rows, songs, reason: 'not one song may be lost');
    expect(await db.select(db.albums).get(), hasLength(albums));
    expect(await db.select(db.artists).get(), hasLength(artists));
    // Every song reached the index: the word every title shares is in all of
    // them, and the index answers with exactly that many rows.
    final indexed = await db
        .customSelect(
            'SELECT count(*) AS n FROM track_fts '
            'WHERE track_fts MATCH ?1',
            variables: [
              Variable<String>('"song"*'),
            ])
        .getSingle()
        .then((r) => r.read<int>('n'));
    expect(indexed, songs);
    final dao = SearchDao(db);
    for (final word in ['مرحبا', 'ежик', '駆ける', '中国', 'รัก']) {
      expect(await dao.tracks(1, word).get(), isNotEmpty, reason: word);
    }
    await db.close();

    // A wide ceiling, so a slow machine does not fail the build but a
    // pathological regression (quadratic work, a rebuild per row) does. The
    // measured value is printed above and in the pull request.
    expect(watch.elapsed, lessThan(const Duration(seconds: 30)));
  }, timeout: const Timeout(Duration(minutes: 3)));
}
