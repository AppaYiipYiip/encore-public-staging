import 'dart:convert';

import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/join_handoff_apply.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late AppDatabase db;
  late InMemoryCredentialStore store;

  setUp(() {
    db = AppDatabase(NativeDatabase.memory());
    store = InMemoryCredentialStore();
  });

  tearDown(() async {
    await db.close();
  });

  Future<int> save(String username, String url, {int usedAt = 1}) {
    return db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Saved',
          username: username,
          endpointsJson: jsonEncode([
            {'label': 'Server', 'url': url}
          ]),
          createdAtMs: 0,
          lastUsedAtMs: Value(usedAt),
        ));
  }

  test(
      'a join on this origin writes the token onto the row for this origin, not another server with the same name',
      () async {
    final other = await save('sara', 'https://other.example.test', usedAt: 9);
    final here = await save('sara', 'https://ours.example.test', usedAt: 2);

    await applyJoinHandoff(
      db: db,
      store: store,
      origin: 'https://ours.example.test',
      token: 'token-for-ours',
      username: 'sara',
      deviceId: 'dv_here',
      serverName: 'Our music',
    );

    expect(await store.readSecret(EncoreDevice.secretKey(here)),
        EncoreDevice.encode('token-for-ours', 'dv_here'));
    expect(await store.readSecret(EncoreDevice.secretKey(other)), isNull);
    final otherRow = await (db.select(db.servers)
          ..where((s) => s.id.equals(other)))
        .getSingle();
    expect(otherRow.lastUsedAtMs, 9,
        reason: 'the other server must not become the active profile');
  });
}
