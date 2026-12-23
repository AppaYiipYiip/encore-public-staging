import 'dart:async';

import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart';

import '../../core/clock.dart';
import '../../core/logger.dart';
import '../../core/result.dart' show ServerFailure;
import '../../domain/audio_quality.dart';
import '../../domain/download_line.dart'
    show kDownloadCutReason, kDownloadStoppedReason;
import '../../domain/storage_guard.dart';
import '../db/app_database.dart';
import '../repos/downloads_repository.dart';
import '../sync/fingerprint.dart' show legacyAudioKey;
import 'disk_space.dart';
import 'download_planner.dart';
import 'download_transport.dart';
import 'download_verify.dart';

export '../../domain/download_line.dart' show kDownloadStoppedReason;

/// Builds the URL for a track at a quality (original -> `download`).
typedef DownloadUrlBuilder = Future<Uri> Function(
  String trackId, {
  AudioQuality quality,
  String? sourceSuffix,
  int? sourceBitRate,
});

/// Thrown by a [DownloadUrlBuilder] for a song the server does not keep yet (D-21: a release was saved and the server is still getting
/// its songs). The song WAITS: it is not failed, it does not use up a slot, and it starts by itself once the server has it.
class SongNotKeptYet implements Exception {
  const SongNotKeptYet();

  @override
  String toString() => 'The server does not keep this song yet';
}

/// Policy the manager reads each time it schedules work.
@immutable
class DownloadPolicy {
  const DownloadPolicy({
    this.wifiOnly = true,
    this.onWifi = true,
    // Each transfer is a server-side transcode: stay gentle on a home server.
    this.maxInFlight = 4,
    this.orphanGrace = const Duration(hours: 24),
    this.limitBytes,
    this.minFreeBytes = StorageGuard.defaultMinFreeBytes,
    this.dataSaver = false,
  });

  final bool wifiOnly;

  /// Data saver is in force (P4-24): the person's switch is on and the phone is on mobile data. A transfer started now is made at the quality
  /// the cap leaves of the wanted one ([qualityFor]); nothing else about downloading changes, and nothing at all while this is false.
  final bool dataSaver;

  /// The quality a transfer is made at: [wanted], held to Data saver quality while [dataSaver] is in force. The pin keeps the person's own
  /// choice; only the copy is lower.
  AudioQuality qualityFor(AudioQuality wanted) =>
      dataSaver ? wanted.cappedForDataSaver() : wanted;

  /// The user's cap for offline music (`null` = none).
  final int? limitBytes;

  /// Free space on the phone that downloads never go below.
  final int minFreeBytes;

  /// The phone is on Wi-Fi/Ethernet right now.
  final bool onWifi;
  final int maxInFlight;
  final Duration orphanGrace;

  bool get mayTransfer => !wifiOnly || onWifi;
}

/// Makes the files on this phone match what the user pinned (ADR-038):
/// reconcile (pure planner) -> apply -> hand work to the transport -> record
/// results. Everything observable goes through the database, so the UI is
/// just streams over `downloads`.
class DownloadManager {
  DownloadManager({
    required AppDatabase db,
    required this.serverId,
    required DownloadsRepository repository,
    required DownloadTransport transport,
    required DownloadUrlBuilder urlBuilder,
    required DownloadPolicy Function() policy,
    DiskSpace? diskSpace,
    Clock clock = const SystemClock(),
  })  : _db = db,
        _repo = repository,
        _transport = transport,
        _urlBuilder = urlBuilder,
        _policy = policy,
        _disk = diskSpace,
        _clock = clock;

  final AppDatabase _db;
  final int serverId;
  final DownloadsRepository _repo;
  final DownloadTransport _transport;
  final DownloadUrlBuilder _urlBuilder;
  final DownloadPolicy Function() _policy;
  final DiskSpace? _disk;
  final Clock _clock;

  final Set<String> _inFlight = <String>{};

  /// Estimated size of each running transfer, for the storage guard.
  final Map<String, int> _estimates = {};

  /// The last bytes of a converted copy hold its last Ogg page (a page is at most 65,307 bytes): enough to see whether the
  /// stream ends or was cut.
  static const int _tailBytes = 64 * 1024;

  /// This many converted MP3s of the SAME size in a row are kept: the duration in their tags may be wrong, and a length
  /// floor would otherwise download them for ever. One line in the log says so.
  static const int kEqualShortTries = 3;

  /// For each converted copy refused for being cut, the answer it gave, and how many times in a row it gave it
  /// ([kEqualShortTries] changes what happens). An MP3's answer is its size and the least whole size it was judged
  /// against; an Ogg's is its size and the serial/sequence of its last page ([oggLastPageId]), so a different cut is a
  /// different answer and starts again. In memory: a restart starts the count again, which delays a song whose tags
  /// are wrong by a few attempts. After [kEqualShortTries] equal MP3 answers a stable cut is accepted too (the count
  /// cannot tell it from tags that lie); an Ogg is never accepted: it is asked again at the server's own file.
  final Map<String, ({int size, int times, int least, String mark})>
      _shortTries = {};
  StorageVerdict _verdict = StorageVerdict.ok;
  final StreamController<StorageVerdict> _verdicts =
      StreamController<StorageVerdict>.broadcast();

  /// Fallback only: the transport reports where each task wrote (B21), which
  /// survives a process restart; this map does not.
  final Map<String, String> _plannedPath = {};

  StreamSubscription<TransferUpdate>? _updates;
  StreamSubscription<List<PinRow>>? _pins;
  Timer? _debounce;

  /// How often free space is looked at while the queue is paused because the
  /// phone is nearly full (the banner promises that downloads continue by
  /// themselves once space is freed, and nothing else looks again: the network
  /// did not change and no sync is due). Only while paused for that reason, so
  /// no timer runs otherwise. A test shortens it.
  Duration spaceWatchEvery = const Duration(seconds: 20);
  Timer? _spaceWatch;
  Future<void> _serial = Future<void>.value();
  bool _disposed = false;

  /// True while [start] counts what the downloader still runs: nothing is handed to the downloader before that is done, or the in-flight limit
  /// (`DownloadPolicy.maxInFlight`) would be counted from an empty set while songs run, and [start] would wait for the server's addresses.
  bool _starting = false;

  /// Songs whose address could not be made because the server does not keep them yet, as of this pass: they stay queued, and the next
  /// pass (a pin change, a finished sync, a finished transfer) asks again.
  final Set<String> _waitingForServer = <String>{};

  /// For each task id (the name of ONE attempt since N-45), how many cancels of the person's own Stop (or of a pass that holds a song back) are still
  /// owed their LAST word (N-39, review of PR 119). The downloader ends a task it cancels with a last word (`canceled` for a cancel that reached it; `failed`
  /// or `complete` when the transfer ended in the very moment of the cancel), and it can arrive AFTER Resume has started the song again: a word about the
  /// old attempt. Since N-45 that word NAMES its attempt, so it is told from the words of the attempt that replaced it ([_onWordOfAnEarlierAttempt]) and
  /// can no longer fail the new transfer's row or give away its place. What stays here is the exact second layer: the word of an attempt the row is STILL
  /// on that the Stop interrupted (the song is held, or Resume has not started it yet) is swallowed once, and a cancel is owed one word per cancel sent
  /// (an old build's task name may still be sent more than one `canceled` by the downloader for an id cancelled before, see `DownloadTransport.cancel`).
  /// A word spends one (see [_spendStoppedAttempt]); in memory only: a word that outlives the process is replayed to a manager that starts with the row
  /// stopped. Bounded: one entry per attempt that was in flight at a Stop, gone with its word. No test showed it redundant, so it stays.
  final Map<String, int> _stoppedAttempts = {};

