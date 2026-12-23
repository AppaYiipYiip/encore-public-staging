import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/player/queue_sheet.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// A player whose queue really changes when a row is swiped away, so that a
/// dismissed row leaves the sheet (the real engine does the same).
class _QueuePlayer extends FakePlaybackFacade {
  @override
  Future<void> removeFromQueue(int index) async {
    calls.add('remove($index)');
    final items = [...queueState.items]..removeAt(index);
    emitQueue(
      QueueSnapshot(items: items, currentIndex: queueState.currentIndex),
    );
  }
}

/// The Jam as the app holds it, for the queue sheet.
class _Jam extends JamController {
  _Jam(this.session);

  JamSession session;

  @override
  JamSession build() => session;

  /// What a fresh snapshot from the server does: the role can change under the sheet.
  void become(JamSession next) {
    session = next;
    state = next;
  }
}

/// REQ-JAM-13 and the queue advisor's ruling of 22 Dec 2026: in a Jam the host alone moves a song
/// or clears what comes next, and nobody but the host removes somebody else's song. The sheet shows
/// a person only what they may do.
void main() {
  setUpAll(loadAppFonts);

  /// Three Jam entries: the host added 1 and 3, I added 2. Entry 1 plays.
  JamSession jam({required bool iAmHost}) {
    final me = device('pn_me', 'dv_me');
    return inJam(
      snapshot(
        playing: true,
        devices: iAmHost
            ? [me, device('pn_host', 'dv_host')]
            : [device('pn_host', 'dv_host'), me],
        entries: const [1, 2, 3],
        entryAdders: const ['pn_host', 'pn_me', 'pn_host'],
      ),
    );
  }

  Future<FakePlaybackFacade> open(
    WidgetTester tester,
    JamSession session, {
    _Jam? controller,
    FakePlaybackFacade? player,
  }) async {
    final facade = player ?? FakePlaybackFacade();
    facade.queueState = QueueSnapshot(
      items: [
        for (final entry in [1, 2, 3])
          QueueItem.streamed(
            uid: entry,
            id: 'sr_$entry',
            title: 'Song $entry',
            uri: Uri.parse('jam:$entry'),
          ),
      ],
      currentIndex: 0,
    );
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          playbackFacadeProvider.overrideWithValue(facade),
          jamControllerProvider.overrideWith(() => controller ?? _Jam(session)),
        ],
        child: MaterialApp(
          theme: buildEncoreTheme(
            EncoreColors.dark(),
            brightness: Brightness.dark,
          ),
          home: Builder(
            builder: (context) => TextButton(
              onPressed: () => showQueueSheet(context),
              child: const Text('open'),
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.text('open'));
    await settle(tester);
    return facade;
  }

  testWidgets('a guest is not shown Clear', (tester) async {
    await open(tester, jam(iAmHost: false));

    expect(
      find.text('Clear'),
      findsNothing,
      reason: 'only the host may clear what comes next in the Jam',
    );
  });

  testWidgets('a guest is shown no drag handles', (tester) async {
    await open(tester, jam(iAmHost: false));

    expect(
      find.byIcon(Icons.drag_handle_rounded),
      findsNothing,
      reason: 'a guest may not move a song, so there is nothing to drag',
    );
  });

  testWidgets("a guest's swipe removes only their own song", (tester) async {
    final player = await open(tester, jam(iAmHost: false));

    await tester.drag(find.text('Song 3'), const Offset(-500, 0));
    await settle(tester);

    expect(
      player.calls.where((c) => c.startsWith('remove')),
      isEmpty,
      reason: "Song 3 is the host's",
    );
  });

  testWidgets('the host still gets Clear and the handles', (tester) async {
    await open(tester, jam(iAmHost: true));

    expect(find.text('Clear'), findsOneWidget);
    expect(find.byIcon(Icons.drag_handle_rounded), findsNWidgets(2));
  });

  testWidgets("a guest's swipe removes their own song", (tester) async {
    final player = await open(
      tester,
      jam(iAmHost: false),
      player: _QueuePlayer(),
    );

    await tester.drag(find.text('Song 2'), const Offset(-500, 0));
    await settle(tester);

    expect(
      player.calls,
      contains('remove(1)'),
      reason: 'Song 2 is the guest\'s, and REQ-JAM-13 lets them remove it',
    );
  });

  testWidgets("the host's swipe removes a guest's song too", (tester) async {
    final player = await open(
      tester,
      jam(iAmHost: true),
      player: _QueuePlayer(),
    );

    await tester.drag(find.text('Song 2'), const Offset(-500, 0));
    await settle(tester);

    expect(
      player.calls,
      contains('remove(1)'),
      reason: 'the host removes any song (REQ-JAM-13)',
    );
  });

  testWidgets('the controls follow a role that changes mid-session', (
    tester,
  ) async {
    final changing = _Jam(jam(iAmHost: false));
    await open(tester, changing.session, controller: changing);
    expect(find.text('Clear'), findsNothing);
    expect(find.byIcon(Icons.drag_handle_rounded), findsNothing);

    changing.become(jam(iAmHost: true));
    await settle(tester);

    expect(find.text('Clear'), findsOneWidget);
    expect(find.byIcon(Icons.drag_handle_rounded), findsNWidgets(2));

    changing.become(jam(iAmHost: false));
    await settle(tester);

    expect(find.text('Clear'), findsNothing);
    expect(find.byIcon(Icons.drag_handle_rounded), findsNothing);
  });
}
