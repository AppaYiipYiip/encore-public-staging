import 'dart:async';

import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// This phone as a speaker of a Jam: it follows the Jam and never moves it; a call or headphones silence only this phone.
class _Songs implements JamSongPlayer {
  _Songs(this.player);

  final FakePlaybackFacade player;
  final List<String> loads = [];
  List<String> prepared = [];
  bool has = true;

  @override
  Future<bool> load(JamEntry entry,
      {required Duration at, required bool playing}) async {
    loads.add('${entry.ref} at=${at.inMilliseconds} playing=$playing');
    if (!has) return false;
    player.emit(PlaybackSnapshot(
      track: NowPlayingTrack(id: entry.ref, title: entry.song.title),
      isPlaying: playing,
      duration: const Duration(seconds: 200),
    ));
    return true;
  }

  @override
  Future<void> prepare(List<JamEntry> entries) async =>
      prepared = [for (final e in entries) e.ref];
}

class _Never implements Timer {
  @override
  void cancel() {}
  @override
  bool get isActive => true;
  @override
  int get tick => 0;
}

class _WithSleep extends FakePlaybackFacade {
  _WithSleep() : super(const PlaybackSnapshot(repeat: RepeatKind.all));
  final StreamController<SleepTimerStatus> sleeps = StreamController();
  Future<void> close() => sleeps.close();
  @override
  Stream<SleepTimerStatus> get sleepTimerStream => sleeps.stream;
}

