import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_scheduler.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// H-top-19: right after signing in the library is still empty because the
/// first load has not answered yet (the scheduler waits two seconds before it
/// even starts). Home and Library must say it is under way; "cannot reach your
/// server" is only for a try that could not reach it.
void main() {
  setUpAll(loadAppFonts);

  /// A session still being built, as right after sign-in. (The default in
  /// these tests, a resolved "no session", is an account without a password.)
  Future<ServerSession?> building(Ref ref) =>
      Completer<ServerSession?>().future;

  const unreachableOnHome = "We'll keep trying to reach your server.";
  const unreachableInLibrary = 'Waiting for your server';
  const underWay = 'Getting your music ready';

  /// The app as it is just after sign-in: an account, and no music yet.
  Future<void> withEmptyLibrary(
    WidgetTester tester,
    SyncStatus status,
    Future<void> Function() check, {
    String location = '/home',
  }) async {
    final app = await pumpApp(tester, session: building, overrides: [
      syncStatusProvider.overrideWith((ref) => Stream.value(status)),
    ]);
    await app.db.delete(app.db.playlistEntries).go();
    await app.db.delete(app.db.playlists).go();
    await app.db.delete(app.db.tracks).go();
    await app.db.delete(app.db.albums).go();
    await app.db.delete(app.db.artists).go();
    if (location != '/home') {
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go(location);
    }
    await settle(tester);
    await check();
    await closeApp(tester, app.db);
  }

  const notStarted = SyncStatus();
  const offline = SyncStatus(lastFailure: NetworkFailure('no line'));
  const serverError = SyncStatus(lastFailure: ServerFailure('broke'));

  group('Home', () {
    testWidgets('before the first try it says the load is under way',
        (tester) async {
      await withEmptyLibrary(tester, notStarted, () async {
        expect(find.textContaining(unreachableOnHome), findsNothing);
        expect(find.text(underWay), findsOneWidget);
      });
    });

    testWidgets('a server that could not be reached is said to be so',
        (tester) async {
      await withEmptyLibrary(tester, offline, () async {
        expect(find.textContaining(unreachableOnHome), findsOneWidget);
        expect(find.text(underWay), findsNothing);
        expect(find.widgetWithText(FilledButton, 'Check your server'),
            findsOneWidget);
      });
    });

    testWidgets('another failure does not claim the server is out of reach',
        (tester) async {
      await withEmptyLibrary(tester, serverError, () async {
        expect(find.textContaining('reach your server'), findsNothing);
        expect(find.text('Your library could not be loaded'), findsOneWidget);
      });
    });

    testWidgets('it follows the first load from waiting to the music',
        (tester) async {
      final status = StreamController<SyncStatus>();
      addTearDown(status.close);
      final app = await pumpApp(tester, session: building, overrides: [
        syncStatusProvider.overrideWith((ref) => status.stream),
        trackCountProvider.overrideWith((ref) => Stream.value(0)),
      ]);
      // Nothing said yet, then the try itself: never the unreachable words.
      await settle(tester);
      expect(find.textContaining(unreachableOnHome), findsNothing);
      expect(find.text(underWay), findsOneWidget);

      status.add(const SyncStatus(isSyncing: true));
      await settle(tester);
      expect(find.text(underWay), findsOneWidget);

      status.add(SyncStatus(
          initialSyncDone: true, lastSuccessAt: DateTime(2026, 10, 15, 21)));
      await settle(tester);
      expect(find.text(underWay), findsNothing);
      expect(find.text('Add your first music'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('while the phone has not counted its songs it claims nothing',
        (tester) async {
      final count = StreamController<int>();
      addTearDown(count.close);
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(offline)),
        trackCountProvider.overrideWith((ref) => count.stream),
      ]);
      await settle(tester);

      expect(find.textContaining(unreachableOnHome), findsNothing);
      expect(find.text(underWay), findsNothing);
      await closeApp(tester, app.db);
    });
  });

  testWidgets('a count that never answers gets a sentence and a button',
      (tester) async {
    final count = StreamController<int>();
    addTearDown(count.close);
    final app = await pumpApp(tester, overrides: [
      trackCountProvider.overrideWith((ref) => count.stream),
    ]);
    await settle(tester);
    await tester.pump(const Duration(seconds: 3));
    expect(find.text('Still reading the music saved on this phone'),
        findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Try again'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('an account that cannot be read is not "getting ready"',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      activeServerProvider.overrideWith(
          (ref) => Stream<ServerRow?>.error(StateError('unreadable'))),
    ]);
    await settle(tester);
    expect(find.text('Your library could not be loaded'), findsOneWidget);
    expect(find.text(underWay), findsNothing);

    GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/library');
    await settle(tester);
    expect(find.text(underWay), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets('a count that fails does not spin for ever', (tester) async {
    final app = await pumpApp(tester, session: building, overrides: [
      trackCountProvider
          .overrideWith((ref) => Stream<int>.error(StateError('db'))),
    ]);
    await settle(tester);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(
        find.text('This phone could not read its saved music'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Try again'), findsOneWidget);
    expect(find.text('Details'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('an account with no session is not "getting ready"',
      (tester) async {
    final app = await pumpApp(tester);
    await app.db.delete(app.db.tracks).go();
    await settle(tester);
    expect(find.text(underWay), findsNothing);
    expect(find.text('Your library could not be loaded'), findsOneWidget);
    // Nothing to try again with: the way on is to sign in.
    expect(find.widgetWithText(FilledButton, 'Sign in'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a first load that takes more than 3 s offers a button',
      (tester) async {
    await withEmptyLibrary(tester, notStarted, () async {
      await tester.pump(const Duration(seconds: 3));
      expect(find.widgetWithText(FilledButton, 'Try again'), findsOneWidget);
    });
  });

  group('Library', () {
    testWidgets('a count that fails after it answered claims nothing',
        (tester) async {
      final count = StreamController<int>();
      addTearDown(count.close);
      final app = await pumpApp(tester, overrides: [
        trackCountProvider.overrideWith((ref) => count.stream),
      ]);
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/library');
      count.add(3);
      await settle(tester);
      count.addError(StateError('database is locked'));
      await settle(tester);
      expect(
          find.text('This phone could not read its saved music'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('songs on the phone are never said not to have loaded',
        (tester) async {
      final app = await pumpApp(tester, session: building, overrides: [
        // Other people's songs, none of this account's own.
        trackCountProvider.overrideWith((ref) => Stream.value(5)),
        scopedArtistsProvider.overrideWith((ref) => const <ArtistRow>[]),
        scopedAlbumsProvider.overrideWith((ref, sort) => const <AlbumRow>[]),
        syncStatusProvider.overrideWith((ref) => Stream.value(const SyncStatus(
            initialSyncDone: true, lastFailure: NetworkFailure('no line')))),
      ]);
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/library');
      await settle(tester);
      expect(find.text(unreachableInLibrary), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('before the first try it says the load is under way',
        (tester) async {
      await withEmptyLibrary(tester, notStarted, location: '/library',
          () async {
        expect(find.text(unreachableInLibrary), findsNothing);
        expect(find.text(underWay), findsOneWidget);
      });
    });

    testWidgets('a server that could not be reached is said to be so',
        (tester) async {
      await withEmptyLibrary(tester, offline, location: '/library', () async {
        expect(find.text(unreachableInLibrary), findsOneWidget);
      });
    });

    testWidgets('another failure does not claim the server is out of reach',
        (tester) async {
      await withEmptyLibrary(tester, serverError, location: '/library',
          () async {
        expect(find.text(unreachableInLibrary), findsNothing);
        expect(find.text('Your library could not be loaded'), findsOneWidget);
      });
    });
  });
}
