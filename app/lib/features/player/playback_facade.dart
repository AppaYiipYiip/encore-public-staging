import 'package:flutter/foundation.dart';

import '../../data/db/app_database.dart';
import '../../domain/album_names.dart';
import '../../playback/queue_model.dart';

/// What the UI needs to know about the playing track (a thin view; the engine
/// keeps its own richer model).
@immutable
class NowPlayingTrack {
  const NowPlayingTrack({
    required this.id,
    required this.title,
    this.artist,
    this.album,
    this.albumId,
    this.artistId,
    this.catalogueArtistId,
    this.coverArt,
    this.duration,
    this.suffix,
    this.bitRate,
    this.imageUrl,
    this.videoId,
  });

  factory NowPlayingTrack.fromRow(TrackRow t) => NowPlayingTrack(
        id: t.id,
        title: t.title,
        artist: t.artist,
        album: realAlbumName(t.album),
        albumId: t.albumId,
        artistId: t.artistId,
        coverArt: t.coverArt,
        duration:
            t.durationSec == null ? null : Duration(seconds: t.durationSec!),
        suffix: t.suffix,
        bitRate: t.bitRate,
      );

  final String id;
  final String title;
  final String? artist;
  final String? album;
  final String? albumId;
  final String? artistId;

  /// The catalogue's id of the artist, for a song that is not in the library
  /// (a song the service plays): the artist page to open.
  final String? catalogueArtistId;
  final String? coverArt;
  final Duration? duration;
  final String? suffix;
  final int? bitRate;

  /// Direct artwork URL (catalogue items without a server cover id).
  final String? imageUrl;

  /// The YouTube video of a streamed song, when the app knows it (see `QueueItem.videoId`): what the Share button links to.
  final String? videoId;

  @override
  bool operator ==(Object other) => other is NowPlayingTrack && other.id == id;

  @override
  int get hashCode => id.hashCode;
}

enum RepeatKind { off, all, one }

/// A deliberate player action whose position must leave this phone promptly.
/// Position ticks are intentionally not events: they would spend data and
/// battery for no user-visible change.
enum PlaybackStateChange {
  seeked,

  /// The person asked for sound: Play, a song or a list, Next, Previous, a row of
  /// the queue, from any button (the notification and a headset too). Never sent
  /// when the player starts by itself (after a phone call, when the server is
  /// back, at the end of a song): a start the person made takes the music from
  /// their other devices, an automatic one must not (P2-09).
  startedByPerson,

  /// The same, for a Play that was asked about before it sounded ([AskBeforePlay]): whoever was asked noted the person's start then.
  startedAfterAsking,
}

/// A whole song streamed from the catalogue (the server finds it and plays it), queued without being in the library yet.
/// There is no 30-second clip anywhere in the app (D-64): every item that plays is the full song.
@immutable
class StreamedTrack {
  const StreamedTrack({
    required this.id,
    required this.title,
    required this.uri,
    this.artist,
    this.catalogueArtistId,
    this.album,
    this.imageUrl,
    this.duration,
    this.videoId,
  });

  final String id;
  final String title;
  final Uri uri;
  final String? artist;

  /// The catalogue's id of [artist] (see [NowPlayingTrack.catalogueArtistId]).
  final String? catalogueArtistId;
  final String? album;
  final String? imageUrl;
  final Duration? duration;

  /// The YouTube video this song is, when the app knows it.
  final String? videoId;
}

@immutable
class PlaybackSnapshot {
  const PlaybackSnapshot({
    this.track,
    this.isPlaying = false,
    this.isLoading = false,
    this.position = Duration.zero,
    this.duration = Duration.zero,
    this.queueIndex = -1,
    this.queueLength = 0,
    this.shuffle = false,
    this.repeat = RepeatKind.off,
    this.hasNext = false,
    this.hasPrevious = false,
    this.sourceName,
    this.sourceId,
    bool? isAudible,
    this.isStartPressed = false,
  }) : _audible = isAudible;

  static const PlaybackSnapshot idle = PlaybackSnapshot();

  final bool? _audible;

  /// Whether audio is running now (the platform player playing and ready, what the listening clock counts). [isPlaying] is also true
  /// while it only means to: a player that is loading, or one that never got its song.
  bool get isAudible => _audible ?? (isPlaying && !isLoading);

  final NowPlayingTrack? track;
  final bool isPlaying;
  final bool isLoading;
  final Duration position;
  final Duration duration;
  final int queueIndex;
  final int queueLength;
  final bool shuffle;
  final RepeatKind repeat;
  final bool hasNext;
  final bool hasPrevious;

