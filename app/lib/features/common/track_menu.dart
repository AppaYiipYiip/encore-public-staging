import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../app/providers.dart';
import '../../data/db/app_database.dart';
import '../../data/repos/downloads_repository.dart';
import '../../design/tokens.dart';
import '../../domain/album_names.dart';
import '../downloads/download_line_providers.dart';
import '../downloads/download_notifications_prompt.dart';
import '../downloads/download_providers.dart';
import '../downloads/download_status.dart';
import '../instant/radio.dart';
import '../instant/release_save.dart';
import '../instant/song_marks.dart';
import '../providers.dart';
import '../recs/recs_actions.dart';
import '../recs/recs_providers.dart';
import 'cover_art.dart';
import 'encore_sheet.dart';
import 'format.dart';
import 'open_artist.dart';
import 'playability.dart' show markWords;
import 'playlist_actions.dart';
import 'queue_words.dart';
import 'track_swipe.dart' show sayQueued;

/// Opens the action sheet for one track (docs/06-ux-spec.md section 0: an
/// action on one item lives in its three-dot sheet, never its own screen).
///
/// [fromPlaylist] adds "Remove from this playlist" when the menu was opened
/// on an entry of a playlist the user can edit.
Future<void> showTrackMenu(
  BuildContext context,
  TrackRow track, {
  ({String playlistId, String playlistName, int position})? fromPlaylist,
  List<MenuAction> extraActions = const [],
}) {
  return showEncoreSheet<void>(
    context: context,
    builder: (sheetContext) => _TrackMenu(
      track: track,
      parent: context,
      fromPlaylist: fromPlaylist,
      extraActions: extraActions,
    ),
  );
}

/// One more line at the end of a track's menu (the player puts the speed, the sleep timer and private listening here, as Spotify's "..." menu does).
class MenuAction {
  const MenuAction(this.icon, this.label, this.onTap);

  final IconData icon;
  final String label;
  final VoidCallback onTap;
}

/// A menu with only [actions]: for a song that has no library row to act on (a sample, a song still being added). [note] is a line of plain
/// words above them (why the library lines are missing).
Future<void> showActionsMenu(
  BuildContext context,
  List<MenuAction> actions, {
  String? note,
}) {
  return showEncoreSheet<void>(
    context: context,
    builder: (sheetContext) => SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (note != null)
            Padding(
              padding: const EdgeInsets.fromLTRB(
                  Space.xl, Space.sm, Space.xl, Space.md),
              child: Text(note,
                  style: sheetContext.text.bodyMedium
                      ?.copyWith(color: sheetContext.colors.onBgMuted)),
            ),
          for (final a in actions)
            _Action(
              icon: a.icon,
              label: a.label,
              onTap: () {
                Navigator.of(sheetContext).pop();
                a.onTap();
              },
            ),
          const SizedBox(height: Space.md),
        ],
      ),
    ),
  );
}

class _TrackMenu extends ConsumerWidget {
  const _TrackMenu({
    required this.track,
    required this.parent,
    this.fromPlaylist,
    this.extraActions = const [],
  });

  final TrackRow track;
  final List<MenuAction> extraActions;
  final ({String playlistId, String playlistName, int position})? fromPlaylist;

  /// Context of the screen that opened the sheet (used for navigation, since
  /// the sheet's own context disappears when it closes).
  final BuildContext parent;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final live = ref.watch(trackProvider(track.id)).value ?? track;
    // The artists of the song, each on its own, when the phone knows them (a song by several artists): the menu offers each one (N-12).
    final artists =
        ref.watch(songArtistsProvider(live.id)).value ?? const <String>[];
    final liked = live.starredAtMs != null;
    // The server already knows it cannot get this song (N-13, B-128; drawn in S-34): its line says so, and what needs the song to be had says why.
    final mark = ref.watch(libraryMarkProvider(live.markKey));
    final session = ref.watch(sessionProvider).value;
    final facade = ref.watch(playbackFacadeProvider);
    final radioOffered = ref.watch(radioOfferedProvider);
    final words = ref.watch(queueWordsProvider);
    final c = context.colors;
    final quality = qualityLabel(suffix: track.suffix, bitRate: track.bitRate);
    // Three states of "is this song on the phone" (D-32): chosen by the person for this song alone, there only because of a downloaded
    // playlist or album (cannot be removed from here: that one still wants it), or not there.
    final pinState =
        ref.watch(pinStateProvider((PinTargetType.track, track.id))).value ??
            PinState.none;
    final ownDownload = pinState.pinned;
    final onPhone =
        ref.watch(downloadedIdsProvider).value?.contains(track.id) ?? false;
    // A FILE of the song, whatever the row says: a refresh keeps the old copy while it runs, and a
    // failed refresh keeps it too.
    final hasFile =
        ref.watch(localCopyIdsProvider).value?.contains(track.id) ?? false;
    // Remove download is also the cancel of a song that is waiting or running, and the undo of a
    // Stop: only a song that FAILED and has no copy turns into Download (to try it again now).
    final canRemove =
        ownDownload && (hasFile || pinState.failed == 0 || pinState.stopped);

