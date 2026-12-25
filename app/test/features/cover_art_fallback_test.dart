import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/catalogue/catalogue_providers.dart'
    show ArtistRelease;
import 'package:encore/features/catalogue/catalogue_widgets.dart';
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

  testWidgets(
      'an owned album in the artist\'s list shows the catalogue cover when the library\'s cannot be had',
      (tester) async {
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
              SizedBox.square(dimension: 52, child: afterFailure),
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
    redraw(() => afterFailure =
        image.errorWidget!(element, image.imageUrl, Exception('404')));
    for (var i = 0; i < 10; i++) {
      await tester.runAsync(
          () => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump();
    }

    expect(asked(tester), contains(catalogueUrl));
    // The picture cache cleans itself up a while after it was used.
    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(minutes: 1));
  });
}

class _Ready extends CoverArtResolver {
  _Ready({required super.serverId});

  @override
  ({Uri url, String cacheKey, bool ready}) resolve(String coverArtId, int px) {
    final base = super.resolve(coverArtId, px);
    return (
      url: Uri.parse('http://home.test/encore/cover/$coverArtId'),
      cacheKey: base.cacheKey,
      ready: true,
    );
  }
}
