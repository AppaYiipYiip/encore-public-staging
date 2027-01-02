import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/connection.dart';
import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/result.dart';
import '../../data/catalogue/catalogue_models.dart';
import '../../data/encore/encore_api.dart';
import '../../data/sync/sync_state_store.dart';
import '../recs/recs_providers.dart';

/// "Reported as AI" (docs/17): the label comes inside the server's answers; the switch and the list's credit are asked of a server that
/// lists the feature `ai-labels`, and only of one.
final aiApiProvider = Provider<EncoreApi?>((ref) {
  if (ref.watch(serverKindProvider) != ServerKind.encore) return null;
  if (!(ref.watch(serverFeaturesProvider).value?.contains('ai-labels') ??
      false)) {
    return null;
  }
  return ref.watch(sessionProvider).value?.encoreApi;
});

/// The labels of catalogue songs that got a row in this run. The server marks a song only once it holds a file of it, so until then
/// the row and the queue learn the label from the catalogue answer the person tapped.
final seenAiProvider = Provider<Map<String, AiReport>>((ref) => {});

/// What the server says of one song it knows (`GET refs/{id}`): the player asks for the song it shows, because the phone's library
/// rows carry no flag. `null` for no report, another kind of id, or an ask that failed.
final songAiProvider =
    FutureProvider.autoDispose.family<AiReport?, String>((ref, id) async {
  final seen = ref.read(seenAiProvider)[id];
  if (seen != null) return seen;
  final api = ref.watch(aiApiProvider);
  if (api == null || !id.startsWith('sr_')) return null;
  return (await api.ref(id)).valueOrNull?.ai;
});

/// The person's "No AI music" as the server holds it; `null` where there is no such switch or the server could not be asked.
final noAiMusicProvider =
    AsyncNotifierProvider<NoAiMusic, bool?>(NoAiMusic.new);

class NoAiMusic extends AsyncNotifier<bool?> {
  static const _key = 'ai.noAiMusic';

  @override
  Future<bool?> build() async {
    final api = ref.watch(aiApiProvider);
    if (api == null) return null;
    // A first ask that found no server is asked again when it answers.
    ref.listen(serverFindingProvider, (_, now) {
      if (now.value == ServerFinding.answering && !state.isLoading) {
        ref.invalidateSelf();
      }
    });
    final server = ref.watch(sessionProvider).value?.server.id;
    final store = server == null
        ? null
        : SyncStateStore(ref.watch(databaseProvider), server);
    final answer = (await api.me()).valueOrNull?.noAiMusic;
    if (answer != null) {
      await store?.set(_key, '$answer');
      return answer;
    }
    // Not answered: what the person last had on this phone holds.
    final kept = await store?.get(_key);
    return kept == null ? null : kept == 'true';
  }

  /// The switch moves at once and goes back, with the reason returned, if the server did not take it. `null` means it worked.
  Future<AppFailure?> choose(bool on) async {
    final api = ref.read(aiApiProvider);
    final before = state.value;
    if (api == null || before == null) return null;
    state = AsyncData(on);
    final failure = (await api.setNoAiMusic(on)).failureOrNull;
    if (!ref.mounted) return failure;
    if (failure != null) {
      state = AsyncData(before);
    } else {
      final server = ref.read(sessionProvider).value?.server.id;
      if (server != null) {
        await SyncStateStore(ref.read(databaseProvider), server)
            .set(_key, '$on');
      }
      // The server leaves them out of its suggestions from now: ask for the shelves again.
      ref.invalidate(recsHomeProvider);
    }
    return failure;
  }
}
