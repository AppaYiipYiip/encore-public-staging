import 'dart:async';

import 'package:dio/dio.dart';
import 'package:encore/app/playback_sync.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/player/mini_player.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// A server on which another device saved a song, answered at once: a widget test's own clock never completes real network work, and running the sync outside that clock
/// deadlocks the database's own streams. The wire itself is tested in `test/data/encore/playback_sync_test.dart`.
class _SavedElsewhere extends EncoreApi {
  _SavedElsewhere()
      : super(
            dio: Dio(),
            baseUrl: () => Uri.parse('http://home.test:4540'),
            auth: () => const {});

  @override
  Future<Result<EncorePlaybackState>> playback() async =>
      Result.ok(EncorePlaybackState(
        ref: 'sr_saved',
        positionMs: 74000,
        queue: const ['sr_saved'],
        index: 0,
        context: 'playlist:evening',
        shuffle: false,
        repeat: 'off',
        playing: false,
        activeDevice: null,
        rev: 3,
        updatedAt: 0,
      ));

  @override
  Future<Result<EncoreRef>> ref(String id) async =>
      Result.ok(EncoreRef.fromJson({
        'id': id,
        'title': 'First light',
        'artists': ['The Comets'],
        'album': 'Night drive',
        'durationMs': 201000,
      }));

  @override
  Future<Result<Map<String, EncoreRef>>> lookupRefs(List<String> ids) async =>
      Result.ok(<String, EncoreRef>{});
}

void main() {
  testWidgets(
      'P2-08: a newer saved song appears paused in the mini-player until Play',
      (tester) async {
    final app = await pumpApp(tester);
    final sync = PlaybackSync(
      player: app.facade,
      api: _SavedElsewhere.new,
      liveEvents: () => null,
      lookupTracks: (_) async => const <String, TrackRow>{},
      ingest: (_) async {},
      revisions: MemoryPlaybackRevisionStore(),
    );

    unawaited(sync.start());
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));

    expect(find.byType(MiniPlayer), findsOneWidget);
    expect(find.text('First light'), findsOneWidget);
    final play = find.descendant(
        of: find.byType(MiniPlayer), matching: find.byType(PlayButton));
    expect(play, findsOneWidget);
    expect(tester.widget<PlayButton>(play).isPlaying, isFalse,
        reason: 'it waits, paused, for the person');
    expect(app.facade.calls, contains('restorePaused(1, at=0)'));
    expect(app.facade.calls, isNot(contains('toggle')));

    await tester.tap(play);
    await tester.pump();
    expect(app.facade.calls, contains('toggle'));
    unawaited(sync.dispose());
    await closeApp(tester, app.db);
  });
}
