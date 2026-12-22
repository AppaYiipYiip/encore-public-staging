import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:encore/domain/server_reachability.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_http.dart';
import '../support/fake_subsonic_server.dart';
import '../support/signing_identity.dart';

/// Everything a phone can reach, as the network would behave: the address `home.test` is a server (or an impostor), an address under
/// `.invalid` can never be reached, and every request that arrives is written down.
class _Door implements HttpClientAdapter {
  _Door(this.music, {this.signer, this.claimId});

  final FakeSubsonicServer music;

  /// The key of whatever answers at `home.test`; `null`: a server with no key (an older one, or a plain music server).
  SigningIdentity? signer;

  /// An impostor that says it is somebody else's id.
  String? claimId;

  /// What `GET /encore/api/v1/server` answers (signed in); `null`: not found.
  Map<String, Object?>? serverAnswer;

  /// A gateway in front of the server (a reverse proxy, a tunnel such as Tailscale Funnel) and the status it answers with while the server behind
  /// it is stopped; `null`: no gateway is in the way and the server answers (B-132).
  int? gatewayStatus;

  final List<RequestOptions> seen = [];

  List<RequestOptions> toHome() =>
      seen.where((r) => r.uri.host == 'home.test').toList();

  ResponseBody _json(Object body, [int status = 200]) =>
      ResponseBody.fromString(jsonEncode(body), status, headers: {
        Headers.contentTypeHeader: ['application/json'],
      });

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    seen.add(options);
    if (options.uri.host.endsWith('.invalid')) {
      throw DioException.connectionError(
          requestOptions: options, reason: 'no such host');
    }
    final gateway = gatewayStatus;
    if (gateway != null && options.uri.host == 'home.test') {
      return ResponseBody.fromString('', gateway);
    }
    final path = options.uri.path;
    if (path == '/encore/api/v1/info') {
      final key = signer;
      if (key == null) return _json({'message': 'not found'}, 404);
      return _json(await key.answer(options.uri.queryParameters['challenge']!,
          claimId: claimId));
    }
    if (path == '/encore/api/v1/server') {
      final answer = serverAnswer;
      return answer == null
          ? _json({
              'error': {'code': 'not_found'}
            }, 404)
          : _json(answer);
    }
    if (path == '/rest/ping.view') {
      return _json({
        'subsonic-response': {
          'status': 'failed',
          'type': 'navidrome',
          'error': {'code': 10, 'message': "missing parameter: 'u'"}
        }
      });
    }
    return music.adapter.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  late AppDatabase db;
  late _Door door;
  late ServerRow server;
  late ServerSession session;
  final real = SigningIdentity(1);
  final other = SigningIdentity(100);

