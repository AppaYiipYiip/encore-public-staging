import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/background_sync.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/alerts/alerts_service.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:encore/features/requests/request_providers.dart'
    show kPortalPasswordKey;
import 'package:encore/features/settings/settings_controller.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_catalogue.dart';
import '../support/fake_encore_server.dart';
import '../support/fake_http.dart';
import '../support/fake_subsonic_server.dart';

/// One address, two servers behind it: the music server's `/rest/...` and the
/// Encore server's `/encore/...` (as the app meets them).
class _OneDoor implements HttpClientAdapter {
  _OneDoor(this.music, this.encore);

  final FakeSubsonicServer music;
  final FakeEncoreServer encore;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) {
    if (options.uri.path.startsWith('/encore/')) {
      return encore.adapter.fetch(options, requestStream, cancelFuture);
    }
    return music.adapter.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) {}
}

/// Nothing is put in the phone's shade in a test.
class _NoNotifications implements AlertSink {
  @override
  Future<void> show(AlertNotification notification) async {}
}

/// What would have been put in the shade.
class _RecordingNotifications implements AlertSink {
  final List<AlertNotification> shown = [];

  @override
  Future<void> show(AlertNotification notification) async =>
      shown.add(notification);
}

class _RecordingScheduler implements BackgroundSyncScheduler {
  final List<int> applied = [];

  @override
  Future<void> apply({required int hours}) async => applied.add(hours);

  int runs = 0;

  @override
  Future<void> runOnceNow() async => runs++;
}

