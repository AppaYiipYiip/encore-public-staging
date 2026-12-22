import 'package:encore/domain/lyrics.dart';
import 'package:encore/features/player/lyrics_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// The Lyrics card of Now playing and the full Lyrics page must point at the
/// same line: the one being sung. During the intro of a synced lyric nothing
/// is sung yet, so nothing may be highlighted (the card used to light the
/// first line); unsynced lyrics never highlight.
void main() {
  setUpAll(loadAppFonts);

  const lines = [
    LyricLine(startMs: 10000, text: 'Ten seconds'),
    LyricLine(startMs: 20000, text: 'Twenty seconds'),
    LyricLine(startMs: 30000, text: 'Thirty seconds'),
  ];

  Future<void> openPlayer(WidgetTester tester) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/player');
    await settle(tester);
  }

  /// The opacity the card gives a line: 1 for the sung line, 0.65 for the rest.
  double? opacityOf(WidgetTester tester, String text) {
    final widget = tester.widget<Text>(find.text(text).first);
    return widget.style?.color?.a;
  }

  testWidgets('during the intro no line is highlighted; then the sung line is',
      (tester) async {
    final app = await pumpApp(
      tester,
      playing: samplePlaying(),
      overrides: [
        currentLyricsProvider.overrideWith(
          (ref, id) async => const TrackLyrics(synced: true, lines: lines),
        ),
      ],
    );
    await openPlayer(tester);

    app.facade.emitPosition(const Duration(seconds: 5));
    await settle(tester);
    expect(opacityOf(tester, 'Ten seconds'), closeTo(0.65, 0.001),
        reason: 'nothing is sung before the first line starts');
    expect(opacityOf(tester, 'Twenty seconds'), closeTo(0.65, 0.001));
    expect(opacityOf(tester, 'Thirty seconds'), closeTo(0.65, 0.001));

    app.facade.emitPosition(const Duration(seconds: 15));
    await settle(tester);
    expect(opacityOf(tester, 'Ten seconds'), 1,
        reason: 'the first line is the one being sung now');
    expect(opacityOf(tester, 'Twenty seconds'), closeTo(0.65, 0.001));

    app.facade.emitPosition(const Duration(seconds: 25));
    await settle(tester);
    expect(find.text('Ten seconds'), findsNothing,
        reason: 'the card shows the lines from the sung one');
    expect(opacityOf(tester, 'Twenty seconds'), 1);
    expect(opacityOf(tester, 'Thirty seconds'), closeTo(0.65, 0.001));

    await closeApp(tester, app.db);
  });

  testWidgets('unsynced lyrics highlight nothing', (tester) async {
    final app = await pumpApp(
      tester,
      playing: samplePlaying(),
      overrides: [
        currentLyricsProvider.overrideWith(
          (ref, id) async => TrackLyrics(synced: false, lines: [
            for (final l in lines) LyricLine(startMs: null, text: l.text),
          ]),
        ),
      ],
    );
    await openPlayer(tester);
    app.facade.emitPosition(const Duration(seconds: 25));
    await settle(tester);
    expect(opacityOf(tester, 'Ten seconds'), closeTo(0.65, 0.001));
    expect(opacityOf(tester, 'Twenty seconds'), closeTo(0.65, 0.001));
    expect(opacityOf(tester, 'Thirty seconds'), closeTo(0.65, 0.001));
    await closeApp(tester, app.db);
  });
}
