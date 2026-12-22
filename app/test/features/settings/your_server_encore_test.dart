import 'dart:async';

import 'package:encore/app/providers.dart'
    show NetworkKind, networkKindProvider;
import 'package:encore/app/server_kind.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/features/people/people_providers.dart';
import 'package:encore/features/providers.dart' show downloadedIdsProvider;
import 'package:encore/features/settings/encore_play_section.dart';
import 'package:encore/features/settings/settings_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/test_app.dart';

/// "Your server" on an Encore server (audit, P2): the page speaks about what that server does (songs it does not have are fetched as they
/// are played, playing does not save, a short rest when the web asks it to slow down) and says nothing about a helper service to install.
EncoreInfo info({String youtube = 'ok', int resumesInSec = 0}) => EncoreInfo(
      apiVersion: '1.0',
      minAppVersion: '0.1.0',
      serverVersion: '0.1.0',
      name: 'Home',
      features: const {'library', 'playback', 'live', 'refs', 'keep'},
      youtubeState: youtube,
      youtubeResumesInSec: resumesInSec,
    );

void main() {
  setUpAll(loadAppFonts);
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<AppDatabase> openServerPage(WidgetTester tester,
      {required bool encore, EncoreInfo? answer, AppSettings? settings}) async {
    final app = await pumpApp(tester, size: const Size(390, 6000), overrides: [
      serverKindProvider
          .overrideWithValue(encore ? ServerKind.encore : ServerKind.plain),
      encoreServerInfoProvider.overrideWith((ref) async => answer),
      if (settings != null) initialSettingsProvider.overrideWithValue(settings),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/server'));
    await settle(tester);
    return app.db;
  }

  Finder text(String part) => find.textContaining(part, skipOffstage: false);

  testWidgets('a ready Encore server: plain words, nothing to install',
      (tester) async {
    final db = await openServerPage(tester, encore: true, answer: info());

    expect(text('Play songs your server does not have'), findsOneWidget);
    expect(text('Ready'), findsOneWidget);
    expect(text('Playing does not save it'), findsOneWidget);
    // Wording of the old helper service must not appear.
    expect(text('encore-fetch'), findsNothing);
    expect(text('docs/19'), findsNothing);
    expect(text('WHAT DOES MY SERVER NEED?'), findsNothing);
    expect(text('download service'), findsNothing);
    expect(text('Navidrome'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a resting Encore server says for how long, in minutes',
      (tester) async {
    final db = await openServerPage(tester,
        encore: true, answer: info(youtube: 'resting', resumesInSec: 290));

    expect(text('Taking a short rest'), findsOneWidget);
    expect(text('about 5 minutes'), findsOneWidget);
    expect(text('Ready'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('an Encore server that is switched off for songs from the web',
      (tester) async {
    final db = await openServerPage(tester,
        encore: true, answer: info(youtube: 'off'));

    expect(text('Not available on this server'), findsOneWidget);
    final tile = tester.widget<SwitchListTile>(find.widgetWithText(
        SwitchListTile, 'Play songs your server does not have'));
    expect(tile.value, isFalse,
        reason: 'the server cannot fetch songs, so the switch says off');
    expect(tile.onChanged, isNull,
        reason: 'a switch that can do nothing is not offered as tappable');
    final container =
        ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));
    expect(container.read(settingsProvider).instantPlayEnabled, isTrue,
        reason: "the person's own choice is kept for when the server can "
            'fetch again');
    await closeApp(tester, db);
  });

  testWidgets(
      'a stored "off" is not explained as something a tap can change while '
      'the server cannot fetch', (tester) async {
    final db = await openServerPage(tester,
        encore: true,
        answer: info(youtube: 'off'),
        settings: const AppSettings(instantPlayEnabled: false));

    expect(text('Not available on this server'), findsOneWidget,
        reason: 'the reason the switch cannot be tapped is the server, not '
            'the stored choice');
    expect(text('Switched off'), findsNothing,
        reason: '"until this is switched on" is not true: it is disabled');
    await closeApp(tester, db);
  });

  testWidgets(
      'turning songs from the web back on is seen after a pull, not only '
      'after reopening the page', (tester) async {
    var youtube = 'off';
    var asks = 0;
    final app = await pumpApp(tester, size: const Size(390, 6000), overrides: [
      serverKindProvider.overrideWithValue(ServerKind.encore),
      encoreServerInfoProvider.overrideWith((ref) async {
        asks++;
        return info(youtube: youtube);
      }),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/server'));
    await settle(tester);
    SwitchListTile tile() => tester.widget<SwitchListTile>(find.widgetWithText(
        SwitchListTile, 'Play songs your server does not have'));
    expect(tile().onChanged, isNull);
    expect(asks, 1);

    youtube = 'ok';
    // The pull's callback (the gesture itself is covered by the F40 tests).
    await tester
        .widget<RefreshIndicator>(find.byType(RefreshIndicator))
        .onRefresh();
    await settle(tester);

    expect(asks, 2, reason: 'the pull asks the server again');
    expect(tile().onChanged, isNotNull,
        reason: 'the server may have changed its mind');
    expect(tile().value, isTrue,
        reason: 'the stored choice comes back, untouched by the outage');
    await closeApp(tester, app.db);
  });

  testWidgets('an Encore server that does not answer', (tester) async {
    final db = await openServerPage(tester, encore: true, answer: null);

    expect(text('Your server did not answer'), findsOneWidget);
    final tile = tester.widget<SwitchListTile>(find.widgetWithText(
        SwitchListTile, 'Play songs your server does not have'));
    expect(tile.value, isTrue,
        reason: 'while the answer is unknown the switch behaves as before');
    expect(tile.onChanged, isNotNull);
    await closeApp(tester, db);
  });

  testWidgets(
      'a server that does not answer promises only what is true: downloaded songs play, "songs it already has" do not (QA round 1, Q31 again)',
      (tester) async {
    final none = await openServerPage(tester, encore: true, answer: null);
    expect(text('Songs it already has'), findsNothing,
        reason: 'without the server only what was downloaded plays');
    expect(text('Songs you downloaded still play'), findsNothing,
        reason: 'and with nothing downloaded that is not true either');
    expect(text('Try again when you are connected'), findsOneWidget);
    await closeApp(tester, none);
  });

  testWidgets('with songs downloaded the same line says that they still play',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 6000), overrides: [
      serverKindProvider.overrideWithValue(ServerKind.encore),
      encoreServerInfoProvider.overrideWith((ref) async => null),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/server'));
    await settle(tester);

    expect(text('Songs you downloaded still play'), findsOneWidget);
    expect(text('Songs it already has'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'with no internet the sentence about downloaded songs is said once on the page, not twice (the header says it)',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 6000), overrides: [
      serverKindProvider.overrideWithValue(ServerKind.encore),
      encoreServerInfoProvider.overrideWith((ref) async => null),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.none)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/server'));
    await settle(tester);

    expect(text('Songs you downloaded still play'), findsOneWidget);
    expect(text('Try again when you are connected'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('any other server still shows what it always showed',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 6000), overrides: [
      serverKindProvider.overrideWithValue(ServerKind.plain),
      isMusicServerAdminProvider.overrideWith((ref) async => true),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/server'));
    await settle(tester);

    expect(text('WHAT DOES MY SERVER NEED?'), findsOneWidget);
    expect(text('Taking a short rest'), findsNothing);
    await closeApp(tester, app.db);
  });

  test('how long a rest lasts, in words', () {
    expect(restWords(0), 'about 1 minute');
    expect(restWords(30), 'about 1 minute');
    expect(restWords(61), 'about 2 minutes');
    expect(restWords(290), 'about 5 minutes');
    expect(restWords(3600), 'about 60 minutes');
    expect(restWords(5400), 'about 2 hours');
    expect(restWords(86400), 'about 24 hours');
  });
}
