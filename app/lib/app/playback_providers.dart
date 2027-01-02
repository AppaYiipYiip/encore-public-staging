import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:meta/meta.dart';

import '../core/clock.dart';
import '../core/cover_sizes.dart';
import '../core/logger.dart';
import '../data/db/app_database.dart';
import '../data/encore/encore_writer.dart';
import '../data/encore/signed_addresses.dart' show withQuality;
import '../data/repos/downloads_repository.dart';
import '../data/sync/outbox.dart';
import '../data/sync/sync_state_store.dart';
import '../features/common/cover_art.dart' show coverCacheManager;
import '../features/instant/instant_controller.dart'
    show instantControllerProvider;
import '../features/instant/library_resolver.dart'
    show SessionLibraryResolver, libraryResolverProvider;
import '../features/instant/song_refusals.dart'
    show askSongRefusal, songRefusalsProvider;
import '../features/jam/jam_providers.dart' show jamControllerProvider;
import '../features/providers.dart' show tapWaitsProvider;
import '../features/settings/settings_controller.dart';
import '../playback/encore_audio_handler.dart';
import '../playback/equalizer_service.dart';
import '../playback/just_audio_backend.dart';
import '../playback/library_browser.dart';
import '../playback/media_art.dart';
import '../playback/playback_engine.dart';
import '../playback/playback_state_store.dart';
import '../playback/queue_model.dart';
import '../playback/source_resolver.dart';
import 'app_in_front.dart';
import 'connection.dart' show recheckServer, serverReachabilityProvider;
import 'playback_sync.dart';
import 'playing_elsewhere.dart';
import 'providers.dart';
import 'session.dart';

/// The platform audio player: one per process, shared by every engine that is
/// built for a server (overridden in `bootstrap()` / tests).
final audioBackendProvider = Provider<JustAudioBackend>(
  (ref) => throw UnimplementedError('audioBackendProvider must be overridden'),
);

/// Android media session bridge, initialised once at start-up.
final audioHandlerProvider = Provider<Future<EncoreAudioHandler>>(
  (ref) => throw UnimplementedError('audioHandlerProvider must be overridden'),
);

/// How many coming songs the phone has the server make ready while one plays: two, or only the next one while Data saver is in force (P4-24).
int prepareAheadSongs({required bool dataSaverInForce}) =>
    dataSaverInForce ? 1 : 2;

/// A song that waited for the connection or for its server is tried again the moment the state leaves "away" (the network is back, the
/// server answers again; the engine also asks by itself every few seconds while it waits, so this only makes it quicker). What the try may
/// do is the engine's and the playback sync's to say (P2-09 rule 10c). Its own function, so that the wiring tests run it.
void tryWhatWaitedWhenTheServerIsBack(Ref ref, PlaybackEngine engine) {
  ref.listen(
    serverReachabilityProvider,
    (previous, next) {
      if ((previous?.isAway ?? false) && !next.isAway) {
        unawaited(engine.networkChanged(online: true));
      }
    },
  );
}

