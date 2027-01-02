import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/repos/downloads_repository.dart' show SongDownload;
import '../../design/tokens.dart';
import '../../playback/queue_model.dart';
import '../ai/ai_label.dart';
import '../ai/ai_providers.dart';
import '../common/cover_art.dart';
import '../common/encore_sheet.dart';
import '../common/format.dart';
import '../common/playlist_actions.dart';
import '../common/queue_words.dart';
import '../common/song_download_mark.dart';
import '../downloads/download_providers.dart';
import '../downloads/download_status.dart' show retrySongDownload;
import '../instant/instant_controller.dart';
import '../jam/jam_providers.dart';
import '../providers.dart';
import 'playback_facade.dart';

/// Streams the queue for the sheet (and anything else that wants it).
final queueSnapshotProvider = StreamProvider.autoDispose<QueueSnapshot>((ref) {
  final facade = ref.watch(playbackFacadeProvider);
  return Stream.multi((controller) {
    controller.add(facade.queue);
    final sub = facade.queueStream.listen(controller.add);
    controller.onCancel = sub.cancel;
  });
});

/// "Up next": what is playing, what comes next, drag to reorder, swipe to
/// remove (docs/06-ux-spec.md section 4.6).
Future<void> showQueueSheet(BuildContext context) {
  return showEncoreSheet<void>(
    context: context,
    builder: (_) => const FractionallySizedBox(
      heightFactor: 0.9,
      child: _QueueSheet(),
    ),
  );
}

class _QueueSheet extends ConsumerWidget {
  const _QueueSheet();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final facade = ref.watch(playbackFacadeProvider);
    final words = ref.watch(queueWordsProvider);
    final queue = ref.watch(queueSnapshotProvider).value ?? facade.queue;
    final snapshot = ref.watch(playbackSnapshotProvider).value;
    final jam = ref.watch(jamControllerProvider);
    final c = context.colors;

    final index = queue.currentIndex;
    final current =
        index >= 0 && index < queue.items.length ? queue.items[index] : null;
    final upNext = queue.upNext;
    final base = index + 1;

    // REQ-JAM-13 and the queue advisor's ruling of 22 Dec 2026: in a Jam the host
    // alone moves a song or clears what comes next, and only the host or the
    // person who added a song removes it.
    final inJam = jam.live;
    final mayArrange = !inJam || jam.isHost;
    final jamQueue = inJam ? jam.jam?.queue : null;
    final mine = <int>{
      if (jamQueue != null)
        for (final entry in jamQueue)
          if (entry.addedBy == jam.you) entry.entry,
    };
    bool mayRemove(QueueItem item) =>
        !inJam || jam.isHost || mine.contains(item.uid);

    // The drag handle and the list's move actions for a screen reader are
    // offered together, by the same mayArrange: ReorderableListView wraps
    // every row in "Move up / down / to the start / to the end" whatever its
    // handle is, so a guest's rows are a plain list.
    Widget rowBuilder(BuildContext context, int i) {
      final item = upNext[i];
      return Dismissible(
        key: ValueKey('q-${item.uid}'),
        direction: mayRemove(item)
            ? DismissDirection.endToStart
            : DismissDirection.none,
        background: Container(
          color: c.danger,
          alignment: Alignment.centerRight,
          padding: const EdgeInsets.only(right: Space.xl),
          child: const Icon(Icons.delete_outline_rounded, color: Colors.white),
        ),
        onDismissed: (_) => unawaited(facade.removeFromQueue(base + i)),
        child: _QueueRow(
          item: item,
          onTap: () => unawaited(facade.jumpToQueueIndex(base + i)),
          handle: mayArrange
              ? ReorderableDragStartListener(
                  index: i,
                  child: const Padding(
                    padding: EdgeInsets.all(Space.md),
                    child: Icon(Icons.drag_handle_rounded),
                  ),
                )
              : null,
        ),
      );
    }

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Padding(
          padding:
              const EdgeInsets.fromLTRB(Space.gutter, 0, Space.sm, Space.sm),
          child: Row(
            children: [
              Expanded(
                child:
                    Text(words.queueTitle, style: context.text.headlineSmall),
              ),
              // Not in a Jam: its entries are the Jam's songs, which have no library row to save (the ended page keeps them by a Like).
              if (queue.items.isNotEmpty && !words.inJam)
                TextButton(
                  onPressed: () => unawaited(_saveAsPlaylist(
                    context,
                    [
                      for (final i in queue.items)
                        if (i.isLibraryTrack) i.id,
                    ],
                    snapshot?.sourceName,
                  )),
                  child: const Text('Save'),
                ),
              if (upNext.isNotEmpty && mayArrange)
                TextButton(
                  onPressed: () {
                    // Cleared means cleared: a radio or a list still arriving must not fill the queue again.
                    ref.read(instantControllerProvider.notifier).endRun();
                    unawaited(facade.clearUpNext());
                  },
                  child: const Text('Clear'),
                ),
            ],
          ),
        ),
        if (current != null) ...[
          const _Label('Now playing'),
          _QueueRow(
            item: current,
            highlight: true,
            playing: snapshot?.isPlaying ?? false,
          ),
        ],
        _Label(upNext.isEmpty ? words.nothingQueued : 'Next up'),
        if (upNext.isEmpty)
          Padding(
            padding: const EdgeInsets.all(Space.gutter),
            child: Text(
              'Add songs with the three-dot menu or swipe a song to the right.',
              style: context.text.bodyMedium?.copyWith(color: c.onBgMuted),
            ),
          )
        else
          Expanded(
            child: mayArrange
                ? ReorderableListView.builder(
                    buildDefaultDragHandles: false,
                    padding: const EdgeInsets.only(bottom: Space.xxl),
                    itemCount: upNext.length,
                    onReorderItem: (oldIndex, newIndex) {
                      HapticFeedback.selectionClick();
                      unawaited(
                          facade.moveInQueue(base + oldIndex, base + newIndex));
                    },
                    itemBuilder: rowBuilder,
                  )
                : ListView.builder(
                    padding: const EdgeInsets.only(bottom: Space.xxl),
                    itemCount: upNext.length,
                    itemBuilder: rowBuilder,
                  ),
          ),
      ],
    );
  }
}

