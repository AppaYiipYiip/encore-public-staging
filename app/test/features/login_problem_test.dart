import 'dart:async';
import 'dart:convert';

import 'package:crypto/crypto.dart';
import 'package:dio/dio.dart';
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/sync/sync_scheduler.dart';
import 'package:encore/features/auth/login_problem.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_http.dart';
import '../support/fake_subsonic_server.dart';
import '../support/test_app.dart';

/// P2-18 (E23): a changed password is a normal event. The person sees one state, "Sign in again", signs in with the new password,
/// and everything (library, downloads, queue) is still there. Before, the app kept showing Home with "Synced 3 d ago", a song row said
/// "the instant-play service did not accept ...", and the only way out was Sign out, which deleted every download.
void main() {
  setUpAll(loadAppFonts);

  const rejected = AuthFailure('The server did not accept your login');
  const lockSentence =
      'This account is locked. Ask the owner of this server to unlock it.';
  const lockedFailure = AuthFailure(lockSentence, locked: true);

  group('the service that replaces the password', () {
    late AppDatabase db;
    late InMemoryCredentialStore credentials;
    late FakeSubsonicServer server;
    late int serverId;
    late String acceptedPassword;

    ServerSetupService service() => ServerSetupService(
          db: db,
          credentials: credentials,
          dioFactory: () => Dio()..httpClientAdapter = server.adapter,
        );

    setUp(() async {
      db = AppDatabase(NativeDatabase.memory());
      serverId = await Seed.library(db);
      credentials = InMemoryCredentialStore();
      await credentials.writePassword(serverId, 'old-password');
      acceptedPassword = 'new-password';
      server = FakeSubsonicServer()..seed(songCount: 5, albumCount: 1);
      server.adapter
          .routes['ping'] = (request) => _tokenFor(acceptedPassword, request) ==
              request.uri.queryParameters['t']
          ? FakeResponse.json(subsonicOk({}))
          : FakeResponse.json(subsonicError(40, 'Wrong username or password'));
    });

    tearDown(() => db.close());

    Future<ServerRow> account() =>
        (db.select(db.servers)..where((s) => s.id.equals(serverId)))
            .getSingle();

    test('the new password is checked against the server and then stored',
        () async {
      final result =
          await service().replacePassword(await account(), 'new-password');

      expect(result.isOk, isTrue, reason: '${result.failureOrNull}');
      expect(await credentials.readPassword(serverId), 'new-password');
    });

    test('a wrong password is refused and the stored one is left alone',
        () async {
      final result = await service().replacePassword(await account(), 'typo');

      expect(result.failureOrNull, isA<AuthFailure>());
      expect(await credentials.readPassword(serverId), 'old-password');
    });

    test(
        'nothing the phone holds is touched: library, playlists and downloads stay',
        () async {
      final before = [
        (await db.select(db.tracks).get()).length,
        (await db.select(db.playlists).get()).length,
        (await db.select(db.albums).get()).length,
      ];

      await service().replacePassword(await account(), 'new-password');

      expect([
        (await db.select(db.tracks).get()).length,
        (await db.select(db.playlists).get()).length,
        (await db.select(db.albums).get()).length,
      ], before);
      expect((await db.select(db.servers).get()), hasLength(1),
          reason: 'the account is the same one');
    });
  });

  group('what the person sees', () {
    SyncStatus refused() => SyncStatus(
          initialSyncDone: true,
          lastSuccessAt: DateTime(2026, 10, 12),
          lastFailure: rejected,
        );

    testWidgets(
        'a quiet card on Home says to sign in again, and nothing else is deleted',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(refused())),
      ]);
      await settle(tester);

      expect(find.text('Sign in again'), findsOneWidget);
      expect(find.byKey(const Key('login-problem-banner')), findsOneWidget);
      expect((await app.db.select(app.db.tracks).get()), isNotEmpty);
      await closeApp(tester, app.db);
    });

    testWidgets('no card while the login works', (tester) async {
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
            initialSyncDone: true, lastSuccessAt: DateTime(2026, 10, 15)))),
      ]);
      await settle(tester);

      expect(find.byKey(const Key('login-problem-banner')), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'tapping the card opens the prompt; the new password is accepted and the card goes',
        (tester) async {
      final service = _FakeSetup(accept: 'new-password');
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(refused())),
        serverSetupServiceProvider.overrideWith((ref) => service),
      ]);
      await settle(tester);

      await tester.tap(find.byKey(const Key('login-problem-banner')));
      await settle(tester);
      expect(find.text('Password'), findsOneWidget);
      expect(find.text('marwa'), findsOneWidget,
          reason: 'the account is shown, not asked for again');

      await tester.enterText(
          find.byKey(const Key('sign-in-again-password')), 'typo');
      await tester.pump(); // the button enables with the typed password
      await tester.tap(find.text('Sign in'));
      await settle(tester);
      expect(find.textContaining('was not accepted'), findsOneWidget);
      expect(find.byKey(const Key('sign-in-again-password')), findsOneWidget,
          reason: 'still on the prompt');

      await tester.enterText(
          find.byKey(const Key('sign-in-again-password')), 'new-password');
      await tester.pump(); // the button enables with the typed password
      await tester.tap(find.text('Sign in'));
      await settle(tester);

      expect(find.byKey(const Key('sign-in-again-password')), findsNothing,
          reason: 'back on Home');
      expect(find.byKey(const Key('login-problem-banner')), findsNothing);
      expect(service.tried, ['typo', 'new-password']);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'CN-25: signing in again to a locked account says the server\'s sentence, word for word',
        (tester) async {
      const locked =
          'This account is locked. Ask the owner of this server to unlock it.';
      final adapter = FakeHttpAdapter(routes: {
        'ping': (_) => FakeResponse.json(subsonicError(0, locked), status: 403),
      });
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(refused())),
        serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
              db: ref.watch(databaseProvider),
              credentials: ref.watch(credentialStoreProvider),
              dioFactory: () => fakeDio(adapter),
            )),
      ]);
      await settle(tester);

      await tester.tap(find.byKey(const Key('login-problem-banner')));
      await settle(tester);
      await tester.enterText(
          find.byKey(const Key('sign-in-again-password')), 'a password');
      await tester.pump(); // the button enables with the typed password
      await tester.tap(find.text('Sign in'));
      await settle(tester);

      expect(find.text(locked), findsOneWidget);
      expect(
          find.text('That password was not accepted. Check it and try again.'),
          findsNothing);
      expect(find.byKey(const Key('sign-in-again-password')), findsOneWidget,
          reason: 'still on the prompt');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a locked account found by the sync says the server\'s sentence on Home and in the prompt, word for word',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
            initialSyncDone: true,
            lastSuccessAt: DateTime(2026, 10, 12),
            lastFailure: lockedFailure))),
      ]);
      await settle(tester);

      expect(find.textContaining(lockSentence), findsOneWidget);
      expect(
          find.textContaining(
              'Your music, downloads and playlists on this phone are kept.'),
          findsOneWidget);
      expect(find.textContaining('did not accept the saved password'),
          findsNothing,
          reason: 'the password is not the reason; the account is locked');
      expect(find.textContaining('Sign in with the new one'), findsNothing);

      await tester.tap(find.byKey(const Key('login-problem-banner')));
      await settle(tester);

      expect(find.text(lockSentence), findsOneWidget,
          reason: 'the header repeats the server, word for word');
      expect(find.textContaining('probably changed'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'an unlocked account: a sync that works takes the sentence away',
        (tester) async {
      final status = StreamController<SyncStatus>.broadcast();
      addTearDown(status.close);
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => status.stream),
      ]);
      await settle(tester);

      status.add(SyncStatus(
          initialSyncDone: true,
          lastSuccessAt: DateTime(2026, 10, 12),
          lastFailure: lockedFailure));
      await settle(tester);
      expect(find.textContaining(lockSentence), findsOneWidget);

      status.add(SyncStatus(
          initialSyncDone: true, lastSuccessAt: DateTime(2026, 10, 15, 21)));
      await settle(tester);

      expect(find.byKey(const Key('login-problem-banner')), findsNothing);
      expect(find.textContaining(lockSentence), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'locked, then a plain wrong password: the lock sentence does not stick',
        (tester) async {
      final status = StreamController<SyncStatus>.broadcast();
      addTearDown(status.close);
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => status.stream),
      ]);
      await settle(tester);

      status.add(SyncStatus(
          initialSyncDone: true,
          lastSuccessAt: DateTime(2026, 10, 12),
          lastFailure: lockedFailure));
      await settle(tester);
      expect(find.textContaining(lockSentence), findsOneWidget);

      status.add(refused());
      await settle(tester);

      expect(find.textContaining(lockSentence), findsNothing);
      expect(
          find.textContaining('Your server did not accept the saved password.'),
          findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a sign-in that THROWS says one plain sentence, keeps the password, and can be pressed again',
        (tester) async {
      final service = _FakeSetup(accept: 'new-password', throwOnce: true);
      final app = await pumpApp(tester, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => service),
      ]);
      await settle(tester);
      final container = ProviderScope.containerOf(
          tester.element(find.byType(Scaffold).first));
      container.read(loginProblemProvider.notifier).rejected(fromAction: true);
      await settle(tester);

      await tester.enterText(
          find.byKey(const Key('sign-in-again-password')), 'new-password');
      await tester.pump(); // the button enables with the typed password
      await tester.tap(find.text('Sign in'));
      await settle(tester);

      expect(find.text('Something went wrong while signing in. Try again.'),
          findsOneWidget);
      expect(find.textContaining('StateError'), findsNothing,
          reason: 'never the exception class');
      expect(find.textContaining('example.com'), findsNothing,
          reason: 'never the exception message (it can hold an address)');
      expect(find.byKey(const Key('sign-in-again-password')), findsOneWidget,
          reason: 'still on the prompt');
      expect(find.text('Sign in'), findsOneWidget,
          reason: 'the button is back');

      // What was typed is still there: pressing again needs no retyping.
      await tester.tap(find.text('Sign in'));
      await settle(tester);
      expect(service.tried, ['new-password', 'new-password']);
      expect(find.byKey(const Key('sign-in-again-password')), findsNothing,
          reason: 'the second try was accepted');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a song the person tapped that the login refused opens the prompt at once',
        (tester) async {
      final app = await pumpApp(tester);
      await settle(tester);
      final container = ProviderScope.containerOf(
          tester.element(find.byType(Scaffold).first));

      container.read(loginProblemProvider.notifier).rejected(fromAction: true);
      await settle(tester);

      expect(find.byKey(const Key('sign-in-again-password')), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a refused login found by the background sync alone does not interrupt: only the card',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => Stream.value(refused())),
      ]);
      await settle(tester);

      expect(find.byKey(const Key('sign-in-again-password')), findsNothing);
      expect(find.byKey(const Key('login-problem-banner')), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a phone the server signed out says that, not that the password changed, and a sync that still works keeps the card',
        (tester) async {
      final status = StreamController<SyncStatus>.broadcast();
      addTearDown(status.close);
      final app = await pumpApp(tester, overrides: [
        syncStatusProvider.overrideWith((ref) => status.stream),
      ]);
      await settle(tester);
      final container = ProviderScope.containerOf(
          tester.element(find.byType(Scaffold).first));

      container.read(loginProblemProvider.notifier).signedOutByServer();
      await settle(tester);
      expect(find.textContaining('This phone was signed out of Home server'),
          findsOneWidget);
      expect(find.textContaining('probably changed'), findsNothing);
      expect(find.textContaining('did not accept'), findsNothing);

      await tester.pageBack();
      await settle(tester);
      status.add(SyncStatus(
          initialSyncDone: true, lastSuccessAt: DateTime(2026, 10, 15, 21)));
      await settle(tester);

      expect(find.textContaining('This phone was signed out of your server.'),
          findsOneWidget);
      await closeApp(tester, app.db);
    });

    for (final ended in [true, false]) {
      testWidgets(
          ended
              ? 'signing in again after the server ended this phone drops the ended key'
              : 'signing in with a changed password keeps the device key: it was not ended',
          (tester) async {
        final app = await pumpApp(tester, overrides: [
          serverSetupServiceProvider
              .overrideWith((ref) => _FakeSetup(accept: 'new-password')),
        ]);
        await settle(tester);
        final container = ProviderScope.containerOf(
            tester.element(find.byType(Scaffold).first));
        final store = container.read(credentialStoreProvider);
        final key = EncoreDevice.secretKey(app.serverId);
        await store.writeSecret(key, EncoreDevice.encode('ed_saved', 'dv_9'));

        final problem = container.read(loginProblemProvider.notifier);
        ended
            ? problem.signedOutByServer()
            : problem.rejected(fromAction: true);
        await settle(tester);
        await tester.enterText(
            find.byKey(const Key('sign-in-again-password')), 'new-password');
        await tester.pump(); // the button enables with the typed password
        await tester.tap(find.text('Sign in'));
        await settle(tester);

        expect(await store.readSecret(key), ended ? isNull : isNotNull);
        expect(find.byKey(const Key('login-problem-banner')), findsNothing);
        await closeApp(tester, app.db);
      });
    }
  });
}

/// The token the client sends for [password] (Subsonic: md5(password + salt)).
String _tokenFor(String password, RecordedRequest request) {
  final salt = request.uri.queryParameters['s'] ?? '';
  return md5.convert(utf8.encode('$password$salt')).toString();
}

class _FakeSetup extends ServerSetupService {
  _FakeSetup({required this.accept, this.throwOnce = false})
      : super(
            db: AppDatabase(NativeDatabase.memory()),
            credentials: InMemoryCredentialStore());

  final String accept;

  /// The first try THROWS (a broken answer), then the service behaves.
  bool throwOnce;
  final List<String> tried = [];

  @override
  Future<Result<void>> replacePassword(
      ServerRow server, String password) async {
    tried.add(password);
    if (throwOnce) {
      throwOnce = false;
      throw StateError('https://example.com refused the login');
    }
    return password == accept
        ? const Result.ok(null)
        : const Result.err(AuthFailure('no'));
  }
}
