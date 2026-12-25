import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_encore_server.dart';
import '../support/fake_subsonic_server.dart';

/// One address, two servers behind it: the music server's `/rest/...` and the Encore server's `/encore/...`.
class _Door implements HttpClientAdapter {
  _Door(this.music, this.encore);

  final FakeSubsonicServer music;
  final FakeEncoreServer encore;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    if (options.uri.path.startsWith('/encore/')) {
      return encore.adapter.fetch(options, requestStream, cancelFuture);
    }
    return music.adapter.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

/// A line that sometimes does not answer at all (a cold start before an
/// address has proved itself, or the server being away).
class _Unreachable implements HttpClientAdapter {
  _Unreachable(this.door, {required this.unreachable});

  final _Door door;
  final bool Function(Uri url) unreachable;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    if (unreachable(options.uri)) {
      return Future.error(DioException.connectionError(
          requestOptions: options,
          reason: 'nothing answers at ${options.uri.host}'));
    }
    return door.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

/// The door, with `/info` answered by something that is not the server: a
/// gateway's 200 with an empty body, `{}`, or any non-map JSON. [answer] is what
/// it says; null passes the door through.
class _NotTheServersInfo implements HttpClientAdapter {
  _NotTheServersInfo(this.door);

  final _Door door;

  /// What `/encore/api/v1/info` answers, or null for the server's own answer.
  Object? answer;
  int asked = 0;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    final answer = this.answer;
    if (answer != null && options.uri.path.endsWith('/encore/api/v1/info')) {
      asked++;
      return Future.value(ResponseBody.fromString(
          answer is String ? answer : jsonEncode(answer), 200,
          headers: {
            Headers.contentTypeHeader: ['application/json'],
          }));
    }
    return door.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

/// The server's feature words (`GET info`) are what the app may offer
/// (`playlist-edit`, `device-auth`, `lyrics`, `jam`...). They must be learned
/// whatever the start looked like, kept while the line is down, and re-learned
/// when the server answers again - never lost for the whole session by one
/// early failure.
void main() {
  late AppDatabase db;

  setUp(() => db = AppDatabase(NativeDatabase.memory()));
  tearDown(() async => db.close());

  Future<ServerRow> aServer({
    String endpoints = '[{"label":"Home","url":"http://home.test:4540"}]',
    Map<String, Object?> capabilities = const {'encore': true},
  }) async {
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home',
          username: 'tester',
          endpointsJson: endpoints,
          capabilitiesJson: Value(jsonEncode(capabilities)),
          createdAtMs: 0,
        ));
    return (db.select(db.servers)..where((s) => s.id.equals(id))).getSingle();
  }

  Future<void> until(bool Function() done, {int tries = 400}) async {
    for (var i = 0; i < tries && !done(); i++) {
      await Future<void>.delayed(const Duration(milliseconds: 15));
    }
  }

  test('the feature words are learned when the first address does not answer',
      () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    // The server stands at the second address only: the first is silent, and
    // the reserved `unverified.invalid` (used before an address has proved
    // itself) can never be reached.
    final addresses = _Unreachable(_Door(music, encore),
        unreachable: (url) => url.host != 'away.test');
    final server = await aServer(
        endpoints:
            '[{"label":"Home","url":"http://home.test:4540"},{"label":"Away","url":"http://away.test:4540"}]');
    final session = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        dio: Dio()..httpClientAdapter = addresses);
    addTearDown(session.dispose);

    await session.start();
    await until(() => session.serverFeatures.contains('device-auth'));