  /// Attempts that were cancelled because an OLDER attempt of the same song had already finished the file (the Stop's cancel lost the race to it, and
  /// Resume had started the song again, N-45 [_onWordOfAnEarlierAttempt]). The cancel may have lost the race too: the newer attempt can have finished in
  /// transit and written the same file name, at another quality (Data saver), and its own `complete` then comes. That word is the last writer's and
  /// decides what the file IS, so it is handled although the song has its copy by then (which a word naming the live copy is otherwise never allowed to
  /// touch, see [_onComplete]); without it the older attempt's quality stayed on the newer attempt's file and no upgrade was ever planned. In memory
  /// only; one entry per such cancel, gone with the attempt's last word (whichever it is).
  final Set<String> _supersededAttempts = {};

  /// The name of a task an OLDER build handed to the downloader: from the song alone. A row such a build made has no task name of its own, and the
  /// downloader may still hold its task across the upgrade; a word of this name is read as the word of that row's attempt (and only of such a row).
  static String _legacyTaskId(int serverId, String trackId) =>
      'enc:$serverId:$trackId';

  /// The name of the task of ONE attempt (N-45): `enc2:<server>:<attempt>:<track>`. The attempt number has no colon, so what follows it is the song
  /// whatever the song's id holds; it is never the same twice (see [_nextAttempt]), also when the row was deleted and made again in between.
  static String _attemptTaskId(int serverId, int attempt, String trackId) =>
      'enc2:$serverId:$attempt:$trackId';

  /// The song a task name is about, whichever build named it; null for a task that is not this server's.
  String? _trackIdOf(String taskId) {
    final legacy = 'enc:$serverId:';
    if (taskId.startsWith(legacy)) return taskId.substring(legacy.length);
    final own = 'enc2:$serverId:';
    if (!taskId.startsWith(own)) return null;
    final rest = taskId.substring(own.length);
    final colon = rest.indexOf(':');
    if (colon <= 0 || int.tryParse(rest.substring(0, colon)) == null) {
      return null;
    }
    return rest.substring(colon + 1);
  }

  /// The attempt number of a task name made by [_attemptTaskId], or null for any other name.
  static int? _attemptOf(String taskId) {
    final parts = taskId.split(':');
    if (parts.length < 4 || parts.first != 'enc2') return null;
    return int.tryParse(parts[2]);
  }

  /// The highest attempt number issued so far by this manager (seeded from the rows at [start]).
  int _lastAttempt = 0;

  /// A number no attempt of this manager has had: the clock's milliseconds, or one more than the last issued when the clock has not moved (a test's fixed
  /// clock, two songs started in the same millisecond). It is per manager and NOT per row: the row is deleted and made again when a download is switched
  /// off and on, and a counter that restarted with it would give the new attempt the old attempt's name, which is the bug this removes.
  int _nextAttempt() {
    final now = _clock.now().millisecondsSinceEpoch;
    return _lastAttempt = now > _lastAttempt ? now : _lastAttempt + 1;
  }

  /// The task name of the attempt a row is on: its own, or the old name from the song when an older build made the row.
  String _currentTaskId(DownloadRow row) =>
      row.taskId ?? _legacyTaskId(serverId, row.trackId);

  /// [_currentTaskId] of a song's row; the old name when there is no row (nothing runs for it then: a cancel of that name finds nothing).
  Future<String> _currentTaskIdOf(String trackId) async {
    final rows = await _repo.rowsFor([trackId]);
    return rows.isEmpty
        ? _legacyTaskId(serverId, trackId)
        : _currentTaskId(rows.first);
  }

  /// Whether a word of the downloader is about the attempt the row is on (N-45): the row's own task name, or, for a row an older build made (no task
  /// name), the old name from the song. Any other word is about an attempt the row has left: one that was switched off and whose row was made again, one
  /// a Stop and a Resume replaced, one from before a restart.
  bool _isCurrentAttempt(String taskId, DownloadRow row) =>
      taskId == _currentTaskId(row);

  /// Why the queue is not moving, as of the last scheduling pass.
  StorageVerdict get verdict => _verdict;

  /// Whether the slow free-space look runs. A test reads it to see the look stop
  /// when the pause stops being about space (it would only use the battery).
  bool get watchingSpace => _spaceWatch != null;

  /// Changes of [verdict] (the UI shows "downloads paused: ...").
  Stream<StorageVerdict> get verdicts => _verdicts.stream;

  void _setVerdict(StorageVerdict value) {
    _watchSpace(value == StorageVerdict.lowSpace);
    if (value == _verdict) return;
    _verdict = value;
    if (!_verdicts.isClosed) _verdicts.add(value);
  }

  /// A queue paused because the phone is nearly full starts again by itself
  /// when space is freed: the banner says so, and nothing else would look at
  /// free space again (the network did not change, no sync is due). One slow
  /// look while paused, nothing otherwise. The storage limit is not watched:
  /// it waits for the person, who raises it or removes something in the app,
  /// and both already ask for a pass.
  void _watchSpace(bool paused) {
    if (_disposed) return;
    if (!paused) {
      _spaceWatch?.cancel();
      _spaceWatch = null;
      return;
    }
    _spaceWatch ??= Timer.periodic(spaceWatchEvery, (_) => requestReconcile());
  }

  /// Starts listening (pins, transport). Safe to call once.
  Future<void> start() async {
    for (final id in await _repo.taskIds()) {
      final n = _attemptOf(id);
      if (n != null && n > _lastAttempt) _lastAttempt = n;
    }
    _updates = _transport.updates.listen(_enqueueUpdate);
    await _transport.resume();
    // What the downloader kept while the app was not running (a finished file, a cancel pressed on a card of an older build) is handled first: it
    // says why a row's task is gone, and the rows whose task is gone with no word at all are only then put back in the queue (N-39: a cancelled song
    // was started again by the next start of the app).
    // The replayed updates end a finished or cancelled song with a pass over the queue: no pass hands anything out before the loop below has
    // counted the tasks that still run (a replayed song that finished or was cancelled used to start four more beside the two that were running).
    _starting = true;
    try {
      await settled();
      // Rows left "downloading" by a previous run whose task is gone go back
      // to the queue.
      final active = await _transport.activeTaskIds();
      // A song the person stopped is never fetched: a task that a kill left running for a song that is held (a kill between the Stop being stored and
      // its cancel, or a song that became held after the Stop, see [_holdBackTransfers]) is cancelled now, and its row is put where a held song stands
      // FIRST, so its answer finds a row that is not downloading and changes nothing (a refresh in flight is the old copy again, not a queued row).
      final stopped = await _repo.heldTrackIds();
      final running = [
        for (final id in active)
          if (stopped.contains(_trackIdOf(id))) id
      ];
      await _repo.parkHeld([for (final id in running) _trackIdOf(id)!]);
      for (final id in running) {
        active.remove(id);
        await _cancelForStop(id);
      }
      final stuck = await _repo.rowsInState(DownloadState.downloading);
      for (final row in stuck) {
        if (!active.contains(_currentTaskId(row))) {
          await _repo.markQueued(row.trackId);
        } else {
          _inFlight.add(row.trackId);
        }
      }
    } finally {
      _starting = false;
    }
    // A pin that goes (a playlist deleted, a download switched off) is the person's own act: what only it held leaves the phone now. The
    // grace period is for songs that merely left a list that is regenerated (field test 2026-10-31: "x songs downloaded" a day after the
    // playlist was deleted). The first emission is the pins as they were at the start, not an act, and a pin that is only added or written
    // again changes nothing for the songs that left a list: only a pin that is gone counts.
    Set<String>? known;
    _pins = _repo.watchPins().listen((pins) {
      final now = {for (final p in pins) '${p.targetType}:${p.targetId}'};
      final removed = known != null && known!.difference(now).isNotEmpty;
      known = now;
      requestReconcile(immediateRemoval: removed);
    });
    requestReconcile();
  }

  Future<void> dispose() async {
    _disposed = true;
    _stoppedAttempts.clear();
    _supersededAttempts.clear();
    _debounce?.cancel();
    _spaceWatch?.cancel();
    _spaceWatch = null;
    await _updates?.cancel();
    await _pins?.cancel();
    await _verdicts.close();
  }

