import 'dart:async';
import 'dart:convert';
import 'dart:math';

import 'package:flutter/foundation.dart';

import '../core/logger.dart';
import '../core/result.dart';
import '../core/safe_int.dart';
import '../data/db/app_database.dart';
import '../data/encore/encore_api.dart';
import '../data/encore/encore_live.dart';
import '../data/encore/encore_models.dart';
import '../data/sync/sync_state_store.dart';
import '../features/player/playback_facade.dart';
import '../playback/queue_model.dart';

/// The revision the phone has incorporated for one server. It is separate from
/// the local player snapshot: the snapshot must still work without a network.
abstract interface class PlaybackRevisionStore {
  Future<PlaybackStoredState> load();
  Future<void> save(PlaybackStoredState state);
}

/// The revision seen by this phone and the age of a local snapshot that has
/// not reached the server yet. The queue itself remains the player's normal
/// offline state; this small marker makes a restart/reconnect settle it.
class PlaybackStoredState {
  const PlaybackStoredState({required this.revision, this.pendingAtMs});

  final int revision;
  final int? pendingAtMs;
}

class DbPlaybackRevisionStore implements PlaybackRevisionStore {
  DbPlaybackRevisionStore(SyncStateStore store) : _store = store;

  static const key = 'playback.remoteRevision';
  static const pendingKey = 'playback.pendingAtMs';
  final SyncStateStore _store;

  @override
  Future<PlaybackStoredState> load() async => PlaybackStoredState(
        revision: await _store.getInt(key) ?? 0,
        pendingAtMs: await _store.getInt(pendingKey),
      );

  @override
  Future<void> save(PlaybackStoredState state) async {
    await _store.setInt(key, state.revision);
    await _store.setInt(pendingKey, state.pendingAtMs);
  }
}

/// In-memory revision store for the playback-sync tests.
class MemoryPlaybackRevisionStore implements PlaybackRevisionStore {
  int value;
  int? pendingAtMs;

  MemoryPlaybackRevisionStore([this.value = 0, this.pendingAtMs]);

  @override
  Future<PlaybackStoredState> load() async =>
      PlaybackStoredState(revision: value, pendingAtMs: pendingAtMs);

  @override
  Future<void> save(PlaybackStoredState state) async {
    value = state.revision;
    pendingAtMs = state.pendingAtMs;
  }
}

/// A holder of the one-device lease counts as playing only this long after its last word: three heartbeats (docs/17; every client applies it).
const Duration holderFreshFor = Duration(seconds: 45);

/// The most revision conflicts one write chases before it leaves the rest to the next heartbeat.
const int _maxConflicts = 5;

/// What another of this person's devices is playing right now.
@immutable
class PlayingElsewhere {
  const PlayingElsewhere({required this.name, required this.state});

  final String name;
  final EncorePlaybackState state;
}

/// Mirrors the small, shared playback snapshot of an Encore server, and keeps
/// one device at a time playing (P2-09).
///
/// It is a layer beside the player, not part of it: it observes local actions,
/// uses the live channel only to become quicker, and can be disabled when a
/// later Jam owns playback. The player remains fully usable offline.
class PlaybackSync {
  PlaybackSync({
    required PlaybackFacade player,
    required EncoreApi? Function() api,
    required Stream<LiveEvent>? Function() liveEvents,
    required Future<Map<String, TrackRow>> Function(List<String> ids)
        lookupTracks,
    required Future<void> Function(EncoreRef ref) ingest,
    required PlaybackRevisionStore revisions,
    this.heartbeat = const Duration(seconds: 15),
    Timer Function(Duration, void Function()) timer = Timer.new,
    bool Function() suspended = _notSuspended,
    int Function() nowMs = _systemNowMs,
    int Function() steadyMs = _systemSteadyMs,
    void Function(bool sounding) holdLine = _noLine,
    bool Function() lineUp = _lineIsUp,
    this.deafAsk = const Duration(seconds: 5),
    this.askWait = const Duration(seconds: 2),
  })  : _holdLine = holdLine,
        _lineUp = lineUp,
        _player = player,
        _api = api,
        _liveEvents = liveEvents,
        _lookupTracks = lookupTracks,
        _ingest = ingest,
        _revisions = revisions,
        _timer = timer,
        _suspended = suspended,
        _nowMs = nowMs,
        _steadyMs = steadyMs;

  static bool _notSuspended() => false;
  static void _noLine(bool sounding) {}
  static bool _lineIsUp() => true;
  static int _systemNowMs() => DateTime.now().millisecondsSinceEpoch;
  static final Stopwatch _sinceStart = Stopwatch()..start();
  static int _systemSteadyMs() => _sinceStart.elapsedMilliseconds;

  final PlaybackFacade _player;
  final void Function(bool sounding) _holdLine;
  final bool Function() _lineUp;

  /// How often a sounding phone whose live channel is not connected reads the shared state (rule 8a).
  final Duration deafAsk;

  /// The longest a person's Play waits for the server before it sounds, the turn queue included (rule 10b).
  final Duration askWait;
  final EncoreApi? Function() _api;
  final Stream<LiveEvent>? Function() _liveEvents;
  final Future<Map<String, TrackRow>> Function(List<String> ids) _lookupTracks;
  final Future<void> Function(EncoreRef ref) _ingest;
  final PlaybackRevisionStore _revisions;
  final Timer Function(Duration, void Function()) _timer;
  final bool Function() _suspended;
  final int Function() _nowMs;
  final int Function() _steadyMs;

  /// The only regular network work: while audio is actually playing, one
  /// compact write every fifteen seconds. Paused phones hold no timer.
  final Duration heartbeat;

  final List<StreamSubscription<Object?>> _subscriptions = [];
  StreamSubscription<LiveEvent>? _liveSubscription;
  Timer? _heartbeat;
  bool _started = false;
  bool _disposed = false;
  bool _applyingRemote = false;
  bool _writing = false;
  Future<void>? _refreshing;

  /// Reads and writes of the shared state take turns. A read that overtook this
  /// phone's own unanswered write (its own live frame, the app coming back to
  /// the front) took that write for another device's newer state, and the
  /// heartbeat stopped for the rest of the listening session.
  Future<void>? _turn;
  bool _writeQueued = false;

  /// What the last write handed to the server: one the server stored but whose
  /// answer was lost (Wi-Fi to mobile data) comes back looking like news.
  EncorePlaybackState? _sent;

  // ---------------------------------------------------- one device at a time

  /// What another device is playing now, for the screen. Null: nothing is.
  final ValueNotifier<PlayingElsewhere?> elsewhere = ValueNotifier(null);
  Timer? _elsewhereExpiry;

  /// How old the holder's word in [elsewhere] already was when it came, and when it came, by both of this phone's clocks.
  int _heardAgeMs = 0;
  int _heardAtMs = 0;
  int _heardAtSteady = 0;

  /// The song and place the quiet player was last left at by this layer (a state put into it, or the music given up): what tells that
  /// place from one the person chose here.
  ({String ref, Duration at})? _placed;

  /// Two places this close are the same one: the player does not move for less than a second.
  static const Duration _samePlace = Duration(milliseconds: 1500);

  /// Whether this server has the one-device rules; null until it said.
  bool? _claims;
  EncoreApi? _claimsOf;

  /// The device that holds the lease, as the server last said.
  String? _holder;

  /// When the person last started playback here, by both of this phone's clocks.
  int? _startedAtMs;
  int? _startedAtSteady;

