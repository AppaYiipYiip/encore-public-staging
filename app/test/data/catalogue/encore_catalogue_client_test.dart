import 'package:dio/dio.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/catalogue/encore_catalogue_client.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';

/// P2-12: the catalogue is the person's own server's. The phone asks its
/// Encore server's catalogue routes (`docs/17` "The catalogue") and never an
/// outside catalogue itself (ADR-R38). The shapes are the server's, mapped
/// once here to the app's own models.
void main() {
  late FakeEncoreServer server;
  late EncoreCatalogueClient client;

  EncoreApi apiOf(FakeEncoreServer server) => EncoreApi(
        dio: Dio()..httpClientAdapter = server.adapter,
        baseUrl: () => Uri.parse('http://server.test'),
        auth: () => const {},
      );

  setUp(() {
    server = FakeEncoreServer()
      ..catalogueArtists['1'] = {
        'id': '1',
        'name': 'Tool',
        'picture': 'https://pictures.example.com/tool.jpg',
        'fans': 1200,
        'albumCount': 5,
      }
      ..catalogueAlbums['10'] = {
        'id': '10',
        'title': 'Lateralus',
        'artists': [
          {'id': '1', 'name': 'Tool'}
        ],
        'cover': 'https://pictures.example.com/lateralus.jpg',
        'trackCount': 13,
        'year': 2001,
        'releaseDate': '2001-05-15',
        'recordType': 'album',
      }
      ..catalogueTracks['100'] = {
        'id': '100',
        'title': 'Schism',
        'artists': [
          {'id': '1', 'name': 'Tool'}
        ],
        'album': {'id': '10', 'title': 'Lateralus'},
        'cover': 'https://pictures.example.com/schism.jpg',
        'durationMs': 400000,
        'isrc': 'USABC0100001',
        'trackNo': 5,
        'discNo': 1,
      }
      ..catalogueGenres[152] = {
        'tracks': [
          {
            'id': '100',
            'title': 'Schism',
            'artists': [
              {'id': '1', 'name': 'Tool'}
            ],
            'album': {'id': '10', 'title': 'Lateralus'},
            'durationMs': 400000,
            'trackNo': 5,
            'discNo': 1,
          }
        ],
        'artists': [
          {'id': '1', 'name': 'Tool', 'picture': null, 'fans': 1200}
        ],
        'albums': [
          {
            'id': '10',
            'title': 'Lateralus',
            'artists': <Object?>[],
            'year': 2001
          }
        ],
      };
    client = EncoreCatalogueClient(api: apiOf(server));
  });

  test(
      'a library artist is one call, and a guessed namesake comes without a face',
      () async {
    server.libraryArtists['ar-1'] = ('1', 'overlap');
    server.libraryArtists['ar-2'] = ('1', 'fans');
    final sure = await client.libraryArtist('ar-1', 'Tool');
    expect((sure?.id, sure?.imageUrl != null), ('1', true));
    final guess = await client.libraryArtist('ar-2', 'Tool');
    expect((guess?.id, guess?.imageUrl), ('1', null));
    expect(await client.libraryArtist('ar-9', 'Nobody'), isNull);
  });

  test(
      'a search is ONE call of the server and its rows become the app\'s models',
      () async {
    final results = await client.search('tool');

    expect(server.catalogueCalls, ['search'],
        reason: 'one route for the three kinds, not one request per kind');
    final asked = server.adapter.requests.last.uri.queryParameters;
    expect(asked['q'], 'tool');
    expect(asked['types'], 'artists,albums,tracks');
    expect(asked['limit'], '8');

    expect(results.artists.single.id, '1');
    expect(results.artists.single.name, 'Tool');
    expect(results.artists.single.imageUrl,
        'https://pictures.example.com/tool.jpg',
        reason: 'the server\'s `picture` is the app\'s `imageUrl`');
    expect(results.artists.single.fans, 1200);
    expect(results.artists.single.albumCount, 5);

    final album = results.albums.single;
    expect(album.id, '10');
    expect(album.artistName, 'Tool');
    expect(album.artistId, '1');
    expect(album.coverUrl, 'https://pictures.example.com/lateralus.jpg');
    expect(album.year, 2001);
    expect(album.releaseDate, '2001-05-15');
    expect(album.recordType, 'album');
    expect(album.trackCount, 13);

    final track = results.tracks.single;
    expect(track.id, '100');
    expect(track.artistName, 'Tool');
    expect(track.artistId, '1');
    expect(track.albumId, '10');
    expect(track.albumTitle, 'Lateralus');
    expect(track.duration, const Duration(milliseconds: 400000),
        reason: 'the server sends milliseconds');
    expect(track.isrc, 'USABC0100001');
    expect(track.trackNumber, 5);
    expect(track.discNumber, 1);
    expect(track.videoId, isNull,
        reason: 'the server never names a video (B-86)');
  });

  test('looking one release up asks the server for albums only', () async {
    final albums = await client.searchAlbums('lateralus');
    expect(albums.single.title, 'Lateralus');
    expect(server.adapter.requests.last.uri.queryParameters['types'], 'albums',
        reason: 'one outside request for the server, not three');
  });

  test('an artist page is asked in parts: who, popular, releases', () async {
    final artist = await client.artist('1');
    expect(artist?.name, 'Tool');
    expect(server.adapter.requests.last.uri.queryParameters['parts'], '');

    final top = await client.artistTopTracks('1');
    expect(top.single.title, 'Schism');
    expect(
        server.adapter.requests.last.uri.queryParameters['parts'], 'popular');

    final releases = await client.artistAlbums('1', artistName: 'Tool');
    expect(releases.single.title, 'Lateralus');
    expect(
        server.adapter.requests.last.uri.queryParameters['parts'], 'releases');
    expect(server.catalogueCalls, ['artists/1', 'artists/1', 'artists/1']);
  });

  test('an album page gives the album and its songs', () async {
    final album = await client.album('10');
    expect(album?.title, 'Lateralus');
    final tracks = await client.albumTracks('10');
    expect(tracks.single.title, 'Schism');
    expect(server.catalogueCalls, ['albums/10', 'albums/10']);
  });

  test('a genre chart is one call', () async {
    final chart = await client.genreChart(152);
    expect(chart.tracks.single.title, 'Schism');
    expect(chart.artists.single.name, 'Tool');
    expect(chart.albums.single.title, 'Lateralus');
    expect(server.catalogueCalls, ['genres/152']);
  });

  test('a resting catalogue is busy, not an empty "nothing found"', () async {
    server.catalogueRetryAfterMs = 15000;

    final results = await client.search('tool');

    expect(results.trouble, CatalogueTrouble.busy);
    expect(results.unavailable, {'artists', 'albums', 'tracks'});
    expect(results.isEmpty, isTrue);
    expect(results.artists, isEmpty);
  });

  test('a catalogue switched off is said, quietly', () async {
    server.catalogueOff = true;

    final results = await client.search('tool');
    final chart = await client.genreChart(152);

    expect(results.trouble, CatalogueTrouble.off);
    expect(chart.trouble, CatalogueTrouble.off);
  });

  test('a server that does not list the catalogue is never asked', () async {
    final quiet = EncoreCatalogueClient(
      api: apiOf(server),
      catalogueOffered: () => false,
    );

    final results = await quiet.search('tool');
    final artist = await quiet.artist('1');

    expect(results.trouble, CatalogueTrouble.off);
    expect(artist, isNull);
    expect(server.catalogueCalls, isEmpty,
        reason: 'an app does without a feature the server does not list');
  });

  test('a server that cannot be reached gives a quiet reason, never a throw',
      () async {
    server.online = false;

    final results = await client.search('tool');
    final chart = await client.genreChart(152);
    final album = await client.album('10');

    expect(results.trouble, CatalogueTrouble.unreachable);
    expect(chart.trouble, CatalogueTrouble.unreachable);
    expect(album, isNull);
  });

  test('a thing the catalogue does not have is null, not an error', () async {
    expect(await client.artist('999'), isNull);
    expect(await client.album('999'), isNull);
  });

  test('a short query asks nothing at all', () async {
    expect(await client.search('t'), CatalogueResults.empty);
    expect(await client.searchArtists(' '), isEmpty);
    expect(server.catalogueCalls, isEmpty);
  });
}
