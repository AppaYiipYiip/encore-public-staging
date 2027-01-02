/// The Jam's calls on an Encore server (docs/17, feature `jam`). They are made as THIS DEVICE: a Jam refuses the music server's login. The
/// app applies no rules of its own (B-20): every answer is the Jam as the server has it.
library;

import 'dart:math';

import 'package:meta/meta.dart';

import '../../core/result.dart';
import '../encore/encore_api.dart';
import 'jam_models.dart';

/// One command of a Jam, as the server reads it. Entries are named by their number, never by a place in the list.
@immutable
class JamCommand {
  const JamCommand._(this.json);

  final Map<String, Object?> json;

  String get op => json['op']! as String;

  factory JamCommand.play() => const JamCommand._({'op': 'play'});
  factory JamCommand.pause() => const JamCommand._({'op': 'pause'});
  factory JamCommand.seek(int entry, int posMs) =>
      JamCommand._({'op': 'seek', 'entry': entry, 'posMs': max(0, posMs)});
  factory JamCommand.next(int entry) =>
      JamCommand._({'op': 'next', 'entry': entry});
  factory JamCommand.previous(int entry) =>
      JamCommand._({'op': 'previous', 'entry': entry});
  factory JamCommand.jump(int entry) =>
      JamCommand._({'op': 'jump', 'entry': entry});

  /// [at]: `end`, `next` or `now`. With `end`, [queued] says whose add it is: `true` a person's (behind the current song and what was
  /// added before, ahead of the rest of the list), `false` a list still arriving (the true end). Always said with `end`: the server takes
  /// silence for an app from before the key. A server from before it ignores the key and puts the song at the end (a new `at` value
  /// would be refused there).
  factory JamCommand.add(String ref, String at, {bool? queued}) =>
      JamCommand._({
        'op': 'add',
        'ref': ref,
        'at': at,
        if (queued != null) 'queued': queued
      });
  factory JamCommand.remove(int entry) =>
      JamCommand._({'op': 'remove', 'entry': entry});

  /// Everything after the song that plays, which [entry] names.
  factory JamCommand.clearAfter(int entry) =>
      JamCommand._({'op': 'clearAfter', 'entry': entry});

  /// Puts [entry] after [after], or first when `null`.
  factory JamCommand.move(int entry, int? after) =>
      JamCommand._({'op': 'move', 'entry': entry, 'after': after});
  factory JamCommand.repeat(JamRepeat mode) =>
      JamCommand._({'op': 'setRepeat', 'mode': mode.name});

  /// This device's player reached the end of [entry].
  factory JamCommand.ended(int entry) =>
      JamCommand._({'op': 'ended', 'entry': entry});

  /// This device has no audio for [entry].
  factory JamCommand.cannot(int entry) =>
      JamCommand._({'op': 'cannot', 'entry': entry});

  factory JamCommand.everyoneSounds() => const JamCommand._({
        'op': 'output',
        'output': {'mode': 'everyone'}
      });
  factory JamCommand.onlySounds(JamIdent device) => JamCommand._({
        'op': 'output',
        'output': {'mode': 'one', 'device': device.toJson()}
      });
  factory JamCommand.kick(JamIdent person) =>
      JamCommand._({'op': 'kick', 'person': person.toJson()});
  factory JamCommand.newCode() => const JamCommand._({'op': 'newCode'});
  factory JamCommand.closed(bool closed) =>
      JamCommand._({'op': 'closed', 'closed': closed});

  /// The host ends the Jam for everybody.
  factory JamCommand.end() => const JamCommand._({'op': 'end'});
}

/// One press: a command with the id that makes a repeat do one thing, and the revision that was on screen. A retry sends THIS again.
@immutable
class JamPress {
  const JamPress(
      {required this.operationId,
      required this.baseRev,
      required this.command});

  final String operationId;
  final int baseRev;
  final JamCommand command;

  Map<String, Object?> toJson() => {
        'operationId': operationId,
        'baseRev': baseRev,
        'command': command.json,
      };
}

/// What a device brings into a Jam, and what a new Jam begins with.
@immutable
class JamStart {
  const JamStart(
      {required this.refs,
      this.index = 0,
      this.posMs = 0,
      this.playing = false});

  /// At most 500 songs of this server, in order.
  final List<String> refs;
  final int index;
  final int posMs;
  final bool playing;

  Map<String, Object?> toJson() =>
      {'refs': refs, 'index': index, 'posMs': posMs, 'playing': playing};
}

/// A person of the server who can be asked into a Jam.
typedef JamGuest = ({String id, String name});

abstract interface class JamServer {
  /// The server knows invitations (feature `jam-invite`).
  bool get canInvite;

  /// Everybody on the server (an owner's list), to choose who to ask.
  Future<Result<List<JamGuest>>> people();
  Future<Result<void>> invite(String jam, String person);

