import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/downloads/download_manager.dart';
import 'package:encore/data/downloads/download_planner.dart' show DownloadState;
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/downloads/download_providers.dart'
    show downloadAddress;
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_disk_space.dart';
import '../../support/fake_download_transport.dart';

// DLD-16's acceptance as one matrix: at EACH option, a FLAC, a 320 kbps MP3, a
// 128 kbps MP3, a 128 kbps M4A and a 128 kbps Opus are downloaded. What a test
// can show is checked here: all five arrive, the name matches the contents,
// Compatible gives five MP3, and Original is the server's own file at its size.
// What it cannot show: that the files PLAY (no decoder), and the rate the
// server's encoder really makes (the app only asks for maxBitRate).

const _mp3Head = [0x49, 0x44, 0x33]; // "ID3"
const _opusHead = [0x4F, 0x67, 0x67, 0x53]; // "OggS"
const _flacHead = [0x66, 0x4C, 0x61, 0x43]; // "fLaC"
final _m4aHead = [0, 0, 0, 0x20, ...'ftypM4A '.codeUnits];

class _Source {
  const _Source(this.name, this.suffix, this.bitRate, this.head);
  final String name;
  final String suffix;
  final int bitRate;
  final List<int> head;
}

final _sources = <_Source>[
  _Source('FLAC', 'flac', 900, _flacHead),
  _Source('320 MP3', 'mp3', 320, _mp3Head),
  _Source('128 MP3', 'mp3', 128, _mp3Head),
  _Source('128 M4A', 'm4a', 128, _m4aHead),
  _Source('128 Opus', 'opus', 128, _opusHead),
];

/// The first bytes a real file of [format] has (what a faithful server answers
/// with for a transcode).
List<int> _headOf(String format) => switch (format) {
      'mp3' => _mp3Head,
      'opus' => _opusHead,
      'm4a' => _m4aHead,
      'flac' => _flacHead,
      _ => throw ArgumentError.value(format, 'format'),
    };

/// What a head really is, read here, NOT through the app's own check: a test of
/// the acceptance must not ask the code under test what the file is.
String? _formatOf(List<int> head) {
  bool starts(List<int> magic) {
    if (head.length < magic.length) return false;
    for (var i = 0; i < magic.length; i++) {
      if (head[i] != magic[i]) return false;
    }
    return true;
  }

  if (starts(_flacHead)) return 'flac';
  if (starts(_opusHead)) return 'opus';
  if (starts(_mp3Head)) return 'mp3';
  if (head.length >= 8 && String.fromCharCodes(head.sublist(4, 8)) == 'ftyp') {
    return 'm4a';
  }
  if (head.length >= 2 && head[0] == 0xFF && (head[1] & 0xE0) == 0xE0) {
    return 'mp3';
  }
  return null;
}

String _extensionOf(String path) => path.split('/').last.split('.').last;

/// The same decision the app's own provider makes, through the app's own
/// function: never a second copy of the rule in the test.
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

void main() {
  late AppDatabase db;
  late FakeClock clock;
  late DownloadsRepository repo;
  late FakeDownloadTransport transport;
  late DownloadManager manager;
  late int serverId;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    clock = FakeClock(DateTime.utc(2026, 12, 22, 10));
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
      policy: () => const DownloadPolicy(),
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
          {required String suffix, required int bitRate, required int size}) =>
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

  for (final quality in AudioQuality.values) {
    test('DLD-16: five sources at ${quality.id} arrive under a true name',
        () async {
      var n = 0;
      for (final source in _sources) {
        final id = '${quality.id}-${source.suffix}-${source.bitRate}-$n';
        final size = 8000 + n * 500;
        n++;
        await track(id,
            suffix: source.suffix, bitRate: source.bitRate, size: size);
        await repo.pin(PinTargetType.track, id, quality: quality);
        await manager.reconcile();

        final req = transport.requestFor(id);
        final transcode = req.url.path == '/stream';
        // What the server would answer: its own file for the original address,
        // a file of the format asked for when transcoding.
        final head = transcode
            ? _headOf(req.url.queryParameters['format']!)
            : source.head;
        transport.complete(id, size: size);
        transport.heads['/app/${req.relativePath}'] = head;
        await manager.settled();

        final row = await rowOf(id);
        expect(row.state, DownloadState.done,
            reason: '${source.name} at ${quality.id}: ${row.lastError ?? ''}');
        final path = row.localPath!;
        expect(transport.files.containsKey(path), isTrue,
            reason: '${source.name}: the file is on the phone');
        final ext = _extensionOf(path);
        final contents = _formatOf(head);
        // The same family under two names (Ogg carrying Opus).
        final matches = contents == ext || (contents == 'opus' && ext == 'ogg');
        expect(matches, isTrue,
            reason: '${source.name} at ${quality.id}: named .$ext, '
                'contents $contents');
        expect(row.bytes, size, reason: 'the size recorded is the file\'s');

        if (quality == AudioQuality.compatible) {
          expect(ext, 'mp3',
              reason: '${source.name}: Compatible writes MP3, always');
          expect(contents, 'mp3',
              reason: '${source.name}: and the file really is MP3');
        }
        if (quality == AudioQuality.original) {
          expect(req.url.path, '/download',
              reason: 'Original is the server\'s own file');
          expect(ext, source.suffix);
          expect(row.bytes, size,
              reason: 'Original is the server\'s file, same size');
        }
        if (transcode) {
          // The app's half of "no converted file is more than 25 % above the
          // rate": it asks for the chosen rate. The encoded rate is the
          // server's, and is not measured here.
          expect(req.url.queryParameters['maxBitRate'],
              quality.bitRate.toString());
          expect(req.url.queryParameters['format'], quality.format);
        }
      }
    });
  }
}
