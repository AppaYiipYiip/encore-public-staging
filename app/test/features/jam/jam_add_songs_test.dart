import 'dart:async';

import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_songs.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// The Jam page, as a person sees it: one state, and what was asked of the controller.
class _Shows extends JamController {
  _Shows(this.shown, this.did);

  final JamSession shown;
  final List<String> did;

  @override
  JamSession build() => shown;

  /// The server said something else meanwhile.
  void show(JamSession next) => state = next;

  @override
  Future<bool> addSong(JamWanted wanted, {String at = 'end'}) async {
    did.add('add ${wanted.song['title']} at=$at');
    return true;
  }
}

/// P4-02 R3 (B-169): "Add songs" opens the app's one Search, marked for the Jam; there a tap adds to the end of the Jam's list and plays
/// nothing. The Jam's own second search is gone.
void main() {
  setUpAll(loadAppFonts);

  late List<String> did;

  setUp(() => did = []);

  Future<void> openJamPage(WidgetTester tester) async {
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
  }

  Future<void> search(WidgetTester tester, String text) async {
    await tester.enterText(find.byType(TextField), text);
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);
  }

  testWidgets(
      '"Add songs" lands on the one Search marked for the Jam, and a tap adds to the end without playing',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider
          .overrideWith(() => _Shows(inJam(snapshot(entries: const [])), did)),
    ]);
    await openJamPage(tester);

    await tester.tap(find.text('Add songs'));
    await settle(tester);

    expect(find.text('Adding to the Jam'), findsOneWidget);
    expect(find.text('Add songs to the Jam'), findsNothing,
        reason: 'the Jam has no search of its own any more');

    await search(tester, 'Opening Kodama');
    await tester.tap(find.byKey(const Key('top-result')));
    await settle(tester);

    expect(did, ['add Opening Kodama at=end']);
    expect(app.facade.calls.where((c) => c.startsWith('playTracks')), isEmpty,
        reason: 'adding never plays or replaces the song that plays');

    await tester.tap(find.text('Done'));
    await settle(tester);
    expect(find.text('Adding to the Jam'), findsNothing);
    expect(find.text('Add songs'), findsOneWidget,
        reason: 'back on the Jam page');
    await closeApp(tester, app.db);
  });

  testWidgets('the mode is the Jam\'s: when the Jam ends, Search stops adding',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider
          .overrideWith(() => _Shows(inJam(snapshot(entries: const [])), did)),
    ]);
    await openJamPage(tester);
    await tester.tap(find.text('Add songs'));
    await settle(tester);
    expect(find.text('Adding to the Jam'), findsOneWidget);

    final shows = ProviderScope.containerOf(
            tester.element(find.text('Adding to the Jam')))
        .read(jamControllerProvider.notifier) as _Shows;
    shows.show(JamSession(
        phase: JamPhase.ended,
        jam: snapshot(entries: const []),
        why: JamEndReason.removed));
    await settle(tester);
    expect(find.text('Adding to the Jam'), findsNothing,
        reason: 'nothing is left to add to: the mode goes with the Jam');
    await closeApp(tester, app.db);
  });

  testWidgets('the mode is the Search page\'s: another tab ends it',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider
          .overrideWith(() => _Shows(inJam(snapshot(entries: const [])), did)),
    ]);
    await openJamPage(tester);
    await tester.tap(find.text('Add songs'));
    await settle(tester);
    expect(find.text('Adding to the Jam'), findsOneWidget);

    await tester.tap(find.text('Your Library').last);
    await settle(tester);

    final container =
        ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));
    expect(container.read(jamAddingProvider), isFalse,
        reason:
            'the mark is not on the Library page: a tap there is not adding');
    await closeApp(tester, app.db);
  });

  testWidgets(
      'opening an album from the results ends adding: its songs are ordinary taps',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider
          .overrideWith(() => _Shows(inJam(snapshot(entries: const [])), did)),
    ]);
    await openJamPage(tester);
    await tester.tap(find.text('Add songs'));
    await settle(tester);
    expect(find.text('Adding to the Jam'), findsOneWidget);

    await search(tester, 'Ghost Reveries');
    await tester.tap(find.byKey(const Key('top-result')));
    await settle(tester);

    final container =
        ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));
    expect(container.read(jamAddingProvider), isFalse,
        reason:
            'the adding bar is not on the album page: a tap there is not adding');
    expect(find.text('Adding to the Jam'), findsNothing);
    await closeApp(tester, app.db);
  });
}