  /// Coalesces bursts of triggers (pin edits, sync completions).
  void requestReconcile({bool immediateRemoval = false}) {
    if (_disposed) return;
    // Sticky until the pass runs: a later, ordinary trigger inside the window must not turn the person's removal back into a grace period.
    _removeNow = _removeNow || immediateRemoval;
    _debounce?.cancel();
    _debounce = Timer(const Duration(milliseconds: 400), () {
      final now = _removeNow;
      _removeNow = false;
      unawaited(reconcile(immediateRemoval: now));
    });
  }

  bool _removeNow = false;

  /// Transport callbacks join the same FIFO as reconciles, so a completion
  /// can never race with a planning pass.
  void _enqueueUpdate(TransferUpdate update) {
    _serial = _serial.then((_) async {
      try {
        await _onUpdate(update);
      } on Object catch (error, stack) {
        Log.error('downloads', 'update handling failed', error, stack);
      }
    });
  }

  /// Completes when every queued reconcile/update has been handled.
  Future<void> settled() async {
    while (true) {
      final current = _serial;
      await current;
      if (identical(current, _serial)) return;
    }
  }

  /// One full pass. Serialised; never throws.
  Future<void> reconcile({bool immediateRemoval = false}) {
    _serial = _serial.then((_) => _reconcileOnce(immediateRemoval));
    return _serial;
  }

  Future<void> _reconcileOnce(bool immediateRemoval) async {
    if (_disposed) return;
    _waitingForServer.clear();
    try {
      final policy = _policy();
      final desired = await _repo.desired();
      final existing = await _repo.existing();
      final plan = planDownloads(
        desired: desired,
        existing: existing,
        nowMs: _clock.now().millisecondsSinceEpoch,
        graceMs: immediateRemoval ? 0 : policy.orphanGrace.inMilliseconds,
        // A copy that Data saver made smaller is made again at the person's own quality, on Wi-Fi only (P4-24).
        upgradeCapped: policy.onWifi && !policy.dataSaver,
      );
      if (!plan.isEmpty) {
        Log.info('downloads', 'plan: $plan');
        await _repo.applyPlan(plan, desired);
        await _delete(plan.toDelete, existing);
      }
      await _pump();
    } on Object catch (error, stack) {
      Log.error('downloads', 'reconcile failed', error, stack);
    }
  }

  Future<void> _delete(
    List<String> trackIds,
    Map<String, DownloadRow> existing,
  ) async {
    final suffixes = await _suffixesOf(trackIds);
    for (final id in trackIds) {
      final row = existing[id];
      final taskId =
          row == null ? _legacyTaskId(serverId, id) : _currentTaskId(row);
      await _transport.cancel(taskId);
      // The song is gone, so is the attempt of it the Stop interrupted: no word of it matters now.
      _stoppedAttempts.remove(taskId);
      _shortTries.remove(id);
      _inFlight.remove(id);
      final path = existing[id]?.localPath;
      if (path != null) {
        try {
          await _transport.deleteFile(path);
        } on Object catch (error) {
          Log.warn('downloads', 'could not delete $path', error);
        }
      }
      await _deleteRefreshLeftovers(id, copyPath: path, suffix: suffixes[id]);
    }
    await _repo.deleteRows(trackIds);
  }

  /// The source suffix of each of these songs (what a download of it at the original quality is named by).
  Future<Map<String, String?>> _suffixesOf(List<String> trackIds) async {
    final result = <String, String?>{};
    for (var from = 0; from < trackIds.length; from += 500) {
      final to = from + 500 > trackIds.length ? trackIds.length : from + 500;
      final rows = await (_db.select(_db.tracks)
            ..where((t) =>
                t.serverId.equals(serverId) &
                t.id.isIn(trackIds.sublist(from, to))))
          .get();
      for (final row in rows) {
        result[row.id] = row.suffix;
      }
    }
    return result;
  }

  /// REMOVE is the one path that deletes (N-39), so it takes the half-made `.new` file of a refresh too: a Stop that came in the middle of one leaves
  /// it on the phone (a Stop deletes nothing), and nothing else would ever delete it. Only files of THIS song, only the names this manager can have
  /// written: the one it planned in this process, the copy's own name with `.new`, and the name for each extension a transfer of the song is made
  /// with (a refresh at another quality is named by another extension). After a restart the manager's plan is gone and the row no longer says
  /// what the refresh asked for (a Stop ends it), so the names are worked out, not remembered; a name with no file behind it deletes nothing.
  Future<void> _deleteRefreshLeftovers(String trackId,
      {String? copyPath, String? suffix}) async {
    final candidates = <String>{};
    final planned = _plannedPath.remove(trackId);
    if (planned != null && planned.endsWith('.new')) {
      candidates.add(await _transport.absolutePath(planned));
    }
    // Only a song that has a copy can have a refresh in progress.
    if (copyPath != null && copyPath.isNotEmpty) {
      candidates.add('$copyPath.new');
      final base = _relativeBase(trackId);
      for (final ext in {
        for (final q in AudioQuality.values)
          q.targetFor(sourceSuffix: suffix).extension
      }) {
        candidates.add(await _transport.absolutePath('$base.$ext.new'));
      }
    }
    for (final file in candidates) {
      try {
        if (await _transport.fileSize(file) != null) {
          await _transport.deleteFile(file);
        }
      } on Object catch (error) {
        Log.warn('downloads', 'could not delete $file', error);
      }
    }
  }

  /// Starts queued rows, up to the in-flight budget and the storage guard.
  Future<void> _pump() async {
    // The pass that ends [start] hands the work out, once the tasks that still run are counted.
    if (_starting) return;
    final policy = _policy();
    // THE INVARIANT comes before anything that can end the pass early (no connection, every place taken): a held song has no live transfer.
    final stopped = await _repo.heldTrackIds();
    await _holdBackTransfers(stopped);
    if (!policy.mayTransfer) {
      // Held for a reason that is not space (no connection, Wi-Fi only): the
      // free-space look has nothing to do until it can move again, and the
      // next pass (a network change) arms it again.
      _watchSpace(false);
      return;
    }
    final slots = policy.maxInFlight - _inFlight.length;
    if (slots <= 0) return;
    // Rows already handed to the transport stay `downloading`, so the first
    // `slots` queued rows are always fresh work.
    // Songs waiting for the server are skipped, and do not count against the slots, so the ones behind them still start.
    // A queued upgrade (a copy Data saver made smaller, made again at the person's own quality) is a Wi-Fi job: off Wi-Fi it stays queued, and
    // does not take the place of a song that could start.
    final held = policy.onWifi
        ? const <String>{}
        : {
            for (final row in await _repo.rowsRefreshing())
              if (_isPendingUpgrade(row)) row.trackId
          };
    // Songs the person's Stop holds (N-39) are queued rows too, and nothing starts them: not this pass, not a restart, not a sync. They do not use
    // up the places, so the rows behind them still start.
    final queued = [
      for (final row in await _repo.rowsInState(DownloadState.queued,
          limit:
              slots + _waitingForServer.length + held.length + stopped.length))
        if (!_waitingForServer.contains(row.trackId) &&
            !held.contains(row.trackId) &&
            !stopped.contains(row.trackId))
          row
    ].take(slots).toList();
    if (queued.isEmpty) {
      _setVerdict(StorageVerdict.ok);
      return;
    }

    final waitingBefore = _waitingForServer.length;
    final guard = StorageGuard(
      limitBytes: policy.limitBytes,
      minFreeBytes: policy.minFreeBytes,
    );
    final used = await _repo.usedBytes();
    final free = await _disk?.freeBytes();
    var running = 0;
    for (final id in _inFlight) {
      running += _estimates[id] ?? 0;
    }

    for (final row in queued) {
      if (_disposed) return;
      if (_inFlight.length >= policy.maxInFlight) break;
      if (_inFlight.contains(row.trackId)) continue;

      final next = await _estimateFor(row, policy);
      final verdict = guard.check(
        usedBytes: used,
        inFlightBytes: running,
        nextBytes: next,
        freeBytes: free,
      );
      if (verdict != StorageVerdict.ok) {
        // The rest of the queue stays queued (not failed): it resumes when
        // the limit is raised or space is freed.
        Log.info(
            'downloads',
            'paused: $verdict '
                '(used=$used running=$running free=$free)');
        _setVerdict(verdict);
        return;
      }
      await _startOne(row, policy);
      if (_inFlight.contains(row.trackId)) {
        _estimates[row.trackId] = next;
        running += next;
      }
    }
    _setVerdict(StorageVerdict.ok);
    // Rows found waiting just now took the places of ones that could have started: look at the rows behind them.
    if (_waitingForServer.length > waitingBefore) await _pump();
  }

