import 'dart:async';
import 'dart:convert';

import 'package:flutter/foundation.dart' show mapEquals;
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/connection.dart' show serverReachabilityProvider;
import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/logger.dart';
import '../../data/api/opensubsonic/json_read.dart';
import '../../data/encore/encore_api.dart';
import '../../data/encore/recs_models.dart';
import '../../data/sync/sync_state_store.dart';
import '../../domain/blocked_artists.dart';
import '../../playback/queue_model.dart';
import '../player/playback_facade.dart';
import '../providers.dart';

/// "Made for you" (docs/17): everything of it is there only on an Encore server that lists the feature `recs`. On any other server nothing
/// is shown and nothing is asked.
final recsOfferedProvider = Provider<bool>((ref) =>
    ref.watch(serverKindProvider) == ServerKind.encore &&
    (ref.watch(serverFeaturesProvider).value?.contains('recs') ?? false));

/// The server's calls, when it has the feature; a test puts its own in.
final recsApiProvider = Provider<EncoreApi?>((ref) {
  if (!ref.watch(recsOfferedProvider)) return null;
  return ref.watch(sessionProvider).value?.encoreApi;
});

/// How long until the shelves are asked for again: soon while the server is still making them.
const Duration kRecsWaitingAgain = Duration(minutes: 1);
const Duration kRecsAgain = Duration(hours: 1);

/// The shelves, or `null` where there are none to show (no feature, the server away, an answer that failed): Home never waits for them.
final recsHomeProvider = FutureProvider<RecsHome?>((ref) async {
  final api = ref.watch(recsApiProvider);
  if (api == null) return null;
  if (ref.watch(serverReachabilityProvider.select((r) => r.isAway))) {
    return null;
  }
  Timer? again;
  ref.onDispose(() => again?.cancel());
  final answer = await api.recsHome();
  final json = answer.valueOrNull;
  if (!ref.mounted) return null;
  final home = json == null ? null : RecsHome.fromJson(json);
  again = Timer(home?.state == 'waiting' ? kRecsWaitingAgain : kRecsAgain,
      ref.invalidateSelf);
  return home;
});

/// One artist this person said "Don't play" to.
typedef BlockedArtist = ({String id, String name});

/// The artists the person blocked, by [artistKey]: from the server's list, and kept on the phone so that it holds with the server away.
/// Empty on a server without the feature.
final blockedArtistsProvider =
    NotifierProvider<BlockedArtists, Map<String, BlockedArtist>>(
        BlockedArtists.new);

class BlockedArtists extends Notifier<Map<String, BlockedArtist>> {
  static const _key = 'recs.blocked';

  @override
  Map<String, BlockedArtist> build() {
    if (!ref.watch(recsOfferedProvider)) return const {};
    final server = ref.watch(sessionProvider).value?.server.id;
    if (server == null) return const {};
    ref.watch(recsApiProvider);
    unawaited(_load(SyncStateStore(ref.read(databaseProvider), server))
        .catchError((Object error) {
      Log.debug('recs', 'the blocked artists could not be read: $error');
    }));
    return const {};
  }

  Future<void> _load(SyncStateStore store) async {
    final kept = await store.get(_key);
    if (!ref.mounted) return;
    if (kept != null) {
      final rows = jsonDecode(kept);
      _set([for (final r in readObjectList(rows)) r]);
    }
    await refresh();
  }

  /// Asks the server for the list again. A failed ask changes nothing.
  Future<void> refresh() async {
    final api = ref.read(recsApiProvider);
    final server = ref.read(sessionProvider).value?.server.id;
    if (api == null || server == null) return;
    final rows = (await api.recsFeedback()).valueOrNull;
    if (rows == null || !ref.mounted) return;
    _set(rows);
    await SyncStateStore(ref.read(databaseProvider), server).set(
        _key,
        jsonEncode([
          for (final e in state.values)
            {'id': e.id, 'kind': 'block', 'artist': e.name},
        ]));
  }

  void _set(List<Map<String, dynamic>> rows) {
    final next = <String, BlockedArtist>{};
    for (final row in rows) {
      final id = readString(row['id']);
      final name = readString(row['artist']);
      if (readString(row['kind']) == 'block' && id != null && name != null) {
        next[artistKey(name)] = (id: id, name: name);
      }
    }
    if (!mapEquals(next, state)) state = next;
  }
}

/// Says no (`song` or `block`) and takes it back. Each answers whether the server took it.
class RecsFeedback {
  RecsFeedback(this._container);

  final ProviderContainer _container;

  /// The id to undo with, or null when the server did not take it.
  Future<String?> notForMe({String? ref, String? artist, String? title}) async {
    final api = _container.read(recsApiProvider);
    if (api == null) return null;
    final answer = await api.addRecsFeedback('song',
        ref: ref,
        artist: ref == null ? artist : null,
        title: ref == null ? title : null);
    final id = readString(answer.valueOrNull?['id']);
    if (id != null) _container.invalidate(recsHomeProvider);
    return id;
  }

  Future<String?> block(String artist) async {
    final api = _container.read(recsApiProvider);
    if (api == null) return null;
    final answer = await api.addRecsFeedback('block', artist: artist);
    final id = readString(answer.valueOrNull?['id']);
    if (id == null) return null;
    await _changed();
    await _dropFromQueue(artistKey(artist));
    return id;
  }

  Future<bool> undo(String id) async {
    final api = _container.read(recsApiProvider);
    if (api == null) return false;
    final answer = await api.deleteRecsFeedback(id);
    if (answer.failureOrNull != null) return false;
    await _changed();
    return true;
  }

  Future<void> _changed() async {
    _container.invalidate(recsHomeProvider);
    await _container.read(blockedArtistsProvider.notifier).refresh();
  }

  /// A blocked artist's songs waiting in the queue go, and the one playing is passed over.
  Future<void> _dropFromQueue(String key) async {
    final PlaybackFacade player = _container.read(playbackFacadeProvider);
    bool theirs(QueueItem item) =>
        item.artist != null && artistKey(item.artist!) == key;
    final queue = player.queue;
    for (var i = queue.items.length - 1; i > queue.currentIndex; i--) {
      if (theirs(queue.items[i])) await player.removeFromQueue(i);
    }
    final now = player.queue;
    if (now.currentIndex >= 0 &&
        now.currentIndex < now.items.length &&
        theirs(now.items[now.currentIndex]) &&
        player.snapshot.isPlaying) {
      await player.skipNext();
    }
  }
}
