@Tags(['wide'])
library;

import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart' show Value;
import 'package:encore/app/server_kind.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/fetch/fetch_client.dart';
import 'package:encore/data/fetch/import_models.dart';
import 'package:encore/data/requests/portal_client.dart';
import 'package:encore/data/requests/portal_discovery.dart';
import 'package:encore/domain/invite_link.dart';
import 'package:encore/features/catalogue/adding_music_help.dart';
import 'package:encore/features/common/collection_menu.dart';
import 'package:encore/features/common/playlist_actions.dart';
import 'package:encore/features/common/track_menu.dart';
import 'package:encore/features/import/import_providers.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/instant/instant_play.dart';
import 'package:encore/features/player/speed_sheet.dart';
import 'package:encore/features/requests/download_service_sheet.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/device_profile.dart' show scrollEverythingToTheEnd;
import '../support/factories.dart';
import '../support/fake_catalogue.dart';
import '../support/test_app.dart';

/// Every screen and sheet, at every width the app is laid out for, with the
/// longest realistic content and the largest text people use.
///
/// A layout error (an overflow) fails a widget test by itself, so each case
/// also asks for the exception: a screen that throws or overflows at one of
/// these widths is a finding. Tappable things that end up outside the screen
/// (a button clipped off its edge) are a finding too, found through the
/// semantics tree.
///
/// Widths (docs/07 section 4, profile E is the foldable/tablet):
/// * 360 - a small phone, portrait;
/// * 600 - a foldable, portrait;
/// * 840 - a tablet, portrait;
/// * 840 x 360 - the same width in landscape, the shortest room a screen gets.
/// Text is checked at 1.0 and at 2.0, the largest size Android offers.
///
/// A case known to fail today is kept with `skip: '<one line>'`: it is a
/// finding for the overflow task, not something to fix here.
void main() {
  setUpAll(loadAppFonts);

  for (final size in _sizes) {
    group('screens - ${size.name}', () {
      for (final entry in _screens.entries) {
        final known = _knownFailures[size.name]?[entry.key];
        testWidgets(known == null ? entry.key : '${entry.key} [skip: $known]',
            skip: known != null ? true : null, (tester) async {
          await _runAtScales(tester, entry.key, entry.value, size: size.size);
        });
      }
    });
  }

  for (final size in _sizes) {
    group('sheets - ${size.name}', () {
      for (final entry in _sheets.entries) {
        final known = _knownFailures[size.name]?[entry.key];
        testWidgets(known == null ? entry.key : '${entry.key} [skip: $known]',
            skip: known != null ? true : null, (tester) async {
          await _runAtScales(tester, entry.key, entry.value, size: size.size);
        });
      }
    });
  }
}

// ---------------------------------------------------------------------------
// The matrix
// ---------------------------------------------------------------------------

class _ScreenSize {
  const _ScreenSize(this.name, this.size);
  final String name;
  final Size size;
}

const _sizes = [
  _ScreenSize('phone portrait 360x800', Size(360, 800)),
  _ScreenSize('foldable portrait 600x960', Size(600, 960)),
  _ScreenSize('tablet portrait 840x1200', Size(840, 1200)),
  _ScreenSize('landscape 840x360', Size(840, 360)),
];

/// Cases that fail today, kept as findings for the overflow task:
/// size group -> test name -> the one line a skip shows.
const _knownFailures = <String, Map<String, String>>{
  'phone portrait 360x800': {
    'artist': 'the artist header overflows at 2x text (MediaCard column)',
    'genre': 'the genre page overflows at the bottom (15 px at 1x, 67 at 2x)',
    'year in music': 'the year page overflows to the right at 2x text (61 px)',
    'adding music help': 'the help sheet overflows (704 px at 2x text)',
    'download quality sheet': 'the quality sheet overflows (196 px at 2x)',
    'sign out dialog': 'the sign-out question overflows (192 px at 2x)',
  },
  'foldable portrait 600x960': {
    'artist': 'the artist header overflows at 2x text (MediaCard column)',
    'genre': 'the genre page overflows at the bottom (8.9 px at 1x, 61 at 2x)',
    'adding music help': 'the help sheet overflows (52 px at 2x text)',
  },
  'tablet portrait 840x1200': {
    'artist': 'the artist header overflows (3 errors at 1x, 5 at 2x)',
    'genre': 'the genre page overflows at the bottom (17 px at 1x, 69 at 2x)',
  },
  'landscape 840x360': {
    'artist': 'the artist header overflows at the end of the list',
    'genre': 'the genre page overflows (17 px at 1x, 2 errors at 2x)',
    'lyrics':
        'the lyrics screen overflows at the bottom (30 px at 1x, 128 at 2x)',
    'collection menu': 'the collection menu overflows (56 px at 1x, 128 at 2x)',
    'adding music help': 'the help sheet overflows (86 px at 1x, 612 at 2x)',
    'download quality sheet':
        'the quality sheet overflows (110 px at 1x, 436 at 2x)',
    'sign out dialog': 'the sign-out question overflows (160 px at 2x)',
    'library create sheet': 'the create sheet overflows (68 px at 2x)',
  },
};