  /// The quality a transfer of [row] is asked at, as recorded: a refresh of a copy is asked at `refreshQuality` (the copy keeps its own
  /// `quality` until the new file is in place); a first download is made at `quality`.
  AudioQuality _transferQuality(DownloadRow row) =>
      AudioQuality.byId(row.refreshQuality ?? row.quality);

  bool _isRefresh(DownloadRow row) =>
      row.localPath != null && row.localPath!.isNotEmpty;

  /// A refresh that would give a copy a higher quality than it has: Data saver's copy made again at the person's own choice.
  bool _isPendingUpgrade(DownloadRow row) =>
      _isRefresh(row) &&
      row.refreshQuality != null &&
      _transferQuality(row).rank > AudioQuality.byId(row.quality).rank;

  Future<int> _estimateFor(DownloadRow row, DownloadPolicy policy) async {
    final track = await (_db.select(_db.tracks)
          ..where(
              (t) => t.serverId.equals(serverId) & t.id.equals(row.trackId)))
        .getSingleOrNull();
    return estimateDownloadBytes(
      quality: policy.qualityFor(_transferQuality(row)),
      sourceSize: track?.size,
      durationSec: track?.durationSec,
      sourceBitRate: track?.bitRate,
      sourceSuffix: track?.suffix,
    );
  }

  Future<void> _startOne(DownloadRow row, DownloadPolicy policy) async {
    final track = await (_db.select(_db.tracks)
          ..where(
              (t) => t.serverId.equals(serverId) & t.id.equals(row.trackId)))
        .getSingleOrNull();
    if (track == null || track.deletedAtMs != null) {
      await _markFailed(row.trackId, 'Track is no longer on the server');
      return;
    }
    final wanted = _transferQuality(row);
    // Data saver in force: the copy is made at the capped quality, and the row says so from now on (the completion, a restart and the storage
    // guard all read it back). The pin keeps the person's own choice.
    final quality = policy.qualityFor(wanted);
    final upgrade =
        _isRefresh(row) && quality.rank > AudioQuality.byId(row.quality).rank;
    try {
      if (quality != wanted) {
        await _repo.setTransferQuality(row.trackId,
            quality: quality.id, refresh: _isRefresh(row));
      }
      final url = await _urlBuilder(
        row.trackId,
        quality: quality,
        sourceSuffix: track.suffix,
        sourceBitRate: track.bitRate,
      );
      // A refresh downloads next to the old copy and swaps afterwards.
      final relative = _relativeFor(row, track.suffix, track.bitRate, quality);
      _plannedPath[row.trackId] = relative;
      _inFlight.add(row.trackId);
      // The attempt's own name is written with the state, before the downloader is asked: a word of it always finds the row it is about (N-45).
      final taskId = _attemptTaskId(serverId, _nextAttempt(), row.trackId);
      final target = quality.targetFor(
          sourceSuffix: track.suffix, sourceBitRate: track.bitRate);
      await _repo.markDownloading(row.trackId, taskId: taskId);
      await _transport.start(TransferRequest(
        taskId: taskId,
        url: url,
        relativePath: relative,
        // An upgrade is only ever fetched on Wi-Fi, whatever the person allowed for downloads: if the link changes mid-way it waits instead of
        // going on over mobile data at full quality.
        requiresWifi: policy.wifiOnly || upgrade,
        // The downloader keeps these with the task and hands them back with the last word: what the file IS, and what it was
        // started for, whatever the row says by then - also after a restart.
        qualityId: quality.id,
        start: TransferStart(
          original: target.original,
          extension: target.extension,
          bitRate: quality.bitRate,
          durationSec: track.durationSec,
          expectedBytes: track.size,
        ),
      ));
    } on SongNotKeptYet {
      _inFlight.remove(row.trackId);
      _waitingForServer.add(row.trackId);
    } on Object catch (error) {
      _inFlight.remove(row.trackId);
      await _markFailed(row.trackId, '$error',
          kind: error.runtimeType.toString(),
          httpStatus: error is ServerFailure ? error.statusCode : null);
    }
  }

  /// Where a download of [row] is written: `downloads/<server>/<track>.<ext>`,
  /// with `.new` appended while a refresh sits next to the copy it replaces.
  /// [ext] is the ONE decision of [AudioQuality.targetFor], so the name never
  /// disagrees with the address or with the check after the download.
  String _relativeFor(DownloadRow row, String? sourceSuffix, int? sourceBitRate,
      AudioQuality quality) {
    final ext = quality
        .targetFor(sourceSuffix: sourceSuffix, sourceBitRate: sourceBitRate)
        .extension;
    final base = '${_relativeBase(row.trackId)}.$ext';
    return _isRefresh(row) ? '$base.new' : base;
  }

  /// [relativePath] with its extension (before a `.new`) replaced by [extension].
  static String _withExtension(String relativePath, String extension) {
    final refresh = relativePath.endsWith('.new');
    final base = refresh
        ? relativePath.substring(0, relativePath.length - '.new'.length)
        : relativePath;
    final dot = base.lastIndexOf('.');
    final slash = base.lastIndexOf('/');
    final stem = dot > slash ? base.substring(0, dot) : base;
    return '$stem.$extension${refresh ? '.new' : ''}';
  }

  /// The extension of [relativePath], before a `.new`, in lower case (what the bytes must look like).
  static String _extensionOf(String relativePath) {
    final refresh = relativePath.endsWith('.new');
    final base = refresh
        ? relativePath.substring(0, relativePath.length - '.new'.length)
        : relativePath;
    final dot = base.lastIndexOf('.');
    final slash = base.lastIndexOf('/');
    return dot > slash ? base.substring(dot + 1).toLowerCase() : '';
  }

  /// The name of a song's file without its extension: one place for what a download writes and what Remove looks for.
  String _relativeBase(String trackId) => 'downloads/$serverId/$trackId';

  /// The first bytes of a finished file read to judge it: a tag or junk in front of the audio (an
  /// ID3v1 tag is 128 bytes) must not hide the audio behind it from the check.
  static const _headBytes = 512;

  /// The most bytes read to find an MP3's first frame behind its tag (this check only, never the text
  /// check): a tag of lyrics or a picture is usually a few kilobytes; past this no frame is found
  /// and the length is not checked.
  static const int _mostFrameHeadBytes = 1024 * 1024;

  /// Deletes a file, and only says so when it cannot: the caller ends the row anyway, and a file
  /// that cannot be deleted must never leave a row "downloading" with no task behind it.
  Future<void> _deleteQuietly(String absolutePath) async {
    try {
      await _transport.deleteFile(absolutePath);
    } on Object catch (error) {
      Log.warn('downloads', 'could not delete $absolutePath', error);
    }
  }

