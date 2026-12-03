import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/playing_elsewhere.dart';
import '../../design/tokens.dart';

/// "Playing on `<name>`" with "Play here" (P2-09, drawing S-36): shown while another of the person's devices is the one playing.
class PlayingElsewhereBar extends ConsumerWidget {
  const PlayingElsewhereBar(
      {super.key,
      this.padding =
          const EdgeInsets.fromLTRB(Space.sm, 0, Space.sm, Space.xs)});

  final EdgeInsets padding;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final there = ref.watch(playingElsewhereProvider);
    if (there == null) return const SizedBox.shrink();
    final c = context.colors;
    return Padding(
      padding: padding,
      child: Semantics(
        container: true,
        liveRegion: true,
        child: Material(
          color: c.surfaceHigh,
          borderRadius: BorderRadius.circular(Radii.card),
          child: Padding(
            padding: const EdgeInsets.only(left: Space.md, right: Space.xs),
            child: Row(
              children: [
                Icon(Icons.speaker_group_outlined, size: 20, color: c.accent),
                const SizedBox(width: Space.sm),
                Expanded(
                  child: Text(
                    'Playing on ${there.name}',
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                    style: context.text.bodyMedium?.copyWith(color: c.accent),
                  ),
                ),
                TextButton(
                  onPressed: () => unawaited(there.playHere()),
                  child: const Text('Play here'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
