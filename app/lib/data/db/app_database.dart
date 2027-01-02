import 'package:drift/drift.dart';
// ignore: experimental_member_use
import 'package:drift/remote.dart' show DriftRemoteException;
// The fold has to live on the SQLite connection itself. drift keeps the raw
// database behind its delegate, so this reaches it the way NativeDatabase
// does; `open_database.dart` registers the function through `setup` on the
// production isolate, and a connection with neither fails at open (below).
// ignore: implementation_imports
import 'package:drift/src/runtime/executor/helpers/engines.dart'
    show DelegatedDatabase;
// ignore: implementation_imports, invalid_use_of_internal_member
import 'package:drift/src/sqlite3/database.dart' show Sqlite3Delegate;
import 'package:sqlite3/common.dart' show SqliteException;

import '../../domain/search_text.dart';
import 'search_function.dart';
import 'tables.dart';

part 'app_database.g.dart';

/// The wait for another writer while the database is being OPENED: connection
/// setup, the WAL switch, the create/upgrade transaction and the search index
/// rebuild in `beforeOpen`.
///
/// After an update the app and the background sync job open the same file at
/// once, and the opener that upgrades holds SQLite's write lock for the whole
/// work: 8-24 s on a slow phone with about 50,000 songs. The other opener then
/// only ever waits for a live writer (a dead process releases its lock), so it
/// waits long instead of failing with "database is locked" - an error drift
/// keeps: that AppDatabase instance fails every later query until the process
/// restarts.
const int openBusyTimeoutMs = 120000;

/// The wait for another writer during normal work, once opening has finished:
/// the app and the background sync job may write at the same time, and a short
/// wait keeps a blocked write visible instead of hiding it for minutes.
const int busyTimeoutMs = 5000;

/// The single local database (ADR-003/ADR-004).
///
/// Opened on a background isolate in production (see `open_database.dart`);
/// tests use an in-memory executor.
@DriftDatabase(
  tables: [
    Servers,
    Artists,
    Albums,
    Tracks,
    Playlists,
    PlaylistEntries,
    Pins,
    Downloads,
    Outbox,
    PlayHistory,
    Lyrics,
    SyncState,
    RecommendationsCache,
    Requests,
    CoverFallbacks,
    PlaylistAliases,
    Leases,
  ],
)
class AppDatabase extends _$AppDatabase {
  AppDatabase(super.executor);

  /// Bump together with a migration step *and* a schema snapshot
  /// (`dart run drift_dev schema dump ...`) so migrations are testable.
  @override
  int get schemaVersion => 14;

