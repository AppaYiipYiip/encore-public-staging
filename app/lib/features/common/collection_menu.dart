import 'dart:async';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../app/playlist_file_saver.dart';
import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../design/tokens.dart';
import '../providers.dart';
import '../shared_playlists/playlist_order_screen.dart';
import '../shared_playlists/shared_playlists.dart';
import 'encore_sheet.dart';
import 'playlist_actions.dart';
import 'queue_words.dart';

/// "More" sheet of an album / playlist / liked-songs page: actions that apply
/// to the whole collection (docs/06-ux-spec.md section 0).
///
/// [playlist] (only for a playlist the user can edit) adds rename and delete.
Future<void> showCollectionMenu(
  BuildContext context, {
  required String title,
  required List<TrackRow> tracks,
  String? artistId,
  PlaylistRow? playlist,
  bool leaveAfterDelete = false,
}) {
  return showEncoreSheet<void>(
    context: context,
    builder: (sheet) => _CollectionMenu(
      title: title,
      tracks: tracks,
      artistId: artistId,
      playlist: playlist,
      leaveAfterDelete: leaveAfterDelete,
      parent: context,
    ),
  );
}

class _CollectionMenu extends ConsumerStatefulWidget {
  const _CollectionMenu({
    required this.title,
    required this.tracks,
    required this.artistId,
    required this.parent,
    this.playlist,
    this.leaveAfterDelete = false,
  });

  final String title;
  final List<TrackRow> tracks;
  final String? artistId;
  final BuildContext parent;
  final PlaylistRow? playlist;
  final bool leaveAfterDelete;

  @override
  ConsumerState<_CollectionMenu> createState() => _CollectionMenuState();
}

const _notEvery = 'Could not add every song. Try again.';

class _CollectionMenuState extends ConsumerState<_CollectionMenu> {
  /// A pass over the list is running: the queue rows are disabled and say how
  /// far it has got, so a second tap cannot put the same songs in twice.
  bool _queueing = false;
  int _queued = 0;