  /// "Playing from ..." label.
  final String? sourceName;

  /// Stable id of the collection being played (`playlist:ID`, `album:ID`...),
  /// so a page can tell whether *it* is what is playing.
  final String? sourceId;

  bool get hasTrack => track != null;

  /// A person's press is on its way to music and has not been given up (P2-09 rule 10d, B-177). Read by the media session only: the
  /// app's own buttons read [isPlaying] and [isLoading].
  final bool isStartPressed;

  /// The same state at another [position].
  PlaybackSnapshot atPosition(Duration position) => PlaybackSnapshot(
        track: track,
        isPlaying: isPlaying,
        isLoading: isLoading,
        position: position,
        duration: duration,
        queueIndex: queueIndex,
        queueLength: queueLength,
        shuffle: shuffle,
        repeat: repeat,
        hasNext: hasNext,
        hasPrevious: hasPrevious,
        sourceName: sourceName,
        sourceId: sourceId,
        isAudible: _audible,
        isStartPressed: isStartPressed,
      );

  @override
  bool operator ==(Object other) =>
      other is PlaybackSnapshot &&
      other.track == track &&
      other.isPlaying == isPlaying &&
      other.isLoading == isLoading &&
      other.isAudible == isAudible &&
      other.duration == duration &&
      other.queueIndex == queueIndex &&
      other.queueLength == queueLength &&
      other.shuffle == shuffle &&
      other.repeat == repeat &&
      other.hasNext == hasNext &&
      other.hasPrevious == hasPrevious &&
      other.sourceName == sourceName &&
      other.sourceId == sourceId &&
      other.isStartPressed == isStartPressed;

  @override
  int get hashCode => Object.hash(
      track,
      isPlaying,
      isLoading,
      isAudible,
      duration,
      queueIndex,
      queueLength,
      shuffle,
      repeat,
      hasNext,
      hasPrevious,
      sourceName,
      sourceId,
      isStartPressed);
}

/// The queue as the UI shows it (play order, including what already played).
@immutable
class QueueSnapshot {
  const QueueSnapshot({this.items = const [], this.currentIndex = -1});

  static const QueueSnapshot empty = QueueSnapshot();

  final List<QueueItem> items;
  final int currentIndex;

  List<QueueItem> get upNext => currentIndex < 0 || currentIndex >= items.length
      ? const []
      : items.sublist(currentIndex + 1);

  @override
  bool operator ==(Object other) =>
      other is QueueSnapshot &&
      other.currentIndex == currentIndex &&
      listEquals(other.items, items);

  @override
  int get hashCode => Object.hash(currentIndex, Object.hashAll(items));
}

enum SleepTimerMode { off, countdown, endOfTrack }

@immutable
class SleepTimerStatus {
  const SleepTimerStatus(
      {this.mode = SleepTimerMode.off, this.remaining = Duration.zero});

  static const SleepTimerStatus off = SleepTimerStatus();

  final SleepTimerMode mode;
  final Duration remaining;

  @override
  bool operator ==(Object other) =>
      other is SleepTimerStatus &&
      other.mode == mode &&
      other.remaining == remaining;

  @override
  int get hashCode => Object.hash(mode, remaining);
}

/// Something the user should be told about (shown as a snackbar).
@immutable
class PlaybackNotice {
  const PlaybackNotice(this.message, {this.isError = false});

  final String message;
  final bool isError;
}

/// Where the song [songId], held quiet by this player at [here], has got to on the person's other device where it is playing now
/// (P2-09 rule 10a). Null: play it from [here].
typedef PlaceElsewhere = Duration? Function(String songId, Duration here);

/// What a person's Play goes on with, found on the server (P2-09 rule 10b): the place and, when this player holds another song or
/// another list, that list.
@immutable
class FoundListening {
  const FoundListening(
    this.position, {
    this.list,
    this.index = 0,
    this.shuffle = false,
    this.repeat = RepeatKind.off,
    this.context,
  });

  final Duration position;

  /// Null: the player holds the right song and list already, only the place is new. [index] and the rest belong to a [list].
  final List<QueueItem>? list;
  final int index;
  final bool shuffle;
  final RepeatKind repeat;
  final String? context;
}

/// What a start the player wants to make by itself, after a wait, is told (P2-09 rule 10c).
enum TryAgainAnswer {
  /// Go on.
  go,

  /// Nobody could say who has the music: keep waiting and ask again.
  notYet,

  /// Another device has had the music since: nothing sounds, and the wait is over.
  over,
}

