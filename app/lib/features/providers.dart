import 'dart:async';

import 'package:drift/drift.dart' show BooleanExpressionOperators;
import 'package:flutter/foundation.dart' show ValueNotifier, listEquals;
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../app/playback_providers.dart';
import '../app/providers.dart';
import '../app/server_kind.dart';
import '../app/web_lyrics_wiring.dart';
import '../core/perf.dart';
import '../core/stream_utils.dart';
import '../data/db/app_database.dart';
import '../data/db/search_dao.dart';
import '../data/encore/artist_photos.dart';
import '../data/jam/jam_models.dart';
import '../data/jam/jam_server.dart';
import '../data/repos/library_repository.dart';
import '../data/repos/lyrics_repository.dart';
import '../data/sync/playlist_mutations.dart';
import '../data/sync/sync_state_store.dart';
import '../domain/artist_typo.dart';
import '../domain/household.dart';
import '../domain/search_rank.dart' show searchKey;
import 'jam/jam_facade.dart';
import 'jam/jam_providers.dart'
    show
        JamSession,
        jamControllerProvider,
        jamLoadingProvider,
        jamPausedHereProvider;
import 'jam/jam_song_player.dart' show jamRowIdsProvider;
import 'jam/jam_songs.dart';
import 'jam/jam_wiring.dart' show jamSpeakerProvider;
import 'player/deferred_playback_facade.dart';
import 'player/playback_facade.dart';
import 'settings/settings_controller.dart';

/// Read-model providers consumed by screens. Each is a thin, autoDispose
/// adapter over a [LibraryRepository] stream, so a server-side change that the
/// sync engine writes shows up everywhere without any refresh code (R-04).

// ---------------------------------------------------------------- playback

/// True while a tapped song waits for the player to start: the engine then restores without its look-ups (W1).
final tapWaitsProvider = Provider<ValueNotifier<bool>>((ref) {
  final waits = ValueNotifier(false);
  ref.onDispose(waits.dispose);
  return waits;
});

/// The real player (the engine), once it is ready (commands issued earlier
/// wait for it). Only the Jam speaker, which makes the sound a Jam asks for,
/// and the [playbackFacadeProvider] below use it; everything else goes through
/// the latter. Tests override it with a fake.
///
/// It follows the server in use (another server is another player) but not the
/// engine's own retries: a Try again after a failure stays inside the same
/// facade, so a command that waited is not lost.
final enginePlaybackFacadeProvider = Provider<PlaybackFacade>((ref) {
  ref.watch(activeServerIdProvider.select((s) => s.value));
  Future<PlaybackFacade> start() {
    final engine = ref.read(playbackEngineProvider);
    if (engine.hasError) {
      // The provider keeps a failed start for the app's whole life; drop it
      // so this try really builds the engine again (REQ-PLR-02).
      ref.invalidate(playbackEngineProvider);
    }
    return ref.read(playbackEngineProvider.future).then<PlaybackFacade>(
          (engine) => engine ?? NoopPlaybackFacade(),
        );
  }

  final tapWaits = ref.read(tapWaitsProvider);
  final facade =
      DeferredPlaybackFacade(start, onTapWaits: () => tapWaits.value = true);
  ref.onDispose(() => unawaited(facade.dispose()));
  return facade;
});

/// Why the player did not start, as a state (REQ-PLR-01, 02): null while it
/// starts, works or is being tried again. A facade that is not the real
/// deferred one (a fake in a test) never failed.
final playbackStartFailureProvider =
    StreamProvider<PlaybackStartFailure?>((ref) async* {
  final facade = ref.watch(enginePlaybackFacadeProvider);
  if (facade is! DeferredPlaybackFacade) {
    yield null;
    return;
  }
  // The stream says the failure that is already there when a listener
  // arrives, not only the next change.
  yield* facade.startFailureChanges;
});

