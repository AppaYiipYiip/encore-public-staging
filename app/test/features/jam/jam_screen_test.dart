import 'dart:async';

import 'package:encore/app/playing_elsewhere.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/data/people/people_client.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_screen.dart';
import 'package:encore/features/people/people_providers.dart';
import 'package:encore/features/providers.dart' show playbackFacadeProvider;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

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
  Future<String?> join(String code) async {
    did.add('join $code');
    return null;
  }

  @override
  Future<void> leave({bool everywhere = false}) async =>
      did.add(everywhere ? 'leave everywhere' : 'leave');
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

  @override
  Future<List<JamGuest>?> invitable() async => [(id: 'pn_nina', name: 'Nina')];

  @override
  Future<bool> invite(String person) async {
    did.add('invite $person');
    return true;
  }
}

class _Owner extends PeopleNotifier {
  @override
  Future<PeopleMe?> build() async => const PeopleMe(
      user: 'owner', isAdmin: true, sharing: false, role: PersonRole.owner);
}

/// A server on which the person has no Jam yet; starting gives an empty one.
class _Fresh extends FakeJamServer {
  final List<Result<JamAnswer>> joins = [];
  bool refuses = false;

  /// The Jam the server says the person is in already, if any.
  JamSnapshot? mine;

  @override
  Future<Result<JamAnswer>> current() async {
    calls.add('current');
    return Result.ok(answerOf(mine));
  }

  @override
  Future<Result<JamAnswer>> start(
      {required bool plays,
      required bool ready,
      required JamCan can,
      JamStart? start}) async {
    calls.add('start plays=$plays');
    return refuses
        ? const Result.err(NetworkFailure('Cannot reach the server'))
        : Result.ok(answerOf(snapshot(entries: const []), code: 'ABCDE-FGHJK'));
  }

  @override
  Future<Result<JamAnswer>> join(String code,
      {required bool plays, required bool ready, required JamCan can}) async {
    calls.add('join $code plays=$plays');
    return joins.removeAt(0);
  }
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
    // A code one test kept must not be found by the next.
    SharedPreferences.setMockInitialValues({});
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
    expect(find.text('Listen together'), findsNothing);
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

