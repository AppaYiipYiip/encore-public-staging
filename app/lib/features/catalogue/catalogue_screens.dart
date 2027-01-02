import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../app/server_kind.dart';
import '../../core/perf.dart';
import '../../data/catalogue/catalogue_models.dart';
import '../../data/repos/downloads_repository.dart';
import '../../design/tokens.dart';
import '../../domain/blocked_artists.dart';
import '../ai/ai_label.dart';
import '../ai/ai_providers.dart';
import '../common/away_words.dart';
import '../common/cover_art.dart';
import '../common/download_button.dart';
import '../common/format.dart';
import '../common/widgets.dart';
import '../detail/hero_header.dart';
import '../downloads/download_line_providers.dart';
import '../downloads/download_providers.dart'
    show downloadPressWords, downloadsWaitProvider;
import '../downloads/download_status.dart';
import '../instant/instant_controller.dart';
import '../instant/instant_warmup.dart';
import '../instant/release_save.dart';
import '../instant/song_marks.dart';
import '../instant/tap_play.dart';
import '../providers.dart';
import '../recs/recs_providers.dart' show blockedArtistsProvider;
import '../requests/request_providers.dart'
    show catalogueClientProvider, catalogueOfferedProvider;
import '../requests/request_ui.dart';
import 'adding_music_help.dart';
import 'artist_sections.dart';
import 'catalogue_providers.dart';
import 'catalogue_widgets.dart';

/// "Add to library": fetch every song of a release into the library without
/// playing any, with the progress where the button was.
class _AddToLibraryButton extends ConsumerWidget {
  const _AddToLibraryButton({
    required this.tracks,
    required this.releaseId,
    required this.encore,
    this.title,
    this.artist,
  });

  final List<CatalogueTrack> tracks;

  /// Who the release is, written down with the save so Library > Downloaded can name it offline.
  final String? title;
  final String? artist;

  /// `cat:<catalogue album id>`: how the server knows this release (docs/17 "Saving a release").
  final String releaseId;

  /// On an Encore server the server does it and the screen shows only what it confirmed (D-21).
  final bool encore;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (encore) return _encoreButton(context, ref);
    final statuses = ref.watch(instantControllerProvider);
    final mine = [for (final t in tracks) statuses[t.id]];
    final ready = mine.where((s) => s?.isReady ?? false).length;
    final working = mine.any((s) => s?.isWorking ?? false);
    final c = context.colors;
    if (tracks.isNotEmpty && ready == tracks.length) {
      return Chip(
        avatar: Icon(Icons.check_circle_rounded, size: 18, color: c.accent),
        label: const Text('In your library'),
      );
    }
    if (working) {
      return Chip(
        avatar: SizedBox.square(
          dimension: 16,
          child: CircularProgressIndicator(strokeWidth: 2, color: c.accent),
        ),
        label: Text('Adding $ready of ${tracks.length}'),
      );
    }
    return OutlinedButton.icon(
      onPressed: tracks.isEmpty
          ? null
          : () => unawaited(
              ref.read(instantControllerProvider.notifier).addAll(tracks)),
      icon: const Icon(Icons.library_add_rounded, size: 18),
      label: const Text('Add to library'),
    );
  }

  Widget _encoreButton(BuildContext context, WidgetRef ref) {
    final release = ref.watch(releaseStateProvider(releaseId));
    final c = context.colors;
    if (release?.phase == ReleasePhase.saved) {
      return Chip(
        avatar: Icon(Icons.check_circle_rounded, size: 18, color: c.accent),
        label: const Text('In your library'),
      );
    }
    if (release?.phase == ReleasePhase.saving) {
      return Chip(
        avatar: SizedBox.square(
          dimension: 16,
          child: CircularProgressIndicator(strokeWidth: 2, color: c.accent),
        ),
        label: const Text('Adding to your library'),
      );
    }
    return OutlinedButton.icon(
      onPressed: tracks.isEmpty
          ? null
          : () async {
              final messenger = ScaffoldMessenger.of(context);
              final problem = await ref
                  .read(releaseSavesProvider.notifier)
                  .save(releaseId, tracks,
                      download: false, title: title, artist: artist);
              if (problem != null) {
                messenger
                  ..hideCurrentSnackBar()
                  ..showSnackBar(SnackBar(content: Text(problem)));
              }
            },
      icon: const Icon(Icons.library_add_rounded, size: 18),
      label: const Text('Add to library'),
    );
  }
}