/// The playback engine for the configured server.
///
/// Depends on the server *id* only: a server row that is merely updated must
/// never tear down what is playing.
final playbackEngineProvider = FutureProvider<PlaybackEngine?>((ref) async {
  final serverId = await ref.watch(activeServerIdProvider.future);
  if (serverId == null) return null;

  final db = ref.watch(databaseProvider);
  final backend = ref.watch(audioBackendProvider);
  final clock = ref.watch(clockProvider);

  ServerSession? session() => ref.read(sessionProvider).value;

  // Kept alive for as long as the engine is: the first tap must read the answer, not "still loading".
  ref.listen(serverReachabilityProvider, (_, __) {});

  // A car that starts the app cold asks for the browse tree before the engine
  // has restored its queue. The library only needs the database and the server
  // id, so hand it to the media session now (docs/23, B12).
  final handler = await ref.watch(audioHandlerProvider);
  // The server may have changed (or the person signed out) while the media
  // session was coming up: an engine made now would belong to no one, and
  // nothing would dispose it.
  if (!ref.mounted) return null;
  final browser = DbLibraryBrowser(db: db, serverId: serverId);
  // Only a local file is ever published to the media session; the credentialed
  // server URL is used to fetch into the cache and for nothing else (B24).
  final art = MediaArtResolver(
    serverId: serverId,
    cachedFile: (key) async =>
        (await coverCacheManager.getFileFromCache(key))?.file,
    download: (url, key) async =>
        (await coverCacheManager.downloadFile(url, key: key)).file,
    urlFor: (id, size) => session()?.coverArtUrl(id, size: size)?.toString(),
    // The lock screen asks for the small picture too while Data saver is in force.
    smallOnly: () => ref.read(dataSaverInForceProvider),
  );
  // A browser's media controls take an address, not a file, and the picture's address carries no login (the cover ticket).
  final Future<Uri?> Function(String) mediaArt = kIsWeb
      ? (id) async => session()?.coverArtUrl(id, size: CoverSize.large)
      : art.resolve;
  handler.setBrowser(browser, coverArt: mediaArt);

  final downloads = DownloadsRepository(db, serverId, clock: clock);
  final resolver = DefaultSourceResolver(
    localPath: downloads.localPathFor,
    streamUrl: (id, {maxBitRate, format}) async {
      final s = session() ??
          await ref
              .read(sessionProvider.future)
              .timeout(const Duration(seconds: 8));
      if (s == null) {
        throw StateError('Not signed in to a server');
      }
      // No address of the server has proved itself yet (a cold start, a change of network): the first look is part of getting the song,
      // so a tap in the first second waits a round trip instead of failing. When nothing proves itself the server is not answering.
      if (!s.endpoints.isVerified && await s.endpoints.resolve() == null) {
        throw const ServerNotAnswering();
      }
      if (s.encoreApi != null) {
        // A song is a ref, and the server signs one address for it: it picks where the audio comes from (its own kept file, or YouTube), and
        // the phone needs no login of the music server. The address is kept until just before it ends; the quality rides on it.
        return withQuality(await s.streams.forRef(id),
            maxBitRate: maxBitRate, format: format);
      }
      return s.client.streamUrl(id, maxBitRate: maxBitRate, format: format);
    },
    // The choice for this link, held to Data saver quality while that is in force (one derived value: `streamQualityProvider`).
    streamQuality: () => ref.read(streamQualityProvider),
  );

  final engine = PlaybackEngine(
    backend: backend,
    resolver: resolver,
    store: DbPlaybackStateStore(SyncStateStore(db, serverId)),
    lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids),
    // A song that was streamed from the catalogue is found again in the library by what it is, when the queue is restored.
    findByName: (artist, title, album) async {
      // The session is made from what is stored on the phone (no network); the library lookup needs it.
      await ref.read(sessionProvider.future);
      return SessionLibraryResolver(ref)
          .find(artist: artist, title: title, album: album);
    },
    recorder: SessionPlayRecorder(
      db: db,
      serverId: serverId,
      session: session,
      clock: clock,
      isPrivate: () => ref.read(settingsProvider).privateListening,
      // A song played from the instant-play service's stream has no id of the
      // music server's own: it counts under the library's copy of it, by what
      // it is, once the library lists it.
      resolveStreamed: (item) async {
        final artist = item.artist;
        final resolver = ref.read(libraryResolverProvider);
        if (artist == null || resolver == null) return null;
        final row = await resolver
            .find(artist: artist, title: item.title, album: item.album)
            .onError((_, __) => null);
        return row?.id;
      },
    ),
    effects: backend,
    clock: clock,
    // Next on the last song while an album's songs are still being fetched
    // waits for the next one instead of stopping the music.
    moreComing: () => ref.read(instantControllerProvider.notifier).fetchingMore,
    // The next songs of the queue are made ready on the server while this one plays, so Next finds them at once (P1-04): only on an Encore
    // server, only for songs that will be streamed. Best effort; the engine swallows a failure.
    // Two songs ahead; one while Data saver is in force (the one derived value, read each time).
    prepareAheadCount: () =>
        prepareAheadSongs(dataSaverInForce: ref.read(dataSaverInForceProvider)),
    prepareAhead: (upcoming) async {
      final api = session()?.encoreApi;
      if (api == null) return;
      final ids = await idsToPrepare(upcoming, downloads.localPathFor);
      if (ids.isEmpty) return;
      await api.prepare(ids);
    },
    // A stream that failed is asked about once: the server says why (no matching upload, removed, age check), and a song it cannot have is
    // not tried a second time. Only on an Encore server, which writes that answer.
    songRefusal: (address) {
      return askSongRefusal(session()?.encoreApi, address,
          // A song the server refuses for good is news for the marks: the lists on screen ask the server again at once (B-128).
          onRefusedForGood: () {
        if (ref.mounted) ref.read(songRefusalsProvider.notifier).refused();
      });
    },
    // Songs that are not downloaded need the server: without it they are not tried (and not skipped through). The ONE state is read each time
    // (`unknown`, the first second of the app or just after a change of network, is "may try"); a FRESH look is asked only before a song is
    // refused or waited for (docs/33 G-1, PB-F7), and it also tells the state.
    reachability: () => ref.read(serverReachabilityProvider),
    recheck: () => recheckServer(ref),
    replayGain: () {
      final s = ref.read(settingsProvider);
      return ReplayGainSettings(
        mode: s.replayGainMode,
        allowBoost: s.replayGainBoost,
      );
    },
    crossfadeSeconds: ref.read(settingsProvider).crossfadeSeconds,
  );
  // Registered before anything can fail: a start that throws after this point
  // (restore, the database, the session) must still let its engine go, or the
  // next try would leave two engines listening to the one shared player.
  ref.onDispose(() {
    unawaited(engine.dispose().catchError((Object error) {
      Log.warn(
          'playback', 'a player that did not start could not be let go', error);
    }));
  });
  // A song tapped while this runs must not wait for what it replaces.
  final tapWaits = ref.read(tapWaitsProvider);
  void sayTapWaits() {
    if (tapWaits.value) engine.tapWaiting();
  }

  tapWaits.addListener(sayTapWaits);
  sayTapWaits();
  try {
    await engine.restore();
  } finally {
    tapWaits.removeListener(sayTapWaits);
    tapWaits.value = false;
  }
  unawaited(backend.warmUp());
  tryWhatWaitedWhenTheServerIsBack(ref, engine);
  // The preferred speed applies to everything, including after a restart.
  unawaited(engine.setSpeed(ref.read(settingsProvider).playbackSpeed));
  unawaited(
      engine.setCrossfadeSeconds(ref.read(settingsProvider).crossfadeSeconds));
  ref.listen(
    settingsProvider.select((s) => s.crossfadeSeconds),
    (_, seconds) {
      unawaited(engine.setCrossfadeSeconds(seconds));
    },
  );
  ref.listen(
    settingsProvider.select((s) => s.playbackSpeed),
    (_, speed) {
      // In a Jam the speed belongs to keeping in step; the person's own is given back when this phone leaves it.
      if (!ref.read(jamControllerProvider).live) {
        unawaited(engine.setSpeed(speed));
      }
    },
  );

  handler.attach(
    engine,
    browser: browser,
    coverArt: mediaArt,
  );

  ref.onDispose(handler.detach);
  return engine;
});

