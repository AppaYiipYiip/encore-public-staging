import 'package:flutter/foundation.dart';

import '../../domain/text_match.dart';

/// Who reports something as made with AI (docs/17 "Reported as AI"). No report, no object: that never means people made it.
@immutable
class AiReport {
  const AiReport({required this.source, this.evidence, this.date});

  /// `list` (shipped with the server), `server` (its owner) or `you`.
  final String source;
  final String? evidence;
  final String? date;

  static AiReport? fromJson(Object? json) {
    if (json is! Map) return null;
    final source = json['source'];
    if (source is! String) return null;
    final evidence = json['evidence'];
    final date = json['date'];
    return AiReport(
        source: source,
        evidence: evidence is String ? evidence : null,
        date: date is String ? date : null);
  }
}

/// An artist in the public music catalogue (not necessarily in the library).
@immutable
class CatalogueArtist {
  const CatalogueArtist({
    required this.id,
    required this.name,
    this.imageUrl,
    this.fans,
    this.albumCount,
    this.ai,
  });

  final AiReport? ai;
  final String id;
  final String name;
  final String? imageUrl;
  final int? fans;
  final int? albumCount;
}

/// Several artists may have the name that was typed (the catalogue has five
/// called "Raid": one with 36,000 fans, four with a handful, listed in that
/// order of its choosing). The ones named exactly like the query come first,
/// the best known of them first, so the artist people mean is the first row;
/// the rest keep the catalogue's own order (a typo correction stays on top).
List<CatalogueArtist> rankNamesakes(
    String query, List<CatalogueArtist> artists) {
  final wanted = normalizeForMatch(query, dropEdition: false);
  bool named(CatalogueArtist a) =>
      normalizeForMatch(a.name, dropEdition: false) == wanted;
  final same = artists.where(named).toList()
    ..sort((a, b) => (b.fans ?? 0).compareTo(a.fans ?? 0));
  return [...same, ...artists.where((a) => !named(a))];
}

@immutable
class CatalogueAlbum {
  const CatalogueAlbum({
    required this.id,
    required this.title,
    required this.artistName,
    this.artistId,
    this.coverUrl,
    this.trackCount,
    this.year,
    this.recordType,
    this.releaseDate,
    this.ai,
  });

  final AiReport? ai;
  final String id;
  final String title;
  final String artistName;
  final String? artistId;
  final String? coverUrl;
  final int? trackCount;
  final int? year;

  /// Full release date as the catalogue gives it (`2026-10-09`), when known.
  final String? releaseDate;

  /// `album` | `ep` | `single` | `compile`.
  final String? recordType;
}

/// The catalogue's own number of a song, when [id] is one: ids are Deezer's, digits only (docs/17); an imported line's (`import:...`) is not.
String? deezerSongId(String id) => RegExp(r'^\d+$').hasMatch(id) ? id : null;

@immutable
class CatalogueTrack {
  const CatalogueTrack({
    required this.id,
    required this.title,
    required this.artistName,
    this.artistId,
    this.albumTitle,
    this.albumId,
    this.coverUrl,
    this.duration,
    this.isrc,
    this.trackNumber,
    this.discNumber,
    this.videoId,
    this.officialVideo = false,
    this.ai,
  });

  final AiReport? ai;
  final String id;
  final String title;
  final String artistName;
  final String? artistId;
  final String? albumTitle;
  final String? albumId;
  final String? coverUrl;
  final Duration? duration;
  final String? isrc;

  /// Position on its release (`track_position` / `disk_number`).
  final int? trackNumber;
  final int? discNumber;

  /// A song from an imported playlist knows the YouTube video the playlist
  /// saved ([officialVideo]: YouTube's own upload of it); fetching uses that
  /// instead of searching.
  final String? videoId;
  final bool officialVideo;
}

/// Why a catalogue answer is missing what was asked: the reason a screen words
/// instead of showing an empty list that would mean "nothing found".
enum CatalogueTrouble {
  /// The catalogue is switched off on this server (its Host turned it off),
  /// or this server has no catalogue at all (an older one).
  off,

  /// The catalogue could not be asked just now (it is resting, or this person
  /// is asking too much): try again later.
  busy,

  /// The server (or the line to it) did not answer.
  unreachable,
}

@immutable
class CatalogueResults {
  const CatalogueResults({
    this.artists = const [],
    this.albums = const [],
    this.tracks = const [],
    this.ownedArtists = const {},
    this.unavailable = const {},
    this.trouble,
  });

  static const CatalogueResults empty = CatalogueResults();

  final List<CatalogueArtist> artists;
  final List<CatalogueAlbum> albums;
  final List<CatalogueTrack> tracks;

