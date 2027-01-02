import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_engine.dart';
import 'package:encore/data/sync/sync_scheduler.dart';
import 'package:encore/features/auth/login_problem.dart';
import 'package:encore/features/common/library_way_out.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/features/settings/diagnostics_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// H-top-19: right after signing in the library is still empty because the
/// first load has not answered yet (the scheduler waits two seconds before it
/// even starts). Home and Library must say it is under way; "cannot reach your
/// server" is only for a try that could not reach it.
/// The sync a button asks for, counted instead of run.
class _Scheduler extends Fake implements SyncScheduler {
  int asked = 0;

  @override
  void requestSync({
    SyncReason reason = SyncReason.manual,
    bool force = false,
    bool acceptShrink = false,
  }) =>
      asked++;
}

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
    await app.db.delete(app.db.playlistEntries).go();
    await app.db.delete(app.db.playlists).go();
    await app.db.delete(app.db.tracks).go();
    await app.db.delete(app.db.albums).go();
    await app.db.delete(app.db.artists).go();
    await app.db.delete(app.db.recommendationsCache).go();
    await settle(tester);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(
        find.text('This phone could not read its saved music'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Try again'), findsOneWidget);
    expect(find.text('Details'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('Home shows what it can read when only the count fails',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      trackCountProvider
          .overrideWith((ref) => Stream<int>.error(StateError('db'))),
    ]);
    await settle(tester);
    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(find.text('Liked Songs'), findsOneWidget);
    expect(
        find.text('This phone could not read its saved music'), findsNothing);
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

  group('the button does what it says', () {
    Future<void> tapOnEmptyHome(
      WidgetTester tester,
      SyncStatus status,
      String button, {
      Duration wait = Duration.zero,
    }) async {
      final scheduler = _Scheduler();
      final app = await pumpApp(tester, session: building, overrides: [
        librarySchedulerProvider.overrideWithValue(scheduler),
        syncStatusProvider.overrideWith((ref) => Stream.value(status)),
        trackCountProvider.overrideWith((ref) => Stream.value(0)),
      ]);
      await settle(tester);
      await tester.pump(wait);
      await tester.tap(find.widgetWithText(FilledButton, button));
      await settle(tester);
      expect(scheduler.asked, 1);
      await closeApp(tester, app.db);
    }

    testWidgets('Check your server asks the server', (tester) async {
      await tapOnEmptyHome(tester, offline, 'Check your server');
    });

    testWidgets('Try again after a failure asks the server', (tester) async {
      await tapOnEmptyHome(tester, serverError, 'Try again');
    });

    testWidgets('Try again on a slow first load asks the server',
        (tester) async {
      await tapOnEmptyHome(tester, notStarted, 'Try again',
          wait: LibraryWayOut.patience);
    });

    testWidgets('Sign in opens the page to sign in', (tester) async {
      final app = await pumpApp(tester);
      await app.db.delete(app.db.tracks).go();
      await settle(tester);
      await tester.tap(find.widgetWithText(FilledButton, 'Sign in'));
      await settle(tester);
      expect(find.byType(SignInAgainScreen), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('unreadable: Try again reads again, Details opens diagnostics',
        (tester) async {
      var reads = 0;
      final scheduler = _Scheduler();
      final app = await pumpApp(tester, session: building, overrides: [
        librarySchedulerProvider.overrideWithValue(scheduler),
        trackCountProvider.overrideWith((ref) {
          reads++;
          return Stream<int>.error(StateError('db'));
        }),
      ]);
      await app.db.delete(app.db.playlistEntries).go();
      await app.db.delete(app.db.playlists).go();
      await app.db.delete(app.db.tracks).go();
      await app.db.delete(app.db.albums).go();
      await app.db.delete(app.db.artists).go();
      await app.db.delete(app.db.recommendationsCache).go();
      await settle(tester);
      final before = reads;
      await tester.tap(find.widgetWithText(FilledButton, 'Try again'));
      await settle(tester);
      expect(reads, before + 1);
      expect(scheduler.asked, 1);
      await tester.tap(find.text('Details'));
      await settle(tester);
      expect(find.byType(DiagnosticsScreen), findsOneWidget);
      // The page's own look-ups have timeouts: let them end.
      await settle(tester);
      await tester.pump(const Duration(minutes: 1));
      await tester.pageBack();
      await settle(tester);
      await tester.pump(const Duration(minutes: 1));
      await closeApp(tester, app.db);
    });

    testWidgets('an account that cannot be read: Try again reads it again',
        (tester) async {
      var reads = 0;
      final app = await pumpApp(tester, overrides: [
        activeServerProvider.overrideWith((ref) {
          reads++;
          return Stream<ServerRow?>.error(StateError('unreadable'));
        }),
      ]);
      await settle(tester);
      final before = reads;
      await tester.tap(find.widgetWithText(FilledButton, 'Try again'));
      await settle(tester);
      expect(reads, before + 1);
      await closeApp(tester, app.db);
    });

    testWidgets('a count that never answers: Try again counts again',
        (tester) async {
      var reads = 0;
      final app = await pumpApp(tester, overrides: [
        trackCountProvider.overrideWith((ref) {
          reads++;
          final never = StreamController<int>();
          ref.onDispose(never.close);
          return never.stream;
        }),
      ]);
      await settle(tester);
      await tester.pump(LibraryWayOut.patience);
      final before = reads;
      await tester.tap(find.widgetWithText(FilledButton, 'Try again'));
      await settle(tester);
      expect(reads, before + 1);
      await closeApp(tester, app.db);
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

    testWidgets('a count that fails claims nothing over a song on the screen',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        trackCountProvider
            .overrideWith((ref) => Stream<int>.error(StateError('db'))),
      ]);
      await (app.db.delete(app.db.playlists)
            ..where((p) => p.id.isNotValue('pl1')))
          .go();
      GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/library');
      await settle(tester);
      await tester.tap(find.text('Playlists'));
      await settle(tester);
      expect(find.text('Prog Snob'), findsOneWidget);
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
