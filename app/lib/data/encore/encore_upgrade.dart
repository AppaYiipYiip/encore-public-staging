import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:meta/meta.dart';

import '../../core/clock.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../playback/playback_state_store.dart' show DbPlaybackStateStore;
import '../db/app_database.dart';
import '../sync/db_lease.dart';
import '../sync/sync_engine.dart';
import '../sync/sync_state_store.dart';
import 'encore_api.dart';
import 'encore_sync.dart';

/// What an upgrade did, in numbers (shown once, and in the log).
class UpgradeReport {
  const UpgradeReport({
    this.songsMoved = 0,
    this.songsResolved = 0,
    this.songsDropped = 0,
    this.playlistsReplaced = 0,
    this.likesOnServer = 0,
    this.playlistsOnServer = 0,
  });

  /// Songs whose id on the phone became the server's ref id.
  final int songsMoved;

  /// Songs the server did not know by their file, found by name instead.
  final int songsResolved;

  /// Songs nothing of the person's pointed at and the server has no file of, forgotten.
  final int songsDropped;
  final int playlistsReplaced;
  final int likesOnServer;
  final int playlistsOnServer;

  UpgradeReport withReplaced(int playlists) => UpgradeReport(
        songsMoved: songsMoved,
        songsResolved: songsResolved,
        songsDropped: songsDropped,
        playlistsReplaced: playlists,
        likesOnServer: likesOnServer,
        playlistsOnServer: playlistsOnServer,
      );

  @override
  String toString() =>
      'moved $songsMoved songs (+$songsResolved by name, $songsDropped dropped), $playlistsReplaced playlists, server now has $likesOnServer likes and $playlistsOnServer playlists';
}

/// Moves a phone that has been talking to a plain music server onto an Encore server, once (docs/18 section 4), keeping everything: the likes,
/// the playlists, the downloads, the history, the saved queue.
///
/// Before: every song is keyed by the music server's id. After: by the Encore server's **ref** id (same on every device), and the music
/// server's id is only where the file is. The steps are written so that stopping in the middle (the app is killed, the line drops) and
/// running again is safe; the person's own work is never deleted until the new copy of it is in place.
///
/// There is ONE point of no return, the end of step 4 ([move]): the rows become refs and the phone becomes an Encore phone in one
/// transaction. Refs behind a plain session play nothing, and a sync the old way would put the old rows back and retire every ref (B-140).
/// Before that point nothing on the phone has changed; step 5 is the Encore way of syncing, retried by it until done.
///
/// 1. nothing may be waiting to be sent the old way (it would name ids that are about to change);
/// 2. the Encore server reads the person's stars and playlists from the music server as them and keeps them (`POST /migrate/navidrome`);
/// 3. the server's list of files says which ref each music-server id became;
/// 4. every row of the phone that names a song is moved to that ref id: the songs, playlist entries, downloads, history, lyrics, single-song
///    pins and the saved queue; a song the server did not know by its file is found by what it is called;
/// 5. the person's library is pulled; the old playlists are replaced by the server's, the pins on them move too ([EncoreSync.finishMove]).
class EncoreUpgrade {
  EncoreUpgrade({
    required AppDatabase db,
    required EncoreApi api,
    required this.serverId,
    required String ownerName,
    required this.pendingEdits,
    this.waitForSync = const Duration(minutes: 2),
    Clock clock = const SystemClock(),
  })  : _clock = clock,
        _db = db,
        _api = api,
        _sync = EncoreSync(
            db: db, api: api, serverId: serverId, ownerName: ownerName),
        _state = SyncStateStore(db, serverId);

  final Clock _clock;
  final AppDatabase _db;
  final EncoreApi _api;
  final EncoreSync _sync;
  final SyncStateStore _state;
  final int serverId;

  /// How many edits still wait to be sent the old way (after one more try to send them).
  final Future<int> Function() pendingEdits;

  /// How long the point of no return waits for a sync that is running (here or in the background job) before it gives up for now.
  final Duration waitForSync;

