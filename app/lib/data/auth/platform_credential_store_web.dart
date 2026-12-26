import 'package:web/web.dart' as web;

import 'credential_store.dart';

/// The browser's answer (docs/36 section 2, decided for the admin pages and this player alike): the tab keeps its **device key** in
/// `sessionStorage` and no password, anywhere. A reload keeps the key; a closed tab forgets it (a browser's "reopen closed tab" may bring
/// it back, within the server's limits of 12 hours unused and 7 days in all).
CredentialStore platformCredentialStore() => _TabCredentialStore();

/// Which profiles this tab holds a key for, read at once for the router.
TabSignIn? platformTabSignIn() => _TabKeys();

const _prefix = 'encore.secret.';
const _deviceKeys = '${_prefix}encore.device.';

class _TabKeys implements TabSignIn {
  @override
  bool has(int? serverId) {
    final storage = web.window.sessionStorage;
    if (serverId != null) {
      return storage.getItem('$_deviceKeys$serverId') != null;
    }
    for (var i = 0; i < storage.length; i++) {
      if (storage.key(i)?.startsWith(_deviceKeys) ?? false) return true;
    }
    return false;
  }
}

class _TabCredentialStore implements CredentialStore {
  _TabCredentialStore() {
    // A build before this one kept the password in the tab: it goes the first time this one runs.
    final storage = web.window.sessionStorage;
    final old = [
      for (var i = 0; i < storage.length; i++)
        if (storage.key(i) case final key?)
          if (key.startsWith('encore.server.') && key.endsWith('.password'))
            key,
    ];
    for (final key in old) {
      storage.removeItem(key);
    }
  }

  // A browser keeps no password: there is nothing to read, and nothing is written.
  @override
  Future<String?> readPassword(int serverId) async => null;

  @override
  Future<void> writePassword(int serverId, String password) async {}

  @override
  Future<void> deletePassword(int serverId) async {}

  @override
  Future<String?> readSecret(String key) async =>
      web.window.sessionStorage.getItem('$_prefix$key');

  @override
  Future<void> writeSecret(String key, String value) async =>
      web.window.sessionStorage.setItem('$_prefix$key', value);

  @override
  Future<void> deleteSecret(String key) async =>
      web.window.sessionStorage.removeItem('$_prefix$key');
}
