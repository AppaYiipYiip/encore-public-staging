import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/download_keep_alive.dart';
import 'download_card_jobs.dart';
import 'download_providers.dart';

/// The platform keep-alive (overridden in tests).
final downloadKeepAliveProvider = Provider<DownloadKeepAlive>(
  (ref) => MethodChannelDownloadKeepAlive(),
);

/// Whether the process is being held for a download right now. The card reads
/// this so that, outside the app, it can stay a live progress card while the
/// keep-alive holds, and fall back to the dated card when it does not.
final downloadKeepAliveHeldProvider =
    NotifierProvider<DownloadKeepAliveHeld, bool>(DownloadKeepAliveHeld.new);

class DownloadKeepAliveHeld extends Notifier<bool> {
  @override
  bool build() => false;

  void set(bool held) => state = held;
}

/// Starts the keep-alive while a download is still copying, and stops it when
/// nothing is left to copy. Watched once by the app widget.
final downloadKeepAliveApplyProvider = Provider<void>((ref) {
  if (kIsWeb) return;
  final keep = ref.watch(downloadKeepAliveProvider);
  var wanted = false;
  var busy = false;

  Future<void> apply() async {
    if (busy) return;
    busy = true;
    try {
      while (true) {
        final need = wanted;
        if (need) {
          // The manager must be alive before the service holds the process:
          // otherwise a swipe would keep an empty isolate.
          await ref.read(downloadManagerProvider.future);
          final started = await keep.start();
          ref.read(downloadKeepAliveHeldProvider.notifier).set(started);
        } else {
          await keep.stop();
          ref.read(downloadKeepAliveHeldProvider.notifier).set(false);
        }
        if (need == wanted) break;
      }
    } finally {
      busy = false;
    }
  }

  void look() {
    wanted = downloadNeedsKeepAlive(ref.read(downloadCardJobsProvider));
    unawaited(apply());
  }

  ref.listen(downloadCardJobsProvider, (_, __) => look());
  // A swipe detaches the activity; the isolate and this provider stay. Stopping
  // here would drop the service at the moment the copy most needs it.
  look();
});
