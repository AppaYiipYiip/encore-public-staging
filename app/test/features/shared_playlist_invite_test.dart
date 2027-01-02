import 'dart:async';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/app/share_out.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// N-56: looking at who is in a playlist makes no link; a link is made when the maker asks for one, and the list hands out that one.
void main() {
  setUpAll(loadAppFonts);

  const playlistId = 'pl_11111111111111111111111111';

  testWidgets('opening the list makes no link; Invite someone makes one',
      (tester) async {
    final server = FakeEncoreServer()..hasSharedPlaylists = true;
    server.addPlaylist(playlistId, 'Road trip', []);
    final shared = _Share();
    ServerSession? built;
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      overrides: [shareOutProvider.overrideWithValue(shared)],
      session: (ref) async {
        final db = ref.read(databaseProvider);
        final row = (await db.select(db.servers).get()).first;
        await (db.update(db.servers)..where((s) => s.id.equals(row.id))).write(
            const ServersCompanion(capabilitiesJson: Value('{"encore":true}')));
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: await (db.select(db.servers)
                ..where((s) => s.id.equals(row.id)))
              .getSingle(),
          password: 'x',
          dio: Dio()..httpClientAdapter = server.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        built = session;
        unawaited(session.start());
        return session;
      },
    );

    Future<void> pumpUntil(bool Function() done) async {
      for (var i = 0; i < 100 && !done(); i++) {
        await tester.pump(const Duration(milliseconds: 20));
      }
    }

    await settle(tester);
    await pumpUntil(() => built?.serverFeatures.isNotEmpty ?? false);
    final there = await (app.db.select(app.db.playlists)
          ..where((p) => p.id.equals(playlistId)))
        .getSingleOrNull();
    if (there == null) {
      await app.db.into(app.db.playlists).insert(PlaylistsCompanion.insert(
            serverId: app.serverId,
            id: playlistId,
            name: 'Road trip',
            owner: const Value('marwa'),
            entriesFetchedAtMs: const Value(1),
          ));
    }
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/playlist/$playlistId');
    await settle(tester);

    await tester.tap(find.byTooltip('More options').first);
    await settle(tester);
    await tester.tap(find.byKey(const Key('collection-collaborators')));
    await settle(tester);
    await pumpUntil(() => server.invitesMade > 0);
    expect(find.text('People who can edit'), findsOneWidget);
    expect(server.invitesMade, 0);

    await tester.tap(find.byKey(const Key('playlist-invite')));
    await pumpUntil(() => shared.texts.isNotEmpty);
    await tester.tap(find.byKey(const Key('playlist-invite')));
    await pumpUntil(() => shared.texts.length > 1);
    expect(server.invitesMade, 1, reason: 'the same link is handed out again');
    expect(shared.texts.toSet(), hasLength(1));

    built?.onBackground();
    await tester.pump(const Duration(milliseconds: 100));
    await closeApp(tester, app.db);
  });
}

class _Share implements ShareOut {
  final List<String> texts = [];

  @override
  Future<bool> text(String text) async {
    texts.add(text);
    return true;
  }
}
