import 'package:encore/app/providers.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/repos/library_repository.dart';
import 'package:encore/features/jam/jam_song_player.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/providers.dart'
    show enginePlaybackFacadeProvider;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/factories.dart';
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
}