  /// The page with the real controller over the app's own player (a fake engine), against a server that has no Jam for this person yet.
  Future<({AppDatabase db, FakePlaybackFacade facade})> openJam(
      WidgetTester tester, _Fresh server,
      {Map<String, Object> kept = const {}}) async {
    SharedPreferences.setMockInitialValues(kept);
    final app = await pumpApp(tester,
        size: const Size(390, 1800),
        playing: samplePlaying(),
        jamAware: true,
        overrides: [
          jamServerProvider.overrideWith((ref) async => server),
          jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
        ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
    return (db: app.db, facade: app.facade);
  }

  testWidgets(
      'tapping Jam shows your Jam and its code at once, and your music plays on',
      (tester) async {
    final server = _Fresh();
    final app = await openJam(tester, server);
    expect(find.text('ABCDE-FGHJK'), findsOneWidget);
    expect(find.text('Jam \u00b7 1 listening'), findsOneWidget);
    expect(find.text('Listen together'), findsNothing);
    expect(find.widgetWithText(OutlinedButton, 'Join'), findsOneWidget);
    expect(server.calls.where((c) => c.startsWith('start')), hasLength(1));
    expect(app.facade.calls, isEmpty, reason: 'nothing that plays is touched');

    // The player's buttons still drive the person's own music.
    final container =
        ProviderScope.containerOf(tester.element(find.byType(JamScreen)));
    await container.read(playbackFacadeProvider).togglePlayPause();
    expect(app.facade.calls, ['toggle']);
    expect(server.sent, isEmpty);
    await closeApp(tester, app.db);
  });

  testWidgets('the code is still there after the app was closed',
      (tester) async {
    var app = await openJam(tester, _Fresh());
    await closeApp(tester, app.db);
    final kept =
        (await SharedPreferences.getInstance()).getStringList('jam.code');
    expect(kept, ['jm_1', 'ABCDE-FGHJK', '0']);

    // Opened again: the server says which Jam, never its code.
    final again = _Fresh()..mine = snapshot(entries: const []);
    app = await openJam(tester, again, kept: {'jam.code': kept!});
    expect(find.text('ABCDE-FGHJK'), findsOneWidget);
    expect(again.sent, isEmpty, reason: 'a code given out keeps working');
    await closeApp(tester, app.db);
  });

  const elsewhereWords =
      'This phone does not have your Jam\'s code. It is on the device that made it.';

  testWidgets('a code this phone does not have is never replaced by itself',
      (tester) async {
    final server = _Fresh()
      ..mine = snapshot(entries: const [])
      ..now = answerOf(snapshot(rev: 2, entries: const [], codeRev: 1),
          code: 'NEWCD-NEWCD');
    final app = await openJam(tester, server);
    expect(server.sent, isEmpty);
    expect(find.text(elsewhereWords), findsOneWidget);
    expect(find.text('A new code stops the old one working.'), findsOneWidget);
    await tester.tap(find.text('Make a new code'));
    await settle(tester);
    expect([for (final p in server.sent) p.command.op], ['newCode']);
    expect(find.text('NEWCD-NEWCD'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a kept code that was replaced elsewhere is not shown',
      (tester) async {
    final server = _Fresh()..mine = snapshot(entries: const [], codeRev: 1);
    final app = await openJam(tester, server, kept: {
      'jam.code': ['jm_1', 'ABCDE-FGHJK', '0']
    });
    expect(find.text('ABCDE-FGHJK'), findsNothing);
    expect(find.text(elsewhereWords), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('an unused Jam made on your other device opens here too',
      (tester) async {
    final here = snapshot(
        rev: 2,
        entries: const [],
        devices: [device('pn_me', 'dv_other'), device('pn_me', 'dv_me')]);
    final server = _Fresh()
      ..mine =
          snapshot(entries: const [], devices: [device('pn_me', 'dv_other')])
      ..now = answerOf(here);
    final app = await openJam(tester, server);
    expect(find.text('This phone is not in your Jam yet'), findsNothing);
    expect(find.text(elsewhereWords), findsOneWidget);
    expect(server.calls, contains('attach jm_1 plays=true'));
    expect(server.sent, isEmpty, reason: 'the code given out keeps working');
    await closeApp(tester, app.db);
  });

  testWidgets('a Jam that went away under the page is not said to have failed',
      (tester) async {
    final server = _Fresh();
    final app = await openJam(tester, server);
    // Given up for a friend's code on another device, or ended there: the server has none for this person now.
    await ProviderScope.containerOf(tester.element(find.byType(JamScreen)))
        .read(jamControllerProvider.notifier)
        .refresh();
    await settle(tester);
    expect(find.text('Your Jam did not start.'), findsNothing);
    expect(find.text('You are not in a Jam.'), findsOneWidget);
    await tester.tap(find.text('Start a new one'));
    await settle(tester);
    expect(find.text('ABCDE-FGHJK'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('ending your own Jam goes Home and starts no other',
      (tester) async {
    final server = _Fresh();
    final app = await openJam(tester, server);
    await tester.tap(find.text('End Jam for everybody'));
    await settle(tester);
    await tester.tap(find.text('End Jam'));
    await settle(tester);
    expect(find.byType(JamScreen), findsNothing);
    expect(server.calls.where((c) => c.startsWith('start')), hasLength(1));
    await closeApp(tester, app.db);
  });

  Future<void> typeCode(WidgetTester tester, String code) async {
    await tester.tap(find.widgetWithText(OutlinedButton, 'Join'));
    await settle(tester);
    await tester.enterText(find.byType(TextField), code);
    await tester.tap(find.widgetWithText(FilledButton, 'Join'));
    await settle(tester);
  }

  testWidgets('a wrong code is said, and your own Jam stays', (tester) async {
    final server = _Fresh()
      ..joins.add(const Result.err(NotFoundFailure('No Jam has that code.')));
    final app = await openJam(tester, server);
    await typeCode(tester, 'zzzzz-zzzzz');
    expect(find.text('No Jam has that code.'), findsWidgets);
    expect(find.byType(AlertDialog), findsOneWidget);
    expect(find.text('ABCDE-FGHJK', skipOffstage: false), findsOneWidget);
    expect(server.calls.where((c) => c.startsWith('leave')), isEmpty);
    await closeApp(tester, app.db);
  });

  testWidgets('a friend\'s code leaves your own empty Jam and joins theirs',
      (tester) async {
    final theirs = snapshot(
        id: 'jm_2',
        devices: [device('pn_nina', 'dv_n'), device('pn_me', 'dv_me')]);
    final server = _Fresh()
      ..joins.add(const Result.err(ServerFailure(
          'You are already in a Jam. Leave it first.',
          code: 'conflict')))
      ..joins.add(Result.ok(answerOf(theirs)))
      // What the server says to anything asked afterwards (the speaker reports that it has no audio for the made-up song).
      ..now = answerOf(theirs);
    final app = await openJam(tester, server);
    await typeCode(tester, 'abcde-fghjk');
    expect(
        server.calls.where((c) => RegExp('^(start|join|leave)').hasMatch(c)), [
      'start plays=true',
      'join abcde-fghjk plays=true',
      'leave jm_1',
      'join abcde-fghjk plays=true',
    ]);
    expect(find.byType(AlertDialog), findsNothing);
    expect(find.text('Hosted by Nina'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a Jam that cannot start says so, and still offers Join',
      (tester) async {
    final server = _Fresh()..refuses = true;
    final app = await openJam(tester, server);
    expect(find.text('Your Jam did not start.'), findsOneWidget);
    expect(find.widgetWithText(OutlinedButton, 'Join'), findsOneWidget);
    server.refuses = false;
    await tester.tap(find.text('Try again'));
    await settle(tester);
    expect(find.text('ABCDE-FGHJK'), findsOneWidget);
    await closeApp(tester, app.db);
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
    var db = await open(tester, session: inJam(snapshot(entries: const [])));
    expect(find.text('Nothing playing yet'), findsOneWidget);
    // Alone, a song played elsewhere is the person's own: the card must not say it goes into the Jam.
    expect(
        find.text('Add songs: the first one starts at once.'), findsOneWidget);
    expect(find.textContaining('play any song'), findsNothing);
    expect(find.textContaining('tap Jam, then Join'), findsNothing,
        reason: 'no code is shown here');
    expect(find.text('Add songs'), findsOneWidget);
    expect(find.text('Song 1'), findsNothing);
    await closeApp(tester, db);

    final company = snapshot(
        entries: const [],
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')]);
    db = await open(tester, session: inJam(company, code: 'ABCDE-FGHJK'));
    expect(find.text('Add songs, or play any song: it plays in the Jam.'),
        findsOneWidget);
    expect(find.text('Friends open Encore, tap Jam, then Join, and type it.'),
        findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('an owner asks a person of the server into the Jam',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider.overrideWith(
          () => _Shows(inJam(snapshot(), code: 'ABCDE-FGHJK'), did)),
      peopleProvider.overrideWith(() => _Owner()),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/home/jam'));
    await settle(tester);
    await tester.tap(find.text('Invite someone here'));
    await settle(tester);
    await tester.tap(find.widgetWithText(TextButton, 'Invite'));
    await settle(tester);
    expect(did, ['invite pn_nina']);
    expect(find.text('Invited'), findsOneWidget);
    await closeApp(tester, app.db);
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
    expect(did, ['leave everywhere']);
    await closeApp(tester, db);
  });

  testWidgets('a guest with a second device can also leave on this one only',
      (tester) async {
    final jam = snapshot(devices: [
      device('pn_nina', 'dv_n'),
      device('pn_me', 'dv_me'),
      device('pn_me', 'dv_tablet', plays: false),
    ]);
    final db = await open(tester, session: inJam(jam));
    await tester.tap(find.text('Leave on this phone'));
    await settle(tester);
    expect(did, ['leave']);
    await closeApp(tester, db);
  });

  testWidgets('a remote in a playing Jam says why it is quiet, with Play here',
      (tester) async {
    final jam = snapshot(playing: true, devices: [
      device('pn_me', 'dv_me', plays: false),
      device('pn_nina', 'dv_n'),
    ]);
    final db = await open(tester, session: inJam(jam), page: false);
    expect(find.text('This phone is a remote.'), findsOneWidget);
    await tester.tap(find.text('Play here'));
    await settle(tester);
    expect(did, ['plays true']);
    await closeApp(tester, db);
  });

  testWidgets('a phone quiet because the Jam plays on one device says which',
      (tester) async {
    final jam = snapshot(
        playing: true,
        onlyDevice: 'dv_n',
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')]);
    final db = await open(tester, session: inJam(jam), page: false);
    expect(find.textContaining('the Jam plays only on'), findsOneWidget);
    expect(find.text('Play here'), findsNothing);
    expect(find.text('Open Jam'), findsOneWidget);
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
    expect(find.text(jamOverSentence(JamEndReason.idle)), findsOneWidget);
    expect(find.text('Songs from this Jam'), findsOneWidget);
    expect(find.text('Song 3'), findsOneWidget);
    expect(find.textContaining('You listened together'), findsNothing);
    await closeApp(tester, db);
  });
}
