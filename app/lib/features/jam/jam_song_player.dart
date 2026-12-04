import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_writer.dart';
import '../../data/jam/jam_models.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import '../providers.dart' show enginePlaybackFacadeProvider;
import 'jam_songs.dart';
import 'jam_speaker.dart';

/// Puts a Jam's song into this phone's player: the library's row of its ref (a download plays from the phone), else the ref is asked of the
/// server, given a row, and streamed like any other song.
class SessionJamSongPlayer implements JamSongPlayer {
  SessionJamSongPlayer(this._read);

  final Reader _read;

  Future<TrackRow?> _row(String ref) async {
    final here = await _read(libraryRepositoryProvider)?.trackOnce(ref);
    if (here != null) return here;
    final session = await _read(sessionProvider.future);
    final api = session?.encoreApi;
    if (session == null || api == null) return null;
    final found = (await api.ref(ref)).valueOrNull;
    if (found == null) return null;
    await EncoreWriter(_read(databaseProvider), session.server.id,
            ownerName: session.server.username)
        .upsertRefs([found]);
    return _read(libraryRepositoryProvider)?.trackOnce(ref);
  }

  @override
  Future<bool> load(JamEntry entry,
      {required Duration at, required bool playing}) async {
    try {
      final api = (await _read(sessionProvider.future))?.encoreApi;
      // A song the server has already said it cannot get is said at once, so that the Jam can go on.
      final known = (await api?.unavailableByIds([entry.ref]))?.valueOrNull;
      if (known != null && known.isNotEmpty && known.first != null) {
        return false;
      }
      final row = await _row(entry.ref);
      if (row == null) return false;
      final facade = _read(enginePlaybackFacadeProvider);
      if (playing) {
        await facade.playTracks([row], sourceName: 'Jam', sourceId: 'jam');
        if (at > const Duration(milliseconds: 500)) await facade.seek(at);
      } else {
        await facade.restorePausedQueue(
          [QueueItem.fromTrack(row, uid: 1)],
          currentIndex: 0,
          position: at,
          shuffle: false,
          repeat: RepeatKind.off,
          context: 'jam',
        );
      }
      return true;
    } on Object catch (error) {
      Log.warn('jam', 'could not load a song of the Jam', error);
      return false;
    }
  }

  @override
  Future<void> prepare(List<JamEntry> entries) async {
    if (entries.isEmpty) return;
    final api = _read(sessionProvider).value?.encoreApi;
    await api?.prepare([for (final e in entries.take(3)) e.ref]);
  }
}
