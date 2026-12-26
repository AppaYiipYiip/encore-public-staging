import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:encore/app/notifications.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/downloads/download_notifications_prompt.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_disk_space.dart';
import '../support/fake_download_transport.dart';
import '../support/test_app.dart';

/// D-26 and D-32 (F31, F49): More options on a song row opens the song's menu, and the menu can download that one song, or take it off the
/// phone again, without touching the playlist or album it is in. On an album, long-press starts selection.
void main() {
  setUpAll(loadAppFonts);
  setUp(() =>
      SharedPreferences.setMockInitialValues({'encore.libraryScope': 'mine'}));

  Future<void> open(WidgetTester tester, String location) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go(location);
    await settle(tester);
  }

  Future<void> pin(AppDatabase db, int serverId, String type, String id) =>
      db.into(db.pins).insert(PinsCompanion.insert(
            serverId: serverId,
            targetType: type,
            targetId: id,
            createdAtMs: 1,
          ));

  Future<void> onPhone(AppDatabase db, int serverId, String trackId) =>
      db.into(db.downloads).insert(DownloadsCompanion.insert(
            serverId: serverId,
            trackId: trackId,
            state: const Value(2),
            localPath: Value('/x/$trackId.opus'),
            bytes: const Value(5 * 1024 * 1024),
            updatedAtMs: 0,
          ));

  /// One row of the phone's download table: [localPath] is set when a FILE of
  /// the song is on the phone, whatever the row's state (a refresh keeps it).
  Future<void> downloadRow(AppDatabase db, int serverId, String trackId,
          {required int state, String? localPath}) =>
      db.into(db.downloads).insert(DownloadsCompanion.insert(
            serverId: serverId,
            trackId: trackId,
            state: Value(state),
            localPath: Value(localPath),
            attempts: const Value(1),
            updatedAtMs: 0,
          ));

  /// The first song's three-dot menu (index 0 is the page header's).
  Future<void> openFirstSongMenu(WidgetTester tester) async {
    await tester.tap(find.byTooltip('More options').at(1));
    await settle(tester);
  }

  /// The real download manager over the test's own database, so a Remove can be
  /// held to what it really does (cancel the transfer, delete the row).
  Future<DownloadManager?> realManager(Ref ref) async {
    final serverId = await ref.watch(activeServerIdProvider.future);
    if (serverId == null) return null;
    final db = ref.watch(databaseProvider);
    final clock = ref.watch(clockProvider);
    final manager = DownloadManager(
      db: db,
      serverId: serverId,
      repository: DownloadsRepository(db, serverId, clock: clock),
      transport: FakeDownloadTransport(),
      clock: clock,
      policy: () => const DownloadPolicy(),
      urlBuilder: (id,
              {quality = AudioQuality.original,
              String? sourceSuffix,
              int? sourceBitRate}) async =>
          Uri.parse('https://srv/$id'),
      diskSpace: FakeDiskSpace(100 * 1024 * 1024 * 1024),
    );
    await manager.start();
    ref.onDispose(() => unawaited(manager.dispose()));
    return manager;
  }

  testWidgets('More options on a song row opens the song menu', (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await open(tester, '/home/album/al1');

    await openFirstSongMenu(tester);

    expect(find.text('Add to playlist'), findsOneWidget);
    expect(find.text('Add to Liked Songs'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('the menu offers Download, and choosing it pins that one song',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsNothing);
    await tester.tap(find.text('Download'));
    await settle(tester);

    final pins = await app.db.select(app.db.pins).get();
    expect(pins.map((p) => (p.targetType, p.targetId)), [('track', 'al1-t1')],
        reason: 'only this song, not the album');
    expect(find.textContaining('Downloading'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'Download in the song menu asks once about download progress after the menu has closed; "Not now" is final (D-52)',
      (tester) async {
    final phone = _AskingNotifications();
    final app = await pumpApp(tester,
        size: const Size(390, 1400),
        overrides: [localNotificationsProvider.overrideWithValue(phone)]);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    await tester.tap(find.text('Download'));
    await settle(tester);

    final pins = await app.db.select(app.db.pins).get();
    expect(pins.map((p) => (p.targetType, p.targetId)), [('track', 'al1-t1')],
        reason: 'the download started first');
    expect(find.text('Add to playlist'), findsNothing,
        reason: 'the menu has closed');
    expect(find.text(DownloadNotificationsPage.title), findsOneWidget,
        reason: 'and the question still came, although the menu is gone');
    expect(phone.asked, 0, reason: 'the phone is asked only on "Allow"');

    await tester.tap(find.text('Not now'));
    await settle(tester);
    expect(find.text(DownloadNotificationsPage.title), findsNothing);

    // The next Download, from another song's menu: the download goes ahead and nothing is asked.
    await tester.tap(find.byTooltip('More options').at(2));
    await settle(tester);
    await tester.tap(find.text('Download'));
    await settle(tester);
    expect(find.text(DownloadNotificationsPage.title), findsNothing);
    expect(phone.asked, 0);
    expect((await app.db.select(app.db.pins).get()).length, 2);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a song pinned but never downloaded offers Remove download: nothing failed',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Download'), findsNothing,
        reason: 'the pin is there and nothing failed');
    await tester.tap(find.text('Remove download'));
    await settle(tester);

    expect(await app.db.select(app.db.pins).get(), isEmpty);
    expect(find.textContaining('Removed'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a song pinned through its playlist but not on the phone still offers Download',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(
        app.db, app.serverId, 'playlist', 'pl2'); // Late night: al1-t1 ...
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsNothing);
    expect(find.text('Downloaded'), findsNothing, reason: 'no file yet');
    expect(find.text('Download'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'Download on a song that failed retries it now, the way "Try again now" does',
      (tester) async {
    final actions = _RecordingActions();
    final app = await pumpApp(tester,
        size: const Size(390, 1400),
        overrides: [downloadActionsProvider.overrideWithValue(actions)]);
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1', state: 3);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Download'), findsOneWidget);
    await tester.tap(find.text('Download'));
    await settle(tester);

    expect(actions.pins, [(PinTargetType.track, 'al1-t1')]);
    expect(actions.retries, 1,
        reason: 'the tap means now: it does not wait for the back-off');
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a refresh in flight still offers Remove download: its old copy is on the phone',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1',
        state: 1, localPath: '/x/al1-t1.opus');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsOneWidget);
    expect(find.text('Download'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a refresh that failed still offers Remove download: the old copy stayed',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1',
        state: 3, localPath: '/x/al1-t1.opus');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsOneWidget);
    expect(find.text('Download'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a song that never downloaded and failed offers Download, not Remove download',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1', state: 3);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsNothing,
        reason: 'no file of the song is on the phone');
    expect(find.text('Download'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a waiting song offers Remove download, and choosing it cancels it: row and pin gone',
      (tester) async {
    final app = await pumpApp(tester,
        size: const Size(390, 1400),
        overrides: [downloadManagerProvider.overrideWith(realManager)]);
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1', state: 0);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsOneWidget);
    await tester.tap(find.text('Remove download'));
    await settle(tester);

    expect(await app.db.select(app.db.pins).get(), isEmpty);
    expect(await app.db.select(app.db.downloads).get(), isEmpty);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a downloading song offers Remove download, and choosing it cancels it: row and pin gone',
      (tester) async {
    final app = await pumpApp(tester,
        size: const Size(390, 1400),
        overrides: [downloadManagerProvider.overrideWith(realManager)]);
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await downloadRow(app.db, app.serverId, 'al1-t1', state: 1);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsOneWidget);
    await tester.tap(find.text('Remove download'));
    await settle(tester);

    expect(await app.db.select(app.db.pins).get(), isEmpty);
    expect(await app.db.select(app.db.downloads).get(), isEmpty);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a stopped song still offers Remove download, even after it failed: as origin/main',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await app.db.into(app.db.pins).insert(PinsCompanion.insert(
          serverId: app.serverId,
          targetType: 'track',
          targetId: 'al1-t1',
          createdAtMs: 1,
          stoppedAtMs: const Value(2),
        ));
    await downloadRow(app.db, app.serverId, 'al1-t1', state: 3);
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Remove download'), findsOneWidget);
    expect(find.text('Download'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'Remove on a song that never arrived does not say it stays on the phone',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await pin(app.db, app.serverId, 'playlist', 'pl2'); // still wants it
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    await tester.tap(find.text('Remove download'));
    await settle(tester);

    expect(find.textContaining('stays on this phone'), findsNothing,
        reason: 'there is no file to stay');
    expect(find.textContaining('Removed'), findsOneWidget);
    final pins = await app.db.select(app.db.pins).get();
    expect(pins.map((p) => (p.targetType, p.targetId)), [('playlist', 'pl2')],
        reason: 'only the choice made for this song is undone');
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a song with its own download offers Remove download, and choosing it takes it off',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await onPhone(app.db, app.serverId, 'al1-t1');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Download'), findsNothing);
    await tester.tap(find.text('Remove download'));
    await settle(tester);

    expect(await app.db.select(app.db.pins).get(), isEmpty);
    expect(find.textContaining('Removed'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'taking off a song that is also in a downloaded playlist says it stays on the phone, not "Removed" (advisor)',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(app.db, app.serverId, 'track', 'al1-t1');
    await pin(
        app.db, app.serverId, 'playlist', 'pl2'); // Late night: al1-t1 ...
    await onPhone(app.db, app.serverId, 'al1-t1');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    await tester.tap(find.text('Remove download'));
    await settle(tester);

    final pins = await app.db.select(app.db.pins).get();
    expect(pins.map((p) => (p.targetType, p.targetId)), [('playlist', 'pl2')],
        reason: 'only the choice made for this song is undone');
    expect(find.textContaining('stays on this phone'), findsOneWidget,
        reason: 'the playlist still wants it: it did not leave');
    expect(find.textContaining('Removed'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a song that is on the phone only because of its playlist says so, and offers no second download',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    await pin(
        app.db, app.serverId, 'playlist', 'pl2'); // Late night: al1-t1 ...
    await onPhone(app.db, app.serverId, 'al1-t1');
    await open(tester, '/home/album/al1');
    await openFirstSongMenu(tester);

    expect(find.text('Downloaded'), findsOneWidget);
    expect(find.textContaining('with its playlist or album'), findsOneWidget);
    expect(find.text('Download'), findsNothing);
    expect(find.text('Remove download'), findsNothing,
        reason: 'it would not leave the phone: the playlist still wants it');
    await closeApp(tester, app.db);
  });
}

/// A phone that has not been asked yet (Android 13 or newer, permission not granted).
class _AskingNotifications extends LocalNotifications {
  int asked = 0;

  @override
  Future<bool> areAllowed() async => false;

  @override
  Future<bool> requestPermission() async {
    asked++;
    return true;
  }
}

/// Records what the menu asks the download layer to do, so a tap can be held to it.
class _RecordingActions implements DownloadActions {
  final List<(PinTargetType, String)> pins = [];
  int retries = 0;

  @override
  Future<void> pin(PinTargetType type, String targetId,
      {AudioQuality? quality, List<String> alongside = const []}) async {
    pins.add((type, targetId));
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
