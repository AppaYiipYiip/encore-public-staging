import 'dart:async';
import 'dart:io';
import 'dart:isolate';

import 'package:drift/drift.dart' show GeneratedDatabase, driftRuntimeOptions;
import 'package:drift/native.dart';
// ignore: experimental_member_use
import 'package:drift/remote.dart' show DriftRemoteException;
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:encore/data/db/search_function.dart';
import 'package:encore/domain/search_text.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;
import 'package:sqlite3/common.dart';
import 'package:sqlite3/sqlite3.dart';

import '../../generated_migrations/schema_v11.dart' as v11;
import '../../generated_migrations/schema_v5.dart' as v5;

/// The app and the background sync job open the same file at the same time
/// after an update (WorkManager starts about a second after the app). Both
/// read the old version before either writes the new one, so both used to run
/// the same upgrade steps: a column added twice ("duplicate column name"), or
/// the search tables dropped again under the other opener's feet ("no such
/// table: search_meta"), which left the app unable to sign in until restart.
///
/// These open two real connections on one real file, in two isolates, from an
/// old version, and require both to open and find the data.
void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  late Directory folder;

  setUp(() async {
    folder = await Directory.systemTemp.createTemp('encore_two_openers');
  });

  tearDown(() async {
    if (folder.existsSync()) await folder.delete(recursive: true);
  });

  test('an upgrade that fails changes nothing, and the next open upgrades',
      () async {
    final file = File(p.join(folder.path, 'fails.sqlite'));
    // From v5: the steps before v12 add columns, and a failure must undo them
    // too, or the next open adds them again ("duplicate column name").
    await _writeOldDatabase(5, file);
    // A view where the v12 step drops a table: DROP TABLE fails half way,
    // after it has already dropped track_fts.
    final raw = sqlite3.open(file.path);
    raw.execute('CREATE TABLE track_fts(marker TEXT)');
    raw.execute('CREATE VIEW album_fts AS SELECT 1 AS rowid');
    raw.close();

    final failed = AppDatabase(NativeDatabase(file, setup: _setupConnection));
    await expectLater(
      failed.select(failed.servers).get(),
      throwsA(isA<SqliteException>()),
    );
    await failed.close();

    // The whole upgrade rolled back: the table dropped before the failure is
    // back, and the version is the old one, so the next open tries again.
    final probe = sqlite3.open(file.path);
    expect(probe.userVersion, 5);
    expect(
      probe.select("SELECT 1 FROM sqlite_master WHERE name = 'track_fts'"),
      isNotEmpty,
      reason: 'a failed step must not keep the work of the steps before it',
    );
    probe.execute('DROP VIEW album_fts');
    probe.close();

    final again = AppDatabase(NativeDatabase(file, setup: _setupConnection));
    expect(await again.select(again.servers).get(), hasLength(1));
    expect(await SearchDao(again).tracks(1, 'ける').get(), hasLength(1));
    await again.close();
  });

  for (final version in const [11, 5]) {
    test(
        'two openers upgrading one v$version file both open, and every step '
        'ran once', () async {
      // The advisor's pass mark for v11: a library as build 179 leaves it,
      // upgraded by the app and the background job together, 20 times out of
      // 20. v5 is the addColumn proof; four rounds are enough there.
      final rounds = version == 11 ? 20 : 4;
      for (var round = 0; round < rounds; round++) {
        final file = File(p.join(folder.path, 'v$version-$round.sqlite'));
        await _writeOldDatabase(version, file);
        final path = file.path;

        final List<({int servers, List<String> found, String? fold})> opened;
        if (version >= 10) {
          // The second opener is held at its connection setup until the
          // first one has begun its index work at open: that is the moment
          // the background job reached on the phone (it read the old version
          // while the app was still upgrading). Without the hold the two
          // isolates' phases drift apart and the race is not reliable.
          final second = Isolate.run(() => _openOnce(path, waitForFirst: true));
          final first = Isolate.run(() => _openOnce(path));
          opened = await Future.wait([first, second]);
        } else {
          opened = await Future.wait([
            Isolate.run(() => _openOnce(path)),
            Isolate.run(() => _openOnce(path)),
          ]);
        }

        for (final one in opened) {
          expect(one.servers, 1, reason: 'v$version round $round: row kept');
          expect(one.found, ['t1'],
              reason: 'v$version round $round: search finds the song');
          expect(one.fold, searchFoldRevision,
              reason: 'v$version round $round: the index has this fold');
        }

        // The file itself: current version, intact, every row still there.
        final check =
            AppDatabase(NativeDatabase(file, setup: _setupConnection));
        expect(
          (await check.customSelect('PRAGMA user_version').getSingle())
              .read<int>('user_version'),
          check.schemaVersion,
          reason: 'v$version round $round',
        );
        expect(
          (await check.customSelect('PRAGMA integrity_check').getSingle())
              .read<String>('integrity_check'),
          'ok',
          reason: 'v$version round $round',
        );
        expect(await check.select(check.servers).get(), hasLength(1));
        final keptTracks = await check.select(check.tracks).get();
        expect(keptTracks, hasLength(1001));
        expect(
          keptTracks.where((track) => track.starredAtMs != null).single.id,
          't1',
          reason: 'v$version round $round: the like is still there',
        );
        expect(
          (await check.select(check.playlists).get()).single.id,
          'pl1',
          reason: 'v$version round $round: the playlist is still there',
        );
        expect(
          (await check.select(check.downloads).get()).single.localPath,
          '/music/t1.m4a',
          reason: 'v$version round $round: the download is still there',
        );
        expect(
          (await check.select(check.pins).get()).single.targetType,
          'liked',
          reason: 'v$version round $round: the pin is still there',
        );
        await check.close();
      }
    }, timeout: const Timeout(Duration(minutes: 3)));
  }

  // The other writer holds the lock 7 s: longer than the 5 s wait normal work
  // gets, shorter than the wait an open is allowed (the upgrade and the index
  // rebuild take 8-24 s on a slow phone with a big library, so a second
  // opener that only waited 5 s failed with "database is locked" and drift
  // kept that error: that AppDatabase failed every later query until the
  // process restarted).
  //
  // The 7 s hold is also longer than what SQLite's own busy wait survives in
  // `flutter test`: measured there, a 120000 ms busy_timeout waited only
  // about 1.3 s (a 5000 ms one about 64 ms), because the sampling profiler's
  // signals cut its sleeps short; a plain `dart run` and a release/AOT
  // executable wait the whole timeout (see `_waitForOpen` in
  // app_database.dart). So these tests prove the deadline the database keeps
  // itself, not the sleeps of the busy handler.
  const held = Duration(seconds: 7);

  test('an upgrade waits for another writer instead of failing', () async {
    final file = File(p.join(folder.path, 'upgrade-wait.sqlite'));
    await _writeOldDatabase(11, file);

    final opened = await _openWhileWriteLockHeld(
      file,
      held,
      () => _openOnce(file.path),
    );

    expect(opened.servers, 1);
    expect(opened.found, ['t1']);
    expect(opened.fold, searchFoldRevision);
  });

  test('an index rebuild at open waits for another writer instead of failing',
      () async {
    final file = File(p.join(folder.path, 'rebuild-wait.sqlite'));
    await _writeOldDatabase(11, file);
    // Bring the file to this build's schema and index, then mark the index as
    // made by an older fold: the next open has nothing to migrate and only
    // rebuilds the index, which is the other long hold.
    final first = AppDatabase(NativeDatabase(file, setup: _setupConnection));
    await first.select(first.servers).get();
    await first.close();
    final raw = sqlite3.open(file.path);
    raw.execute("UPDATE search_meta SET value = 'old' WHERE key = 'fold'");
    raw.close();

    final opened = await _openWhileWriteLockHeld(
      file,
      held,
      () => _openOnce(file.path),
    );

    expect(opened.servers, 1);
    expect(opened.found, ['t1']);
    expect(opened.fold, searchFoldRevision);
  });

  test('a fresh install waits for another writer instead of failing', () async {
    final file = File(p.join(folder.path, 'fresh-wait.sqlite'));

    final opened = await _openWhileWriteLockHeld(
      file,
      held,
      () => _openOnce(file.path),
    );

    expect(opened.servers, 0);
    expect(opened.fold, searchFoldRevision);
  });

  // The same waits, but opened the way the app opens the database: SQLite runs
  // in a background isolate (`NativeDatabase.createInBackground`, which is
  // what `drift_flutter`'s `driftDatabase` uses through
  // `createBackgroundConnection`), so a statement's error comes back as a
  // `DriftRemoteException` carrying the original SQLite error, never as a
  // bare `SqliteException`. The tests above open in this isolate and cannot
  // see that difference.
  group('opened as the app opens it (SQLite on a background isolate)', () {
    test('an upgrade waits for another writer instead of failing', () async {
      final file = File(p.join(folder.path, 'upgrade-bg.sqlite'));
      await _writeOldDatabase(11, file);

      final opened = await _openWhileWriteLockHeld(
        file,
        held,
        () => _openOnceInBackground(file.path),
      );

      expect(opened.servers, 1);
      expect(opened.found, ['t1']);
      expect(opened.fold, searchFoldRevision);
    });

    test('an index rebuild at open waits for another writer instead of failing',
        () async {
      final file = File(p.join(folder.path, 'rebuild-bg.sqlite'));
      await _writeOldDatabase(11, file);
      final first = AppDatabase(NativeDatabase(file, setup: _setupConnection));
      await first.select(first.servers).get();
      await first.close();
      final raw = sqlite3.open(file.path);
      raw.execute("UPDATE search_meta SET value = 'old' WHERE key = 'fold'");
      raw.close();

      final opened = await _openWhileWriteLockHeld(
        file,
        held,
        () => _openOnceInBackground(file.path),
      );

      expect(opened.servers, 1);
      expect(opened.found, ['t1']);
      expect(opened.fold, searchFoldRevision);
    });

    test('a fresh install waits for another writer instead of failing',
        () async {
      final file = File(p.join(folder.path, 'fresh-bg.sqlite'));

      final opened = await _openWhileWriteLockHeld(
        file,
        held,
        () => _openOnceInBackground(file.path),
      );

      expect(opened.servers, 0);
      expect(opened.fold, searchFoldRevision);
    });

    test('a non-WAL file waits to switch to WAL while another writer holds it',
        () async {
      final file = File(p.join(folder.path, 'wal-switch-bg.sqlite'));
      // A current database in rollback-journal mode: the open has nothing to
      // migrate and no rebuild to do, so the first statement that needs the
      // write lock is `PRAGMA journal_mode = WAL` in beforeOpen. SQLite
      // answers that switch with SQLITE_BUSY at once when another connection
      // holds the write lock (it does not call the busy handler), so only the
      // open's own wait can carry it past the held lock.
      final first = AppDatabase(NativeDatabase(file, setup: _setupConnection));
      await first.select(first.servers).get();
      await first.close();
      final raw = sqlite3.open(file.path);
      raw.execute('PRAGMA journal_mode = DELETE');
      raw.close();

      final opened = await _openWhileWriteLockHeld(
        file,
        held,
        () => _openOnceInBackground(file.path),
      );

      expect(opened.servers, 0);
      expect(opened.fold, searchFoldRevision);
      // The switch really happened, and it happened after the wait.
      final probe = sqlite3.open(file.path);
      try {
        expect(
            probe.select('PRAGMA journal_mode').single['journal_mode'], 'wal');
      } finally {
        probe.close();
      }
    });

    test('a normal open reads while another writer holds the file', () async {
      final file = File(p.join(folder.path, 'normal-bg.sqlite'));
      await _writeOldDatabase(11, file);
      final first = AppDatabase(NativeDatabase(file, setup: _setupConnection));
      await first.select(first.servers).get();
      await first.close();

      // Nothing to migrate and no rebuild due: this open takes no write lock,
      // so it neither waits nor fails (measured: it opened in about 40 ms
      // while the lock was held 7 s). It must keep working - the retry must
      // not turn a good open into a bad one.
      final opened = await _openWhileWriteLockHeld(
        file,
        held,
        () => _openOnceInBackground(file.path),
        mustWait: false,
      );

      expect(opened.servers, 1);
      expect(opened.found, ['t1']);
      expect(opened.fold, searchFoldRevision);
    });

    test('a transaction whose BEGIN failed leaves nothing open for the next',
        () async {
      final file = File(p.join(folder.path, 'clean-retry.sqlite'));
      final db = AppDatabase(
        NativeDatabase.createInBackground(file, setup: _setupConnection),
      );
      addTearDown(db.close);
      // Open it once so the schema exists.
      await db.select(db.servers).get();
      // A short wait, so the lock held below outlasts it on every platform:
      // Windows spends the whole busy timeout, the test VM's wait ends early
      // (see _waitForOpen).
      await db.customStatement('PRAGMA busy_timeout = 300');

      // Another connection holds the write lock past that wait, so this
      // BEGIN fails as it did in the app after an update.
      final writer = sqlite3.open(file.path);
      writer.execute('BEGIN IMMEDIATE');
      final released = Completer<void>();
      Timer(const Duration(seconds: 1), () {
        writer.execute('COMMIT');
        released.complete();
      });

      var inserted = 0;
      await expectLater(
        db.transaction(() async {
          inserted = await db.into(db.servers).insert(ServersCompanion.insert(
                name: 'half',
                username: 'half',
                endpointsJson: '[]',
                createdAtMs: 0,
              ));
        }),
        throwsA(isA<DriftRemoteException>()),
      );
      expect(inserted, 0);
      await released.future;
      writer.close();

      // The retry starts clean: a new transaction begins, writes and
      // commits, and another connection sees it after.
      await db.transaction(() async {
        await db.into(db.servers).insert(ServersCompanion.insert(
              name: 'whole',
              username: 'whole',
              endpointsJson: '[]',
              createdAtMs: 1,
            ));
      });
      final probe = sqlite3.open(file.path);
      try {
        expect(
          probe
              .select("SELECT name FROM servers ORDER BY name")
              .map((r) => r['name']),
          ['whole'],
        );
      } finally {
        probe.close();
      }
    });
  });
}

