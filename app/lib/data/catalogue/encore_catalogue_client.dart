import '../../core/logger.dart';
import '../../core/result.dart';
import '../api/opensubsonic/json_read.dart';
import '../encore/encore_api.dart';
import 'catalogue_models.dart';

/// The catalogue through the person's own Encore server (docs/17 "The
/// catalogue", P2-12): the phone asks its server, and only the server talks to
/// the catalogue (ADR-R38).
///
/// It never throws and never falls back to an outside catalogue: the interface
/// has no failure type, so a call that could not be answered is a quiet empty
/// answer carrying a [CatalogueTrouble] (or `null` for a page), and the screen
/// words it. A server that does not list the `catalogue` feature (an older
/// server, or one whose Host switched it off) is not asked at all: an app does
/// without a feature the server does not list and never tries a route to find
/// out (docs/17 "Versions").
class EncoreCatalogueClient implements CatalogueClient {
  EncoreCatalogueClient({
    required EncoreApi api,
    bool Function()? catalogueOffered,
  })  : _api = api,
        _offered = catalogueOffered ?? _always;

  static bool _always() => true;

  final EncoreApi _api;

  /// Whether the server offers the catalogue now (its feature word). Read at
  /// every call, not once: the words are learned after the session starts.
  final bool Function() _offered;

  static const Set<String> _allKinds = {'artists', 'albums', 'tracks'};

  // ---------------------------------------------------------------- search

  @override
  Future<CatalogueResults> search(String query, {int limit = 8}) async {
    final q = query.trim();
    if (q.length < 2) return CatalogueResults.empty;
    if (!_offered()) {
      return const CatalogueResults(trouble: CatalogueTrouble.off);
    }
    final answer = await _api.catalogue('search', query: {
      'q': q,
      'types': 'artists,albums,tracks',
      'limit': limit,
    });
    return switch (answer) {
      Ok(:final value) => CatalogueResults(
          artists: _items(value['artists'], _artist),
          albums: _items(value['albums'], _album),
          tracks: _items(value['tracks'], _track),
          unavailable: _names(value['unavailable']),
        ),
      Err(:final failure) => CatalogueResults(
          unavailable: _allKinds,
          trouble: _trouble(failure),
        ),
    };
  }

  @override
  Future<List<CatalogueArtist>> searchArtists(String query,
      {int limit = 5}) async {
    final q = query.trim();
    if (q.length < 2) return const [];
    if (!_offered()) return const [];
    final answer = await _api.catalogue('search',
        query: {'q': q, 'types': 'artists', 'limit': limit});
    return switch (answer) {
      Ok(:final value) => _items(value['artists'], _artist),
      Err() => const [],
    };
  }

  @override
  Future<List<CatalogueAlbum>> searchAlbums(String query,
      {int limit = 5}) async {
    final q = query.trim();
    if (q.length < 2) return const [];
    if (!_offered()) return const [];
    final answer = await _api.catalogue('search',
        query: {'q': q, 'types': 'albums', 'limit': limit});
    return switch (answer) {
      Ok(:final value) => _items(value['albums'], _album),
      Err() => const [],
    };
  }

  // ----------------------------------------------------------------- pages

  /// The catalogue artist a LIBRARY artist is, decided by the server in one
  /// call (feature `catalogue-library-artist`, P2-12); `null` when the catalogue
  /// has none or the server could not say. [name] only serves a server whose
  /// music server is away. A guess (`fans`) comes without its picture: nothing
  /// says it is this artist's face.
  Future<CatalogueArtist?> libraryArtist(
      String libraryArtistId, String name) async {
    final answer = await _api.catalogue('artist', query: {
      'libraryArtistId': libraryArtistId,
      'name': name,
    });
    if (answer case Ok(:final value)) {
      final found = _artist(readMap(value['artist']) ?? const {});
      if (found == null ||
          readString(readMap(value['identity'])?['basis']) != 'fans') {
        return found;
      }
      return CatalogueArtist(
          id: found.id,
          name: found.name,
          fans: found.fans,
          albumCount: found.albumCount,
          ai: found.ai);
    }
    return null;
  }

  @override
  Future<CatalogueArtist?> artist(String artistId) async {
    if (!_offered()) return null;
    final answer = await _api.catalogue(
      'artists/${Uri.encodeComponent(artistId)}',
      query: const {'parts': ''},
    );
    return switch (answer) {
      Ok(:final value) => _artist(readMap(value['artist']) ?? const {}),
      Err() => null,
    };
  }

  @override
  Future<CatalogueAlbum?> album(String albumId) async {
    if (!_offered()) return null;
    final answer =
        await _api.catalogue('albums/${Uri.encodeComponent(albumId)}');
    return switch (answer) {
      Ok(:final value) => _album(readMap(value['album']) ?? const {}),
      Err() => null,
    };
  }

  @override
  Future<List<CatalogueTrack>> artistTopTracks(String artistId,
      {int limit = 10}) async {
    if (!_offered()) return const [];
    final answer = await _api.catalogue(
      'artists/${Uri.encodeComponent(artistId)}',
      query: const {'parts': 'popular'},
    );
    return switch (answer) {
      Ok(:final value) => _items(value['popular'], _track),
      Err() => const [],
    };
  }

