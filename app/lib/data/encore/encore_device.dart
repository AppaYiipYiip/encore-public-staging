import 'dart:convert';

import '../../core/logger.dart';
import '../../core/result.dart';
import '../auth/credential_store.dart';
import '../device_name.dart';
import 'encore_api.dart';

/// This phone's sign-in on an Encore server as a **device** (docs/17 section 1): a token the live channel authenticates with, and an id the
/// server uses to tell a change made here from one made on another phone.
///
/// Made once, with the person's own login, and kept in the phone's secure storage next to the password (never the database). Signing in
/// at every start would add a device to the person's list every time; so the token is reused until the server refuses it.
class EncoreDevice {
  EncoreDevice({
    required EncoreApi api,
    required CredentialStore store,
    required int serverId,
    required String username,
    required String password,
    this.name = phoneName,
    this.appVersion,
    this.tokenOnly = false,
    DateTime Function()? now,
  })  : _now = now ?? DateTime.now,
        _api = api,
        _store = store,
        _key = secretKey(serverId),
        _username = username,
        _password = password;

  /// Where a server's device sign-in is kept in the secure store.
  static String secretKey(int serverId) => 'encore.device.$serverId';

  /// What is kept there.
  static String encode(String token, String? id) =>
      jsonEncode({'token': token, 'id': id});

  /// A browser: there is no password to sign in with again; the saved key is used or there is none.
  final bool tokenOnly;

  final EncoreApi _api;
  final CredentialStore _store;
  final String _key;
  final String _username;
  final String _password;

  /// What this phone calls itself when it signs in (asked only then).
  final Future<String> Function() name;
  final String? appVersion;

  /// The server refused the password this phone holds (changed, removed, locked): it is not tried again for [retryRefusedAfter]. Twenty wrong tries lock the account, and
  /// a phone that went on trying with an old password locked the owner out within minutes (found on 2026-10-24 with a second phone left signed in).
  /// A new sign-in makes a new [EncoreDevice] with the new password, which tries again.
  DateTime? _passwordRefusedAt;
  final DateTime Function() _now;

  /// How long after a refusal the password is tried again: a server that was only busy must not leave the live channel dead, and four tries an
  /// hour is far from the twenty that lock an account.
  static const Duration retryRefusedAfter = Duration(minutes: 15);

  /// The key this phone already holds in memory, and its device id, read from the secure store once ([restore] or the first
  /// [savedToken]): a read of the Keystore on every request would be a cost with no gain.
  String? _savedToken;
  String? _savedId;
  bool _read = false;

  /// The device this phone already is on this server, read when the session is built: the id is needed before the live channel first asks for
  /// the token (B-144). Nothing is asked of the server.
  Future<void> restore() async {
    if (!_read) await _readSaved();
    if (_savedId != null) _api.deviceId ??= _savedId;
  }

  /// The key this phone already holds, read without signing in: null when there is none (or it cannot be read). An ordinary call uses it
  /// only when there is one; it never signs in - a request is not a reason to make a new device.
  Future<String?> savedToken() async {
    if (!_read) await _readSaved();
    return _savedToken;
  }

  Future<void> _readSaved() async {
    _read = true;
    final saved = await _store.readSecret(_key);
    if (saved == null) return;
    try {
      final map = jsonDecode(saved) as Map<String, dynamic>;
      final token = map['token'] as String?;
      if (token == null || token.isEmpty) return;
      _savedToken = token;
      final id = map['id'];
      _savedId = id is String ? id : null;
    } on Object catch (error) {
      // Unreadable: sign in again.
      Log.debug('encore-live',
          'the saved device sign-in is unreadable: ${error.runtimeType}');
    }
  }

  /// The device token: the saved one, or a new one from signing in. `null` when the server cannot be asked just now.
  ///
  /// One sign-in at a time: the live channel and a Jam may ask at the same moment, and two sign-ins would make two
  /// devices for one phone (and leave one of them in the person's list for ever).
  Future<String?> token() =>
      _signingIn ??= _signIn().whenComplete(() => _signingIn = null);

  /// The sign-in [token] runs, shared by everyone who asks while it is.
  Future<String?>? _signingIn;

  Future<String?> _signIn() async {
    final saved = await savedToken();
    if (saved != null) {
      if (_savedId != null) _api.deviceId = _savedId;
      return saved;
    }
    if (tokenOnly) return null;
    final refused = _passwordRefusedAt;
    if (refused != null && _now().difference(refused) < retryRefusedAfter) {
      return null;
    }
    final result = await _api.login(
      username: _username,
      password: _password,
      deviceName: await name(),
      appVersion: appVersion,
    );
    final login = result.valueOrNull;
    if (result.failureOrNull is AuthFailure) _passwordRefusedAt = _now();
    if (login == null || login.deviceToken.isEmpty) {
      Log.debug('encore-live',
          'device sign-in failed: ${result.failureOrNull?.message}');
      return null;
    }
    await _store.writeSecret(_key, encode(login.deviceToken, login.deviceId));
    _savedToken = login.deviceToken;
    _savedId = login.deviceId;
    _read = true;
    _api.deviceId = login.deviceId;
    return login.deviceToken;
  }

  /// Signing out of this phone: the server is asked to end this device (best effort, five seconds at most), and the saved sign-in is deleted
  /// whatever the answer. A phone that never made a device sign-in (no live channel yet) has nothing to end. Returns whether the server did.
  Future<bool> signOut() async {
    var ended = false;
    final saved = await _store.readSecret(_key);
    if (saved != null) {
      try {
        _api.deviceId =
            (jsonDecode(saved) as Map<String, dynamic>)['id'] as String?;
      } on Object catch (error) {
        Log.debug('signout',
            'the saved device sign-in is unreadable: ${error.runtimeType}');
      }
      if (_api.deviceId != null) {
        try {
          final result =
              await _api.logout().timeout(const Duration(seconds: 5));
          ended = result.failureOrNull == null;
        } on Object catch (error) {
          Log.debug('signout',
              'the server could not end this device: ${error.runtimeType}');
        }
      }
    }
    await _store.deleteSecret(_key);
    _savedToken = null;
    _savedId = null;
    _read = true;
    _api.deviceId = null;
    return ended;
  }

  /// The server refused the saved token: forget it, so the next [token] signs in again.
  ///
  /// [refused] is the token that was refused. A late answer to something sent with an earlier one must not drop the key that
  /// has replaced it (or is replacing it): that would make one more device at every such answer.
  Future<void> forget({String? refused}) async {
    if (refused != null) {
      if (_signingIn != null) return;
      if (!_read) await _readSaved();
      if (_savedToken != null && _savedToken != refused) return;
    }
    await _store.deleteSecret(_key);
    _savedToken = null;
    _savedId = null;
    _read = true;
    _api.deviceId = null;
  }
}
