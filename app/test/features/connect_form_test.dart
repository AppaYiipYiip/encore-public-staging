import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/api/opensubsonic/models.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_http.dart';
import '../support/test_app.dart';

/// The typed form of the first screen ("I already have an account", `docs/31` CN-30 and CN-31, `docs/32` JN-2 and JN-9): an address, a
/// username and a password, asked of the server by [ServerSetupService.check], and what the person is told when it does not work.
void main() {
  setUpAll(() async {
    // The fake service below owns a database besides the app's own.
    driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
    await loadAppFonts();
  });
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<void> fill(
    WidgetTester tester, {
    String address = '192.168.1.10:4533',
    String username = 'ana',
    String password = 'a-test-password',
  }) async {
    Future<void> type(String label, String text) async {
      if (text.isEmpty) return;
      await tester.enterText(find.widgetWithText(TextFormField, label), text);
    }

    await type('Server address', address);
    await type('Username', username);
    await type('Password', password);
  }

  _TypedFormSetup setupAnswering(Result<ServerCheckReport> answer) {
    final db = AppDatabase(NativeDatabase.memory());
    addTearDown(db.close);
    return _TypedFormSetup(answer, db);
  }

  _TypedFormSetup setupThrowing({
    Object? onCheck,
    Object? onSave,
    Result<ServerCheckReport> answer = const Result.err(AuthFailure('unused')),
  }) {
    final db = AppDatabase(NativeDatabase.memory());
    addTearDown(db.close);
    return _TypedFormSetup(answer, db,
        throwOnCheck: onCheck, throwOnSave: onSave);
  }

  Future<void> connect(WidgetTester tester) async {
    await tester.tap(find.text('Connect'));
    await settle(tester);
  }

  group('the typed form', () {
    testWidgets(
        'CN-30: the server is there but the login is not accepted: it says so, and nothing is saved',
        (tester) async {
      final setup = setupAnswering(const Result.err(AuthFailure('refused')));
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(
          find.text('The server is there, but the username or password was '
              'not accepted.'),
          findsOneWidget);
      expect(setup.checks, hasLength(1));
      expect(setup.saved, isEmpty);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'CN-25: a locked account is told the server\'s sentence, word for word',
        (tester) async {
      const locked =
          'This account is locked. Ask the owner of this server to unlock it.';
      final adapter = FakeHttpAdapter(routes: {
        'ping': (_) => FakeResponse.json(subsonicError(0, locked), status: 403),
      });
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => ServerSetupService(
              db: ref.watch(databaseProvider),
              credentials: ref.watch(credentialStoreProvider),
              dioFactory: () => fakeDio(adapter),
            )),
      ]);

      await fill(tester);
      await connect(tester);

      expect(find.text(locked), findsOneWidget);
      expect(
          find.text('The server is there, but the username or password was '
              'not accepted.'),
          findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'CN-31: no address answers: it names the address that was typed and asks about the network',
        (tester) async {
      final setup = setupAnswering(const Result.err(NetworkFailure('down')));
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester, address: '192.168.1.77:4533');
      await connect(tester);

      expect(
          find.text("Can't reach 192.168.1.77. Check the address, that the "
              "server is switched on, and that this phone's network can "
              'reach it.'),
          findsOneWidget);
      expect(setup.saved, isEmpty);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'JN-2: an address, a username and a password are checked together, and a server that answers is saved with them',
        (tester) async {
      final setup = setupAnswering(Result.ok(ServerCheckReport(
        ping: const SsPing(apiVersion: '1.16.1', type: 'navidrome'),
        reachableEndpoints: [
          ServerEndpoint(
              label: 'Home', url: Uri.parse('http://192.168.1.10:4533')),
        ],
      )));
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(setup.checks, hasLength(1));
      expect(setup.checks.single.username, 'ana');
      expect(setup.checks.single.password, 'a-test-password');
      expect(setup.checks.single.urls, ['http://192.168.1.10:4533']);
      expect(setup.saved, hasLength(1),
          reason: 'the account is kept once the server has answered');
      expect(setup.saved.single.username, 'ana');
      expect(setup.saved.single.urls, ['http://192.168.1.10:4533']);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'F-16: the name the server reports is the one saved, not "My music server"',
        (tester) async {
      final setup = setupAnswering(Result.ok(ServerCheckReport(
        ping: const SsPing(apiVersion: '1.16.1', type: 'navidrome'),
        reachableEndpoints: [
          ServerEndpoint(
              label: 'Home', url: Uri.parse('http://192.168.1.10:4533')),
        ],
        serverName: 'Maple Street',
      )));
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(setup.saved.single.name, 'Maple Street',
          reason: 'the name the server gave itself, not a made-up one');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'JN-9: an address alone joins nothing: the username and the password are asked for, and the server is not asked anything',
        (tester) async {
      final setup = setupAnswering(const Result.err(AuthFailure('refused')));
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester, username: '', password: '');
      await connect(tester);

      expect(find.text('Enter your username'), findsOneWidget);
      expect(find.text('Enter your password'), findsOneWidget);
      expect(setup.checks, isEmpty,
          reason: 'nothing is sent to an address on its own');
      expect(setup.saved, isEmpty);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a check that THROWS comes back to the form, keeps what was typed and says one plain sentence',
        (tester) async {
      final setup = setupThrowing(
        onCheck:
            StateError('http://192.168.1.10:4533 refused the login of ana'),
      );
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(find.text('Something went wrong while connecting. Try again.'),
          findsOneWidget);
      expect(find.textContaining('StateError'), findsNothing,
          reason: 'never the exception class');
      expect(find.textContaining('refused the login'), findsNothing,
          reason: 'never the exception message (it can hold an address)');
      expect(find.text('Connect'), findsOneWidget,
          reason: 'the form can be used again');

      await connect(tester);
      expect(setup.checks, hasLength(2));
      expect(setup.checks.last.username, 'ana',
          reason: 'what was typed is still there');
      expect(setup.checks.last.password, 'a-test-password');
      expect(setup.checks.last.urls, ['http://192.168.1.10:4533']);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a save that THROWS comes back to the form, keeps what was typed and says one plain sentence',
        (tester) async {
      final setup = setupThrowing(
        onSave: StateError('the database refused'),
        answer: Result.ok(ServerCheckReport(
          ping: const SsPing(apiVersion: '1.16.1', type: 'navidrome'),
          reachableEndpoints: [
            ServerEndpoint(
                label: 'Home', url: Uri.parse('http://192.168.1.10:4533')),
          ],
        )),
      );
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(setup.saved, hasLength(1));
      expect(find.text('Something went wrong while connecting. Try again.'),
          findsOneWidget);
      expect(find.textContaining('StateError'), findsNothing);
      expect(find.text('Connect'), findsOneWidget,
          reason: 'the form can be used again');

      await connect(tester);
      expect(setup.checks, hasLength(2));
      expect(setup.checks.last.username, 'ana',
          reason: 'what was typed is still there');
      expect(setup.checks.last.password, 'a-test-password');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a save that fails after the server row was written leaves no half-saved server, so the next try makes one',
        (tester) async {
      final db = AppDatabase(NativeDatabase.memory());
      addTearDown(db.close);
      final setup = _RealSaveSetup(db: db, credentials: _FailsOnceOnPassword());
      final app = await pumpApp(tester, seeded: false, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);

      await fill(tester);
      await connect(tester);

      expect(await db.select(db.servers).get(), isEmpty,
          reason: 'a row without its password could never sign in');
      expect(find.text('Something went wrong while connecting. Try again.'),
          findsOneWidget);
      expect(find.text('Connect'), findsOneWidget,
          reason: 'the form can be used again');

      await connect(tester);
      expect(await db.select(db.servers).get(), hasLength(1),
          reason: 'the retry saved one server, not a second beside a half one');
      await closeApp(tester, app.db);
    });
  });
}

/// A setup service whose saving is the real one (the row, then the password), over a store that refuses the first password.
class _RealSaveSetup extends ServerSetupService {
  _RealSaveSetup({required super.db, required super.credentials});

  @override
  Future<Result<ServerCheckReport>> check({
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    void Function(String step)? onStep,
    String? expectedId,
  }) async =>
      Result.ok(ServerCheckReport(
        ping: const SsPing(apiVersion: '1.16.1'),
        reachableEndpoints: endpoints,
      ));
}

/// A store that refuses the first password it is asked to keep (a full disk for a moment).
class _FailsOnceOnPassword extends InMemoryCredentialStore {
  bool failed = false;

  @override
  Future<void> writePassword(int serverId, String password) async {
    if (!failed) {
      failed = true;
      throw StateError('the password could not be kept');
    }
    await super.writePassword(serverId, password);
  }
}

/// A setup service whose answer to "Test & continue" the test chooses; it records what the form asked and what it kept. A step can also
/// THROW (a broken network, a database that refuses): the form must come back from that too.
class _TypedFormSetup extends ServerSetupService {
  _TypedFormSetup(this.answer, AppDatabase db,
      {this.throwOnCheck, this.throwOnSave})
      : super(db: db, credentials: InMemoryCredentialStore());

  final Result<ServerCheckReport> answer;
  final Object? throwOnCheck;
  final Object? throwOnSave;
  final List<({List<String> urls, String username, String password})> checks =
      [];
  final List<
          ({List<String> urls, String username, String password, String name})>
      saved = [];

  @override
  Future<Result<ServerCheckReport>> check({
    required List<ServerEndpoint> endpoints,
    required String username,
    required String password,
    void Function(String step)? onStep,
    String? expectedId,
  }) async {
    checks.add((
      urls: [for (final e in endpoints) e.url.toString()],
      username: username,
      password: password,
    ));
    if (throwOnCheck != null) throw throwOnCheck!;
    return answer;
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
    saved.add((
      urls: [for (final e in endpoints) e.url.toString()],
      username: username,
      password: password,
      name: name,
    ));
    if (throwOnSave != null) throw throwOnSave!;
    return 1;
  }
}
