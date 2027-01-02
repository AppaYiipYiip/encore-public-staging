import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../domain/album_names.dart';
import '../providers.dart';
import '../settings/settings_controller.dart';

/// How long a song is left alone each time the server says it cannot look just now (busy, or the service does not answer). After the
/// last one the song waits for the next start of the app: the server's own "come back in a moment" alone asked for the same song for ever.
final lyricsBackoffProvider = Provider<List<Duration>>((ref) => const [
      Duration(seconds: 30),
      Duration(minutes: 2),
      Duration(minutes: 10),
    ]);

/// "Download the songs *and their lyrics*": once a song is on the phone its
/// lyrics are fetched too (the song's own file first, then the web by the kind
/// of server) and cached, so the lyrics screen works offline for everything
/// that was downloaded - not only for what happened to be played while online.
///
/// Gentle on purpose: one lookup at a time, a short pause between them, only
/// when there is a connection (and Wi-Fi when downloads are Wi-Fi only), and a
/// track that has no lyrics anywhere is remembered by the repository for a day.
final lyricsForDownloadsProvider = Provider<void>((ref) {
  final handled = <String>{};
  // Songs refused and waiting out their pause, and how often each was refused.
  final resting = <String, Timer>{};
  final refusals = <String, int>{};
  var running = false;
  var disposed = false;
  ref.onDispose(() {
    disposed = true;
    for (final timer in resting.values) {
      timer.cancel();
    }
  });

  Future<void> drain() async {
    if (running) return;
    running = true;
    try {
      while (!disposed) {
        final network = ref.read(networkKindProvider).value;
        if (network == null || network == NetworkKind.none) return;
        if (network == NetworkKind.mobile &&
            ref.read(settingsProvider).wifiOnlyDownloads) {
          return;
        }
        final downloaded = ref.read(downloadedIdsProvider).value;
        final lyrics = ref.read(lyricsRepositoryProvider);
        final library = ref.read(libraryRepositoryProvider);
        if (downloaded == null || lyrics == null || library == null) return;

        String? next;
        for (final id in downloaded) {
          if (!handled.contains(id) && !resting.containsKey(id)) {
            next = id;
            break;
          }
        }
        if (next == null) return;
        handled.add(next);

        final track = await library.watchTrack(next).first;
        if (track == null || disposed) continue;
        try {
          await lyrics.load(
            trackId: track.id,
            title: track.title,
            artist: track.artist,
            album: realAlbumName(track.album),
            durationSec: track.durationSec,
          );
        } on Object catch (error) {
          Log.debug('lyrics', 'download lyrics failed for $next: $error');
        }
        // A source that asked to wait is not hammered and the song is not given
        // up: the whole train waits what the server said. At the limit (the
        // server's 12 looks a minute) the same song goes on next, so hundreds
        // of songs take the time the limit allows instead of failing after 12.
        // A song the service cannot answer for now waits by itself, longer each
        // time, while the others go on.
        final waitMs = lyrics.retryAfterMs;
        if (waitMs > 0) {
          final song = next;
          final pauses = ref.read(lyricsBackoffProvider);
          if (lyrics.rateLimited) {
            handled.remove(song);
          } else {
            final before = refusals[song] ?? 0;
            if (before < pauses.length) {
              refusals[song] = before + 1;
              handled.remove(song);
              resting[song] = Timer(pauses[before], () {
                resting.remove(song);
                unawaited(drain());
              });
            }
          }
          await Future<void>.delayed(
            Duration(milliseconds: waitMs.clamp(250, 60000) + 250),
          );
          continue;
        }
        // Do not hammer the lyrics source when hundreds of songs arrive.
        await Future<void>.delayed(const Duration(milliseconds: 400));
      }
    } finally {
      running = false;
    }
  }

  ref.listen(downloadedIdsProvider, (_, __) => unawaited(drain()));
  ref.listen(networkKindProvider, (_, __) => unawaited(drain()));
  unawaited(drain());
});
