import 'dart:convert';

import 'package:drift/drift.dart';

import '../../core/clock.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../domain/lyrics.dart';
import '../api/opensubsonic/opensubsonic_client.dart';
import '../db/app_database.dart';
import 'web_lyrics.dart';

/// Lyrics lookup: local cache -> the song's own file (through the music server) -> the web, caching every hit so
/// lyrics work offline afterwards (and for downloaded tracks).
///
/// The web is one of two paths, never both ([WebLyrics]): an Encore server's own lyrics route (it asks the
/// outside service once for everybody), or - on a plain music server only - the phone's own LRCLIB client.
class LyricsRepository {
  LyricsRepository({
    required AppDatabase db,
    required int serverId,
    OpenSubsonicClient? server,
    WebLyrics? web,
    Clock clock = const SystemClock(),
  })  : _db = db,
        _serverId = serverId,
        _server = server,
        _web = web,
        _clock = clock;

  final AppDatabase _db;
  final int _serverId;
  final OpenSubsonicClient? _server;
  final WebLyrics? _web;
  final Clock _clock;

  /// What the web asked the caller to wait before trying again, from the last [load]
  /// (a `429`, or a server that is busy); 0 when it did not.
  int get retryAfterMs => _retryAfterMs;
  int _retryAfterMs = 0;

  /// The last [load] asked the web and the lyrics service gave no answer (down, or resting).
  bool get serviceDown => _serviceDown;
  bool _serviceDown = false;

  /// The last [load] asked the web and got an answer.
  bool get answered => _answered;
  bool _answered = false;

  void _heard(Result<TrackLyrics?> result) {
    switch (result) {
      case Ok():
        _answered = true;
      case Err(:final failure):
        if (failure is ServerFailure) {
          _retryAfterMs = failure.retryAfterMs ?? 0;
          _serviceDown = failure.code == 'source_unreachable' ||
              failure.code == 'source_busy';
        }
    }
  }

  /// Negative results are remembered for a day so a track without lyrics does
  /// not hit the network on every play.
  static const Duration _negativeTtl = Duration(days: 1);

  /// Plain lyrics that are kept are looked at again for a time-synced copy after this long (the owner, 7 Nov 2026: Opeth "Benighted" stayed plain on his
  /// phone for ever, because the plain record found first was cached and never asked about again). LRCLIB also gains synced records over time. A look
  /// that finds nothing is remembered, so a plain song costs one extra request an hour, not one a play.
  static const Duration plainRecheck = Duration(hours: 1);

  /// How long the look for a synced copy may keep the cached plain text waiting: after this the plain text is shown and the look goes on unheard.
  static const Duration _recheckWait = Duration(seconds: 3);

  Future<TrackLyrics?> cached(String trackId) async {
    final row = await (_db.select(_db.lyrics)
          ..where(
              (l) => l.serverId.equals(_serverId) & l.trackId.equals(trackId)))
        .getSingleOrNull();
    if (row == null) return null;
    if (row.kind == 'none') return null;
    return _decode(row);
  }

  /// Per-track timing nudge (ms) chosen by the user.
  Future<int> offsetFor(String trackId) async {
    final row = await (_db.select(_db.lyrics)
          ..where(
              (l) => l.serverId.equals(_serverId) & l.trackId.equals(trackId)))
        .getSingleOrNull();
    return row?.offsetMs ?? 0;
  }

  Future<void> setOffset(String trackId, int offsetMs) async {
    await (_db.update(_db.lyrics)
          ..where(
              (l) => l.serverId.equals(_serverId) & l.trackId.equals(trackId)))
        .write(LyricsCompanion(offsetMs: Value(offsetMs)));
  }

