/// Keeping in step with a Jam (docs/tasks/P4-full-feature-set.md "Staying in step"): the server's clock estimated from round trips on the live
/// channel, and what a player should do when it is early or late. The estimator and the drift rules came from the old session package.
library;

import 'dart:async';
import 'dart:math' as math;

import 'package:meta/meta.dart';

import 'jam_models.dart';

/// One question to the server's clock: asked at local time [sentMs], answered at local time [receivedMs], the server said [serverMs].
@immutable
class ClockSample {
  const ClockSample({
    required this.sentMs,
    required this.receivedMs,
    required this.serverMs,
  });

  final int sentMs;
  final int receivedMs;
  final int serverMs;

  int get roundTripMs => receivedMs - sentMs;

  /// "server time = local time + offset", assuming the answer took half the trip.
  int get offsetMs => serverMs + roundTripMs ~/ 2 - receivedMs;
}

/// Keeps the last few samples and answers "what time is it at the server?": the median of the offsets, after dropping samples whose round
/// trip is much slower than the best one (a slow trip is usually an uneven trip, which is what makes the half-trip assumption wrong).
class ClockEstimator {
  ClockEstimator({this.window = 5, this.minSamples = 3});

  final int window;
  final int minSamples;
  final List<ClockSample> _samples = [];

  int get sampleCount => _samples.length;

  /// Enough samples to trust the estimate.
  bool get isReady => _samples.length >= minSamples;

  void add(ClockSample sample) {
    if (sample.roundTripMs < 0) return;
    _samples.add(sample);
    if (_samples.length > window) _samples.removeAt(0);
  }

  void reset() => _samples.clear();

  int get offsetMs {
    if (_samples.isEmpty) return 0;
    var best = _samples.first.roundTripMs;
    for (final s in _samples) {
      if (s.roundTripMs < best) best = s.roundTripMs;
    }
    final limit = best * 2 + 20;
    final kept = [
      for (final s in _samples)
        if (s.roundTripMs <= limit) s.offsetMs
    ]..sort();
    return kept[kept.length ~/ 2];
  }

  int serverNow(int localNowMs) => localNowMs + offsetMs;
}

/// The clock of one Jam over the live channel. Local time is a MONOTONIC clock (a person changing the phone's time moves nothing). A
/// monotonic clock stands still while the phone sleeps, so when the wall clock has moved by another amount the samples are thrown away and
/// taken again.
class JamClockSync {
  JamClockSync({
    required bool Function(Map<String, Object?> message) send,
    int Function()? monotonicMs,
    int Function()? wallMs,
    Timer Function(Duration, void Function())? timerFactory,
    this.quickSamples = 5,
    this.quickEvery = const Duration(milliseconds: 300),
    this.every = const Duration(seconds: 10),
    this.jumpMs = 1000,
  })  : _send = send,
        _mono = monotonicMs ?? _stopwatch(),
        _wall = wallMs ?? (() => DateTime.now().millisecondsSinceEpoch),
        _timer = timerFactory ?? ((d, cb) => Timer(d, cb));

  static int Function() _stopwatch() {
    final watch = Stopwatch()..start();
    return () => watch.elapsedMilliseconds;
  }

  final bool Function(Map<String, Object?>) _send;
  final int Function() _mono;
  final int Function() _wall;
  final Timer Function(Duration, void Function()) _timer;

  final int quickSamples;
  final Duration quickEvery;
  final Duration every;
  final int jumpMs;

  final ClockEstimator _estimator = ClockEstimator();

  /// The last estimate that could be trusted, and how far apart the two clocks stood then: what the time is told by while the samples are
  /// taken again (a reconnect empties them). Sound never starts by it ([isReady]).
  ({int offsetMs, int wallAhead})? _kept;
  final Set<int> _asked = {};
  final List<Completer<bool>> _waiting = [];
  Timer? _quick;
  Timer? _slow;
  int? _wallAhead;
  int _lastT0 = -1;
  int _quickLeft = 0;
  bool _running = false;

  /// While the Jam plays, one sample every [every]; paused, none (what a pause needs is known).
  bool playing = false;

  bool get isRunning => _running;

  /// Three samples or more since the last start or jump: sound may begin.
  bool get isReady {
    _noticeJump();
    return _estimator.isReady;
  }

  /// The server's time now, as well as it is known: by the samples; while they are taken again, by the last estimate if the two clocks have
  /// not parted since; knowing nothing of the server, by this phone's wall clock (never by the monotonic one, which counts from the start).
  int serverNow() {
    _noticeJump();
    if (!_estimator.isReady) {
      final kept = _kept;
      if (kept != null &&
          ((_wall() - _mono()) - kept.wallAhead).abs() <= jumpMs) {
        return _mono() + kept.offsetMs;
      }
      if (_estimator.sampleCount == 0) return _wall();
    }
    return _estimator.serverNow(_mono());
  }

