import 'package:drift/drift.dart' show Value;
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/common/cover_art.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// An artist with no picture (the music server has none, or names one that cannot be had) shows the cover of one of its songs, wherever its
/// round picture is drawn, not only in the Library list.
void main() {
  setUpAll(loadAppFonts);

  Future<AppDatabase> open(WidgetTester tester, String route,
      {String? artistCover}) async {
    final app = await pumpApp(tester, size: const Size(390, 1800));
    await (app.db.update(app.db.tracks)..where((t) => t.artistId.equals('ar3')))
        .write(const TracksCompanion(coverArt: Value('al-al4')));
    await (app.db.update(app.db.artists)..where((a) => a.id.equals('ar3')))
        .write(ArtistsCompanion(
            name: const Value('Nora Vale'), coverArt: Value(artistCover)));
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(route);
    await settle(tester);
    await tester.pump(const Duration(seconds: 1));
    await settle(tester);
    return app.db;
  }

  final songCover = find.byWidgetPredicate((w) =>
      w is CoverArt &&
      w.circular &&
      (w.coverArtId == 'al-al4' || w.mosaicIds.contains('al-al4')));

  // No cover loads in this harness, as offline with nothing cached: the artist's own initial must still be there, not a blank tile.
  final initial = find.descendant(
      of: songCover,
      matching: find.byWidgetPredicate((w) =>
          w is GradientFallback && w.monogram && w.label == 'Nora Vale'));

  testWidgets('the artist page', (tester) async {
    final db = await open(tester, '/library/artist/ar3');
    expect(songCover, findsOneWidget);
    expect(initial, findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('the search row', (tester) async {
    final db = await open(tester, '/search');
    await tester.enterText(find.byType(TextField).first, 'Nora Vale');
    await tester.pump(const Duration(seconds: 1));
    await settle(tester);
    expect(songCover, findsWidgets);
    expect(initial, findsWidgets);
    await closeApp(tester, db);
  });

  testWidgets('the Library row of an artist with no picture of its own',
      (tester) async {
    final db = await open(tester, '/library');
    expect(songCover, findsOneWidget);
    expect(initial, findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('the Library row of an artist whose own picture cannot be had',
      (tester) async {
    final db = await open(tester, '/library', artistCover: 'ar-ar3_0');
    expect(songCover, findsOneWidget);
    await closeApp(tester, db);
  });
}