  @override
  Future<List<CatalogueAlbum>> artistAlbums(
    String artistId, {
    String? artistName,
    int limit = 200,
  }) async {
    if (!_offered()) return const [];
    final answer = await _api.catalogue(
      'artists/${Uri.encodeComponent(artistId)}',
      query: const {'parts': 'releases'},
    );
    return switch (answer) {
      Ok(:final value) => _items(
          value['releases'],
          (j) => _album(j,
              fallbackArtistName: artistName, fallbackArtistId: artistId)),
      Err() => const [],
    };
  }

  @override
  Future<List<CatalogueTrack>> albumTracks(String albumId) async {
    if (!_offered()) return const [];
    final answer =
        await _api.catalogue('albums/${Uri.encodeComponent(albumId)}');
    return switch (answer) {
      Ok(:final value) => _items(value['tracks'], _track),
      Err() => const [],
    };
  }

  @override
  Future<CatalogueGenreChart> genreChart(int genreId) async {
    if (!_offered()) {
      return const CatalogueGenreChart(trouble: CatalogueTrouble.off);
    }
    final answer = await _api.catalogue('genres/$genreId');
    return switch (answer) {
      Ok(:final value) => CatalogueGenreChart(
          tracks: _items(value['tracks'], _track),
          artists: _items(value['artists'], _artist),
          albums: _items(value['albums'], _album),
          unavailable: _names(value['unavailable']),
        ),
      Err(:final failure) => CatalogueGenreChart(
          unavailable: const {'tracks', 'artists', 'albums'},
          trouble: _trouble(failure),
        ),
    };
  }

  // --------------------------------------------------------------- failures

  /// The server's failure as the quiet reason a screen words. Nothing is
  /// retried here (docs/17 section 7: no retry of a catalogue call) and no
  /// outside service is ever asked instead.
  static CatalogueTrouble _trouble(AppFailure failure) {
    Log.debug('catalogue',
        'the server answered no catalogue (${failure.runtimeType}): ${failure.message}');
    return switch (failure) {
      NotFoundFailure() => CatalogueTrouble.off,
      ServerFailure(:final code)
          when code == 'source_busy' ||
              code == 'rate_limited' ||
              code == 'server_busy' =>
        CatalogueTrouble.busy,
      _ => CatalogueTrouble.unreachable,
    };
  }

  // ---------------------------------------------------------------- mapping

  static Set<String> _names(Object? v) => {
        if (v is List)
          for (final name in v) '$name',
      };

  static List<T> _items<T>(
      Object? rows, T? Function(Map<String, dynamic>) map) {
    final out = <T>[];
    if (rows is! List) return out;
    for (final row in rows) {
      if (row is! Map) continue;
      final item = map(row.cast<String, dynamic>());
      if (item != null) out.add(item);
    }
    return out;
  }

  static CatalogueArtist? _artist(Map<String, dynamic> j) {
    final id = readString(j['id']);
    final name = readString(j['name']);
    if (id == null || name == null) return null;
    return CatalogueArtist(
      id: id,
      name: name,
      imageUrl: readString(j['picture']),
      fans: readInt(j['fans']),
      albumCount: readInt(j['albumCount']),
      ai: AiReport.fromJson(j['ai']),
    );
  }

  static CatalogueAlbum? _album(
    Map<String, dynamic> j, {
    String? fallbackArtistName,
    String? fallbackArtistId,
  }) {
    final id = readString(j['id']);
    final title = readString(j['title']);
    if (id == null || title == null) return null;
    final artists = readObjectList(j['artists']);
    final first = artists.isEmpty ? null : artists.first;
    return CatalogueAlbum(
      id: id,
      title: title,
      artistName:
          readString(first?['name']) ?? fallbackArtistName ?? 'Unknown artist',
      artistId: readString(first?['id']) ?? fallbackArtistId,
      coverUrl: readString(j['cover']),
      trackCount: readInt(j['trackCount']),
      year: readInt(j['year']),
      recordType: readString(j['recordType']),
      releaseDate: readString(j['releaseDate']),
      ai: AiReport.fromJson(j['ai']),
    );
  }

  /// One song in the server's catalogue shape (also how a song radio sends a song the server does not have).
  static CatalogueTrack? trackFrom(Map<String, dynamic> j) => _track(j);

  /// One release in the same shape (a shelf of new releases sends them).
  static CatalogueAlbum? albumFrom(Map<String, dynamic> j) => _album(j);

  static CatalogueTrack? _track(Map<String, dynamic> j) {
    final id = readString(j['id']);
    final title = readString(j['title']);
    if (id == null || title == null) return null;
    final artists = readObjectList(j['artists']);
    final first = artists.isEmpty ? null : artists.first;
    final album = readMap(j['album']);
    final durationMs = readInt(j['durationMs']);
    return CatalogueTrack(
      id: id,
      title: title,
      artistName: readString(first?['name']) ?? 'Unknown artist',
      artistId: readString(first?['id']),
      albumTitle: readString(album?['title']),
      albumId: readString(album?['id']),
      coverUrl: readString(j['cover']),
      duration: durationMs == null ? null : Duration(milliseconds: durationMs),
      isrc: readString(j['isrc']),
      trackNumber: readInt(j['trackNo']),
      discNumber: readInt(j['discNo']),
      ai: AiReport.fromJson(j['ai']),
    );
  }
}
