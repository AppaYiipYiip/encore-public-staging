import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/catalogue/catalogue_models.dart';
import '../../data/db/app_database.dart' show TrackRow;
import '../../design/tokens.dart';
import '../../domain/text_match.dart';
import '../common/playability.dart' show playabilityProvider;
import '../common/track_menu.dart' show showTrackMenu;
import '../common/widgets.dart';
import '../downloads/download_providers.dart';
import '../downloads/download_status.dart' show retrySongDownload;
import '../instant/instant_controller.dart';
import '../instant/song_marks.dart';
import '../instant/tap_play.dart';
import '../providers.dart';
import 'catalogue_providers.dart';
import 'catalogue_widgets.dart';

/// The library's row of a catalogue song, when the library holds it: the same
/// title (edition suffixes such as "(Remastered)" ignored), a length within
/// [_sameRecordingSeconds] when both lengths are known, and the album when two
/// songs share a title. `null` when it cannot be told which one: never a guess.
@visibleForTesting
TrackRow? libraryTrackFor(CatalogueTrack track, List<TrackRow> tracks) {
  final title = normalizeForMatch(track.title);
  final same = [
    for (final t in tracks)
      if (normalizeForMatch(t.title) == title && _lengthAgrees(track, t)) t,
  ];
  if (same.length == 1) return same.single;
  final album = track.albumTitle;
  if (album == null) return null;
  final wanted = normalizeForMatch(album);
  final onAlbum = [
    for (final t in same)
      if (t.album != null && normalizeForMatch(t.album!) == wanted) t,
  ];
  return onAlbum.length == 1 ? onAlbum.single : null;
}

/// How far two lengths of the same recording may be apart: a remaster or a
/// rounded tag is a few seconds; a live or extended cut is minutes.
const int _sameRecordingSeconds = 15;

/// Whether [t] can be the same recording as [track] by length. `0` and no
/// length both mean the library does not know: the title alone decides then.
bool _lengthAgrees(CatalogueTrack track, TrackRow t) {
  final want = track.duration?.inSeconds;
  final have = t.durationSec;
  if (want == null || want <= 0 || have == null || have <= 0) return true;
  return (want - have).abs() <= _sameRecordingSeconds;
}

/// The sections of an artist's page, the way streaming apps lay them out: **Popular** songs first, then **Albums**, **Singles and EPs**
/// and **Compilations** each on their own. Used by the page of an artist the library has and by the page of one it does not, so an
/// artist looks the same whichever way the person arrived.

SliverToBoxAdapter loadingSliver() => const SliverToBoxAdapter(
      child: Padding(
        padding: EdgeInsets.all(Space.xl),
        child: Center(child: CircularProgressIndicator()),
      ),
    );

SliverToBoxAdapter retrySliver(VoidCallback onRetry) => SliverToBoxAdapter(
      child: EmptyState(
        icon: Icons.cloud_off_rounded,
        title: 'Nothing to show right now',
        message: 'The music catalogue could not be reached.',
        actionLabel: 'Try again',
        onAction: onRetry,
      ),
    );

/// "Popular": the artist's most played songs. Five at first, ten after "Show more". Tapping one plays it and the rest of the list
/// follows.
class ArtistPopularSection extends ConsumerStatefulWidget {
  const ArtistPopularSection({
    super.key,
    required this.artist,
    required this.sourceId,
    this.collapsedCount = 5,
    this.libraryTracks = const [],
  });

  final CatalogueArtist artist;

  /// What the player calls the list these songs are played from.
  final String sourceId;

  final int collapsedCount;

  /// The songs of this artist the library holds, when the page is a library
  /// artist's page: a Popular song among them is drawn as the library row it
  /// is, with that row's menu (B-121). Empty on the catalogue's own page.
  final List<TrackRow> libraryTracks;

  @override
  ConsumerState<ArtistPopularSection> createState() =>
      _ArtistPopularSectionState();
}

