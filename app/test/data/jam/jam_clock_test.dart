import 'dart:async';

import 'package:encore/data/jam/jam_clock.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:flutter_test/flutter_test.dart';

class _Manual implements Timer {
  _Manual(this.delay, this.cb);
  final Duration delay;
  final void Function() cb;
  bool cancelled = false;
  bool fired = false;

  @override
  void cancel() => cancelled = true;
  @override
  bool get isActive => !cancelled && !fired;
  @override
  int get tick => 0;
}

void main() {
  late List<int> asked; // the t0 of every question
  late List<_Manual> timers;
  late int mono;
  late int wall;
  late JamClockSync clock;

  setUp(() {
    asked = [];
    timers = [];
    mono = 1000;
    wall = 5000000;
    clock = JamClockSync(
      send: (m) {
        expect(m['type'], 'jam.clock');
        asked.add(m['t0']! as int);
        return true;
      },
      monotonicMs: () => mono,
      wallMs: () => wall,
      timerFactory: (d, cb) {
        final t = _Manual(d, cb);
        timers.add(t);
        return t;
      },
    );
  });

  void passes(int ms) {
    mono += ms;
    wall += ms;
  }

  /// Fires the waiting timers of this delay.
  void fire(Duration delay) {
    for (final t in [...timers]) {
      if (t.isActive && t.delay == delay) {
        t.fired = true;
        t.cb();
      }
    }
  }

  /// The server, [ahead] of this phone's monotonic clock, answers the question [t0] after a round trip of [trip].
  void answers(int t0, {int ahead = 900000, int trip = 20}) {
    passes(trip);
    clock.onFrame(JamClockFrame(t0, mono + ahead - trip ~/ 2));
  }

  test('three answers and sound may begin; the server\'s time follows', () {
    var told = false;
    clock.start();
    clock.whenReady(const Duration(seconds: 5)).then((ok) => told = ok);
    for (var n = 0; n < 3; n++) {
      expect(clock.isReady, isFalse);
      expect(asked, hasLength(n + 1));
      answers(asked.last);
      passes(300);
      fire(clock.quickEvery);
    }
    expect(clock.isReady, isTrue);
    expect(clock.serverNow(), closeTo(mono + 900000, 10));
    return Future<void>.delayed(Duration.zero, () => expect(told, isTrue));
  });

  test('an answer to a question it did not ask changes nothing', () {
    clock.start();
    for (final t0 in [5, 6, 7]) {
      clock.onFrame(JamClockFrame(
          t0, 1)); // earlier than now: it would count as a round trip
    }
    expect(clock.isReady, isFalse);
  });

  test('five quick questions, then one every ten seconds only while it plays',
      () {
    clock.start();
    for (var n = 0; n < 10; n++) {
      answers(asked.last);
      passes(300);
      fire(clock.quickEvery);
    }
    expect(asked, hasLength(5));
    passes(10000);
    fire(clock.every);
    expect(asked, hasLength(5), reason: 'paused: nothing to ask');
    clock.playing = true;
    passes(10000);
    fire(clock.every);
    expect(asked, hasLength(6));
    expect(asked.toSet(), hasLength(6));
  });

  test('when the phone slept or its time was set, everything is taken again',
      () {
    clock.start();
    for (var n = 0; n < 3; n++) {
      answers(asked.last);
      fire(clock.quickEvery);
    }
    expect(clock.isReady, isTrue);
    final stale = asked.last;
    wall += 60000; // a minute the monotonic clock did not see
    expect(clock.isReady, isFalse);
    final before = asked.length;
    clock.onFrame(JamClockFrame(stale, 5));
    expect(clock.isReady, isFalse);
    expect(asked.length, greaterThanOrEqualTo(before));
    answers(asked.last);
    expect(clock.isReady, isFalse, reason: 'one answer is not three');
  });

  void ready() {
    clock.start();
    for (var n = 0; n < 3; n++) {
      answers(asked.last);
      fire(clock.quickEvery);
    }
    expect(clock.isReady, isTrue);
  }

  test(
      'while the samples are taken again the last good estimate tells the time; sound still waits',
      () {
    ready();
    clock.start(); // a reconnect
    passes(500);
    expect(clock.isReady, isFalse);
    expect(clock.serverNow(), closeTo(mono + 900000, 10));
  });

  test(
      'a clock that knows nothing of the server, or whose phone slept since, goes by the wall clock',
      () {
    clock.start();
    expect(clock.serverNow(), wall);
    ready();
    wall += 60000;
    expect(clock.serverNow(), wall);
  });

  test('stopping forgets the estimate: the next Jam may be on another server',
      () {
    ready();
    clock.stop();
    clock.start();
    expect(clock.serverNow(), wall);
  });

  test('waiting ends when it is stopped, or after the time given', () async {
    clock.start();
    final stopped = clock.whenReady(const Duration(seconds: 5));
    clock.stop();
    expect(await stopped, isFalse);

    clock.start();
    final late = clock.whenReady(const Duration(seconds: 7));
    fire(const Duration(seconds: 7));
    expect(await late, isFalse);
  });

  test('drift: far off seeks, a little off changes the speed by at most 2 %',
      () {
    const drift = DriftController();
    expect(
        drift.decide(playerMs: 1300, targetMs: 1000, speed: 1), isA<SeekTo>());
    final ahead =
        drift.decide(playerMs: 1200, targetMs: 1000, speed: 1) as SetSpeed;
    expect(ahead.speed, closeTo(0.98, 0.0001));
    final behind =
        drift.decide(playerMs: 950, targetMs: 1000, speed: 1) as SetSpeed;
    expect(behind.speed, closeTo(1.01, 0.0001));
    expect(drift.decide(playerMs: 1200, targetMs: 1000, speed: 1, nudge: false),
        isA<Hold>());
    final back =
        drift.decide(playerMs: 1005, targetMs: 1000, speed: 0.98) as SetSpeed;
    expect(back.speed, 1.0);
    expect(drift.decide(playerMs: 1020, targetMs: 1000, speed: 1), isA<Hold>());
  });
}