  Future<void> _onUpdate(TransferUpdate update) async {
    final trackId = _trackIdOf(update.taskId);
    if (trackId == null || _disposed) return;
    // A last word is read against the attempt it names (N-45). One about an attempt the row has left (a download that was switched off and on again, a
    // Stop and a Resume, a start of the app) must not end the attempt that replaced it: it cannot fail its row, give away its place or complete it.
    var laterWriter = false;
    if (update.status == TransferStatus.complete ||
        update.status == TransferStatus.failed ||
        update.status == TransferStatus.canceled) {
      final rows = await _repo.rowsFor([trackId]);
      if (rows.isNotEmpty && !_isCurrentAttempt(update.taskId, rows.first)) {
        return _onWordOfAnEarlierAttempt(update, trackId, rows.first);
      }
      // The last word of an attempt that an older attempt's completion cancelled (see [_supersededAttempts]): spent here, whichever word it is.
      laterWriter = _supersededAttempts.remove(update.taskId);
    }
    switch (update.status) {
      case TransferStatus.complete:
        // The cancel lost the race to the file: this IS the last word of the attempt the Stop interrupted. A finished file is a song, never swallowed
        // (a swallowed word that was the new attempt's own would leave its row "downloading" with no task, the bug N-39 is about): it is spent and
        // handled as a completion. When Resume has started the song again since, the word is not about the attempt the row is on and takes the path of
        // [_onWordOfAnEarlierAttempt] (N-45), which does the same: the transfer that runs now is work already done and is cancelled the way the Stop
        // cancels (its own last word is remembered and swallowed) BEFORE the completion hands its place to the next song, or the pump would start one
        // song more than the limit beside it (a place that was kept for it would never be given back: the completion of a song that already has its copy
        // is ignored as a stale word).
        if (_spendStoppedAttempt(update.taskId) &&
            _inFlight.contains(trackId)) {
          await _cancelForStop(update.taskId);
        }
        await _onComplete(trackId, update.relativePath,
            qualityId: update.qualityId,
            start: update.start,
            laterWriter: laterWriter);
      case TransferStatus.failed:
        // FIRST layer, before anything is touched (the place of a transfer that runs is [_inFlight]'s): the transfer the Stop cancelled failed in the
        // very moment of the cancel, and its last word is this one. It is not a failed song with a wait, deletes nothing, and a song Resume has
        // started again since keeps its place and its row.
        if (_spendStoppedAttempt(update.taskId)) return;
        _inFlight.remove(trackId);
        // The song waits for Resume and this transfer ended with nothing owed to our own Stop for it (the pass that would have cancelled it had not
        // run yet, or the downloader had no such task when it did): not a failed song with a wait, and it deletes nothing (not the half of a refresh
        // either). The row must not stay "downloading" with no task behind it: it goes where a held song stands, and Resume starts it.
        if (await _isStopped(trackId)) return _endedForHeldSong(trackId);
        await _onAttemptEnded(trackId, update.error ?? 'Download failed',
            reportedPath: update.relativePath,
            kind: update.errorKind,
            httpStatus: update.httpStatus);
      case TransferStatus.canceled:
        // FIRST layer, before anything is touched: the acknowledgement of the cancel the person's Stop sent is the last word of the attempt it
        // interrupted. It may arrive after Resume has started the song again under the same task id: it is then no cancel from outside, and it must
        // not give away the place of the transfer that runs (`_inFlight`) nor fail its row. Exactly one word is spent for each cancel sent.
        if (_spendStoppedAttempt(update.taskId)) return;
        _inFlight.remove(trackId);
        // Second layer, for a word that is not the acknowledgement of a Stop's cancel (one of something else, or one after the memory above was
        // spent): the Stop is stored first and the row no longer says "downloading", so the branch below would not see it either; this stays right
        // if a row ever does. It also catches a word that is not about any cancel of ours and reaches a song that is held (see [_endedForHeldSong]).
        if (await _isStopped(trackId)) return _endedForHeldSong(trackId);
        // The manager cancels in one place, `_delete`, and deletes the row in the same pass (the update is handled after it): no row. A row that
        // still says "downloading" was cancelled by something else (the Cancel button of the downloader's card of an older build, a reset of the
        // downloader, an update the downloader kept while the app was closed), and no task is behind it any more. It is an attempt that ended, not a
        // download that never does: it was forgotten here, so the pin and the card waited for ever, the place stayed empty and the next start of the
        // app started the song again at once (N-39, audit row B-134). It is a failed attempt with its back-off: not started again at once, not in a
        // loop, and "Try again" starts it now. A row in any other state is waiting for nothing: a stale word changes nothing.
        final rows = await _repo.rowsFor([trackId]);
        if (rows.isNotEmpty && rows.first.state == DownloadState.downloading) {
          await _onAttemptEnded(trackId, kDownloadStoppedReason,
              reportedPath: update.relativePath);
        }
      case TransferStatus.enqueued:
      case TransferStatus.running:
      case TransferStatus.paused:
        break;
    }
  }

  /// The last word of an attempt the row is no longer on (N-45). It changes nothing of the attempt that runs: the row, its place and its transfer are
  /// left as they are. What it owes is spent: the memory of a Stop's cancel of THAT attempt is its word. A completion is the one word that can still
  /// matter, because a file is a file: when the cancel of the Stop lost the race to it, the song is done (the transfer that runs now is work already
  /// done: it is cancelled the way the Stop cancels, BEFORE the completion gives its place to the next song). Any other completion of an earlier
  /// attempt is ignored: the attempt that runs writes the same file and ends the song itself.
  Future<void> _onWordOfAnEarlierAttempt(
      TransferUpdate update, String trackId, DownloadRow row) async {
    final stopped = _spendStoppedAttempt(update.taskId);
    if (update.status == TransferStatus.complete && stopped) {
      if (_inFlight.contains(trackId)) {
        // The attempt that runs is cancelled for work already done, but it may have finished in transit over the same file name: if its own completion
        // comes, it is the LAST writer of the file and its word decides what the file is (see [_supersededAttempts]).
        final newer = _currentTaskId(row);
        _supersededAttempts.add(newer);
        await _cancelForStop(newer);
      }
      await _onComplete(trackId, update.relativePath,
          qualityId: update.qualityId, start: update.start);
      return;
    }
    // A completion nobody owed and NO newer attempt running (the download was switched off and on again off Wi-Fi or with no place free, so the new row
    // only waits in the queue, or the newer attempt has ended): the file is a finished song and the song is done with it, as it was before N-45.
    // Dropping it would download the song again in full, maybe over mobile data, while the finished file sat at the song's path with no row for it. The
    // guards of [_onComplete] still hold for a row that already has its copy (a refresh, a song a newer attempt finished). Only when a newer attempt
    // IS running is the word ignored: that attempt writes the same file and ends the song itself.
    if (update.status == TransferStatus.complete &&
        !_inFlight.contains(trackId)) {
      await _onComplete(trackId, update.relativePath,
          qualityId: update.qualityId, start: update.start);
      return;
    }
    Log.info('downloads',
        'ignored the ${update.status.name} word of an earlier attempt (${update.taskId}); $trackId is on ${_currentTaskId(row)}');
  }

  /// A transfer that ended without a file. A refresh (an upgrade of a Data saver copy, or a changed song) leaves the copy that is on the phone
  /// playable: it is not a failed download, and the old file is never lost to a retry (a first download is retried from scratch, a refresh is not).
  /// [kind] and [httpStatus] are the downloader's own account of the failure, for the log only (see [_logReason]).
  Future<void> _onAttemptEnded(String trackId, String reason,
      {String? reportedPath, String? kind, int? httpStatus}) async {
    final rows = await _repo.rowsFor([trackId]);
    if (rows.isNotEmpty && _isRefresh(rows.first)) {
      // The half-made `.new` file: where this process planned it, or where the task says it wrote (the downloader tells it with every update, also
      // for a task of a process that has ended). Only a `.new` path is ever deleted here: the copy that is on the phone is not.
      final partial = _plannedPath.remove(trackId) ??
          (reportedPath != null && reportedPath.endsWith('.new')
              ? reportedPath
              : null);
      if (partial != null) {
        await _deleteQuietly(await _transport.absolutePath(partial));
      }
      await _giveUp(trackId, true, reason);
    } else {
      await _markFailed(trackId, reason, kind: kind, httpStatus: httpStatus);
      await _pump();
    }
  }

