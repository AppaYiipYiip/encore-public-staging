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

    // A command waits for a player; it is not run against a stand-in that
    // pretends it worked.
    var played = false;
    unawaited(facade.play().then((_) => played = true));
    await pumpEventQueue();
    expect(played, isFalse);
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

    final command = facade.play();
    await pumpEventQueue();

    expect(facade.startFailure, isNotNull);
    expect(facade.startFailure!.attempts, 3);
    expect(tries, 3);

    var ran = false;
    unawaited(command.then((_) => ran = true));
    await pumpEventQueue();
    expect(ran, isFalse,
        reason: 'a command must not succeed against a do-nothing player');

    broken = false;
    await facade.retryStart();
    await command;

    expect(tries, 4);
    expect(inner.calls, ['play']);
    expect(facade.startFailure, isNull);
    expect(states.whereType<PlaybackStartFailure>().length, 1);
    expect(states.last, isNull);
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
