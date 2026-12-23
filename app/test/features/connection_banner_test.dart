import 'dart:async';

import 'package:encore/app/connection.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/network_validation.dart';
import 'package:encore/data/sync/server_identity.dart' show CertificateProblem;
import 'package:encore/features/providers.dart' show downloadedIdsProvider;
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// The strip above the player (owner, 2026-10-17: "a widget to show you lost
/// the internet").
void main() {
  setUpAll(loadAppFonts);

  testWidgets('without internet it says so, and that music still plays',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.none)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.textContaining('You\'re offline'), findsOneWidget);
    expect(find.textContaining('Downloaded music still plays'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'without internet and with nothing downloaded it does not promise music that is not there (Q30 note, Q31)',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.none)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value(<String>{})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.textContaining('You\'re offline'), findsOneWidget);
    expect(find.textContaining('Downloaded music still plays'), findsNothing,
        reason: 'nothing is downloaded');
    expect(find.textContaining('Nothing can play until you reconnect'),
        findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      "a server that does not answer says 'Can't reach your server.' (CN-4b, D-45 amended), once, and can be put away (field test 2026-10-31)",
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      serverFindingProvider
          .overrideWith((ref) => Stream.value(ServerFinding.silent)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.text("Can't reach your server."), findsOneWidget);
    expect(find.textContaining("You're offline"), findsNothing,
        reason:
            'the phone cannot tell no data, a sign-in page and a server that is off apart: "offline" would be false for two of the three');

    await tester.tap(find.byTooltip('Dismiss'));
    await settle(tester);

    expect(find.textContaining("Can't reach"), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      "CN-4b: a network that Android found no internet on (4G with no data, a sign-in page) and a silent server says You're offline, the person's own word",
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      serverFindingProvider
          .overrideWith((ref) => Stream.value(ServerFinding.silent)),
      networkValidationProvider.overrideWithValue(_Validation(false)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.textContaining("You're offline"), findsOneWidget);
    expect(find.textContaining("Can't reach your server"), findsNothing,
        reason:
            'there is no internet: the person is offline, not cut off from one server');
    await closeApp(tester, app.db);
  });

  testWidgets(
      "CN-4b: when Android found internet and the server is silent, only the server is away: Can't reach your server.",
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      serverFindingProvider
          .overrideWith((ref) => Stream.value(ServerFinding.silent)),
      networkValidationProvider.overrideWithValue(_Validation(true)),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.text("Can't reach your server."), findsOneWidget);
    expect(find.textContaining("You're offline"), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'CN-11, O-6: an address that answers as another server is named, not hidden behind "You\'re offline"',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      serverFindingProvider
          .overrideWith((ref) => Stream.value(ServerFinding.anotherServer)),
      anotherServerAtProvider.overrideWith(
          (ref) => Stream.value(Uri.parse('http://192.168.1.10:4533'))),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(
        find.text('Another server answers at 192.168.1.10.'), findsOneWidget);
    expect(find.textContaining("You're offline"), findsNothing,
        reason: 'the phone is online: something answers, it is not the server');

    await tester.tap(find.byTooltip('Dismiss'));
    await settle(tester);

    expect(find.textContaining('Another server answers'), findsNothing,
        reason: 'said once, and put away with the cross');
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a refused certificate is said as a certificate, not as the server '
      'being away', (tester) async {
    final app = await pumpApp(tester, overrides: [
      connectionGraceProvider.overrideWithValue(Duration.zero),
      serverFindingProvider
          .overrideWith((ref) => Stream.value(ServerFinding.silent)),
      networkValidationProvider.overrideWithValue(_Validation(true)),
      certificateServerAtProvider.overrideWith((ref) => Stream.value((
            at: Uri.parse('https://music.example:4533'),
            problem: CertificateProblem.notTrusted
          ))),
      downloadedIdsProvider.overrideWith((ref) => Stream.value({'al1-t1'})),
    ]);
    await tester.pump(const Duration(milliseconds: 50));
    await settle(tester);

    expect(find.text("This server's certificate is not trusted. Ask the Host."),
        findsOneWidget);
    expect(find.text("Can't reach your server."), findsNothing,
        reason: 'the server answered: its certificate is what was refused');
    await closeApp(tester, app.db);
  });

  testWidgets('when everything works there is no strip at all', (tester) async {
    final app = await pumpApp(tester);
    await settle(tester);

    expect(find.textContaining('offline'), findsNothing);
    expect(find.textContaining('Can\'t reach'), findsNothing);
    await closeApp(tester, app.db);
  });

  group('whether the server answers', () {
    test(
        'a change announced right after the first value is not lost (the strip '
        'stayed up over a server that worked, 2026-10-18)', () async {
      // The answer arrives within milliseconds of a start from a share: before
      // the first version of the stream had subscribed to the changes.
      var reachable = false;
      final changes = StreamController<bool>.broadcast();
      final seen = <bool>[];
      final sub =
          currentThenChanges<bool>(() => reachable, changes.stream).listen(
        (value) {
          seen.add(value);
          if (seen.length == 1) {
            reachable = true;
            changes.add(true);
          }
        },
      );
      await pumpEventQueue();

      expect(seen, [false, true]);
      await sub.cancel();
      await changes.close();
    });

    test('it follows later changes and stops listening when cancelled',
        () async {
      const reachable = true;
      final changes = StreamController<bool>.broadcast();
      final seen = <bool>[];
      final sub = currentThenChanges<bool>(() => reachable, changes.stream)
          .listen(seen.add);
      await pumpEventQueue();
      changes.add(false);
      await pumpEventQueue();
      expect(seen, [true, false]);

      await sub.cancel();
      expect(changes.hasListener, isFalse);
      await changes.close();
    });
  });
}

class _Validation implements NetworkValidation {
  _Validation(this.answer);

  final bool? answer;

  @override
  Future<bool?> validated() async => answer;
}
