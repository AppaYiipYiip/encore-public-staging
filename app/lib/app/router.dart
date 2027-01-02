import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/logger.dart';
import '../data/auth/credential_store.dart';
import '../data/catalogue/catalogue_models.dart';
import '../data/db/app_database.dart' show ServerRow;
import '../domain/invite_link.dart';
import '../features/auth/login_problem.dart';
import '../features/catalogue/catalogue_screens.dart';
import '../features/catalogue/genre_screen.dart';
import '../features/common/system_bar.dart';
import '../features/detail/detail_screens.dart';
import '../features/detail/edit_playlist_screen.dart';
import '../features/home/home_screen.dart';
import '../features/import/import_screen.dart';
import '../features/import/imported_playlist_screen.dart';
import '../features/jam/jam_screen.dart';
import '../features/library/library_screen.dart';
import '../features/news/news_screen.dart';
import '../features/onboarding/connect_screen.dart';
import '../features/onboarding/join_screen.dart';
import '../features/people/people_screen.dart';
import '../features/player/lyrics_screen.dart';
import '../features/player/now_playing_screen.dart';
import '../features/profiles/profiles_screen.dart';
import '../features/providers.dart';
import '../features/recs/mix_screen.dart';
import '../features/search/search_screen.dart';
import '../features/settings/equalizer_screen.dart';
import '../features/settings/household_settings_screen.dart';
import '../features/settings/notifications_screen.dart';
import '../features/settings/playback_settings_screen.dart';
import '../features/settings/requests_screen.dart';
import '../features/settings/settings_screens.dart';
import '../features/settings/your_server_screen.dart';
import '../features/shared_playlists/join_playlist_screen.dart';
import '../features/year/year_screen.dart';
import 'orientation_policy.dart';
import 'providers.dart';
import 'route_extra_codec.dart';
import 'shell.dart';

/// Detail routes are repeated under each tab so the bottom bar and
/// mini-player stay on screen while drilling down (see `Nav`).
List<RouteBase> _detailRoutes() => [
      GoRoute(
        path: 'album/:id',
        builder: (_, s) => AlbumScreen(albumId: s.pathParameters['id']!),
      ),
      GoRoute(
        path: 'import/:id',
        builder: (_, s) =>
            ImportedPlaylistScreen(importId: s.pathParameters['id']!),
      ),
      GoRoute(
        path: 'playlist/:id',
        builder: (_, s) => _PlaylistRoute(playlistId: s.pathParameters['id']!),
      ),
      GoRoute(
        path: 'artist/:id',
        builder: (_, s) => ArtistScreen(artistId: s.pathParameters['id']!),
      ),
      GoRoute(
        path: 'catalogue/album/:id',
        builder: (_, s) {
          final extra = s.extra;
          return CatalogueAlbumScreen(
            albumId: s.pathParameters['id']!,
            preloaded: extra is CatalogueAlbum ? extra : null,
          );
        },
      ),
      GoRoute(
        path: 'catalogue/artist/:id',
        builder: (_, s) {
          final extra = s.extra;
          return CatalogueArtistScreen(
            artistId: s.pathParameters['id']!,
            preloaded: extra is CatalogueArtist ? extra : null,
          );
        },
      ),
      GoRoute(
        path: 'catalogue/genre/:id',
        builder: (_, s) => CatalogueGenreScreen(
          genreId: int.parse(s.pathParameters['id']!),
          name: s.extra is String ? s.extra! as String : null,
        ),
      ),
      GoRoute(
        path: 'genre/:name',
        builder: (_, s) => GenreScreen(genre: s.pathParameters['name']!),
      ),
      GoRoute(path: 'liked', builder: (_, __) => const LikedScreen()),
      GoRoute(path: 'jam', builder: (_, __) => const JamScreen()),
      GoRoute(path: 'news', builder: (_, __) => const NewsScreen()),
      GoRoute(
          path: 'mix/:id',
          builder: (_, s) => MixScreen(mixId: s.pathParameters['id']!)),
      GoRoute(
        path: 'downloaded',
        builder: (_, __) => const DownloadedScreen(),
      ),
    ];