/// What opens a screen: the app is already pumped when it runs.
typedef _Open = Future<void> Function(_RunningApp app);

class _Screen {
  const _Screen(this.open, {this.seeded = true, this.overrides, this.drain});

  final _Open open;
  final bool seeded;

  /// Built fresh for each run (fakes hold per-test state).
  final List<Override> Function()? overrides;

  /// Time to let run after the app is closed, for a screen whose background
  /// poll leaves one short timer behind by design.
  final Duration? drain;
}

// ---------------------------------------------------------------------------
// Running one screen
// ---------------------------------------------------------------------------

Future<void> _runAtScales(
  WidgetTester tester,
  String name,
  _Screen screen, {
  required Size size,
}) async {
  addTearDown(tester.platformDispatcher.clearAllTestValues);
  final problems = <String>[];
  for (final scale in const [1.0, 2.0]) {
    tester.platformDispatcher.textScaleFactorTestValue = scale;
    final app = await pumpApp(
      tester,
      size: size,
      seeded: screen.seeded,
      playing: samplePlaying(),
      overrides: screen.overrides?.call() ?? const [],
    );
    if (screen.seeded) await _seedLongContent(app.db, app.serverId);
    await settle(tester);
    try {
      final running = _RunningApp(tester, app.db);
      await screen.open(running);
      await settle(tester);

      final handle = tester.ensureSemantics();
      try {
        await tester.pump();
        final atOpen = _takeExceptions(tester);
        for (final e in atOpen) {
          problems.add('text ${scale}x threw: $e');
        }
        if (atOpen.isEmpty) {
          // A list builds a little past its viewport; that is not a clipped
          // button, it is one a scroll brings in. Judge with every list at its
          // end, where nothing may lie outside the screen any more.
          await scrollEverythingToTheEnd(tester);
          await tester.pump();
          final atEnd = _takeExceptions(tester);
          for (final e in atEnd) {
            problems.add('text ${scale}x threw at the end of a list: $e');
          }
          if (atEnd.isEmpty) {
            final outside = _tappablesOutside(tester, size);
            if (outside.isNotEmpty) {
              problems.add('text ${scale}x has tappables off screen: '
                  '${outside.join('; ')}');
            }
          }
        }
      } finally {
        handle.dispose();
      }
    } finally {
      await closeApp(tester, app.db);
      if (screen.drain != null) await tester.pump(screen.drain!);
      // Nothing a scale leaves behind may be read as the next one's finding.
      for (final e in _takeExceptions(tester)) {
        problems.add('text ${scale}x threw while closing: $e');
      }
    }
  }
  expect(problems, isEmpty,
      reason: '$name at ${size.width.toInt()}x${size.height.toInt()}');
}

/// Every exception the framework has held since the last look, in order.
List<String> _takeExceptions(WidgetTester tester) {
  final found = <String>[];
  for (var e = tester.takeException(); e != null; e = tester.takeException()) {
    found.add('$e');
  }
  return found;
}

class _RunningApp {
  _RunningApp(this.tester, this.db);

  final WidgetTester tester;
  final AppDatabase db;

  BuildContext get context => tester.element(find.byType(Scaffold).first);

  Future<void> go(String location, {Object? extra}) async {
    GoRouter.of(context).go(location, extra: extra);
    await settle(tester);
  }

