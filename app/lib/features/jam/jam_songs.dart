/// Songs for a Jam are named by this server's refs: a library row that is a ref is its own, anything else is asked of the server by what it
/// is (`refs/resolve`, which reads and writes only the server's own database).
library;

import 'package:flutter_riverpod/misc.dart' show ProviderListenable;

import '../../data/catalogue/catalogue_models.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_api.dart';
import '../../domain/album_names.dart';
import '../player/playback_facade.dart';

/// Something that reads a provider (a `Ref`'s or a container's `read`).
typedef Reader = T Function<T>(ProviderListenable<T> provider);

/// A song somebody wants in a Jam: its ref when it has one, else what it is.
typedef JamWanted = ({String? ref, Map<String, Object?> song});

Map<String, Object?> _described(String title, String? artist,
        {String? album, int? durationSec, String? videoId, String? deezerId}) =>
    {
      'title': title,
      'artists': [artist ?? 'Unknown artist'],
      if (album != null && album.isNotEmpty) 'album': album,
      if (durationSec != null && durationSec >= 5)
        'durationMs': durationSec * 1000,
      if (videoId != null) 'videoId': videoId,
      if (deezerId != null) 'deezerId': deezerId,
    };

JamWanted wantedRow(TrackRow t) => (
      ref: t.isRef ? t.id : null,
      song: _described(t.title, t.artist,
          album: realAlbumName(t.album),
          durationSec: t.durationSec,
          videoId: t.videoId),
    );

JamWanted wantedStreamed(StreamedTrack t) => (
      ref: t.id.startsWith('sr_') ? t.id : null,
      song: _described(t.title, t.artist,
          album: t.album,
          durationSec: t.duration?.inSeconds,
          videoId: t.videoId,
          deezerId: deezerSongId(t.id)),
    );

/// The refs of [wanted], in order; `null` when the server cannot be asked.
Future<List<String>?> jamRefs(EncoreApi api, List<JamWanted> wanted) async {
  final unknown = [
    for (var i = 0; i < wanted.length; i++)
      if (wanted[i].ref == null) i
  ];
  final refs = [for (final w in wanted) w.ref];
  if (unknown.isNotEmpty) {
    final answer =
        (await api.resolve([for (final i in unknown) wanted[i].song]))
            .valueOrNull;
    if (answer == null || answer.length != unknown.length) return null;
    for (var n = 0; n < unknown.length; n++) {
      refs[unknown[n]] = answer[n].id;
    }
  }
  return refs.cast<String>();
}