@immutable
class TryAgain {
  /// Go on: from [found] when the listening has moved on elsewhere, else from what the player holds.
  const TryAgain.go([this.found]) : answer = TryAgainAnswer.go;
  const TryAgain.notYet()
      : answer = TryAgainAnswer.notYet,
        found = null;
  const TryAgain.over()
      : answer = TryAgainAnswer.over,
        found = null;

  final TryAgainAnswer answer;
  final FoundListening? found;
}

/// Asked before the player makes by itself a start it had to wait with: the song [songId], held at [here].
typedef AskBeforeTryingAgain = Future<TryAgain> Function(
    String songId, Duration here);

/// Asked on a person's [PlaybackFacade.play] while nothing sounds here, before it does (P2-09 rule 10b). Null: there is nobody to ask,
/// play at once. Otherwise the player waits for the answer, which never fails and is bounded by whoever gives it; null in it: play what
/// is here.
typedef AskBeforePlay = Future<FoundListening?>? Function(
    String songId, Duration here);

/// The UI's only dependency on the playback engine (ADR-012). The legacy
/// `PlayerProvider` implements it today; the engine can be refactored behind
/// this seam without touching screens.
abstract interface class PlaybackFacade {
  /// Current state; changes are announced on [snapshots]. Position updates are
  /// *not* part of [snapshots] (they would rebuild everything 4x/second) -
  /// use [positionStream] for scrubbers.
  PlaybackSnapshot get snapshot;
  Stream<PlaybackSnapshot> get snapshots;
  Stream<Duration> get positionStream;

  /// Actions that need a playback-state sync even though the normal snapshot
  /// deliberately omits high-frequency position changes.
  Stream<PlaybackStateChange> get stateChanges;

  Future<void> playTracks(
    List<TrackRow> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
    bool shuffle = false,

    /// Play and Shuffle on a list: without a connection, songs that are not downloaded are passed over. A tapped row asks for its song.
    bool skipUnavailable = false,
  });

  /// Replaces the queue from another device without loading audio. The next
  /// [play] is the first action that resolves or downloads any music.
  /// [sourceName] and [context] are what the player says it is playing from.
  Future<void> restorePausedQueue(
    List<QueueItem> items, {
    required int currentIndex,
    required Duration position,
    required bool shuffle,
    required RepeatKind repeat,
    String? context,
    String? sourceName,
  });

  /// Moves an already-paused queue to a remote resume position without
  /// stopping it, replacing its queue, or announcing a person's seek.
  Future<void> setPausedPosition(Duration position);

  /// Asked on a person's [play] while nothing sounds here, so that every Play (a button, the notification, a headset) goes on where
  /// the music is when it is going on on another of the person's devices.
  set placeElsewhere(PlaceElsewhere? place);

  /// Who is asked before a person's Play sounds on this quiet player, when what it last heard of the other devices may be old.
  set askBeforePlay(AskBeforePlay? ask);

  /// Who is asked before the player makes by itself a start it had to wait with (the network or the server back, a Next whose song has
  /// arrived after the music ran out).
  set askBeforeTryingAgain(AskBeforeTryingAgain? ask);

  /// Whether a start is still on its way to sound: loading, buffering, or waiting for the network, the server or the song. False once it
  /// was paused, given up or replaced.
  bool get startOnItsWay;

  /// Loads the current song into the platform player without playing it, when it is not loaded: the next [play] is then only a start (a
  /// Jam's song chosen while the Jam is paused, B-150). Never makes sound.
  Future<void> loadPaused();

  /// Another device has taken the one-device lease (P2-09): stop sounding, keep
  /// the place, and let only a new start make sound again. A pause is not
  /// enough: a player that a phone call paused starts again at the call's end,
  /// and pausing it once more does nothing (B-142).
  Future<void> yieldPlayback();

  Future<void> togglePlayPause();
  Future<void> play();
  Future<void> pause();
  Future<void> seek(Duration position);
  Future<void> skipNext();
  Future<void> skipPrevious();
  void toggleShuffle();
  void cycleRepeat();

  /// Sets the repeat mode directly (the car and the lock screen ask for a
  /// mode, not for "the next one").
  void setRepeat(RepeatKind kind);

  /// "Add to queue": plays after the current song and after what was queued before, ahead of the rest of the list. False when
  /// the song was not queued.
  Future<bool> addToQueue(TrackRow track);

  /// "Play next": right after the current song. False when the song was not queued.
  Future<bool> playNext(TrackRow track);

  /// The next song of a list that is arriving one by one: at the list's end. Not for a song the person adds.
  Future<void> appendToSource(TrackRow track);

  /// Plays a run of songs streamed from the catalogue one after the other, starting at
  /// [startIndex] (an album or an artist's top songs).
  Future<void> playStreamed(
    List<StreamedTrack> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
  });

  /// Adds a song that has a stream address but no library row (a song just
  /// fetched by the instant-play service) to the end of the queue.
  Future<void> addStreamToQueue(StreamedTrack track);

  // ---- queue ------------------------------------------------------------

  QueueSnapshot get queue;
  Stream<QueueSnapshot> get queueStream;
  Future<void> jumpToQueueIndex(int index);
  Future<void> removeFromQueue(int index);
  Future<void> moveInQueue(int from, int to);
  Future<void> clearUpNext();

  /// Stops playback and empties the queue, also the saved copy (signing out:
  /// nothing of the old account may be waiting to resume).
  Future<void> stopAndClear();

  // ---- sleep timer / speed / notices -----------------------------------

  SleepTimerStatus get sleepTimer;
  Stream<SleepTimerStatus> get sleepTimerStream;

  /// Counts down [duration] then fades out and pauses; `null` cancels.
  Future<void> setSleepTimer(Duration? duration);

  /// Pauses when the current track ends.
  Future<void> setSleepAtEndOfTrack(bool enabled);

  double get speed;
  Future<void> setSpeed(double speed);

  Stream<PlaybackNotice> get notices;
}