/// Holds SQLite's write lock on [file] here for [hold] while [open] runs in
/// another isolate, then lets it go.
///
/// A live writer holding the lock is what an opener meets after an update;
/// the open must wait for it, not fail. The sleep blocks only this isolate.
/// The open must also have really waited: one that returned before the lock
/// was let go would prove nothing.
Future<T> _openWhileWriteLockHeld<T>(
  File file,
  Duration hold,
  Future<T> Function() open, {
  bool mustWait = true,
}) async {
  final database = sqlite3.open(file.path);
  try {
    // The COMMIT at the end must wait for the opener that won the lock once the hold is over. Without a
    // timeout it fails at once with "database is locked", which is the holder's race, not the app's; the
    // assertion below still requires the open to have waited for the whole hold.
    database.execute('PRAGMA busy_timeout = 120000');
    // Takes the write lock at once (the file may be brand new).
    database.execute('BEGIN IMMEDIATE');
    final opening = Isolate.run(open);
    final watch = Stopwatch()..start();
    sleep(hold);
    database.execute('COMMIT');
    final result = await opening;
    if (mustWait) {
      expect(
        watch.elapsed,
        greaterThanOrEqualTo(hold - const Duration(seconds: 1)),
        reason: 'the open must have waited for the writer, not skipped it',
      );
    }
    return result;
  } finally {
    database.close();
  }
}

