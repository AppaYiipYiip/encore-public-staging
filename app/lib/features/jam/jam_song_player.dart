import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../data/jam/jam_models.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import '../providers.dart' show enginePlaybackFacadeProvider;
import 'jam_song_row.dart';
import 'jam_songs.dart';
import 'jam_speaker.dart';

/// The id the player has for a Jam's song whose row is not under the Jam's ref (the server has since merged it into another song), by that
/// ref. Whatever matches the player's song against the Jam's asks here.
final jamRowIdsProvider = Provider<Map<String, String>>((ref) => {});

/// Puts a Jam's song into this phone's player: the library's row of its ref (a download plays from the phone), else the ref is asked of the
/// server, given a row, and streamed like any other song.
class SessionJamSongPlayer implements JamSongPlayer {
  SessionJamSongPlayer(this._read);

  final Reader _read;

  /// Whether the server said it cannot get a song, by ref: asked while the song before it plays.
  final Map<String, bool> _cannot = {};

  Future<void> _ask(List<String> refs) async {
    final api = (await _read(sessionProvider.future))?.encoreApi;
    final unknown = [
      for (final r in refs)
        if (!_cannot.containsKey(r)) r
    ];
    if (api == null || unknown.isEmpty) return;
    final known = (await api.unavailableByIds(unknown)).valueOrNull;
    if (known == null || known.length != unknown.length) return;
    for (var i = 0; i < unknown.length; i++) {
      _cannot[unknown[i]] = known[i] != null;
    }
  }

  @override
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached}) async {
    try {
      // A song the server has already said it cannot get is said at once, so that the Jam can go on.
      await _ask([entry.ref]);
      if (_cannot[entry.ref] ?? false) return false;
      final row = await jamSongRow(_read, entry.ref);
      if (row == null) return false;
      // Noted before the player has it, so that its first word about the song is understood.
      _read(jamRowIdsProvider)[entry.ref] = row.id;
      final facade = _read(enginePlaybackFacadeProvider);
      reached?.call();
      if (playing) {
        await facade.playTracks([row], sourceName: 'Jam', sourceId: 'jam');
        // The player may refuse without failing (no connection and no download): it then still holds what it held, which is not this song.
        if (facade.snapshot.track?.id != row.id) return false;
        final place = at();
        if (place > const Duration(milliseconds: 500)) await facade.seek(place);
      } else {
        await facade.restorePausedQueue(
          [QueueItem.fromTrack(row, uid: 1)],
          currentIndex: 0,
          position: at(),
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

  /// What the next songs need is done while this one plays: the server readies them, their rows are made and their addresses fetched, so
  /// that the change of song is short.
  @override
  Future<void> prepare(List<JamEntry> entries) async {
    if (entries.isEmpty) return;
    final refs = [for (final e in entries.take(3)) e.ref];
    try {
      final session = await _read(sessionProvider.future);
      await session?.encoreApi?.prepare(refs);
      await _ask(refs);
      for (final ref in refs) {
        if (_cannot[ref] ?? false) continue;
        final row = await jamSongRow(_read, ref);
        // The address is asked under the id the song will play under.
        if (row != null) await session?.streams.forRef(row.id);
      }
    } on Object catch (error) {
      // A nicety ahead of time: the song is got when its turn comes.
      Log.debug('jam', 'getting the next songs ready failed: $error');
    }
  }
}
