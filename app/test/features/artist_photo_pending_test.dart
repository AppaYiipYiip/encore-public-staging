import 'dart:async';
import 'dart:io';

import 'package:drift/drift.dart' show Value;
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/common/cover_art.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_catalogue.dart';
import '../support/test_app.dart';

/// An artist's first letter showed while the photo was still being looked up, then the photo replaced it.
void main() {
  setUpAll(() async {
    await loadAppFonts();
    TestWidgetsFlutterBinding.ensureInitialized()
        .defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('plugins.flutter.io/path_provider'),
            (_) async => Directory.systemTemp.createTempSync('covers').path);
  });

  for (final route in ['/search', '/library/artist/ar3']) {
    testWidgets(
        '$route shows the phone\'s own picture while the photo is being looked up',
        (tester) async {
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        catalogueClientProvider.overrideWithValue(_NeverAnswers()),
      ]);
      await (app.db.update(app.db.artists)..where((a) => a.id.equals('ar3')))
          .write(const ArtistsCompanion(
              name: Value('Nora Vale'), coverArt: Value('own-pic')));
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go(route);
      await settle(tester);
      if (route == '/search') {
        await tester.enterText(find.byType(TextField).first, 'Nora Vale');
      }
      await tester.pump(const Duration(seconds: 1));
      await settle(tester);

      expect(
          find.byWidgetPredicate(
              (w) => w is CoverArt && w.coverArtId == 'own-pic' && w.circular),
          findsWidgets);
      await closeApp(tester, app.db);
      await tester.pump(const Duration(minutes: 1));
    });

    testWidgets('$route shows no letter while the photo is being looked up',
        (tester) async {
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        catalogueClientProvider.overrideWithValue(_NeverAnswers()),
      ]);
      await (app.db.update(app.db.artists)..where((a) => a.id.equals('ar3')))
          .write(const ArtistsCompanion(
              name: Value('Nora Vale'), coverArt: Value(null)));
      // No song of the library has a cover to stand in.
      await app.db
          .update(app.db.tracks)
          .write(const TracksCompanion(coverArt: Value(null)));
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go(route);
      await settle(tester);
      if (route == '/search') {
        await tester.enterText(find.byType(TextField).first, 'Nora Vale');
      }
      await tester.pump(const Duration(seconds: 1));
      await settle(tester);

      expect(find.text('Nora Vale'), findsWidgets);
      expect(
          find.descendant(
              of: find.byType(GradientFallback), matching: find.text('NV')),
          findsNothing);
      await closeApp(tester, app.db);
      await tester.pump(const Duration(minutes: 1));
    });
  }
}

class _NeverAnswers extends FakeCatalogue {
  final _never = Completer<void>();

  @override
  Future<CatalogueResults> search(String query, {int limit = 8}) async {
    await _never.future;
    return results;
  }

  @override
  Future<List<CatalogueArtist>> searchArtists(String query,
      {int limit = 5}) async {
    await _never.future;
    return const [];
  }
}
