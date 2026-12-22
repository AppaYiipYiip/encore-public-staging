import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart' show DownloadState;
import 'package:encore/data/downloads/download_transport.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/downloads/download_providers.dart'
    show downloadAddress;
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

List<int> _utf16le(String text) => [
      for (final unit in text.codeUnits) ...[unit & 0xFF, unit >> 8]
    ];

/// The address side of a download through the app's own decision ([downloadAddress]): the untouched file when the level
/// cannot improve on the source, a transcode otherwise. Never a second copy of the rule: the address and the file's name
/// (both read `AudioQuality.targetFor`) cannot disagree.
Future<Uri> _url(
  String id, {
  AudioQuality quality = AudioQuality.original,
  String? sourceSuffix,
  int? sourceBitRate,
}) async =>
    downloadAddress(
      quality: quality,
      sourceSuffix: sourceSuffix,
      sourceBitRate: sourceBitRate,
      original: Uri.parse('https://srv/download?id=$id'),
      transcode: () => Uri.parse(
          'https://srv/stream?id=$id&format=${quality.format}&maxBitRate=${quality.bitRate}'),
    );

/// A repository whose [markDone] can fail once: a full disk at the moment the
/// row of a finished refresh is written (the file work is already done).
class _FailsMarkDoneOnce extends DownloadsRepository {
  _FailsMarkDoneOnce(super.db, super.serverId, {super.clock});

  bool armed = false;

  @override
  Future<void> markDone(
    String trackId, {
    required String localPath,
    required int bytes,
    required String audioKey,
    String legacyKey = '',
    required String quality,
  }) async {
    if (armed) {
      armed = false;
      throw StateError('database or disk is full');
    }
    return super.markDone(trackId,
        localPath: localPath,
        bytes: bytes,
        audioKey: audioKey,
        legacyKey: legacyKey,
        quality: quality);
  }
}