void main() {
  group('runBackgroundSync', () {
    late Directory dir;
    late File file;
    late FakeSubsonicServer server;
    late InMemoryCredentialStore credentials;
    late FakeClock clock;

    AppDatabase open() => AppDatabase(NativeDatabase(file));

    setUp(() {
      dir = Directory.systemTemp.createTempSync('encore_bg_');
      file = File('${dir.path}/encore.sqlite');
      server = FakeSubsonicServer()..seed(songCount: 12, albumCount: 2);
      credentials = InMemoryCredentialStore();
      clock = FakeClock(DateTime.utc(2026, 10, 15, 3));
    });

    tearDown(() {
      try {
        if (dir.existsSync()) dir.deleteSync(recursive: true);
      } on FileSystemException {
        // Windows keeps the sqlite file locked a moment longer; the temp
        // directory is cleaned by the OS later.
      }
    });

    Future<int> addServer(
        {String endpoints = '[{"label":"Home","url":"http://fake:4533"}]',
        String capabilities = '{}',
        int lastUsedAtMs = 0}) async {
      final db = open();
      final id = await db.into(db.servers).insert(ServersCompanion.insert(
            name: 'Home',
            username: 'u',
            endpointsJson: endpoints,
            capabilitiesJson: Value(capabilities),
            createdAtMs: 0,
            lastUsedAtMs: Value(lastUsedAtMs),
          ));
      await db.close();
      return id;
    }

    Future<bool> run() => runBackgroundSync(
          openDatabase: open,
          credentials: credentials,
          clock: clock,
          dio: fakeDio(server.adapter),
        );

    test('nothing configured: done, no network', () async {
      expect(await run(), isTrue);
      expect(server.adapter.requests, isEmpty);
    });

    test('a server without a stored password is left alone', () async {
      await addServer();
      expect(await run(), isTrue);
      expect(server.adapter.requests, isEmpty);
    });

    test('syncs the library and closes the database', () async {
      final id = await addServer();
      await credentials.writePassword(id, 'secret');

      expect(await run(), isTrue);

      final db = open();
      expect(await db.select(db.tracks).get(), hasLength(12));
      final state = SyncStateStore(db, id);
      expect(await state.get(SyncStateStore.lastBackgroundResult), 'ok');
      expect(await state.getInt(SyncStateStore.lastBackgroundRunAtMs),
          clock.now().millisecondsSinceEpoch);
      await db.close();
    });

    test('delivers edits that were queued while the app was closed', () async {
      final id = await addServer();
      await credentials.writePassword(id, 'secret');
      server.adapter.routes['star'] = (_) => FakeResponse.json(subsonicOk({}));
      final seed = open();
      await seed.into(seed.outbox).insert(OutboxCompanion.insert(
            serverId: id,
            kind: 'star',
            payloadJson: '{"songIds":["s1"]}',
            createdAtMs: 0,
          ));
      await seed.close();

      expect(await run(), isTrue);

      expect(server.adapter.count('star'), 1);
      final db = open();
      expect(await db.select(db.outbox).get(), isEmpty);
      await db.close();
    });

    test(
        'the profile in use is the one the background pass delivers for (CF-38, G-5)',
        () async {
      // Two people share the phone. The second used it last, so the second is
      // the profile in use (the same rule the app's session reads), and its
      // waiting edit is the one the pass must deliver.
      final first = await addServer();
      await credentials.writePassword(first, 'secret');
      final second = await addServer(lastUsedAtMs: 1000);
      await credentials.writePassword(second, 'secret');
      server.adapter.routes['star'] = (_) => FakeResponse.json(subsonicOk({}));
      final seed = open();
      for (final (id, name) in [(first, 'a1'), (second, 'b1')]) {
        await seed.into(seed.tracks).insert(TracksCompanion.insert(
            serverId: id, id: name, title: 'Song $name'));
        await seed.into(seed.outbox).insert(OutboxCompanion.insert(
              serverId: id,
              kind: 'star',
              payloadJson: '{"songIds":["$name"]}',
              createdAtMs: 0,
            ));
      }
      await seed.close();

      expect(await run(), isTrue);

      final stars = server.adapter.requests
          .where((r) => r.uri.path.endsWith('/star'))
          .toList();
      expect(stars.single.params['id'], ['b1'],
          reason: 'the edit of the profile in use went out');
      final db = open();
      expect((await db.select(db.outbox).get()).map((r) => r.serverId), [first],
          reason: "the other profile's edit waits for its own turn");
      await db.close();
    });

    test('an Encore session calls nothing outside its own server', () async {
      SharedPreferences.setMockInitialValues({
        SettingsController.kAlertsReleases: true,
        SettingsController.kAlertsImports: true,
        'encore.requestPortal': 'http://192.168.1.10:8080',
        'encore.requestPortalUser': 'portal-user',
      });
      final id = await addServer(capabilities: '{"encore":true}');
      await credentials.writePassword(id, 'secret');
      await credentials.writeSecret(kPortalPasswordKey, 'portal-secret');
      // An artist the person plays: the release check would look it up.
      final seed = open();
      await seed.into(seed.artists).insert(
          ArtistsCompanion.insert(serverId: id, id: 'ar1', name: 'Alcest'));
      await seed.into(seed.tracks).insert(TracksCompanion.insert(
            serverId: id,
            id: 'sr_seed',
            title: 'Seed song',
            artistId: const Value('ar1'),
            starredAtMs: const Value(1700000000000),
            playCount: const Value(5),
          ));
      await seed.close();
      final catalogue = FakeCatalogue();

      final ok = await runBackgroundSync(
        openDatabase: open,
        credentials: credentials,
        clock: clock,
        dio: Dio()..httpClientAdapter = _OneDoor(server, FakeEncoreServer()),
        alertSink: _NoNotifications(),
        catalogue: catalogue,
      );

      expect(ok, isTrue);
      expect(catalogue.searches, 0,
          reason: 'an Encore server does the catalogue lookups itself');
      expect(
          server.adapter.requests.where(
              (r) => r.uri.path == '/api/login' || r.uri.path == '/api/me'),
          isEmpty,
          reason: 'the old request portal is not asked from an Encore session');
    });

    test(
        'an Encore session checks no releases itself: nothing of its catalogue is asked, and nothing outside either',
        () async {
      SharedPreferences.setMockInitialValues({
        SettingsController.kAlertsReleases: true,
      });
      final id = await addServer(capabilities: '{"encore":true}');
      await credentials.writePassword(id, 'secret');
      final encore = FakeEncoreServer()
        ..catalogueArtists['1'] = {
          'id': '1',
          'name': 'Alcest',
          'picture': null,
          'fans': 10,
          'albumCount': 1,
        }
        ..catalogueAlbums['10'] = {
          'id': '10',
          'title': 'Kodama',
          'artists': [
            {'id': '1', 'name': 'Alcest'}
          ],
          'cover': null,
          'trackCount': 6,
          'year': 2016,
          'releaseDate': '2016-09-30',
          'recordType': 'album',
        };
      // An artist the person plays: a release check would look it up.
      final seed = open();
      await seed.into(seed.artists).insert(
          ArtistsCompanion.insert(serverId: id, id: 'ar1', name: 'Alcest'));
      await seed.into(seed.tracks).insert(TracksCompanion.insert(
            serverId: id,
            id: 'sr_seed',
            title: 'Seed song',
            artistId: const Value('ar1'),
            starredAtMs: const Value(1700000000000),
            playCount: const Value(5),
          ));
      await seed.close();
      final outside = FakeCatalogue();

      final ok = await runBackgroundSync(
        openDatabase: open,
        credentials: credentials,
        clock: clock,
        dio: Dio()..httpClientAdapter = _OneDoor(server, encore),
        alertSink: _NoNotifications(),
        catalogue: outside,
      );

      expect(ok, isTrue);
      expect(encore.catalogueCalls, isEmpty,
          reason: 'the Notifications screen says the server does not look '
              'for new releases yet, so the phone checks none there');
      expect(outside.searches, 0,
          reason: 'and an Encore session never falls back to an outside '
              'catalogue');
    });

    test(
        'a download service connected with the music login still sends import alerts',
        () async {
      SharedPreferences.setMockInitialValues({
        SettingsController.kAlertsImports: true,
        'encore.requestPortal': 'http://192.168.1.10:8080',
      });
      final id = await addServer();
      await credentials.writePassword(id, 'secret');
      var inLibrary = 4;
      server.adapter.routes['login'] = (_) => const FakeResponse.json({});
      server.adapter.routes['me'] = (_) => FakeResponse.json({
            'imports': [
              {
                'name': 'Mix',
                'status': {
                  'state': 'reading',
                  'tracks': 10,
                  'in_library': inLibrary,
                },
              }
            ],
          });
      final notifications = _RecordingNotifications();

      Future<bool> runOnce() => runBackgroundSync(
            openDatabase: open,
            credentials: credentials,
            clock: clock,
            dio: fakeDio(server.adapter),
            alertSink: notifications,
          );

      await runOnce(); // the first look only records where the import stands
      inLibrary = 9;
      expect(await runOnce(), isTrue);

      final login =
          server.adapter.requests.firstWhere((r) => r.uri.path == '/api/login');
      expect(login.body, contains('secret'),
          reason: "the reused music login is the portal's only password");
      expect(notifications.shown.map((n) => n.title),
          contains('"Mix" is filling up'));
    });

    test('with requests switched off the portal is not asked', () async {
      SharedPreferences.setMockInitialValues({
        SettingsController.kAlertsImports: true,
        'encore.requestPortal': 'http://192.168.1.10:8080',
        'encore.requestsEnabled': false,
      });
      final id = await addServer();
      await credentials.writePassword(id, 'secret');
      await credentials.writeSecret(kPortalPasswordKey, 'portal-secret');
      server.adapter.routes['login'] = (_) => const FakeResponse.json({});
      server.adapter.routes['me'] = (_) => FakeResponse.json({'imports': []});

      final ok = await runBackgroundSync(
        openDatabase: open,
        credentials: credentials,
        clock: clock,
        dio: fakeDio(server.adapter),
        alertSink: _NoNotifications(),
      );

      expect(ok, isTrue);
      expect(
          server.adapter.requests.where((r) => r.uri.path.startsWith('/api/')),
          isEmpty);
    });

    test('an unreachable server is not an error (the next period retries)',
        () async {
      final id = await addServer();
      await credentials.writePassword(id, 'secret');
      for (final method in ['ping', 'getScanStatus', 'getArtists']) {
        server.adapter.routes[method] =
            (_) => const FakeResponse.connectionError();
      }

      expect(await run(), isTrue);

      final db = open();
      expect(await db.select(db.tracks).get(), isEmpty);
      await db.close();
    });

    test('an unexpected failure asks WorkManager to retry', () async {
      final ok = await runBackgroundSync(
        openDatabase: () => throw StateError('disk full'),
        credentials: credentials,
        clock: clock,
        dio: fakeDio(server.adapter),
      );
      expect(ok, isFalse);
    });
  });

  group('background sync setting', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    testWidgets('registers after start-up and follows changes, once per burst',
        (tester) async {
      final scheduler = _RecordingScheduler();
      final container = ProviderContainer(overrides: [
        backgroundSyncSchedulerProvider.overrideWithValue(scheduler),
      ]);
      addTearDown(container.dispose);

      container.read(backgroundSyncApplyProvider);
      await tester.pump(const Duration(seconds: 6));
      expect(scheduler.applied, [6], reason: 'default: every 6 hours');

      final settings = container.read(settingsProvider.notifier);
      settings.setBackgroundSyncHours(12);
      settings.setBackgroundSyncHours(24);
      await tester.pump(const Duration(seconds: 6));
      expect(scheduler.applied, [6, 24]);

      settings.setBackgroundSyncHours(0);
      await tester.pump(const Duration(seconds: 6));
      expect(scheduler.applied, [6, 24, 0]);
    });
  });

  test('labels and choices', () {
    expect(backgroundSyncLabel(0), 'Off');
    expect(backgroundSyncLabel(6), 'Every 6 hours');
    expect(kBackgroundSyncHourChoices, contains(0));
  });
}
