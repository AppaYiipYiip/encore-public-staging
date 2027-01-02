import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/api/lrclib_client.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/repos/lyrics_repository.dart';
import 'package:encore/data/repos/plain_server_lyrics.dart';
import 'package:encore/data/repos/web_lyrics.dart';
import 'package:encore/domain/lyrics.dart';
import 'package:encore/features/downloads/lyrics_for_downloads.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_http.dart';
import '../support/test_app.dart';

/// "Download the songs and the lyrics": a song that reaches the phone brings
/// its lyrics with it, so the lyrics screen works offline.
void main() {
  late AppDatabase db;
  late int serverId;
  late FakeHttpAdapter lrclib;
  late ProviderContainer container;
  var network = NetworkKind.wifi;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    network = NetworkKind.wifi;
    db = AppDatabase(NativeDatabase.memory());
    serverId = await Seed.library(db);
    lrclib = FakeHttpAdapter(routes: {
      'get': (_) => const FakeResponse.json({
            'plainLyrics': 'la la la',
            'syncedLyrics': null,
          }),
      // A plain exact record is no longer the end of the search (B-103): LRCLIB is asked for a synced one too.
      'search': (_) => const FakeResponse.json(<Object>[]),
    });
  });

  tearDown(() async {
    container.dispose();
    await db.close();
  });

  Future<void> download(String trackId) =>
      db.into(db.downloads).insertOnConflictUpdate(DownloadsCompanion.insert(
            serverId: serverId,
            trackId: trackId,
            updatedAtMs: 0,
            state: const Value(2),
          ));

  ProviderContainer build({WebLyrics? web, List<Duration>? backoff}) {
    container = ProviderContainer(overrides: [
      if (backoff != null) lyricsBackoffProvider.overrideWithValue(backoff),
      databaseProvider.overrideWithValue(db),
      networkKindProvider.overrideWith((ref) => Stream.value(network)),
      lyricsRepositoryProvider.overrideWith(
        (ref) => LyricsRepository(
          db: db,
          serverId: serverId,
          web: web ?? LrcLibWebLyrics(LrcLibClient(dio: fakeDio(lrclib))),
        ),
      ),
    ]);
    container.listen(lyricsForDownloadsProvider, (_, __) {});
    return container;
  }

  Future<void> until(bool Function() done) async {
    for (var i = 0; i < 300 && !done(); i++) {
      await Future<void>.delayed(const Duration(milliseconds: 20));
    }
  }

  Future<int> cachedCount() async => (await db.select(db.lyrics).get()).length;

  test('lyrics of a downloaded song are fetched and cached', () async {
    await download('al1-t1');
    build();

    await until(() => lrclib.requests.isNotEmpty);
    await Future<void>.delayed(const Duration(milliseconds: 100));

    expect(lrclib.count('get'), 1);
    expect(await cachedCount(), 1);
    final row = (await db.select(db.lyrics).get()).single;
    expect(row.trackId, 'al1-t1');
    expect(row.body, contains('la la la'));
  });

  test('a song whose lyrics are already cached is not asked about again',
      () async {
    await db.into(db.lyrics).insert(LyricsCompanion.insert(
          serverId: serverId,
          trackId: 'al1-t1',
          kind: 'plain',
          body: '["cached"]',
          fetchedAtMs: DateTime.now().millisecondsSinceEpoch,
        ));
    await download('al1-t1');
    build();

    await Future<void>.delayed(const Duration(milliseconds: 500));

    expect(lrclib.requests, isEmpty);
  });

  test('songs downloaded later are picked up too', () async {
    build();
    await download('al2-t1');
    await until(() => lrclib.requests.isNotEmpty);
    await download('al2-t2');
    await until(() => lrclib.count('get') >= 2);

    expect(lrclib.count('get'), 2);
  });

  test('nothing is fetched while offline', () async {
    network = NetworkKind.none;
    await download('al1-t1');
    build();

    await Future<void>.delayed(const Duration(milliseconds: 400));

    expect(lrclib.requests, isEmpty);
  });

  test('on mobile data it waits when downloads are Wi-Fi only', () async {
    network = NetworkKind.mobile; // wifiOnlyDownloads defaults to true
    await download('al1-t1');
    build();

    await Future<void>.delayed(const Duration(milliseconds: 400));

    expect(lrclib.requests, isEmpty);
  });

  test('a song whose service does not answer is not asked again and again',
      () async {
    final web = _DeadForOneSong('al1-t1');
    await download('al1-t1');
    await download('al2-t1');
    build(web: web);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(web.asked.where((id) => id == 'al1-t1').length, 1,
        reason:
            'it waits longer than the server\'s moment before asking again');
    expect(web.asked, contains('al2-t1'),
        reason: 'one stuck song does not hold back the others');
  });

  test('after the last pause the stuck song is left for the next start',
      () async {
    final web = _DeadForOneSong('al1-t1');
    await download('al1-t1');
    build(web: web, backoff: const [
      Duration(milliseconds: 100),
      Duration(milliseconds: 100),
    ]);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(web.asked.length, 3);
  });

  test('a source that asks to wait is retried, not dropped', () async {
    // The server's 12 outside looks a minute: the 13th song is refused with
    // retryAfterMs. The song must go back in the queue, not be forgotten.
    final web = _FlakyWebLyrics();
    await download('al1-t1');
    await download('al2-t1');
    build(web: web);

    await until(() => web.asked.contains('al2-t1'));

    expect(web.asked.where((id) => id == 'al1-t1').length, 2,
        reason: 'the refused song was asked again after the wait');
    expect(web.asked.where((id) => id == 'al2-t1').length, 1);
  });
}

/// The service does not answer for [stuck]: the server says "busy, come back in a moment" every time.
class _DeadForOneSong extends WebLyrics {
  _DeadForOneSong(this.stuck);

  final String stuck;
  final List<String> asked = [];

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    asked.add(trackId);
    if (trackId == stuck) {
      return const Err(ServerFailure('The lyrics service is busy.',
          statusCode: 503, code: 'source_busy', retryAfterMs: 50));
    }
    return const Ok(TrackLyrics(
        lines: [LyricLine(startMs: null, text: 'words')],
        synced: false,
        source: 'lrclib'));
  }

  @override
  bool get answerIsFinal => true;
}

/// Fails the first look with the server's rate limit, then answers.
class _FlakyWebLyrics extends WebLyrics {
  final List<String> asked = [];
  var _refused = false;

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    asked.add(trackId);
    if (!_refused) {
      _refused = true;
      return const Err(ServerFailure('That is a lot of lyrics at once.',
          statusCode: 429, code: 'rate_limited', retryAfterMs: 50));
    }
    return Ok(TrackLyrics(
      lines: [LyricLine(startMs: null, text: 'words of $trackId')],
      synced: false,
      source: 'lrclib',
    ));
  }

  @override
  bool get answerIsFinal => true;
}