  @override
  MigrationStrategy get migration => MigrationStrategy(
        onCreate: (m) => _inOneWriter(() async {
          // Another opener may have created it while this one waited for the
          // lock (its own read of the version was made before that).
          if (await _storedSchemaVersion() >= schemaVersion) return;
          await m.createAll();
          await _createSearchIndex();
          // Written in the same transaction as the schema: a kill can never
          // leave tables without the version that says they are there.
          await customStatement('PRAGMA user_version = $schemaVersion');
        }),
        onUpgrade: (m, _, to) => _inOneWriter(() async {
          // drift read the version before it called us, and another opener
          // may have upgraded the file since. Inside the lock the stored
          // version is the one that counts: the steps run from it, so each
          // runs exactly once, by whichever opener gets here first.
          final from = await _storedSchemaVersion();
          if (from >= to) return;
          // Additive migrations only (never destroy user data).
          if (from < 2) {
            // v2: download orphan grace period + retry counter.
            await m.addColumn(downloads, downloads.orphanedAtMs);
            await m.addColumn(downloads, downloads.attempts);
          }
          if (from < 3) {
            // v3: catalogue artwork for albums without a server cover.
            await m.createTable(coverFallbacks);
          }
          if (from < 4) {
            // v4: local playlist id -> server id after delivery.
            await m.createTable(playlistAliases);
          }
          if (from < 5) {
            // v5: outbox items remember how often the server itself failed them.
            await m.addColumn(outbox, outbox.serverErrors);
            // v5: which server stamp the stored playlist songs belong to. Rows
            // that already have songs start with the stamp their metadata
            // shows (the best that can be known).
            await m.addColumn(playlists, playlists.entriesStamp);
            // v5: named leases between the app and the background job.
            await m.createTable(leases);
            await customStatement(
              'UPDATE playlists SET entries_stamp = '
              "COALESCE(CAST(changed_at_ms AS TEXT), 'null') || '|' || song_count "
              'WHERE entries_fetched_at_ms IS NOT NULL',
            );
          }
          if (from < 6) {
            // v6: songs as references (docs/18 section 2): the id of a row may be the server's ref id, and a kept file
            // is one more column; an entry knows its own id on the Encore server.
            await m.addColumn(tracks, tracks.isRef);
            await m.addColumn(tracks, tracks.fileId);
            await m.addColumn(tracks, tracks.artistsJson);
            await m.addColumn(tracks, tracks.videoId);
            await m.addColumn(tracks, tracks.coverUrl);
            await m.addColumn(tracks, tracks.explicit);
            await m.addColumn(playlistEntries, playlistEntries.entryId);
            await m.addColumn(playlistEntries, playlistEntries.serverPosition);
          }
          if (from < 7) {
            // v7: a device can hold several people's profiles; the one chosen last is in use.
            await m.addColumn(servers, servers.lastUsedAtMs);
          }
          if (from < 8) {
            // v8: the quality a queued or running refresh of a downloaded copy is asked at (the copy keeps its own `quality` until the new file is
            // in place): Data saver's made-at record and the upgrade on Wi-Fi.
            await m.addColumn(downloads, downloads.refreshQuality);
          }
          if (from < 9) {
            // v9: the person's own Stop of a download (N-39): when it was pressed, or null. Every pin starts as not stopped.
            await m.addColumn(pins, pins.stoppedAtMs);
          }
          if (from < 10) {
            // v10 (N-38): the old-formula key of the file a downloaded copy was made from, next to the key of its audio. Empty for a copy made before.
            await m.addColumn(downloads, downloads.sourceLegacyKey);
          }
          if (from < 11) {
            // v11 (N-45): the name of the download task of each attempt. Null for a row made before: its task, if the downloader still has one, keeps the name it
            // was handed under (`enc:<server>:<track>`), and a word of that name is read as the word of that row's attempt.
            await m.addColumn(downloads, downloads.taskId);
          }
          if (from < 12) {
            // v12 (SRC-06): the search index stores the fold's words for every
            // title, artist and album, and its tokenizer keeps marks inside a
            // word, so the old raw-text index is not valid. It is derived data:
            // dropping it loses nothing. `beforeOpen` recreates it with the new
            // tokenizer and fills it again through the fold (a database killed
            // between the two is repaired at its next open, see
            // `_refreshSearchIndex`).
            //
            // The whole upgrade is one transaction (see `_inOneWriter`), so a
            // drop that stopped half way rolls back with everything else: the
            // stored fold revision never stands over an index that is gone.
            await customStatement('DROP TRIGGER IF EXISTS tracks_fts_ai');
            await customStatement('DROP TRIGGER IF EXISTS tracks_fts_ad');
            await customStatement('DROP TRIGGER IF EXISTS tracks_fts_au');
            await customStatement('DROP TRIGGER IF EXISTS albums_fts_ai');
            await customStatement('DROP TRIGGER IF EXISTS albums_fts_ad');
            await customStatement('DROP TRIGGER IF EXISTS albums_fts_au');
            await customStatement('DROP TRIGGER IF EXISTS artists_fts_ai');
            await customStatement('DROP TRIGGER IF EXISTS artists_fts_ad');
            await customStatement('DROP TRIGGER IF EXISTS artists_fts_au');
            await customStatement('DROP TABLE IF EXISTS track_fts');
            await customStatement('DROP TABLE IF EXISTS album_fts');
            await customStatement('DROP TABLE IF EXISTS artist_fts');
            await customStatement('DROP TABLE IF EXISTS search_meta');
          }
          if (from < 13) {
            // v13: the server's "Reported as AI" mark of a held song, kept so library lists, the queue and a Jam can show it offline.
            // A second opener that still reads an older version must not fail because the first already added the column.
            final tracksCols =
                await customSelect('PRAGMA table_info(tracks)').get();
            if (!tracksCols
                .any((row) => row.read<String>('name') == 'ai_json')) {
              await m.addColumn(tracks, tracks.aiJson);
              // The phone has already read past songs the server labelled: read the server's files once more.
              await customStatement(
                  "DELETE FROM sync_state WHERE key = 'encoreFilesCursor'");
            }
          }
          if (from < 14) {
            // v14 (N-56): a playlist two people add to: this person's part in it, who made it, who can edit it, and who added each song.
            Future<Set<String>> columnsOf(String table) async => {
                  for (final row
                      in await customSelect('PRAGMA table_info($table)').get())
                    row.read<String>('name'),
                };
            final lists = await columnsOf('playlists');
            if (!lists.contains('role')) {
              await m.addColumn(playlists, playlists.role);
              await m.addColumn(playlists, playlists.makerName);
              await m.addColumn(playlists, playlists.peopleJson);
              // An app from before may already hold a playlist this person was let into (on another device), as if it were theirs:
              // read the library's changes once more, which says whose it is.
              await customStatement(
                  "DELETE FROM sync_state WHERE key = 'encoreChangesCursor'");
            }
            if (!(await columnsOf('playlist_entries'))
                .contains('added_by_name')) {
              await m.addColumn(playlistEntries, playlistEntries.addedByName);
            }
          }
          // In the same transaction as the steps: a kill leaves either the
          // old version with nothing changed, or the new schema with the new
          // version, never the steps half done.
          await customStatement('PRAGMA user_version = $to');
        }),
        beforeOpen: (details) async {
          // The wait of an OPEN, not of normal work: the rebuild below can hold
          // the write lock for a long time, and a second opener must wait for
          // it instead of failing (see [openBusyTimeoutMs]).
          await customStatement('PRAGMA busy_timeout = $openBusyTimeoutMs');
          await customStatement('PRAGMA foreign_keys = ON');
          // WAL: readers never block the sync writer (and vice versa).
          // Switching a non-WAL file takes the write lock, and SQLite answers
          // that with SQLITE_BUSY at once when another connection holds it
          // (the busy handler is not consulted; measured 0 ms), so the switch
          // is inside the open's wait too.
          await _waitForOpen(
            () => customStatement('PRAGMA journal_mode = WAL'),
          );
          await customStatement('PRAGMA synchronous = NORMAL');
          await _registerSearchFunction();
          // Idempotent: also repairs a database created before FTS existed.
          await _createSearchIndex();
          await _refreshSearchIndex();
          // Opening is finished: normal work gets the short wait again.
          await customStatement('PRAGMA busy_timeout = $busyTimeoutMs');
        },
      );

