import 'dart:async';
import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart' show PlatformException;
import 'package:just_audio/just_audio.dart' as ja;

import '../core/logger.dart';
import '../core/perf.dart';
import 'audio_backend.dart';
import 'audio_units.dart';
import 'fade.dart';
import 'playback_engine.dart' show AudioEffects;
import 'position_pump.dart';

/// [AudioBackend] on top of `just_audio` (ExoPlayer on Android).
///
/// The platform playlist is a `ConcatenatingAudioSource` that the engine keeps
/// at one to three entries (ADR-035). The Android equaliser and loudness
/// enhancer are part of the player's audio pipeline, so they must be created
/// together with the player - they are exposed for the equaliser screen.
///
/// Crossfade uses a second player slot ([crossfadeTo]). Gapless playback
/// never creates that slot: one player, one concatenating list, as today.
class JustAudioBackend implements AudioBackend, AudioEffects {
  JustAudioBackend({bool enableEffects = true}) {
    final canEffects = enableEffects && !kIsWeb && Platform.isAndroid;
    equalizer = canEffects ? ja.AndroidEqualizer() : null;
    loudness = canEffects ? ja.AndroidLoudnessEnhancer() : null;
    _player = _makePlayer(withEffects: true);

    // The library's own positionStream polls every 16 ms while the duration
    // is unknown and never stops, even paused (~20% of a core); the pump ticks
    // only while audio plays.
    _pump = PositionPump(
      read: () => _active.position,
      emit: (p) {
        if (!_positionController.isClosed) _positionController.add(p);
      },
    );

    _listen(_player);
  }

  late final ja.AudioPlayer _player;
  ja.AudioPlayer? _overlap;
  late final PositionPump _pump;

  /// After a fade the incoming slot is the player; the next fade uses the other.
  bool _usingOverlap = false;

  ja.AudioPlayer get _active =>
      _usingOverlap && _overlap != null ? _overlap! : _player;

  ja.AudioPlayer get _idle =>
      identical(_active, _player) ? (_overlap ?? _player) : _player;

  /// Null when the platform has no effect support.
  late final ja.AndroidEqualizer? equalizer;
  late final ja.AndroidLoudnessEnhancer? loudness;

  final List<StreamSubscription<Object?>> _subs = [];
  final StreamController<BackendState> _stateController =
      StreamController<BackendState>.broadcast();
  final StreamController<int?> _indexController =
      StreamController<int?>.broadcast();
  final StreamController<Duration?> _durationController =
      StreamController<Duration?>.broadcast();
  final StreamController<Duration> _positionController =
      StreamController<Duration>.broadcast();
  final StreamController<BackendError> _errors =
      StreamController<BackendError>.broadcast();

  ja.ConcatenatingAudioSource? _playlist;
  ja.ConcatenatingAudioSource? _overlapPlaylist;
  BackendState _state = const BackendState();

  bool _crossfading = false;
  Timer? _fadeTicker;
  DateTime? _fadeStarted;
  Duration _fadeDuration = Duration.zero;
  double _fadeFrom = 1;
  double _fadeTo = 1;

  /// The load the player was last asked for: an error on the player's own event stream is taken for its. A [setSources]
  /// call's own failure carries the value that call was given.
  int? _loadAttempt;

  ja.AudioPlayer _makePlayer({required bool withEffects}) => ja.AudioPlayer(
        audioPipeline: withEffects
            ? ja.AudioPipeline(
                androidAudioEffects: [
                  if (equalizer != null) equalizer!,
                  if (loudness != null) loudness!,
                ],
              )
            : null,
        handleInterruptions: withEffects,
        androidApplyAudioAttributes: true,
      );

