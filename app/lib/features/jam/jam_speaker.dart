import 'dart:async';

import '../../data/jam/jam_clock.dart';
import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../player/playback_facade.dart';
import 'jam_providers.dart';

/// Something outside the app that silences this phone, from the system's own signals (never guessed from what the player does): a call or
/// another app taking the sound began or ended, or the headphones were unplugged.
enum JamInterruption { began, ended, headphonesGone }

/// Puts a Jam's songs into this phone's player.
abstract interface class JamSongPlayer {
  /// Loads the song of [entry] at [at], playing or paused. `false` when this phone has no audio for it.
  Future<bool> load(JamEntry entry,
      {required Duration at, required bool playing});

  /// Gets songs ready before their turn. Never plays, never fails loudly.
  Future<void> prepare(List<JamEntry> entries);
}

/// This phone as one of the Jam's speakers (P4-02 slice 4): it plays the current song and keeps in step with the Jam's position. It FOLLOWS
/// the Jam and never moves it: the only things it sends are that a song ended, or that it has no audio for it. A call, another app or
/// unplugged headphones silence this phone only.
class JamSpeaker {
  JamSpeaker({
    required this.facade,
    required this.songs,
    required this.send,
    required this.positionNowMs,
    required this.clockReady,
    required this.notify,
    required this.ownSpeed,
    this.onLoading,
    this.onPausedHere,
    Stream<JamInterruption>? interruptions,
    DriftController drift = const DriftController(),
    int Function()? monotonicMs,
    Timer Function(Duration, void Function(Timer))? periodic,
    this.tickEvery = const Duration(seconds: 1),
    this.settle = const Duration(seconds: 3),
  })  : _interruptions = interruptions,
        _drift = drift,
        _mono = monotonicMs ?? _stopwatch(),
        _periodic = periodic ?? ((d, cb) => Timer.periodic(d, cb));

  static int Function() _stopwatch() {
    final watch = Stopwatch()..start();
    return () => watch.elapsedMilliseconds;
  }

  /// The real player.
  final PlaybackFacade facade;
  final JamSongPlayer songs;
  final Future<bool> Function(JamCommand command) send;
  final int Function() positionNowMs;
  final bool Function() clockReady;
  final void Function(String message) notify;

  /// The person's own speed, given back when this phone leaves the Jam.
  final double Function() ownSpeed;
  final void Function(bool loading)? onLoading;
  final void Function(bool pausedHere)? onPausedHere;
  final Stream<JamInterruption>? _interruptions;
  final DriftController _drift;
  final int Function() _mono;
  final Timer Function(Duration, void Function(Timer)) _periodic;
  final Duration tickEvery;

  /// After this phone moved the music, how long its player is left alone before it is measured again: a player that has not caught up yet
  /// must not be moved again and again.
  final Duration settle;

  /// How close to the end counts as "the song ended".
  static const _endSlack = Duration(milliseconds: 800);

  final List<StreamSubscription<Object?>> _subs = [];
  Timer? _ticker;

  bool _attached = false;
  bool _speaking = false;
  bool _interrupted = false;
  bool _pausedHere = false;
  bool _loading = false;
  bool _waitingForClock = false;
  bool _sleepArmed = false;
  JamSnapshot? _jam;
  int? _entry;
  int? _endSent;
  (int, int, bool)? _anchor;
  Duration _position = Duration.zero;
  int _movedAt = -1 << 40;
  double _speed = 1;
  int _generation = 0;
  RepeatKind _repeatBefore = RepeatKind.off;

  bool get pausedHere => _pausedHere;

  void attach() {
    _subs
      ..add(facade.positionStream.listen(_onPosition))
      ..add(facade.sleepTimerStream.listen(_onSleepTimer));
    final interruptions = _interruptions;
    if (interruptions != null) _subs.add(interruptions.listen(onInterruption));
    _ticker = _periodic(tickEvery, (_) => tick());
  }

  void dispose() {
    _ticker?.cancel();
    for (final s in _subs) {
      unawaited(s.cancel());
    }
    _subs.clear();
  }

  /// The Jam changed, or this phone entered or left it.
  Future<void> onSession(JamSession session) async {
    final jam = session.jam;
    if (!session.inJam || jam == null) {
      if (_attached) await _release();
      return;
    }
    if (!_attached) {
      _attached = true;
      _repeatBefore = facade.snapshot.repeat;
      // Whatever this phone was playing for itself stops: it is the Jam's phone now. The Jam moves the list, not the player.
      await facade.yieldPlayback();
      facade.setRepeat(RepeatKind.off);
      await _setSpeed(1, always: true);
    }
    _jam = jam;
    if (!session.iSound || jam.current == null) {
      if (_speaking) await _silence();
      return;
    }
    _speaking = true;
    final entry = jam.current!;
    if (entry.entry != _entry) {
      await _load(entry, jam);
    } else {
      await _follow(jam);
    }
  }

  Future<void> _release() async {
    _attached = false;
    _jam = null;
    await _silence();
    _setPausedHere(false);
    _interrupted = false;
    facade.setRepeat(_repeatBefore);
    await facade.setSpeed(ownSpeed());
  }

  /// Not a speaker (any more): the player is given up. `pause` would not do: a player a call has paused starts again when the call ends.
  Future<void> _silence() async {
    _generation++;
    final was = _speaking;
    _speaking = false;
    _entry = null;
    _anchor = null;
    _waitingForClock = false;
    _setLoading(false);
    if (was) await facade.yieldPlayback();
    if (_speed != 1) await _setSpeed(1);
  }

