import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

/// The move onto an Encore server re-keys a song while a download of it runs. The task keeps the name it was given, so its last word
/// arrives under the old song id: it must still find the row, or the finished file is thrown away as one nothing names.
void main() {
  late AppDatabase db;
  late DownloadsRepository repo;
  late FakeDownloadTransport transport;
  late DownloadManager manager;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    final clock = FakeClock(DateTime.utc(2026, 10, 30, 10));
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'u', endpointsJson: '[]', createdAtMs: 0));
    for (final id in ['nd-x', 'sr_y']) {
      await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: id,
          title: 'Song $id',
          suffix: const Value('opus')));
    }
    repo = DownloadsRepository(db, serverId, clock: clock);
    transport = FakeDownloadTransport();
    manager = DownloadManager(
      db: db,
      serverId: serverId,
      repository: repo,
      transport: transport,
      clock: clock,
      policy: () => const DownloadPolicy(),
      urlBuilder: (id,
              {quality = AudioQuality.original,
              sourceSuffix,
              sourceBitRate}) async =>
          Uri.parse('https://srv/get?id=$id'),
      diskSpace: FakeDiskSpace(100 * 1024 * 1024 * 1024),
    );
    await manager.start();
  });

  tearDown(() async {
    await manager.dispose();
    await db.close();
  });

  test('a transfer that runs through the move still keeps its file', () async {
    await repo.pin(PinTargetType.track, 'nd-x', quality: AudioQuality.high);
    await manager.reconcile();
    expect(transport.started, hasLength(1));

    // The move re-keys the song while the transfer runs: the row now names the ref, the task keeps its old name.
    await (db.update(db.downloads)..where((d) => d.trackId.equals('nd-x')))
        .write(const DownloadsCompanion(trackId: Value('sr_y')));

    transport.complete('nd-x');
    await manager.settled();

    final row = (await repo.rowsFor(['sr_y'])).single;
    expect(row.state, DownloadState.done, reason: 'the finished file is kept');
    expect(row.localPath, isNotNull);
    expect(transport.deleted, isEmpty);
  });
}
