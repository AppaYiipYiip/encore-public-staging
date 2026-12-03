import 'dart:async';

import '../core/logger.dart';
import '../core/result.dart';
import '../data/db/app_database.dart';
import '../data/encore/encore_api.dart';
import '../data/encore/encore_live.dart';
import '../data/encore/encore_models.dart';
import '../data/sync/sync_state_store.dart';
import '../features/player/playback_facade.dart';
import '../playback/queue_model.dart';

/// The revision the phone has incorporated for one server. It is separate from
/// the local player snapshot: the snapshot must still work without a network.
abstract interface class PlaybackRevisionStore {
  Future<PlaybackStoredState> load();
  Future<void> save(PlaybackStoredState state);
}

/// The revision seen by this phone and the age of a local snapshot that has
/// not reached the server yet. The queue itself remains the player's normal
/// offline state; this small marker makes a restart/reconnect settle it.
class PlaybackStoredState {
  const PlaybackStoredState({required this.revision, this.pendingAtMs});

  final int revision;
  final int? pendingAtMs;
}

class DbPlaybackRevisionStore implements PlaybackRevisionStore {
  DbPlaybackRevisionStore(SyncStateStore store) : _store = store;

  static const key = 'playback.remoteRevision';
  static const pendingKey = 'playback.pendingAtMs';
  final SyncStateStore _store;

  @override
  Future<PlaybackStoredState> load() async => PlaybackStoredState(
        revision: await _store.getInt(key) ?? 0,
        pendingAtMs: await _store.getInt(pendingKey),
      );

  @override
  Future<void> save(PlaybackStoredState state) async {
    await _store.setInt(key, state.revision);
    await _store.setInt(pendingKey, state.pendingAtMs);
  }
}

/// In-memory revision store for the playback-sync tests.
class MemoryPlaybackRevisionStore implements PlaybackRevisionStore {
  int value;
  int? pendingAtMs;

  MemoryPlaybackRevisionStore([this.value = 0, this.pendingAtMs]);

  @override
  Future<PlaybackStoredState> load() async =>
      PlaybackStoredState(revision: value, pendingAtMs: pendingAtMs);

  @override
  Future<void> save(PlaybackStoredState state) async {
    value = state.revision;
    pendingAtMs = state.pendingAtMs;
  }
}

/// Mirrors the small, shared playback snapshot of an Encore server.
///
/// It is a layer beside the player, not part of it: it observes local actions,
/// uses the live channel only to become quicker, and can be disabled when a
/// later Jam owns playback. The player remains fully usable offline.
class PlaybackSync {
  PlaybackSync({
    required PlaybackFacade player,
    required EncoreApi? Function() api,
    required Stream<LiveEvent>? Function() liveEvents,
    required Future<Map<String, TrackRow>> Function(List<String> ids)
        lookupTracks,
    required Future<void> Function(EncoreRef ref) ingest,
    required PlaybackRevisionStore revisions,
    this.heartbeat = const Duration(seconds: 15),
    Timer Function(Duration, void Function()) timer = Timer.new,
    bool Function() suspended = _notSuspended,
    int Function() nowMs = _systemNowMs,
  })  : _player = player,
        _api = api,
        _liveEvents = liveEvents,
        _lookupTracks = lookupTracks,
        _ingest = ingest,
        _revisions = revisions,
        _timer = timer,
        _suspended = suspended,
        _nowMs = nowMs;

  static bool _notSuspended() => false;
  static int _systemNowMs() => DateTime.now().millisecondsSinceEpoch;

  final PlaybackFacade _player;
  final EncoreApi? Function() _api;
  final Stream<LiveEvent>? Function() _liveEvents;
  final Future<Map<String, TrackRow>> Function(List<String> ids) _lookupTracks;
  final Future<void> Function(EncoreRef ref) _ingest;
  final PlaybackRevisionStore _revisions;
  final Timer Function(Duration, void Function()) _timer;
  final bool Function() _suspended;
  final int Function() _nowMs;

  /// The only regular network work: while audio is actually playing, one
  /// compact write every fifteen seconds. Paused phones hold no timer.
  final Duration heartbeat;

  final List<StreamSubscription<Object?>> _subscriptions = [];
  StreamSubscription<LiveEvent>? _liveSubscription;
  Timer? _heartbeat;
  bool _started = false;
  bool _disposed = false;
  bool _applyingRemote = false;
  bool _writing = false;
  Future<void>? _refreshing;

