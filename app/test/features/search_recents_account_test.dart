import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/search/search_screen.dart' show RecentSearches;
import 'package:encore/features/settings/sign_out.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/test_app.dart';

/// Fault C3 (STRANGE 27): recent searches are one list for every account and
/// stay after signing out: the next person sees them. They belong to the
/// account; signing out removes them from the phone.
///
/// Rules 18, 19 and 103 (search-7): each account has its own list; signing out
/// clears it after one question; it belongs to the account, never to the
/// phone.
void main() {
  setUpAll(loadAppFonts);
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<void> openSearch(WidgetTester tester) async {
    await tester.tap(find.text('Search').last);
    await settle(tester);
  }

  /// One search of the person in use, kept the only way it is kept: by opening
  /// one of its results.
  Future<void> searchAndOpen(WidgetTester tester, String words) async {
    await openSearch(tester);
    await tester.enterText(find.byType(TextField), words);
    await tester.pump(const Duration(milliseconds: 90));
    await settle(tester);
    await tester.tap(
      find.textContaining(RegExp('^${words[0].toUpperCase()}')).first,
    );
    await settle(tester);
  }

  /// The empty page, whatever the last person left in the field.
  Future<void> clearField(WidgetTester tester) async {
    final clear = find.byIcon(Icons.close_rounded);
    if (clear.evaluate().isNotEmpty) {
      await tester.tap(clear);
      await tester.pump();
    }
  }

  /// Who's listening? -> the person [id] (no password: the sign-in was done once).
  Future<void> switchTo(WidgetTester tester, int id) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/profiles');
    await settle(tester);
    await tester.tap(find.byKey(Key('profile-$id')));
    await settle(tester);
  }

  testWidgets(
    'another person on this phone does not see my recent searches, and mine come back',
    (tester) async {
      final app = await pumpApp(tester, size: const Size(390, 1400));
      // A second person who signed in on this phone before.
      await app.db.into(app.db.servers).insert(
            ServersCompanion.insert(
              name: 'Home server',
              username: 'sara',
              endpointsJson: '[]',
              createdAtMs: 0,
            ),
          );

      await searchAndOpen(tester, 'alcest');

      await switchTo(tester, 2);
      await openSearch(tester);
      await clearField(tester);
      expect(
        find.text('Recent searches'),
        findsNothing,
        reason:
            'recent searches belong to the account: sara never searched here',
      );
      expect(find.text('alcest'), findsNothing);

      // And mine are not lost by the other person's look.
      await switchTo(tester, 1);
      await openSearch(tester);
      await clearField(tester);
      expect(find.text('Recent searches'), findsOneWidget);
      expect(find.text('alcest'), findsOneWidget);

      await closeApp(tester, app.db);
    },
  );

  testWidgets('signing out removes the recent searches from the phone', (
    tester,
  ) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      overrides: [coverCacheClearerProvider.overrideWithValue(() async {})],
    );

    await searchAndOpen(tester, 'alcest');

    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/settings');
    await settle(tester);
    await tester.scrollUntilVisible(
      find.text('Sign out'),
      200,
      scrollable: find.byType(Scrollable).first,
    );
    await settle(tester);
    await tester.tap(find.text('Sign out'));
    await settle(tester);
    await tester.tap(find.widgetWithText(FilledButton, 'Sign out'));
    await tester.runAsync(
      () => Future<void>.delayed(const Duration(milliseconds: 100)),
    );
    await settle(tester);
    await settle(tester);

    final prefs = await SharedPreferences.getInstance();
    expect(
      prefs.getKeys().where((k) => k.startsWith('encore.recent_searches')),
      isEmpty,
      reason: 'they belong to the account: signing out removes them from '
          'the phone, so the next person does not see them',
    );

    await closeApp(tester, app.db);
  });

  testWidgets(
    'the phone-wide list of the old app is never shown, and is gone',
    (tester) async {
      // What the app before this change left on the phone.
      SharedPreferences.setMockInitialValues({
        'encore.recent_searches': ['pink floyd'],
      });
      final app = await pumpApp(tester);

      await openSearch(tester);
      await settle(tester);

      expect(
        find.text('pink floyd'),
        findsNothing,
        reason: 'nobody is handed the list of the person before',
      );
      final prefs = await SharedPreferences.getInstance();
      expect(
        prefs.containsKey('encore.recent_searches'),
        isFalse,
        reason: 'the old key is dropped, not kept for the next person',
      );

      await closeApp(tester, app.db);
    },
  );

  testWidgets(
    'removing a person from Who\'s listening? removes their list too',
    (tester) async {
      final app = await pumpApp(
        tester,
        size: const Size(390, 1400),
        overrides: [coverCacheClearerProvider.overrideWithValue(() async {})],
      );
      final saraId = await app.db.into(app.db.servers).insert(
            ServersCompanion.insert(
              name: 'Home server',
              username: 'sara',
              endpointsJson: '[]',
              createdAtMs: 0,
            ),
          );
      // sara's own list, as Search keeps it.
      final prefs = await SharedPreferences.getInstance();
      await prefs.setStringList(RecentSearches.keyFor(saraId), ['opeth']);

      await switchTo(tester, saraId);
      await openSearch(tester);
      await clearField(tester);
      expect(
        find.text('opeth'),
        findsOneWidget,
        reason: 'precondition: the list is sara\'s and Search shows it',
      );

      // Her row's menu: Remove from this device (the sign-out of that person).
      final element = tester.element(find.byType(Scaffold).first);
      GoRouter.of(element).go('/profiles');
      await settle(tester);
      await tester.tap(find.byTooltip('More about sara'));
      await settle(tester);
      await tester.tap(find.text('Remove from this device'));
      await settle(tester);
      await tester.tap(find.widgetWithText(FilledButton, 'Sign out'));
      await tester.runAsync(
        () => Future<void>.delayed(const Duration(milliseconds: 100)),
      );
      await settle(tester);
      await settle(tester);

      expect(
        prefs.getKeys().where((k) => k.startsWith('encore.recent_searches')),
        isEmpty,
        reason: 'the list goes with the account it belongs to',
      );

      await closeApp(tester, app.db);
    },
  );
}
