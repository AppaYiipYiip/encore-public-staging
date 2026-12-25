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

  // The round picture, and the song's cover somewhere in it (as its picture, or as what stands in for that).
  final avatar = find.byWidgetPredicate(
      (w) => w is CoverArt && w.circular && w.fallbackLabel == 'Nora Vale');
  final songCover = find.descendant(
      of: avatar,
      matching: find
          .byWidgetPredicate((w) => w is CoverArt && w.coverArtId == 'al-al4'),
      matchRoot: true);

  // No picture loads in this harness, as offline with nothing cached: the artist's own initial must still be there, not a blank tile.
  final initial = find.descendant(
      of: avatar,
      matching: find.byWidgetPredicate((w) =>
          w is GradientFallback && w.monogram && w.label == 'Nora Vale'));

  for (final own in [null, 'ar-ar3_0']) {
    final what =
        own == null ? 'with no picture' : 'whose own picture cannot be had';

    testWidgets('the artist page of an artist $what', (tester) async {
      final db = await open(tester, '/library/artist/ar3', artistCover: own);
      expect(songCover, findsWidgets);
      expect(initial, findsOneWidget);
      await closeApp(tester, db);
    });

    testWidgets('the search result of an artist $what', (tester) async {
      final db = await open(tester, '/search', artistCover: own);
      await tester.enterText(find.byType(TextField).first, 'Nora Vale');
      await tester.pump(const Duration(seconds: 1));
      await settle(tester);
      expect(songCover, findsWidgets);
      expect(initial, findsWidgets);
      await closeApp(tester, db);
    });

    testWidgets('the Library row of an artist $what', (tester) async {
      final db = await open(tester, '/library', artistCover: own);
      expect(songCover, findsWidgets);
      expect(initial, findsOneWidget);
      await closeApp(tester, db);
    });
  }
}