/// A database as an older build left it: its schema, its rows, its stored fold
/// revision, in WAL like the app runs.
Future<void> _writeOldDatabase(int version, File file) async {
  final executor = NativeDatabase(file, setup: _setupConnection);
  final GeneratedDatabase db = switch (version) {
    5 => v5.DatabaseAtV5(executor),
    11 => v11.DatabaseAtV11(executor),
    _ => throw ArgumentError.value(version),
  };
  // Opening runs the snapshot's own onCreate and writes `user_version`.
  await db.customSelect('SELECT 1').get();
  await db.customStatement('PRAGMA journal_mode = WAL');
  // The search index an older build made, with an older fold revision.
  await db.customStatement('CREATE TABLE IF NOT EXISTS search_meta('
      'key TEXT PRIMARY KEY, value TEXT NOT NULL)');
  await db.customStatement(
      "INSERT OR REPLACE INTO search_meta(key, value) VALUES('fold', 'old')");
  await db.customStatement(
      'INSERT INTO servers(name, username, endpoints_json, capabilities_json, '
      "created_at_ms) VALUES('Home', 'listener', '[]', '{}', 0)");
  await db.customStatement(
      'INSERT INTO tracks(server_id, id, title, artist, album) '
      "VALUES(1, 't1', '夜に駆ける', 'Ёжик', 'الألبوم')");
  // A library of a real size: rebuilding its index at open takes long enough
  // that the second opener is certain to read the old version while the first
  // is still working (on the phone it is thousands of songs).
  await db.customStatement(
      'WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n '
      'WHERE i < 1000) '
      'INSERT INTO tracks(server_id, id, title, artist, album) '
      "SELECT 1, 'tr-' || i, 'song ' || i, 'artist', 'album' FROM n");
  await db.customStatement(
      'INSERT INTO playlists(server_id, id, name, song_count, changed_at_ms, '
      "entries_fetched_at_ms) VALUES(1, 'pl1', 'Mine', 2, 123, 5)");
  // A like (the song is starred), a pinned liked list and a finished
  // download: what the advisor's pass mark names beside songs and playlists.
  await db.customStatement(
      'UPDATE tracks SET starred_at_ms = 1700000000000 WHERE id = ?', ['t1']);
  await db.customStatement(
      "INSERT INTO pins(server_id, target_type, target_id, quality, "
      "created_at_ms) VALUES(1, 'liked', '', 'original', 1)");
  await db.customStatement(
      'INSERT INTO downloads(server_id, track_id, state, local_path, bytes, '
      "updated_at_ms) VALUES(1, 't1', 2, '/music/t1.m4a', 99, 5)");
  await db.close();
}

