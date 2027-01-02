import 'dart:async';
import 'dart:io' show Platform;
import 'dart:math' as math;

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

/// How a platform player is built.
typedef PlayerFactory = ja.AudioPlayer Function({
  required ja.AudioPipeline pipeline,
  required bool handleInterruptions,
});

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
  /// [androidEffects] and [newPlayer] are for tests: the effects exist only on
  /// Android, and how a player was built cannot be read back from it.
  JustAudioBackend({
    bool enableEffects = true,
    @visibleForTesting bool? androidEffects,
    @visibleForTesting PlayerFactory? newPlayer,
  }) : _newPlayer = newPlayer ?? _platformPlayer {
    final canEffects =
        enableEffects && (androidEffects ?? (!kIsWeb && Platform.isAndroid));
    equalizer = canEffects ? ja.AndroidEqualizer() : null;
    loudness = canEffects ? ja.AndroidLoudnessEnhancer() : null;
    // An effect instance belongs to one player, so the second has its own.
    _secondEqualizer = canEffects ? ja.AndroidEqualizer() : null;
    _secondLoudness = canEffects ? ja.AndroidLoudnessEnhancer() : null;
    _player = _makePlayer(equalizer, loudness);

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

  /// Null when the platform has no effect support. These are the first
  /// player's; [equalizer] holds the person's settings, and the second
  /// player's equalizer follows it.
  late final ja.AndroidEqualizer? equalizer;
  late final ja.AndroidLoudnessEnhancer? loudness;
  late final ja.AndroidEqualizer? _secondEqualizer;
  late final ja.AndroidLoudnessEnhancer? _secondLoudness;

  /// The second player's equalizer hears later changes by itself.
  bool _equalizerFollows = false;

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

  /// The song of the fade, from the moment it is asked for until the fade is
  /// over: loading, then sounding.
  _Incoming? _incoming;
  Timer? _fadeTicker;
  DateTime? _fadeStarted;
  Duration _fadeDuration = Duration.zero;
  double _fadeFrom = 1;
  double _fadeTo = 1;

  /// The load the player was last asked for: an error on the player's own event stream is taken for its. A [setSources]
  /// call's own failure carries the value that call was given.
  int? _loadAttempt;

  static ja.AudioPlayer _platformPlayer({
    required ja.AudioPipeline pipeline,
    required bool handleInterruptions,
  }) =>
      ja.AudioPlayer(
        audioPipeline: pipeline,
        handleInterruptions: handleInterruptions,
        androidApplyAudioAttributes: true,
      );

  /// Both players are built alike: a call, unplugged headphones and another
  /// app's sound reach each of them, and after a fade the second one is the
  /// player.
  ja.AudioPlayer _makePlayer(
    ja.AndroidEqualizer? equalizer,
    ja.AndroidLoudnessEnhancer? loudness,
  ) =>
      _newPlayer(
        pipeline: ja.AudioPipeline(
          androidAudioEffects: [
            if (equalizer != null) equalizer,
            if (loudness != null) loudness,
          ],
        ),
        handleInterruptions: true,
      );

  final PlayerFactory _newPlayer;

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
          final incoming = _incoming;
          if (incoming != null && identical(player, incoming.player)) {
            _incomingFailed(incoming, error);
            return;
          }
          if (!identical(player, _active)) return;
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

  /// The incoming song's stream failed: the fade ends here, and it is said to
  /// be that song's failure, never the playing one's.
  void _incomingFailed(_Incoming incoming, Object error) {
    final failure = errorOfStream(error);
    if (failure == null) return;
    Log.warn('audio', 'crossfade incoming error: ${failure.message}');
    // Still loading: [crossfadeTo] answers false.
    if (!_crossfading) {
      incoming.drop();
      return;
    }
    unawaited(cancelCrossfade());
    _errors.add(
        BackendError(failure.message, cause: error, incomingUid: incoming.uid));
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
    if (_incoming != null) await cancelCrossfade();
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
  Future<bool> crossfadeTo(
    AudioSourceSpec next, {
    required Duration duration,
    required double fromVolume,
    required double toVolume,
    double toBoostDb = 0,
  }) async {
    await cancelCrossfade();
    final incoming = _Incoming(_ensureIdle(), next.uid);
    _incoming = incoming;
    try {
      // No longer than the time the outgoing song has left: a stream that
      // hangs is loaded again, and judged, when its turn comes.
      await Future.any([
        _prepare(incoming, next, toBoostDb),
        incoming.dropped.future,
      ]).timeout(duration);
    } on Object catch (error) {
      Log.warn('audio', 'crossfade: the next song did not load: $error');
      incoming.drop();
    }
    if (!identical(_incoming, incoming)) return false;
    // A call or unplugged headphones while it loaded has paused the playing
    // one: this one must not start over that.
    if (incoming.dropped.isCompleted || !_active.playing) {
      await cancelCrossfade();
      return false;
    }
    _crossfading = true;
    _fadeDuration =
        duration <= Duration.zero ? const Duration(milliseconds: 1) : duration;
    _fadeFrom = fromVolume.clamp(0.0, 1.0);
    _fadeTo = toVolume.clamp(0.0, 1.0);
    _fadeStarted = DateTime.now();
    unawaited(incoming.player.play().catchError((Object error) {
      Log.warn('audio', 'crossfade incoming play() failed', error);
    }));
    _fadeTicker = Timer.periodic(const Duration(milliseconds: 50), (_) {
      unawaited(_tickFade());
    });
    await _tickFade();
    return identical(_incoming, incoming);
  }

  /// Loads [next], silent, with the person's sound settings on it.
  Future<void> _prepare(
      _Incoming incoming, AudioSourceSpec next, double boostDb) async {
    final player = incoming.player;
    final second = !identical(player, _player);
    final playlist = ja.ConcatenatingAudioSource(children: [_source(next)]);
    if (second) {
      _overlapPlaylist = playlist;
    } else {
      _playlist = playlist;
    }
    await player.setVolume(0);
    await player.setSpeed(_active.speed);
    await _boost(second ? _secondLoudness : loudness, boostDb);
    // The player is built with the switch as it stands; the bands follow the
    // load.
    if (second) await _secondEqualizer?.setEnabled(equalizer?.enabled ?? false);
    if (incoming.dropped.isCompleted) return;
    await player.setAudioSource(playlist, preload: true);
    if (incoming.dropped.isCompleted || !second) return;
    final copied = _followEqualizer();
    // With the equalizer off there is nothing to hear yet, so nothing to wait
    // for; with it on, a song that cannot have the curve is not faded in.
    if (equalizer?.enabled ?? false) {
      await copied;
    } else {
      unawaited(copied.catchError((Object error) {
        Log.debug('audio', 'equaliser copy: $error');
      }));
    }
  }

  /// Puts the person's equalizer on the second player, and keeps it there.
  /// Its bands exist only once it has loaded a song.
  Future<void> _followEqualizer() async {
    final from = equalizer;
    final to = _secondEqualizer;
    if (from == null || to == null || _equalizerFollows) return;
    final source = (await from.parameters).bands;
    final target = (await to.parameters).bands;
    if (_equalizerFollows) return;
    final bands = math.min(source.length, target.length);
    await to.setEnabled(from.enabled);
    for (var i = 0; i < bands; i++) {
      await target[i].setGain(source[i].gain);
    }
    _equalizerFollows = true;
    void failed(Object error) =>
        Log.warn('audio', 'equaliser copy failed', error);
    _subs.add(from.enabledStream.listen((on) {
      unawaited(to.setEnabled(on).catchError(failed));
    }));
    for (var i = 0; i < bands; i++) {
      _subs.add(source[i].gainStream.listen((gain) {
        unawaited(target[i].setGain(gain).catchError(failed));
      }));
    }
  }

  ja.AudioPlayer _ensureIdle() {
    if (_overlap == null) {
      _overlap = _makePlayer(_secondEqualizer, _secondLoudness);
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
    final incoming = _incoming;
    if (incoming == null) return;
    _incoming = null;
    incoming.drop();
    final was = _crossfading;
    _crossfading = false;
    try {
      await incoming.player.stop();
    } on Object catch (error) {
      Log.debug('audio', 'crossfade idle stop: $error');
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
    // The incoming player is the player from here, with no gap: an error it
    // reports meanwhile must belong to somebody.
    _crossfading = false;
    _incoming = null;
    _usingOverlap = !_usingOverlap;
    try {
      await _active.setVolume(_fadeTo);
    } on Object catch (error) {
      Log.debug('audio', 'crossfade incoming volume: $error');
    }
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
  Future<void> setLoudnessBoost(double db) =>
      _boost(_usingOverlap ? _secondLoudness : loudness, db);

  Future<void> _boost(ja.AndroidLoudnessEnhancer? enhancer, double db) async {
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
    _incoming?.drop();
    _incoming = null;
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

/// The song a fade is bringing in, and the player it is on.
class _Incoming {
  _Incoming(this.player, this.uid);

  final ja.AudioPlayer player;
  final int uid;

  /// Completes when it will not be used: cancelled, or failed while loading.
  final Completer<void> dropped = Completer<void>();

  void drop() {
    if (!dropped.isCompleted) dropped.complete();
  }
}