  void _listen(ja.AudioPlayer player) {
    _subs
      ..add(player.playerStateStream.listen((s) {
        if (!identical(player, _active)) return;
        _state = BackendState(
          playing: s.playing,
          processing: _map(s.processingState),
        );
        _stateController.add(_state);
        _pump.update(
          running: s.playing && s.processingState == ja.ProcessingState.ready,
        );
      }))
      ..add(player.currentIndexStream.listen((index) {
        if (!identical(player, _active)) return;
        _indexController.add(index);
      }))
      ..add(player.durationStream.listen((d) {
        if (!identical(player, _active)) return;
        _durationController.add(d);
      }))
      ..add(player.playbackEventStream.listen(
        (_) => _pump.poke(),
        onError: (Object error, StackTrace stack) {
          if (!identical(player, _active) && !_crossfading) return;
          final failure = errorOfStream(error,
              index: player.currentIndex, loadAttempt: _loadAttempt);
          if (failure == null) {
            Log.info('audio', 'a replaced load was aborted: nothing to count');
            return;
          }
          Log.warn('audio', 'player error: ${failure.message}');
          _errors.add(failure);
        },
      ));
  }

  /// What an error on the player's event stream means: `null` for the abort of a load that was replaced.
  ///
  /// just_audio's Android player reports that abort (`AudioPlayer.java`, `abortExistingConnection`, code `abort`) on the
  /// event stream as well as to the replaced load's own call. Read from the stream it looked like the newest load's
  /// failure and spent its retry, so a good song was marked failed and skipped (B-178). It never is one: the player
  /// aborts a load only when another replaces it, or when the player itself is thrown away.
  @visibleForTesting
  static BackendError? errorOfStream(Object error,
      {int? index, int? loadAttempt}) {
    if (error is PlatformException && error.code == 'abort') return null;
    final message =
        error is ja.PlayerException ? error.message : error.toString();
    return BackendError(message ?? 'Playback error',
        index: index, cause: error, loadAttempt: loadAttempt);
  }

  static BackendProcessing _map(ja.ProcessingState s) => switch (s) {
        ja.ProcessingState.idle => BackendProcessing.idle,
        ja.ProcessingState.loading => BackendProcessing.loading,
        ja.ProcessingState.buffering => BackendProcessing.buffering,
        ja.ProcessingState.ready => BackendProcessing.ready,
        ja.ProcessingState.completed => BackendProcessing.completed,
      };

  static ja.AudioSource _source(AudioSourceSpec spec) =>
      ja.AudioSource.uri(spec.uri, tag: spec.uid);

  ja.ConcatenatingAudioSource? get _activePlaylist =>
      _usingOverlap ? _overlapPlaylist : _playlist;

  set _activePlaylist(ja.ConcatenatingAudioSource? value) {
    if (_usingOverlap) {
      _overlapPlaylist = value;
    } else {
      _playlist = value;
    }
  }

  // ------------------------------------------------------------------ read

  @override
  BackendState get state => _state;

  @override
  Stream<BackendState> get stateStream => _stateController.stream;

  @override
  Duration get position => _active.position;

  @override
  Stream<Duration> get positionStream => _positionController.stream;

  @override
  Duration? get duration => _active.duration;

  @override
  Stream<Duration?> get durationStream => _durationController.stream;

  @override
  int? get currentIndex => _active.currentIndex;

  @override
  Stream<int?> get currentIndexStream => _indexController.stream;

  @override
  Stream<BackendError> get errors => _errors.stream;

  @override
  int? get androidAudioSessionId => _active.androidAudioSessionId;

  @override
  bool get isCrossfading => _crossfading;

  // --------------------------------------------------------------- control

  /// Creates the platform player and the effect chain ahead of the first
  /// play, so the first tap does not pay for ExoPlayer start-up (about 1.9 s
  /// measured on the emulator, docs/11-feedback-log.md FB-004).
  Future<void> warmUp() async {
    final timer = Stopwatch()..start();
    try {
      await _player.setAudioSource(ja.ConcatenatingAudioSource(children: []));
    } on Object catch (error) {
      Log.debug('audio', 'warm-up skipped: $error');
    }
    PerfMonitor.instance.note('audio warm-up ${timer.elapsedMilliseconds}ms');
  }

