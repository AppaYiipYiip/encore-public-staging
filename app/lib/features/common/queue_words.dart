import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../jam/jam_providers.dart' show jamControllerProvider;
import 'format.dart';

/// What the app's menus say about the list they put a song into: the Jam's when the person is in one, the player's own queue otherwise.
/// One rule for every menu, swipe and message (P4-02 R4): the words come from here, never from an if-else in each file.
@immutable
class QueueWords {
  const QueueWords({required this.inJam});

  final bool inJam;

  String get addToQueue => inJam ? 'Add to Jam queue' : 'Add to queue';
  String get playNext => inJam ? 'Play next in the Jam' : 'Play next';
  String get added => inJam ? 'Added to the Jam' : 'Added to queue';
  String get willPlayNext =>
      inJam ? 'Will play next in the Jam' : 'Will play next';
  String get notAdded => 'Could not add to queue. Try again.';
  String get queueTitle => inJam ? 'Jam queue' : 'Queue';
  String get nothingQueued =>
      inJam ? 'Nothing in the Jam yet' : 'Nothing queued';

  String addedCount(int count) => inJam
      ? 'Added ${plural(count, 'song')} to the Jam'
      : 'Added ${plural(count, 'song')} to queue';

  String nextCount(int count) => inJam
      ? '${plural(count, 'song')} will play next in the Jam'
      : '${plural(count, 'song')} will play next';
}

/// The words of the menus now: a Jam's while this phone is in one. Read from the Jam's own state, so joining and leaving change them
/// at once (the player object stays the same through both, so asking it would keep the first answer).
final queueWordsProvider = Provider<QueueWords>((ref) => QueueWords(
    inJam: ref.watch(jamControllerProvider.select((jam) => jam.inJam))));
