import 'dart:async';
import 'dart:math';

import 'package:flutter/foundation.dart';

import '../core/clock.dart';
import '../core/logger.dart';
import '../core/perf.dart';
import '../data/db/app_database.dart';
import '../domain/server_reachability.dart';
import '../features/player/playback_facade.dart';
import 'audio_backend.dart';
import 'fade.dart';
import 'playback_state_store.dart';
import 'queue_model.dart';
import 'reach_look.dart';
import 'replay_gain.dart';
import 'source_resolver.dart';
import 'tap_timing.dart';

/// What the server said when asked why a song would not play: its own sentence, and whether trying again can help. `permanent`: the song cannot
/// be had however often it is asked for (no matching upload, removed, age check), so the player does not try the same address again.
typedef SongRefusal = ({String message, bool permanent});

/// Receives listening events (scrobble + local history).
abstract interface class PlayRecorder {
  /// Playback of [item] has started (Navidrome's "now playing").
  Future<void> nowPlaying(QueueItem item);

  /// [item] was listened to for [listened] (already filtered by the
  /// scrobble rules: at least 30 s and half the track or 4 minutes).
  Future<void> played(QueueItem item,
      {required Duration listened, String? source});
}

/// Loudness boost on top of the player volume (equaliser / enhancer layer).
abstract interface class AudioEffects {
  Future<void> setLoudnessBoost(double db);
}

/// ReplayGain preferences, read when a track becomes current.
class ReplayGainSettings {
  const ReplayGainSettings({
    this.mode = ReplayGainMode.off,
    this.preampDb = 0,
    this.untaggedDb = 0,
    this.allowBoost = false,
  });

  final ReplayGainMode mode;
  final double preampDb;
  final double untaggedDb;

  /// Whether a quiet song may be made louder. By default levelling only turns loud songs down: the phone's volume buttons are the
  /// only thing that makes anything louder (P1-13).
  final bool allowBoost;
}

typedef PeriodicTimerFactory = Timer Function(
    Duration period, void Function(Timer timer) callback);

/// The playback engine (ADR-035): queue + a *window* of at most three
/// sources in the platform player + persistence, scrobbling, sleep timer and
/// error recovery. Implements [PlaybackFacade], so screens never see it.
///
/// Concurrency: every mutation runs through [_run], a FIFO chain, so two
/// quick taps can never interleave their window updates. Long operations
/// re-check [_generation] after each `await` and abandon themselves when a
/// newer "play this" request superseded them.
class PlaybackEngine implements PlaybackFacade {
  PlaybackEngine({
    required AudioBackend backend,
    required SourceResolver resolver,
    required PlaybackStateStore store,
    required Future<Map<String, TrackRow>> Function(List<String> ids)
        lookupTracks,
    PlayRecorder? recorder,
    AudioEffects? effects,
    ReplayGainSettings Function()? replayGain,
    Clock clock = const SystemClock(),
    Random? random,
    this.restartThreshold = const Duration(seconds: 3),
    this.persistEvery = const Duration(seconds: 2),
    this.maxConsecutiveFailures = 3,
    this.loadTimeout = const Duration(seconds: 12),
    this.seekTimeout = const Duration(seconds: 8),
    this.lookTimeout = const Duration(seconds: 20),
    PeriodicTimerFactory? periodicTimer,
    bool Function()? moreComing,
    ServerReachability Function()? reachability,
    Future<ServerReachability> Function()? recheck,
    this.serverRetryDelays = const [
      Duration(seconds: 1),
      Duration(seconds: 1),
      Duration(seconds: 2),
      Duration(seconds: 3),
    ],
    this.catalogueLookupBudget = const Duration(seconds: 4),
    Future<TrackRow?> Function(String artist, String title, String? album)?
        findByName,
    Future<void> Function(List<QueueItem> upcoming)? prepareAhead,
    int Function()? prepareAheadCount,
    this.skipSettle = const Duration(milliseconds: 500),
    Future<SongRefusal?> Function(Uri address)? songRefusal,
    int crossfadeSeconds = 0,
  })  : _crossfadeSeconds = crossfadeSeconds.clamp(0, 12),
        _prepareAhead = prepareAhead,
        _prepareAheadCount = prepareAheadCount ?? (() => 2),
        _songRefusal = songRefusal,
        _moreComing = moreComing ?? (() => false),
        _reachability = reachability ?? (() => ServerReachability.ok),
        _recheck = recheck ?? (() async => ServerReachability.ok),
        _findByName = findByName,
        _backend = backend,
        _resolver = resolver,
        _store = store,
        _lookupTracks = lookupTracks,
        _recorder = recorder,
        _effects = effects,
        _replayGain = replayGain ?? (() => const ReplayGainSettings()),
        _clock = clock,
        _random = random ?? Random(),
        _periodicTimer = periodicTimer ?? Timer.periodic {
    _queue = QueueModel(random: _random);
    _subscriptions
      ..add(_backend.stateStream.listen(_onBackendState))
      ..add(_backend.currentIndexStream.listen(_onBackendIndex))
      ..add(_backend.durationStream.listen((_) => _emitSnapshot()))
      ..add(_backend.errors.listen(_onBackendError))
      ..add(_backend.positionStream.listen(_onPosition));
    _last = _build();
  }

  final AudioBackend _backend;
  final SourceResolver _resolver;

  /// Asked when a streamed song failed, with the address that failed: why the server will not play it (see [SongRefusal]). `null` when this
  /// server cannot say (a plain music server), when the stream answers, or when the server cannot be reached.
  final Future<SongRefusal?> Function(Uri address)? _songRefusal;

  /// What was handed to the platform player for the current song (its address is what [_songRefusal] is asked about).
  AudioSourceSpec? _currentSpec;

  /// Told which songs come next, as soon as there is a song to play and as soon as a next one is queued, so the server can make them ready before Next
  /// is pressed (P1-04, audit B-107: the player itself only asks for a song when it is wanted, and the platform player loads its next source as late as
  /// possible). Best effort.
  final Future<void> Function(List<QueueItem> upcoming)? _prepareAhead;

  /// How many coming songs are handed over at a time: 2, or 1 while Data saver is in force (P4-24: nothing is prepared beyond the next song on
  /// mobile data). Asked every time, so a change of link applies at once: a song held back is handed over at the next tick of the position.
  final int Function() _prepareAheadCount;

  /// The queue entries already handed over (by uid), so each song is named once however often the queue changes. A catalogue album is queued one song
  /// at a time behind the first (audit B-83), so the next songs often do not exist yet when the first one starts: they are handed over as they arrive.
  final Set<int> _handedOver = {};
  final PlaybackStateStore _store;
  final Future<Map<String, TrackRow>> Function(List<String> ids) _lookupTracks;
  final Future<TrackRow?> Function(String artist, String title, String? album)?
      _findByName;
  final PlayRecorder? _recorder;
  final AudioEffects? _effects;
  final ReplayGainSettings Function() _replayGain;
  final Clock _clock;
  final Random _random;
  late final QueueModel _queue;
  final PeriodicTimerFactory _periodicTimer;

  /// "Previous" restarts the track when it has played longer than this.
  final Duration restartThreshold;

  /// How often the position is written while playing: a kill (the system
  /// ending the app, a swipe from the recent apps) gives no warning, so this
  /// is the most that can be lost (J-08 asks for 2 s). Only the small progress
  /// record is written this often, never the whole queue (`PlaybackProgress`).
  final Duration persistEvery;

  /// After this many tracks in a row fail, playback stops with a notice.
  final int maxConsecutiveFailures;

  /// How long loading a song may take before it is given up. A load whose network went away neither finishes nor fails: without
  /// this limit it held the command queue for good, so every later tap waited behind it and the player looked frozen (E1).
  final Duration loadTimeout;

  /// How long a seek is waited for. The platform player answers a seek only when it is ready again, and after a failure never
  /// (just_audio 0.9.46: its error does not answer the waiting seek): waiting without a limit held the command queue for good, and nothing
  /// could be played until the app was started anew (B-153, seen on an emulator: a drag with the network gone).
  final Duration seekTimeout;

  /// The longest one outside answer is waited for while a wait runs - the look at the server, the question before trying again. An
  /// answer that comes after it is left for lost: it would be acted on too late. Without this a look that never returns held the
  /// next one for ever (the server came back and the song did not start), and a question that never answered stopped the ten
  /// minutes' clock (walk of PR B, 23 Dec 2026).
  final Duration lookTimeout;

  /// Completed by a failure of the platform player while a seek is waited for: that seek will not be answered.
  Completer<void>? _seekFailed;

  /// How long restoring the queue may spend looking streamed songs up in the library: the player must not wait on a dead network.
  final Duration catalogueLookupBudget;

  /// The ONE state of "can I reach my server" (P1-17, docs/31 section 2a), as the app last judged it: read each time, never kept. A song that
  /// is not downloaded can only play when it is not away; `unknown` (the first second of the app, a change of network) is "may try".
  final ServerReachability Function() _reachability;

  /// One FRESH look at the server (its addresses are raced again), answering with what that look found: newer than [_reachability] and
  /// believed for the tap that asked. With no network it answers `noNetwork` without looking. A phone with a network and a server that does
  /// not answer is not a phone with a bad song (docs/33 PB-F7, PB-F8, G-1).
  final Future<ServerReachability> Function() _recheck;

  /// Whether the server can be reached as far as the app last judged (see [_reachability]).
  bool _canReach() => !_reachability().isAway;

  /// Whether the phone has a network at all.
  bool _networkPresent() => _reachability() != ServerReachability.noNetwork;

  /// Asks the server whether it answers *now* (one fresh look at its addresses).
  Future<bool> _serverAnswers() async => !(await _recheck()).isAway;

  /// How long to wait before asking again while a song waits for its server; the last value repeats for two minutes, then it is every
  /// 15 s, and after ten minutes ([_waitLimit]) the engine stops asking by itself and no return of the server starts the song (pressing
  /// play still tries).
  final List<Duration> serverRetryDelays;

  /// The longest the engine keeps trying a waiting song by itself, whatever it waits for - the server or the network (common rule 43,
  /// player rule 51: wait up to ten minutes). After it the song stays paused where it is; a press of play goes on from there, and
  /// nothing starts by itself (docs/33 PB-F7).
  static const Duration _waitLimit = Duration(minutes: 10);

  Timer? _serverRetry;
  int _serverRetries = 0;

  /// A look at the server already on its way: one question at a time, however many checks run behind it.
  bool _serverLookPending = false;

  /// When the wait began: the moment the music stopped. The ten minutes of [_waitLimit] count from there, also when the cause
  /// changes in between (no network, then a network with a silent server). `null` when nothing waits.
  DateTime? _waitSince;

  /// A song that could not load for lack of a connection waits for it: the value of [_intent] when it started waiting, so that
  /// pausing (or starting something else) since cancels the wait. `null` when nothing waits.
  int? _waitingSince;

  /// Whether the open `play.audible` span was begun by a Next/Previous (a skip) and not by a tap: the number is then "from the press to sound", which is what
  /// J-03 asks of every change (audit B-106: nothing but a tap began it, so a Next could not be timed by the app itself).
  bool _audibleBySkip = false;

  /// Where the song being loaded comes from, for the `play.audible` measurement: a file on this phone or a stream.
  String _sourceKind = 'stream';

  final List<StreamSubscription<Object?>> _subscriptions = [];
  final StreamController<PlaybackSnapshot> _snapshots =
      StreamController<PlaybackSnapshot>.broadcast();
  final StreamController<QueueSnapshot> _queueChanges =
      StreamController<QueueSnapshot>.broadcast();
  final StreamController<Duration> _positions =
      StreamController<Duration>.broadcast();
  final StreamController<PlaybackStateChange> _stateChanges =
      StreamController<PlaybackStateChange>.broadcast();
  final StreamController<SleepTimerStatus> _sleepChanges =
      StreamController<SleepTimerStatus>.broadcast();
  final StreamController<PlaybackNotice> _notices =
      StreamController<PlaybackNotice>.broadcast();

  late PlaybackSnapshot _last;
  QueueSnapshot _lastQueue = QueueSnapshot.empty;

  /// Uids of the sources currently loaded in the backend, in window order.
  List<int> _window = const [];

  /// The backend holds sources for the current queue entry.
  bool _loaded = false;

  /// Position to resume from the next time audio is loaded (restore/seek
  /// while nothing is loaded).
  Duration _resumePosition = Duration.zero;

  /// The queue entry [_resumePosition] is a place in ([_keepPlace]).
  int? _resumeUid;

  int _generation = 0;

  /// Completed when a newer "play this" request arrives: a load still in progress is of no interest then, and must not hold the
  /// command queue until its time limit (latest tap wins).
  Completer<void>? _loadSuperseded;

  /// Taps on a song so far. An address asked for on behalf of an earlier one is nobody's to wait for ([_unlessSuperseded]).
  int _taps = 0;
  int _opTaps = 0;
  Completer<void>? _addressSuperseded;

  /// A newer tap left a load or a preload unmade: a tap that then changes nothing (the song is not there) has it made after all.
  bool _abandoned = false;
  bool _abandonedToPlay = false;
  int _abandonedIntent = 0;

  /// How long a song must have been the current one before its address is asked for, when Next or Previous are pressed in quick
  /// succession: asking for every song passed was a burst at the server and at YouTube, and each press waited for the one before.
  /// A press on its own is loaded at once. Zero: no press is held back.
  final Duration skipSettle;

  /// Running while the song a Next or Previous moved to has not yet been current for [skipSettle]: a further press is one of a burst,
  /// and nothing ahead of the current song is asked for.
  Timer? _settleTimer;

  /// The skip that waits for its song to settle; `true` when it may go on, `false` when something newer was asked for.
  Completer<bool>? _settleWait;

  /// Next and Previous presses that moved on so far, and the count when the running command was asked for.
  int _skips = 0;
  int _opSkips = 0;

  bool get _settling => _settleTimer?.isActive ?? false;

  /// Says that Next or Previous was pressed, before the command waits its turn: whatever an earlier one still waits for is dropped.
  /// Answers whether it follows another so closely that its song must settle first.
  bool _skipPress() {
    if (skipSettle == Duration.zero) return false;
    final quick = _settling;
    _skips++;
    _settleNow();
    _settleTimer = Timer(skipSettle, _onSettled);
    _dropWaits();
    return quick;
  }

  void _onSettled() {
    final wait = _settleWait;
    _settleWait = null;
    wait?.complete(true);
    // What was held back: the next song behind this one, and the songs the server is told to make ready.
    if (!_disposed) _fire(_syncWindowTail);
  }

