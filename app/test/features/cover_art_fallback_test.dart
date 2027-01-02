import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/cover_sizes.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/covers/cover_file_service.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/catalogue/catalogue_providers.dart'
    show ArtistRelease;
import 'package:encore/features/catalogue/catalogue_widgets.dart';
import 'package:encore/features/common/cover_art.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// An album the person owns showed a placeholder on the artist page: the row has both the library's cover id and the catalogue's picture,
/// and when the library's picture could not be had the catalogue's was thrown away.
void main() {
  setUpAll(() {
    // The picture cache asks the phone for a directory: there is no phone here.
    final binding = TestWidgetsFlutterBinding.ensureInitialized();
    binding.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('plugins.flutter.io/path_provider'),
        (_) async => Directory.systemTemp.createTempSync('covers').path);
  });

  const catalogueUrl = 'https://catalogue.test/real.jpg';
  const release = ArtistRelease(
    CatalogueAlbum(
      id: '7',
      title: 'Invented Album',
      artistName: 'Invented Artist',
      coverUrl: catalogueUrl,
    ),
    libraryAlbumId: 'al-1',
    libraryCoverArt: 'al-1',
  );

  List<String> asked(WidgetTester tester) => [
        for (final image in tester
            .widgetList<CachedNetworkImage>(find.byType(CachedNetworkImage)))
          image.imageUrl,
      ];

  // The row asks for the small size; a large one kept from before may be the placeholder itself.
  Future<void> rowAfter(WidgetTester tester, Object error) async {
    await tester.runAsync(() => coverCacheManager.putFile(
        'http://home.test/encore/cover/al-1', Uint8List.fromList([1, 2, 3]),
        key: CoverSize.key(1, 'al-1', CoverSize.large)));
    Widget? afterFailure;
    late StateSetter redraw;
    await tester.pumpWidget(ProviderScope(
      overrides: [
        coverArtResolverProvider.overrideWith((ref) => _Ready(serverId: 1)),
      ],
      child: MaterialApp(
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        home: Material(
          child: StatefulBuilder(builder: (context, setState) {
            redraw = setState;
            return Column(children: [
              const ReleaseTile(release: release),
              SizedBox.square(
                  key: const Key('after'), dimension: 52, child: afterFailure),
            ]);
          }),
        ),
      ),
    ));
    // The person's own copy is asked for first (it is what shows offline).
    expect(asked(tester), ['http://home.test/encore/cover/al-1']);

    // The server answers "no picture": draw what the row then draws.
    final element = tester.element(find.byType(CachedNetworkImage));
    final image = element.widget as CachedNetworkImage;
    redraw(() =>
        afterFailure = image.errorWidget!(element, image.imageUrl, error));
    for (var i = 0; i < 10; i++) {
      await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump();
    }
  }

  /// A picture drawn from a file on the phone.
  final kept = find.descendant(
      of: find.byKey(const Key('after')),
      matching: find.byWidgetPredicate((w) =>
          w is Image &&
          w.image is ResizeImage &&
          (w.image as ResizeImage).imageProvider is FileImage));

  Future<void> cleanUp(WidgetTester tester) async {
    // The picture cache cleans itself up a while after it was used.
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(minutes: 1));
    await tester.runAsync(coverCacheManager.emptyCache);
  }

  testWidgets(
      'an owned album in the artist\'s list shows the catalogue cover when the library has no picture',
      (tester) async {
    await rowAfter(
        tester, NoPictureException(uri: Uri.parse('http://home.test')));

    expect(asked(tester), contains(catalogueUrl));
    expect(kept, findsNothing);
    await cleanUp(tester);
  });

  testWidgets('offline, the other size kept on the phone still shows',
      (tester) async {
    await rowAfter(tester, Exception('offline'));

    expect(kept, findsOneWidget);
    expect(asked(tester), isNot(contains(catalogueUrl)));
    await cleanUp(tester);
  });
}

class _Ready extends CoverArtResolver {
  _Ready({required super.serverId});

  @override
  ({Uri url, String cacheKey, bool ready}) resolve(String coverArtId, int px) {
    final base = super.resolve(coverArtId, px);
    if (coverArtId.startsWith('https://')) {
      return (url: base.url, cacheKey: base.cacheKey, ready: true);
    }
    return (
      url: Uri.parse('http://home.test/encore/cover/$coverArtId'),
      cacheKey: base.cacheKey,
      ready: true,
    );
  }
}