  /// Runs a migration under the file's one write lock.
  ///
  /// The app and the background sync job each open their own connection to
  /// the same file (R-07). drift reads `user_version` before it calls the
  /// migration and writes it only after `beforeOpen` (2.35.2,
  /// `src/runtime/executor/helpers/engines.dart` `_runMigrations`), so two
  /// openers that start together both read the old version and both run the
  /// same steps: a column added twice, or the search tables dropped again
  /// under the other opener's feet.
  ///
  /// `transaction()` here sends `BEGIN IMMEDIATE` (drift's SQLite delegate,
  /// `src/sqlite3/database.dart` line 72), which SQLite grants to one writer
  /// at a time:
  /// the second opener waits (the long open wait, [openBusyTimeoutMs]) and
  /// then reads the first one's committed version and schema inside its own
  /// transaction, so it has nothing left to do. A kill mid-way rolls the
  /// whole thing back: the next open starts from the same old version and
  /// does it again, with no data lost and no half-upgraded schema ever seen by
  /// another opener.
  Future<void> _inOneWriter(Future<void> Function() work) async {
    // The wait of an OPEN (see [openBusyTimeoutMs]), set before the lock is
    // asked for: `beforeOpen` sets it too, but that runs only after the
    // upgrade.
    await customStatement('PRAGMA busy_timeout = $openBusyTimeoutMs');
    await _waitForOpen(() => transaction(work));
  }

