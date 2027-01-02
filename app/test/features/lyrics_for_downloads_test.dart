import 'dart:async';

import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/api/lrclib_client.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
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

  /// [otherWeb]: the web source of any other server; giving it makes the repository follow the server in use.
  ProviderContainer build(
      {WebLyrics? web, WebLyrics? otherWeb, List<Duration>? pauses}) {
    container = ProviderContainer(overrides: [
      if (pauses != null) lyricsPausesProvider.overrideWithValue(pauses),
      databaseProvider.overrideWithValue(db),
      networkKindProvider.overrideWith((ref) => Stream.value(network)),
      lyricsRepositoryProvider.overrideWith((ref) {
        final inUse = otherWeb == null
            ? serverId
            : ref.watch(activeServerProvider).value?.id;
        if (inUse == null) return null;
        return LyricsRepository(
          db: db,
          serverId: inUse,
          web: inUse != serverId
              ? otherWeb
              : web ?? LrcLibWebLyrics(LrcLibClient(dio: fakeDio(lrclib))),
        );
      }),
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

  const many = [
    'al1-t1',
    'al1-t4',
    'al2-t1',
    'al2-t3',
    'al3-t1',
    'al3-t3',
    'al4-t1',
    'al5-t1',
  ];

  test('a lyrics service that does not answer is not asked song after song',
      () async {
    final service = _DeadLyricsService();
    for (final id in many) {
      await download(id);
    }
    build(web: service.web);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(service.asks, 1, reason: 'then the whole worker waits');
  });

  test('nor for a synced copy of the plain words the phone already keeps',
      () async {
    final service = _DeadLyricsService();
    for (final id in many) {
      await db.into(db.lyrics).insert(LyricsCompanion.insert(
            serverId: serverId,
            trackId: id,
            kind: 'plain',
            body: 'kept words',
            fetchedAtMs: 0,
          ));
      await download(id);
    }
    build(web: service.web);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(service.asks, 1);
  });

  test('a song the service never answers for does not hold back the others',
      () async {
    final web = _DeadForOneSong('al1-t1', failOnce: 'al2-t1');
    await download('al1-t1');
    await download('al2-t1');
    build(web: web, pauses: const [Duration(milliseconds: 500)]);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(await cachedCount(), 1, reason: 'al2-t1 got its words');
    expect(web.asked.where((id) => id == 'al1-t1').length, lessThanOrEqualTo(7),
        reason: 'once a pause, no more');
  });

  test('after a long outage every queued song still gets its words', () async {
    // Long enough for each song to have failed three times.
    final web = _Recovering(6);
    await download('al1-t1');
    await download('al2-t1');
    build(web: web, pauses: const [Duration(milliseconds: 50)]);

    await Future<void>.delayed(const Duration(seconds: 3));

    expect(await cachedCount(), 2);
  });

  group('after a switch to another server', () {
    late int otherId;

    /// A second server on the phone whose songs carry the same ids.
    Future<void> addOtherServer(List<String> downloaded) async {
      otherId = await db.into(db.servers).insert(ServersCompanion.insert(
            name: 'Other server',
            username: 'ann',
            endpointsJson: '[]',
            createdAtMs: 0,
          ));
      for (final id in downloaded) {
        final track = await (db.select(db.tracks)
              ..where((t) => t.serverId.equals(serverId) & t.id.equals(id)))
            .getSingle();
        await db.into(db.tracks).insert(track.copyWith(serverId: otherId));
        await db.into(db.downloads).insert(DownloadsCompanion.insert(
              serverId: otherId,
              trackId: id,
              updatedAtMs: 0,
              state: const Value(2),
            ));
      }
    }

    Future<void> switchOver() =>
        (db.update(db.servers)..where((s) => s.id.equals(otherId)))
            .write(const ServersCompanion(lastUsedAtMs: Value(1)));

    Future<List<String>> keptThere() async => [
          for (final row in await (db.select(db.lyrics)
                ..where((l) => l.serverId.equals(otherId)))
              .get())
            row.trackId,
        ];

    test('a song with an id already done on the first is fetched', () async {
      await download('al1-t1');
      await addOtherServer(['al1-t1']);
      build(web: _Recovering(0), otherWeb: _Recovering(0));
      await Future<void>.delayed(const Duration(milliseconds: 800));

      await switchOver();
      await Future<void>.delayed(const Duration(seconds: 2));

      expect(await keptThere(), ['al1-t1']);
    });

    test('the pause the first one earned is not waited out', () async {
      await download('al1-t1');
      await addOtherServer(['al3-t1']);
      final dead = _Recovering(1000);
      build(web: dead, otherWeb: _Recovering(0));
      await Future<void>.delayed(const Duration(milliseconds: 800));
      expect(dead.asks, 1, reason: 'the worker is in its first pause');

      await switchOver();
      await Future<void>.delayed(const Duration(seconds: 2));

      expect(await keptThere(), ['al3-t1']);
    });

    test('a look still out at the first one does not hold it up', () async {
      await download('al1-t1');
      await addOtherServer(['al3-t1']);
      final gate = Completer<void>();
      build(web: _Recovering(1000, gate: gate), otherWeb: _Recovering(0));
      await Future<void>.delayed(const Duration(milliseconds: 800));

      await switchOver();
      await Future<void>.delayed(const Duration(seconds: 2));
      expect(await keptThere(), ['al3-t1']);

      gate.complete();
      await Future<void>.delayed(const Duration(milliseconds: 200));
    });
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

/// The Encore server's lyrics route while the lyrics service does not answer, as the real one behaves (`lyrics.py`): a failed look is a
/// `502` with no time to wait; after three in a row the service rests, and every ask is a `503` that says how long.
class _DeadLyricsService {
  _DeadLyricsService() {
    adapter.fallback = _answer;
  }

  final adapter = FakeHttpAdapter();
  var _failures = 0;
  DateTime? _restUntil;

  int get asks => adapter.requests.length;

  late final WebLyrics web = ServerWebLyrics(
      EncoreApi(
          dio: fakeDio(adapter),
          baseUrl: () => Uri.parse('http://home.test'),
          auth: () => const {}),
      listsLyrics: () => true);

  FakeResponse _answer(RecordedRequest request) {
    final left = _restUntil?.difference(DateTime.now()).inMilliseconds ?? 0;
    if (left > 0) return _refusal(503, 'source_busy', left);
    if (++_failures >= 3) {
      _restUntil = DateTime.now().add(const Duration(milliseconds: 500));
    }
    return _refusal(502, 'source_unreachable', null);
  }

  FakeResponse _refusal(int status, String code, int? retryAfterMs) =>
      FakeResponse.json({
        'error': {
          'code': code,
          'message': 'no lyrics just now',
          'retryAfterMs': retryAfterMs,
        },
      }, status: status);
}

/// The service gives no answer to the first [deadAsks] looks, and answers every one after.
class _Recovering extends WebLyrics {
  _Recovering(this.deadAsks, {this.gate});

  final int deadAsks;

  /// When there, no look answers before it completes.
  final Completer<void>? gate;
  var asks = 0;

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    final look = ++asks;
    await gate?.future;
    if (look <= deadAsks) {
      return const Err(ServerFailure('The lyrics service did not answer.',
          statusCode: 502, code: 'source_unreachable'));
    }
    return const Ok(TrackLyrics(
        lines: [LyricLine(startMs: null, text: 'words')],
        synced: false,
        source: 'lrclib'));
  }

  @override
  bool get answerIsFinal => true;
}

/// The service gives no answer for [stuck], one time none for [failOnce], and answers every other look.
class _DeadForOneSong extends WebLyrics {
  _DeadForOneSong(this.stuck, {this.failOnce});

  final String stuck;
  final String? failOnce;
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
    if (trackId == stuck ||
        (trackId == failOnce &&
            asked.where((id) => id == trackId).length == 1)) {
      return const Err(ServerFailure('The lyrics service did not answer.',
          statusCode: 502, code: 'source_unreachable'));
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
