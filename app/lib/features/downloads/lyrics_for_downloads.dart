import 'dart:async';
import 'dart:math';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../domain/album_names.dart';
import '../providers.dart';
import '../settings/settings_controller.dart';

/// How long the whole worker waits when the lyrics service gives no answer: longer for each look in a row that failed, the last one from
/// then on. One answer starts it at the beginning again.
final lyricsPausesProvider = Provider<List<Duration>>((ref) => const [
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
  // Songs the service gave no answer for, and how often: they go to the end of the line.
  final unanswered = <String, int>{};
  var failedInARow = 0;
  var running = false;
  var disposed = false;
  ref.onDispose(() => disposed = true);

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
          if (handled.contains(id)) continue;
          next ??= id;
          if (!unanswered.containsKey(id)) {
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
        // The service is down or resting: asking about the next song would only
        // ask the same dead service again, so the whole train waits, longer each
        // time. The song is tried again later, three times in all for one run.
        final waitMs = lyrics.retryAfterMs;
        if (lyrics.serviceDown) {
          final song = next;
          final tries = unanswered[song] = (unanswered[song] ?? 0) + 1;
          final pauses = ref.read(lyricsPausesProvider);
          if (tries < 3) handled.remove(song);
          var pause = pauses[min(failedInARow, pauses.length - 1)];
          failedInARow++;
          final asked = Duration(milliseconds: waitMs.clamp(0, 60000));
          if (asked > pause) pause = asked;
          await Future<void>.delayed(pause);
          continue;
        }
        if (lyrics.answered) failedInARow = 0;
        // A source that asked to wait (the server's 12 looks a minute) is not
        // hammered and the song is not given up: it goes back in the queue and
        // the whole train waits what the server said. Hundreds of songs then
        // take the time the limit allows instead of failing after 12.
        if (waitMs > 0) {
          handled.remove(next);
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