/// The small Encore-only layer that mirrors a paused position and queue between
/// this person's devices. It watches the raw engine, not the Jam facade: a Jam
/// can switch ordinary resume sync off without teaching the engine about Jams.
final playbackSyncProvider = Provider<void>((ref) {
  ref.watch(relinkQueueProvider);
  PlaybackSync? sync;
  var disposed = false;
  // A new sync (another server, another player) starts with nothing shown.
  Future.microtask(() {
    if (!disposed) ref.read(playingElsewhereProvider.notifier).show(null);
  });
  final engineFuture = ref.watch(playbackEngineProvider.future);
  final serverIdFuture = ref.watch(activeServerIdProvider.future);

  Future<void> attach() async {
    final engine = await engineFuture;
    final serverId = await serverIdFuture;
    if (disposed || engine == null || serverId == null) return;
    final db = ref.read(databaseProvider);
    ServerSession? session() => ref.read(sessionProvider).value;
    // The session that was asked to hold its live channel while this phone sounds: letting go names that one, also when this layer is
    // already being taken down (no ref may be read then).
    ServerSession? lined;
    sync = PlaybackSync(
      player: engine,
      api: () => session()?.encoreApi,
      liveEvents: () => session()?.live?.events,
      lookupTracks: (ids) => lookupQueueTracks(db, serverId, ids),
      ingest: (song) => EncoreWriter(db, serverId,
              ownerName: session()?.server.username ?? '')
          .upsertRefs([song]),
      revisions: DbPlaybackRevisionStore(SyncStateStore(db, serverId)),
      suspended: () => ref.read(jamControllerProvider).live,
      holdLine: (sounding) {
        final now = sounding ? session() : null;
        if (!identical(lined, now)) {
          lined?.needLiveLine(LineNeed.sound, false);
        }
        lined = now;
        now?.needLiveLine(LineNeed.sound, true);
      },
      lineUp: () => session()?.live?.isConnected ?? false,
    );
    showElsewhere(sync!, ref.read(playingElsewhereProvider.notifier),
        stopped: () => disposed);
    await sync!.start();
  }

  unawaited(attach());
  ref.listen(sessionProvider, (_, __) {
    unawaited(sync?.onSessionChanged() ?? Future.value());
  });
  ref.listen(appInFrontProvider, (wasInFront, isInFront) {
    if (isInFront && wasInFront == false) {
      unawaited(sync?.refresh() ?? Future.value());
    }
  });
  ref.listen(jamControllerProvider.select((jam) => jam.live), (_, __) {
    sync?.onSuspensionChanged();
  });
  ref.onDispose(() {
    disposed = true;
    unawaited(sync?.dispose() ?? Future.value());
  });
});