/// "Download": adds the release to the library *and* keeps it on the phone, in
/// one tap (ADR-067). A person never has to know that these are two steps.
class _CatalogueDownloadButton extends ConsumerWidget {
  const _CatalogueDownloadButton({
    required this.album,
    required this.tracks,
    required this.releaseId,
    required this.encore,
  });

  final CatalogueAlbum album;
  final List<CatalogueTrack> tracks;
  final String releaseId;
  final bool encore;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Nothing is kept for offline in a browser.
    if (kIsWeb) return const SizedBox.shrink();
    if (encore) return _encoreButton(ref);
    final statuses = ref.watch(instantControllerProvider);
    final mine = [for (final t in tracks) statuses[t.id]];
    final working = mine.any((s) => s?.isWorking ?? false);
    final c = context.colors;
    if (working) {
      return const SizedBox.square(
        dimension: 48,
        child: Center(
          child: SizedBox.square(
            dimension: 22,
            child: CircularProgressIndicator(strokeWidth: 2.4),
          ),
        ),
      );
    }
    return IconButton(
      tooltip: 'Download ${album.title} for offline listening',
      icon: Icon(Icons.arrow_downward_rounded, color: c.onBgMuted),
      style: IconButton.styleFrom(
        side: BorderSide(color: c.onBgMuted, width: 1.6),
      ),
      onPressed:
          tracks.isEmpty ? null : () => unawaited(_download(context, ref)),
    );
  }

  /// On an Encore server (D-21): the server saves the release and keeps its songs; the phone pins them at once and downloads each as the
  /// server has it. The ring shows from the tap until the files are on the phone, and a failure is said in words.
  Widget _encoreButton(WidgetRef ref) {
    final release = ref.watch(releaseStateProvider(releaseId));
    final asked = release?.download ?? false;
    final PinState state;
    if (release?.phase == ReleasePhase.saving && asked) {
      state = const PinState(
          pinned: true); // the ring, until the server has answered
    } else if (release?.phase == ReleasePhase.saved && asked) {
      state = ref.watch(releasePinStateProvider(release!.refIds.join(',')));
    } else {
      state = PinState.none;
    }
    final saves = ref.read(releaseSavesProvider.notifier);
    return DownloadButton(
      type: PinTargetType.album,
      targetId: releaseId,
      name: album.title,
      target: release?.phase == ReleasePhase.saved && asked
          ? DownloadTarget.release(releaseId, release!.refIds)
          : null,
      stateOverride: tracks.isEmpty ? PinState.none : state,
      preparingLabel: 'Getting ${album.title} on your server',
      onPin: () => ref.read(releaseSavesProvider.notifier).save(
          releaseId, tracks,
          download: true, title: album.title, artist: album.artistName),
      // The notifier is taken now: this is called after the sheet and the question, when the page (and its `ref`) may be gone.
      onRemove: () async => releaseRemovedNote(
          album.title, await saves.removeDownload(releaseId)),
    );
  }

  Future<void> _download(BuildContext context, WidgetRef ref) async {
    final messenger = ScaffoldMessenger.of(context);
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(
        content: Text('Getting ${album.title} - it will download to this '
            'phone when it is in your library.'),
      ));
    final result = await ref
        .read(instantControllerProvider.notifier)
        .addAndKeepOffline(tracks,
            artist: album.artistName, albumTitle: album.title);
    // The person may have left the page while the songs arrived.
    if (result.pinnedAlbumId == null || !context.mounted) return;
    messenger
      ..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(
        content: Text(downloadPressWords(
            'Downloading ${album.title} for offline listening',
            ref.read(downloadsWaitProvider))),
      ));
  }
}

/// What a catalogue page says on an Encore server, where playing a song does not save it.
const String kEncorePlayLine =
    'Tap a song to play it. Like it or download it to keep it on your server.';