  /// Reads and writes of the shared state take turns. A read that overtook this
  /// phone's own unanswered write (its own live frame, the app coming back to
  /// the front) took that write for another device's newer state, and the
  /// heartbeat stopped for the rest of the listening session.
  Future<void>? _turn;
  bool _writeQueued = false;

  /// What the last write handed to the server: one the server stored but whose
  /// answer was lost (Wi-Fi to mobile data) comes back looking like news.
  EncorePlaybackState? _sent;
  EncorePlaybackState? _pending;
  int? _pendingAtMs;
  bool _needsLocalAction = false;
  PlaybackSnapshot? _lastSnapshot;
  Duration _position = Duration.zero;
  List<String> _lastQueueIds = const [];
  int _lastQueueIndex = -1;
  int _revision = 0;
  List<String> _confirmedQueueIds = const [];
  Future<void> _storeWrites = Future.value();
  bool _wasSuspended = false;
  bool _settlingAfterJam = false;

  Future<void> start() async {
    if (_started || _disposed) return;
    final stored = await _revisions.load();
    _revision = stored.revision;
    _pendingAtMs = stored.pendingAtMs;
    if (_disposed) return;
    _wasSuspended = _suspended();
    _started = true;
    _lastSnapshot = _player.snapshot;
    _position = _lastSnapshot!.position;
    _rememberQueue(_player.queue);
    _subscriptions
      ..add(_player.snapshots.listen(_onSnapshot))
      // Position ticks are kept locally. They do not write by themselves: the
      // heartbeat is the one bounded, fifteen-second network cost.
      ..add(_player.positionStream.listen((position) => _position = position))
      ..add(_player.queueStream.listen(_onQueue))
      ..add(_player.stateChanges.listen((change) {
        if (change == PlaybackStateChange.seeked && !_applyingRemote) {
          _requestWrite(localAction: true);
        }
      }));
    _followPlaying(_lastSnapshot!);
    await onSessionChanged();
    await refresh();
  }

  /// The current session may have changed from a plain music server to Encore,
  /// or back to another profile. The subscription is never an authority: a
  /// missed frame is repaired by [refresh].
  Future<void> onSessionChanged() async {
    await _liveSubscription?.cancel();
    _liveSubscription = null;
    if (_disposed || !_started) return;
    if (_api() == null) {
      _followPlaying(_player.snapshot);
      return;
    }
    _followPlaying(_player.snapshot);
    // The first Encore session often arrives just after [start]. A refresh
    // here makes that delayed cold start equivalent to one already signed in.
    unawaited(refresh());
    final events = _liveEvents();
    if (events == null) return;
    _liveSubscription = events.listen((event) {
      if (event.type == 'hello') {
        // A reconnect is the boundary where a retained offline write must be
        // compared before any remote state is allowed into the player.
        unawaited(refresh());
      } else if (event.type == 'playback.changed') {
        _onPlaybackChanged(event);
      }
    });
  }

  /// Called by the Jam wiring as it starts and ends. The raw engine remains
  /// observable, but while a Jam owns it no ordinary resume state may move in
  /// either direction. Ending a Jam forces a settle even if the server's
  /// revision did not move while the Jam was active.
  void onSuspensionChanged() {
    final suspended = _suspended();
    if (suspended) {
      _wasSuspended = true;
      _settlingAfterJam = false;
      _followPlaying(_player.snapshot);
      return;
    }
    if (!_wasSuspended) {
      _followPlaying(_player.snapshot);
      return;
    }
    _wasSuspended = false;
    _settlingAfterJam = true;
    _followPlaying(_player.snapshot);
    unawaited(refresh(force: true));
  }

  /// Called on cold start and whenever the app returns to the foreground.
  /// Failure is deliberately quiet: local playback remains exactly as it was.
  Future<void> refresh({bool force = false}) {
    if (!_started || _disposed || _suspended() || _api() == null) {
      return Future.value();
    }
    final running = _refreshing;
    if (running != null) {
      return force ? running.then((_) => refresh(force: true)) : running;
    }
    final future = _inTurn(() => _refreshNow(force: force))
        .whenComplete(() => _refreshing = null);
    _refreshing = future;
    return future;
  }