  /// A claim still to be made, or waiting for its answer. Nothing pauses this phone meanwhile: the answer decides.
  bool _claimWanted = false;
  bool _claimQueued = false;

  /// The person's last start has not been heard here ([PlaybackSnapshot.isAudible]).
  bool _unheard = false;

  /// A claim for that start got no answer, or could not be sent.
  bool _unanswered = false;

  /// When this phone last sounded, by both its clocks.
  int? _soundedAtMs;
  int? _soundedAtSteady;

  /// Whether the player has sounded since its playing flag last went down.
  bool _soundRun = false;

  /// The newest revision whose words this phone knows as its own or has taken, since the person's last start.
  int _knownRevision = 0;
  EncorePlaybackState? _pending;
  int? _pendingAtMs;

  /// The steady clock beside [_pendingAtMs]; null for a marker from an earlier run.
  int? _pendingAtSteady;
  bool _needsLocalAction = false;
  PlaybackSnapshot? _lastSnapshot;
  Duration _position = Duration.zero;
  List<String> _lastQueueIds = const [];
  int _lastQueueIndex = -1;
  int _revision = 0;
  List<String> _confirmedQueueIds = const [];
  Future<void> _storeWrites = Future.value();
  bool _wasSuspended = false;
  bool _settlingAfterJam = false;

  Future<void> start() async {
    if (_started || _disposed) return;
    final stored = await _revisions.load();
    _revision = stored.revision;
    _pendingAtMs = stored.pendingAtMs;
    if (_disposed) return;
    _wasSuspended = _suspended();
    _started = true;
    _lastSnapshot = _player.snapshot;
    _position = _lastSnapshot!.position;
    _rememberQueue(_player.queue);
    _player.placeElsewhere = _placeElsewhere;
    _player.askBeforePlay = _askBeforePlay;
    _player.askBeforeTryingAgain = _askBeforeTryingAgain;
    _soundRun = _lastSnapshot!.isAudible;
    _subscriptions
      ..add(_player.snapshots.listen(_onSnapshot))
      // Position ticks are kept locally. They do not write by themselves: the
      // heartbeat is the one bounded, fifteen-second network cost.
      ..add(_player.positionStream.listen((position) => _position = position))
      ..add(_player.queueStream.listen(_onQueue))
      ..add(_player.stateChanges.listen((change) {
        if (_applyingRemote) return;
        switch (change) {
          case PlaybackStateChange.seeked:
            _requestWrite(localAction: true);
          case PlaybackStateChange.startedByPerson:
            _personStarted();
          case PlaybackStateChange.startedAfterAsking:
            _askedPlayStarted();
        }
      }));
    _followPlaying(_lastSnapshot!);
    // Sound already, before this layer was up: the person pressed Play in the app's first seconds. It is theirs, not somebody else's.
    if (_lastSnapshot!.isPlaying && !_suspended()) {
      _noteStart();
      _unheard = !_lastSnapshot!.isAudible;
      _claimWanted = true;
    }
    await onSessionChanged();
    _queueClaim();
    await refresh();
  }

  /// The current session may have changed from a plain music server to Encore,
  /// or back to another profile. The subscription is never an authority: a
  /// missed frame is repaired by [refresh].
  Future<void> onSessionChanged() async {
    await _liveSubscription?.cancel();
    _liveSubscription = null;
    if (_disposed || !_started) return;
    if (!identical(_api(), _claimsOf)) _forgetLease();
    // Another session, maybe: whoever is there now is told again what this phone wants.
    _holds = null;
    if (_api() == null) {
      _followPlaying(_player.snapshot);
      return;
    }
    _followPlaying(_player.snapshot);
    // The first Encore session often arrives just after [start]. A waiting
    // claim and a refresh here make that delayed cold start equivalent to one
    // already signed in.
    _queueClaim();
    unawaited(refresh());
    final events = _liveEvents();
    if (events == null) return;
    _liveSubscription = events.listen((event) {
      if (event.type == 'hello') {
        // A reconnect is the boundary where a retained offline write must be
        // compared before any remote state is allowed into the player. A
        // start made out of reach claims first, so the comparison knows who
        // plays; and the server may have been updated while it was away.
        _claims = null;
        _queueClaim();
        unawaited(refresh());
      } else if (event.type == 'playback.changed') {
        _onPlaybackChanged(event);
      } else if (event.type == 'device.takeover') {
        // The state says who holds the lease and since when; the frame is only the nudge.
        unawaited(_inTurn(() => _refreshNow(force: false)));
      }
    });
  }

  /// Called by the Jam wiring as it starts and ends. The raw engine remains
  /// observable, but while a Jam owns it no ordinary resume state may move in
  /// either direction. Ending a Jam forces a settle even if the server's
  /// revision did not move while the Jam was active.
  void onSuspensionChanged() {
    final suspended = _suspended();
    if (suspended) {
      // In a Jam this layer neither claims nor yields: the Jam holds the lease.
      _claimWanted = false;
      _hideElsewhere();
      _wasSuspended = true;
      _settlingAfterJam = false;
      _followPlaying(_player.snapshot);
      return;
    }
    if (!_wasSuspended) {
      _followPlaying(_player.snapshot);
      return;
    }
    _wasSuspended = false;
    _settlingAfterJam = true;
    _followPlaying(_player.snapshot);
    unawaited(refresh(force: true));
  }

  /// Called on cold start and whenever the app returns to the foreground.
  /// Failure is deliberately quiet: local playback remains exactly as it was.
  Future<void> refresh({bool force = false}) {
    if (!_started || _disposed || _suspended() || _api() == null) {
      return Future.value();
    }
    final running = _refreshing;
    if (running != null) {
      return force ? running.then((_) => refresh(force: true)) : running;
    }
    final future = _inTurn(() => _refreshNow(force: force))
        .whenComplete(() => _refreshing = null);
    _refreshing = future;
    return future;
  }

  /// One exchange with the server at a time, in the order asked. A step that
  /// fails never stops the ones behind it. A step must not wait for another
  /// turn: it calls the unqueued methods.
  Future<void> _inTurn(Future<void> Function() step) {
    final before = _turn;
    final done = Completer<void>();
    _turn = done.future;
    Future<void> run() async {
      try {
        if (before != null) await before;
        if (!_disposed) await step();
      } on Object catch (error) {
        Log.warn('playback-sync', 'a playback state step failed', error);
      } finally {
        if (identical(_turn, done.future)) _turn = null;
        done.complete();
      }
    }

    unawaited(run());
    return done.future;
  }

  /// At most one write waits for its turn: it sends whatever is newest then.
  void _queueWrite() {
    if (_writeQueued) return;
    _writeQueued = true;
    unawaited(_inTurn(() {
      _writeQueued = false;
      return _writePending();
    }));
  }

  Future<void> _refreshNow({required bool force}) async {
    try {
      final api = _api();
      if (api == null || _suspended()) return;
      await _supportsClaim(api);
      final result = await api.playback();
      final remote = result.valueOrNull;
      if (remote == null) {
        _logQuiet('reading playback state', result.failureOrNull);
        return;
      }
      await _receiveRemote(remote, api, force: force);
    } on Object catch (error) {
      Log.warn('playback-sync', 'reading playback state failed', error);
    }
  }

