import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/fake_encore_server.dart';
import '../../support/fake_http.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// Q8, the queue advisor's ruling of 22 Dec 2026 (point 27, fault 4): in a Jam the heart in the
/// player works for every song. On a song that is not in my library it saves the song there and
/// likes it; taking the heart away takes it out of Liked Songs only.
class _Shows extends JamController {
  _Shows(this.shown);

  final JamSession shown;

  @override
  JamSession build() => shown;
}

void main() {
  late Directory folder;
  const paths = MethodChannel('plugins.flutter.io/path_provider');

  setUpAll(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    await loadAppFonts();
    folder = await Directory.systemTemp.createTemp('jam_heart');
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(paths, (call) async => folder.path);
  });
  tearDownAll(() async {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(paths, null);
    try {
      await folder.delete(recursive: true);
    } on FileSystemException {
      // Something still holds a file there: it is in the system's temporary folder.
    }
  });

  late FakeEncoreServer encore;

  setUp(() => encore = FakeEncoreServer());

  /// The server knows the Jam's song `sr_<n>`.
  void known(int n) {
    final made = encore.addRef('Song $n', 'Artist');
    encore.refs['sr_$n'] = {...encore.refs.remove(made)!, 'id': 'sr_$n'};
  }

  /// Holds the server's answer to the Jam song's ref until the returned gate is
  /// completed: a save that is still out.
  Completer<void> holdRefs() {
    final gate = Completer<void>();
    final answer = encore.adapter.fallback!;
    encore.adapter.fallback = (r) async {
      if (r.uri.path == '/encore/api/v1/refs/sr_1') await gate.future;
      return answer(r);
    };
    return gate;
  }

  /// The app in a Jam, its player on the Jam's song `sr_1`, which is not in this phone's library.
  Future<({AppDatabase db, int serverId, FakePlaybackFacade facade})>
      openPlayer(WidgetTester tester) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      session: (ref) async {
        final db = ref.read(databaseProvider);
        await db.update(db.servers).write(
              ServersCompanion(
                capabilitiesJson: Value(jsonEncode({'encore': true})),
              ),
            );
        final server = (await db.select(db.servers).get()).first;
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: server,
          password: 'x',
          dio: fakeDio(encore.adapter),
        );
        ref.onDispose(() => unawaited(session.dispose()));
        return session;
      },
      overrides: [
        jamServerProvider.overrideWith((ref) async => FakeJamServer()),
        jamControllerProvider.overrideWith(
          () => _Shows(
            inJam(
              snapshot(
                entries: const [1],
                index: 0,
                playing: true,
                devices: [device('pn_me', 'dv_me', plays: false)],
              ),
            ),
          ),
        ),
      ],
    );
    app.facade.emit(
      PlaybackSnapshot(
        track: const NowPlayingTrack(
          id: 'sr_1',
          title: 'Song 1',
          artist: 'Artist',
        ),
        isPlaying: true,
        queueIndex: 0,
        queueLength: 1,
      ),
    );
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/player'));
    await settle(tester);
    return (db: app.db, serverId: app.serverId, facade: app.facade);
  }

  Future<void> wait(WidgetTester tester) async {
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 60)),
    );
    await settle(tester);
  }

  /// Ends a test: a session's teardown waits on futures that only the real event loop completes.
  Future<void> close(WidgetTester tester, AppDatabase db) async {
    await tester.pumpWidget(const SizedBox.shrink());
    await wait(tester);
    await tester.pump(const Duration(seconds: 11));
    await wait(tester);
    await closeApp(tester, db);
  }

  testWidgets(
    'in a Jam, the heart on a song outside the library saves it there and likes it',
    (tester) async {
      known(1);
      final app = await openPlayer(tester);
      expect(encore.likes, isEmpty);

      await tester.tap(find.byTooltip('Add to Liked Songs'));
      await wait(tester);

      expect(
          encore.likes.keys,
          [
            'sr_1',
          ],
          reason: 'the like reached the server');
      final rows = await (app.db.select(
        app.db.tracks,
      )..where((t) => t.id.equals('sr_1')))
          .get();
      expect(rows, hasLength(1), reason: 'the song is in my library now');
      expect(rows.single.starredAtMs, isNotNull);
      expect(
        find.byIcon(Icons.favorite_rounded),
        findsOneWidget,
        reason: 'the heart answers the tap',
      );

      // And taking it away takes it out of Liked Songs only.
      await tester.tap(find.byTooltip('Remove from Liked Songs'));
      await wait(tester);

      expect(encore.likes, isEmpty);
      final after = await (app.db.select(
        app.db.tracks,
      )..where((t) => t.id.equals('sr_1')))
          .get();
      expect(
        after,
        hasLength(1),
        reason: 'the song stays in the library; only the like went',
      );
      expect(after.single.starredAtMs, isNull);

      await close(tester, app.db);
    },
  );

  testWidgets(
    'leaving the player while the heart is saving still saves the song and likes it',
    (tester) async {
      known(1);
      final app = await openPlayer(tester);
      final gate = holdRefs();

      await tester.tap(find.byTooltip('Add to Liked Songs'));
      await tester.pump();

      // The player is left before the server has answered the ref.
      await tester.tap(find.byTooltip('Close player'));
      await tester.pumpAndSettle();
      gate.complete();
      await wait(tester);

      final rows = await (app.db.select(
        app.db.tracks,
      )..where((t) => t.id.equals('sr_1')))
          .get();
      expect(rows, hasLength(1),
          reason: 'the song is saved even though the player was left');
      expect(encore.likes.keys, ['sr_1'],
          reason: 'the like finished too, with no unmounted ref');

      await close(tester, app.db);
    },
  );

  testWidgets(
    'a second press while the heart is saving does not save twice',
    (tester) async {
      known(1);
      final app = await openPlayer(tester);
      final gate = holdRefs();

      await tester.tap(find.byTooltip('Add to Liked Songs'));
      await tester.pump();
      await tester.tap(find.byTooltip('Add to Liked Songs'));
      await tester.pump();
      gate.complete();
      await wait(tester);

      expect(encore.calls['GET refs/{id}'], 1, reason: 'one save, not two');
      expect(encore.likes.keys, ['sr_1']);
      final rows = await (app.db.select(
        app.db.tracks,
      )..where((t) => t.id.equals('sr_1')))
          .get();
      expect(rows, hasLength(1));

      await close(tester, app.db);
    },
  );
}
