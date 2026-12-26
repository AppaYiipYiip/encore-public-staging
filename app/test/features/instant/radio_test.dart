import 'dart:async';

import 'package:drift/native.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/app/server_kind.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/encore/encore_writer.dart';
import 'package:encore/data/fetch/fetch_client.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/instant/instant_play.dart';
import 'package:encore/features/instant/radio.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/player/queue_sheet.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../../support/factories.dart';
import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

CatalogueTrack _t(String title, {String artist = 'The Lanterns'}) =>
    CatalogueTrack(id: 'c-$title', title: title, artistName: artist);

RadioItem _c(String title, {String artist = 'The Lanterns'}) =>
    RadioItem.catalogue(_t(title, artist: artist));

RadioItem _o(String id, String title, {String artist = 'Nora Vale'}) =>
    RadioItem.owned(EncoreRef(id: id, title: title, artists: [artist]));

/// The server's pages, by `seed/page`.
class _Source implements RadioSource {
  _Source(this.pages);

  final Map<String, Result<RadioPage>> pages;
  final List<String> asked = [];
  Future<void>? hold;

  /// The same for one question (`seed/page`).
  final Map<String, Future<void>> holds = {};

  @override
  Future<Result<RadioPage>> page(String seed, int page) async {
    asked.add('$seed/$page');
    await hold;
    await holds['$seed/$page'];
    return pages['$seed/$page'] ?? const Ok(RadioPage([]));
  }

  @override
  Future<TrackRow?> row(EncoreRef ref) async =>
      trackRow(ref.id, title: ref.title);
}

/// A server that can get every song (or none, while [resting]).
class _Backend implements InstantPlayBackend {
  bool resting = false;
  final List<String> started = [];

  @override
  Future<Result<FetchJob>> start(FetchRequest request) async {
    started.add(request.title);
    return Ok(resting
        ? const FetchJob(
            id: 'x',
            state: FetchState.failed,
            error: 'resting',
            message: 'resting')
        : FetchJob(
            id: request.title,
            state: FetchState.ready,
            songId: 'song-${request.title}'));
  }

  @override
  Future<Result<FetchJob>> status(String id) async =>
      throw UnimplementedError();
  @override
  Future<void> prepare(FetchRequest request) async {}
  @override
  Uri? streamUri(FetchJob job) => null;
  @override
  Uri? streamUrlFor(FetchRequest request) => null;
}

class _InAJam extends JamController {
  @override
  JamSession build() => inJam(snapshot(), code: 'ABCDE-FGHJK');
}

/// Alone in an empty Jam of one's own: what opening the Jam page makes.
class _AloneInAJam extends JamController {
  @override
  JamSession build() => inJam(snapshot(entries: const []), code: 'ABCDE-FGHJK');
}

Future<void> _wait() => Future<void>.delayed(const Duration(milliseconds: 60));

final _seed = trackRow('seed', title: 'Seed Song');

