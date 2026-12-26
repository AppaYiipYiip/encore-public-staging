import 'dart:convert';

import 'package:drift/drift.dart';

import '../../core/logger.dart';
import '../../core/server_name.dart';
import '../../core/server_url.dart';
import '../db/app_database.dart';
import '../db/server_capabilities.dart';
import '../encore/encore_device.dart';
import 'credential_store.dart';

/// True when [row] already lists [origin] among its addresses.
bool serverHasOrigin(ServerRow row, String origin) {
  final want = _originOf(origin);
  if (want == null) return false;
  for (final url in _addressesOf(row)) {
    if (_originOf(url) == want) return true;
  }
  return false;
}

Iterable<String> _addressesOf(ServerRow row) sync* {
  try {
    for (final item in jsonDecode(row.endpointsJson) as List) {
      if (item is Map && item['url'] is String) yield item['url'] as String;
    }
  } on Object catch (error) {
    Log.warn('join', 'a saved server address list could not be read', error);
  }
  final learned = serverCapabilities(row)['learnedAddresses'];
  if (learned is List) {
    for (final item in learned) {
      if (item is Map && item['url'] is String) yield item['url'] as String;
    }
  }
}

String? _originOf(String raw) {
  try {
    return canonicalBaseUrl(Uri.parse(raw)).origin;
  } on Object catch (error) {
    Log.warn('join', 'an address could not be read as an origin', error);
    return null;
  }
}

/// Attaches the invitation device only to a saved server of this tab's origin.
/// A row for the same name on another address is left alone.
Future<int> applyJoinHandoff({
  required AppDatabase db,
  required CredentialStore store,
  required String origin,
  required String token,
  required String username,
  String? deviceId,
  String? serverName,
}) async {
  final shown = cleanServerName(serverName) ?? defaultServerName;
  final now = DateTime.now().millisecondsSinceEpoch;
  final named = await (db.select(db.servers)
        ..where((s) => s.username.equals(username)))
      .get();
  ServerRow? match;
  for (final row in named) {
    if (serverHasOrigin(row, origin)) {
      match = row;
      break;
    }
  }
  final id = match != null
      ? match.id
      : await db.into(db.servers).insert(ServersCompanion.insert(
            name: shown,
            username: username,
            endpointsJson: jsonEncode([
              {'label': 'Server', 'url': origin}
            ]),
            capabilitiesJson: Value(jsonEncode({'encore': true})),
            createdAtMs: now,
            lastUsedAtMs: Value(now),
          ));
  if (match != null) {
    await (db.update(db.servers)..where((s) => s.id.equals(id))).write(
      ServersCompanion(lastUsedAtMs: Value(now), name: Value(shown)),
    );
  }
  await store.writeSecret(
      EncoreDevice.secretKey(id), EncoreDevice.encode(token, deviceId));
  return id;
}