  /// Starts (or starts again, after a reconnect): the old samples are thrown away.
  void start() {
    _running = true;
    _fresh();
    _slow?.cancel();
    _tick();
  }

  void stop() {
    _running = false;
    _quick?.cancel();
    _slow?.cancel();
    _asked.clear();
    _estimator.reset();
    _kept = null; // the next Jam may be on another server
    _settle(false);
  }

  /// Completes with `true` as soon as sound may begin, `false` when it has not by then.
  Future<bool> whenReady(Duration within) {
    if (isReady) return Future.value(true);
    final done = Completer<bool>();
    _waiting.add(done);
    final limit = _timer(within, () {
      if (_waiting.remove(done) && !done.isCompleted) done.complete(false);
    });
    return done.future.whenComplete(limit.cancel);
  }

  /// An answer from the server.
  void onFrame(JamClockFrame frame) {
    if (!_asked.remove(frame.t0)) return; // asked before the last start or jump
    if (_noticeJump()) return;
    _estimator.add(ClockSample(
        sentMs: frame.t0, receivedMs: _mono(), serverMs: frame.serverMs));
    if (_estimator.isReady) {
      _kept = (offsetMs: _estimator.offsetMs, wallAhead: _wall() - _mono());
      _settle(true);
    }
  }

  void _settle(bool ready) {
    final waiting = [..._waiting];
    _waiting.clear();
    for (final w in waiting) {
      if (!w.isCompleted) w.complete(ready);
    }
  }

  void _fresh() {
    _asked.clear();
    _estimator.reset();
    _wallAhead = _wall() - _mono();
    _quickLeft = quickSamples;
    _quick?.cancel();
    _ask();
  }

  /// `true` when the two clocks have parted (a sleep, or the time was set): everything is taken again.
  bool _noticeJump() {
    final before = _wallAhead;
    if (!_running || before == null) return false;
    if (((_wall() - _mono()) - before).abs() <= jumpMs) return false;
    _fresh();
    return true;
  }

  void _ask() {
    if (!_running) return;
    final t0 = _lastT0 = math.max(_mono(), _lastT0 + 1);
    _asked.add(t0);
    if (_asked.length > 16) _asked.remove(_asked.first);
    _send({'type': 'jam.clock', 't0': t0});
    if (_quickLeft > 0) _quickLeft--;
    if (_quickLeft > 0) _quick = _timer(quickEvery, _ask);
  }

  void _tick() {
    _slow = _timer(every, () {
      if (!_running) return;
      if (!_noticeJump() && (playing || !_estimator.isReady)) _ask();
      _tick();
    });
  }
}

/// What the player should do about being early or late.
@immutable
sealed class DriftAction {
  const DriftAction();
}

/// Close enough; leave it.
class Hold extends DriftAction {
  const Hold();
}

/// Far off: jump to [targetMs].
class SeekTo extends DriftAction {
  const SeekTo(this.targetMs);
  final int targetMs;
}

/// Slightly off: play at [speed] (1.0 = normal) until it catches up.
class SetSpeed extends DriftAction {
  const SetSpeed(this.speed);
  final double speed;
}

/// Decides, every couple of seconds, how to bring a player back to the Jam's position without an audible jump.
class DriftController {
  const DriftController({
    this.seekAboveMs = 250,
    this.nudgeAboveMs = 40,
    this.settleBelowMs = 15,
    this.maxNudge = 0.02,
  });

  /// More than this off: seek.
  final int seekAboveMs;

  /// More than this off: change speed a little.
  final int nudgeAboveMs;

  /// Back within this: return to normal speed.
  final int settleBelowMs;

  /// The largest speed change, as a fraction (0.02 = 2 %).
  final double maxNudge;

  /// [playerMs] is where the player is, [targetMs] where the Jam says it should be, [speed] what the player is doing now. A device that
  /// cannot change its speed ([nudge] false) only seeks.
  DriftAction decide({
    required int playerMs,
    required int targetMs,
    required double speed,
    bool nudge = true,
  }) {
    final error = playerMs - targetMs; // positive: the player is ahead
    final size = error.abs();
    if (size > seekAboveMs) return SeekTo(targetMs);
    if (!nudge) return const Hold();
    if (size > nudgeAboveMs) {
      final change = math.min(maxNudge, size / 5000);
      final next = error > 0 ? 1.0 - change : 1.0 + change;
      return (next - speed).abs() < 0.0005 ? const Hold() : SetSpeed(next);
    }
    if (size < settleBelowMs && (speed - 1.0).abs() > 0.0005) {
      return const SetSpeed(1.0);
    }
    return const Hold();
  }
}