/// One page pushed outside the tab shell (a settings page): the space the phone's bottom system bar takes is given once, by
/// [SystemBarInset], never screen by screen (REQ-NFR-26).
///
/// The tab branches keep plain [GoRoute]s: inside the shell the
/// [NavigationBar] already handles the bar for the whole branch, and a second
/// inset there would lift the mini player and the tabs off the bottom.
GoRoute _fullScreen({
  required String path,
  required Widget Function(BuildContext, GoRouterState) builder,
  List<RouteBase> routes = const [],
}) =>
    GoRoute(
      path: path,
      pageBuilder: (context, state) => MaterialPage<void>(
        key: state.pageKey,
        name: state.name ?? state.path,
        arguments: <String, String>{
          ...state.pathParameters,
          ...state.uri.queryParameters,
        },
        restorationId: state.pageKey.value,
        child: SystemBarInset(child: builder(context, state)),
      ),
      routes: routes,
    );

/// The full-screen player and lyrics slide up from the bottom. They are NOT
/// wrapped in [SystemBarInset]: each draws its own tinted background to the
/// very bottom of the screen and keeps its content above the bar with a
/// [SafeArea]; a wrapper would put a strip of the theme colour under the tint.
Page<void> _slideUp(GoRouterState state, Widget child) =>
    CustomTransitionPage<void>(
      key: state.pageKey,
      child: child,
      transitionDuration: const Duration(milliseconds: 320),
      reverseTransitionDuration: const Duration(milliseconds: 260),
      transitionsBuilder: (context, animation, secondary, child) {
        final curved =
            CurvedAnimation(parent: animation, curve: Curves.easeOutCubic);
        return SlideTransition(
          position: Tween(begin: const Offset(0, 1), end: Offset.zero)
              .animate(curved),
          child: child,
        );
      },
    );

/// Where a navigation goes, given the saved server. The page that asks for a server is for a phone that has none, and for nothing else: a
/// database that did not answer is not "no server" (field test 2026-10-31: after a glimpse of public Wi-Fi the app opened on it, as if it
/// had forgotten the server, and after a restart it opened normally).
String? redirectFor({
  required AsyncValue<ServerRow?> server,
  required String location,
  required bool hasInviteLink,

  /// A browser's sign-ins (docs/36 section 2); null where a sign-in does not end with a tab.
  TabSignIn? tab,
}) {
  // A tab without a key for the profile it shows opens the sign-in page and nothing else: not a page, not Back, not a typed address.
  // While the profile is still being read it is enough that the tab holds no key at all, so nothing of a library flashes.
  if (tab != null) {
    final shown = server.value;
    final locked =
        shown != null ? !tab.has(shown.id) : server.isLoading && !tab.has(null);
    if (locked) return location == '/sign-in-again' ? null : '/sign-in-again';
    if (shown != null && location == '/sign-in-again') return '/home';
  }
  // Still reading the (local) database: stay put for a few milliseconds. Not answering is the same: wait, never conclude.
  if (server.isLoading) return null;
  if (server.hasError && server.value == null) {
    Log.warn('router', 'the saved server could not be read: ${server.error}');
    return null;
  }
  final configured = server.value != null;
  final onOnboarding = location == '/onboarding';
  // An invitation is opened by the app itself (docs/39 F3); it needs the
  // link it came with, so without one the person starts at the usual
  // sign-in.
  final onJoin = location == '/join';
  if (onJoin && !hasInviteLink) return '/onboarding';
  // Who's listening: only where somebody has signed in. (Adding another person opens the sign-in screens from there.)
  final onProfiles = location.startsWith('/profiles');
  if (!configured && !onOnboarding && !onJoin) {
    Log.info('router', 'no saved server: the page that asks for one opens');
    return '/onboarding';
  }
  if (configured && onOnboarding) return '/home';
  // An invitation opened on a device that already has somebody signed in adds that person (a shared tablet).
  if (configured && onJoin && !hasInviteLink) return '/home';
  if (onProfiles && !configured) return '/onboarding';
  return null;
}

