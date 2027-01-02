import 'dart:async';

import 'package:audio_service/audio_service.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/app_in_front.dart';
import '../../app/download_keep_alive.dart';
import '../../app/playback_providers.dart';
import '../../core/logger.dart';
import '../../playback/download_engine_hold.dart';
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
          // Hold the engine before the service starts: a swipe in that
          // moment must not stop the media service and destroy Dart.
          DownloadEngineHold.held = true;
          // The manager must be alive before the service holds the process:
          // otherwise a swipe would keep an empty isolate.
          await ref.read(downloadManagerProvider.future);
          // Every wait here can outlive the app widget: a ref that is gone is not read again.
          if (!ref.mounted) return;
          final started = await keep.start();
          DownloadEngineHold.held = started;
          if (!ref.mounted) return;
          ref.read(downloadKeepAliveHeldProvider.notifier).set(started);
        } else {
          await keep.stop();
          DownloadEngineHold.held = false;
          if (!ref.mounted) return;
          ref.read(downloadKeepAliveHeldProvider.notifier).set(false);
          await _releaseMediaService(ref, keep);
          if (!ref.mounted) return;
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

/// After the copy ends: a swipe that already happened left the media service
/// running so the engine would stay, so stop it if nothing is playing. With no
/// song loaded, also take back the start the hold made, or a later swipe would
/// leave an idle service behind.
Future<void> _releaseMediaService(Ref ref, DownloadKeepAlive keep) async {
  try {
    final handler = await ref.read(audioHandlerProvider);
    if (!ref.mounted) return;
    if (!ref.read(appInFrontProvider) && !handler.playbackState.value.playing) {
      await handler.stop();
    }
    if (handler.playbackState.value.processingState ==
        AudioProcessingState.idle) {
      await keep.releaseMedia();
    }
  } on Object catch (error) {
    Log.warn('downloads',
        'could not release the media service after a download', error);
  }
}
