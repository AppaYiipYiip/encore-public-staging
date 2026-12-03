import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'playback_sync.dart';

/// What another of the person's devices is playing right now, and the way to bring it here (P2-09).
@immutable
class ElsewhereOnScreen {
  const ElsewhereOnScreen({required this.name, required this.playHere});

  final String name;
  final Future<void> Function() playHere;
}

class PlayingElsewhereNotifier extends Notifier<ElsewhereOnScreen?> {
  @override
  ElsewhereOnScreen? build() => null;

  void show(ElsewhereOnScreen? value) => state = value;
}

/// Null: nothing of this person's plays on another device.
final playingElsewhereProvider =
    NotifierProvider<PlayingElsewhereNotifier, ElsewhereOnScreen?>(
        PlayingElsewhereNotifier.new);

/// Keeps the screen in step with what [sync] learns, until [stopped] says the sync is gone.
void showElsewhere(PlaybackSync sync, PlayingElsewhereNotifier screen,
    {bool Function()? stopped}) {
  sync.elsewhere.addListener(() {
    if (stopped?.call() ?? false) return;
    final there = sync.elsewhere.value;
    screen.show(there == null
        ? null
        : ElsewhereOnScreen(name: there.name, playHere: sync.playHere));
  });
}