  /// A phone with one saved address, `home.test`, and the server's key pinned or not.
  Future<void> start(
      {String? pinned,
      SigningIdentity? signer,
      String? claimId,
      bool encore = false,
      String host = 'home.test',
      String savedName = 'Home'}) async {
    db = AppDatabase(NativeDatabase.memory());
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: savedName,
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://$host:4540"}]',
          capabilitiesJson: Value(jsonEncode({
            if (pinned != null) 'serverId': pinned,
            if (encore) 'encore': true,
          })),
          createdAtMs: 0,
        ));
    server = await (db.select(db.servers)..where((s) => s.id.equals(id)))
        .getSingle();
    door = _Door(FakeSubsonicServer()..seed(songCount: 3, albumCount: 1),
        signer: signer, claimId: claimId);
    session = await ServerSession.create(
        db: db,
        server: server,
        password: 'hunter2-hunter2',
        dio: Dio()..httpClientAdapter = door);
  }

  tearDown(() async {
    await session.dispose();
    await db.close();
  });

  Future<Map<String, Object?>> capabilities() async => (jsonDecode(
          (await (db.select(db.servers)..where((s) => s.id.equals(server.id)))
                  .getSingle())
              .capabilitiesJson) as Map)
      .cast();

  bool carriesACredential(RequestOptions r) =>
      r.headers.keys.any((k) => k.toLowerCase().contains('auth')) ||
      r.uri.queryParameters.keys
          .any((k) => const {'u', 't', 's', 'p'}.contains(k));

  test('before an address has proved itself, a request does not reach it',
      () async {
    await start(pinned: await real.id(), signer: real);

    final result = await session.client.ping();

    expect(result, isA<Err<Object?>>());
    expect(door.toHome().where((r) => r.uri.path != '/encore/api/v1/info'),
        isEmpty,
        reason: 'nothing but the question "who are you?" went to the address');
    expect(session.endpoints.currentUrl, EndpointResolver.unverifiedUrl);
  });

  test(
      'what a session asks in its first moments waits for an address to prove itself instead of failing for good (QA round 1, R1-1)',
      () async {
    await start(pinned: await real.id(), signer: real, encore: true);

    await session.whenAddressKnown();
    final result = await session.encore.me();

    expect(session.endpoints.isVerified, isTrue);
    expect(result.failureOrNull, isNot(isA<NetworkFailure>()),
        reason: 'the ask reached the address (this fake has no /me)');
    expect(door.toHome().any((r) => r.uri.path == '/encore/api/v1/me'), isTrue);
  });

  test(
      'the extension list is asked of the address that proved itself, not of the dead one (F-B03)',
      () async {
    await start(pinned: await real.id(), signer: real, encore: true);
    door.music.adapter.routes['getOpenSubsonicExtensions'] =
        (_) => FakeResponse.json(subsonicOk({
              'openSubsonicExtensions': [
                {
                  'name': 'songLyrics',
                  'versions': [1, 2],
                },
              ],
            }));

    await session.start();
    for (var i = 0;
        i < 200 && !session.client.extensions.contains('songLyrics');
        i++) {
      await Future<void>.delayed(const Duration(milliseconds: 10));
    }

    expect(session.client.extensions, contains('songLyrics'),
        reason: 'the one-shot ask must not be lost to the address race');
    final asked = door.seen
        .where((r) => r.uri.path.endsWith('/getOpenSubsonicExtensions'))
        .map((r) => r.uri.host);
    expect(asked, isNotEmpty);
    expect(asked, everyElement('home.test'),
        reason: 'nothing was asked of an address that has not proved itself');
  });

  test(
      'an impostor at the saved address is asked who it is, answers wrongly and is never sent a login, a token or a request',
      () async {
    // The phone knows the server by the key of `real`; at this address now answers `other`, which copies the id.
    await start(
        pinned: await real.id(), signer: other, claimId: await real.id());

    final winner = await session.endpoints.resolve();
    final result = await session.client.ping();

    expect(winner, isNull);
    expect(session.endpoints.finding, ServerFinding.anotherServer);
    expect(session.endpoints.currentUrl, EndpointResolver.unverifiedUrl);
    expect(result, isA<Err<Object?>>());
    final sent = door.toHome();
    expect(sent, isNotEmpty, reason: 'it was asked');
    for (final request in sent) {
      expect(request.uri.path, '/encore/api/v1/info');
      expect(request.uri.queryParameters.keys, ['challenge']);
      expect(carriesACredential(request), isFalse);
      expect('${request.data}', isNot(contains('hunter2')));
    }
  });

  test(
      'CN-11: the address that answered as another server is named, so the person can be told',
      () async {
    await start(
        pinned: await real.id(), signer: other, claimId: await real.id());

    await session.endpoints.resolve();

    expect(session.endpoints.anotherServerAt?.host, 'home.test');
  });

  test(
      'CN-11: an address that does not answer at all is not named as another server',
      () async {
    await start(pinned: await real.id(), signer: real, host: 'gone.invalid');

    await session.endpoints.resolve();

    expect(session.endpoints.finding, ServerFinding.silent);
    expect(session.endpoints.anotherServerAt, isNull);
  });

  test(
      'B-132: a gateway that answers for a stopped server is not another server: the address is silent, the state is "server away", nothing is named',
      () async {
    await start(pinned: await real.id(), signer: real);
    door.gatewayStatus =
        502; // the Encore container is stopped; the tunnel in front of it still answers

    await session.endpoints.resolve();

    expect(session.endpoints.anotherServerAt, isNull);
    expect(session.endpoints.finding, ServerFinding.silent);
    expect(
        reachabilityOf(
            hasNetwork: true,
            finding: session.endpoints.finding,
            internetFound: true),
        ServerReachability.serverAway,
        reason:
            'the strip says it cannot reach the server, never "Another server answers"');

    door.gatewayStatus = null; // the server is back
    await session.endpoints.resolve();

    expect(session.endpoints.finding, ServerFinding.answering);
  });

  test(
      'CN-11: the server that proves its key is never named, and what was named before is forgotten',
      () async {
    await start(pinned: await real.id(), signer: other);
    await session.endpoints.resolve();
    expect(session.endpoints.anotherServerAt, isNotNull);

    door.signer = real; // the same address now answers as the server
    await session.endpoints.resolve();

    expect(session.endpoints.anotherServerAt, isNull);
    expect(session.endpoints.finding, ServerFinding.answering);
  });

  test(
      'a different server with its own honest key at that address is not this server either',
      () async {
    await start(pinned: await real.id(), signer: other);

    expect(await session.endpoints.resolve(), isNull);
    await session.client.ping();

    expect(door.toHome().where((r) => r.uri.path != '/encore/api/v1/info'),
        isEmpty);
  });

  test(
      'a server whose key is pinned cannot get itself accepted by saying it has no key',
      () async {
    await start(pinned: await real.id(), signer: null);

    expect(await session.endpoints.resolve(), isNull);
    expect(session.endpoints.currentUrl, EndpointResolver.unverifiedUrl);
  });

  test(
      'the server that proves its key is used, and only then does the login go to it',
      () async {
    await start(pinned: await real.id(), signer: real);

    final winner = await session.endpoints.resolve();
    final result = await session.client.ping();

    expect(winner, isNotNull);
    expect(session.endpoints.currentUrl.host, 'home.test');
    expect(result, isA<Ok<Object?>>());
    final sent = door.toHome();
    expect(sent.first.uri.path, '/encore/api/v1/info');
    expect(carriesACredential(sent.first), isFalse,
        reason: 'the question that proves the server carries no login');
    final after = sent.where((r) => r.uri.path != '/encore/api/v1/info');
    expect(after, isNotEmpty);
    expect(after.every(carriesACredential), isTrue,
        reason: 'only after the proof does the usual login ride along');
  });

  test(
      'a phone that had no key for the server learns it the first time the server proves one',
      () async {
    await start(pinned: null, signer: real);
    expect((await capabilities()).containsKey('serverId'), isFalse);

    await session.endpoints.resolve();
    await Future<void>.delayed(const Duration(milliseconds: 50));

    expect((await capabilities())['serverId'], await real.id());
  });

  test('once learned, the key is the one that counts', () async {
    await start(pinned: null, signer: real);
    await session.endpoints.resolve();
    await Future<void>.delayed(const Duration(milliseconds: 50));
    expect(session.endpoints.currentUrl.host, 'home.test');

    door.signer = other; // the same address, later, somebody else
    final winner = await session.endpoints.resolve();

    expect(winner, isNull);
    expect(session.endpoints.currentUrl, EndpointResolver.unverifiedUrl);
  });

  test(
      'an older server that has no key at all is used as before when nothing is pinned',
      () async {
    await start(pinned: null, signer: null);

    final winner = await session.endpoints.resolve();
    final result = await session.client.ping();

    expect(winner, isNotNull);
    expect(result, isA<Ok<Object?>>());
    final questions = door.toHome().where((r) =>
        r.uri.path == '/encore/api/v1/info' || r.uri.path == '/rest/ping.view');
    expect(questions.where(carriesACredential), isEmpty,
        reason: 'even a server with no key is recognised without a login');
  });

  test(
      'when the network changes nothing is sent until the address has proved itself again',
      () async {
    await start(pinned: await real.id(), signer: real);
    await session.endpoints.resolve();
    expect(await session.client.ping(), isA<Ok<Object?>>());

    session.endpoints.invalidate(); // Wi-Fi to mobile data, a café, anywhere
    door.seen.clear();
    final during = await session.client.ping();

    expect(during, isA<Err<Object?>>());
    expect(door.toHome(), isEmpty,
        reason: 'not one request went to the old address');
    await session.endpoints.resolve();
    expect(await session.client.ping(), isA<Ok<Object?>>());
  });

  group('the addresses the server tells the phone', () {
    const away = 'https://encore-home.tail1234.ts.net';

    Map<String, Object?> told(String id, List<(String, String)> addresses,
            {String name = 'Home music'}) =>
        {
          'serverId': id,
          'name': name,
          'addresses': [
            for (final a in addresses) {'kind': a.$1, 'url': a.$2}
          ],
        };

    Future<void> learnFrom(List<(String, String)> addresses,
        {String? id,
        String name = 'Home music',
        String savedName = 'Home'}) async {
      await start(
          pinned: await real.id(),
          signer: real,
          encore: true,
          savedName: savedName);
      door.serverAnswer = told(id ?? await real.id(), addresses, name: name);
      await session.endpoints.resolve();
      await session.refreshAddresses();
    }

    Future<ServerRow> saved() =>
        (db.select(db.servers)..where((x) => x.id.equals(server.id)))
            .getSingle();

    test(
        'an address the server names is added as a candidate and remembered, not put in the person\'s own list',
        () async {
      await learnFrom([('home', 'http://192.168.1.50:4540'), ('away', away)]);

      expect(session.endpoints.candidates.map((e) => e.url.toString()),
          contains(away));
      final away1 = session.endpoints.candidates
          .firstWhere((e) => e.url.host == 'encore-home.tail1234.ts.net');
      expect(away1.label, 'Away');
      final row = await (db.select(db.servers)
            ..where((x) => x.id.equals(server.id)))
          .getSingle();
      expect(learnedAddresses(row).map((e) => e.url.host),
          contains('encore-home.tail1234.ts.net'));
      expect(row.endpointsJson, server.endpointsJson,
          reason: 'the list the person typed is left alone');
    });

    test(
        'it is only a candidate: nothing is sent to it before it has proved itself',
        () async {
      await learnFrom([('away', away)]);

      expect(session.endpoints.currentUrl.host,
          isNot('encore-home.tail1234.ts.net'));
      expect(
          door.seen.where((r) => r.uri.host == 'encore-home.tail1234.ts.net'),
          isEmpty);
    });

    test(
        'a plain http address on the internet is not taken, as when it is typed',
        () async {
      await learnFrom([('away', 'http://203.0.113.9:4533')]);

      expect(session.endpoints.candidates.map((e) => e.url.host),
          isNot(contains('203.0.113.9')));
    });

    test(
        'a list that comes with another key than the one this phone knows is ignored',
        () async {
      await learnFrom([('away', away)], id: await other.id());

      expect(session.endpoints.candidates.map((e) => e.url.host),
          isNot(contains('encore-home.tail1234.ts.net')));
    });

    test('what was learned is used the next time the session is built',
        () async {
      await learnFrom([('away', away)]);
      final row = await (db.select(db.servers)
            ..where((x) => x.id.equals(server.id)))
          .getSingle();

      final again = await ServerSession.create(
          db: db,
          server: row,
          password: 'hunter2-hunter2',
          dio: Dio()..httpClientAdapter = door);
      addTearDown(again.dispose);

      expect(again.endpoints.candidates.map((e) => e.url.host),
          contains('encore-home.tail1234.ts.net'));
    });

    test('a server that has nothing to say leaves everything as it was',
        () async {
      await start(pinned: await real.id(), signer: real, encore: true);
      door.serverAnswer = null;
      await session.endpoints.resolve();

      await session.refreshAddresses();

      expect(session.endpoints.candidates, hasLength(1));
    });

    test(
        'F-16: the old made-up default is replaced by the name the server reports',
        () async {
      await learnFrom([('away', away)], savedName: 'My music server');

      final row = await saved();
      expect(row.name, 'Home music');
      expect(server.name, 'My music server',
          reason: 'the row read before was the old name');
    });

    test('F-16: a server renamed by its Host is named right on the phone',
        () async {
      await learnFrom([('away', away)], savedName: 'The old name');

      expect((await saved()).name, 'Home music');
    });

    test('F-16: an empty or blank name from the server changes nothing',
        () async {
      await learnFrom([('away', away)],
          name: '   ', savedName: 'My music server');

      expect((await saved()).name, 'My music server');
    });

    test('F-16: a name in another script or with emoji is kept exactly',
        () async {
      const name = 'بيت الموسيقى 🎵';
      await learnFrom([('away', away)],
          name: name, savedName: 'My music server');

      expect((await saved()).name, name);
    });

    test('F-16: a hostile name is made one clean line of at most 60 characters',
        () async {
      await learnFrom([('away', away)],
          name: '${'A' * 5000}\n\u0000\u202E', savedName: 'My music server');

      expect((await saved()).name, '${'A' * 60}…');
    });

    test(
        'F-16: two servers saved under one name: only the one whose session it is is renamed',
        () async {
      await start(
          pinned: await real.id(),
          signer: real,
          encore: true,
          savedName: 'My music server');
      final other = await db.into(db.servers).insert(ServersCompanion.insert(
            name: 'My music server',
            username: 'somebody-else',
            endpointsJson: '[{"label":"Home","url":"http://other.test:4540"}]',
            createdAtMs: 0,
          ));
      door.serverAnswer = told(await real.id(), [('away', away)]);
      await session.endpoints.resolve();
      await session.refreshAddresses();

      expect((await saved()).name, 'Home music');
      expect(
          (await (db.select(db.servers)..where((x) => x.id.equals(other)))
                  .getSingle())
              .name,
          'My music server');
    });
  });
}