  /// Ends the wait for a song to settle: something else was asked for.
  void _settleNow() {
    _settleTimer?.cancel();
    final wait = _settleWait;
    _settleWait = null;
    wait?.complete(false);
  }

  /// Stops the running command from waiting for an address, a load or a seek nobody wants any more.
  void _dropWaits() {
    for (final waiting in [_addressSuperseded, _loadSuperseded, _seekFailed]) {
      if (waiting != null && !waiting.isCompleted) waiting.complete();
    }
  }

  /// Takes the player off the song a press has left: it must not sound on, nor load on, under another song's name. The current song
  /// stays unmade ([_takeUpAbandoned]) until it has settled, or until something else turns out to change nothing.
  Future<void> _leaveBehind() async {
    _abandoned = true;
    _abandonedToPlay = true;
    _abandonedIntent = _opIntent;
    _loadSerial++;
    _loadAttempt++;
    _window = const [];
    _loaded = false;
    _expectedIndex = null;
    _endedQueue = false;
    _lastPosition = Duration.zero;
    _keepPlace(Duration.zero);
    await _backend
        .stop()
        .timeout(const Duration(seconds: 2), onTimeout: () {})
        .onError((_, __) {});
  }

  /// Makes the song a Next or Previous moved the queue to the one that plays. In a burst of presses only the song it ends on is asked
  /// for: a song passed is never loaded, and a file on this phone needs no asking.
  Future<void> _arrive({required bool quick}) async {
    if (_opSkips != _skips) {
      await _leaveBehind();
      return;
    }
    final item = _queue.current;
    if (item == null) return;
    if (quick && !await _isOnPhone(item)) {
      await _leaveBehind();
      _emitAll();
      if (_opSkips != _skips) return;
      if (_settling && !await (_settleWait = Completer<bool>()).future) return;
    }
    // (A pause pressed meanwhile is seen there: nothing starts.)
    await _advanceTo(autoplay: true);
  }

  Future<bool> _isOnPhone(QueueItem item) async {
    try {
      return await _resolver.isOnPhone(item);
    } on Object catch (error) {
      Log.debug('playback',
          'could not tell whether ${item.id} is a file: ${error.runtimeType}');
      return false;
    }
  }

  /// Done once a song has been tapped: the queue being restored is about to be replaced, and its look-ups must not hold that up.
  final Completer<void> _tapWaits = Completer<void>();

  /// Says that a tapped song waits for this player, also before the engine has been asked to play it (the app hands the player out only after
  /// [restore]).
  void tapWaiting() {
    if (!_tapWaits.isCompleted) _tapWaits.complete();
  }

  /// The running tap's clock ([TapTiming]); `null` for everything the person did not tap a song for.
  TapTiming? _timing;

  TapTiming _newTap() {
    _taps++;
    _settleNow();
    tapWaiting();
    final pending = _addressSuperseded;
    if (pending != null && !pending.isCompleted) pending.complete();
    final before = PerfMonitor.instance.take('play.tapped');
    // A tap that never got as far as the player leaves its clock open: after minutes it is not this tap's.
    return TapTiming(before == null || before > const Duration(minutes: 2)
        ? Duration.zero
        : before);
  }

  /// [work], or `null` as soon as a newer tap makes its answer nobody's: the commands wait their turn, and the newer tap must not wait for
  /// an address of the song before it.
  Future<T?> _unlessSuperseded<T extends Object>(Future<T> work) async {
    if (_opTaps != _taps) {
      unawaited(work.then<void>((_) {}, onError: (Object _) {}));
      return null;
    }
    final superseded = _addressSuperseded = Completer<void>();
    final result =
        await Future.any<T?>([work, superseded.future.then<T?>((_) => null)]);
    return superseded.isCompleted ? null : result;
  }

  /// What the newer tap left unmade, after it turned out to change nothing.
  Future<void> _takeUpAbandoned() async {
    if (!_abandoned) return;
    _abandoned = false;
    if (_loaded && _window.isNotEmpty && _window.first == _queue.current?.uid) {
      await _syncWindowTail();
      return;
    }
    await _loadCurrent(
        autoplay: _abandonedToPlay && _abandonedIntent == _intent,
        position: _lastPosition);
    _emitAll();
  }

  int _newGeneration() {
    final pending = _loadSuperseded;
    if (pending != null && !pending.isCompleted) pending.complete();
    return ++_generation;
  }

  /// Counts the person's "stop the music" intents (each pause). A command
  /// remembers the value when it was QUEUED ([_opIntent] while it runs); if a
  /// pause happened since, it must not start audio, even though it is still
  /// loading or waiting its turn (docs/23, B8).
  int _intent = 0;

  /// Whether more songs are still on their way to the end of the queue (an
  /// instant-play run fetches them one after the other).
  final bool Function() _moreComing;

  /// The person pressed Next on the last song while more were on their way: the
  /// next one that arrives is started. Cancelled when the person pauses
  /// (`_intent` moves).
  int? _nextWaitingSince;
  int _opIntent = 0;

  /// Loads in progress that will start playing: the play/pause button must
  /// pause these rather than queue another play. A tap on a song counts from the moment it is made ([_aboutToPlay]), not from the moment the
  /// engine gets to load it.
  int _loadingToPlay = 0;

  /// A tap on a song is "about to play" from the moment it is made. Until the engine starts loading (it may first wait for an earlier
  /// command, or look at whether the server answers) the backend still shows the previous song's state: the mini-player drew a Play button
  /// and the press, like the toggle of a headset or the lock screen, asked for play (N-19, A35, 13 Nov 2026: a pause 0.3 to 1 s after the tap
  /// left the song playing, four tries in four). From the tap the player says it is loading (no button to press, a toggle means pause).
  Future<T> _aboutToPlay<T>(Future<T> Function() command) {
    _loadingToPlay++;
    _tapsPending++;
    _pressBegins(_intent);
    // A person's ask: if it ends in a wait, that wait gets its own ten minutes.
    _waitSince = null;
    _emitAll();
    return command().whenComplete(() {
      _loadingToPlay--;
      _tapsPending--;
      _presses--;
      if (!_disposed) _emitAll();
    });
  }

  /// A person's press that is on its way to music (P2-09 rule 10d, B-177): the intent it was made under, and how many of their commands
  /// are still open for it. While it lasts the media service says "playing", which is what makes the phone a foreground service and so
  /// lets it reach its server before the music is there. A pause or the music taken over moves [_intent] past it. Otherwise it is over
  /// when its command is (which is also where a load given up and left to wait ends), or, when it told the player to play, once the
  /// player says it does ([_startPlayer]). A try the player makes by itself is none.
  int _pressFor = -1;
  int _presses = 0;
  bool get _pressUnderWay =>
      _pressFor == _intent && (_presses > 0 || _startAwaited == _intent);

  /// The intent under which a press told the player to play and has not heard yet that it does ([_startPlayer]); -1 when none. The
  /// player's word comes after the call that told it, and often after the command that made it: a press that ended in between would
  /// take the foreground away and back.
  int _startAwaited = -1;

  /// Tells the player to play.
  Future<void> _startPlayer() async {
    if (_pressUnderWay) _startAwaited = _intent;
    await _backend.play();
    if (_backend.state.playing) _startAwaited = -1;
  }

  void _pressBegins(int intent) {
    _presses++;
    // A press that waited its turn behind a pause is none, and must not take a newer one's place.
    if (intent == _intent) _pressFor = intent;
  }

  /// Runs [work], which the press of [intent] makes in order to make music.
  Future<T> _pressed<T>(int intent, Future<T> Function() work) async {
    _pressBegins(intent);
    // A person's press (Play, Next, Previous, a song of the queue) is a fresh ask:
    // if it ends in a wait, that wait gets its own ten minutes. A retry the
    // engine makes by itself never comes through here, so it keeps the clock.
    _waitSince = null;
    _emitSnapshot();
    try {
      return await work();
    } finally {
      _presses--;
      if (!_disposed) _emitSnapshot();
    }
  }

  /// Taps on a song that the engine has not finished with ([_aboutToPlay]): what the snapshot's `isLoading` says besides the backend's own state.
  /// Its own counter, because [_loadingToPlay] also moves inside [_loadCurrent], which does not publish a snapshot when it drops.
  int _tapsPending = 0;

  /// Increments every time the backend window is replaced; lets the
  /// completion handler ignore repeated/stale `completed` events.
  int _loadSerial = 0;

  /// Counts loads *started* (the serial above counts loads finished). A
  /// failure report belongs to the load that was running when it arrived, so
  /// the same failure reported twice can be told from two failures (B15).
  int _loadAttempt = 0;
  int _handledErrorAttempt = -1;
  int _completedSerial = -1;

  /// The list played to its end (or Next was pressed on its last song) and the player waits on that last song: the next Play starts the list over
  /// (P1-21, B-51). Only a true end sets it; every new load, skip, seek or jump clears it.
  bool _endedQueue = false;
  Future<void> _serial = Future<void>.value();
  int? _expectedIndex;
  int? _lastIndex;
  String? _sourceName;
  String? _sourceId;
  double _speed = 1;
  bool _disposed = false;

  // Listening accounting (scrobble rules). It belongs to the entry that is being heard ([_heard]), not to wherever the queue's cursor is when it
  // is closed: a path that moves the queue first (Next without a connection, removing the song that plays) lost the play or gave it to the next
  // song (B-163).
  QueueItem? _heard;
  DateTime? _playingSince;
  Duration _listened = Duration.zero;
  bool _nowPlayingSent = false;
  int _consecutiveFailures = 0;
  final Set<int> _retried = <int>{};

  // Persistence.
  Timer? _persistDebounce;
  DateTime? _lastPersist;
  Duration _lastPosition = Duration.zero;

  // Sleep timer.
  SleepTimerStatus _sleep = SleepTimerStatus.off;
  Timer? _sleepTicker;
  bool _sleepAtEnd = false;
  static const Duration _fadeWindow = Duration(seconds: 10);
  double _gainVolume = 1;

  /// 0 = off (gapless, as today). 1..12 = overlap that many seconds.
  int _crossfadeSeconds;

  /// A fade is loading or running: Next, seek, a pause and a lost connection
  /// end it.
  bool _crossfading = false;

  /// Counts the fades asked for, so a late answer of an old one is ignored.
  int _fadeAttempt = 0;

  /// The song the fade brings in, and where it is loaded from.
  AudioSourceSpec? _fadeInto;

  /// The pair of songs whose fade could not be made: not asked again at every
  /// tick. The second one is loaded, and judged, when the first has ended.
  (int, int)? _failedFade;

  /// The next song's address is being asked for, so a second start is not queued.
  bool _crossfadeStarting = false;

  // ------------------------------------------------------------ facade: read

  @override
  PlaybackSnapshot get snapshot => _last;

  @override
  Stream<PlaybackSnapshot> get snapshots => _snapshots.stream;

  @override
  Stream<Duration> get positionStream => _positions.stream;

  @override
  Stream<PlaybackStateChange> get stateChanges => _stateChanges.stream;

  @override
  QueueSnapshot get queue => _lastQueue;

  @override
  Stream<QueueSnapshot> get queueStream => _queueChanges.stream;

  @override
  SleepTimerStatus get sleepTimer => _sleep;

  @override
  Stream<SleepTimerStatus> get sleepTimerStream => _sleepChanges.stream;

  @override
  Stream<PlaybackNotice> get notices => _notices.stream;

  @override
  double get speed => _speed;

  /// Audio session id for effect processors (Android).
  int? get audioSessionId => _backend.androidAudioSessionId;

  // -------------------------------------------------------------- lifecycle

  /// Loads the saved queue (paused). Call once at start-up.
  Future<void> restore() => _run(() async {
        try {
          await _restoreSaved();
        } on TypeError catch (error, stack) {
          await _discardSavedQueue(error, stack);
        } on FormatException catch (error, stack) {
          await _discardSavedQueue(error, stack);
        }
      });

  /// Places this phone at a state another device saved, but deliberately does
  /// not resolve a source or start audio. The person still owns the next Play.
  @override
  Future<void> restorePausedQueue(
    List<QueueItem> items, {
    required int currentIndex,
    required Duration position,
    required bool shuffle,
    required RepeatKind repeat,
    String? context,
    String? sourceName,
  }) {
    _newGeneration();
    return _run(() => _replaceQueue(items,
        currentIndex: currentIndex,
        position: position,
        shuffle: shuffle,
        repeat: repeat,
        context: context,
        sourceName: sourceName));
  }

  /// Puts another queue into the player, quiet. Only from inside [_run].
  Future<void> _replaceQueue(
    List<QueueItem> items, {
    required int currentIndex,
    required Duration position,
    required bool shuffle,
    required RepeatKind repeat,
    String? context,
    String? sourceName,
  }) async {
    _persistDebounce?.cancel();
    _endWait();
    _abandoned = false;
    await _backend.stop();
    _finishItem(); // what was heard until now, before its queue is replaced
    _queue.replacePlayOrder(items,
        currentIndex: currentIndex, shuffle: shuffle);
    _queue.setRepeat(switch (repeat) {
      RepeatKind.off => QueueRepeat.off,
      RepeatKind.all => QueueRepeat.all,
      RepeatKind.one => QueueRepeat.one,
    });
    _window = const [];
    _loaded = false;
    _lastIndex = null;
    _expectedIndex = null;
    _keepPlace(position < Duration.zero ? Duration.zero : position);
    _lastPosition = _resumePosition;
    _sourceName = sourceName;
    _sourceId = context;
    _endedQueue = false;
    _consecutiveFailures = 0;
    _retried.clear();
    // The place before the queue: whoever hears of the new queue already knows where it stands.
    if (!_positions.isClosed) _positions.add(_resumePosition);
    _emitAll();
    await _persistNow();
  }

  @override
  Future<void> loadPaused() => _run(() async {
        if (_disposed || _loaded || _queue.current == null) return;
        await _loadCurrent(autoplay: false, position: _here);
      });

  /// A remote heartbeat changed only the paused playhead. This is intentionally
  /// not [seek]: it neither touches the audio backend nor emits a deliberate
  /// seek event that PlaybackSync could mirror back to the server.
  @override
  Future<void> setPausedPosition(Duration position) {
    final askedAt = _generation;
    return _run(() async {
      if (_disposed || _last.isPlaying) return;
      final next = position < Duration.zero ? Duration.zero : position;
      // Where this phone already stands: nothing to move, and a loaded song stays loaded.
      if ((next - _here).abs() < const Duration(seconds: 1)) return;
      _persistDebounce?.cancel();
      // The platform player stands at the old place, in a window that may not hold the new one: drop it, and the next Play loads at the new place.
      if (_loaded) await _releasePlayer(askedAt);
      _keepPlace(next);
      _lastPosition = next;
      if (!_positions.isClosed) _positions.add(next);
      // The position is not part of a snapshot's identity (it ticks), so the paused snapshot is replaced outright: whoever reads `snapshot.position` must see the moved playhead.
      _last = _build();
      if (!_snapshots.isClosed) _snapshots.add(_last);
      await _persistNow();
    });
  }

