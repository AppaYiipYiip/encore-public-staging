import 'package:drift/native.dart';
import 'package:encore/app/router.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/api/opensubsonic/opensubsonic_client.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_http.dart';

/// A browser keeps only its device key (docs/36 section 2). The rules: nothing it makes can carry a music-server login; a refused key is
/// signed out, with no sign-in of its own; the password is used at sign-in and kept nowhere; and a tab without a key shows only the
/// sign-in page.
void main() {
  final base = Uri.parse('http://home.test:4533');

  group('the music client of a browser', () {
    test('asks the Encore server\'s own door with the device key and no login',
        () async {
      final adapter = FakeHttpAdapter()
        ..fallback = (_) => const FakeResponse.json({
              'subsonic-response': {'status': 'ok'}
            });
      final client = OpenSubsonicClient.asDevice(
          dio: fakeDio(adapter),
          baseUrl: () => base,
          deviceKey: () async => 'ed_key');

      await client.getArtists();
      await client.ping();
      await client.scrobble('s1');
      expect(await client.isAdministrator('ada'),
          isA<Ok<bool>>().having((r) => r.value, 'value', false));

      expect([
        for (final r in adapter.requests) r.uri.path
      ], [
        '/encore/api/v1/music/getArtists',
        '/encore/api/v1/music/ping',
      ]);
      for (final request in adapter.requests) {
        expect(request.headers['authorization'], 'Bearer ed_key');
        expect(request.uri.queryParameters.keys,
            isNot(anyOf(contains('u'), contains('t'), contains('s'))));
      }
      expect(client.authQuery(), isEmpty);
    });

    test('a person kept out of a library browses nothing, and is not refused',
        () async {
      var refused = 0;
      final adapter = FakeHttpAdapter()
        ..fallback = (_) => const FakeResponse.json({
              'error': {'code': 'forbidden'}
            }, status: 403);
      final client = OpenSubsonicClient.asDevice(
          dio: fakeDio(adapter),
          baseUrl: () => base,
          deviceKey: () async => 'ed_key',
          onRefused: () => refused++);

      expect((await client.getArtists()).valueOrNull, isEmpty);
      expect(refused, 0);
    });

    test('with no key asks nothing, and a refused key says so', () async {
      var refused = 0;
      final adapter = FakeHttpAdapter()
        ..fallback = (_) => const FakeResponse.json({
              'error': {'code': 'unauthorized'}
            }, status: 401);
      String? key;
      final client = OpenSubsonicClient.asDevice(
          dio: fakeDio(adapter),
          baseUrl: () => base,
          deviceKey: () async => key,
          onRefused: () => refused++);

      expect((await client.ping()).failureOrNull, isA<AuthFailure>());
      expect(adapter.requests, isEmpty);

      key = 'ed_old';
      expect((await client.ping()).failureOrNull, isA<AuthFailure>());
      expect(refused, 1);
    });
  });

  test('an expired key is signed out: nothing is tried again', () async {
    final adapter = FakeHttpAdapter()
      ..fallback = (_) => const FakeResponse.json({
            'error': {
              'code': 'unauthorized',
              'message': 'Signed out.',
              'details': {'reason': 'device-expired'}
            }
          }, status: 401);
    var ended = 0;
    final api =
        EncoreApi(dio: fakeDio(adapter), baseUrl: () => base, auth: () => {})
          ..deviceOnly = true
          ..deviceAuth = (() => true)
          ..savedDeviceToken = (() async => 'ed_old')
          ..deviceRevoked = (() async => ended++);

    expect((await api.me()).failureOrNull, isA<AuthFailure>());
    expect(ended, 1);
    expect(adapter.requests, hasLength(1));
  });

  test('a browser never signs a device in by itself', () async {
    final adapter = FakeHttpAdapter();
    final device = EncoreDevice(
        api: EncoreApi(
            dio: fakeDio(adapter), baseUrl: () => base, auth: () => {}),
        store: InMemoryCredentialStore(),
        serverId: 1,
        username: 'ada',
        password: '',
        tokenOnly: true);

    expect(await device.token(), isNull);
    expect(adapter.requests, isEmpty);
  });

  test('signing in keeps the device key and no password', () async {
    final db = AppDatabase(NativeDatabase.memory());
    addTearDown(db.close);
    final store = InMemoryCredentialStore();
    final adapter = FakeHttpAdapter()
      ..fallback = (request) => request.uri.path.endsWith('/auth/login')
          ? const FakeResponse.json({
              'deviceToken': 'ed_new',
              'device': {'id': 'dv_1'}
            })
          : const FakeResponse.json({'report': {}});
    final setup = ServerSetupService(
        db: db,
        credentials: store,
        dioFactory: () => fakeDio(adapter),
        tokenOnly: true,
        deviceName: () async => 'Web browser');

    final id = await setup.save(
        name: 'Home',
        endpoints: [ServerEndpoint(label: 'Server', url: base)],
        username: 'ada',
        password: 'a long password');

    expect(await store.readPassword(id), isNull);
    expect(
        await store.readSecret(EncoreDevice.secretKey(id)), contains('ed_new'));
    final row = await db.select(db.servers).getSingle();
    expect(row.capabilitiesJson, contains('"encore":true'));
    final paths = [for (final r in adapter.requests) r.uri.path];
    expect(paths,
        ['/encore/api/v1/auth/login', '/encore/api/v1/migrate/navidrome']);
    for (final request in adapter.requests) {
      expect(request.uri.query, isEmpty, reason: 'no login in an address');
    }
    // The person's likes are brought over while the password is in hand.
    expect(adapter.requests.last.body, contains('"t"'));
  });

  group('a tab without a key shows only the sign-in page', () {
    const server = ServerRow(
        id: 1,
        name: 'Home',
        username: 'ada',
        endpointsJson: '[]',
        capabilitiesJson: '{}',
        createdAtMs: 0,
        lastUsedAtMs: 0);
    String? go(AsyncValue<ServerRow?> saved, String location, _Tab tab) =>
        redirectFor(
            server: saved, location: location, hasInviteLink: false, tab: tab);

    test('every page leads there, typed, linked or gone back to', () {
      for (final location in [
        '/home',
        '/library',
        '/library/playlist/pl_1',
        '/search',
        '/profiles',
        '/onboarding',
        '/settings/server',
      ]) {
        expect(
            go(const AsyncData(server), location, _Tab({})), '/sign-in-again',
            reason: location);
      }
      expect(go(const AsyncData(server), '/sign-in-again', _Tab({})), isNull);
    });

    test('also before the saved server is read, when the tab holds no key', () {
      expect(go(const AsyncLoading(), '/home', _Tab({})), '/sign-in-again');
      expect(go(const AsyncLoading(), '/home', _Tab({1})), isNull);
    });

    test('a key for another profile opens nothing of this one', () {
      expect(go(const AsyncData(server), '/home', _Tab({2})), '/sign-in-again');
    });

    test('with the key the page is left behind and the app is as ever', () {
      expect(go(const AsyncData(server), '/sign-in-again', _Tab({1})), '/home');
      expect(go(const AsyncData(server), '/library', _Tab({1})), isNull);
      expect(go(const AsyncData(null), '/home', _Tab({})), '/onboarding');
    });
  });
}

class _Tab implements TabSignIn {
  _Tab(this.keys);
  final Set<int> keys;

  @override
  bool has(int? serverId) =>
      serverId == null ? keys.isNotEmpty : keys.contains(serverId);
}