/// The connection as production opens it: the fold the index triggers call,
/// and the long open wait every writer needs when two openers meet.
void _setupConnection(CommonDatabase database) {
  database.execute('PRAGMA busy_timeout = $openBusyTimeoutMs');
  registerSearchFunction(database);
}

/// One opener, as the app or the background job does it: open, read the saved
/// server, search, read the fold revision, close.
///
/// With [waitForFirst], the connection setup blocks until the other opener has
/// created the search index's triggers at open - the same overlap the
/// background job had with the app - so this opener is certain to read the old
/// version after the other began upgrading.
Future<({int servers, List<String> found, String? fold})> _openOnce(
  String path, {
  bool waitForFirst = false,
}) async {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  void setup(CommonDatabase database) {
    _setupConnection(database);
    if (waitForFirst) _waitForSchemaObject(path, 'trigger', 'artists_fts_au');
  }

  final db = AppDatabase(NativeDatabase(File(path), setup: setup));
  try {
    final servers = await db.select(db.servers).get();
    // The same read `_refreshSearchIndex` does at open (it is what the field
    // log showed failing), repeated like the app's reads are: the other
    // opener's drop and its re-create cannot both fall between two of them
    // unseen.
    String? fold;
    for (var i = 0; i < 100; i++) {
      fold = (await db
              .customSelect("SELECT value FROM search_meta WHERE key = 'fold'")
              .getSingleOrNull())
          ?.read<String>('value');
      await Future<void>.delayed(const Duration(milliseconds: 1));
    }
    final found = [
      for (final track in await SearchDao(db).tracks(1, 'ける').get()) track.id,
    ];
    return (servers: servers.length, found: found, fold: fold);
  } finally {
    await db.close();
  }
}

