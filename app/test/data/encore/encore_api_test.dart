import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';

EncoreApi apiFor(FakeEncoreServer server, {String? deviceId}) {
  final dio = Dio()..httpClientAdapter = server.adapter;
  return EncoreApi(
    dio: dio,
    baseUrl: () => Uri.parse('http://home.test:4540'),
    auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
    deviceId: deviceId,
  );
}

/// What the Wi-Fi of a cafe or a station answers instead of the server: a web page asking the visitor to sign in.
class _Portal implements HttpClientAdapter {
  _Portal(this.status);

  final int status;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
          Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async =>
      ResponseBody.fromString(
          '<html><body>Sign in to the Wi-Fi network</body></html>', status,
          headers: {
            Headers.contentTypeHeader: ['text/html'],
          });

  @override
  void close({bool force = false}) {}
}

/// A stream address answered with a canned reply, remembering what it was asked.
class _Canned implements HttpClientAdapter {
  _Canned(this.status, this.body, {this.throwing = false});

  final int status;
  final String body;
  final bool throwing;
  final List<RequestOptions> asked = [];

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    asked.add(options);
    if (throwing) {
      throw DioException.connectionError(
          requestOptions: options, reason: 'unreachable');
    }
    return ResponseBody.fromString(body, status, headers: {
      Headers.contentTypeHeader: ['application/json'],
    });
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  late FakeEncoreServer server;
  late EncoreApi api;

  group('why the server will not play a song', () {
    final address =
        Uri.parse('http://home.test:4540/encore/stream/sr_1?p=p&e=9&sig=s');

    EncoreApi over(_Canned canned) => EncoreApi(
          dio: Dio()..httpClientAdapter = canned,
          baseUrl: () => Uri.parse('http://home.test:4540'),
          auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        );

    test('a song the server cannot find is a permanent refusal, in its words',
        () async {
      final canned = _Canned(
          404,
          '{"error":{"code":"song_unavailable","message":"Nothing matching that song was found.",'
          '"retryable":false,"retryAfterMs":null,"details":{"reason":"not_found"}}}');

      final why = await over(canned).streamRefusal(address);

      expect(why!.permanent, isTrue);
      expect(why.message, 'Nothing matching that song was found.');
      expect(why.reason, 'not_found');
      expect(canned.asked.single.headers['Range'], 'bytes=0-0',
          reason: 'only the first byte is asked for');
    });

    test('a resting source is a refusal that may pass', () async {
      final why = await over(_Canned(
              503,
              '{"error":{"code":"source_busy","message":"YouTube is resting.",'
              '"retryable":true,"retryAfterMs":60000,"details":{}}}'))
          .streamRefusal(address);

      expect(why!.permanent, isFalse);
      expect(why.message, 'YouTube is resting.');
    });

    test('a stream that answers is no refusal', () async {
      expect(await over(_Canned(206, 'x')).streamRefusal(address), isNull);
      expect(await over(_Canned(200, 'x')).streamRefusal(address), isNull);
    });

    test(
        'an answer that is not the server\'s error shape, and a server that '
        'cannot be reached, say nothing about the song', () async {
      expect(
          await over(_Canned(404, '<html>nope</html>')).streamRefusal(address),
          isNull);
      expect(await over(_Canned(0, '', throwing: true)).streamRefusal(address),
          isNull);
    });
  });

  test('playlist export asks the Encore server for the file', () async {
    final canned = _Canned(200, 'title\r\n');
    final result = await EncoreApi(
      dio: Dio()..httpClientAdapter = canned,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
    ).exportPlaylist('pl_00000000000000000000000000');

    expect(result.getOrThrow(), 'title\r\n');
    expect(canned.asked.single.uri.path,
        '/encore/api/v1/playlists/pl_00000000000000000000000000/export');
  });

  test(
      'playlist export with device-auth carries the Bearer and no login in the address',
      () async {
    final canned = _Canned(200, 'title\r\n');
    final api = EncoreApi(
      dio: Dio()..httpClientAdapter = canned,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
    );
    api.deviceAuth = () => true;
    api.savedDeviceToken = () async => 'ed_phone';

    await api.exportPlaylist('pl_00000000000000000000000000');

    final request = canned.asked.single;
    expect(request.headers['authorization'], 'Bearer ed_phone');
    expect(request.uri.queryParameters, isEmpty,
        reason: 'no u, t or s anywhere in the address');
  });

