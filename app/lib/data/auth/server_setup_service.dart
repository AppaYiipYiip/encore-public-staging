import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart';

import '../../core/clock.dart';
import '../../core/network_policy.dart';
import '../../core/result.dart';
import '../../core/server_name.dart';
import '../../core/server_url.dart';
import '../api/opensubsonic/models.dart';
import '../api/opensubsonic/opensubsonic_client.dart';
import '../db/app_database.dart';
import '../device_name.dart';
import '../encore/encore_api.dart';
import '../encore/encore_device.dart';
import '../sync/endpoint_resolver.dart';
import '../sync/server_identity.dart';
import 'credential_store.dart';

/// What a successful "Test & continue" learned about the server.
class ServerCheckReport {
  const ServerCheckReport({
    required this.ping,
    required this.reachableEndpoints,
    this.songCount,
    this.serverId,
    this.serverName,
  });

  final SsPing ping;
  final List<ServerEndpoint> reachableEndpoints;
  final int? songCount;

  /// The key the server proved (docs/11 ADR-R40); `null` for a server that has none yet.
  final String? serverId;

  /// The name the server gave itself, when it had one (F-16): the profile is saved under it.
  final String? serverName;
}

/// Validates connection details and persists a server profile.
///
/// Steps are surfaced one by one (reachable -> authenticated -> library) so the
/// UI can show actionable progress instead of one opaque spinner
/// (docs/06-ux-spec.md 4.10).
class ServerSetupService {
  ServerSetupService({
    required AppDatabase db,
    required CredentialStore credentials,
    Dio Function()? dioFactory,
    Clock clock = const SystemClock(),
    ServerIdentityProbe? identity,
    bool tokenOnly = false,
    Future<String> Function() deviceName = phoneName,
  })  : _tokenOnly = tokenOnly,
        _deviceName = deviceName,
        _db = db,
        _credentials = credentials,
        _dioFactory = dioFactory ?? _defaultDio,
        _clock = clock,
        _identity = identity ??
            ServerIdentityProbe(dioFactory: dioFactory ?? _defaultDio);

  /// A browser (docs/36 section 2): the password is used here, at sign-in, and kept nowhere; what stays is the device key.
  final bool _tokenOnly;
  final Future<String> Function() _deviceName;

  final AppDatabase _db;
  final CredentialStore _credentials;
  final Dio Function() _dioFactory;
  final Clock _clock;
  final ServerIdentityProbe _identity;

  static Dio _defaultDio() => Dio(BaseOptions(
        connectTimeout: const Duration(seconds: 6),
        receiveTimeout: const Duration(seconds: 15),
        sendTimeout: const Duration(seconds: 15),
      ));

  /// What the first address is called in *Your server*: "Home" for one on the
  /// home network, "Server" for an https one (the public door, which is
  /// not home: a friend who signed in with it was told "Home").
  static String firstAddressLabel(Uri url) =>
      url.scheme == 'https' ? 'Server' : 'Home';

  /// Accepts what people actually type: `192.168.1.5:4533`, `music.example.org`,
  /// `http://nas.local/navidrome/`. Returns `null` if it cannot be a URL.
  static Uri? normalizeUrl(String input) {
    var text = input.replaceAll(_invisible, '').trim();
    if (text.isEmpty) return null;
    if (!text.contains('://')) text = 'http://$text';
    final uri = Uri.tryParse(text);
    if (uri == null || uri.host.isEmpty) return null;
    if (uri.scheme != 'http' && uri.scheme != 'https') return null;
    if (uri.hasPort && uri.port > 65535) return null;
    if (!_possibleHost(uri.host)) return null;
    return canonicalBaseUrl(uri);
  }

  /// Invisible characters that are not part of an address, but that chat apps
  /// and editors leave in a copied link: zero-width space, joiners and marks,
  /// the direction and bidi controls, the byte-order mark, the soft hyphen.
  /// Left in, `nas.local\u200B` became the host `nas.local%E2%80%8B`, which
  /// nothing can reach.
  static final RegExp _invisible = RegExp('[\u00AD\u180E\u200B-\u200F'
      '\u202A-\u202E\u2060-\u2064\u2066-\u2069\uFEFF]');