  void _onPlaybackChanged(LiveEvent event) {
    if (_disposed || _suspended()) return;
    final state = event.data['state'];
    if (_api() == null || state is! Map) {
      unawaited(refresh());
      return;
    }
    final remote = EncorePlaybackState.fromJson(state.cast<String, dynamic>());
    // Another device has taken the lease while this one sounds: stop at once.
    // Waiting for a turn could mean waiting out a write stuck on a bad link,
    // with two devices playing all that time (N6: two seconds).
    if (_stopIfTakenOver(remote, live: true)) return;
    // Judged in its turn: by then this phone's own write is answered, and its
    // own frame is old news.
    unawaited(_inTurn(() async {
      final api = _api();
      if (api == null || _suspended()) return;
      // An unsent local snapshot needs the GET response's server clock to
      // settle fairly. Otherwise the event already carries the newer state: do
      // not make an idle device fetch it just to replace its paused position.
      if (_pendingAtMs != null) {
        await _refreshNow(force: false);
      } else if (remote.rev > _revision) {
        await _receiveRemote(remote, api, live: true);
      }
    }));
  }

  /// Another device has taken the lease from this one, sounding or quiet: give the music up now. True when this phone was sounding: that
  /// word has been acted on and nothing more is to be done with it.
  bool _stopIfTakenOver(EncorePlaybackState remote, {bool live = false}) {
    final me = _me;
    final sounding = _player.snapshot.isPlaying;
    if (me == null ||
        remote.activeDevice == null ||
        remote.activeDevice == me ||
        remote.rev <= _revision ||
        _claimWanted ||
        _settlingAfterJam ||
        !(sounding || _holder == me)) {
      return false;
    }
    _noteHolder(remote, live: live);
    unawaited(_yield());
    if (!sounding) return false;
    // Heard and acted on: what is still on its way with an older revision is old news.
    unawaited(_remember(remote.rev, persist: false));
    return true;
  }

  Future<void> _receiveRemote(
    EncorePlaybackState remote,
    EncoreApi api, {
    bool force = false,
    bool live = false,
  }) async {
    if (_disposed || _suspended()) return;
    // A live frame can arrive before any refresh has managed to ask what this server can do.
    if (_claims == null) await _supportsClaim(api);
    final me = _me;
    if (me != null && remote.rev >= _revision) {
      final holder = remote.activeDevice;
      final lost = _holder == me && holder != null && holder != me;
      _noteHolder(remote, live: live);
      final sounding = _player.snapshot.isPlaying;
      if (!_settlingAfterJam && !_claimWanted) {
        if (holder == me && sounding) {
          // The holder always wins: it only needs the new revision, and its
          // own unsent words go out again. Its heartbeat never stops.
          _confirmedQueueIds = List<String>.of(remote.queue);
          await _remember(remote.rev);
          _needsLocalAction = false;
          // Words the server already holds (their answer was lost) need no second telling.
          if (_isWhatWeSent(remote) && identical(_pending, _sent)) {
            _clearPending();
          }
          if (_pending != null && !_writing) await _writePending();
          return;
        }
        // Sounding while another device holds the lease, or the lease just taken from this phone while it was quiet (a phone call
        // had paused it): give the player up. A quiet one then goes on to show what the other plays.
        if (holder != null && holder != me && (sounding || lost)) {
          if (sounding) await _remember(remote.rev, persist: false);
          await _yield();
          if (sounding) return;
        }
      }
    }
    if (!_settlingAfterJam && remote.rev > _revision && _isWhatWeSent(remote)) {
      // The server holds what this phone said and the answer never arrived:
      // there is nothing to settle, only its revision to take.
      _confirmedQueueIds = List<String>.of(remote.queue);
      await _remember(remote.rev);
      _needsLocalAction = false;
      _noteAgreed(remote);
      if (identical(_pending, _sent)) {
        _clearPending();
      } else if (!_writing) {
        await _writePending();
      }
      return;
    }
    // A Play asked about before it sounds is on its way (rule 10b), or a start that got no answer still waits (rule 10c): what is read
    // meanwhile is learnt, never put into the player. It would drop the waiting Play, or move the song that is loading.
    if ((_askedPlayUnderWay || _holdingBack()) && !_settlingAfterJam) {
      await _remember(remote.rev, persist: false);
      return;
    }
    if (_pendingAtMs != null) {
      // This is the server state against which a retained local snapshot is
      // about to be retried, so it is the queue the next PUT may omit.
      _confirmedQueueIds = List<String>.of(remote.queue);
      final local = _fromPlayer();
      // A marker with nothing on the player (the saved queue was unreadable, or emptied) has nothing to send: it must never empty the server's state.
      final haveLocal = local.ref != null || local.queue.isNotEmpty;
      // While another device is playing, nothing kept here overrides it, however the ages read.
      final theirsNow = _leaseElsewhere && elsewhere.value != null;
      if (haveLocal && !theirsNow && _localPendingIsNewer(remote)) {
        await _remember(remote.rev);
        _needsLocalAction = false;
        _pending = local;
        if (!_writing) await _writePending();
        return;
      }
      // A server without its clock is intentionally conservative: CF-41 says
      // it wins, rather than comparing timestamps from unrelated clocks.
      _clearPending();
      force = true;
    }
    if (!force && remote.rev <= _revision) return;
    // Do not let a delayed live frame make an older queue look confirmed:
    // that would make the next heartbeat send an otherwise unchanged queue.
    _confirmedQueueIds = List<String>.of(remote.queue);

    // Someone is already hearing music on this phone. A read must never cut
    // across that listening session; its next explicit local action uses the
    // newer revision instead of sending a stale write.
    final settlingAfterJam = _settlingAfterJam;
    if (_player.snapshot.isPlaying && !settlingAfterJam) {
      await _remember(remote.rev, persist: false);
      _needsLocalAction = true;
      return;
    }
    final applied = await _applyRemote(
      remote,
      api,
      allowWhilePlaying: settlingAfterJam,
    );
    if (applied) {
      _settlingAfterJam = false;
      _needsLocalAction = false;
      _knownRevision = remote.rev;
      await _remember(remote.rev);
    } else if (_player.snapshot.isPlaying && !settlingAfterJam) {
      await _remember(remote.rev, persist: false);
      _needsLocalAction = true;
    }
  }

  bool _isWhatWeSent(EncorePlaybackState remote) {
    final sent = _sent;
    return sent != null &&
        remote.ref == sent.ref &&
        remote.positionMs == sent.positionMs &&
        remote.index == sent.index &&
        remote.context == sent.context &&
        remote.shuffle == sent.shuffle &&
        remote.repeat == sent.repeat &&
        _sameIdLists(remote.queue, sent.queue);
  }

  bool _localPendingIsNewer(EncorePlaybackState remote) {
    final localAt = _pendingAtMs;
    final serverTime = remote.serverTime;
    if (localAt == null || serverTime == null) return false;
    final localAge = _ageSince(localAt, _pendingAtSteady);
    if (localAge == null) return false;
    final serverAge =
        (serverTime - remote.updatedAt).clamp(0, maxSafeInt).toInt();
    return localAge.clamp(0, maxSafeInt) < serverAge;
  }

  /// This device's id, only on a server with the one-device rules: without them nobody is ever paused for what a state says about a holder.
  String? get _me => _claims == true ? _api()?.deviceId : null;

  bool get _holdingHere => _holder != null && _holder == _me;

  /// Another device holds the lease. A fact the server told, never a time window: on a real phone the paused snapshot of a forced pause can
  /// arrive long after `pause()` returned, and it must still write nothing.
  bool get _leaseElsewhere => _me != null && _holder != null && _holder != _me;

