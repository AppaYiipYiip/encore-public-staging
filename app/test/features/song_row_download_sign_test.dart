import 'package:drift/drift.dart' show Value;
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:encore/features/downloads/keep_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/test_app.dart';

typedef TestApp = ({AppDatabase db, FakePlaybackFacade facade, int serverId});

/// H-phone-13: after Download is pressed on one song, the song's row says it is waiting, downloading or failed (with a way to try again), not
/// nothing until the green mark comes.
void main() {
  setUpAll(loadAppFonts);
  setUp(
    () =>
        SharedPreferences.setMockInitialValues({'encore.libraryScope': 'mine'}),
  );

  // The first song of the test album and its row: every finder is scoped to it (the toast after a press also says "Downloading").
  Finder row() => find.byType(TrackTile).first;
  Finder inRow(Finder what) => find.descendant(of: row(), matching: what);
  Finder waiting() => inRow(find.byIcon(Icons.schedule_rounded));
  Finder spinner() => inRow(find.byType(CircularProgressIndicator));
  Finder failed() => inRow(find.byIcon(Icons.error_outline_rounded));
  Finder done() => inRow(find.byIcon(Icons.arrow_circle_down_rounded));

  Future<TestApp> openAlbum(
    WidgetTester tester, {
    List<Object>? actions,
  }) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      overrides: [
        if (actions != null)
          downloadActionsProvider.overrideWithValue(
            actions.single as DownloadActions,
          ),
      ],
    );
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/album/al1');
    await settle(tester);
    return app;
  }

  Future<void> setRow(
    WidgetTester tester,
    TestApp app,
    int state, {
    String? localPath,
    String id = 'al1-t1',
  }) async {
    await app.db.into(app.db.downloads).insertOnConflictUpdate(
          DownloadsCompanion.insert(
            serverId: app.serverId,
            trackId: id,
            updatedAtMs: 1,
            state: Value(state),
            localPath: Value(localPath),
          ),
        );
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);
  }

  Future<void> pin(TestApp app, String type, String id, {int? stoppedAt}) =>
      app.db.into(app.db.pins).insert(
            PinsCompanion.insert(
              serverId: app.serverId,
              targetType: type,
              targetId: id,
              createdAtMs: 1,
              stoppedAtMs: Value(stoppedAt),
            ),
          );

  testWidgets(
    'from the press on, the row says waiting, then downloading, then failed, then done',
    (tester) async {
      final app = await openAlbum(tester);
      expect(waiting(), findsNothing);

      await tester.tap(find.byTooltip('More options').at(1));
      await settle(tester);
      await tester.tap(find.text('Download'));
      await tester.pump(const Duration(milliseconds: 600));
      await settle(tester);
      expect(waiting(), findsOneWidget, reason: 'the press shows at once');

      await setRow(tester, app, 0);
      expect(waiting(), findsOneWidget);
      await setRow(tester, app, 1);
      expect(spinner(), findsOneWidget);
      expect(waiting(), findsNothing);
      await setRow(tester, app, 3);
      expect(failed(), findsOneWidget);
      expect(inRow(find.textContaining('Download failed')), findsOneWidget);
      expect(spinner(), findsNothing);
      await setRow(tester, app, 2, localPath: '/x/al1-t1.opus');
      expect(failed(), findsNothing);
      expect(done(), findsOneWidget);
      await closeApp(tester, app.db);
    },
  );

  testWidgets('the player and the queue say it too, and can try again', (
    tester,
  ) async {
    final actions = _Actions();
    final app = await pumpApp(
      tester,
      playing: samplePlaying(),
      overrides: [downloadActionsProvider.overrideWithValue(actions)],
    );
    // The player's song, al3-t1, is the first of the queue too.
    final song = await (app.db.select(
      app.db.tracks,
    )..where((t) => t.id.equals('al3-t1')))
        .getSingle();
    app.facade.emitQueue(
      QueueSnapshot(
        items: [QueueItem.fromTrack(song, uid: 1)],
        currentIndex: 0,
      ),
    );
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go('/player');
    await settle(tester);
    expect(find.text('Waiting to download'), findsNothing);

    await pin(app, 'track', 'al3-t1');
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);
    expect(find.text('Waiting to download'), findsOneWidget);
    await setRow(tester, app, 1, id: 'al3-t1');
    expect(find.text('Downloading'), findsOneWidget);
    await setRow(tester, app, 3, id: 'al3-t1');
    expect(find.text('Download failed'), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await settle(tester);
    expect(actions.retries, 1);

    await tester.tap(find.byTooltip('Queue'));
    await settle(tester);
    await tester.tap(find.byTooltip('Try the download again'));
    await settle(tester);
    expect(actions.retries, 2);
    await closeApp(tester, app.db);
  });

  testWidgets(
    'a failed song of a downloaded playlist can be tried again from its row, without a pin of its own',
    (tester) async {
      final actions = _Actions();
      final app = await openAlbum(tester, actions: [actions]);
      await pin(app, 'playlist', 'pl2'); // holds al1-t1
      await setRow(tester, app, 3);

      await tester.tap(inRow(find.byTooltip('Try the download again')));
      await settle(tester);

      expect(actions.retries, 1);
      expect(actions.pins, 0);
      await closeApp(tester, app.db);
    },
  );

  testWidgets(
      'a song of a playlist that the server gave up on says so too, and Retry asks for that playlist again',
      (tester) async {
    final keep = _Keep();
    final app = await pumpApp(tester, size: const Size(390, 1400), overrides: [
      keepProvider.overrideWith(() => keep),
      downloadActionsProvider.overrideWithValue(_Actions()),
    ]);
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/album/al1');
    await settle(tester);
    await pin(app, 'playlist', 'pl2'); // holds al1-t1
    await setRow(tester, app, 0);

    expect(failed(), findsOneWidget);
    expect(waiting(), findsNothing);
    await tester.tap(inRow(find.byTooltip('Try the download again')));
    await settle(tester);
    expect(keep.retried, [const KeepGroupKey('playlist', 'pl2')]);
    await closeApp(tester, app.db);
  });

  testWidgets('a stopped song says nothing: it is not waiting for anything', (
    tester,
  ) async {
    final app = await openAlbum(tester);
    await pin(app, 'track', 'al1-t1', stoppedAt: 2);
    await setRow(tester, app, 0);
    expect(waiting(), findsNothing);
    expect(spinner(), findsNothing);
    expect(failed(), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
    'a refresh that failed keeps its old copy: the row says no failure',
    (tester) async {
      final app = await openAlbum(tester);
      await pin(app, 'track', 'al1-t1');
      await setRow(tester, app, 3, localPath: '/x/al1-t1.opus');
      expect(failed(), findsNothing);
      expect(waiting(), findsNothing);
      await closeApp(tester, app.db);
    },
  );
}

/// A server that could not get the first song of the playlist.
class _Keep extends KeepController {
  final List<KeepGroupKey> retried = [];

  @override
  KeepState build() => KeepState(supported: true, groups: {
        const KeepGroupKey('playlist', 'pl2'): const KeepGroup(
          kind: 'playlist',
          id: 'pl2',
          total: 1,
          ready: 0,
          keeping: 0,
          queued: 0,
          failed: 1,
          retryable: 1,
          failures: [
            KeepFailure(
                ref: 'al1-t1',
                title: 'Some song',
                artist: 'Some artist',
                reason: 'Could not get it',
                retry: true)
          ],
        ),
      });

  @override
  Future<int?> retry(KeepGroupKey key) async {
    retried.add(key);
    return 1;
  }
}

class _Actions implements DownloadActions {
  int retries = 0;
  int pins = 0;

  @override
  Future<void> pin(
    PinTargetType type,
    String targetId, {
    AudioQuality? quality,
    List<String> alongside = const [],
  }) async {
    pins++;
  }

  @override
  Future<void> unpin(PinTargetType type, String targetId) async {}

  @override
  Future<void> retry() async => retries++;

  @override
  Future<void> stop(List<PinKey> pins) async {}

  @override
  Future<void> resume(List<PinKey> pins) async {}

  @override
  Future<void> removeAll() async {}
}