/// "Save" in the queue sheet: the whole queue (songs that are not in the library yet are left out) becomes a
/// playlist, named after what was playing from.
Future<void> _saveAsPlaylist(
  BuildContext context,
  List<String> trackIds,
  String? sourceName,
) async {
  if (trackIds.isEmpty) return;
  await createPlaylistFlow(
    context,
    trackIds: trackIds,
    suggestedName: sourceName == null ? 'My queue' : '$sourceName (queue)',
  );
}

class _Label extends StatelessWidget {
  const _Label(this.text);

  final String text;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(
          Space.gutter, Space.md, Space.gutter, Space.xs),
      child: Text(text, style: context.text.titleSmall),
    );
  }
}

class _QueueRow extends ConsumerWidget {
  const _QueueRow({
    required this.item,
    this.onTap,
    this.handle,
    this.highlight = false,
    this.playing = false,
  });

  final QueueItem item;
  final VoidCallback? onTap;
  final Widget? handle;
  final bool highlight;
  final bool playing;

  /// The drag handle or the playing sign, and, for a song whose download failed, the button that tries it again.
  Widget? _trailing(BuildContext context, WidgetRef ref, bool failed) {
    final end = handle ??
        (highlight
            ? Icon(
                playing ? Icons.volume_up_rounded : Icons.volume_mute_rounded,
                color: context.colors.accent,
              )
            : null);
    if (!failed) return end;
    return Row(mainAxisSize: MainAxisSize.min, children: [
      IconButton(
        tooltip: 'Try the download again',
        icon: const Icon(Icons.refresh_rounded),
        onPressed: () => retrySongDownload(ref, item.id),
      ),
      if (end != null) end,
    ]);
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final download =
        item.isLibraryTrack ? ref.watch(songDownloadProvider(item.id)) : null;
    final failed = download == SongDownload.failed;
    // A Jam's entries have no library row behind them here, so the server is asked about each one shown.
    final ai = item.directUri?.scheme == 'jam'
        ? ref.watch(songAiProvider(item.id)).value
        : aiOfJson(item.aiJson) ?? ref.read(seenAiProvider)[item.id];
    final subtitle = aiFirst(ai, [
      if (failed) songDownloadWords(download!),
      if (item.artist != null) item.artist!,
      if (item.duration != null) formatClock(item.duration!),
    ]).join(' • ');
    return ListTile(
      onTap: onTap,
      leading: SizedBox.square(
        dimension: 48,
        child: CoverArt(
          coverArtId: item.coverArt,
          imageUrl: item.imageUrl,
          fallbackArtist: item.album == null ? null : item.artist,
          fallbackLabel: item.album ?? item.title,
        ),
      ),
      title: Text(
        item.title,
        maxLines: 1,
        overflow: TextOverflow.ellipsis,
        style: context.text.bodyLarge?.copyWith(
          color: highlight ? c.accent : null,
          fontWeight: highlight ? FontWeight.w700 : null,
        ),
      ),
      subtitle: download == null
          ? Text(subtitle, maxLines: 1, overflow: TextOverflow.ellipsis)
          : Row(children: [
              Semantics(
                  label: songDownloadWords(download),
                  child: SongDownloadMark(download)),
              const SizedBox(width: 4),
              Flexible(
                  child: Text(subtitle,
                      maxLines: 1, overflow: TextOverflow.ellipsis)),
            ]),
      trailing: _trailing(context, ref, failed),
    );
  }
}
