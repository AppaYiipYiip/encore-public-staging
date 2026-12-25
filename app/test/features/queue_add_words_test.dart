import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// A player that does not take what is added: one that never started says so, a broken one throws.
class _Refusing extends FakePlaybackFacade {
  _Refusing({required this.throws});

  final bool throws;

  @override
  Future<bool> addToQueue(TrackRow track) async =>
      throws ? throw StateError('no player') : false;

  @override
  Future<bool> playNext(TrackRow track) async => addToQueue(track);
}

/// H-phone-5: a person is told when a song was not queued, not only when it was.
void main() {
  setUpAll(loadAppFonts);

  const failed = 'Could not add to queue. Try again.';

  Future<AppDatabase> openAlbum(WidgetTester tester, _Refusing player) async {
    final app = await pumpApp(tester,
        size: const Size(390, 1800),
        jamAware: true,
        overrides: [enginePlaybackFacadeProvider.overrideWithValue(player)]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/home/album/al3');
    await settle(tester);
    return app.db;
  }

  Future<void> openMenu(WidgetTester tester) async {
    await tester.tap(find.descendant(
        of: find.byType(TrackTile).first,
        matching: find.byIcon(Icons.more_vert_rounded)));
    await settle(tester);
  }

  for (final throws in [false, true]) {
    final how = throws ? 'throws' : 'says no';

    testWidgets('swipe: a player that $how is not reported as queued',
        (tester) async {
      final db = await openAlbum(tester, _Refusing(throws: throws));
      await tester.drag(find.text('Echoes The').first, const Offset(300, 0));
      await settle(tester);
      expect(find.text(failed), findsOneWidget);
      expect(find.text('Added to queue'), findsNothing);
      await closeApp(tester, db);
    });

    for (final action in ['Add to queue', 'Play next']) {
      testWidgets('menu $action: a player that $how is not reported as queued',
          (tester) async {
        final db = await openAlbum(tester, _Refusing(throws: throws));
        await openMenu(tester);
        await tester.tap(find.text(action));
        await settle(tester);
        expect(find.text(failed), findsOneWidget);
        expect(find.text('Added to queue'), findsNothing);
        expect(find.text('Will play next'), findsNothing);
        await closeApp(tester, db);
      });
    }
  }

  testWidgets('a whole list that is not taken is not reported as queued',
      (tester) async {
    final app = await pumpApp(tester,
        size: const Size(390, 1800),
        jamAware: true,
        overrides: [
          enginePlaybackFacadeProvider
              .overrideWithValue(_Refusing(throws: false))
        ]);
    await tester.tap(find.text('Your Library').last);
    await settle(tester);
    await tester.tap(find.byTooltip('More options for Late night'));
    await settle(tester);
    await tester.tap(find.text('Add to queue'));
    await settle(tester);
    expect(find.text('Could not add every song. Try again.'), findsOneWidget);
    expect(find.textContaining('Added 3'), findsNothing);
    await closeApp(tester, app.db);
  });
}
