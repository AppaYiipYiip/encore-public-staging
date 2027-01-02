import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:flutter_test/flutter_test.dart';

/// The server's real answers, saved by `server/encore_server/tests/test_jam_fixtures.py`.
final Map<String, dynamic> saved =
    jsonDecode(File('test/fixtures/server/jam.json').readAsStringSync())
        as Map<String, dynamic>;

String answer(String name) =>
    jsonEncode((saved['answers'] as Map<String, dynamic>)[name]);

class _Server implements HttpClientAdapter {
  final List<RequestOptions> asked = [];
  final List<(int, String)> replies = [];

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    asked.add(options);
    final (status, body) = replies.removeAt(0);
    return ResponseBody.fromString(body, status, headers: {
      Headers.contentTypeHeader: ['application/json'],
    });
  }

  @override
  void close({bool force = false}) {}
}

/// Every command the app can build, with the ids the server's half of this contract knows.
List<JamCommand> everyCommand() => [
      JamCommand.play(),
      JamCommand.pause(),
      JamCommand.seek(2, 1000),
      JamCommand.next(2),
      JamCommand.previous(2),
      JamCommand.jump(3),
      JamCommand.add('sr_9', 'next'),
      JamCommand.add('sr_9', 'end', queued: true),
      JamCommand.add('sr_9', 'end', queued: false),
      JamCommand.remove(3),
      JamCommand.clearAfter(2),
      JamCommand.move(4, null),
      JamCommand.repeat(JamRepeat.all),
      JamCommand.ended(2),
      JamCommand.cannot(2),
      JamCommand.onlySounds(const JamIdent('home', 'dv_friend')),
      JamCommand.everyoneSounds(),
      JamCommand.kick(const JamIdent('home', 'pn_friend')),
      JamCommand.newCode(),
      JamCommand.closed(true),
      JamCommand.end(),
    ];

void main() {
  late _Server server;
  late EncoreApi api;
  late EncoreJamServer jams;
  late List<String> tokens;
  late int forgotten;

  setUp(() {
    server = _Server();
    tokens = ['ed_first', 'ed_second'];
    forgotten = 0;
    api = EncoreApi(
      dio: Dio()..httpClientAdapter = server,
      baseUrl: () => Uri.parse('http://home.test:4540/front/'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      deviceId: 'dv_here',
    )
      ..deviceToken = () async {
        return tokens.isEmpty ? null : tokens.first;
      }
      ..deviceRefused = (_) async {
        forgotten++;
        tokens.removeAt(0);
      };
    jams = EncoreJamServer(api);
  });

  test('leaving with every device says so in the address, not in the path',
      () async {
    server.replies.add((200, answer('nothing')));
    server.replies.add((200, answer('nothing')));
    await jams.leave('jm_1', everywhere: true);
    await jams.leave('jm_1');
    expect(server.asked.map((r) => (r.uri.path, r.uri.query)), [
      ('/front/encore/api/v1/jams/jm_1/me', 'everywhere=true'),
      ('/front/encore/api/v1/jams/jm_1/me', ''),
    ]);
  });

  test('a Jam call is made as this device, without the music server\'s login',
      () async {
    server.replies.add((201, answer('started')));
    final made = await jams.start(
        plays: true,
        ready: true,
        can: const JamCan(nudge: true),
        start: const JamStart(refs: ['sr_1', 'sr_2'], posMs: 1000));
    expect(made.valueOrNull!.code, 'ABCDE-FGHJK');
    final request = server.asked.single;
    expect(request.method, 'POST');
    expect(request.uri.path, '/front/encore/api/v1/jams');
    expect(request.uri.query, isEmpty);
    expect(request.headers['Authorization'], 'Bearer ed_first');
    expect(request.headers.keys.map((k) => k.toLowerCase()),
        isNot(contains('x-encore-device')));
    expect(request.data, {
      'plays': true,
      'ready': true,
      'can': {'nudge': true, 'volume': false},
      'start': {
        'refs': ['sr_1', 'sr_2'],
        'index': 0,
        'posMs': 1000,
        'playing': false
      },
    });
  });

  test('a token the server no longer knows is replaced, once', () async {
    const refused =
        '{"error":{"code":"unauthorized","message":"This device is not signed in any more. Sign in again."}}';
    server.replies.addAll([(401, refused), (200, answer('nothing'))]);
    final now = await jams.current();
    expect(now.valueOrNull!.jam, isNull);
    expect(forgotten, 1);
    expect([for (final r in server.asked) r.headers['Authorization']],
        ['Bearer ed_first', 'Bearer ed_second']);

    tokens = ['ed_third', 'ed_fourth', 'ed_fifth'];
    server.asked.clear();
    server.replies.addAll([(401, refused), (401, refused)]);
    expect((await jams.current()).failureOrNull, isA<AuthFailure>());
    expect(server.asked, hasLength(2), reason: 'not again and again');
  });

  test('with no device sign-in nothing is sent', () async {
    tokens = [];
    expect((await jams.current()).failureOrNull, isA<NetworkFailure>());
    expect(server.asked, isEmpty);
  });

  test('a refusal about the Jam is not a refused sign-in, and says why',
      () async {
    server.replies.add((403, answer('onlyTheHost')));
    final result =
        await jams.send('jm_1', jams.press(JamCommand.end(), baseRev: 3));
    final failure = result.failureOrNull!;
    expect(failure, isA<ServerFailure>());
    expect((failure as ServerFailure).code, 'forbidden');
    expect(failure.message, 'Only the person who started the Jam can do that.');
    expect(forgotten, 0);

    server.replies.add((404, answer('badCode')));
    final wrong = await jams.join(' abcde-fghjk ',
        plays: true, ready: true, can: const JamCan());
    expect(wrong.failureOrNull!.message,
        'That code does not open a Jam. Ask for the current one.');
    expect((server.asked.last.data as Map)['code'], 'abcde-fghjk');
  });

  test('a press keeps its id, so that sending it again does one thing',
      () async {
    final press = jams.press(JamCommand.seek(2, -5), baseRev: 7);
    expect(press.operationId, matches(RegExp(r'^[a-z0-9]{20}$')));
    expect(jams.press(JamCommand.play(), baseRev: 7).operationId,
        isNot(press.operationId));
    server.replies
        .addAll([(200, answer('latePress')), (200, answer('latePress'))]);
    await jams.send('jm_1', press);
    await jams.send('jm_1', press);
    expect(server.asked.first.data, server.asked.last.data);
    expect(server.asked.first.data, {
      'operationId': press.operationId,
      'baseRev': 7,
      'command': {'op': 'seek', 'entry': 2, 'posMs': 0},
    });
  });

  test('the commands are written down for the server to take them', () {
    final text = '${const JsonEncoder.withIndent(' ').convert([
          for (final c in everyCommand()) c.json
        ])}\n';
    final file = File('test/fixtures/server/jam-app-commands.json');
    if (Platform.environment['ENCORE_WRITE_FIXTURES'] == '1') {
      file.writeAsStringSync(text);
    }
    expect(file.readAsStringSync().replaceAll('\r\n', '\n'), text,
        reason:
            'write it again (ENCORE_WRITE_FIXTURES=1) and run the server test that reads it');
  });
}
