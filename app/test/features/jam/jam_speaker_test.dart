import 'dart:async';

import 'package:encore/data/jam/jam_models.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/jam/jam_speaker.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/queue_model.dart';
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

  /// While set, a load waits for it (a slow line), before the player is touched.
  Completer<void>? gate;

  /// While set, a load waits for it after the new song has the player (a slow start of the sound).
  Completer<void>? starting;

  @override
  Future<bool> load(JamEntry entry,
      {required Duration Function() at,
      required bool playing,
      void Function()? reached}) async {
    loads.add('${entry.ref} at=${at().inMilliseconds} playing=$playing');
    await gate?.future;
    if (!has) return false;
    reached?.call();
    await starting?.future;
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

  /// While set, placing the player waits for it.
  Completer<void>? placing;

  @override
  Future<void> seek(Duration position) async {
    await super.seek(position);
    final held = placing;
    if (held != null) await held.future;
  }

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
  late List<void Function()> soon; // what the speaker asked to do shortly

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
    soon = [];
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
      later: (_, run) {
        soon.add(run);
        return _Never();
      },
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

  test('a pause keeps the song; play goes on from the Jam\'s place', () async {
    await shows(playing());
    player.calls.clear();
    await shows(snapshot(rev: 2, anchorMs: 2, posMs: 7000));
    expect(player.calls, ['pause', 'seek(7000)']);
    player.calls.clear();
    where = 7500;
    await shows(playing(rev: 3, anchor: 3));
    expect(player.calls, ['play'],
        reason: 'half a second is not worth fetching again');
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

  test(
      'a song that still sounds is said over when its end is reached, not before (B-159)',
      () async {
    await shows(playing());
    await at(1000);
    await at(199300);
    expect(sent, isEmpty, reason: 'seven tenths of a second are still to come');

    mono += 400;
    soon.last();
    expect(sent, isEmpty, reason: 'not there yet: it goes on waiting');
    mono += 300;
    soon.last();
    expect(sent.map((c) => c.json), [
      {'op': 'ended', 'entry': 1}
    ]);
  });

  test('a player that stops a little short of its reckoned length has ended',
      () async {
    await shows(playing());
    await at(1000);
    await at(199400);
    expect(sent, isEmpty);

    player.emit(const PlaybackSnapshot(
        track: NowPlayingTrack(id: 'sr_1', title: 'Song 1'),
        duration: Duration(seconds: 200)));
    await speaker.tick();

    expect(sent.map((c) => c.json), [
      {'op': 'ended', 'entry': 1}
    ]);
  });

  test('a seek away from the end: the end waited for is forgotten', () async {
    await shows(playing());
    await at(1000);
    await at(199300);
    where = 50000;
    await shows(playing(rev: 2, anchor: 2));
    mono += 700;
    soon.last();
    expect(sent, isEmpty);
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
    expect(player.calls, ['seek(4000)', 'play']);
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
    expect(player.calls, ['seek(30000)', 'play']);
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
    expect(player.calls, ['seek(1500)', 'play']);
  });

  /// The player holds the Jam's song and is not sounding.
  void stops() => player.emit(const PlaybackSnapshot(
      track: NowPlayingTrack(id: 'sr_1', title: 'x'),
      duration: Duration(seconds: 200)));

  Future<void> after(int ms) async {
    mono += ms;
    await speaker.tick();
  }

  test(
      'another app that takes the sound for good never says that it ended: the person brings this phone back',
      () async {
    await shows(playing());
    await signal(JamInterruption.began);
    expect(pausedHere, isTrue);
    player.calls.clear();
    where = 4000;
    await speaker.resumeHere();
    expect(pausedHere, isFalse);
    expect(player.calls, ['seek(4000)', 'play']);
  });

  test(
      'a player that stops although this phone should sound is started again, each time after longer',
      () async {
    await shows(playing());
    stops();
    player.calls.clear();
    where = 20000;
    await after(100);
    await after(2000);
    expect(player.calls, isEmpty, reason: 'a moment of silence is left alone');
    await after(1100);
    expect(player.calls, ['yield', 'seek(20000)', 'play'],
        reason: 'a fresh load is what brings a silent player back');
    player.calls.clear();
    await after(3100);
    expect(player.calls, isEmpty, reason: 'the next try waits twice as long');
    await after(3000);
    expect(player.calls, ['yield', 'seek(20000)', 'play']);
  });

  test('a silent player is left alone during a call and without headphones',
      () async {
    await shows(playing());
    stops();
    await signal(JamInterruption.began);
    player.calls.clear();
    await after(10000);
    await after(10000);
    expect(player.calls, isEmpty);
    await signal(JamInterruption.ended);
    await signal(JamInterruption.headphonesGone);
    player.calls.clear();
    await after(10000);
    await after(10000);
    expect(player.calls, isEmpty);
  });

  test('a player that is silent because the song ended is not started again',
      () async {
    await shows(playing());
    stops();
    player.emitPosition(const Duration(seconds: 100));
    await settle();
    player.emitPosition(const Duration(milliseconds: 199800));
    await settle();
    expect(sent, hasLength(1));
    where = 100000;
    player.calls.clear();
    await after(10000);
    await after(10000);
    expect(player.calls, isEmpty);
  });

  test('nor when the Jam is past the end of the song', () async {
    await shows(playing());
    stops();
    where = 200000;
    player.calls.clear();
    await after(10000);
    await after(10000);
    expect(player.calls, isEmpty);
  });

  test('a start that a pause overtakes is not heard', () async {
    await shows(playing());
    stops();
    where = 20000;
    await after(100);
    player.calls.clear();
    final held = player.placing = Completer<void>();
    final waking = after(4000);
    await settle();
    final pausing =
        speaker.onSession(inJam(snapshot(rev: 2, anchorMs: 2, posMs: 21000)));
    await settle();
    held.complete();
    await waking;
    await pausing;
    expect(player.calls, isNot(contains('play')));
  });

  test(
      'a call that ends while the clock is taken again: the start waits for the clock',
      () async {
    await shows(playing());
    await signal(JamInterruption.began);
    clockReady = false;
    player.calls.clear();
    await signal(JamInterruption.ended);
    expect(player.calls, isEmpty);
    clockReady = true;
    where = 30000;
    await speaker.tick();
    expect(player.calls, ['seek(30000)', 'play']);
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

  test('a song that takes more than a blink silences the one before it',
      () async {
    await shows(playing());
    player.calls.clear();
    songs.gate = Completer<void>();
    final changing =
        speaker.onSession(inJam(playing(rev: 2, anchor: 2, index: 1)));
    await settle();
    soon.last();
    expect(player.calls, ['yield'],
        reason: 'the new title is not heard over the old song');
    songs.gate!.complete();
    await changing;
  });

  test('once the new song has the player, a slow start is left alone',
      () async {
    songs.starting = Completer<void>();
    final loading = speaker.onSession(inJam(playing()));
    await settle();
    player.calls.clear();
    for (final run in [...soon]) {
      run();
    }
    expect(player.calls, isNot(contains('yield')),
        reason: 'giving the player up would take the new song away');
    songs.starting!.complete();
    await loading;
  });

  test(
      'a song that cannot be got leaves nothing of the old one playing, and only that is said',
      () async {
    await shows(playing());
    player.calls.clear();
    songs.has = false;
    await shows(playing(rev: 2, anchor: 2, index: 1));
    expect(player.calls, ['yield']);
    await at(199500); // where the old song would end
    where = 90000;
    await speaker.tick();
    expect(player.calls, ['yield']);
    expect(sent.map((c) => c.json), [
      {'op': 'cannot', 'entry': 2}
    ]);
    songs.has = true;
    await shows(playing(rev: 3, anchor: 3, index: 1));
    expect(songs.loads.where((l) => l.startsWith('sr_2')), hasLength(2),
        reason: 'a new start is another try');
  });

  test(
      'with repeat one, every end is told; a position from before the new start is not one',
      () async {
    await shows(playing());
    await at(1000);
    await at(199950);
    await shows(playing(rev: 2, anchor: 2));
    await at(199960, later: 100); // the player has not moved yet
    expect(sent, hasLength(1));
    await at(100, later: 500);
    await at(199970, later: 199000);
    expect(sent.map((c) => c.json), [
      {'op': 'ended', 'entry': 1},
      {'op': 'ended', 'entry': 1}
    ]);
  });

  test('how far off it is, is measured from where the player is now', () async {
    await shows(playing());
    player.calls.clear();
    await at(1000);
    mono += 900; // the player has not said its place since
    where = 1900;
    await speaker.tick();
    expect(player.calls, isEmpty);
  });

  test('changes are worked one at a time; what was overtaken is skipped',
      () async {
    songs.gate = Completer<void>();
    final first = speaker.onSession(inJam(playing()));
    await settle();
    final second =
        speaker.onSession(inJam(playing(rev: 2, anchor: 2, index: 1)));
    final third =
        speaker.onSession(inJam(playing(rev: 3, anchor: 3, index: 2)));
    songs.gate!.complete();
    songs.gate = null;
    await Future.wait([first, second, third]);
    expect(songs.loads.map((l) => l.split(' ').first), ['sr_1', 'sr_3']);
  });

  test('leaving gives the person their repeat and speed back', () async {
    await shows(playing());
    player.calls.clear();
    await speaker.onSession(const JamSession());
    expect(player.calls, ['yield', 'setRepeat(all)', 'speed(1.25)']);
  });

  /// The person was listening to their own list, at song 2 of two, 42 seconds in.
  void listening() {
    player.emitQueue(QueueSnapshot(items: [
      QueueItem(uid: 1, id: 'al3-t1', title: 'Opening The'),
      QueueItem(uid: 2, id: 'al4-t1', title: 'Ghost'),
    ], currentIndex: 1));
    player.emit(const PlaybackSnapshot(
      track: NowPlayingTrack(id: 'al4-t1', title: 'Ghost'),
      isPlaying: true,
      position: Duration(seconds: 42),
      repeat: RepeatKind.all,
    ));
  }

  test('alone in an empty Jam the person\'s own music is left alone', () async {
    listening();
    await speaker.onSession(inJam(snapshot(entries: const [], playing: false)));
    expect(player.calls, isEmpty);
  });

  test(
      'a friend in an empty Jam only pauses the person\'s own music, where it is',
      () async {
    listening();
    await speaker.onSession(inJam(snapshot(
        entries: const [],
        playing: false,
        devices: [device('pn_me', 'dv_me'), device('pn_nina', 'dv_n')])));
    expect(player.calls.first, 'yield',
        reason: 'the own player is asked to stop, keeping its place');
    expect([for (final i in player.queue.items) i.id], ['al3-t1', 'al4-t1'],
        reason: 'the own queue is not changed or cleared');
    expect(player.queue.currentIndex, 1);
    expect(player.snapshot.position, const Duration(seconds: 42));
    expect(songs.loads, isEmpty, reason: 'an empty Jam has no song to play');
  });

  test(
      'leaving a Jam gives the person their own queue back, paused where it was',
      () async {
    listening();
    await speaker.onSession(inJam(playing()));
    expect(songs.loads, isNotEmpty, reason: 'the Jam has a song');
    player.calls.clear();
    await speaker.onSession(const JamSession());
    expect(player.calls, contains('restorePaused(2, at=1)'));
    expect([for (final i in player.queue.items) i.id], ['al3-t1', 'al4-t1']);
    expect(player.queue.currentIndex, 1);
    expect(player.snapshot.position, const Duration(seconds: 42));
    expect(player.snapshot.isPlaying, isFalse, reason: 'back, but paused');
    expect(player.snapshot.repeat, RepeatKind.all);
  });

  test('a player already holding a Jam song is not kept as the person\'s own',
      () async {
    player.emitQueue(QueueSnapshot(items: [
      QueueItem(uid: 1, id: 'sr_1', title: 'A Jam song'),
    ], currentIndex: 0));
    player.emit(const PlaybackSnapshot(
      track: NowPlayingTrack(id: 'sr_1', title: 'A Jam song'),
      isPlaying: true,
      sourceId: 'jam',
    ));
    await speaker.onSession(inJam(playing()));
    player.calls.clear();
    await speaker.onSession(const JamSession());
    expect(player.calls, isNot(contains(startsWith('restorePaused'))),
        reason:
            'the app was started in the middle of a Jam: that song is not theirs');
  });
}