void main() {
  setUpAll(loadAppFonts);

  Future<
          ({
            AppDatabase db,
            FakePlaybackFacade facade,
            InstantController controller,
            _Backend backend,
          })>
      open(WidgetTester tester, _Source source,
          {Duration pause = Duration.zero,
          List<Override> more = const []}) async {
    final backend = _Backend();
    final app = await pumpApp(tester, overrides: [
      ...more,
      radioSourceProvider.overrideWith((ref) async => source),
      radioPauseProvider.overrideWithValue((_) => pause),
      instantPlayServiceProvider.overrideWith((ref) async => InstantPlayService(
            backend: backend,
            matcher: null,
            loadSong: (id) async => trackRow(id, title: id.substring(5)),
            delay: (_) async {},
          )),
    ]);
    app.facade.simulateQueue = true;
    final container =
        ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));
    return (
      db: app.db,
      facade: app.facade,
      controller: container.read(instantControllerProvider.notifier),
      backend: backend,
    );
  }

  /// Ends the radio's wait by letting the person play something else.
  Future<void> stop(FakePlaybackFacade facade) async {
    facade.emit(const PlaybackSnapshot(sourceId: 'album:other'));
    facade.emitQueue(QueueSnapshot(
        items: [QueueItem.fromTrack(trackRow('other'), uid: 999)],
        currentIndex: 0));
    await _wait();
  }

  List<String> queued(FakePlaybackFacade facade) =>
      [for (final i in facade.queue.items) i.title];

  testWidgets(
      'the song plays first, then what the server has and what it can get, a few ahead, each once',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([
        _c('Glass Orchard'),
        _o('mine', 'Shelf Copy'),
        _c('Seed Song', artist: _seed.artist!), // the seed, listed again
        _c('Glass Orchard (Remastered 2011)'),
        _c('Low Tide'),
        _c('Salt Road'),
        _c('Amber Coast'),
        _c('Northern Stair'),
        _c('Sixth Song'),
      ])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      expect(await s.controller.startRadio(_seed), isNull);
      await _wait();
      expect(s.facade.calls.first,
          'playTracks(1, start=0, source=Seed Song radio, shuffle=false)');
      expect(
          queued(s.facade),
          [
            'Seed Song',
            'Glass Orchard',
            'Shelf Copy',
            'Low Tide',
            'Salt Road',
            'Amber Coast',
          ],
          reason: 'five wait behind the one playing; no repeat');
      expect(s.backend.started, isNot(contains('Northern Stair')),
          reason: 'not asked for before the queue needs it');
      expect(s.controller.fetchingMore, isTrue,
          reason: 'Next on the last song waits for the next one');
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets(
      'without end: the next page, then a new start from a song the radio brought',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([_c('One')], next: 1)),
      'seed/1': Ok(RadioPage([_c('Two')])),
      'song-Two/0': Ok(RadioPage([_c('One'), _c('Three')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      expect(queued(s.facade), ['Seed Song', 'One', 'Two', 'Three']);
      expect(source.asked.take(3), ['seed/0', 'seed/1', 'song-Two/0']);
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets(
      'taking a song out, or adding one, does not end the radio; playing something else does',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      expect(queued(s.facade), hasLength(6));
      await s.facade.addToQueue(trackRow('extra'));
      final kept = [...s.facade.queue.items]..removeAt(2);
      kept.removeAt(2);
      s.facade.emitQueue(QueueSnapshot(items: kept, currentIndex: 0));
      await _wait();
      expect(queued(s.facade), hasLength(6), reason: 'filled up again');

      await stop(s.facade);
      final asked = s.backend.started.length;
      s.facade.advance();
      await _wait();
      expect(s.backend.started, hasLength(asked));
      expect(s.controller.fetchingMore, isFalse);
    });
    await closeApp(tester, s.db);
  });

  testWidgets(
      'a server that cannot get songs just now: the radio stops after a few, and says so',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
    });
    final s = await open(tester, source);
    s.backend.resting = true;
    final said = <String>[];
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed, say: said.add);
      await _wait();
    });
    expect(s.backend.started, hasLength(kRadioTries));
    expect(said, [kRadioStoppedLine]);
    expect(s.controller.fetchingMore, isFalse);
    await closeApp(tester, s.db);
  });

  testWidgets(
      'a short loss of the network does not end the radio while songs still wait',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 30; i++) _c('Song$i')])),
    });
    final s =
        await open(tester, source, pause: const Duration(milliseconds: 40));
    final said = <String>[];
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed, say: said.add);
      await _wait();
      expect(queued(s.facade), hasLength(6));
      s.backend.resting = true;
      s.facade.advance();
      await _wait();
      expect(s.backend.started.length, greaterThanOrEqualTo(5 + kRadioTries));
      s.backend.resting = false;
      await Future<void>.delayed(const Duration(milliseconds: 150));
      expect(queued(s.facade), hasLength(7), reason: 'filled again');
      expect(said, isEmpty);
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets('an empty Jam of one\'s own does not end the radio',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([_c('One'), _c('Two')])),
    });
    final s = await open(tester, source,
        more: [jamControllerProvider.overrideWith(_AloneInAJam.new)]);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      expect(queued(s.facade), ['Seed Song', 'One', 'Two']);
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets('an emptied queue ends the radio: nothing starts by itself',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      final asked = s.backend.started.length;
      s.facade.emitQueue(QueueSnapshot.empty);
      await _wait();
      expect(s.facade.queue.items, isEmpty);
      expect(s.backend.started, hasLength(asked));
      expect(s.controller.fetchingMore, isFalse);
    });
    await closeApp(tester, s.db);
  });

  testWidgets(
      'a paused phone adds nothing (another device may be playing this radio); playing again goes on',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      const paused = PlaybackSnapshot(sourceId: 'radio:seed');
      s.facade.emit(paused);
      s.facade.advance();
      await _wait();
      expect(queued(s.facade), hasLength(6));
      s.facade.emit(
          const PlaybackSnapshot(sourceId: 'radio:seed', isPlaying: true));
      await _wait();
      expect(queued(s.facade), hasLength(7));
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets('pages that bring nothing new are not asked for without end',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([_c('One')])),
      'song-One/0': Ok(RadioPage([_c('One')])),
      'seed/1': const Err(NetworkFailure('away')),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed, say: (_) {});
      await _wait();
    });
    expect(source.asked.length, lessThanOrEqualTo(kRadioTries + 1));
    expect(s.controller.fetchingMore, isFalse);
    await closeApp(tester, s.db);
  });

  testWidgets('a radio that cannot be made says why and changes nothing',
      (tester) async {
    for (final (answer, words) in <(Result<RadioPage>, String)>[
      (const Err(NetworkFailure('away')), kRadioUnreachableLine),
      (const Err(ServerFailure('busy', code: 'source_busy')), kRadioBusyLine),
      (const Err(NotFoundFailure('none')), kNoRadioLine),
      (const Ok(RadioPage([])), kNoRadioLine),
    ]) {
      final s = await open(tester, _Source({'seed/0': answer}));
      await tester.runAsync(() async {
        expect(await s.controller.startRadio(_seed), words);
      });
      expect(s.facade.calls, isEmpty, reason: 'what was playing stays');
      await closeApp(tester, s.db);
    }
  });

  testWidgets(
      'an answer that comes after the person started something else is dropped',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([_c('One')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      source.hold = Future<void>.delayed(const Duration(milliseconds: 80));
      final asked = s.controller.startRadio(_seed);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      await s.facade.playTracks([trackRow('other')], sourceId: 'album:other');
      expect(await asked, isNull);
    });
    expect(s.facade.calls, hasLength(1), reason: 'only their own song');
    await closeApp(tester, s.db);
  });

  testWidgets(
      'Clear in the queue ends the radio: nothing is added again until a radio is started',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
    });
    expect(queued(s.facade), hasLength(6));
    unawaited(showQueueSheet(tester.element(find.byType(Scaffold).first)));
    await settle(tester);
    await tester.tap(find.text('Clear'));
    await tester.runAsync(_wait);
    await settle(tester);
    expect(queued(s.facade), ['Seed Song']);
    expect(s.controller.fetchingMore, isFalse);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      expect(queued(s.facade), hasLength(6), reason: 'started again');
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  /// Two radios to choose from: the seed's and another song's.
  _Source two() => _Source({
        'seed/0': Ok(RadioPage([_c('One')])),
        'later/0': Ok(RadioPage([_c('Two')])),
      });
  final later = trackRow('later', title: 'Later Song');

  testWidgets('of two quick taps the later one plays, whatever answers first',
      (tester) async {
    for (final (firstMs, secondMs) in [(40, 80), (80, 40)]) {
      final source = two();
      final s = await open(tester, source);
      await tester.runAsync(() async {
        source.holds['seed/0'] =
            Future<void>.delayed(Duration(milliseconds: firstMs));
        source.holds['later/0'] =
            Future<void>.delayed(Duration(milliseconds: secondMs));
        final first = s.controller.startRadio(_seed);
        final second = s.controller.startRadio(later);
        expect(await first, isNull);
        expect(await second, isNull);
        await _wait();
        expect(queued(s.facade).take(2), ['Later Song', 'Two'],
            reason: 'the first answers after $firstMs ms');
        await stop(s.facade);
      });
      await closeApp(tester, s.db);
    }
  });

  testWidgets(
      'a second tap while the first radio is still loading its song wins',
      (tester) async {
    final source = two();
    final s = await open(tester, source);
    await tester.runAsync(() async {
      s.facade.holdPlay =
          Future<void>.delayed(const Duration(milliseconds: 80));
      source.holds['later/0'] =
          Future<void>.delayed(const Duration(milliseconds: 150));
      final first = s.controller.startRadio(_seed);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      final second = s.controller.startRadio(later);
      await Future.wait([first, second]);
      await _wait();
      expect(queued(s.facade).first, 'Later Song');
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  testWidgets(
      'a second radio that cannot be made leaves the first one going on',
      (tester) async {
    final source = _Source({
      'seed/0': Ok(RadioPage([for (var i = 1; i <= 20; i++) _c('Song$i')])),
      'later/0': const Err(NetworkFailure('away')),
    });
    final s = await open(tester, source);
    await tester.runAsync(() async {
      await s.controller.startRadio(_seed);
      await _wait();
      expect(await s.controller.startRadio(later), kRadioUnreachableLine);
      s.facade.advance();
      await _wait();
      expect(queued(s.facade), hasLength(7), reason: 'filled again');
      await stop(s.facade);
    });
    await closeApp(tester, s.db);
  });

  test('the server\'s answer is read: songs it has, and songs it can get', () {
    final page = RadioPage.fromJson({
      'items': [
        {
          'ref': {
            'id': 'sr_1',
            'title': 'Shelf Copy',
            'artists': ['Nora Vale']
          }
        },
        {
          'track': {
            'id': '21',
            'title': 'Glass Orchard',
            'artists': [
              {'id': '2', 'name': 'The Lanterns'}
            ],
            'durationMs': 200000
          }
        },
      ],
      'next': 1,
    });
    expect([for (final i in page.items) '${i.artist}: ${i.title}'],
        ['Nora Vale: Shelf Copy', 'The Lanterns: Glass Orchard']);
    expect(page.items.first.ref!.id, 'sr_1');
    expect(page.items.last.track!.duration, const Duration(seconds: 200));
    expect(page.next, 1);
  });

  test('a server song the phone has not heard of gets its library row',
      () async {
    final db = AppDatabase(NativeDatabase.memory());
    addTearDown(db.close);
    final serverId = await Seed.library(db);
    final writer = EncoreWriter(db, serverId, ownerName: 'nina');
    var added = 0;
    final source = ServerRadio(
      ask: (_, __) async => const Ok({'items': <Object>[]}),
      find: (id) => (db.select(db.tracks)
            ..where((t) => t.id.equals(id))
            ..where((t) => t.serverId.equals(serverId)))
          .getSingleOrNull(),
      add: (ref) {
        added++;
        return writer.upsertRefs([ref]);
      },
    );
    const ref = EncoreRef(id: 'sr_new', title: 'New', artists: ['Nora Vale']);
    expect((await source.row(ref))?.title, 'New');
    expect((await source.row(ref))?.id, 'sr_new');
    expect(added, 1);
  });

  group('the song menu', () {
    Future<({AppDatabase db, FakePlaybackFacade facade})> openMenu(
        WidgetTester tester,
        {ServerKind kind = ServerKind.encore,
        Set<String> features = const {'radio'},
        List<Override> more = const []}) async {
      final app = await pumpApp(tester, overrides: [
        serverKindProvider.overrideWithValue(kind),
        serverFeaturesProvider.overrideWith((ref) => Stream.value(features)),
        radioSourceProvider.overrideWith((ref) async => _Source({})),
        ...more,
      ]);
      GoRouter.of(tester.element(find.byType(Scaffold).first))
          .go('/home/album/al3');
      await settle(tester);
      await tester.tap(find.descendant(
          of: find.byType(TrackTile).first,
          matching: find.byIcon(Icons.more_vert_rounded)));
      await settle(tester);
      return (db: app.db, facade: app.facade);
    }

    testWidgets('has Start radio on a server that offers it', (tester) async {
      final app = await openMenu(tester);
      expect(find.text('Start radio'), findsOneWidget);
      await tester.tap(find.text('Start radio'));
      await settle(tester);
      expect(find.text(kNoRadioLine), findsOneWidget,
          reason: 'this server has nothing for it: said in words');
      expect(app.facade.calls, isEmpty);
      await closeApp(tester, app.db);
    });

    testWidgets('has no such entry on an older server or a plain one',
        (tester) async {
      for (final (kind, features) in <(ServerKind, Set<String>)>[
        (ServerKind.encore, {'catalogue'}),
        (ServerKind.encore, <String>{}),
        (ServerKind.plain, {'radio'}),
      ]) {
        final app = await openMenu(tester, kind: kind, features: features);
        expect(find.text('Add to queue'), findsOneWidget);
        expect(find.text('Start radio'), findsNothing, reason: '$features');
        await closeApp(tester, app.db);
      }
    });

    testWidgets('is still there in an empty Jam of one\'s own', (tester) async {
      final app = await openMenu(tester,
          more: [jamControllerProvider.overrideWith(_AloneInAJam.new)]);
      expect(find.text('Start radio'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('has no such entry in a Jam', (tester) async {
      final app = await openMenu(tester,
          more: [jamControllerProvider.overrideWith(_InAJam.new)]);
      expect(find.text('Start radio'), findsNothing);
      await closeApp(tester, app.db);
    });
  });
}