  (int, int, bool) _anchorOf(JamSnapshot jam) =>
      (jam.anchorServerMs, jam.anchorPosMs, jam.playing);

  bool get _mayStart => !_interrupted && !_pausedHere && clockReady();

  Future<void> _load(JamEntry entry, JamSnapshot jam) async {
    final generation = ++_generation;
    _entry = entry.entry;
    _endSent = null;
    _position = Duration.zero;
    _anchor = _anchorOf(jam);
    _setLoading(true);
    final starts = jam.playing && _mayStart;
    final ok = await songs.load(entry,
        at: Duration(milliseconds: positionNowMs()), playing: starts);
    if (generation != _generation) return; // the Jam moved on while it loaded
    _setLoading(false);
    if (!ok) {
      notify('This phone has no audio for "${entry.song.title}".');
      await send(JamCommand.cannot(entry.entry));
      return;
    }
    _waitingForClock = jam.playing && !starts;
    _movedAt = _mono();
    final queue = _jam?.queue ?? jam.queue;
    final after = (_jam?.index ?? jam.index) + 1;
    unawaited(songs.prepare(queue.skip(after).take(2).toList()));
    // The Jam may have changed while the song was got.
    final latest = _jam;
    if (latest != null && latest.current?.entry == entry.entry) {
      await _follow(latest);
    }
  }

  /// The same song: play, pause or a new position.
  Future<void> _follow(JamSnapshot jam) async {
    final key = _anchorOf(jam);
    if (key == _anchor || _loading) return;
    final wasPlaying = _anchor?.$3 ?? false;
    _anchor = key;
    if (!jam.playing) {
      _waitingForClock = false;
      if (wasPlaying) await facade.yieldPlayback();
      await facade.setPausedPosition(Duration(milliseconds: jam.anchorPosMs));
      return;
    }
    if (!_mayStart) {
      _waitingForClock = !_interrupted && !_pausedHere;
      return;
    }
    await _moveAndPlay(play: !wasPlaying || !facade.snapshot.isPlaying);
  }

  Future<void> _moveAndPlay({required bool play}) async {
    _waitingForClock = false;
    _movedAt = _mono();
    final target = Duration(milliseconds: positionNowMs());
    if (play) {
      await facade.setPausedPosition(target);
      await facade.play();
    } else {
      await facade.seek(target);
    }
  }

  /// Every second: start when the clock is ready, and keep in step.
  Future<void> tick() async {
    final jam = _jam;
    if (!_speaking || _loading || jam == null || !jam.playing) return;
    if (_waitingForClock) {
      if (_mayStart) await _moveAndPlay(play: true);
      return;
    }
    if (!_mayStart) return;
    final snapshot = facade.snapshot;
    if (!snapshot.isPlaying || snapshot.isLoading) return;
    if (_mono() - _movedAt < settle.inMilliseconds) return;
    switch (_drift.decide(
        playerMs: _position.inMilliseconds,
        targetMs: positionNowMs(),
        speed: _speed,
        nudge: kJamCan.nudge)) {
      case SeekTo(:final targetMs):
        _movedAt = _mono();
        await facade.seek(Duration(milliseconds: targetMs));
      case SetSpeed(:final speed):
        await _setSpeed(speed);
      case Hold():
        break;
    }
  }

  Future<void> _setSpeed(double speed, {bool always = false}) async {
    if (!always && (speed - _speed).abs() < 0.0001) return;
    _speed = speed;
    await facade.setSpeed(speed);
  }

  void _onPosition(Duration position) {
    _position = position;
    final jam = _jam;
    final entry = _entry;
    if (!_speaking ||
        _loading ||
        jam == null ||
        entry == null ||
        !jam.playing) {
      return;
    }
    final length = facade.snapshot.duration;
    if (length > Duration.zero &&
        position >= length - _endSlack &&
        _endSent != entry) {
      _endSent = entry;
      unawaited(send(JamCommand.ended(entry)));
    }
  }

  /// A sleep timer that fired silences this phone, and the next song must not start it again.
  void _onSleepTimer(SleepTimerStatus status) {
    final armed = status.mode != SleepTimerMode.off;
    if (_sleepArmed && !armed && _speaking && !facade.snapshot.isPlaying) {
      _setPausedHere(true);
    }
    _sleepArmed = armed;
  }

  Future<void> onInterruption(JamInterruption what) async {
    if (!_attached) return;
    switch (what) {
      case JamInterruption.began:
        _interrupted = true; // the system has paused the player itself
      case JamInterruption.ended:
        if (!_interrupted) return;
        _interrupted = false;
        if (_speaking && (_jam?.playing ?? false) && !_pausedHere) {
          await _moveAndPlay(play: true);
        }
      case JamInterruption.headphonesGone:
        if (_speaking) _setPausedHere(true);
    }
  }

  /// The way back after headphones were unplugged (or a sleep timer): this phone plays the Jam again.
  Future<void> resumeHere() async {
    if (!_pausedHere) return;
    _setPausedHere(false);
    if (_speaking && (_jam?.playing ?? false) && _mayStart) {
      await _moveAndPlay(play: true);
    }
  }

  void _setPausedHere(bool value) {
    if (_pausedHere == value) return;
    _pausedHere = value;
    onPausedHere?.call(value);
  }

  void _setLoading(bool value) {
    if (_loading == value) return;
    _loading = value;
    onLoading?.call(value);
  }
}
