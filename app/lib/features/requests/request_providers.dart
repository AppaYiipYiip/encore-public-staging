import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/connection.dart' show serverReachabilityProvider;
import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../data/catalogue/cached_catalogue_client.dart';
import '../../data/catalogue/catalogue_models.dart';
import '../../data/catalogue/encore_catalogue_client.dart';
import '../../data/catalogue/no_catalogue_client.dart';
import '../../data/catalogue/plain_catalogue.dart';
import '../../data/db/app_database.dart';
import '../../data/repos/cover_fallback_repository.dart';
import '../../data/repos/request_repository.dart';
import '../../data/requests/portal_client.dart';
import '../../data/requests/portal_discovery.dart';
import '../../data/requests/request_service.dart';
import '../../domain/text_match.dart';
import '../search/artist_aware_search.dart';
import '../settings/settings_controller.dart';

/// Where the portal password is kept.
const String kPortalPasswordKey = 'request-portal.password';

/// The outside catalogue of a plain music server, in its own provider so a test
/// can see which path was chosen without any network. It is made only in
/// `data/catalogue/plain_catalogue.dart` (the architecture test).
final plainCatalogueProvider = Provider<CatalogueClient>((ref) {
  // One server's (and person's) catalogue at a time: a switch rebuilds it
  // with its memory, as the Encore path is rebuilt.
  ref.watch(activeServerIdProvider);
  return plainServerCatalogue();
});

/// Public catalogue lookup (overridden in tests).
///
/// **On an Encore server the phone asks only its own server** (docs/11
/// ADR-R38): the server's catalogue routes, through the session's Encore API.
/// A plain music server keeps the outside catalogue, exactly as before. The
/// two paths are separate on purpose (see `plain_catalogue.dart`), and while
/// the kind of server is not known nothing is asked: no outside call may
/// happen before the phone knows the server is not an Encore server.
///
/// **The whole client and its memory are rebuilt when the server or the
/// account changes**: a [CachedCatalogueClient] holds answers of one server
/// only, so none of the previous one is shown or asked.
final catalogueClientProvider = Provider<CatalogueClient>((ref) {
  final row = ref.watch(activeServerProvider).value;
  final kind = ref.watch(serverKindProvider);
  final session = ref.watch(sessionProvider).value;
  // While a switch is being made the session still holds the server or person
  // that was in use before; nothing of it may answer.
  if (row != null &&
      session != null &&
      (session.server.id != row.id ||
          session.server.username != row.username)) {
    return const NoCatalogueClient();
  }
  if (kind == ServerKind.encore) {
    final encore = session;
    final api = encore?.encoreApi;
    if (encore == null || api == null) return const NoCatalogueClient();
    return CachedCatalogueClient(
      EncoreCatalogueClient(
        api: api,
        // Read at every call: the server's feature words are learned after the session starts. While they are not known yet, the
        // route is tried (it answers quietly when it is not there); once they are, a server that does not list the catalogue is not asked
        // at all (docs/17 "Versions").
        catalogueOffered: () {
          final words = encore.serverFeatures;
          return words.isEmpty || words.contains('catalogue');
        },
      ),
      // An answer of nothing is never remembered from the server path: a busy or
      // unreachable server answers nothing, and the next look (or Try again) must
      // ask again instead of being told "nothing" for half a minute. A real
      // "nothing" costs the server's own cache nothing to repeat.
      keepNothing: Duration.zero,
    );
  }
  if (kind == ServerKind.plain) return ref.watch(plainCatalogueProvider);
  return const NoCatalogueClient();
});

