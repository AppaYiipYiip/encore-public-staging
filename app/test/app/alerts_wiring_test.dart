import 'package:encore/app/alerts_wiring.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_http.dart';

void main() {
  test('the music server password is never sent to the request portal',
      () async {
    SharedPreferences.setMockInitialValues({
      'encore.requestPortal': 'http://192.168.1.10:8080',
      'encore.requestPortalUser': 'portal-user',
    });
    final credentials = InMemoryCredentialStore();
    await credentials.writePassword(1, 'not-a-real-password');
    final portal = FakeHttpAdapter();

    final imports = await readPortalImports(
      credentials: credentials,
      fallbackUser: 'music-user',
      dio: fakeDio(portal),
    );

    expect(portal.requests, isEmpty,
        reason: 'the portal has no password of its own, so nothing is sent');
    expect(imports, isNull);
  });
}
