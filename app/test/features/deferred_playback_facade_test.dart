import 'dart:async';

import 'package:encore/core/logger.dart';
import 'package:encore/features/player/deferred_playback_facade.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// The UI starts before the audio engine is ready; the deferred facade holds
/// the commands until it is. It sits on the start-up path and had no test
/// (docs/23, B13/B14).
///
/// A start that fails is not final (REQ-PLR-01, 02): it is tried again, and
/// when it keeps failing the failure is a state with a Try again, never a
/// quiet stand-in that swallows every command.
void main() {
  late FakePlaybackFacade inner;

  setUp(() {
    inner = FakePlaybackFacade();
    Log.clear();
  });

  DeferredPlaybackFacade deferred(
    Future<PlaybackFacade> Function() start, {
    Duration retryDelay = Duration.zero,
    int maxAttempts = 3,
  }) =>
      DeferredPlaybackFacade(start,
          retryDelay: retryDelay, maxAttempts: maxAttempts);

  test('every command pressed before the engine is ready is applied, in order',
      () async {
    final engine = Completer<PlaybackFacade>();
    final facade = deferred(() => engine.future);

    facade.toggleShuffle();
    facade.cycleRepeat();
    final paused = facade.pause();
    final played = facade.play();

    engine.complete(inner);
    await Future.wait([paused, played]);

    expect(
        inner.calls, containsAllInOrder(['shuffle', 'repeat', 'pause', 'play']),
        reason: 'shuffle and repeat used to be dropped silently');
  });

  test('a tap that has to wait for the player says so (W1)', () async {
    final engine = Completer<PlaybackFacade>();
    var told = 0;
    final facade =
        DeferredPlaybackFacade(() => engine.future, onTapWaits: () => told++);

    final tap = facade.playTracks(const []);
    expect(told, 1);

    engine.complete(inner);
    await tap;
    await facade.playTracks(const []);
    expect(told, 1, reason: 'a player that is there is not waited for');
  });

  test('a command after the engine is ready goes straight through', () async {
    final facade = deferred(() async => inner);
    await pumpEventQueue();

    facade.toggleShuffle();

    expect(inner.calls, ['shuffle']);
  });

  test('an engine that cannot start is a failure state and one notice',
      () async {
    final notices = <PlaybackNotice>[];
    final facade = deferred(() async => throw StateError('could not start'));
    facade.notices.listen(notices.add);

    await pumpEventQueue();

    expect(facade.startFailure, isNotNull);
    expect(facade.startFailure!.attempts, 3);
    expect(notices, hasLength(1));
    expect(notices.single.isError, isTrue);

    // A command is not run against a stand-in that pretends it worked while a
    // start may still come; once the player is known dead it is let go at
    // once, so no caller (a sign-out waits for stopAndClear) hangs for ever.
    await facade.play().timeout(const Duration(seconds: 1));
  });

  test('an engine that fails twice is tried again and comes up', () async {
    var tries = 0;
    final facade = deferred(() async {
      tries++;
      if (tries < 3) throw StateError('not yet');
      return inner;
    });

    await facade.play();

    expect(tries, 3);
    expect(facade.startFailure, isNull,
        reason: 'a start that succeeded says nothing');
    expect(inner.calls, ['play']);
  });

  test('after three failures Try again starts a new attempt that can work',
      () async {
    var tries = 0;
    var broken = true;
    final facade = deferred(() async {
      tries++;
      if (broken) throw StateError('not yet');
      return inner;
    });
    final states = <PlaybackStartFailure?>[];
    facade.startFailureChanges.listen(states.add);

    await facade.startFailureChanges.firstWhere((f) => f != null);

    expect(facade.startFailure, isNotNull);
    expect(facade.startFailure!.attempts, 3);
    expect(tries, 3);

    broken = false;
    await facade.retryStart();
    await pumpEventQueue();

    expect(tries, 4);
    expect(facade.startFailure, isNull);
    expect(states.whereType<PlaybackStartFailure>().length, 1);
    expect(states.last, isNull);
  });

  test('a press made while the player is broken is let go and never replayed',
      () async {
    var broken = true;
    final facade = deferred(() async {
      if (broken) throw StateError('not yet');
      return inner;
    });
    await facade.startFailureChanges.firstWhere((f) => f != null);

    // Presses made while the failure is on screen: several of them, the way a
    // person taps when nothing answers.
    final pressed = <Future<void>>[
      facade.play(),
      facade.skipNext(),
      facade.pause(),
      facade.togglePlayPause(),
      facade.stopAndClear(), // what signing out awaits
    ];
    // None is left hanging: each is let go against the stand-in at once.
    await Future.wait(pressed).timeout(const Duration(seconds: 2));

    broken = false;
    await facade.retryStart();

    expect(inner.calls, isEmpty,
        reason: 'no press from before Try again may fire after it');
  });

  test('what the app hung on the player is on the one a late retry starts',
      () async {
    var broken = true;
    final facade = deferred(() async {
      if (broken) throw StateError('not yet');
      return inner;
    });
    // The sync sets its hooks while the first start is still running.
    facade
      ..placeElsewhere = ((_, __) => null)
      ..askBeforePlay = ((_, __) => null)
      ..askBeforeTryingAgain = ((_, __) async => const TryAgain.notYet());
    await facade.startFailureChanges.firstWhere((f) => f != null);

    broken = false;
    await facade.retryStart();

    expect(inner.asksElsewhere, isNotNull,
        reason: 'one device at a time must survive a failed first start');
    expect(inner.asksBeforePlay, isNotNull,
        reason: 'so must the question before a press to play');
    expect(inner.asksBeforeTrying, isNotNull);
  });

  test('a press made while Try again is running waits for it and runs',
      () async {
    var broken = true;
    final gate = Completer<PlaybackFacade>();
    final facade = deferred(() async {
      if (broken) throw StateError('not yet');
      return gate.future;
    });
    await facade.startFailureChanges.firstWhere((f) => f != null);

    broken = false;
    final retried = facade.retryStart();
    final pressed = facade.play();
    gate.complete(inner);
    await Future.wait([retried, pressed]);

    expect(inner.calls, ['play'],
        reason: 'the start was running: this press is not an old one');
  });

  test('a saved state is not reported as put on a player that never started',
      () async {
    final facade = deferred(() async => throw StateError('no engine'));
    final early = facade.setPausedPosition(const Duration(seconds: 3));
    await expectLater(early, throwsStateError);
    await expectLater(
        facade.restorePausedQueue(const [],
            currentIndex: 0,
            position: Duration.zero,
            shuffle: false,
            repeat: RepeatKind.off),
        throwsStateError);
  });

  test('a listener that comes after the failure still hears it', () async {
    final facade = deferred(() async => throw StateError('no engine'));
    await pumpEventQueue();
    expect(facade.startFailure, isNotNull);

    final heard = await facade.startFailureChanges.first
        .timeout(const Duration(seconds: 1));

    expect(heard, isNotNull,
        reason:
            'the state is a value, not only a change for whoever was there');
  });

  test('a listener made while broken hears the player after Try again',
      () async {
    var broken = true;
    final facade = deferred(() async {
      if (broken) throw StateError('not yet');
      return inner;
    });
    await facade.startFailureChanges.firstWhere((f) => f != null);

    final positions = <Duration>[];
    final changes = <PlaybackStateChange>[];
    final snapshots = <PlaybackSnapshot>[];
    final subs = [
      facade.positionStream.listen(positions.add),
      facade.stateChanges.listen(changes.add),
      facade.snapshots.listen(snapshots.add),
    ];

    broken = false;
    await facade.retryStart();
    // The streams subscribe to the player that started before anything is
    // emitted (a real player emits a frame later).
    await pumpEventQueue();
    inner.emitPosition(const Duration(seconds: 7));
    inner.emitStateChange(PlaybackStateChange.startedByPerson);
    inner.emit(const PlaybackSnapshot(isPlaying: true));
    await pumpEventQueue();
    for (final s in subs) {
      await s.cancel();
    }

    expect(positions, contains(const Duration(seconds: 7)),
        reason: 'the position stream follows the player that started');
    expect(changes, contains(PlaybackStateChange.startedByPerson));
    expect(snapshots.map((s) => s.isPlaying), contains(true),
        reason: "the new player's state is said at once");
  });

  test('Try again while a start is running waits for that one', () async {
    final gate = Completer<PlaybackFacade>();
    final facade = deferred(() => gate.future);

    final first = facade.retryStart();
    final second = facade.retryStart();

    expect(identical(first, second), isTrue,
        reason: 'a second press must not start a second engine');
    gate.complete(inner);
    await first;
    expect(facade.startFailure, isNull);
  });

  test('every failed try is in the log', () async {
    deferred(() async => throw StateError('no engine'));

    await pumpEventQueue();

    final lines = Log.recent
        .where((r) =>
            r.tag == 'playback' &&
            r.level == LogLevel.error &&
            r.message.contains('did not start'))
        .toList();
    expect(lines, hasLength(3),
        reason: 'one line for each of the three tries (REQ-PLR-02)');
  });

  test('a command still waiting when the player is closed is let go', () async {
    final facade = deferred(() async => throw StateError('no engine'));
    await pumpEventQueue();
    expect(facade.startFailure, isNotNull);

    final command = facade.play();
    await facade.dispose();
    await command; // completes against the stand-in only after dispose
  });

  test('disposed before the engine arrives, it never subscribes to it',
      () async {
    final engine = Completer<PlaybackFacade>();
    final facade = deferred(() => engine.future);

    await facade.dispose();

    engine.complete(inner);
    await pumpEventQueue();

    expect(inner.hasSnapshotListeners, isFalse,
        reason: 'four subscriptions used to be added after dispose and leak');
  });

  test('a sleep timer already running in the engine is shown once ready',
      () async {
    inner.sleep = const SleepTimerStatus(remaining: Duration(minutes: 20));
    final facade = deferred(() async => inner);
    final seen = <SleepTimerStatus>[];
    facade.sleepTimerStream.listen(seen.add);

    await pumpEventQueue();

    expect(facade.sleepTimer.remaining, const Duration(minutes: 20));
    expect(seen.map((s) => s.remaining), contains(const Duration(minutes: 20)));
  });
}
