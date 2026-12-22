import 'dart:async';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/catalogue/cached_catalogue_client.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:encore/features/search/artist_aware_search.dart'
    show artistLookupCacheProvider;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_encore_server.dart';

/// No real network in a plain (non-widget) test: every HttpClient fails at
/// once. The fakes of this suite are Dio adapters and never touch it. Without
/// this, a test run against a change that was reverted would reach the real
/// outside catalogue, which a test must never do.
class _NoNetwork extends HttpOverrides {
  @override
  HttpClient createHttpClient(SecurityContext? context) =>
      throw StateError('a test must not open a real connection');
}

/// P2-12 / ADR-R38: the catalogue follows the server. An Encore server is asked
/// through its own routes; a plain one keeps the outside catalogue; nothing is
/// asked before the kind is known; and a switch of server or account rebuilds
/// the client with its memory, so no answer of the previous one is shown.
void main() {
  setUp(() {
    HttpOverrides.global = _NoNetwork();
  });

  tearDown(() {
    HttpOverrides.global = null;
  });

  late AppDatabase db;
  late InMemoryCredentialStore store;
  late Map<int, FakeEncoreServer> doors;
  late int firstId;
  late int secondId;

  Future<int> addServer(String name) async {
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: name,
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: const Value('{"encore":true}'),
          createdAtMs: 0,
        ));
    await store.writePassword(id, 'x');
    doors[id] = FakeEncoreServer()
      ..catalogueArtists['1'] = {
        'id': '1',
        'name': '$name artist',
        'picture': null,
        'fans': 10,
        'albumCount': 1,
      };
    return id;
  }

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    store = InMemoryCredentialStore();
    doors = {};
    firstId = await addServer('First');
    secondId = await addServer('Second');
  });

  tearDown(() async {
    await db.close();
  });

  /// The first value of an async provider, waited for in small steps (the
  /// container has no widget tree to pump).
  Future<T> valueOf<T>(
      ProviderContainer c, AsyncValue<T> Function() read) async {
    for (var i = 0; i < 500; i++) {
      final value = read();
      if (value.hasValue) return value.value as T;
      if (value.hasError) throw value.error!;
      await Future<void>.delayed(const Duration(milliseconds: 10));
    }
    fail('no value after 5 s');
  }

  /// The real providers of the catalogue chain; only the session is built here,
  /// from the database's server in use (as the app's own does), with a fake
  /// Encore server behind it.
  ProviderContainer open() {
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      credentialStoreProvider.overrideWithValue(store),
      sessionProvider.overrideWith((ref) async {
        final row = await ref.watch(activeServerProvider.future);
        if (row == null) return null;
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: row,
          password: 'x',
          dio: Dio()..httpClientAdapter = doors[row.id]!.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        return session;
      }),
    ]);
    addTearDown(container.dispose);
    // Keep the database streams alive while a test awaits their first value (as the app's shell does).
    container.listen(activeServerProvider, (_, __) {});
    container.listen(activeServerIdProvider, (_, __) {});
    return container;
  }

  test(
      'switching to another server rebuilds the catalogue client AND its memory: nothing of the first is shown or asked',
      () async {
    final c = open();
    await valueOf(c, () => c.read(sessionProvider));

    final first = c.read(catalogueClientProvider);
    expect((await first.artist('1'))?.name, 'First artist');
    expect(doors[firstId]!.catalogueCalls, ['artists/1']);
    expect(doors[secondId]!.catalogueCalls, isEmpty);

    // The switch happens through the real provider (the profile in use moves), as a person switching does.
    final rebuilt = Completer<void>();
    c.listen(sessionProvider, (_, next) {
      final session = next.value;
      if (session != null &&
          session.server.id == secondId &&
          !rebuilt.isCompleted) {
        rebuilt.complete();
      }
    });
    await c.read(switchProfileProvider)(secondId);
    await rebuilt.future.timeout(const Duration(seconds: 10));

    final second = c.read(catalogueClientProvider);
    expect(identical(first, second), isFalse,
        reason: 'the client is of one server');
    expect((await second.artist('1'))?.name, 'Second artist',
        reason: 'the answer of the first server must not be remembered');
    expect(doors[firstId]!.catalogueCalls, ['artists/1'],
        reason: 'the first server is not asked again');
    expect(doors[secondId]!.catalogueCalls, ['artists/1'],
        reason: 'the second server is asked itself');
  });

  test('the search cache of artist names is rebuilt too', () async {
    final c = open();
    await valueOf(c, () => c.read(sessionProvider));
    final first = c.read(artistLookupCacheProvider);

    final rebuilt = Completer<void>();
    c.listen(sessionProvider, (_, next) {
      final session = next.value;
      if (session != null &&
          session.server.id == secondId &&
          !rebuilt.isCompleted) {
        rebuilt.complete();
      }
    });
    await c.read(switchProfileProvider)(secondId);
    await rebuilt.future.timeout(const Duration(seconds: 10));

    expect(identical(first, c.read(artistLookupCacheProvider)), isFalse,
        reason: 'a cache of the previous server is never asked again');
  });

  test('while the kind of server is not known, nothing is asked', () async {
    final never = Completer<ServerSession?>();
    final c = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      credentialStoreProvider.overrideWithValue(store),
      sessionProvider.overrideWith((ref) => never.future),
    ]);
    addTearDown(c.dispose);

    final client = c.read(catalogueClientProvider);
    final results = await client.search('tool');

    expect(results.isEmpty, isTrue);
    expect(client, isNot(isA<CachedCatalogueClient>()),
        reason: 'no catalogue is offered before the kind is known');
    for (final door in doors.values) {
      expect(door.catalogueCalls, isEmpty,
          reason: 'no catalogue is asked before the kind is known');
    }
  });
}
