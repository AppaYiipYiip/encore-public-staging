import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../data/jam/jam_models.dart';
import '../../design/tokens.dart';
import '../../domain/album_names.dart';
import '../ai/ai_label.dart';
import '../ai/ai_providers.dart';
import '../common/cover_art.dart';
import '../common/queue_words.dart';
import '../common/track_menu.dart';
import '../common/track_swipe.dart';
import '../common/widgets.dart';
import '../instant/song_marks.dart';
import '../instant/tap_play.dart';
import '../providers.dart';
import 'jam_providers.dart';
import 'jam_song_row.dart';

/// What a song of the ended page says when the server did not give it.
const String kJamSongNotGiven =
    'Your server did not give that song. Try again in a moment.';

/// A Jam that is over (design S-50): why, how long it was shared, and the songs it played, each with what any song of the app can do, so
/// that the ones worth keeping are liked into the person's own library (docs/13 section 5).
class JamEndedPage extends ConsumerWidget {
  const JamEndedPage({super.key, required this.session});

  final JamSession session;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final songs = session.played;
    final together = session.together;
    return ListView.builder(
      padding: const EdgeInsets.only(top: Space.sm, bottom: Space.xxl),
      itemCount: songs.length + 2,
      itemBuilder: (context, at) {
        if (at == 0) {
          return Padding(
            padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const SizedBox(height: Space.lg),
                Icon(Icons.groups_2_rounded, size: 40, color: c.accent),
                const SizedBox(height: Space.md),
                Text(jamOverSentence(session.why),
                    style: context.text.headlineSmall),
                if (together != null) ...[
                  const SizedBox(height: Space.xs),
                  Text(jamTogetherSentence(together),
                      style: context.text.bodyMedium
                          ?.copyWith(color: c.onBgMuted)),
                ],
                const SizedBox(height: Space.xl),
                if (songs.isNotEmpty)
                  Text('Songs from this Jam', style: context.text.titleMedium),
              ],
            ),
          );
        }
        if (at <= songs.length) {
          final entry = songs[at - 1];
          return _EndedSong(
              key: ValueKey('jam-ended-${entry.entry}'), entry: entry);
        }
        return Padding(
          padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (songs.isNotEmpty) ...[
                const SizedBox(height: Space.md),
                Text(
                  'Like the songs you want to keep. They are saved in your library.',
                  style: context.text.bodyMedium?.copyWith(color: c.onBgMuted),
                ),
              ],
              const SizedBox(height: Space.xl),
              FilledButton(
                onPressed: () {
                  ref.read(jamControllerProvider.notifier).close();
                  context.go('/home');
                },
                child: const Text('Back to Home'),
              ),
            ],
          ),
        );
      },
    );
  }
}

/// One song of the Jam. It is drawn from what the Jam said of it; the first thing done with it gives it its row in the phone's library (a
/// phone that played it has one already), and from then on it is a song like any other: tap, swipes, "..." menu, liked mark.
class _EndedSong extends ConsumerStatefulWidget {
  const _EndedSong({super.key, required this.entry});

  final JamEntry entry;

  @override
  ConsumerState<_EndedSong> createState() => _EndedSongState();
}

class _EndedSongState extends ConsumerState<_EndedSong> {
  /// The id the song's row turned out to have: its ref, unless the server had merged that into another.
  String? _id;
  bool _asking = false;

  Future<void> _withRow(void Function(TrackRow row) act) async {
    if (_asking) return;
    _asking = true;
    final read = ProviderScope.containerOf(context, listen: false).read;
    final messenger = ScaffoldMessenger.of(context);
    try {
      TrackRow? row;
      try {
        row = await jamSongRow(read, widget.entry.ref);
      } on Object catch (error) {
        Log.warn('jam', 'could not get a song of the Jam', error);
      }
      if (!mounted) return;
      if (row == null) {
        messenger
          ..hideCurrentSnackBar()
          ..showSnackBar(const SnackBar(content: Text(kJamSongNotGiven)));
        return;
      }
      setState(() => _id = row!.id);
      act(row);
    } finally {
      _asking = false;
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final song = widget.entry.song;
    final found = ref.watch(trackProvider(_id ?? widget.entry.ref)).value;
    final here = found == null || found.deletedAtMs != null ? null : found;
    final mark =
        here == null ? null : ref.watch(libraryMarkProvider(here.markKey));
    final ai = (here == null ? null : aiOfTrack(here)) ??
        ref.watch(songAiProvider(widget.entry.ref)).value;
    final facade = ref.watch(playbackFacadeProvider);
    final words = ref.watch(queueWordsProvider);
    final session = ref.watch(sessionProvider).value;
    final liked = here?.starredAtMs != null;
    final album = realAlbumName(here?.album ?? song.album);

    void menu() => unawaited(_withRow((row) => showTrackMenu(context, row)));

    return SwipeActions(
      id: 'jam-ended-${widget.entry.entry}',
      rightLabel: words.addToQueue,
      leftLabel: liked ? 'Unlike' : 'Like',
      leftIcon: liked ? Icons.heart_broken_rounded : Icons.favorite_rounded,
      onSwipeRight: () => unawaited(_withRow(
          (row) => swipeSongToQueue(context, facade, row, mark, words))),
      onSwipeLeft: session == null
          ? null
          : () => unawaited(
              _withRow((row) => swipeSongLike(context, session, row))),
      child: InkWell(
        onTap: () => unawaited(_withRow((row) => unawaited(
            playLibraryTracks(ref, [row], sourceName: 'Songs from a Jam')))),
        // A long press opens the same menu as the three dots (D-26).
        onLongPress: menu,
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 56),
          child: Padding(
            padding: const EdgeInsets.symmetric(
                horizontal: Space.gutter, vertical: Space.xs),
            child: Row(
              children: [
                SizedBox.square(
                  dimension: 48,
                  child: CoverArt(
                    coverArtId: here?.coverArt,
                    fallbackLabel: album ?? song.title,
                    fallbackArtist: album == null ? null : song.artist,
                  ),
                ),
                const SizedBox(width: Space.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(song.title,
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: context.text.bodyLarge
                              ?.copyWith(fontWeight: FontWeight.w500)),
                      if (song.artist != null || ai != null)
                        Text(
                            aiFirst(ai, [
                              if (song.artist != null) song.artist!,
                            ]).join(' • '),
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: context.text.bodyMedium),
                    ],
                  ),
                ),
                if (liked)
                  Padding(
                    padding: const EdgeInsets.only(left: Space.xs),
                    child: Icon(Icons.favorite_rounded,
                        size: 18, color: c.accent, semanticLabel: 'Liked'),
                  ),
                TrackMoreButton(onPressed: menu),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