/// Router is rebuilt-free: redirects react to the configured server.
final routerProvider = Provider<GoRouter>((ref) {
  final refresh = ValueNotifier<int>(0);
  ref.onDispose(refresh.dispose);
  ref.listen(activeServerProvider, (_, __) => refresh.value++);
  ref.listen(tabSignInEpochProvider, (_, __) => refresh.value++);

  final router = GoRouter(
    initialLocation: '/home',
    refreshListenable: refresh,
    // Keeps the join page's invitation across a refresh (the saved server changes while somebody is joining).
    extraCodec: const RouteExtraCodec(),
    redirect: (context, state) => redirectFor(
      server: ref.read(activeServerProvider),
      location: state.matchedLocation,
      hasInviteLink: state.extra is InviteLink,
      tab: ref.read(tabSignInProvider),
    ),
    routes: [
      _fullScreen(
        path: '/onboarding',
        builder: (_, __) => const ConnectScreen(),
      ),
      _fullScreen(
        path: '/sign-in-again',
        builder: (_, __) => const SignInAgainScreen(),
      ),
      _fullScreen(
        path: '/profiles',
        builder: (_, __) => const ProfilesScreen(),
        routes: [
          _fullScreen(
            path: 'add',
            builder: (_, __) => const ConnectScreen(adding: true),
          ),
        ],
      ),
      _fullScreen(
        path: '/join',
        builder: (_, state) => JoinScreen(link: state.extra! as InviteLink),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, shell) => AppShell(navigationShell: shell),
        branches: [
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/home',
              builder: (_, __) => const HomeScreen(),
              routes: _detailRoutes(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/search',
              builder: (_, __) => const SearchScreen(),
              routes: _detailRoutes(),
            ),
          ]),
          StatefulShellBranch(routes: [
            GoRoute(
              path: '/library',
              builder: (_, __) => const LibraryScreen(),
              routes: _detailRoutes(),
            ),
          ]),
        ],
      ),
      // A playlist link (N-56): the text that held it, when the app was opened with one.
      _fullScreen(
        path: '/join-playlist',
        builder: (_, state) => JoinPlaylistScreen(text: state.extra as String?),
      ),
      _fullScreen(
        path: '/edit-playlist/:id',
        builder: (_, state) =>
            EditPlaylistScreen(playlistId: state.pathParameters['id']!),
      ),
      // Full screen, above the tabs and the mini player: a sequence of cards.
      // Each draws its own colour to the very bottom (no [SystemBarInset]).
      GoRoute(path: '/year', builder: (_, __) => const YearInMusicScreen()),
      GoRoute(
        path: '/player',
        pageBuilder: (_, s) => _slideUp(
          s,
          const PlayerOrientation(child: NowPlayingScreen()),
        ),
      ),
      GoRoute(
        path: '/lyrics',
        pageBuilder: (_, s) => _slideUp(
          s,
          const PortraitRouteOrientation(child: LyricsScreen()),
        ),
      ),
      _fullScreen(
        path: '/settings',
        builder: (_, __) => const SettingsScreen(),
        routes: [
          _fullScreen(
            path: 'playback',
            builder: (_, __) => const PlaybackSettingsScreen(),
          ),
          _fullScreen(
            path: 'equalizer',
            builder: (_, __) => const EqualizerScreen(),
          ),
          _fullScreen(
            path: 'downloads',
            builder: (_, __) => const DownloadsSettingsScreen(),
          ),
          _fullScreen(
            path: 'sync',
            builder: (_, __) => const SyncSettingsScreen(),
          ),
          _fullScreen(
            path: 'home',
            builder: (_, __) => const HouseholdSettingsScreen(),
          ),
          _fullScreen(
            path: 'import',
            builder: (_, state) =>
                ImportScreen(sharedText: state.extra as String?),
          ),
          _fullScreen(
            path: 'requests',
            builder: (_, __) => const RequestsSettingsScreen(),
          ),
          _fullScreen(
            path: 'notifications',
            builder: (_, __) => const NotificationsSettingsScreen(),
          ),
          _fullScreen(
            path: 'server',
            builder: (_, __) => const YourServerScreen(),
          ),
          _fullScreen(
            path: 'people',
            builder: (_, __) => const PeopleScreen(),
          ),
          _fullScreen(
            path: 'lyrics',
            builder: (_, __) => const LyricsSettingsScreen(),
          ),
          _fullScreen(
            path: 'appearance',
            builder: (_, __) => const AppearanceSettingsScreen(),
          ),
          _fullScreen(
            path: 'about',
            builder: (_, __) => const AboutSettingsScreen(),
          ),
        ],
      ),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});

/// Opens a playlist under its current id (a playlist created on this phone
/// changes id when the server has accepted it).
class _PlaylistRoute extends ConsumerWidget {
  const _PlaylistRoute({required this.playlistId});

  final String playlistId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final id =
        ref.watch(resolvedPlaylistIdProvider(playlistId)).value ?? playlistId;
    return PlaylistScreen(key: ValueKey(id), playlistId: id);
  }
}
