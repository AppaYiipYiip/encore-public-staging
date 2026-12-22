import 'package:encore/app/alerts_wiring.dart';
import 'package:encore/app/server_kind.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/features/requests/request_providers.dart'
    show catalogueClientProvider, kPortalPasswordKey;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_catalogue.dart';
import '../support/fake_http.dart';

/// `readPortalImports`: the portal's login is its own password when it has
/// one, the music server's only when it was connected that way, and nothing is
/// asked while requests are switched off (F-B10).
void main() {
  const url = 'http://192.168.1.10:8080';

  FakeHttpAdapter portalWithImports() => FakeHttpAdapter(routes: {
        'login': (_) => const FakeResponse.json({}),
        'me': (_) => FakeResponse.json({
              'imports': [
                {
                  'name': 'My playlist',
                  'status': {'state': 'reading', 'tracks': 10, 'in_library': 4},
                },
              ],
            }),
      });

  test('a service connected with the music server login keeps getting it',
      () async {
    SharedPreferences.setMockInitialValues({
      'encore.requestPortal': url,
      'encore.requestPortalUser': 'portal-user',
    });
    final credentials = InMemoryCredentialStore();
    await credentials.writePassword(1, 'music-password');
    final portal = portalWithImports();

    final imports = await readPortalImports(
      credentials: credentials,
      fallbackUser: 'music-user',
      fallbackPassword: 'music-password',
      dio: fakeDio(portal),
    );

    expect(portal.count('login'), 1,
        reason: 'the reused login is the only one there is');
    expect(portal.requests.first.body, contains('music-password'));
    expect(imports, hasLength(1));
  });

  test("the service's own password wins over the music server login", () async {
    SharedPreferences.setMockInitialValues({
      'encore.requestPortal': url,
      'encore.requestPortalUser': 'portal-user',
    });
    final credentials = InMemoryCredentialStore();
    await credentials.writePassword(1, 'music-password');
    await credentials.writeSecret(kPortalPasswordKey, 'portal-password');
    final portal = portalWithImports();

    await readPortalImports(
      credentials: credentials,
      fallbackUser: 'music-user',
      fallbackPassword: 'music-password',
      dio: fakeDio(portal),
    );

    expect(portal.requests.first.body, contains('portal-password'));
    expect(portal.requests.first.body, isNot(contains('music-password')));
  });

  test('with requests switched off nothing is asked', () async {
    SharedPreferences.setMockInitialValues({
      'encore.requestPortal': url,
      'encore.requestsEnabled': false,
    });
    final credentials = InMemoryCredentialStore();
    await credentials.writeSecret(kPortalPasswordKey, 'portal-password');
    final portal = portalWithImports();

    final imports = await readPortalImports(
      credentials: credentials,
      fallbackUser: 'music-user',
      fallbackPassword: 'music-password',
      dio: fakeDio(portal),
    );

    expect(portal.requests, isEmpty);
    expect(imports, isNull);
  });

  group('the catalogue release alerts may ask', () {
    test('an Encore server is given none; a plain server keeps the outside one',
        () {
      final outside = FakeCatalogue();

      final encore = ProviderContainer(overrides: [
        serverKindProvider.overrideWithValue(ServerKind.encore),
        catalogueClientProvider.overrideWithValue(outside),
      ]);
      addTearDown(encore.dispose);
      expect(encore.read(alertsCatalogueProvider), isNull,
          reason: 'the server does not look for new releases yet (the '
              'Notifications screen says so), and the phone asks nothing '
              'outside from an Encore session');

      final plain = ProviderContainer(overrides: [
        serverKindProvider.overrideWithValue(ServerKind.plain),
        catalogueClientProvider.overrideWithValue(outside),
      ]);
      addTearDown(plain.dispose);
      expect(plain.read(alertsCatalogueProvider), same(outside));
    });
  });

  test('no password of its own and no allowed fallback: nothing is sent',
      () async {
    SharedPreferences.setMockInitialValues({
      'encore.requestPortal': url,
      'encore.requestPortalUser': 'portal-user',
    });
    final credentials = InMemoryCredentialStore();
    await credentials.writePassword(1, 'music-password');
    final portal = portalWithImports();

    final imports = await readPortalImports(
      credentials: credentials,
      fallbackUser: 'music-user',
      dio: fakeDio(portal),
    );

    expect(portal.requests, isEmpty);
    expect(imports, isNull);
  });
}
