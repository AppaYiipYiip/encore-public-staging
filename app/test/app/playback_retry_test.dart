import 'package:encore/app/providers.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/features/player/deferred_playback_facade.dart';
import 'package:encore/features/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// REQ-PLR-02: the engine provider keeps a failed start for the app's whole
/// life. Try again must drop that cached failure, or every press would wait on
/// the same dead future and the player would stay dead.
void main() {
  test('Try again drops the engine provider\'s cached failure and tries again',
      () async {
    var tries = 0;
    final container = ProviderContainer(
      // Riverpod 3 retries failed providers by itself; the app turns that off
      // (bootstrap), and here it would count as engine starts.
      retry: (_, __) => null,
      overrides: [
        activeServerIdProvider.overrideWith((ref) => Stream.value(1)),
        playbackEngineProvider.overrideWith((ref) async {
          tries++;
          if (tries <= 3) throw StateError('no engine yet');
          return null; // a player with nothing to restore
        }),
      ],
    );
    addTearDown(container.dispose);

    final facade = container.read(enginePlaybackFacadeProvider);
    expect(facade, isA<DeferredPlaybackFacade>());
    final deferred = facade as DeferredPlaybackFacade;

    // Three tries, one second apart.
    while (deferred.startFailure == null) {
      await deferred.startFailureChanges.firstWhere((f) => f != null);
    }
    expect(deferred.startFailure!.attempts, 3);
    expect(tries, 3);

    await container.read(retryPlaybackStartProvider)();

    expect(tries, 4, reason: 'the fourth try is a real new start');
    expect(deferred.startFailure, isNull);
  });
}
