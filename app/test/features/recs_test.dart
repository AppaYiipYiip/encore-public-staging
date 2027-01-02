import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/features/catalogue/catalogue_screens.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// "Made for you" (docs/17): the shelves on Home, a mix as a list that plays, "Not interested" and "Block artist" with Undo, and nothing
/// at all on a server without the feature `recs`.
void main() {
  setUpAll(loadAppFonts);

  late FakeEncoreServer server;
  late FakePlaybackFacade facade;
  ServerSession? built;

  Future<void> pumpUntil(WidgetTester tester, bool Function() done) async {
    for (var i = 0; i < 100 && !done(); i++) {
      await tester.pump(const Duration(milliseconds: 20));
    }
  }

  Map<String, Object?> song(String id) =>
      {'ref': server.refs[id], 'reason': 'Because you play Nora Vale'};

  /// [remembered]: the server's feature words an earlier version of the app left on the phone.
  Future<AppDatabase> open(WidgetTester tester,
      {bool recs = true,
      bool withCatalogueSong = false,
      List<String>? remembered}) async {
    server = FakeEncoreServer()..hasRecs = recs;
    final first = server.addRef('Paper Boats', 'Nora Vale');
    final second = server.addRef('Slow Kites', 'Ben Oru');
    final third = server.addRef('Glass Field', 'Nora Vale');
    server.recsShelves = [
      {
        'id': 'made-for-you',
        'kind': 'mixes',
        'title': 'Made for you',
        'items': [
          {
            'id': 'mix1',
            'title': 'Evening mix',
            'subtitle': 'Nora Vale, Ben Oru and more',
            'items': [
              song(first),
              song(second),
              if (withCatalogueSong)
                {
                  'track': {
                    'id': 'dz1',
                    'title': 'Far Lantern',
                    'artists': [
                      {'id': 'ar8', 'name': 'Ida Fenn'}
                    ],
                    'durationMs': 200000,
                  },
                },
            ],
          },
        ],
      },
      {
        'id': 'new-releases',
        'kind': 'releases',
        'title': 'New releases',
        'items': [
          {
            'album': {
              'id': 'dz9',
              'title': 'Night Orchard',
              'artists': [
                {'id': 'ar9', 'name': 'Nora Vale'}
              ],
            },
            'reason': 'New from Nora Vale',
          },
        ],
      },
      {
        'id': 'rediscover',
        'kind': 'songs',
        'title': 'Old favourites',
        'items': [song(third)],
      },
    ];
    built = null;
    final app = await pumpApp(
      tester,
      size: const Size(390, 1800),
      session: (ref) async {
        final db = ref.read(databaseProvider);
        final row = (await db.select(db.servers).get()).first;
        await (db.update(db.servers)..where((s) => s.id.equals(row.id))).write(
            const ServersCompanion(capabilitiesJson: Value('{"encore":true}')));
        final serverRow = await (db.select(db.servers)
              ..where((s) => s.id.equals(row.id)))
            .getSingle();
        if (remembered != null) {
          await SyncStateStore(db, row.id)
              .set(SyncStateStore.serverFeatures, jsonEncode(remembered));
        }
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: serverRow,
          password: 'x',
          dio: Dio()..httpClientAdapter = server.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        built = session;
        unawaited(session.start());
        return session;
      },
    );
    facade = app.facade..simulateQueue = true;
    await settle(tester);
    await pumpUntil(tester, () => built?.serverFeatures.isNotEmpty ?? false);
    await settle(tester);
    return app.db;
  }

  Future<void> close(WidgetTester tester, AppDatabase db) async {
    built?.onBackground();
    await tester.pump(const Duration(milliseconds: 100));
    await closeApp(tester, db);
  }

  Future<void> openMix(WidgetTester tester) async {
    await tester.tap(find.text('Evening mix'));
    await settle(tester);
  }

  Future<void> openMenuOf(WidgetTester tester, String title) async {
    await tester.tap(find.descendant(
        of: find.widgetWithText(ListTile, title),
        matching: find.byType(TrackMoreButton)));
    await settle(tester);
  }

  Future<void> goToAlbum(WidgetTester tester) async {
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/album/al3');
    await settle(tester);
  }

  testWidgets('Home shows the shelves and a mix opens as a list that plays',
      (tester) async {
    final db = await open(tester);
    expect(find.text('Made for you'), findsOneWidget);
    expect(find.text('Old favourites'), findsOneWidget);
    await openMix(tester);
    expect(find.text('Paper Boats'), findsOneWidget);
    expect(find.text('Slow Kites'), findsOneWidget);
    await tester.tap(find.text('Slow Kites'));
    await settle(tester);
    expect(facade.calls,
        contains('playTracks(2, start=1, source=Evening mix, shuffle=false)'));
    await close(tester, db);
  });

  testWidgets(
      'after an update from a version without "Made for you", Home shows the shelves',
      (tester) async {
    final db = await open(tester, remembered: ['device-auth', 'radio']);
    expect(find.text('Old favourites'), findsOneWidget);
    expect(server.calls['GET recs/home'], 1);
    await close(tester, db);
  });

  testWidgets(
      'a song the server would have to get is named only when the mix is played',
      (tester) async {
    final db = await open(tester, withCatalogueSong: true);
    await openMix(tester);
    expect(find.text('Far Lantern'), findsOneWidget);
    expect(server.calls['POST refs/resolve'], isNull);
    await tester.tap(find.text('Far Lantern'));
    await settle(tester);
    expect(server.calls['POST refs/resolve'], 1);
    expect(facade.calls,
        contains('playTracks(3, start=2, source=Evening mix, shuffle=false)'));
    expect(facade.queue.items.map((i) => i.title),
        ['Paper Boats', 'Slow Kites', 'Far Lantern']);
    expect(facade.snapshot.sourceId, 'recs:mix1');
    await close(tester, db);
  });

  testWidgets('a new release opens its album page', (tester) async {
    final db = await open(tester);
    await tester.tap(find.text('Night Orchard'));
    await settle(tester);
    expect(find.byType(CatalogueAlbumScreen), findsOneWidget);
    await close(tester, db);
  });

  testWidgets('Undo on the block takes it back', (tester) async {
    final db = await open(tester);
    await openMix(tester);
    await openMenuOf(tester, 'Slow Kites');
    await tester.tap(find.text('Block artist'));
    await settle(tester);
    await tester.tap(find.text('Undo'));
    await settle(tester);
    expect(server.recsNo, isEmpty);
    await close(tester, db);
  });

  testWidgets('blocking the artist who plays takes their songs off the queue',
      (tester) async {
    final db = await open(tester);
    await openMix(tester);
    await tester.tap(find.text('Paper Boats'));
    await settle(tester);
    facade.calls.clear();
    await openMenuOf(tester, 'Paper Boats');
    await tester.tap(find.text('Block artist'));
    await settle(tester);
    expect(facade.calls, ['next'],
        reason: 'the one playing is theirs; the one after is not');
    await close(tester, db);
  });

  testWidgets('a mix slow to answer does not take over a later choice',
      (tester) async {
    final db = await open(tester, withCatalogueSong: true);
    final gate = Completer<void>();
    server.resolveGate = gate;
    await openMix(tester);
    await tester.tap(find.text('Far Lantern'));
    await settle(tester);
    facade.emit(const PlaybackSnapshot(sourceId: 'other', isPlaying: true));
    gate.complete();
    await settle(tester);
    expect(facade.calls.where((c) => c.startsWith('playTracks')), isEmpty);
    await close(tester, db);
  });

  testWidgets('"Not interested" takes the song off, and Undo brings it back',
      (tester) async {
    final db = await open(tester);
    await openMix(tester);
    await openMenuOf(tester, 'Paper Boats');
    await tester.tap(find.text('Not interested'));
    await settle(tester);
    expect(server.recsNo.single['kind'], 'song');
    expect(server.recsNo.single['ref'], isNotNull);
    expect(find.text('Paper Boats'), findsNothing);
    await tester.tap(find.text('Undo'));
    await settle(tester);
    expect(server.recsNo, isEmpty);
    expect(find.text('Paper Boats'), findsOneWidget);
    await close(tester, db);
  });

  testWidgets('"Block artist" sends the block, and the song menu unblocks',
      (tester) async {
    final db = await open(tester);
    await openMix(tester);
    await openMenuOf(tester, 'Slow Kites');
    await tester.tap(find.text('Block artist'));
    await settle(tester);
    expect(server.recsNo.single, containsPair('kind', 'block'));
    expect(server.recsNo.single, containsPair('artist', 'Ben Oru'));
    // The snack bar lies over the foot of a menu until it has gone.
    await tester.pump(const Duration(seconds: 5));
    await settle(tester);
    await openMenuOf(tester, 'Slow Kites');
    await tester.tap(find.text('Unblock Ben Oru'));
    await settle(tester);
    expect(server.recsNo, isEmpty);
    await close(tester, db);
  });

  testWidgets('a blocked artist is grey in the library and does not play',
      (tester) async {
    final db = await open(tester);
    await server.call('POST', '/encore/api/v1/recs/feedback',
        {'kind': 'block', 'artist': 'Periphery'});
    // The phone asks for the list again after a change of its own.
    await openMix(tester);
    await openMenuOf(tester, 'Slow Kites');
    await tester.tap(find.text('Block artist'));
    await settle(tester);
    await goToAlbum(tester);
    expect(find.text('Blocked artist'), findsWidgets);
    final before = facade.calls.length;
    await tester.tap(find.byType(TrackTile).first);
    await settle(tester);
    expect(facade.calls.length, before);
    expect(find.text('You blocked this artist.'), findsOneWidget);
    await close(tester, db);
  });

  testWidgets('without the feature: no shelf, no menu line, no request',
      (tester) async {
    final db = await open(tester, recs: false);
    expect(find.text('Evening mix'), findsNothing);
    expect(find.text('Old favourites'), findsNothing);
    await goToAlbum(tester);
    await tester.tap(find.descendant(
        of: find.byType(TrackTile).first,
        matching: find.byIcon(Icons.more_vert_rounded)));
    await settle(tester);
    expect(find.text('Add to queue'), findsOneWidget);
    expect(find.text('Not interested'), findsNothing);
    expect(find.text('Block artist'), findsNothing);
    expect(server.calls.keys.where((k) => k.contains('recs')), isEmpty);
    await close(tester, db);
  });
}
