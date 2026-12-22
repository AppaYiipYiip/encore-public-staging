import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/core/logger.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

Future<Uri> _url(
  String id, {
  AudioQuality quality = AudioQuality.original,
  String? sourceSuffix,
  int? sourceBitRate,
}) async =>
    Uri.parse('https://srv/get?id=$id&q=${quality.id}');

/// A complete Ogg end page: version 0, header type 0x04 (end of stream).
const List<int> _oggEnd = [0x4F, 0x67, 0x67, 0x53, 0x00, 0x04];

/// A page that is not the end: version 0, header type 0x00.
const List<int> _oggMore = [0x4F, 0x67, 0x67, 0x53, 0x00, 0x00];

void main() {
  late AppDatabase db;
  late FakeClock clock;
  late DownloadsRepository repo;
  late FakeDownloadTransport transport;
  late DownloadManager manager;
  late int serverId;
  const policy = DownloadPolicy();

  setUp(() async {
    Log.clear();
    db = AppDatabase(NativeDatabase.memory());
    clock = FakeClock(DateTime.utc(2026, 12, 22, 10));
    serverId = await db.into(db.servers).insert(
          ServersCompanion.insert(
            name: 'T',
            username: 'u',
            endpointsJson: '[]',
            createdAtMs: 0,
          ),
        );
    repo = DownloadsRepository(db, serverId, clock: clock);
    transport = FakeDownloadTransport();
    manager = DownloadManager(
      db: db,
      serverId: serverId,
      repository: repo,
      transport: transport,
      clock: clock,
      policy: () => policy,
      urlBuilder: _url,
      diskSpace: FakeDiskSpace(100 * 1024 * 1024 * 1024),
    );
    await manager.start();
  });

  tearDown(() async {
    await manager.dispose();
    await db.close();
  });

  Future<void> track(
    String id, {
    String suffix = 'flac',
    int bitRate = 900,
    int? durationSec,
  }) =>
      db.into(db.tracks).insert(
            TracksCompanion.insert(
              serverId: serverId,
              id: id,
              title: id,
              albumId: const Value('al1'),
              suffix: Value(suffix),
              bitRate: Value(bitRate),
              durationSec: Value(durationSec),
              audioKey: Value('key-$id'),
            ),
          );

  Future<DownloadRow> rowOf(String id) async =>
      (await repo.rowsFor([id])).single;

  String fileOf(String id, String extension) =>
      '/app/downloads/$serverId/$id.$extension';

  test(
      'a converted Ogg that does not end with its end page is refused, and '
      'tried again after the wait', () async {
    await track('t1');
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();
    expect(transport.requestFor('t1').relativePath, endsWith('.opus'));

    transport.tails[fileOf('t1', 'opus')] = _oggMore;
    transport.complete('t1', size: 5000);
    await manager.settled();

    final cut = await rowOf('t1');
    expect(cut.state, DownloadState.failed);
    expect(cut.lastError, contains('cut off'));
    expect(transport.deleted, contains(fileOf('t1', 'opus')));

    // The wait of a first failure (5 min x 2^1): then it is fetched again.
    clock.advance(const Duration(minutes: 11));
    await manager.reconcile();
    expect((await rowOf('t1')).state, DownloadState.downloading);
    expect(transport.attemptsOf('t1').length, 2);
  });

  test('a converted Ogg that ends with its end page is kept', () async {
    await track('t1');
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();

    transport.tails[fileOf('t1', 'opus')] = _oggEnd;
    transport.complete('t1', size: 5000);
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(transport.deleted, isEmpty);
  });

  test(
    'an original Ogg is judged by its exact size, not by its end page',
    () async {
      await track('t1', suffix: 'ogg', bitRate: 96);
      await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
        const TracksCompanion(size: Value(9000)),
      );
      await repo.pin(PinTargetType.track, 't1');
      await manager.reconcile();
      expect(transport.requestFor('t1').relativePath, endsWith('.ogg'));

      // No end page, but the exact size the server has: it is served as it is.
      transport.tails[fileOf('t1', 'ogg')] = _oggMore;
      transport.complete('t1', size: 9000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    },
  );

  test(
      'a converted MP3 far below its duration and bit rate is refused, '
      'and kept after three equal answers', () async {
    await track('t1', durationSec: 600); // 600 s at 192 kbit/s: about 14.4 MB
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.compatible);
    await manager.reconcile();
    expect(transport.requestFor('t1').relativePath, endsWith('.mp3'));

    // Three transfers of the same too-short size: the tags' duration may be
    // wrong, so the third one is kept, with one line in the log.
    for (var i = 0; i < 3; i++) {
      transport.complete('t1', size: 5000);
      await manager.settled();
      if (i < 2) {
        expect(
          (await rowOf('t1')).state,
          DownloadState.failed,
          reason: 'attempt ${i + 1}',
        );
        clock.advance(Duration(minutes: 11 * (1 << i)));
        await manager.reconcile();
      }
    }

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(
      Log.recent.where((r) => r.message.contains('equal short answers')).length,
      1,
      reason: 'one line, not one per attempt',
    );
  });

  test(
    'a converted MP3 of a DIFFERENT size each time keeps being refused',
    () async {
      await track('t1', durationSec: 600);
      await repo.pin(
        PinTargetType.track,
        't1',
        quality: AudioQuality.compatible,
      );
      await manager.reconcile();

      var size = 5000;
      for (var i = 0; i < 3; i++) {
        transport.complete('t1', size: size);
        await manager.settled();
        expect(
          (await rowOf('t1')).state,
          DownloadState.failed,
          reason: 'a cut that loses more every time is no finished file',
        );
        size += 1000;
        clock.advance(Duration(minutes: 11 * (1 << i)));
        await manager.reconcile();
      }
      expect(
        Log.recent
            .where((r) => r.message.contains('equal short answers'))
            .isEmpty,
        isTrue,
      );
    },
  );

  test('a converted MP3 that holds what its duration says is kept', () async {
    await track('t1', durationSec: 600);
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.compatible);
    await manager.reconcile();

    // 90 % of 600 s x 192 kbit/s, exactly.
    transport.complete('t1', size: 600 * 192 * 125 * 9 ~/ 10);
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
  });

  test(
    'a converted MP3 whose duration is unknown is not judged by length',
    () async {
      await track('t1'); // no duration
      await repo.pin(
        PinTargetType.track,
        't1',
        quality: AudioQuality.compatible,
      );
      await manager.reconcile();

      transport.complete('t1', size: 5000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    },
  );

  test('a cut refresh leaves the copy that is on the phone', () async {
    await track('t1');
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();
    transport.complete('t1', size: 4000);
    await manager.settled();
    final old = (await rowOf('t1')).localPath!;

    // The song changed on the server: a refresh is planned.
    await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
      const TracksCompanion(audioKey: Value('key-t1-new')),
    );
    await manager.reconcile();
    final refresh = transport.requestFor('t1').relativePath;
    expect(refresh, endsWith('.new'));

    transport.tails['/app/$refresh'] = _oggMore;
    transport.complete('t1', size: 9000);
    await manager.settled();

    final row = await rowOf('t1');
    expect(
      row.state,
      DownloadState.done,
      reason: 'the old copy stays playable',
    );
    expect(row.localPath, old);
    expect(row.refreshQuality, isNull);
    expect(row.lastError, contains('cut off'));
    expect(
      transport.files.keys,
      isNot(contains('/app/$refresh')),
      reason: 'the half file is deleted, the copy is not',
    );
    expect(transport.files.containsKey(old), isTrue);
  });

  test(
      'a converted MP3 is judged by the duration its transfer started with, '
      'not by one a sync changed', () async {
    await track('t1', durationSec: 100);
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.compatible);
    await manager.reconcile();
    expect(transport.requestFor('t1').relativePath, endsWith('.mp3'));

    // A sync lands while the transfer runs: the song now says it is 10 min long.
    await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
      const TracksCompanion(durationSec: Value(600)),
    );

    // A whole 100 s MP3 at 192 kbit/s (2,400,000 bytes): above 90 % of the
    // duration at the start (2,160,000), far below 90 % of the changed row's
    // (12,960,000). Judged by the row, this good file would be deleted.
    transport.complete('t1', size: 2400000);
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(transport.deleted, isEmpty);
  });
}
