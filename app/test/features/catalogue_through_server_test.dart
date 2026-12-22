import 'dart:async';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// P2-12 / ADR-R38, the whole way: a signed-in phone on an Encore server
/// searches, browses and opens catalogue pages through ITS OWN SERVER, never
/// through an outside catalogue. And what the server cannot give (switched off,
/// resting, unreachable) is a quiet screen with words - never a crash, an
/// endless spinner or "No results".
void main() {
  setUpAll(loadAppFonts);

  /// The session the app runs on, so a test can put it to the background (which
  /// cancels its sync timers) before the widget tree is unmounted.
  ServerSession? built;

  /// The app over a real Encore session whose catalogue is [encore]'s.
  Future<({AppDatabase db, int serverId})> open(
      WidgetTester tester, FakeEncoreServer encore) async {
    final app = await pumpApp(
      tester,
      realCatalogue: true,
      session: (ref) async {
        final db = ref.read(databaseProvider);
        final server = (await db.select(db.servers).get()).first;
        // This phone has been moved onto an Encore server.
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
        built = session;
        return session;
      },
    );
    await settle(tester);
    return (db: app.db, serverId: app.serverId);
  }

  /// Unmounts the app with the session's sync timers cancelled first (the
  /// session itself is disposed by the scope afterwards).
  Future<void> close(WidgetTester tester, AppDatabase db) async {
    built?.onBackground();
    await tester.pump(const Duration(milliseconds: 100));
    built?.onBackground();
    await closeApp(tester, db);
  }

  /// Types [text] one letter at a time, quickly, as a person does, then lets
  /// the screen's and the catalogue's debounces go by.
  Future<void> typeBurst(WidgetTester tester, String text) async {
    await tester.tap(find.text('Search').last);
    await settle(tester);
    final field = find.byType(TextField);
    var typed = '';
    for (final letter in text.split('')) {
      typed += letter;
      await tester.enterText(field, typed);
      await tester.pump(const Duration(milliseconds: 50));
    }
    await tester.pump(const Duration(milliseconds: 700));
    await settle(tester);
  }

  FakeEncoreServer withCatalogue() => FakeEncoreServer()
    ..catalogueArtists['1'] = {
      'id': '1',
      'name': 'Tool',
      'picture': null,
      'fans': 1200,
      'albumCount': 5,
    }
    ..catalogueTracks['100'] = {
      'id': '100',
      'title': 'Schism',
      'artists': [
        {'id': '1', 'name': 'Tool'}
      ],
      'album': {'id': '10', 'title': 'Lateralus'},
      'durationMs': 400000,
      'trackNo': 5,
      'discNo': 1,
    };

  testWidgets(
      'search-as-you-type is ONE request to the Encore server, and its answer is drawn',
      (tester) async {
    final encore = withCatalogue();
    final app = await open(tester, encore);

    await typeBurst(tester, 'tool');

    final searches =
        encore.catalogueCalls.where((call) => call == 'search').length;
    expect(searches, 1,
        reason: 'the debounce asks once for the query that settled, '
            'not once per letter');
    expect(find.text('Schism'), findsOneWidget,
        reason: 'the rows came from the server\'s own catalogue');
    await close(tester, app.db);
  });

  testWidgets(
      'a catalogue switched off: no Browse tiles, no request, one calm sentence',
      (tester) async {
    final encore = FakeEncoreServer()
      ..catalogueOff = true
      ..hasCatalogue = false;
    final app = await open(tester, encore);

    expect(find.text('Browse all'), findsNothing,
        reason: 'a tile that can only open an empty page is not offered');

    await typeBurst(tester, 'tool');

    expect(find.text('The catalogue is not available'), findsOneWidget);
    expect(find.textContaining('No results'), findsNothing,
        reason: 'the catalogue did not say there is nothing');
    expect(encore.catalogueCalls, isEmpty,
        reason: 'a server that does not list the catalogue is never asked');
    await close(tester, app.db);
  });

  testWidgets('a resting catalogue: the busy sentence, and no retry storm',
      (tester) async {
    final encore = withCatalogue()..catalogueRetryAfterMs = 20000;
    final app = await open(tester, encore);

    await typeBurst(tester, 'tool');

    expect(find.text('The catalogue is not available'), findsOneWidget);
    expect(find.textContaining('not answering just now'), findsOneWidget);
    expect(encore.catalogueCalls.where((call) => call == 'search').length, 1,
        reason:
            'the server\'s retryAfterMs is respected: one ask, no retry loop');
    await close(tester, app.db);
  });

  testWidgets('a catalogue route that cannot be reached: quiet words, no crash',
      (tester) async {
    final encore = withCatalogue()..catalogueUnreachable = true;
    final app = await open(tester, encore);

    await typeBurst(tester, 'tool');

    expect(find.text('The catalogue is not available'), findsOneWidget);
    expect(
        find.textContaining('Could not reach the catalogue'), findsOneWidget);
    await close(tester, app.db);
  });

  testWidgets(
      'an album page with no catalogue: the off words, no spinner, nothing to retry',
      (tester) async {
    final encore = FakeEncoreServer()
      ..catalogueOff = true
      ..hasCatalogue = false;
    final app = await open(tester, encore);

    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/search/catalogue/album/10');
    await settle(tester);

    expect(find.text('The catalogue is not available'), findsOneWidget);
    expect(find.textContaining('switched the catalogue off'), findsOneWidget);
    expect(find.text('Try again'), findsNothing,
        reason: 'there is nothing to retry: the catalogue is off');
    expect(find.text("Couldn't load this release"), findsNothing,
        reason: 'the words are not the generic connection ones');
    expect(encore.catalogueCalls, isEmpty,
        reason: 'a server that does not list the catalogue is never asked');
    await close(tester, app.db);
  });
}
