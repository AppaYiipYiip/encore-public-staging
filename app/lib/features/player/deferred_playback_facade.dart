import 'dart:async';

import 'package:flutter/foundation.dart' show immutable;

import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../playback/queue_model.dart';
import 'playback_facade.dart';

/// Starts the player: one call is one try at building the audio engine and
/// all it needs. Called again for a retry, it must start over from nothing
/// (the engine provider's cached failure is dropped by whoever owns it).
typedef PlaybackStart = Future<PlaybackFacade> Function();

/// A player that did not start, kept as a state and not as a one-off message
/// (REQ-PLR-01, 02): how many tries were made, the last error, and when.
@immutable
class PlaybackStartFailure {
  const PlaybackStartFailure({
    required this.attempts,
    required this.error,
    required this.stackTrace,
    required this.at,
  });

  final int attempts;
  final Object error;
  final StackTrace stackTrace;
  final DateTime at;

  @override
  String toString() => 'PlaybackStartFailure after $attempts tries: $error';
}

/// Lets the UI start immediately while the audio engine initialises in the
/// background (startup budget, R-03/R-07): state is "idle" until the inner
/// facade is ready; commands wait for it.
///
/// A start that fails is tried again ([maxAttempts] times, [retryDelay]
/// apart). When every try failed, [startFailure] is set - a state the mini
/// player and Now playing show with a Try again - and [retryStart] makes a
/// new try.
///
/// A command pressed while a start runs (the first, or one Try again began)
/// waits for it, and runs on the player that starts. When that start fails,
/// what waited is let go; while the failure stands, a press is let go against
/// the stand-in at once (so a caller that awaits it - signing out waits for
/// `stopAndClear` - never hangs). Neither is ever replayed: a toggle or a skip
/// pressed while nothing answered must not fire all at once after Try again.
///
/// Two things are not presses and are treated apart. The hooks the app hangs
/// on the player ([placeElsewhere], [askBeforePlay], [askBeforeTryingAgain])
/// are kept here and given to whichever player starts, however late. Putting
/// a saved state on this phone ([restorePausedQueue], [setPausedPosition])
/// fails when there is no player, so that nobody records it as done.
class DeferredPlaybackFacade implements PlaybackFacade {
  DeferredPlaybackFacade(
    this._start, {
    this.retryDelay = const Duration(seconds: 1),
    this.maxAttempts = 3,
    this.onTapWaits,
  }) {
    _begin();
  }

  final PlaybackStart _start;
  final Duration retryDelay;
  final int maxAttempts;

  /// Told when a tapped song has to wait for the player: the start can leave out what that tap makes needless.
  final void Function()? onTapWaits;

  /// The player that started, once one did.
  PlaybackFacade? _inner;

  /// One number per start (a try and its retries): a late answer of an older
  /// one is ignored, so it can never attach a second player.
  int _generation = 0;

  /// The start running now (null when none is).
  Future<void>? _attempt;

  PlaybackStartFailure? _failure;

  /// Commands pressed while no player exists wait here, for the start that is
  /// running now (never a no-op that says it worked, and never a replay
  /// after Try again).
  Completer<PlaybackFacade>? _waiting;

  bool _disposed = false;
  PlaceElsewhere? _placeElsewhere;
  AskBeforePlay? _askBeforePlay;
  AskBeforeTryingAgain? _askBeforeTryingAgain;
  final List<StreamSubscription<Object?>> _subs = [];
  PlaybackSnapshot _snapshot = PlaybackSnapshot.idle;
  QueueSnapshot _queue = QueueSnapshot.empty;
  SleepTimerStatus _sleep = SleepTimerStatus.off;
  final StreamController<PlaybackSnapshot> _snapshots =
      StreamController<PlaybackSnapshot>.broadcast();
  final StreamController<QueueSnapshot> _queues =
      StreamController<QueueSnapshot>.broadcast();
  final StreamController<SleepTimerStatus> _sleeps =
      StreamController<SleepTimerStatus>.broadcast();
  final StreamController<Duration> _positions =
      StreamController<Duration>.broadcast();
  final StreamController<PlaybackStateChange> _stateChanges =
      StreamController<PlaybackStateChange>.broadcast();
  final StreamController<PlaybackNotice> _noticeStream =
      StreamController<PlaybackNotice>.broadcast();
  final StreamController<PlaybackStartFailure?> _failures =
      StreamController<PlaybackStartFailure?>.broadcast();

