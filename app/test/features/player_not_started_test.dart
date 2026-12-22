import 'dart:async';
import 'dart:io';

import 'package:encore/features/player/deferred_playback_facade.dart';
import 'package:encore/features/player/now_playing_screen.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/features/settings/diagnostics_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// REQ-PLR-01, 02: a player that did not start is a state with a way forward,
/// never "close the app and open it again", and it never takes the music with
/// it.
void main() {
  setUpAll(loadAppFonts);

  testWidgets(
      'a player that did not start says so, offers Try again and Details, '
      'and leaves the library alone', (tester) async {
    var broken = true;
    var tries = 0;
    final engine = DeferredPlaybackFacade(() async {
      tries++;
      if (broken) throw StateError('no audio engine');
      return FakePlaybackFacade();
    }, retryDelay: Duration.zero);

    final app = await pumpApp(
      tester,
      overrides: [enginePlaybackFacadeProvider.overrideWithValue(engine)],
      jamAware: true,
    );
    await settle(tester);

    // The mini player carries the sentence and the way forward.
    expect(find.text('The player did not start'), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
    expect(find.textContaining('close the app'), findsNothing);

    // The songs and playlists did not go anywhere.
    await tester.tap(find.text('Your Library'));
    await settle(tester);
    expect(find.text('Prog Snob'), findsOneWidget);
    expect(find.textContaining('close the app'), findsNothing);

    // Now playing: the same state, with Details.
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/player'));
    await settle(tester);
    expect(find.byType(NowPlayingScreen), findsOneWidget);
    expect(
        find.text(
            'Nothing was lost. Try again, or open Details to see what went wrong.'),
        findsOneWidget);
    expect(find.text('Details'), findsOneWidget);

    // Details opens Diagnostics, where the failed tries are in the log.
    await tester.tap(find.text('Details'));
    await settle(tester);
    expect(find.byType(DiagnosticsScreen), findsOneWidget);
    expect(
        find.textContaining('the playback engine did not start'), findsWidgets);
    await tester.pageBack();
    await settle(tester);
    // Lets the Diagnostics poll that was under way end (it stops when the page
    // closes) instead of leaving a timer behind.
    await tester.pump(const Duration(seconds: 6));

    // Try again really starts a new engine, and the state goes away.
    broken = false;
    final before = tries;
    await tester.tap(find.descendant(
        of: find.byType(NowPlayingScreen), matching: find.text('Try again')));
    await settle(tester);
    expect(tries, greaterThan(before));
    expect(find.text('The player did not start'), findsNothing);

    await closeApp(tester, app.db);
  });

  test('no string in the app tells a person to close it', () {
    final offenders = <String>[];
    for (final entity in Directory('lib').listSync(recursive: true)) {
      if (entity is! File || !entity.path.endsWith('.dart')) continue;
      final text = entity.readAsStringSync().toLowerCase();
      if (text.contains('close the app')) offenders.add(entity.path);
    }
    expect(offenders, isEmpty,
        reason: 'REQ-PLR-01: the app never tells a person to close it');
  });
}
