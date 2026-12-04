import 'dart:async';

import 'package:audio_session/audio_session.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/playback_providers.dart';
import '../../core/logger.dart';
import '../providers.dart';
import '../settings/settings_controller.dart';
import 'jam_providers.dart';
import 'jam_song_player.dart';
import 'jam_speaker.dart';

/// How this phone puts a Jam song into its player (tests replace it).
final jamSongPlayerProvider =
    Provider<JamSongPlayer>((ref) => SessionJamSongPlayer(ref.read));

/// The system's own signals that silence this phone (tests replace them).
final jamInterruptionsProvider = Provider<Stream<JamInterruption>>((ref) {
  final signals = StreamController<JamInterruption>.broadcast();
  final subs = <StreamSubscription<Object?>>[];
  var gone = false;
  Future<void> listen() async {
    final session = await AudioSession.instance;
    if (gone) return;
    subs
      ..add(session.interruptionEventStream.listen((event) {
        // Ducking turns the music down for a moment: nothing to do.
        if (event.type == AudioInterruptionType.duck) return;
        signals
            .add(event.begin ? JamInterruption.began : JamInterruption.ended);
      }))
      ..add(session.becomingNoisyEventStream
          .listen((_) => signals.add(JamInterruption.headphonesGone)));
  }

  unawaited(listen().catchError((Object error) {
    Log.warn('jam', 'the audio session cannot be heard', error);
  }));
  ref.onDispose(() {
    gone = true;
    for (final s in subs) {
      unawaited(s.cancel());
    }
    unawaited(signals.close());
  });
  return signals.stream;
});

/// This phone's side of a Jam: when it is one of the speakers it plays what the Jam says and stays in step. Watched once by the app
/// widget; it does nothing while there is no Jam.
final jamSpeakerProvider = Provider<JamSpeaker>((ref) {
  final controller = ref.read(jamControllerProvider.notifier);
  final speaker = JamSpeaker(
    // The real player: the speaker makes the sound the Jam asks for.
    facade: ref.watch(enginePlaybackFacadeProvider),
    songs: ref.watch(jamSongPlayerProvider),
    send: controller.send,
    positionNowMs: controller.clockPositionMs,
    clockReady: () => controller.clockReady,
    notify: controller.say,
    ownSpeed: () => ref.read(settingsProvider).playbackSpeed,
    onLoading: (loading) => ref.read(jamLoadingProvider.notifier).set(loading),
    onPausedHere: (paused) =>
        ref.read(jamPausedHereProvider.notifier).set(paused),
    interruptions: ref.watch(jamInterruptionsProvider),
  )..attach();
  ref.onDispose(speaker.dispose);
  ref.listen(
    jamControllerProvider,
    (_, next) => unawaited(speaker.onSession(next)),
  );
  return speaker;
});

/// The lock screen, the notification and headset buttons drive the Jam-aware player: in a Jam their press is a press in the Jam, and the
/// player stopping by itself (a call) is not. Watched once by the app widget.
final jamMediaSessionProvider = Provider<void>((ref) {
  final engine = ref.watch(playbackEngineProvider).value;
  if (engine == null) return;
  final front = ref.read(playbackFacadeProvider);
  var gone = false;
  ref.onDispose(() => gone = true);
  unawaited(ref.read(audioHandlerProvider).then((handler) {
    if (!gone) handler.driveThrough(front);
  }));
});