  /// Why the player did not start, or null while it starts, works or retries.
  PlaybackStartFailure? get startFailure => _failure;

  /// Every change of [startFailure], and the value it has now when a listener
  /// arrives late: set when the tries are over, null when a new try begins or
  /// one succeeds.
  Stream<PlaybackStartFailure?> get startFailureChanges =>
      Stream<PlaybackStartFailure?>.multi((controller) {
        // Read and listen in the same turn, so a change between the two is
        // not missed (the failure is a state, and a screen built after it
        // must show it).
        controller.add(_failure);
        final sub = _failures.stream.listen(controller.add,
            onError: controller.addError, onDone: controller.close);
        controller.onCancel = sub.cancel;
      });

  /// The player started: subscribe to it and let the waiting commands run.
  void _attach(PlaybackFacade f) {
    if (_disposed) return;
    _inner = f;
    // Before anything waiting runs on it.
    f
      ..placeElsewhere = _placeElsewhere
      ..askBeforePlay = _askBeforePlay
      ..askBeforeTryingAgain = _askBeforeTryingAgain;
    _snapshot = f.snapshot;
    _queue = f.queue;
    _sleep = f.sleepTimer;
    _subs
      ..add(f.snapshots.listen((s) {
        _snapshot = s;
        if (!_snapshots.isClosed) _snapshots.add(s);
      }))
      ..add(f.queueStream.listen((q) {
        _queue = q;
        if (!_queues.isClosed) _queues.add(q);
      }))
      ..add(f.sleepTimerStream.listen((s) {
        _sleep = s;
        if (!_sleeps.isClosed) _sleeps.add(s);
      }))
      ..add(f.positionStream.listen((p) {
        if (!_positions.isClosed) _positions.add(p);
      }))
      ..add(f.stateChanges.listen((c) {
        if (!_stateChanges.isClosed) _stateChanges.add(c);
      }))
      ..add(f.notices.listen((n) {
        if (!_noticeStream.isClosed) _noticeStream.add(n);
      }));
    if (!_snapshots.isClosed) _snapshots.add(_snapshot);
    if (!_queues.isClosed) _queues.add(_queue);
    if (!_sleeps.isClosed) _sleeps.add(_sleep);
    _releaseWaiting(f);
  }

  /// Lets every waiter finish with [facade]: the player that started, or the
  /// stand-in when no player will come (a failure or closing).
  void _releaseWaiting(PlaybackFacade facade) {
    final waiting = _waiting;
    _waiting = null;
    if (waiting != null && !waiting.isCompleted) waiting.complete(facade);
  }

  void _begin() {
    final generation = ++_generation;
    final attempt = _attempt = _tryStart(generation);
    unawaited(attempt.whenComplete(() {
      if (identical(_attempt, attempt)) _attempt = null;
    }));
  }

  Future<void> _tryStart(int generation) async {
    Object? lastError;
    StackTrace? lastStack;
    for (var attempt = 1; attempt <= maxAttempts; attempt++) {
      if (_disposed || generation != _generation) return;
      final PlaybackFacade started;
      try {
        started = await _start();
      } catch (error, stack) {
        lastError = error;
        lastStack = stack;
        Log.error(
            'playback',
            'the playback engine did not start (try $attempt of $maxAttempts)',
            error,
            stack);
        if (attempt < maxAttempts) {
          if (_disposed || generation != _generation) return;
          await Future<void>.delayed(retryDelay);
        }
        continue;
      }
      if (_disposed || generation != _generation) return;
      _attach(started);
      _setFailure(null);
      return;
    }
    if (_disposed || generation != _generation) return;
    _setFailure(PlaybackStartFailure(
      attempts: maxAttempts,
      error: lastError!,
      stackTrace: lastStack!,
      at: DateTime.now(),
    ));
    // Nothing will run these now, and a later Try again must not run them
    // either: a press made while the player was down is not replayed.
    _releaseWaiting(NoopPlaybackFacade());
  }