/// Starts a new try of the player after a failure; the engine provider's
/// cached error is dropped inside it, so the next try is a real one.
final retryPlaybackStartProvider = Provider<Future<void> Function()>((ref) {
  return () {
    final facade = ref.read(enginePlaybackFacadeProvider);
    if (facade is DeferredPlaybackFacade) return facade.retryStart();
    return Future.value();
  };
});

/// The UI's only handle on playback. Outside a Jam it is the real player; in a
/// Jam it is the Jam's (docs/39 F4): the same player and queue, showing the
/// shared queue and sending every button and every song played to the Jam.
/// Tests override it with a fake.
final playbackFacadeProvider = Provider<PlaybackFacade>((ref) {
  final changes = StreamController<void>.broadcast();
  ref.listen(jamControllerProvider, (_, __) => changes.add(null));
  ref.listen(jamLoadingProvider, (_, __) => changes.add(null));
  ref.listen(jamPausedHereProvider, (_, __) => changes.add(null));
  final facade = JamPlaybackFacade(
    engine: ref.watch(enginePlaybackFacadeProvider),
    link: _ControllerJamLink(ref, changes.stream),
  );
  ref.onDispose(() {
    unawaited(facade.dispose());
    unawaited(changes.close());
  });
  return facade;
});

/// The Jam, as the Jam-aware player sees it.
class _ControllerJamLink implements JamLink {
  _ControllerJamLink(this._ref, this.changes);

  final Ref _ref;

  @override
  final Stream<void> changes;

  JamSession get _session => _ref.read(jamControllerProvider);

  @override
  bool get inJam => _session.live;

  @override
  bool get iSound => _session.iSound;

  @override
  bool get loading => _ref.read(jamLoadingProvider);

  @override
  JamSnapshot? get jam => _session.jam;

  @override
  String playerIdOf(String songRef) =>
      _ref.read(jamRowIdsProvider)[songRef] ?? songRef;

  @override
  int positionNowMs() =>
      _ref.read(jamControllerProvider.notifier).positionNowMs();

  @override
  bool get pausedHere => _ref.read(jamPausedHereProvider);

  @override
  Future<void> resumeHere() => _ref.read(jamSpeakerProvider).resumeHere();

  @override
  Future<bool> send(JamCommand command) =>
      _ref.read(jamControllerProvider.notifier).send(command);

  @override
  Future<List<String>?> refsFor(List<JamWanted> wanted) async {
    final api = (await _ref.read(sessionProvider.future))?.encoreApi;
    return api == null ? null : jamRefs(api, wanted);
  }

  @override
  void say(String message) =>
      _ref.read(jamControllerProvider.notifier).say(message);
}

/// What the engine tells the person: a song that cannot be played, playback
/// that stopped after several failures. Shown by the app as a snackbar; nothing
/// listened to it before, so a failure looked like nothing happening (B9).
/// One saying of a [PlaybackNotice]. Equal to nothing but itself: the same words said twice are shown twice. A provider tells its
/// listeners only of a value that differs from the last one, so the second "Can't reach your server" showed nothing (B-164).
class SaidNotice {
  SaidNotice(this.notice);

  final PlaybackNotice notice;
}

final playbackNoticesProvider = StreamProvider<SaidNotice>(
  (ref) => ref.watch(playbackFacadeProvider).notices.map(SaidNotice.new),
);

final playbackSnapshotProvider = StreamProvider<PlaybackSnapshot>((ref) async* {
  final facade = ref.watch(playbackFacadeProvider);
  yield facade.snapshot;
  yield* facade.snapshots;
});

final playbackPositionProvider =
    StreamProvider.autoDispose<Duration>((ref) async* {
  final facade = ref.watch(playbackFacadeProvider);
  // A song restored after the app was killed waits paused where it was; the
  // player reports a position only once it plays, so start from what the
  // engine already knows instead of 0:00 (J-11).
  yield facade.snapshot.position;
  yield* facade.positionStream;
});

// ----------------------------------------------------------------- library

LibraryRepository? _repo(Ref ref) => ref.watch(libraryRepositoryProvider);

