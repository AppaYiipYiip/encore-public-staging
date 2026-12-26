import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../design/tokens.dart';
import '../ai/ai_label.dart';
import '../common/widgets.dart';
import '../providers.dart';
import 'recs_actions.dart';
import 'recs_home.dart';
import 'recs_providers.dart';

/// One mix of "Made for you", as a list that plays.
class MixScreen extends ConsumerWidget {
  const MixScreen({super.key, required this.mixId});

  final String mixId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final shelves = ref.watch(recsHomeProvider);
    final mix = shelves.value?.mix(mixId);
    if (mix == null) {
      return Scaffold(
        appBar: AppBar(),
        body: shelves.isLoading
            ? const Center(child: CircularProgressIndicator())
            : const EmptyState(
                icon: Icons.queue_music_rounded,
                title: 'This mix is not there now',
                message: 'Your server makes new ones as you listen.',
              ),
      );
    }
    final current = ref.watch(playbackSnapshotProvider).value;
    void play(int start, {bool shuffle = false}) =>
        unawaited(playRecs(ref, mix.songs,
            startIndex: start,
            sourceName: mix.title,
            id: mix.id,
            shuffle: shuffle));
    return Scaffold(
      appBar: AppBar(title: Text(mix.title)),
      body: ListView.builder(
        itemCount: mix.songs.length + 1,
        itemBuilder: (context, i) {
          if (i == 0) {
            return Padding(
              padding: const EdgeInsets.fromLTRB(
                  Space.gutter, 0, Space.gutter, Space.md),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(mix.subtitle, style: context.text.bodyMedium),
                  const SizedBox(height: Space.md),
                  Wrap(spacing: Space.sm, children: [
                    FilledButton.icon(
                      onPressed: () => play(0),
                      icon: const Icon(Icons.play_arrow_rounded),
                      label: const Text('Play'),
                    ),
                    OutlinedButton.icon(
                      onPressed: () => play(0, shuffle: true),
                      icon: const Icon(Icons.shuffle_rounded),
                      label: const Text('Shuffle'),
                    ),
                  ]),
                ],
              ),
            );
          }
          final song = mix.songs[i - 1];
          final playing = current?.track?.title == song.title &&
              current?.track?.artist == song.artist;
          return ListTile(
            leading: SizedBox.square(
              dimension: 48,
              child: recsCover(song.cover, song.title, radius: Radii.art),
            ),
            title: Text(song.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: context.text.bodyLarge
                    ?.copyWith(color: playing ? context.colors.accent : null)),
            subtitle: Text(aiFirst(song.ai, [song.artist]).join(' • '),
                maxLines: 1, overflow: TextOverflow.ellipsis),
            trailing: TrackMoreButton(
                onPressed: () => unawaited(showRecMenu(ref, song))),
            onTap: () => play(i - 1),
            onLongPress: () => unawaited(showRecMenu(ref, song)),
          );
        },
      ),
    );
  }
}