  /// One exchange with the server at a time, in the order asked. A step that
  /// fails never stops the ones behind it. A step must not wait for another
  /// turn: it calls the unqueued methods.
  Future<void> _inTurn(Future<void> Function() step) {
    final before = _turn;
    final done = Completer<void>();
    _turn = done.future;
    Future<void> run() async {
      try {
        if (before != null) await before;
        if (!_disposed) await step();
      } on Object catch (error) {
        Log.warn('playback-sync', 'a playback state step failed', error);
      } finally {
        if (identical(_turn, done.future)) _turn = null;
        done.complete();
      }
    }

    unawaited(run());
    return done.future;
  }

  /// At most one write waits for its turn: it sends whatever is newest then.
  void _queueWrite() {
    if (_writeQueued) return;
    _writeQueued = true;
    unawaited(_inTurn(() {
      _writeQueued = false;
      return _writePending();
    }));
  }

  Future<void> _refreshNow({required bool force}) async {
    try {
      final api = _api();
      if (api == null || _suspended()) return;
      final result = await api.playback();
      final remote = result.valueOrNull;
      if (remote == null) {
        _logQuiet('reading playback state', result.failureOrNull);
        return;
      }
      await _receiveRemote(remote, api, force: force);
    } on Object catch (error) {
      Log.warn('playback-sync', 'reading playback state failed', error);
    }
  }

  void _onPlaybackChanged(LiveEvent event) {
    if (_disposed || _suspended()) return;
    final state = event.data['state'];
    if (_api() == null || state is! Map) {
      unawaited(refresh());
      return;
    }
    final remote = EncorePlaybackState.fromJson(state.cast<String, dynamic>());
    // Judged in its turn: by then this phone's own write is answered, and its
    // own frame is old news.
    unawaited(_inTurn(() async {
      final api = _api();
      if (api == null || _suspended()) return;
      // An unsent local snapshot needs the GET response's server clock to
      // settle fairly. Otherwise the event already carries the newer state: do
      // not make an idle device fetch it just to replace its paused position.
      if (_pendingAtMs != null) {
        await _refreshNow(force: false);
      } else if (remote.rev > _revision) {
        await _receiveRemote(remote, api);
      }
    }));
  }

  Future<void> _receiveRemote(
    EncorePlaybackState remote,
    EncoreApi api, {
    bool force = false,
  }) async {
    if (_disposed || _suspended()) return;
    if (!_settlingAfterJam && remote.rev > _revision && _isWhatWeSent(remote)) {
      // The server holds what this phone said and the answer never arrived:
      // there is nothing to settle, only its revision to take.
      _confirmedQueueIds = List<String>.of(remote.queue);
      await _remember(remote.rev);
      _needsLocalAction = false;
      if (identical(_pending, _sent)) {
        _clearPending();
      } else if (!_writing) {
        await _writePending();
      }
      return;
    }
    if (_pendingAtMs != null) {
      // This is the server state against which a retained local snapshot is
      // about to be retried, so it is the queue the next PUT may omit.
      _confirmedQueueIds = List<String>.of(remote.queue);
      final local = _fromPlayer();
      // A marker with nothing on the player (the saved queue was unreadable, or emptied) has nothing to send: it must never empty the server's state.
      final haveLocal = local.ref != null || local.queue.isNotEmpty;
      if (haveLocal && _localPendingIsNewer(remote)) {
        await _remember(remote.rev);
        _needsLocalAction = false;
        _pending = local;
        if (!_writing) await _writePending();
        return;
      }
      // A server without its clock is intentionally conservative: CF-41 says
      // it wins, rather than comparing timestamps from unrelated clocks.
      _clearPending();
      force = true;
    }
    if (!force && remote.rev <= _revision) return;
    // Do not let a delayed live frame make an older queue look confirmed:
    // that would make the next heartbeat send an otherwise unchanged queue.
    _confirmedQueueIds = List<String>.of(remote.queue);

    // Someone is already hearing music on this phone. A read must never cut
    // across that listening session; its next explicit local action uses the
    // newer revision instead of sending a stale write.
    final settlingAfterJam = _settlingAfterJam;
    if (_player.snapshot.isPlaying && !settlingAfterJam) {
      await _remember(remote.rev, persist: false);
      _needsLocalAction = true;
      return;
    }
    final applied = await _applyRemote(
      remote,
      api,
      allowWhilePlaying: settlingAfterJam,
    );
    if (applied) {
      _settlingAfterJam = false;
      _needsLocalAction = false;
      await _remember(remote.rev);
    } else if (_player.snapshot.isPlaying && !settlingAfterJam) {
      await _remember(remote.rev, persist: false);
      _needsLocalAction = true;
    }
  }