  void _setFailure(PlaybackStartFailure? failure) {
    if (identical(_failure, failure)) return;
    _failure = failure;
    if (!_failures.isClosed) _failures.add(failure);
    if (failure != null && !_noticeStream.isClosed) {
      // The state is on the player itself; this one message is for a person
      // who is on another screen and sees no mini player.
      _noticeStream.add(const PlaybackNotice(
        'The player did not start. Nothing was lost; tap Try again in the player.',
        isError: true,
      ));
    }
  }

  /// A new try after a failure, or the one already running (a second press
  /// never starts a second engine).
  Future<void> retryStart() {
    // A failure is set only by the end of the attempt that made it: even if
    // its completion has not been delivered yet, that attempt is over and a
    // press must start a new one.
    if (_failure == null) {
      final running = _attempt;
      if (running != null) return running;
    }
    if (_inner != null) return Future.value();
    _setFailure(null);
    _begin();
    return _attempt!;
  }

  /// The player to run a command on: the one that started, or - while a start
  /// is running - the one that will. While a failure stands there is no wait:
  /// the command is let go against the stand-in, so no caller hangs and no old
  /// press replays after Try again.
  Future<PlaybackFacade> _player() {
    final inner = _inner;
    if (inner != null) return Future.value(inner);
    if (_disposed || _failure != null) {
      return Future.value(NoopPlaybackFacade());
    }
    return (_waiting ??= Completer<PlaybackFacade>()).future;
  }

  /// The player a saved state is put on. With none, it has not happened, and
  /// the caller must hear that (it would otherwise mark the state as shown).
  Future<PlaybackFacade> _playerOrThrow() async {
    await _player();
    final inner = _inner;
    if (inner == null) throw StateError('the player did not start');
    return inner;
  }

  @override
  PlaybackSnapshot get snapshot => _snapshot;

  @override
  Stream<PlaybackSnapshot> get snapshots => _snapshots.stream;

  @override
  Stream<Duration> get positionStream => _positions.stream;

  @override
  Stream<PlaybackStateChange> get stateChanges => _stateChanges.stream;

  @override
  QueueSnapshot get queue => _queue;

  @override
  Stream<QueueSnapshot> get queueStream => _queues.stream;

  @override
  SleepTimerStatus get sleepTimer => _sleep;

  @override
  Stream<SleepTimerStatus> get sleepTimerStream => _sleeps.stream;

  @override
  Stream<PlaybackNotice> get notices => _noticeStream.stream;

  @override
  double get speed => _inner?.speed ?? 1;

