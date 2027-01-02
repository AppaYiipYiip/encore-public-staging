import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../providers.dart';

/// Drag the songs of a playlist into another order (N-56). Each drop is saved at once, like every other edit of a playlist.
class PlaylistOrderScreen extends ConsumerStatefulWidget {
  const PlaylistOrderScreen({super.key, required this.playlistId});

  final String playlistId;

  @override
  ConsumerState<PlaylistOrderScreen> createState() =>
      _PlaylistOrderScreenState();
}

class _PlaylistOrderScreenState extends ConsumerState<PlaylistOrderScreen> {
  /// The order just dropped, until the database says the same: the row must not jump back for a moment.
  List<String>? _dropped;

  @override
  Widget build(BuildContext context) {
    // What the database says next is the truth again, another person's order too.
    ref.listen(
        playlistEntriesProvider(widget.playlistId), (_, __) => _dropped = null);
    final stored =
        ref.watch(playlistEntriesProvider(widget.playlistId)).value ?? const [];
    final byId = {
      for (final e in stored)
        if (e.entryId != null) e.entryId!: e,
    };
    final dropped = _dropped;
    final ids = dropped != null &&
            dropped.length == byId.length &&
            dropped.every(byId.containsKey)
        ? dropped
        : byId.keys.toList();

    return Scaffold(
      appBar: AppBar(title: const Text('Change order')),
      body: ReorderableListView.builder(
        itemCount: ids.length,
        onReorderItem: (from, to) {
          final next = [...ids];
          next.insert(to, next.removeAt(from));
          if (from == to) return;
          setState(() => _dropped = next);
          // Only the stretch the drag touched is sent: the rest keeps whatever anybody else did to it.
          final moved =
              next.sublist(from < to ? from : to, (from < to ? to : from) + 1);
          unawaited(() async {
            final session = await ref.read(sessionProvider.future);
            await session?.playlists.reorder(widget.playlistId, moved);
          }());
        },
        itemBuilder: (context, i) {
          final track = byId[ids[i]]!.track;
          return ListTile(
            key: ValueKey(ids[i]),
            title:
                Text(track.title, maxLines: 1, overflow: TextOverflow.ellipsis),
            subtitle: track.artist == null
                ? null
                : Text(track.artist!,
                    maxLines: 1, overflow: TextOverflow.ellipsis),
          );
        },
      ),
    );
  }
}
