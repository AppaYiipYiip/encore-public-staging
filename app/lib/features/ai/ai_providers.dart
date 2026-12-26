import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/result.dart';
import '../../data/encore/encore_api.dart';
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

/// The person's "No AI music" as the server holds it; `null` where there is no such switch or the server could not be asked.
final noAiMusicProvider =
    AsyncNotifierProvider<NoAiMusic, bool?>(NoAiMusic.new);

class NoAiMusic extends AsyncNotifier<bool?> {
  @override
  Future<bool?> build() async {
    final api = ref.watch(aiApiProvider);
    if (api == null) return null;
    return (await api.me()).valueOrNull?.noAiMusic;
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
      // The server leaves them out of its suggestions from now: ask for the shelves again.
      ref.invalidate(recsHomeProvider);
    }
    return failure;
  }
}
