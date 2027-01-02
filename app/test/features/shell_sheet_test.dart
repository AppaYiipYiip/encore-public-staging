import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/player/mini_player.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// A sheet opened from inside a tab lies over the mini player and the tab bar, and every line of it can be reached (a phone with the three
/// navigation buttons, 2 January 2027: the lines past "Add to playlist" were painted under the mini player and did not scroll).
void main() {
  setUpAll(loadAppFonts);

  /// A short phone with the three navigation buttons, a song playing (so that the mini player is there).
  Future<Future<void> Function()> open(WidgetTester tester, String path) async {
    const bars = FakeViewPadding(top: 84, bottom: 144);
    tester.view.padding = bars;
    tester.view.viewPadding = bars;
    addTearDown(tester.view.reset);
    final app = await pumpApp(tester,
        size: const Size(360, 520), playing: samplePlaying());
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(path);
    await settle(tester);
    expect(find.byType(MiniPlayer), findsOneWidget);
    return () => closeApp(tester, app.db);
  }

  Finder inSheet(Finder matching) =>
      find.descendant(of: find.byType(BottomSheet), matching: matching);

  /// Each line is brought into view; all of it must then be inside the sheet, and its lower edge must be the thing painted there.
  Future<void> expectReachable(WidgetTester tester, List<String> lines) async {
    for (final line in lines) {
      final row = inSheet(find.widgetWithText(ListTile, line));
      await tester.ensureVisible(row);
      await settle(tester);
      final sheet = tester.getRect(find.byType(BottomSheet));
      expect(tester.getRect(row).bottom, lessThanOrEqualTo(sheet.bottom + 0.5),
          reason: '"$line" is painted past the sheet');
      expect(row.hitTestable(at: const Alignment(0, 0.9)), findsOneWidget,
          reason: '"$line" lies under something');
    }
  }

  testWidgets('every line of a playlist\'s menu can be reached',
      (tester) async {
    final close = await open(tester, '/library/playlist/pl1');
    await tester.ensureVisible(find.byTooltip('More options').first);
    await settle(tester);
    await tester.tap(find.byTooltip('More options').first);
    await settle(tester);

    await expectReachable(tester, [
      'Play next',
      'Add to queue',
      'Add to playlist',
      'Edit playlist',
      'Delete playlist',
    ]);
    await close();
  });

  testWidgets(
      'a song\'s menu opens about half high and is pulled up for the rest',
      (tester) async {
    final close = await open(tester, '/library/liked');
    await tester.drag(find.byType(CustomScrollView).hitTestable().first,
        const Offset(0, -250));
    await settle(tester);
    await tester.tap(find
        .descendant(
            of: find.byType(TrackTile).first,
            matching: find.byType(TrackMoreButton))
        .first);
    await settle(tester);
    final sheet = find.byType(BottomSheet);
    final opened = tester.getRect(sheet);
    expect(opened.top, greaterThan(180), reason: 'about half of 520');
    expect(opened.bottom, 520, reason: 'over the mini player and the tabs');

    await tester.drag(inSheet(find.byType(Scrollable)), const Offset(0, -400));
    await settle(tester);
    expect(tester.getRect(sheet).top, lessThan(opened.top));
    await expectReachable(tester, ['Add to queue', 'Go to artist']);
    await close();
  });

  testWidgets('a song row\'s three dots can be opened with a screen reader',
      (tester) async {
    final semantics = tester.ensureSemantics();
    final close = await open(tester, '/library/liked');
    await tester.drag(find.byType(CustomScrollView).hitTestable().first,
        const Offset(0, -250));
    await settle(tester);

    final dots = find.semantics.byLabel(RegExp('^More options for '));
    expect(dots, findsWidgets);
    tester.semantics.tap(dots.first);
    await settle(tester);
    expect(find.text('Add to queue'), findsOneWidget);
    semantics.dispose();
    await close();
  });
}
