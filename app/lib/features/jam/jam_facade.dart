import 'dart:async';

import '../../data/db/app_database.dart';
import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import 'jam_songs.dart';

/// What the Jam-aware player needs of the Jam (the app's controller provides it; tests use a fake).
abstract interface class JamLink {
  /// THIS device is in a Jam.
  bool get inJam;

  /// This phone is one of the ones that make the sound.
  bool get iSound;

  /// This phone is still getting the song the Jam is on; the player shows loading, not the old song.
  bool get loading;
  JamSnapshot? get jam;

  /// The id this phone's player has for the Jam's song [songRef]: the ref itself, unless the server has merged it into another song.
  String playerIdOf(String songRef);

  /// Fires whenever the Jam, or whether there is one, changes.
  Stream<void> get changes;

  /// Where the current song is right now, by the server's clock.
  int positionNowMs();

  /// This phone stays silent although the Jam plays (headphones were unplugged, a sleep timer fired).
  bool get pausedHere;

  /// This phone plays the Jam again.
  Future<void> resumeHere();

  /// Sends a press; `true` when the server took it.
  Future<bool> send(JamCommand command);

  /// The server's ids of songs to add; `null` when it cannot be asked.
  Future<List<String>?> refsFor(List<JamWanted> wanted);

  /// Tells the person something (a snackbar).
  void say(String message);
}

/// The person's player. Outside a Jam it is the ordinary player, untouched. In
/// a Jam it **is the Jam's**: the mini-player, the full player and the queue show
/// the shared queue and every button goes to the Jam; a song played from an
/// album, a playlist or a search plays in the Jam (right after the current
/// song, now) instead of starting a second, private player that disagrees
/// with it. The phone that makes the sound plays what the Jam says through the
/// real player ([engine]), driven by the Jam speaker, not by this class.
///
/// docs/39 F4, F5, F6: the first test on real phones, where a separate Jam
/// screen showed one song while the phone played another, and the Jam's song
/// cut in on what a person was listening to.
class JamPlaybackFacade implements PlaybackFacade {
  JamPlaybackFacade({required PlaybackFacade engine, required JamLink link})
      : _engine = engine,
        _link = link {
    _subscriptions
      ..add(_engine.snapshots.listen((_) => _emitSnapshot()))
      ..add(_engine.queueStream.listen((_) {
        if (!_jam) _queues.add(_engine.queue);
      }))
      ..add(_link.changes.listen((_) {
        _emitSnapshot();
        _queues.add(queue);
        _syncClock();
      }))
      ..add(_engine.positionStream.listen((p) {
        if (!_jam) _positions.add(p);
      }));
  }

  final PlaybackFacade _engine;
  final JamLink _link;
  final List<StreamSubscription<Object?>> _subscriptions = [];
  final _snapshots = StreamController<PlaybackSnapshot>.broadcast();
  final _queues = StreamController<QueueSnapshot>.broadcast();
  final _positions = StreamController<Duration>.broadcast();
  Timer? _clock;

  bool get _jam => _link.inJam && _link.jam != null;

  Future<void> dispose() async {
    _clock?.cancel();
    for (final s in _subscriptions) {
      await s.cancel();
    }
    await _snapshots.close();
    await _queues.close();
    await _positions.close();
  }

  // ------------------------------------------------------------- what is on

  @override
  PlaybackSnapshot get snapshot => _jam ? _jamSnapshot() : _engine.snapshot;

  @override
  Stream<PlaybackSnapshot> get snapshots => _snapshots.stream;

  void _emitSnapshot() {
    if (!_snapshots.isClosed) _snapshots.add(snapshot);
  }

  /// While a Jam plays, the position comes from the Jam's clock (every phone
  /// shows the same); the rest of the time from the real player.
  void _syncClock() {
    final running = _jam && (_link.jam?.playing ?? false);
    if (running && _clock == null) {
      _clock = Timer.periodic(const Duration(milliseconds: 250), (_) {
        if (_jam) {
          _positions.add(Duration(milliseconds: _link.positionNowMs()));
        }
      });
    } else if (!running) {
      _clock?.cancel();
      _clock = null;
      if (_jam) {
        _positions.add(Duration(milliseconds: _link.positionNowMs()));
      }
    }
  }

  @override
  Stream<Duration> get positionStream => _positions.stream;

  @override
  Stream<PlaybackStateChange> get stateChanges => _engine.stateChanges;