  static const doneKey = EncoreSync.doneKey;

  Future<bool> isDone() async => (await _state.get(doneKey)) == '1';

  /// Steps 1 to 4. [becomeEncore] writes what makes this profile an Encore one, in the SAME transaction as the move of the rows: both happen
  /// or neither does. What is left (step 5) is the first work of the Encore way of syncing.
  Future<Result<UpgradeReport>> move(
          {required Future<void> Function() becomeEncore,
          void Function(String step)? onStep}) =>
      guard(() async {
        onStep?.call('Checking that nothing is waiting to be sent');
        if (await pendingEdits() > 0) throw const NetworkFailure(_unsent);

        onStep?.call('Bringing your likes and playlists over');
        final migrated = (await _api.migrateFromNavidrome()).getOrThrow();

        onStep?.call('Matching your songs');
        final map = await _fileMap();
        final fileIds = map.keys
            .toSet(); // these ids are the music server's own: they stay as the file of the song
        final resolved = await _resolveUnmapped(map);

        onStep?.call('Updating this phone');
        var moved = 0;
        var dropped = 0;
        await _whileNothingSyncs(() => _db.transaction(() async {
              // Asked again here, where nothing can be queued any more: an edit made while the songs were being matched names ids that are
              // about to change, and would be lost. Nothing is moved; the next try sends it first.
              if (await _waiting() > 0) throw const NetworkFailure(_unsent);
              moved = await _rekey(map, fileIds);
              dropped = await _dropUnused();
              await _sync.reset();
              await _state.set(EncoreSync.movedKey, '1');
              await becomeEncore();
            }));
        final report = UpgradeReport(
          songsMoved: moved,
          songsResolved: resolved,
          songsDropped: dropped,
          likesOnServer: migrated.likes,
          playlistsOnServer: migrated.playlists,
        );
        Log.info('encore-upgrade', '$report');
        return report;
      });

  static const _unsent =
      'Some of your changes have not reached the server yet. Connect and try again.';

  /// Edits of this server that still wait to be sent, without trying to send them.
  Future<int> _waiting() async {
    final count = _db.outbox.id.count();
    final query = _db.selectOnly(_db.outbox)
      ..addColumns([count])
      ..where(_db.outbox.serverId.equals(serverId) &
          _db.outbox.status.equals('pending'));
    return (await query.getSingle()).read(count) ?? 0;
  }

  /// The whole move at once, step 5 included, as the app does it across the two sessions.
  @visibleForTesting
  Future<Result<UpgradeReport>> run({void Function(String step)? onStep}) =>
      guard(() async {
        final report = (await move(becomeEncore: () async {}, onStep: onStep))
            .getOrThrow();
        (await _sync.pull()).getOrThrow();
        return report.withReplaced(await _sync.finishMove());
      });

  /// A sync the old way that is running would write old rows into what is being moved: its lease is waited for and held meanwhile.
  Future<void> _whileNothingSyncs(Future<void> Function() body) async {
    final lease = DbLease(_db, clock: _clock);
    final name = SyncEngine.leaseName(serverId);
    const pause = Duration(milliseconds: 200);
    var waited = Duration.zero;
    while (!await lease.tryAcquire(name, ttl: SyncEngine.leaseTtl)) {
      if (waited >= waitForSync) {
        throw const NetworkFailure(
            'Your library is still being checked. This is tried again shortly.');
      }
      await Future<void>.delayed(pause);
      waited += pause;
    }
    try {
      await body();
    } finally {
      await lease.release(name);
    }
  }

  // ------------------------------------------------------------------ 3: which ref each music-server id became

  /// The music server's song id -> the ref that file is attached to, from the server's whole list of files.
  Future<Map<String, String>> _fileMap() async {
    final map = <String, String>{};
    var cursor = '0';
    while (true) {
      final page = (await _api.files(since: cursor, limit: 500)).getOrThrow();
      for (final ref in page.refs) {
        final id = ref.file?.navidromeSongId;
        if (id != null) map[id] = ref.id;
      }
      final moved = page.cursor != cursor;
      cursor = page.cursor;
      if (!page.more || !moved) break;
    }
    return map;
  }

