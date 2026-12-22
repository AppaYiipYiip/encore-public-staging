import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/catalogue/artist_sections.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// AUDIT B-121: a Popular song the library holds is drawn as the library row
/// it is, and its menu acts on that row. Joining the catalogue song to the
/// wrong recording of the same title (a live or extended cut) would make the
/// menu act on another song: the length tells them apart, as the server's own
/// import matching does, and the album stays the tie-breaker.
void main() {
  late AppDatabase db;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await Seed.library(db);
  });
  tearDown(() => db.close());

  Future<TrackRow> add(String id, String title,
      {String? album, int? durationSec}) async {
    await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: id,
          title: title,
          album: Value(album),
          durationSec: Value(durationSec),
        ));
    return (db.select(db.tracks)..where((t) => t.id.equals(id))).getSingle();
  }

  test('a long live cut is not the studio song of the same title', () async {
    final live = await add('x-live', 'Unique Song', durationSec: 600);
    const studio = CatalogueTrack(
        id: 'c1',
        title: 'Unique Song',
        artistName: 'A',
        duration: Duration(seconds: 240));

    expect(libraryTrackFor(studio, [live]), isNull,
        reason: '6 minutes apart: another recording, never a guess');
  });

  test('a length the library does not know does not rule the song out',
      () async {
    final row = await add('x-unknown', 'Unique Song', durationSec: 0);
    const studio = CatalogueTrack(
        id: 'c1',
        title: 'Unique Song',
        artistName: 'A',
        duration: Duration(seconds: 240));

    expect(libraryTrackFor(studio, [row])?.id, 'x-unknown',
        reason: '0 means unknown, so the title is all there is to go on');
  });

  test('two songs of one title are still told apart by album', () async {
    final a = await add('x-a', 'Twin Song', album: 'Album A', durationSec: 200);
    final b = await add('x-b', 'Twin Song', album: 'Album B', durationSec: 210);
    const twin = CatalogueTrack(
        id: 'c2',
        title: 'Twin Song',
        artistName: 'A',
        albumTitle: 'Album B',
        duration: Duration(seconds: 205));

    expect(libraryTrackFor(twin, [a, b])?.id, 'x-b');
  });
}