Stream<T> _none<T>() => const Stream.empty();

final trackCountProvider = StreamProvider.autoDispose<int>(
  (ref) => _repo(ref)?.watchTrackCount() ?? _none(),
);

final recentlyAddedAlbumsProvider = StreamProvider.autoDispose<List<AlbumRow>>(
    (ref) =>
        _repo(ref)?.watchAlbums(sort: AlbumSort.recentlyAdded, limit: 20) ??
        _none());

final serverListProvider =
    StreamProvider.autoDispose.family<List<String>, String>(
  (ref, key) => _repo(ref)?.watchServerList(key) ?? _none(),
);

/// Albums from a server-provided id list (recently / most played).
final serverAlbumListProvider =
    StreamProvider.autoDispose.family<List<AlbumRow>, String>((ref, key) {
  final ids = ref.watch(serverListProvider(key)).value ?? const <String>[];
  return _repo(ref)?.watchAlbumsByIds(ids) ?? _none();
});

final albumsProvider = StreamProvider.autoDispose
    .family<List<AlbumRow>, AlbumSort>(
        (ref, sort) => _repo(ref)?.watchAlbums(sort: sort) ?? _none());

final artistsProvider = StreamProvider.autoDispose<List<ArtistRow>>(
  (ref) => _repo(ref)?.watchArtists() ?? _none(),
);

final playlistsProvider = StreamProvider.autoDispose<List<PlaylistRow>>(
  (ref) => _repo(ref)?.watchPlaylists() ?? _none(),
);

final trackProvider = StreamProvider.autoDispose.family<TrackRow?, String>(
  (ref, id) => _repo(ref)?.watchTrack(id) ?? _none(),
);

final likedTracksProvider = StreamProvider.autoDispose<List<TrackRow>>(
  (ref) => _repo(ref)?.watchLikedTracks() ?? _none(),
);

final downloadedIdsProvider = StreamProvider.autoDispose<Set<String>>(
  (ref) =>
      _repo(ref)
          ?.watchDownloadedTrackIds()
          .throttleLatest(const Duration(milliseconds: 500)) ??
      _none(),
);

/// Songs with a FILE on the phone, whatever their download row says: a refresh keeps the old copy
/// while its row is queued or downloading, and a failed refresh keeps it too. The song menu decides
/// Remove download by this (own pin + file), never by the pin alone.
final localCopyIdsProvider = StreamProvider.autoDispose<Set<String>>(
  (ref) =>
      _repo(ref)
          ?.watchLocalCopyTrackIds()
          .throttleLatest(const Duration(milliseconds: 500)) ??
      _none(),
);

/// The albums and playlists that have at least one song on the phone: the one source of "Not downloaded" and "Plays offline" (P1-15).
final onPhoneProvider = StreamProvider.autoDispose<OnPhone>(
  (ref) =>
      _repo(ref)
          ?.watchOnPhone()
          .throttleLatest(const Duration(milliseconds: 500)) ??
      _none(),
);

/// Whether any song is on the phone. The words about being offline promise that "downloaded songs still play" only when there are some.
final hasDownloadsProvider = Provider.autoDispose<bool>((ref) =>
    (ref.watch(downloadedIdsProvider).value ?? const <String>{}).isNotEmpty);

final albumProvider = StreamProvider.autoDispose.family<AlbumRow?, String>(
  (ref, id) => _repo(ref)?.watchAlbum(id) ?? _none(),
);

final albumTracksProvider =
    StreamProvider.autoDispose.family<List<TrackRow>, String>(
  (ref, id) => _repo(ref)?.watchAlbumTracks(id) ?? _none(),
);

/// The id a playlist page should use: a playlist created on this phone is
/// opened under its local id, and may have received its server id since.
final resolvedPlaylistIdProvider =
    StreamProvider.autoDispose.family<String, String>((ref, id) {
  final serverId = ref.watch(activeServerIdProvider).value;
  if (serverId == null || !PlaylistMutations.isLocalId(id)) {
    return Stream.value(id);
  }
  final db = ref.watch(databaseProvider);
  return (db.select(db.playlistAliases)
        ..where((a) => a.serverId.equals(serverId) & a.localId.equals(id)))
      .watchSingleOrNull()
      .map((alias) => alias?.serverPlaylistId ?? id);
});