    void close() => Navigator.of(context).pop();

    void toast(String message) {
      ScaffoldMessenger.of(parent)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(message)));
    }

    return SafeArea(
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                  Space.gutter, Space.sm, Space.gutter, Space.md),
              child: Row(
                children: [
                  SizedBox.square(
                    dimension: 56,
                    child: CoverArt(
                      coverArtId: track.coverArt,
                      fallbackLabel: realAlbumName(track.album) ?? track.title,
                      fallbackArtist: realAlbumName(track.album) == null
                          ? null
                          : track.artist,
                    ),
                  ),
                  const SizedBox(width: Space.md),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(track.title,
                            maxLines: 2,
                            overflow: TextOverflow.ellipsis,
                            style: context.text.titleMedium),
                        Text(
                          mark != null
                              ? markWords(mark)
                              : [
                                  if (track.artist != null) track.artist!,
                                  if (quality.isNotEmpty) quality,
                                ].join(' • '),
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: context.text.bodyMedium,
                        ),
                      ],
                    ),
                  ),
                ],
              ),
            ),
            Divider(color: c.outline),
            _Action(
              icon: liked
                  ? Icons.favorite_rounded
                  : Icons.favorite_border_rounded,
              iconColor: liked ? c.accent : null,
              label: liked ? 'Remove from Liked Songs' : 'Add to Liked Songs',
              enabled: session != null,
              onTap: () {
                HapticFeedback.mediumImpact();
                session!.mutations.setTrackStarred(track.id, !liked);
                close();
                toast(liked
                    ? 'Removed from Liked Songs'
                    : 'Added to Liked Songs');
              },
            ),
            _Action(
              icon: Icons.playlist_add_rounded,
              label: 'Add to playlist',
              onTap: () {
                close();
                unawaited(showAddToPlaylistSheet(
                  parent,
                  trackIds: [track.id],
                ));
              },
            ),
            if (canRemove)
              _Action(
                icon: Icons.arrow_circle_down_rounded,
                iconColor: c.accent,
                label: 'Remove download',
                onTap: () async {
                  final repo = ref.read(downloadsRepositoryProvider);
                  final remove = ref.read(releaseSavesProvider.notifier);
                  close();
                  await remove.removeSongDownload(track.id);
                  // Another pin (a downloaded playlist or album) may still want it: then it did not leave the phone.
                  final stays = hasFile &&
                      repo != null &&
                      (await repo.desired()).containsKey(track.id);
                  toast(stays
                      ? '"${track.title}" stays on this phone: it is part of a downloaded playlist or album.'
                      : 'Removed "${track.title}" from this phone');
                },
              )
            else if (onPhone)
              const _Action(
                icon: Icons.arrow_circle_down_rounded,
                label: 'Downloaded',
                subtitle: 'It is on this phone with its playlist or album.',
                enabled: false,
                onTap: _noop,
              )
            else if (!kIsWeb) // a browser keeps nothing for offline
              _Action(
                icon: Icons.arrow_circle_down_outlined,
                label: 'Download',
                onTap: () {
                  if (mark != null) {
                    close();
                    toast(mark.sentence);
                    return;
                  }
                  unawaited(ref
                      .read(downloadActionsProvider)
                      .pin(PinTargetType.track, track.id));
                  // A pin that failed keeps its back-off (10 min after the first failure): a tap on Download
                  // means now, so it takes the same path as "Try again now" for this song.
                  if (pinState.failed > 0) {
                    unawaited(ref.read(retryDownloadProvider)(
                        DownloadTarget.pin(PinTargetType.track, track.id)));
                  }
                  // Before the menu closes: the question takes the root navigator now, because the menu's own context is gone a moment later.
                  unawaited(askAboutDownloadNotifications(context, ref));
                  close();
                  toast(downloadPressWords(
                      'Downloading "${track.title}" for offline listening',
                      ref.read(downloadsWaitProvider)));
                },
              ),
            if (fromPlaylist != null)
              _Action(
                icon: Icons.remove_circle_outline_rounded,
                label: 'Remove from this playlist',
                enabled: session != null,
                onTap: () async {
                  final from = fromPlaylist!;
                  close();
                  final ok = await session!.playlists
                      .removeAt(from.playlistId, from.position);
                  toast(ok
                      ? 'Removed from "${from.playlistName}"'
                      : 'Could not remove it');
                },
              ),
            _Action(
              icon: Icons.playlist_play_rounded,
              label: words.playNext,
              onTap: () {
                if (mark != null) {
                  close();
                  toast(mark.sentence);
                  return;
                }
                final messenger = ScaffoldMessenger.of(parent);
                final queueing = facade.playNext(track);
                close();
                sayQueued(messenger, queueing, words.willPlayNext, words);
              },
            ),
            _Action(
              icon: Icons.queue_music_rounded,
              label: words.addToQueue,
              onTap: () {
                if (mark != null) {
                  close();
                  toast(mark.sentence);
                  return;
                }
                final messenger = ScaffoldMessenger.of(parent);
                final queueing = facade.addToQueue(track);
                close();
                sayQueued(messenger, queueing, words.added, words);
              },
            ),
            if (radioOffered)
              _Action(
                icon: Icons.sensors_rounded,
                label: 'Start radio',
                onTap: () {
                  if (mark != null) {
                    close();
                    toast(mark.sentence);
                    return;
                  }
                  // Taken before the menu closes: its own `ref` is gone a moment later.
                  final container = ProviderScope.containerOf(parent);
                  final messenger = ScaffoldMessenger.of(parent);
                  close();
                  unawaited(startSongRadio(container, messenger, track));
                },
              ),
            if (track.albumId != null)
              _Action(
                icon: Icons.album_outlined,
                label: 'Go to album',
                onTap: () {
                  close();
                  Nav.album(parent, track.albumId!);
                },
              ),
            if (artists.length > 1)
              for (final name in artists)
                _Action(
                  icon: Icons.person_outline_rounded,
                  label: 'Go to $name',
                  // The sheet's own `ref` is gone once it closes, so it closes just before the artist's page opens (as the player does).
                  onTap: () => unawaited(
                      openArtistByName(parent, ref, name, beforeOpen: close)),
                )
            else if (track.artistId != null)
              _Action(
                icon: Icons.person_outline_rounded,
                label: 'Go to artist',
                onTap: () {
                  close();
                  Nav.artist(parent, track.artistId!);
                },
              ),
            // "Made for you": say no to this song or its artist, only on a server with the feature.
            if (ref.watch(recsOfferedProvider))
              for (final a in recsMenuActions(
                ProviderScope.containerOf(parent),
                ScaffoldMessenger.of(parent),
                ref: track.isRef ? track.id : null,
                title: track.title,
                artists: artists.isNotEmpty
                    ? artists
                    : [if (track.artist != null) track.artist!],
              ))
                _Action(
                  icon: a.icon,
                  label: a.label,
                  onTap: () {
                    close();
                    a.onTap();
                  },
                ),
            for (final a in extraActions)
              _Action(
                icon: a.icon,
                label: a.label,
                onTap: () {
                  close();
                  a.onTap();
                },
              ),
            const SizedBox(height: Space.md),
          ],
        ),
      ),
    );
  }
}

void _noop() {}

class _Action extends StatelessWidget {
  const _Action({
    required this.icon,
    required this.label,
    required this.onTap,
    this.iconColor,
    this.enabled = true,
    this.subtitle,
  });

  final IconData icon;
  final String label;
  final VoidCallback onTap;
  final Color? iconColor;
  final bool enabled;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    return ListTile(
      enabled: enabled,
      leading: Icon(icon, color: iconColor),
      title: Text(label, style: context.text.bodyLarge),
      subtitle: subtitle == null ? null : Text(subtitle!),
      onTap: enabled ? onTap : null,
    );
  }
}
