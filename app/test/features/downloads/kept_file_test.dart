import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart'
    show SongNotOnServer;
import 'package:encore/features/downloads/download_providers.dart'
    show keptFileOf;
import 'package:flutter_test/flutter_test.dart';

/// What a download fetches from an Encore server: a kept row the move could not name is not a song the server can send, so it is
/// refused with words once, never waited for.
void main() {
  late AppDatabase db;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'u', endpointsJson: '[]', createdAtMs: 0));
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId, id: 'nd-plain', title: 'Kept but unnamed'));
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: 'sr-ref',
        title: 'A ref',
        isRef: const Value(true)));
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: 'sr-file',
        title: 'A ref with a file',
        isRef: const Value(true),
        fileId: const Value('nd-file')));
  });

  tearDown(() => db.close());

  Future<TrackRow?> row(String id) =>
      (db.select(db.tracks)..where((t) => t.id.equals(id))).getSingleOrNull();

  test('a row the server does not know is refused with words', () async {
    final kept = await row('nd-plain');
    expect(() => keptFileOf(kept), throwsA(isA<SongNotOnServer>()));
  });

  test(
      'a ref without a file waits; a ref with one gives its file; a row not here yet waits',
      () async {
    expect(keptFileOf(await row('sr-ref')), isNull);
    expect(keptFileOf(await row('sr-file')), 'nd-file');
    expect(keptFileOf(null), isNull);
  });
}
