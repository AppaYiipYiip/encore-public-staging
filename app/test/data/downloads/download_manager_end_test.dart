import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/core/logger.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart';
import 'package:encore/data/downloads/download_transport.dart';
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

/// The rest of a page header with no segments: granule, serial, sequence, CRC, segment count.
const List<int> _pageRest = [
  0, 0, 0, 0, 0, 0, 0, 0, // granule position
  0, 0, 0, 0, // serial number
  0, 0, 0, 0, // page sequence number
  0, 0, 0, 0, // CRC
  0, // no segments
];

/// A complete Ogg end page: version 0, header type 0x04 (end of stream), no segments.
const List<int> _oggEnd = [
  0x4F, 0x67, 0x67, 0x53, 0x00, 0x04, //
  ..._pageRest,
];

/// A page that is not the end: version 0, header type 0x00.
const List<int> _oggMore = [
  0x4F, 0x67, 0x67, 0x53, 0x00, 0x00, //
  ..._pageRest,
];

/// The same page with page sequence [sequence] (little endian): a different cut of the stream.
List<int> _oggMoreAt(int sequence) => [
      0x4F, 0x67, 0x67, 0x53, 0x00, 0x00, //
      0, 0, 0, 0, 0, 0, 0, 0, // granule position
      0, 0, 0, 0, // serial number
      sequence & 0xFF,
      (sequence >> 8) & 0xFF,
      (sequence >> 16) & 0xFF,
      (sequence >> 24) & 0xFF, // page sequence number
      0, 0, 0, 0, // CRC
      0, // no segments
    ];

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

  test(
      'a converted Ogg cut the same way three times is asked again as the original file, which arrives whole',
      () async {
    await track('t1');
    await (db.update(db.tracks)..where((t) => t.id.equals('t1')))
        .write(const TracksCompanion(size: Value(9000)));
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();
    expect(transport.requestFor('t1').relativePath, endsWith('.opus'));

    // Two equal cuts fail as they always did, each after its back-off.
    for (var i = 0; i < 2; i++) {
      transport.tails[fileOf('t1', 'opus')] = _oggMore;
      transport.complete('t1', size: 5000);
      await manager.settled();
      final cut = await rowOf('t1');
      expect(cut.state, DownloadState.failed, reason: 'attempt ${i + 1}');
      expect(cut.lastError, contains('cut off'));
      clock.advance(Duration(minutes: 11 * (1 << i)));
      await manager.reconcile();
    }

    // The third equal cut is not a failure: the server's own file is asked.
    transport.tails[fileOf('t1', 'opus')] = _oggMore;
    transport.complete('t1', size: 5000);
    await manager.settled();
    final asked = transport.requestFor('t1');
    expect(asked.relativePath, endsWith('.flac'));
    expect(asked.url.queryParameters['q'], 'original');
    expect(transport.deleted, contains(fileOf('t1', 'opus')),
        reason: 'the cut copy is not a song');

    // The original is judged by its exact size, and it is whole.
    transport.complete('t1', size: 9000);
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, endsWith('.flac'));
  });

  test('an original Ogg that is cut too ends failed, not done', () async {
    await track('t1');
    await (db.update(db.tracks)..where((t) => t.id.equals('t1')))
        .write(const TracksCompanion(size: Value(9000)));
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();

    for (var i = 0; i < 2; i++) {
      transport.tails[fileOf('t1', 'opus')] = _oggMore;
      transport.complete('t1', size: 5000);
      await manager.settled();
      clock.advance(Duration(minutes: 11 * (1 << i)));
      await manager.reconcile();
    }
    transport.tails[fileOf('t1', 'opus')] = _oggMore;
    transport.complete('t1', size: 5000);
    await manager.settled();
    expect(transport.requestFor('t1').relativePath, endsWith('.flac'));

    // The server's own file stops short of its exact size: a true reason.
    transport.complete('t1', size: 5000);
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.failed);
    expect(row.lastError, contains('incomplete'));
    expect(transport.files.containsKey(fileOf('t1', 'flac')), isFalse,
        reason: 'a cut file is never kept as whole');
  });

  test(
      'an Ogg cut at a different place each time is not asked again as the original: it is not the same answer',
      () async {
    await track('t1');
    await (db.update(db.tracks)..where((t) => t.id.equals('t1')))
        .write(const TracksCompanion(size: Value(9000)));
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();

    // The same size every time: only the last page says these are different cuts.
    for (var i = 0; i < 3; i++) {
      transport.tails[fileOf('t1', 'opus')] = _oggMoreAt(i);
      transport.complete('t1', size: 5000);
      await manager.settled();
      expect((await rowOf('t1')).state, DownloadState.failed,
          reason: 'a different cut is no stable answer (${i + 1})');
      clock.advance(Duration(minutes: 11 * (1 << i)));
      await manager.reconcile();
    }
    expect(transport.started.where((r) => r.relativePath.endsWith('.flac')),
        isEmpty);
  });

  test('an Ogg cut with no exact size is never re-asked as the original',
      () async {
    // The original is only proof by its exact size; without one a cut original
    // could pass as whole, so the cut failure stands.
    await track('t1'); // no size
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();

    for (var i = 0; i < 3; i++) {
      transport.tails[fileOf('t1', 'opus')] = _oggMore;
      transport.complete('t1', size: 5000);
      await manager.settled();
      expect((await rowOf('t1')).state, DownloadState.failed,
          reason: 'attempt ${i + 1}');
      clock.advance(Duration(minutes: 11 * (1 << i)));
      await manager.reconcile();
    }
    expect(transport.started.where((r) => r.relativePath.endsWith('.flac')),
        isEmpty);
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

  test('an equal-short MP3 refresh is never kept: the copy on the phone stays',
      () async {
    await track('t1', durationSec: 600);
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.compatible);
    await manager.reconcile();
    expect(transport.requestFor('t1').relativePath, endsWith('.mp3'));

    // A whole MP3 is on the phone: 90 % of 600 s at 192 kbit/s.
    const whole = 600 * 192 * 125 * 9 ~/ 10;
    transport.complete('t1', size: whole);
    await manager.settled();
    final old = (await rowOf('t1')).localPath!;
    expect(transport.files[old], whole);

    // The song changed: every refresh comes back cut at the SAME size.
    await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
      const TracksCompanion(audioKey: Value('key-t1-new')),
    );
    for (var i = 0; i < 3; i++) {
      await manager.reconcile();
      final refresh = transport.requestFor('t1').relativePath;
      expect(refresh, endsWith('.mp3.new'));
      transport.complete('t1', size: 5000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done);
      expect(row.localPath, old,
          reason: 'the good copy is still the one to play');
      expect(row.sourceAudioKey, 'key-t1',
          reason: 'a cut file is not the song');
      expect(transport.files[old], whole,
          reason: 'the good copy was replaced by a cut file');
      expect(transport.files.containsKey('/app/$refresh'), isFalse,
          reason: 'the cut file is deleted, the copy is not');
      expect(row.attempts, i + 1);
      expect(row.lastError, contains('incomplete'));
      clock.advance(Duration(minutes: 11 * (1 << i)));
    }

    // However often the same short answer comes, it is never accepted.
    await manager.reconcile();
    transport.complete('t1', size: 5000);
    await manager.settled();
    expect((await rowOf('t1')).localPath, old);
    expect(transport.files[old], whole);
  });

  test(
      'an equal-short MP3 refresh never deletes an Opus copy: the format changed',
      () async {
    await track('t1', durationSec: 600);
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();
    transport.complete('t1', size: 4000);
    await manager.settled();
    final old = (await rowOf('t1')).localPath!;
    expect(old, endsWith('.opus'));

    // The song changed and the person switched to Compatible: the refresh is MP3.
    await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
      const TracksCompanion(audioKey: Value('key-t1-new')),
    );
    await repo.pin(
      PinTargetType.track,
      't1',
      quality: AudioQuality.compatible,
    );
    for (var i = 0; i < 3; i++) {
      await manager.reconcile();
      final refresh = transport.requestFor('t1').relativePath;
      expect(refresh, endsWith('.mp3.new'));
      transport.complete('t1', size: 5000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done);
      expect(row.localPath, old,
          reason: 'the Opus copy is still the one to play');
      expect(transport.files[old], 4000,
          reason: 'the good Opus copy was deleted for a cut MP3');
      expect(transport.files.containsKey('/app/$refresh'), isFalse);
      clock.advance(Duration(minutes: 11 * (1 << i)));
    }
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
      'a completion replayed after its refresh finished writes no error on '
      'the done row', () async {
    await track('t1');
    await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
    await manager.reconcile();
    transport.complete('t1', size: 4000);
    await manager.settled();

    await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
      const TracksCompanion(audioKey: Value('key-t1-new')),
    );
    await manager.reconcile();
    final req = transport.requestFor('t1');
    expect(req.relativePath, endsWith('.new'));
    transport.complete('t1', size: 4000);
    await manager.settled();
    final done = await rowOf('t1');
    expect(done.state, DownloadState.done);
    expect(done.attempts, 0);

    // The same last word once more, as a restart replays it: its `.new` file
    // is gone (it was swapped in), which must not be read as a failed refresh.
    transport.send(TransferUpdate(
      taskId: req.taskId,
      status: TransferStatus.complete,
      relativePath: req.relativePath,
      qualityId: req.qualityId,
      start: req.start,
    ));
    await manager.settled();

    final row = await rowOf('t1');
    expect(row.state, DownloadState.done);
    expect(row.lastError, isNull,
        reason: 'the refresh was recorded; nothing failed');
    expect(row.attempts, 0);
    expect(row.localPath, done.localPath);
    expect(transport.files[done.localPath], 4000);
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

  group('a finished task handed over after a restart', () {
    DownloadManager restarted() => DownloadManager(
          db: db,
          serverId: serverId,
          repository: repo,
          transport: transport,
          clock: clock,
          policy: () => policy,
          urlBuilder: _url,
          diskSpace: FakeDiskSpace(100 * 1024 * 1024 * 1024),
        );

    /// The completion of [trackId]'s running task as the downloader hands it back
    /// after a restart: with everything the task carried, and the file it wrote.
    TransferUpdate keptCompletionOf(String trackId, {int size = 4096}) {
      final req = transport.requestFor(trackId);
      transport.active.remove(req.taskId);
      transport.files['/app/${req.relativePath}'] = size;
      return TransferUpdate(
        taskId: req.taskId,
        status: TransferStatus.complete,
        relativePath: req.relativePath,
        qualityId: req.qualityId,
        start: req.start,
      );
    }

    test('a cut refresh does not replace the copy that is on the phone',
        () async {
      await track('t1');
      await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
      await manager.reconcile();
      transport.complete('t1', size: 4000);
      await manager.settled();
      final old = (await rowOf('t1')).localPath!;

      await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
        const TracksCompanion(audioKey: Value('key-t1-new')),
      );
      await manager.reconcile();
      final replay = keptCompletionOf('t1', size: 9000);
      await manager.dispose();
      final fresh = restarted();
      transport.tails['/app/${replay.relativePath}'] = _oggMore;
      transport.replayOnResume.add(replay);
      await fresh.start();
      await fresh.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done,
          reason: 'the copy on the phone stays playable');
      expect(row.localPath, old);
      expect(transport.files[old], 4000,
          reason: 'the cut refresh replaced a good copy');
      expect(
          transport.files.containsKey('/app/${replay.relativePath}'), isFalse);
      await fresh.dispose();
    });

    test('a cut first download is not recorded done', () async {
      await track('t1');
      await repo.pin(PinTargetType.track, 't1', quality: AudioQuality.high);
      await manager.reconcile();
      final replay = keptCompletionOf('t1', size: 5000);
      await manager.dispose();
      final fresh = restarted();
      transport.tails['/app/${replay.relativePath}'] = _oggMore;
      transport.replayOnResume.add(replay);
      await fresh.start();
      await fresh.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.failed);
      expect(row.lastError, contains('cut off'));
      await fresh.dispose();
    });

    test('a cut converted MP3 is not recorded done', () async {
      await track('t1', durationSec: 600);
      await repo.pin(
        PinTargetType.track,
        't1',
        quality: AudioQuality.compatible,
      );
      await manager.reconcile();
      expect(transport.requestFor('t1').relativePath, endsWith('.mp3'));
      final replay = keptCompletionOf('t1', size: 5000);
      await manager.dispose();
      final fresh = restarted();
      transport.replayOnResume.add(replay);
      await fresh.start();
      await fresh.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.failed,
          reason: 'the floor needs 12,960,000 bytes');
      expect(row.lastError, contains('incomplete'));
      await fresh.dispose();
    });

    test('a cut original is refused by the size it was started with', () async {
      await track('t1');
      await (db.update(db.tracks)..where((t) => t.id.equals('t1')))
          .write(const TracksCompanion(size: Value(9000000)));
      await repo.pin(PinTargetType.track, 't1'); // original quality
      await manager.reconcile();
      final replay = keptCompletionOf('t1', size: 5000);
      await manager.dispose();
      final fresh = restarted();
      transport.replayOnResume.add(replay);
      await fresh.start();
      await fresh.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.failed);
      expect(row.lastError, contains('incomplete'));
      await fresh.dispose();
    });

    test(
        'a task an older build left (a bare quality, or metadata that cannot '
        'be read) behaves as before: no check, nothing deleted by it',
        () async {
      await track('t1');
      await track('t2');
      await repo.pin(PinTargetType.album, 'al1', quality: AudioQuality.high);
      await manager.reconcile();
      final requests = [transport.requestFor('t1'), transport.requestFor('t2')];
      for (final req in requests) {
        transport.active.remove(req.taskId);
        transport.files['/app/${req.relativePath}'] = 5000;
        transport.tails['/app/${req.relativePath}'] = _oggMore;
      }
      await manager.dispose();
      final fresh = restarted();
      transport.replayOnResume.addAll([
        // A bare quality id is what an older build wrote ...
        TransferUpdate(
          taskId: requests[0].taskId,
          status: TransferStatus.complete,
          relativePath: requests[0].relativePath,
          qualityId: 'opus160',
        ),
        // ... and metadata that cannot be read gives nothing at all.
        TransferUpdate(
          taskId: requests[1].taskId,
          status: TransferStatus.complete,
          relativePath: requests[1].relativePath,
        ),
      ]);
      await fresh.start();
      await fresh.settled();

      for (final req in requests) {
        expect((await rowOf(req.taskId.split(':').last)).state,
            DownloadState.done);
        expect(transport.deleted, isNot(contains('/app/${req.relativePath}')));
      }
      await fresh.dispose();
    });
  });

  group('the floor of a converted MP3 is what its own first frame says', () {
    /// An MPEG Layer III frame header (no CRC, no padding), mono: enough for
    /// the check to see what the encoder really made.
    List<int> frame({required int bitRate, int samplingRate = 44100}) {
      const rates = [
        44100,
        48000,
        32000,
        22050,
        24000,
        16000,
        11025,
        12000,
        8000
      ];
      const mpeg1 = [
        0,
        32,
        40,
        48,
        56,
        64,
        80,
        96,
        112,
        128,
        160,
        192,
        224,
        256,
        320
      ];
      const mpeg2 = [
        0,
        8,
        16,
        24,
        32,
        40,
        48,
        56,
        64,
        80,
        96,
        112,
        128,
        144,
        160
      ];
      final version =
          samplingRate >= 32000 ? 3 : (samplingRate >= 16000 ? 2 : 0);
      final rate = version == 3
          ? rates.indexOf(samplingRate)
          : rates.sublist(3).indexOf(samplingRate);
      final table = version == 3 ? mpeg1 : mpeg2;
      final first = 0xE0 |
          (version << 3) |
          (1 << 1) |
          1; // sync, version, Layer III, no CRC
      return [0xFF, first, table.indexOf(bitRate) << 4 | rate << 2, 0xC0];
    }

    /// An ID3v2.4 tag of [size] bytes in all: ten header bytes (the size is a
    /// syncsafe number) and padding, as a tag full of lyrics or a picture is.
    List<int> id3Tag(int size) {
      final body = size - 10;
      return [
        ...'ID3'.codeUnits, 4, 0, 0, //
        (body >> 21) & 0x7F,
        (body >> 14) & 0x7F,
        (body >> 7) & 0x7F,
        body & 0x7F,
        ...List.filled(body, 0),
      ];
    }

    test(
        'a whole 96 kbit/s file is kept: a 96 kbit/s source is never made '
        'bigger', () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();
      expect(transport.requestFor('t1').relativePath, endsWith('.mp3'));

      // A real whole answer measured on 23 Dec 2026 (a 96 kbit/s AAC source,
      // 76 s): the encoder made 96 kbit/s, 913,181 bytes. The floor at the
      // ASKED 192 kbit/s (1,641,600) refuses it for ever: three tries on a
      // first download, and no refresh ever replaces the copy.
      transport.heads[fileOf('t1', 'mp3')] = frame(bitRate: 96);
      transport.complete('t1', size: 913181);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done, reason: row.lastError ?? '');
      expect(transport.deleted, isEmpty);
    });

    test('a whole 160 kbit/s file at 22,050 Hz is kept: MPEG-2 stops there',
        () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();

      // A real whole answer measured on 23 Dec 2026 (a 22,050 Hz FLAC source,
      // 76 s): MPEG-2 Layer III carries at most 160 kbit/s, 1,521,916 bytes.
      transport.heads[fileOf('t1', 'mp3')] =
          frame(bitRate: 160, samplingRate: 22050);
      transport.complete('t1', size: 1521916);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done, reason: row.lastError ?? '');
      expect(transport.deleted, isEmpty);
    });

    test('a cut file at the same rate is still refused', () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();

      transport.heads[fileOf('t1', 'mp3')] = frame(bitRate: 96);
      transport.complete('t1', size: 400000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.failed);
      expect(row.lastError, contains('incomplete'));
      expect(transport.deleted, contains(fileOf('t1', 'mp3')));
    });

    test('a whole file is kept when a long tag hides its first frame',
        () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();

      // A real answer from the rig on 23 Dec 2026: a FLAC with 300 lines of
      // lyrics, converted at 22,050 Hz. Its ID3v2 tag is 14,552 bytes (the
      // first frame starts there, far past the 512-byte head the text check
      // reads), its first frame is 160 kbit/s, and the whole file is
      // 1,535,923 bytes: under the floor at the asked 192 (1,641,600), over
      // the floor at its own 160 (1,368,000).
      transport.heads[fileOf('t1', 'mp3')] = [
        ...id3Tag(14552),
        ...frame(bitRate: 160, samplingRate: 22050),
      ];
      transport.complete('t1', size: 1535923);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done, reason: row.lastError ?? '');
      expect(transport.deleted, isEmpty);
    });

    test('a cut file behind a long tag is still refused', () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();

      transport.heads[fileOf('t1', 'mp3')] = [
        ...id3Tag(14552),
        ...frame(bitRate: 160, samplingRate: 22050),
      ];
      transport.complete('t1', size: 900000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.failed);
      expect(row.lastError, contains('incomplete'));
      expect(transport.deleted, contains(fileOf('t1', 'mp3')));
    });

    test('a whole file as a refresh with a copy on the phone is kept',
        () async {
      await track('t1', durationSec: 76);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();
      transport.complete('t1', size: 1825564);
      await manager.settled();
      final old = (await rowOf('t1')).localPath!;

      await (db.update(db.tracks)..where((t) => t.id.equals('t1'))).write(
        const TracksCompanion(audioKey: Value('key-t1-new')),
      );
      await manager.reconcile();
      final refresh = transport.requestFor('t1').relativePath;
      expect(refresh, endsWith('.mp3.new'));

      // The same real whole answer, now at 96 kbit/s (a 96 kbit/s source):
      // with a copy on the phone the old floor refused it for ever.
      transport.heads['/app/$refresh'] = frame(bitRate: 96);
      transport.complete('t1', size: 913181);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done);
      expect(row.localPath, old);
      expect(transport.files[old], 913181,
          reason: 'the whole new copy replaced the old one');
      expect(row.attempts, 0);
    });

    test('no readable frame: no length check, one line in the log', () async {
      await track('t1', durationSec: 600);
      await repo.pin(PinTargetType.track, 't1',
          quality: AudioQuality.compatible);
      await manager.reconcile();

      transport.heads[fileOf('t1', 'mp3')] = 'ID3'.codeUnits; // no frame
      transport.complete('t1', size: 5000);
      await manager.settled();

      final row = await rowOf('t1');
      expect(row.state, DownloadState.done,
          reason: 'a whole file is never refused for ever');
      expect(
        Log.recent
            .where((r) => r.message.contains('length is not checked'))
            .length,
        1,
        reason: 'one line, not one per attempt',
      );
    });
  });
}