  /// Runs [open] again while the database is locked by another connection,
  /// for at most [openBusyTimeoutMs].
  ///
  /// SQLite's own wait (the `busy_timeout` above) is the first line, but how
  /// much of it is really spent waiting depends on the running VM: measured
  /// on the test machine with one held write lock and a 5000 ms timeout, the
  /// wait lasted its full 5005-5008 ms in a plain `dart run` and in a
  /// release/AOT executable, but only about 64 ms under `flutter test`, and
  /// about 66-75 ms under `dart run --observe`, where the VM service runs the
  /// sampling profiler (strace during that run recorded thousands of SIGPROF
  /// deliveries; SQLite was 3.53.4 in every one of these runs). The early end
  /// therefore comes with the profiler, not from SQLite's build, and a
  /// release build waits the whole timeout. The deadline is kept here as
  /// well, measured by a clock, and the open is tried again: another writer
  /// holding the file is a reason to wait, up to the deadline. The retry also
  /// covers the statements SQLite does not consult the busy handler for (the
  /// WAL switch of a non-WAL file is one, measured at 0 ms with a held write
  /// lock). [_inOneWriter] and the index rebuild re-read the stored version
  /// inside their transaction, so a retry after a rolled-back attempt does
  /// each step once.
  Future<T> _waitForOpen<T>(Future<T> Function() open) async {
    final watch = Stopwatch()..start();
    while (true) {
      try {
        return await open();
      } on Object catch (error) {
        if (!_isBusyDatabase(error) ||
            watch.elapsedMilliseconds >= openBusyTimeoutMs) {
          rethrow;
        }
        await Future<void>.delayed(const Duration(milliseconds: 20));
      }
    }
  }

  /// Whether [error] means "another connection holds the database's write
  /// lock": SQLite's SQLITE_BUSY, also when drift sends it from the background
  /// isolate SQLite runs on in the app.
  ///
  /// The app opens the database through `driftDatabase` (open_database.dart),
  /// so SQLite is not in this isolate, and drift hands every error of a
  /// statement back as a [DriftRemoteException] carrying the original error as
  /// [DriftRemoteException.remoteCause] (drift 2.35.2,
  /// src/remote/communication.dart lines 92-99). A check of [SqliteException]
  /// alone never matches there.
  bool _isBusyDatabase(Object error) {
    final cause = error is DriftRemoteException ? error.remoteCause : error;
    // resultCode, not extendedResultCode: 5 is SQLITE_BUSY, and the primary
    // code of its "snapshot" variant (SQLITE_BUSY_SNAPSHOT, 517) is 5 too.
    return cause is SqliteException && cause.resultCode == 5;
  }

  /// The version stored in the file, read inside the migration's transaction.
  Future<int> _storedSchemaVersion() async {
    final row = await customSelect('PRAGMA user_version').getSingle();
    return row.read<int>('user_version');
  }

