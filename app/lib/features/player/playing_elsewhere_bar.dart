import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../app/playing_elsewhere.dart';
import '../../design/tokens.dart';
import '../jam/jam_providers.dart';

/// "Playing on `<name>`" with "Play here" (P2-09, drawing S-36): shown while another of the person's devices is the one playing. A person
/// whose Jam is on another device is told that instead (P4-02): "Play here" would take the sound from the Jam and bring back the song from
/// before it. A phone in a Jam that plays and is silent here (a remote, or the Jam plays on one device only) says so, or the player would
/// show "playing" with no sound.
class PlayingElsewhereBar extends ConsumerWidget {
  const PlayingElsewhereBar(
      {super.key,
      this.padding =
          const EdgeInsets.fromLTRB(Space.sm, 0, Space.sm, Space.xs)});

  final EdgeInsets padding;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final jam = ref.watch(jamControllerProvider);
    if (jam.elsewhere && jam.inUse) {
      final device = jam.me?.devices.firstOrNull?.name ?? 'another device';
      return _line(context, 'Your Jam is on $device', 'Open Jam',
          () => Nav.jam(context));
    }
    final mine = jam.myDevice;
    if (jam.live && jam.jam!.playing && !jam.iSound && mine != null) {
      final only = jamOnlyElsewhereSentence(jam.jam!, mine, jam.me?.person);
      if (only != null) {
        return _line(context, only, 'Open Jam', () => Nav.jam(context));
      }
      if (!mine.plays) {
        return _line(
            context,
            kJamRemoteSentence,
            'Play here',
            () => unawaited(
                ref.read(jamControllerProvider.notifier).setPlaysHere(true)));
      }
    }
    final there = ref.watch(playingElsewhereProvider);
    if (there == null) return const SizedBox.shrink();
    return _line(context, 'Playing on ${there.name}', 'Play here',
        () => unawaited(there.playHere()));
  }

  Widget _line(
      BuildContext context, String text, String action, VoidCallback onTap) {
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
                    text,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: context.text.bodyMedium?.copyWith(color: c.accent),
                  ),
                ),
                TextButton(onPressed: onTap, child: Text(action)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
