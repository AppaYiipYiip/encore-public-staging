import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/api/lrclib_client.dart';
import 'package:encore/data/api/opensubsonic/opensubsonic_client.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/repos/lyrics_repository.dart';
import 'package:encore/data/repos/plain_server_lyrics.dart';
import 'package:encore/data/repos/web_lyrics.dart';
import 'package:encore/domain/lyrics.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_http.dart';
import '../../support/test_app.dart';

/// Found on a friend's phone (2026-10-17): the lyrics of "Burden" by Opeth were
/// not tappable. The song's file carries plain lyrics, which the server hands
/// over and which then won without LRCLIB ever being asked for the synced
/// version it has; and LRCLIB was only asked for an exact match (artist, title,
/// album and length all identical), so a different album title found nothing.
void main() {
  late AppDatabase db;
  late int serverId;
  late FakeHttpAdapter subsonic;
  late FakeHttpAdapter lrclib;

  const plain = ['Every line', 'of the plain text'];

  Map<String, Object?> serverLyrics({required bool synced}) => subsonicOk({
        'lyricsList': {
          'structuredLyrics': [
            {
              'synced': synced,
              'line': [
                for (var i = 0; i < plain.length; i++)
                  {'start': synced ? i * 3000 : 0, 'value': plain[i]},
              ],
            },
          ],
        },
      });

  Map<String, Object?> entry(int seconds,
          {String? synced, String plainText = 'plain only'}) =>
      {
        'trackName': 'Burden',
        'artistName': 'Opeth',
        'albumName': 'Watershed',
        'duration': seconds,
        'syncedLyrics': synced,
        'plainLyrics': plainText,
      };

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await Seed.library(db);
    subsonic = FakeHttpAdapter(routes: {
      'getLyricsBySongId': (_) =>
          FakeResponse.json(serverLyrics(synced: false)),
    });
    lrclib = FakeHttpAdapter(routes: {
      'get': (_) => const FakeResponse.json({'error': 'nothing'}, status: 404),
      'search': (_) => FakeResponse.json([
            entry(254, synced: '[00:01.00] short one'),
            entry(461,
                synced: '[00:02.00] the right one\n[00:06.00] second line'),
            entry(864, synced: '[00:03.00] far too long'),
          ]),
    });
  });

  tearDown(() => db.close());

  LyricsRepository repo() => LyricsRepository(
        db: db,
        serverId: serverId,
        server: OpenSubsonicClient(
          dio: fakeDio(subsonic),
          baseUrl: () => Uri.parse('http://server'),
          credentials:
              const SubsonicCredentials(username: 'marwa', password: 'x'),
        ),
        web: LrcLibWebLyrics(LrcLibClient(dio: fakeDio(lrclib))),
      );

  Future<TrackLyrics?> load(LyricsRepository r, {int seconds = 462}) => r.load(
        trackId: 'al4-t2',
        title: 'Burden',
        artist: 'Opeth',
        album: 'Watershed (Special Edition)',
        durationSec: seconds,
      );

  test(
      'plain lyrics on the server are replaced by the synced ones LRCLIB has '
      '(so a line can be tapped)', () async {
    final lyrics = await load(repo());

    expect(lyrics!.synced, isTrue);
    expect(lyrics.lines.first.text, 'the right one');
    expect(lyrics.source, 'lrclib');
  });

  test('when LRCLIB has nothing synced, the server\'s plain lyrics stay',
      () async {
    lrclib.routes['search'] =
        (_) => FakeResponse.json([entry(461), entry(257)]);

    final lyrics = await load(repo());

    expect(lyrics!.synced, isFalse);
    expect(lyrics.lines.map((l) => l.text), plain);
    expect(lyrics.source, 'server');
  });

  test('synced lyrics on the server are kept and LRCLIB is not asked',
      () async {
    subsonic.routes['getLyricsBySongId'] =
        (_) => FakeResponse.json(serverLyrics(synced: true));

    final lyrics = await load(repo());

    expect(lyrics!.synced, isTrue);
    expect(lyrics.source, 'server');
    expect(lrclib.requests, isEmpty);
  });

  test('a version of another length (a live cut, a remix) is not used',
      () async {
    final lyrics = await load(repo(), seconds: 120);

    expect(lyrics!.source, 'server',
        reason: 'nothing near 2 minutes: the server\'s own text is the answer');
  });

  test('with no lyrics on the server, the nearest synced version is used',
      () async {
    subsonic.routes['getLyricsBySongId'] =
        (_) => FakeResponse.json(subsonicOk({'lyricsList': {}}));

    final lyrics = await load(repo());

    expect(lyrics!.lines.first.text, 'the right one');
  });

  test('a lookup that works the old way (exact match) still wins first',
      () async {
    lrclib.routes['get'] =
        (_) => FakeResponse.json(entry(462, synced: '[00:01.00] exact line'));

    final lyrics = await load(repo());

    expect(lyrics!.lines.first.text, 'exact line');
    expect(lrclib.count('search'), 0);
  });

  group('the music server is asked with its own song id (F-B03)', () {
    // An Encore song is a ref: `tracks.id` is `sr_...` and the music server
    // knows the kept file by `file_id`. Asking it for the ref finds nothing,
    // so the person's own lyrics never arrived.

    test('a song ref is asked about by its file id, not its Encore id',
        () async {
      await (db.update(db.tracks)..where((t) => t.id.equals('al4-t2'))).write(
          const TracksCompanion(
              isRef: Value(true), fileId: Value('nd-file-42')));

      await load(repo());

      final asked = subsonic.requests
          .singleWhere((r) => r.apiMethod == 'getLyricsBySongId');
      expect(asked.param('id'), 'nd-file-42');
    });

    test('a song ref with no file does not ask the music server', () async {
      await (db.update(db.tracks)..where((t) => t.id.equals('al4-t2')))
          .write(const TracksCompanion(isRef: Value(true)));

      final lyrics = await load(repo());

      expect(subsonic.count('getLyricsBySongId'), 0);
      expect(lyrics!.source, 'lrclib',
          reason: 'nothing on the music server; the web still has words');
    });

    test('a plain music server row is still asked about by its own id',
        () async {
      await load(repo());

      expect(subsonic.requests.single.param('id'), 'al4-t2');
    });
  });

  group(
      'plain lyrics that are kept are looked at again for a synced copy (the owner\'s Opeth "Benighted", 7 Nov 2026)',
      () {
    Future<void> cachePlain({required Duration ago}) =>
        db.into(db.lyrics).insertOnConflictUpdate(LyricsCompanion.insert(
              serverId: serverId,
              trackId: 'al4-t2',
              kind: 'plain',
              body: 'Every line\nof the plain text',
              source: const Value('lrclib'),
              fetchedAtMs:
                  DateTime.now().millisecondsSinceEpoch - ago.inMilliseconds,
            ));

    test(
        'plain lyrics cached two hours ago are replaced by a synced copy LRCLIB has now',
        () async {
      await cachePlain(ago: const Duration(hours: 2));

      final lyrics = await load(repo());

      expect(lyrics!.synced, isTrue, reason: 'a person can tap a line of it');
      expect(lyrics.lines.first.text, 'the right one');
      expect((await repo().cached('al4-t2'))!.synced, isTrue,
          reason: 'and it is kept');
    });

    test('plain lyrics cached five minutes ago are not asked about again',
        () async {
      await cachePlain(ago: const Duration(minutes: 5));

      final lyrics = await load(repo());

      expect(lyrics!.synced, isFalse);
      expect(
          lyrics.lines.map((l) => l.text), ['Every line', 'of the plain text']);
      expect(lrclib.requests, isEmpty);
      expect(subsonic.requests, isEmpty);
    });

    test(
        'a look that finds nothing synced is remembered: the next play does not ask again',
        () async {
      lrclib.routes['search'] = (_) => FakeResponse.json([entry(461)]);
      await cachePlain(ago: const Duration(hours: 2));

      final first = await load(repo());
      final asked = lrclib.requests.length;
      final second = await load(repo());

      expect(first!.synced, isFalse);
      expect(second!.synced, isFalse);
      expect(asked, greaterThan(0), reason: 'the first play looked');
      expect(lrclib.requests.length, asked, reason: 'the second did not');
    });

    test(
        'a service that cannot be reached keeps the plain text, and nothing is thrown',
        () async {
      lrclib.routes['get'] = (_) => const FakeResponse.connectionError();
      lrclib.routes['search'] = (_) => const FakeResponse.connectionError();
      await cachePlain(ago: const Duration(hours: 2));

      final lyrics = await load(repo());

      expect(lyrics!.synced, isFalse);
      expect(lyrics.lines.first.text, 'Every line');
    });

    test(
        'offline (no network allowed) the cached plain text is returned as it is',
        () async {
      await cachePlain(ago: const Duration(hours: 2));

      final lyrics = await repo().load(
          trackId: 'al4-t2',
          title: 'Burden',
          artist: 'Opeth',
          album: 'Watershed',
          durationSec: 462,
          allowNetwork: false);

      expect(lyrics!.synced, isFalse);
      expect(lrclib.requests, isEmpty);
    });
  });

  group(
      'an Encore server is asked through its own API, never the outside '
      'service (REQ-PLR-15)', () {
    late FakeHttpAdapter encore;
    late bool listed;

    setUp(() {
      listed = true;
      // The song's own file has none: the web source is the next step.
      subsonic.routes['getLyricsBySongId'] =
          (_) => FakeResponse.json(subsonicOk({'lyricsList': {}}));
      encore = FakeHttpAdapter(routes: {
        'lyrics': (_) => FakeResponse.json({
              'kind': 'synced',
              'lines': [
                {'ms': 1000, 'text': 'from the server'},
                {'ms': 2000, 'text': 'second line'},
              ],
              'source': 'lrclib',
            }),
      });
    });

    LyricsRepository serverRepo() => LyricsRepository(
          db: db,
          serverId: serverId,
          server: OpenSubsonicClient(
            dio: fakeDio(subsonic),
            baseUrl: () => Uri.parse('http://server'),
            credentials:
                const SubsonicCredentials(username: 'marwa', password: 'x'),
          ),
          web: ServerWebLyrics(
            EncoreApi(
              dio: fakeDio(encore),
              baseUrl: () => Uri.parse('http://server'),
              auth: () => const {'u': 'marwa', 't': 'token', 's': 'salt'},
            ),
            listsLyrics: () => listed,
          ),
        );

    test('the ref id goes to the server, and LRCLIB is never touched',
        () async {
      final lyrics = await load(serverRepo());

      expect(lyrics!.synced, isTrue);
      expect(lyrics.lines.first.text, 'from the server');
      expect(
          encore.requests.single.uri.path, '/encore/api/v1/refs/al4-t2/lyrics');
      expect(lrclib.requests, isEmpty,
          reason: 'the phone never asks the outside service on an Encore '
              'server');
    });

    test(
        'a server that does not list lyrics is not asked, and nothing is '
        'remembered as "none"', () async {
      listed = false;

      expect(await load(serverRepo()), isNull);
      expect(encore.requests, isEmpty,
          reason: 'never try a route the server '
              'did not list');

      listed = true;
      final lyrics = await load(serverRepo());

      expect(lyrics!.lines.first.text, 'from the server',
          reason: 'the earlier answer was not kept as a wrong "none"');
      expect(encore.count('lyrics'), 1);
    });

    test(
        'plain words in the song\'s own file are replaced by the server\'s synced ones (so a line can be tapped)',
        () async {
      subsonic.routes['getLyricsBySongId'] =
          (_) => FakeResponse.json(serverLyrics(synced: false));

      final lyrics = await load(serverRepo());

      expect(lyrics!.synced, isTrue);
      expect(lyrics.lines.first.text, 'from the server');
      expect(lrclib.requests, isEmpty);
    });

    test('a failed look is not remembered as "none"', () async {
      encore.routes['lyrics'] = (_) => FakeResponse.json({
            'error': {
              'code': 'source_unreachable',
              'message': 'The lyrics service did not answer.',
            }
          }, status: 502);

      expect(await load(serverRepo()), isNull);

      encore.routes['lyrics'] = (_) => FakeResponse.json(
          {'kind': 'plain', 'text': 'now it works', 'source': 'lrclib'});
      final lyrics = await load(serverRepo());

      expect(lyrics!.lines.single.text, 'now it works');
      expect(encore.count('lyrics'), 2);
    });

    test('a real "none" from the server is not kept for a day on the phone',
        () async {
      encore.routes['lyrics'] = (_) => FakeResponse.json({'kind': 'none'});

      expect(await load(serverRepo()), isNull);
      expect(await load(serverRepo()), isNull);

      expect(encore.count('lyrics'), 2,
          reason: 'the server keeps the miss itself with its own growing '
              'pause; a day on the phone would hide its next look');
    });

    test('a rate-limited answer is not "none", and the wait is kept', () async {
      encore.routes['lyrics'] = (_) => FakeResponse.json({
            'error': {
              'code': 'rate_limited',
              'message': 'That is a lot of lyrics at once.',
              'retryAfterMs': 5000,
            }
          }, status: 429);
      final repo = serverRepo();

      expect(await load(repo), isNull);

      expect(repo.retryAfterMs, 5000);
      expect(await db.select(db.lyrics).get(), isEmpty,
          reason: 'a refusal is not remembered as "no lyrics"');
    });

    test('a garbage answer is not remembered as "none"', () async {
      encore.routes['lyrics'] = (_) => FakeResponse.json({'kind': 'what'});

      expect(await load(serverRepo()), isNull);

      expect(await db.select(db.lyrics).get(), isEmpty);
    });

    test('a server with lyrics off (404) is not remembered as "none"',
        () async {
      encore.routes['lyrics'] = (_) => FakeResponse.json({
            'error': {
              'code': 'not_found',
              'message': "This server's lyrics are switched off.",
              'details': {'reason': 'lyrics_off'},
            }
          }, status: 404);

      expect(await load(serverRepo()), isNull);

      expect(await db.select(db.lyrics).get(), isEmpty);
    });

    test('an answer kept for one server is never shown for another', () async {
      await load(repo());
      expect(await repo().cached('al4-t2'), isNotNull);

      final other = await db.into(db.servers).insert(ServersCompanion.insert(
            name: 'Other server',
            username: 'marwa',
            endpointsJson: '[]',
            createdAtMs: 1,
          ));
      final elsewhere = LyricsRepository(db: db, serverId: other);

      expect(await elsewhere.cached('al4-t2'), isNull);
      expect(await load(elsewhere), isNull);
    });
  });
}