  /// Gives the platform player up, whatever it means to do next (it may be waiting to resume by itself after a phone call): only a new load makes
  /// sound again. [askedAt] is [_generation] when this was asked for: what was asked to play since then stands, and is not superseded here.
  Future<void> _releasePlayer(int askedAt) async {
    if (askedAt == _generation) _newGeneration();
    _startAwaited = -1;
    await _backend.stop();
    _window = const [];
    _loaded = false;
    _lastIndex = null;
    _expectedIndex = null;
  }

  @override
  Future<void> yieldPlayback() async {
    if (_disposed) return;
    // Silence at once, like a pause (a load waiting in the queue may take seconds); then the player is given up, in its turn.
    final pressed = _pressUnderWay;
    _intent++;
    _endWait();
    if (pressed) _emitSnapshot();
    final askedAt = _generation;
    final paused = _pause('another device took over');
    // Its turn is taken now, not when the player has answered the pause: what is asked of the player after this call must come after the
    // giving up, or the new song is given up with the old one (walk of the Jam, 4 Dec 2026).
    final released = _run(() async {
      if (_disposed || !_loaded) return;
      _persistDebounce?.cancel();
      _keepPlace(_here);
      _lastPosition = _resumePosition;
      await _releasePlayer(askedAt);
      _last = _build();
      if (!_snapshots.isClosed) _snapshots.add(_last);
      await _persistNow();
    });
    await Future.wait([paused, released]);
  }

  /// The library may know the queue's songs under other ids than the queue does: a phone moved onto an Encore server has its rows renamed
  /// while the player holds them (B-146). Asks the library again and takes the new ids in place: the song that is sounding goes on, and
  /// everything resolved, saved or counted from now on names the new ids.
  Future<void> relinkSongs() => _run(() async {
        if (_disposed) return;
        final ids = [
          for (final i in _queue.items)
            if (i.directUri == null) i.id
        ];
        if (ids.isEmpty) return;
        if (_queue.relink(await _lookupTracks(ids))) {
          // The same entries under new ids: entries are compared by their place in the queue, so the queue is said again.
          _lastQueue = QueueSnapshot.empty;
          _emitAll();
        }
        // The move onto an Encore server left the ids it renamed: once the queue is under the refs and saved, the record is done.
        final renames = await _store.loadRenames();
        if (renames.isEmpty) return;
        await _persistNow();
        await _store.clearRenames();
      });

  Future<void> _restoreSaved() async {
    final saved = await _store.load();
    if (saved == null) return;
    final ids = ((saved.queue['ids'] as List?) ?? const []).cast<String>();
    if (ids.isEmpty) return;
    final tracks = Map.of(await _lookupTracks(ids));
    await _findCatalogueSongs(saved.queue, tracks);
    _queue.restore(saved.queue, tracks);
    if (_queue.isEmpty) return;
    _sourceName = saved.sourceName;
    _sourceId = saved.sourceId;
    // The progress record is newer than the snapshot's position (it is written
    // every couple of seconds and on every seek); it counts only if it is for
    // the song that is current now.
    var resume = Duration(milliseconds: saved.positionMs);
    final progress = await _store.loadProgress();
    final current = _queue.current;
    if (progress != null &&
        current != null &&
        (progress.itemId == current.id ||
            tracks[progress.itemId]?.id == current.id)) {
      resume = Duration(milliseconds: progress.positionMs);
    }
    _keepPlace(resume);
    _loaded = false;
    _emitAll();
  }

  /// A song that was streamed from the catalogue has no library id the next launch knows: the queue saved what it is (artist,
  /// title, album) and the library is asked for it by that. The server keeps a song once it has been played, so most are found.
  /// Those it does not have are left out, and the rest of the queue comes back (E6: it used to come back empty).
  Future<void> _findCatalogueSongs(
      Map<String, Object?> saved, Map<String, TrackRow> tracks) async {
    final find = _findByName;
    final named = saved['named'];
    if (find == null || named is! Map) return;
    final spent = Stopwatch()..start();
    for (final entry in named.entries) {
      final id = entry.key;
      final what = entry.value;
      if (id is! String || what is! Map || tracks.containsKey(id)) continue;
      final artist = what['artist'];
      final title = what['title'];
      final album = what['album'];
      if (artist is! String || title is! String) continue;
      final left = catalogueLookupBudget - spent.elapsed;
      if (left <= Duration.zero || _tapWaits.isCompleted) break;
      try {
        final row = await Future.any<TrackRow?>([
          find(artist, title, album is String ? album : null).timeout(left),
          _tapWaits.future.then((_) => null),
        ]);
        if (row != null) tracks[id] = row;
      } on TimeoutException {
        Log.warn('playback',
            'looking up the streamed songs of the saved queue took too long; the rest is left out');
        break;
      } on Object catch (error) {
        Log.warn('playback',
            'looking up a streamed song of the saved queue failed', error);
      }
    }
  }

  /// A saved queue that cannot be read (older build, damaged data) must not
  /// take playback down with it: it threw inside the command queue, failed the
  /// engine provider and left no playback at every launch (docs/23, B11).
  /// The queue was not touched (all casts happen before anything is changed).
  Future<void> _discardSavedQueue(Object error, StackTrace stack) async {
    Log.warn('playback', 'the saved queue is damaged; starting empty', error);
    _loaded = false;
    await _store.clear();
    _emitAll();
  }

  Future<void> dispose() async {
    if (_disposed) return;
    _disposed = true;
    _settleNow();
    _finishItem();
    await _persistNow();
    _persistDebounce?.cancel();
    _sleepTicker?.cancel();
    _serverRetry?.cancel();
    if (_crossfading) {
      unawaited(_backend.cancelCrossfade());
      _crossfading = false;
    }
    for (final s in _subscriptions) {
      await s.cancel();
    }
    // The backend outlives the engine (it is shared across server
    // switches); just make sure nothing keeps playing.
    await _backend.stop();
    await _snapshots.close();
    await _queueChanges.close();
    await _positions.close();
    await _stateChanges.close();
    await _sleepChanges.close();
    await _notices.close();
  }

  // ----------------------------------------------------------- facade: play

