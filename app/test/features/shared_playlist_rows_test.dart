import 'package:drift/drift.dart' show Value;
import 'package:encore/data/db/app_database.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// N-56: on a shared playlist's page each song says who added it, and the header who made it.
void main() {
  setUpAll(loadAppFonts);

  testWidgets('a shared playlist says who made it and who added each song',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    final user = (await app.db.select(app.db.servers).get()).single.username;
    await app.db.into(app.db.playlists).insert(PlaylistsCompanion.insert(
          serverId: app.serverId,
          id: 'pl-shared',
          name: 'Road trip',
          owner: Value(user),
          role: const Value('editor'),
          makerName: const Value('Nina'),
          peopleJson: const Value(
              '[{"id":"pn_1","name":"Nina","role":"owner"},{"id":"pn_2","name":"Karim","role":"editor"}]'),
          songCount: const Value(1),
          entriesFetchedAtMs: const Value(1),
        ));
    final track = (await app.db.select(app.db.tracks).get()).first;
    await app.db
        .into(app.db.playlistEntries)
        .insert(PlaylistEntriesCompanion.insert(
          serverId: app.serverId,
          playlistId: 'pl-shared',
          position: 0,
          trackId: track.id,
          entryId: const Value('pe_1'),
          addedByName: const Value('Karim'),
        ));

    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/playlist/pl-shared');
    await settle(tester);

    expect(find.textContaining('added by Karim'), findsOneWidget);
    expect(find.textContaining('Nina made it'), findsOneWidget);
    expect(find.textContaining('2 people can edit'), findsOneWidget);
    await closeApp(tester, app.db);
  });
}
