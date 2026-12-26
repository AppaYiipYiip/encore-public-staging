import 'dart:async';
import 'dart:io';

import 'package:encore/app/providers.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/domain/year_in_music.dart';
import 'package:encore/features/settings/settings_controller.dart';
import 'package:encore/features/year/year_providers.dart';
import 'package:encore/features/year/year_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/device_profile.dart';
import '../support/test_app.dart';

class _Now implements Clock {
  @override
  DateTime now() => DateTime(2026, 10, 17, 15);
}

/// Year in Music, the way a person sees it: the minutes of the year, what they
/// played most, when they listen, and what kind of listener that makes them,
/// each with the number behind it. The plays are those of the seeded library
/// (docs/12, E-61); the arithmetic is in `year_in_music_test.dart`.
void main() {
  setUpAll(loadAppFonts);

  // al4-t2 "Echoes Ghost" (Opeth, 220 s), al1-t1 "Opening Kodama" (Alcest,
  // 200 s), al3-t1 "Opening The" (Periphery, 200 s), al6-t1 (Opeth, 200 s).
  final plays = [
    for (var d = 1; d <= 5; d++)
      Listen('al4-t2', DateTime(2026, 10, d, 23, 10)),
    for (var d = 10; d <= 12; d++) Listen('al1-t1', DateTime(2026, 10, d, 15)),
    Listen('al3-t1', DateTime(2026, 10, 13, 15)),
    Listen('al3-t1', DateTime(2026, 10, 14, 15)),
    Listen('al3-t1', DateTime(2026, 10, 14, 18)), // two on the 14th
    Listen('al4-t2', DateTime(2026, 3, 5, 12)), // this year, not this month
    Listen('al6-t1', DateTime(2025, 6, 1, 12)), // last year
  ];

  Future<({AppDatabase db, FakePlaybackFacade facade, int serverId})> open(
    WidgetTester tester, {
    Future<List<Listen>> Function()? history,
    Size size = const Size(390, 844),
    bool reachedFromHome = false,
  }) async {
    final app = await pumpApp(tester, size: size, overrides: [
      clockProvider.overrideWithValue(_Now()),
      playHistoryProvider
          .overrideWith((ref) => (history ?? () async => plays)()),
    ]);
    if (reachedFromHome) {
      await tester.scrollUntilVisible(find.text('Your Year in Music'), 200,
          scrollable: find.byType(Scrollable).first);
      await tester.tap(find.text('Your Year in Music'));
    } else {
      final element = tester.element(find.byType(Scaffold).first);
      unawaited(GoRouter.of(element).push<void>('/year'));
    }
    await settle(tester);
    await settle(tester);
    return app;
  }

  /// Taps the right side of the card until [text] shows.
  Future<void> goTo(WidgetTester tester, String text) async {
    for (var i = 0; i < 15; i++) {
      if (find.text(text).hitTestable().evaluate().isNotEmpty) return;
      await tester.tapAt(Offset(
          tester.view.physicalSize.width / tester.view.devicePixelRatio - 12,
          300));
      await settle(tester);
    }
    fail('no card says "$text"');
  }

  testWidgets(
      'Home has a card that opens it (the owner: "where do I find it?")',
      (tester) async {
    final app =
        await open(tester, reachedFromHome: true, size: const Size(390, 1200));

    expect(find.byType(YearInMusicScreen), findsOneWidget);
    expect(find.text('42'), findsOneWidget);
    // Full screen: no tab bar under the cards.
    expect(find.byType(NavigationBar), findsNothing);

    await tester.tap(find.byTooltip('Close'));
    await settle(tester);
    expect(find.byType(YearInMusicScreen), findsNothing);
    expect(find.text('Your Year in Music'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('the first card: the time heard, and since when the history runs',
      (tester) async {
    final app = await open(tester);

    expect(find.text('In 2026 you listened for about'), findsOneWidget,
        reason: 'these plays say no heard time, so lengths stand in');
    expect(find.text('42'), findsOneWidget);
    expect(find.text('12 plays · 3 songs · 3 artists'), findsOneWidget);
    // The history starts in 2025, before the year does.
    expect(find.textContaining('Since'), findsNothing);

    await tester.tap(find.text('All time'));
    await settle(tester);
    expect(find.text('Since 1 June 2025'), findsOneWidget);
    expect(find.text('45'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'over all time a date says its year, and one play is a busiest day',
      (tester) async {
    final app = await open(tester,
        history: () async => [
              Listen('al4-t2', DateTime(2026, 3, 5, 12),
                  heard: const Duration(minutes: 9)),
              Listen('al1-t1', DateTime(2026, 4, 1, 12),
                  heard: const Duration(minutes: 3)),
            ]);
    await tester.tap(find.text('All time'));
    await settle(tester);

    await goTo(tester, 'Your busiest day');
    expect(find.text('5 March 2026'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('under the light theme the cards are still drawn dark',
      (tester) async {
    final app = await open(tester);
    ProviderScope.containerOf(tester.element(find.byType(Scaffold).first))
        .read(settingsProvider.notifier)
        .setThemeMode(ThemeMode.light);
    await settle(tester);
    await tester.tap(find.text('All time'));
    await settle(tester);

    final since = find.text('Since 1 June 2025');
    expect(tester.widget<Text>(since).style!.color, EncoreColors.dark().accent);
    expect(Theme.of(tester.element(since)).brightness, Brightness.dark);
    await closeApp(tester, app.db);
  });

  testWidgets('a history that starts inside the year says so', (tester) async {
    final app = await open(tester,
        history: () async => [
              Listen('al4-t2', DateTime(2026, 3, 5, 12),
                  heard: const Duration(minutes: 2)),
              Listen('al1-t1', DateTime(2026, 4, 1, 12),
                  heard: const Duration(minutes: 3)),
            ]);

    expect(find.text('In 2026 you listened for'), findsOneWidget,
        reason: 'every play says what was heard: no "about"');
    expect(find.text('5'), findsOneWidget,
        reason: 'the minutes heard, not the two song lengths');
    expect(find.text('Since 5 March'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a month, the year and all time can be chosen', (tester) async {
    final app = await open(tester);

    await tester.tap(find.text('This month'));
    await settle(tester);
    expect(find.text('38'), findsOneWidget,
        reason: 'October only: the play of March is not in it');

    await tester.tap(find.text('All time'));
    await settle(tester);
    expect(find.text('45'), findsOneWidget,
        reason: 'and the play of last year is');

    await tester.tap(find.text('2026'));
    await settle(tester);
    expect(find.text('42'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('the cards: songs, artists, albums, listener, days, the end',
      (tester) async {
    final app = await open(tester);

    await goTo(tester, 'Your top song');
    expect(find.text('Echoes Ghost'), findsOneWidget);
    await goTo(tester, 'Your top songs');
    await goTo(tester, 'Your top artist');
    expect(find.text('Opeth'), findsWidgets);
    await goTo(tester, 'Your top albums');
    expect(find.text('Ghost Reveries'), findsWidgets);
    await goTo(tester, 'Your listener type');
    expect(find.text('Night Owl'), findsOneWidget);
    expect(find.textContaining('between 10 pm and 4 am'), findsOneWidget);
    await goTo(tester, 'Longest streak');
    expect(find.text('Wednesday'), findsOneWidget);
    expect(find.text('14 October'), findsOneWidget);
    expect(find.text('5'), findsOneWidget,
        reason: 'the 10th to the 14th of October');
    await goTo(tester, 'Your 2026 in music');
    await tester.tap(find.text('Done'));
    await settle(tester);
    expect(find.byType(YearInMusicScreen), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets('the left side goes back, a swipe goes on', (tester) async {
    final app = await open(tester);

    await tester.fling(find.byType(PageView), const Offset(-300, 0), 1000);
    await settle(tester);
    await settle(tester);
    expect(find.text('Your top song').hitTestable(), findsOneWidget);
    await tester.tapAt(const Offset(12, 300));
    await settle(tester);
    expect(find.text('42').hitTestable(), findsOneWidget);
    // A card does not move on by itself.
    await tester.pump(const Duration(minutes: 1));
    expect(find.text('42').hitTestable(), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a screen reader\'s tap goes to the next card, not back',
      (tester) async {
    final handle = tester.ensureSemantics();
    final app = await open(tester);
    double page() =>
        tester.widget<PageView>(find.byType(PageView)).controller!.page!;

    // What a screen reader activates: the card, or the nearest thing around it
    // that can be tapped.
    var node = tester.getSemantics(
        find.bySemanticsLabel(RegExp('^In 2026 you listened for')));
    while (!node.getSemanticsData().hasAction(SemanticsAction.tap)) {
      node = node.parent!;
    }
    node.owner!.performAction(node.id, SemanticsAction.tap);
    await settle(tester);
    await settle(tester);

    expect(page().round(), 1);
    handle.dispose();
    await closeApp(tester, app.db);
  });

  testWidgets('Play on the top song plays it', (tester) async {
    final app = await open(tester);

    await goTo(tester, 'Your top song');
    await tester.tap(find.text('Play'));
    await settle(tester);

    expect(
        app.facade.calls,
        contains(
            'playTracks(1, start=0, source=Year in Music, shuffle=false)'));
    await closeApp(tester, app.db);
  });

  for (final profile in DeviceProfile.all) {
    testWidgets('every card fits on ${profile.name}', (tester) async {
      applyProfile(tester, profile);
      final app = await open(tester, size: profile.size);

      var cards = 0;
      while (true) {
        expect(tester.takeException(), isNull, reason: 'card $cards');
        cards++;
        final before =
            tester.widget<PageView>(find.byType(PageView)).controller!.page;
        await tester.fling(find.byType(PageView), const Offset(-250, 0), 1000);
        await settle(tester);
        if (tester.widget<PageView>(find.byType(PageView)).controller!.page ==
            before) {
          break;
        }
      }
      expect(cards, greaterThanOrEqualTo(8));
      await closeApp(tester, app.db);
    });
  }

  testWidgets('the first card looks the way it was drawn (golden)',
      (tester) async {
    final app = await open(tester);

    await expectLater(find.byType(YearInMusicScreen),
        matchesGoldenFile('goldens/year_in_music.png'));
    await closeApp(tester, app.db);
    // There is no Windows picture: workers may not run --update-goldens. The
    // Linux one comes from the "Goldens (Linux)" workflow.
  }, skip: Platform.isWindows);

  testWidgets('with nothing played it says so instead of showing zeros',
      (tester) async {
    final app = await open(tester, history: () async => const []);

    expect(find.text('Nothing to count yet'), findsOneWidget);
    expect(find.textContaining('Play some music'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('while the history is being read it says so', (tester) async {
    final never = Completer<List<Listen>>();
    final app = await pumpApp(tester, size: const Size(390, 844), overrides: [
      clockProvider.overrideWithValue(_Now()),
      playHistoryProvider.overrideWith((ref) => never.future),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/year'));
    await tester.pump(const Duration(milliseconds: 400));

    expect(
        find.textContaining('Reading your listening history'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('when the server cannot be reached it says so and can try again',
      (tester) async {
    var asked = 0;
    final app = await open(tester, history: () async {
      asked++;
      if (asked == 1) throw const NetworkFailure('Cannot reach your server');
      return plays;
    });

    expect(find.textContaining('Could not read your listening history'),
        findsOneWidget);
    await tester.tap(find.text('Try again'));
    await settle(tester);
    await settle(tester);

    expect(find.text('42'), findsOneWidget);
    await closeApp(tester, app.db);
  });
}