class _ArtistPopularSectionState extends ConsumerState<ArtistPopularSection> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final artist = widget.artist;
    final top = ref.watch(catalogueArtistTopProvider(artist.id));
    final snapshot = ref.watch(playbackSnapshotProvider).value;
    final all = top.value ?? const <CatalogueTrack>[];
    final collapsible = all.length > widget.collapsedCount;
    // The songs the server already knows it cannot get are marked (N-13): one question for the whole list.
    ref.watch(songMarksCheckProvider(TrackList(all)));

    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: SectionHeader(
            title: 'Popular',
            seeAllLabel: _expanded ? 'Show less' : 'Show more',
            onSeeAll: collapsible
                ? () => setState(() => _expanded = !_expanded)
                : null,
          ),
        ),
        top.when(
          loading: loadingSliver,
          error: (_, __) => retrySliver(
              () => ref.invalidate(catalogueArtistTopProvider(artist.id))),
          data: (items) {
            if (items.isEmpty) {
              // The catalogue answered and has no popular songs for this artist (a small or new one): that is not "could not be reached"
              // (AUDIT F25). Its releases are listed below.
              return const SliverToBoxAdapter(
                child: EmptyState(
                  icon: Icons.music_note_rounded,
                  title: 'No popular songs yet',
                  message: "This artist's releases are below.",
                ),
              );
            }
            final shown = collapsible && !_expanded
                ? items.take(widget.collapsedCount).toList()
                : items;
            return SliverList.builder(
              itemCount: shown.length,
              itemBuilder: (context, i) {
                final t = shown[i];
                final status = ref.watch(instantStatusProvider(t.id));
                final playingId = snapshot?.track?.id;
                final current = playingId == t.id ||
                    (status?.track != null && playingId == status!.track!.id);
                final row = libraryTrackFor(t, widget.libraryTracks);
                if (row != null) {
                  // The library holds it: the same row widget and the same
                  // menu as every other song row (B-121), not a second one.
                  // The catalogue entry can still be what plays (its stream
                  // carries the catalogue id), so the row is current in every
                  // case the catalogue row was, and when the library copy is.
                  final rowCurrent = playingId == row.id || current;
                  return TrackTile(
                    track: row,
                    showAlbum: true,
                    isCurrent: rowCurrent,
                    isPlaying: rowCurrent && (snapshot?.isPlaying ?? false),
                    available: ref.watch(playabilityProvider)(row.id),
                    downloaded: ref
                            .watch(downloadedIdsProvider)
                            .value
                            ?.contains(row.id) ??
                        false,
                    mark: ref.watch(libraryMarkProvider(row.markKey)),
                    download: ref.watch(songDownloadProvider(row.id)),
                    onRetryDownload: () => retrySongDownload(ref, row.id),
                    onTap: () => unawaited(tapPlayRun(ref, items,
                        startIndex: i,
                        sourceName: artist.name,
                        sourceId: widget.sourceId)),
                    onMore: () => showTrackMenu(context, row),
                  );
                }
                return CatalogueTrackTile(
                  track: t,
                  showCover: true,
                  isCurrent: current,
                  isPlaying: current && (snapshot?.isPlaying ?? false),
                  status: status,
                  mark: ref.watch(songMarkProvider(t.id)),
                  onTap: () => unawaited(tapPlayRun(ref, items,
                      startIndex: i,
                      sourceName: artist.name,
                      sourceId: widget.sourceId)),
                );
              },
            );
          },
        ),
      ],
    );
  }
}

/// Albums, then singles and EPs, then compilations; a section without releases is not drawn.
class ArtistReleaseSections extends StatelessWidget {
  const ArtistReleaseSections({super.key, required this.releases});

  /// Newest first (as the catalogue providers give them).
  final List<ArtistRelease> releases;

  @override
  Widget build(BuildContext context) {
    final groups = groupReleases(releases);
    return SliverMainAxisGroup(
      slivers: [
        ReleaseSection(title: 'Albums', releases: groups.albums),
        ReleaseSection(
            title: 'Singles and EPs',
            releases: groups.singles,
            collapsedCount: 5),
        ReleaseSection(
            title: 'Compilations',
            releases: groups.compilations,
            collapsedCount: 5),
      ],
    );
  }
}

/// A titled list of releases; long lists start collapsed.
class ReleaseSection extends StatefulWidget {
  const ReleaseSection({
    super.key,
    required this.title,
    required this.releases,
    this.collapsedCount = 8,
  });

  final String title;
  final List<ArtistRelease> releases;
  final int collapsedCount;

  @override
  State<ReleaseSection> createState() => _ReleaseSectionState();
}

class _ReleaseSectionState extends State<ReleaseSection> {
  bool _expanded = false;

  @override
  Widget build(BuildContext context) {
    final all = widget.releases;
    if (all.isEmpty) return const SliverToBoxAdapter(child: SizedBox.shrink());
    final collapsible = all.length > widget.collapsedCount;
    final visible = collapsible && !_expanded
        ? all.take(widget.collapsedCount).toList()
        : all;
    return SliverMainAxisGroup(
      slivers: [
        SliverToBoxAdapter(
          child: SectionHeader(
            title: widget.title,
            seeAllLabel: _expanded ? 'Show less' : 'Show all',
            onSeeAll: collapsible
                ? () => setState(() => _expanded = !_expanded)
                : null,
          ),
        ),
        SliverList.builder(
          itemCount: visible.length,
          itemBuilder: (context, i) => ReleaseTile(release: visible[i]),
        ),
      ],
    );
  }
}