  /// Whether [host], as [Uri] reports it (brackets dropped from IPv6, other
  /// scripts percent-encoded), can be a host name, an IPv4 address or an IPv6
  /// address. [Uri] accepts almost any text and encodes the rest, so
  /// "nonsense address!!" became the host "nonsense%20address!!" and the
  /// screen offered to reach it; the form should say it is not an address.
  static bool _possibleHost(String host) {
    if (host.contains(':')) {
      // A link-local address carries a zone id (RFC 6874), written
      // `[fe80::1%25eth0]`; Uri reports it as `fe80::1%25eth0`. Uri checked
      // the zone when it read the brackets; the address in front of it is
      // checked here.
      final zone = host.indexOf('%');
      final address = zone < 0 ? host : host.substring(0, zone);
      try {
        Uri.parseIPv6Address(address);
      } on FormatException {
        return false;
      }
      // `%25` with nothing after it is no zone at all.
      if (zone < 0) return true;
      final id = host.substring(zone + 1);
      return id.isNotEmpty && id != '25';
    }
    final String name;
    try {
      name = Uri.decodeComponent(host);
    } on ArgumentError {
      return false;
    }
    final labels = name.split('.');
    // A trailing dot is the root: `nas.example.org.` names the same machine.
    if (labels.length > 1 && labels.last.isEmpty) labels.removeLast();
    final label = RegExp(r'^[\p{L}\p{M}\p{N}_-]+$', unicode: true);
    return labels.every((l) => l.isNotEmpty && label.hasMatch(l));
  }

  /// Form validation: `null` when [input] is an acceptable address, else a
  /// short message (bad format, or cleartext to a public host - ADR-032).
  static String? validateAddress(String input) {
    final uri = normalizeUrl(input);
    if (uri == null) return 'Enter your server address';
    return cleartextProblem(uri);
  }

  /// The key this phone has pinned for [server], if it has one (kept with what else it learned: `capabilitiesJson`).
  static String? pinnedKeyOf(ServerRow server) {
    try {
      final decoded = jsonDecode(server.capabilitiesJson);
      final id = decoded is Map ? decoded['serverId'] : null;
      return id is String && id.isNotEmpty ? id : null;
    } on FormatException {
      return null;
    }
  }

  /// Verifies every candidate; succeeds if at least one endpoint answers and
  /// authenticates.
  ///
  /// Each address is first asked who it is, with nothing secret (docs/11 ADR-R40); the password goes only to an address that has proved
  /// it is the server ([expectedId]: the key this phone already knows, or the one an invitation named), or - for a server that has no key -
  /// that answered like a music server.
  Future<Result<ServerCheckReport>> check({
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    void Function(String step)? onStep,
    String? expectedId,
  }) async {
    if (endpoints.isEmpty) {
      return const Result.err(
          NetworkFailure('Enter the address of your server'));
    }
    for (final endpoint in endpoints) {
      final problem = cleartextProblem(endpoint.url);
      if (problem != null) return Result.err(NetworkFailure(problem));
    }

    final creds = SubsonicCredentials(username: username, password: password);
    final reachable = <ServerEndpoint>[];
    SsPing? ping;
    AppFailure? lastFailure;
    OpenSubsonicClient? firstGood;
    String? provenId;
    String? serverName;

    for (final endpoint in endpoints) {
      onStep?.call('Reaching ${endpoint.label}...');
      final proof = await _identity.check(endpoint.url, expectedId: expectedId);
      if (!proof.usable) {
        lastFailure = NetworkFailure(
          proof.verdict == EndpointVerdict.wrongKey
              ? 'Another server answers at ${endpoint.url.host}, not the one you know.'
              : 'Cannot reach the server',
          // A certificate that is not trusted is said as such, never as a wrong address.
          cause: proof.certificate,
        );
        continue;
      }
      provenId ??= proof.serverId;
      serverName ??= proof.serverName;
      final client = OpenSubsonicClient(
        dio: _dioFactory(),
        baseUrl: () => endpoint.url,
        credentials: creds,
      );
      final result = await client.ping();
      switch (result) {
        case Ok(:final value):
          reachable.add(endpoint);
          ping ??= value;
          firstGood ??= client;
        case Err(:final failure):
          lastFailure = failure;
          if (failure is AuthFailure) {
            // Reachable but credentials rejected: stop early, say so.
            return Result.err(failure);
          }
      }
    }
    if (ping == null || firstGood == null) {
      return Result.err(
          lastFailure ?? const NetworkFailure('Cannot reach the server'));
    }

    onStep?.call('Looking at your library...');
    int? count;
    final scan = await firstGood.getScanStatus();
    if (scan case Ok(:final value)) count = value.count;

    return Result.ok(ServerCheckReport(
      ping: ping,
      reachableEndpoints: reachable,
      songCount: count,
      serverId: provenId,
      serverName: serverName,
    ));
  }

