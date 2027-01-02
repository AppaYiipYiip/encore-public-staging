import 'package:flutter/foundation.dart';

/// One playable source handed to the audio backend.
@immutable
class AudioSourceSpec {
  const AudioSourceSpec({
    required this.uid,
    required this.uri,
    this.isLocal = false,
  });

  /// `QueueItem.uid` this source belongs to (also the tag on the platform
  /// side, so events can be mapped back to the queue).
  final int uid;
  final Uri uri;

  /// A file on this phone (a finished download).
  final bool isLocal;

  @override
  String toString() => 'AudioSourceSpec($uid, ${isLocal ? 'file' : 'stream'})';
}

enum BackendProcessing { idle, loading, buffering, ready, completed }

@immutable
class BackendState {
  const BackendState({
    this.playing = false,
    this.processing = BackendProcessing.idle,
  });

  final bool playing;
  final BackendProcessing processing;

  @override
  bool operator ==(Object other) =>
      other is BackendState &&
      other.playing == playing &&
      other.processing == processing;

  @override
  int get hashCode => Object.hash(playing, processing);

  @override
  String toString() => 'BackendState(playing: $playing, $processing)';
}

/// A playback failure reported by the platform player.
@immutable
class BackendError {
  const BackendError(this.message,
      {this.index, this.cause, this.loadAttempt, this.incomingUid});

  final String message;

  /// Window index the error belongs to, when known.
  final int? index;
  final Object? cause;

  /// The load this error belongs to, when known: the [loadAttempt] given to the
  /// [AudioBackend.setSources] call that made it. A load the engine replaced can
  /// still report its own abort afterwards; that is no failure of the load that
  /// replaced it (B-178). Null: nothing says, so it is the current load's.
  final int? loadAttempt;

  /// Set when it is the incoming song of a fade that failed: its
  /// [AudioSourceSpec.uid]. The song that is playing has not failed, and the
  /// fade is already over when this arrives.
  final int? incomingUid;

  @override
  String toString() => 'BackendError($message, index: $index, '
      'load: $loadAttempt, incoming: $incomingUid)';
}

/// The thin seam between the playback engine and a platform audio player
/// (ADR-035). The engine never imports `just_audio`; tests use a fake that
/// reproduces the *window* semantics (a short list of sources with gapless
/// auto-advance), which is where the interesting bugs live.
abstract interface class AudioBackend {
  BackendState get state;
  Stream<BackendState> get stateStream;

  Duration get position;
  Stream<Duration> get positionStream;

  Duration? get duration;
  Stream<Duration?> get durationStream;

  /// Index of the playing source within the loaded window (`null` when idle).
  int? get currentIndex;
  Stream<int?> get currentIndexStream;

  Stream<BackendError> get errors;

  /// Replaces the whole window. Playback state (play/pause) is unchanged.
  /// [loadAttempt] names this load in the errors it reports, so a late error
  /// of a load that was replaced can be told from the newer one's (B-178).
  Future<void> setSources(
    List<AudioSourceSpec> sources, {
    int index = 0,
    Duration position = Duration.zero,
    int? loadAttempt,
  });

  /// Drops the first [count] sources (they are behind us) without
  /// interrupting the one that is playing.
  Future<void> removeFirst(int count);

  /// Adds [source] after the last one.
  Future<void> append(AudioSourceSpec source);

  /// Removes the source at [index] (must not be the playing one).
  Future<void> removeAt(int index);

  /// Seeks within the current source, or jumps to [index] when given.
  Future<void> seek(Duration position, {int? index});

  Future<void> play();
  Future<void> pause();
  Future<void> stop();

  /// 0..1 (ReplayGain attenuation, fades).
  Future<void> setVolume(double volume);
  Future<void> setSpeed(double speed);

  /// Seamless single-track loop (repeat one).
  Future<void> setLoopOne(bool loop);

  /// Whether a crossfade is in progress (outgoing still sounding, incoming
  /// rising). False on the gapless path.
  bool get isCrossfading;

  /// Starts [next] on a second player slot while this one fades out, for
  /// [duration]. Returns as soon as the incoming song has started; the fade
  /// itself runs on. [fromVolume] / [toVolume] are the ReplayGain levels of
  /// the two songs, [toBoostDb] the incoming one's boost. Gapless playback
  /// never calls this.
  ///
  /// False when no fade started: the song could not be loaded within
  /// [duration], [cancelCrossfade] came first, or this one is no longer
  /// playing. Nothing is reported on [errors] then.
  Future<bool> crossfadeTo(
    AudioSourceSpec next, {
    required Duration duration,
    required double fromVolume,
    required double toVolume,
    double toBoostDb = 0,
  });

  /// Drops the incoming song, loading or sounding, and restores the outgoing
  /// volume. Next, seek, a pause and a lost connection use this.
  Future<void> cancelCrossfade();

  /// The outgoing song has ended: the incoming slot becomes the player.
  Future<void> finishCrossfade();

  /// Linear boost above 0 dB in milli-bel units is applied by the effects
  /// layer; the backend only exposes the audio session id for it.
  int? get androidAudioSessionId;

  Future<void> dispose();
}
