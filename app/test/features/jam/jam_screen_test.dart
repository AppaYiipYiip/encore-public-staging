import 'dart:async';

import 'package:encore/app/playing_elsewhere.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// The Jam page, as a person sees it. The controller is a stand-in that shows one state and notes what was asked of it (its own behaviour is
/// in jam_controller_test).
class _Shows extends JamController {
  _Shows(this.shown, this.did);

  final JamSession shown;
  final List<String> did;

  @override
  JamSession build() => shown;

  /// The server said something else meanwhile.
  void show(JamSession next) => state = next;

  @override
  Future<void> start() async => did.add('start');
  @override
  Future<void> join(String code) async => did.add('join $code');
  @override
  Future<void> leave() async => did.add('leave');
  @override
  void close() {
    did.add('close');
    state = const JamSession();
  }

  @override
  Future<void> end() async => did.add('end');
  @override
  Future<bool> send(JamCommand command) async {
    did.add(command.op);
    return true;
  }

  @override
  Future<bool> setPlaysHere(bool plays) async {
    did.add('plays $plays');
    return true;
  }

  @override
  Future<void> attachHere({bool plays = false}) async =>
      did.add('attach $plays');
}

class _Elsewhere extends PlayingElsewhereNotifier {
  _Elsewhere(this.take);

  final void Function() take;

  @override
  ElsewhereOnScreen? build() =>
      ElsewhereOnScreen(name: 'Tablet', playHere: () async => take());
}