  /// Persists the profile, its password and - when an Encore server made this phone a device while it made the account - the
  /// device's own key; returns the new server id. The row and what signs in to it are kept in one database transaction: a failure
  /// leaves no half-saved server that could never sign in, and a retry of the form does not make a second one.
  Future<int> save({
    required String name,
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    SsPing? ping,
    String? serverId,
    String? deviceToken,
    String? deviceId,
  }) async {
    final device = _tokenOnly
        ? (await _signInDevice(endpoints.first.url, username, password))
            .getOrThrow()
        : null;
    return _db.transaction(() async {
      final id = await _db.into(_db.servers).insert(ServersCompanion.insert(
            name: cleanServerName(name) ?? defaultServerName,
            username: username,
            endpointsJson: jsonEncode([for (final e in endpoints) e.toJson()]),
            capabilitiesJson: Value(jsonEncode({
              if (ping?.type != null) 'type': ping!.type,
              if (ping?.serverVersion != null) 'version': ping!.serverVersion,
              'openSubsonic': ping?.openSubsonic ?? false,
              if (serverId != null) 'serverId': serverId,
              // Already the Encore way: the move a phone makes later was made by signing in.
              if (device != null) 'encore': true,
            })),
            createdAtMs: _clock.now().millisecondsSinceEpoch,
            // The person who has just signed in is the one listening now.
            lastUsedAtMs: Value(_clock.now().millisecondsSinceEpoch),
          ));
      if (device == null) await _credentials.writePassword(id, password);
      final token = device?.token ?? deviceToken;
      if (token != null) {
        await _credentials.writeSecret(EncoreDevice.secretKey(id),
            EncoreDevice.encode(token, device?.id ?? deviceId));
      }
      return id;
    });
  }

  /// A new password for an account this phone already has (it was changed on the server): checked against the server first, then
  /// stored. Nothing else changes: the library, the downloads and the queue stay (P2-18). The account is the same one: only its
  /// password is replaced.
  Future<Result<void>> replacePassword(
      ServerRow server, String password) async {
    final endpoints = [
      for (final e in jsonDecode(server.endpointsJson) as List)
        ServerEndpoint.fromJson((e as Map).cast<String, dynamic>()),
    ];
    final checked = await check(
      endpoints: endpoints,
      username: server.username,
      password: password,
      expectedId: pinnedKeyOf(server),
    );
    if (checked case Err(:final failure)) return Result.err(failure);
    if (_tokenOnly) {
      final at = checked.valueOrNull!.reachableEndpoints.first.url;
      final device = await _signInDevice(at, server.username, password);
      if (device case Err(:final failure)) return Result.err(failure);
      final made = device.getOrThrow();
      await _credentials.writeSecret(EncoreDevice.secretKey(server.id),
          EncoreDevice.encode(made.token, made.id));
      return const Result.ok(null);
    }
    await _credentials.writePassword(server.id, password);
    return const Result.ok(null);
  }

  /// A browser's sign-in: a device with an end (docs/36 section 2), and, while the password is in hand, the person's likes and
  /// playlists brought over from the music server (safe to repeat; the music server's login travels in the body, not the address).
  Future<Result<({String token, String? id})>> _signInDevice(
          Uri url, String username, String password) =>
      guard(() async {
        final music = OpenSubsonicClient(
          dio: _dioFactory(),
          baseUrl: () => url,
          credentials:
              SubsonicCredentials(username: username, password: password),
        );
        final api = EncoreApi(
            dio: _dioFactory(), baseUrl: () => url, auth: music.authQuery);
        final signed = (await api.login(
          username: username,
          password: password,
          deviceName: await _deviceName(),
        ))
            .getOrThrow();
        if (signed.deviceToken.isEmpty) {
          throw const ServerFailure(
              'The server gave no sign-in for this device');
        }
        api
          ..deviceId = signed.deviceId
          ..deviceAuth = (() => true)
          ..savedDeviceToken = (() async => signed.deviceToken);
        (await api.migrateFromNavidrome()).getOrThrow();
        return (token: signed.deviceToken, id: signed.deviceId);
      });

  /// Replaces the address list of a saved server. At least one address is
  /// kept; the network session is rebuilt by the change.
  Future<void> updateEndpoints(
      int serverId, List<ServerEndpoint> endpoints) async {
    if (endpoints.isEmpty) {
      throw ArgumentError('A server needs at least one address');
    }
    await (_db.update(_db.servers)..where((s) => s.id.equals(serverId))).write(
      ServersCompanion(
        endpointsJson:
            Value(jsonEncode([for (final e in endpoints) e.toJson()])),
      ),
    );
  }

  /// How long [endpoint] takes to answer a `ping` with this login, or `null`
  /// when it does not answer. A server that answers but refuses the login
  /// still counts as reachable: the address is right.
  Future<Duration?> probe(
    ServerEndpoint endpoint, {
    required String username,
    required String password,
    String? expectedId,
  }) async {
    final started = _clock.now();
    // Not the login first: an address that is not the server never gets it.
    final proof = await _identity.check(endpoint.url, expectedId: expectedId);
    if (!proof.usable) return null;
    final client = OpenSubsonicClient(
      dio: _dioFactory(),
      baseUrl: () => endpoint.url,
      credentials: SubsonicCredentials(username: username, password: password),
    );
    final result = await client.ping();
    final answered = result.isOk || result.failureOrNull is AuthFailure;
    return answered ? _clock.now().difference(started) : null;
  }

  /// Removes a profile, its library cache (cascade) and its password.
  Future<void> remove(int serverId) async {
    await (_db.delete(_db.servers)..where((s) => s.id.equals(serverId))).go();
    await _credentials.deletePassword(serverId);
  }
}
