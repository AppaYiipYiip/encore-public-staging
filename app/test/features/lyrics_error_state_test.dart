import 'package:encore/features/player/lyrics_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// A lyrics lookup that fails is not a song without lyrics: the page says the
/// lyrics could not be loaded just now, in plain words, and can try again.
void main() {
  setUpAll(loadAppFonts);

  testWidgets(
      'the Now playing card says the lyrics could not be loaded, not that '
      'there are none', (tester) async {
    final app = await pumpApp(
      tester,
      playing: samplePlaying(),
      overrides: [
        currentLyricsProvider.overrideWith(
            (ref, id) async => throw StateError('the lyrics service is down')),
      ],
    );
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/player');
    await settle(tester);

    expect(find.text('No lyrics for this song'), findsNothing);
    expect(find.text('Lyrics could not be loaded just now'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('the Lyrics page says it, and Try again asks again',
      (tester) async {
    var asks = 0;
    final app = await pumpApp(
      tester,
      playing: samplePlaying(),
      overrides: [
        currentLyricsProvider.overrideWith((ref, id) async {
          asks++;
          throw StateError('the lyrics service is down');
        }),
      ],
    );
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/lyrics');
    await settle(tester);

    expect(find.text('No lyrics for this song'), findsNothing);
    expect(find.text('Lyrics could not be loaded just now'), findsOneWidget);
    await tester.tap(find.text('Try again'));
    await settle(tester);
    expect(asks, 2);
    await closeApp(tester, app.db);
  });
}