/// The library's rows for the ids a queue holds, by the id asked. An id the library has no row for may be a music server's id from before
/// the phone was moved onto an Encore server: the ref that keeps that file answers for it (B-146), and the rename record the move wrote
/// answers for a song with no file too, so the queue entry is not lost.
@visibleForTesting
Future<Map<String, TrackRow>> lookupQueueTracks(
  AppDatabase db,
  int serverId,
  List<String> ids,
) async {
  final result = <String, TrackRow>{};
  // Stay well below SQLite's bound-variable limit for huge queues.
  for (var i = 0; i < ids.length; i += 500) {
    final chunk = ids.sublist(i, i + 500 > ids.length ? ids.length : i + 500);
    final rows = await (db.select(db.tracks)
          ..where((t) => t.serverId.equals(serverId) & t.id.isIn(chunk)))
        .get();
    for (final r in rows) {
      result[r.id] = r;
    }
    final missing = [
      for (final id in chunk)
        if (!result.containsKey(id)) id
    ];
    if (missing.isEmpty) continue;
    final renamed = await (db.select(db.tracks)
          ..where((t) => t.serverId.equals(serverId) & t.fileId.isIn(missing)))
        .get();
    for (final r in renamed) {
      result[r.fileId!] = r;
    }
    // A song the move onto an Encore server renamed but could not find by its file (it has none): the record it wrote names the ref.
    final still = [
      for (final id in chunk)
        if (!result.containsKey(id)) id
    ];
    if (still.isEmpty) continue;
    final renames = await _queueRenames(db, serverId, still);
    if (renames.isEmpty) continue;
    final refs = await (db.select(db.tracks)
          ..where((t) =>
              t.serverId.equals(serverId) & t.id.isIn(renames.values.toSet())))
        .get();
    final byId = {for (final r in refs) r.id: r};
    for (final e in renames.entries) {
      final row = byId[e.value];
      if (row != null) result[e.key] = row;
    }
  }
  return result;
}

/// What the move onto an Encore server renamed of [ids] (old -> ref), or none.
Future<Map<String, String>> _queueRenames(
    AppDatabase db, int serverId, List<String> ids) async {
  final raw =
      await SyncStateStore(db, serverId).get(DbPlaybackStateStore.renamesKey);
  if (raw == null) return const {};
  try {
    final decoded = jsonDecode(raw);
    if (decoded is! Map) return const {};
    final wanted = ids.toSet();
    return {
      for (final e in decoded.entries)
        if (wanted.contains('${e.key}')) '${e.key}': '${e.value}'
    };
  } on FormatException {
    return const {};
  }
}

