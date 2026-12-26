import 'package:web/web.dart' as web;

import 'credential_store.dart';

/// The browser's answer (docs/36 section 2, decided for the admin pages and this player alike): the sign-in lives for the life of the tab,
/// in `sessionStorage`. A reload keeps it; a closed tab forgets it. A browser has no Keystore, and `crypto.subtle` is missing on a plain
/// `http://` address, so an encrypting store would only look safer: the page's policy lets no script but the app's own run here.
CredentialStore platformCredentialStore() => _TabCredentialStore();

class _TabCredentialStore implements CredentialStore {
  String _key(int serverId) => 'encore.server.$serverId.password';
  String _secretKey(String key) => 'encore.secret.$key';

  @override
  Future<String?> readPassword(int serverId) async =>
      web.window.sessionStorage.getItem(_key(serverId));

  @override
  Future<void> writePassword(int serverId, String password) async =>
      web.window.sessionStorage.setItem(_key(serverId), password);

  @override
  Future<void> deletePassword(int serverId) async =>
      web.window.sessionStorage.removeItem(_key(serverId));

  @override
  Future<String?> readSecret(String key) async =>
      web.window.sessionStorage.getItem(_secretKey(key));

  @override
  Future<void> writeSecret(String key, String value) async =>
      web.window.sessionStorage.setItem(_secretKey(key), value);

  @override
  Future<void> deleteSecret(String key) async =>
      web.window.sessionStorage.removeItem(_secretKey(key));
}
