import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../design/tokens.dart';
import '../providers.dart';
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
          if (widget.playlist != null)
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
              leading: const Icon(Icons.delete_outline_rounded),
              title: const Text('Delete playlist'),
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