  // ------------------------------------------------------------------ the songs the server did not know by their file

  /// Songs of the phone that the person uses (a like, a playlist, a download, a listening) and the server has no file for: found by name.
  /// The saved queue, a pin and a waiting edit are reasons too: a queued song or a kept pin is the person's, even when nothing else names it.
  Future<int> _resolveUnmapped(Map<String, String> map) async {
    final rows = await _db.customSelect(
      'SELECT t.id AS id, t.title AS title, t.artist AS artist, t.album AS album, t.duration_sec AS duration, t.isrc AS isrc, '
      't.music_brainz_id AS mbid, t.track_no AS track_no, t.year AS year FROM tracks t WHERE t.server_id = ?1 AND t.is_ref = 0 '
      'AND t.deleted_at_ms IS NULL AND (t.starred_at_ms IS NOT NULL '
      'OR EXISTS (SELECT 1 FROM playlist_entries e WHERE e.server_id = t.server_id AND e.track_id = t.id) '
      'OR EXISTS (SELECT 1 FROM downloads d WHERE d.server_id = t.server_id AND d.track_id = t.id) '
      'OR EXISTS (SELECT 1 FROM play_history h WHERE h.server_id = t.server_id AND h.track_id = t.id))',
      variables: [Variable<int>(serverId)],
      readsFrom: {
        _db.tracks,
        _db.playlistEntries,
        _db.downloads,
        _db.playHistory
      },
    ).get();
    final loose = [
      for (final r in rows)
        if (!map.containsKey(r.read<String>('id'))) r
    ];
    // What only the queue, a pin or a waiting edit names: asked about too, so it gets a ref instead of being deleted below. A song the server
    // cannot name stays with its old id (nothing a person had is deleted), and the pointers that name it keep working as far as they can.
    final known = {for (final r in loose) r.read<String>('id')};
    final named = [
      for (final id in await _namedSongIds())
        if (!known.contains(id) && !map.containsKey(id)) id
    ];
    for (var i = 0; i < named.length; i += 400) {
      final chunk =
          named.sublist(i, i + 400 > named.length ? named.length : i + 400);
      final marks = List.filled(chunk.length, '?').join(',');
      loose.addAll(await _db.customSelect(
        'SELECT t.id AS id, t.title AS title, t.artist AS artist, t.album AS album, t.duration_sec AS duration, t.isrc AS isrc, '
        't.music_brainz_id AS mbid, t.track_no AS track_no, t.year AS year FROM tracks t '
        'WHERE t.server_id = ?1 AND t.is_ref = 0 AND t.id IN ($marks)',
        variables: [
          Variable<int>(serverId),
          ...chunk.map(Variable<String>.new)
        ],
        readsFrom: {_db.tracks},
      ).get());
    }
    var found = 0;
    for (var i = 0; i < loose.length; i += 400) {
      final chunk =
          loose.sublist(i, i + 400 > loose.length ? loose.length : i + 400);
      // The server refuses the WHOLE request for one song it cannot describe (no title, no artist: `parse_item` raises
      // `validation`): such a row is left out and stays as it is, kept for the person (it is one of the named ones above).
      final send = <({String id, Map<String, Object?> what})>[];
      for (final r in chunk) {
        final title = r.read<String>('title');
        final artist = r.readNullable<String>('artist') ?? '';
        if (title.trim().isEmpty || artist.trim().isEmpty) continue;
        send.add((
          id: r.read<String>('id'),
          what: {
            'title': title,
            'artists': [artist],
            'album': r.readNullable<String>('album'),
            if (r.readNullable<int>('duration') != null)
              'durationMs': r.read<int>('duration') * 1000,
            'isrc': r.readNullable<String>('isrc'),
            'mbid': r.readNullable<String>('mbid'),
            'trackNo': r.readNullable<int>('track_no'),
            'year': r.readNullable<int>('year'),
          },
        ));
      }
      if (send.isEmpty) continue;
      final answered = (await _api.resolve([
        for (final s in send) s.what,
      ]))
          .getOrThrow();
      for (var k = 0; k < send.length && k < answered.length; k++) {
        if (answered[k].id.isEmpty) continue;
        map[send[k].id] = answered[k].id;
        found++;
      }
    }
    return found;
  }

