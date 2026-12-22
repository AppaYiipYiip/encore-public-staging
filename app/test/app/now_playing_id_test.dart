import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/core/clock.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_http.dart';
import '../support/test_app.dart';

/// AUDIT B-91: the music server is only ever told about its own song ids, and
/// nothing otherwise. A song of an Encore phone is a ref (`sr_...`) the music
/// server has never heard of; when the server keeps a file of it, the file's id
/// is the one it knows.
void main() {
  late AppDatabase db;
  late int serverId;
  late FakeHttpAdapter adapter;
  late ServerSession session;

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await Seed.library(db);
    adapter = FakeHttpAdapter(routes: {
      'ping': (_) => FakeResponse.json(subsonicOk({})),
      'scrobble': (_) => FakeResponse.json(subsonicOk({})),
    });
    final server = (await db.select(db.servers).get()).first;
    session = await ServerSession.create(
      verifyAddresses: false,
      db: db,
      server: server,
      password: 'x',
      dio: fakeDio(adapter),
    );
  });

  tearDown(() async {
    await session.dispose();
    await db.close();
  });

  SessionPlayRecorder recorder(
          {Future<String?> Function(QueueItem)? resolveStreamed}) =>
      SessionPlayRecorder(
        db: db,
        serverId: serverId,
        session: () => session,
        clock: FakeClock(DateTime.utc(2026, 10, 15, 12)),
        resolveStreamed: resolveStreamed,
      );

  /// The ids the music server was told, one per "now playing" it got.
  List<String?> sentIds() => [
        for (final r in adapter.requests)
          if (r.apiMethod == 'scrobble') r.param('id'),
      ];

  const plain = QueueItem(uid: 1, id: 'al1-t1', title: 'Opening Kodama');

  test('a plain library song pings now-playing with the id the server knows',
      () async {
    await recorder().nowPlaying(plain);

    expect(sentIds(), ['al1-t1']);
  });

  test('an Encore ref pings with the music server file id it maps to',
      () async {
    await (db.update(db.tracks)..where((t) => t.id.equals('al1-t1'))).write(
        const TracksCompanion(isRef: Value(true), fileId: Value('nav-77')));

    await recorder().nowPlaying(plain);

    expect(sentIds(), ['nav-77'],
        reason: 'the music server knows the kept file, not the ref');
  });

  test('an Encore ref with no kept file tells the music server nothing',
      () async {
    await (db.update(db.tracks)..where((t) => t.id.equals('al1-t1')))
        .write(const TracksCompanion(isRef: Value(true)));

    await recorder().nowPlaying(plain);

    expect(sentIds(), isEmpty,
        reason: 'a downloaded-only song is not the music server\'s');
  });

  test('a song streamed from the catalogue tells the music server nothing',
      () async {
    await recorder().nowPlaying(QueueItem.streamed(
      uid: 2,
      id: 'cat-9',
      title: 'Opening Kodama',
      uri: Uri.parse('http://svc/api/play/abc/audio'),
    ));

    expect(sentIds(), isEmpty, reason: 'a catalogue id is not its own');
  });

  QueueItem streamed() => QueueItem.streamed(
        uid: 2,
        id: 'cat-9',
        title: 'Opening Kodama',
        artist: 'Alcest',
        album: 'Kodama',
        uri: Uri.parse('http://svc/api/play/abc/audio'),
      );

  test('a streamed song counts by the library copy it was imported as',
      () async {
    await recorder(resolveStreamed: (_) async => 'al1-t1')
        .nowPlaying(streamed());

    expect(sentIds(), ['al1-t1'],
        reason: 'the music server knows the copy in the library');
  });

  test('a streamed song whose library copy is a kept ref pings the file id',
      () async {
    await (db.update(db.tracks)..where((t) => t.id.equals('al1-t1'))).write(
        const TracksCompanion(isRef: Value(true), fileId: Value('nav-77')));

    await recorder(resolveStreamed: (_) async => 'al1-t1')
        .nowPlaying(streamed());

    expect(sentIds(), ['nav-77']);
  });

  test('a streamed song whose library copy is a ref with no file tells nothing',
      () async {
    await (db.update(db.tracks)..where((t) => t.id.equals('al1-t1')))
        .write(const TracksCompanion(isRef: Value(true)));

    await recorder(resolveStreamed: (_) async => 'al1-t1')
        .nowPlaying(streamed());

    expect(sentIds(), isEmpty);
  });

  test('a library id it cannot place tells the music server nothing', () async {
    await recorder(resolveStreamed: (_) async => 'nowhere')
        .nowPlaying(streamed());

    expect(sentIds(), isEmpty);
  });

  test('an entry under a music-server id from before the move pings that id',
      () async {
    await (db.update(db.tracks)..where((t) => t.id.equals('al1-t1'))).write(
        const TracksCompanion(isRef: Value(true), fileId: Value('old-nav-9')));

    await recorder().nowPlaying(
        const QueueItem(uid: 3, id: 'old-nav-9', title: 'Opening Kodama'));

    expect(sentIds(), ['old-nav-9'],
        reason: 'the ref keeping that file answers for the old id (B-146)');
  });
}