/// Once this phone is an Encore one, what the player holds under the music server's ids takes the refs' (B-146).
final relinkQueueProvider = Provider<void>((ref) {
  final engineState = ref.watch(playbackEngineProvider);
  final encore =
      ref.watch(sessionProvider.select((s) => s.value?.encoreApi != null));
  // While the engine provider is rebuilt (another profile, another server) it
  // still shows the engine it had, but that one was already disposed by the
  // provider's own onDispose: relinking it fails with "engine disposed". The
  // settled engine is where the queue is relinked.
  if (engineState.isLoading) return;
  final engine = engineState.value;
  if (engine != null && encore) unawaited(engine.relinkSongs());
});

/// Sends "now playing" to the server and writes finished plays to the local
/// history + scrobble outbox (works offline; delivered later).
///
/// With [isPrivate] true (Settings > Home, library & privacy) nothing is
/// sent or kept: no now-playing ping, no scrobble, no local history.
class SessionPlayRecorder implements PlayRecorder {
  SessionPlayRecorder({
    required AppDatabase db,
    required int serverId,
    required ServerSession? Function() session,
    Clock clock = const SystemClock(),
    bool Function() isPrivate = _never,
    this.resolveStreamed,
  })  : _db = db,
        _serverId = serverId,
        _session = session,
        _clock = clock,
        _isPrivate = isPrivate;

  /// The library id of a song that was played from the instant-play service's
  /// stream (it has no id of the music server's own), by what it is; `null`
  /// when the library cannot say yet.
  final Future<String?> Function(QueueItem item)? resolveStreamed;

  static bool _never() => false;

  final AppDatabase _db;
  final int _serverId;
  final ServerSession? Function() _session;
  final Clock _clock;
  final bool Function() _isPrivate;

  @override
  Future<void> nowPlaying(QueueItem item) async {
    if (_isPrivate()) return;
    final s = _session();
    if (s == null) return;
    final id = await _musicServerIdOf(item);
    // Nothing for a song the music server does not know (B-91): a ref it has
    // no file of, or a catalogue stream.
    if (id == null) return;
    final result = await s.client.scrobble(id, submission: false);
    if (!result.isOk) {
      Log.debug('playback', 'now-playing not delivered (will not retry)');
    }
  }

  /// The music server's own id of [item], or `null` when it has none: the
  /// server is only ever told about ids it knows (AUDIT B-91). An Encore ref
  /// maps to the id of its kept file; a plain library row is its own id; a
  /// streamed catalogue song counts by the library's copy, when there is one.
  Future<String?> _musicServerIdOf(QueueItem item) async {
    var id = item.id;
    if (!item.isLibraryTrack) {
      final resolved = await resolveStreamed?.call(item);
      if (resolved == null) return null;
      id = resolved;
    }
    final row = (await lookupQueueTracks(_db, _serverId, [id]))[id];
    if (row == null) return null;
    return row.isRef ? row.fileId : row.id;
  }

  @override
  Future<void> played(
    QueueItem item, {
    required Duration listened,
    String? source,
  }) async {
    if (_isPrivate()) return;
    var trackId = item.id;
    if (!item.isLibraryTrack) {
      final resolved = await resolveStreamed?.call(item);
      if (resolved == null) {
        Log.debug('playback', 'a streamed play the library cannot place yet');
        return;
      }
      trackId = resolved;
    }
    final s = _session();
    final mutations = s?.mutations ??
        MutationService(db: _db, serverId: _serverId, clock: _clock);
    await mutations.recordPlay(
      trackId: trackId,
      listenedMs: listened.inMilliseconds,
      source: source,
    );
  }
}

/// The Android equaliser. Built at start-up (`EncoreApp` watches it) so the
/// saved curve is applied after every restart; it used to be built only when
/// the person opened the equaliser screen (docs/23, B10).
final equalizerServiceProvider = Provider<EqualizerService>((ref) {
  final backend = ref.watch(audioBackendProvider);
  final service = EqualizerService(backend.equalizer);
  // The platform equaliser exists once the player has been created (the
  // warm-up in the engine provider does that); init waits for it.
  unawaited(ref.watch(playbackEngineProvider.future).then((_) async {
    await service.init();
  }));
  ref.onDispose(() => unawaited(service.dispose()));
  return service;
});