  group(
      'a Wi-Fi sign-in page answering instead of the server (field test 2026-10-31)',
      () {
    EncoreApi behind(int status) => EncoreApi(
          dio: Dio()..httpClientAdapter = _Portal(status),
          baseUrl: () => Uri.parse('http://home.test:4540'),
          auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        );

    test('a page is not an answer: nothing is read from it', () async {
      final result = await behind(200).me();

      expect(result, isA<Err<Object?>>(),
          reason: 'an empty person with the role of a guest is not who I am');
      expect(result.failureOrNull, isNot(isA<AuthFailure>()));
    });

    test(
        'a page is a network that is not the server for info(), and a definite "no such API here" for detect() (AUDIT B-78)',
        () async {
      expect((await behind(200).info()).failureOrNull, isA<NetworkFailure>(),
          reason:
              'every ordinary caller: a sign-in page is not the server, and not a plain music server either');
      expect((await behind(200).detect()).failureOrNull, isA<NotFoundFailure>(),
          reason:
              'asked of an address that has already proved itself: a page of its own instead of the API means there is no Encore server');
    });

    test('a refusal that is not the own of the server is not "sign in again"',
        () async {
      for (final status in [401, 403]) {
        final result = await behind(status).me();

        expect(result.failureOrNull, isA<NetworkFailure>(),
            reason: 'status $status from a page: this is not your server');
      }
    });
  });

  setUp(() {
    server = FakeEncoreServer();
    api = apiFor(server);
  });

  test('info says what the server is and carries no login', () async {
    final info = (await api.info()).getOrThrow();

    expect(info.hasRefs, isTrue);
    expect(info.youtubeState, 'ok');
    final request = server.adapter.requests.single;
    expect(request.uri.path, '/encore/api/v1/info');
    expect(request.uri.queryParameters['u'], 'tester',
        reason: 'the music server\'s token login rides along on every call');
  });

  test('resolving a song gives it a ref, and the same song again the same ref',
      () async {
    const song = {
      'title': 'Weird Fishes',
      'artists': ['Radiohead'],
      'album': 'In Rainbows',
      'durationMs': 318000
    };

    final first = (await api.resolve([song])).getOrThrow().single;
    final again = (await api.resolve([song])).getOrThrow().single;

    expect(first.id, startsWith('sr_'));
    expect(again.id, first.id);
    expect(first.artist, 'Radiohead');
    expect(first.durationSec, 318);
    expect(first.file, isNull);
  });

  test('a song the server keeps arrives with the music server\'s ids',
      () async {
    final id = server.addRef('Nude', 'Radiohead',
        album: 'In Rainbows',
        fileId: 'nd-1',
        meta: {
          'albumId': 'al-7',
          'artistId': 'ar-3',
          'coverArt': 'al-7',
          'size': 4499697,
          'suffix': 'opus'
        });

    final ref = (await api.ref(id)).getOrThrow();

    expect(ref.file!.navidromeSongId, 'nd-1');
    expect(ref.file!.albumId, 'al-7');
    expect(ref.file!.coverArt, 'al-7');
    expect(ref.file!.size, 4499697);
    expect(ref.file!.suffix, 'opus');
  });

  test('likes are a set: liking twice is one like, unliking removes it',
      () async {
    final id = server.addRef('Nude', 'Radiohead');

    await api.like(id);
    await api.like(id);
    expect(server.likes.keys, [id]);

    await api.unlike(id);
    expect(server.likes, isEmpty);
  });

  test('changes are the state now, after a cursor', () async {
    final a = server.addRef('A', 'X');
    final b = server.addRef('B', 'X');
    await api.like(a);
    final first = (await api.changes(since: '0')).getOrThrow();
    await api.like(b);
    await api.unlike(a);
    final next = (await api.changes(since: first.cursor)).getOrThrow();

    expect([for (final l in first.likes) (l.ref, l.removed)], [(a, false)]);
    expect([for (final l in next.likes) (l.ref, l.removed)],
        [(a, true), (b, false)]);
    expect([for (final r in next.refs) r.id], [b],
        reason: 'only songs that are still wanted come with their data');
  });