  Future<void> _onComplete(String trackId, String? reportedPath,
      {String? qualityId,
      TransferStart? start,
      bool laterWriter = false}) async {
    final rows = await _repo.rowsFor([trackId]);
    // A song that has a copy on the phone (a refresh in flight, one waiting in the queue, or a song that is done) is only ever completed by a `.new`
    // file. A completion that names another file is the copy that is on the phone, from the acknowledgement of an older task: it is not about any
    // transfer that runs, and it must neither check that copy against what the refresh asked for and delete it when it does not pass, nor record the
    // refresh as made, nor give away the place of a transfer that still runs. Found on 17 Nov 2026 while looking for every other place that deletes,
    // after the review's `.new` guard of `_onAttemptEnded`. Since N-45 a word of an attempt the row has left never gets here ([_isCurrentAttempt]); this
    // stays as a second layer, for a word whose name is the row's own (a task an older build made keeps the old name, and the row of such a build has none).
    if (rows.isNotEmpty &&
        !laterWriter &&
        _isRefresh(rows.first) &&
        reportedPath != null &&
        !reportedPath.endsWith('.new')) {
      Log.warn('downloads',
          'ignored a completion that names the copy on the phone, not the refresh of $trackId');
      return;
    }
    _inFlight.remove(trackId);
    final planned = _plannedPath.remove(trackId);
    final track = await (_db.select(_db.tracks)
          ..where((t) => t.serverId.equals(serverId) & t.id.equals(trackId)))
        .getSingleOrNull();
    if (rows.isEmpty) {
      // Unpinned while it was downloading: throw the file away.
      final path = reportedPath ?? planned;
      if (path != null) {
        await _transport.deleteFile(await _transport.absolutePath(path));
      }
      return;
    }
    final row = rows.first;
    // The task knows where it wrote, even after the app was killed (B21), and what it was asked at: the downloader keeps both with the task. What a
    // refresh made is what the FILE is. The row's own reading (`refreshQuality`, else `quality`) is only the fallback for a task handed over without
    // one: by the time a refresh completes the row may no longer say what it was asked at (the person's Stop ended its intent, `refreshQuality` is null
    // again), and the old copy's quality was recorded for the new file; the next pass planned the upgrade again and fetched it twice (N-39, review of PR
    // 119, round 2).
    final made = AudioQuality.byId(qualityId, fallback: _transferQuality(row));
    var relative = reportedPath ??
        planned ??
        _relativeFor(row, track?.suffix, track?.bitRate, made);
    var absolute = await _transport.absolutePath(relative);
    final isRefresh = relative.endsWith('.new');
    // The target the transfer was made for, not the track row: a sync may have changed the row while it ran. The
    // start record rides with the task, so a restart still has it; a task an older build handed over has none, and
    // the row is then the only thing that can still rescue a file whose name lies (a rename, never a size check).
    final target = start?.target ??
        made.targetFor(
            sourceSuffix: track?.suffix, sourceBitRate: track?.bitRate);

    final size = await _transport.fileSize(absolute);
    if (size == null) {
      await _deleteQuietly(absolute);
      // A completion replayed after its refresh was recorded: the `.new` file
      // is gone because it was swapped in, and the row is done with its copy.
      // That is no failed refresh, and it must not spend an attempt.
      if (row.state == DownloadState.done && _isRefresh(row)) return;
      await _giveUp(trackId, isRefresh, 'Downloaded file is empty');
      return;
    }
    final head = await _transport.readHead(absolute, _headBytes);
    var reason = verifyDownload(
      path: absolute,
      size: size,
      head: head,
      expectedBytes: start?.expectedBytes,
      original: target.original,
    );
    // The name must be true too. A task an older build handed over wrote the quality's codec
    // (`<track>.opus`) even when it fetched the song's own file (a small MP3), so the check of the
    // name fails while the file is good: the ONE decision says what the bytes must be, and when
    // they are that, the file is given the decision's name before any row records it (so no row
    // ever points at a file whose extension lies, and the swap below still sees one `.new`).
    if (reason != null &&
        _extensionOf(relative) != target.extension.toLowerCase()) {
      // A name that lies is corrected only on positive evidence of the target
      // format: bytes that are merely not text may be anything.
      reason = verifyDownload(
        path: absolute,
        size: size,
        head: head,
        expectedBytes: start?.expectedBytes,
        original: target.original,
        expectedExtension: target.extension,
        strict: true,
      );
      if (reason == null) {
        final named = _withExtension(relative, target.extension);
        final namedPath = await _transport.absolutePath(named);
        try {
          await _transport.rename(absolute, namedPath);
          relative = named;
          absolute = namedPath;
        } on Object catch (error) {
          Log.warn('downloads', 'could not rename $relative to $named', error);
          // The file is good audio: a name that cannot be changed is no reason
          // to throw it away. A first download is kept, and recorded, under the
          // name it has (the player reads what the file is, not its name). A
          // refresh is never recorded under `.new` (Remove deletes those and no
          // row points at one): the swap below gives it the copy's own name, or
          // the copy already on the phone stays.
          if (!isRefresh) {
            if (await _recordDone(trackId, track, absolute, size, made,
                isRefresh: false)) {
              await _pump();
            }
            return;
          }
        }
      }
    }
    // The bytes look like the target format; their END must be there too. Only a
    // converted copy is judged this way: an original is served as it is, with its
    // exact size (verifyDownload), and a task an older build handed over has no
    // start record, so it is not judged (the row may have changed since).
    if (reason == null && start != null && !start.original) {
      final end = await _endCheck(trackId,
          relativePath: relative,
          absolutePath: absolute,
          head: head,
          start: start,
          size: size,
          hasCopy: _isRefresh(row));
      if (end.requeued) {
        // The same cut came back too often: the row is queued again at the
        // server's own file, and this cut copy is not a song.
        await _deleteQuietly(absolute);
        await _pump();
        return;
      }
      reason = end.reason;
    }
    if (reason != null) {
      await _deleteQuietly(absolute);
      await _giveUp(trackId, isRefresh, reason);
      return;
    }

    var finalPath = absolute;
    String? replaced;
    if (isRefresh) {
      finalPath = absolute.substring(0, absolute.length - '.new'.length);
      try {
        // One step: the old copy is replaced or left alone, never missing.
        await _transport.rename(absolute, finalPath);
      } on Object catch (error) {
        Log.warn('downloads', 'swap failed for $trackId', error);
        // The copy on the phone is whole and stays playable; the verified file
        // at `.new` is kept too (the next refresh overwrites it, Remove sweeps
        // it): a name that could not be swapped is no reason to delete audio.
        await _giveUp(trackId, true, 'Could not replace the old copy');
        return;
      }
      final old = row.localPath;
      if (old != null && old != finalPath) replaced = old;
    }

    // The row names the new file BEFORE the old copy goes: a kill or a full disk
    // in between leaves the old file on the phone (an orphan at worst), never a
    // row that names nothing.
    if (!await _recordDone(trackId, track, finalPath, size, made,
        isRefresh: isRefresh)) {
      return;
    }
    if (replaced != null) {
      try {
        await _transport.deleteFile(replaced);
      } on Object catch (error) {
        // The row already plays the new copy; the old one is only disk.
        Log.warn('downloads', 'could not delete the old copy $replaced', error);
      }
    }
    await _pump();
  }

  /// Records [path] as the finished copy of [trackId], with what the file is: the one place a kept
  /// file is written to its row.
  ///
  /// When even that cannot be written, the row is not left "downloading" with no task behind it:
  /// a refresh goes back to the copy that is on the phone ([_giveUp]), a first download is a
  /// failure with its wait. Answers whether the row was written.
  Future<bool> _recordDone(String trackId, TrackRow? track, String path,
      int bytes, AudioQuality made,
      {required bool isRefresh}) async {
    try {
      await _repo.markDone(
        trackId,
        localPath: path,
        bytes: bytes,
        audioKey: track?.audioKey ?? '',
        // The old-formula key of the same file (N-38): what lets the app tell later whether this copy is still the file behind the song.
        legacyKey: track == null
            ? ''
            : legacyAudioKey(
                size: track.size,
                suffix: track.suffix,
                bitRate: track.bitRate,
                durationSec: track.durationSec,
                samplingRate: track.samplingRate,
                bitDepth: track.bitDepth,
              ),
        // What the file is made at: the quality the transfer was asked at (Data saver may have lowered the wanted one), recorded for the upgrade.
        quality: made.id,
      );
      // The song has its copy: no count of short answers of an older attempt stays behind it.
      _shortTries.remove(trackId);
      return true;
    } on Object catch (error) {
      Log.warn(
          'downloads', 'could not record the finished copy of $trackId', error);
      await _giveUp(trackId, isRefresh, 'Could not record the downloaded file');
      return false;
    }
  }