  Future<bool?> _supportsClaim(EncoreApi api) async {
    if (!identical(api, _claimsOf)) {
      _claimsOf = api;
      _claims = null;
    }
    if (_claims != null) return _claims;
    final info = (await api.info()).valueOrNull;
    if (info == null) return null;
    return _claims = info.hasPlaybackClaim;
  }

  void _forgetLease() {
    _claims = null;
    _claimsOf = null;
    _holder = null;
    // A waiting claim stays: a renewed session is the same server, and the person's press still stands.
    _hideElsewhere();
  }

  void _personStarted() {
    if (_disposed || !_started || _suspended() || _api() == null) return;
    _noteStart();
    // The music is wanted here: the screen stops saying it is elsewhere.
    _hideElsewhere();
    _wantClaim();
  }

  void _noteStart() {
    _startedAtMs = _nowMs();
    _startedAtSteady = _steadyMs();
    _unheard = true;
    _unanswered = false;
    _knownRevision = _revision;
  }

  /// What the player shows about sound. True when sound has just begun: the playing flag alone also says it for a player that only
  /// means to (rule 10c).
  bool _noteSound(PlaybackSnapshot? previous, PlaybackSnapshot snapshot) {
    final audible = snapshot.isAudible;
    if (audible || (previous?.isAudible ?? false)) {
      _soundedAtMs = _nowMs();
      _soundedAtSteady = _steadyMs();
    }
    // Another song that is not sounding yet: whatever sounded before it was not it.
    if (!audible && previous?.track?.id != snapshot.track?.id) _unheard = true;
    final began = audible && !_soundRun;
    if (audible) {
      _soundRun = true;
      if (_unheard) {
        _unheard = false;
        // A claim that was held back goes now: this phone has sounded (rules 2 and 6).
        if (_claimWanted) _queueClaim();
        unawaited(_saveStored());
      }
    } else if (!snapshot.isPlaying) {
      _soundRun = false;
    }
    return began;
  }

  /// P2-09 rule 10c: a start whose claim got no answer and that has not sounded is held back. Nothing of it is sent from here: it is
  /// settled by sound, by the player's try again, or by its end (paused, given up, replaced), which drops it.
  bool _holdingBack() {
    if (!_claimWanted || !_unanswered || !_unheard) return false;
    if (_player.startOnItsWay) return true;
    Log.info('playback-sync',
        'a start that never sounded is over: nothing of it is sent');
    _claimWanted = false;
    _unanswered = false;
    _clearPending();
    return false;
  }

  Future<TryAgain>? _judging;

  /// P2-09 rule 10c (B-176): the player is about to make by itself a start it had to wait with. One read and one decision, for the
  /// claim and the sound alike.
  Future<TryAgain> _askBeforeTryingAgain(String songId, Duration here) {
    if (_disposed ||
        !_started ||
        _suspended() ||
        _api() == null ||
        _claims == false) {
      return Future.value(const TryAgain.go());
    }
    return _judging ??= _judge(songId, here).whenComplete(() {
      _judging = null;
    });
  }

  Future<TryAgain> _judge(String songId, Duration here) async {
    var told = const TryAgain.notYet();
    await _inTurn(() async {
      final api = _api();
      if (api == null || _suspended()) return;
      final supported = await _supportsClaim(api);
      if (supported == false) {
        _claimWanted = false;
        told = const TryAgain.go();
        return;
      }
      final me = api.deviceId;
      if (supported == null || me == null) return;
      final read = await api.playback();
      final remote = read.valueOrNull;
      if (remote == null) {
        _logQuiet('asking before trying again', read.failureOrNull);
        return;
      }
      if (_disposed || _suspended()) return;
      if (_anotherHasHadIt(remote, me)) {
        await _giveStartUp(remote, api);
        told = const TryAgain.over();
        return;
      }
      final readAtMs = _nowMs();
      final readAtSteady = _steadyMs();
      final known = _knownRevision;
      var latest = remote;
      // A claim only where one is owed: this phone does not hold the music, or the server never answered for this start. A holder that
      // carries on after a lost connection says nothing new.
      if (_claimWanted || remote.activeDevice != me) {
        final startedAt = _startedAtMs;
        final result = await api.claimPlayback(_startAge());
        if (_disposed || _suspended()) return;
        final claim = result.valueOrNull;
        if (claim == null) {
          if (_refusesForGood(result.failureOrNull)) {
            _claimWanted = false;
            told = const TryAgain.go();
          }
          _logQuiet('claiming before trying again', result.failureOrNull);
          return;
        }
        // A new press meanwhile stands, and has its own claim.
        if (_startedAtMs != startedAt) return;
        _claimWanted = false;
        _unanswered = false;
        latest = claim.state;
        if (!claim.claimed) {
          await _remember(latest.rev);
          await _giveStartUp(latest, api);
          told = const TryAgain.over();
          return;
        }
      }
      await _remember(latest.rev);
      _noteHolder(latest);
      _confirmedQueueIds = List<String>.of(latest.queue);
      _needsLocalAction = false;
      // What a start that never sounded said about itself is not kept.
      if (_unheard) _clearPending();
      // From what was read before any claim: every revision past what this phone knew is somebody's word.
      final found = await _carriedOn(
          remote, api, _Question(songId, here, known),
          claims: 0, heardAtMs: readAtMs, heardAtSteady: readAtSteady);
      _knownRevision = latest.rev;
      _followPlaying(_player.snapshot);
      Log.info(
          'playback-sync',
          found == null
              ? 'trying again: nothing newer elsewhere'
              : 'trying again: going on from what the server holds');
      told = TryAgain.go(found);
    });
    return told;
  }

  /// Whether another device has had the music since this phone last sounded, or since the press when its start never did: it holds the
  /// lease and either plays now or has written since. Both as ages: this phone's own clocks against the server's own.
  bool _anotherHasHadIt(EncorePlaybackState remote, String me) {
    final holder = remote.activeDevice;
    if (holder == null || holder == me) return false;
    if (_freshFor(remote) != null) return true;
    final now = remote.serverTime;
    final press = _startedAtMs;
    final sound = _soundedAtMs;
    final ages = [
      if (press != null) _ageSince(press, _startedAtSteady),
      if (sound != null) _ageSince(sound, _soundedAtSteady),
    ].whereType<int>();
    // Where it cannot be told, quiet is the careful answer.
    if (now == null || ages.isEmpty) return true;
    return now - remote.updatedAt < ages.reduce(min);
  }

  /// Rule 10c: the start is over. Nothing of it is said; the player is given up and shows what is there.
  Future<void> _giveStartUp(EncorePlaybackState remote, EncoreApi api) async {
    Log.info('playback-sync',
        'not trying again: another device has had the music since');
    _unanswered = false;
    _unheard = false;
    _noteHolder(remote);
    await _yield();
    if (await _applyRemote(remote, api)) {
      _knownRevision = remote.rev;
      await _remember(remote.rev);
      _needsLocalAction = false;
      _noteHolder(remote);
    }
  }

  /// How old the person's start is, as a claim says it. A start nobody noted is as old as can be.
  Duration _startAge() {
    final startedAt = _startedAtMs;
    // The server gives the lease to the newest start. A player that came back by itself says how long ago the person last wanted it.
    final since =
        startedAt == null ? null : _ageSince(startedAt, _startedAtSteady);
    return since == null
        ? const Duration(days: 365)
        : Duration(milliseconds: since.clamp(0, maxSafeInt));
  }