  /// Puts the fold on the SQLite connection as `encore_search(text)`, so the
  /// index triggers can call it. The production connection registers it in its
  /// `setup` ([openAppDatabase]); this also finds the raw database behind a
  /// native executor, which is how tests and the migration tools open one.
  /// A connection that has neither fails HERE, at open, not at the first song.
  Future<void> _registerSearchFunction() async {
    final executor = this.executor;
    if (executor is DelegatedDatabase) {
      final delegate = executor.delegate;
      if (delegate is Sqlite3Delegate) {
        registerSearchFunction(delegate.database);
      }
    }
    try {
      await customSelect(
        'SELECT encore_search(?)',
        variables: [const Variable<String>('probe')],
      ).getSingle();
    } on Object catch (error) {
      throw StateError(
        'The search fold is not registered on this SQLite connection '
        '($error). Open a NativeDatabase with '
        '`setup: registerSearchFunction`, or use openAppDatabase().',
      );
    }
  }

  /// Full-text search tables + triggers (offline, marks kept inside a word,
  /// prefix-capable). External-content FTS5 keeps the index small: it stores
  /// only the inverted index, not a second copy of the text.
  ///
  /// What is indexed is the FOLD's words, not the raw column: the triggers
  /// call `encore_search` on every title, artist and album. A row is written by
  /// many code paths (the two sync writers, merges, repairs, tests); none of
  /// them has to remember the fold, because the trigger is the only writer of
  /// the index.
  Future<void> _createSearchIndex() async {
    // The marks the fold KEEPS (Hindi vowel signs, Thai vowels, the Japanese
    // voiced marks) stay inside their word: `M*` makes a mark a token
    // character, and `remove_diacritics 0` stops the tokenizer from undoing
    // the fold's own decisions. Case folding by the tokenizer is harmless:
    // the text is already folded.
    const tokenizer =
        "tokenize='unicode61 remove_diacritics 0 categories ''L* N* Co M*'''";

    await customStatement('''
CREATE VIRTUAL TABLE IF NOT EXISTS track_fts USING fts5(
  title, artist, album,
  content='tracks', content_rowid='rowid', $tokenizer, prefix='2 3'
)''');
    await customStatement('''
CREATE VIRTUAL TABLE IF NOT EXISTS album_fts USING fts5(
  name, artist,
  content='albums', content_rowid='rowid', $tokenizer, prefix='2 3'
)''');
    await customStatement('''
CREATE VIRTUAL TABLE IF NOT EXISTS artist_fts USING fts5(
  name,
  content='artists', content_rowid='rowid', $tokenizer, prefix='2 3'
)''');

    await customStatement('''
CREATE TABLE IF NOT EXISTS search_meta(
  key TEXT PRIMARY KEY, value TEXT NOT NULL
)''');

    // Keep the indexes in sync. UPDATE triggers only fire when an indexed
    // value really changed, so metadata-neutral upserts stay cheap. The delete
    // rows carry the SAME folded text the insert wrote (the fold is
    // deterministic), which is what FTS5 matches them by.
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS tracks_fts_ai AFTER INSERT ON tracks BEGIN
  INSERT INTO track_fts(rowid, title, artist, album)
  VALUES (new.rowid, encore_search(new.title), encore_search(new.artist), encore_search(new.album));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS tracks_fts_ad AFTER DELETE ON tracks BEGIN
  INSERT INTO track_fts(track_fts, rowid, title, artist, album)
  VALUES ('delete', old.rowid, encore_search(old.title), encore_search(old.artist), encore_search(old.album));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS tracks_fts_au AFTER UPDATE ON tracks
WHEN old.title IS NOT new.title OR old.artist IS NOT new.artist
  OR old.album IS NOT new.album BEGIN
  INSERT INTO track_fts(track_fts, rowid, title, artist, album)
  VALUES ('delete', old.rowid, encore_search(old.title), encore_search(old.artist), encore_search(old.album));
  INSERT INTO track_fts(rowid, title, artist, album)
  VALUES (new.rowid, encore_search(new.title), encore_search(new.artist), encore_search(new.album));
END''');

    await customStatement('''
CREATE TRIGGER IF NOT EXISTS albums_fts_ai AFTER INSERT ON albums BEGIN
  INSERT INTO album_fts(rowid, name, artist)
  VALUES (new.rowid, encore_search(new.name), encore_search(new.artist));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS albums_fts_ad AFTER DELETE ON albums BEGIN
  INSERT INTO album_fts(album_fts, rowid, name, artist)
  VALUES ('delete', old.rowid, encore_search(old.name), encore_search(old.artist));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS albums_fts_au AFTER UPDATE ON albums
WHEN old.name IS NOT new.name OR old.artist IS NOT new.artist BEGIN
  INSERT INTO album_fts(album_fts, rowid, name, artist)
  VALUES ('delete', old.rowid, encore_search(old.name), encore_search(old.artist));
  INSERT INTO album_fts(rowid, name, artist)
  VALUES (new.rowid, encore_search(new.name), encore_search(new.artist));
END''');

    await customStatement('''
CREATE TRIGGER IF NOT EXISTS artists_fts_ai AFTER INSERT ON artists BEGIN
  INSERT INTO artist_fts(rowid, name) VALUES (new.rowid, encore_search(new.name));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS artists_fts_ad AFTER DELETE ON artists BEGIN
  INSERT INTO artist_fts(artist_fts, rowid, name)
  VALUES ('delete', old.rowid, encore_search(old.name));
END''');
    await customStatement('''
CREATE TRIGGER IF NOT EXISTS artists_fts_au AFTER UPDATE ON artists
WHEN old.name IS NOT new.name BEGIN
  INSERT INTO artist_fts(artist_fts, rowid, name)
  VALUES ('delete', old.rowid, encore_search(old.name));
  INSERT INTO artist_fts(rowid, name) VALUES (new.rowid, encore_search(new.name));
END''');
  }

  /// Rebuilds the FTS indexes from the content tables (maintenance / repair).
  ///
  /// The index holds the fold's words, not the raw columns, so this writes them
  /// through `encore_search` instead of FTS5's own `rebuild` command (which
  /// copies the raw text: no folded query could find it afterwards).
  Future<void> rebuildSearchIndex() async {
    await customStatement(
        "INSERT INTO track_fts(track_fts) VALUES('delete-all')");
    await customStatement('INSERT INTO track_fts(rowid, title, artist, album) '
        'SELECT rowid, encore_search(title), encore_search(artist), '
        'encore_search(album) FROM tracks');
    await customStatement(
        "INSERT INTO album_fts(album_fts) VALUES('delete-all')");
    await customStatement('INSERT INTO album_fts(rowid, name, artist) '
        'SELECT rowid, encore_search(name), encore_search(artist) FROM albums');
    await customStatement(
        "INSERT INTO artist_fts(artist_fts) VALUES('delete-all')");
    await customStatement('INSERT INTO artist_fts(rowid, name) '
        'SELECT rowid, encore_search(name) FROM artists');
  }

  /// Rebuilds the index when it was written with another fold than this
  /// build's ([searchFoldRevision]): once per fold change, at open. The work
  /// is [rebuildSearchIndex] in one transaction with the revision it writes,
  /// so a database killed half way keeps the old revision and the next open
  /// does it again; nothing is ever lost (the index is derived from the rows).
  ///
  /// The revision is read again inside the transaction: an opener that waited
  /// for another opener's rebuild (both after the same update, both seeing the
  /// same old revision) finds it current there and does not rebuild a second
  /// time, so the long hold happens once.
  Future<void> _refreshSearchIndex() async {
    if (await _storedFoldRevision() == searchFoldRevision) return;
    await _waitForOpen(() => transaction(() async {
          if (await _storedFoldRevision() == searchFoldRevision) return;
          await rebuildSearchIndex();
          await customStatement(
            "INSERT OR REPLACE INTO search_meta(key, value) VALUES('fold', ?)",
            [searchFoldRevision],
          );
        }));
  }

  Future<String?> _storedFoldRevision() async {
    final row = await customSelect(
      "SELECT value FROM search_meta WHERE key = 'fold'",
    ).getSingleOrNull();
    return row?.read<String>('value');
  }
}