  Future<void> tap(Finder finder) async {
    await tester.tap(finder);
    await settle(tester);
  }

  /// Scrolls the first vertical list until [finder] is in view.
  Future<void> scrollTo(Finder finder) async {
    await tester.scrollUntilVisible(finder, 200,
        scrollable: find.byType(Scrollable).first);
    await settle(tester);
  }

  /// Shows a sheet or dialog and leaves it open.
  Future<void> show(
      Future<Object?> Function(BuildContext context) opener) async {
    unawaited(opener(context));
    await settle(tester);
  }

  Future<TrackRow> track({int at = 0}) async =>
      (db.select(db.tracks)..limit(at + 1, offset: at)).getSingle();

  Future<List<TrackRow>> tracks(int count) =>
      (db.select(db.tracks)..limit(count)).get();

  Future<PlaylistRow> playlist() =>
      (db.select(db.playlists)..limit(1)).getSingle();
}

/// Everything tappable (a tap action in the semantics tree) whose rectangle
/// runs past the right or bottom edge of the screen. It is read with every
/// list at its end, so what is above or left of the viewport is cache a
/// scroll brings back, not a clipped button; past the end edge nothing can
/// be reached. The modal barrier and a scrim cover the whole screen on
/// purpose and are not counted.
List<String> _tappablesOutside(WidgetTester tester, Size size) {
  final owner = tester.binding.renderViews.first.owner?.semanticsOwner;
  final root = owner?.rootSemanticsNode;
  if (root == null) return const ['no semantics tree'];
  final dpr = tester.view.devicePixelRatio;
  final found = <String>[];

  void walk(SemanticsNode node, Matrix4 parent) {
    final transform = parent.clone();
    if (node.transform != null) transform.multiply(node.transform!);
    final data = node.getSemanticsData();
    if (!data.flagsCollection.isHidden) {
      if (data.hasAction(SemanticsAction.tap)) {
        final raw = MatrixUtils.transformRect(transform, node.rect);
        final rect = Rect.fromLTRB(
            raw.left / dpr, raw.top / dpr, raw.right / dpr, raw.bottom / dpr);
        final coversScreen =
            rect.height >= size.height * 0.8 && rect.width >= size.width * 0.8;
        final off =
            rect.right > size.width + 1 || rect.bottom > size.height + 1;
        if (!coversScreen && off) {
          final label = data.label.isEmpty ? '(no label)' : data.label;
          found.add('"$label" at '
              '${rect.left.toStringAsFixed(0)},${rect.top.toStringAsFixed(0)} '
              '${rect.width.toStringAsFixed(0)}x${rect.height.toStringAsFixed(0)}');
        }
      }
      node.visitChildren((child) {
        walk(child, transform);
        return true;
      });
    }
  }

  walk(root, Matrix4.identity());
  return found;
}

// ---------------------------------------------------------------------------
// Long, multilingual content
// ---------------------------------------------------------------------------

const _longArtist = 'The Cartographers of the Long Night Ensemble';
const _longAlbum =
    'A Field Guide to the Longest Night: Collected Recordings, 1998-2026 '
    '(Deluxe Anniversary Edition)';
const _longAlbumArabic =
    'دليل ميداني إلى أطول ليلة: تسجيلات مختارة من الشرق والغرب، الطبعة الكاملة';
const _longAlbumJapanese = '長い夜のための音楽・特別保存盤';

const _longTracks = [
  'Prelude for the Hours That Will Not End (Live at the Old Water Tower)',
  'مقدمة للساعات التي لا تنتهي — تسجيل حي من برج الماء القديم',
  '終わらない時間のための前奏曲（旧水道塔でのライブ録音）',
  'Ouvertüre für die Stunden ohne Ende (Live, vollständige Fassung)',
  'Prélude pour les heures qui ne finissent jamais (version intégrale)',
  'Preludio para las horas que no terminan (grabación en vivo)',
];

const _longPlaylist =
    'Late Night Listening for the Longest Drive Home, Vol. 3: Songs for the '
    'Hours Between Midnight and Morning';
const _longPlaylistComment =
    'A slow, quiet set for when the road is empty and the radio has nothing '
    'left to say.';

const _longServerName = 'الخادم الطويل الاسم في البيت — Home Music Server';