  /// A definite no (this device is not signed in there, no such call): nothing to wait for. Out of reach or struggling is not one.
  static bool _refusesForGood(AppFailure? why) =>
      why is NotFoundFailure ||
      why is AuthFailure ||
      (why is ServerFailure && why.code == 'validation');

  /// A Play that waits for the claim's answer before it sounds, kept until its song has loaded.
  _Question? _question;

  /// Whether such a Play is still on its way to sound: the question open, or its song loading.
  bool get _askedPlayUnderWay {
    final question = _question;
    return question != null &&
        (!question.answered ||
            (_player.snapshot.isLoading && !_player.snapshot.isPlaying));
  }

  /// P2-09 rule 10b (B-171): a person's Play on this quiet phone while its live channel is not connected, so what it last heard of the
  /// other devices may be long wrong. The start is noted and claimed now, and what the answer says the listening has become is handed to
  /// the player before it sounds. Never longer than [askWait], the turn queue included: then the phone plays what it holds.
  Future<FoundListening?>? _askBeforePlay(String songId, Duration here) {
    if (_disposed ||
        !_started ||
        _suspended() ||
        _settlingAfterJam ||
        _api() == null ||
        _claims == false ||
        _lineUp()) {
      return null;
    }
    _noteStart();
    _claimWanted = true;
    _question?.answer(null);
    final question = _Question(songId, here, _revision);
    _question = question;
    final limit = _timer(askWait, () {
      if (question.answered) return;
      Log.info('playback-sync',
          'asked before playing: no answer in time, playing what this phone holds');
      question.answer(null);
    });
    unawaited(_inTurn(_claimNow).whenComplete(() {
      limit.cancel();
      question.answer(null);
    }));
    return question.future;
  }

  /// The player's word that a Play asked about is under way (or was paused before it sounded): its start is claimed already, or the
  /// claim is still on its way.
  void _askedPlayStarted() {
    if (_disposed || !_started || _suspended() || _api() == null) return;
    if (_claimWanted || _holdingHere) _hideElsewhere();
    _queueClaim();
    // The first thing said after the answer: it carries the place the player was given.
    if (_holdingHere) _requestWrite(localAction: true);
  }

  /// How long ago a moment was that this phone noted with both its clocks, or null when that cannot be told. The wall clock can be set back or
  /// forward; the steady one cannot, but it stands still while the phone sleeps. The longer of the two is the careful answer: something that
  /// looks older takes nothing from anybody. A wall clock now before the moment itself, with no steady one to help, tells nothing.
  int? _ageSince(int wallMs, int? steadyMs) {
    final wall = _nowMs() - wallMs;
    if (steadyMs == null) return wall < 0 ? null : wall;
    final steady = _steadyMs() - steadyMs;
    return wall > steady ? wall : steady;
  }

  void _wantClaim() {
    _claimWanted = true;
    _queueClaim();
  }

  void _queueClaim() {
    if (!_claimWanted || _claimQueued) return;
    _claimQueued = true;
    unawaited(_inTurn(() {
      _claimQueued = false;
      return _claimNow();
    }));
  }

  /// Makes the waiting claim. Without a device id yet, a network or an answer it is kept and tried again at the next heartbeat or reconnect.
  Future<void> _claimNow() async {
    final api = _api();
    if (!_claimWanted || api == null || _suspended()) return;
    final supported = await _supportsClaim(api);
    if (supported == null || api.deviceId == null) {
      _noteUnanswered();
      return;
    }
    if (!supported) {
      _claimWanted = false;
      return;
    }
    // Rule 10c: a start held back is not claimed from here, and one that is over is dropped.
    if (_holdingBack() || !_claimWanted) return;
    final startedAt = _startedAtMs;
    final result = await api.claimPlayback(_startAge());
    if (_disposed || _suspended()) return;
    final claim = result.valueOrNull;
    if (claim == null) {
      final why = result.failureOrNull;
      // A definite no: nothing to wait for. Otherwise it is kept.
      if (_refusesForGood(why)) {
        _claimWanted = false;
      } else if (_startedAtMs == startedAt) {
        _noteUnanswered();
      }
      _logQuiet('claiming playback', why);
      return;
    }
    final heardAtMs = _nowMs();
    final heardAtSteady = _steadyMs();
    await _remember(claim.state.rev);
    if (_startedAtMs != startedAt) {
      // Play was pressed again while the question was on its way.
      _queueClaim();
      return;
    }
    _claimWanted = false;
    _unanswered = false;
    _knownRevision = claim.state.rev;
    _confirmedQueueIds = List<String>.of(claim.state.queue);
    _noteHolder(claim.state);
    if (!claim.claimed) {
      await _yield();
      return;
    }
    _needsLocalAction = false;
    _followPlaying(_player.snapshot);
    final question = _question;
    if (question != null && !question.answered) {
      final found = await _carriedOn(claim.state, api, question,
          heardAtMs: heardAtMs, heardAtSteady: heardAtSteady);
      if (!question.answered) {
        Log.info(
            'playback-sync',
            found == null
                ? 'asked before playing: nothing newer there'
                : 'asked before playing: going on from what the server holds');
        // Nothing is written yet: the first word is the player's, once it holds what was found.
        question.answer(found);
        return;
      }
    }
    _requestWrite(localAction: true);
  }

  void _noteUnanswered() {
    _unanswered = true;
    unawaited(_saveStored());
  }

  /// What the claim's answer says the listening has become elsewhere, as something the player can take. Null: what this player holds
  /// stands (nothing was said there since this phone last heard, or the person chose a song or a place here).
  Future<FoundListening?> _carriedOn(
    EncorePlaybackState state,
    EncoreApi api,
    _Question question, {
    int claims = 1,
    required int heardAtMs,
    required int heardAtSteady,
  }) async {
    // A claim raises the revision by one ([claims]; none where [state] was read without one): anything more is somebody's word since
    // this phone last heard, as of the press.
    if (state.ref == null ||
        state.rev <= question.revision + claims ||
        _isWhatWeSent(state)) {
      return null;
    }
    if (_pendingAtMs != null) {
      // Words kept here while out of reach: the newer of the two.
      if (_localPendingIsNewer(state)) return null;
    } else {
      final placed = _placed;
      if (placed != null &&
          (placed.ref != question.songId ||
              (question.here - placed.at).abs() > _samePlace)) {
        return null;
      }
    }
    final shape = _shapeOf(state);
    List<QueueItem>? list;
    final List<QueueItem> shown;
    if (_samePausedShape(state, shape.ids, shape.index)) {
      shown = _player.queue.items;
    } else {
      list = await _itemsOf(state, api, shape.ids);
      if (list == null) return null;
      shown = list;
    }
    final length = shape.index >= 0 && shape.index < shown.length
        ? shown[shape.index].durationSec
        : null;
    // As in [_noteHolder]: a write older than a holder is believed says nothing about where the music is now. (Not [_freshFor]: the
    // claim has just set `activeSince`.)
    final now = state.serverTime;
    final age = now == null ? -1 : now - state.updatedAt;
    final goingOn =
        state.playing && age >= 0 && age < holderFreshFor.inMilliseconds;
    final at = goingOn
        ? _placeAfter(state.positionMs,
            age + (_ageSince(heardAtMs, heardAtSteady) ?? 0), length)
        : state.positionMs;
    if (_pendingAtMs != null) _clearPending();
    return FoundListening(Duration(milliseconds: at),
        list: list,
        index: shape.index,
        shuffle: state.shuffle,
        repeat: _repeatOf(state),
        context: state.context);
  }