/// The server's own answer to "which catalogue artist is this library artist"
/// (P2-12), or `null` where it is not offered (a plain music server, an older
/// Encore server, its words not learned yet): the phone then works it out from
/// names itself. STOP-GAP(P2-12 slice 7): that path goes with the plain
/// server's catalogue.
final libraryArtistLookupProvider =
    Provider<Future<CatalogueArtist?> Function(String id, String name)?>((ref) {
  if (ref.watch(serverKindProvider) != ServerKind.encore) return null;
  final words = ref.watch(serverFeaturesProvider).value ?? const <String>{};
  if (!words.contains('catalogue-library-artist')) return null;
  final row = ref.watch(activeServerProvider).value;
  final session = ref.watch(sessionProvider).value;
  final api = session?.encoreApi;
  // While a switch is being made the session still holds the server or person before it.
  if (session == null ||
      api == null ||
      (row != null &&
          (session.server.id != row.id ||
              session.server.username != row.username))) {
    return null;
  }
  return EncoreCatalogueClient(api: api).libraryArtist;
});

/// Whether this server offers a catalogue at all (the Browse grid and the catalogue pages read it): true on a plain music
/// server (the outside catalogue, as before); on an Encore server only when it lists the `catalogue` feature (an older server does
/// not, and the Host can switch it off); false while the kind of server is not known yet (nothing may be asked before it is).
final catalogueOfferedProvider = Provider<bool>((ref) {
  final kind = ref.watch(serverKindProvider);
  switch (kind) {
    case ServerKind.plain:
      return true;
    case ServerKind.detecting:
      return false;
    case ServerKind.encore:
      final words = ref.watch(serverFeaturesProvider).value ?? const <String>{};
      // The words are learned after the session starts: until then do not hide
      // what may be there (the route answers quietly if it is not).
      return words.isEmpty || words.contains('catalogue');
  }
});

/// Catalogue artwork for albums the server has no cover for.
///
/// Not on an Encore server: its catalogue calls are the person's, a limited
/// number of outside requests a minute (docs/17), and a library grid of
/// coverless albums scrolling by would spend them all (one search is up to
/// three), leaving the person's own searches refused. The server's cover finder fills the covers it can, on
/// the server's own budget; the phone shows its gradient otherwise.
final coverFallbackRepositoryProvider =
    Provider<CoverFallbackRepository?>((ref) {
  final id = ref.watch(activeServerIdProvider).value;
  if (id == null) return null;
  if (ref.watch(serverKindProvider) == ServerKind.encore) return null;
  return CoverFallbackRepository(
    db: ref.watch(databaseProvider),
    serverId: id,
    catalogue: ref.watch(catalogueClientProvider),
    clock: ref.watch(clockProvider),
  );
});

/// `(artist, title)` -> cover URL or `null`.
final coverFallbackProvider = FutureProvider.autoDispose
    .family<String?, (String, String)>((ref, key) async {
  final network = ref.watch(networkKindProvider).value;
  if (network == NetworkKind.none) return null;
  final repo = ref.watch(coverFallbackRepositoryProvider);
  if (repo == null) return null;
  return repo.urlFor(key.$1, key.$2);
});

final requestRepositoryProvider = Provider<RequestRepository?>((ref) {
  final id = ref.watch(activeServerIdProvider).value;
  if (id == null) return null;
  return RequestRepository(
    ref.watch(databaseProvider),
    id,
    clock: ref.watch(clockProvider),
  );
});

/// One question to one address: is that the download service? (overridden in
/// tests)
final portalProbeProvider = Provider<PortalProbe>((ref) => PortalProbe());

/// Builds the client that signs in to a download service (overridden in
/// tests so no UI test reaches a network).
typedef PortalClientFactory = RequestBackend Function({
  required Uri baseUrl,
  required String username,
  required String password,
});

final portalClientFactoryProvider = Provider<PortalClientFactory>(
  (ref) => ({required baseUrl, required username, required password}) =>
      HomelabPortalClient(
        baseUrl: baseUrl,
        username: username,
        password: password,
      ),
);

/// Finds the download service near the music server (ADR-052).
final portalDiscoveryProvider = Provider<PortalDiscovery>(
    (ref) => PortalDiscovery(probe: ref.watch(portalProbeProvider)));