/// The library the seed has, plus the longest names people really have:
/// releases and songs in several scripts, a playlist with a long name and a
/// long description, and a server whose name does not fit on one line.
Future<void> _seedLongContent(AppDatabase db, int serverId) async {
  await (db.update(db.servers)..where((s) => s.id.equals(serverId)))
      .write(const ServersCompanion(name: Value(_longServerName)));
  await _addAwayAddress(db, serverId);

  const artistId = 'ar-long';
  await db.into(db.artists).insert(ArtistsCompanion.insert(
        serverId: serverId,
        id: artistId,
        name: _longArtist,
        albumCount: const Value(3),
      ));

  const albums = [
    (id: 'al-long', name: _longAlbum, genre: 'Post-Rock / Ambient'),
    (id: 'al-long-ar', name: _longAlbumArabic, genre: 'موسيقى عربية معاصرة'),
    (id: 'al-long-ja', name: _longAlbumJapanese, genre: '現代音楽'),
  ];
  for (final album in albums) {
    await db.into(db.albums).insert(AlbumsCompanion.insert(
          serverId: serverId,
          id: album.id,
          name: album.name,
          artistId: const Value(artistId),
          artist: const Value(_longArtist),
          year: const Value(2026),
          genre: Value(album.genre),
          songCount: const Value(6),
          durationSec: const Value(2400),
          createdAtMs: const Value(1760000000000),
        ));
    for (var i = 0; i < _longTracks.length; i++) {
      await db.into(db.tracks).insert(TracksCompanion.insert(
            serverId: serverId,
            id: '${album.id}-t$i',
            title: _longTracks[i],
            albumId: Value(album.id),
            artistId: const Value(artistId),
            album: Value(album.name),
            artist: const Value(_longArtist),
            trackNo: Value(i + 1),
            durationSec: const Value(240),
            suffix: const Value('flac'),
            bitRate: const Value(900),
          ));
    }
  }

  await db.into(db.playlists).insert(PlaylistsCompanion.insert(
        serverId: serverId,
        id: 'pl-long',
        name: _longPlaylist,
        comment: const Value(_longPlaylistComment),
        owner: const Value('you'),
        songCount: const Value(6),
        changedAtMs: const Value(1760000000000),
        entriesFetchedAtMs: const Value(1760000000000),
      ));
  for (var i = 0; i < _longTracks.length; i++) {
    await db.into(db.playlistEntries).insert(PlaylistEntriesCompanion.insert(
          serverId: serverId,
          playlistId: 'pl-long',
          position: i,
          trackId: 'al-long-t$i',
        ));
  }
}

/// A second address for the server ("away"), derived from the one the seed
/// saved - no address is written out here. The "remove an address" question
/// only exists when there is more than one.
Future<void> _addAwayAddress(AppDatabase db, int serverId) async {
  final server = await (db.select(db.servers)..limit(1)).getSingle();
  final saved =
      (jsonDecode(server.endpointsJson) as List).cast<Map<String, dynamic>>();
  if (saved.length > 1) return;
  final first = saved.first;
  final url = Uri.parse(first['url'] as String);
  await (db.update(db.servers)..where((s) => s.id.equals(serverId)))
      .write(ServersCompanion(
    endpointsJson: Value(jsonEncode([
      ...saved,
      {
        ...first,
        'label': 'Away',
        'url': url.replace(port: url.port + 1).toString()
      },
    ])),
  ));
}

// ---------------------------------------------------------------------------
// The catalogue (online) screens
// ---------------------------------------------------------------------------

List<Override> _catalogueOverrides() => [
      catalogueClientProvider.overrideWithValue(_longCatalogue()),
      requestBackendProvider.overrideWith((ref) async => _FakePortal()),
    ];

