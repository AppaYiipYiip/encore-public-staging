/// Songs for a Jam are named by this server's refs: a library row that is a ref is its own, anything else is asked of the server by what it
/// is (`refs/resolve`, which reads and writes only the server's own database).
library;

import 'dart:math' as math;

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderListenable;

import '../../app/providers.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_api.dart';
import '../../data/jam/jam_server.dart';
import '../../domain/album_names.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import '../providers.dart' show enginePlaybackFacadeProvider;

/// Something that reads a provider (a `Ref`'s or a container's `read`).
typedef Reader = T Function<T>(ProviderListenable<T> provider);

/// A song somebody wants in a Jam: its ref when it has one, else what it is.
typedef JamWanted = ({String? ref, Map<String, Object?> song});

/// At most this many songs go into a Jam at its start (the server's limit).
const int kJamStartSongs = 500;

Map<String, Object?> _described(String title, String? artist,
        {String? album, int? durationSec, String? videoId}) =>
    {
      'title': title,
      'artists': [artist ?? 'Unknown artist'],
      if (album != null && album.isNotEmpty) 'album': album,
      if (durationSec != null && durationSec >= 5)
        'durationMs': durationSec * 1000,
      if (videoId != null) 'videoId': videoId,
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
          videoId: t.videoId),
    );

JamWanted wantedQueued(QueueItem i) => (
      ref: i.id.startsWith('sr_') ? i.id : null,
      song: _described(i.title, i.artist,
          album: i.album, durationSec: i.durationSec),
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

/// What a new Jam begins with: what this phone is playing, as far as the server allows.
Future<JamStart?> jamStartFromPlayer(Reader read) async {
  final facade = read(enginePlaybackFacadeProvider);
  final queue = facade.queue;
  final api = (await read(sessionProvider.future))?.encoreApi;
  if (queue.items.isEmpty || api == null) return null;
  final current = math.max(0, queue.currentIndex);
  final from =
      math.max(0, math.min(current - 50, queue.items.length - kJamStartSongs));
  final window = queue.items
      .sublist(from, math.min(from + kJamStartSongs, queue.items.length));
  final playing = facade.snapshot.isPlaying;
  final position = facade.snapshot.position;
  final refs = await jamRefs(api, [for (final i in window) wantedQueued(i)]);
  if (refs == null) return null;
  return JamStart(
      refs: refs,
      index: current - from,
      posMs: position.inMilliseconds,
      playing: playing);
}

final jamStartProvider = Provider<Future<JamStart?> Function()>(
    (ref) => () => jamStartFromPlayer(ref.read));
