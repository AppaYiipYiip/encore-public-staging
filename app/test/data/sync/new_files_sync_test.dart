import 'package:dio/dio.dart';
import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/api/opensubsonic/opensubsonic_client.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_sync.dart';
import 'package:encore/data/sync/outbox.dart';
import 'package:encore/data/sync/sync_engine.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';
import '../../support/fake_http.dart';
import '../../support/fake_subsonic_server.dart';

void main() {
  late AppDatabase db;
  late FakeEncoreServer encore;
  late FakeSubsonicServer music;
  late FakeClock clock;
  late SyncEngine engine;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Test',
          username: 'tester',
          endpointsJson: '[]',
          createdAtMs: 0,
        ));
    encore = FakeEncoreServer();
    music = FakeSubsonicServer()..seed(songCount: 4, albumCount: 2);
    clock = FakeClock(DateTime.utc(2026, 10, 14, 12));
    engine = SyncEngine(
      db: db,
      client: OpenSubsonicClient(
        dio: fakeDio(music.adapter),
        baseUrl: () => Uri.parse('http://fake:4533'),
        credentials:
            const SubsonicCredentials(username: 'tester', password: 'x'),
      ),
      serverId: serverId,
      clock: clock,
      encore: EncoreSync(
        db: db,
        api: EncoreApi(
          dio: Dio()..httpClientAdapter = encore.adapter,
          baseUrl: () => Uri.parse('http://home.test:4540'),
          auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        ),
        serverId: serverId,
        ownerName: 'tester',
        clock: clock,
      ),
    );
  });

  tearDown(() async {
    await engine.dispose();
    await db.close();
  });

  Future<List<TrackRow>> live() => (db.select(db.tracks)
        ..where((t) => t.deletedAtMs.isNull())
        ..orderBy([(t) => OrderingTerm.asc(t.title)]))
      .get();

  test('the cheap probe does not pull the files feed', () async {
    encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    await engine.run(reason: SyncReason.manual);
    expect(await live(), hasLength(1));

    encore.addRef('Second Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-2');
    encore.adapter.requests.clear();

    await engine.probe();

    expect(await live(), hasLength(1),
        reason: 'the probe only reads the person\'s changes');
    expect(
        encore.adapter.requests
            .where((r) => r.uri.path.contains('library/files')),
        isEmpty);
  });

  test(
      'new files on the server appear without waiting for the hourly album gap',
      () async {
    encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    await engine.run(reason: SyncReason.manual);
    expect(await live(), hasLength(1));

    encore.addRef('Second Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-2');
    music
      ..seed(songCount: 4, albumCount: 3)
      ..lastScan = '2026-10-14T12:01:00.000000000Z';
    clock.advance(const Duration(minutes: 2));

    await engine.takeNewFiles();

    expect((await live()).map((t) => t.title),
        containsAll(['First Song', 'Second Song']));
    expect(await db.select(db.albums).get(), hasLength(3));
  });

  test(
      'an empty album listing on the new-files path keeps a small library\'s albums',
      () async {
    encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    await engine.run(reason: SyncReason.manual);
    expect(
        await (db.select(db.albums)..where((a) => a.deletedAtMs.isNull()))
            .get(),
        hasLength(2));

    music
      ..artists = []
      ..albums = [];
    await engine.takeNewFiles();

    expect(
        await (db.select(db.albums)..where((a) => a.deletedAtMs.isNull()))
            .get(),
        hasLength(2),
        reason:
            'the new-files path only adds; a missing disk must not wipe albums');
  });

  test(
      'Rebuild reads the person\'s library again, not only what changed (N-17)',
      () async {
    final song = encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    encore.otherDeviceLikes(song);
    await engine.run(reason: SyncReason.manual);
    // What "something looks off" is: the phone lost what the server has.
    await (db.delete(db.tracks)..where((t) => t.id.equals(song))).go();

    await engine.run(reason: SyncReason.manual);
    expect(await live(), isEmpty,
        reason: 'an ordinary sync asks only for what changed');

    await engine.run(reason: SyncReason.manual, force: true);

    expect((await live()).single.starredAtMs, isNotNull);
  });

  test('Rebuild leaves an unsent unlike alone (N-17)', () async {
    final song = encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    encore.otherDeviceLikes(song);
    await engine.run(reason: SyncReason.manual);
    // Unliked on this phone and not sent yet.
    await (db.update(db.tracks)..where((t) => t.id.equals(song)))
        .write(const TracksCompanion(starredAtMs: Value(null)));
    await db.into(db.outbox).insert(OutboxCompanion.insert(
        serverId: serverId,
        kind: OutboxKind.unstar,
        payloadJson: '{"songIds":["$song"]}',
        createdAtMs: 0));

    await engine.run(reason: SyncReason.manual, force: true);

    expect((await live()).single.starredAtMs, isNull);
  });

  test('Rebuild with the server away leaves the library as it was (N-17)',
      () async {
    encore.addRef('First Song', 'Bench Artist',
        album: 'Bench Album', fileId: 'nd-1');
    await engine.run(reason: SyncReason.manual);

    encore.failChanges = true;
    final outcome = await engine.run(reason: SyncReason.manual, force: true);

    expect(outcome, isA<SyncFailed>());
    expect(await live(), hasLength(1));
  });
}