  bool _isWhatWeSent(EncorePlaybackState remote) {
    final sent = _sent;
    return sent != null &&
        remote.ref == sent.ref &&
        remote.positionMs == sent.positionMs &&
        remote.index == sent.index &&
        remote.context == sent.context &&
        remote.shuffle == sent.shuffle &&
        remote.repeat == sent.repeat &&
        _sameIdLists(remote.queue, sent.queue);
  }

  bool _localPendingIsNewer(EncorePlaybackState remote) {
    final localAt = _pendingAtMs;
    final serverTime = remote.serverTime;
    if (localAt == null || serverTime == null) return false;
    final localAge = (_nowMs() - localAt).clamp(0, 1 << 53).toInt();
    final serverAge = (serverTime - remote.updatedAt).clamp(0, 1 << 53).toInt();
    return localAge < serverAge;
  }

  void _onSnapshot(PlaybackSnapshot snapshot) {
    final previous = _lastSnapshot;
    _lastSnapshot = snapshot;
    _position = snapshot.position;
    _followPlaying(snapshot);
    if (_settlingAfterJam) {
      if (!_applyingRemote && !snapshot.isPlaying) {
        unawaited(refresh(force: true));
      }
      return;
    }
    if (_applyingRemote || previous == null) return;
    final trackChanged = previous.track?.id != snapshot.track?.id;
    final paused = previous.isPlaying && !snapshot.isPlaying;
    if (trackChanged || paused) _requestWrite(localAction: true);
  }

  void _onQueue(QueueSnapshot queue) {
    final changed = _lastQueueIndex != queue.currentIndex ||
        !_sameIds(_lastQueueIds, queue.items);
    _rememberQueue(queue);
    // A restore emits its queue update after [restorePausedQueue] completes.
    // Remembering its shape above makes that asynchronous echo a no-op rather
    // than immediately overwriting the newer remote state we just accepted.
    if (changed && !_applyingRemote) _requestWrite(localAction: true);
  }

  void _rememberQueue(QueueSnapshot queue) {
    _lastQueueIds = [for (final item in queue.items) item.id];
    _lastQueueIndex = queue.currentIndex;
  }

  bool _sameIds(List<String> previous, List<QueueItem> next) {
    if (previous.length != next.length) return false;
    for (var i = 0; i < previous.length; i++) {
      if (previous[i] != next[i].id) return false;
    }
    return true;
  }

  bool _sameIdLists(List<String> first, List<String> second) {
    if (first.length != second.length) return false;
    for (var i = 0; i < first.length; i++) {
      if (first[i] != second[i]) return false;
    }
    return true;
  }

  void _followPlaying(PlaybackSnapshot snapshot) {
    if (!_suspended() &&
        !_settlingAfterJam &&
        _api() != null &&
        snapshot.isPlaying &&
        snapshot.track != null) {
      _heartbeat ??= _timer(heartbeat, _heartbeatTick);
      return;
    }
    _heartbeat?.cancel();
    _heartbeat = null;
  }

  void _heartbeatTick() {
    _heartbeat = null;
    if (_disposed ||
        _suspended() ||
        _settlingAfterJam ||
        _api() == null ||
        !_player.snapshot.isPlaying) {
      return;
    }
    _requestWrite();
    _heartbeat = _timer(heartbeat, _heartbeatTick);
  }

  void _requestWrite({bool localAction = false}) {
    if (!_started ||
        _disposed ||
        _suspended() ||
        _settlingAfterJam ||
        _api() == null) {
      return;
    }
    // A newer device state arrived while this phone was already playing. It
    // must not be replaced by a periodic report of this older listening
    // session. A pause, seek, queue edit or track change is a fresh local
    // decision and may deliberately take over the shared snapshot instead.
    if (_needsLocalAction && !localAction) return;
    final state = _fromPlayer();
    // A fresh install with no queue must not create a server row just because
    // the sync layer started.
    if (state.ref == null && state.queue.isEmpty) return;
    _pending = state;
    _pendingAtMs = _nowMs();
    unawaited(_saveStored());
    _queueWrite();
  }