FakeCatalogue _longCatalogue() {
  const artist = CatalogueArtist(
      id: 'cat-ar', name: _longArtist, fans: 1234567, albumCount: 3);
  const album = CatalogueAlbum(
    id: 'cat-al',
    title: _longAlbum,
    artistName: _longArtist,
    artistId: 'cat-ar',
    year: 2026,
    trackCount: 6,
    recordType: 'album',
  );
  final tracks = [
    for (var i = 0; i < _longTracks.length; i++)
      CatalogueTrack(
        id: 'cat-t$i',
        title: _longTracks[i],
        artistName: _longArtist,
        artistId: 'cat-ar',
        albumTitle: _longAlbum,
        albumId: 'cat-al',
        duration: const Duration(minutes: 4, seconds: 5),
      ),
  ];
  final catalogue = FakeCatalogue(
      CatalogueResults(artists: [artist], albums: [album], tracks: tracks));
  return catalogue
    ..artistsById['cat-ar'] = artist
    ..albumsById['cat-al'] = album
    ..tracksByAlbum['cat-al'] = tracks
    ..topTracksByArtist['cat-ar'] = tracks
    ..albumsByArtist['cat-ar'] = [album]
    ..genreCharts[7] =
        CatalogueGenreChart(albums: [album], artists: [artist], tracks: tracks);
}

// ---------------------------------------------------------------------------
// The screens
// ---------------------------------------------------------------------------

final _screens = <String, _Screen>{
  'home': _Screen((app) => app.go('/home')),
  'search': _Screen((app) => app.go('/search')),
  'search results': _Screen((app) async {
    await app.go('/search');
    await app.tester.enterText(find.byType(TextField), _longArtist);
    await app.tester.pump(const Duration(milliseconds: 150));
    await settle(app.tester);
  }),
  'library': _Screen((app) => app.go('/library')),
  'album': _Screen((app) => app.go('/home/album/al-long')),
  'playlist': _Screen((app) => app.go('/home/playlist/pl-long')),
  'artist': _Screen((app) => app.go('/home/artist/ar-long')),
  'genre': _Screen((app) => app.go('/home/genre/موسيقى عربية معاصرة')),
  'liked songs': _Screen((app) => app.go('/home/liked')),
  'downloaded': _Screen((app) => app.go('/home/downloaded')),
  'news': _Screen((app) => app.go('/home/news')),
  'year in music': _Screen((app) => app.go('/home/year')),
  'jam': _Screen((app) => app.go('/home/jam')),
  'now playing': _Screen((app) => app.go('/player')),
  'lyrics': _Screen((app) => app.go('/lyrics')),
  'settings': _Screen((app) => app.go('/settings')),
  'settings playback': _Screen((app) => app.go('/settings/playback')),
  'settings equalizer': _Screen((app) => app.go('/settings/equalizer')),
  'settings downloads': _Screen((app) => app.go('/settings/downloads')),
  'settings sync': _Screen((app) => app.go('/settings/sync')),
  'settings household': _Screen((app) => app.go('/settings/home')),
  'settings import': _Screen((app) => app.go('/settings/import')),
  'settings import (Encore server)': _Screen(
    (app) => app.go('/settings/import'),
    overrides: () => [serverKindProvider.overrideWithValue(ServerKind.encore)],
  ),
  'settings import (playlist service)': _Screen(
    (app) => app.go('/settings/import'),
    overrides: () =>
        [playlistImportBackendProvider.overrideWithValue(_Import())],
  ),
  'settings requests': _Screen((app) => app.go('/settings/requests')),
  'settings notifications': _Screen((app) => app.go('/settings/notifications')),
  'settings your server': _Screen((app) => app.go('/settings/server')),
  'settings people': _Screen((app) => app.go('/settings/people')),
  'settings lyrics': _Screen((app) => app.go('/settings/lyrics')),
  'settings appearance': _Screen((app) => app.go('/settings/appearance')),
  'settings about': _Screen((app) => app.go('/settings/about')),
  'diagnostics': _Screen(
    (app) async {
      await app.go('/settings/about');
      await app.scrollTo(find.text('Diagnostics'));
      await app.tap(find.text('Diagnostics'));
    },
    // The background-run line polls every 5 s; the page ends the loop, but a
    // poll already waiting keeps one timer until its next tick.
    drain: const Duration(seconds: 6),
  ),
  'you drawer': _Screen((app) => app.tap(find.byType(CircleAvatar).first)),
  'onboarding': _Screen((app) => app.go('/onboarding'), seeded: false),
  'sign in again': _Screen((app) => app.go('/sign-in-again')),
  'profiles': _Screen((app) => app.go('/profiles')),
  'profiles add': _Screen((app) => app.go('/profiles/add')),
  'join invitation': _Screen((app) => app.go('/join',
      extra: InviteLink(
          server: Uri.parse('https://music.example.org'), code: 'invite1'))),
  'catalogue album': _Screen(
    (app) => app.go('/home/catalogue/album/cat-al'),
    overrides: _catalogueOverrides,
  ),
  'catalogue artist': _Screen(
    (app) => app.go('/home/catalogue/artist/cat-ar'),
    overrides: _catalogueOverrides,
  ),
  'catalogue genre': _Screen(
    (app) => app.go('/home/catalogue/genre/7'),
    overrides: _catalogueOverrides,
  ),
  'imported playlist': _Screen(
    (app) async {
      final container = ProviderScope.containerOf(app.context);
      await app.tester
          .runAsync(() => container.read(instantPlayServiceProvider.future));
      await app.go('/home/import/aaaaaaaaaaaa');
    },
    overrides: () => [
      playlistImportBackendProvider.overrideWithValue(_Import()),
      instantAvailableProvider.overrideWithValue(true),
      instantPlayServiceProvider.overrideWith((ref) async => _instantService()),
    ],
  ),
};