/// Used in previews/tests and before the engine is attached.
class NoopPlaybackFacade implements PlaybackFacade {
  @override
  PlaybackSnapshot get snapshot => PlaybackSnapshot.idle;
  @override
  Stream<PlaybackSnapshot> get snapshots => const Stream.empty();
  @override
  Stream<Duration> get positionStream => const Stream.empty();
  @override
  Stream<PlaybackStateChange> get stateChanges => const Stream.empty();
  @override
  Future<void> playTracks(List<TrackRow> tracks,
      {int startIndex = 0,
      String? sourceName,
      String? sourceId,
      bool shuffle = false,
      bool skipUnavailable = false}) async {}
  @override
  Future<void> restorePausedQueue(List<QueueItem> items,
      {required int currentIndex,
      required Duration position,
      required bool shuffle,
      required RepeatKind repeat,
      String? context,
      String? sourceName}) async {}
  @override
  Future<void> setPausedPosition(Duration position) async {}
  @override
  set placeElsewhere(PlaceElsewhere? place) {}
  @override
  set askBeforePlay(AskBeforePlay? ask) {}
  @override
  set askBeforeTryingAgain(AskBeforeTryingAgain? ask) {}
  @override
  bool get startOnItsWay => false;
  @override
  Future<void> loadPaused() async {}
  @override
  Future<void> yieldPlayback() async {}
  @override
  Future<void> togglePlayPause() async {}
  @override
  Future<void> play() async {}
  @override
  Future<void> pause() async {}
  @override
  Future<void> seek(Duration position) async {}
  @override
  Future<void> skipNext() async {}
  @override
  Future<void> skipPrevious() async {}
  @override
  void toggleShuffle() {}
  @override
  void cycleRepeat() {}
  @override
  void setRepeat(RepeatKind kind) {}
  @override
  Future<bool> addToQueue(TrackRow track) async => false;
  @override
  Future<bool> playNext(TrackRow track) async => false;
  @override
  Future<void> appendToSource(TrackRow track) async {}
  @override
  Future<void> playStreamed(
    List<StreamedTrack> tracks, {
    int startIndex = 0,
    String? sourceName,
    String? sourceId,
  }) async {}
  @override
  Future<void> addStreamToQueue(StreamedTrack track) async {}
  @override
  QueueSnapshot get queue => QueueSnapshot.empty;
  @override
  Stream<QueueSnapshot> get queueStream => const Stream.empty();
  @override
  Future<void> jumpToQueueIndex(int index) async {}
  @override
  Future<void> removeFromQueue(int index) async {}
  @override
  Future<void> moveInQueue(int from, int to) async {}
  @override
  Future<void> clearUpNext() async {}
  @override
  Future<void> stopAndClear() async {}
  @override
  SleepTimerStatus get sleepTimer => SleepTimerStatus.off;
  @override
  Stream<SleepTimerStatus> get sleepTimerStream => const Stream.empty();
  @override
  Future<void> setSleepTimer(Duration? duration) async {}
  @override
  Future<void> setSleepAtEndOfTrack(bool enabled) async {}
  @override
  double get speed => 1;
  @override
  Future<void> setSpeed(double speed) async {}
  @override
  Stream<PlaybackNotice> get notices => const Stream.empty();
}
