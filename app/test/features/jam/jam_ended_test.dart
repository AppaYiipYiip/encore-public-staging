import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/features/jam/jam_ended.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/fake_encore_server.dart';
import '../../support/fake_http.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// The page of a Jam that is over, over a real session with a stand-in Encore server: what a person likes there is really in their library
/// (design S-50, docs/13 section 5).
class _Shows extends JamController {
  _Shows(this.shown);

  final JamSession shown;

  @override
  JamSession build() => shown;
}

void main() {
  late Directory folder;
  const paths = MethodChannel('plugins.flutter.io/path_provider');

  // A real session reaches the picture caches, which ask the phone for a folder: without one the question fails at whatever moment it
  // is asked, and takes the test that happens to be running with it.
  setUpAll(() async {
    TestWidgetsFlutterBinding.ensureInitialized();
    await loadAppFonts();
    folder = await Directory.systemTemp.createTemp('jam_ended');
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

  /// The server knows the Jam's song `sr_<n>` (under [as], when it has merged it into another).
  void known(int n, {String? as}) {
    final made = encore.addRef('Song $n', 'Artist');
    encore.refs['sr_$n'] = {...encore.refs.remove(made)!, 'id': as ?? 'sr_$n'};
  }

  Future<({AppDatabase db, int serverId})> open(WidgetTester tester,
      {Future<void> Function(AppDatabase db, int serverId)? seed}) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      session: (ref) async {
        final db = ref.read(databaseProvider);
        await db.update(db.servers).write(ServersCompanion(
            capabilitiesJson: Value(jsonEncode({'encore': true}))));
        final server = (await db.select(db.servers).get()).first;
        await seed?.call(db, server.id);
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
        jamControllerProvider.overrideWith(() => _Shows(JamSession(
            phase: JamPhase.ended,
            jam: snapshot(index: 1),
            why: JamEndReason.hostLeft))),
      ],
    );
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
    return (db: app.db, serverId: app.serverId);
  }

  Future<void> wait(WidgetTester tester) async {
    await tester
        .runAsync(() => Future<void>.delayed(const Duration(milliseconds: 60)));
    await settle(tester);
  }

  /// The Jam's songs in Liked Songs: a like counts only on a row that is not retired, as that list has it.
  Future<List<String>> liked(AppDatabase db, int serverId) async {
    final rows = await (db.select(db.tracks)
          ..where((t) => t.serverId.equals(serverId))
          ..where((t) => t.starredAtMs.isNotNull())
          ..where((t) => t.deletedAtMs.isNull()))
        .get();
    return [
      for (final r in rows)
        if (r.id.startsWith('sr_')) r.id
    ];
  }

  /// The mark of a liked song.
  final likedMark = find.byWidgetPredicate(
      (w) => w is Icon && w.semanticLabel == 'Liked',
      description: 'the liked mark');

  /// Ends a test: a session's teardown waits on futures that only the real event loop completes, so it is given one before the app goes.
  Future<void> close(WidgetTester tester, AppDatabase db) async {
    await tester.pumpWidget(const SizedBox.shrink());
    await wait(tester);
    // The picture caches tidy themselves ten seconds after they are first read.
    await tester.pump(const Duration(seconds: 11));
    await wait(tester);
    await closeApp(tester, db);
  }

  Finder more(String title) => find.descendant(
      of: find.ancestor(of: find.text(title), matching: find.byType(InkWell)),
      matching: find.byTooltip('More options'));

  Future<void> likeFromMenu(WidgetTester tester, String title) async {
    await tester.tap(more(title));
    await wait(tester);
    await tester.tap(find.text('Add to Liked Songs'));
    await wait(tester);
  }

  testWidgets(
      'a song liked from its menu is in Liked Songs and on the server, also on a phone that never played it',
      (tester) async {
    known(1);
    known(2);
    final app = await open(tester);
    expect(await liked(app.db, app.serverId), isEmpty);

    await likeFromMenu(tester, 'Song 1');

    expect(await liked(app.db, app.serverId), ['sr_1']);
    expect(encore.likes.keys, ['sr_1']);
    expect(likedMark, findsOneWidget);
    await close(tester, app.db);
  });

  testWidgets('a swipe likes a song, and a second one takes it back',
      (tester) async {
    known(1);
    known(2);
    final app = await open(tester);

    await tester.drag(find.text('Song 2'), const Offset(-300, 0));
    await wait(tester);
    expect(await liked(app.db, app.serverId), ['sr_2']);

    await tester.drag(find.text('Song 2'), const Offset(-300, 0));
    await wait(tester);
    expect(await liked(app.db, app.serverId), isEmpty);
    expect(encore.likes, isEmpty);
    await close(tester, app.db);
  });

  testWidgets(
      'a song whose row had been retired comes back, so that the like is not hidden with it',
      (tester) async {
    known(1);
    final app = await open(tester, seed: (db, serverId) async {
      await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: 'sr_1',
          title: 'Song 1',
          isRef: const Value(true),
          deletedAtMs: const Value(1700000000000)));
    });

    await likeFromMenu(tester, 'Song 1');

    expect(await liked(app.db, app.serverId), ['sr_1']);
    await close(tester, app.db);
  });

  testWidgets('a song the server has merged into another is liked as that one',
      (tester) async {
    known(1, as: 'sr_9');
    encore.refs['sr_9'] = encore.refs['sr_1']!;
    final app = await open(tester);

    await likeFromMenu(tester, 'Song 1');

    expect(await liked(app.db, app.serverId), ['sr_9']);
    expect(likedMark, findsOneWidget);
    await close(tester, app.db);
  });

  testWidgets('a song the server does not give is said so, and nothing is kept',
      (tester) async {
    final app = await open(tester);
    encore.online = false;

    await tester.tap(more('Song 1'));
    await wait(tester);

    expect(find.text(kJamSongNotGiven), findsOneWidget);
    expect(find.text('Add to Liked Songs'), findsNothing);
    expect(await liked(app.db, app.serverId), isEmpty);
    await close(tester, app.db);
  });
}