  test(
      'playlists: made with an id of the phone\'s own, entries added, moved and removed',
      () async {
    final a = server.addRef('A', 'X');
    final b = server.addRef('B', 'X');

    (await api.createPlaylist('pl_${'1' * 26}', 'Road trip')).getOrThrow();
    (await api.createPlaylist('pl_${'1' * 26}', 'Road trip'))
        .getOrThrow(); // a retry
    (await api.addEntries('pl_${'1' * 26}', [
      (ref: a, entryId: 'pe_${'a' * 26}'),
      (ref: b, entryId: 'pe_${'b' * 26}')
    ]))
        .getOrThrow();
    (await api.addEntries(
            'pl_${'1' * 26}', [(ref: a, entryId: 'pe_${'a' * 26}')]))
        .getOrThrow(); // a retry
    expect(server.playlists, hasLength(1));
    expect(server.entries['pl_${'1' * 26}'], hasLength(2));

    (await api.reorder('pl_${'1' * 26}', ['pe_${'b' * 26}', 'pe_${'a' * 26}']))
        .getOrThrow();
    (await api.removeEntries('pl_${'1' * 26}', ['pe_${'a' * 26}']))
        .getOrThrow();
    (await api.renamePlaylist('pl_${'1' * 26}', 'Better')).getOrThrow();

    final changes = (await api.changes(since: '0')).getOrThrow();
    expect(changes.playlists.single.name, 'Better');
    expect({
      for (final e in changes.entries) e.id: (e.deleted, e.position)
    }, {
      'pe_${'a' * 26}': (true, 2.0),
      'pe_${'b' * 26}': (false, 1.0),
    });
  });

  test('plays are reported once however often they are sent', () async {
    final id = server.addRef('A', 'X');

    (await api.play(id: 'p1', refId: id, atMs: 5, msPlayed: 200000))
        .getOrThrow();
    (await api.play(id: 'p1', refId: id, atMs: 5, msPlayed: 200000))
        .getOrThrow();

    expect(server.plays, hasLength(1));
  });

  test(
      'the stream address of a song is made absolute against the server\'s address',
      () async {
    final id = server.addRef('A', 'X');

    final url = (await api.streamUrl(id)).getOrThrow();

    expect(url.host, 'home.test');
    expect(url.port, 4540);
    expect(url.path, '/encore/stream/$id');
  });

  test(
      'the next songs of the queue are named to the server so it can make them ready, and it says how many it took (P1-04)',
      () async {
    final a = server.addRef('A', 'X');
    final b = server.addRef('B', 'Y');

    final taken = (await api.prepare([a, b, 'sr_nobody'])).getOrThrow();

    expect(server.prepareAsked, [
      [a, b, 'sr_nobody']
    ]);
    expect(taken, 2);
  });

  test('the address of a song says when it stops working', () async {
    final id = server.addRef('A', 'X');

    final address = (await api.streamAddress(id)).getOrThrow();

    expect(address.url.queryParameters['sig'], 'abc');
  });

