import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/playability.dart';
import 'package:encore/features/common/queue_words.dart';
import 'package:encore/features/player/queue_sheet.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../playback/playback_engine_test.dart' show Harness;
import '../support/test_app.dart';

/// Q56/Q57 (the queue advisor's ruling, 22 Dec 2026, fault 3): offline, a queue row that is not on
/// the phone changes nothing when tapped - the song that plays goes on - and the row is grey with
/// "Not downloaded" in words, as every other row of the app is.
void main() {
  setUpAll(loadAppFonts);

  Future<Harness> openQueue(WidgetTester tester) async {
    final h = await Harness.start();
    h.resolver.local.add('t1');
    h.reachable = false; // airplane mode
    await h.engine.playTracks(h.tracks.sublist(0, 3));
    expect(h.currentId, 't1');
    expect(h.backend.state.playing, isTrue);

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          playbackFacadeProvider.overrideWithValue(h.engine),
          queueWordsProvider.overrideWithValue(const QueueWords(inJam: false)),
          // The one state the app reads: airplane mode, nothing downloaded.
          networkKindProvider.overrideWith(
            (ref) => Stream.value(NetworkKind.none),
          ),
          downloadedIdsProvider.overrideWith((ref) => Stream.value(<String>{})),
          sessionProvider.overrideWith((ref) async => null),
        ],
        child: MaterialApp(
          theme: buildEncoreTheme(
            EncoreColors.dark(),
            brightness: Brightness.dark,
          ),
          home: Builder(
            builder: (context) => Scaffold(
              body: TextButton(
                onPressed: () => showQueueSheet(context),
                child: const Text('open'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('open'));
    await settle(tester);
    return h;
  }

  /// The engine's dispose waits for every listener of its streams to go; in a
  /// widget test the provider tree holds them until it is unmounted, so it is
  /// not awaited here (the streams it closes are the fake backend's).
  Future<void> end(WidgetTester tester, Harness h) async {
    await tester.pumpWidget(const SizedBox.shrink());
    unawaited(h.dispose());
    await tester.pump(const Duration(seconds: 3));
  }

  testWidgets(
    'offline, tapping a queue row that is not on the phone leaves the music playing',
    (tester) async {
      final h = await openQueue(tester);
      final loads = h.backend.setSourcesCount;
      h.notices.clear();

      await tester.tap(find.text('Song t2')); // t2 is not on the phone
      await settle(tester);

      expect(h.currentId, 't1', reason: 'what was playing is still current');
      expect(
        h.engine.debugQueue.current?.id,
        't1',
        reason: 'the queue did not move',
      );
      expect(
        h.backend.state.playing,
        isTrue,
        reason: 'the music did not stop for a song that cannot play',
      );
      expect(h.backend.setSourcesCount, loads, reason: 'nothing was loaded');
      expect(h.notices.map((n) => n.message), [
        'Not downloaded. Connect to play it.',
      ]);

      await end(tester, h);
    },
  );

  testWidgets(
    'offline, a queue row that is not on the phone is grey and says Not downloaded',
    (tester) async {
      final h = await openQueue(tester);
      final c = EncoreColors.dark();

      final row = find.ancestor(
        of: find.text('Song t2'),
        matching: find.byType(ListTile),
      );
      expect(row, findsOneWidget);
      expect(
        find.descendant(of: row, matching: find.text(kNotDownloadedWords)),
        findsOneWidget,
        reason: 'the row says why it cannot play, as rows elsewhere do',
      );
      expect(
        tester
            .widget<Text>(
              find.descendant(of: row, matching: find.text('Song t2')),
            )
            .style
            ?.color,
        c.onBgMuted,
        reason: 'and it is grey',
      );

      await end(tester, h);
    },
  );
}