  /// Another device has the music: stop here. Nothing is written, now or when the paused snapshot arrives (see [_leaseElsewhere]).
  Future<void> _yield() async {
    _claimWanted = false;
    _needsLocalAction = true;
    _clearPending();
    _heartbeat?.cancel();
    _heartbeat = null;
    try {
      // Also when already quiet: a phone call may have paused it, and it would start again by itself when the call ends (B-142).
      await _player.yieldPlayback();
      _notePlaced();
    } on Object catch (error) {
      Log.warn('playback-sync', 'could not stop for the other device', error);
    }
  }

  void _noteHolder(EncorePlaybackState remote, {bool live = false}) {
    _holder = remote.activeDevice;
    final left = _freshFor(remote, live: live);
    if (!_leaseElsewhere || left == null) {
      _hideElsewhere();
      return;
    }
    _heartbeat?.cancel();
    _heartbeat = null;
    _elsewhereExpiry?.cancel();
    _elsewhereExpiry = _timer(left, _hideElsewhere);
    // How long ago the place was written. A live word carries no time of its own: it was just made. One made by a claim still names the
    // place the holder before wrote, at least as old as the time from that write to the claim. A write older than a holder is believed
    // says nothing about where the music is now.
    final age = (remote.serverTime ?? remote.activeSince) - remote.updatedAt;
    _heardAgeMs = age > 0 && age < holderFreshFor.inMilliseconds ? age : 0;
    _heardAtMs = _nowMs();
    _heardAtSteady = _steadyMs();
    // A quiet player already standing where this word puts the song holds a copy of it, whoever put it there.
    final here = _player.snapshot;
    if (!here.isPlaying &&
        here.track?.id == remote.ref &&
        (here.position - Duration(milliseconds: remote.positionMs)).abs() <=
            _samePlace) {
      _notePlaced();
    }
    elsewhere.value = PlayingElsewhere(
        name: remote.activeDeviceName ?? 'another device', state: remote);
  }

  /// How much longer the holder of [state] counts as playing, or null when it does not. A live frame was made just now.
  Duration? _freshFor(EncorePlaybackState state, {bool live = false}) {
    if (!state.playing) return null;
    final now = state.serverTime;
    if (now == null) return live ? holderFreshFor : null;
    final word = state.updatedAt > state.activeSince
        ? state.updatedAt
        : state.activeSince;
    final left = holderFreshFor -
        Duration(milliseconds: (now - word).clamp(0, maxSafeInt));
    return left > Duration.zero ? left : null;
  }

  void _hideElsewhere() {
    _elsewhereExpiry?.cancel();
    _elsewhereExpiry = null;
    if (!_disposed) elsewhere.value = null;
  }

  /// "Play here": what the other device is playing, at the place it has reached, on this one.
  Future<void> playHere() async {
    var ready = false;
    await _inTurn(() async {
      final api = _api();
      if (api == null || _suspended()) return;
      final remote = (await api.playback()).valueOrNull;
      if (remote == null || remote.ref == null) return;
      var at = remote.positionMs;
      final now = remote.serverTime;
      if (_freshFor(remote) != null && now != null) {
        final length =
            (await _lookupTracks([remote.ref!]))[remote.ref]?.durationSec;
        at = _placeAfter(at, now - remote.updatedAt, length);
      }
      ready = await _applyRemote(remote.atPosition(at), api,
          allowWhilePlaying: true);
      if (ready) {
        await _remember(remote.rev);
        // The place has just been read and put in the player: an older word still on show must not move it again.
        _hideElsewhere();
      }
    });
    // A person's start: the player says so, and that claims.
    if (ready) await _player.play();
  }

  /// Where a listening saved at [positionMs] has got to [elapsedMs] later: never counted past the time a holder is believed, never past
  /// the end of a song of [lengthSec].
  static int _placeAfter(int positionMs, int elapsedMs, int? lengthSec) {
    final at = positionMs + elapsedMs.clamp(0, holderFreshFor.inMilliseconds);
    if (lengthSec == null || lengthSec <= 0 || at <= lengthSec * 1000 - 1000) {
      return at;
    }
    return (lengthSec * 1000 - 1000).clamp(0, maxSafeInt);
  }

  void _notePlaced() {
    final here = _player.snapshot;
    final song = here.track?.id;
    _placed = song == null ? null : (ref: song, at: here.position);
  }

  /// The server holds where this quiet player stands: what comes from elsewhere later is measured against this (rules 10a and 10b).
  void _noteAgreed(EncorePlaybackState said) {
    final here = _player.snapshot;
    final song = said.ref;
    if (here.isPlaying || song == null || here.track?.id != song) return;
    _placed = (ref: song, at: Duration(milliseconds: said.positionMs));
  }

  /// Rule 10a (B-171): a person's Play on this phone, quiet and still holding the song another device is playing, goes on where that has
  /// got to. Null where this is not our copy of that listening: nothing plays elsewhere, another song, or the person moved the place here.
  Duration? _placeElsewhere(String songId, Duration here) {
    final there = elsewhere.value?.state;
    final placed = _placed;
    if (_disposed || _suspended() || there == null || placed == null) {
      return null;
    }
    if (there.ref != songId || placed.ref != songId) return null;
    if ((here - placed.at).abs() > _samePlace) return null;
    final queue = _player.queue;
    final index = queue.currentIndex;
    final length = index >= 0 && index < queue.items.length
        ? queue.items[index].durationSec
        : null;
    final since = _ageSince(_heardAtMs, _heardAtSteady) ?? 0;
    return Duration(
        milliseconds:
            _placeAfter(there.positionMs, _heardAgeMs + since, length));
  }

  void _onSnapshot(PlaybackSnapshot snapshot) {
    final previous = _lastSnapshot;
    _lastSnapshot = snapshot;
    _position = snapshot.position;
    final soundBegan = _noteSound(previous, snapshot);
    // An asked Play is over once its song has loaded, or it was given up.
    if (_question != null && _question!.answered && !snapshot.isLoading) {
      _question = null;
    }
    _followPlaying(snapshot);
    if (_settlingAfterJam) {
      if (!_applyingRemote && !snapshot.isPlaying) {
        unawaited(refresh(force: true));
      }
      return;
    }
    if (_applyingRemote || previous == null) return;
    final trackChanged = previous.track?.id != snapshot.track?.id;
    final paused = previous.isPlaying && !snapshot.isPlaying;
    final started = soundBegan;
    // Sound without the lease (the player came back by itself after a phone call or a server away): ask for it, with the age of the
    // person's last start.
    if (started &&
        !_holdingHere &&
        !_claimWanted &&
        !_suspended() &&
        _api() != null) {
      _wantClaim();
    }
    // Where another device holds the lease, a pause here is the one it forced, or nothing worth telling.
    if (paused && _leaseElsewhere) return;
    if (trackChanged || paused || (started && _holdingHere)) {
      _requestWrite(localAction: true);
    }
  }

  void _onQueue(QueueSnapshot queue) {
    final changed = _lastQueueIndex != queue.currentIndex ||
        !_sameIds(_lastQueueIds, queue.items);
    _rememberQueue(queue);
    // A restore emits its queue update after [restorePausedQueue] completes.
    // Remembering its shape above makes that asynchronous echo a no-op rather
    // than immediately overwriting the newer remote state we just accepted.
    if (changed && !_applyingRemote) _requestWrite(localAction: true);
  }