  test(
      'an address lives as long as the server says it does, counted by the '
      "phone's own clock (a phone whose clock is out keeps no dead address)",
      () async {
    final id = server.addRef('A', 'X');
    final phoneNow = DateTime.utc(2030, 1, 1, 12);
    final skewed = EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      clock: () => phoneNow,
    );

    // The fake server says it is `clockMs` and that the address ends at 9999999999000.
    final address = (await skewed.streamAddress(id)).getOrThrow();

    expect(address.expiresAt,
        phoneNow.add(Duration(milliseconds: 9999999999000 - server.clockMs)));
  });

  test('one ticket opens every picture, and says when it ends', () async {
    final pass = (await api.coverPass()).getOrThrow();

    expect(pass.person, 'pn_x');
    expect(pass.signature, 'coversig');
    expect(pass.expires, 9999999999,
        reason: 'the end exactly as the server signed it (audit B-115)');
    expect(
        pass.expiresAt.isAfter(DateTime.now().add(const Duration(days: 365))),
        isTrue);
    expect(
        server.adapter.requests.single.uri.path, '/encore/api/v1/covers/pass');
  });

  test('the files feed lists what the server keeps, then only what changed',
      () async {
    final a = server.addRef('A', 'X', fileId: 'nd-1');
    final first = (await api.files(since: '0')).getOrThrow();
    server.addRef('B', 'X', fileId: 'nd-2');
    server.removeFile(a);
    final next = (await api.files(since: first.cursor)).getOrThrow();

    expect([for (final r in first.refs) r.id], [a]);
    expect([for (final r in next.refs) (r.title, r.file?.navidromeSongId)],
        [('B', 'nd-2'), ('A', null)]);
  });

  test('the server\'s one error shape becomes the app\'s failure types',
      () async {
    final missing = await api.ref('sr_${'9' * 26}');
    expect(missing.failureOrNull, isA<NotFoundFailure>());

    server.online = false;
    final offline = await api.info();
    expect(offline.failureOrNull, isA<NetworkFailure>());
  });

  test(
      'this device\'s id travels with every call, so the server can tell who changed what',
      () async {
    api = apiFor(server, deviceId: 'dv_${'2' * 26}');

    await api.info();

    expect(server.adapter.requests.single.headers['x-encore-device'],
        'dv_${'2' * 26}');
  });

  group('calling the server as this device (REQ-SRV-15 slice 1)', () {
    EncoreApi asDevice({String? token = 'ed_phone', bool listed = true}) {
      final api = apiFor(server);
      api.deviceAuth = () => listed;
      api.savedDeviceToken = () async => token;
      api.deviceToken = () async => token;
      return api;
    }

    test(
        'an ordinary call with a device key carries the Bearer and no login in the address',
        () async {
      final api = asDevice();

      await api.me();

      final request = server.adapter.requests.single;
      expect(request.headers['authorization'], 'Bearer ed_phone');
      expect(request.uri.queryParameters, isEmpty,
          reason: 'no u, t or s anywhere in the address');
    });

    test('a server that does not list device-auth gets today\'s request',
        () async {
      final api = asDevice(listed: false);

      await api.me();

      final request = server.adapter.requests.single;
      expect(request.headers['authorization'], isNull);
      expect(request.uri.queryParameters, containsPair('u', 'tester'));
      expect(request.uri.queryParameters['t'], 'tok');
      expect(request.uri.queryParameters['s'], 'salt');
    });

    test(
        'an app from before this change (it has no device-auth rule) asks a new server exactly as today',
        () async {
      // The shipped app only ever put the device key on the live channel and Jam; this is that app's ordinary call.
      final api = apiFor(server)..deviceToken = () async => 'ed_phone';

      await api.me();

      final request = server.adapter.requests.single;
      expect(request.headers['authorization'], isNull);
      expect(request.uri.queryParameters['u'], 'tester');
    });

    test('device-auth listed but no device key held: today\'s request',
        () async {
      final api = asDevice(token: null);

      await api.me();

      final request = server.adapter.requests.single;
      expect(request.headers['authorization'], isNull);
      expect(request.uri.queryParameters['u'], 'tester');
    });

    test('a revoked device is not retried with the password', () async {
      server.refuseDeviceOnce = true;
      server.refuseDeviceReason = 'device-revoked';
      var revoked = 0, forgotten = 0;
      final api = asDevice();
      api.deviceRevoked = () async => revoked++;
      api.deviceRefused = (_) async => forgotten++;

      final result = await api.me();

      expect(result.failureOrNull, isA<AuthFailure>());
      expect(server.adapter.requests, hasLength(1),
          reason: 'no second request, with the password or anything else');
      expect(revoked, 1);
      expect(forgotten, 0,
          reason: 'the key is kept: forgetting it would make a new device');
      expect(server.logins, 0, reason: 'no new device was signed in');
    });

    test('the same revoked answer is announced once, not at every call',
        () async {
      server.refuseDevices = true;
      server.refuseDeviceReason = 'device-revoked';
      var revoked = 0;
      final api = asDevice();
      api.deviceRevoked = () async => revoked++;

      await api.me();
      await api.me();

      expect(revoked, 1, reason: 'one prompt, not one per request');
    });

    test(
        'an unknown device is forgotten and the call goes on with today\'s login, once',
        () async {
      server.refuseDeviceOnce = true;
      server.refuseDeviceReason = 'device-unknown';
      var forgotten = 0;
      final api = asDevice();
      api.deviceRefused = (_) async => forgotten++;

      final result = await api.me();

      expect(result.isOk, isTrue);
      expect(forgotten, 1);
      expect(server.adapter.requests, hasLength(2));
      expect(server.adapter.requests.last.headers['authorization'], isNull);
      expect(server.adapter.requests.last.uri.queryParameters['u'], 'tester');
      expect(server.logins, 0,
          reason:
              'this call does not sign in; the live channel will, as today');
    });

    test('a refusal with no reason (a server from before) is retried as today',
        () async {
      // Jam's call: a device key only, and the old server says only "unauthorized".
      server.refuseDeviceOnce = true;
      var forgotten = 0;
      final api = asDevice();
      api.deviceRefused = (_) async => forgotten++;

      final result = await api.asDevice('GET', '/me');

      expect(result.isOk, isTrue);
      expect(forgotten, 1);
      expect(server.adapter.requests, hasLength(2));
    });

    test('bringing the library over still names the music login in its body',
        () async {
      final api = asDevice();

      await api.migrateFromNavidrome();

      final request = server.adapter.requests.single;
      expect(request.headers['authorization'], 'Bearer ed_phone');
      expect(request.uri.queryParameters, isEmpty);
      final body = jsonDecode(request.body) as Map;
      expect(body, containsPair('u', 'tester'),
          reason:
              'the server acts at the music server as the person, so the call needs it');
      expect(body['t'], 'tok');
      expect(body['s'], 'salt');
    });
  });

  group(
      'a locked account (the reason, or one sentence, is the lock at every door)',
      () {
    const sentence =
        'This account is locked. Ask the owner of this server to unlock it.';
    EncoreApi answering(String code, String message,
            {Map<String, Object?>? details}) =>
        EncoreApi(
          dio: Dio()
            ..httpClientAdapter = _Canned(
                403,
                jsonEncode({
                  'error': {
                    'code': code,
                    'message': message,
                    'retryable': false,
                    'retryAfterMs': null,
                    if (details != null) 'details': details,
                  }
                })),
          baseUrl: () => Uri.parse('http://home.test:4540'),
          auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        );

    test('an old server\'s one sentence, with no reason, is a lock', () async {
      final failure =
          (await answering('forbidden', sentence).changes(since: '0'))
              .failureOrNull;

      expect(failure, isA<AuthFailure>());
      expect((failure! as AuthFailure).locked, isTrue);
      expect(failure.message, sentence);
    });

    test('the reason is a lock even under a different sentence', () async {
      final failure = (await answering(
              'forbidden', 'Ask the owner to unlock it.',
              details: {'reason': 'account_locked'}).changes(since: '0'))
          .failureOrNull;

      expect(failure, isA<AuthFailure>());
      expect((failure! as AuthFailure).locked, isTrue);
      expect(failure.message, 'Ask the owner to unlock it.');
    });

    test('another reason is no lock, even under the lock sentence', () async {
      final failure = (await answering('forbidden', sentence,
              details: {'reason': 'jam_host_only'}).changes(since: '0'))
          .failureOrNull;

      expect(failure, isA<AuthFailure>());
      expect((failure! as AuthFailure).locked, isFalse);
    });

    test('an unauthorized answer with the lock reason is no lock', () async {
      final failure = (await answering('unauthorized', sentence,
              details: {'reason': 'account_locked'}).changes(since: '0'))
          .failureOrNull;

      expect(failure, isA<AuthFailure>());
      expect((failure! as AuthFailure).locked, isFalse);
    });

    test('details with no reason still fall back to the sentence', () async {
      final failure =
          (await answering('forbidden', sentence, details: {'ref': 'sr_1'})
                  .changes(since: '0'))
              .failureOrNull;

      expect((failure! as AuthFailure).locked, isTrue);
    });

    test('the lock reason with no sentence keeps a sentence to show', () async {
      final failure = (await answering('forbidden', '',
              details: {'reason': 'account_locked'}).changes(since: '0'))
          .failureOrNull;

      expect((failure! as AuthFailure).locked, isTrue);
      expect(failure.message, contains('locked'));
    });

    test('another forbidden answer is no lock', () async {
      final failure = (await answering(
                  'forbidden', 'Only the owner of this server can do that.')
              .changes(since: '0'))
          .failureOrNull;

      expect(failure, isA<AuthFailure>());
      expect((failure! as AuthFailure).locked, isFalse);
    });
  });
}
