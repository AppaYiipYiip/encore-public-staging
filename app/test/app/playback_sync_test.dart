import 'dart:async';

import 'package:dio/dio.dart';
import 'package:encore/app/playback_sync.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_encore_server.dart';
import '../support/fake_http.dart';
import '../support/test_app.dart';

EncoreApi _apiFor(FakeEncoreServer server) => EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      deviceId: 'dv_phone',
    );

EncorePlaybackState _state(
  String? ref, {
  required int rev,
  int positionMs = 74000,
  List<String>? queue,
  int index = 0,
  bool playing = false,
}) =>
    EncorePlaybackState(
      ref: ref,
      positionMs: positionMs,
      queue: queue ?? (ref == null ? const [] : [ref]),
      index: index,
      context: 'playlist:evening',
      shuffle: false,
      repeat: 'off',
      playing: playing,
      rev: rev,
      updatedAt: 0,
    );

QueueItem _item(String id, {String? title}) =>
    QueueItem(uid: 1, id: id, title: title ?? id, artist: 'Artist');

PlaybackSnapshot _snapshot(
  String id, {
  bool playing = false,
  Duration position = Duration.zero,
}) =>
    PlaybackSnapshot(
      track: NowPlayingTrack(id: id, title: id, artist: 'Artist'),
      isPlaying: playing,
      position: position,
      queueIndex: 0,
      queueLength: 1,
    );

Future<void> _drain() => pumpEventQueue(times: 30);

/// Runs [meanwhile] after the server has stored a playback write and before the
/// phone hears the answer; a returned response replaces that answer.
void _beforeWriteAnswer(
    FakeEncoreServer server, Future<FakeResponse?> Function() meanwhile) {
  final inner = server.adapter.fallback!;
  server.adapter.fallback = (request) async {
    final answer = await inner(request);
    if (request.method != 'PUT' || !request.uri.path.endsWith('/playback')) {
      return answer;
    }
    return await meanwhile() ?? answer;
  };
}

/// A phone that is playing, with the heartbeat fired by hand.
class _Listening {
  _Listening._(
      this.server, this.song, this.player, this.events, this.timers, this.sync);

  final FakeEncoreServer server;
  final String song;
  final FakePlaybackFacade player;
  final StreamController<LiveEvent> events;
  final List<_ManualTimer> timers;
  final PlaybackSync sync;

  static Future<_Listening> start() async {
    final server = FakeEncoreServer();
    final song = server.addRef('Long song', 'The Comets');
    final player = FakePlaybackFacade(_snapshot(song, playing: true));
    player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
    final events = StreamController<LiveEvent>.broadcast();
    final timers = <_ManualTimer>[];
    final sync = _sync(
      player: player,
      api: _apiFor(server),
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
      timers: timers,
    );
    await sync.start();
    await _drain();
    return _Listening._(server, song, player, events, timers, sync);
  }

  /// Fifteen more seconds of the song, and the heartbeat that follows.
  Future<void> beat(int n) async {
    player.emitPosition(Duration(seconds: 15 * n));
    await _drain();
    timers.last.fire();
    await _drain();
  }

  Future<void> close() async {
    await sync.dispose();
    await events.close();
  }
}

class _ManualTimer implements Timer {
  _ManualTimer(this.duration, this._callback);

  final Duration duration;
  final void Function() _callback;
  bool _cancelled = false;

  @override
  void cancel() => _cancelled = true;

  @override
  bool get isActive => !_cancelled;

  @override
  int get tick => 0;

  void fire() {
    if (!_cancelled) _callback();
  }
}

