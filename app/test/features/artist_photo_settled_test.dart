import 'dart:async';
import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/features/common/artist_art.dart';
import 'package:encore/features/common/cover_art.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_catalogue.dart';
import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// The photo the server settled for an artist, on the page, in search and in the Library list.
void main() {
  setUpAll(() async {
    await loadAppFonts();
    TestWidgetsFlutterBinding.ensureInitialized()
        .defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('plugins.flutter.io/path_provider'),
            (_) async => Directory.systemTemp.createTempSync('covers').path);
  });

  const routes = ['/search', '/library/artist/ar3', '/library'];

  Finder circle(String name) => find.byWidgetPredicate(
      (w) => w is CoverArt && w.circular && w.fallbackLabel == name);

  List<String> pictures(WidgetTester tester, String name) => [
        for (final image in tester.widgetList<CachedNetworkImage>(
            find.descendant(
                of: circle(name), matching: find.byType(CachedNetworkImage))))
          image.imageUrl,
      ];

  Future<void> rename(AppDatabase db) =>
      (db.update(db.artists)..where((a) => a.id.equals('ar3'))).write(
          const ArtistsCompanion(
              name: Value('Nora Vale'), coverArt: Value(null)));

  Future<void> show(WidgetTester tester, String route) async {
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(route);
    await settle(tester);
    if (route == '/search') {
      await tester.enterText(find.byType(TextField).first, 'Nora Vale');
    }
    if (route == '/library') {
      await tester.tap(find.text('Artists').first);
    }
    await tester.pump(const Duration(seconds: 1));
    await settle(tester);
  }

  for (final route in routes) {
    testWidgets('$route shows the photo the server settled, as a cover',
        (tester) async {
      ServerSession? built;
      final encore = FakeEncoreServer()..artistPhotos['ar3'] = 'ap_nora';
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        realCatalogue: true,
        overrides: [
          coverArtResolverProvider.overrideWith((ref) => _Ready(serverId: 1)),
        ],
        session: (ref) async {
          final db = ref.read(databaseProvider);
          final server = (await db.select(db.servers).get()).first;
          await (db.update(db.servers)..where((s) => s.id.equals(server.id)))
              .write(const ServersCompanion(
                  capabilitiesJson: Value('{"encore":true}')));
          final row = await (db.select(db.servers)
                ..where((s) => s.id.equals(server.id)))
              .getSingle();
          final session = await ServerSession.create(
            verifyAddresses: false,
            db: db,
            server: row,
            password: 'x',
            dio: Dio()..httpClientAdapter = encore.adapter,
          );
          ref.onDispose(() => unawaited(session.dispose()));
          return built = session;
        },
      );
      await rename(app.db);
      await show(tester, route);

      expect(
          pictures(tester, 'Nora Vale'), [contains('/encore/cover/ap_nora')]);
      final kept =
          await SyncStateStore(app.db, app.serverId).get('artistPhotos');
      expect(kept, contains('ap_nora'), reason: 'known at once next time');

      built?.onBackground();
      await tester.pump(const Duration(milliseconds: 100));
      built?.onBackground();
      await closeApp(tester, app.db);
      await tester.pump(const Duration(minutes: 1));
    });

    testWidgets('$route shows what the phone kept, without asking anybody',
        (tester) async {
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        catalogueClientProvider.overrideWithValue(FakeCatalogue()),
        coverArtResolverProvider.overrideWith((ref) => _Ready(serverId: 1)),
      ]);
      await rename(app.db);
      await SyncStateStore(app.db, app.serverId)
          .set('artistPhotos', '{"cursor":1,"photos":{"ar3":"ap_kept"}}');
      await show(tester, route);

      expect(pictures(tester, 'Nora Vale'), [contains('ap_kept')]);
      await closeApp(tester, app.db);
      await tester.pump(const Duration(minutes: 1));
    });
  }

  CatalogueArtist nora(String id, int fans) => CatalogueArtist(
      id: id,
      name: 'Nora Vale',
      fans: fans,
      albumCount: 3,
      imageUrl: 'https://catalogue.test/$id.jpg');

  for (final route in ['/search', '/library/artist/ar3']) {
    for (final settledNone in [false, true]) {
      testWidgets(
          '$route shows no face ${settledNone ? 'the server settled there is none for' : 'it cannot tell from a namesake\'s'}',
          (tester) async {
        final catalogue = FakeCatalogue(CatalogueResults(artists: [
          nora('c1', 5000),
          if (!settledNone) nora('c2', 40),
        ]));
        final app =
            await pumpApp(tester, size: const Size(390, 1800), overrides: [
          catalogueClientProvider.overrideWithValue(catalogue),
          coverArtResolverProvider.overrideWith((ref) => _Ready(serverId: 1)),
        ]);
        await rename(app.db);
        if (settledNone) {
          await SyncStateStore(app.db, app.serverId)
              .set('artistPhotos', '{"cursor":1,"photos":{"ar3":null}}');
        }
        await show(tester, route);

        // Only the library's artist: another artist of the name in search has its own row and its own face.
        final mine = find.descendant(
            of: find.byType(LibraryArtistArt),
            matching: find.byType(CachedNetworkImage));
        expect(find.byType(LibraryArtistArt), findsOneWidget);
        expect([
          for (final image in tester.widgetList<CachedNetworkImage>(mine))
            if (image.imageUrl.contains('catalogue.test')) image.imageUrl,
        ], isEmpty);
        await closeApp(tester, app.db);
        await tester.pump(const Duration(minutes: 1));
      });
    }
  }
}

class _Ready extends CoverArtResolver {
  _Ready({required super.serverId});

  @override
  ({Uri url, String cacheKey, bool ready}) resolve(String coverArtId, int px) =>
      (
        url: Uri.parse('http://home.test/encore/cover/$coverArtId'),
        cacheKey: super.resolve(coverArtId, px).cacheKey,
        ready: true,
      );
}