/// The configured request backend, `null` until the user connected one.
///
/// A service connected with the music server's own login has no password of
/// its own stored: it keeps using the music server's, so a changed server
/// password needs no second change.
final requestBackendProvider = FutureProvider<RequestBackend?>((ref) async {
  final settings = ref.watch(settingsProvider);
  final url = settings.requestPortalUrl;
  if (url == null || url.isEmpty) return null;
  final uri = Uri.tryParse(url);
  if (uri == null || uri.host.isEmpty) return null;
  final store = ref.watch(credentialStoreProvider);
  final server = await ref.watch(activeServerProvider.future);
  final own = await store.readSecret(kPortalPasswordKey);
  final password = (own != null && own.isNotEmpty)
      ? own
      : (server == null ? null : await store.readPassword(server.id));
  if (password == null || password.isEmpty) return null;
  final user = settings.requestPortalUser ?? server?.username;
  if (user == null || user.isEmpty) return null;
  return HomelabPortalClient(baseUrl: uri, username: user, password: password);
});

/// The same portal as an import backend; `null` when none is connected or
/// the backend cannot import.
final importBackendProvider = FutureProvider<ImportBackend?>((ref) async {
  final backend = await ref.watch(requestBackendProvider.future);
  return backend is ImportBackend ? backend as ImportBackend : null;
});

/// The portal's view of this account - imported playlists, artists, requests
/// - refreshed every 20 s while a screen watches it (the portal's own page
/// polls every 30 s). `null` when no portal is connected; invalidate to
/// refresh now.
final portalOverviewProvider =
    StreamProvider.autoDispose<PortalOverview?>((ref) {
  final controller = StreamController<PortalOverview?>();
  Timer? timer;
  var disposed = false;

  Future<void> poll(RequestBackend backend) async {
    final result = await backend.overview();
    if (disposed) return;
    switch (result) {
      case Ok(:final value):
        controller.add(value);
      case Err(:final failure):
        controller.addError(failure);
    }
    timer = Timer(const Duration(seconds: 20), () => unawaited(poll(backend)));
  }

  ref.onDispose(() {
    disposed = true;
    timer?.cancel();
    unawaited(controller.close());
  });
  unawaited(ref.watch(requestBackendProvider.future).then((backend) {
    if (disposed) return;
    if (backend == null) {
      controller.add(null);
      return;
    }
    unawaited(poll(backend));
  }));
  return controller.stream;
});

final requestServiceProvider = Provider<RequestService?>((ref) {
  final repo = ref.watch(requestRepositoryProvider);
  if (repo == null) return null;
  return RequestService(
    repository: repo,
    backend: () => ref.read(requestBackendProvider.future),
  );
});

/// Resolves open requests against the library after every successful sync
/// and publishes the ones whose music just arrived (the app shows them once).
///
/// Rebuilt when the server id becomes known, so it never has to wait for it.
final requestArrivalsProvider = StreamProvider<List<RequestRow>>((ref) {
  final repo = ref.watch(requestRepositoryProvider);
  final controller = StreamController<List<RequestRow>>();
  ref.onDispose(controller.close);
  if (repo == null) return controller.stream;

  ref.listen(syncStatusProvider, (previous, next) {
    final before = previous?.value?.lastSuccessAt;
    final after = next.value?.lastSuccessAt;
    if (after == null || after == before) return;
    unawaited(() async {
      try {
        final arrived = await repo.resolveAgainstLibrary();
        if (arrived.isNotEmpty && !controller.isClosed) {
          controller.add(arrived);
        }
      } on Object catch (error) {
        Log.warn('request', 'could not resolve requests', error);
      }
    }());
  });
  return controller.stream;
});

/// State of the request for one artist/album, `null` when never requested.
final requestStateProvider = StreamProvider.autoDispose
    .family<RequestRow?, (String, String?)>((ref, key) {
  final repo = ref.watch(requestRepositoryProvider);
  if (repo == null) return Stream.value(null);
  return repo.watchFor(key.$1, key.$2);
});