  /// Best available lyrics for [track]; `null` when none exist anywhere.
  Future<TrackLyrics?> load({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
    bool allowNetwork = true,
  }) async {
    _retryAfterMs = 0;
    _serviceDown = false;
    _answered = false;
    final row = await (_db.select(_db.lyrics)
          ..where(
              (l) => l.serverId.equals(_serverId) & l.trackId.equals(trackId)))
        .getSingleOrNull();
    final nowMs = _clock.now().millisecondsSinceEpoch;

    if (row != null && row.kind != 'none') {
      final cached = _decode(row);
      final stale = nowMs - row.fetchedAtMs >= plainRecheck.inMilliseconds;
      if (cached.synced || !allowNetwork || !stale) return cached;
      return await _recheckPlain(
            trackId: trackId,
            cached: cached,
            title: title,
            artist: artist,
            album: album,
            durationSec: durationSec,
          ) ??
          cached;
    }
    if (row != null &&
        row.kind == 'none' &&
        nowMs - row.fetchedAtMs < _negativeTtl.inMilliseconds) {
      return null;
    }
    if (!allowNetwork) return null;

    // 1. The user's own server (embedded/sidecar lyrics - best quality).
    // The music server knows a song by its own id, never by an Encore ref id
    // (F-B03); the ref id stays the key of everything kept here.
    final server = _server;
    final musicServerId = server == null ? null : await _musicServerId(trackId);
    if (server != null && musicServerId != null) {
      final result = await server.getLyricsBySongId(musicServerId);
      if (result case Ok(:final value) when value != null) {
        final lyrics = TrackLyrics(
          lines: [
            for (final l in value.lines)
              LyricLine(
                startMs: value.synced ? l.startMs : null,
                text: repairMojibake(l.text),
              ),
          ],
          synced: value.synced,
          source: 'server',
        );
        if (!lyrics.isEmpty) {
          // Plain text on the server is not the last word: the web source may
          // have the synced version, which a person can follow and tap (a
          // friend could not tap a line of "Burden": the file's plain text had
          // won).
          if (!lyrics.synced) {
            final upgraded = await _syncedUpgrade(
                trackId: trackId,
                title: title,
                artist: artist,
                album: album,
                durationSec: durationSec);
            if (upgraded != null) {
              await _store(trackId, upgraded);
              return upgraded;
            }
          }
          await _store(trackId, lyrics);
          return lyrics;
        }
      }
    }

    // 2. The web, by the kind of server this is (two separate paths, never both):
    //    an Encore server is asked through its own API and asks the outside service
    //    for everybody; a plain music server has no Encore server to ask, so only
    //    there the phone asks LRCLIB itself, exactly as it always did (ADR-R38).
    final web = _web;
    if (web != null) {
      final result = await web.find(
        trackId: trackId,
        title: title,
        artist: artist,
        album: album,
        durationSec: durationSec,
      );
      _heard(result);
      switch (result) {
        case Ok(:final value):
          if (value != null && !value.isEmpty) {
            await _store(trackId, value);
            return value;
          }
          // Remembered only when the question was really asked, and never for an
          // Encore server: it keeps the miss itself, and a day on the phone
          // would hide the server's own re-look (an hour first, AUDIT F22).
          if (web.answerIsFinal && web.rememberMiss) await _storeNone(trackId);
        case Err(:final failure):
          // Network trouble: do not poison the cache with a "none".
          Log.debug('lyrics', 'web lyrics failed: ${failure.message}');
      }
    }
    return null;
  }

  /// The id the music server knows [trackId] by. A plain music server row is
  /// its own id; a song of an Encore server is a reference whose kept file has
  /// the music server's id in `file_id` (docs/18). `null` when an Encore song
  /// has no file there: the music server has nothing to answer about it.
  Future<String?> _musicServerId(String trackId) async {
    final row = await (_db.select(_db.tracks)
          ..where((t) => t.serverId.equals(_serverId) & t.id.equals(trackId)))
        .getSingleOrNull();
    if (row == null) return trackId;
    if (!row.isRef) return row.id;
    return row.fileId;
  }

  /// Cached plain lyrics: a synced copy if the web has one now (it is stored and returned), else `null` and the time of this look is remembered so the
  /// next play does not ask again for [plainRecheck]. A slow service never keeps the plain text waiting longer than [_recheckWait].
  Future<TrackLyrics?> _recheckPlain({
    required String trackId,
    required TrackLyrics cached,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    try {
      final upgraded = await _syncedUpgrade(
              trackId: trackId,
              title: title,
              artist: artist,
              album: album,
              durationSec: durationSec)
          .timeout(_recheckWait);
      if (upgraded != null) {
        await _store(trackId, upgraded);
        return upgraded;
      }
    } on Object catch (error) {
      Log.debug('lyrics', 'no synced copy for $trackId yet: $error');
    }
    await _store(trackId, cached);
    return null;
  }

  /// The synced lyrics of the same song from the web source, or `null` (none,
  /// it cannot look for one, or the service cannot be reached: the plain text
  /// is still there).
  Future<TrackLyrics?> _syncedUpgrade({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    final web = _web;
    if (web == null) return null;
    final result = await web.syncedUpgrade(
      trackId: trackId,
      title: title,
      artist: artist,
      album: album,
      durationSec: durationSec,
    );
    _heard(result);
    return result.valueOrNull;
  }

  TrackLyrics _decode(LyricsRow row) {
    if (row.kind == 'synced') {
      final lines = <LyricLine>[];
      final decoded = jsonDecode(row.body) as List;
      for (final item in decoded) {
        final m = (item as Map).cast<String, dynamic>();
        lines.add(LyricLine(
          startMs: m['t'] as int?,
          text: repairMojibake((m['x'] as String?) ?? ''),
        ));
      }
      return TrackLyrics(lines: lines, synced: true, source: row.source);
    }
    return TrackLyrics(
      lines: [
        for (final t in row.body.split('\n'))
          LyricLine(startMs: null, text: repairMojibake(t)),
      ],
      synced: false,
      source: row.source,
    );
  }

  Future<void> _store(String trackId, TrackLyrics lyrics) async {
    final body = lyrics.synced
        ? jsonEncode([
            for (final l in lyrics.lines) {'t': l.startMs, 'x': l.text},
          ])
        : lyrics.lines.map((l) => l.text).join('\n');
    await _db.into(_db.lyrics).insertOnConflictUpdate(LyricsCompanion.insert(
          serverId: _serverId,
          trackId: trackId,
          kind: lyrics.synced ? 'synced' : 'plain',
          body: body,
          source: Value(lyrics.source),
          fetchedAtMs: _clock.now().millisecondsSinceEpoch,
        ));
  }

  Future<void> _storeNone(String trackId) async {
    await _db.into(_db.lyrics).insertOnConflictUpdate(LyricsCompanion.insert(
          serverId: _serverId,
          trackId: trackId,
          kind: 'none',
          body: '',
          fetchedAtMs: _clock.now().millisecondsSinceEpoch,
        ));
  }
}
