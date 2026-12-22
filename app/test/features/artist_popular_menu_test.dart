import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_catalogue.dart';
import '../support/test_app.dart';

/// AUDIT B-121: the Popular rows of a library artist's page had no menu, while
/// every other song row has one (three dots and a long press), and a long press
/// on one started the song instead. They are the catalogue's songs, but on this
/// page most of them are in the library: those are drawn by the same row
/// widget, with the same menu.
void main() {
  setUpAll(loadAppFonts);

  /// The catalogue knows Opeth (`o1`); its first Popular song is one the
  /// seeded library holds (`al4-t1` is "Opening Ghost", of Ghost Reveries).
  FakeCatalogue opeth() {
    final c = FakeCatalogue(const CatalogueResults(
      artists: [
        CatalogueArtist(id: 'o1', name: 'Opeth', fans: 1200000, albumCount: 14),
      ],
    ));
    c.albumsByArtist['o1'] = const [
      CatalogueAlbum(
          id: 'a1',
          title: 'Ghost Reveries',
          artistName: 'Opeth',
          year: 2005,
          recordType: 'album'),
    ];
    c.topTracksByArtist['o1'] = const [
      CatalogueTrack(
          id: 'p1',
          title: 'Opening Ghost',
          artistName: 'Opeth',
          albumTitle: 'Ghost Reveries'),
    ];
    return c;
  }

  Future<({AppDatabase db, FakePlaybackFacade facade})> openArtist(
      WidgetTester tester,
      {PlaybackSnapshot? playing}) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1800),
      playing: playing,
      overrides: [
        catalogueClientProvider.overrideWithValue(opeth()),
        instantAvailableProvider.overrideWithValue(true),
      ],
    );
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/library/artist/ar3');
    await settle(tester);
    await tester.pump(const Duration(seconds: 1));
    await settle(tester);
    return (db: app.db, facade: app.facade);
  }

  testWidgets(
      'a Popular row that is in the library has the "..." button of every song row',
      (tester) async {
    final app = await openArtist(tester);

    final row = find.ancestor(
        of: find.text('Opening Ghost'), matching: find.byType(TrackTile));
    expect(row, findsOneWidget,
        reason: 'the library holds this song, so it is a library row');
    expect(find.descendant(of: row, matching: find.byTooltip('More options')),
        findsOneWidget);

    await tester.tap(
        find.descendant(of: row, matching: find.byTooltip('More options')));
    await settle(tester);

    expect(find.text('Play next'), findsOneWidget);
    expect(find.text('Add to queue'), findsOneWidget);
    expect(find.text('Add to playlist'), findsOneWidget);

    await closeApp(tester, app.db);
  });

  testWidgets('a long press opens the same menu and never starts the song',
      (tester) async {
    final app = await openArtist(tester);

    await tester.longPress(find.text('Opening Ghost'));
    await settle(tester);

    expect(find.text('Play next'), findsOneWidget);
    expect(app.facade.calls.where((c) => c.startsWith('playTracks')), isEmpty);

    await closeApp(tester, app.db);
  });

  testWidgets(
      'a Popular row lights up when its song plays, by catalogue id or library id',
      (tester) async {
    // The catalogue song p1 is in the library as al4-t1. Tapping it plays the
    // catalogue list, so the playing entry can carry p1 (the stream) while the
    // row drawn is al4-t1: it lit before the row became a TrackTile. It must
    // also light when the library copy itself plays.
    final app = await openArtist(
      tester,
      playing: const PlaybackSnapshot(
        track: NowPlayingTrack(id: 'p1', title: 'Opening Ghost'),
        isPlaying: true,
      ),
    );

    final row = find.ancestor(
        of: find.text('Opening Ghost'), matching: find.byType(TrackTile));
    Text title() => tester.widget<Text>(
        find.descendant(of: row, matching: find.text('Opening Ghost')));

    expect(title().style?.fontWeight, FontWeight.w700,
        reason: 'the catalogue id of the song is what plays');

    app.facade.emit(const PlaybackSnapshot(
      track: NowPlayingTrack(id: 'al4-t1', title: 'Opening Ghost'),
      isPlaying: true,
    ));
    await settle(tester);

    expect(title().style?.fontWeight, FontWeight.w700,
        reason: 'the library copy of the song is what plays');

    await closeApp(tester, app.db);
  });
}
