import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/features/instant/tap_play.dart' show kPlainServerLine;
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/requests/request_providers.dart'
    show catalogueClientProvider;
import 'package:encore/features/search/search_results.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_catalogue.dart';
import '../support/test_app.dart';

/// Fault C2 (STRANGE 16): a tap on a catalogue song that is already playing
/// pauses it. It does nothing.
///
/// Rule 42 (search-7): WHEN the song that plays appears in the results, THEN
/// its row says `Playing`, and a tap on it neither pauses nor restarts it and
/// does not add it again. Today `search_results.dart:586-587` calls
/// `facade.togglePlayPause()` for the row that is playing.
void main() {
  setUpAll(loadAppFonts);

  testWidgets('a tap on the catalogue row that is playing does nothing', (
    tester,
  ) async {
    const track = CatalogueTrack(
      id: 'dz-1',
      title: 'Kodama Dreams',
      artistName: 'Someone Else',
    );
    final catalogue = FakeCatalogue(const CatalogueResults(tracks: [track]));
    final app = await pumpApp(
      tester,
      playing: const PlaybackSnapshot(
        track: NowPlayingTrack(
          id: 'dz-1',
          title: 'Kodama Dreams',
          artist: 'Someone Else',
        ),
        isPlaying: true,
      ),
      overrides: [catalogueClientProvider.overrideWithValue(catalogue)],
    );

    await tester.tap(find.text('Search').last);
    await settle(tester);
    // "Periphery" is the seed library's artist, so a library row is the Top
    // result; the catalogue's song joins the songs below it.
    await tester.enterText(find.byType(TextField), 'Periphery');
    await tester.pump(const Duration(milliseconds: 90));
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);

    final row = find.descendant(
      of: find.byType(SearchResultsView),
      matching: find.text('Kodama Dreams'),
    );
    expect(
      row,
      findsOneWidget,
      reason: 'precondition: the catalogue song is a row of the results',
    );

    await tester.tap(row);
    await settle(tester);

    expect(
      app.facade.calls.where(
        (c) =>
            c == 'toggle' ||
            c == 'play' ||
            c == 'pause' ||
            c.startsWith('streamed'),
      ),
      isEmpty,
      reason: 'the row is the one playing: a tap neither pauses nor '
          'restarts it and does not add it again (calls: ${app.facade.calls})',
    );

    await closeApp(tester, app.db);
  });

  testWidgets('a tap on the catalogue row that is paused resumes it', (
    tester,
  ) async {
    const track = CatalogueTrack(
      id: 'dz-1',
      title: 'Kodama Dreams',
      artistName: 'Someone Else',
    );
    final catalogue = FakeCatalogue(const CatalogueResults(tracks: [track]));
    final app = await pumpApp(
      tester,
      playing: const PlaybackSnapshot(
        track: NowPlayingTrack(
          id: 'dz-1',
          title: 'Kodama Dreams',
          artist: 'Someone Else',
        ),
        isPlaying: false,
      ),
      overrides: [catalogueClientProvider.overrideWithValue(catalogue)],
    );

    await tester.tap(find.text('Search').last);
    await settle(tester);
    await tester.enterText(find.byType(TextField), 'Periphery');
    await tester.pump(const Duration(milliseconds: 90));
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);

    final row = find.descendant(
      of: find.byType(SearchResultsView),
      matching: find.text('Kodama Dreams'),
    );
    expect(row, findsOneWidget);

    await tester.tap(row);
    await settle(tester);

    expect(
      app.facade.calls,
      contains('toggle'),
      reason: 'the row is the current song, paused: a tap goes on listening, '
          'as it did before the repair (calls: ${app.facade.calls})',
    );

    await closeApp(tester, app.db);
  });

  testWidgets('a tap on a catalogue row that is not playing still acts', (
    tester,
  ) async {
    const track = CatalogueTrack(
      id: 'dz-1',
      title: 'Kodama Dreams',
      artistName: 'Someone Else',
    );
    final catalogue = FakeCatalogue(const CatalogueResults(tracks: [track]));
    final app = await pumpApp(
      tester,
      overrides: [catalogueClientProvider.overrideWithValue(catalogue)],
    );

    await tester.tap(find.text('Search').last);
    await settle(tester);
    await tester.enterText(find.byType(TextField), 'Periphery');
    await tester.pump(const Duration(milliseconds: 90));
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);

    final row = find.descendant(
      of: find.byType(SearchResultsView),
      matching: find.text('Kodama Dreams'),
    );
    expect(row, findsOneWidget);
    await tester.tap(row);
    await settle(tester);

    expect(
      find.text(kPlainServerLine),
      findsOneWidget,
      reason: 'the tap still reaches the row: it is not the one playing',
    );
    expect(
      app.facade.calls,
      isNot(contains('toggle')),
      reason: 'nothing is playing, so there is nothing to pause',
    );

    await closeApp(tester, app.db);
  });
}
