import 'dart:async';

import 'package:encore/data/db/app_database.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/collection_menu.dart';
import 'package:encore/features/common/queue_words.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/factories.dart';
import '../support/test_app.dart';

/// A collection's menu puts a whole list into the queue. A second tap while the
/// first pass is still working must not put the same songs in twice.
class _SlowQueue extends FakePlaybackFacade {
  _SlowQueue();

  /// Held until the test lets the first pass go on.
  final gate = Completer<void>();

  @override
  Future<bool> addToQueue(TrackRow track) async {
    calls.add('queue(${track.id})');
    await gate.future;
    return true;
  }

  @override
  Future<bool> playNext(TrackRow track) async {
    calls.add('next(${track.id})');
    await gate.future;
    return true;
  }
}

class _BrokenQueue extends _SlowQueue {
  @override
  Future<bool> addToQueue(TrackRow track) async => throw StateError('no');
}

void main() {
  setUpAll(loadAppFonts);

  Future<_SlowQueue> openMenu(WidgetTester tester, [_SlowQueue? queue]) async {
    final facade = queue ?? _SlowQueue();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          playbackFacadeProvider.overrideWithValue(facade),
          queueWordsProvider.overrideWithValue(const QueueWords(inJam: false)),
        ],
        child: MaterialApp(
          theme: buildEncoreTheme(EncoreColors.dark(),
              brightness: Brightness.dark),
          home: Scaffold(
            body: Builder(
              builder: (context) => TextButton(
                onPressed: () => showCollectionMenu(
                  context,
                  title: 'A long list',
                  tracks: [trackRow('t1'), trackRow('t2'), trackRow('t3')],
                ),
                child: const Text('open the menu'),
              ),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('open the menu'));
    await tester.pumpAndSettle();
    return facade;
  }

  testWidgets('Add to queue: a second tap while it works queues nothing twice',
      (tester) async {
    final facade = await openMenu(tester);

    await tester.tap(find.byKey(const Key('collection-add-to-queue')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('collection-add-to-queue')),
        warnIfMissed: false);
    await tester.pump();
    facade.gate.complete();
    await tester.pumpAndSettle();

    expect(facade.calls.where((c) => c.startsWith('queue(')), hasLength(3),
        reason: 'three songs, once each');
  });

  testWidgets('Play next: a second tap while it works queues nothing twice',
      (tester) async {
    final facade = await openMenu(tester);

    await tester.tap(find.byKey(const Key('collection-play-next')));
    await tester.pump();
    await tester.tap(find.byKey(const Key('collection-play-next')),
        warnIfMissed: false);
    await tester.pump();
    facade.gate.complete();
    await tester.pumpAndSettle();

    expect(facade.calls.where((c) => c.startsWith('next(')), hasLength(3),
        reason: 'three songs, once each');
  });

  testWidgets('what went wrong is said with the menu out of the way',
      (tester) async {
    await openMenu(tester, _BrokenQueue());

    await tester.tap(find.byKey(const Key('collection-add-to-queue')));
    await tester.pumpAndSettle();

    expect(find.byType(BottomSheet), findsNothing);
    expect(find.text('Could not add every song. Try again.').hitTestable(),
        findsOneWidget);
  });

  testWidgets('the row says how far it has got while it works', (tester) async {
    final facade = await openMenu(tester);

    await tester.tap(find.byKey(const Key('collection-add-to-queue')));
    await tester.pump();

    expect(
        find.descendant(
            of: find.byKey(const Key('collection-add-to-queue')),
            matching: find.textContaining('of 3')),
        findsOneWidget,
        reason: 'no progress at all is what made a second tap look right');

    facade.gate.complete();
    await tester.pumpAndSettle();
  });
}
