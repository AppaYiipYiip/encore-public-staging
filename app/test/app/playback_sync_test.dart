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

import '../support/factories.dart';
import '../support/fake_encore_server.dart';
import '../support/fake_http.dart';
import '../support/test_app.dart';

EncoreApi _apiFor(FakeEncoreServer server, {String? device = 'dv_phone'}) =>
    EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      deviceId: device,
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
    timers.beats.last.fire();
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

  void fire({bool evenIfCancelled = false}) {
    if (!_cancelled || evenIfCancelled) _callback();
  }
}

extension on List<_ManualTimer> {
  /// The fifteen-second heartbeats asked for (a sounding phone also has its five-second look at the live channel).
  Iterable<_ManualTimer> get beats =>
      where((t) => t.duration == const Duration(seconds: 15));
}

PlaybackSync _sync({
  required FakePlaybackFacade player,
  required EncoreApi? api,
  required PlaybackRevisionStore revisions,
  Duration heartbeat = const Duration(seconds: 15),
  List<_ManualTimer>? timers,
  Stream<LiveEvent>? events,
  int Function()? nowMs,
  int Function()? steadyMs,
  bool Function()? suspended,
  Future<Map<String, TrackRow>> Function(List<String> ids)? lookupTracks,
  Future<void> Function(EncoreRef ref)? ingest,
  void Function(bool sounding)? holdLine,
  bool Function()? lineUp,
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
      steadyMs: steadyMs ?? nowMs ?? (() => 1790000000000),
      suspended: suspended ?? (() => false),
      holdLine: holdLine ?? (_) {},
      lineUp: lineUp ?? (() => true),
      timer: (duration, callback) {
        final timer = _ManualTimer(duration, callback);
        timers?.add(timer);
        return timer;
      },
    );

/// A phone with one song and its sync running, on a server with the one-device rules, and a tablet of the same person beside it.
class _Phone {
  _Phone._(this.server, this.song, this.other, this.api, this.player,
      this.events, this.timers, this.sync, this.now);

  final FakeEncoreServer server;
  final String song;

  /// What the tablet plays.
  final String other;
  final EncoreApi api;
  final FakePlaybackFacade player;
  final StreamController<LiveEvent> events;
  final List<_ManualTimer> timers;
  final PlaybackSync sync;

  /// This phone's wall clock and steady clock, in a box so a test can let time pass (or set the wall clock back).
  final List<int> now;

  /// Every time the sync asked for the live channel to be held, or let it go.
  late final List<bool> holds;

  /// Whether the live channel is connected, as the sync is told.
  late final List<bool> line;

  static Future<_Phone> start({
    bool oneDeviceRules = true,
    String? device = 'dv_phone',
    bool Function()? suspended,
  }) async {
    final server = FakeEncoreServer()
      ..clockMs = 10000000
      ..hasPlaybackClaim = oneDeviceRules;
    final song = server.addRef('Phone song', 'The Comets');
    final other = server.addRef('Tablet song', 'The Comets');
    final api = _apiFor(server, device: device);
    final player = FakePlaybackFacade(_snapshot(song));
    player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
    final events = StreamController<LiveEvent>.broadcast();
    final timers = <_ManualTimer>[];
    final now = [5000000, 5000000];
    final holds = <bool>[];
    final line = [true];
    final sync = _sync(
      holdLine: holds.add,
      lineUp: () => line[0],
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      events: events.stream,
      timers: timers,
      nowMs: () => now[0],
      steadyMs: () => now[1],
      suspended: suspended,
    );
    await sync.start();
    await _drain();
    return _Phone._(server, song, other, api, player, events, timers, sync, now)
      ..holds = holds
      ..line = line;
  }

  /// The five seconds of a phone whose channel is down go by.
  Future<void> fiveSeconds() async {
    for (final timer in [...timers]) {
      if (timer.duration == const Duration(seconds: 5) && timer.isActive) {
        timer.cancel();
        timer.fire(evenIfCancelled: true);
      }
    }
    await _drain();
  }

  /// Time passes on the phone and on the server alike.
  void later(Duration time) {
    now[0] += time.inMilliseconds;
    now[1] += time.inMilliseconds;
    server.clockMs += time.inMilliseconds;
  }

  /// The person presses Play: what the real player says and then shows.
  Future<void> pressPlay() async {
    player.emitStateChange(PlaybackStateChange.startedByPerson);
    player.emit(_snapshot(song, playing: true));
    await _drain();
  }

  /// The tablet takes the music: it claims, says what it plays, and (when the
  /// live channel works) this phone hears of it.
  Future<void> tabletTakes(
      {bool playing = true, int positionMs = 99000, bool heard = true}) async {
    final tablet = _apiFor(server, device: 'dv_tablet');
    final claim = (await tablet.claimPlayback(Duration.zero)).valueOrNull!;
    await tablet.putPlayback(_state(other,
        rev: claim.state.rev, positionMs: positionMs, playing: playing));
    if (heard) {
      events
          .add(LiveEvent('playback.changed', {'state': server.playbackState}));
    }
    await _drain();
  }

  /// The song is at [seconds] and the heartbeat fires.
  Future<void> beat(int seconds) async {
    player.emitPosition(Duration(seconds: seconds));
    await _drain();
    timers.lastWhere((t) => t.duration == const Duration(seconds: 15)).fire();
    await _drain();
  }

  /// How often this phone was told to give the music up.
  int get pauses => player.calls.where((c) => c == 'yield').length;

  Future<void> close() async {
    await sync.dispose();
    await events.close();
  }
}

void main() {
  group('P2-09 rule 10c: a start the player makes after a wait (B-176)', () {
    PlaybackSnapshot meaning(String id) => PlaybackSnapshot(
        track: NowPlayingTrack(id: id, title: id, artist: 'Artist'),
        isPlaying: true,
        isAudible: false,
        queueIndex: 0,
        queueLength: 1);

    /// A Play on a phone cut off from its server that never sounds: the flag says playing for a moment, then the player waits.
    Future<void> unheardPress(_Phone phone) async {
      phone.server.online = false;
      phone.player.emitStateChange(PlaybackStateChange.startedByPerson);
      phone.player.emit(meaning(phone.song));
      await _drain();
      phone.player.emit(_snapshot(phone.song));
      await _drain();
    }

    Future<TryAgain> tryAgain(_Phone phone) =>
        phone.player.asksBeforeTrying!(phone.song, Duration.zero);

    Iterable<Object> claimsOf(_Phone phone) =>
        phone.server.claims.where((c) => c.device == 'dv_phone');

    Iterable<Object> writesSince(_Phone phone, int writes) =>
        phone.server.playbackWrites.skip(writes);

    test(
        'the line back before the player tries: nothing is claimed or written by the sync itself, and the try is over',
        () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 30));
      await phone.tabletTakes(heard: false);
      phone.later(const Duration(seconds: 30));
      final writes = phone.server.playbackWrites.length;

      phone.events.add(const LiveEvent('hello', {}));
      await _drain();
      await phone.sync.refresh();
      await _drain();
      expect(claimsOf(phone), isEmpty);
      expect(writesSince(phone, writes), isEmpty);

      final told = await tryAgain(phone);
      await _drain();
      expect(told.answer, TryAgainAnswer.over);
      expect(claimsOf(phone), isEmpty);
      expect(writesSince(phone, writes), isEmpty);
      expect(phone.pauses, greaterThan(0));
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      expect(phone.server.playbackState['ref'], phone.other);
      await phone.close();
    });

    test('the other device has only paused since the press: over too',
        () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 10));
      await phone.tabletTakes(playing: false, heard: false);
      phone.later(const Duration(seconds: 50));

      expect((await tryAgain(phone)).answer, TryAgainAnswer.over);
      expect(claimsOf(phone), isEmpty);
      await phone.close();
    });

    test('the other device paused before the press: it goes on from there',
        () async {
      final phone = await _Phone.start();
      await phone.tabletTakes(playing: false, positionMs: 30000, heard: false);
      phone.later(const Duration(seconds: 60));
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 5));

      final told = await tryAgain(phone);

      expect(told.answer, TryAgainAnswer.go);
      expect(told.found?.position, const Duration(seconds: 30));
      expect(told.found?.list?.single.id, phone.other);
      expect(phone.server.claims.last.startedAgoMs, 5000);
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      await phone.close();
    });

    test('nothing said anywhere: it goes on, however long it waited', () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(hours: 3));

      final told = await tryAgain(phone);

      expect(told.answer, TryAgainAnswer.go);
      expect(told.found, isNull);
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      await phone.close();
    });

    /// A phone that holds the music and plays, then loses its server in the middle of the song.
    Future<void> lostMidSong(_Phone phone) async {
      await phone.pressPlay();
      phone.server.online = false;
      phone.later(const Duration(seconds: 1));
      phone.player
          .emit(_snapshot(phone.song, position: const Duration(seconds: 40)));
      await _drain();
      phone.later(const Duration(seconds: 1));
      phone.server.online = true;
    }

    test(
        'a holder that carries on after a lost connection claims nothing again',
        () async {
      final phone = await _Phone.start();
      await lostMidSong(phone);
      final claims = phone.server.claims.length;

      final told = await tryAgain(phone);

      expect(told.answer, TryAgainAnswer.go);
      expect(told.found, isNull);
      expect(phone.server.claims, hasLength(claims));
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      expect(phone.pauses, 0);
      await phone.close();
    });

    test('what a quiet device changed while the holder was away is taken',
        () async {
      final phone = await _Phone.start();
      await lostMidSong(phone);
      await _apiFor(phone.server, device: 'dv_tablet').putPlayback(_state(
          phone.song,
          rev: phone.server.playbackState['rev'] as int,
          positionMs: 100000));
      phone.later(const Duration(seconds: 5));

      final told = await tryAgain(phone);

      expect(told.answer, TryAgainAnswer.go);
      expect(told.found?.position, const Duration(seconds: 100));
      await phone.close();
    });

    test('a wall clock set back while it waited changes nothing', () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 10));
      await phone.tabletTakes(playing: false, heard: false);
      phone.later(const Duration(seconds: 50));
      phone.now[0] -= const Duration(minutes: 10).inMilliseconds;

      expect((await tryAgain(phone)).answer, TryAgainAnswer.over);
      await phone.close();
    });

    test('while the state cannot be read it neither goes nor claims', () async {
      final phone = await _Phone.start();
      await unheardPress(phone);

      expect((await tryAgain(phone)).answer, TryAgainAnswer.notYet);
      expect(claimsOf(phone), isEmpty);
      await phone.close();
    });

    test('a newer start the server refuses it for is over', () async {
      final phone = await _Phone.start();
      await phone.tabletTakes(playing: false, heard: false);
      phone.later(const Duration(seconds: 60));
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 10));
      // The tablet's person pressed Play since and has said nothing yet.
      await _apiFor(phone.server, device: 'dv_tablet')
          .claimPlayback(const Duration(seconds: 1));
      final writes = phone.server.playbackWrites.length;

      expect((await tryAgain(phone)).answer, TryAgainAnswer.over);
      await _drain();
      expect(writesSince(phone, writes), isEmpty);
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      await phone.close();
    });

    test(
        'a start that was paused or given up sends nothing, and the phone says things again afterwards',
        () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.player.onItsWay = false;
      phone.server.online = true;
      final writes = phone.server.playbackWrites.length;

      phone.events.add(const LiveEvent('hello', {}));
      await _drain();
      expect(claimsOf(phone), isEmpty);
      expect(writesSince(phone, writes), isEmpty);

      phone.player.emitStateChange(PlaybackStateChange.seeked);
      await _drain();
      expect(writesSince(phone, writes), isNotEmpty);
      expect(claimsOf(phone), isEmpty);
      await phone.close();
    });

    test('a start that sounds after all is claimed at once', () async {
      final phone = await _Phone.start();
      await unheardPress(phone);
      phone.server.online = true;
      phone.later(const Duration(seconds: 8));

      phone.player.emit(_snapshot(phone.song, playing: true));
      await _drain();

      expect(phone.server.claims.single.startedAgoMs, 8000);
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      await phone.close();
    });

    test('nothing of a start that never sounded is kept across a restart',
        () async {
      final server = FakeEncoreServer()
        ..clockMs = 10000000
        ..hasPlaybackClaim = true;
      final song = server.addRef('Phone song', 'The Comets');
      final player = FakePlaybackFacade(_snapshot(song));
      player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
      final revisions = MemoryPlaybackRevisionStore();
      final sync =
          _sync(player: player, api: _apiFor(server), revisions: revisions);
      await sync.start();
      await _drain();
      server.online = false;

      player.emitStateChange(PlaybackStateChange.startedByPerson);
      player.emit(meaning(song));
      await _drain();
      player.emit(_snapshot(song));
      player.emitStateChange(PlaybackStateChange.seeked);
      await _drain();

      expect(revisions.pendingAtMs, isNull);
      await sync.dispose();
    });
  });

  group('P2-09: one device at a time', () {
    test('a person\'s start claims, and the holder says it plays', () async {
      final phone = await _Phone.start();

      await phone.pressPlay();

      expect(phone.server.claims.single.claimed, isTrue);
      expect(phone.server.claims.single.startedAgoMs, 0);
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      expect(phone.server.playbackState['playing'], isTrue);
      await phone.close();
    });

    test(
        'taken over, the phone pauses, and its late paused snapshot writes nothing over the other device',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();

      await phone.tabletTakes();

      expect(phone.pauses, 1);
      expect(phone.sync.elsewhere.value?.name, 'Tablet');
      final writes = phone.server.playbackWrites.length;
      // On a real phone the paused snapshot can come long after pause().
      phone.player
          .emit(_snapshot(phone.song, position: const Duration(seconds: 33)));
      await _drain();
      expect(phone.server.playbackWrites, hasLength(writes));
      expect(phone.server.playbackState['positionMs'], 99000);
      await phone.close();
    });

    test(
        'taken over by a device that has already paused, the forced pause still writes nothing',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();

      await phone.tabletTakes(playing: false);

      expect(phone.pauses, 1);
      expect(phone.sync.elsewhere.value, isNull,
          reason: 'nothing plays elsewhere');
      final writes = phone.server.playbackWrites.length;
      phone.player
          .emit(_snapshot(phone.song, position: const Duration(seconds: 33)));
      await _drain();
      expect(phone.server.playbackWrites, hasLength(writes));
      expect(phone.server.playbackState['ref'], phone.other);
      await phone.close();
    });

    test(
        'a paused device\'s bookmark does not stop the holder\'s heartbeat (channel down)',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      final tablet = _apiFor(phone.server, device: 'dv_tablet');
      await tablet.putPlayback(_state(phone.other,
          rev: phone.server.playbackState['rev'] as int, positionMs: 5000));

      await phone.beat(20);
      expect(phone.server.playbackState['ref'], phone.song,
          reason: 'the holder wins the conflict and writes again');
      expect(phone.server.playbackState['positionMs'], 20000);
      await phone.beat(35);

      expect(phone.server.playbackState['positionMs'], 35000);
      expect(phone.server.playbackState['playing'], isTrue);
      expect(phone.pauses, 0);
      await phone.close();
    });

    test(
        'a paused device\'s bookmark heard live does not stop the holder either',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      final tablet = _apiFor(phone.server, device: 'dv_tablet');
      await tablet.putPlayback(_state(phone.other,
          rev: phone.server.playbackState['rev'] as int, positionMs: 5000));
      phone.events.add(
          LiveEvent('playback.changed', {'state': phone.server.playbackState}));
      await _drain();

      await phone.beat(20);

      expect(phone.server.playbackState['ref'], phone.song);
      expect(phone.server.playbackState['positionMs'], 20000);
      expect(phone.pauses, 0);
      await phone.close();
    });

    test('while another device plays, this phone\'s own seek stays here',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      await phone.tabletTakes();
      phone.player.emit(_snapshot(phone.song));
      await _drain();
      final writes = phone.server.playbackWrites.length;

      phone.player.emitPosition(const Duration(seconds: 48));
      phone.player.emitStateChange(PlaybackStateChange.seeked);
      await _drain();

      expect(phone.server.playbackWrites, hasLength(writes));
      expect(phone.server.playbackState['positionMs'], 99000);
      await phone.close();
    });

    test(
        'a takeover heard live stops this phone at once, also while a write of its own is stuck',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      final stuck = Completer<void>();
      var hold = true;
      _beforeWriteAnswer(phone.server, () async {
        if (hold) {
          hold = false;
          await stuck.future;
        }
        return null;
      });
      await phone.beat(20);

      await phone.tabletTakes();

      expect(phone.pauses, greaterThan(0),
          reason: 'the stuck write is still unanswered');
      stuck.complete();
      await _drain();
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      expect(phone.server.playbackState['positionMs'], 99000);
      expect(phone.sync.elsewhere.value?.name, 'Tablet',
          reason: 'the late answer is older than the takeover');
      await phone.close();
    });

    test(
        'a phone a call had paused gives the music up when it loses the lease, then shows what the other plays (B-142)',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      // The call: the player goes quiet without anybody pressing anything.
      phone.player.emit(_snapshot(phone.song));
      await _drain();

      await phone.tabletTakes();

      expect(phone.pauses, greaterThan(0));
      expect(phone.player.snapshot.track?.id, phone.other);
      expect(phone.sync.elsewhere.value?.name, 'Tablet');
      await phone.close();
    });

    test(
        'a phone a call had paused gives the music up also when it only learns it by asking (B-142)',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      phone.player.emit(_snapshot(phone.song));
      await _drain();
      await phone.tabletTakes(heard: false);
      expect(phone.pauses, 0);

      await phone.sync.refresh();
      await _drain();

      expect(phone.pauses, greaterThan(0));
      await phone.close();
    });

    test(
        'a paused phone gives the music up at once on a live frame, also while its pause is still being written (B-142)',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      final stuck = Completer<void>();
      var hold = true;
      _beforeWriteAnswer(phone.server, () async {
        if (hold) {
          hold = false;
          await stuck.future;
        }
        return null;
      });
      phone.player.emit(_snapshot(phone.song));
      await _drain();

      await phone.tabletTakes();

      expect(phone.pauses, greaterThan(0),
          reason: 'the call may end before that write is answered');
      stuck.complete();
      await _drain();
      await phone.close();
    });

    test(
        'a server that could not say what it can do at the start is still obeyed on a live frame (B-144)',
        () async {
      final server = FakeEncoreServer()
        ..clockMs = 10000000
        ..failInfo = true;
      final other = server.addRef('Tablet song', 'The Comets');
      final player = FakePlaybackFacade();
      final events = StreamController<LiveEvent>.broadcast();
      final sync = _sync(
          player: player,
          api: _apiFor(server),
          revisions: MemoryPlaybackRevisionStore(),
          events: events.stream);
      await sync.start();
      await _drain();
      server.failInfo = false;
      final tablet = _apiFor(server, device: 'dv_tablet');
      final claim = (await tablet.claimPlayback(Duration.zero)).valueOrNull!;
      await tablet
          .putPlayback(_state(other, rev: claim.state.rev, playing: true));

      events
          .add(LiveEvent('playback.changed', {'state': server.playbackState}));
      await _drain();

      expect(sync.elsewhere.value?.name, 'Tablet');
      await sync.dispose();
      await events.close();
    });

    test(
        'B-175: while this phone sounds it asks for the live channel to be held, and lets it go when the sound stops',
        () async {
      final phone = await _Phone.start();
      expect(phone.holds.where((held) => held), isEmpty, reason: 'quiet');

      await phone.pressPlay();
      expect(phone.holds.last, isTrue);
      await phone.tabletTakes();
      phone.player.emit(_snapshot(phone.song));
      await _drain();

      expect(phone.holds.last, isFalse, reason: 'taken over: quiet again');
      await phone.pressPlay();
      expect(phone.holds.last, isTrue);
      await phone.close();
      expect(phone.holds.last, isFalse, reason: 'the layer is gone');
    });

    test(
        'B-175: with the live channel down a sounding phone learns of a takeover by reading, within five seconds, and writes nothing',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      phone.line[0] = false;
      await phone.tabletTakes(heard: false);
      final writes = phone.server.playbackWrites.length;
      expect(phone.pauses, 0);

      await phone.fiveSeconds();

      expect(phone.pauses, 1);
      expect(phone.sync.elsewhere.value?.name, 'Tablet');
      expect(phone.server.playbackWrites, hasLength(writes));
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      await phone.close();
    });

    test(
        'B-175: with the channel down and nobody else, the read changes nothing: no pause, and the heartbeat goes on writing',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      phone.line[0] = false;
      final writes = phone.server.playbackWrites.length;
      final reads = phone.server.playbackReads;

      await phone.fiveSeconds();

      expect(phone.server.playbackReads, reads + 1);
      expect(phone.pauses, 0);
      expect(phone.server.playbackWrites, hasLength(writes),
          reason: 'a read, never a write');

      await phone.beat(20);

      expect(phone.server.playbackWrites, hasLength(writes + 1));
      expect(phone.server.playbackState['positionMs'], 20000);
      expect(phone.server.playbackState['playing'], isTrue);
      expect(phone.pauses, 0);
      await phone.close();
    });

    test('B-175: with the channel connected nothing is read every five seconds',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      final reads = phone.server.playbackReads;

      await phone.fiveSeconds();

      expect(phone.server.playbackReads, reads);
      expect(phone.pauses, 0);
      await phone.close();
    });

    test('with the live channel down the next heartbeat stops this phone',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      await phone.tabletTakes(heard: false);
      expect(phone.pauses, 0);

      await phone.beat(20);

      expect(phone.pauses, 1);
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      expect(phone.server.playbackState['ref'], phone.other);
      await phone.close();
    });

    test(
        'a player that comes back by itself after another device pressed Play is paused again',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      phone.later(const Duration(seconds: 30));
      await phone.tabletTakes();
      phone.player.emit(_snapshot(phone.song));
      await _drain();
      phone.later(const Duration(seconds: 30));

      // The platform player resumes after a phone call: nobody pressed anything.
      phone.player.emit(_snapshot(phone.song, playing: true));
      await _drain();

      expect(phone.server.claims.last.device, 'dv_phone');
      expect(phone.server.claims.last.claimed, isFalse);
      expect(phone.server.claims.last.startedAgoMs, 60000);
      expect(phone.pauses, 2);
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      await phone.close();
    });

    test(
        'a start made out of reach claims on return, and yields to a newer one without writing over it',
        () async {
      final phone = await _Phone.start();
      phone.server.online = false;
      await phone.pressPlay();
      phone.server.online = true;
      phone.later(const Duration(seconds: 30));
      await phone.tabletTakes(heard: false);
      phone.later(const Duration(seconds: 30));

      phone.events.add(const LiveEvent('hello', {}));
      await _drain();

      expect(phone.server.claims.last.device, 'dv_phone');
      expect(phone.server.claims.last.claimed, isFalse);
      expect(phone.pauses, greaterThan(0));
      expect(phone.server.playbackState['ref'], phone.other);
      await phone.close();
    });

    test('right after sign-in the claim waits for the device id', () async {
      final phone = await _Phone.start(device: null);
      await phone.pressPlay();
      expect(phone.server.claims, isEmpty);

      phone.api.deviceId = 'dv_phone';
      await phone.beat(15);

      expect(phone.server.claims.single.claimed, isTrue);
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      await phone.close();
    });

    test('what plays elsewhere is shown only while its holder is fresh',
        () async {
      final phone = await _Phone.start();
      await phone.tabletTakes();
      expect(phone.sync.elsewhere.value?.name, 'Tablet');

      phone.timers
          .lastWhere((t) => t.isActive && t.duration == holderFreshFor)
          .fire();
      expect(phone.sync.elsewhere.value, isNull);

      phone.later(const Duration(seconds: 46));
      await phone.sync.refresh();
      await _drain();
      expect(phone.sync.elsewhere.value, isNull,
          reason: 'a device whose battery died stops counting');
      await phone.close();
    });

    test('Play here brings the other device\'s listening at its present place',
        () async {
      final phone = await _Phone.start();
      await phone.tabletTakes(positionMs: 60000, heard: false);
      phone.later(const Duration(seconds: 10));

      await phone.sync.playHere();
      await _drain();

      expect(phone.player.snapshot.track?.id, phone.other);
      expect(phone.player.snapshot.position.inSeconds, 70);
      expect(phone.player.calls, contains('play'));
      expect(phone.server.playbackState['activeDevice'], 'dv_phone');
      expect(phone.sync.elsewhere.value, isNull);
      await phone.close();
    });

    test('a server without the rules is never claimed and nothing is paused',
        () async {
      final phone = await _Phone.start(oneDeviceRules: false);
      await phone.pressPlay();
      phone.server.playbackState = {
        ...phone.server.playbackState,
        'activeDevice': 'dv_tablet',
        'playing': true,
        'rev': (phone.server.playbackState['rev'] as int) + 1,
      };
      phone.events.add(
          LiveEvent('playback.changed', {'state': phone.server.playbackState}));
      await _drain();
      await phone.beat(20);

      expect(phone.server.claims, isEmpty);
      expect(phone.pauses, 0);
      expect(phone.sync.elsewhere.value, isNull);
      await phone.close();
    });

    test(
        'a Play pressed before the sync was up is the person\'s, not taken away',
        () async {
      final server = FakeEncoreServer()..clockMs = 10000000;
      final song = server.addRef('Phone song', 'The Comets');
      await _apiFor(server, device: 'dv_tablet').claimPlayback(Duration.zero);
      server.clockMs += 30000;
      final player = FakePlaybackFacade(_snapshot(song, playing: true));
      player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
      final sync = _sync(
          player: player,
          api: _apiFor(server),
          revisions: MemoryPlaybackRevisionStore());

      await sync.start();
      await _drain();

      expect(server.playbackState['activeDevice'], 'dv_phone');
      expect(player.calls, isNot(contains('pause')));
      await sync.dispose();
    });

    test('a claim the server refuses with an error is not waited for',
        () async {
      final phone = await _Phone.start();
      phone.server.refuseClaims = true;
      await phone.pressPlay();
      phone.server.refuseClaims = false;

      await phone.tabletTakes();

      expect(phone.pauses, 1,
          reason:
              'a claim that can never succeed must not make the phone deaf');
      await phone.close();
    });

    test('a renewed session keeps a claim that is still waiting', () async {
      final server = FakeEncoreServer()..clockMs = 10000000;
      final song = server.addRef('Phone song', 'The Comets');
      var api = _apiFor(server);
      final player = FakePlaybackFacade(_snapshot(song));
      player.queueState = QueueSnapshot(items: [_item(song)], currentIndex: 0);
      final sync = PlaybackSync(
        player: player,
        api: () => api,
        liveEvents: () => null,
        lookupTracks: (_) async => const <String, TrackRow>{},
        ingest: (_) async {},
        revisions: MemoryPlaybackRevisionStore(),
        timer: (duration, callback) => _ManualTimer(duration, callback),
      );
      await sync.start();
      await _drain();
      server.online = false;
      player.emitStateChange(PlaybackStateChange.startedByPerson);
      player.emit(_snapshot(song, playing: true));
      await _drain();

      api = _apiFor(server);
      server.online = true;
      await sync.onSessionChanged();
      await _drain();

      expect(server.claims.single.claimed, isTrue);
      expect(server.playbackState['activeDevice'], 'dv_phone');
      await sync.dispose();
    });

    test('sound a Jam made leaves no claim behind', () async {
      var jam = true;
      final phone = await _Phone.start(suspended: () => jam);
      phone.player.emit(_snapshot(phone.song, playing: true));
      await _drain();
      phone.player.emit(_snapshot(phone.song));
      jam = false;
      phone.sync.onSuspensionChanged();
      phone.events.add(const LiveEvent('hello', {}));
      await _drain();

      expect(phone.server.claims, isEmpty);
      await phone.close();
    });

    test(
        'a wall clock set back does not turn a player coming back into a press',
        () async {
      final phone = await _Phone.start();
      await phone.pressPlay();
      phone.later(const Duration(seconds: 30));
      await phone.tabletTakes();
      phone.player.emit(_snapshot(phone.song));
      await _drain();
      phone.later(const Duration(seconds: 30));
      phone.now[0] -= const Duration(hours: 1).inMilliseconds;

      phone.player.emit(_snapshot(phone.song, playing: true));
      await _drain();

      expect(phone.server.claims.last.claimed, isFalse);
      expect(phone.server.claims.last.startedAgoMs, 60000);
      expect(phone.server.playbackState['activeDevice'], 'dv_tablet');
      await phone.close();
    });

    test(
        'an edit made out of reach never overrides a device that is playing now',
        () async {
      final phone = await _Phone.start();
      await phone.tabletTakes(heard: false);
      phone.server.online = false;
      phone.later(const Duration(seconds: 5));
      phone.player.emitStateChange(PlaybackStateChange.seeked);
      await _drain();
      phone.server.online = true;

      phone.events.add(const LiveEvent('hello', {}));
      await _drain();

      expect(phone.server.playbackState['ref'], phone.other);
      expect(phone.server.playbackState['positionMs'], 99000);
      await phone.close();
    });

    test('in a Jam this layer neither claims nor pauses', () async {
      var jam = false;
      final phone = await _Phone.start(suspended: () => jam);
      jam = true;
      phone.sync.onSuspensionChanged();

      await phone.pressPlay();
      await phone.tabletTakes();

      expect(phone.server.claims.where((c) => c.device == 'dv_phone'), isEmpty);
      expect(phone.pauses, 0);
      await phone.close();
    });
  });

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

  test(
      'P2-09: a snapshot noted before the wall clock was set back, in an earlier run, does not override the server',
      () async {
    final server = FakeEncoreServer()..clockMs = 100000;
    final api = _apiFor(server);
    final local = server.addRef('Phone song', 'The Comets');
    final remote = server.addRef('Tablet song', 'The Comets');
    server.playbackState = {
      ..._state(remote, rev: 2).toWriteJson(),
      'activeDevice': null,
      'updatedAt': 40000,
    };
    final player = FakePlaybackFacade(_snapshot(local));
    player.queueState = QueueSnapshot(items: [_item(local)], currentIndex: 0);
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(1, 900000),
      nowMs: () => 400000,
    );

    await sync.start();
    await _drain();

    expect(server.playbackState['ref'], remote);
    expect(server.playbackWrites, isEmpty);
    expect(player.snapshot.track?.id, remote);
    await sync.dispose();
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

  test(
      'H-phone-5: a song added to a paused queue outlives a write that meets a newer revision',
      () async {
    final server = FakeEncoreServer()..clockMs = 100000;
    final api = _apiFor(server);
    final first = server.addRef('Phone song', 'The Comets');
    final second = server.addRef('Second song', 'The Comets');
    final added = server.addRef('Added song', 'The Comets');
    var now = 95000;
    final player = FakePlaybackFacade(_snapshot(first))..simulateQueue = true;
    player.queueState =
        QueueSnapshot(items: [_item(first), _item(second)], currentIndex: 0);
    final older = {
      ..._state(first, rev: 1, queue: [first, second]).toWriteJson(),
      'activeDevice': null,
      'updatedAt': 70000,
    };
    server.playbackState = {...older};
    final sync = _sync(
      player: player,
      api: api,
      revisions: MemoryPlaybackRevisionStore(),
      nowMs: () => now,
    );
    await sync.start();
    await _drain();
    server.playbackState = {...older, 'rev': 5};
    now = 96000;

    await player.addToQueue(trackRow(added));
    await _drain();
    await sync.refresh();
    await _drain();

    expect([for (final i in player.queue.items) i.id], contains(added));
    expect(server.playbackState['queue'], contains(added));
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
    timers.beats.single.fire();
    await _drain();
    player.emitPosition(const Duration(seconds: 15));
    await _drain();
    timers.beats.last.fire();
    await _drain();

    expect(server.playbackWrites, hasLength(3),
        reason: 'what plays, said on taking the lease, and two beats');
    expect(server.playbackWrites.first.containsKey('queue'), isTrue);
    expect(server.playbackWrites.skip(1).any((w) => w.containsKey('queue')),
        isFalse);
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

    expect(phone.server.playbackWrites.last['positionMs'], 12000);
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

    expect(phone.server.playbackWrites.last['positionMs'], 12000);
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

    expect(phone.server.playbackWrites, hasLength(4),
        reason: "the start's own word and three heartbeats, none said twice");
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
      api: _apiFor(server, device: 'dv_tablet'),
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
    timers.beats.single.fire();
    await _drain();
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await _drain();
    final restores =
        idle.calls.where((call) => call.startsWith('restore')).length;

    playing.emitPosition(const Duration(seconds: 30));
    await _drain();
    timers.beats.last.fire();
    await _drain();
    events.add(LiveEvent('playback.changed', {'state': server.playbackState}));
    await _drain();

    expect(server.playbackWrites, hasLength(3),
        reason:
            'what the playing phone said on taking the lease, and two beats');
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
    await _drain();
    expect(timers.beats, hasLength(1));
    expect(server.playbackWrites.single['playing'], isTrue,
        reason: 'sound at start-up takes the lease and says so (P2-09)');
    server.playbackWrites.clear();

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
    expect(server.claims.single.claimed, isTrue,
        reason: 'one claim, at the start; the holder asks no more (P2-09)');
    expect(server.playbackWrites, hasLength(4),
        reason: 'the new holder says at once what plays here');
    timers.beats.last.fire();
    await _drain();
    expect(server.playbackWrites.last['positionMs'], 21000,
        reason: 'only the current playhead is sent on the periodic write');
    expect(server.playbackWrites.last['playing'], isTrue,
        reason: 'the holder of the one-device lease says it plays (P2-09)');
    expect(server.playbackWrites, hasLength(5),
        reason: 'there is one bounded heartbeat, not one request per tick');
    await sync.dispose();
  });

  test(
      'P2-08: without the one-device rules, another device\'s newer revision never replaces local listening',
      () async {
    final server = FakeEncoreServer()..hasPlaybackClaim = false;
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
    timers.beats.single.fire();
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