  @override
  Future<void> setSources(
    List<AudioSourceSpec> sources, {
    int index = 0,
    Duration position = Duration.zero,
    int? loadAttempt,
  }) async {
    if (sources.isEmpty) {
      await stop();
      return;
    }
    if (_crossfading) await cancelCrossfade();
    // For the event stream, which speaks of whatever load is newest; this call's own failure keeps the value it was given.
    _loadAttempt = loadAttempt;
    final playlist = ja.ConcatenatingAudioSource(
      children: [for (final s in sources) _source(s)],
    );
    _activePlaylist = playlist;
    try {
      await _active.setAudioSource(
        playlist,
        initialIndex: index,
        initialPosition: position,
        preload: true,
      );
    } on ja.PlayerInterruptedException {
      // A newer load superseded this one; the engine owns what happens next.
    } on ja.PlayerException catch (error) {
      _errors.add(BackendError(error.message ?? 'Playback error',
          index: _active.currentIndex, cause: error, loadAttempt: loadAttempt));
    }
  }

  @override
  Future<void> removeFirst(int count) async {
    final playlist = _activePlaylist;
    if (playlist == null || count <= 0) return;
    await playlist.removeRange(0, count);
  }

  @override
  Future<void> append(AudioSourceSpec source) async {
    await _activePlaylist?.add(_source(source));
  }

  @override
  Future<void> removeAt(int index) async {
    await _activePlaylist?.removeAt(index);
  }

  @override
  Future<void> seek(Duration position, {int? index}) =>
      _active.seek(position, index: index);

  @override
  Future<void> play() async {
    // `play()` completes when playback *ends*; do not await it.
    unawaited(_active.play().catchError((Object error) {
      Log.warn('audio', 'play() failed', error);
    }));
    if (_crossfading) {
      unawaited(_idle.play().catchError((Object error) {
        Log.warn('audio', 'crossfade play() failed', error);
      }));
    }
  }

  @override
  Future<void> pause() async {
    await _active.pause();
    if (_crossfading) await _idle.pause();
  }

  @override
  Future<void> stop() async {
    await cancelCrossfade();
    await _player.stop();
    await _overlap?.stop();
    _playlist = null;
    _overlapPlaylist = null;
    _usingOverlap = false;
  }

  @override
  Future<void> setVolume(double volume) => _active.setVolume(volume);

  @override
  Future<void> setSpeed(double speed) async {
    await _active.setSpeed(speed);
    if (_crossfading) await _idle.setSpeed(speed);
  }

  @override
  Future<void> setLoopOne(bool loop) =>
      _active.setLoopMode(loop ? ja.LoopMode.one : ja.LoopMode.off);

  @override
  Future<void> crossfadeTo(
    AudioSourceSpec next, {
    required Duration duration,
    required double fromVolume,
    required double toVolume,
  }) async {
    await cancelCrossfade();
    final incoming = await _ensureIdle();
    final playlist = ja.ConcatenatingAudioSource(children: [_source(next)]);
    if (identical(incoming, _player)) {
      _playlist = playlist;
    } else {
      _overlapPlaylist = playlist;
    }
    await incoming.setVolume(0);
    await incoming.setSpeed(_active.speed);
    try {
      await incoming.setAudioSource(playlist, preload: true);
    } on ja.PlayerInterruptedException {
      return;
    } on ja.PlayerException catch (error) {
      _errors.add(BackendError(error.message ?? 'Playback error',
          cause: error, loadAttempt: _loadAttempt));
      return;
    }
    _crossfading = true;
    _fadeDuration =
        duration <= Duration.zero ? const Duration(milliseconds: 1) : duration;
    _fadeFrom = fromVolume.clamp(0.0, 1.0);
    _fadeTo = toVolume.clamp(0.0, 1.0);
    _fadeStarted = DateTime.now();
    unawaited(incoming.play().catchError((Object error) {
      Log.warn('audio', 'crossfade incoming play() failed', error);
    }));
    _fadeTicker = Timer.periodic(const Duration(milliseconds: 50), (_) {
      unawaited(_tickFade());
    });
    await _tickFade();
  }