  EncorePlaybackState _fromPlayer() {
    final snapshot = _player.snapshot;
    final queue = _player.queue;
    return EncorePlaybackState(
      ref: snapshot.track?.id,
      positionMs: _position.inMilliseconds.clamp(0, 1 << 53).toInt(),
      queue: [for (final item in queue.items) item.id],
      index: queue.currentIndex < 0 ? 0 : queue.currentIndex,
      context: snapshot.sourceId,
      shuffle: snapshot.shuffle,
      repeat: snapshot.repeat.name,
      // This slice shares a resume bookmark, not the active-device lease.
      // The current server treats `playing: true` as taking that lease; P2-09
      // will do so explicitly with `/playback/claim` and handle the other
      // device's takeover event. P2-08 must never trigger it as a side effect
      // of its periodic position report.
      playing: false,
      activeDevice: null,
      rev: _revision,
      updatedAt: 0,
    );
  }

  Future<void> _writePending() async {
    _writing = true;
    try {
      while (!_disposed) {
        if (_suspended()) return;
        final pending = _pending;
        if (pending == null) return;
        final api = _api();
        if (api == null) return;
        _sent = pending;
        final result = await api.putPlayback(
          pending.withRevision(_revision),
          includeQueue: !_sameIdLists(pending.queue, _confirmedQueueIds),
        );
        final write = result.valueOrNull;
        if (write == null) {
          _logQuiet('saving playback state', result.failureOrNull);
          return;
        }
        _confirmedQueueIds = List<String>.of(write.state.queue);
        if (!write.conflicted) {
          await _remember(write.state.rev);
          _needsLocalAction = false;
          if (identical(_pending, pending)) _clearPending();
          continue;
        }
        await _receiveRemote(write.state, api, force: true);
      }
    } finally {
      _writing = false;
    }
  }

  Future<bool> _applyRemote(
    EncorePlaybackState state,
    EncoreApi api, {
    bool allowWhilePlaying = false,
  }) async {
    if (_disposed ||
        _suspended() ||
        (_player.snapshot.isPlaying && !allowWhilePlaying)) {
      return false;
    }
    final ids = List<String>.of(state.queue);
    var index = state.index;
    final ref = state.ref;
    if (ref != null && !ids.contains(ref)) {
      ids.insert(0, ref);
      index = 0;
    }
    // The other device has nothing to show (its queue was cleared, or never filled): that is no reason to empty this phone's.
    if (ref == null) return true;

    if (_samePausedShape(state, ids, index)) {
      return _movePausedPosition(state);
    }

    var tracks = await _lookupTracks(ids);
    final missing = [
      for (final id in ids)
        if (!tracks.containsKey(id)) id,
    ];
    if (missing.isNotEmpty) {
      // A current server names an entire long queue in bounded batches before
      // it is shown. A pre-route server returns an error, then keeps the
      // original single-current-song read below.
      for (var offset = 0; offset < missing.length; offset += 100) {
        final batch = missing.sublist(
          offset,
          offset + 100 > missing.length ? missing.length : offset + 100,
        );
        final lookedUp = await api.lookupRefs(batch);
        final refs = lookedUp.valueOrNull;
        if (refs == null) {
          _logQuiet('reading saved queue', lookedUp.failureOrNull);
          break;
        }
        try {
          for (final entry in refs.values) {
            await _ingest(entry);
          }
        } on Object catch (error) {
          Log.warn(
            'playback-sync',
            'could not save the saved queue locally',
            error,
          );
          break;
        }
        tracks = await _lookupTracks(ids);
      }
    }
    EncoreRef? currentRef;
    if (!tracks.containsKey(ref)) {
      final result = await api.ref(ref);
      currentRef = result.valueOrNull;
      if (currentRef == null) {
        _logQuiet('reading the saved song', result.failureOrNull);
        return false;
      }
      try {
        await _ingest(currentRef);
        tracks = await _lookupTracks(ids);
      } on Object catch (error) {
        Log.warn(
            'playback-sync', 'could not save the saved song locally', error);
      }
    }
    if (_disposed ||
        _suspended() ||
        (_player.snapshot.isPlaying && !allowWhilePlaying)) {
      return false;
    }

    final items = <QueueItem>[];
    for (var i = 0; i < ids.length; i++) {
      final id = ids[i];
      final track = tracks[id];
      if (track != null) {
        items.add(QueueItem.fromTrack(track, uid: i + 1));
        continue;
      }
      if (id == ref && currentRef != null) {
        items.add(_itemFromRef(currentRef, uid: i + 1));
        continue;
      }
      // The API intentionally sends queue ids, not hundreds of song records.
      // Keep unknown entries as lightweight refs; their audio is still only
      // resolved after Play, and a later library pull fills in their names.
      items
          .add(QueueItem(uid: i + 1, id: id, title: 'A song', remoteRef: true));
    }
    return _replacePaused(items, state, currentIndex: index);
  }