/// The one calm sentence under a release's buttons, with the way to the
/// longer explanation.
SliverToBoxAdapter _explain(BuildContext context, String text,
        {required bool instant}) =>
    SliverToBoxAdapter(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(
            Space.gutter, Space.sm, Space.gutter, Space.md),
        child: Text.rich(
          TextSpan(
            style: context.text.bodyMedium,
            children: [
              TextSpan(text: '$text '),
              WidgetSpan(
                alignment: PlaceholderAlignment.baseline,
                baseline: TextBaseline.alphabetic,
                child: InkWell(
                  onTap: () =>
                      unawaited(showAddingMusicHelp(context, instant: instant)),
                  child: Text(
                    'How does this work?',
                    style: context.text.bodyMedium?.copyWith(
                      color: context.colors.accent,
                      fontWeight: FontWeight.w600,
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );

/// Shown when a page cannot get its release from the catalogue.
class _Unavailable extends StatelessWidget {
  const _Unavailable({
    required this.loading,
    required this.onRetry,
    this.catalogueOff = false,
  });

  final bool loading;
  final VoidCallback onRetry;

  /// The server has no catalogue to ask (switched off, or an older server): no spinner and nothing to retry.
  final bool catalogueOff;

  @override
  Widget build(BuildContext context) {
    if (catalogueOff) {
      return Scaffold(
        appBar: AppBar(),
        body: EmptyState(
          icon: Icons.cloud_off_rounded,
          title: kCatalogueUnavailableTitle,
          message: catalogueTroubleWords(CatalogueTrouble.off),
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(),
      body: loading
          ? const Center(child: CircularProgressIndicator())
          : EmptyState(
              icon: Icons.cloud_off_rounded,
              title: "Couldn't load this release",
              message: 'Check your connection and try again.',
              actionLabel: 'Try again',
              onAction: onRetry,
            ),
    );
  }
}

// ------------------------------------------------------------------- album

/// A release that is not in the library: songs to play, one Request.
class CatalogueAlbumScreen extends ConsumerWidget {
  const CatalogueAlbumScreen({
    super.key,
    required this.albumId,
    this.preloaded,
  });

  final String albumId;

  /// The search result the user tapped; shows the header with no wait.
  final CatalogueAlbum? preloaded;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final fetched =
        preloaded == null ? ref.watch(catalogueAlbumProvider(albumId)) : null;
    final album = preloaded ?? fetched?.value;
    if (album == null) {
      return _Unavailable(
        loading: fetched?.isLoading ?? false,
        catalogueOff: !ref.watch(catalogueOfferedProvider),
        onRetry: () => ref.invalidate(catalogueAlbumProvider(albumId)),
      );
    }

    final tracks = ref.watch(catalogueAlbumTracksProvider(albumId));
    ref.watch(albumWarmupProvider(albumId));
    final facade = ref.watch(playbackFacadeProvider);
    final snapshot = ref.watch(playbackSnapshotProvider).value;
    final sourceId = 'catalogue-album:$albumId';
    final isCurrent = snapshot?.sourceId == sourceId;
    final isPlaying = isCurrent && (snapshot?.isPlaying ?? false);
    final list = tracks.value ?? const <CatalogueTrack>[];
    // The songs the server already knows it cannot get are marked (N-13): one question for the whole album, and the Download button counts only the
    // songs that can be had.
    ref.watch(songMarksCheckProvider(TrackList(list)));
    final canBeHad = [
      for (final t in list)
        if (ref.watch(songMarkProvider(t.id)) == null) t,
    ];
    final instant = ref.watch(instantAvailableProvider);
    final portal = ref.watch(requestPortalOfferedProvider);
    final encore = ref.watch(serverKindProvider) == ServerKind.encore;
    final saves =
        encore ? ref.watch(releaseStateProvider('cat:$albumId')) : null;
    final savedSongs = saves?.phase == ReleasePhase.saved
        ? saves!.refIds.toSet()
        : const <String>{};

    final meta = [
      if (album.year != null) '${album.year}',
      if (album.trackCount != null) plural(album.trackCount!, 'song'),
      if (recordTypeLabel(album.recordType) != null)
        recordTypeLabel(album.recordType)!,
    ].join(' • ');

    return CollectionScaffold(
      title: album.title,
      art: CoverArt(
        imageUrl: album.coverUrl,
        fallbackLabel: album.title,
        radius: Radii.hero,
      ),
      subtitleLines: [
        InkWell(
          onTap: () => _openArtist(context, ref, album),
          child: Text(
            album.artistName,
            style:
                context.text.titleMedium?.copyWith(fontWeight: FontWeight.w700),
          ),
        ),
        if (meta.isNotEmpty) Text(meta, style: context.text.bodyMedium),
        if (album.ai != null) AiNotice(album.ai!),
        // How far the two stages have got, once the server confirmed the save and the person asked for the phone too (docs/design S-17).
        if (saves != null &&
            saves.phase == ReleasePhase.saved &&
            saves.download)
          DownloadStatus(
              name: album.title,
              target: DownloadTarget.release('cat:$albumId', saves.refIds)),
      ],
      actions: Row(
        children: [
          if (instant) ...[
            // Spotify's words: add it to the library, download it. Asking for
            // the original files is rare and lives in the menu (ADR-067).
            _AddToLibraryButton(
                tracks: list,
                releaseId: 'cat:$albumId',
                encore: encore,
                title: album.title,
                artist: album.artistName),
            const SizedBox(width: Space.xs),
            _CatalogueDownloadButton(
                album: album,
                tracks: canBeHad,
                releaseId: 'cat:$albumId',
                encore: encore),
            CatalogueMoreMenu(artist: album.artistName, album: album.title),
          ] else if (portal)
            RequestChip(artist: album.artistName, album: album.title),
          const Spacer(),
          PlayButton(
            isPlaying: isPlaying,
            size: 56,
            onPressed: list.isEmpty
                ? null
                : () => isCurrent
                    ? facade.togglePlayPause()
                    : unawaited(tapPlayRun(ref, list,
                        startIndex: 0,
                        sourceName: album.title,
                        sourceId: sourceId)),
          ),
        ],
      ),
      slivers: [
        _explain(
          context,
          instant
              ? (encore
                  ? kEncorePlayLine
                  : 'Tap a song to play it. It is added to your library '
                      'first, which takes a few seconds.')
              : 'This server only plays songs it already has. Request the '
                  'album and it is added to your library.',
          instant: instant,
        ),
        tracks.when(
          loading: loadingSliver,
          error: (_, __) => retrySliver(
              () => ref.invalidate(catalogueAlbumTracksProvider(albumId))),
          data: (items) => items.isEmpty
              ? retrySliver(
                  () => ref.invalidate(catalogueAlbumTracksProvider(albumId)))
              : SliverList.builder(
                  itemCount: items.length,
                  itemBuilder: (context, i) {
                    final t = items[i];
                    final live = ref.watch(instantStatusProvider(t.id));
                    final playingId = snapshot?.track?.id;
                    final current = playingId == t.id ||
                        (live?.track != null && playingId == live!.track!.id);
                    // On an Encore server a resolved song is not a saved one: its green check shows only once the server confirmed the
                    // release (D-21). A spinner or a failure still shows.
                    final status = encore &&
                            (live?.isReady ?? false) &&
                            !savedSongs.contains(live!.track?.id)
                        ? null
                        : live;
                    return CatalogueTrackTile(
                      track: t,
                      number: i + 1,
                      isCurrent: current,
                      isPlaying: current && (snapshot?.isPlaying ?? false),
                      status: status,
                      mark: ref.watch(songMarkProvider(t.id)),
                      onTap: () => unawaited(tapPlayRun(ref, items,
                          startIndex: i,
                          sourceName: album.title,
                          sourceId: sourceId)),
                    );
                  },
                ),
        ),
      ],
    );
  }

  /// The library page when the user owns the artist, otherwise the
  /// catalogue page.
  Future<void> _openArtist(
      BuildContext context, WidgetRef ref, CatalogueAlbum album) async {
    final owned =
        await ref.read(libraryMatcherProvider)?.findArtist(album.artistName);
    if (!context.mounted) return;
    if (owned != null) {
      Nav.artist(context, owned.id);
    } else if (album.artistId != null) {
      Nav.catalogueArtist(context, album.artistId!);
    }
  }
}

// ------------------------------------------------------------------ artist

/// An artist that is not in the library: popular songs and releases.
class CatalogueArtistScreen extends ConsumerWidget {
  const CatalogueArtistScreen({
    super.key,
    required this.artistId,
    this.preloaded,
  });

  final String artistId;
  final CatalogueArtist? preloaded;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // A search hit already carries picture, fans and name: no extra request.
    final fetched =
        preloaded == null ? ref.watch(catalogueArtistProvider(artistId)) : null;
    final artist = preloaded ?? fetched?.value;
    if (artist == null) {
      return _Unavailable(
        loading: fetched?.isLoading ?? false,
        catalogueOff: !ref.watch(catalogueOfferedProvider),
        onRetry: () => ref.invalidate(catalogueArtistProvider(artistId)),
      );
    }

    final releasesKey = (artistId, artist.name);
    final top = ref.watch(catalogueArtistTopProvider(artistId));
    ref.watch(artistWarmupProvider(artistId));
    final releases = ref.watch(catalogueArtistReleasesProvider(releasesKey));
    PerfMonitor.instance.pageShell('artist');
    if (releases.hasValue) {
      PerfMonitor.instance
          .pageFull('artist', detail: '${releases.value!.length} releases');
    }
    final facade = ref.watch(playbackFacadeProvider);
    final snapshot = ref.watch(playbackSnapshotProvider).value;
    final sourceId = 'catalogue-artist:$artistId';
    final isCurrent = snapshot?.sourceId == sourceId;
    final isPlaying = isCurrent && (snapshot?.isPlaying ?? false);
    final topList = top.value ?? const <CatalogueTrack>[];
    final instant = ref.watch(instantAvailableProvider);
    final portal = ref.watch(requestPortalOfferedProvider);
    final encore = ref.watch(serverKindProvider) == ServerKind.encore;

    return CollectionScaffold(
      title: artist.name,
      circularArt: true,
      art: CoverArt(
        imageUrl: artist.imageUrl,
        circular: true,
        fallbackLabel: artist.name,
      ),
      subtitleLines: [
        if (artist.fans != null && artist.fans! > 0)
          Text(formatFans(artist.fans!), style: context.text.bodyMedium),
        if (artist.ai != null) AiNotice(artist.ai!),
      ],
      actions: Row(
        children: [
          if (instant)
            CatalogueMoreMenu(artist: artist.name)
          else if (portal)
            RequestChip(artist: artist.name),
          const Spacer(),
          // "All" on this page is the Popular list, the songs it knows of this artist (N-24): each is fetched when its turn comes, one
          // after the other, so a long list is never asked for at once. Every release's songs would be one fetch each.
          ShufflePlayButtons(
            isPlaying: isPlaying,
            shuffleOn: isCurrent && (snapshot?.shuffle ?? false),
            onShuffle: topList.isEmpty && !encore
                ? null
                : () => unawaited(playAllOfArtist(ref, artistId, artist.name,
                    sourceId: sourceId, shuffle: true, fallback: topList)),
            onPlay: topList.isEmpty && !encore
                ? null
                : () => isCurrent
                    ? facade.togglePlayPause()
                    : unawaited(playAllOfArtist(ref, artistId, artist.name,
                        sourceId: sourceId, fallback: topList)),
          ),
        ],
      ),
      slivers: [
        _explain(
          context,
          instant
              ? (encore
                  ? kEncorePlayLine
                  : 'Tap a song to play it. It is added to your library '
                      'first, which takes a few seconds.')
              : 'This server only plays songs it already has. Request an '
                  'artist and their music is added to your library.',
          instant: instant,
        ),
        ArtistPopularSection(artist: artist, sourceId: sourceId),
        releases.when(
          loading: loadingSliver,
          error: (_, __) => retrySliver(() =>
              ref.invalidate(catalogueArtistReleasesProvider(releasesKey))),
          data: (items) => ArtistReleaseSections(releases: items),
        ),
      ],
    );
  }
}

/// One tap plays every song of the artist, held or not (N-33). Without the whole list it plays [fallback], the popular songs. Blocked artists'
/// songs are left out of both.
Future<void> playAllOfArtist(
  WidgetRef ref,
  String artistId,
  String artistName, {
  required String sourceId,
  bool shuffle = false,
  List<CatalogueTrack> fallback = const [],
}) async {
  final messenger = ScaffoldMessenger.maybeOf(ref.context);
  final client = ref.read(catalogueClientProvider);
  final blocked = ref.read(blockedArtistsProvider).keys.toSet();
  final noAi = ref.read(noAiMusicProvider).value == true;
  messenger?.showSnackBar(const SnackBar(
      content: Text('Getting all the songs...'),
      duration: Duration(seconds: 2)));
  final matcher = ref.read(libraryMatcherProvider);
  final all = await catalogueArtistTracks(client, artistId, artistName);
  if (!ref.context.mounted) return;
  var reported = 0;
  final run = <CatalogueTrack>[];
  for (final t in all.isEmpty ? fallback : all) {
    if (byBlockedArtist(blocked, artist: t.artistName, artistsJson: null)) {
      continue;
    }
    // "No AI music" leaves out what the person does not have; their own songs always play.
    if (noAi &&
        t.ai != null &&
        await matcher?.findTrack(t.artistName, t.title) == null) {
      reported++;
      continue;
    }
    run.add(t);
  }
  if (!ref.context.mounted) return;
  if (run.isEmpty) {
    messenger?.showSnackBar(SnackBar(
        content: Text(reported > 0
            ? 'Reported as AI, and "No AI music" is on.'
            : 'There is nothing here that can play.')));
    return;
  }
  await tapPlayRun(ref, run,
      startIndex: 0,
      sourceName: artistName,
      sourceId: sourceId,
      shuffle: shuffle);
}
