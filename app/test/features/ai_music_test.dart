import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_instant.dart';
import 'package:encore/features/ai/ai_label.dart';
import 'package:encore/features/ai/ai_providers.dart';
import 'package:encore/features/instant/instant_play.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:encore/features/search/search_assembly.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_catalogue.dart';
import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// AI music on the phone (docs/17 "Reported as AI"): the server is told each catalogue song's number, "No AI music" is stored there,
/// and with it on a reported result is folded away in search and labelled when shown.
class _On extends NoAiMusic {
  @override
  Future<bool?> build() async => true;
}

void main() {
  setUpAll(loadAppFonts);

  test('a catalogue song is described with its number, an imported line not',
      () {
    Map<String, Object?> described(String id) =>
        EncoreInstantBackend.describe(InstantPlayService.requestFor(
            CatalogueTrack(id: id, title: 'Far Lantern', artistName: 'Ida')));
    expect(described('1234')['deezerId'], '1234');
    expect(described('import:7:3').containsKey('deezerId'), isFalse);
  });

  test('"No AI music" is stored on the server', () async {
    final server = FakeEncoreServer();
    final api = EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      deviceId: null,
    );
    final container =
        ProviderContainer(overrides: [aiApiProvider.overrideWithValue(api)]);
    addTearDown(container.dispose);
    container.listen(noAiMusicProvider, (_, __) {});
    expect(await container.read(noAiMusicProvider.future), isFalse);
    await container.read(noAiMusicProvider.notifier).choose(true);
    expect(server.noAiMusic, isTrue);
  });

  test('the player is told of a reported song it has from the library',
      () async {
    final server = FakeEncoreServer();
    final id = server.addRef('Far Lantern', 'Ida Fenn');
    server.refs[id]!['ai'] = {'source': 'list'};
    final container = ProviderContainer(overrides: [
      aiApiProvider.overrideWithValue(EncoreApi(
        dio: Dio()..httpClientAdapter = server.adapter,
        baseUrl: () => Uri.parse('http://home.test:4540'),
        auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
        deviceId: null,
      )),
    ]);
    addTearDown(container.dispose);
    container.listen(songAiProvider(id), (_, __) {});
    expect((await container.read(songAiProvider(id).future))?.source, 'list');
  });

  test('an artist and a song the person has are never folded away', () {
    const report = AiReport(source: 'list');
    final page = assembleSearch('lantern',
        local: const SearchResults(),
        catalogue: const CatalogueResults(
          artists: [
            CatalogueArtist(id: '9', name: 'Lantern', ai: report, albumCount: 1)
          ],
          ownedArtists: {'9': 'ar9'},
        ),
        hideReported: true);
    expect([page.top, ...page.artists], isNot(everyElement(isNull)));
  });

  test(
      'a library row is labelled only from the stored report, never from a name',
      () {
    const row = TrackRow(
      serverId: 1,
      id: 'sr_1',
      title: 'Far Lantern',
      artist: 'The Lanterns',
      fingerprint: 'f',
      audioKey: 'a',
      syncRun: 1,
      isRef: true,
      explicit: false,
      missing: false,
      aiJson: '{"source":"list"}',
    );
    expect(aiOfTrack(row)?.source, 'list');
    expect(aiOfTrack(row.copyWith(aiJson: const Value(null))), isNull);
  });

  test('a saved queue keeps the label, for a held song and for a bare ref', () {
    const report = '{"source":"list"}';
    const row = TrackRow(
      serverId: 1,
      id: 'sr_1',
      title: 'Far Lantern',
      fingerprint: 'f',
      audioKey: 'a',
      syncRun: 1,
      isRef: true,
      explicit: false,
      missing: false,
      aiJson: report,
    );
    final queue = QueueModel()
      ..replace([
        QueueItem.fromTrack(row, uid: 1),
        const QueueItem(
            uid: 2,
            id: 'sr_2',
            title: 'Near Lantern',
            remoteRef: true,
            aiJson: report),
      ], startIndex: 0, shuffle: false);
    final back = QueueModel()..restore(queue.toJson(), {'sr_1': row});
    expect([for (final i in back.items) i.aiJson], [report, report]);
  });

  test('a library row is never labelled because a catalogue name matches', () {
    const report = AiReport(source: 'list');
    final page = assembleSearch('luna',
        local: const SearchResults(artists: [
          ArtistRow(
              serverId: 1,
              id: 'ar9',
              name: 'Luna',
              albumCount: 1,
              fingerprint: 'f',
              syncRun: 1)
        ]),
        catalogue: const CatalogueResults(
          artists: [
            CatalogueArtist(id: '9', name: 'Luna', ai: report, albumCount: 1)
          ],
          ownedArtists: {'9': 'ar9'},
        ));
    final rows = [page.top, ...page.artists].whereType<ArtistHit>().toSet();
    expect(rows.map((r) => r.ai), [null]);
  });

  testWidgets('a reported song is folded away in search, and labelled on Show',
      (tester) async {
    final app = await pumpApp(tester, overrides: [
      noAiMusicProvider.overrideWith(_On.new),
      catalogueClientProvider
          .overrideWithValue(FakeCatalogue(const CatalogueResults(tracks: [
        CatalogueTrack(
            id: '1',
            title: 'Far Lantern',
            artistName: 'Ida Fenn',
            ai: AiReport(source: 'list')),
      ]))),
    ]);
    await tester.tap(find.text('Search').last);
    await settle(tester);
    await tester.enterText(find.byType(TextField), 'lantern');
    await tester.pump(const Duration(milliseconds: 600));
    await settle(tester);
    expect(find.text('Far Lantern'), findsNothing);

    await tester.tap(find.text('1 result reported as AI hidden'));
    await settle(tester);
    expect(find.text('Far Lantern'), findsWidgets);
    expect(find.textContaining('Reported as AI'), findsWidgets);
    await closeApp(tester, app.db);
  });
}