  /// What the END of a converted copy is: whole, cut (with the reason a person reads), or cut the
  /// same way too often and queued again at the server's own file.
  ///
  /// An Ogg stream must end with its end-of-stream page (one cut in the middle has none), and an MP3,
  /// which has no end mark, must hold at least 90 % of what its duration and the bit rate of its own
  /// first frame say (a Xing/Info frame's average when it carries one: a VBR file's first audio frame
  /// is not its average). No readable frame means no length check at all, with one line in the log: a
  /// whole file is never refused for ever for a rate nobody can read out of it. A converted copy is
  /// never compared with the server's length: that one is only an estimate, and it can be larger or
  /// smaller than the file. An MP3 that keeps coming back the same too-short size is kept after
  /// [kEqualShortTries] (with one line in the log): its duration in the tags may be wrong - and a cut
  /// that is stable is kept the same way - but it must never download for ever.
  ///
  /// An Ogg is never kept that way. After [kEqualShortTries] equal cuts the row is queued again at
  /// the server's own file: that file is judged by its exact size and not by its end page, so it
  /// either arrives whole or fails with a true reason. Only when that proof exists (the size is
  /// known: a cut original must never pass as whole) and the original is really what would be asked
  /// (Data saver would cap it to the same converted copy, and the same cut would come back for ever).
  ///
  /// [start] is what the transfer was STARTED for, never the live track row: a sync may have changed it while the
  /// transfer ran, and after a restart it is all the completion has (the downloader kept it with the task).
  ///
  /// [hasCopy] is whether a copy of the song is already on the phone: an equal-short MP3 is then never kept, because
  /// it would replace (or delete, at another format) a good copy and never be fetched again; a cut Ogg refresh is
  /// queued again as a refresh of that copy.
  Future<({String? reason, bool requeued})> _endCheck(String trackId,
      {required String relativePath,
      required String absolutePath,
      required List<int> head,
      required TransferStart start,
      required int size,
      required bool hasCopy}) async {
    final extension = start.extension.toLowerCase();
    if (_extensionOf(relativePath) != extension) {
      // Not named as the transfer was asked: an old task may have fetched the
      // song's own file (a FLAC under `.flac`). The head check and the rename
      // judge those; nothing here can say what the bytes are.
      _shortTries.remove(trackId);
      return (reason: null, requeued: false);
    }
    if (extension == 'opus' || extension == 'ogg' || extension == 'oga') {
      final tail = await _transport.readTail(absolutePath, _tailBytes);
      if (oggHasEnd(tail)) {
        _shortTries.remove(trackId);
        return (reason: null, requeued: false);
      }
      final page = oggLastPageId(tail);
      final mark = page == null ? 'no page' : '${page.serial}:${page.sequence}';
      final before = _shortTries[trackId];
      final times = before != null && before.size == size && before.mark == mark
          ? before.times + 1
          : 1;
      if (times >= kEqualShortTries) {
        _shortTries.remove(trackId);
        if (!_mayAskOriginal(start)) {
          return (reason: kDownloadCutReason, requeued: false);
        }
        // The same cut of the same stream came back [kEqualShortTries]
        // times: no try of this copy can help. The server's own file is
        // asked next, judged by its exact size.
        Log.info(
            'downloads',
            'the Ogg of $trackId was cut at the same place '
                '$kEqualShortTries times ($size bytes): asking the original');
        await _repo.setTransferQuality(trackId,
            quality: AudioQuality.original.id, refresh: hasCopy);
        await _repo.markQueued(trackId);
        return (reason: null, requeued: true);
      }
      _shortTries[trackId] = (size: size, times: times, least: 0, mark: mark);
      return (reason: kDownloadCutReason, requeued: false);
    }
    if (extension == 'mp3') {
      var made = mp3FrameBitRateKbps(head);
      if (made == null) {
        // The tag in front can be far longer than the 512-byte head the text check reads (300 lines of
        // lyrics made a 14,552-byte tag): read as far as the tag says, plus a tail for the frames behind
        // it (a Xing frame is read for the file's average), for this check only.
        final tag = id3v2TagBytes(head);
        if (tag != null) {
          final count = tag + _tailBytes;
          made = mp3FrameBitRateKbps(await _transport.readHead(absolutePath,
              count > _mostFrameHeadBytes ? _mostFrameHeadBytes : count));
        }
      }
      if (made == null) {
        // Nothing in the file says at what rate it was made: no length check at all (the head check,
        // an Ogg's end page and an original's exact size still judge it). A whole file is never
        // refused for ever for a rate nobody can read out of it.
        _shortTries.remove(trackId);
        Log.info(
            'downloads', 'no MP3 frame in $trackId: its length is not checked');
        return (reason: null, requeued: false);
      }
      final least =
          leastWholeMp3Bytes(durationSec: start.durationSec, bitRateKbps: made);
      if (least == null || size >= least) {
        _shortTries.remove(trackId);
        return (reason: null, requeued: false);
      }
      final short = 'Downloaded file is incomplete '
          '($size of about $least bytes)';
      if (hasCopy) {
        // A copy of the song is already on the phone: a cut MP3 never replaces
        // it, however often the same short answer comes. The refresh keeps its
        // back-off (a failed download's), and the copy stays playable.
        _shortTries.remove(trackId);
        return (reason: short, requeued: false);
      }
      final before = _shortTries[trackId];
      final times = before != null &&
              before.size == size &&
              before.least == least &&
              before.mark.isEmpty
          ? before.times + 1
          : 1;
      if (times >= kEqualShortTries) {
        _shortTries.remove(trackId);
        Log.info(
            'downloads',
            'kept $trackId at $size bytes after $kEqualShortTries equal short '
                'answers: its duration in the tags may be wrong');
        return (reason: null, requeued: false);
      }
      _shortTries[trackId] = (size: size, times: times, least: least, mark: '');
      return (reason: short, requeued: false);
    }
    _shortTries.remove(trackId);
    return (reason: null, requeued: false);
  }

  /// Whether a cut converted copy may be given up on by asking the server's own file: only where
  /// that file can be judged whole. Its exact size is that proof ([verifyDownload], original), and
  /// a cut original must never pass as whole: without a size the end page is the only proof, and
  /// an original is not judged by it. Data saver would cap the original to a converted copy again,
  /// so the same cut would come back for ever.
  bool _mayAskOriginal(TransferStart start) {
    final expected = start.expectedBytes;
    if (expected == null || expected <= 0) return false;
    final wanted = _policy().qualityFor(AudioQuality.original);
    return wanted == AudioQuality.original;
  }

  /// Records that a first download failed, with ONE line in the log: the song, the KIND of failure
  /// and its HTTP status. [reason] is kept in the database as it always was; it is never logged
  /// unless it is this app's own sentence (no [kind]).
  Future<void> _markFailed(String trackId, String reason,
      {String? kind, int? httpStatus}) async {
    Log.warn('downloads',
        'could not download $trackId: ${_logReason(reason, kind: kind, httpStatus: httpStatus)}');
    await _repo.markFailed(trackId, reason);
  }

  /// The reason as the log says it, by ALLOWLIST: a sentence this app wrote, as it is; a word of the
  /// platform or of an exception ([kind] given) only as its kind and HTTP status. A message is never
  /// logged: it can name the server, the account or the person's folder.
  static String _logReason(String reason, {String? kind, int? httpStatus}) {
    if (kind == null) return reason;
    return [kind, if (httpStatus != null) 'HTTP $httpStatus'].join(', ');
  }

  /// A finished transfer that cannot be kept. A refresh leaves the old copy
  /// playable; a first download is a failure with a back-off.
  Future<void> _giveUp(String trackId, bool isRefresh, String reason) async {
    if (isRefresh) {
      await _repo.restoreDone(trackId, reason);
    } else {
      await _markFailed(trackId, reason);
    }
    await _pump();
  }