  /// Every song of this server's old kind that something of the person's still names: a row of a table that points at a song (a playlist
  /// entry, a download, a listen, lyrics, a pin), or an id inside a saved snapshot (the queue, the place in it) or a waiting edit. Read from
  /// where it is written, so a new place that names songs is added here once.
  Future<Set<String>> _namedSongIds() async {
    final old = await _db.customSelect(
      'SELECT id FROM tracks WHERE server_id = ?1 AND is_ref = 0',
      variables: [Variable<int>(serverId)],
      readsFrom: {_db.tracks},
    ).get();
    final remaining = {for (final r in old) r.read<String>('id')};
    if (remaining.isEmpty) return remaining;
    final named = <String>{};
    void walk(Object? node) {
      if (node is String) {
        if (remaining.contains(node)) named.add(node);
      } else if (node is List) {
        for (final v in node) {
          walk(v);
        }
      } else if (node is Map) {
        for (final e in node.entries) {
          walk(e.key);
          walk(e.value);
        }
      }
    }

    for (final key in const ['playback.state', 'playback.progress']) {
      final raw = await _state.get(key);
      if (raw == null) continue;
      try {
        walk(jsonDecode(raw));
      } on FormatException {
        // A damaged snapshot is ignored by the player too.
      }
    }
    final outbox = await (_db.select(_db.outbox)
          ..where((o) => o.serverId.equals(serverId)))
        .get();
    for (final row in outbox) {
      try {
        walk(jsonDecode(row.payloadJson));
      } on FormatException {
        // A damaged payload names nothing.
      }
    }
    final pointing = await _db.customSelect(
      'SELECT track_id AS id FROM playlist_entries WHERE server_id = ?1 '
      'UNION SELECT track_id FROM downloads WHERE server_id = ?1 '
      'UNION SELECT track_id FROM play_history WHERE server_id = ?1 '
      'UNION SELECT track_id FROM lyrics WHERE server_id = ?1 '
      "UNION SELECT target_id FROM pins WHERE server_id = ?1 AND target_type = 'track' "
      // The person's own marks on the song itself: a like, a rating. A row the server cannot name is still theirs.
      'UNION SELECT id FROM tracks WHERE server_id = ?1 AND (starred_at_ms IS NOT NULL OR user_rating IS NOT NULL)',
      variables: [Variable<int>(serverId)],
    ).get();
    for (final r in pointing) {
      final id = r.read<String>('id');
      if (remaining.contains(id)) named.add(id);
    }
    return named;
  }

  // ------------------------------------------------------------------ 4: moving every row to the ref id

