import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../app/session.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_models.dart';
import '../instant/song_marks.dart';
import '../player/playback_facade.dart';
import '../providers.dart';
import 'queue_words.dart';
import 'widgets.dart';

void _toast(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}

/// What a swipe to the right on a song does. A song the server already knows it cannot get is not added to a queue it would fail in: the
/// swipe says why (N-13, B-128).
void swipeSongToQueue(BuildContext context, PlaybackFacade facade,
    TrackRow track, EncoreUnavailable? mark, QueueWords words) {
  if (mark != null) {
    _toast(context, mark.sentence);
    return;
  }
  facade.addToQueue(track);
  _toast(context, words.added);
}

/// What a swipe to the left on a song does: like or unlike (local-first, queued for the server).
void swipeSongLike(
    BuildContext context, ServerSession session, TrackRow track) {
  final liked = track.starredAtMs != null;
  session.mutations.setTrackStarred(track.id, !liked);
  _toast(context, liked ? 'Removed from Liked Songs' : 'Added to Liked Songs');
}

/// Wires [SwipeActions] to a track: swipe right = add to queue, swipe left =
/// like / unlike.
class TrackSwipe extends ConsumerWidget {
  const TrackSwipe({
    super.key,
    required this.track,
    required this.index,
    required this.child,
  });

  final TrackRow track;

  /// Position in the list, so keys stay unique if a track appears twice.
  final int index;
  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final facade = ref.watch(playbackFacadeProvider);
    final words = ref.watch(queueWordsProvider);
    final session = ref.watch(sessionProvider).value;
    final liked = track.starredAtMs != null;
    final mark = ref.watch(libraryMarkProvider(track.markKey));

    return SwipeActions(
      id: '${track.id}-$index',
      rightLabel: words.addToQueue,
      leftLabel: liked ? 'Unlike' : 'Like',
      leftIcon: liked ? Icons.heart_broken_rounded : Icons.favorite_rounded,
      onSwipeRight: () => swipeSongToQueue(context, facade, track, mark, words),
      onSwipeLeft:
          session == null ? null : () => swipeSongLike(context, session, track),
      child: child,
    );
  }
}