  PlaybackSnapshot _jamSnapshot() {
    final jam = _link.jam!;
    final entry = jam.current;
    const label = 'Jam';
    if (entry == null) {
      return const PlaybackSnapshot(sourceName: label, sourceId: 'jam');
    }
    // A phone that sounds knows the real song (its own row, its cover); the others show what the Jam says.
    final engine = _engine.snapshot;
    final mine = _link.iSound && engine.track?.id == _link.playerIdOf(entry.ref)
        ? engine.track
        : null;
    final length = entry.song.durationMs == null
        ? null
        : Duration(milliseconds: entry.song.durationMs!);
    return PlaybackSnapshot(
      track: mine ??
          NowPlayingTrack(
            id: entry.ref,
            title: entry.song.title,
            artist: entry.song.artist,
            album: entry.song.album,
            duration: length,
          ),
      isPlaying: jam.playing && !(_link.iSound && _link.pausedHere),
      isLoading: _link.iSound && (engine.isLoading || _link.loading),
      position: Duration(milliseconds: _link.positionNowMs()),
      // The real length only when the real player has THIS song.
      duration: mine != null && engine.duration > Duration.zero
          ? engine.duration
          : length ?? Duration.zero,
      queueIndex: jam.index,
      queueLength: jam.queue.length,
      repeat: switch (jam.repeat) {
        JamRepeat.off => RepeatKind.off,
        JamRepeat.all => RepeatKind.all,
        JamRepeat.one => RepeatKind.one,
      },
      hasNext: jam.index + 1 < jam.queue.length || jam.repeat == JamRepeat.all,
      hasPrevious: jam.index > 0,
      sourceName: label,
      sourceId: 'jam',
    );
  }

  // ------------------------------------------------------------- transport

  Future<void> _send(JamCommand command) async {
    await _link.send(command);
  }

  /// A command about the song that is on (the server ignores one about a song that is not on any more).
  Future<void> _onCurrent(JamCommand Function(int entry) command) {
    final entry = _link.jam?.current?.entry;
    return entry == null ? Future<void>.value() : _send(command(entry));
  }

  bool get _silentHere => _link.iSound && _link.pausedHere;

  /// Play on a phone that stayed silent brings this phone back (from the lock screen too); the Jam is only told when it is paused.
  Future<void> _playHereAgain() async {
    await _link.resumeHere();
    if (!(_link.jam?.playing ?? true)) await _send(JamCommand.play());
  }

  @override
  Future<void> play() {
    if (!_jam) return _engine.play();
    return _silentHere ? _playHereAgain() : _send(JamCommand.play());
  }

  @override
  Future<void> pause() => _jam ? _send(JamCommand.pause()) : _engine.pause();

  @override
  Future<void> togglePlayPause() {
    if (!_jam) return _engine.togglePlayPause();
    if (_silentHere) return _playHereAgain();
    return _send(_link.jam!.playing ? JamCommand.pause() : JamCommand.play());
  }

  @override
  Future<void> seek(Duration position) => _jam
      ? _onCurrent((entry) =>
          JamCommand.seek(entry, position.inMilliseconds.clamp(0, 86400000)))
      : _engine.seek(position);

  @override
  Future<void> skipNext() =>
      _jam ? _onCurrent(JamCommand.next) : _engine.skipNext();

  @override
  Future<void> skipPrevious() =>
      _jam ? _onCurrent(JamCommand.previous) : _engine.skipPrevious();

  @override
  void toggleShuffle() {
    if (!_jam) return _engine.toggleShuffle();
    _link.say('Shuffle is not available in a Jam yet.');
  }

  @override
  void cycleRepeat() {
    if (!_jam) return _engine.cycleRepeat();
    final next = switch (_link.jam!.repeat) {
      JamRepeat.off => JamRepeat.all,
      JamRepeat.all => JamRepeat.one,
      JamRepeat.one => JamRepeat.off,
    };
    unawaited(_send(JamCommand.repeat(next)));
  }

  @override
  void setRepeat(RepeatKind kind) {
    if (!_jam) return _engine.setRepeat(kind);
    unawaited(_send(JamCommand.repeat(switch (kind) {
      RepeatKind.off => JamRepeat.off,
      RepeatKind.all => JamRepeat.all,
      RepeatKind.one => JamRepeat.one,
    })));
  }

  // -------------------------------------------------- songs played from anywhere

  /// False when the Jam did not take it; why has been said by then.
  Future<bool> _add(JamWanted wanted, String at, {bool? queued}) async {
    final refs = await _link.refsFor([wanted]);
    if (refs == null || refs.isEmpty) {
      _link.say('Could not add that song just now. Try again.');
      return false;
    }
    return _link.send(JamCommand.add(refs.first, at, queued: queued));
  }