final playlistProvider =
    StreamProvider.autoDispose.family<PlaylistRow?, String>(
  (ref, id) => _repo(ref)?.watchPlaylist(id) ?? _none(),
);

/// Makes sure a playlist's entries are on this phone. Background sync skips
/// very large server-generated playlists (it would download megabytes nobody
/// asked for); opening one - or pinning it - fetches it on demand.
final ensurePlaylistProvider =
    FutureProvider.autoDispose.family<void, String>((ref, id) async {
  final session = await ref.watch(sessionProvider.future);
  if (session == null) return;
  final db = ref.watch(databaseProvider);
  final serverId = ref.watch(activeServerIdProvider).value;
  if (serverId == null) return;
  final row = await (db.select(db.playlists)
        ..where((p) => p.serverId.equals(serverId) & p.id.equals(id)))
      .getSingleOrNull();
  if (row == null || row.entriesFetchedAtMs != null) return;
  PerfMonitor.instance.begin('playlist.fetch-entries');
  final result = await session.sync.refreshPlaylist(id);
  PerfMonitor.instance
      .end('playlist.fetch-entries', detail: '${row.songCount} songs');
  final failure = result.failureOrNull;
  if (failure != null) throw failure;
});

/// Re-reads one playlist's entries from the server even when they were fetched before: the Try again of a playlist page whose stored
/// entries point at songs this phone no longer has (nothing of them can be shown).
final refreshPlaylistProvider =
    FutureProvider.autoDispose.family<void, String>((ref, id) async {
  final session = await ref.watch(sessionProvider.future);
  if (session == null) return;
  final result = await session.sync.refreshPlaylist(id);
  final failure = result.failureOrNull;
  if (failure != null) throw failure;
});

final playlistTracksProvider =
    StreamProvider.autoDispose.family<List<TrackRow>, String>(
  (ref, id) => _repo(ref)?.watchPlaylistTracks(id) ?? _none(),
);

/// Like [playlistTracksProvider] but with each entry's position and id, which
/// editing needs.
final playlistEntriesProvider = StreamProvider.autoDispose
    .family<List<({int position, TrackRow track, String? entryId})>, String>(
  (ref, id) => _repo(ref)?.watchPlaylistEntries(id) ?? _none(),
);

final playlistCoverIdsProvider =
    StreamProvider.autoDispose.family<List<String>, String>(
  (ref, id) => _repo(ref)?.watchPlaylistCoverIds(id) ?? _none(),
);

final artistProvider = StreamProvider.autoDispose.family<ArtistRow?, String>(
  (ref, id) => _repo(ref)?.watchArtist(id) ?? _none(),
);

final artistAlbumsProvider =
    StreamProvider.autoDispose.family<List<AlbumRow>, String>(
  (ref, id) => _repo(ref)?.watchArtistAlbums(id) ?? _none(),
);

/// Every song the library holds of an artist (what the artist page's Play and Shuffle play).
final artistTracksProvider =
    StreamProvider.autoDispose.family<List<TrackRow>, String>(
  (ref, id) => _repo(ref)?.watchArtistTracks(id) ?? _none(),
);

final genresProvider =
    StreamProvider.autoDispose<List<({String name, int albums})>>(
  (ref) => _repo(ref)?.watchGenres() ?? _none(),
);

final genreAlbumsProvider =
    StreamProvider.autoDispose.family<List<AlbumRow>, String>(
  (ref, genre) => _repo(ref)?.watchGenreAlbums(genre) ?? _none(),
);

// --------------------------------------------------------------- household

