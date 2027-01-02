/// A Jam server for the app's tests, and Jams built the way the server sends them (see `fixtures/server/jam.json` for the real ones).
library;

import 'package:encore/core/result.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_providers.dart';

const JamIdent kMe = JamIdent('home', 'pn_me');

typedef TestDevice = ({String person, String id, bool plays, bool ready});

TestDevice device(
  String person,
  String id, {
  bool plays = true,
  bool ready = true,
}) =>
    (person: person, id: id, plays: plays, ready: ready);

/// A snapshot read from what the server sends ([snapshotJson]).
JamSnapshot snapshot({
  int rev = 1,
  bool playing = false,
  int index = 0,
  int anchorMs = 0,
  int posMs = 0,
  String id = 'jm_1',
  bool ended = false,
  List<TestDevice>? devices,
  List<int> entries = const [1, 2, 3],
  List<String>? entryAdders,
  String? onlyDevice,
  String repeat = 'off',
  Map<String, String> names = const {},
  int? codeRev,
}) =>
    JamSnapshot.fromJson(
      snapshotJson(
        id: id,
        rev: rev,
        playing: playing,
        index: index,
        anchorMs: anchorMs,
        posMs: posMs,
        ended: ended,
        devices: devices,
        entries: entries,
        entryAdders: entryAdders,
        onlyDevice: onlyDevice,
        repeat: repeat,
        names: names,
        codeRev: codeRev,
      ),
    )!;

/// A snapshot as the server sends it. The first device's person hosts.
Map<String, Object?> snapshotJson({
  String id = 'jm_1',
  int rev = 1,
  bool playing = false,
  int index = 0,
  int anchorMs = 0,
  int posMs = 0,
  bool ended = false,
  List<TestDevice>? devices,
  List<int> entries = const [1, 2, 3],
  List<String>? entryAdders,
  String? onlyDevice,
  String repeat = 'off',
  Map<String, String> names = const {},
  int? codeRev,
}) {
  final all = devices ?? [device('pn_me', 'dv_me')];
  final people = <String>[];
  for (final d in all) {
    if (!people.contains(d.person)) people.add(d.person);
  }
  return {
    'id': id,
    'rev': rev,
    'transportRev': 1,
    'ended': ended,
    'closed': false,
    'members': [
      for (final p in people)
        {
          'person': {'server': 'home', 'id': p},
          'name': names[p] ?? (p == 'pn_me' ? 'Mia' : 'Nina'),
          'role': p == people.first ? 'host' : 'guest',
          'devices': [
            for (final d in all)
              if (d.person == p)
                {
                  'device': {'server': 'home', 'id': d.id},
                  'name': 'Phone ${d.id}',
                  'plays': d.plays,
                  'ready': d.ready,
                  'can': {'nudge': true, 'volume': false},
                },
          ],
        },
    ],
    'queue': [
      for (final (i, n) in entries.indexed)
        {
          'entry': n,
          'ref': 'sr_$n',
          'addedBy': {'server': 'home', 'id': entryAdders?[i] ?? people.first},
          'song': {
            'title': 'Song $n',
            'artists': ['Artist'],
            'durationMs': 200000,
          },
        },
    ],
    'index': index,
    'playing': playing,
    'anchor': {'serverMs': anchorMs, 'posMs': posMs},
    'repeat': repeat,
    'output': onlyDevice == null
        ? {'mode': 'everyone'}
        : {
            'mode': 'one',
            'device': {'server': 'home', 'id': onlyDevice},
          },
    'volume': 100,
    if (codeRev != null) 'codeRev': codeRev,
  };
}

JamAnswer answerOf(JamSnapshot? jam, {String? code}) => JamAnswer(
      jam: jam,
      attached: jam?.device('dv_me') != null,
      you: kMe,
      code: code,
    );

/// This phone in a Jam.
JamSession inJam(JamSnapshot jam, {String? code}) => JamSession(
      phase: JamPhase.active,
      jam: jam,
      deviceId: 'dv_me',
      you: kMe,
      code: code,
    );

/// Answers each call with the next of [replies], else with [now].
class FakeJamServer implements JamServer {
  FakeJamServer({this.now});

  JamAnswer? now;
  final List<Result<JamAnswer>> replies = [];
  final List<String> calls = [];
  final List<JamPress> sent = [];
  JamStart? startedWith;
  int _presses = 0;

  Future<Result<JamAnswer>> _next(String call) {
    calls.add(call);
    return Future.value(
      replies.isNotEmpty
          ? replies.removeAt(0)
          : Result.ok(now ?? answerOf(null)),
    );
  }

  @override
  Future<Result<JamAnswer>> current() => _next('current');

  @override
  Future<Result<JamAnswer>> start({
    required bool plays,
    required bool ready,
    required JamCan can,
    JamStart? start,
  }) {
    startedWith = start;
    return _next('start plays=$plays');
  }

  @override
  Future<Result<JamAnswer>> join(
    String code, {
    required bool plays,
    required bool ready,
    required JamCan can,
  }) =>
      _next('join $code plays=$plays');

  @override
  Future<Result<JamAnswer>> attach(
    String jam, {
    required bool plays,
    required bool ready,
    required JamCan can,
  }) =>
      _next('attach $jam plays=$plays');

  @override
  Future<Result<JamAnswer>> change(
    String jam, {
    bool? plays,
    bool? ready,
    JamCan? can,
  }) =>
      _next('change $jam plays=$plays');

  @override
  Future<Result<JamAnswer>> leave(String jam, {bool everywhere = false}) =>
      _next(everywhere ? 'leave $jam everywhere' : 'leave $jam');

  @override
  bool canInvite = true;

  /// Who `people()` answers with.
  List<JamGuest> others = const [(id: 'pn_nina', name: 'Nina')];

  @override
  Future<Result<List<JamGuest>>> people() async => Result.ok(others);

  @override
  Future<Result<void>> invite(String jam, String person) async {
    calls.add('invite $jam $person');
    return const Result.ok(null);
  }

  @override
  Future<Result<JamAnswer>> accept(String jam,
          {required bool plays, required bool ready, required JamCan can}) =>
      _next('accept $jam plays=$plays');

  @override
  Future<Result<void>> decline(String jam) async {
    calls.add('decline $jam');
    return const Result.ok(null);
  }

  @override
  Future<Result<JamAnswer>> send(String jam, JamPress press) {
    sent.add(press);
    return _next('send ${press.command.op}');
  }

  @override
  JamPress press(JamCommand command, {required int baseRev}) => JamPress(
        operationId: 'op-test-${++_presses}',
        baseRev: baseRev,
        command: command,
      );
}