/// One opener as the app opens the database in production: SQLite runs in a
/// background isolate (`NativeDatabase.createInBackground`, the executor
/// `drift_flutter`'s `driftDatabase` builds through
/// `createBackgroundConnection`), and this isolate only talks to it - the same
/// reads as [_openOnce].
Future<({int servers, List<String> found, String? fold})> _openOnceInBackground(
    String path) async {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  final db = AppDatabase(
    NativeDatabase.createInBackground(File(path), setup: _setupConnection),
  );
  try {
    final servers = await db.select(db.servers).get();
    String? fold;
    for (var i = 0; i < 100; i++) {
      fold = (await db
              .customSelect("SELECT value FROM search_meta WHERE key = 'fold'")
              .getSingleOrNull())
          ?.read<String>('value');
      await Future<void>.delayed(const Duration(milliseconds: 1));
    }
    final found = [
      for (final track in await SearchDao(db).tracks(1, 'ける').get()) track.id,
    ];
    return (servers: servers.length, found: found, fold: fold);
  } finally {
    await db.close();
  }
}

/// Blocks this isolate until [name] (of [type]) exists in the file, or 5 s pass.
void _waitForSchemaObject(String path, String type, String name) {
  final probe = sqlite3.open(path);
  probe.execute('PRAGMA busy_timeout = 5000');
  final watch = Stopwatch()..start();
  try {
    while (watch.elapsed < const Duration(seconds: 5)) {
      final rows = probe.select(
        'SELECT 1 FROM sqlite_master WHERE type = ? AND name = ?',
        [type, name],
      );
      if (rows.isNotEmpty) return;
      sleep(const Duration(milliseconds: 2));
    }
  } finally {
    probe.close();
  }
}
