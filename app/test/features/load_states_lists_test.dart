import 'dart:async';

import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// "Still loading" and "the list failed" are not "nothing here": Liked Songs,
/// Downloaded and a genre keep their page and say which one it is, and a
/// failure offers Try again. The empty words are for a real empty answer.
void main() {
  setUpAll(loadAppFonts);

  Future<void> open(WidgetTester tester, String location) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go(location);
    await settle(tester);
  }

  /// A stream that answers nothing for the whole test.
  Stream<T> nothingYet<T>() {
    final controller = StreamController<T>();
    addTearDown(controller.close);
    return controller.stream;
  }

  group('Liked Songs', () {
    testWidgets('while the list loads it says so, not "Songs you like appear"',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        likedTracksProvider.overrideWith((ref) => nothingYet<List<TrackRow>>()),
      ]);
      await open(tester, '/home/liked');

      expect(find.text('Songs you like appear here'), findsNothing);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('a failed list says so and offers Try again', (tester) async {
      final app = await pumpApp(tester, overrides: [
        likedTracksProvider
            .overrideWith((ref) => Stream.error(StateError('db closed'))),
      ]);
      await open(tester, '/home/liked');

      expect(find.text('Songs you like appear here'), findsNothing);
      expect(find.text("Couldn't load your liked songs."), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      await closeApp(tester, app.db);
    });
  });

  group('Downloaded', () {
    testWidgets('while the list loads it says so, not "Nothing downloaded"',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        downloadedTracksProvider
            .overrideWith((ref) => nothingYet<List<TrackRow>>()),
      ]);
      await open(tester, '/home/downloaded');

      expect(find.text('Nothing downloaded yet'), findsNothing);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('a failed list says so and offers Try again', (tester) async {
      final app = await pumpApp(tester, overrides: [
        downloadedTracksProvider
            .overrideWith((ref) => Stream.error(StateError('db closed'))),
      ]);
      await open(tester, '/home/downloaded');

      expect(find.text('Nothing downloaded yet'), findsNothing);
      expect(find.text("Couldn't load your downloads."), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      await closeApp(tester, app.db);
    });
  });

  group('a genre', () {
    testWidgets('while the albums load it says so, not "Nothing here yet"',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        genreAlbumsProvider
            .overrideWith((ref, genre) => nothingYet<List<AlbumRow>>()),
      ]);
      await open(tester, '/home/genre/Blackgaze');

      expect(find.text('Nothing here yet'), findsNothing);
      expect(find.byType(CircularProgressIndicator), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('a failed list says so and offers Try again', (tester) async {
      final app = await pumpApp(tester, overrides: [
        genreAlbumsProvider.overrideWith(
            (ref, genre) => Stream.error(StateError('db closed'))),
      ]);
      await open(tester, '/home/genre/Blackgaze');

      expect(find.text('Nothing here yet'), findsNothing);
      expect(find.text("Couldn't load this genre."), findsOneWidget);
      expect(find.text('Try again'), findsOneWidget);
      await closeApp(tester, app.db);
    });
  });
}
