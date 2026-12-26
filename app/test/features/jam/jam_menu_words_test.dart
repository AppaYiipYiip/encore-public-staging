import 'package:encore/data/db/app_database.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/player/queue_sheet.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// The Jam as it comes and goes under a running app.
class _Jam extends JamController {
  _Jam({required this.startsIn, this.alone = false});

  final bool startsIn;
  final bool alone;

  @override
  JamSession build() => startsIn
      // With a friend: an empty Jam of one's own changes nothing yet.
      ? inJam(snapshot(entries: const [], devices: [
          device('pn_me', 'dv_me'),
          if (!alone) device('pn_nina', 'dv_n'),
        ]))
      : const JamSession();

  void show(JamSession next) => state = next;
}

/// P4-02 R4 (B-168): in a Jam every way of adding says the Jam - the song menu, the album or playlist menu and the swipe - and outside one
/// the old words stay. One shared rule says them, from the Jam's own state.
void main() {
  setUpAll(loadAppFonts);

  /// The app with a player that is (or is not) a Jam's. What the menus say comes from that one state.
  Future<AppDatabase> open(WidgetTester tester,
      {required bool inJam, bool alone = false}) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider
          .overrideWith(() => _Jam(startsIn: inJam, alone: alone)),
    ]);
    return app.db;
  }

  Future<void> openAlbum(WidgetTester tester) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/home/album/al3');
    await settle(tester);
  }

  testWidgets('alone in an empty Jam, a song menu still says the own queue',
      (tester) async {
    final db = await open(tester, inJam: true, alone: true);
    await openAlbum(tester);
    await tester.tap(find.descendant(
        of: find.byType(TrackTile).first,
        matching: find.byIcon(Icons.more_vert_rounded)));
    await settle(tester);
    expect(find.text('Add to queue'), findsOneWidget);
    expect(find.text('Play next in the Jam'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a song menu in a Jam says the Jam, and so does its answer',
      (tester) async {
    final db = await open(tester, inJam: true);
    await openAlbum(tester);
    await tester.tap(find.descendant(
        of: find.byType(TrackTile).first,
        matching: find.byIcon(Icons.more_vert_rounded)));
    await settle(tester);

    expect(find.text('Play next in the Jam'), findsOneWidget);
    expect(find.text('Add to Jam queue'), findsOneWidget);
    expect(find.text('Play next'), findsNothing);
    expect(find.text('Add to queue'), findsNothing);

    await tester.tap(find.text('Add to Jam queue'));
    await settle(tester);
    expect(find.text('Added to the Jam'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('an album or playlist menu in a Jam says the Jam',
      (tester) async {
    final db = await open(tester, inJam: true);
    await tester.tap(find.text('Your Library').last);
    await settle(tester);
    await tester.tap(find.byTooltip('More options for Late night'));
    await settle(tester);

    expect(find.text('Play next in the Jam'), findsOneWidget);
    expect(find.text('Add to Jam queue'), findsOneWidget);
    expect(find.text('Play next'), findsNothing);
    expect(find.text('Add to queue'), findsNothing);

    await tester.tap(find.text('Add to Jam queue'));
    await settle(tester);
    expect(find.text('Added 3 songs to the Jam'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('the swipe on a row in a Jam says the Jam', (tester) async {
    final db = await open(tester, inJam: true);
    await openAlbum(tester);
    await tester.drag(find.text('Echoes The').first, const Offset(300, 0));
    await settle(tester);
    expect(find.text('Added to the Jam'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets(
      'the words change when a Jam is joined and left while the app runs',
      (tester) async {
    final jam = _Jam(startsIn: false);
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider.overrideWith(() => jam),
    ]);
    await openAlbum(tester);

    Future<void> menu(String shows, String not) async {
      await tester.tap(find.descendant(
          of: find.byType(TrackTile).first,
          matching: find.byIcon(Icons.more_vert_rounded)));
      await settle(tester);
      expect(find.text(shows), findsOneWidget);
      expect(find.text(not), findsNothing);
      await tester.tapAt(const Offset(10, 10)); // outside the sheet
      await settle(tester);
    }

    await menu('Add to queue', 'Add to Jam queue');
    jam.show(inJam(snapshot(
        entries: const [],
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')])));
    await settle(tester);
    await menu('Add to Jam queue', 'Add to queue');
    jam.show(const JamSession());
    await settle(tester);
    await menu('Add to queue', 'Add to Jam queue');
    await closeApp(tester, app.db);
  });

  testWidgets('outside a Jam the old words are kept', (tester) async {
    final db = await open(tester, inJam: false);
    await openAlbum(tester);
    await tester.tap(find.descendant(
        of: find.byType(TrackTile).first,
        matching: find.byIcon(Icons.more_vert_rounded)));
    await settle(tester);

    expect(find.text('Play next'), findsOneWidget);
    expect(find.text('Add to queue'), findsOneWidget);
    expect(find.text('Play next in the Jam'), findsNothing);
    expect(find.text('Add to Jam queue'), findsNothing);

    await tester.tap(find.text('Add to queue'));
    await settle(tester);
    expect(find.text('Added to queue'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets(
      'the queue sheet is the Jam queue in a Jam, and the queue outside',
      (tester) async {
    Future<void> openSheet(WidgetTester tester, {required bool inJam}) async {
      final player = FakePlaybackFacade();
      player.queueState = QueueSnapshot(
          items: [QueueItem(uid: 1, id: 'sr_1', title: 'A song')],
          currentIndex: 0);
      await tester.pumpWidget(ProviderScope(
        key: ValueKey(inJam),
        overrides: [
          playbackFacadeProvider.overrideWithValue(player),
          jamControllerProvider.overrideWith(() => _Jam(startsIn: inJam)),
        ],
        child: MaterialApp(
          theme: buildEncoreTheme(EncoreColors.dark(),
              brightness: Brightness.dark),
          home: Builder(
            builder: (context) => TextButton(
              onPressed: () => showQueueSheet(context),
              child: const Text('open'),
            ),
          ),
        ),
      ));
      await tester.tap(find.text('open'));
      await settle(tester);
    }

    await openSheet(tester, inJam: true);
    expect(find.text('Jam queue'), findsOneWidget);
    expect(find.text('Nothing in the Jam yet'), findsOneWidget);
    expect(find.text('Queue'), findsNothing);
    expect(find.text('Nothing queued'), findsNothing);
    expect(find.text('Save'), findsNothing,
        reason:
            'every Jam entry is streamed: Save could only make an empty playlist');

    await openSheet(tester, inJam: false);
    expect(find.text('Queue'), findsOneWidget);
    expect(find.text('Nothing queued'), findsOneWidget);
    expect(find.text('Jam queue'), findsNothing);
    expect(find.text('Save'), findsOneWidget,
        reason:
            'the person\'s own queue, of a song in the library, can be saved');
  });
}
