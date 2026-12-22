import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart';
import 'package:encore/data/downloads/download_transport.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

/// The address side of a download, written the way the app's urlBuilder is: the untouched file when the level cannot improve
/// on a lossy source that is already at or under its cap, a transcode otherwise. (The app reads this from
/// `AudioQuality.targetFor`, pinned by `test/domain/audio_target_test.dart`; here it is spelled out so this file also runs
/// against the build before the fix, which has no such function.)
Future<Uri> _url(
  String id, {
  AudioQuality quality = AudioQuality.original,
  String? sourceSuffix,
  int? sourceBitRate,
}) async {
  const lossy = {'mp3', 'opus', 'ogg', 'aac', 'm4a'};
  final cap = quality.bitRate;
  final alreadySmall = cap != null &&
      sourceBitRate != null &&
      sourceBitRate <= cap &&
      lossy.contains(sourceSuffix?.toLowerCase());
  if (quality.isOriginal || alreadySmall) {
    return Uri.parse('https://srv/download?id=$id');
  }
  return Uri.parse(
      'https://srv/stream?id=$id&format=${quality.format}&maxBitRate=$cap');
}

void main() {
  late AppDatabase db;
  late FakeClock clock;
  late DownloadsRepository repo;
  late FakeDownloadTransport transport;
  late DownloadManager manager;
  late int serverId;
  var policy = const DownloadPolicy();

  setUp(() async {
    policy = const DownloadPolicy();
    db = AppDatabase(NativeDatabase.memory());
    clock = FakeClock(DateTime.utc(2026, 12, 20, 10));
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'u', endpointsJson: '[]', createdAtMs: 0));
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

  Future<void> track(String id,
          {required String suffix, required int bitRate, int? size}) =>
      db.into(db.tracks).insert(TracksCompanion.insert(
            serverId: serverId,
            id: id,
            title: id,
            suffix: Value(suffix),
            bitRate: Value(bitRate),
            size: Value(size),
            audioKey: Value('key-$id'),
          ));

  Future<DownloadRow> rowOf(String id) async =>
      (await repo.rowsFor([id])).single;

  /// Finishes the transfer of [id] with the bytes such a source really has, under the name it was given.
  void completeWith(String id, List<int> head, {int size = 5000}) {
    transport.complete(id, size: size);
    transport.heads['/app/${transport.requestFor(id).relativePath}'] = head;
  }

  test('a small MP3 at High is fetched as it is and kept as .mp3', () async {
    await track('s1', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's1', quality: AudioQuality.high);
    await manager.reconcile();

    final req = transport.requestFor('s1');
    expect(req.url.toString(), 'https://srv/download?id=s1',
        reason: 'the untouched file is asked for');
    expect(req.relativePath, 'downloads/$serverId/s1.mp3');

    completeWith('s1', 'ID3'.codeUnits);
    await manager.settled();

    final row = await rowOf('s1');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, '/app/downloads/$serverId/s1.mp3');
    expect(row.quality, 'opus160',
        reason: 'the row keeps the quality the person chose');
    expect(transport.deleted, isEmpty, reason: 'the file was not thrown away');
  });

  test('a small m4a at High is kept as .m4a', () async {
    await track('s2', suffix: 'm4a', bitRate: 128);
    await repo.pin(PinTargetType.track, 's2', quality: AudioQuality.high);
    await manager.reconcile();

    expect(
        transport.requestFor('s2').relativePath, 'downloads/$serverId/s2.m4a');
    completeWith('s2', [0, 0, 0, 0x20, ...'ftypM4A '.codeUnits]);
    await manager.settled();

    final row = await rowOf('s2');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, endsWith('.m4a'));
  });

  test('a small AAC at High is kept as .aac', () async {
    await track('s3', suffix: 'aac', bitRate: 96);
    await repo.pin(PinTargetType.track, 's3', quality: AudioQuality.high);
    await manager.reconcile();

    expect(
        transport.requestFor('s3').relativePath, 'downloads/$serverId/s3.aac');
    completeWith('s3', [0xFF, 0xF1, 0x50, 0x80]);
    await manager.settled();

    final row = await rowOf('s3');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, endsWith('.aac'));
  });

  test('a small Opus at High is kept as .opus', () async {
    await track('s4', suffix: 'opus', bitRate: 96);
    await repo.pin(PinTargetType.track, 's4', quality: AudioQuality.high);
    await manager.reconcile();

    expect(
        transport.requestFor('s4').relativePath, 'downloads/$serverId/s4.opus');
    completeWith('s4', 'OggS'.codeUnits);
    await manager.settled();

    final row = await rowOf('s4');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
  });

  test('a FLAC at High is still transcoded to .opus', () async {
    await track('s5', suffix: 'flac', bitRate: 900);
    await repo.pin(PinTargetType.track, 's5', quality: AudioQuality.high);
    await manager.reconcile();

    final req = transport.requestFor('s5');
    expect(req.url.queryParameters['format'], 'opus');
    expect(req.url.queryParameters['maxBitRate'], '160');
    expect(req.relativePath, 'downloads/$serverId/s5.opus');

    completeWith('s5', 'OggS'.codeUnits);
    await manager.settled();
    expect((await rowOf('s5')).state, DownloadState.done);
  });

  test('Original quality is unchanged: the source file, and its size check',
      () async {
    await track('s6', suffix: 'mp3', bitRate: 128, size: 9000);
    await repo.pin(PinTargetType.track, 's6', quality: AudioQuality.original);
    await manager.reconcile();

    final req = transport.requestFor('s6');
    expect(req.url.toString(), 'https://srv/download?id=s6');
    expect(req.relativePath, 'downloads/$serverId/s6.mp3');

    // Smaller than the server said: cut off, and thrown away as before.
    completeWith('s6', 'ID3'.codeUnits, size: 5000);
    await manager.settled();

    final row = await rowOf('s6');
    expect(row.state, DownloadState.failed);
    expect(row.lastError, contains('incomplete'));
  });

  test('the size check applies to a small source fetched as it is', () async {
    await track('s7', suffix: 'mp3', bitRate: 128, size: 9000);
    await repo.pin(PinTargetType.track, 's7', quality: AudioQuality.high);
    await manager.reconcile();

    completeWith('s7', 'ID3'.codeUnits, size: 5000);
    await manager.settled();

    final row = await rowOf('s7');
    expect(row.state, DownloadState.failed);
    expect(row.lastError, contains('incomplete'));
  });

  test('Data saver reads the capped quality: an MP3 over the cap is transcoded',
      () async {
    policy =
        const DownloadPolicy(wifiOnly: false, onWifi: false, dataSaver: true);
    await track('s8', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's8', quality: AudioQuality.high);
    await manager.reconcile();

    final req = transport.requestFor('s8');
    expect(req.url.queryParameters['format'], 'opus');
    expect(req.url.queryParameters['maxBitRate'], '48');
    expect(req.relativePath, 'downloads/$serverId/s8.opus');

    completeWith('s8', 'OggS'.codeUnits);
    await manager.settled();
    final row = await rowOf('s8');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.quality, 'opus48');
  });

  test('Data saver keeps a source under the capped rate as it is', () async {
    policy =
        const DownloadPolicy(wifiOnly: false, onWifi: false, dataSaver: true);
    await track('s9', suffix: 'mp3', bitRate: 32);
    await repo.pin(PinTargetType.track, 's9', quality: AudioQuality.high);
    await manager.reconcile();

    expect(
        transport.requestFor('s9').relativePath, 'downloads/$serverId/s9.mp3');
  });

  test('a task an older build handed over completes into the true name',
      () async {
    await track('s10', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's10', quality: AudioQuality.high);
    // The row and the task an older build left: the old task name, the file named after the codec although it fetched the MP3.
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's10',
          state: const Value(DownloadState.downloading),
          quality: const Value('opus160'),
          updatedAtMs: 0,
        ));
    await transport.start(TransferRequest(
      taskId: 'enc:$serverId:s10',
      url: Uri.parse('https://srv/download?id=s10'),
      relativePath: 'downloads/$serverId/s10.opus',
      qualityId: 'opus160',
    ));

    completeWith('s10', 'ID3'.codeUnits);
    await manager.settled();

    final row = await rowOf('s10');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, '/app/downloads/$serverId/s10.mp3');
    expect(transport.files.keys, contains('/app/downloads/$serverId/s10.mp3'));
    expect(transport.files.keys,
        isNot(contains('/app/downloads/$serverId/s10.opus')),
        reason: 'the old name is not left behind');
  });

  test('a refresh that changes the format replaces the old copy', () async {
    await track('s11', suffix: 'flac', bitRate: 900);
    await repo.pin(PinTargetType.track, 's11', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s11', 'OggS'.codeUnits);
    await manager.settled();
    final old = (await rowOf('s11')).localPath!;
    expect(old, endsWith('.opus'));

    // The server now has a small MP3 of the same song: the refresh fetches it as it is.
    await (db.update(db.tracks)..where((t) => t.id.equals('s11'))).write(
      const TracksCompanion(
        suffix: Value('mp3'),
        bitRate: Value(128),
        audioKey: Value('key-s11-new'),
      ),
    );
    await manager.reconcile();

    expect(transport.requestFor('s11').relativePath,
        'downloads/$serverId/s11.mp3.new');
    completeWith('s11', 'ID3'.codeUnits, size: 9000);
    await manager.settled();

    final row = await rowOf('s11');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, '/app/downloads/$serverId/s11.mp3');
    expect(transport.deleted, contains(old),
        reason: 'the .opus copy is not left as an orphan');
  });

  test('Remove takes the file whatever extension it has, and the .new halves',
      () async {
    await track('s12', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's12', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s12', 'ID3'.codeUnits);
    await manager.settled();
    final path = (await rowOf('s12')).localPath!;
    // Half-made refreshes a Stop could leave: one of this format, one of another.
    transport.files['$path.new'] = 100;
    transport.files['/app/downloads/$serverId/s12.opus.new'] = 100;

    await repo.unpin(PinTargetType.track, 's12');
    await manager.reconcile(immediateRemoval: true);

    expect(await repo.rowsFor(['s12']), isEmpty);
    expect(transport.deleted, contains(path));
    expect(transport.deleted, contains('$path.new'));
    expect(
        transport.deleted, contains('/app/downloads/$serverId/s12.opus.new'));
  });

  test('a refresh that brings an error page keeps the good copy', () async {
    await track('s14', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's14', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s14', 'ID3'.codeUnits, size: 4000);
    await manager.settled();
    final copy = (await rowOf('s14')).localPath!;

    // The song changed on the server: a refresh is planned.
    await (db.update(db.tracks)..where((t) => t.id.equals('s14')))
        .write(const TracksCompanion(audioKey: Value('key-s14-new')));
    await manager.reconcile();
    final refresh = transport.requestFor('s14');
    expect(refresh.relativePath, endsWith('.new'));

    // The server answers the refresh with an error page, not audio.
    transport.complete('s14', size: 5000);
    transport.heads['/app/${refresh.relativePath}'] = '<html>'.codeUnits;
    await manager.settled();

    final row = await rowOf('s14');
    expect(transport.files[copy], 4000,
        reason: 'the good copy is not replaced by an error page');
    expect(row.state, DownloadState.done,
        reason: 'the old copy stays playable');
    expect(row.localPath, copy);
  });

  test('a row that failed with the old error is downloaded again by Try again',
      () async {
    await track('s13', suffix: 'mp3', bitRate: 128);
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's13',
          state: const Value(DownloadState.failed),
          quality: const Value('opus160'),
          lastError:
              const Value('The server did not send audio (opus expected)'),
          attempts: const Value(1),
          updatedAtMs: 0,
        ));
    await repo.pin(PinTargetType.track, 's13', quality: AudioQuality.high);

    await manager.retryFailed();

    expect(transport.requestFor('s13').relativePath,
        'downloads/$serverId/s13.mp3');
    completeWith('s13', 'ID3'.codeUnits);
    await manager.settled();
    final row = await rowOf('s13');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
  });
}