/// What Your Library lists on a shared server (ADR-049): the person's own music unless they ask for the whole server.
final libraryScopeProvider = Provider<LibraryScope>(
  (ref) => ref.watch(settingsProvider.select((s) => s.libraryScope)),
);

/// The signed-in account's name; decides what is "mine".
final accountNameProvider = Provider<String?>(
  (ref) => ref.watch(activeServerProvider.select((s) => s.value?.username)),
);

/// This account's own slice of the shared catalogue.
final myMusicProvider = StreamProvider.autoDispose<MyMusic>(
  (ref) => _repo(ref)?.watchMyMusic(ref.watch(accountNameProvider)) ?? _none(),
);

/// Playlists split by who they belong to.
class PlaylistGroups {
  const PlaylistGroups({
    this.mine = const [],
    this.madeForMe = const [],
    this.shared = const [],
  });

  /// Created by this account (editable).
  final List<PlaylistRow> mine;

  /// Generated for this account by the server (read-only).
  final List<PlaylistRow> madeForMe;

  /// Other people's public playlists.
  final List<PlaylistRow> shared;

  /// Everything that belongs to this account.
  List<PlaylistRow> get own => [...mine, ...madeForMe];
}

final playlistGroupsProvider = Provider.autoDispose<PlaylistGroups>((ref) {
  final rows = ref.watch(playlistsProvider).value ?? const <PlaylistRow>[];
  final me = ref.watch(accountNameProvider);
  final mine = <PlaylistRow>[];
  final madeForMe = <PlaylistRow>[];
  final shared = <PlaylistRow>[];
  for (final p in rows) {
    switch (playlistOwnership(owner: p.owner, readonly: p.readonly, me: me)) {
      case PlaylistOwnership.mine:
        mine.add(p);
      case PlaylistOwnership.madeForMe:
        madeForMe.add(p);
      case PlaylistOwnership.shared:
        shared.add(p);
    }
  }
  return PlaylistGroups(mine: mine, madeForMe: madeForMe, shared: shared);
});

/// Newest albums, a bigger pool than Home shows, so the ones from artists the
/// user plays can be picked out of what everybody added.
final newAlbumPoolProvider = StreamProvider.autoDispose<List<AlbumRow>>(
  (ref) =>
      _repo(ref)?.watchAlbums(sort: AlbumSort.recentlyAdded, limit: 150) ??
      _none(),
);

/// Library albums for the current scope.
final scopedAlbumsProvider =
    Provider.autoDispose.family<List<AlbumRow>?, AlbumSort>((ref, sort) {
  final all = ref.watch(albumsProvider(sort)).value ?? const <AlbumRow>[];
  if (ref.watch(libraryScopeProvider) == LibraryScope.everything) return all;
  final mine = ref.watch(myMusicProvider).value;
  if (mine == null) return null; // still working it out
  return [
    for (final a in all)
      if (mine.hasAlbum(a.id)) a,
  ];
});

/// Library artists for the current scope.
/// The picture to show for an artist that has none of its own (the cover of one of its songs), asked once for the Artists list and again when
/// the number of artists changes: not at every change of the library (a keep or a sync pass writes the songs again and again).
final artistCoverFallbacksProvider =
    FutureProvider.autoDispose<Map<String, String>>((ref) async {
  ref.watch(artistsProvider.select((a) => a.value?.length));
  return await _repo(ref)?.artistCoverFallbacks() ?? const <String, String>{};
});

/// The photo the server settled for each artist (absent: not settled, `null`: none): what the phone kept, at once, then what
/// changed, asked again after each sync. Empty for a server without it.
final artistPhotosProvider = StreamProvider<Map<String, String?>>((ref) async* {
  final server = await ref.watch(activeServerProvider.future);
  if (server == null) {
    yield const {};
    return;
  }
  ref.watch(syncStatusProvider.select((s) => s.value?.lastSuccessAt));
  final words = ref.watch(serverFeaturesProvider).value ?? const <String>{};
  final session = ref.watch(sessionProvider).value;
  final store =
      ArtistPhotoStore(SyncStateStore(ref.watch(databaseProvider), server.id));
  await store.load();
  yield store.photos;
  // While a switch is made the session may still be another server's or person's.
  final api = session != null &&
          session.server.id == server.id &&
          session.server.username == server.username
      ? session.encoreApi
      : null;
  if (api == null || !words.contains('artist-photos')) return;
  if (await store.refresh(api.artistPhotos)) yield store.photos;
});

