import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/encore_sheet.dart';
import 'package:encore/features/common/system_bar.dart';
import 'package:encore/features/downloads/download_notifications_prompt.dart';
import 'package:encore/features/player/mini_player.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/device_profile.dart';
import '../support/test_app.dart';

/// REQ-NFR-22 and REQ-NFR-26: with three-button, two-button and gesture
/// navigation no control lies under the phone's system bar, and the space the
/// bar takes comes from one place in the app, not from each screen.
///
/// The tab shell keeps its own [NavigationBar] inset (tested here too, so a
/// later change cannot lift the tabs off the bottom by padding them twice);
/// every page pushed over it goes through [SystemBarInset], which is what the
/// screens below assert as well as "nothing tappable is under the bar".
void main() {
  setUpAll(loadAppFonts);

  Future<AppDatabase> openPushed(
    WidgetTester tester,
    DeviceProfile profile,
    String location, {
    bool playing = false,
  }) async {
    applyProfile(tester, profile);
    final app = await pumpApp(
      tester,
      size: profile.size,
      playing: playing ? samplePlaying() : null,
    );
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>(location));
    await settle(tester);
    return app.db;
  }

  const screens = <String, String>{
    'settings': '/settings',
    'downloads and storage': '/settings/downloads',
    'playback': '/settings/playback',
    'your server': '/settings/server',
    'library and sync': '/settings/sync',
    'notifications': '/settings/notifications',
    'import music': '/settings/import',
    'about': '/settings/about',
    'profiles': '/profiles',
  };

  group('three navigation buttons (48 dp)', () {
    for (final entry in screens.entries) {
      testWidgets('${entry.key}: the inset is shared, nothing under the bar',
          (tester) async {
        final semantics = tester.ensureSemantics();
        final db = await openPushed(
          tester,
          DeviceProfile.threeButtons,
          entry.value,
        );

        expect(find.byType(SystemBarInset), findsOneWidget,
            reason: 'the page gets the bar space from the one shared place');
        await expectReachable(tester, DeviceProfile.threeButtons, entry.key);

        await closeApp(tester, db);
        semantics.dispose();
      });
    }

    for (final location in const ['/player', '/lyrics']) {
      testWidgets(
          '$location keeps its own inset: its tint reaches the bottom, '
          'its controls stay above the bar', (tester) async {
        final semantics = tester.ensureSemantics();
        final db = await openPushed(
          tester,
          DeviceProfile.threeButtons,
          location,
          playing: true,
        );

        expect(find.byType(SystemBarInset), findsNothing,
            reason: 'a wrapper would paint a strip under the tinted page');
        final tinted = find.byWidgetPredicate((w) =>
            w is DecoratedBox &&
            w.decoration is BoxDecoration &&
            (w.decoration as BoxDecoration).gradient != null);
        expect(tester.getRect(tinted.first).bottom,
            DeviceProfile.threeButtons.size.height);
        await expectReachable(tester, DeviceProfile.threeButtons, location);

        await closeApp(tester, db);
        semantics.dispose();
      });
    }

    testWidgets(
        'diagnostics, pushed from About: the inset is shared, nothing under the bar',
        (tester) async {
      final semantics = tester.ensureSemantics();
      applyProfile(tester, DeviceProfile.threeButtons);
      final app = await pumpApp(
        tester,
        size: DeviceProfile.threeButtons.size,
        // The screen polls the last background pass every five seconds; no
        // server means one answer and no timer left behind.
        overrides: [
          activeServerIdProvider.overrideWith((ref) => Stream.value(null)),
        ],
      );
      final element = tester.element(find.byType(Scaffold).first);
      unawaited(GoRouter.of(element).push<void>('/settings/about'));
      await settle(tester);
      await tester.tap(find.text('Diagnostics'));
      await settle(tester);

      expect(
          find.ancestor(
              of: find.byType(SelectableText).last,
              matching: find.byType(SystemBarInset)),
          findsOneWidget);
      await expectReachable(tester, DeviceProfile.threeButtons, 'diagnostics');

      await closeApp(tester, app.db);
      semantics.dispose();
    });

    testWidgets('the tab shell keeps its own inset: not lifted or padded twice',
        (tester) async {
      final semantics = tester.ensureSemantics();
      applyProfile(tester, DeviceProfile.threeButtons);
      final app = await pumpApp(tester,
          size: DeviceProfile.threeButtons.size, playing: samplePlaying());
      await settle(tester);

      // The shell is the one place that must not go through the shared inset:
      // its NavigationBar already handles the bar for the whole branch.
      expect(find.byType(SystemBarInset), findsNothing);
      final tabs = tester.getRect(find.byType(NavigationBar));
      expect(tabs.bottom, DeviceProfile.threeButtons.size.height,
          reason: 'the bar keeps painting behind the system bar');
      expect(tester.getRect(find.byType(MiniPlayer)).bottom,
          lessThanOrEqualTo(tabs.top));
      await expectReachable(tester, DeviceProfile.threeButtons, 'the tabs');

      await closeApp(tester, app.db);
      semantics.dispose();
    });

    testWidgets(
        'Downloads inside the tabs keeps the shell inset, not a second one',
        (tester) async {
      final semantics = tester.ensureSemantics();
      applyProfile(tester, DeviceProfile.threeButtons);
      final app = await pumpApp(tester,
          size: DeviceProfile.threeButtons.size, playing: samplePlaying());
      final element = tester.element(find.byType(Scaffold).first);
      unawaited(GoRouter.of(element).push<void>('/home/downloaded'));
      await settle(tester);

      expect(find.byType(SystemBarInset), findsNothing,
          reason: 'the tab bar is under it already');
      await expectReachable(
          tester, DeviceProfile.threeButtons, 'Downloads in the tabs');

      await closeApp(tester, app.db);
      semantics.dispose();
    });

    testWidgets(
        'a page pushed with EncorePageRoute (the download permission) gets the inset',
        (tester) async {
      final semantics = tester.ensureSemantics();
      applyProfile(tester, DeviceProfile.threeButtons);
      final navigator = GlobalKey<NavigatorState>();
      await tester.pumpWidget(MaterialApp(
        navigatorKey: navigator,
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        home: const Scaffold(body: Text('base')),
      ));
      unawaited(navigator.currentState!.push(EncorePageRoute<void>(
        fullscreenDialog: true,
        builder: (_) => const DownloadNotificationsPage(),
      )));
      await tester.pumpAndSettle();

      expect(find.byType(SystemBarInset), findsOneWidget);
      await expectReachable(
          tester, DeviceProfile.threeButtons, 'the download permission');

      semantics.dispose();
    });

    testWidgets(
        'a sheet keeps its own inset: its last row is at the bar, not above it twice',
        (tester) async {
      applyProfile(tester, DeviceProfile.threeButtons);
      await tester.pumpWidget(MaterialApp(
        home: Builder(
          builder: (context) => Scaffold(
            body: Center(
              child: ElevatedButton(
                onPressed: () => showEncoreSheet<void>(
                  context: context,
                  builder: (_) => ListTile(
                    title: const Text('last row'),
                    onTap: () {},
                  ),
                ),
                child: const Text('open'),
              ),
            ),
          ),
        ),
      ));
      await tester.tap(find.text('open'));
      await tester.pumpAndSettle();

      final row = tester.getRect(find.byType(ListTile));
      expect(
        DeviceProfile.threeButtons.size.height - row.bottom,
        closeTo(DeviceProfile.threeButtons.bottomInset, 1),
        reason: 'one SafeArea: the bar exactly, no second 48 above it',
      );
    });
  });

  group('gesture navigation (24 dp): no regression', () {
    for (final location in [
      '/settings',
      '/settings/downloads',
      '/settings/server',
      '/player',
      '/lyrics',
    ]) {
      testWidgets(location, (tester) async {
        final semantics = tester.ensureSemantics();
        final db = await openPushed(
          tester,
          DeviceProfile.gesture,
          location,
          playing: location == '/player' || location == '/lyrics',
        );
        await expectReachable(tester, DeviceProfile.gesture, location);
        await closeApp(tester, db);
        semantics.dispose();
      });
    }
  });

  // The keyboard takes the bar's space, so the inset goes to zero while somebody types. The page under it must be the same page
  // afterwards: a new one loses what was typed and the focus, which closes the keyboard again, and nobody can ever fill a form.
  group('the keyboard opens on a page that was pushed', () {
    // What Android reports with the keyboard up: the bar is behind it, so the bottom padding is zero and the view padding stays.
    void openKeyboard(WidgetTester tester) {
      tester.view.viewInsets = const FakeViewPadding(bottom: 900);
      tester.view.padding = const FakeViewPadding();
      addTearDown(tester.view.resetViewInsets);
    }

    void closeKeyboard(WidgetTester tester, DeviceProfile profile) {
      tester.view.viewInsets = const FakeViewPadding();
      tester.view.padding = FakeViewPadding(bottom: profile.bottomInset * 3);
    }

    EditableText field(WidgetTester tester) =>
        tester.widget<EditableText>(find.byType(EditableText).first);

    for (final profile in DeviceProfile.all) {
      testWidgets(
          '${profile.name}: what was typed in the sign-in form stays, and so does the focus',
          (tester) async {
        final db = await openPushed(tester, profile, '/profiles/add');
        await tester.showKeyboard(find.byType(TextFormField).first);
        await tester.enterText(
            find.byType(TextFormField).first, 'music.example.org');

        openKeyboard(tester);
        await settle(tester);

        expect(field(tester).controller.text, 'music.example.org');
        expect(field(tester).focusNode.hasFocus, isTrue);

        closeKeyboard(tester, profile);
        await settle(tester);

        expect(field(tester).controller.text, 'music.example.org');
        expect(field(tester).focusNode.hasFocus, isTrue);

        await closeApp(tester, db);
      });
    }
  });

  group('the shared inset itself', () {
    Future<void> pumpPage(WidgetTester tester) => tester.pumpWidget(
          const MaterialApp(
            home: SystemBarInset(
              child: SizedBox.expand(key: Key('page')),
            ),
          ),
        );

    testWidgets(
        '48 dp of bar: the page ends above it and sees no bottom padding',
        (tester) async {
      tester.view.padding = const FakeViewPadding(top: 72, bottom: 144);
      tester.view.viewPadding = const FakeViewPadding(top: 72, bottom: 144);
      addTearDown(tester.view.resetPadding);
      addTearDown(tester.view.resetViewPadding);

      await pumpPage(tester);

      expect(tester.getRect(find.byKey(const Key('page'))).bottom, 552);
      final media =
          MediaQuery.of(tester.element(find.byKey(const Key('page'))));
      expect(media.padding.bottom, 0, reason: 'an inner SafeArea adds nothing');
      expect(media.viewPadding.bottom, 0);
      expect(media.padding.top, 24, reason: 'the status bar is not touched');
    });

    testWidgets('gesture bar (24 dp) takes 24', (tester) async {
      tester.view.padding = const FakeViewPadding(bottom: 72);
      tester.view.viewPadding = const FakeViewPadding(bottom: 72);
      addTearDown(tester.view.resetPadding);
      addTearDown(tester.view.resetViewPadding);

      await pumpPage(tester);

      expect(tester.getRect(find.byKey(const Key('page'))).bottom, 576);
    });

    testWidgets('no bar takes nothing', (tester) async {
      await pumpPage(tester);

      expect(tester.getRect(find.byKey(const Key('page'))).bottom, 600);
    });

    testWidgets('the bar known only from viewPadding still takes its space',
        (tester) async {
      tester.view.viewPadding = const FakeViewPadding(bottom: 144);
      addTearDown(tester.view.resetViewPadding);

      await pumpPage(tester);

      expect(tester.getRect(find.byKey(const Key('page'))).bottom, 552);
    });

    testWidgets('the keyboard covers the bar: nothing is reserved',
        (tester) async {
      tester.view.viewPadding = const FakeViewPadding(bottom: 144);
      tester.view.viewInsets = const FakeViewPadding(bottom: 900);
      addTearDown(tester.view.resetViewPadding);
      addTearDown(tester.view.resetViewInsets);

      await pumpPage(tester);

      expect(tester.getRect(find.byKey(const Key('page'))).bottom, 600,
          reason: 'the Scaffold resizes for the keyboard, not for the bar');
    });
  });
}