// ---------------------------------------------------------------------------
// The sheets and dialogs
// ---------------------------------------------------------------------------

final _sheets = <String, _Screen>{
  'queue sheet': _Screen((app) async {
    await app.go('/player');
    await app.tap(find.byTooltip('Queue'));
  }),
  'sleep timer sheet': _Screen((app) async {
    await app.go('/player');
    await app.tap(find.byTooltip('More options'));
    await app.tap(find.text('Sleep timer'));
  }),
  'devices sheet': _Screen((app) async {
    await app.go('/player');
    await app.tap(find.text('This phone'));
  }),
  'track menu': _Screen((app) async {
    final track = await app.track();
    await app.show((context) => showTrackMenu(context, track));
  }),
  'collection menu': _Screen((app) async {
    final tracks = await app.tracks(6);
    final playlist = await app.playlist();
    await app.show((context) => showCollectionMenu(
          context,
          title: _longPlaylist,
          tracks: tracks,
          playlist: playlist,
        ));
  }),
  'add to playlist sheet': _Screen((app) async {
    final tracks = await app.tracks(3);
    await app.show((context) => showAddToPlaylistSheet(
          context,
          trackIds: [for (final t in tracks) t.id],
          suggestedName: _longPlaylist,
        ));
  }),
  'playlist name dialog': _Screen((app) => app.show((context) =>
      promptPlaylistName(context,
          initial: _longPlaylist, confirmLabel: 'Save'))),
  'delete playlist dialog': _Screen((app) async {
    final playlist = await app.playlist();
    await app.show((context) => confirmDeletePlaylist(context, playlist));
  }),
  'speed sheet': _Screen((app) => app.show(showSpeedSheet)),
  'adding music help': _Screen((app) =>
      app.show((context) => showAddingMusicHelp(context, instant: true))),
  'download service sheet': _Screen(
    (app) => app.show(showDownloadServiceSheet),
    overrides: () => [
      portalDiscoveryProvider.overrideWithValue(_FakeDiscovery()),
      portalClientFactoryProvider.overrideWithValue(({
        required Uri baseUrl,
        required String username,
        required String password,
      }) =>
          _FakePortal()),
      importBackendProvider.overrideWith((ref) async => null),
      portalOverviewProvider.overrideWith((ref) => Stream.value(null)),
    ],
  ),
  'download quality sheet': _Screen((app) async {
    await app.go('/settings/downloads');
    await app.tap(find.text('Quality').first);
  }),
  'storage limit dialog': _Screen((app) async {
    await app.go('/settings/downloads');
    await app.scrollTo(find.text('Storage limit'));
    await app.tap(find.text('Storage limit'));
  }),
  'background sync dialog': _Screen((app) async {
    await app.go('/settings/sync');
    await app.tap(find.text('Sync while the app is closed'));
  }),
  'add address dialog': _Screen((app) async {
    await app.go('/settings/server');
    await app.scrollTo(find.text('Add an address'));
    await app.tap(find.text('Add an address'));
  }),
  'remove address dialog': _Screen((app) async {
    await app.go('/settings/server');
    await app.scrollTo(find.byTooltip('Remove Home'));
    await app.tap(find.byTooltip('Remove Home'));
  }),
  'sign out dialog': _Screen((app) async {
    await app.go('/settings');
    await app.scrollTo(find.text('Sign out'));
    await app.tap(find.text('Sign out'));
  }),
  'library create sheet': _Screen((app) async {
    await app.go('/library');
    await app.tap(find.byTooltip('Create'));
  }),
};

