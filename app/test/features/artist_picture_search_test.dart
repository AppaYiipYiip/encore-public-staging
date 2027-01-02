import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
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

/// Search showed the music server's picture of an artist (a made-up one) where the artist's page shows the catalogue's photo.
void main() {
  setUpAll(() async {
    await loadAppFonts();
    // The picture cache asks the phone for a directory: there is no phone here.
    TestWidgetsFlutterBinding.ensureInitialized()
        .defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('plugins.flutter.io/path_provider'),
            (_) async => Directory.systemTemp.createTempSync('covers').path);
  });

  const photo = 'https://catalogue.test/nora.jpg';
  const own = 'http://home.test/encore/cover/ar-ar3_0';
  // The phone asks its own server for an outside picture (ADR-R38), never the picture's host.
  String throughServer(String url) =>
      Uri.parse('http://home.test/encore/picture')
          .replace(queryParameters: {'u': url}).toString();

  CatalogueArtist nora({int albums = 3}) => CatalogueArtist(
      id: 'c1',
      name: 'Nora Vale',
      fans: 5000,
      albumCount: albums,
      imageUrl: photo);

  Future<AppDatabase> open(WidgetTester tester, String route,
      {CatalogueArtist? artist}) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      catalogueClientProvider.overrideWithValue(FakeCatalogue(
          CatalogueResults(artists: [if (artist != null) artist]))),
      coverArtResolverProvider.overrideWith((ref) => _Ready(serverId: 1)),
    ]);
    await (app.db.update(app.db.artists)..where((a) => a.id.equals('ar3')))
        .write(const ArtistsCompanion(
            name: Value('Nora Vale'), coverArt: Value('ar-ar3_0')));
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(route);
    await settle(tester);
    if (route == '/search') {
      await tester.enterText(find.byType(TextField).first, 'Nora Vale');
    }
    await tester.pump(const Duration(seconds: 1));
    await settle(tester);
    return app.db;
  }

  Finder pictures() => find.descendant(
      of: find.byWidgetPredicate(
          (w) => w is CoverArt && w.circular && w.fallbackLabel == 'Nora Vale'),
      matching: find.byType(CachedNetworkImage));

  List<String> asked(WidgetTester tester) => [
        for (final image in tester.widgetList<CachedNetworkImage>(pictures()))
          image.imageUrl,
      ];

  Future<void> close(WidgetTester tester, AppDatabase db) async {
    await closeApp(tester, db);
    // The picture cache cleans itself up a while after it was used.
    await tester.pump(const Duration(minutes: 1));
  }

  for (final route in ['/search', '/library/artist/ar3']) {
    testWidgets('$route shows the catalogue\'s photo of an owned artist',
        (tester) async {
      final db = await open(tester, route, artist: nora());
      expect(asked(tester), [throughServer(photo)]);

      // It cannot be loaded: the library's own picture still shows.
      final element = tester.element(pictures());
      final image = element.widget as CachedNetworkImage;
      // Nothing of the other size is cached either: what stands behind it is the library's picture.
      final dynamic otherSize =
          image.errorWidget!(element, image.imageUrl, Exception('offline'));
      // ignore: avoid_dynamic_calls
      final otherwise = otherSize.fallback() as Widget;
      expect(otherwise, isA<CachedNetworkImage>());
      expect((otherwise as CachedNetworkImage).imageUrl, own);
      await close(tester, db);
    });

    testWidgets('$route shows the library\'s picture without a catalogue',
        (tester) async {
      final db = await open(tester, route);
      expect(asked(tester), [own]);
      await close(tester, db);
    });
  }

  testWidgets('search does not take the photo of a namesake with no releases',
      (tester) async {
    final db = await open(tester, '/search', artist: nora(albums: 0));
    expect(asked(tester), [own]);
    await close(tester, db);
  });
}

class _Ready extends CoverArtResolver {
  _Ready({required super.serverId});

  @override
  ({Uri url, String cacheKey, bool ready}) resolve(String coverArtId, int px) =>
      (
        url: coverArtId.startsWith('https://')
            ? Uri.parse('http://home.test/encore/picture')
                .replace(queryParameters: {'u': coverArtId})
            : Uri.parse('http://home.test/encore/cover/$coverArtId'),
        cacheKey: super.resolve(coverArtId, px).cacheKey,
        ready: true,
      );
}
