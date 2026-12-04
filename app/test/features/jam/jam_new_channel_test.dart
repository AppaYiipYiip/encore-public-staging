import 'dart:async';

import 'package:encore/core/result.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/jam/jam_clock.dart';
import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_songs.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/jam/jam_wiring.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/features/providers.dart'
    show enginePlaybackFacadeProvider;
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// A live channel that answers the clock at once.
class _Channel implements JamChannel {
  _Channel(this.server, {this.isConnected = true});

  @override
  final int server;
  @override
  bool isConnected;
  final StreamController<LiveEvent> frames = StreamController.broadcast();
  final StreamController<bool> up = StreamController.broadcast();
  int clockAsked = 0;

  Future<void> close() async {
    await frames.close();
    await up.close();
  }

  @override
  Stream<LiveEvent> get events => frames.stream;
  @override
  Stream<bool> get connection => up.stream;

  bool? kept;
  @override
  void keep(bool needed) => kept = needed;
  @override
  void hurry() {}

  @override
  bool send(Map<String, Object?> message) {
    clockAsked++;
    scheduleMicrotask(() => frames.add(LiveEvent('jam.clock',
        {'type': 'jam.clock', 't0': message['t0'], 'serverMs': 1000})));
    return true;
  }

  void says(int rev) => frames.add(LiveEvent('jam.state',
      {'type': 'jam.state', 'state': snapshotJson(rev: rev, playing: true)}));
}

class _Current extends Notifier<JamChannel?> {
  @override
  JamChannel? build() => _first;
  static JamChannel? _first;
  void change(JamChannel? to) => state = to;
}

final _current = NotifierProvider<_Current, JamChannel?>(_Current.new);

class _Songs implements JamSongPlayer {
  _Songs(this.player);
  final FakePlaybackFacade player;
  int loads = 0;

  @override
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached}) async {
    loads++;
    reached?.call();
    player.emit(PlaybackSnapshot(
        track: NowPlayingTrack(id: entry.ref, title: entry.song.title),
        isPlaying: playing,
        duration: const Duration(seconds: 200)));
    return true;
  }

  @override
  Future<void> prepare(List<JamEntry> entries) async {}
}

void main() {
  late FakeJamServer server;
  late FakePlaybackFacade player;
  late _Songs songs;
  late _Channel first;
  late ProviderContainer container;

  Future<void> settle() =>
      Future<void>.delayed(const Duration(milliseconds: 30));

  setUp(() async {
    server = FakeJamServer();
    player = FakePlaybackFacade();
    songs = _Songs(player);
    first = _Channel(1);
    addTearDown(first.close);
    _Current._first = first;
    container = ProviderContainer(overrides: [
      jamChannelProvider.overrideWith((ref) => ref.watch(_current)),
      jamServerProvider.overrideWith((ref) async => server),
      jamDeviceIdProvider.overrideWithValue(() => 'dv_me'),
      jamStartProvider.overrideWithValue(() async => null),
      jamClockProvider.overrideWithValue((send) => JamClockSync(
          send: send,
          quickEvery: const Duration(milliseconds: 1),
          every: const Duration(hours: 1))),
      enginePlaybackFacadeProvider.overrideWithValue(player),
      jamSongPlayerProvider.overrideWithValue(songs),
      jamInterruptionsProvider
          .overrideWithValue(const Stream<JamInterruption>.empty()),
    ]);
    addTearDown(container.dispose);
    container.listen(jamControllerProvider, (_, __) {});
    container.listen(jamSpeakerProvider, (_, __) {});
    await settle();
    server.replies.add(Result.ok(answerOf(snapshot(playing: true))));
    server.now = answerOf(snapshot(playing: true));
    await container.read(jamControllerProvider.notifier).join('ABCDE-FGHJK');
    await settle();
    expect(songs.loads, 1);
    player.calls.clear();
    server.calls.clear();
  });

  JamSession now() => container.read(jamControllerProvider);
  Future<void> changeTo(JamChannel? channel) async {
    container.read(_current.notifier).change(channel);
    await settle();
  }

  test(
      'a new channel to the same server carries on the Jam: the player is not given up, and only the new channel is heard',
      () async {
    final next = _Channel(1);
    await changeTo(next);
    expect(now().inJam, isTrue);
    expect(player.calls, isNot(contains('yield')));
    expect(songs.loads, 1);
    expect(server.calls, contains('current'), reason: 'asked again at once');
    expect(next.clockAsked, greaterThan(0), reason: 'the clock asks over it');

    next.says(5);
    await settle();
    expect(now().jam!.rev, 5);
    first.says(9);
    await settle();
    expect(now().jam!.rev, 5, reason: 'the old channel is not listened to');
  });

  test('a new channel that is not up yet: the Jam is kept and says so',
      () async {
    await changeTo(_Channel(1, isConnected: false));
    expect(now().inJam, isTrue);
    expect(now().reconnecting, isTrue);
    expect(player.calls, isNot(contains('yield')));
  });

  test(
      'the channel of another server: the Jam is forgotten, the player given up',
      () async {
    await changeTo(_Channel(2, isConnected: false));
    expect(now().phase, JamPhase.none);
    expect(player.calls, contains('yield'));
  });

  test('signed out: the same', () async {
    await changeTo(null);
    expect(now().phase, JamPhase.none);
    expect(player.calls, contains('yield'));
  });
}