PlaybackSync _sync({
  required FakePlaybackFacade player,
  required EncoreApi? api,
  required PlaybackRevisionStore revisions,
  Duration heartbeat = const Duration(seconds: 15),
  List<_ManualTimer>? timers,
  Stream<LiveEvent>? events,
  int Function()? nowMs,
  bool Function()? suspended,
  Future<Map<String, TrackRow>> Function(List<String> ids)? lookupTracks,
  Future<void> Function(EncoreRef ref)? ingest,
}) =>
    PlaybackSync(
      player: player,
      api: () => api,
      liveEvents: () => events,
      lookupTracks: lookupTracks ?? ((_) async => const <String, TrackRow>{}),
      ingest: ingest ?? (_) async {},
      revisions: revisions,
      heartbeat: heartbeat,
      nowMs: nowMs ?? (() => 1790000000000),
      suspended: suspended ?? (() => false),
      timer: (duration, callback) {
        final timer = _ManualTimer(duration, callback);
        timers?.add(timer);
        return timer;
      },
    );

void main() {
  test('P2-08: the Encore playback contract carries a revision and conflict',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('First light', 'The Comets');

    final first = await api.playback();
    expect(first.valueOrNull!.rev, 0);

    final saved = (await api.putPlayback(_state(song, rev: 0))).valueOrNull!;
    expect(saved.conflicted, isFalse);
    expect(saved.state.rev, 1);
    expect(server.playbackWrites.single, _state(song, rev: 0).toWriteJson());

    final stale = (await api.putPlayback(_state(song, rev: 0))).valueOrNull!;
    expect(stale.conflicted, isTrue);
    expect(stale.state.rev, 1);
    expect(server.playbackWrites, hasLength(1),
        reason: 'a revision conflict must not change the saved state');
  });

  test(
      'P2-08: cold start reads a newer Encore state into a paused queue without audio',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('First light', 'The Comets',
        album: 'Night drive', durationMs: 201000);
    await api.putPlayback(_state(song, rev: 0, playing: true));
    final player = FakePlaybackFacade();
    final revisions = MemoryPlaybackRevisionStore();
    final sync = _sync(player: player, api: api, revisions: revisions);

    await sync.start();
    await _drain();

    expect(player.snapshot.track?.id, song);
    expect(player.snapshot.track?.title, 'First light');
    expect(player.snapshot.position, const Duration(seconds: 74));
    expect(player.snapshot.isPlaying, isFalse,
        reason: 'another device being active must never start sound here');
    expect(player.queue.items.map((item) => item.id), [song]);
    expect(revisions.value, 1);
    expect(server.calls['GET playback'], 1);
    expect(server.calls['GET refs/{id}'], 1,
        reason: 'only the saved song metadata is needed for the mini-player');
    expect(server.calls['GET refs/{id}/stream-url'], isNull,
        reason:
            'no stream or download is resolved before the person presses Play');
    await sync.dispose();
  });

  test('P2-08: a foreground read applies only a state newer than this phone',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Morning sea', 'The Comets');
    final player = FakePlaybackFacade();
    final sync = _sync(
        player: player, api: api, revisions: MemoryPlaybackRevisionStore());
    await sync.start();

    await api.putPlayback(_state(song, rev: 0, positionMs: 93000));
    await sync.refresh();
    await _drain();
    expect(player.snapshot.track?.id, song);
    expect(player.snapshot.position, const Duration(seconds: 93));

    final restores = player.calls.where((call) => call.startsWith('restore'));
    await sync.refresh();
    await _drain();
    expect(player.calls.where((call) => call.startsWith('restore')).length,
        restores.length,
        reason: 'the same revision must not reset a person\'s paused queue');
    await sync.dispose();
  });

  test('P2-08: a playback live event repairs from the saved server state',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Live update', 'The Comets');
    final events = StreamController<LiveEvent>.broadcast();
    final player = FakePlaybackFacade();
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
    );
    await sync.start();

    await api.putPlayback(_state(song, rev: 0, positionMs: 31000));
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await _drain();

    expect(player.snapshot.track?.id, song);
    expect(player.snapshot.position, const Duration(seconds: 31));
    expect(server.calls['GET playback'], 1,
        reason: 'the newer state in playback.changed avoids a second fetch');
    await sync.dispose();
    await events.close();
  });

  test('P2-08: an offline local snapshot survives and wins when it is newer',
      () async {
    final server = FakeEncoreServer()..clockMs = 100000;
    final api = _apiFor(server);
    final local = server.addRef('Phone song', 'The Comets');
    final remote = server.addRef('Tablet song', 'The Comets');
    var now = 100000;
    final player = FakePlaybackFacade(_snapshot(local));
    player.queueState = QueueSnapshot(items: [_item(local)], currentIndex: 0);
    final revisions = MemoryPlaybackRevisionStore();
    final events = StreamController<LiveEvent>.broadcast();
    final sync = _sync(
      player: player,
      api: api,
      revisions: revisions,
      nowMs: () => now,
      events: events.stream,
    );
    await sync.start();
    server.online = false;
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    expect(revisions.pendingAtMs, 100000,
        reason: 'a failed write keeps its local age across reconnects');

    server.online = true;
    server.clockMs = 110000;
    server.playbackState = {
      ..._state(remote, rev: 1).toWriteJson(),
      'activeDevice': null,
      'updatedAt': 90000,
    };
    now = 105000;
    events.add(const LiveEvent('hello', {}));
    await _drain();

    expect(server.playbackState['ref'], local);
    expect(server.playbackState['rev'], 2);
    expect(revisions.pendingAtMs, isNull);
    await sync.dispose();
    await events.close();
  });

  test('P2-08: a server without a clock wins an unsent local snapshot',
      () async {
    final server = FakeEncoreServer()
      ..clockMs = 100000
      ..playbackHasServerTime = false;
    final api = _apiFor(server);
    final local = server.addRef('Phone song', 'The Comets');
    final remote = server.addRef('Server song', 'The Comets');
    final player = FakePlaybackFacade(_snapshot(local));
    player.queueState = QueueSnapshot(items: [_item(local)], currentIndex: 0);
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      nowMs: () => 100001,
    );
    await sync.start();
    server.online = false;
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();

    server.online = true;
    server.playbackState = {
      ..._state(remote, rev: 1, positionMs: 12000).toWriteJson(),
      'activeDevice': null,
      'updatedAt': 1,
    };
    await sync.refresh();
    await _drain();

    expect(player.snapshot.track?.id, remote);
    expect(server.playbackState['ref'], remote,
        reason: 'a pre-serverTime contract conservatively keeps the server');
    await sync.dispose();
  });

  test('P2-08: a newer local conflict retries against the confirmed queue',
      () async {
    final server = FakeEncoreServer()..clockMs = 100000;
    final api = _apiFor(server);
    final local = server.addRef('Phone song', 'The Comets');
    final remote = server.addRef('Tablet song', 'The Comets');
    var now = 95000;
    final player = FakePlaybackFacade(_snapshot(local));
    player.queueState = QueueSnapshot(items: [_item(local)], currentIndex: 0);
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      nowMs: () => now,
    );
    await sync.start();
    server.online = false;
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    server.playbackState = {
      ..._state(remote, rev: 1, queue: [local]).toWriteJson(),
      'activeDevice': null,
      'updatedAt': 70000,
    };
    server.online = true;
    now = 96000;
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();

    expect(server.playbackState['ref'], local);
    expect(server.playbackWrites, hasLength(1));
    expect(server.playbackWrites.single.containsKey('queue'), isFalse,
        reason: 'the retry compares with the conflict state, not stale memory');
    await sync.dispose();
  });

  test('P2-08: a position-only live change moves without a full restore',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Still light', 'The Comets');
    final first = await api.putPlayback(_state(song, rev: 0, positionMs: 1000));
    final events = StreamController<LiveEvent>.broadcast();
    final player = FakePlaybackFacade();
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
    );
    await sync.start();
    await _drain();
    final restores =
        player.calls.where((call) => call.startsWith('restore')).length;

    final second = await api.putPlayback(
        _state(song, rev: first.valueOrNull!.state.rev, positionMs: 99000));
    events.add(LiveEvent('playback.changed', {
      'state': server.playbackState,
    }));
    await _drain();

    expect(second.valueOrNull!.state.rev, 2);
    expect(player.calls.where((call) => call.startsWith('restore')).length,
        restores);
    expect(player.calls, contains('setPausedPosition(99000)'));
    expect(server.calls['GET playback'], 1,
        reason: 'the state in the event is already newer than this phone');
    await sync.dispose();
    await events.close();
  });

  test('P2-08: a heartbeat does not resend a confirmed queue', () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Moving light', 'The Comets');
    final player = FakePlaybackFacade(_snapshot(song, playing: true));
    player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
    final timers = <_ManualTimer>[];
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      timers: timers,
    );
    await sync.start();
    timers.single.fire();
    await _drain();
    player.emitPosition(const Duration(seconds: 15));
    await _drain();
    timers.last.fire();
    await _drain();

    expect(server.playbackWrites, hasLength(2));
    expect(server.playbackWrites.first.containsKey('queue'), isTrue);
    expect(server.playbackWrites.last.containsKey('queue'), isFalse);
    await sync.dispose();
  });

  test('P2-08: missing queue names are looked up in batches before restore',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final ids = [
      for (var i = 0; i < 101; i++) server.addRef('Song $i', 'The Comets'),
    ];
    await api.putPlayback(_state(ids.first, rev: 0, queue: ids));
    final rows = <String, TrackRow>{};
    final player = FakePlaybackFacade();
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      lookupTracks: (asked) async => {
        for (final id in asked)
          if (rows[id] case final row?) id: row,
      },
      ingest: (ref) async {
        rows[ref.id] = TrackRow(
          serverId: 1,
          id: ref.id,
          title: ref.title,
          artist: ref.artist,
          missing: false,
          fingerprint: '',
          audioKey: '',
          syncRun: 0,
          isRef: true,
          explicit: false,
        );
      },
    );
    await sync.start();
    await _drain();

    expect(server.lookupAsked.map((batch) => batch.length), [100, 1]);
    expect(player.queue.items.last.title, 'Song 100');
    expect(server.calls['GET refs/{id}'], isNull,
        reason: 'the batch supplied even the current song');
    await sync.dispose();
  });

  test('P2-08: a server before refs lookup fetches only the current song',
      () async {
    final server = FakeEncoreServer()..hasRefsLookup = false;
    final api = _apiFor(server);
    final current = server.addRef('Current song', 'The Comets');
    final later = server.addRef('Later song', 'The Comets');
    await api.putPlayback(_state(current, rev: 0, queue: [current, later]));
    final player = FakePlaybackFacade();
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
    );
    await sync.start();
    await _drain();

    expect(server.lookupAsked, isEmpty);
    expect(server.calls['GET refs/{id}'], 1);
    expect(player.queue.items[1].title, 'A song');
    await sync.dispose();
  });

  test('P2-08: a Jam suspends resume sync then settles when it ends', () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Personal song', 'The Comets');
    await api.putPlayback(_state(song, rev: 0, positionMs: 27000));
    var inJam = true;
    final player = FakePlaybackFacade(_snapshot('jam-song', playing: true));
    player.queueState =
        QueueSnapshot(items: [_item('jam-song')], currentIndex: 0);
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      suspended: () => inJam,
    );
    await sync.start();
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    expect(server.calls['GET playback'], isNull);
    expect(server.playbackWrites, hasLength(1));

    inJam = false;
    sync.onSuspensionChanged();
    await _drain();
    expect(player.snapshot.track?.id, song);
    expect(server.playbackWrites, hasLength(1));
    await sync.dispose();
  });

  test(
      'P2-08: a pause read back in its own live frame, before the answer, is not applied to the phone that made it',
      () async {
    final phone = await _Listening.start();
    final done = phone.player.calls.length;
    _beforeWriteAnswer(phone.server, () async {
      phone.events.add(
          LiveEvent('playback.changed', {'state': phone.server.playbackState}));
      await _drain();
      return null;
    });

    phone.player
        .emit(_snapshot(phone.song, position: const Duration(seconds: 12)));
    await _drain();

    expect(phone.server.playbackWrites.single['positionMs'], 12000);
    expect(phone.player.calls, hasLength(done),
        reason: 'its own words are not news: the player is left alone');
    await phone.close();
  });

  test(
      'P2-08: coming back to the app while the pause is unanswered leaves the player alone',
      () async {
    final phone = await _Listening.start();
    final done = phone.player.calls.length;
    _beforeWriteAnswer(phone.server, () async {
      unawaited(phone.sync.refresh());
      await _drain();
      return null;
    });

    phone.player
        .emit(_snapshot(phone.song, position: const Duration(seconds: 12)));
    await _drain();

    expect(phone.server.playbackWrites.single['positionMs'], 12000);
    expect(phone.player.calls, hasLength(done));
    await phone.close();
  });

  test(
      'P2-08: a write the server stored but whose answer was lost does not stop the heartbeat',
      () async {
    final phone = await _Listening.start();
    var lose = true;
    _beforeWriteAnswer(phone.server, () async {
      if (!lose) return null;
      lose = false;
      return const FakeResponse.connectionError();
    });

    await phone.beat(1);
    phone.events.add(const LiveEvent('hello', {}));
    await _drain();
    await phone.beat(2);
    await phone.beat(3);

    expect(phone.server.playbackWrites, hasLength(3));
    expect(phone.server.playbackState['positionMs'], 45000);
    await phone.close();
  });

  test('P2-08: a playing phone and an idle phone settle without write-back',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final song = server.addRef('Shared song', 'The Comets');
    final events = StreamController<LiveEvent>.broadcast();
    final playing = FakePlaybackFacade(_snapshot(song, playing: true));
    playing.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
    final idle = FakePlaybackFacade();
    final timers = <_ManualTimer>[];
    final first = _sync(
      player: playing,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
      timers: timers,
    );
    final second = _sync(
      player: idle,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
    );
    await first.start();
    await second.start();
    await _drain();
    int reads() => server.adapter.requests
        .where((r) => r.method == 'GET' && r.uri.path.endsWith('/playback'))
        .length;
    final readsAtStart = reads();
    timers.single.fire();
    await _drain();
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await _drain();
    final restores =
        idle.calls.where((call) => call.startsWith('restore')).length;

    playing.emitPosition(const Duration(seconds: 30));
    await _drain();
    timers.last.fire();
    await _drain();
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await _drain();

    expect(server.playbackWrites, hasLength(2));
    expect(idle.calls.where((call) => call.startsWith('restore')).length,
        restores);
    expect(idle.calls, contains('setPausedPosition(30000)'));
    expect(reads(), readsAtStart,
        reason: 'the frame carries the state: nobody fetches it again');
    await first.dispose();
    await second.dispose();
    await events.close();
  });

  test(
      'P2-08: pause, seek, track change, and a fifteen-second heartbeat write the current position',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final player = FakePlaybackFacade(_snapshot('a', playing: true));
    player.queueState = QueueSnapshot(items: [_item('a')], currentIndex: 0);
    final timers = <_ManualTimer>[];
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      timers: timers,
    );
    await sync.start();
    expect(timers.single.duration, const Duration(seconds: 15));

    player.emit(_snapshot('a', position: const Duration(seconds: 12)));
    await _drain();
    expect(server.playbackWrites.single['playing'], isFalse,
        reason: 'pause is sent immediately');
    expect(server.playbackWrites.single['positionMs'], 12000);

    player.emit(_snapshot('a', position: const Duration(seconds: 48)));
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    expect(server.playbackWrites[1]['positionMs'], 48000,
        reason: 'a seek does not wait for the heartbeat');

    player.queueState = QueueSnapshot(items: [_item('b')], currentIndex: 0);
    player.emit(_snapshot('b', position: const Duration(seconds: 5)));
    await _drain();
    expect(server.playbackWrites[2]['ref'], 'b');

    player.emit(
        _snapshot('b', playing: true, position: const Duration(seconds: 21)));
    await _drain();
    timers.last.fire();
    await _drain();
    expect(server.playbackWrites.last['positionMs'], 21000,
        reason: 'only the current playhead is sent on the periodic write');
    expect(server.playbackWrites.last['playing'], isFalse,
        reason:
            'P2-08 records a resume point and leaves device takeover to P2-09');
    expect(server.playbackWrites, hasLength(4),
        reason: 'there is one bounded heartbeat, not one request per tick');
    await sync.dispose();
  });

  test('P2-08: another device\'s newer revision never replaces local listening',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final remote = server.addRef('Remote song', 'Other device');
    await api.putPlayback(_state(remote, rev: 0));
    final player = FakePlaybackFacade(_snapshot('local', playing: true));
    player.queueState = QueueSnapshot(items: [_item('local')], currentIndex: 0);
    final revisions = MemoryPlaybackRevisionStore();
    final timers = <_ManualTimer>[];
    final sync = _sync(
      player: player,
      api: api,
      revisions: revisions,
      timers: timers,
    );

    await sync.start();
    await _drain();
    timers.single.fire();
    await _drain();

    expect(player.snapshot.track?.id, 'local');
    expect(player.calls, isEmpty);
    expect(server.playbackWrites, hasLength(1),
        reason: 'a heartbeat from an older listening session must not replace '
            'the state another device just saved');
    expect(revisions.value, 0,
        reason: 'a state not applied locally remains eligible for the next '
            'cold-start read');
    await sync.dispose();
  });

  test(
      'P2-08: a conflict keeps the newer remote state instead of retrying old data',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final remote = server.addRef('Remote song', 'Other device');
    final player = FakePlaybackFacade(_snapshot('local'));
    player.queueState = QueueSnapshot(items: [_item('local')], currentIndex: 0);
    final sync = _sync(
        player: player, api: api, revisions: MemoryPlaybackRevisionStore());
    await sync.start();

    await api.putPlayback(_state(remote, rev: 0, positionMs: 45000));
    player.queueState = QueueSnapshot(items: [_item('mine')], currentIndex: 0);
    player.emit(_snapshot('mine', position: const Duration(seconds: 2)));
    await _drain();

    expect(server.playbackWrites, hasLength(1),
        reason: 'the stale local write receives 409 and is not retried');
    expect(player.snapshot.track?.id, remote);
    expect(player.snapshot.position, const Duration(seconds: 45));
    await sync.dispose();
  });

  test(
      'P2-08: offline and plain-server sync stay quiet and keep the local queue',
      () async {
    final server = FakeEncoreServer();
    final api = _apiFor(server);
    final player = FakePlaybackFacade(_snapshot('local'));
    player.queueState = QueueSnapshot(items: [_item('local')], currentIndex: 0);
    final sync = _sync(
        player: player, api: api, revisions: MemoryPlaybackRevisionStore());
    await sync.start();
    server.online = false;
    await sync.refresh();
    player.emit(_snapshot('local', position: const Duration(seconds: 8)));
    player.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    expect(player.snapshot.track?.id, 'local');
    expect(player.calls, isEmpty,
        reason: 'an offline failure is not shown by the player');
    await sync.dispose();

    final plain = FakePlaybackFacade(_snapshot('plain'));
    plain.queueState = QueueSnapshot(items: [_item('plain')], currentIndex: 0);
    final plainTimers = <_ManualTimer>[];
    final noEncore = _sync(
      player: plain,
      api: null,
      revisions: MemoryPlaybackRevisionStore(),
      timers: plainTimers,
    );
    await noEncore.start();
    plain.emit(_snapshot('plain', position: const Duration(seconds: 9)));
    plain.emitStateChange(PlaybackStateChange.seeked);
    await _drain();
    expect(server.calls['PUT playback'], isNull,
        reason: 'a non-Encore session must never use this endpoint');
    expect(plainTimers, isEmpty,
        reason: 'a plain music server has no playback-sync heartbeat');
    await noEncore.dispose();
  });
}