  Future<ja.AudioPlayer> _ensureIdle() async {
    if (_overlap == null) {
      _overlap = _makePlayer(withEffects: false);
      _listen(_overlap!);
    }
    return _idle;
  }

  Future<void> _tickFade() async {
    if (!_crossfading) return;
    final started = _fadeStarted;
    if (started == null) return;
    final elapsed = DateTime.now().difference(started);
    final remaining = _fadeDuration - elapsed;
    final f = fadeFraction(
        remaining < Duration.zero ? Duration.zero : remaining, _fadeDuration);
    try {
      await _active.setVolume((_fadeFrom * f).clamp(0.0, 1.0));
      await _idle.setVolume((_fadeTo * (1 - f)).clamp(0.0, 1.0));
    } on Object catch (error) {
      Log.debug('audio', 'crossfade volume: $error');
    }
    if (remaining <= Duration.zero) {
      _fadeTicker?.cancel();
      _fadeTicker = null;
    }
  }

  @override
  Future<void> cancelCrossfade() async {
    _fadeTicker?.cancel();
    _fadeTicker = null;
    _fadeStarted = null;
    if (!_crossfading && _overlap == null) return;
    final was = _crossfading;
    _crossfading = false;
    if (_overlap != null) {
      try {
        await _idle.stop();
      } on Object catch (error) {
        Log.debug('audio', 'crossfade idle stop: $error');
      }
    }
    if (was) {
      try {
        await _active.setVolume(_fadeFrom);
      } on Object catch (error) {
        Log.debug('audio', 'crossfade volume restore: $error');
      }
    }
  }

  @override
  Future<void> finishCrossfade() async {
    _fadeTicker?.cancel();
    _fadeTicker = null;
    _fadeStarted = null;
    if (!_crossfading) return;
    final outgoing = _active;
    _crossfading = false;
    try {
      await _idle.setVolume(_fadeTo);
    } on Object catch (error) {
      Log.debug('audio', 'crossfade incoming volume: $error');
    }
    _usingOverlap = !_usingOverlap;
    try {
      await outgoing.stop();
    } on Object catch (error) {
      Log.debug('audio', 'crossfade outgoing stop: $error');
    }
    _state = BackendState(
      playing: _active.playing,
      processing: _map(_active.processingState),
    );
    _stateController.add(_state);
    _indexController.add(_active.currentIndex);
    _durationController.add(_active.duration);
    _pump.update(
      running: _active.playing &&
          _active.processingState == ja.ProcessingState.ready,
    );
  }

  // -------------------------------------------------------------- effects

  @override
  Future<void> setLoudnessBoost(double db) async {
    final enhancer = loudness;
    if (enhancer == null) return;
    try {
      if (db <= 0) {
        if (enhancer.enabled) await enhancer.setEnabled(false);
        return;
      }
      await enhancer.setTargetGain(toPlatformGain(db));
      if (!enhancer.enabled) await enhancer.setEnabled(true);
    } on Object catch (error) {
      // Effects are unavailable until the first source is loaded.
      Log.debug('audio', 'loudness boost not applied: $error');
    }
  }

  @override
  Future<void> dispose() async {
    _fadeTicker?.cancel();
    _pump.dispose();
    for (final s in _subs) {
      await s.cancel();
    }
    await _player.dispose();
    await _overlap?.dispose();
    await _stateController.close();
    await _indexController.close();
    await _durationController.close();
    await _positionController.close();
    await _errors.close();
  }
}