  Future<int> _rekey(Map<String, String> map, Set<String> fileIds) async {
    if (map.isEmpty) return 0;
    var moved = 0;
    await _db.transaction(() async {
      await _db.customStatement(
          'CREATE TEMP TABLE IF NOT EXISTS encore_idmap (old TEXT PRIMARY KEY, new TEXT NOT NULL, keep INTEGER NOT NULL DEFAULT 1, file INTEGER NOT NULL DEFAULT 1)');
      await _db.customStatement('DELETE FROM encore_idmap');
      await _db.batch((b) {
        for (final e in map.entries) {
          b.customStatement(
              'INSERT OR REPLACE INTO encore_idmap (old, new, file) VALUES (?, ?, ?)',
              [e.key, e.value, fileIds.contains(e.key) ? 1 : 0]);
        }
      });
      // Only songs the phone has: the rest of the map is for the server's own pull.
      await _db.customStatement(
          'DELETE FROM encore_idmap WHERE old NOT IN (SELECT id FROM tracks WHERE server_id = $serverId AND is_ref = 0)');
      // Two music-server songs that are one recording share a ref: one of them leads (the one with a download, a like or the smallest id).
      await _db.customStatement('''
UPDATE encore_idmap SET keep = 0 WHERE old != (
  SELECT m2.old FROM encore_idmap m2 JOIN tracks t ON t.server_id = $serverId AND t.id = m2.old
  WHERE m2.new = encore_idmap.new
  ORDER BY (EXISTS (SELECT 1 FROM downloads d WHERE d.server_id = $serverId AND d.track_id = m2.old AND d.state = 2)) DESC,
           (t.starred_at_ms IS NOT NULL) DESC, m2.old LIMIT 1)''');
      final count = await _db
          .customSelect('SELECT COUNT(*) AS n FROM encore_idmap')
          .getSingle();
      moved = count.read<int>('n');

      Future<void> pointAt(String table, String column, {String extra = ''}) =>
          _db.customStatement(
            'UPDATE OR IGNORE $table SET $column = (SELECT new FROM encore_idmap WHERE old = $table.$column) '
            'WHERE server_id = $serverId AND $column IN (SELECT old FROM encore_idmap) $extra',
          );
      // Everything that names a song, to the ref (rows that would collide with the leading song's own are left, and removed below).
      await pointAt('playlist_entries', 'track_id');
      await pointAt('downloads', 'track_id');
      await pointAt('play_history', 'track_id');
      await pointAt('lyrics', 'track_id');
      await pointAt('pins', 'target_id', extra: "AND target_type = 'track'");
      for (final table in const ['downloads', 'lyrics']) {
        await _db.customStatement(
            'DELETE FROM $table WHERE server_id = $serverId AND track_id IN (SELECT old FROM encore_idmap)');
      }
      await _db.customStatement(
          "DELETE FROM pins WHERE server_id = $serverId AND target_type = 'track' AND target_id IN (SELECT old FROM encore_idmap)");
      // The songs themselves: the leading row of each ref takes the ref's id and remembers the music server's id as its file.
      await _db.customStatement(
        'UPDATE OR IGNORE tracks SET id = (SELECT new FROM encore_idmap WHERE old = tracks.id), is_ref = 1, file_id = CASE WHEN (SELECT file FROM encore_idmap WHERE old = tracks.id) = 1 THEN tracks.id END '
        'WHERE server_id = $serverId AND id IN (SELECT old FROM encore_idmap WHERE keep = 1)',
      );
      await _db.customStatement(
          'DELETE FROM tracks WHERE server_id = $serverId AND is_ref = 0 AND id IN (SELECT old FROM encore_idmap)');
      await _rekeyQueue(map);
      await _rekeyOutbox(map);
      await _db.customStatement('DROP TABLE IF EXISTS encore_idmap');
    });
    return moved;
  }

  /// The saved queue names songs too, and so does the saved place in the current one: they are moved to their refs, so what was playing is
  /// still there after the upgrade. What was renamed is also recorded, because the running player holds the queue under the old ids and
  /// saves it again after this: [DbPlaybackStateStore.renamesKey] is how it learns the new ones.
  Future<void> _rekeyQueue(Map<String, String> map) async {
    final renamed = <String, String>{};
    for (final key in const ['playback.state', 'playback.progress']) {
      final raw = await _state.get(key);
      if (raw != null) {
        try {
          _eachString(jsonDecode(raw), (id) {
            final to = map[id];
            if (to != null) renamed[id] = to;
          });
        } on FormatException {
          // A damaged snapshot is dropped by _rekeySaved below.
        }
      }
      await _rekeySaved(key, map);
    }
    if (renamed.isEmpty) return;
    final existing = <String, String>{};
    final raw = await _state.get(DbPlaybackStateStore.renamesKey);
    if (raw != null) {
      try {
        for (final e in (jsonDecode(raw) as Map).entries) {
          existing['${e.key}'] = '${e.value}';
        }
      } on FormatException {
        // A damaged record is replaced.
      }
    }
    await _state.set(
        DbPlaybackStateStore.renamesKey, jsonEncode({...existing, ...renamed}));
  }