  @override
  Widget build(BuildContext context) {
    final facade = ref.watch(playbackFacadeProvider);
    final words = ref.watch(queueWordsProvider);
    final tracks = widget.tracks;

    void done(String message) {
      if (!mounted) return;
      Navigator.of(context).pop();
      if (!widget.parent.mounted) return;
      ScaffoldMessenger.of(widget.parent)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(message)));
    }

    Future<void> queueAll({required bool next}) async {
      if (_queueing) return;
      setState(() {
        _queueing = true;
        _queued = 0;
      });
      unawaited(HapticFeedback.selectionClick());
      // "Play next" inserts in reverse so the order is preserved.
      final ordered = next ? tracks.reversed.toList() : tracks;
      try {
        for (final t in ordered) {
          final added =
              next ? await facade.playNext(t) : await facade.addToQueue(t);
          if (!added) {
            // In a Jam the Jam has said why.
            if (!words.inJam) done(_notEvery);
            return;
          }
          _queued++;
          if (mounted) setState(() {});
        }
        done(next
            ? words.nextCount(tracks.length)
            : words.addedCount(tracks.length));
      } on Object catch (error) {
        Log.warn('queue', 'could not add every song', error);
        if (mounted && widget.parent.mounted) {
          ScaffoldMessenger.of(widget.parent)
            ..hideCurrentSnackBar()
            ..showSnackBar(const SnackBar(content: Text(_notEvery)));
        }
      } finally {
        if (mounted) {
          setState(() {
            _queueing = false;
            _queued = 0;
          });
        }
      }
    }

    String working(String label) =>
        _queueing ? '$label ($_queued of ${tracks.length})' : label;

    Future<void> exportPlaylist() async {
      final playlist = widget.playlist;
      if (playlist == null) return;
      Navigator.of(context).pop();
      try {
        final session = await ref.read(sessionProvider.future);
        final api = session?.encoreApi;
        if (api == null) throw StateError('Encore server unavailable');
        final content = (await api.exportPlaylist(playlist.id)).getOrThrow();
        final saved = await const PlaylistFileSaver().save(
          name: '${playlist.name.replaceAll(RegExp(r'[\\/:*?"<>|]'), '_')}.csv',
          mime: 'text/csv',
          content: content,
        );
        // Closing the file picker is not a failure: say nothing.
        if (!saved || !widget.parent.mounted) return;
        ScaffoldMessenger.of(widget.parent).showSnackBar(
          const SnackBar(content: Text('Playlist file saved.')),
        );
      } on Object catch (error) {
        Log.warn('playlist-export', 'could not export playlist', error);
        if (widget.parent.mounted) {
          ScaffoldMessenger.of(widget.parent).showSnackBar(
            const SnackBar(
                content: Text('Could not export this playlist. Try again.')),
          );
        }
      }
    }

    return SafeArea(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
                Space.gutter, Space.lg, Space.gutter, Space.sm),
            child: Text(widget.title,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: context.text.titleLarge),
          ),
          if (tracks.isNotEmpty) ...[
            ListTile(
              key: const Key('collection-play-next'),
              enabled: !_queueing,
              leading: const Icon(Icons.playlist_play_rounded),
              title: Text(working(words.playNext)),
              onTap: () => queueAll(next: true),
            ),
            ListTile(
              key: const Key('collection-add-to-queue'),
              enabled: !_queueing,
              leading: const Icon(Icons.queue_music_rounded),
              title: Text(working(words.addToQueue)),
              onTap: () => queueAll(next: false),
            ),
          ],
          if (tracks.isNotEmpty)
            ListTile(
              leading: const Icon(Icons.playlist_add_rounded),
              title: const Text('Add to playlist'),
              onTap: () {
                Navigator.of(context).pop();
                unawaited(showAddToPlaylistSheet(
                  widget.parent,
                  trackIds: [for (final t in tracks) t.id],
                  suggestedName: widget.title,
                ));
              },
            ),
          // The phone only so far: the browser has no way to save the file yet.
          if (!kIsWeb &&
              widget.playlist != null &&
              ref.watch(serverKindProvider) == ServerKind.encore)
            ListTile(
              key: const Key('collection-export-playlist'),
              leading: const Icon(Icons.file_download_outlined),
              title: const Text('Export as CSV file'),
              onTap: exportPlaylist,
            ),
          if (widget.playlist != null &&
              tracks.length > 1 &&
              ref.watch(serverKindProvider) == ServerKind.encore)
            ListTile(
              key: const Key('collection-change-order'),
              leading: const Icon(Icons.swap_vert_rounded),
              title: const Text('Change order'),
              onTap: () {
                final id = widget.playlist!.id;
                final navigator =
                    Navigator.of(widget.parent, rootNavigator: true);
                Navigator.of(context).pop();
                unawaited(navigator.push(MaterialPageRoute<void>(
                    builder: (_) => PlaylistOrderScreen(playlistId: id))));
              },
            ),
          // A playlist two people add to (N-56): its maker invites and removes; anybody else sees who is in it, and leaves.
          if (widget.playlist != null &&
              ref.watch(sharedPlaylistsOnProvider) &&
              (isMadeByMe(widget.playlist!) ||
                  widget.playlist!.peopleJson != null))
            ListTile(
              key: const Key('collection-collaborators'),
              leading: const Icon(Icons.group_add_outlined),
              title: Text(isMadeByMe(widget.playlist!)
                  ? 'Invite collaborators'
                  : 'People in this playlist'),
              onTap: () {
                final parent = widget.parent;
                final id = widget.playlist!.id;
                final leave = widget.leaveAfterDelete;
                // For the maker, "Invite collaborators" makes the link as the list opens.
                final invite = isMadeByMe(widget.playlist!);
                Navigator.of(context).pop();
                unawaited(showPlaylistPeople(parent,
                    playlistId: id, makeLink: invite, onLeft: () {
                  if (leave && parent.mounted) {
                    Navigator.of(parent).maybePop();
                  }
                }));
              },
            ),
          if (widget.playlist != null && isMadeByMe(widget.playlist!))
            ListTile(
              leading: const Icon(Icons.edit_outlined),
              title: const Text('Edit playlist'),
              onTap: () {
                Navigator.of(context).pop();
                Nav.editPlaylist(widget.parent, widget.playlist!.id);
              },
            ),
          if (widget.playlist != null)
            ListTile(
              leading: Icon(isMadeByMe(widget.playlist!)
                  ? Icons.delete_outline_rounded
                  : Icons.logout_rounded),
              title: Text(isMadeByMe(widget.playlist!)
                  ? 'Delete playlist'
                  : 'Leave playlist'),
              onTap: () async {
                Navigator.of(context).pop();
                final deleted = await confirmDeletePlaylist(
                    widget.parent, widget.playlist!);
                if (deleted &&
                    widget.leaveAfterDelete &&
                    widget.parent.mounted) {
                  Navigator.of(widget.parent).maybePop();
                }
              },
            ),
          if (widget.artistId != null)
            ListTile(
              leading: const Icon(Icons.person_outline_rounded),
              title: const Text('Go to artist'),
              onTap: () {
                Navigator.of(context).pop();
                Nav.artist(widget.parent, widget.artistId!);
              },
            ),
          const SizedBox(height: Space.md),
        ],
      ),
    );
  }
}
