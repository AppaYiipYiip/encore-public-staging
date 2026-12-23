// A sync changes the track row while its download runs. The finished file is real
// audio of the song that was asked for, so it is kept and recorded - never deleted
// because the row now describes something else. The transfer's target was fixed
// when it started. (Attack review of 4157f4a2, finding 1; the same test passes on
// origin/main, where the size check reads the transfer's quality.)
import 'dart:io';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/db/open_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart' show DownloadState;
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/downloads/download_providers.dart'
    show downloadAddress;
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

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

/// The race itself, on any database: a FLAC at High is fetched as Opus; a sync
/// then lists a small MP3; the real Opus finishes. It is a finished song.
Future<void> _aTrackThatChangesWhileItsDownloadRuns(AppDatabase db) async {
  final clock = FakeClock(DateTime.utc(2026, 12, 20, 10));
  final serverId = await db.into(db.servers).insert(ServersCompanion.insert(
      name: 'T', username: 'u', endpointsJson: '[]', createdAtMs: 0));
  final repo = DownloadsRepository(db, serverId, clock: clock);
  final transport = FakeDownloadTransport();
  final manager = DownloadManager(
    db: db,
    serverId: serverId,
    repository: repo,
    transport: transport,
    clock: clock,
    policy: () => const DownloadPolicy(),
    urlBuilder: _url,
    diskSpace: FakeDiskSpace(100 * 1024 * 1024 * 1024),
  );
  await manager.start();
  try {
    await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId,
          id: 'race1',
          title: 'race1',
          suffix: const Value('flac'),
          bitRate: const Value(900),
          size: const Value(5000),
          audioKey: const Value('key-race1'),
        ));
    await repo.pin(PinTargetType.track, 'race1', quality: AudioQuality.high);
    await manager.reconcile();
    final req = transport.requestFor('race1');
    expect(req.relativePath, endsWith('.opus'));

    // A sync lands while the transfer runs: the server now lists a small MP3.
    await (db.update(db.tracks)..where((t) => t.id.equals('race1'))).write(
        const TracksCompanion(suffix: Value('mp3'), bitRate: Value(128)));

    transport.complete('race1', size: 4000);
    transport.heads['/app/${req.relativePath}'] = 'OggS'.codeUnits;
    await manager.settled();

    final row = (await repo.rowsFor(['race1'])).single;
    expect(row.state, DownloadState.done,
        reason: 'the finished Opus is real audio: ${row.lastError}');
    expect(transport.deleted, isEmpty,
        reason: 'a real audio file is not deleted');
  } finally {
    await manager.dispose();
  }
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('in memory: a track that changes while its download runs keeps the file',
      () async {
    final db = AppDatabase(NativeDatabase.memory());
    try {
      await _aTrackThatChangesWhileItsDownloadRuns(db);
    } finally {
      await db.close();
    }
  });

  test('over openAppDatabase: the same race keeps the finished file', () async {
    const paths = MethodChannel('plugins.flutter.io/path_provider');
    final folder = await Directory.systemTemp.createTemp('race_open');
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(paths, (call) async => folder.path);
    final db = openAppDatabase();
    try {
      await _aTrackThatChangesWhileItsDownloadRuns(db);
    } finally {
      await db.close();
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(paths, null);
      try {
        await folder.delete(recursive: true);
      } on FileSystemException {
        // The background isolate may still hold the file for a moment.
      }
    }
  });
}
