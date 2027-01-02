import 'package:drift/drift.dart' show Value;
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/features/downloads/keep_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// REQ-DLD-03 and 04: Downloaded lists the songs the server cannot get, once each, by why, with where they are.
class _FixedKeep extends KeepController {
  _FixedKeep(this.fixed);

  final KeepState fixed;

  @override
  KeepState build() => fixed;
}

KeepFailure _failure(String ref, String title,
        {String? cannot, bool retry = false}) =>
    KeepFailure(
      ref: ref,
      title: title,
      artist: 'The Nobodies',
      reason: 'Not available.',
      retry: retry,
      cannot: cannot,
    );

KeepGroup _group(String id, List<KeepFailure> failures) => KeepGroup(
      kind: 'playlist',
      id: id,
      total: 6,
      ready: 6 - failures.length,
      keeping: 0,
      queued: 0,
      failed: failures.length,
      retryable: failures.where((f) => f.retry).length,
      failures: failures,
    );

void main() {
  setUpAll(loadAppFonts);

  testWidgets(
      'one list of the songs that cannot be had, also when nothing is downloaded',
      (tester) async {
    final shared = _failure('al3-t1', 'Paper Boats', cannot: 'age_restricted');
    final keep = KeepState(
      supported: true,
      answered: true,
      groups: {
        for (final g in [
          _group('pl1', [
            shared,
            _failure('al1-t1', 'Tin Roof', cannot: 'removed'),
            // A server hiccup is not a song that cannot be had.
            _failure('al2-t3', 'Slow Kettle', retry: true),
          ]),
          _group('pl2', [shared]),
        ])
          g.key: g,
      },
    );
    final app = await pumpApp(tester,
        size: const Size(390, 1400),
        overrides: [keepProvider.overrideWith(() => _FixedKeep(keep))]);
    for (final id in ['pl1', 'pl2']) {
      await app.db.into(app.db.pins).insert(PinsCompanion.insert(
            serverId: app.serverId,
            targetType: 'playlist',
            targetId: id,
            createdAtMs: 1,
          ));
    }
    // A song downloaded on its own, which the server refused: only the phone's row knows it.
    await app.db.into(app.db.pins).insert(PinsCompanion.insert(
          serverId: app.serverId,
          targetType: 'track',
          targetId: 'al2-t4',
          createdAtMs: 1,
        ));
    await app.db.into(app.db.downloads).insert(DownloadsCompanion.insert(
          serverId: app.serverId,
          trackId: 'al2-t4',
          state: const Value(3),
          lastError:
              const Value('The server could not get this song [not_found]'),
          updatedAtMs: 0,
        ));

    // A refusal with a reason of its own kind (too big, for one).
    await app.db.into(app.db.pins).insert(PinsCompanion.insert(
          serverId: app.serverId,
          targetType: 'track',
          targetId: 'al4-t2',
          createdAtMs: 1,
        ));
    await app.db.into(app.db.downloads).insert(DownloadsCompanion.insert(
          serverId: app.serverId,
          trackId: 'al4-t2',
          state: const Value(3),
          lastError: const Value('The server could not get this song [other]'),
          updatedAtMs: 0,
        ));

    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/library');
    await settle(tester);
    // Library > Downloaded, the view people use.
    await tester.ensureVisible(find.text('Downloaded'));
    await tester.pump();
    await tester.tap(find.text('Downloaded'));
    await settle(tester);

    expect(find.text('Cannot be downloaded • 4'), findsOneWidget);
    await tester.tap(find.text('Cannot be downloaded • 4'));
    await settle(tester);

    expect(find.text('Needs an age check'), findsOneWidget);
    expect(find.text('Removed from YouTube'), findsOneWidget);
    expect(find.text('Not found'), findsOneWidget);
    expect(find.text('Other reasons'), findsOneWidget);
    expect(find.text('Paper Boats'), findsOneWidget);
    expect(find.textContaining('in Liked Songs, Prog Snob'), findsOneWidget);
    expect(find.text('Slow Kettle'), findsNothing);

    // The page a download's notification opens has the same list, though nothing is downloaded.
    GoRouter.of(element).go('/library/downloaded');
    await settle(tester);
    expect(find.text('Cannot be downloaded • 4'), findsOneWidget);
    expect(find.text('Nothing downloaded yet'), findsNothing);
    await closeApp(tester, app.db);
  });
}