  /// Calls [onString] for every string of [node], keys included, the whole way down.
  static void _eachString(Object? node, void Function(String) onString) {
    if (node is String) {
      onString(node);
    } else if (node is List) {
      for (final v in node) {
        _eachString(v, onString);
      }
    } else if (node is Map) {
      for (final e in node.entries) {
        _eachString(e.key, onString);
        _eachString(e.value, onString);
      }
    }
  }

  Future<void> _rekeySaved(String key, Map<String, String> map) async {
    final raw = await _state.get(key);
    if (raw == null) return;
    try {
      final (walked, changed) = _walkIds(jsonDecode(raw), map);
      if (changed) await _state.set(key, jsonEncode(walked));
    } on FormatException {
      await _state.set(key, null); // a damaged snapshot is not worth keeping
    }
  }

  /// A waiting edit names songs too (a like, a play, a song added to a playlist): its ids move with everything else, so a retry after the
  /// move names what the phone has. An edit whose song could not be named is left as it is.
  Future<void> _rekeyOutbox(Map<String, String> map) async {
    if (map.isEmpty) return;
    final rows = await (_db.select(_db.outbox)
          ..where((o) => o.serverId.equals(serverId)))
        .get();
    for (final row in rows) {
      try {
        final (walked, changed) = _walkIds(jsonDecode(row.payloadJson), map);
        if (!changed) continue;
        await (_db.update(_db.outbox)..where((o) => o.id.equals(row.id)))
            .write(OutboxCompanion(payloadJson: Value(jsonEncode(walked))));
      } on FormatException {
        // A damaged payload is not repaired here.
      }
    }
  }

  /// [node] with every string that is a key of [map] replaced, and whether anything changed.
  static (Object?, bool) _walkIds(Object? node, Map<String, String> map) {
    if (node is String) {
      final to = map[node];
      return (to ?? node, to != null);
    }
    if (node is List) {
      var changed = false;
      final out = <Object?>[];
      for (final v in node) {
        final (walked, one) = _walkIds(v, map);
        out.add(walked);
        changed = changed || one;
      }
      return (out, changed);
    }
    if (node is Map) {
      var changed = false;
      final out = <Object?, Object?>{};
      for (final e in node.entries) {
        final (value, one) = _walkIds(e.value, map);
        out[e.key] = value;
        changed = changed || one;
      }
      return (out, changed);
    }
    return (node, false);
  }

  /// Rows of the music server's old kind that nothing of the person's points at: the server's own pull brings back what exists. A song that
  /// was named is never deleted, even when the server could not name it: it stays with its words, plays from a download if it has one, and
  /// cannot stream until the server knows it (a download of it ends with words, not with a wait that never ends).
  Future<int> _dropUnused() async {
    final rows = await _db.customSelect(
      'SELECT id FROM tracks WHERE server_id = ?1 AND is_ref = 0',
      variables: [Variable<int>(serverId)],
      readsFrom: {_db.tracks},
    ).get();
    final named = await _namedSongIds();
    final doomed = [
      for (final r in rows)
        if (!named.contains(r.read<String>('id'))) r.read<String>('id')
    ];
    for (var i = 0; i < doomed.length; i += 400) {
      final chunk =
          doomed.sublist(i, i + 400 > doomed.length ? doomed.length : i + 400);
      final marks = List.filled(chunk.length, '?').join(',');
      await _db.customStatement(
        'DELETE FROM tracks WHERE server_id = $serverId AND is_ref = 0 AND id IN ($marks)',
        chunk,
      );
    }
    return doomed.length;
  }
}