  @override
  Future<void> playTracks(
    List<TrackRow> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
    bool shuffle = false,
    bool skipUnavailable = false,
  }) {
    if (tracks.isEmpty) return Future<void>.value();
    PerfMonitor.instance.begin('play.tap->playing');
    PerfMonitor.instance.begin('play.audible');
    _audibleBySkip = false;
    final generation = _newGeneration();
    final timing = _newTap();
    return _aboutToPlay(() => _run(() async {
          if (generation != _generation) return;
          _timing = timing..done('queued');
          final items = [for (final t in tracks) _queue.itemFor(t)];
          // "Shuffle" on a collection starts anywhere, like Spotify; tapping a
          // specific row (shuffle false) keeps that track as the start.
          var start = shuffle && startIndex == 0
              ? _random.nextInt(items.length)
              : startIndex;
          // Play and Shuffle on a list ask for the list, not for one song: without a connection they pass over what is not downloaded (field
          // test 2026-10-31: one missing song and nothing played). A tapped row still asks for that song.
          if (skipUnavailable && !_canReach()) {
            final order = [for (var i = 0; i < items.length; i++) i];
            if (shuffle && startIndex == 0) {
              order.shuffle(_random);
            } else {
              order.removeRange(0, startIndex.clamp(0, items.length));
              order.addAll([
                for (var i = 0; i < startIndex.clamp(0, items.length); i++) i
              ]);
            }
            for (final i in order) {
              if (await _playable(items[i])) {
                start = i;
                break;
              }
            }
          }
          // Without a connection a song that is not downloaded cannot play: say so and change nothing. What is playing goes on, the queue
          // stays as it was, and nothing starts by itself when the network returns - the person asked for a song that was not there, and
          // minutes later a different one starting would be a surprise (Q30, D-42). Losing the network in the middle of a song is another
          // case: that one waits ([_waitForConnection]) and carries on.
          if (!await _playable(items[start])) {
            PerfMonitor.instance.cancel('play.tap->playing');
            PerfMonitor.instance.cancel('play.audible');
            _notify(PlaybackNotice(_notDownloadedWords(), isError: false));
            await _takeUpAbandoned();
            return;
          }
          _personStarts();
          _finishItem();
          _sourceName = sourceName;
          _sourceId = sourceId;
          // A tap on a song of the list already playing, with shuffle kept on,
          // plays it next and leaves the order it has: a new order would throw
          // the rest of it away (REC-13). A different list, or the Shuffle
          // button, still gets a new order.
          final sameList =
              !shuffle && _queue.shuffle && _queue.holdsExactly(items);
          if (!(sameList && _queue.bringForward(start))) {
            _queue.replace(items,
                startIndex: start, shuffle: shuffle || _queue.shuffle);
          }
          _consecutiveFailures = 0;
          _retried.clear();
          await _loadCurrent(autoplay: true, generation: generation);
          _emitAll();
          _schedulePersist(immediate: true);
        }));
  }

  @override
  Future<void> playStreamed(
    List<StreamedTrack> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
  }) {
    if (tracks.isEmpty) return Future<void>.value();
    PerfMonitor.instance.begin('play.tap->playing');
    PerfMonitor.instance.begin('play.audible');
    _audibleBySkip = false;
    final generation = _newGeneration();
    final timing = _newTap();
    return _aboutToPlay(() => _run(() async {
          if (generation != _generation) return;
          _timing = timing..done('queued');
          _finishItem();
          final start = startIndex.clamp(0, tracks.length - 1);
          _personStarts();
          _sourceName = sourceName ?? 'Streaming';
          _sourceId = sourceId ?? 'stream:${tracks[start].id}';
          _queue.replace([
            for (final t in tracks)
              QueueItem.streamed(
                uid: _queue.newUid(),
                id: t.id,
                title: t.title,
                uri: t.uri,
                artist: t.artist,
                catalogueArtistId: t.catalogueArtistId,
                album: t.album,
                imageUrl: t.imageUrl,
                durationSec: t.duration?.inSeconds,
                videoId: t.videoId,
              ),
          ], startIndex: start, shuffle: false);
          _consecutiveFailures = 0;
          _retried.clear();
          await _loadCurrent(autoplay: true, generation: generation);
          _emitAll();
          // Songs streamed from the catalogue are not restored after a restart: the saved ids
          // do not exist in the library, so a restore drops them.
          _schedulePersist();
        }));
  }

  @override
  Future<void> play() {
    final waiting = _asking;
    // Pressed again while the question is on its way: it is still that one Play (unless a pause came between).
    if (waiting != null && waiting.intent == _intent) return waiting.done;
    if (_sounding) return _run(_playNow);
    // Said before the server is asked (rule 10d): on some phones the question cannot leave until the phone has heard it.
    return _pressed(_intent, _playPressed);
  }

  Future<void> _playPressed() {
    final current = _queue.current;
    // P2-09 rule 10b: who may know better where the music is, asked before any sound and outside the command queue (what is found is
    // put in by this player, and a pause pressed meanwhile must act at once). Not while sounding or about to, nor with the server away:
    // downloaded songs play at once offline.
    final answer =
        current == null || _sounding || _loadingToPlay > 0 || !_canReach()
            ? null
            : _askBeforePlay?.call(current.id, _here);
    if (answer == null) return _run(_playNow);
    final press = _Press(_intent, _generation, current!.uid, _here, _uids);
    final done = _aboutToPlay(() async {
      final found = await answer;
      await _run(() => _playNow(press: press, found: found));
    });
    _asking = (done: done, intent: press.intent);
    return done.whenComplete(() {
      if (identical(_asking?.done, done)) _asking = null;
    });
  }

  Future<void> _playNow({_Press? press, FoundListening? found}) async {
    // Another thing chosen to play while the question was on its way stands.
    if (press != null && press.generation != _generation) return;
    if (_queue.current == null) return;
    if (found != null && press != null && _asPressed(press)) {
      await _takeUp(found);
    } else {
      await _takeUpPlaceElsewhere();
    }
    _personStarts(askedFirst: press != null);
    // A pause pressed while the question was on its way: the player shows what was found, and stays quiet.
    if (press != null && press.intent != _intent) return;
    if (!_loaded) {
      // A person pressing Play after the engine gave up asks again: the song gets its retry back.
      _consecutiveFailures = 0;
      _retried.remove(_queue.current!.uid);
      await _loadCurrent(autoplay: true, position: _here);
    } else if (_endedQueue) {
      // The list is over and the player waits on its last song. Play starts it again from the first song, same source and same shuffle
      // setting, at every entry point (the album page, the mini player, the lock screen, a headset): this is the one place they all reach.
      // If songs were added after the end, the first of those is what comes next instead.
      _endedQueue = false;
      if (!_queue.skipNext()) _queue.jumpTo(0);
      _consecutiveFailures = 0;
      _retried.clear();
      await _loadCurrent(autoplay: true);
      _emitAll();
      _schedulePersist();
    } else {
      await _startPlayer();
      // The same load plays on: when it ends, that is a new end. Reset only here, in the operations a person makes, never from the
      // backend's own events: pausing a finished player re-announces "completed", and handling that again would pause -> completed ->
      // pause for ever.
      _completedSerial = -1;
    }
  }

  AskBeforePlay? _askBeforePlay;

  @override
  set askBeforePlay(AskBeforePlay? ask) => _askBeforePlay = ask;

  /// A Play waiting for the answer to its question, and the pauses counted when it was pressed.
  ({Future<void> done, int intent})? _asking;

  /// Whether the player stands on the entry that is current: not between a Next, which moves the queue first, and the player having moved.
  bool get _playerOnCurrent {
    final index = _lastIndex;
    return index != null &&
        index < _window.length &&
        _window[index] == _queue.current?.uid;
  }

  /// Where the current song stands. A place is a song's own: the player's counts only while the player stands on that song, and the one
  /// kept for a quiet player only for the entry it was kept for. Anything else is the start. (Found with B-177: a Next said, saved and
  /// could write the new song at the old song's place.)
  Duration get _here {
    if (_loaded) return _playerOnCurrent ? _backend.position : Duration.zero;
    return _resumeUid == _queue.current?.uid ? _resumePosition : Duration.zero;
  }

  /// Keeps [at] as the quiet player's place in the entry that is current now.
  void _keepPlace(Duration at) {
    _resumePosition = at;
    _resumeUid = _queue.current?.uid;
  }

  List<int> get _uids => [for (final item in _queue.ordered) item.uid];

  /// Whether the player still holds what it held at [press]: a song or a place the person chose while the question was on its way
  /// stands.
  bool _asPressed(_Press press) =>
      _queue.current?.uid == press.uid &&
      (_here - press.at).abs() <= const Duration(milliseconds: 1500) &&
      listEquals(_uids, press.uids);

  /// Puts into the quiet player what was found on the server, before it sounds.
  Future<void> _takeUp(FoundListening found) async {
    final list = found.list;
    if (list == null) {
      if ((found.position - _here).abs() < const Duration(seconds: 1)) return;
      await _goOnFrom(found.position);
      return;
    }
    await _replaceQueue(list,
        currentIndex: found.index,
        position: found.position,
        shuffle: found.shuffle,
        repeat: found.repeat,
        context: found.context);
  }

  /// The quiet player's next Play starts the current song at [there].
  Future<void> _goOnFrom(Duration there) async {
    if (_loaded) await _releasePlayer(_generation);
    _endedQueue = false;
    _keepPlace(there);
    _lastPosition = there;
    if (!_positions.isClosed) _positions.add(there);
  }

  PlaceElsewhere? _placeElsewhere;

  @override
  set placeElsewhere(PlaceElsewhere? place) => _placeElsewhere = place;

  /// A person's Play on a quiet player whose song is going on on another of their devices goes on where the music is, not where this
  /// player's copy of it was last put (P2-09 rule 10a, B-171). Here, because every Play ends here: a button, the notification, a headset.
  Future<void> _takeUpPlaceElsewhere() async {
    if (_sounding) return;
    final there = _placeElsewhere?.call(_queue.current!.id, _here);
    if (there != null) await _goOnFrom(there);
  }

  /// Said by every operation a person makes that is about to sound, and by nothing the player does on its own (P2-09).
  void _personStarts({bool askedFirst = false}) {
    if (!_stateChanges.isClosed) {
      _stateChanges.add(askedFirst
          ? PlaybackStateChange.startedAfterAsking
          : PlaybackStateChange.startedByPerson);
    }
  }

  /// Pausing does not wait in the command queue: on a slow link a load can take
  /// seconds (or until its timeout) and the lock-screen / headset pause must act
  /// now. It records the intent so that the load in progress, and any command
  /// queued before this one, does not start playing afterwards (docs/23, B8).
  /// Structural commands (load, skip, queue edits) keep their strict order.
  @override
  Future<void> pause() async {
    if (_disposed) return;
    final pressed = _pressUnderWay;
    _intent++;
    // A pause ends a wait: nothing starts by itself afterwards, and a later play gets its own ten minutes.
    _endWait();
    if (pressed) _emitSnapshot();
    await _abortCrossfade('the person paused');
    await _pause('the person paused');
  }

  @override
  Future<void> togglePlayPause() {
    final soundingOrAboutTo = _sounding || _loadingToPlay > 0;
    return soundingOrAboutTo ? pause() : play();
  }

  /// Whether sound is coming out. The platform player keeps `playing` true when it reaches the end of the last source, so "playing" alone is not
  /// enough: it must not have completed. The snapshot (and so the notification, the lock screen and the mini player) and the play/pause button
  /// share this one check, so none can say "playing" while the others say Play (P1-21, B-51).
  bool get _sounding {
    final state = _backend.state;
    return state.playing && state.processing != BackendProcessing.completed;
  }

  /// One line of what the engine decided, kept in the Diagnostics log (info level, so it exists in the release build too): the stall of audit B-106 (the player
  /// ended paused on a song nobody chose, with no word shown) left nothing to read. It says where the engine is, not what the song is called.
  void _trace(String what) => Log.info('playback',
      '$what [slot ${_lastIndex ?? '-'}, window ${_window.length}, load $_loadSerial, cursor ${_queue.cursor}]');

  /// Pauses the platform player and says why (see [_trace]).
  Future<void> _pause(String why) {
    _trace('pause: $why');
    _startAwaited = -1; // a player that is paused will not say it plays
    return _backend.pause();
  }

  /// Songs of one album stay gapless, whatever the crossfade setting.
  bool _sameGaplessAlbum(QueueItem a, QueueItem b) {
    if (a.albumId != null && a.albumId == b.albumId) return true;
    return a.albumId == null &&
        b.albumId == null &&
        a.album != null &&
        a.album == b.album;
  }

  /// Whether this pair should overlap rather than sit in the gapless window.
  bool _crossfadePair(QueueItem? current, QueueItem? next) {
    if (_crossfadeSeconds <= 0 || current == null || next == null) {
      return false;
    }
    if (_loopOne || _sleepAtEnd) return false;
    if (_sameGaplessAlbum(current, next)) return false;
    return true;
  }

  QueueItem? _peekWindowNext() {
    if (_loopOne || _sleepAtEnd) return null;
    final next = _queue.peekNext;
    if (next != null && _crossfadePair(_queue.current, next)) return null;
    return next;
  }

  Future<void> _abortCrossfade(String why) async {
    if (!_crossfading && !_backend.isCrossfading) return;
    _trace('crossfade aborted: $why');
    _crossfading = false;
    await _backend.cancelCrossfade();
    await _backend.setVolume(_gainVolume);
  }

  Future<void> _maybeStartCrossfade(Duration position) async {
    if (_crossfading || _crossfadeStarting || _disposed || !_loaded) return;
    if (!_backend.state.playing) return;
    if (_crossfadeSeconds <= 0 || _loopOne || _sleepAtEnd) return;
    if (_sleep.mode == SleepTimerMode.countdown &&
        _sleep.remaining <= _fadeWindow) {
      return;
    }
    final current = _queue.current;
    final next = _queue.peekNext;
    if (!_crossfadePair(current, next) || current == null || next == null) {
      return;
    }
    final duration = _backend.duration ?? current.duration;
    if (duration == null || duration <= Duration.zero) return;
    final fade = Duration(seconds: _crossfadeSeconds);
    final remaining = duration - position;
    if (remaining > fade || remaining <= Duration.zero) return;
    if (next.uid == current.uid) return;
    if (_failedFade == (current.uid, next.uid)) return;

    _crossfadeStarting = true;
    AudioSourceSpec spec;
    try {
      spec = await _resolver.resolve(next);
    } on Object catch (error) {
      Log.warn('playback', 'crossfade: next song has no address', error);
      // Not asked again at every tick: the load at the end judges the song.
      _failedFade = (current.uid, next.uid);
      _crossfadeStarting = false;
      return;
    }
    _crossfadeStarting = false;
    if (_disposed || !_loaded || _crossfading) return;
    if (_queue.current?.uid != current.uid) return;
    if (!spec.isLocal && !_canReach()) {
      _failedFade = (current.uid, next.uid);
      return;
    }
    if (!_backend.state.playing || _queue.peekNext?.uid != next.uid) return;

    _crossfading = true;
    _fadeInto = spec;
    _trace('crossfade: ${fade.inSeconds}s into the next song');
    // Not awaited: a song that is slow to load must not hold up Next, or the
    // end of this one.
    unawaited(_startCrossfade(
        ++_fadeAttempt, (current.uid, next.uid), spec, _planGain(next),
        duration: remaining < fade ? remaining : fade));
  }

  Future<void> _startCrossfade(
    int attempt,
    (int, int) pair,
    AudioSourceSpec spec,
    GainPlan level, {
    required Duration duration,
  }) async {
    var started = false;
    try {
      started = await _backend.crossfadeTo(
        spec,
        duration: duration,
        fromVolume: _gainVolume,
        toVolume: level.volume,
        toBoostDb: level.boostDb,
      );
    } on Object catch (error) {
      Log.warn('playback', 'crossfade did not start', error);
    }
    if (started) return;
    _fire(() async {
      // Ended by something else meanwhile (a pause, Next): nothing failed.
      if (attempt != _fadeAttempt || !_crossfading) return;
      if (_backend.state.playing) _failedFade = pair;
      await _abortCrossfade('the next song could not be faded in');
    });
  }

  /// The song a fade was bringing in failed: this one plays on to its end.
  Future<void> _incomingFailed(int uid, String why) async {
    final current = _queue.current;
    // It is the current song by now: it was loaded, and is judged, as one.
    if (current == null || current.uid == uid) return;
    Log.warn('playback', 'the next song failed during the fade: $why');
    _failedFade = (current.uid, uid);
    // A fade asked for since is another song's.
    if (_fadeInto?.uid == uid) await _abortCrossfade('the next song failed');
  }

  /// Whether a finished load or skip may start audio: only when nobody paused
  /// since the command was queued.
  bool _mayStartPlaying(bool autoplay) {
    if (!autoplay) return false;
    if (_opIntent == _intent) return true;
    PerfMonitor.instance.cancel('play.tap->playing');
    PerfMonitor.instance.cancel('play.audible');
    return false;
  }

  @override
  Future<void> seek(Duration position) => _run(() async {
        var target = position < Duration.zero ? Duration.zero : position;
        if (!_loaded) {
          _keepPlace(target);
          _lastPosition = target;
          _positions.add(target);
          // The position is not part of a snapshot's identity, and no tick follows while nothing is loaded: replaced outright, so
          // whoever reads `snapshot.position` sees where the person put it.
          _last = _build();
          if (!_snapshots.isClosed) _snapshots.add(_last);
          unawaited(_persistProgress());
          if (!_stateChanges.isClosed) {
            _stateChanges.add(PlaybackStateChange.seeked);
          }
          return;
        }
        // Never ask for a position the player does not have. What is loaded can
        // be shorter than anybody else claims: a lyric line stamped 2:51, a stale
        // saved position (docs/23, B34).
        final length = _backend.duration;
        if (length != null && target > length) target = length;
        await _abortCrossfade('the person sought');
        await _seekPlayer(target);
        _lastPosition = target;
        // The person is back inside this song (after the end, or anywhere): it is theirs to play from here, and its next end is a new end.
        // Reset after the backend has moved, so a "completed" the seek itself might echo is still taken for the old end.
        _endedQueue = false;
        _completedSerial = -1;
        // Where the person has put the song is where a kill must bring them back to: written now, not at the next tick (a seek, then the system
        // ending the app within a few seconds, used to bring the song back at the old position: 2:28 became 4:01 in the 6 Nov 2026 walk).
        unawaited(_persistProgress());
        if (!_stateChanges.isClosed) {
          _stateChanges.add(PlaybackStateChange.seeked);
        }
      });

  @override
  Future<void> skipNext() {
    if (_queue.current == null || !_queue.hasNext) return _skipNext(false);
    final quick = _skipPress();
    return _aboutToPlay(() => _skipNext(quick));
  }

  Future<void> _skipNext(bool quick) => _run(() async {
        if (_queue.current == null) return;
        await _abortCrossfade('Next');
        if (!_queue.hasNext && _moreComing()) {
          // Not the end: the next song is still being fetched. Keep playing,
          // and start it when it arrives.
          _personStarts();
          _nextWaitingSince = _intent;
          await _takeUpAbandoned();
          return;
        }
        final hadNext = _queue.hasNext;
        if (hadNext && !_canReach()) {
          // Without a connection only downloaded songs can play: Next goes to the next one of those, or does nothing at all. A downloaded song
          // is taken before the server is looked at (N-20: [_playable]).
          await _pressed(_opIntent, () async {
            if (!await _stepToPlayable(_queue.skipNext)) {
              _notify(const PlaybackNotice(
                  'The next songs are not downloaded. Connect to play them.'));
              await _takeUpAbandoned();
              return;
            }
            _personStarts();
            _finishItem();
            await _arrive(quick: quick);
          });
          return;
        }
        _finishItem();
        if (!_queue.skipNext()) {
          // End of the queue: stop on the last track; the next Play starts the list over.
          await _pause('Next on the last song: the list ended');
          // A burst that ran past the end left the last song unmade: it is loaded, paused, as it would have stood.
          if (_abandoned && !_loaded) await _loadCurrent(autoplay: false);
          if (_loaded) await _seekPlayer(Duration.zero);
          _endedQueue = true;
          _emitAll();
          return;
        }
        _personStarts();
        await _pressed(_opIntent, () => _arrive(quick: quick));
      });

  @override
  Future<void> skipPrevious() {
    // A Previous that only restarts the song moves to none.
    if (_queue.current == null ||
        _here > restartThreshold ||
        !_queue.hasPrevious) {
      return _skipPrevious(false);
    }
    final quick = _skipPress();
    return _aboutToPlay(() => _skipPrevious(quick));
  }

  Future<void> _skipPrevious(bool quick) => _run(() async {
        if (_queue.current == null) return;
        await _abortCrossfade('Previous');
        if (_here > restartThreshold || !_queue.hasPrevious) {
          if (_loaded) {
            await _seekPlayer(Duration.zero);
            _endedQueue = false;
            _completedSerial = -1; // a restarted song's end is a new end
          } else {
            _keepPlace(Duration.zero);
          }
          await _takeUpAbandoned();
          _emitSnapshot();
          return;
        }
        if (!await _stepToPlayable(_queue.skipPrevious,
            onwards: _queue.skipPrevious, stopAtStart: true)) {
          // Nothing behind can play without a connection - or the walk wrapped
          // onto the only song that can, the one already playing: nothing
          // moves, what plays goes on, and nothing is waited for (Q30, D-42).
          _notify(const PlaybackNotice(
              'The previous songs are not downloaded. Connect to play them.'));
          await _takeUpAbandoned();
          return;
        }
        // Only now: a refused Previous leaves the playing song's listen open, as if nothing was pressed.
        _finishItem();
        _personStarts();
        _audibleBySkip = true;
        PerfMonitor.instance.begin('play.audible');
        _trace('previous: rebuild the window');
        await _pressed(_opIntent, () => _arrive(quick: quick));
      });

  @override
  void toggleShuffle() {
    _fire(() async {
      _queue.setShuffle(!_queue.shuffle);
      await _syncWindowTail();
      _emitAll();
      _schedulePersist();
    });
  }

  @override
  void cycleRepeat() => _applyRepeat((current) => switch (current) {
        QueueRepeat.off => QueueRepeat.all,
        QueueRepeat.all => QueueRepeat.one,
        QueueRepeat.one => QueueRepeat.off,
      });

  @override
  void setRepeat(RepeatKind kind) => _applyRepeat((_) => switch (kind) {
        RepeatKind.off => QueueRepeat.off,
        RepeatKind.all => QueueRepeat.all,
        RepeatKind.one => QueueRepeat.one,
      });

  void _applyRepeat(QueueRepeat Function(QueueRepeat current) next) {
    _fire(() async {
      _queue.setRepeat(next(_queue.repeat));
      await _backend.setLoopOne(_loopOne);
      await _syncWindowTail();
      _emitAll();
      _schedulePersist();
    });
  }

  @override
  Future<void> setSpeed(double speed) => _run(() async {
        _speed = speed.clamp(0.5, 2.0);
        await _backend.setSpeed(_speed);
      });

  /// Crossfade length: 0 keeps today's gapless path; 1 to 12 overlaps.
  Future<void> setCrossfadeSeconds(int seconds) => _run(() async {
        _crossfadeSeconds = seconds.clamp(0, 12);
        if (_crossfading && _crossfadeSeconds == 0) {
          await _abortCrossfade('crossfade was switched off');
        }
        await _syncWindowTail();
      });

  // ---------------------------------------------------------- facade: queue

  @override
  Future<bool> addToQueue(TrackRow track) => _add(track, _queue.addToQueue);

  @override
  Future<void> appendToSource(TrackRow track) => _add(track, _queue.addToEnd);

  Future<bool> _add(TrackRow track, void Function(QueueItem item) put) =>
      _run(() async {
        final wasEmpty = _queue.isEmpty;
        put(_queue.itemFor(track));
        await _afterQueuing(() async {
          if (wasEmpty) {
            _personStarts();
            await _pressed(_opIntent, () => _loadCurrent(autoplay: true));
          } else {
            await _syncWindowTail();
            await _startWaitedForNext();
          }
        });
        return true;
      });

  /// The song is in the queue by now, so [follow] (making it ready, or starting it) failing must not be told as "not queued": the
  /// person would add it a second time. The queue is shown and saved whatever happens.
  Future<void> _afterQueuing(Future<void> Function() follow) async {
    try {
      await follow();
    } on Object catch (error) {
      Log.warn('playback', 'a queued song could not be made ready yet', error);
    }
    _emitAll();
    _schedulePersist();
  }

  @override
  Future<void> addStreamToQueue(StreamedTrack track) => _run(() async {
        final wasEmpty = _queue.isEmpty;
        _queue.addToEnd(QueueItem.streamed(
          uid: _queue.newUid(),
          id: track.id,
          title: track.title,
          uri: track.uri,
          artist: track.artist,
          catalogueArtistId: track.catalogueArtistId,
          album: track.album,
          imageUrl: track.imageUrl,
          durationSec: track.duration?.inSeconds,
          videoId: track.videoId,
        ));
        if (wasEmpty) {
          _personStarts();
          await _pressed(_opIntent, () => _loadCurrent(autoplay: true));
        } else {
          await _syncWindowTail();
          await _startWaitedForNext();
        }
        _emitAll();
      });

  /// The song that Next was pressed for has arrived: go to it.
  Future<void> _startWaitedForNext() async {
    final since = _nextWaitingSince;
    _nextWaitingSince = null;
    if (since == null || since != _intent || !_moreComing()) return;
    final ask = _askBeforeTryingAgain;
    final item = _queue.current;
    if (!_sounding && ask != null && item != null) {
      // The music ran out while it waited: this is a start made after a wait (P2-09 rule 10c). Asked outside the command queue.
      _nextWaitingSince = since;
      unawaited(_askThenNext(since, ask, item.id));
      return;
    }
    await _skipToArrived();
  }

  Future<void> _askThenNext(
      int since, AskBeforeTryingAgain ask, String songId) async {
    final told = await ask(songId, _here);
    // Nobody could say: it keeps waiting, and the next song that arrives asks again.
    if (_disposed || told.answer == TryAgainAnswer.notYet) return;
    await _run(() async {
      if (_nextWaitingSince != since) return;
      _nextWaitingSince = null;
      if (told.answer == TryAgainAnswer.go && since == _intent) {
        await _skipToArrived();
      }
    });
  }

  Future<void> _skipToArrived() async {
    _finishItem();
    if (_queue.skipNext()) await _advanceTo(autoplay: true);
  }

  @override
  Future<bool> playNext(TrackRow track) => _run(() async {
        final wasEmpty = _queue.isEmpty;
        _queue.playNext(_queue.itemFor(track));
        await _afterQueuing(() async {
          if (wasEmpty) {
            _personStarts();
            await _pressed(_opIntent, () => _loadCurrent(autoplay: true));
          } else {
            await _syncWindowTail();
          }
        });
        return true;
      });

  @override
  Future<void> jumpToQueueIndex(int index) {
    // A row tapped is loaded at once.
    _settleNow();
    _dropWaits();
    return _jumpToQueueIndex(index);
  }

  Future<void> _jumpToQueueIndex(int index) => _run(() async {
        if (index < 0 || index >= _queue.ordered.length) {
          await _takeUpAbandoned();
          return;
        }
        // A row that cannot play is refused like a tap on that song (PB-F5, Q30): nothing is loaded, skipped or waited for, and the
        // queue does not move (a different song starting minutes later, when the network returns, would be a surprise).
        if (!await _playable(_queue.ordered[index])) {
          _notify(PlaybackNotice(_notDownloadedWords()));
          await _takeUpAbandoned();
          return;
        }
        if (!_queue.jumpTo(index)) return;
        _personStarts();
        _finishItem();
        await _pressed(_opIntent, () => _advanceTo(autoplay: true));
      });

  @override
  Future<void> removeFromQueue(int index) => _run(() async {
        final wasCurrent = _queue.removeAt(index);
        if (_queue.isEmpty) {
          _finishItem();
          await _backend.stop();
          _window = const [];
          _loaded = false;
        } else if (wasCurrent) {
          final wasPlaying = _backend.state.playing;
          _finishItem();
          // The song that plays was taken away: go on to the next entry that can play now, as Next would. When none can, the
          // player stands on the next one, paused and told why, and waits for nothing (Q30: nothing starts by itself later).
          if (await _stepToPlayable(() => true, onwards: _queue.skipNext)) {
            await _loadCurrent(autoplay: wasPlaying);
          } else {
            await _loadCurrent(autoplay: false);
          }
        } else {
          await _syncWindowTail();
        }
        _emitAll();
        _schedulePersist();
      });

  @override
  Future<void> moveInQueue(int from, int to) => _run(() async {
        _queue.move(from, to);
        await _syncWindowTail();
        _emitAll();
        _schedulePersist();
      });

  @override
  Future<void> clearUpNext() => _run(() async {
        _queue.clearUpNext();
        await _syncWindowTail();
        _emitAll();
        _schedulePersist();
      });

  @override
  Future<void> stopAndClear() {
    _settleNow();
    return _stopAndClear();
  }

  Future<void> _stopAndClear() => _run(() async {
        _persistDebounce?.cancel();
        // Closed now, while the account and its server are still there (this is the sign-out's first step).
        _finishItem();
        _abandoned = false;
        _queue.replace(const []);
        _window = const [];
        _loaded = false;
        _startAwaited = -1;
        _resumePosition = Duration.zero;
        // Nothing is playing any more: there is nothing to be "playing from".
        _sourceName = null;
        _sourceId = null;
        await _backend.stop();
        _emitAll();
        await _store.clear();
      });

  // ----------------------------------------------------------- sleep timer

  @override
  Future<void> setSleepTimer(Duration? duration) => _run(() async {
        _cancelSleep();
        if (duration == null || duration <= Duration.zero) {
          _publishSleep(SleepTimerStatus.off);
          return;
        }
        _sleepAtEnd = false;
        var remaining = duration;
        _publishSleep(SleepTimerStatus(
            mode: SleepTimerMode.countdown, remaining: remaining));
        _sleepTicker = _periodicTimer(const Duration(seconds: 1), (timer) {
          remaining -= const Duration(seconds: 1);
          if (remaining <= Duration.zero) {
            timer.cancel();
            _sleepTicker = null;
            unawaited(_expireSleep());
            return;
          }
          if (remaining <= _fadeWindow) {
            final f = fadeFraction(remaining, _fadeWindow);
            unawaited(_backend.setVolume((_gainVolume * f).clamp(0.0, 1.0)));
          }
          _publishSleep(SleepTimerStatus(
              mode: SleepTimerMode.countdown, remaining: remaining));
        });
      });

  @override
  Future<void> setSleepAtEndOfTrack(bool enabled) => _run(() async {
        _cancelSleep();
        _sleepAtEnd = enabled;
        _publishSleep(enabled
            ? const SleepTimerStatus(mode: SleepTimerMode.endOfTrack)
            : SleepTimerStatus.off);
        await _syncWindowTail();
      });

  void _cancelSleep() {
    _sleepTicker?.cancel();
    _sleepTicker = null;
    if (_sleepAtEnd) _sleepAtEnd = false;
    unawaited(_backend.setVolume(_gainVolume));
  }

  Future<void> _expireSleep() async {
    await _run(() async {
      // The night is over: a waiting song must not start when the server returns.
      _endWait();
      await _pause('the sleep timer ran out');
      await _backend.setVolume(_gainVolume);
      _publishSleep(SleepTimerStatus.off);
    }).catchError((Object _) {});
  }

  void _publishSleep(SleepTimerStatus status) {
    _sleep = status;
    if (!_sleepChanges.isClosed) _sleepChanges.add(status);
  }

  // -------------------------------------------------- no connection

  AskBeforeTryingAgain? _askBeforeTryingAgain;

  @override
  set askBeforeTryingAgain(AskBeforeTryingAgain? ask) =>
      _askBeforeTryingAgain = ask;

  @override
  bool get startOnItsWay =>
      _sounding ||
      _tapsPending > 0 ||
      (_loadingToPlay > 0 && _opIntent == _intent) ||
      (_waitingSince != null && _waitingSince == _intent) ||
      (_nextWaitingSince != null && _nextWaitingSince == _intent);

  /// Counts the waits, so that an answer that comes late is not taken for a newer wait's.
  int _waits = 0;

  void _endWait() {
    _waitingSince = null;
    _waitSince = null;
    _serverRetry?.cancel();
    _serverRetry = null;
    _serverRetries = 0;
  }

  /// The network came back (or went): a song that was waiting for it is tried again, unless the person has stopped the music or asked
  /// for something else since, or their other device has had the music meanwhile (P2-09 rule 10c, B-176). A wait older than the ten
  /// minutes the engine tries by itself ([_waitLimit]) is not tried again: it ends here, silently - the server has just answered, so
  /// there is nothing untrue to say, and the retry loop's own give-up has said the words (a phone asleep may have run no timer).
  Future<void> networkChanged({required bool online}) async {
    if (!online) return;
    final waiting = _waitingSince;
    if (waiting == null) return;
    final item = _queue.current;
    // Nothing is said or tried for a song the person has left (paused, another one asked, another device has it).
    if (waiting != _intent || item == null || _loaded) {
      _endWait();
      return;
    }
    final since = _waitSince;
    if (since != null && _clock.now().difference(since) > _waitLimit) {
      _endWait();
      _emitAll();
      return;
    }
    _serverRetry?.cancel();
    try {
      FoundListening? found;
      final ask = _askBeforeTryingAgain;
      if (ask != null) {
        // Asked outside the command queue: the answer may have this player given up, and a pause or a press must act meanwhile.
        final wait = _waits;
        TryAgain told;
        try {
          told = await ask(item.id, _here).timeout(lookTimeout);
        } on TimeoutException {
          // The question never answered: an answer now would come too late to be acted on. Keep waiting,
          // and keep the clock running (the next check gives up at the ten minutes like any other).
          Log.info('playback',
              'the question before trying again did not answer in ${lookTimeout.inSeconds} s; left for lost');
          if (_disposed || _waitingSince != waiting) return;
          _scheduleServerRetry();
          return;
        }
        // A press, a pause or another load meanwhile: whatever that did stands.
        if (_disposed ||
            wait != _waits ||
            _waitingSince != waiting ||
            waiting != _intent) {
          return;
        }
        // The question may have taken past the ten minutes: nothing starts then.
        final askedSince = _waitSince;
        if (askedSince != null &&
            _clock.now().difference(askedSince) > _waitLimit) {
          _endWait();
          _emitAll();
          return;
        }
        if (told.answer == TryAgainAnswer.notYet) {
          _scheduleServerRetry();
          return;
        }
        if (told.answer == TryAgainAnswer.over) {
          _endWait();
          _emitAll();
          return;
        }
        found = told.found;
      }
      // Not _endWait(): its clock is kept until the song really starts again. A load that fails again
      // waits for the rest of the same ten minutes, not a new lot.
      _serverRetry?.cancel();
      _serverRetry = null;
      _serverRetries = 0;
      _waitingSince = null;
      await _run(() async {
        if (_loaded || waiting != _intent) return;
        if (found != null) await _takeUp(found);
        await _loadCurrent(autoplay: true, position: _here);
      });
    } on Object catch (error) {
      Log.warn('playback',
          'the song that waited for the connection could not start', error);
    }
  }

  /// Whether [item] can play right now: a file on this phone always, anything else only with a connection.
  /// Whether a song that is not downloaded can be asked for. [_canReach] is what was last found out; a server that was out of reach may be
  /// back (data returned on the same network is not a network change), so when the phone has a network the server is asked once before a
  /// song is refused ([ReachLook]: callers share the look, and a look that found nobody is not repeated for a few seconds).
  /// What a tap on a song that is not downloaded says while the server cannot be reached: by cause, with the SAME test as the strip (CN-1 and
  /// CN-4b, D-45 amended). With no network, or a network on which Android found no internet (4G with no data, a sign-in page), "Connect" is the
  /// way out; only with internet found is the person connected and the server alone away.
  String _notDownloadedWords() => _reachability().isOffline
      ? 'Not downloaded. Connect to play it.'
      : "Not downloaded. Can't reach your server.";

  Future<bool> _canReachNow() async {
    if (_canReach()) return true;
    if (!_networkPresent()) return false;
    return _reach();
  }

  late final ReachLook _reach =
      ReachLook(look: () => _serverAnswers(), clock: _clock);

  /// A file on this phone needs nobody, so it is asked BEFORE the server is looked at (N-20, owner, 13 Nov 2026: a downloaded song "has a delay"
  /// offline). Measured on the A35 with Wi-Fi on and the server not answering: the look took 2.0 to 2.4 s, and every tap that came after the
  /// 5 s the look remembers paid for it again, although the song was a file (`source=file`) that starts in about 0.1 s. The look is only for what
  /// is not a file.
  Future<bool> _playable(QueueItem item) async {
    if (_canReach()) return true;
    if (await _onPhone(item)) return true;
    return _canReachNow();
  }

  /// Whether the song is a file on the phone, from the phone alone (no address is made: that would wait for the session and ask the server).
  Future<bool> _onPhone(QueueItem item) async {
    try {
      return await _resolver.isOnPhone(item);
    } on Object catch (error) {
      Log.warn(
          'playback',
          'could not tell whether ${item.id} can play without a connection',
          error);
      return false;
    }
  }

  /// Moves the queue with [step] (Next, Previous, or the song ended) and, while the song it landed on cannot play for lack of a
  /// connection, on with [onwards] to the next one that can (Next when not given: the song behind is looked for in the direction
  /// the music was going). When none can, the cursor goes back where it was and the answer is `false`.
  ///
  /// With [stopAtStart], a walk that comes all the way back to the entry it started on (repeat all, and nothing else can play) has
  /// moved nowhere: that entry is the one already playing, and it is not taken for a previous song.
  Future<bool> _stepToPlayable(bool Function() step,
      {bool Function()? onwards, bool stopAtStart = false}) async {
    final from = _queue.cursor;
    if (!step()) return false;
    final keepGoing = onwards ?? _queue.skipNext;
    for (var tries = 0; tries < _queue.length; tries++) {
      if (stopAtStart && _queue.cursor == from) break;
      final item = _queue.current;
      if (item == null || await _playable(item)) return true;
      if (!keepGoing()) break;
    }
    _queue.jumpTo(from);
    return false;
  }

  /// The song under the cursor is not a file and no server is in reach: the player stands still, says so, and the song waits for the
  /// connection.
  Future<void> _waitForNotDownloaded(
      {required Duration position, required bool toPlay}) async {
    await _pause('no connection and the song is not downloaded');
    _waitForConnection(_notDownloadedWords(),
        isError: false, position: position, toPlay: toPlay);
  }

  /// A load that cannot happen now (no connection, or one that never finished): nothing is loaded, the person is told once,
  /// and the song is tried again by itself when the network returns, or when the person presses play. By itself only when the load was to
  /// play ([toPlay]) and nobody has paused since it was asked for: a song loaded to stand paused never starts on its own (B-152).
  void _waitForConnection(String message,
      {required bool isError, required Duration position, bool toPlay = true}) {
    if (_crossfading) {
      unawaited(_abortCrossfade('the connection was lost'));
    }
    _loaded = false;
    _window = const [];
    _startAwaited = -1;
    _keepPlace(position);
    _waitingSince = toPlay ? _opIntent : null;
    _waits++;
    // The clock of a wait already running is kept (the cause may have changed); a new one starts now.
    _waitSince = toPlay ? (_waitSince ?? _clock.now()) : null;
    _notify(PlaybackNotice(message, isError: isError));
    PerfMonitor.instance.cancel('play.tap->playing');
    PerfMonitor.instance.cancel('play.audible');
    _emitAll();
  }

  /// The phone has a network and the server does not answer (it restarts, the home Wi-Fi has no internet, the Funnel is down): the song is
  /// not broken. Same as [_waitForConnection], and the server is asked again by itself (after 1, 1, 2, then every 3 s: one small question each time) until it answers, so the
  /// song carries on from where it stopped without the person doing anything - for ten minutes at most ([_waitLimit]): after
  /// that it stays paused until the person presses play. Nothing hops to the next song.
  void _waitForServer({required Duration position, bool toPlay = true}) {
    _waitForConnection('Waiting for your server.',
        isError: false, position: position, toPlay: toPlay);
    if (!toPlay) return;
    _serverRetries = 0;
    _scheduleServerRetry();
  }

  void _scheduleServerRetry() {
    _serverRetry?.cancel();
    if (_disposed) return;
    final waited = _clock.now().difference(_waitSince ??= _clock.now());
    if (waited > _waitLimit) {
      _giveUpWaiting();
      return;
    }
    final delays = serverRetryDelays;
    final wait = waited > const Duration(minutes: 2)
        ? const Duration(seconds: 15)
        : delays[min(_serverRetries, delays.length - 1)];
    _serverRetries++;
    _serverRetry = Timer(wait, () => unawaited(_retryServer()));
  }

  /// The ten minutes are over with the server still away: the engine stops trying by itself. The wait ends (the song stays paused
  /// where it is, and a press of play tries again) and the person is told once. With no network at all it says nothing: the offline
  /// strip already says why, and "Can't reach your server" would be untrue.
  void _giveUpWaiting() {
    if (_waitingSince == null) return;
    final noNetwork = _reachability() == ServerReachability.noNetwork;
    _endWait();
    if (!noNetwork) {
      _notify(const PlaybackNotice(
          "Can't reach your server yet. Check your connection and try again.",
          isError: true));
    }
    _emitAll();
  }

  Future<void> _retryServer() async {
    if (_disposed) return;
    final waiting = _waitingSince;
    if (waiting == null) return;
    if (waiting != _intent) {
      // The person paused or started something else since: nothing waits any more.
      _waitingSince = null;
      _serverRetries = 0;
      return;
    }
    // The next check is planned before the question is asked: a look that never comes back (a network that
    // swallows the question, a proxy holding it open) must not stop the clock, or the ten minutes would
    // never end and the wait would last for ever (walk of PR B, 23 Dec 2026).
    _scheduleServerRetry();
    if (_waitingSince == null) {
      return; // the ten minutes ended the wait just now
    }
    if (_serverLookPending) return;
    _serverLookPending = true;
    var answers = false;
    try {
      answers = await _serverAnswers().timeout(lookTimeout);
    } on TimeoutException {
      // Left for lost: the answer would come too late to be acted on, and the next check must be free to ask again.
      Log.info('playback',
          'the look at the server did not answer in ${lookTimeout.inSeconds} s; left for lost');
    } on Object catch (error) {
      Log.warn('playback', 'asking whether the server answers failed', error);
    } finally {
      _serverLookPending = false;
    }
    if (_disposed || _waitingSince == null) return;
    if (answers) {
      await networkChanged(online: true);
    }
  }

  /// Whether [item] is a file on this phone (a song that is not cannot play while the server is away). A lookup that fails or takes
  /// long says no.
  Future<bool> _isLocal(QueueItem item) async {
    try {
      return (await _resolver.resolve(item).timeout(const Duration(seconds: 2)))
          .isLocal;
    } on Object catch (error) {
      Log.debug('playback',
          'could not tell whether ${item.id} is a file: ${error.runtimeType}');
      return false;
    }
  }

  // ------------------------------------------------------------ internals

  bool get _loopOne =>
      _queue.repeat == QueueRepeat.one ||
      (_queue.repeat == QueueRepeat.all && _queue.length == 1);

  /// Fire-and-forget [_run] for callbacks that cannot await.
  void _fire(Future<void> Function() body) {
    unawaited(_run(body).catchError((Object _) {}));
  }

  Future<T> _run<T>(Future<T> Function() body) {
    final completer = Completer<T>();
    final queuedAt = _intent;
    final tapsAt = _taps;
    final skipsAt = _skips;
    _serial = _serial.then((_) async {
      if (_disposed) {
        completer.completeError(StateError('engine disposed'));
        return;
      }
      _opIntent = queuedAt;
      _opTaps = tapsAt;
      _opSkips = skipsAt;
      try {
        completer.complete(await body());
      } on Object catch (error, stack) {
        Log.error('playback', 'operation failed', error, stack);
        completer.completeError(error, stack);
      }
    });
    // Swallow here: callers that care await the returned future.
    return completer.future;
  }

  /// Loads the current entry (and the following one) into the backend.
  Future<void> _loadCurrent({
    required bool autoplay,
    Duration position = Duration.zero,
    int? generation,
  }) async {
    if (autoplay) _loadingToPlay++;
    try {
      await _loadCurrentBody(
        autoplay: autoplay,
        position: position,
        generation: generation,
      );
    } finally {
      if (autoplay) _loadingToPlay--;
    }
  }

  Future<void> _loadCurrentBody({
    required bool autoplay,
    Duration position = Duration.zero,
    int? generation,
  }) async {
    // A new load takes the place of whatever waited; when it cannot be made it waits itself.
    _waitingSince = null;
    _abandoned = false;
    // Nor does a fade go on under a load; the player drops it with the old
    // sources, and this one forgets what could not be faded.
    _failedFade = null;
    await _abortCrossfade('another song is being loaded');
    final item = _queue.current;
    if (item == null) {
      await _backend.stop();
      _window = const [];
      _loaded = false;
      _emitAll();
      return;
    }
    _loadAttempt++;
    // Where a failure of this load tries again: where this load was to start, until the player stands on the song and says more.
    _lastPosition = position;
    final timer = Stopwatch()..start();
    // A song that is not a file needs the server. With none in reach, that is said before any address is asked for: offline the asking
    // itself fails, which said the wrong thing and left the song not waiting for the connection (B-164).
    if (!await _playable(item)) {
      if (generation != null && generation != _generation) return;
      await _waitForNotDownloaded(position: position, toPlay: autoplay);
      return;
    }
    // In the half second after a Next the song behind is not asked for yet ([_onSettled] adds it).
    // A pair that will crossfade is not put in the gapless window: the second
    // player starts it near the end of this song.
    final next = _settling ? null : _peekWindowNext();
    final List<AudioSourceSpec> results;
    // The next song is only a preload: the song asked for never waits for its address. Ready in time, it is loaded with this one; late, it
    // joins when it is there; not to be had (the server is away and it is not a file), this one still plays.
    AudioSourceSpec? second;
    final nextSpec = next == null
        ? null
        : _resolver.resolve(next).then<void>((s) {
            second = s;
          }, onError: (Object _) {});
    _timing?.done('prepare');
    try {
      final first = await _unlessSuperseded(_resolver.resolve(item));
      if (first == null) {
        _abandoned = true;
        _abandonedToPlay = autoplay;
        _abandonedIntent = _opIntent;
        return;
      }
      results = [first, if (second != null) second!];
    } on Object catch (error) {
      Log.warn('playback', 'could not resolve ${item.id}', error);
      // The address of the song could not be made because the server does not answer: wait for it (the song stays, nothing is skipped).
      if (_canReach() &&
          (error is ServerNotAnswering || !await _serverAnswers())) {
        await _pause('the server does not answer (resolving the song)');
        _waitForServer(position: position, toPlay: autoplay);
        return;
      }
      _notify(const PlaybackNotice(
          "Can't reach your server yet. Check your connection and try again.",
          isError: true));
      // The queue and the screen already name this song while the player still holds the one before it:
      // what is named must be what sounds. The player is given up where it stood (PB-25), never left
      // sounding under another song's name, and Play loads the song shown afresh.
      await _giveUp('the song has no address: give the player up');
      // Play tries again from where this load was to start (the start of a song the queue moved to). Not from the player, which may
      // have hopped to another song by itself and then says nothing about this one.
      _keepPlace(position);
      _emitAll();
      return;
    }
    if (generation != null && generation != _generation) return;
    _timing?.done('address');
    _timing?.nextLate = next != null && results.length == 1;
    final resolveMs = timer.elapsedMilliseconds;
    _sourceKind = results.first.isLocal ? 'file' : 'stream';
    _currentSpec = results.first;

    // Without a connection a song that is not downloaded cannot play: say so at once, instead of trying and hopping on.
    if (!results.first.isLocal && !await _canReachNow()) {
      await _waitForNotDownloaded(position: position, toPlay: autoplay);
      return;
    }
    // The next song is only queued behind this one when it can play too.
    final specs = [
      results.first,
      if (results.length > 1 && (results[1].isLocal || _canReach())) results[1],
    ];

    _expectedIndex = 0;
    _lastIndex = 0;
    // A finished/stopped player keeps its "playing" intent; make sure a
    // load that should not start audio really does not.
    if (!autoplay) await _pause('a load that must not start audio');
    await _backend.setLoopOne(_loopOne);
    final load = _backend.setSources(specs,
        index: 0, position: position, loadAttempt: _loadAttempt);
    final superseded = _loadSuperseded = Completer<void>();
    try {
      await Future.any([load, superseded.future]).timeout(loadTimeout);
      if (superseded.isCompleted) {
        // Something newer was asked for while this was loading: leave the load to end by itself and let the new command run.
        unawaited(load.then<void>((_) {}, onError: (Object _) {}));
        // The player holds neither the old sources nor, for sure, the new ones.
        _window = const [];
        _loaded = false;
        _loadSerial++;
        _abandoned = true;
        _abandonedToPlay = autoplay;
        _abandonedIntent = _opIntent;
        return;
      }
    } on TimeoutException {
      Log.warn('playback',
          'loading ${item.id} took longer than ${loadTimeout.inSeconds} s; giving up for now');
      // The platform load is still pending: its eventual end (or failure) is nobody's business now.
      unawaited(load.then<void>((_) {}, onError: (Object _) {}));
      unawaited(_backend
          .stop()
          .timeout(const Duration(seconds: 2), onTimeout: () {})
          .onError((_, __) {}));
      _waitForConnection('Taking too long to load. Check your connection.',
          isError: true, position: position, toPlay: autoplay);
      return;
    }
    _loadSuperseded = null;
    _timing?.done('load');
    final loadMs = timer.elapsedMilliseconds - resolveMs;
    _window = [for (final r in specs) r.uid];
    _loadSerial++;
    _endedQueue = false;
    _loaded = true;
    // It is loaded: whatever waited is over, and the next wait starts its own ten minutes.
    _waitSince = null;
    _resumePosition = Duration.zero;
    _nowPlayingSent = false;
    // The same entry loaded again (a lost connection, an error, Play after the player was given up) keeps what was heard of it: only
    // [_finishItem] ends a listen (B-165).
    _stopListeningClock();
    if (_heard?.uid != item.uid) _listened = Duration.zero;
    _heard = item;
    _playingSince = _running ? _clock.now() : null;
    await _applyGain(item);
    await _backend.setSpeed(_speed);
    if (_mayStartPlaying(autoplay)) await _startPlayer();
    if (nextSpec != null && results.length == 1) {
      unawaited(nextSpec.then((_) {
        if (second != null && !_disposed) _fire(_syncWindowTail);
      }));
    }
    PerfMonitor.instance.note('load resolve=${resolveMs}ms '
        'setSources=${loadMs}ms total=${timer.elapsedMilliseconds}ms');
    _handOverTheNextSongs();
    _emitAll();
  }

  /// After the queue cursor moved by hand (skip / jump): reuse the gapless
  /// next source when it is already loaded, otherwise rebuild the window.
  Future<void> _advanceTo({required bool autoplay}) async {
    final item = _queue.current;
    if (item == null) return;
    _endedQueue = false; // the cursor moved by hand
    // A Next: the app times it itself (`play.audible`, "skip"); a pause meanwhile or a failure cancels it like it cancels a tap's.
    _audibleBySkip = true;
    _timing = null;
    PerfMonitor.instance.begin('play.audible');
    final index = _lastIndex ?? 0;
    final nextIndex = index + 1;
    if (_loaded &&
        nextIndex < _window.length &&
        _window[nextIndex] == item.uid) {
      _trace('skip: seek to window slot $nextIndex');
      _expectedIndex = nextIndex;
      _lastPosition = Duration.zero;
      await _seekPlayer(Duration.zero, index: nextIndex);
      if (_mayStartPlaying(autoplay)) await _startPlayer();
      // The index event slides the window and applies the loudness plan;
      // show the new track immediately.
      _emitAll();
      return;
    }
    _trace('skip: the next song is not in the window, rebuild it');
    await _loadCurrent(autoplay: autoplay);
  }

  /// Makes the loaded window match "current + next".
  Future<void> _syncWindowTail() async {
    if (!_loaded) {
      return;
    }
    final item = _queue.current;
    if (item == null) return;
    _handOverTheNextSongs();
    await _backend.setLoopOne(_loopOne);
    if (_crossfading &&
        (_loopOne || _sleepAtEnd || _queue.peekNext?.uid != _fadeInto?.uid)) {
      await _abortCrossfade('what comes next changed');
    }
    final index = _lastIndex ?? 0;

    // Drop everything behind the playing source.
    if (index > 0 && index <= _window.length) {
      _trace('window: drop the $index source(s) behind the playing one');
      await _backend.removeFirst(index);
      _window = _window.sublist(index);
      _lastIndex = 0;
      _expectedIndex = null;
    }

    final next = _peekWindowNext();
    final wantUid = next?.uid;
    final haveUid = _window.length > 1 ? _window[1] : null;
    if (wantUid == haveUid) return;

    if (_window.length > 1) {
      _trace('window: the second source is not the next song, remove it');
      await _backend.removeAt(1);
      _window = [_window.first];
    }
    if (next != null && !_settling) {
      final spec = await _unlessSuperseded(_resolver.resolve(next));
      if (spec == null) {
        _abandoned = true;
        return;
      }
      if (spec.isLocal || _canReach()) {
        _trace('window: append the next song');
        await _backend.append(spec);
        _window = [..._window, spec.uid];
      }
    }
  }

  // ---------------------------------------------------- backend callbacks

  BackendState? _tracedState;

  void _onBackendState(BackendState state) {
    final wasPlaying = _tracedState?.playing ?? false;
    // Listening is counted only while audio runs: not while a song loads or buffers, not after an error and not at its end (B-165).
    if (_isRunning(state)) {
      _playingSince ??= _clock.now();
      _heard ??= _queue.current;
    } else {
      _stopListeningClock();
    }
    if (_tracedState != state) {
      _tracedState = state;
      _trace(
          'platform player: playing ${state.playing}, ${state.processing.name}');
    }
    if (state.playing) {
      _startAwaited = -1; // heard: from here on the player speaks for itself
      if (!_nowPlayingSent && _loaded) {
        _nowPlayingSent = true;
        final item = _queue.current;
        if (item != null && item.isLibraryTrack) {
          unawaited(_safeNowPlaying(item));
        }
      }
      if (state.processing == BackendProcessing.ready) {
        // Audio is really running: the retry / failure budget resets.
        final item = _queue.current;
        if (item != null) _retried.remove(item.uid);
        _consecutiveFailures = 0;
        if (PerfMonitor.instance.isOpen('play.tap->playing')) {
          PerfMonitor.instance.end('play.tap->playing');
        }
      }
    } else if (wasPlaying) {
      _schedulePersist(immediate: true);
    }
    // Paused by the platform player itself (a call, unplugged headphones):
    // both songs stop there, and the fade is made again if this one plays on.
    // At once, not through the queue of commands.
    if (!state.playing &&
        _crossfading &&
        state.processing != BackendProcessing.completed) {
      unawaited(_abortCrossfade('the player was paused'));
    }
    if (state.processing == BackendProcessing.completed && _loaded) {
      final serial = _loadSerial;
      if (state.playing && _completedSerial == serial) {
        // This end was already handled (the player was paused at it) and the platform player says it is playing again: that is the silent
        // "playing" of B-51. It is shown as paused; a person's Play or seek starts a new end.
        Log.warn('playback',
            'the player says playing after it finished; shown as paused');
      }
      _fire(() => _onCompleted(serial));
    }
    _emitSnapshot();
  }

  /// The backend moved to another source of the window.
  void _onBackendIndex(int? index) {
    if (index == null || index == _lastIndex) return;
    _trace(
        'platform player moved to slot $index (expected ${_expectedIndex ?? 'none'})');
    // The platform player hopped on by itself while a failure is being judged: hold it now, not when the judging is done.
    if (_judgingFailure && _loaded) {
      unawaited(
          _pause('the platform player hopped on while a failure is judged'));
    }
    // Nothing of ours is loaded (a restored queue waiting for play, or the
    // platform player starting up): an index event is the player's own, not
    // a gapless advance. Acting on it skipped a song after every restart (J-11).
    if (!_loaded) return;
    final serial = _loadSerial;
    _fire(() async {
      // A load finished meanwhile: this event describes the window that was
      // replaced, and acting on it would skip a song (B15).
      if (serial != _loadSerial) return;
      // An earlier queued operation may have taken the window away: a song that waits for its server or its connection has nothing loaded.
      // The platform player moves on to the next source by itself after a failure (just_audio does on Android); that is not a song that
      // ended, and the queue must not follow it (G-1).
      if (!_loaded) return;
      // Re-check: an earlier queued operation may have re-based the window.
      if (index == _lastIndex) return;
      if (_expectedIndex == index) {
        // We asked for this (skip/jump): the model is already there.
        _expectedIndex = null;
        _lastIndex = index;
      } else {
        // Gapless auto-advance: finish the old entry, move the model.
        _trace('the platform player went on by itself: the queue follows');
        _finishItem();
        _lastIndex = index;
        _lastPosition = Duration.zero;
        if (!_queue.advanceAuto()) {
          _emitAll();
          return;
        }
        if (_sleepAtEnd) {
          // Should not happen (window has no next), but never play on.
          await _pause('sleep at the end of the song: never play on');
        }
      }
      final item = _queue.current;
      if (item != null) {
        _nowPlayingSent = false;
        _heard = item;
        _listened = Duration.zero;
        _playingSince = _running ? _clock.now() : null;
        await _applyGain(item);
      }
      await _syncWindowTail();
      _emitAll();
      _schedulePersist(immediate: true);
    });
  }

  Future<void> _onCompleted(int serial) async {
    // Only reached when the window ran out (no next source) or sleep armed.
    // Pausing a finished player re-announces "completed": handle each
    // window's completion once.
    if (!_loaded || serial != _loadSerial || _completedSerial == serial) return;
    _completedSerial = serial;
    if (_backend.isCrossfading) {
      await _finishCrossfadeAdvance();
      return;
    }
    // Still loading when this one ended: the next song is loaded the usual way.
    await _abortCrossfade('the next song was not ready');
    _trace('the window ran out');
    _finishItem();
    if (_sleepAtEnd) {
      _sleepAtEnd = false;
      _publishSleep(SleepTimerStatus.off);
      _queue.skipNext();
      await _loadCurrent(autoplay: false);
      return;
    }
    if (await _stepToPlayable(_queue.advanceAuto)) {
      await _loadCurrent(autoplay: true);
    } else {
      // End of the queue (or nothing ahead can play without a connection): wait on the last track. At a true end the next Play starts
      // the list over; with songs ahead that cannot play now it only plays this one again.
      await _pause('the list ended: nothing ahead can play');
      if (_loaded) await _seekPlayer(Duration.zero);
      _endedQueue = !_queue.hasNext;
      _emitAll();
    }
  }

  /// The outgoing song ended while the next was fading in: the incoming slot
  /// becomes the player, and the queue follows once.
  Future<void> _finishCrossfadeAdvance() async {
    _trace('crossfade: the outgoing song ended');
    _crossfading = false;
    _failedFade = null;
    try {
      await _backend.finishCrossfade();
    } on Object catch (error) {
      Log.warn('playback', 'crossfade finish failed', error);
      await _abortCrossfade('the incoming song did not take over');
      _finishItem();
      if (await _stepToPlayable(_queue.advanceAuto)) {
        await _loadCurrent(autoplay: true);
      } else {
        await _pause('the list ended: nothing ahead can play');
        if (_loaded) await _seekPlayer(Duration.zero);
        _endedQueue = !_queue.hasNext;
        _emitAll();
      }
      return;
    }
    _currentSpec = _fadeInto;
    _finishItem();
    if (_sleepAtEnd) {
      _sleepAtEnd = false;
      _publishSleep(SleepTimerStatus.off);
      _queue.skipNext();
      await _loadCurrent(autoplay: false);
      return;
    }
    if (!await _stepToPlayable(_queue.advanceAuto)) {
      await _pause('the list ended: nothing ahead can play');
      if (_loaded) await _seekPlayer(Duration.zero);
      _endedQueue = !_queue.hasNext;
      _emitAll();
      return;
    }
    final item = _queue.current;
    if (item == null) {
      _emitAll();
      return;
    }
    _window = [item.uid];
    _lastIndex = 0;
    _expectedIndex = null;
    _loaded = true;
    _endedQueue = false;
    _lastPosition = _backend.position;
    _nowPlayingSent = false;
    _heard = item;
    _listened = Duration.zero;
    _playingSince = _running ? _clock.now() : null;
    await _applyGain(item);
    await _backend.setSpeed(_speed);
    await _syncWindowTail();
    _handOverTheNextSongs();
    _emitAll();
    _schedulePersist(immediate: true);
  }

  /// Moves the platform player. Returns when it has answered, when it reports a failure, or after [seekTimeout] (see there).
  Future<void> _seekPlayer(Duration position, {int? index}) async {
    // Where the player is put is where it comes from: the position it answers a move
    // with is no jump back from the end of the song, so it is never counted as the
    // platform player looping it (PB-22) - whichever arrives first, the event or the
    // end of this call. A real loop goes from the end to the start with no move asked.
    _lastPosition = position;
    final failed = _seekFailed = Completer<void>();
    try {
      await Future.any<void>([
        _backend.seek(position, index: index),
        failed.future,
      ]).timeout(seekTimeout, onTimeout: () {
        _trace(
            'the player did not answer a seek in ${seekTimeout.inSeconds} s');
      });
    } finally {
      if (identical(_seekFailed, failed)) _seekFailed = null;
    }
  }

  void _onBackendError(BackendError error) {
    final incoming = error.incomingUid;
    if (incoming != null) {
      _fire(() => _incomingFailed(incoming, error.message));
      return;
    }
    // Which load the error belongs to: the backend says it for an error of its own load. An error with no
    // attempt is the current load's, as before. (The abort of a replaced load never gets here: B-178.)
    final attempt = error.loadAttempt ?? _loadAttempt;
    // Whether anybody was meant to be hearing something when it failed, asked now, before anything is done about it: the player is playing,
    // or a load that is to play is under way and no pause has been asked for since.
    final wanted =
        _backend.state.playing || (_loadingToPlay > 0 && _opIntent == _intent);
    // A seek under way is never answered now: what waits for it goes on, and the failure is judged in its turn.
    final seeking = _seekFailed;
    if (seeking != null && !seeking.isCompleted) seeking.complete();
    _fire(() async {
      final item = _queue.current;
      if (item == null) return;
      if (_crossfading) {
        await _abortCrossfade('a failure during the fade');
      }
      // A load the engine has left behind is not the load that replaced it: its late failure spends no
      // retry, starts no third load and skips no good song (B-178).
      if (error.loadAttempt != null && error.loadAttempt != _loadAttempt) {
        Log.info('playback',
            'a late error of load ${error.loadAttempt} (now $_loadAttempt) is left alone: ${error.message}');
        return;
      }
      // The preload of the next song failed while this one plays fine: leave
      // this one alone; the failure shows again if playback ever gets there.
      final last = _lastIndex;
      if (error.index != null && last != null && error.index != last) {
        Log.warn('playback',
            'backend error for window slot ${error.index}: ${error.message}');
        return;
      }
      // One failure is reported by more than one path (the error event and
      // the exception of the load); count it once.
      if (_handledErrorAttempt == attempt) return;
      _handledErrorAttempt = attempt;
      Log.warn('playback', 'backend error for ${item.id}: ${error.message}');
      if (!wanted) {
        await _failedWhileQuiet();
        return;
      }
      // The platform player may already have hopped on to the next source by itself and be playing it, or hop in a moment, while the
      // network is being looked at (which can take seconds): hold it, so what is heard is never another song than the one shown (owner,
      // 2026-10-31: the next song plays under the title and cover of the previous one, "all covers"). A retry or a skip starts it again.
      final index = _backend.currentIndex;
      if (index != null && last != null && index != last) {
        await _pause('a failure: the platform player had already hopped on');
      }
      _judgingFailure = true;
      try {
        await _judgeFailure(item);
      } finally {
        _judgingFailure = false;
      }
    });
  }

  /// A failure while nothing was meant to sound (the person paused, a call, a paused Jam, the sleep timer): nothing is tried again, waited
  /// for, skipped or said, and above all nothing starts (B-152). The player is given up where it stood; Play loads the song anew, and is
  /// judged like any press.
  Future<void> _failedWhileQuiet() async {
    final at = _loaded ? _lastPosition : _here;
    _persistDebounce?.cancel();
    await _giveUp(
        'a failure while nothing was playing: Play loads the song again');
    _keepPlace(at);
    _lastPosition = at;
    _emitAll();
    await _persistNow();
  }

  /// Whether the engine is deciding what a failure means (it may look at the network for seconds): a hop of the platform player meanwhile
  /// is held at once ([_onBackendIndex]).
  bool _judgingFailure = false;

  Future<void> _judgeFailure(QueueItem item) async {
    if (!await _playable(item)) {
      // The network or the server is gone, the song is not broken: wait for it, never hop on to the next song. With a network it is the
      // server that is waited for, and asked again by itself (PB-F7; B-154).
      if (_reachability() == ServerReachability.serverAway) {
        await _pause('the server is away (a failure is judged)');
        _waitForServer(position: _lastPosition);
        return;
      }
      await _pause('no connection (a failure is judged)');
      _waitForConnection('Waiting for a connection.',
          isError: false, position: _lastPosition);
      return;
    }
    // The phone has a network. Before judging the song, look once at whether its server answers at all (the stream may have died
    // because the server restarted, or because the line changed): a server that does not answer is waited for, not hopped over.
    if (!await _serverAnswers() && !await _isLocal(item)) {
      await _pause('the server does not answer (a failure is judged)');
      _waitForServer(position: _lastPosition);
      return;
    }
    // Ask the server why before trying the same address again: a song it cannot find is not found the second time either, and the second
    // try costs a second look-up at YouTube (owner, 7 Nov 2026: "Lofi For Focus" spun, said it could not play, and kept spinning).
    final refusal = await _refusalFor(item);
    if (refusal != null && refusal.permanent) {
      _trace('the server will not play this song: ${refusal.message}');
      await _failed(item, why: refusal.message);
      return;
    }
    if (_retried.add(item.uid)) {
      // One quiet retry: the endpoint may have just switched networks, or
      // the platform player hit a transient start-up failure.
      await _loadCurrent(autoplay: true, position: _lastPosition);
      return;
    }
    await _failed(item);
  }

  /// What the server says about the stream of [item], when it is a stream that failed and the server can say.
  Future<SongRefusal?> _refusalFor(QueueItem item) async {
    final ask = _songRefusal;
    final spec = _currentSpec;
    if (ask == null || spec == null || spec.uid != item.uid || spec.isLocal) {
      return null;
    }
    try {
      return await ask(spec.uri)
          .timeout(const Duration(seconds: 12), onTimeout: () => null);
    } on Object catch (error) {
      Log.debug('playback',
          'asking the server why a song failed did not work: $error');
      return null;
    }
  }

  /// The song failed for good (or its retry did): say so, with the reason when there is one, and go on to the next song, or give up when there is
  /// none or several have failed in a row.
  Future<void> _failed(QueueItem item, {String? why}) async {
    _finishItem(); // what was heard of it counts, whatever comes next (B-165)
    _consecutiveFailures++;
    _notify(PlaybackNotice(
        why == null
            ? "Couldn't play ${item.title}"
            : "Couldn't play ${item.title}: $why",
        isError: true));
    if (_consecutiveFailures >= maxConsecutiveFailures || !_queue.skipNext()) {
      await _giveUp('too many failures, or the end of the queue');
      if (_consecutiveFailures >= maxConsecutiveFailures) {
        _notify(const PlaybackNotice(
            'Playback stopped: several tracks in a row failed. '
            'Check your connection.',
            isError: true));
      }
      _emitAll();
      return;
    }

    await _loadCurrent(autoplay: true);
  }

  /// The engine has given up on the current song: the platform player is stopped, what was loaded is forgotten, and Play starts a fresh try.
  /// A source that failed stays "loading" in the platform player for ever, and the snapshot reported it, so the Play button spun (and the lock
  /// screen and the notification with it) after the message "Couldn't play ..." (owner, 7 Nov 2026).
  Future<void> _giveUp(String why) async {
    await _abortCrossfade(why);
    await _pause(why);
    await _backend
        .stop()
        .timeout(const Duration(seconds: 2), onTimeout: () {})
        .onError((_, __) {});
    _window = const [];
    _loaded = false;
    _resumePosition = Duration.zero;
    PerfMonitor.instance.cancel('play.tap->playing');
    PerfMonitor.instance.cancel('play.audible');
  }

  /// The next songs of the queue (two, or one under Data saver: [_prepareAheadCount]) are handed to [_prepareAhead], each song once: when a song is loaded (the tap), when the queue changes (an
  /// album's next songs are queued one by one behind the first), and as a safety at every position tick once the music is moving (cheap: it looks
  /// at two entries). Nothing when the song repeats itself or the sleep timer ends the music after it (there is no next song to wait for).
  /// Owner, 7 Nov 2026: do not wait for the first song to be audible, a person skips (taps the 5th song while the 1st plays) and a little more asking
  /// is accepted; the server paces it.
  void _handOverTheNextSongs() {
    final hand = _prepareAhead;
    if (hand == null || _queue.current == null || !_loaded || _settling) return;
    if (_loopOne || _sleepAtEnd) return;
    final next = [
      for (final item in _queue.peekAhead(_prepareAheadCount()))
        if (!_handedOver.contains(item.uid)) item,
    ];
    if (next.isEmpty) return;
    if (_handedOver.length > 400) _handedOver.clear();
    _handedOver.addAll(next.map((i) => i.uid));
    _trace('hand the next ${next.length} song(s) to the server to prepare');
    unawaited(hand(next).onError<Object>((error, _) {
      Log.debug('playback', 'preparing the next songs failed: $error');
    }));
  }

  void _onPosition(Duration position) {
    // While the player still stands on another song than the current one (a Next has moved the queue, the new song is not there yet and
    // the old one may sound on), what it says is no place in the current song: nobody is told it, and nothing is saved or timed by it.
    if (_loaded && !_playerOnCurrent) return;
    // The song left behind by a Next says nothing about the one that is not loaded yet.
    if (!_loaded && _abandoned) return;
    final previous = _lastPosition;
    _lastPosition = position;
    // Repeat one is the platform player looping the source itself (LoopMode.one): no index change and no completed
    // state ever come, and the only sign is the position jumping from the end of the song back to its start. Each
    // repeat is a hearing of its own (PB-22): close the one before it (a play, once, if half was heard) and start
    // the next, so N repeats are N plays and never one with all of them added together.
    if (_loopOne && _loaded && _isRepeat(previous, position)) {
      final item = _queue.current;
      if (item != null) _repeatHeard(item);
    }
    // What the person waits for ends when the music is really moving: the position has passed 200 ms while the player plays (P1-06; the span
    // `play.tap->playing` ends earlier, when the player only says it plays).
    if (position > const Duration(milliseconds: 200) &&
        _backend.state.playing &&
        PerfMonitor.instance.isOpen('play.audible')) {
      PerfMonitor.instance.end('play.audible',
          detail: _audibleBySkip
              ? 'skip id=${_queue.current?.id}'
              : 'source=$_sourceKind id=${_queue.current?.id}');
      final timing = _timing;
      _timing = null;
      if (timing != null && !_audibleBySkip) {
        timing.done('start');
        PerfMonitor.instance.note(timing.line(_sourceKind));
      }
    }
    if (position > const Duration(milliseconds: 200) &&
        _backend.state.playing) {
      _handOverTheNextSongs();
    }
    if (_backend.state.playing &&
        !_crossfading &&
        !_crossfadeStarting &&
        _crossfadeSeconds > 0) {
      final duration = _backend.duration ?? _queue.current?.duration;
      if (duration != null &&
          duration - position <= Duration(seconds: _crossfadeSeconds) &&
          duration > position) {
        _fire(() => _maybeStartCrossfade(position));
      }
    }
    if (!_positions.isClosed) _positions.add(position);
    final last = _lastPersist;
    if (_backend.state.playing &&
        (last == null || _clock.now().difference(last) >= persistEvery)) {
      // Only the position: the queue has not changed (a change writes the
      // snapshot itself), and the snapshot of a long queue is not something
      // to rewrite every couple of seconds for hours.
      unawaited(_persistProgress());
    }
  }

  // ------------------------------------------------------------ bookkeeping

  static bool _isRunning(BackendState state) =>
      state.playing && state.processing == BackendProcessing.ready;

  /// Whether audio is running now: what the listening clock counts.
  bool get _running => _isRunning(_backend.state);

  /// Adds what has sounded up to now to the listen, and stands the clock still.
  void _stopListeningClock() {
    final since = _playingSince;
    if (since == null) return;
    _listened += _clock.now().difference(since);
    _playingSince = null;
  }

  /// Whether a position jump is the platform player looping one song ([_loopOne]) rather than a small
  /// correction or a seek elsewhere: it comes from the end of the song back to its start.
  bool _isRepeat(Duration previous, Duration now) {
    if (now >= previous) return false;
    if (now > const Duration(seconds: 2)) return false;
    final length = _backend.duration ?? _queue.current?.duration;
    return length == null
        ? previous >= const Duration(seconds: 30)
        : previous >= length - const Duration(seconds: 2);
  }

  /// One hearing of the same entry is over because the platform player looped it: close it (a play,
  /// once, if half was heard: PB-22) and start the next hearing at zero.
  void _repeatHeard(QueueItem item) {
    _finishItem();
    _heard = item;
    _playingSince = _running ? _clock.now() : null;
  }

  /// Closes the listening accounting of the entry that is ending.
  void _finishItem() {
    final item = _entryHeard();
    _heard = null;
    _stopListeningClock();
    final listened = _listened;
    _listened = Duration.zero;
    if (item == null || _recorder == null) return;
    final length = item.duration;
    final threshold = length == null
        ? const Duration(seconds: 30)
        : Duration(
            milliseconds:
                min(length.inMilliseconds ~/ 2, 240000).clamp(30000, 1 << 30),
          );
    if (listened >= threshold) {
      unawaited(_safePlayed(item, listened));
    }
  }

  /// The entry whose listening is being counted: as the queue has it now (it may have been given another id meanwhile), or as it was when the
  /// queue no longer holds it (it was removed). Nothing heard yet: the current one.
  QueueItem? _entryHeard() {
    final heard = _heard;
    if (heard == null) return _queue.current;
    for (final entry in _queue.items) {
      if (entry.uid == heard.uid) return entry;
    }
    return heard;
  }

  Future<void> _safeNowPlaying(QueueItem item) async {
    try {
      await _recorder?.nowPlaying(item);
    } on Object catch (error) {
      Log.warn('playback', 'nowPlaying failed', error);
    }
  }

  Future<void> _safePlayed(QueueItem item, Duration listened) async {
    try {
      await _recorder?.played(item, listened: listened, source: _sourceName);
    } on Object catch (error) {
      Log.warn('playback', 'recordPlay failed', error);
    }
  }

  Future<void> _applyGain(QueueItem item) async {
    final plan = _planGain(item);
    _gainVolume = plan.volume;
    await _backend.setVolume(plan.volume);
    await _effects?.setLoudnessBoost(plan.boostDb);
  }

  GainPlan _planGain(QueueItem item) {
    final s = _replayGain();
    return planReplayGain(
      mode: s.mode,
      trackGain: item.rgTrackGain,
      albumGain: item.rgAlbumGain,
      trackPeak: item.rgTrackPeak,
      albumPeak: item.rgAlbumPeak,
      preampDb: s.preampDb,
      untaggedDb: s.untaggedDb,
      maxBoostDb: s.allowBoost ? 9 : 0,
    );
  }

  void _notify(PlaybackNotice notice) {
    if (!_notices.isClosed) _notices.add(notice);
  }

  // -------------------------------------------------------------- emitting

  PlaybackSnapshot _build() {
    final item = _queue.current;
    final state = _backend.state;
    final duration = _backend.duration ?? item?.duration ?? Duration.zero;
    return PlaybackSnapshot(
      track: item == null
          ? null
          : NowPlayingTrack(
              id: item.id,
              title: item.title,
              artist: item.artist,
              album: item.album,
              albumId: item.albumId,
              artistId: item.artistId,
              catalogueArtistId: item.catalogueArtistId,
              coverArt: item.coverArt,
              duration: item.duration,
              suffix: item.suffix,
              bitRate: item.bitRate,
              imageUrl: item.imageUrl,
              videoId: item.videoId,
            ),
      isPlaying:
          state.playing && state.processing != BackendProcessing.completed,
      // While a wait runs, what the platform player still says it is loading is stale: the engine
      // gave that load up and holds nothing (`_loaded` is false). Left in, it kept the lock screen,
      // the notification and the mini player spinning through the whole wait (walk of PR B,
      // 23 Dec 2026), and the press of a headset key read as one still on its way. A press that is
      // really pending keeps its own "loading".
      isLoading: _tapsPending > 0 ||
          (_waitingSince == null &&
              (state.processing == BackendProcessing.loading ||
                  state.processing == BackendProcessing.buffering)),
      isAudible: _running,
      isStartPressed: _pressUnderWay,
      position: _here,
      duration: duration,
      queueIndex: _queue.cursor,
      queueLength: _queue.length,
      shuffle: _queue.shuffle,
      repeat: switch (_queue.repeat) {
        QueueRepeat.off => RepeatKind.off,
        QueueRepeat.all => RepeatKind.all,
        QueueRepeat.one => RepeatKind.one,
      },
      hasNext: _queue.hasNext,
      // "Previous" always does something: restart or go back.
      hasPrevious: item != null,
      sourceName: _sourceName,
      sourceId: _sourceId,
    );
  }

  void _emitSnapshot() {
    if (_disposed) return;
    final next = _build();
    if (next == _last) return;
    _last = next;
    if (!_snapshots.isClosed) _snapshots.add(next);
  }

  void _emitAll() {
    _emitSnapshot();
    if (_disposed) return;
    final q = QueueSnapshot(items: _queue.ordered, currentIndex: _queue.cursor);
    if (q != _lastQueue) {
      _lastQueue = q;
      if (!_queueChanges.isClosed) _queueChanges.add(q);
    }
  }

  // ------------------------------------------------------------ persistence

  void _schedulePersist({bool immediate = false}) {
    if (_disposed) return;
    _persistDebounce?.cancel();
    if (immediate) {
      unawaited(_persistNow());
      return;
    }
    _persistDebounce =
        Timer(const Duration(seconds: 2), () => unawaited(_persistNow()));
  }

  Future<void> _persistNow() async {
    // A Jam has the player: never save its song or place as the person's. What was
    // theirs before the Jam stays in the store and comes back after a kill (P4-02 R2).
    if (_sourceId == 'jam') return;
    _lastPersist = _clock.now();
    if (_queue.isEmpty) {
      await _store.clear();
      return;
    }
    final position = _here;
    try {
      await _store.save(PersistedPlayback(
        queue: _queue.toJson(),
        positionMs: position.inMilliseconds,
        sourceName: _sourceName,
        sourceId: _sourceId,
      ));
    } on Object catch (error) {
      Log.warn('playback', 'could not save queue', error);
    }
    // The progress record must never be older than the snapshot just written
    // (a restore prefers it): refresh it with the same position.
    await _persistProgress();
  }

  /// Writes where the current song has got to, and only that (see
  /// [PlaybackProgress]): on every seek, with every snapshot, and every
  /// [persistEvery] while playing.
  Future<void> _persistProgress() async {
    // The Jam's place is not the person's, even when it is the same song (P4-02 R2).
    if (_sourceId == 'jam') return;
    _lastPersist = _clock.now();
    final current = _queue.current;
    if (current == null) return;
    final position = _here;
    try {
      await _store.saveProgress(PlaybackProgress(
          itemId: current.id, positionMs: position.inMilliseconds));
    } on Object catch (error) {
      Log.warn('playback', 'could not save position', error);
    }
  }

  @visibleForTesting
  List<int> get debugWindow => List.unmodifiable(_window);

  @visibleForTesting
  QueueModel get debugQueue => _queue;
}

/// What the player held when a person pressed a Play that is asked about first (P2-09 rule 10b).
class _Press {
  _Press(this.intent, this.generation, this.uid, this.at, this.uids);

  final int intent;
  final int generation;
  final int uid;
  final Duration at;
  final List<int> uids;
}