  @override
  Future<void> playTracks(
    List<TrackRow> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
    bool shuffle = false,
    bool skipUnavailable = false,
  }) {
    if (!_jam) {
      return _engine.playTracks(tracks,
          startIndex: startIndex,
          sourceName: sourceName,
          sourceId: sourceId,
          shuffle: shuffle,
          skipUnavailable: skipUnavailable);
    }
    if (tracks.isEmpty) return Future<void>.value();
    // The song that was tapped plays now, in the Jam. The rest of the album is not queued for everybody: that is a decision for whoever
    // adds songs.
    return _add(
        wantedRow(tracks[startIndex.clamp(0, tracks.length - 1)]), 'now');
  }

  @override
  Future<void> restorePausedQueue(List<QueueItem> items,
          {required int currentIndex,
          required Duration position,
          required bool shuffle,
          required RepeatKind repeat,
          String? context,
          String? sourceName}) =>
      _engine.restorePausedQueue(items,
          currentIndex: currentIndex,
          position: position,
          shuffle: shuffle,
          repeat: repeat,
          context: context,
          sourceName: sourceName);

  @override
  Future<void> setPausedPosition(Duration position) =>
      _engine.setPausedPosition(position);
  @override
  set placeElsewhere(PlaceElsewhere? place) => _engine.placeElsewhere = place;
  @override
  set askBeforePlay(AskBeforePlay? ask) => _engine.askBeforePlay = ask;
  @override
  set askBeforeTryingAgain(AskBeforeTryingAgain? ask) =>
      _engine.askBeforeTryingAgain = ask;
  @override
  bool get startOnItsWay => _engine.startOnItsWay;
  @override
  Future<void> loadPaused() => _engine.loadPaused();
  @override
  Future<void> yieldPlayback() => _engine.yieldPlayback();

  @override
  Future<void> playStreamed(
    List<StreamedTrack> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
  }) {
    if (!_jam) {
      return _engine.playStreamed(tracks,
          startIndex: startIndex, sourceName: sourceName, sourceId: sourceId);
    }
    if (tracks.isEmpty) return Future<void>.value();
    return _add(
        wantedStreamed(tracks[startIndex.clamp(0, tracks.length - 1)]), 'now');
  }

  @override
  Future<bool> addToQueue(TrackRow track) => _jam
      ? _add(wantedRow(track), 'end', queued: true)
      : _engine.addToQueue(track);

  @override
  Future<bool> playNext(TrackRow track) =>
      _jam ? _add(wantedRow(track), 'next') : _engine.playNext(track);

  @override
  Future<void> appendToSource(TrackRow track) => _jam
      ? _add(wantedRow(track), 'end', queued: false)
      : _engine.appendToSource(track);

  @override
  Future<void> addStreamToQueue(StreamedTrack track) => _jam
      ? _add(wantedStreamed(track), 'end', queued: false)
      : _engine.addStreamToQueue(track);

  // ---------------------------------------------------------------- queue

  @override
  QueueSnapshot get queue {
    if (!_jam) return _engine.queue;
    final jam = _link.jam!;
    return QueueSnapshot(
      items: [
        for (final e in jam.queue)
          QueueItem.streamed(
            uid: e.entry,
            id: e.ref,
            title: e.song.title,
            // These are the Jam's places, not the player's own list.
            uri: Uri.parse('jam:${e.entry}'),
            artist: e.song.artist,
            album: e.song.album,
            durationSec:
                e.song.durationMs == null ? null : e.song.durationMs! ~/ 1000,
          ),
      ],
      currentIndex: jam.queue.isEmpty ? -1 : jam.index,
    );
  }

  @override
  Stream<QueueSnapshot> get queueStream => _queues.stream;

  int? _entryAt(int index) {
    final queue = _link.jam?.queue;
    if (queue == null || index < 0 || index >= queue.length) return null;
    return queue[index].entry;
  }

  @override
  Future<void> jumpToQueueIndex(int index) {
    if (!_jam) return _engine.jumpToQueueIndex(index);
    final entry = _entryAt(index);
    return entry == null ? Future<void>.value() : _send(JamCommand.jump(entry));
  }

  @override
  Future<void> removeFromQueue(int index) {
    if (!_jam) return _engine.removeFromQueue(index);
    final entry = _entryAt(index);
    return entry == null
        ? Future<void>.value()
        : _send(JamCommand.remove(entry));
  }

  @override
  Future<void> moveInQueue(int from, int to) {
    if (!_jam) return _engine.moveInQueue(from, to);
    final entry = _entryAt(from);
    if (entry == null) return Future<void>.value();
    final others = [
      for (final e in _link.jam!.queue)
        if (e.entry != entry) e.entry
    ];
    final at = to.clamp(0, others.length);
    return _send(JamCommand.move(entry, at == 0 ? null : others[at - 1]));
  }

  @override
  Future<void> clearUpNext() async {
    if (!_jam) return _engine.clearUpNext();
    await _onCurrent(JamCommand.clearAfter);
  }

  // --------------------------------- the real player's own business (the speaker)

  @override
  Future<void> stopAndClear() => _engine.stopAndClear();

  @override
  SleepTimerStatus get sleepTimer => _engine.sleepTimer;

  @override
  Stream<SleepTimerStatus> get sleepTimerStream => _engine.sleepTimerStream;

  @override
  Future<void> setSleepTimer(Duration? duration) =>
      _engine.setSleepTimer(duration);

  @override
  Future<void> setSleepAtEndOfTrack(bool enabled) =>
      _engine.setSleepAtEndOfTrack(enabled);

  @override
  double get speed => _engine.speed;

  @override
  Future<void> setSpeed(double speed) {
    if (!_jam) return _engine.setSpeed(speed);
    _link.say('In a Jam the speed keeps everybody in step.');
    return Future<void>.value();
  }

  @override
  Stream<PlaybackNotice> get notices => _engine.notices;
}
