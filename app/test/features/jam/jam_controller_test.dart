import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/jam/jam_clock.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_jam_server.dart';

/// The live channel: answers the clock at once, and says what the test pushes.
class _Channel implements JamChannel {
  @override
  int get server => 1;

  final StreamController<LiveEvent> frames = StreamController.broadcast();
  final StreamController<bool> up = StreamController.broadcast();
  int asked = 0;

  /// While set, the server's clock never answers.
  bool silent = false;

  /// What was last asked of [keep], and how often [hurry] was.
  bool? kept;
  int hurried = 0;

  @override
  void keep(bool needed) => kept = needed;
  @override
  void hurry() => hurried++;

  Future<void> close() async {
    await frames.close();
    await up.close();
  }

  @override
  Stream<LiveEvent> get events => frames.stream;
  @override
  Stream<bool> get connection => up.stream;
  @override
  bool isConnected = false;

  @override
  bool send(Map<String, Object?> message) {
    asked++;
    if (silent) return true;
    scheduleMicrotask(() => frames.add(LiveEvent('jam.clock',
        {'type': 'jam.clock', 't0': message['t0'], 'serverMs': 1000})));
    return true;
  }
}

class _Server extends FakeJamServer {
  _Server(this.channel);

  final _Channel channel;
  int askedBeforeStart = 0;

  /// While set, a question about the person's Jam is answered only when it completes, with what was true when it was asked.
  Completer<void>? hold;

  @override
  Future<Result<JamAnswer>> current() async {
    final answer = super.current();
    await hold?.future;
    return answer;
  }

  @override
  Future<Result<JamAnswer>> start(
      {required bool plays,
      required bool ready,
      required JamCan can,
      JamStart? start}) {
    askedBeforeStart = channel.asked;
    return super.start(plays: plays, ready: ready, can: can, start: start);
  }
}