void main() {
  late AppDatabase db;
  late FakeClock clock;
  late _FailsMarkDoneOnce repo;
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
    repo = _FailsMarkDoneOnce(db, serverId, clock: clock);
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

    final req = transport.requestFor('s9');
    expect(req.url.toString(), 'https://srv/download?id=s9',
        reason: 'the untouched file is asked for, under its own name');
    expect(req.relativePath, 'downloads/$serverId/s9.mp3');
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

  test('a handed-over text page is not renamed into a song', () async {
    await track('s15', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's15', quality: AudioQuality.high);
    // The row and the task an older build left: the codec's name, but the file is an
    // error page that a byte-order mark hides from the first-byte check.
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's15',
          state: const Value(DownloadState.downloading),
          quality: const Value('opus160'),
          updatedAtMs: 0,
        ));
    await transport.start(TransferRequest(
      taskId: 'enc:$serverId:s15',
      url: Uri.parse('https://srv/download?id=s15'),
      relativePath: 'downloads/$serverId/s15.opus',
      qualityId: 'opus160',
    ));

    transport.complete('s15', size: 5000);
    transport.heads['/app/downloads/$serverId/s15.opus'] = [
      0xEF,
      0xBB,
      0xBF,
      ...'<!DOCTYPE html>'.codeUnits,
    ];
    await manager.settled();

    final row = await rowOf('s15');
    expect(row.state, DownloadState.failed, reason: row.lastError ?? '');
    expect(row.lastError, contains('did not send audio'));
    expect(transport.renamed, isEmpty, reason: 'a page is never named a song');
    expect(transport.files.keys,
        isNot(contains('/app/downloads/$serverId/s15.mp3')));
  });

  test('a handed-over file that is not positively audio is not renamed',
      () async {
    await track('s19', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's19', quality: AudioQuality.high);
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's19',
          state: const Value(DownloadState.downloading),
          quality: const Value('opus160'),
          updatedAtMs: 0,
        ));
    await transport.start(TransferRequest(
      taskId: 'enc:$serverId:s19',
      url: Uri.parse('https://srv/download?id=s19'),
      relativePath: 'downloads/$serverId/s19.opus',
      qualityId: 'opus160',
    ));

    // A PNG: not text (so a check that only turns text away would pass it),
    // and not audio either.
    transport.complete('s19', size: 5000);
    transport.heads['/app/downloads/$serverId/s19.opus'] = [
      0x89,
      0x50,
      0x4E,
      0x47,
      0x0D,
      0x0A,
      0x1A,
      0x0A,
    ];
    await manager.settled();

    final row = await rowOf('s19');
    expect(row.state, DownloadState.failed, reason: row.lastError ?? '');
    expect(row.lastError, contains('did not send audio'));
    expect(transport.renamed, isEmpty,
        reason: 'a name is only made true with evidence');
  });

  test('a full disk while the row is written keeps the old copy', () async {
    await track('s16', suffix: 'flac', bitRate: 900);
    await repo.pin(PinTargetType.track, 's16', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s16', 'OggS'.codeUnits, size: 4000);
    await manager.settled();
    final old = (await rowOf('s16')).localPath!;
    expect(old, endsWith('.opus'));

    // The song changed on the server, and the refresh brings another format.
    await (db.update(db.tracks)..where((t) => t.id.equals('s16'))).write(
      const TracksCompanion(
        suffix: Value('mp3'),
        bitRate: Value(128),
        audioKey: Value('key-s16-new'),
      ),
    );
    await manager.reconcile();
    expect(transport.requestFor('s16').relativePath, endsWith('.mp3.new'));

    repo.armed = true; // the file work succeeds, the row cannot be written
    completeWith('s16', 'ID3'.codeUnits, size: 9000);
    await manager.settled();

    final row = await rowOf('s16');
    expect(transport.files[old], 4000,
        reason:
            'the old copy is not deleted before the row records the new one');
    expect(row.localPath, old);
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
  });

  test('a verified song is kept when its name cannot be changed', () async {
    await track('s17', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's17', quality: AudioQuality.high);
    // The row and the task an older build left: named after the codec, the
    // file is the MP3.
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's17',
          state: const Value(DownloadState.downloading),
          quality: const Value('opus160'),
          updatedAtMs: 0,
        ));
    await transport.start(TransferRequest(
      taskId: 'enc:$serverId:s17',
      url: Uri.parse('https://srv/download?id=s17'),
      relativePath: 'downloads/$serverId/s17.opus',
      qualityId: 'opus160',
    ));
    transport.failRename = true;

    completeWith('s17', 'ID3'.codeUnits);
    await manager.settled();

    final row = await rowOf('s17');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, '/app/downloads/$serverId/s17.opus');
    expect(transport.files.keys, contains('/app/downloads/$serverId/s17.opus'));
    expect(transport.deleted, isEmpty, reason: 'the audio is not thrown away');
  });

  test('a verified refresh is kept when the swap fails', () async {
    await track('s18', suffix: 'flac', bitRate: 900);
    await repo.pin(PinTargetType.track, 's18', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s18', 'OggS'.codeUnits, size: 4000);
    await manager.settled();
    final old = (await rowOf('s18')).localPath!;

    await (db.update(db.tracks)..where((t) => t.id.equals('s18'))).write(
      const TracksCompanion(
        suffix: Value('mp3'),
        bitRate: Value(128),
        audioKey: Value('key-s18-new'),
      ),
    );
    await manager.reconcile();
    final refresh = transport.requestFor('s18').relativePath;
    expect(refresh, endsWith('.new'));

    transport.failRename = true;
    completeWith('s18', 'ID3'.codeUnits, size: 9000);
    await manager.settled();

    final row = await rowOf('s18');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, old);
    expect(transport.files[old], 4000, reason: 'the old copy stays');
    expect(transport.files['/app/$refresh'], 9000,
        reason: 'the verified file is not deleted either');
  });

  test('the address and the file name read one decision', () async {
    const cases = [
      ('mp3', 128, AudioQuality.high),
      ('mp3', 320, AudioQuality.high),
      ('aac', 96, AudioQuality.normal),
      ('m4a', 64, AudioQuality.dataSaver),
      ('flac', 900, AudioQuality.high),
      ('opus', 32, AudioQuality.compatible),
    ];
    for (final (suffix, rate, quality) in cases) {
      final target =
          quality.targetFor(sourceSuffix: suffix, sourceBitRate: rate);
      final uri = await _url('x',
          quality: quality, sourceSuffix: suffix, sourceBitRate: rate);
      expect(uri.path, target.original ? '/download' : '/stream',
          reason: '${quality.id} $suffix $rate');
      if (!target.original) {
        expect(uri.queryParameters['format'], quality.format,
            reason: '${quality.id} $suffix $rate');
        expect(uri.queryParameters['maxBitRate'], quality.bitRate.toString(),
            reason: '${quality.id} $suffix $rate');
      }
    }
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

    // The server answers the refresh with an error page, not audio (plain text:
    // no '<' at its start, the shape the old check let through).
    transport.complete('s14', size: 5000);
    transport.heads['/app/${refresh.relativePath}'] =
        '503 Service Unavailable'.codeUnits;
    await manager.settled();

    final row = await rowOf('s14');
    expect(transport.files[copy], 4000,
        reason: 'the good copy is not replaced by an error page');
    expect(row.state, DownloadState.done,
        reason: 'the old copy stays playable');
    expect(row.localPath, copy);
  });

  test('a refresh answered with UTF-16 text without a mark keeps the copy',
      () async {
    await track('s25', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's25', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s25', 'ID3'.codeUnits, size: 4000);
    await manager.settled();
    final copy = (await rowOf('s25')).localPath!;

    // The song changed on the server: a refresh is planned.
    await (db.update(db.tracks)..where((t) => t.id.equals('s25')))
        .write(const TracksCompanion(audioKey: Value('key-s25-new')));
    await manager.reconcile();
    final refresh = transport.requestFor('s25');
    expect(refresh.relativePath, endsWith('.new'));

    // A UTF-16LE message with no byte-order mark: a NUL beside every character,
    // and no '<' at its start (the shape a check that stops at a NUL keeps).
    transport.complete('s25', size: 5000);
    transport.heads['/app/${refresh.relativePath}'] =
        _utf16le('503 Service Unavailable');
    await manager.settled();

    final row = await rowOf('s25');
    expect(transport.files[copy], 4000,
        reason: 'the good copy is not replaced by a text message');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, copy);
  });

  test('a refresh answered with a page holding a NUL keeps the copy', () async {
    await track('s26', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's26', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s26', 'ID3'.codeUnits, size: 4000);
    await manager.settled();
    final copy = (await rowOf('s26')).localPath!;

    await (db.update(db.tracks)..where((t) => t.id.equals('s26')))
        .write(const TracksCompanion(audioKey: Value('key-s26-new')));
    await manager.reconcile();
    final refresh = transport.requestFor('s26');

    transport.complete('s26', size: 5000);
    transport.heads['/app/${refresh.relativePath}'] = [
      ...'503 Service'.codeUnits,
      0x00,
      ...'Unavailable'.codeUnits,
    ];
    await manager.settled();

    final row = await rowOf('s26');
    expect(transport.files[copy], 4000,
        reason: 'the good copy is not replaced by a text message');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, copy);
  });

  test('a first download answered with UTF-16 text is not kept as a song',
      () async {
    await track('s27', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's27', quality: AudioQuality.high);
    await manager.reconcile();

    completeWith('s27', _utf16le('503 Service Unavailable'));
    await manager.settled();

    final row = await rowOf('s27');
    expect(row.state, DownloadState.failed, reason: row.lastError ?? '');
    expect(row.lastError, contains('did not send audio'));
  });

  test('a refresh of an unknown format keeps the copy when a page arrives',
      () async {
    await track('s20', suffix: '', bitRate: 0);
    await repo.pin(PinTargetType.track, 's20', quality: AudioQuality.original);
    await manager.reconcile();
    expect(transport.requestFor('s20').relativePath,
        'downloads/$serverId/s20.audio');
    completeWith('s20', 'ID3'.codeUnits, size: 4000);
    await manager.settled();
    final copy = (await rowOf('s20')).localPath!;

    await (db.update(db.tracks)..where((t) => t.id.equals('s20')))
        .write(const TracksCompanion(audioKey: Value('key-s20-new')));
    await manager.reconcile();
    final refresh = transport.requestFor('s20');
    expect(refresh.relativePath, endsWith('.new'));

    // Nothing can be judged of an unknown format, but a page is never audio.
    transport.complete('s20', size: 5000);
    transport.heads['/app/${refresh.relativePath}'] =
        '<!DOCTYPE html><html>Unauthorized'.codeUnits;
    await manager.settled();

    final row = await rowOf('s20');
    expect(transport.files[copy], 4000,
        reason: 'the good copy is not replaced by a page');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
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

  test('an MP3 behind a printable tag is kept, not read as a page', () async {
    await track('s21', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's21', quality: AudioQuality.high);
    await manager.reconcile();

    // A tag in front of the audio whose bytes are all printable (an ID3v1-style
    // layout): the first 16 bytes alone look like a page, the audio behind them
    // does not.
    completeWith('s21', [
      ...'TAG'.codeUnits,
      ...List.filled(125, 0x41),
      0xFF,
      0xFB,
      0x90,
      0x00,
    ]);
    await manager.settled();

    final row = await rowOf('s21');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
  });

  test('a delete that fails after the row is written leaves the new copy',
      () async {
    await track('s22', suffix: 'flac', bitRate: 900);
    await repo.pin(PinTargetType.track, 's22', quality: AudioQuality.high);
    await manager.reconcile();
    completeWith('s22', 'OggS'.codeUnits, size: 4000);
    await manager.settled();
    final old = (await rowOf('s22')).localPath!;

    // The song changed, and the refresh brings another format.
    await (db.update(db.tracks)..where((t) => t.id.equals('s22'))).write(
      const TracksCompanion(
        suffix: Value('mp3'),
        bitRate: Value(128),
        audioKey: Value('key-s22-new'),
      ),
    );
    await manager.reconcile();
    expect(transport.requestFor('s22').relativePath, endsWith('.mp3.new'));

    // A kill between the row and the old file's delete, or a file in use.
    transport.failDelete.add(old);
    completeWith('s22', 'ID3'.codeUnits, size: 9000);
    await manager.settled();

    final row = await rowOf('s22');
    expect(row.state, DownloadState.done, reason: row.lastError ?? '');
    expect(row.localPath, '/app/downloads/$serverId/s22.mp3',
        reason: 'the row names the new file, which is there');
    expect(transport.files['/app/downloads/$serverId/s22.mp3'], 9000);
    expect(transport.files[old], 4000,
        reason: 'the old file stays (an orphan at worst)');
  });

  test('a first download whose row cannot be written is a failure, not stuck',
      () async {
    await track('s23', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's23', quality: AudioQuality.high);
    // The row and the task an older build left: the codec's name, the MP3 inside.
    await db.into(db.downloads).insert(DownloadsCompanion.insert(
          serverId: serverId,
          trackId: 's23',
          state: const Value(DownloadState.downloading),
          quality: const Value('opus160'),
          updatedAtMs: 0,
        ));
    await transport.start(TransferRequest(
      taskId: 'enc:$serverId:s23',
      url: Uri.parse('https://srv/download?id=s23'),
      relativePath: 'downloads/$serverId/s23.opus',
      qualityId: 'opus160',
    ));

    transport.failRename = true; // the name cannot be made true
    repo.armed = true; // and the row cannot be written either
    completeWith('s23', 'ID3'.codeUnits);
    await manager.settled();

    final row = await rowOf('s23');
    expect(row.state, DownloadState.failed,
        reason: 'never left downloading with no task behind it');
    expect(row.lastError, contains('Could not record'));
    expect(row.localPath, isNull, reason: 'no row points at a file');
    expect(transport.files.keys, contains('/app/downloads/$serverId/s23.opus'),
        reason: 'the audio is kept under the name it has');
  });

  test('a bad file that cannot be deleted still ends its row', () async {
    await track('s24', suffix: 'mp3', bitRate: 128);
    await repo.pin(PinTargetType.track, 's24', quality: AudioQuality.high);
    await manager.reconcile();
    transport.heads['/app/downloads/$serverId/s24.mp3'] =
        '503 Service Unavailable'.codeUnits;
    // A file in use: the delete fails.
    transport.failDelete.add('/app/downloads/$serverId/s24.mp3');
    transport.complete('s24', size: 5000);
    await manager.settled();

    final row = await rowOf('s24');
    expect(row.state, DownloadState.failed,
        reason: 'never left downloading with no task behind it');
    expect(row.lastError, contains('did not send audio'));
  });
}