  /// Into the Jam of an invitation, without a code.
  Future<Result<JamAnswer>> accept(String jam,
      {required bool plays, required bool ready, required JamCan can});
  Future<Result<void>> decline(String jam);

  /// The Jam this PERSON is in, and whether this device is attached. Asked after every reconnect.
  Future<Result<JamAnswer>> current();
  Future<Result<JamAnswer>> start(
      {required bool plays,
      required bool ready,
      required JamCan can,
      JamStart? start});
  Future<Result<JamAnswer>> join(String code,
      {required bool plays, required bool ready, required JamCan can});
  Future<Result<JamAnswer>> attach(String jam,
      {required bool plays, required bool ready, required JamCan can});
  Future<Result<JamAnswer>> change(String jam,
      {bool? plays, bool? ready, JamCan? can});

  /// This device leaves; with a person's last device the person leaves, and with the host the Jam ends. [everywhere]: the person leaves,
  /// with every device of theirs (a server from before it takes this device out only).
  Future<Result<JamAnswer>> leave(String jam, {bool everywhere = false});
  Future<Result<JamAnswer>> send(String jam, JamPress press);

  /// A press of [command] made on revision [baseRev].
  JamPress press(JamCommand command, {required int baseRev});
}

class EncoreJamServer implements JamServer {
  EncoreJamServer(this._api, {Random? random, this.canInvite = false})
      : _random = random ?? Random.secure();

  @override
  final bool canInvite;

  final EncoreApi _api;
  final Random _random;

  Future<Result<JamAnswer>> _call(String method, String path,
      [Object? body, Map<String, String>? query]) async {
    final result = await _api.asDevice(method, path, body: body, query: query);
    final data = result.valueOrNull;
    if (data == null) return Result.err(result.failureOrNull!);
    final answer = JamAnswer.fromJson(data);
    return answer == null
        ? const Result.err(
            ServerFailure('The server sent a Jam the app cannot read'))
        : Result.ok(answer);
  }

  @override
  Future<Result<List<JamGuest>>> people() async {
    final result = await _api.people();
    return result
        .map((list) => [for (final p in list) (id: p.id, name: p.name)]);
  }

  @override
  Future<Result<void>> invite(String jam, String person) async {
    final result = await _api
        .asDevice('POST', '/jams/$jam/invites', body: {'person': person});
    return result.map((_) {});
  }

  @override
  Future<Result<JamAnswer>> accept(String jam,
          {required bool plays, required bool ready, required JamCan can}) =>
      _call('POST', '/jams/$jam/invites/accept', _brings(plays, ready, can));

  @override
  Future<Result<void>> decline(String jam) async {
    final result = await _api.asDevice('POST', '/jams/$jam/invites/decline');
    return result.map((_) {});
  }

  static Map<String, Object?> _brings(bool plays, bool ready, JamCan can) =>
      {'plays': plays, 'ready': ready, 'can': can.toJson()};

  @override
  Future<Result<JamAnswer>> current() => _call('GET', '/jams/current');

  @override
  Future<Result<JamAnswer>> start(
          {required bool plays,
          required bool ready,
          required JamCan can,
          JamStart? start}) =>
      _call('POST', '/jams', {
        ..._brings(plays, ready, can),
        if (start != null) 'start': start.toJson(),
      });

  @override
  Future<Result<JamAnswer>> join(String code,
          {required bool plays, required bool ready, required JamCan can}) =>
      _call('POST', '/jams/join',
          {'code': code.trim(), ..._brings(plays, ready, can)});

  @override
  Future<Result<JamAnswer>> attach(String jam,
          {required bool plays, required bool ready, required JamCan can}) =>
      _call('POST', '/jams/$jam/me', _brings(plays, ready, can));

  @override
  Future<Result<JamAnswer>> change(String jam,
          {bool? plays, bool? ready, JamCan? can}) =>
      _call('PUT', '/jams/$jam/me', {
        if (plays != null) 'plays': plays,
        if (ready != null) 'ready': ready,
        if (can != null) 'can': can.toJson(),
      });

  @override
  Future<Result<JamAnswer>> leave(String jam, {bool everywhere = false}) =>
      _call('DELETE', '/jams/$jam/me', null,
          everywhere ? const {'everywhere': 'true'} : null);

  @override
  Future<Result<JamAnswer>> send(String jam, JamPress press) =>
      _call('POST', '/jams/$jam/commands', press.toJson());

  @override
  JamPress press(JamCommand command, {required int baseRev}) {
    const letters = 'abcdefghijklmnopqrstuvwxyz0123456789';
    final id =
        List.generate(20, (_) => letters[_random.nextInt(letters.length)])
            .join();
    return JamPress(operationId: id, baseRev: baseRev, command: command);
  }
}