void main() {
  late _Channel channel;
  late _Server server;
  late ProviderContainer container;
  late FakeClock wall;

  /// What the media service was asked, in order.
  late List<bool> held;

  setUp(() {
    channel = _Channel();
    server = _Server(channel);
    wall = FakeClock();
    held = [];
    container = ProviderContainer(overrides: [
      clockProvider.overrideWithValue(wall),
      jamForegroundProvider.overrideWithValue(held.add),
      jamServerProvider.overrideWith((ref) async => server),
      jamChannelProvider.overrideWithValue(channel),
      jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
      jamClockProvider.overrideWithValue((send) => JamClockSync(
          send: send,
          quickEvery: const Duration(milliseconds: 1),
          every: const Duration(hours: 1))),
    ]);
    addTearDown(container.dispose);
    addTearDown(channel.close);
    container.listen(jamControllerProvider, (_, __) {});
  });

  JamController controller() => container.read(jamControllerProvider.notifier);
  JamSession session() => container.read(jamControllerProvider);
  Future<void> settle() =>
      Future<void>.delayed(const Duration(milliseconds: 10));

  Future<void> push(String type, Map<String, Object?> data) async {
    channel.frames.add(LiveEvent(type, {'type': type, ...data}));
    await settle();
  }

  Future<void> join({int rev = 1}) async {
    server.replies.add(Result.ok(answerOf(snapshot(rev: rev))));
    await controller().join(' abcde-fghjk ');
  }

  Map<String, Object?> frameOf(
          {int rev = 2, String id = 'jm_1', bool playing = true}) =>
      {
        'state': {
          'id': id,
          'rev': rev,
          'transportRev': 1,
          'ended': false,
          'closed': false,
          'members': [
            {
              'person': {'server': 'home', 'id': 'pn_me'},
              'name': 'Mia',
              'role': 'host',
              'devices': [
                {
                  'device': {'server': 'home', 'id': 'dv_me'},
                  'name': 'Phone',
                  'plays': true,
                  'ready': true
                }
              ]
            }
          ],
          'queue': <Object?>[],
          'index': 0,
          'playing': playing,
          'anchor': {'serverMs': 1, 'posMs': 0},
          'repeat': 'off',
          'output': {'mode': 'everyone'},
          'volume': 100
        }
      };

  test(
      'in a Jam the channel is kept also with the app out of sight, and let go on leaving (B-156)',
      () async {
    expect(channel.kept, isNot(true));
    await join();
    expect(channel.kept, isTrue);

    server.replies.add(Result.ok(answerOf(null)));
    await controller().leave();
    await settle();

    expect(channel.kept, isFalse);
  });

  test('a speaker of a Jam holds the media service, a remote does not (B-156)',
      () async {
    server.replies.add(Result.ok(
        answerOf(snapshot(devices: [device('pn_me', 'dv_me', plays: false)]))));
    await controller().join('ABCDE-FGHJK');
    expect(held, isEmpty, reason: 'a remote makes no sound to keep alive');

    await push('jam.state', {
      'state': snapshotJson(rev: 2, devices: [device('pn_me', 'dv_me')])
    });
    expect(held, [true]);

    server.replies.add(Result.ok(answerOf(null)));
    await controller().leave();
    await settle();
    expect(held, [true, false]);
  });

  test(
      'in a Jam with the channel down the server is asked every little while, and its answer hurries the channel (B-156, B-158)',
      () async {
    final deaf = ProviderContainer(overrides: [
      jamServerProvider.overrideWith((ref) async => server),
      jamChannelProvider.overrideWithValue(channel),
      jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
      jamClockProvider.overrideWithValue((send) => JamClockSync(
          send: send,
          quickEvery: const Duration(milliseconds: 1),
          every: const Duration(hours: 1))),
      jamDeafAskProvider.overrideWithValue(const Duration(milliseconds: 20)),
    ]);
    addTearDown(deaf.dispose);
    deaf.listen(jamControllerProvider, (_, __) {});
    server.now = answerOf(snapshot());
    await deaf.read(jamControllerProvider.notifier).join('ABCDE-FGHJK');
    server.calls.clear();
    channel.hurried = 0;

    await Future<void>.delayed(const Duration(milliseconds: 150));
    expect(server.calls.where((c) => c == 'current').length,
        greaterThanOrEqualTo(2));
    expect(channel.hurried, greaterThanOrEqualTo(2));

    channel.isConnected = true;
    channel.up.add(true);
    await settle();
    server.calls.clear();
    await Future<void>.delayed(const Duration(milliseconds: 80));
    expect(server.calls, isEmpty,
        reason: 'with the channel up nothing is asked');

    channel.isConnected = false;
    channel.up.add(false);
    await Future<void>.delayed(const Duration(milliseconds: 80));
    expect(server.calls, contains('current'), reason: 'deaf again');

    server.replies.add(Result.ok(answerOf(null)));
    await deaf.read(jamControllerProvider.notifier).leave();
    await settle();
    server.calls.clear();
    await Future<void>.delayed(const Duration(milliseconds: 80));
    expect(server.calls, isEmpty, reason: 'out of the Jam');
  });

  test('starting asks the clock first, then the server, for an empty Jam',
      () async {
    server.replies.add(
        Result.ok(answerOf(snapshot(entries: const []), code: 'ABCDE-FGHJK')));
    await controller().start();
    expect(server.askedBeforeStart, greaterThanOrEqualTo(3),
        reason: 'no sound before three clock samples');
    expect(server.calls, ['start plays=true']);
    expect(server.startedWith, isNull,
        reason: 'nothing of this phone\'s queue goes into a new Jam');
    expect(session().inJam, isTrue);
    expect(session().isHost, isTrue);
    expect(session().jam!.queue, isEmpty);
    expect(session().code, 'ABCDE-FGHJK');
    expect(controller().clockReady, isTrue);
  });

  test(
      'when the channel comes up, a server that could not be asked is asked again',
      () async {
    var asked = 0;
    final late_ = ProviderContainer(overrides: [
      jamServerProvider
          .overrideWith((ref) async => ++asked == 1 ? null : server),
      jamChannelProvider.overrideWithValue(channel),
      jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
    ]);
    addTearDown(late_.dispose);
    late_.listen(jamControllerProvider, (_, __) {});
    late_.listen(jamServerProvider, (_, __) {});
    await settle();
    channel.up.add(true);
    await settle();
    expect(asked, 2);
    expect(server.calls, contains('current'));
  });

  test(
      'a clock that never answers does not put the song at its start: the phone\'s own clock says roughly where it is',
      () async {
    channel.silent = true;
    server.replies.add(Result.ok(answerOf(snapshot(
        playing: true,
        anchorMs: DateTime.now().millisecondsSinceEpoch - 5000))));
    await controller().join('ABCDE-FGHJK');
    expect(controller().clockReady, isFalse);
    expect(controller().positionNowMs(), inInclusiveRange(5000, 60000));
  });

  test('joining shows the code as typed; a wrong code says why', () async {
    expect(jamCodeShown(' abcdefghjk'), 'ABCDE-FGHJK');
    expect(jamCodeShown('abc'), 'ABC');
    await join();
    expect(server.calls, ['join abcde-fghjk plays=true']);
    expect(session().code, 'ABCDE-FGHJK');

    await controller().leave();
    server.replies.add(const Result.err(NotFoundFailure(
        'That code does not open a Jam. Ask for the current one.')));
    await controller().join('AAAAA-AAAAA');
    expect(session().phase, JamPhase.none);
    expect(session().message, contains('does not open a Jam'));
  });

  test('newer states are shown; older ones and other Jams are not', () async {
    await join(rev: 3);
    await push('jam.state', frameOf(rev: 4));
    expect((session().jam!.rev, session().jam!.playing), (4, true));
    await push('jam.state', frameOf(rev: 3, playing: false));
    await push('jam.state', frameOf(rev: 9, id: 'jm_other', playing: false));
    expect((session().jam!.id, session().jam!.rev), ('jm_1', 4));
  });

  test('being removed is said, and the Jam is kept for the last page',
      () async {
    await join();
    await push('jam.ended', {'id': 'jm_other', 'why': 'removed'});
    expect(session().inJam, isTrue);
    await push('jam.ended', {'id': 'jm_1', 'why': 'removed'});
    expect(session().phase, JamPhase.ended);
    expect(session().message, 'You were removed from the Jam.');
    expect(session().jam, isNotNull);
    controller().close();
    expect(session().phase, JamPhase.none);
  });

  test('after a drop it says so, asks again, and learns that it is over',
      () async {
    await join();
    channel.up.add(false);
    await settle();
    expect(session().reconnecting, isTrue);
    channel.up.add(true);
    await settle();
    expect(server.calls.last, 'current');
    expect(session().phase, JamPhase.ended);
  });

  test(
      'a Jam on the person\'s other device is shown, and this phone can join it as a remote',
      () async {
    final elsewhere = snapshot(devices: [device('pn_me', 'dv_other')], rev: 5);
    server.now = answerOf(elsewhere);
    await push('device.takeover', {'by': 'dv_other'});
    expect(session().elsewhere, isTrue);
    expect(session().me!.devices.single.name, 'Phone dv_other');
    server.replies.add(Result.ok(answerOf(snapshot(rev: 6, devices: [
      device('pn_me', 'dv_other'),
      device('pn_me', 'dv_me', plays: false)
    ]))));
    await controller().attachHere();
    expect(server.calls.last, 'attach jm_1 plays=false');
    expect(session().inJam, isTrue);
    expect(session().iSound, isFalse);
  });

  /// The person's Jam is on their other device: this phone offers it.
  Future<void> offered() async {
    server.now =
        answerOf(snapshot(devices: [device('pn_me', 'dv_other')], rev: 5));
    await push('device.takeover', {'by': 'dv_other'});
    expect(session().elsewhere, isTrue);
  }

  for (final why in ['host_left', 'removed', 'idle', 'left']) {
    test(
        'a phone that only offers the Jam stops offering it when it is over: $why',
        () async {
      await offered();
      await push('jam.ended', {'id': 'jm_other', 'why': why});
      expect(session().elsewhere, isTrue);
      await push('jam.ended', {'id': 'jm_1', 'why': why});
      expect(session().phase, JamPhase.none,
          reason: 'no ended page: it was never in it');
      expect(session().message, isNull);
    });
  }

  test('asked and found it gone, a phone that only offered it stops offering',
      () async {
    await offered();
    server.now = answerOf(null);
    await push('resync', {});
    expect(session().phase, JamPhase.none);
  });

  const refusals = <String, AppFailure>{
    'there is no such Jam': NotFoundFailure('There is no such Jam.'),
    'the person is not in it': ServerFailure(
        'Join the Jam on this device first.',
        statusCode: 403,
        code: 'forbidden'),
  };
  for (final refusal in refusals.entries) {
    test('an offer the server refuses is taken back: ${refusal.key}', () async {
      await offered();
      server.now = answerOf(null);
      server.replies.add(Result.err(refusal.value));
      await controller().attachHere();
      await settle();
      expect(session().phase, JamPhase.none);
      expect(session().message, refusal.value.message);
    });
  }

  test('an offer that could not be sent is kept', () async {
    await offered();
    final asked = server.calls.length;
    server.replies
        .add(const Result.err(NetworkFailure('Cannot reach the server')));
    await controller().attachHere();
    await settle();
    expect(session().elsewhere, isTrue);
    expect(server.calls.length, asked + 1);
  });

  test(
      'an end heard while the server is being asked is not undone by the older answer',
      () async {
    server.now =
        answerOf(snapshot(devices: [device('pn_me', 'dv_other')], rev: 5));
    final hold = server.hold = Completer<void>();
    await push('device.takeover', {'by': 'dv_other'});
    server.now = answerOf(null);
    await push('jam.ended', {'id': 'jm_1', 'why': 'host_left'});
    server.hold = null;
    hold.complete();
    await settle();
    expect(session().phase, JamPhase.none);
    expect(server.calls.where((c) => c == 'current').length, 2);
  });

  test('a phone that was in it and hears that its person left says so',
      () async {
    await join();
    await push('jam.ended', {'id': 'jm_1', 'why': 'left'});
    expect(session().message, 'You left the Jam.');
  });

  test(
      'a press names the revision on screen; a lost one is sent again with the same id',
      () async {
    await join(rev: 7);
    server.replies.addAll([
      const Result.err(NetworkFailure('Cannot reach the server')),
      Result.ok(answerOf(snapshot(rev: 8, playing: true))),
    ]);
    expect(await controller().send(JamCommand.play()), isTrue);
    expect(server.sent.map((p) => (p.operationId, p.baseRev)),
        [('op-test-1', 7), ('op-test-1', 7)]);
    expect(session().jam!.rev, 8);

    server.replies.add(const Result.err(
        ServerFailure('Only the person who started the Jam can do that.')));
    expect(await controller().send(JamCommand.newCode()), isFalse);
    expect(session().message, contains('Only the person'));
  });

  test('leaving is leaving, not an end; the host ending it shows the end',
      () async {
    await join();
    await controller().leave();
    expect(server.calls.last, 'leave jm_1');
    expect(session().phase, JamPhase.none);

    await join();
    server.replies.add(Result.ok(answerOf(snapshot(rev: 2, ended: true))));
    await controller().end();
    expect(server.sent.last.command.op, 'end');
    expect(session().phase, JamPhase.ended);
  });

  // ------------------------------------------------------------ the ended page

  final friends = [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')];

  Future<void> joinWith(List<TestDevice> devices) async {
    server.replies.add(Result.ok(answerOf(snapshot(devices: devices))));
    await controller().join('ABCDE-FGHJK');
  }

  Future<void> endedNow([String why = 'host_left']) =>
      push('jam.ended', {'id': 'jm_1', 'why': why});

  List<String> playedTitles() =>
      [for (final e in session().played) e.song.title];

  test('the ended page knows how long the Jam was shared', () async {
    await joinWith(friends);
    wall.advance(const Duration(minutes: 48));
    await endedNow();
    expect(session().phase, JamPhase.ended);
    expect(session().together, const Duration(minutes: 48));
    expect(jamTogetherSentence(session().together!),
        'You listened together for 48 minutes.');
    controller().dismissMessage();
    expect(session().together, const Duration(minutes: 48),
        reason: 'closing the sentence that popped up loses nothing');
  });

  test('how long is said in hours and minutes', () {
    String said(int minutes) =>
        jamTogetherSentence(Duration(minutes: minutes, seconds: 30));
    expect(said(1), 'You listened together for 1 minute.');
    expect(said(60), 'You listened together for 1 hour.');
    expect(said(121), 'You listened together for 2 hours 1 minute.');
  });

  test('nothing is said of a Jam nobody else came to', () async {
    await join();
    wall.advance(const Duration(minutes: 20));
    await endedNow();
    expect(session().together, isNull);
  });

  test('nothing is said of the hours of a Jam that ended for want of use',
      () async {
    await joinWith(friends);
    wall.advance(const Duration(hours: 6));
    await endedNow('idle');
    expect(session().together, isNull);
  });

  test('nothing is said under a minute', () async {
    await joinWith(friends);
    wall.advance(const Duration(seconds: 59));
    await endedNow();
    expect(session().together, isNull);
  });

  test(
      'a Jam found again after the app was started in the middle of it: how long is not known',
      () async {
    server.replies.add(Result.ok(answerOf(snapshot(devices: friends))));
    await controller().refresh();
    expect(session().inJam, isTrue);
    wall.advance(const Duration(minutes: 20));
    await endedNow();
    expect(session().together, isNull);
  });

  test(
      'an end learned after the phone could not hear counts only to where it stopped hearing',
      () async {
    channel.isConnected = true;
    await joinWith(friends);
    wall.advance(const Duration(minutes: 10));
    channel.isConnected = false;
    channel.up.add(false);
    await settle();
    wall.advance(const Duration(hours: 2));
    server.replies.add(Result.ok(answerOf(null)));
    channel.isConnected = true;
    channel.up.add(true);
    await settle();
    expect(session().phase, JamPhase.ended);
    expect(session().together, const Duration(minutes: 10));
  });

  test('a phone that heard the Jam again counts on', () async {
    channel.isConnected = true;
    await joinWith(friends);
    channel.isConnected = false;
    channel.up.add(false);
    await settle();
    wall.advance(const Duration(minutes: 10));
    server.replies.add(Result.ok(answerOf(snapshot(rev: 2, devices: friends))));
    channel.isConnected = true;
    channel.up.add(true);
    await settle();
    wall.advance(const Duration(minutes: 5));
    await endedNow();
    expect(session().together, const Duration(minutes: 15));
  });

  /// The channel drops; [then], it comes back and the server says [answer].
  Future<void> dropAndReturn(Duration away, JamAnswer answer) async {
    channel.isConnected = false;
    channel.up.add(false);
    await settle();
    wall.advance(away);
    server.replies.add(Result.ok(answer));
    channel.isConnected = true;
    channel.up.add(true);
    await settle();
  }

  test('after a second drop the count stops at the second, not the first',
      () async {
    channel.isConnected = true;
    await joinWith(friends);
    wall.advance(const Duration(minutes: 10));
    await dropAndReturn(const Duration(minutes: 2),
        answerOf(snapshot(rev: 2, devices: friends)));
    wall.advance(const Duration(minutes: 18));
    await dropAndReturn(const Duration(hours: 1), answerOf(null));
    expect(session().together, const Duration(minutes: 30));
  });

  test(
      'with the channel down, the count goes to the last answer that said the Jam goes on',
      () async {
    await joinWith(friends);
    wall.advance(const Duration(minutes: 20));
    server.replies.add(Result.ok(answerOf(snapshot(rev: 2, devices: friends))));
    await controller().refresh();
    wall.advance(const Duration(minutes: 40));
    server.replies.add(Result.ok(answerOf(null)));
    await controller().refresh();
    expect(session().phase, JamPhase.ended);
    expect(session().together, const Duration(minutes: 20));
  });

  test(
      'the songs of an ended Jam are those it played: not the rest of the list',
      () async {
    await joinWith(friends);
    await push('jam.state',
        {'state': snapshotJson(rev: 2, index: 1, devices: friends)});
    await endedNow();
    expect(playedTitles(), ['Song 1', 'Song 2']);
  });

  test(
      'in a Jam that repeats, a song played before it came round again stays listed',
      () async {
    await joinWith(friends);
    for (final (rev, index) in [(2, 2), (3, 0)]) {
      await push('jam.state', {
        'state': snapshotJson(
            rev: rev, index: index, repeat: 'all', devices: friends)
      });
    }
    await endedNow();
    expect(playedTitles(), ['Song 1', 'Song 3'],
        reason: 'the second was never the song here');
  });

  test('nothing of one Jam shows on the ended page of the next', () async {
    await joinWith(friends);
    await push('jam.state',
        {'state': snapshotJson(rev: 2, index: 2, devices: friends)});
    await endedNow();
    controller().close();
    await join();
    wall.advance(const Duration(minutes: 3));
    await endedNow();
    expect(playedTitles(), ['Song 1']);
    expect(session().together, isNull, reason: 'nobody else was in this one');
  });

  group('a song added to an empty Jam plays', () {
    Result<JamAnswer> answer(JamSnapshot jam) => Result.ok(answerOf(jam));

    Future<void> inAnEmptyJam() async {
      server.replies.add(answer(snapshot(entries: const [])));
      await controller().start();
      server.sent.clear();
    }

    test('also on a server that leaves it paused: Play is pressed', () async {
      await inAnEmptyJam();
      server.replies
        ..add(answer(snapshot(rev: 2, entries: const [1])))
        ..add(answer(snapshot(rev: 3, playing: true, entries: const [1])));
      await controller().send(JamCommand.add('sr_1', 'end', queued: true));
      expect([for (final p in server.sent) p.command.op], ['add', 'play']);
      expect(server.sent.last.baseRev, 2, reason: 'having seen the song');
      expect(session().jam!.playing, isTrue);
    });

    test('nothing more is asked of a server that starts it itself', () async {
      await inAnEmptyJam();
      server.replies
          .add(answer(snapshot(rev: 2, playing: true, entries: const [1])));
      await controller().send(JamCommand.add('sr_1', 'end', queued: true));
      expect([for (final p in server.sent) p.command.op], ['add']);
    });

    test('a Jam somebody paused stays paused', () async {
      server.replies.add(answer(snapshot(entries: const [1])));
      await controller().start();
      server.sent.clear();
      server.replies.add(answer(snapshot(rev: 2, entries: const [1, 2])));
      await controller().send(JamCommand.add('sr_2', 'end', queued: true));
      expect([for (final p in server.sent) p.command.op], ['add']);
    });

    test('a list still arriving starts nothing by itself', () async {
      await inAnEmptyJam();
      server.replies.add(answer(snapshot(rev: 2, entries: const [1])));
      await controller().send(JamCommand.add('sr_1', 'end', queued: false));
      expect([for (final p in server.sent) p.command.op], ['add']);
    });
  });

  group('why a friend\'s code did not work', () {
    test('an unanswered server is not said to lack Jam', () async {
      final quiet = ProviderContainer(overrides: [
        jamServerProvider.overrideWith((ref) async => null),
        jamUnansweredProvider.overrideWithValue(true),
        jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
      ]);
      addTearDown(quiet.dispose);
      quiet.listen(jamControllerProvider, (_, __) {});
      final why =
          await quiet.read(jamControllerProvider.notifier).join('ABCDE-FGHJK');
      expect(why, 'Your server has not answered yet.');
    });

    test('somebody came into your own Jam meanwhile: said, not silent',
        () async {
      final company = snapshot(
          entries: const [],
          devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')]);
      server.replies.add(Result.ok(answerOf(company)));
      await controller().start();
      final why = await controller().join('ABCDE-FGHJK');
      expect(why, 'You are already in a Jam. Leave it first.');
    });
  });

  group('after the Jam this phone had is gone', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    /// A Jam with a code given out; then the app is closed and opened again.
    Future<void> hadAJamAndRestarted() async {
      server.replies.add(Result.ok(
          answerOf(snapshot(entries: const []), code: 'ABCDE-FGHJK')));
      await controller().start();
      await settle();
      container.invalidate(jamControllerProvider);
      await settle();
      server.calls.clear();
    }

    Result<JamAnswer> newOne() => Result.ok(
        answerOf(snapshot(id: 'jm_2', entries: const []), code: 'KLMNP-QRSTU'));

    test('opening Jam says the new one is new, with a new code', () async {
      await hadAJamAndRestarted();
      server.replies.addAll([Result.ok(answerOf(null)), newOne()]);
      await controller().open();
      expect(server.calls, ['current', 'start plays=true']);
      expect(session().message, contains('new code'));
    });

    test('nothing is said to a person who left it themselves', () async {
      server.replies.add(Result.ok(
          answerOf(snapshot(entries: const []), code: 'ABCDE-FGHJK')));
      await controller().start();
      await settle();
      server.replies.add(Result.ok(answerOf(null)));
      await controller().leave();
      await settle();
      server.replies.addAll([Result.ok(answerOf(null)), newOne()]);
      await controller().open();
      expect(session().message, isNull);
    });
  });

  test('a person who declined an invitation is said to the one who sent it',
      () async {
    await join();
    await push('jam.declined', {'id': 'jm_1', 'name': 'Nina'});
    expect(session().message, 'Nina declined your invitation.');
  });

  test('accepting an invitation comes into the Jam without a code', () async {
    server.replies.add(Result.ok(answerOf(null)));
    server.replies.add(Result.ok(answerOf(snapshot(
        devices: [device('pn_nina', 'dv_n'), device('pn_me', 'dv_me')]))));
    expect(await controller().accept('jm_1'), isNull);
    expect(server.calls, ['current', 'accept jm_1 plays=true']);
    expect(session().inJam, isTrue);
  });

  test('a code replaced on another device is no longer shown here', () async {
    server.replies.add(
        Result.ok(answerOf(snapshot(entries: const [1]), code: 'ABCDE-FGHJK')));
    await controller().start();
    expect(session().code, 'ABCDE-FGHJK');
    channel.frames.add(LiveEvent('jam.state', {
      'type': 'jam.state',
      'state': snapshotJson(rev: 2, entries: const [1], codeRev: 1),
    }));
    await settle();
    expect(session().jam!.rev, 2);
    expect(session().code, isNull);
  });
}