    expect(session.serverFeatures, contains('device-auth'),
        reason:
            'the server at the second address listed it; one ask made before any address was proved must not be the only one');
  });

  test('the feature words are learned when the server answers again', () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    var reachable = false;
    final addresses =
        _Unreachable(_Door(music, encore), unreachable: (_) => !reachable);
    final server = await aServer();
    final session = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = addresses);
    addTearDown(session.dispose);

    await session.start();
    await pumpEventQueue();
    expect(session.serverFeatures, isEmpty,
        reason: 'the server did not answer at all at the start');

    reachable = true;
    await session.client.ping();

    await until(() => session.serverFeatures.contains('device-auth'));
    expect(session.serverFeatures, contains('device-auth'),
        reason:
            'an ordinary call got through, so the server answers: what it offers must be asked again, without a restart');
  });

  test('a late answer is told to whoever decides at build time', () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    var reachable = false;
    final addresses =
        _Unreachable(_Door(music, encore), unreachable: (_) => !reachable);
    final server = await aServer();
    final session = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = addresses);
    addTearDown(session.dispose);
    final told = <Set<String>>[];
    session.featureChanges.listen(told.add);

    await session.start();
    await pumpEventQueue();
    expect(told, isEmpty, reason: 'nothing has been learned yet');

    reachable = true;
    await session.client.ping();
    await until(() => told.isNotEmpty);

    expect(told.last, contains('device-auth'),
        reason:
            'the words arrived after the first build: a screen that decided by them must hear of it');
  });

  test('a start with no line keeps the words the last session learned',
      () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    var reachable = true;
    final addresses =
        _Unreachable(_Door(music, encore), unreachable: (_) => !reachable);
    final server = await aServer();

    final first = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = addresses);
    await first.start();
    await until(() => first.serverFeatures.contains('device-auth'));
    expect(first.serverFeatures, contains('device-auth'));
    await first.dispose();

    reachable = false;
    final second = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = addresses);
    addTearDown(second.dispose);

    expect(second.serverFeatures, contains('device-auth'),
        reason:
            'a server does not lose what it can do while the line is down: a start with no connection must not hide playlist-edit, lyrics or the rest');
    await second.start();
    expect(second.serverFeatures, contains('device-auth'),
        reason: 'the failed ask keeps the words it already had');
  });

  test(
      'a 200 that is not the server\'s answer keeps the words, and does not store over them',
      () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    final door = _Door(music, encore);
    final line = _NotTheServersInfo(door);
    final server = await aServer();

    final first = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = line);
    await first.start();
    await until(() => first.serverFeatures.contains('device-auth'));
    expect(first.serverFeatures, contains('device-auth'));
    await first.dispose();

    // A gateway answers 200 with an empty body (also `{}` or a list: anything
    // `EncoreApi._send` reads as `{}`) while the phone starts again.
    for (final notAnAnswer in <String>['', '{}', '[]']) {
      line.answer = notAnAnswer;
      line.asked = 0;
      final second = await ServerSession.create(
          db: db,
          server: server,
          password: 'x',
          verifyAddresses: false,
          dio: Dio()..httpClientAdapter = line);
      addTearDown(second.dispose);
      await second.start();
      await until(() => line.asked > 0);
      await pumpEventQueue();
      expect(second.serverFeatures, contains('device-auth'),
          reason:
              '`$notAnAnswer` carries no apiVersion: it says nothing about the server');
    }

    line.answer = null;
    final third = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()
          ..httpClientAdapter = _Unreachable(door, unreachable: (_) => true));
    addTearDown(third.dispose);
    expect(third.serverFeatures, contains('device-auth'),
        reason: 'what was stored was not overwritten by a non-answer');
  });

  test(
      'a real answer with fewer words replaces the set: a downgrade is not merged',
      () async {
    final music = FakeSubsonicServer()..seed(songCount: 2, albumCount: 1);
    final encore = FakeEncoreServer();
    final door = _Door(music, encore);
    final line = _NotTheServersInfo(door);
    final server = await aServer();

    final first = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = line);
    await first.start();
    await until(() => first.serverFeatures.contains('device-auth'));
    await first.dispose();

    line.answer = {
      'apiVersion': '1.0',
      'features': ['library', 'refs'],
    };
    final second = await ServerSession.create(
        db: db,
        server: server,
        password: 'x',
        verifyAddresses: false,
        dio: Dio()..httpClientAdapter = line);
    addTearDown(second.dispose);
    await second.start();
    await until(() => !second.serverFeatures.contains('device-auth'));
    await pumpEventQueue();

    expect(second.serverFeatures, {'library', 'refs'},
        reason:
            'a server that dropped words is believed, not merged with the old set');
  });
}