  /// Whether the person's Stop holds this song (every pin that wants it is stopped).
  Future<bool> _isStopped(String trackId) async =>
      (await _repo.heldTrackIds()).contains(trackId);

  /// THE INVARIANT: A HELD SONG HAS NO LIVE TRANSFER (N-39, review of PR 119, round 2). The Stop cancels the transfers of the songs held AT ITS
  /// MOMENT, but a song can become held later: its other pin goes away (a one-song Remove), it joins a stopped release, a sync takes it out of the
  /// playlist that wanted it. Its transfer would then run for a song nothing wants fetched, and its last word (failed, canceled) would find a row nobody
  /// ends. So every pass, the reconcile and the pump alike, ends such a transfer the way the Stop does: the row goes where a held song stands (stored
  /// FIRST, so the cancel's answer never finds a row that says "downloading"), then the task is cancelled through the same counted path
  /// ([_cancelForStop]: its own `canceled` is the one acknowledgement it owes, spent once). Runs before anything that can end the pass early.
  Future<void> _holdBackTransfers(Set<String> held) async {
    if (held.isEmpty || _inFlight.isEmpty) return;
    final running = [
      for (final id in _inFlight)
        if (held.contains(id)) id
    ];
    if (running.isEmpty) return;
    Log.info('downloads',
        'held songs still had a transfer: ${running.length} cancelled');
    await _repo.parkHeld(running);
    await _cancelHeld(running);
  }

  /// Gives up the place of each of these songs that is in flight and cancels its transfer through the counted path (the Stop, and
  /// [_holdBackTransfers]). The rows are already where a held song stands.
  Future<void> _cancelHeld(Iterable<String> trackIds) async {
    for (final id in trackIds) {
      _estimates.remove(id);
      if (_inFlight.remove(id)) {
        await _cancelForStop(await _currentTaskIdOf(id));
      }
    }
  }

  /// The last word of a transfer that ended for a song that is held, with nothing owed to our own Stop for it (the second layer under
  /// [_holdBackTransfers]): the pass that cancels such a transfer had not run yet, or the downloader had no such task when it did (the transfer had
  /// ended on its own: nothing was promised for that cancel). It is not a failed song with a wait and deletes nothing; the song waits for Resume, so the
  /// row goes where a held song stands (not "downloading" with no task behind it, which nothing ends: the next start of the app was the only thing that
  /// did), its place is free for the next song, and Resume starts it. The word is not proof that the task is over: the downloader sends one `canceled`
  /// for EVERY unfinished work it holds under a task id that was cancelled before (see `DownloadTransport.cancel`), and a word of an older attempt can
  /// come while the newest still runs. So a transfer that is still live for the held song is cancelled here through the counted path before its place
  /// goes to another song (nothing is sent, and nothing is owed, when the downloader has no such task): the place is never handed on while the task
  /// still runs, which would put one transfer over the limit.
  Future<void> _endedForHeldSong(String trackId) async {
    _estimates.remove(trackId);
    await _repo.parkHeld([trackId]);
    await _cancelForStop(await _currentTaskIdOf(trackId));
    await _pump();
  }

  /// Spends one of the Stop's memories of [taskId] (see [_stoppedAttempts]): `true` when the word that is being handled is the last word of an
  /// attempt the Stop interrupted.
  bool _spendStoppedAttempt(String taskId) {
    final left = _stoppedAttempts[taskId];
    if (left == null) return false;
    if (left <= 1) {
      _stoppedAttempts.remove(taskId);
    } else {
      _stoppedAttempts[taskId] = left - 1;
    }
    return true;
  }

  /// Cancels the transfer of a song the person's Stop holds and remembers that a last word of that attempt is still to come (see
  /// [_stoppedAttempts]). Called for a task that is believed to be in flight (a song in [_inFlight], a task the downloader still lists), and by
  /// [_endedForHeldSong] for a task whose word just arrived and that may well be over: then the downloader answers that it has no such task, nothing is
  /// sent and nothing stays owed. The memory is written BEFORE the cancel (the start of the app does not wait in the FIFO, so a word can be handled while the cancel is still on its
  /// way) and is taken back when the downloader says it had no such task: nothing was sent, no word will come, and a memory kept for it would
  /// swallow the next attempt's own failure and leave its row "downloading" with no task behind it. The same when the cancel itself fails: nobody
  /// knows whether a word is coming, and a failed song with a wait (Retry is there) is the failure that can be seen and mended, a stuck row is not.
  Future<void> _cancelForStop(String taskId) async {
    final before = _stoppedAttempts[taskId] ?? 0;
    _stoppedAttempts[taskId] = before + 1;
    var promised = false;
    try {
      promised = await _transport.cancel(taskId);
    } on Object catch (error) {
      // The song is held and its answers are ignored, so a cancel that did not go through changes nothing else here.
      Log.warn('downloads', 'could not cancel $taskId', error);
    }
    // Only our own memory is taken back: one that a word spent in the meantime is already gone (the count is back to what it was).
    if (!promised && (_stoppedAttempts[taskId] ?? 0) > before) {
      _spendStoppedAttempt(taskId);
    }
  }

  /// One step of the FIFO that hands its failure to the caller instead of breaking the chain behind it.
  Future<void> _serialized(Future<void> Function() body) async {
    Object? failure;
    final step = _serial.then((_) async {
      try {
        await body();
      } on Object catch (error, stack) {
        Log.error('downloads', 'a step of the person failed', error, stack);
        failure = error;
      }
    });
    _serial = step;
    await step;
    final error = failure;
    if (error != null) throw error;
  }

  /// THE PERSON'S STOP (N-39): the phone's copy of these pins stops and waits for [resume]. The files on the phone stay and play and NOTHING is
  /// deleted (Remove is the one thing that deletes). In this order, inside the FIFO: the stop is stored in the pins and the songs it holds are put
  /// out of the way (a song in flight goes back to the queue, a refresh in flight is the old copy again) and only then are their transfers
  /// cancelled, so the downloader's acknowledgement is never read as a cancel from outside (PR 113's back-off, PB-F22). From then on no pass, restart,
  /// sync, reconnection or passing of time starts, refreshes or tries again a song that every pin that wants it has stopped. Songs added to a stopped
  /// list wait too. Stopping again changes nothing; the first moment is kept. It throws only when the stop could not be stored (nothing changed).
  Future<void> stop(Iterable<PinKey> pins) {
    final keys = pins.toList();
    return _serialized(() async {
      if (_disposed) return;
      final held = await _repo.stopPins(keys);
      await _cancelHeld(held);
    });
  }

  /// Takes the Stop off these pins and plans again: the songs that were not on the phone are asked for, in their old order, and the ones added
  /// while it was stopped follow them.
  Future<void> resume(Iterable<PinKey> pins) {
    final keys = pins.toList();
    return _serialized(() async {
      if (_disposed) return;
      await _repo.clearStopped(keys);
      await _reconcileOnce(false);
    });
  }

  /// Retry failed rows now (user pressed "Retry"), only the rows of [trackIds]: the songs of ONE download, so
  /// Retry under one download leaves another's failures alone. A song of a download the person stopped is left
  /// as it is: it stays counted as one that did not come, and Retry is back after Resume.
  Future<void> retryFailed(Iterable<String> trackIds) async {
    final only = trackIds.toSet();
    if (only.isEmpty) return;
    final stopped = await _repo.heldTrackIds();
    final failed = await _repo.rowsInState(DownloadState.failed);
    var any = false;
    for (final row in failed) {
      if (!only.contains(row.trackId)) continue;
      if (stopped.contains(row.trackId)) continue;
      await _repo.markQueued(row.trackId);
      any = true;
    }
    if (any) await reconcile();
  }

  @visibleForTesting
  Set<String> get debugInFlight => Set.unmodifiable(_inFlight);

  @visibleForTesting
  Map<String, int> get debugStoppedAttempts =>
      Map.unmodifiable(_stoppedAttempts);
}