void main() {
  late _WithSleep player;
  late _Songs songs;
  late List<JamCommand> sent;
  late List<String> said;
  late bool pausedHere;
  late bool clockReady;
  late int mono;
  late int where; // where the Jam says the song is
  late StreamController<JamInterruption> system;
  late JamSpeaker speaker;

  setUp(() {
    player = _WithSleep();
    songs = _Songs(player);
    sent = [];
    said = [];
    pausedHere = false;
    clockReady = true;
    mono = 100000;
    where = 0;
    system = StreamController();
    speaker = JamSpeaker(
      facade: player,
      songs: songs,
      send: (c) async {
        sent.add(c);
        return true;
      },
      positionNowMs: () => where,
      clockReady: () => clockReady,
      notify: said.add,
      ownSpeed: () => 1.25,
      onPausedHere: (v) => pausedHere = v,
      interruptions: system.stream,
      monotonicMs: () => mono,
      periodic: (_, __) => _Never(),
    )..attach();
  });

  tearDown(() async {
    speaker.dispose();
    await system.close();
    await player.close();
  });

  Future<void> settle() => Future<void>.delayed(Duration.zero);

  Future<void> shows(JamSnapshot jam) async {
    await speaker.onSession(inJam(jam));
    await settle();
  }

  /// The player says it is at [ms] and some seconds have passed since this phone last moved it.
  Future<void> at(int ms, {int later = 5000}) async {
    mono += later;
    player.emitPosition(Duration(milliseconds: ms));
    await settle();
  }

  Future<void> signal(JamInterruption what) async {
    system.add(what);
    await settle();
  }

  JamSnapshot playing({int rev = 1, int anchor = 1, int index = 0}) =>
      snapshot(rev: rev, playing: true, anchorMs: anchor, index: index);

  test(
      'entering a Jam stops what this phone played and plays the Jam\'s song where the Jam is',
      () async {
    where = 5000;
    await shows(playing());
    expect(player.calls.take(3), ['yield', 'setRepeat(off)', 'speed(1.0)']);
    expect(songs.loads, ['sr_1 at=5000 playing=true']);
    expect(songs.prepared, ['sr_2', 'sr_3']);
    expect(sent, isEmpty);
  });

  test('a remote makes no sound', () async {
    await shows(snapshot(
        playing: true, devices: [device('pn_me', 'dv_me', plays: false)]));
    expect(songs.loads, isEmpty);
    expect(player.calls, contains('yield'));
  });

  test('a pause gives the player up; play goes on from the Jam\'s place',
      () async {
    await shows(playing());
    player.calls.clear();
    await shows(snapshot(rev: 2, anchorMs: 2, posMs: 7000));
    expect(player.calls, ['yield', 'setPausedPosition(7000)']);
    player.calls.clear();
    where = 7500;
    await shows(playing(rev: 3, anchor: 3));
    expect(player.calls, ['setPausedPosition(7500)', 'play']);
  });

  test(
      'when somebody seeks, this phone goes there; a change that moves nothing does nothing',
      () async {
    await shows(playing());
    player.calls.clear();
    await shows(playing(rev: 2));
    expect(player.calls, isEmpty);
    where = 60000;
    await shows(playing(rev: 3, anchor: 9));
    expect(player.calls, ['seek(60000)']);
  });

  test('the next song is loaded', () async {
    await shows(playing());
    await shows(playing(rev: 2, anchor: 2, index: 1));
    expect(songs.loads.last, 'sr_2 at=0 playing=true');
  });

  test('far off, it seeks once and leaves a lagging player alone for a while',
      () async {
    await shows(playing());
    player.calls.clear();
    where = 2000;
    await at(1000);
    await speaker.tick();
    expect(player.calls, ['seek(2000)']);
    mono += 1000;
    await speaker.tick();
    mono += 1000;
    await speaker.tick();
    expect(player.calls, ['seek(2000)'], reason: 'not a run of seeks');
    mono += 2000;
    await speaker.tick();
    expect(player.calls, ['seek(2000)', 'seek(2000)']);
  });

  test('a little off, it changes speed, and returns to normal once in step',
      () async {
    await shows(playing());
    player.calls.clear();
    where = 10000;
    await at(9800);
    await speaker.tick();
    expect(player.calls, ['speed(1.02)']);
    await at(10005);
    await speaker.tick();
    expect(player.calls, ['speed(1.02)', 'speed(1.0)']);
  });

  test('the end of a song is told once', () async {
    await shows(playing());
    await at(199500);
    await at(199900);
    expect(sent.map((c) => c.json), [
      {'op': 'ended', 'entry': 1}
    ]);
  });

  test('a song this phone has no audio for is said', () async {
    songs.has = false;
    await shows(playing());
    expect(sent.map((c) => c.json), [
      {'op': 'cannot', 'entry': 1}
    ]);
    expect(said.single, contains('Song 1'));
  });

  test('before the clock is known it waits, then starts at the Jam\'s place',
      () async {
    clockReady = false;
    await shows(playing());
    expect(songs.loads, ['sr_1 at=0 playing=false']);
    player.calls.clear();
    await speaker.tick();
    expect(player.calls, isEmpty);
    clockReady = true;
    where = 4000;
    await speaker.tick();
    expect(player.calls, ['setPausedPosition(4000)', 'play']);
  });

  test(
      'a call silences this phone only: nothing is sent, and it comes back where the Jam is',
      () async {
    await shows(playing());
    player.calls.clear();
    await signal(JamInterruption.began);
    where = 20000;
    await at(1000);
    await speaker.tick();
    expect(player.calls, isEmpty);
    where = 30000;
    await signal(JamInterruption.ended);
    expect(player.calls, ['setPausedPosition(30000)', 'play']);
    expect(sent, isEmpty);
  });

  test('a friend pauses during a call: this phone stays silent after it',
      () async {
    await shows(playing());
    await signal(JamInterruption.began);
    player.calls.clear();
    await shows(snapshot(rev: 2, anchorMs: 2, posMs: 9000));
    expect(player.calls.first, 'yield',
        reason: 'a pause would not undo what the call paused');
    await signal(JamInterruption.ended);
    expect(player.calls, isNot(contains('play')));
  });

  test('unplugged headphones leave this phone silent until the person says so',
      () async {
    await shows(playing());
    await signal(JamInterruption.headphonesGone);
    expect(pausedHere, isTrue);
    expect(sent, isEmpty);
    await shows(playing(rev: 2, anchor: 2, index: 1));
    expect(songs.loads.last, 'sr_2 at=0 playing=false',
        reason: 'the next song does not start it');
    player.calls.clear();
    where = 1500;
    await speaker.resumeHere();
    expect(pausedHere, isFalse);
    expect(player.calls, ['setPausedPosition(1500)', 'play']);
  });

  test('a sleep timer that fired keeps this phone silent', () async {
    await shows(playing());
    player.sleeps.add(const SleepTimerStatus(
        mode: SleepTimerMode.countdown, remaining: Duration(minutes: 1)));
    await settle();
    player.emit(const PlaybackSnapshot());
    player.sleeps.add(SleepTimerStatus.off);
    await settle();
    expect(pausedHere, isTrue);
  });

  test('leaving gives the person their repeat and speed back', () async {
    await shows(playing());
    player.calls.clear();
    await speaker.onSession(const JamSession());
    expect(player.calls, ['yield', 'setRepeat(all)', 'speed(1.25)']);
  });
}