/// Catalogue results for [query]. Albums and songs the library already has
/// are left out (the library's own results show them); **artists are kept**
/// and marked, because an artist the library only partly has is exactly the
/// one whose missing releases a person is looking for. Debounced (350 ms).
///
/// **Not asked while the server is away** ([serverReachabilityProvider], the one state of P1-17 that the strip, the grey rows and the player read):
/// it answers with nothing at once, no 350 ms and no request, and asks again by itself when the connection is back. On an Encore server the
/// catalogue is the server's own, so "More results need your server." (P1-16) is true by itself; on a plain one the outside catalogue could
/// still answer while the server is silent, and the page stops showing it anyway so the words stay true.
///
/// The 350 ms wait is the search-as-you-type debounce: a newer query disposes this provider before it asks, so a burst of keystrokes is ONE
/// request for the query that settled (the server also limits each person).
final catalogueSearchProvider = FutureProvider.autoDispose
    .family<CatalogueResults, String>((ref, query) async {
  final q = query.trim();
  if (q.length < 2) return CatalogueResults.empty;
  if (ref.watch(serverReachabilityProvider).isAway) {
    return CatalogueResults.empty;
  }
  // Watched, not read later: a switch of server or account rebuilds this provider (and its answer) instead of keeping the old one's.
  final client = ref.watch(catalogueClientProvider);

  var disposed = false;
  ref.onDispose(() => disposed = true);
  await Future<void>.delayed(const Duration(milliseconds: 350));
  if (disposed) return CatalogueResults.empty;

  var raw = await client.search(q);
  if (disposed || raw.isEmpty) return raw;
  // "beach house space song": the artist's own song is not among the text matches; find it through the artist.
  raw = await withArtistSongs(client, q, raw,
      cache: ref.read(artistLookupCacheProvider));
  if (disposed) return raw;

  final serverId = await ref.watch(activeServerIdProvider.future);
  if (serverId == null) return raw;
  final matcher = LibraryMatcher(ref.read(databaseProvider), serverId);

  // The catalogue's search is fuzzy and pads the list with unrelated names;
  // its top hit is kept (it may be a typo correction), the rest must match
  // what was typed.
  final topHit = raw.artists.isEmpty ? null : raw.artists.first.id;
  final kept = <CatalogueArtist>[];
  // Which library artist, if any, each catalogue artist is. Several artists
  // may share a name: the best known one (most fans) is taken to be the
  // library's, the others stay unowned - the artist page shows the truth.
  final ownedBest = <String, (CatalogueArtist, String)>{};
  for (final a in raw.artists) {
    if (a.id != topHit && !matchesQueryWords(a.name, q)) continue;
    kept.add(a);
    final mine = await matcher.findArtist(a.name);
    if (mine == null) continue;
    final key = normalizeForMatch(a.name);
    final current = ownedBest[key];
    if (current == null || (a.fans ?? 0) > (current.$1.fans ?? 0)) {
      ownedBest[key] = (a, mine.id);
    }
  }
  final ownedArtists = {
    for (final entry in ownedBest.values) entry.$1.id: entry.$2,
  };
  final artists = rankNamesakes(q, kept);
  final albums = <CatalogueAlbum>[];
  for (final a in raw.albums) {
    if (!await matcher.hasAlbum(a.artistName, a.title)) albums.add(a);
  }
  final tracks = <CatalogueTrack>[];
  for (final t in raw.tracks) {
    if (!await matcher.hasTrack(t.artistName, t.title)) tracks.add(t);
  }
  return CatalogueResults(
    artists: artists,
    albums: albums,
    tracks: tracks,
    ownedArtists: ownedArtists,
    // What the server could not ask is the page's to word, never an empty list
    // that reads as "nothing found": the search may have answered only in part.
    unavailable: raw.unavailable,
    trouble: raw.trouble,
  );
});
