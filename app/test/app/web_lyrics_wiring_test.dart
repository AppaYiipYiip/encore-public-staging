import 'dart:async';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/server_kind.dart';
import 'package:encore/app/session.dart';
import 'package:encore/app/web_lyrics_wiring.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/repos/web_lyrics.dart';
import 'package:encore/domain/lyrics.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_http.dart';
import '../support/test_app.dart';

/// REQ-PLR-15: an Encore server is asked for lyrics through its own API; the phone's own outside
/// client exists for a plain music server only, and an unknown server gets neither.
void main() {
  EncoreApi encoreApi() => EncoreApi(
        dio: fakeDio(FakeHttpAdapter()),
        baseUrl: () => Uri.parse('http://server'),
        auth: () => const {'u': 'marwa', 't': 'token', 's': 'salt'},
      );

  group('which web lyrics a session gets', () {
    final plain = _PlainWebLyrics();

    test('an Encore server gets the server path, never the outside client', () {
      final web = webLyricsFor(
        kind: ServerKind.encore,
        encoreApi: encoreApi(),
        listsLyrics: () => true,
        plain: () => plain,
      );

      expect(web, isA<ServerWebLyrics>());
    });

    test('a plain music server gets the outside client', () {
      expect(
        webLyricsFor(kind: ServerKind.plain, plain: () => plain),
        same(plain),
      );
    });

    test('a server whose kind is not known yet gets nothing outside', () {
      expect(
        webLyricsFor(kind: ServerKind.detecting, plain: () => plain),
        isNull,
      );
    });

    test('no outside client is handed out when there is none to hand out', () {
      expect(webLyricsFor(kind: ServerKind.plain), isNull);
    });
  });

  group('switching server or account changes the path and the answer', () {
    late AppDatabase db;
    late ServerRow first;
    late ServerRow second;
    late ServerSession plainSession;
    late ServerSession encoreSession;
    late ProviderContainer container;
    late StreamController<ServerRow?> active;
    late _PlainWebLyrics plain;
    ServerSession? current;

    setUp(() async {
      active = StreamController<ServerRow?>();
      plain = _PlainWebLyrics();
      db = AppDatabase(NativeDatabase.memory());
      final firstId = await Seed.library(db);
      final secondId = await db.into(db.servers).insert(ServersCompanion.insert(
            name: 'Other server',
            username: 'marwa',
            endpointsJson: '[{"label":"Home","url":"http://other.test:4540"}]',
            capabilitiesJson: const Value('{"encore": true}'),
            createdAtMs: 1,
          ));
      first = await (db.select(db.servers)..where((s) => s.id.equals(firstId)))
          .getSingle();
      second = await (db.select(db.servers)
            ..where((s) => s.id.equals(secondId)))
          .getSingle();

      final music = FakeHttpAdapter(routes: {
        'getLyricsBySongId': (_) =>
            FakeResponse.json(subsonicOk({'lyricsList': {}})),
      });
      Future<ServerSession> sessionFor(ServerRow row) async {
        final s = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: row,
          password: 'x',
          dio: fakeDio(music),
        );
        return s;
      }

      plainSession = await sessionFor(first);
      plainSession.detecting.value = false; // the phone knows: a plain server
      encoreSession = await sessionFor(second);

      current = plainSession;
      active.add(first);
      container = ProviderContainer(overrides: [
        databaseProvider.overrideWithValue(db),
        activeServerProvider.overrideWith((ref) => active.stream),
        sessionProvider.overrideWith((ref) async => current),
        plainServerWebLyricsProvider.overrideWithValue(plain),
      ]);
      addTearDown(() async {
        container.dispose();
        await active.close();
        await plainSession.dispose();
        await encoreSession.dispose();
        await db.close();
      });
      container.listen(lyricsRepositoryProvider, (_, __) {});
      await pumpEventQueue();
    });

    Future<TrackLyrics?> load(String trackId) async {
      final repo = container.read(lyricsRepositoryProvider)!;
      final track = await (db.select(db.tracks)
            ..where((t) => t.id.equals(trackId)))
          .getSingle();
      return repo.load(
        trackId: trackId,
        title: track.title,
        artist: track.artist,
        album: track.album,
        durationSec: track.durationSec,
      );
    }

    Future<void> switchTo(ServerSession session, ServerRow row) async {
      current = session;
      active.add(row);
      container.invalidate(sessionProvider);
      await pumpEventQueue();
    }

    test('the old server\'s path is not kept after the switch', () async {
      expect((await load('al1-t1'))!.source, 'lrclib');
      final asked = plain.asked;

      await switchTo(encoreSession, second);

      expect(await load('al2-t1'), isNull,
          reason: 'the Encore server lists no lyrics here: nothing is asked '
              'outside');
      expect(plain.asked, asked,
          reason: 'the plain path of the previous session is not used');
    });

    test('the old server\'s answer is not shown after the switch', () async {
      await load('al1-t1');

      await switchTo(encoreSession, second);

      final repo = container.read(lyricsRepositoryProvider)!;
      expect(await repo.cached('al1-t1'), isNull,
          reason: 'a kept answer belongs to the server it was kept for');
    });
  });
}

class _PlainWebLyrics extends WebLyrics {
  int asked = 0;

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    asked++;
    return Ok(TrackLyrics(
      lines: [LyricLine(startMs: null, text: 'asked outside for $trackId')],
      synced: false,
      source: 'lrclib',
    ));
  }

  @override
  bool get answerIsFinal => true;
}
