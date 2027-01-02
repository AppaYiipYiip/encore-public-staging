import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/share_intake.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/api/opensubsonic/models.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/people/people_join_client.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:encore/data/sync/server_identity.dart';
import 'package:encore/domain/invite_link.dart';
import 'package:encore/features/onboarding/join_screen.dart'
    show joinRetryDelaysProvider;
import 'package:encore/features/people/people_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_http.dart';
import '../support/fake_identity_probe.dart';
import '../support/test_app.dart';

/// A friend who was sent an invitation joins from inside the app (docs/39 F3):
/// "he has to open the link in the browser, make an account, then use the link
/// he got from the web page to sign in to the app. It is a bit confusing."
/// Now: paste (or open) the invitation, choose a name and a password once, and
/// be in.
void main() {
  setUpAll(loadAppFonts);

  /// No pause between the automatic tries in tests (the real app waits a few seconds).
  var retryDelays = const <Duration>[];
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    retryDelays = const <Duration>[];
  });

  String? clipboard;
  setUp(() {
    clipboard = null;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.getData') {
        return clipboard == null ? null : <String, dynamic>{'text': clipboard};
      }
      return null;
    });
  });
  tearDown(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null);
  });

  final link = findInviteLink('https://music.example/people/join/Code123')!;

  late FakeHttpAdapter adapter;
  var redeemed = 0;

  /// The people service and the music server of the reference setup, as they
  /// answered on 2026-10-17.
  FakeHttpAdapter server({
    FakeResponse? info,
    FakeResponse? redeem,
    bool musicLoginWorks = true,
    FakeResponse? musicLogin,
  }) {
    redeemed = 0;
    return adapter = FakeHttpAdapter(routes: {
      '/people/join/Code123/info': (_) =>
          info ??
          const FakeResponse.json({
            'valid': true,
            'inviter': 'owner',
            'server': 'Our music',
            'address': 'https://music.example',
            'expiresAt': 1792000000,
          }),
      '/people/join/Code123/redeem': (_) {
        redeemed++;
        return redeem ??
            const FakeResponse.json(
                {'username': 'mia', 'address': 'https://music.example'},
                status: 201);
      },
      'ping': (_) =>
          musicLogin ??
          (musicLoginWorks
              ? FakeResponse.json(subsonicOk({}))
              : FakeResponse.json(
                  subsonicError(40, 'Wrong username or password'))),
    });
  }

  /// The fake network answers on the next turn of the real event loop.
  Future<void> wait(WidgetTester tester) async {
    await tester
        .runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
    await settle(tester);
  }

  Future<AppDatabase> open(
    WidgetTester tester, {
    bool seeded = false,
    PeopleJoinClient Function()? joinClient,
    ServerSetupService Function(Ref)? setup,
    ServerIdentityProbe? probe,
  }) async {
    final app = await pumpApp(tester, seeded: seeded, overrides: [
      joinRetryDelaysProvider.overrideWithValue(retryDelays),
      peopleJoinClientProvider.overrideWith((ref) =>
          joinClient?.call() ?? PeopleJoinClient(dio: fakeDio(adapter))),
      serverSetupServiceProvider.overrideWith((ref) =>
          setup?.call(ref) ??
          ServerSetupService(
            db: ref.watch(databaseProvider),
            credentials: ref.watch(credentialStoreProvider),
            dioFactory: () => fakeDio(adapter),
          )),
      if (probe != null) serverIdentityProbeProvider.overrideWithValue(probe),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/join', extra: link);
    await wait(tester);
    return app.db;
  }

  Future<void> fill(WidgetTester tester, String name, String password) async {
    await tester.enterText(
        find.widgetWithText(TextFormField, 'Username'), name);
    await tester.enterText(
        find.widgetWithText(TextFormField, 'Password'), password);
    await tester.pump();
  }

  testWidgets(
      'an Encore invitation keeps the device the server made for this phone, '
      'so the live channel does not sign in for a second one', (tester) async {
    final encoreLink =
        findInviteLink('http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM')!;
    final store = InMemoryCredentialStore();
    adapter = FakeHttpAdapter(routes: {
      '/encore/api/v1/invites/check': (_) => const FakeResponse.json(
          {'invitedBy': 'owner', 'expiresAt': 1792000000000}),
      '/encore/api/v1/info': (_) =>
          const FakeResponse.json({'name': 'Home music', 'apiVersion': '1.0'}),
      '/encore/api/v1/auth/join': (_) => const FakeResponse.json({
            'deviceToken': 'ed_phone',
            'device': {'id': 'dv_7', 'name': 'Phone'},
            'person': {'id': 'pn_1', 'name': 'mia', 'role': 'member'},
          }, status: 201),
      'ping': (_) => FakeResponse.json(subsonicOk({})),
    });
    final app = await pumpApp(tester, seeded: false, overrides: [
      credentialStoreProvider.overrideWithValue(store),
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
            db: ref.watch(databaseProvider),
            credentials: ref.watch(credentialStoreProvider),
            dioFactory: () => fakeDio(adapter),
          )),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/join', extra: encoreLink);
    await wait(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await wait(tester);

    final servers = await app.db.select(app.db.servers).get();
    expect(servers, hasLength(1));
    final kept =
        await store.readSecret(EncoreDevice.secretKey(servers.single.id));
    expect(kept, isNotNull);
    expect(jsonDecode(kept!), {'token': 'ed_phone', 'id': 'dv_7'});
    await closeApp(tester, app.db);
  });

  testWidgets(
      'an app link to an address that does not prove the key sends neither the '
      'code nor a password', (tester) async {
    const knownId = 'mw3am46w5weex4a4fqrc3avnua';
    final appLink = findInviteLink('encore://join/ABCD-EFGH-JKLM?id=$knownId'
        '&home=http%3A%2F%2F192.168.1.50%3A4540')!;
    final sent = <Uri>[];
    adapter = FakeHttpAdapter(routes: {})
      ..fallback = (r) {
        sent.add(r.uri);
        return const FakeResponse.json({});
      };
    final app = await pumpApp(tester, seeded: false, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      serverIdentityProbeProvider.overrideWithValue(FakeIdentityProbe(
          verdict: EndpointVerdict.verified, serverId: 'a' * 26)),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/join', extra: appLink);
    await wait(tester);

    expect(find.textContaining('This is not the server that invited you'),
        findsOneWidget);
    expect(sent, isEmpty);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'an invitation opened at home while the away address cannot be reached '
      'joins through the home one, and keeps both', (tester) async {
    const knownId = 'mw3am46w5weex4a4fqrc3avnua';
    final twoWays = findInviteLink(
        'https://away.example/encore/join/ABCD-EFGH-JKLM?id=$knownId'
        '&home=http%3A%2F%2F192.168.1.50%3A4540')!;
    final asked = <String>[];
    FakeResponse at(RecordedRequest request, FakeResponse answer) {
      asked.add(request.uri.host);
      return answer;
    }

    adapter = FakeHttpAdapter(routes: {
      '/encore/api/v1/invites/check': (r) => at(
          r,
          const FakeResponse.json(
              {'invitedBy': 'owner', 'expiresAt': 1792000000000})),
      '/encore/api/v1/info': (_) =>
          const FakeResponse.json({'name': 'Home music', 'apiVersion': '1.0'}),
      '/encore/api/v1/auth/join': (r) => at(
          r,
          const FakeResponse.json({
            'deviceToken': 'ed_phone',
            'device': {'id': 'dv_7', 'name': 'Phone'},
            'person': {'id': 'pn_1', 'name': 'mia', 'role': 'member'},
          }, status: 201)),
      'ping': (_) => FakeResponse.json(subsonicOk({})),
    });
    final app = await pumpApp(tester, seeded: false, overrides: [
      credentialStoreProvider.overrideWithValue(InMemoryCredentialStore()),
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
            db: ref.watch(databaseProvider),
            credentials: ref.watch(credentialStoreProvider),
            dioFactory: () => fakeDio(adapter),
            identity: _HomeOnly(knownId),
          )),
      serverIdentityProbeProvider.overrideWithValue(_HomeOnly(knownId)),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/join', extra: twoWays);
    await wait(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await wait(tester);

    expect(asked.toSet(), {'192.168.1.50'},
        reason: 'nothing is sent to the address that did not answer');
    final servers = await app.db.select(app.db.servers).get();
    expect(servers, hasLength(1));
    expect(servers.single.endpointsJson, contains('192.168.1.50'));
    expect(servers.single.endpointsJson, contains('away.example'));
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a network that is not ready yet is tried again by itself, and the '
      'person never sees the failure', (tester) async {
    retryDelays = const [Duration.zero, Duration.zero, Duration.zero];
    var asked = 0;
    adapter = FakeHttpAdapter(routes: {
      '/people/join/Code123/info': (_) {
        asked++;
        return asked <= 2
            ? const FakeResponse.connectionError()
            : const FakeResponse.json({
                'valid': true,
                'inviter': 'owner',
                'server': 'Our music',
                'address': 'https://music.example',
                'expiresAt': 1792000000,
              });
      },
    });
    final db = await open(tester);
    await wait(tester);
    await wait(tester);

    expect(asked, 3);
    expect(find.text('Join Our music'), findsOneWidget);
    expect(find.text('This invitation did not open'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a server that stays out of reach ends on the retry screen',
      (tester) async {
    retryDelays = const [Duration.zero, Duration.zero];
    var asked = 0;
    adapter = FakeHttpAdapter(routes: {
      '/people/join/Code123/info': (_) {
        asked++;
        return const FakeResponse.connectionError();
      },
    });
    final db = await open(tester);
    await wait(tester);
    await wait(tester);

    expect(asked, 3, reason: 'the first try and the two that follow');
    expect(find.text('Try again'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets(
      'a certificate the phone does not trust is said as a certificate, '
      'not as the server being unreachable', (tester) async {
    retryDelays = const [Duration.zero, Duration.zero];
    adapter = FakeHttpAdapter(routes: {});
    final db = await open(tester, probe: _CertificateProbe());
    await wait(tester);
    await wait(tester);

    expect(find.text("This server's certificate is not trusted. Ask the Host."),
        findsOneWidget);
    expect(find.text('Cannot reach the server'), findsNothing,
        reason: 'the address answered: the certificate is what was refused');
    await closeApp(tester, db);
  });

  testWidgets('an invitation that is refused is not tried again',
      (tester) async {
    retryDelays = const [Duration.zero, Duration.zero];
    var asked = 0;
    adapter = FakeHttpAdapter(routes: {
      '/people/join/Code123/info': (_) {
        asked++;
        return const FakeResponse.json({'error': 'gone'}, status: 404);
      },
    });
    final db = await open(tester);

    expect(asked, 1);
    expect(find.text('This invitation did not open'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('says who invited the person and asks for two things only',
      (tester) async {
    server();
    final db = await open(tester);

    expect(find.text('Join Our music'), findsOneWidget);
    expect(find.textContaining('owner invited you'), findsOneWidget);
    expect(find.text('Username'), findsOneWidget);
    expect(find.text('Password'), findsOneWidget);
    expect(find.text('Server address'), findsNothing,
        reason: 'the invitation knows where the server is');
    expect(find.text('Join'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a capital letter is made small as it is typed', (tester) async {
    server();
    final db = await open(tester);

    await tester.enterText(
        find.widgetWithText(TextFormField, 'Username'), 'Mia');

    expect(find.text('mia'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a password that is too short is said before anything is sent',
      (tester) async {
    server();
    final db = await open(tester);

    await fill(tester, 'mia', 'short');
    await tester.tap(find.text('Join'));
    await settle(tester);

    expect(find.text('Choose a password of at least 8 characters.'),
        findsOneWidget);
    expect(redeemed, 0, reason: 'the invitation is not used up');
    await closeApp(tester, db);
  });

  testWidgets('joining makes the account and signs the person in, once',
      (tester) async {
    server();
    final db = await open(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await tester.runAsync(() => Future<void>.delayed(
        const Duration(milliseconds: 50))); // the fake network answers
    await settle(tester);

    expect(redeemed, 1);
    final made = adapter.requests.firstWhere((r) => r.method == 'POST');
    expect(jsonDecode(made.body),
        {'username': 'mia', 'password': 'a long password'});
    expect(await db.select(db.servers).get(), hasLength(1),
        reason: 'signed in: the server is saved');
    expect(find.text('Join Our music'), findsNothing,
        reason: 'and the person is past the sign-in screens');
    expect(adapter.requests.any((r) => r.apiMethod == 'ping'), isTrue,
        reason: 'the music server accepted the new login');
    await closeApp(tester, db);
  });

  testWidgets(
      'CN-25: a locked account met while signing in after joining says the server\'s sentence',
      (tester) async {
    const locked =
        'This account is locked. Ask the owner of this server to unlock it.';
    server(
        musicLogin: FakeResponse.json(subsonicError(0, locked), status: 403));
    final db = await open(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await tester.runAsync(() => Future<void>.delayed(
        const Duration(milliseconds: 50))); // the fake network answers
    await settle(tester);

    expect(find.text(locked), findsOneWidget);
    expect(find.textContaining('signing in did not work'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets(
      'a name that is taken is said in the server\'s words, and the '
      'person tries another', (tester) async {
    server(
        redeem: const FakeResponse.json(
            {'error': 'Somebody on this server already has that name.'},
            status: 400));
    final db = await open(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await tester
        .runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
    await settle(tester);

    expect(find.text('Somebody on this server already has that name.'),
        findsOneWidget);
    expect(find.text('Join'), findsOneWidget, reason: 'can be pressed again');
    expect(find.text('mia'), findsOneWidget, reason: 'what was typed is kept');
    await closeApp(tester, db);
  });

  testWidgets(
      'making the account THROWS: the form comes back with one plain sentence '
      'and what was typed is kept', (tester) async {
    server();
    final db = await open(tester, joinClient: () => _ThrowingJoinClient());

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await settle(tester);

    expect(find.text('Something went wrong while joining. Try again.'),
        findsOneWidget);
    expect(find.textContaining('StateError'), findsNothing,
        reason: 'never the exception class');
    expect(find.textContaining('example.com'), findsNothing,
        reason: 'never the exception message (it can hold an address)');
    expect(find.text('Join'), findsOneWidget, reason: 'can be pressed again');
    expect(find.text('mia'), findsOneWidget, reason: 'what was typed is kept');
    await closeApp(tester, db);
  });

  testWidgets(
      'signing in after the account is made THROWS: the form comes back with '
      'one plain sentence', (tester) async {
    server();
    final db = await open(
      tester,
      setup: (ref) => _ThrowingSetup(
        db: ref.watch(databaseProvider),
        credentials: ref.watch(credentialStoreProvider),
        throwOnCheck: true,
      ),
    );

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await settle(tester);

    expect(find.text('Something went wrong while joining. Try again.'),
        findsOneWidget);
    expect(find.textContaining('StateError'), findsNothing);
    expect(find.text('Join'), findsOneWidget, reason: 'can be pressed again');
    await closeApp(tester, db);
  });

  testWidgets(
      'keeping the account THROWS: the form comes back with one plain '
      'sentence', (tester) async {
    server();
    final db = await open(
      tester,
      setup: (ref) => _ThrowingSetup(
        db: ref.watch(databaseProvider),
        credentials: ref.watch(credentialStoreProvider),
        throwOnSave: true,
      ),
    );

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await settle(tester);

    expect(find.text('Something went wrong while joining. Try again.'),
        findsOneWidget);
    expect(find.text('Join'), findsOneWidget, reason: 'can be pressed again');
    await closeApp(tester, db);
  });

  testWidgets(
      'the invitation look THROWS: no spinner for ever, the way on is shown',
      (tester) async {
    server();
    final db = await open(tester, probe: _ThrowingProbe());

    expect(find.text('This invitation did not open'), findsOneWidget);
    expect(find.text('Something went wrong. Try again.'), findsOneWidget);
    expect(find.text('I already have an account'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets(
      'a change to the server already saved does not throw the person out of the join form',
      (tester) async {
    server();
    // A phone that already has somebody on it (a shared tablet): the join page
    // adds a person, and its saved server can change under the form.
    final db = await open(tester, seeded: true);
    await fill(tester, 'mia', 'a long password');
    expect(find.text('Join Our music'), findsOneWidget);

    // Something writes the saved server while the form is open (its last use, a sync).
    await (db.update(db.servers))
        .write(const ServersCompanion(lastUsedAtMs: Value(1)));
    await settle(tester);

    expect(find.text('Join Our music'), findsOneWidget,
        reason:
            'a refresh must not lose the invitation the page was opened with');
    expect(find.text('mia'), findsOneWidget, reason: 'what was typed stays');
    await closeApp(tester, db);
  });

  testWidgets(
      'somebody already signed in joins a second server: the page stays through a change to their saved server, and the join '
      'ends at home with both', (tester) async {
    // The page is PUSHED here (app.dart), not gone to: a refresh then rebuilds it from what the router wrote down.
    final encoreLink =
        findInviteLink('http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM')!;
    adapter = _encoreServer();
    final app = await pumpApp(tester, seeded: true, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
            db: ref.watch(databaseProvider),
            credentials: ref.watch(credentialStoreProvider),
            dioFactory: () => fakeDio(adapter),
          )),
    ]);
    final router = GoRouter.of(tester.element(find.byType(Scaffold).first));
    unawaited(router.push<void>('/join', extra: encoreLink));
    await wait(tester);
    await fill(tester, 'mia', 'a long password');

    await (app.db.update(app.db.servers))
        .write(const ServersCompanion(lastUsedAtMs: Value(1)));
    await wait(tester);
    expect(tester.takeException(), isNull);
    expect(find.text('Join Home music'), findsOneWidget);
    expect(find.text('mia'), findsOneWidget, reason: 'what was typed stays');

    await tester.tap(find.text('Join'));
    await wait(tester);
    expect(tester.takeException(), isNull);
    expect(find.text('Join Home music'), findsNothing);
    expect(await app.db.select(app.db.servers).get(), hasLength(2));
    await closeApp(tester, app.db);
  });

  testWidgets(
      'a retry after the account was made finishes the sign-in: the invitation is not used again and no second server is saved',
      (tester) async {
    final encoreLink =
        findInviteLink('http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM')!;
    var redeemed = 0;
    adapter = _encoreServer(onJoin: () => redeemed++);
    final store = _FailsOnceOnDeviceKey();
    final app = await pumpApp(tester, seeded: false, overrides: [
      credentialStoreProvider.overrideWithValue(store),
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
            db: ref.watch(databaseProvider),
            credentials: ref.watch(credentialStoreProvider),
            dioFactory: () => fakeDio(adapter),
          )),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/join', extra: encoreLink);
    await wait(tester);

    await fill(tester, 'mia', 'a long password');
    await tester.tap(find.text('Join'));
    await wait(tester);
    expect(find.text('Something went wrong while joining. Try again.'),
        findsOneWidget);

    // The account exists now: its name and password can no longer be edited, because an edit would be ignored.
    for (final field in tester.widgetList<TextField>(find.byType(TextField))) {
      expect(field.enabled, isFalse);
    }

    // The person presses Join again, as the sentence asks.
    await tester.tap(find.text('Join'));
    await wait(tester);

    expect(redeemed, 1,
        reason: 'the account exists: the invitation is not used again');
    final servers = await app.db.select(app.db.servers).get();
    expect(servers, hasLength(1), reason: 'one saved server, not two');
    final kept =
        await store.readSecret(EncoreDevice.secretKey(servers.single.id));
    expect(jsonDecode(kept!), {'token': 'ed_phone', 'id': 'dv_7'});
    await closeApp(tester, app.db);
  });

  testWidgets(
      'an invitation that is used up says so and offers the usual '
      'sign-in', (tester) async {
    server(info: const FakeResponse.json({'valid': false}, status: 404));
    final db = await open(tester);

    expect(find.textContaining('not valid any more'), findsOneWidget);
    expect(find.text('Join'), findsNothing);
    expect(find.text('I already have an account'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('without a network it says so and can try again', (tester) async {
    server(info: const FakeResponse.connectionError());
    final db = await open(tester);

    expect(find.textContaining("Can't reach music.example"), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('pasting the message on the first screen opens the invitation',
      (tester) async {
    server();
    final app = await pumpApp(tester, seeded: false, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
    ]);
    clipboard = 'Come and listen with me! '
        'https://music.example/people/join/Code123 See you there';

    await tester.tap(find.text('Got a setup link? Paste it'));
    await wait(tester);

    expect(find.text('Join Our music'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets('a link opened or shared from a message opens the invitation',
      (tester) async {
    server();
    final app = await pumpApp(tester, seeded: false, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      sharedTextProvider.overrideWith((ref) => Stream.value(SharedText(
          'Come and listen with me! https://music.example/people/join/Code123'))),
    ]);
    await wait(tester);

    expect(find.text('Join Our music'), findsOneWidget,
        reason: 'no pasting, no browser: the app opened on the invitation');
    await closeApp(tester, app.db);
  });

  testWidgets('the same link opened a second time opens it a second time',
      (tester) async {
    // Seen on a real phone (2026-10-17): the invitation opened from a message,
    // the person went back, tapped the link again and nothing happened.
    server();
    final shared = StreamController<SharedText>.broadcast();
    addTearDown(shared.close);
    final app = await pumpApp(tester, seeded: false, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      sharedTextProvider.overrideWith((ref) => shared.stream),
    ]);
    const text = 'https://music.example/people/join/Code123';

    shared.add(SharedText(text));
    await wait(tester);
    expect(find.text('Join Our music'), findsOneWidget);
    await tester.tap(find.text('I already have an account'));
    await wait(tester);
    expect(find.text('Join Our music'), findsNothing);

    shared.add(SharedText(text));
    await wait(tester);

    expect(find.text('Join Our music'), findsOneWidget);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'an invitation to the server the phone already has an account on is '
      'told so, and nothing is imported', (tester) async {
    server();
    final app = await pumpApp(tester, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      // The seeded phone is signed in on http://192.168.1.10:4533.
      sharedTextProvider.overrideWith((ref) => Stream.value(
          SharedText('http://192.168.1.10:4533/people/join/Code123'))),
    ]);
    await wait(tester);

    expect(find.textContaining('That is an invitation to join this server'),
        findsOneWidget);
    expect(find.text('Join Our music'), findsNothing);
    expect(find.text('Import music'), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'an invitation to ANOTHER server opens on a phone that already has an '
      'account elsewhere (found tapping a link on a phone signed in on '
      'another server)', (tester) async {
    server();
    final app = await pumpApp(tester, overrides: [
      peopleJoinClientProvider
          .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
      sharedTextProvider.overrideWith((ref) => Stream.value(
          SharedText('https://music.example/people/join/Code123'))),
    ]);
    await wait(tester);

    expect(find.text('Join Our music'), findsOneWidget,
        reason: 'the account here is on a different server: join this one too');
    expect(find.textContaining('That is an invitation to join this server'),
        findsNothing,
        reason: 'not told "you have an account here": there is none here');
    await closeApp(tester, app.db);
  });

  group('an invitation that names the key of the server', () {
    const knownId = 'mw3am46w5weex4a4fqrc3avnua';

    FakeHttpAdapter encoreServer() => adapter = FakeHttpAdapter(routes: {
          '/encore/api/v1/invites/check': (_) => const FakeResponse.json(
              {'invitedBy': 'owner', 'expiresAt': 1792000000000}),
          '/encore/api/v1/info': (_) => const FakeResponse.json(
              {'name': 'Home music', 'apiVersion': '1.0'}),
          '/encore/api/v1/auth/join': (_) => const FakeResponse.json({
                'deviceToken': 'ed_phone',
                'device': {'id': 'dv_7', 'name': 'Phone'},
                'person': {'id': 'pn_1', 'name': 'mia', 'role': 'member'},
              }, status: 201),
          'ping': (_) => FakeResponse.json(subsonicOk({})),
        });

    Future<AppDatabase> joinWith(WidgetTester tester, InviteLink invitation,
        FakeIdentityProbe probe) async {
      final app = await pumpApp(tester, seeded: false, overrides: [
        joinRetryDelaysProvider.overrideWithValue(const <Duration>[]),
        serverIdentityProbeProvider.overrideWithValue(probe),
        peopleJoinClientProvider
            .overrideWith((ref) => PeopleJoinClient(dio: fakeDio(adapter))),
        serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
              db: ref.watch(databaseProvider),
              credentials: ref.watch(credentialStoreProvider),
              dioFactory: () => fakeDio(adapter),
              identity: probe,
            )),
      ]);
      final element = tester.element(find.byType(Scaffold).first);
      GoRouter.of(element).go('/join', extra: invitation);
      await wait(tester);
      return app.db;
    }

    testWidgets(
        'is joined once the server proves that key, and the key is kept',
        (tester) async {
      encoreServer();
      final probe = FakeIdentityProbe(
          verdict: EndpointVerdict.verified, serverId: knownId);
      final invitation = findInviteLink(
          'http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM?id=$knownId')!;
      expect(invitation.serverId, knownId);

      final db = await joinWith(tester, invitation, probe);
      await fill(tester, 'mia', 'a long password');
      await tester.tap(find.text('Join'));
      await wait(tester);

      expect(probe.asked.first.expectedId, knownId,
          reason: 'the server is asked for this key before anything else');
      final servers = await db.select(db.servers).get();
      expect(servers, hasLength(1));
      expect((jsonDecode(servers.single.capabilitiesJson) as Map)['serverId'],
          knownId);
      await closeApp(tester, db);
    });

    testWidgets(
        'is not joined by an address that does not prove it: nothing, not even the question about the invitation, is sent',
        (tester) async {
      encoreServer();
      final probe = FakeIdentityProbe(
          verdict: EndpointVerdict.verified, serverId: 'a' * 26);
      final invitation = findInviteLink(
          'http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM?id=$knownId')!;

      final db = await joinWith(tester, invitation, probe);

      expect(find.textContaining('not the server that invited you'),
          findsOneWidget);
      expect(adapter.requests, isEmpty,
          reason: 'no invitation check, no account, no password went out');
      expect(await db.select(db.servers).get(), isEmpty);
      await closeApp(tester, db);
    });

    testWidgets('is not joined by a server that says it has no key',
        (tester) async {
      encoreServer();
      final probe = FakeIdentityProbe(verdict: EndpointVerdict.legacy);
      final invitation = findInviteLink(
          'http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM?id=$knownId')!;

      final db = await joinWith(tester, invitation, probe);

      expect(find.textContaining('not the server that invited you'),
          findsOneWidget);
      expect(adapter.requests, isEmpty);
      await closeApp(tester, db);
    });

    testWidgets(
        'an older link with no key still works, and the phone keeps the key the server proves',
        (tester) async {
      encoreServer();
      final probe = FakeIdentityProbe(
          verdict: EndpointVerdict.verified, serverId: knownId);
      final invitation = findInviteLink(
          'http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM')!;
      expect(invitation.serverId, isNull);

      final db = await joinWith(tester, invitation, probe);
      await fill(tester, 'mia', 'a long password');
      await tester.tap(find.text('Join'));
      await wait(tester);

      final servers = await db.select(db.servers).get();
      expect(servers, hasLength(1));
      expect((jsonDecode(servers.single.capabilitiesJson) as Map)['serverId'],
          knownId);
      await closeApp(tester, db);
    });

    testWidgets('a server that cannot be reached ends on the retry screen',
        (tester) async {
      encoreServer();
      final probe = FakeIdentityProbe(verdict: EndpointVerdict.unreachable);
      final invitation = findInviteLink(
          'http://192.168.1.50:4540/encore/join/ABCD-EFGH-JKLM?id=$knownId')!;

      final db = await joinWith(tester, invitation, probe);

      expect(find.text('This invitation did not open'), findsOneWidget);
      expect(adapter.requests, isEmpty);
      await closeApp(tester, db);
    });
  });
}

/// An Encore server that takes the invitation of [_encoreServer]'s link and makes `mia` with a device for this phone.
FakeHttpAdapter _encoreServer({void Function()? onJoin}) =>
    FakeHttpAdapter(routes: {
      '/encore/api/v1/invites/check': (_) => const FakeResponse.json(
          {'invitedBy': 'owner', 'expiresAt': 1792000000000}),
      '/encore/api/v1/info': (_) =>
          const FakeResponse.json({'name': 'Home music', 'apiVersion': '1.0'}),
      '/encore/api/v1/auth/join': (_) {
        onJoin?.call();
        return const FakeResponse.json({
          'deviceToken': 'ed_phone',
          'device': {'id': 'dv_7', 'name': 'Phone'},
          'person': {'id': 'pn_1', 'name': 'mia', 'role': 'member'},
        }, status: 201);
      },
      'ping': (_) => FakeResponse.json(subsonicOk({})),
    });

/// A people service whose redeem step THROWS (a broken answer, a bug), not one
/// that returns Err: the form must still come back.
class _ThrowingJoinClient extends PeopleJoinClient {
  @override
  Future<Result<InvitationInfo>> info(InviteLink link) async =>
      Result.ok(const InvitationInfo(
        inviter: 'owner',
        serverName: 'Our music',
        address: null,
      ));

  @override
  Future<Result<JoinedAccount>> redeem(
    InviteLink link, {
    required String username,
    required String password,
  }) async =>
      throw StateError('https://example.com/people/join refused the login');
}

/// The setup service with one step that THROWS: the check, or the saving.
class _ThrowingSetup extends ServerSetupService {
  _ThrowingSetup({
    required super.db,
    required super.credentials,
    this.throwOnCheck = false,
    this.throwOnSave = false,
  });

  final bool throwOnCheck;
  final bool throwOnSave;

  @override
  Future<Result<ServerCheckReport>> check({
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    void Function(String step)? onStep,
    String? expectedId,
  }) async {
    if (throwOnCheck) {
      throw StateError('https://example.com refused the login');
    }
    return Result.ok(ServerCheckReport(
      ping: const SsPing(apiVersion: '1.16.1'),
      reachableEndpoints: endpoints,
    ));
  }

  @override
  Future<int> save({
    required String name,
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    SsPing? ping,
    String? serverId,
    String? deviceToken,
    String? deviceId,
  }) async {
    if (throwOnSave) throw StateError('https://example.com could not write');
    return 1;
  }
}

/// An identity probe that THROWS instead of answering "unreachable".
class _ThrowingProbe extends ServerIdentityProbe {
  @override
  Future<EndpointProof> check(Uri base, {String? expectedId}) async =>
      throw StateError('the answer was not a server at all');
}

/// An address that refuses with a certificate, in the shape dart:io really
/// gives it: a DioException of type `unknown` with the HandshakeException
/// inside.
class _CertificateProbe extends FakeIdentityProbe {
  @override
  Future<EndpointProof> check(Uri base, {String? expectedId}) async =>
      EndpointProof(EndpointVerdict.unreachable,
          certificate: DioException(
              requestOptions: RequestOptions(path: base.path),
              type: DioExceptionType.unknown,
              error: HandshakeException('Handshake error in client (OS Error: '
                  'CERTIFICATE_VERIFY_FAILED: self signed certificate'
                  '(handshake.cc:320))')));
}

/// A key store that refuses the first device key it is asked to keep (a full disk for a moment): the account was made and the server
/// saved, but the device the server made for this phone is not kept yet.
class _FailsOnceOnDeviceKey extends InMemoryCredentialStore {
  bool failed = false;

  @override
  Future<void> writeSecret(String key, String value) async {
    if (!failed && key.startsWith('encore.device.')) {
      failed = true;
      throw StateError('the device key could not be kept');
    }
    await super.writeSecret(key, value);
  }
}

/// The home address proves the key; the away one does not answer.
class _HomeOnly extends ServerIdentityProbe {
  _HomeOnly(this.key);

  final String key;

  @override
  Future<EndpointProof> check(Uri base, {String? expectedId}) async =>
      base.host == '192.168.1.50'
          ? EndpointProof(EndpointVerdict.verified, serverId: key)
          : const EndpointProof(EndpointVerdict.unreachable);
}
