import 'dart:convert';
import 'dart:io';

import 'package:encore/data/jam/jam_models.dart';
import 'package:flutter_test/flutter_test.dart';

/// The server's real answers and frames, saved by `server/encore_server/tests/test_jam_fixtures.py`.
final Map<String, dynamic> saved =
    jsonDecode(File('test/fixtures/server/jam.json').readAsStringSync())
        as Map<String, dynamic>;

Map<String, dynamic> answer(String name) =>
    (saved['answers'] as Map<String, dynamic>)[name] as Map<String, dynamic>;

void main() {
  test('what the server answers is read whole', () {
    final nothing = JamAnswer.fromJson(answer('nothing'))!;
    expect(nothing.jam, isNull);
    expect(nothing.attached, isFalse);

    final started = JamAnswer.fromJson(answer('started'))!;
    expect(started.attached, isTrue);
    expect(started.you, started.jam!.members.single.person);
    expect(started.code, 'ABCDE-FGHJK');
    expect(started.serverTime, isNotNull);
    final jam = started.jam!;
    expect(jam.queue.map((e) => e.song.title), ['Time', 'Get Lucky']);
    expect(jam.current!.song.artist, 'Pink Floyd');
    expect(jam.current!.song.durationMs, 318000);
    expect(jam.queue.first.song.originRef, jam.queue.first.ref);
    expect(jam.members.single.isHost, isTrue);
    expect(jam.addedByName(jam.queue.first), jam.members.single.name);
    expect((jam.playing, jam.anchorPosMs, jam.index), (false, 1000, 0));
    expect(jam.repeat, JamRepeat.off);
    expect(jam.positionAt(jam.anchorServerMs + 5000), 1000,
        reason: 'paused: it stays where it is');
    expect(jam.oneDevice, isNull);

    final joined = JamAnswer.fromJson(answer('joined'))!.jam!;
    expect(joined.members, hasLength(2));
    expect(joined.members.last.isHost, isFalse);
    final ids = [for (final d in joined.members.first.devices) d.device.id];
    expect(joined.memberWith(ids.last), joined.members.first);
    expect(joined.device(ids.last)!.plays, isFalse, reason: 'the remote');
  });

  test('who sounds, and where the song is, are as the server works them out',
      () {
    final snapshots = (saved['snapshots'] as List).cast<Map<String, dynamic>>();
    expect(snapshots, hasLength(3));
    for (final one in snapshots) {
      final jam = JamSnapshot.fromJson(one['jam'])!;
      expect(jam.sounding.map((d) => d.id).toList(), one['sounding']);
      final later = one['later'] as Map<String, dynamic>;
      expect(jam.positionAt(later['at'] as int), later['posMs']);
    }
    expect(JamSnapshot.fromJson(snapshots.last['jam'])!.oneDevice, isNotNull);
    expect(JamAnswer.fromJson(answer('ended'))!.jam!.sounding, isEmpty);
  });

  test('the live messages are read', () {
    final frames = [
      for (final f in (saved['frames'] as List).cast<Map<String, dynamic>>())
        JamFrame.of(f['type'] as String, f)
    ];
    final clock = frames.first! as JamClockFrame;
    expect(clock.t0, 12345);
    expect(clock.serverMs, 1700000000000);
    expect(frames.whereType<JamStateFrame>(), isNotEmpty);
    final over = frames.whereType<JamEndedFrame>().single;
    expect(over.why, JamEndReason.removed);
    expect(JamFrame.of('playback.changed', const {}), isNull);
    expect(JamFrame.of('jam.state', const {'state': 7}), isNull);
  });

  test('half a Jam is no Jam', () {
    final whole = answer('started')['jam'] as Map<String, dynamic>;
    for (final key in [
      'id',
      'rev',
      'transportRev',
      'index',
      'anchor',
      'output',
      'members',
      'queue'
    ]) {
      expect(JamSnapshot.fromJson({...whole}..remove(key)), isNull,
          reason: key);
    }
    expect(
        JamSnapshot.fromJson({
          ...whole,
          'queue': [
            {'entry': 1}
          ]
        }),
        isNull);
    expect(
        JamAnswer.fromJson(const {
          'jam': {'id': 'jm_x'},
          'attached': true
        }),
        isNull);
    expect(JamAnswer.fromJson(const {'attached': true}), isNull);
  });
}
