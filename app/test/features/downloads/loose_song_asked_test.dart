import 'dart:async';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/data/repos/release_store.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';
import '../../support/fake_encore_server.dart';

/// H-phone-13: a song downloaded on its own that the server has no file of was never asked for, so it waited for ever.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late AppDatabase db;
  late FakeEncoreServer encore;
  late ProviderContainer container;
  late DownloadsRepository repo;
  late int serverId;
  late String song;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home',
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: const Value('{"encore":true}'),
          createdAtMs: 0,
        ));
    encore = FakeEncoreServer();
    song = encore.addRef('Some song', 'Some artist');
    await db.into(db.tracks).insert(TracksCompanion.insert(
        serverId: serverId,
        id: song,
        title: 'Some song',
        isRef: const Value(true)));
    repo = DownloadsRepository(db, serverId);
    container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      downloadTransportProvider.overrideWithValue(FakeDownloadTransport()),
      diskSpaceProvider
          .overrideWithValue(FakeDiskSpace(100 * 1024 * 1024 * 1024)),
      networkKindProvider.overrideWith((ref) => Stream.value(NetworkKind.wifi)),
      sessionProvider.overrideWith((ref) async {
        final row = await ref.watch(activeServerProvider.future);
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: row!,
          password: 'x',
          dio: Dio()..httpClientAdapter = encore.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        return session;
      }),
    ]);
    container.listen(activeServerProvider, (_, __) {});
    container.listen(activeServerIdProvider, (_, __) {});
  });

  tearDown(() async {
    container.dispose();
    await db.close();
  });

  Future<DownloadManager> manager() async {
    container.listen(downloadManagerProvider, (_, __) {});
    final m = (await container.read(downloadManagerProvider.future))!;
    await m.reconcile();
    return m;
  }

  Future<DownloadRow> row() async => (await repo.rowsFor([song])).single;

  test(
      'the server is asked for it; when it cannot get it the download fails, and Retry asks again',
      () async {
    await repo.pin(PinTargetType.track, song);
    final m = await manager();

    expect(encore.keepSongCalls, contains('POST $song'),
        reason: 'somebody has to ask the server for it');
    expect((await row()).state, DownloadState.queued);

    encore.keepStates[song] = 'failed';
    await m.reconcile();
    expect((await row()).state, DownloadState.failed);
    // No `cannot` from the server: a failure that may pass, not the bare sentence an older version wrote for a refusal.
    expect((await row()).lastError,
        'The server could not get this song [may_pass]');

    // The back-off tries the download again on its own: it looks, and starts no new search on the server.
    encore.keepSongCalls.clear();
    await (db.update(db.downloads)..where((d) => d.trackId.equals(song)))
        .write(const DownloadsCompanion(updatedAtMs: Value(0)));
    await m.reconcile();
    expect(encore.keepSongCalls, contains('GET $song'));
    expect(encore.keepSongCalls, isNot(contains('POST $song')));
    expect((await row()).state, DownloadState.failed);

    encore.keepSongCalls.clear();
    await m.retryFailed();
    await m.settled();
    expect(encore.keepSongCalls.where((c) => c == 'POST $song'), hasLength(1));
    expect((await row()).state, DownloadState.queued);
  });

  /// A failed row exactly as an older version wrote it, for a refusal and for a passing failure alike, its back-off long over.
  Future<void> oldRow() async {
    await repo.pin(PinTargetType.track, song);
    await db.into(db.downloads).insertOnConflictUpdate(
          DownloadsCompanion.insert(
            serverId: serverId,
            trackId: song,
            state: const Value(DownloadState.failed),
            lastError: const Value('The server could not get this song'),
            attempts: const Value(1),
            updatedAtMs: 0,
          ),
        );
    encore.keepStates[song] = 'failed';
  }

  Iterable<String> asks() =>
      encore.keepSongCalls.where((c) => c == 'POST $song');

  test(
      'upgrade: an old failed row the server now refuses is asked once, then left alone and listed',
      () async {
    await oldRow();
    encore.keepCannot[song] = 'age_restricted';
    final m = await manager();
    expect(asks(), hasLength(1));

    // The server tried, and refused it.
    encore.keepStates[song] = 'failed';
    await m.reconcile();
    expect((await row()).state, DownloadState.failed);
    expect((await row()).lastError,
        'The server could not get this song [age_restricted]');
    expect((await repo.watchCannotSongs().first).map((s) => s.ref), [song]);

    encore.keepSongCalls.clear();
    await (db.update(db.downloads)..where((d) => d.trackId.equals(song)))
        .write(const DownloadsCompanion(updatedAtMs: Value(0)));
    await m.reconcile();
    await m.reconcile();
    expect(encore.keepSongCalls, isEmpty);
  });

  test(
      'upgrade: an old failed row the server can deliver is asked once, and downloaded',
      () async {
    await oldRow();
    final m = await manager();
    expect(asks(), hasLength(1));
    expect((await row()).state, DownloadState.queued);

    encore.keepStates[song] = 'kept';
    await (db.update(db.tracks)..where((t) => t.id.equals(song)))
        .write(const TracksCompanion(fileId: Value('nd-1')));
    await m.reconcile();

    expect((await row()).state, DownloadState.downloading);
    expect(asks(), hasLength(1));
  });

  test(
      'a song of a downloaded release is asked for with its release, not on its own',
      () async {
    await ReleaseStore(db, serverId)
        .put('cat:1', PhoneRelease(refIds: [song], download: true));
    await repo.pin(PinTargetType.track, song);
    await manager();

    expect(encore.keepSongCalls, isEmpty);
  });
}