  void _rememberQueue(QueueSnapshot queue) {
    _lastQueueIds = [for (final item in queue.items) item.id];
    _lastQueueIndex = queue.currentIndex;
  }

  bool _sameIds(List<String> previous, List<QueueItem> next) {
    if (previous.length != next.length) return false;
    for (var i = 0; i < previous.length; i++) {
      if (previous[i] != next[i].id) return false;
    }
    return true;
  }

  bool _sameIdLists(List<String> first, List<String> second) {
    if (first.length != second.length) return false;
    for (var i = 0; i < first.length; i++) {
      if (first[i] != second[i]) return false;
    }
    return true;
  }

  /// What was last asked of [_holdLine]; null before anything was asked (or after the session changed: the new one is told).
  bool? _holds;
  Timer? _deafTimer;
  bool _asking = false;

  /// Rule 8a (B-175): while this phone sounds its live channel is held, out of sight too, and while that channel is not connected the
  /// shared state is read every [deafAsk].
  void _followSound(PlaybackSnapshot snapshot) {
    final sounding = !_disposed && _api() != null && snapshot.isPlaying;
    if (sounding != _holds) {
      _holds = sounding;
      _holdLine(sounding);
    }
    if (!sounding || _suspended()) {
      _deafTimer?.cancel();
      _deafTimer = null;
      return;
    }
    _deafTimer ??= _timer(deafAsk, _deafTick);
  }

  void _deafTick() {
    _deafTimer = null;
    if (_disposed ||
        _suspended() ||
        _api() == null ||
        !_player.snapshot.isPlaying) {
      return;
    }
    if (!_lineUp()) unawaited(_askWhileDeaf());
    _deafTimer = _timer(deafAsk, _deafTick);
  }

  /// A read and never a write, outside the turn queue: a write stuck on a bad link must not keep this phone sounding. Only a takeover is
  /// taken from the answer; everything else waits for the ordinary turns.
  Future<void> _askWhileDeaf() async {
    final api = _api();
    if (api == null || _asking || _claims != true) return;
    _asking = true;
    try {
      final remote = (await api.playback()).valueOrNull;
      if (remote == null ||
          _disposed ||
          _suspended() ||
          !identical(api, _api())) {
        return;
      }
      _stopIfTakenOver(remote);
    } on Object catch (error) {
      Log.warn('playback-sync', 'asking who plays failed', error);
    } finally {
      _asking = false;
    }
  }

  void _followPlaying(PlaybackSnapshot snapshot) {
    _followSound(snapshot);
    if (!_suspended() &&
        !_settlingAfterJam &&
        !(_leaseElsewhere && !_claimWanted) &&
        _api() != null &&
        snapshot.isPlaying &&
        snapshot.track != null) {
      _heartbeat ??= _timer(heartbeat, _heartbeatTick);
      return;
    }
    _heartbeat?.cancel();
    _heartbeat = null;
  }

  void _heartbeatTick() {
    _heartbeat = null;
    if (_disposed ||
        _suspended() ||
        _settlingAfterJam ||
        _api() == null ||
        !_player.snapshot.isPlaying) {
      return;
    }
    _queueClaim();
    _requestWrite();
    _heartbeat = _timer(heartbeat, _heartbeatTick);
  }

  void _requestWrite({bool localAction = false}) {
    if (!_started ||
        _disposed ||
        _suspended() ||
        _settlingAfterJam ||
        _api() == null) {
      return;
    }
    // While another device is playing, this phone's own seeks and queue edits
    // stay here; its Play is a claim, not a write.
    if (_leaseElsewhere && elsewhere.value != null) return;
    // A newer device state arrived while this phone was already playing. It
    // must not be replaced by a periodic report of this older listening
    // session. A pause, seek, queue edit or track change is a fresh local
    // decision and may deliberately take over the shared snapshot instead.
    if (_needsLocalAction && !localAction) return;
    final state = _fromPlayer();
    // A fresh install with no queue must not create a server row just because
    // the sync layer started.
    if (state.ref == null && state.queue.isEmpty) return;
    _pending = state;
    _pendingAtMs = _nowMs();
    _pendingAtSteady = _steadyMs();
    unawaited(_saveStored());
    _queueWrite();
  }

  EncorePlaybackState _fromPlayer() {
    final snapshot = _player.snapshot;
    final queue = _player.queue;
    return EncorePlaybackState(
      ref: snapshot.track?.id,
      positionMs: _position.inMilliseconds.clamp(0, maxSafeInt).toInt(),
      queue: [for (final item in queue.items) item.id],
      index: queue.currentIndex < 0 ? 0 : queue.currentIndex,
      context: snapshot.sourceId,
      shuffle: snapshot.shuffle,
      repeat: snapshot.repeat.name,
      // Only the holder of the one-device lease says it is playing; a write
      // never takes the lease (P2-09).
      playing: _holdingHere && snapshot.isPlaying,
      activeDevice: null,
      rev: _revision,
      updatedAt: 0,
    );
  }

  Future<void> _writePending() async {
    _writing = true;
    var conflicts = 0;
    try {
      while (!_disposed && conflicts <= _maxConflicts) {
        if (_suspended()) return;
        final pending = _pending;
        if (pending == null || _holdingBack()) return;
        final api = _api();
        if (api == null) return;
        _sent = pending;
        final result = await api.putPlayback(
          pending.withRevision(_revision),
          includeQueue: !_sameIdLists(pending.queue, _confirmedQueueIds),
        );
        final write = result.valueOrNull;
        if (write == null) {
          _logQuiet('saving playback state', result.failureOrNull);
          return;
        }
        if (!write.conflicted) {
          // An answer older than what has been heard since (a takeover while this write waited) changes nothing.
          if (write.state.rev >= _revision) {
            _knownRevision = write.state.rev;
            _confirmedQueueIds = List<String>.of(write.state.queue);
            if (_me != null && _holder != write.state.activeDevice) {
              _noteHolder(write.state);
            }
            await _remember(write.state.rev);
            _needsLocalAction = false;
            _noteAgreed(pending);
          }
          if (identical(_pending, pending)) _clearPending();
          continue;
        }
        _confirmedQueueIds = List<String>.of(write.state.queue);
        conflicts++;
        await _receiveRemote(write.state, api, force: true);
      }
    } finally {
      _writing = false;
    }
  }

  Future<bool> _applyRemote(
    EncorePlaybackState state,
    EncoreApi api, {
    bool allowWhilePlaying = false,
  }) async {
    bool blocked() =>
        _disposed ||
        _suspended() ||
        (_player.snapshot.isPlaying && !allowWhilePlaying);
    if (blocked()) return false;
    // The other device has nothing to show (its queue was cleared, or never filled): that is no reason to empty this phone's.
    if (state.ref == null) return true;
    final shape = _shapeOf(state);
    if (_samePausedShape(state, shape.ids, shape.index)) {
      return _movePausedPosition(state);
    }
    final items = await _itemsOf(state, api, shape.ids);
    if (items == null || blocked()) return false;
    return _replacePaused(items, state, currentIndex: shape.index);
  }

  /// The shared list with its current song in it.
  static ({List<String> ids, int index}) _shapeOf(EncorePlaybackState state) {
    final ids = List<String>.of(state.queue);
    final ref = state.ref;
    if (ref == null || ids.contains(ref)) return (ids: ids, index: state.index);
    ids.insert(0, ref);
    return (ids: ids, index: 0);
  }