// ---------------------------------------------------------------------------
// Fakes
// ---------------------------------------------------------------------------

/// The download service as tests see it: nothing answers next to the server.
class _FakeDiscovery extends PortalDiscovery {
  _FakeDiscovery() : super(probe: PortalProbe());

  @override
  Future<List<Uri>> findNearby(Iterable<Uri> candidates) async => const [];

  @override
  Future<List<Uri>> searchNetwork(
    Uri around, {
    int port = PortalDiscovery.defaultPort,
    Set<String> alreadyAsked = const {},
    void Function(int done, int total)? onProgress,
    bool Function()? isCancelled,
  }) async =>
      const [];
}

class _FakePortal implements RequestBackend {
  @override
  Future<Result<String>> check() async => const Ok('you');

  @override
  Future<Result<RequestReceipt>> request({
    required String artist,
    String? album,
  }) async =>
      const Ok(RequestReceipt(kind: 'album', name: 'the album'));

  @override
  Future<Result<PortalOverview>> overview() async => const Ok(PortalOverview());
}

/// The import as the app reads it while it runs: long, multilingual songs, a
/// few already in the library, a few still coming, one that could not be had.
class _Import implements PlaylistImportBackend {
  List<ImportSong> songs = [
    for (var i = 0; i < _longTracks.length; i++)
      ImportSong(
        title: _longTracks[i],
        artist: _longArtist,
        state: i.isEven ? ImportSongState.ready : ImportSongState.waiting,
        durationSec: 240,
      ),
    const ImportSong(
      title: 'المقطوعة المفقودة — لا يوجد تسجيل مطابق',
      artist: _longArtist,
      state: ImportSongState.missing,
      reason: 'not_found',
      message: 'Nothing matching was found.',
    ),
  ];

  ImportJob job() => ImportJob(
        id: 'aaaaaaaaaaaa',
        name: _longPlaylist,
        kind: 'playlist',
        state: ImportState.running,
        total: songs.length,
        done: songs.where((s) => s.state != ImportSongState.waiting).length,
        added: songs.where((s) => s.state == ImportSongState.ready).length,
        missing: songs.where((s) => s.state == ImportSongState.missing).length,
        playlistId: 'pl-long',
        playlistReady: true,
        songs: songs,
        updatedAt: 0,
      );

  @override
  Future<Result<ImportJob>> importStatus(String id,
          {bool songs = false}) async =>
      Ok(job());

  @override
  Future<Result<List<ImportJob>>> imports() async => Ok([job()]);

  @override
  Future<Result<ImportJob>> skipSongs(String id, List<int> indexes) async =>
      Ok(job());

  @override
  Future<Result<ImportedPlaylist>> readPlaylist(String url) =>
      throw UnimplementedError();

  @override
  Future<Result<ImportJob>> startImport({
    required String name,
    required String source,
    required List<ImportedTrack> tracks,
    bool liked = false,
  }) =>
      throw UnimplementedError();

  @override
  Future<Result<ImportJob>> cancelImport(String id) =>
      throw UnimplementedError();
}

/// The "play any song" service, for the imported playlist's Play button.
class _Songs implements InstantPlayBackend {
  @override
  Future<void> prepare(FetchRequest request) async {}

  @override
  Future<Result<FetchJob>> start(FetchRequest request) async =>
      Ok(FetchJob(id: 'j1', state: FetchState.ready, songId: 'song-1'));

  @override
  Future<Result<FetchJob>> status(String id) async =>
      Ok(FetchJob(id: id, state: FetchState.ready));

  @override
  Uri? streamUrlFor(FetchRequest request) => null;

  @override
  Uri? streamUri(FetchJob job) => null;
}

InstantPlayService _instantService() => InstantPlayService(
      backend: _Songs(),
      matcher: null,
      loadSong: (id) async => trackRow(id, title: id),
      pollEvery: Duration.zero,
      delay: (_) async {},
    );
