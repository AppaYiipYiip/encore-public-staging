import 'dart:convert';

import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/repos/library_repository.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_song_player.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/providers.dart'
    show enginePlaybackFacadeProvider, playbackFacadeProvider;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/factories.dart';
import '../../support/fake_encore_server.dart';
import '../../support/fake_http.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

class _Library implements LibraryRepository {
  @override
  Future<TrackRow?> trackOnce(String id) async => trackRow(id);

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

/// A player that takes what it is given.
class _Takes extends FakePlaybackFacade {
  @override
  Future<void> playTracks(List<TrackRow> tracks,
      {int startIndex = 0,
      String? sourceName,
      String? sourceId,
      bool shuffle = false,
      bool skipUnavailable = false}) async {
    await super.playTracks(tracks, startIndex: startIndex);
    final track = tracks[startIndex];
    emit(PlaybackSnapshot(
        track: NowPlayingTrack(id: track.id, title: track.title),
        isPlaying: true));
  }
}

class _Shows extends JamController {
  _Shows(this.shown);

  final JamSession shown;

  @override
  JamSession build() => shown;
}

void main() {
  late FakePlaybackFacade player;
  late SessionJamSongPlayer songs;
  late JamEntry entry;

  void using(FakePlaybackFacade facade) {
    player = facade;
    final container = ProviderContainer(overrides: [
      sessionProvider.overrideWith((ref) async => null),
      libraryRepositoryProvider.overrideWithValue(_Library()),
      enginePlaybackFacadeProvider.overrideWithValue(player),
    ]);
    addTearDown(container.dispose);
    songs = SessionJamSongPlayer(container.read);
    entry = snapshot(playing: true).current!;
  }

  test('a song the player took is loaded, and put where the Jam is', () async {
    using(_Takes());
    var reached = 0;
    expect(
        await songs.load(entry,
            at: () => const Duration(seconds: 7),
            playing: true,
            reached: () => reached++),
        isTrue);
    expect(player.snapshot.track?.id, entry.ref);
    expect(player.calls.last, 'seek(7000)');
    expect(reached, 1);
  });

  test(
      'a player that refuses the song without failing still holds another one: that is not a loaded song',
      () async {
    using(FakePlaybackFacade());
    expect(await songs.load(entry, at: () => Duration.zero, playing: true),
        isFalse);
    expect(player.calls, isNot(contains(startsWith('seek'))));
  });

  test(
      'a song the server has merged into another is the phone\'s own song while it plays, and is got ready under the id that plays',
      () async {
    final db = AppDatabase(NativeDatabase.memory());
    final id = await db.into(db.servers).insert(ServersCompanion.insert(
          name: 'Home',
          username: 'tester',
          endpointsJson: '[{"label":"Home","url":"http://home.test:4540"}]',
          capabilitiesJson: Value(jsonEncode({'encore': true})),
          createdAtMs: 0,
        ));
    final server = await (db.select(db.servers)..where((s) => s.id.equals(id)))
        .getSingle();
    final encore = FakeEncoreServer();
    // The Jam's sr_1 and sr_2 are sr_91 and sr_92 by now.
    for (final n in [1, 2]) {
      final made = encore.addRef('Song $n', 'Artist');
      final song = {...encore.refs.remove(made)!, 'id': 'sr_9$n'};
      encore.refs['sr_$n'] = song;
      encore.refs['sr_9$n'] = song;
    }
    final session = await ServerSession.create(
        verifyAddresses: false,
        db: db,
        server: server,
        password: 'x',
        dio: fakeDio(encore.adapter));
    final player = _Takes();
    final jam = snapshot(playing: true);
    final container = ProviderContainer(overrides: [
      databaseProvider.overrideWithValue(db),
      sessionProvider.overrideWith((ref) async => session),
      enginePlaybackFacadeProvider.overrideWithValue(player),
      jamControllerProvider.overrideWith(() => _Shows(inJam(jam))),
    ]);
    addTearDown(() async {
      container.dispose();
      await session.dispose();
      await db.close();
    });
    // The library's rows are known once the app knows which server is in use.
    container.listen(libraryRepositoryProvider, (_, __) {});
    await container.read(activeServerProvider.future);
    await container.read(sessionProvider.future);
    final songs = SessionJamSongPlayer(container.read);

    expect(
        await songs.load(jam.current!, at: () => Duration.zero, playing: true),
        isTrue);

    expect(player.snapshot.track?.id, 'sr_91');
    expect(container.read(playbackFacadeProvider).snapshot.track,
        same(player.snapshot.track),
        reason: 'what is shown is the player\'s own song, with its cover');

    await songs.prepare([jam.queue[1]]);
    expect(
        encore.adapter.requests
            .map((r) => r.uri.path)
            .where((path) => path.endsWith('/stream-url')),
        contains('/encore/api/v1/refs/sr_92/stream-url'));
  });
}
