import 'catalogue_models.dart';

/// The catalogue that is not there: no server yet, or the kind of the server is
/// still being found out (and nothing may be asked before it is known, because
/// on an Encore server the phone must never ask an outside catalogue).
///
/// Every call is the quiet empty answer the screens already draw for "nothing
/// to show": no request, no throw, no spinner of its own.
class NoCatalogueClient implements CatalogueClient {
  const NoCatalogueClient();

  @override
  Future<CatalogueResults> search(String query, {int limit = 8}) async =>
      CatalogueResults.empty;

  @override
  Future<List<CatalogueArtist>> searchArtists(String query,
          {int limit = 5}) async =>
      const [];

  @override
  Future<List<CatalogueAlbum>> searchAlbums(String query,
          {int limit = 5}) async =>
      const [];

  @override
  Future<CatalogueArtist?> artist(String artistId) async => null;

  @override
  Future<CatalogueAlbum?> album(String albumId) async => null;

  @override
  Future<List<CatalogueTrack>> artistTopTracks(String artistId,
          {int limit = 10}) async =>
      const [];

  @override
  Future<List<CatalogueAlbum>> artistAlbums(
    String artistId, {
    String? artistName,
    int limit = 200,
  }) async =>
      const [];

  @override
  Future<List<CatalogueTrack>> albumTracks(String albumId) async => const [];

  @override
  Future<CatalogueGenreChart> genreChart(int genreId) async =>
      CatalogueGenreChart.empty;
}