void main() {
  setUpAll(loadAppFonts);

  late List<String> did;
  String? clipboard;

  setUp(() {
    did = [];
    clipboard = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.setData') {
        clipboard = (call.arguments as Map)['text'] as String?;
      }
      return null;
    });
  });
  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null);
  });

  Future<AppDatabase> open(WidgetTester tester,
      {JamSession session = const JamSession(),
      bool hasJam = true,
      bool page = true}) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider
          .overrideWith((ref) async => hasJam ? FakeJamServer() : null),
      jamControllerProvider.overrideWith(() => _Shows(session, did)),
    ]);
    if (page) {
      final element = tester.element(find.byType(Scaffold).first);
      unawaited(GoRouter.of(element).push<void>('/home/jam'));
    }
    await settle(tester);
    return app.db;
  }

  testWidgets('Home offers Jam only where the server has it', (tester) async {
    var db = await open(tester, hasJam: false, page: false);
    expect(find.text('Jam'), findsNothing);
    await closeApp(tester, db);
    db = await open(tester, page: false);
    await tester.tap(find.text('Jam'));
    await settle(tester);
    expect(find.text('Listen together'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a server that has no Jam says it needs an update',
      (tester) async {
    final db = await open(tester, hasJam: false);
    expect(find.text('Your server does not have Jam yet.'), findsOneWidget);
    expect(find.text('Start a Jam'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a server that has not answered is not said to lack Jam',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => null),
      jamUnansweredProvider.overrideWithValue(true),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
    expect(find.text('Your server has not answered yet.'), findsOneWidget);
    expect(find.text('Your server does not have Jam yet.'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets('asking the server again keeps the code being typed',
      (tester) async {
    var answer = Completer<JamServer?>()..complete(FakeJamServer());
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) => answer.future),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
    await tester.showKeyboard(find.byType(TextField));
    await tester.enterText(find.byType(TextField), 'abcde');

    // The next question stays open: the network changed, say, and the server is slow.
    answer = Completer<JamServer?>();
    ProviderScope.containerOf(tester.element(find.byType(JamScreen)))
        .invalidate(jamServerProvider);
    await tester.pump();
    await tester.pump();

    final typed = tester.widget<EditableText>(find.byType(EditableText));
    expect(typed.controller.text, 'abcde');
    expect(typed.focusNode.hasFocus, isTrue);

    answer.complete(FakeJamServer());
    await settle(tester);
    await closeApp(tester, app.db);
  });

  testWidgets('before a Jam: start one, or join with the whole code',
      (tester) async {
    final db = await open(tester);
    await tester.tap(find.text('Start a Jam'));
    await tester.enterText(find.byType(TextField), 'abcde-fghjk');
    await tester.tap(find.text('Join'));
    await settle(tester);
    expect(did, ['start', 'join abcde-fghjk']);
    await closeApp(tester, db);
  });

  testWidgets('hosting: the code, who listens, this phone\'s part, and ending',
      (tester) async {
    final jam = snapshot(
        playing: true,
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')]);
    final db = await open(tester, session: inJam(jam, code: 'ABCDE-FGHJK'));
    expect(find.text('ABCDE-FGHJK'), findsOneWidget);
    expect(find.text('Jam · 2 listening'), findsOneWidget);
    expect(find.text('You are hosting'), findsOneWidget);
    expect(find.text('Added by Mia'), findsNothing,
        reason: 'it is on one line with the artist');
    expect(find.textContaining('Added by Mia'), findsOneWidget);
    await tester.tap(find.byTooltip('Copy the code'));
    await settle(tester);
    expect(clipboard, contains('ABCDE-FGHJK'));
    await tester.tap(find.text('Play on this phone'));
    await tester.tap(find.text('Only this phone plays'));
    await tester.tap(find.byTooltip('More for Nina'));
    await settle(tester);
    await tester.tap(find.text('Remove from the Jam'));
    await settle(tester);
    await tester.tap(find.text('End Jam for everybody'));
    await settle(tester);
    await tester.tap(find.text('End Jam'));
    await settle(tester);
    expect(did, ['plays false', 'output', 'kick', 'end']);
    await closeApp(tester, db);
  });

  testWidgets('an empty Jam has no song: the page says so and offers adding',
      (tester) async {
    final db = await open(tester, session: inJam(snapshot(entries: const [])));
    expect(find.text('Nothing playing yet'), findsOneWidget);
    expect(find.text('Add songs, or play any song: it plays in the Jam.'),
        findsOneWidget);
    expect(find.text('Add songs'), findsOneWidget);
    expect(find.text('Song 1'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a guest sees whose Jam it is and can only leave',
      (tester) async {
    final jam = snapshot(
        devices: [device('pn_nina', 'dv_n'), device('pn_me', 'dv_me')]);
    final db = await open(tester, session: inJam(jam));
    expect(find.text('Hosted by Nina'), findsOneWidget);
    expect(find.text('Only this phone plays'), findsNothing);
    expect(find.byTooltip('More for Nina'), findsNothing);
    expect(find.text('End Jam for everybody'), findsNothing);
    await tester.tap(find.text('Leave Jam'));
    await settle(tester);
    expect(did, ['leave']);
    await closeApp(tester, db);
  });

  testWidgets(
      'a Jam on the other device says where, and offers to join it here',
      (tester) async {
    final jam = snapshot(devices: [device('pn_me', 'dv_other')]);
    final db = await open(tester,
        session: JamSession(
            phase: JamPhase.active, jam: jam, deviceId: 'dv_me', you: kMe));
    expect(find.textContaining('It is on Phone dv_other'), findsOneWidget);
    await tester.tap(find.text('Play it on this phone'));
    await tester.tap(find.text('Control it from this phone'));
    await settle(tester);
    expect(did, ['attach true', 'attach false']);
    await closeApp(tester, db);
  });

  testWidgets(
      'a person whose Jam is elsewhere is never offered to take the sound from it',
      (tester) async {
    var taken = 0;
    final jam = snapshot(devices: [device('pn_me', 'dv_other')]);
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider.overrideWith(() => _Shows(
          JamSession(
              phase: JamPhase.active, jam: jam, deviceId: 'dv_me', you: kMe),
          did)),
      playingElsewhereProvider.overrideWith(() => _Elsewhere(() => taken++)),
    ]);
    await settle(tester);
    expect(find.text('Your Jam is on Phone dv_other'), findsOneWidget);
    expect(find.text('Play here'), findsNothing);
    await tester.tap(find.text('Open Jam'));
    await settle(tester);
    expect(find.text('Control it from this phone'), findsOneWidget);
    expect(taken, 0);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a phone quieted because the Jam plays only on one device says so',
      (tester) async {
    final theirs = snapshot(
        devices: [device('pn_nina', 'dv_n'), device('pn_me', 'dv_me')],
        onlyDevice: 'dv_n');
    var db = await open(tester, session: inJam(theirs));
    expect(find.text("Quiet for now: the Jam plays only on Nina's Phone dv_n."),
        findsOneWidget);
    await closeApp(tester, db);
    final other = snapshot(
        devices: [device('pn_me', 'dv_other'), device('pn_me', 'dv_me')],
        onlyDevice: 'dv_other');
    db = await open(tester, session: inJam(other));
    expect(
        find.text('Quiet for now: the Jam plays only on your Phone dv_other.'),
        findsOneWidget);
    await closeApp(tester, db);
    final here = snapshot(
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')],
        onlyDevice: 'dv_me');
    db = await open(tester, session: inJam(here));
    expect(find.textContaining('Quiet for now'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets(
      'a Jam that is over says how long it was shared, lists what it played, and goes Home',
      (tester) async {
    final db = await open(tester,
        session: JamSession(
            phase: JamPhase.ended,
            jam: snapshot(index: 1),
            why: JamEndReason.hostLeft,
            together: const Duration(minutes: 48)));
    expect(find.text('The Jam is over.'), findsOneWidget);
    expect(find.text('You listened together for 48 minutes.'), findsOneWidget);
    expect(find.text('Songs from this Jam'), findsOneWidget);
    expect(find.text('Song 1'), findsOneWidget);
    expect(find.text('Song 2'), findsOneWidget);
    expect(find.text('Song 3'), findsNothing, reason: 'it never came');
    expect(find.textContaining('Like the songs you want to keep.'),
        findsOneWidget);
    await tester.tap(find.text('Back to Home'));
    await settle(tester);
    expect(did, ['close']);
    expect(find.byType(JamScreen), findsNothing, reason: 'Home, not the page');
    await closeApp(tester, db);
  });

  testWidgets('after it ended: why, and the songs it played', (tester) async {
    final db = await open(tester,
        session: JamSession(
            phase: JamPhase.ended,
            jam: snapshot(index: 2),
            why: JamEndReason.idle));
    expect(find.text('The Jam ended: nobody used it for six hours.'),
        findsOneWidget);
    expect(find.text('Songs from this Jam'), findsOneWidget);
    expect(find.text('Song 3'), findsOneWidget);
    expect(find.textContaining('You listened together'), findsNothing);
    await closeApp(tester, db);
  });
}