/// The artists of a song, each on its own (empty when the phone knows only the one string a song shows): what the player makes tappable.
final songArtistsProvider = FutureProvider.autoDispose
    .family<List<String>, String>((ref, trackId) async =>
        await _repo(ref)?.songArtists(trackId) ?? const <String>[]);

final scopedArtistsProvider = Provider.autoDispose<List<ArtistRow>?>((ref) {
  final all = ref.watch(artistsProvider).value ?? const <ArtistRow>[];
  if (ref.watch(libraryScopeProvider) == LibraryScope.everything) return all;
  final mine = ref.watch(myMusicProvider).value;
  if (mine == null) return null;
  return [
    for (final a in all)
      if (mine.hasArtist(a.id)) a,
  ];
});

// ------------------------------------------------------------------ search

class SearchResults {
  const SearchResults({
    this.tracks = const [],
    this.albums = const [],
    this.artists = const [],
  });

  final List<TrackRow> tracks;
  final List<AlbumRow> albums;
  final List<ArtistRow> artists;

  bool get isEmpty => tracks.isEmpty && albums.isEmpty && artists.isEmpty;
}

/// The last [ArtistTypoIndex], so that a list of artists that arrives again with the same names takes over its folded names. (The
/// database tells the list again whenever any song is written, so during a sync with the search open it arrives often; folding 5,000
/// names takes about 100 ms in a debug build.) Holds nothing until the first search.
class _TypoIndexMemory {
  ArtistTypoIndex<ArtistRow>? last;
}

final _typoIndexMemoryProvider =
    Provider<_TypoIndexMemory>((ref) => _TypoIndexMemory());

/// The library's artists, folded once for the typo scan of a search (N-23a). A new one when the list of artists changes; its names are
/// folded on the first scan that needs them, not here, and not again while the names stay the same.
final artistTypoIndexProvider =
    Provider.autoDispose<ArtistTypoIndex<ArtistRow>?>((ref) {
  final artists = ref.watch(artistsProvider).value;
  if (artists == null) return null;
  final memory = ref.read(_typoIndexMemoryProvider);
  return memory.last = ArtistTypoIndex<ArtistRow>(artists,
      nameOf: (a) => a.name, fold: searchKey, reusing: memory.last);
});

/// The library's own full-text search of [query]: the one answer that must come at once (< 30 ms budget, offline).
///
/// **It watches nothing that a write can change**: only the id of the server (which emits when the id changes, not when the server's row is
/// updated) and the database. A search that watched the list of artists, or the server's row, started over every time a sync
/// wrote a song; on a phone that is busy a run takes longer than the pause between two writes, so the first answer of a new query was
/// abandoned again and again and the page stayed empty until the writing stopped (14 Nov 2026, `search_local_first_test.dart`: 30 starts in
/// 3 s, 30 abandoned). What the list of artists adds is added after this answer, by [searchResultsProvider].
final _ftsSearchProvider = FutureProvider.autoDispose
    .family<SearchResults, String>((ref, query) async {
  final serverId = ref.watch(activeServerIdProvider).value;
  if (serverId == null || query.trim().isEmpty) return const SearchResults();
  final dao = SearchDao(ref.watch(databaseProvider));
  final tracks = await dao.tracks(serverId, query, limit: 30).get();
  final albums = await dao.albums(serverId, query, limit: 12).get();
  final artists = await dao.artists(serverId, query, limit: 8).get();
  return SearchResults(tracks: tracks, albums: albums, artists: artists);
});