  /// The shared list [ids] as the player's entries, asking the server about the songs this phone does not know. Null when the current
  /// song cannot be told.
  Future<List<QueueItem>?> _itemsOf(
    EncorePlaybackState state,
    EncoreApi api,
    List<String> ids,
  ) async {
    final ref = state.ref!;
    var tracks = await _lookupTracks(ids);
    final missing = [
      for (final id in ids)
        if (!tracks.containsKey(id)) id,
    ];
    if (missing.isNotEmpty) {
      // A current server names an entire long queue in bounded batches before
      // it is shown. A pre-route server returns an error, then keeps the
      // original single-current-song read below.
      for (var offset = 0; offset < missing.length; offset += 100) {
        final batch = missing.sublist(
          offset,
          offset + 100 > missing.length ? missing.length : offset + 100,
        );
        final lookedUp = await api.lookupRefs(batch);
        final refs = lookedUp.valueOrNull;
        if (refs == null) {
          _logQuiet('reading saved queue', lookedUp.failureOrNull);
          break;
        }
        try {
          for (final entry in refs.values) {
            await _ingest(entry);
          }
        } on Object catch (error) {
          Log.warn(
            'playback-sync',
            'could not save the saved queue locally',
            error,
          );
          break;
        }
        tracks = await _lookupTracks(ids);
      }
    }
    EncoreRef? currentRef;
    if (!tracks.containsKey(ref)) {
      final result = await api.ref(ref);
      currentRef = result.valueOrNull;
      if (currentRef == null) {
        _logQuiet('reading the saved song', result.failureOrNull);
        return null;
      }
      try {
        await _ingest(currentRef);
        tracks = await _lookupTracks(ids);
      } on Object catch (error) {
        Log.warn(
            'playback-sync', 'could not save the saved song locally', error);
      }
    }

    final items = <QueueItem>[];
    for (var i = 0; i < ids.length; i++) {
      final id = ids[i];
      final track = tracks[id];
      if (track != null) {
        items.add(QueueItem.fromTrack(track, uid: i + 1));
        continue;
      }
      if (id == ref && currentRef != null) {
        items.add(_itemFromRef(currentRef, uid: i + 1));
        continue;
      }
      // The API intentionally sends queue ids, not hundreds of song records.
      // Keep unknown entries as lightweight refs; their audio is still only
      // resolved after Play, and a later library pull fills in their names.
      items
          .add(QueueItem(uid: i + 1, id: id, title: 'A song', remoteRef: true));
    }
    return items;
  }

  bool _samePausedShape(
    EncorePlaybackState state,
    List<String> ids,
    int index,
  ) {
    final snapshot = _player.snapshot;
    final queue = _player.queue;
    return !snapshot.isPlaying &&
        snapshot.track?.id == state.ref &&
        _sameIds(ids, queue.items) &&
        queue.currentIndex == index &&
        snapshot.shuffle == state.shuffle &&
        snapshot.repeat.name == state.repeat &&
        snapshot.sourceId == state.context;
  }

  Future<bool> _movePausedPosition(EncorePlaybackState state) async {
    if (_disposed || _suspended()) return false;
    _applyingRemote = true;
    try {
      await _player.setPausedPosition(Duration(milliseconds: state.positionMs));
      _lastSnapshot = _player.snapshot;
      _position = _lastSnapshot!.position;
      _notePlaced();
      return true;
    } on Object catch (error) {
      Log.warn('playback-sync', 'could not move the saved playhead', error);
      return false;
    } finally {
      _applyingRemote = false;
    }
  }

  static RepeatKind _repeatOf(EncorePlaybackState state) =>
      switch (state.repeat) {
        'all' => RepeatKind.all,
        'one' => RepeatKind.one,
        _ => RepeatKind.off,
      };

  QueueItem _itemFromRef(EncoreRef ref, {required int uid}) => QueueItem(
        uid: uid,
        id: ref.id,
        title: ref.title.isEmpty ? 'A song' : ref.title,
        artist: ref.artist.isEmpty ? null : ref.artist,
        album: ref.album,
        durationSec: ref.durationSec,
        remoteRef: true,
        aiJson: ref.ai == null ? null : jsonEncode(ref.ai!.toJson()),
      );

  Future<bool> _replacePaused(
    List<QueueItem> items,
    EncorePlaybackState state, {
    required int currentIndex,
  }) async {
    if (_disposed || _suspended()) return false;
    _applyingRemote = true;
    try {
      await _player.restorePausedQueue(items,
          currentIndex: currentIndex,
          position: Duration(milliseconds: state.positionMs),
          shuffle: state.shuffle,
          repeat: _repeatOf(state),
          context: state.context);
      _lastSnapshot = _player.snapshot;
      _position = _lastSnapshot!.position;
      _rememberQueue(_player.queue);
      _notePlaced();
      return true;
    } on Object catch (error) {
      Log.warn(
          'playback-sync', 'could not show the saved playback state', error);
      return false;
    } finally {
      _applyingRemote = false;
    }
  }

  /// [persist] false: the revision is known for the next write of this run, but a restart still sees the newer state as not yet shown on this phone.
  Future<void> _remember(int revision, {bool persist = true}) async {
    _revision = revision;
    if (!persist) return;
    await _saveStored();
  }

  void _clearPending() {
    _pending = null;
    _pendingAtMs = null;
    _pendingAtSteady = null;
    unawaited(_saveStored());
  }

  /// Serialising writes prevents a successful request from clearing its marker
  /// before an earlier asynchronous save has recorded it.
  Future<void> _saveStored() {
    // What a start that has not sounded says is not kept across a restart: the start does not survive it (rule 10c).
    final state = PlaybackStoredState(
      revision: _revision,
      pendingAtMs: _claimWanted && _unheard ? null : _pendingAtMs,
    );
    _storeWrites = _storeWrites.then((_) async {
      try {
        await _revisions.save(state);
      } on Object catch (error) {
        Log.warn(
          'playback-sync',
          'could not save playback sync state',
          error,
        );
      }
    });
    return _storeWrites;
  }

  void _logQuiet(String action, AppFailure? failure) {
    if (failure != null) {
      Log.debug('playback-sync', '$action failed: ${failure.runtimeType}');
    }
  }

  Future<void> dispose() async {
    _disposed = true;
    if (_started) {
      _player.placeElsewhere = null;
      _player.askBeforePlay = null;
      _player.askBeforeTryingAgain = null;
    }
    _question?.answer(null);
    _elsewhereExpiry?.cancel();
    _heartbeat?.cancel();
    _deafTimer?.cancel();
    if (_holds ?? false) _holdLine(false);
    _holds = false;
    await _liveSubscription?.cancel();
    for (final subscription in _subscriptions) {
      await subscription.cancel();
    }
  }
}

/// A Play waiting for the claim's answer (P2-09 rule 10b): which song the quiet player held, where, and the revision this phone
/// knew when it was pressed.
class _Question {
  _Question(this.songId, this.here, this.revision);

  final String songId;
  final Duration here;
  final int revision;
  final Completer<FoundListening?> _answer = Completer<FoundListening?>();

  Future<FoundListening?> get future => _answer.future;
  bool get answered => _answer.isCompleted;

  /// The first answer counts.
  void answer(FoundListening? found) {
    if (!_answer.isCompleted) _answer.complete(found);
  }
}