  /// The kinds the catalogue could not be asked for (the server's words:
  /// `artists`, `albums`, `tracks`). Their lists are empty for that reason, not
  /// because nothing was found: a screen must not say "No results".
  final Set<String> unavailable;

  /// Why the answer is missing (or partly missing), when it is.
  final CatalogueTrouble? trouble;

  /// Catalogue artist id -> library artist id, for the artists the library
  /// has. Such an artist is *kept* in [artists] (its page shows what is
  /// missing); only one catalogue artist per name is marked, so a namesake
  /// the library does not have stays a separate, unowned artist.
  final Map<String, String> ownedArtists;

  bool get isEmpty => artists.isEmpty && albums.isEmpty && tracks.isEmpty;

  int get length => artists.length + albums.length + tracks.length;

  /// The same answer with nothing of an artist reported as AI.
  CatalogueResults withoutReportedAsAi() => CatalogueResults(
        artists: [
          for (final a in artists)
            if (a.ai == null) a,
        ],
        albums: [
          for (final a in albums)
            if (a.ai == null) a,
        ],
        tracks: [
          for (final t in tracks)
            if (t.ai == null) t,
        ],
        ownedArtists: ownedArtists,
        unavailable: unavailable,
        trouble: trouble,
      );
}

/// What is on top in one genre: the songs, artists and albums people play.
@immutable
class CatalogueGenreChart {
  const CatalogueGenreChart({
    this.tracks = const [],
    this.artists = const [],
    this.albums = const [],
    this.unavailable = const {},
    this.trouble,
  });

  static const CatalogueGenreChart empty = CatalogueGenreChart();

  final List<CatalogueTrack> tracks;
  final List<CatalogueArtist> artists;
  final List<CatalogueAlbum> albums;

  /// The parts the catalogue could not be asked for (the server's words:
  /// `tracks`, `artists`, `albums`), empty for that reason.
  final Set<String> unavailable;

  /// Why the chart is missing (or partly missing), when it is.
  final CatalogueTrouble? trouble;

  bool get isEmpty => tracks.isEmpty && artists.isEmpty && albums.isEmpty;
}

/// The catalogue's genres (Deezer's ids), with English names: the catalogue
/// names them in the language of its caller's country.
const List<({int id, String name})> kCatalogueGenres = [
  (id: 132, name: 'Pop'),
  (id: 116, name: 'Rap / Hip Hop'),
  (id: 152, name: 'Rock'),
  (id: 113, name: 'Dance'),
  (id: 165, name: 'R&B'),
  (id: 85, name: 'Alternative'),
  (id: 106, name: 'Electro'),
  (id: 464, name: 'Metal'),
  (id: 129, name: 'Jazz'),
  (id: 98, name: 'Classical'),
  (id: 169, name: 'Soul & Funk'),
  (id: 153, name: 'Blues'),
  (id: 466, name: 'Folk'),
  (id: 144, name: 'Reggae'),
  (id: 197, name: 'Latin'),
  (id: 2, name: 'African music'),
  (id: 12, name: 'Arabic music'),
  (id: 16, name: 'Asian music'),
  (id: 75, name: 'Brazilian music'),
  (id: 81, name: 'Indian music'),
  (id: 52, name: 'French chanson'),
  (id: 173, name: 'Films & games'),
  (id: 95, name: 'Kids'),
];

/// Lookup of music that is *not* (necessarily) in the user's library.
abstract interface class CatalogueClient {
  Future<CatalogueResults> search(String query, {int limit = 8});

  /// Only the artists whose name matches [query] (the full [search] also asks for albums and songs).
  Future<List<CatalogueArtist>> searchArtists(String query, {int limit = 5});

  /// Only the albums that match [query]: for looking one release up, where the full [search] would cost three requests.
  Future<List<CatalogueAlbum>> searchAlbums(String query, {int limit = 5});

  /// One artist / album by catalogue id (`null` when unknown or offline).
  Future<CatalogueArtist?> artist(String artistId);
  Future<CatalogueAlbum?> album(String albumId);

  Future<List<CatalogueTrack>> artistTopTracks(String artistId,
      {int limit = 10});

  /// Releases of an artist. The catalogue omits the artist on each release
  /// of this list, so [artistName] fills it in.
  Future<List<CatalogueAlbum>> artistAlbums(
    String artistId, {
    String? artistName,
    int limit = 200,
  });
  Future<List<CatalogueTrack>> albumTracks(String albumId);

  /// What is on top in a genre (empty when offline).
  Future<CatalogueGenreChart> genreChart(int genreId);
}