/// Asks the library's search of [query] again, from the start: the Try again
/// of a search that failed (the page keeps no answer of its own to reuse).
void retryLibrarySearch(WidgetRef ref, String query) {
  ref.invalidate(_ftsSearchProvider(query));
}

/// Instant, offline search of the library: [_ftsSearchProvider]'s answer, as soon as it is there, plus the typo guess of an artist.
///
/// The library's artists are found by the start of a word, so a name typed with a letter wrong is not found by it (N-23a: "landmarks"
/// for "Landmvrks"). Only when **no artist begins with the typed words** the artists' names are scanned for one that is a letter or
/// two off ([ArtistTypoIndex], the rule in `domain/artist_typo.dart`): a name that is an answer is never pushed down by a guess. The
/// guesses are scored by `artistMatch` with the rest, below every exact answer. The catalogue's part of a search is Deezer's own
/// matching, not this.
///
/// The list of artists is watched only when a guess is needed, and only here: it arriving (late, or again with every write) works the guess
/// out again over the same answer, and never starts the search over or holds it back.
final searchResultsProvider = Provider.autoDispose
    .family<AsyncValue<SearchResults>, String>((ref, query) {
  final answer = ref.watch(_ftsSearchProvider(query));
  final found = answer.value;
  if (found == null || found.artists.isNotEmpty || query.trim().isEmpty) {
    return answer;
  }
  final guessed =
      ref.watch(artistTypoIndexProvider)?.find(query, limit: 8) ?? const [];
  if (guessed.isEmpty) return answer;
  return AsyncData(SearchResults(
      tracks: found.tracks, albums: found.albums, artists: guessed));
});

/// "Find in playlist" (N-25): the positions of a playlist's entries whose song matches [query], from the phone's own search index (Search's
/// matching, restricted to this playlist: one matcher, ADR-R42), in playlist order. Watched, so an edit or a sync while the page is open
/// keeps the list right.
final playlistFindProvider = StreamProvider.autoDispose
    .family<List<int>, ({String playlistId, String query})>((ref, key) {
  final server = ref.watch(activeServerProvider).value;
  if (server == null || key.query.trim().isEmpty) {
    return Stream.value(const <int>[]);
  }
  return SearchDao(ref.watch(databaseProvider))
      .playlistEntryPositions(server.id, key.playlistId, key.query)
      .watch()
      .distinct(listEquals);
});

/// "Find in playlist" on Liked Songs (N-32): the ids of the liked songs that match [query], from the same index and the same matching as Search
/// and [playlistFindProvider] (one matcher, ADR-R42). Watched, so a like or an unlike while the page is open keeps the list right.
final likedFindProvider =
    StreamProvider.autoDispose.family<List<String>, String>((ref, query) {
  final server = ref.watch(activeServerProvider).value;
  if (server == null || query.trim().isEmpty) {
    return Stream.value(const <String>[]);
  }
  return SearchDao(ref.watch(databaseProvider))
      .likedTrackIds(server.id, query)
      .watch()
      .distinct(listEquals);
});

// ------------------------------------------------------------------ lyrics

final lyricsRepositoryProvider = Provider<LyricsRepository?>((ref) {
  final server = ref.watch(activeServerProvider).value;
  if (server == null) return null;
  final session = ref.watch(sessionProvider).value;
  // The web source is decided by the kind of server, in one place (webLyricsFor): an Encore
  // server through its own API, a KNOWN plain music server through the phone's own client, and
  // nothing while the kind is not known. Switching server or account rebuilds this provider.
  final web = session == null
      ? null
      : webLyricsFor(
          kind: ref.watch(serverKindProvider),
          encoreApi: session.encoreApi,
          listsLyrics: () => session.serverFeatures.contains('lyrics'),
          // Read only when the guard above says this is a plain music server.
          plain: () => ref.read(plainServerWebLyricsProvider),
        );
  return LyricsRepository(
    db: ref.watch(databaseProvider),
    serverId: server.id,
    server: session?.client,
    web: web,
    clock: ref.watch(clockProvider),
  );
});
