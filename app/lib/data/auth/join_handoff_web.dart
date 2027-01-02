import 'dart:convert';

import 'package:web/web.dart' as web;

import '../../core/logger.dart';
import '../db/app_database.dart';
import 'credential_store.dart';
import 'join_handoff_apply.dart';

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
  await applyJoinHandoff(
    db: db,
    store: store,
    origin: web.window.location.origin,
    token: token,
    username: username,
    deviceId: data['deviceId'] is String ? data['deviceId'] as String : null,
    serverName:
        data['serverName'] is String ? data['serverName'] as String : null,
  );
}
