import 'dart:async';
import 'dart:math' as math;

import '../../core/logger.dart';

import '../../data/jam/jam_clock.dart';
import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import 'jam_providers.dart';

/// Something outside the app that silences this phone, from the system's own signals (never guessed from what the player does): a call or
/// another app taking the sound began or ended, or the headphones were unplugged.
enum JamInterruption { began, ended, headphonesGone }

/// The person's own listening, kept while a Jam has their player: its list, the song, the place, and how it was played.
typedef _OwnPlace = ({
  List<QueueItem> items,
  int index,
  Duration position,
  bool shuffle,
  RepeatKind repeat,
  String? context,
  String? name,
});

/// Puts a Jam's songs into this phone's player.
abstract interface class JamSongPlayer {
  /// Loads the song of [entry] at the place [at] says when it gets to the player, playing or paused. `false` when this phone has no audio
  /// for it. [reached] is called just before the player is touched: from there on the new song has the player.
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached});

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
    Timer Function(Duration, void Function())? later,
    this.tickEvery = const Duration(seconds: 1),
    this.settle = const Duration(seconds: 3),
    this.silenceOldAfter = const Duration(milliseconds: 400),
  })  : _later = later ?? ((d, cb) => Timer(d, cb)),
        _interruptions = interruptions,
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

  /// Where the Jam's clock stands in the current song. Not stopped at the song's listed length: a recording is often longer than its listing,
  /// and a player that follows a stopped clock is pulled back again and again (B-160).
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
  final Timer Function(Duration, void Function()) _later;
  final Duration tickEvery;

  /// A song that is not there within this long silences the one before it: the next title must not be heard over the old song.
  final Duration silenceOldAfter;

  /// After this phone moved the music, how long its player is left alone before it is measured again: a player that has not caught up yet
  /// must not be moved again and again. Also how long a player may be silent, while this phone should sound, before it is started again
  /// (then twice as long each time, to eight times).
  final Duration settle;

  /// How close to the end counts as "the song ended" for a player that has stopped there (a player may stop a little short of its own
  /// reckoning of the length).
  static const _endSlack = Duration(milliseconds: 800);

  /// How close to the end a player that still sounds must be for the song to be said over: said sooner, the Jam moves on at once and
  /// everybody loses the rest of it (B-159).
  static const _endNear = Duration(milliseconds: 100);

  /// A player standing this close to the place it is asked for is left where it is: moving it would make it fetch before it sounds.
  static const _near = Duration(seconds: 1);

  final List<StreamSubscription<Object?>> _subs = [];
  Timer? _ticker;

  bool _attached = false;

  /// What the person was listening to before the Jam took this phone's player: given back, paused where it was, when the Jam ends or
  /// this phone leaves it (P4-02 R2). Nothing when there was nothing, or when the player already held a Jam's song.
  _OwnPlace? _own;
  bool _speaking = false;
  bool _interrupted = false;
  bool _pausedHere = false;
  bool _loading = false;
  bool _waitingForClock = false;
  bool _sleepArmed = false;
  JamSnapshot? _jam;

  /// The entry this phone is working on, and the one whose song the player really holds (none while it loads, or when it could not).
  int? _entry;
  int? _held;
  (int, (int, int, bool)?)? _endSent;
  (int, int, bool)? _anchor;
  Duration _position = Duration.zero;
  int _positionAt = 0;
  bool _endArmed = false;
  int _movedAt =
      -1099511627776; // long ago (-2^40; a shift that far is 0 in a browser)

  /// Waits out the last moment of a song that still sounds.
  Timer? _atEnd;

  /// Since when the player has been neither sounding nor loading although this phone should sound, and how often it was started again.
  int? _quietSince;
  int _wakes = 0;
  double _speed = 1;
  int _generation = 0;
  RepeatKind _repeatBefore = RepeatKind.off;
  JamSession? _latest;
  Future<void> _turn = Future.value();

  /// This phone is silent although it is a speaker: the person's doing (headphones, a sleep timer) or the system's (a call, another app).
  bool get pausedHere => _pausedHere || _interrupted;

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
    _stopWaitingForTheEnd();
    for (final s in _subs) {
      unawaited(s.cancel());
    }
    _subs.clear();
  }

  /// The Jam changed, or this phone entered or left it. One change is worked at a time, and always the newest: what arrived while a song
  /// was being got is applied after it, and what was overtaken is skipped.
  Future<void> onSession(JamSession session) {
    _latest = session;
    return _turn = _turn.then((_) async {
      final next = _latest;
      if (next == null) return;
      _latest = null;
      await _apply(next);
    }).catchError((Object error) {
      Log.warn('jam', 'the speaker could not follow the Jam', error);
    });
  }

  Future<void> _apply(JamSession session) async {
    final jam = session.jam;
    // A Jam with no song and nobody else in it leaves the player alone.
    if (!session.live || jam == null) {
      if (_attached) await _release();
      return;
    }
    if (!_attached) {
      _attached = true;
      _repeatBefore = facade.snapshot.repeat;
      _own = _ownPlace();
      // Whatever this phone was playing for itself stops where it is: it is the Jam's phone now. The Jam moves the list, not the player.
      await facade.yieldPlayback();
      // Read again: a snapshot is not built anew as a song moves along, and giving the player up builds it with the place it stopped at.
      _own = _ownPlace();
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
    _setSilentHere(pausedHere: false, interrupted: false);
    facade.setRepeat(_repeatBefore);
    await facade.setSpeed(ownSpeed());
    final own = _own;
    _own = null;
    if (own == null) {
      // Nothing of the person's was there before the Jam: its last song must not stay in their player as if it were theirs (never a
      // Jam song kept as "mine"), and the next Play must not play it outside the Jam.
      if (facade.queue.items.isNotEmpty) await facade.stopAndClear();
      return;
    }
    // The person's own music is back: the same list, the same song, the same place, paused (P4-02 R2). The Jam never changed it; this
    // phone only gave the player to the Jam for a while.
    await facade.restorePausedQueue(
      own.items,
      currentIndex: own.index,
      position: own.position,
      shuffle: own.shuffle,
      repeat: own.repeat,
      context: own.context,
      sourceName: own.name,
    );
  }

  /// What the person was listening to just before the Jam took the player, or null when that cannot be told: nothing was playing, or
  /// what the player holds is already the Jam's (the app was started in the middle of a Jam).
  _OwnPlace? _ownPlace() {
    final queue = facade.queue;
    final shown = facade.snapshot;
    if (queue.items.isEmpty || shown.sourceId == 'jam') return null;
    return (
      items: List<QueueItem>.unmodifiable(queue.items),
      index: queue.currentIndex < 0 ? 0 : queue.currentIndex,
      position: shown.position,
      shuffle: shown.shuffle,
      repeat: shown.repeat,
      context: shown.sourceId,
      name: shown.sourceName,
    );
  }

  /// Not a speaker (any more): the player is given up. `pause` would not do: a player a call has paused starts again when the call ends.
  Future<void> _silence() async {
    _generation++;
    final was = _speaking;
    _speaking = false;
    _entry = null;
    _held = null;
    _anchor = null;
    _waitingForClock = false;
    _awake();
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
    _held = null;
    _endSent = null;
    _endArmed = false;
    _stopWaitingForTheEnd();
    _awake();
    _positionIs(Duration.zero);
    _anchor = _anchorOf(jam);
    _setLoading(true);
    // Only while the song is being got: once the new one has the player, giving the player up would take IT away.
    var reached = false;
    final silence = _later(silenceOldAfter, () {
      if (generation == _generation && !reached) {
        unawaited(facade.yieldPlayback());
      }
    });
    final starts = jam.playing && _mayStart;
    final bool ok;
    try {
      ok = await songs.load(entry,
          at: () => Duration(milliseconds: positionNowMs()),
          playing: starts,
          reached: () {
            reached = true;
            silence.cancel();
          });
    } finally {
      silence.cancel();
    }
    if (generation != _generation) {
      if (!_speaking) await facade.yieldPlayback();
      return;
    }
    _setLoading(false);
    if (!ok) {
      await facade
          .yieldPlayback(); // whatever the player still holds is not this song
      notify('This phone has no audio for "${entry.song.title}".');
      await send(JamCommand.cannot(entry.entry));
      return;
    }
    _held = entry.entry;
    _waitingForClock = jam.playing && !starts;
    _movedAt = _mono();
    if (!starts) {
      // Not to sound yet: loaded all the same, so that the start is only a start (B-150).
      final at = Duration(milliseconds: positionNowMs());
      await facade.loadPaused();
      _positionIs(at);
    }
    unawaited(songs.prepare(jam.queue.skip(jam.index + 1).take(2).toList()));
  }

  /// The same song: play, pause or a new position.
  Future<void> _follow(JamSnapshot jam) async {
    final key = _anchorOf(jam);
    if (key == _anchor || _loading) return;
    if (_held == null || _held != _entry) {
      // This phone could not get the song before: a new start or place is a reason to try again, never to play what it holds instead.
      await _load(jam.current!, jam);
      return;
    }
    final wasPlaying = _anchor?.$3 ?? false;
    _anchor = key;
    _endArmed = false;
    _stopWaitingForTheEnd();
    _awake();
    if (!jam.playing) {
      _waitingForClock = false;
      await _pauseAt(Duration(milliseconds: jam.anchorPosMs),
          wasPlaying: wasPlaying);
      return;
    }
    if (!_mayStart) {
      _waitingForClock = !_interrupted && !_pausedHere;
      return;
    }
    await _moveAndPlay(play: !wasPlaying || !facade.snapshot.isPlaying);
  }

  /// The Jam stands at [at]. The song stays loaded, so that the next start is heard at once (B-150). A player that a call or another app
  /// holds is given up instead: it may start again by itself when that ends, and a pause does nothing to a player already paused (B-142).
  Future<void> _pauseAt(Duration at, {required bool wasPlaying}) async {
    final here = _playerNow();
    if (_interrupted) {
      await facade.yieldPlayback();
    } else if (wasPlaying || facade.snapshot.isPlaying) {
      // A paused Jam never leaves a player sounding, whatever the phone thought it was doing.
      await facade.pause();
    }
    await _moveTo(at, from: here);
  }

  /// Moves the player to [target] without ever dropping a song it holds; one that stands within [_near] of it is left where it is.
  Future<void> _moveTo(Duration target, {required Duration from}) async {
    if ((target - from).abs() < _near) {
      _positionIs(from);
      return;
    }
    _positionIs(target);
    await facade.seek(target);
  }

  Future<void> _moveAndPlay({required bool play}) async {
    // No sound before the clock can be trusted: a start (after a call, or back here) waits for it, and the next tick makes it.
    if (play && !clockReady()) {
      _waitingForClock = true;
      return;
    }
    _waitingForClock = false;
    _movedAt = _mono();
    final from = _playerNow();
    final target = Duration(milliseconds: positionNowMs());
    if (play) {
      final generation = _generation;
      await _moveTo(target, from: from);
      // The Jam may have paused or moved on meanwhile: a start that is too late must not be heard.
      if (generation != _generation ||
          !(_jam?.playing ?? false) ||
          !_mayStart) {
        return;
      }
      await facade.play();
    } else {
      _positionIs(target);
      await facade.seek(target);
    }
  }

  bool get _holdsTheSong => _held != null && _held == _jam?.current?.entry;

  /// Where the player is now: what it last said, plus the time since (it says so a few times a second at most, and a measurement against a
  /// stale position would move a player that is in step).
  Duration _playerNow() {
    if (!facade.snapshot.isPlaying) return _position;
    return _position +
        Duration(milliseconds: ((_mono() - _positionAt) * _speed).round());
  }

  void _positionIs(Duration position) {
    _position = position;
    _positionAt = _mono();
  }

  /// Every second: start when the clock is ready, and keep in step.
  Future<void> tick() async {
    final jam = _jam;
    if (!_speaking || _loading || jam == null || !jam.playing) return;
    if (!_holdsTheSong) return;
    if (_waitingForClock) {
      if (_mayStart) await _moveAndPlay(play: true);
      return;
    }
    if (!_mayStart) return;
    _checkEnd(_position);
    final snapshot = facade.snapshot;
    if (snapshot.isLoading) {
      _quietSince = null;
      return;
    }
    if (!snapshot.isPlaying) {
      await _wake();
      return;
    }
    _awake();
    if (_mono() - _movedAt < settle.inMilliseconds) return;
    final here = _playerNow().inMilliseconds;
    final target = positionNowMs();
    final action = _drift.decide(
        playerMs: here, targetMs: target, speed: _speed, nudge: kJamCan.nudge);
    Log.debug('jam',
        'in step: entry=$_held player=${here}ms jam=${target}ms speed=$_speed do=${action.runtimeType}');
    switch (action) {
      case SeekTo(:final targetMs):
        _movedAt = _mono();
        _positionIs(Duration(milliseconds: targetMs));
        await facade.seek(Duration(milliseconds: targetMs));
      case SetSpeed(:final speed):
        _positionIs(_playerNow());
        await _setSpeed(speed);
      case Hold():
        break;
    }
  }

  void _awake() {
    _quietSince = null;
    _wakes = 0;
  }

  /// This phone should sound and its player does not, with no call, headphones or timer to say why: whatever stopped it, it is started
  /// again. Never at the end of a song (the next one is on its way).
  Future<void> _wake() async {
    if (_endSent == (_held!, _anchor)) return;
    final length = facade.snapshot.duration;
    if (length > Duration.zero &&
        positionNowMs() >= (length - _endSlack).inMilliseconds) {
      return;
    }
    final now = _mono();
    final since = _quietSince ??= now;
    if (now - since < settle.inMilliseconds << math.min(_wakes, 3)) return;
    _wakes++;
    _quietSince = now;
    Log.info('jam',
        'this phone is silent while the Jam plays; starting it again (try $_wakes)');
    // Whatever stopped it, a fresh load is what brings it back: the player it holds has already been asked to play.
    await facade.yieldPlayback();
    // A given up player is only told where to load.
    final at = Duration(milliseconds: positionNowMs());
    _positionIs(at);
    await facade.seek(at);
    await _moveAndPlay(play: true);
  }

  Future<void> _setSpeed(double speed, {bool always = false}) async {
    if (!always && (speed - _speed).abs() < 0.0001) return;
    _speed = speed;
    await facade.setSpeed(speed);
  }

  void _onPosition(Duration position) {
    _positionIs(position);
    if (_speaking && !_loading && (_jam?.playing ?? false)) _checkEnd(position);
  }

  /// Says that the song ended, once for each start of it (repeat one starts the same entry again). A position near the end right after this
  /// phone moved is the player not having moved yet: it counts only once the player has been seen elsewhere, or after the settling time.
  void _checkEnd(Duration position) {
    if (!_holdsTheSong) return;
    final length = facade.snapshot.duration;
    if (length <= Duration.zero) return;
    if (position < length - _endSlack) {
      _endArmed = true;
      return;
    }
    if (!_endArmed && _mono() - _movedAt < settle.inMilliseconds) return;
    final key = (_held!, _anchor);
    if (_endSent == key) return;
    final left = length - position;
    if (left > _endNear && facade.snapshot.isPlaying) {
      _atEnd ??= _later(left - _endNear, () {
        _atEnd = null;
        if (_speaking && !_loading && (_jam?.playing ?? false)) {
          _checkEnd(_playerNow());
        }
      });
      return;
    }
    _endSent = key;
    unawaited(send(JamCommand.ended(_held!)));
  }

  void _stopWaitingForTheEnd() {
    _atEnd?.cancel();
    _atEnd = null;
  }

  /// A sleep timer that fired silences this phone, and the next song must not start it again.
  void _onSleepTimer(SleepTimerStatus status) {
    final armed = status.mode != SleepTimerMode.off;
    if (_sleepArmed && !armed && _speaking && !facade.snapshot.isPlaying) {
      _setSilentHere(pausedHere: true);
    }
    _sleepArmed = armed;
  }

  Future<void> onInterruption(JamInterruption what) async {
    if (!_attached) return;
    Log.info('jam', 'this phone: ${what.name}');
    switch (what) {
      case JamInterruption.began:
        // The system has paused the player itself. Another app that takes the sound for good never says that it ended.
        _setSilentHere(interrupted: true);
        // In a paused Jam nothing should be sounding, but the call may have found the player still playing (the Jam's pause arriving with
        // it) and would then start it again when it ends. Given up, it cannot (B-142).
        if (_speaking && !(_jam?.playing ?? true)) await facade.yieldPlayback();
      case JamInterruption.ended:
        if (!_interrupted) return;
        _setSilentHere(interrupted: false);
        if (_speaking && _holdsTheSong && _jam!.playing && !_pausedHere) {
          await _moveAndPlay(play: true);
        }
      case JamInterruption.headphonesGone:
        if (_speaking) _setSilentHere(pausedHere: true);
    }
  }

  /// The way back for a phone that is silent (a call, another app, headphones, a sleep timer): the person asks it to play the Jam again.
  Future<void> resumeHere() async {
    if (!pausedHere) return;
    _setSilentHere(pausedHere: false, interrupted: false);
    if (_speaking && _holdsTheSong && _jam!.playing) {
      await _moveAndPlay(play: true);
    }
  }

  void _setSilentHere({bool? pausedHere, bool? interrupted}) {
    final before = this.pausedHere;
    _pausedHere = pausedHere ?? _pausedHere;
    _interrupted = interrupted ?? _interrupted;
    _awake();
    if (before == this.pausedHere) return;
    Log.info('jam', 'paused on this phone: ${this.pausedHere}');
    onPausedHere?.call(this.pausedHere);
  }

  void _setLoading(bool value) {
    if (_loading == value) return;
    _loading = value;
    onLoading?.call(value);
  }
}