  bool _samePausedShape(
    EncorePlaybackState state,
    List<String> ids,
    int index,
  ) {
    final snapshot = _player.snapshot;
    final queue = _player.queue;
    return !snapshot.isPlaying &&
        snapshot.track?.id == state.ref &&
        _sameIds(ids, queue.items) &&
        queue.currentIndex == index &&
        snapshot.shuffle == state.shuffle &&
        snapshot.repeat.name == state.repeat &&
        snapshot.sourceId == state.context;
  }

  Future<bool> _movePausedPosition(EncorePlaybackState state) async {
    if (_disposed || _suspended()) return false;
    _applyingRemote = true;
    try {
      await _player.setPausedPosition(Duration(milliseconds: state.positionMs));
      _lastSnapshot = _player.snapshot;
      _position = _lastSnapshot!.position;
      return true;
    } on Object catch (error) {
      Log.warn('playback-sync', 'could not move the saved playhead', error);
      return false;
    } finally {
      _applyingRemote = false;
    }
  }

  QueueItem _itemFromRef(EncoreRef ref, {required int uid}) => QueueItem(
        uid: uid,
        id: ref.id,
        title: ref.title.isEmpty ? 'A song' : ref.title,
        artist: ref.artist.isEmpty ? null : ref.artist,
        album: ref.album,
        durationSec: ref.durationSec,
        remoteRef: true,
      );

  Future<bool> _replacePaused(
    List<QueueItem> items,
    EncorePlaybackState state, {
    required int currentIndex,
  }) async {
    if (_disposed || _suspended()) return false;
    _applyingRemote = true;
    try {
      await _player.restorePausedQueue(items,
          currentIndex: currentIndex,
          position: Duration(milliseconds: state.positionMs),
          shuffle: state.shuffle,
          repeat: switch (state.repeat) {
            'all' => RepeatKind.all,
            'one' => RepeatKind.one,
            _ => RepeatKind.off,
          },
          context: state.context);
      _lastSnapshot = _player.snapshot;
      _position = _lastSnapshot!.position;
      _rememberQueue(_player.queue);
      return true;
    } on Object catch (error) {
      Log.warn(
          'playback-sync', 'could not show the saved playback state', error);
      return false;
    } finally {
      _applyingRemote = false;
    }
  }

  /// [persist] false: the revision is known for the next write of this run, but a restart still sees the newer state as not yet shown on this phone.
  Future<void> _remember(int revision, {bool persist = true}) async {
    _revision = revision;
    if (!persist) return;
    await _saveStored();
  }

  void _clearPending() {
    _pending = null;
    _pendingAtMs = null;
    unawaited(_saveStored());
  }

  /// Serialising writes prevents a successful request from clearing its marker
  /// before an earlier asynchronous save has recorded it.
  Future<void> _saveStored() {
    final state = PlaybackStoredState(
      revision: _revision,
      pendingAtMs: _pendingAtMs,
    );
    _storeWrites = _storeWrites.then((_) async {
      try {
        await _revisions.save(state);
      } on Object catch (error) {
        Log.warn(
          'playback-sync',
          'could not save playback sync state',
          error,
        );
      }
    });
    return _storeWrites;
  }

  void _logQuiet(String action, AppFailure? failure) {
    if (failure != null) {
      Log.debug('playback-sync', '$action failed: ${failure.runtimeType}');
    }
  }

  Future<void> dispose() async {
    _disposed = true;
    _heartbeat?.cancel();
    await _liveSubscription?.cancel();
    for (final subscription in _subscriptions) {
      await subscription.cancel();
    }
  }
}
