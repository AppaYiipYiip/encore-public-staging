import 'dart:io';

import 'package:drift/drift.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/open_database.dart';
import 'package:encore/data/db/search_dao.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// SRC-06, the connection the app really opens: `openAppDatabase` (the same
/// function `bootstrap.dart` and the WorkManager job call) uses
/// `driftDatabase` with a `setup` callback, and drift hosts that connection in
/// a background isolate. The index triggers call `encore_search` on THAT
/// connection, so this writes a song through the production path and asks the
/// index for it: a fold registered only on the test executor would fail here
/// with "no such function: encore_search".
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  const paths = MethodChannel('plugins.flutter.io/path_provider');
  late Directory folder;

  setUp(() async {
    folder = await Directory.systemTemp.createTemp('encore_open');
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(paths, (call) async => folder.path);
  });

  tearDown(() async {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(paths, null);
    try {
      await folder.delete(recursive: true);
    } on FileSystemException {
      // The background isolate may still hold the file for a moment.
    }
  });

  test('a write through the production open feeds the index', () async {
    final db = openAppDatabase();
    addTearDown(db.close);
    final serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home server',
          username: 'marwa',
          endpointsJson: '[]',
          createdAtMs: 0,
        ));
    // The INSERT fires tracks_fts_ai, whose encore_search(...) must exist on
    // the connection drift opened in its background isolate.
    await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: 't1',
          title: '夜に駆ける',
          artist: const Value('YOASOBI'),
        ));

    expect(
      [for (final t in await SearchDao(db).tracks(serverId, 'ける').get()) t.id],
      ['t1'],
    );
    // The delete trigger calls it with the old values too.
    await (db.delete(db.tracks)..where((t) => t.id.equals('t1'))).go();
    expect(await SearchDao(db).tracks(serverId, 'ける').get(), isEmpty);
  });
}