  @override
  Future<void> playTracks(
    List<TrackRow> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
    bool shuffle = false,
    bool skipUnavailable = false,
  }) async {
    if (_inner == null) onTapWaits?.call();
    return (await _player()).playTracks(tracks,
        startIndex: startIndex,
        sourceName: sourceName,
        sourceId: sourceId,
        shuffle: shuffle,
        skipUnavailable: skipUnavailable);
  }

  @override
  Future<void> restorePausedQueue(List<QueueItem> items,
          {required int currentIndex,
          required Duration position,
          required bool shuffle,
          required RepeatKind repeat,
          String? context,
          String? sourceName}) async =>
      (await _playerOrThrow()).restorePausedQueue(items,
          currentIndex: currentIndex,
          position: position,
          shuffle: shuffle,
          repeat: repeat,
          context: context,
          sourceName: sourceName);

  @override
  Future<void> setPausedPosition(Duration position) async =>
      (await _playerOrThrow()).setPausedPosition(position);
  @override
  set placeElsewhere(PlaceElsewhere? place) {
    _placeElsewhere = place;
    _inner?.placeElsewhere = place;
  }

  @override
  set askBeforePlay(AskBeforePlay? ask) {
    _askBeforePlay = ask;
    _inner?.askBeforePlay = ask;
  }

  @override
  set askBeforeTryingAgain(AskBeforeTryingAgain? ask) {
    _askBeforeTryingAgain = ask;
    _inner?.askBeforeTryingAgain = ask;
  }

  @override
  bool get startOnItsWay => _inner?.startOnItsWay ?? false;
  @override
  Future<void> loadPaused() async => (await _player()).loadPaused();
  @override
  Future<void> yieldPlayback() async => (await _player()).yieldPlayback();

  @override
  Future<void> togglePlayPause() async => (await _player()).togglePlayPause();
  @override
  Future<void> play() async => (await _player()).play();
  @override
  Future<void> pause() async => (await _player()).pause();
  @override
  Future<void> seek(Duration position) async =>
      (await _player()).seek(position);
  @override
  Future<void> skipNext() async => (await _player()).skipNext();
  @override
  Future<void> skipPrevious() async => (await _player()).skipPrevious();
  // Not futures, so they used to be dropped before the engine was ready, while
  // every other command waited: now they wait too, in order (B13).
  @override
  void toggleShuffle() {
    final inner = _inner;
    if (inner != null) {
      inner.toggleShuffle();
    } else {
      unawaited(_player().then((f) => f.toggleShuffle()));
    }
  }

  @override
  void cycleRepeat() {
    final inner = _inner;
    if (inner != null) {
      inner.cycleRepeat();
    } else {
      unawaited(_player().then((f) => f.cycleRepeat()));
    }
  }

  @override
  void setRepeat(RepeatKind kind) {
    final inner = _inner;
    if (inner != null) {
      inner.setRepeat(kind);
    } else {
      unawaited(_player().then((f) => f.setRepeat(kind)));
    }
  }

  @override
  Future<bool> addToQueue(TrackRow track) async =>
      (await _player()).addToQueue(track);
  @override
  Future<bool> playNext(TrackRow track) async =>
      (await _player()).playNext(track);
  @override
  Future<void> appendToSource(TrackRow track) async =>
      (await _player()).appendToSource(track);
  @override
  Future<void> playStreamed(
    List<StreamedTrack> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
  }) async {
    if (_inner == null) onTapWaits?.call();
    return (await _player()).playStreamed(tracks,
        startIndex: startIndex, sourceName: sourceName, sourceId: sourceId);
  }

  @override
  Future<void> addStreamToQueue(StreamedTrack track) async =>
      (await _player()).addStreamToQueue(track);
  @override
  Future<void> jumpToQueueIndex(int index) async =>
      (await _player()).jumpToQueueIndex(index);
  @override
  Future<void> removeFromQueue(int index) async =>
      (await _player()).removeFromQueue(index);
  @override
  Future<void> moveInQueue(int from, int to) async =>
      (await _player()).moveInQueue(from, to);
  @override
  Future<void> clearUpNext() async => (await _player()).clearUpNext();
  @override
  Future<void> stopAndClear() async => (await _player()).stopAndClear();
  @override
  Future<void> setSleepTimer(Duration? duration) async =>
      (await _player()).setSleepTimer(duration);
  @override
  Future<void> setSleepAtEndOfTrack(bool enabled) async =>
      (await _player()).setSleepAtEndOfTrack(enabled);
  @override
  Future<void> setSpeed(double speed) async =>
      (await _player()).setSpeed(speed);

  Future<void> dispose() async {
    _disposed = true;
    _generation++;
    // After dispose no command can reach a player any more; letting the
    // waiters finish against the stand-in keeps their callers from being held
    // for ever.
    _releaseWaiting(NoopPlaybackFacade());
    for (final s in _subs) {
      await s.cancel();
    }
    await _snapshots.close();
    await _queues.close();
    await _sleeps.close();
    await _positions.close();
    await _stateChanges.close();
    await _noticeStream.close();
    await _failures.close();
  }
}
