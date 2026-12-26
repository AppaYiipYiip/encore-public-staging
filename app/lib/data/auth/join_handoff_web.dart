import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:web/web.dart' as web;

import '../../core/logger.dart';
import '../../core/server_name.dart';
import '../db/app_database.dart';
import '../encore/encore_device.dart';
import 'credential_store.dart';

const _key = 'encore.join.handoff';

/// The invitation page left a device for this tab: save the server of this address and the key, then forget the handoff.
Future<void> takeJoinHandoffImpl(AppDatabase db, CredentialStore store) async {
  final raw = web.window.sessionStorage.getItem(_key);
  if (raw == null || raw.isEmpty) return;
  web.window.sessionStorage.removeItem(_key);
  final Map<String, dynamic> data;
  try {
    data = jsonDecode(raw) as Map<String, dynamic>;
  } on Object catch (error) {
    Log.warn('join', 'the invitation handoff could not be read', error);
    return;
  }
  final token = data['token'];
  final username = data['username'];
  if (token is! String ||
      token.isEmpty ||
      username is! String ||
      username.isEmpty) {
    return;
  }
  final deviceId =
      data['deviceId'] is String ? data['deviceId'] as String : null;
  final serverName = cleanServerName(
          data['serverName'] is String ? data['serverName'] as String : null) ??
      defaultServerName;
  final origin = web.window.location.origin;
  final now = DateTime.now().millisecondsSinceEpoch;
  final existing = await (db.select(db.servers)
        ..where((s) => s.username.equals(username)))
      .get();
  final id = existing.isNotEmpty
      ? existing.first.id
      : await db.into(db.servers).insert(ServersCompanion.insert(
            name: serverName,
            username: username,
            endpointsJson: jsonEncode([
              {'label': 'Server', 'url': origin}
            ]),
            capabilitiesJson: Value(jsonEncode({'encore': true})),
            createdAtMs: now,
            lastUsedAtMs: Value(now),
          ));
  if (existing.isNotEmpty) {
    await (db.update(db.servers)..where((s) => s.id.equals(id))).write(
      ServersCompanion(lastUsedAtMs: Value(now), name: Value(serverName)),
    );
  }
  await store.writeSecret(
      EncoreDevice.secretKey(id), EncoreDevice.encode(token, deviceId));
}
