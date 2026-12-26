import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/features/catalogue/catalogue_providers.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_catalogue.dart';

void main() {
  test('artist play list includes each release in catalogue order once',
      () async {
    final catalogue = FakeCatalogue();
    catalogue.albumsByArtist['artist-1'] = const [
      CatalogueAlbum(
          id: 'release-new',
          title: 'New',
          artistName: 'Cedar Line',
          year: 2025),
      CatalogueAlbum(
          id: 'release-old',
          title: 'Old',
          artistName: 'Cedar Line',
          year: 2021),
    ];
    catalogue.tracksByAlbum['release-new'] = const [
      CatalogueTrack(id: 'song-2', title: 'Second', artistName: 'Cedar Line'),
      CatalogueTrack(
          id: 'song-shared', title: 'Shared', artistName: 'Cedar Line'),
    ];
    catalogue.tracksByAlbum['release-old'] = const [
      CatalogueTrack(id: 'song-1', title: 'First', artistName: 'Cedar Line'),
      CatalogueTrack(
          id: 'song-shared', title: 'Shared', artistName: 'Cedar Line'),
    ];
    final tracks =
        await catalogueArtistTracks(catalogue, 'artist-1', 'Cedar Line');

    expect(
        tracks.map((track) => track.id), ['song-2', 'song-shared', 'song-1']);
    expect(catalogue.lookups,
        ['albums:artist-1', 'tracks:release-new', 'tracks:release-old']);
  });
}
