import 'dart:async';
import 'dart:math';

import 'package:audio_service/audio_service.dart' show MediaAction;
import 'package:encore/core/clock.dart';
import 'package:encore/core/logger.dart';
import 'package:encore/core/perf.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/domain/server_reachability.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:encore/playback/playback_engine.dart';
import 'package:encore/playback/playback_state_store.dart';
import 'package:encore/playback/queue_model.dart';
import 'package:encore/playback/replay_gain.dart';
import 'package:encore/playback/source_resolver.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/factories.dart';
import '../support/fake_audio_backend.dart';

class FakeResolver implements SourceResolver {
  final Set<String> local = {};
  int resolveCount = 0;

  /// The songs whose address was asked for, in order.
  final List<String> asked = [];

  /// The server does not answer: the address of a song that is not a file cannot be made (the real resolver throws this).
  bool serverAway = false;

  /// The address of these songs is slow: resolving one waits until its completer is completed (the real resolver can wait up to the
  /// request's timeout for one answer).
  final Map<String, Completer<void>> holds = {};

  Completer<void> hold(String id) => holds[id] = Completer<void>();

  /// The address cannot be made for another reason: nothing waits for it.
  bool broken = false;

  /// These songs alone cannot be resolved for another reason than the server being away (a preload fails, the song stays).
  final Set<String> noAddress = {};

  @override
  Future<bool> isOnPhone(QueueItem item) async =>
      item.directUri == null && local.contains(item.id);

  @override
  Future<AudioSourceSpec> resolve(QueueItem item) async {
    resolveCount++;
    asked.add(item.id);
    final held = holds[item.id];
    if (held != null) await held.future;
    final direct = item.directUri;
    if (direct != null) return AudioSourceSpec(uid: item.uid, uri: direct);
    final isLocal = local.contains(item.id);
    if (serverAway && !isLocal) throw const ServerNotAnswering();
    if ((broken || noAddress.contains(item.id)) && !isLocal) {
      throw StateError('no address');
    }
    return AudioSourceSpec(
      uid: item.uid,
      uri: isLocal
          ? Uri.file('/data/${item.id}.opus')
          : Uri.parse('https://srv/stream?id=${item.id}'),
      isLocal: isLocal,
    );
  }
}

class FakeRecorder implements PlayRecorder {
  final List<String> nowPlayingIds = [];
  final List<({String id, Duration listened})> plays = [];

  @override
  Future<void> nowPlaying(QueueItem item) async => nowPlayingIds.add(item.id);

  @override
  Future<void> played(QueueItem item,
      {required Duration listened, String? source}) async {
    plays.add((id: item.id, listened: listened));
  }
}

class FakeEffects implements AudioEffects {
  final List<double> boosts = [];

  @override
  Future<void> setLoudnessBoost(double db) async => boosts.add(db);
}

class FakeTimer implements Timer {
  FakeTimer(this.callback);

  final void Function(Timer) callback;
  bool cancelled = false;

  @override
  void cancel() => cancelled = true;

  @override
  bool get isActive => !cancelled;

  @override
  int get tick => 0;

  void fire() => callback(this);
}

class Harness {
  Harness._();

  late FakeAudioBackend backend;
  late FakeResolver resolver;
  late FakeRecorder recorder;
  late FakeEffects effects;
  late MemoryPlaybackStateStore store;
  late FakeClock clock;
  late PlaybackEngine engine;
  late List<TrackRow> tracks;
  final List<FakeTimer> timers = [];
  final List<PlaybackNotice> notices = [];
  ReplayGainSettings replayGain = const ReplayGainSettings();

  /// Crossfade length for this harness. 0 = off.
  int crossfadeSeconds = 0;

  /// Whether more songs of an instant-play run are still being fetched.
  bool moreComing = false;

  /// Whether the server can be reached (the phone has a network). Songs that are not downloaded need it.
  bool reachable = true;

  /// Whether the server answers when the engine asks (the phone has a network either way), and how often it was asked.
  bool serverUp = true;
  int serverAsked = 0;

  /// The phone has a network although [reachable] says the server was last found out of reach (the radio is on and data came back).
  bool network = false;

  /// Android found internet on the network in use (false: 4G with no data, a sign-in page).
  bool internetFound = true;

  /// While set, the server does not answer the engine's look at all (it hangs: a network without data).
  Completer<void>? serverGate;

  /// The one state the app would derive from the harness's facts.
  ServerReachability state({bool awayOnly = false}) {
    if (!network && !reachable) return ServerReachability.noNetwork;
    if (reachable && !awayOnly) return ServerReachability.ok;
    return internetFound
        ? ServerReachability.serverAway
        : ServerReachability.noInternet;
  }

  /// What the engine handed over to be made ready, one entry per hand-over (P1-04).
  final List<List<String>> prepared = [];

  /// Makes the hand-over fail, to see that a failure is nobody's business.
  bool prepareFails = false;

  /// How many coming songs the engine hands over at a time (2; 1 while Data saver is in force, P4-24).
  int prepareWindow = 2;

  /// What the server says when the engine asks why a stream failed (null: it cannot say), and what it was asked about.
  SongRefusal? refusal;
  final List<Uri> refusalAsked = [];

  static Future<Harness> start({
    int tracks = 5,
    MemoryPlaybackStateStore? store,
    Map<String, TrackRow>? library,
    Duration loadTimeout = const Duration(seconds: 12),
    Duration seekTimeout = const Duration(seconds: 8),
    Duration lookTimeout = const Duration(seconds: 20),
    Future<TrackRow?> Function(String artist, String title, String? album)?
        findByName,
    Duration lookupBudget = const Duration(seconds: 4),
    // Off here: most tests press Next again at once and look at what it did. The burst tests turn it on.
    Duration skipSettle = Duration.zero,
  }) async {
    final h = Harness._();
    h.backend = FakeAudioBackend();
    h.resolver = FakeResolver();
    h.recorder = FakeRecorder();
    h.effects = FakeEffects();
    h.store = store ?? MemoryPlaybackStateStore();
    h.clock = FakeClock(DateTime.utc(2026, 10, 15, 12));
    h.tracks = [for (var i = 1; i <= tracks; i++) trackRow('t$i')];
    final lib = library ?? {for (final t in h.tracks) t.id: t};
    h.engine = PlaybackEngine(
      backend: h.backend,
      resolver: h.resolver,
      store: h.store,
      lookupTracks: (ids) async => {
        for (final id in ids)
          if (lib[id] != null) id: lib[id]!,
      },
      recorder: h.recorder,
      effects: h.effects,
      replayGain: () => h.replayGain,
      moreComing: () => h.moreComing,
      loadTimeout: loadTimeout,
      skipSettle: skipSettle,
      seekTimeout: seekTimeout,
      lookTimeout: lookTimeout,
      // The harness keeps its four facts and builds the ONE state from them, the way the app does (docs/31 section 2a).
      reachability: () => h.state(),
      recheck: () async {
        // No network: answered at once, without a look.
        if (!h.network && !h.reachable) return ServerReachability.noNetwork;
        h.serverAsked++;
        await h.serverGate?.future;
        // Asking is how the phone learns the server is back.
        if (h.serverUp) h.reachable = true;
        return h.serverUp ? ServerReachability.ok : h.state(awayOnly: true);
      },
      serverRetryDelays: const [Duration(milliseconds: 15)],
      findByName: findByName,
      catalogueLookupBudget: lookupBudget,
      prepareAheadCount: () => h.prepareWindow,
      prepareAhead: (upcoming) async {
        h.prepared.add([for (final i in upcoming) i.id]);
        if (h.prepareFails) throw StateError('the server did not answer');
      },
      songRefusal: (address) async {
        h.refusalAsked.add(address);
        return h.refusal;
      },
      crossfadeSeconds: h.crossfadeSeconds,
      clock: h.clock,
      random: Random(1),
      periodicTimer: (period, callback) {
        final t = FakeTimer(callback);
        h.timers.add(t);
        return t;
      },
    );
    h.engine.notices.listen(h.notices.add);
    return h;
  }

  /// Uids of the queue in play order.
  List<int> get uids => [for (final i in engine.debugQueue.ordered) i.uid];

  List<String> get window => [
        for (final s in backend.sources)
          engine.debugQueue.items.firstWhere((i) => i.uid == s.uid).id,
      ];

  String? get currentId => engine.snapshot.track?.id;

  Future<void> settle() => pumpEventQueue();

  Future<void> dispose() => engine.dispose();
}

void main() {
  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  group('starting playback', () {
    test(
        'P1-06: play.audible ends when the music is really moving (position past 200 ms), not when the player says it plays',
        () async {
      final h = await Harness.start();
      PerfMonitor.instance.logToConsole = false;
      final before = PerfMonitor.instance.spans.length;
      h.resolver.local.add('t1');

      await h.engine.playTracks(h.tracks.sublist(0, 2));
      expect(PerfMonitor.instance.isOpen('play.audible'), isTrue,
          reason: 'the player says it plays, nothing is audible yet');

      h.backend.emitPosition(const Duration(milliseconds: 120));
      expect(PerfMonitor.instance.isOpen('play.audible'), isTrue);

      h.backend.emitPosition(const Duration(milliseconds: 420));
      expect(PerfMonitor.instance.isOpen('play.audible'), isFalse);
      final span = PerfMonitor.instance.spans
          .skip(before)
          .lastWhere((s) => s.name == 'play.audible');
      expect(span.detail, 'source=file id=t1');
      await h.dispose();
    });

    test('P1-06: a streamed song says source=stream', () async {
      final h = await Harness.start();
      PerfMonitor.instance.logToConsole = false;
      final before = PerfMonitor.instance.spans.length;

      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.backend.emitPosition(const Duration(milliseconds: 500));

      final span = PerfMonitor.instance.spans
          .skip(before)
          .lastWhere((s) => s.name == 'play.audible');
      expect(span.detail, 'source=stream id=t1');
      await h.dispose();
    });

    test(
        'B-106: a Next is timed by the app itself (play.audible, "skip"), from the press to sound, and the engine says why it pauses',
        () async {
      final h = await Harness.start();
      PerfMonitor.instance.logToConsole = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(milliseconds: 500));
      expect(PerfMonitor.instance.isOpen('play.audible'), isFalse);

      final before = PerfMonitor.instance.spans.length;
      await h.engine.skipNext();
      expect(PerfMonitor.instance.isOpen('play.audible'), isTrue,
          reason: 'the press began the measurement');
      h.backend.emitPosition(const Duration(milliseconds: 120));
      expect(PerfMonitor.instance.isOpen('play.audible'), isTrue,
          reason: 'not audible before the position passes 200 ms');
      h.backend.emitPosition(const Duration(milliseconds: 420));
      expect(PerfMonitor.instance.isOpen('play.audible'), isFalse);
      final span = PerfMonitor.instance.spans
          .skip(before)
          .lastWhere((s) => s.name == 'play.audible');
      expect(span.detail, 'skip id=t2');

      Log.clear();
      await h.engine.pause();
      expect(
          Log.recent
              .any((r) => r.message.startsWith('pause: the person paused')),
          isTrue,
          reason: 'a pause says who asked for it');
      await h.dispose();
    });

    test(
        'B-106: a Next that a pause overtakes does not leave a measurement open (it would later count the pause as waiting)',
        () async {
      final h = await Harness.start();
      PerfMonitor.instance.logToConsole = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(milliseconds: 500));
      final skip = h.engine.skipNext();
      await h.engine.pause();
      await skip;
      expect(PerfMonitor.instance.isOpen('play.audible'), isFalse);
      await h.dispose();
    });

    test(
        'P1-04: the next two songs are handed over as soon as the song is loaded, not when it is audible, each song once',
        () async {
      final h = await Harness.start(tracks: 6);
      PerfMonitor.instance.logToConsole = false;
      await h.engine.playTracks(h.tracks);
      expect(
          h.prepared,
          [
            ['t2', 't3']
          ],
          reason: 'a person skips: the tap is the moment, not the first sound');

      h.backend.emitPosition(const Duration(milliseconds: 420));
      h.backend.emitPosition(const Duration(milliseconds: 900));
      expect(h.prepared.length, 1,
          reason: 'ticks of the position repeat nothing');

      await h.engine.skipNext();
      await h.settle();
      expect(
          h.prepared,
          [
            ['t2', 't3'],
            ['t4']
          ],
          reason: 'only the song that came into the next two is new');
      await h.dispose();
    });

    test(
        'P4-24: with Data saver in force only the next song is handed over, and the one after it follows as the music moves on',
        () async {
      final h = await Harness.start(tracks: 6);
      PerfMonitor.instance.logToConsole = false;
      h.prepareWindow = 1;
      await h.engine.playTracks(h.tracks);
      expect(
          h.prepared,
          [
            ['t2']
          ],
          reason: 'not the song after the next');

      h.backend.emitPosition(const Duration(milliseconds: 900));
      expect(h.prepared.length, 1,
          reason: 'ticks of the position repeat nothing');

      await h.engine.skipNext();
      await h.settle();
      expect(
          h.prepared,
          [
            ['t2'],
            ['t3']
          ],
          reason: 'one at a time');
      await h.dispose();
    });

    test(
        'P4-24: when Data saver stops being in force, the song that was held back is handed over at the next tick',
        () async {
      final h = await Harness.start(tracks: 6);
      PerfMonitor.instance.logToConsole = false;
      h.prepareWindow = 1;
      await h.engine.playTracks(h.tracks);
      expect(h.prepared, [
        ['t2']
      ]);

      h.prepareWindow = 2; // the phone reached Wi-Fi
      h.backend.emitPosition(const Duration(milliseconds: 900));
      expect(h.prepared, [
        ['t2'],
        ['t3']
      ]);
      await h.dispose();
    });

    test(
        'P1-04: songs queued later (an album is queued one by one behind the first) are handed over as they arrive',
        () async {
      final h = await Harness.start(tracks: 4);
      PerfMonitor.instance.logToConsole = false;
      await h.engine.playTracks([h.tracks[0]]);
      expect(h.prepared, isEmpty, reason: 'nothing follows the first song yet');

      await h.engine.appendToSource(h.tracks[1]);
      expect(h.prepared, [
        ['t2']
      ]);
      await h.engine.appendToSource(h.tracks[2]);
      await h.engine.appendToSource(h.tracks[3]);
      expect(
          h.prepared,
          [
            ['t2'],
            ['t3'],
          ],
          reason: 'the song after the next two waits until the music moves on');
      await h.dispose();
    });

    test('P1-04: the last songs hand over what there is, then nothing',
        () async {
      final h = await Harness.start(tracks: 3);
      PerfMonitor.instance.logToConsole = false;
      await h.engine.playTracks(h.tracks, startIndex: 1);
      expect(
          h.prepared,
          [
            ['t3']
          ],
          reason: 'only one song is left');

      await h.engine.skipNext();
      await h.settle();
      expect(h.prepared.length, 1,
          reason: 'the last song has nothing after it');
      await h.dispose();
    });

    test('P1-04: a hand-over that fails changes nothing for the music',
        () async {
      final h = await Harness.start(tracks: 4);
      PerfMonitor.instance.logToConsole = false;
      h.prepareFails = true;
      await h.engine.playTracks(h.tracks);
      await h.settle();

      expect(h.prepared, [
        ['t2', 't3']
      ]);
      expect(h.backend.state.playing, isTrue);
      expect(h.currentId, 't1');
      await h.dispose();
    });

    test('loads current + next into the window and plays', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, sourceName: 'Mix', sourceId: 'p:1');

      expect(h.window, ['t1', 't2']);
      expect(h.backend.state.playing, isTrue);
      expect(h.engine.snapshot.track!.id, 't1');
      expect(h.engine.snapshot.sourceName, 'Mix');
      expect(h.engine.snapshot.sourceId, 'p:1');
      expect(h.engine.snapshot.queueLength, 5);
      expect(h.engine.snapshot.hasNext, isTrue);
      await h.dispose();
    });

    test('a 5,000-song queue still loads only two sources', () async {
      final h = await Harness.start(tracks: 5000);
      await h.engine.playTracks(h.tracks, startIndex: 2500);
      expect(h.backend.sources.length, 2);
      expect(h.window, ['t2501', 't2502']);
      expect(h.resolver.resolveCount, 2,
          reason: 'only the window is resolved, not the queue');
      await h.dispose();
    });

    test(
        'the next song is only a preload: a slow address for it does not hold the first sound',
        () async {
      // Play on a 2,000-song playlist has to sound at once. The next song is made ready behind it, but its
      // address is asked for and awaited before the first song is even handed to the player: one slow answer
      // (up to the request's timeout) for a song nobody asked to hear yet holds the one that was asked for.
      final h = await Harness.start(tracks: 2000);
      final held = h.resolver.hold('t2');
      addTearDown(() {
        if (!held.isCompleted) held.complete();
      });
      final starting = h.engine.playTracks(h.tracks);
      await h.settle();

      expect(h.backend.state.playing, isTrue,
          reason:
              'the first song waits for the next song\'s address before it is loaded');
      expect(h.window, ['t1'],
          reason:
              'the next song is a preload: it joins when its address is there');

      held.complete();
      await starting;
      await h.settle();
      expect(h.window, contains('t2'), reason: 'the preload still arrives');
      await h.dispose();
    });

    // The waits a tap must not have (W1): an address is slow, and the song asked for has no need of it.
    Future<(Harness, Completer<void>)> slow(String id) async {
      final h = await Harness.start(tracks: 8);
      final held = h.resolver.hold(id);
      addTearDown(() {
        if (!held.isCompleted) held.complete();
      });
      return (h, held);
    }

    test('a tap does not wait for the address of the song tapped before it',
        () async {
      final (h, held) = await slow('t1');
      final first = h.engine.playTracks(h.tracks);
      await h.settle();
      final second = h.engine.playTracks(h.tracks, startIndex: 3);
      await h.settle();

      expect(h.backend.state.playing, isTrue);
      expect(h.window, ['t4', 't5']);

      held.complete();
      await first;
      await second;
      await h.settle();
      expect(h.currentId, 't4');
      expect(h.window, ['t4', 't5'], reason: 'the late answer changes nothing');
      await h.dispose();
    });

    test(
        'a tap does not wait for the address of a preload asked for by a queue edit',
        () async {
      final (h, held) = await slow('t7');
      await h.engine.playTracks(h.tracks);
      final edit = h.engine.playNext(h.tracks[6]);
      await h.settle();
      final tap = h.engine.playTracks(h.tracks, startIndex: 3);
      await h.settle();

      expect(h.currentId, 't4');
      expect(h.window, ['t4', 't5']);
      expect(h.backend.state.playing, isTrue);

      held.complete();
      await edit;
      await tap;
      await h.dispose();
    });

    test('a late preload is dropped when another song was tapped meanwhile',
        () async {
      final (h, held) = await slow('t2');
      await h.engine.playTracks(h.tracks);
      await h.engine.playTracks(h.tracks, startIndex: 3);
      held.complete();
      await h.settle();

      expect(h.window, ['t4', 't5']);
      await h.dispose();
    });

    test('a late preload never takes the place of a song queued meanwhile',
        () async {
      final (h, held) = await slow('t2');
      await h.engine.playTracks(h.tracks);
      await h.engine.playNext(h.tracks[6]);
      held.complete();
      await h.settle();

      expect(h.window, ['t1', 't7']);
      await h.dispose();
    });

    test(
        'a tap that changes nothing does not lose the song that was being loaded',
        () async {
      final (h, held) = await slow('t1');
      final first = h.engine.playTracks(h.tracks);
      await h.settle();
      // The server goes away and the next tap is on a song that is not downloaded: it is declined.
      h.reachable = false;
      h.serverUp = false;
      final declined = h.engine.playTracks(h.tracks, startIndex: 3);
      held.complete();
      await first;
      await declined;
      await h.settle();
      expect(h.currentId, 't1');

      h.reachable = true;
      h.serverUp = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.window, ['t1', 't2']);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('a tap logs where its time to first sound went, without naming a song',
        () async {
      final lines = <String>[];
      final print = debugPrint;
      debugPrint = (String? m, {int? wrapWidth}) => lines.add(m ?? '');
      PerfMonitor.instance.logToConsole = true;
      addTearDown(() {
        debugPrint = print;
        PerfMonitor.instance.logToConsole = false;
      });
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.emitPosition(const Duration(milliseconds: 500));

      final line = lines.singleWhere((l) => l.contains('first-sound'));
      expect(
          line,
          matches(RegExp(
              r'^\[perf\] first-sound total=\d+ms before=\d+ms queued=\d+ms prepare=\d+ms address=\d+ms load=\d+ms '
              r'start=\d+ms source=stream next=(ready|later)$')));
      await h.dispose();
    });

    test('starts at the tapped row', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, startIndex: 3);
      expect(h.currentId, 't4');
      expect(h.window, ['t4', 't5']);
      await h.dispose();
    });

    test('the last track has no next source', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, startIndex: 4);
      expect(h.window, ['t5']);
      expect(h.engine.snapshot.hasNext, isFalse);
      await h.dispose();
    });

    test('downloaded tracks are played from the file', () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      await h.engine.playTracks(h.tracks);
      expect(h.backend.sources.first.isLocal, isTrue);
      expect(h.backend.sources.last.isLocal, isFalse);
      await h.dispose();
    });

    test('shuffle button starts on a random track but keeps it first',
        () async {
      final h = await Harness.start(tracks: 20);
      await h.engine.playTracks(h.tracks, shuffle: true);
      expect(h.engine.snapshot.shuffle, isTrue);
      final started = h.currentId;
      // Walk the whole queue: every track exactly once.
      final seen = <String>{started!};
      for (var i = 0; i < 19; i++) {
        await h.engine.skipNext();
        seen.add(h.currentId!);
      }
      expect(seen.length, 20);
      await h.dispose();
    });

    test('rapid taps: the last request wins and loads once', () async {
      final h = await Harness.start();
      final a = h.engine.playTracks(h.tracks, startIndex: 0);
      final b = h.engine.playTracks(h.tracks, startIndex: 3);
      await Future.wait([a, b]);
      expect(h.currentId, 't4');
      expect(h.window, ['t4', 't5']);
      expect(h.backend.setSourcesCount, 1,
          reason: 'the superseded request never touched the player');
      await h.dispose();
    });
  });

  group('advancing', () {
    test('gapless auto-advance moves the cursor and slides the window',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.finishCurrent();
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.window, ['t2', 't3']);
      expect(h.backend.currentUid, h.engine.debugQueue.current!.uid);
      expect(h.backend.setSourcesCount, 1, reason: 'no reload, truly gapless');
      await h.dispose();
    });

    test('window invariants hold across a whole queue', () async {
      final h = await Harness.start(tracks: 12);
      await h.engine.playTracks(h.tracks);
      for (var i = 0; i < 11; i++) {
        h.backend.finishCurrent();
        await h.settle();
        expect(h.backend.sources.length, lessThanOrEqualTo(2));
        expect(h.backend.currentUid, h.engine.debugQueue.current!.uid,
            reason: 'player and queue agree after advance $i');
        expect(h.currentId, 't${i + 2}');
      }
      expect(h.window, ['t12']);
      await h.dispose();
    });

    test('skipNext reuses the loaded next source (gapless seek)', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.skipNext();
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.backend.setSourcesCount, 1);
      expect(h.backend.calls, contains('seek(0s, @1)'));
      expect(h.window, ['t2', 't3']);
      await h.dispose();
    });

    test('skipPrevious restarts a track that has played a while', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.backend.emitPosition(const Duration(seconds: 30));
      await h.engine.skipPrevious();
      expect(h.currentId, 't3');
      expect(h.backend.position, Duration.zero);
      await h.dispose();
    });

    test('skipPrevious near the start goes to the previous track', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.backend.emitPosition(const Duration(seconds: 1));
      await h.engine.skipPrevious();
      expect(h.currentId, 't2');
      expect(h.window, ['t2', 't3']);
      await h.dispose();
    });

    test('skipPrevious on the first track just restarts it', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.emitPosition(const Duration(seconds: 1));
      await h.engine.skipPrevious();
      expect(h.currentId, 't1');
      expect(h.backend.position, Duration.zero);
      await h.dispose();
    });

    test('end of queue with repeat off stops on the last track', () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      h.backend.finishCurrent();
      await h.settle();
      h.backend.finishCurrent(); // last track ends
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });

    test('skipNext at the end of the queue does not leave the queue', () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.engine.skipNext();
      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });
  });

  group(
      'a finished list can be played again, and the player never says playing while it is silent (P1-21, B-51)',
      () {
    Future<void> playToTheEnd(Harness h) async {
      h.backend.finishCurrent();
      await h.settle();
      h.backend.finishCurrent(); // the last track ends
      await h.settle();
    }

    test(
        'Play after the end starts the list over, and every later end pauses again',
        () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);
      expect(h.currentId, 't2');
      expect(h.engine.snapshot.isPlaying, isFalse);

      for (var round = 0; round < 3; round++) {
        await h.engine.play();
        await h.settle();
        expect(h.currentId, 't1', reason: 'round $round: the list starts over');
        expect(h.backend.state.playing, isTrue);
        expect(h.engine.snapshot.isPlaying, isTrue);

        await playToTheEnd(h);
        expect(h.currentId, 't2', reason: 'round $round');
        expect(h.backend.state.playing, isFalse,
            reason: 'round $round: the end pauses, it is not swallowed');
        expect(h.engine.snapshot.isPlaying, isFalse);
      }
      await h.dispose();
    });

    test('the play/pause button does the same as Play', () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);

      await h.engine.togglePlayPause();
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.engine.snapshot.isPlaying, isTrue);
      await h.dispose();
    });

    test('Next on the last song, then Play, starts the list over too',
        () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.engine.skipNext();
      expect(h.currentId, 't2');

      await h.engine.play();
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'after the end, a seek into the last song and Play plays that song, and its end is not lost',
        () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);

      await h.engine.seek(const Duration(seconds: 30));
      await h.engine.play();
      await h.settle();
      expect(h.currentId, 't2',
          reason: 'the person chose that song and that place');
      expect(h.backend.state.playing, isTrue);

      h.backend.finishCurrent();
      await h.settle();

      expect(h.backend.state.playing, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
    });

    test('songs added after the end are what Play goes on with', () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks.take(2).toList());
      await playToTheEnd(h);

      await h.engine.addToQueue(h.tracks[2]);
      await h.engine.play();
      await h.settle();

      expect(h.currentId, 't3');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'the only song of a list: Previous, then Play, plays it again and its end pauses',
        () async {
      final h = await Harness.start(tracks: 1);
      await h.engine.playTracks(h.tracks);
      h.backend.finishCurrent();
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      await h.engine.skipPrevious();
      await h.engine.play();
      await h.settle();
      expect(h.backend.state.playing, isTrue);

      h.backend.finishCurrent();
      await h.settle();

      expect(h.backend.state.playing, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
    });

    test('the snapshot never says playing while the player has finished',
        () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);

      // Something other than the engine's own Play (a platform quirk, a second controller) starts the last song again and it ends again: the
      // engine has already handled this end, so nothing pauses, and the player stays "playing" at its end.
      await h.backend.play();
      h.backend.finishCurrent();
      await h.settle();
      expect(h.backend.state.playing, isTrue,
          reason: 'the silent state, as B-51 found it');

      expect(h.engine.snapshot.isPlaying, isFalse,
          reason:
              'the media session and the buttons copy this: a silent "playing" is the bug');
      await h.dispose();
    });

    test(
        'the lock screen and the notification: Play after the end starts the list over, and the session never says playing while silent',
        () async {
      final h = await Harness.start(tracks: 2);
      final handler = EncoreAudioHandler()..attach(h.engine);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);
      expect(handler.playbackState.value.playing, isFalse);

      await handler.play(); // the lock screen's Play
      await h.settle();
      expect(h.currentId, 't1');
      expect(handler.playbackState.value.playing, isTrue);
      expect(handler.playbackState.value.controls.map((c) => c.action),
          contains(MediaAction.pause));

      await playToTheEnd(h);
      expect(handler.playbackState.value.playing, isFalse,
          reason: 'the end is handled again, the session shows Play');
      expect(handler.playbackState.value.controls.map((c) => c.action),
          contains(MediaAction.play));
      handler.detach();
      await h.dispose();
    });

    test('repeat all never ends, so nothing changes for it', () async {
      final h = await Harness.start(tracks: 2);
      h.engine.setRepeat(RepeatKind.all);
      await h.engine.playTracks(h.tracks);
      await playToTheEnd(h);

      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('keeps an unknown remote ref through an offline restart', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      const ref = 'sr_00000000000000000000000001';

      await h.engine.restorePausedQueue(
        const [
          QueueItem(
            uid: 99,
            id: ref,
            title: 'First light',
            artist: 'The Comets',
            remoteRef: true,
          )
        ],
        currentIndex: 0,
        position: const Duration(seconds: 74),
        shuffle: false,
        repeat: RepeatKind.off,
      );
      final h2 = await Harness.start(store: store, library: const {});

      await h2.engine.restore();

      expect(h2.currentId, ref);
      expect(h2.engine.snapshot.position, const Duration(seconds: 74));
      expect(h2.backend.setSourcesCount, 0,
          reason: 'restoring offline only rebuilds the paused queue');
      await h.dispose();
      await h2.dispose();
    });

    test(
        'a remote paused position moves a song this phone has loaded: the next Play starts there',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.pause();

      await h.engine.setPausedPosition(const Duration(seconds: 90));

      expect(h.engine.snapshot.position, const Duration(seconds: 90));
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.engine.play();
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+90s'));
      await h.dispose();
    });

    test('a remote position this phone already stands at unloads nothing',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.seek(const Duration(seconds: 40));
      await h.engine.pause();

      await h.engine
          .setPausedPosition(const Duration(seconds: 40, milliseconds: 400));
      await h.engine.play();

      expect(h.backend.setSourcesCount, 1, reason: 'the loaded song stayed');
      await h.dispose();
    });

    test(
        'the player says when a person starts it, and never when it starts by itself (P2-09)',
        () async {
      final h = await Harness.start();
      var starts = 0;
      final subscription = h.engine.stateChanges.listen((change) {
        if (change == PlaybackStateChange.startedByPerson) starts++;
      });

      await h.engine.playTracks(h.tracks);
      await pumpEventQueue();
      expect(starts, 1);
      await h.engine.pause();
      // The platform player coming back after a phone call, and the network returning.
      await h.backend.play();
      await h.engine.networkChanged(online: true);
      await pumpEventQueue();
      expect(starts, 1, reason: 'nobody pressed anything');
      await h.engine.pause();
      await h.engine.play();
      await h.engine.skipNext();
      await h.engine.jumpToQueueIndex(0);
      await pumpEventQueue();
      expect(starts, 4);
      await subscription.cancel();
      await h.dispose();
    });

    test(
        'giving the music to another device during a call: the call ends and nothing starts (B-142)',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.seek(const Duration(seconds: 40));
      h.backend.beginInterruption();
      await pumpEventQueue();

      await h.engine.yieldPlayback();
      await h.backend.endInterruption();
      await pumpEventQueue();

      expect(h.backend.state.playing, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      expect(h.engine.snapshot.position, const Duration(seconds: 40));
      await h.engine.play();
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+40s'),
          reason: 'Play goes on where the music was given up');
      await h.dispose();
    });

    test(
        'what is started while the player is still being given up is not given up with it',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks([h.tracks.first]);
      final answered = h.backend.pauseGate = Completer<void>();
      final given = h.engine.yieldPlayback();
      final started = h.engine.playTracks([h.tracks[1]]);
      await pumpEventQueue();
      h.backend.pauseGate = null;
      answered.complete();
      await Future.wait([given, started]);
      await pumpEventQueue();

      expect(h.engine.snapshot.track?.id, h.tracks[1].id);
      expect(h.backend.state.playing, isTrue);
      expect(h.engine.snapshot.isPlaying, isTrue);
      await h.dispose();
    });

    test('a remote paused-position update is not a person seek', () async {
      final h = await Harness.start();
      await h.engine.restorePausedQueue(
        [QueueItem.fromTrack(h.tracks.first, uid: 1)],
        currentIndex: 0,
        position: const Duration(seconds: 10),
        shuffle: false,
        repeat: RepeatKind.off,
      );
      final changes = <PlaybackStateChange>[];
      final subscription = h.engine.stateChanges.listen(changes.add);

      await h.engine.setPausedPosition(const Duration(seconds: 75));

      expect(h.engine.snapshot.position, const Duration(seconds: 75));
      expect(changes, isEmpty,
          reason: 'only a person\'s seek is eligible for a sync write');
      await subscription.cancel();
      await h.dispose();
    });
  });

  group('late events from a window that was replaced (B15)', () {
    test('a song change reported during a slow load does not skip a song',
        () async {
      final h = await Harness.start(tracks: 6);
      await h.engine.playTracks(h.tracks); // window [t1, t2]
      h.backend.setSourcesGate = Completer<void>();

      // The person picks t4; while that loads, the old window moves on.
      final loading = h.engine.playTracks(h.tracks, startIndex: 3);
      await pumpEventQueue();
      h.backend.finishCurrent(); // the old player goes t1 -> t2
      h.backend.setSourcesGate!.complete();
      await loading;
      await h.settle();

      expect(h.currentId, 't4',
          reason: 'the late "moved to t2" belongs to a window that is gone');
      await h.dispose();
    });
  });

  group('repeat and shuffle', () {
    test('repeat one loops seamlessly; next still moves on', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.engine.cycleRepeat(); // all
      h.engine.cycleRepeat(); // one
      await h.settle();
      expect(h.engine.snapshot.repeat, RepeatKind.one);
      expect(h.backend.loopOne, isTrue);
      expect(h.window, ['t1'], reason: 'no next source while looping');

      h.backend.finishCurrent();
      await h.settle();
      expect(h.currentId, 't1');

      await h.engine.skipNext();
      expect(h.currentId, 't2');
      await h.dispose();
    });

    test('a repeat mode can be set directly, from any other mode (B16)',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.engine.setRepeat(RepeatKind.one); // off -> one in a single step
      await h.settle();
      expect(h.engine.snapshot.repeat, RepeatKind.one);
      expect(h.backend.loopOne, isTrue);

      h.engine.setRepeat(RepeatKind.off); // one -> off, not one -> off via all
      await h.settle();
      expect(h.engine.snapshot.repeat, RepeatKind.off);
      expect(h.backend.loopOne, isFalse);

      h.engine.setRepeat(RepeatKind.all);
      await h.settle();
      expect(h.engine.snapshot.repeat, RepeatKind.all);
      await h.dispose();
    });

    test('repeat all wraps: the last track is followed by the first', () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.engine.cycleRepeat(); // all
      await h.settle();
      expect(h.window, ['t3', 't1']);

      h.backend.finishCurrent();
      await h.settle();
      expect(h.currentId, 't1');
      expect(h.window, ['t1', 't2']);
      await h.dispose();
    });

    test(
        'a tap on a song of the shuffled list plays it next and keeps the order (REC-13)',
        () async {
      final h = await Harness.start(tracks: 20);
      await h.engine.playTracks(h.tracks, shuffle: true);
      final before = [for (final i in h.engine.debugQueue.ordered) i.id];

      await h.engine.playTracks(h.tracks, startIndex: 6);
      await h.settle();

      expect(h.currentId, 't7');
      final after = [for (final i in h.engine.debugQueue.ordered) i.id];
      expect(
          after.sublist(2),
          [
            for (final id in before.skip(1))
              if (id != 't7') id
          ],
          reason: 'what was going to follow still follows: nothing is dropped');
      expect(after.take(2), [before.first, 't7']);
      expect(h.engine.snapshot.shuffle, isTrue);
      await h.dispose();
    });

    test('a tap on a song of another list still gets a new shuffled order',
        () async {
      final h = await Harness.start(tracks: 20);
      await h.engine.playTracks(h.tracks, shuffle: true);

      await h.engine.playTracks(h.tracks.sublist(0, 10), startIndex: 3);
      await h.settle();

      expect(h.currentId, 't4');
      expect(h.engine.debugQueue.ordered.first.id, 't4',
          reason: 'a new list starts on the tapped song');
      expect(h.engine.snapshot.shuffle, isTrue);
      await h.dispose();
    });

    test('toggling shuffle keeps the track and changes what is next', () async {
      final h = await Harness.start(tracks: 30);
      await h.engine.playTracks(h.tracks, startIndex: 4);
      h.engine.toggleShuffle();
      await h.settle();

      expect(h.currentId, 't5');
      expect(h.window.first, 't5');
      expect(h.engine.snapshot.shuffle, isTrue);
      expect(h.backend.currentUid, h.engine.debugQueue.current!.uid);
      await h.dispose();
    });
  });

  group('queue editing', () {
    test('add to queue on the last track extends the window', () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      expect(h.window, ['t2']);
      await h.engine.addToQueue(trackRow('x'));
      expect(h.window.length, 2);
      expect(h.engine.queue.items.last.id, 'x');
      await h.dispose();
    });

    test('play next replaces the preloaded next source', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.playNext(trackRow('x'));
      expect(h.window, ['t1', 'x']);
      h.backend.finishCurrent();
      await h.settle();
      expect(h.currentId, 'x');
      expect(h.window, ['x', 't2']);
      await h.dispose();
    });

    test('add to queue / play next on an empty queue starts playing', () async {
      final h = await Harness.start(tracks: 0);
      await h.engine.addToQueue(trackRow('a'));
      expect(h.currentId, 'a');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    /// What Next really plays, [count] times over.
    Future<List<String?>> nextSongs(Harness h, int count) async {
      final heard = <String?>[];
      for (var i = 0; i < count; i++) {
        await h.engine.skipNext();
        await h.settle();
        heard.add(h.currentId);
      }
      return heard;
    }

    Map<String, TrackRow> libraryWith(Harness h, List<String> added) => {
          for (final t in h.tracks) t.id: t,
          for (final id in added) id: trackRow(id),
        };

    test(
        'H-phone-5: on a queue restored after a restart, added songs play next, in the order added',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks);
      await h.engine.pause();
      await h.settle();
      final h2 =
          await Harness.start(store: store, library: libraryWith(h, const []));
      await h2.engine.restore();

      await h2.engine.addToQueue(trackRow('a'));
      await h2.engine.addToQueue(trackRow('b'));

      expect([for (final i in h2.engine.queue.upNext.take(3)) i.id],
          ['a', 'b', 't2']);
      expect(await nextSongs(h2, 3), ['a', 'b', 't2']);
      await h.dispose();
      await h2.dispose();
    });

    test(
        'H-phone-5: the added song is the one made ready behind a sounding song',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.addToQueue(trackRow('x'));
      expect(h.window, ['t1', 'x']);
      await h.dispose();
    });

    test('H-phone-5: Play next goes before what was added, Add to queue after',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.addToQueue(trackRow('a'));
      await h.engine.playNext(trackRow('p'));
      await h.engine.addToQueue(trackRow('b'));
      expect(await nextSongs(h, 4), ['p', 'a', 'b', 't2']);
      await h.dispose();
    });

    test('H-phone-5: what was added is still known after a restart', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks);
      await h.engine.addToQueue(trackRow('a'));
      await h.engine.pause();
      await h.engine.dispose();
      final h2 = await Harness.start(
          store: store, library: libraryWith(h, const ['a', 'b']));
      await h2.engine.restore();

      await h2.engine.addToQueue(trackRow('b'));

      expect(await nextSongs(h2, 3), ['a', 'b', 't2']);
      await h2.dispose();
    });

    test(
        'H-phone-5: on a queue taken from another device, an added song is its own entry and plays next',
        () async {
      final h = await Harness.start();
      await h.engine.restorePausedQueue([
        for (var i = 0; i < 3; i++)
          QueueItem.fromTrack(h.tracks[i], uid: i + 1),
      ],
          currentIndex: 0,
          position: Duration.zero,
          shuffle: false,
          repeat: RepeatKind.off);

      await h.engine.addToQueue(trackRow('a'));

      expect(h.uids.toSet(), hasLength(h.uids.length));
      expect(await nextSongs(h, 2), ['a', 't2']);
      await h.dispose();
    });

    test('H-phone-5: turning shuffle on and off leaves added songs next',
        () async {
      final h = await Harness.start(tracks: 8);
      await h.engine.playTracks(h.tracks);
      await h.engine.addToQueue(trackRow('a'));
      await h.engine.addToQueue(trackRow('b'));

      h.engine.toggleShuffle();
      await h.settle();
      expect([for (final i in h.engine.queue.upNext.take(2)) i.id], ['a', 'b']);
      await h.engine.addToQueue(trackRow('c'));
      expect([for (final i in h.engine.queue.upNext.take(3)) i.id],
          ['a', 'b', 'c']);

      h.engine.toggleShuffle();
      await h.settle();
      expect([for (final i in h.engine.queue.upNext.take(4)) i.id],
          ['a', 'b', 'c', 't2']);
      await h.dispose();
    });

    test(
        'H-phone-5: shuffle turned off during an added song goes on with the list',
        () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks);
      h.engine.toggleShuffle();
      await h.settle();
      await h.engine.addToQueue(trackRow('a'));
      await h.engine.skipNext();
      await h.settle();

      h.engine.toggleShuffle();
      await h.settle();

      expect(h.currentId, 'a');
      expect([for (final i in h.engine.queue.upNext) i.id], ['t2', 't3']);
      await h.dispose();
    });

    test('H-phone-5: songs of a list still arriving stay behind a queued one',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks([h.tracks[0]]);
      await h.engine.appendToSource(h.tracks[1]);
      await h.engine.addToQueue(trackRow('x'));
      await h.engine.appendToSource(h.tracks[2]);
      expect([for (final i in h.engine.queue.upNext) i.id], ['x', 't2', 't3']);
      await h.dispose();
    });

    test(
        'a song is reported as queued when only making it ready fails (the server is away)',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      h.resolver.serverAway = true;

      expect(await h.engine.addToQueue(h.tracks[1]), isTrue);
      expect(await h.engine.playNext(h.tracks[2]), isTrue);

      expect([for (final i in h.engine.queue.upNext) i.id], ['t3', 't2']);
      await h.dispose();
    });

    test('removing the playing track starts the next one', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.removeFromQueue(0);
      expect(h.currentId, 't2');
      expect(h.window, ['t2', 't3']);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('removing the next track fixes the preloaded source', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.removeFromQueue(1);
      expect(h.window, ['t1', 't3']);
      await h.dispose();
    });

    test('removing the only track empties and stops', () async {
      final h = await Harness.start(tracks: 1);
      await h.engine.playTracks(h.tracks);
      await h.engine.removeFromQueue(0);
      expect(h.engine.snapshot.track, isNull);
      expect(h.backend.sources, isEmpty);
      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });

    test('move changes the upcoming order', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.moveInQueue(3, 1); // t4 becomes next
      expect(h.window, ['t1', 't4']);
      await h.dispose();
    });

    test('clear up next leaves only the current track', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.engine.clearUpNext();
      expect(h.window, ['t2']);
      expect(h.engine.queue.items.map((i) => i.id), ['t1', 't2']);
      expect(h.engine.snapshot.hasNext, isFalse);
      await h.dispose();
    });

    test('jump to a queue index plays that entry', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.jumpToQueueIndex(3);
      expect(h.currentId, 't4');
      expect(h.window, ['t4', 't5']);
      await h.dispose();
    });
  });

  group('errors', () {
    test('first failure retries the same track from the same position',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.emitPosition(const Duration(seconds: 12));
      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, 2);
      expect(h.backend.calls.last, isNot('pause'));
      expect(h.notices, isEmpty, reason: 'retry is silent');
      await h.dispose();
    });

    test('a second failure skips ahead and tells the user', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.failCurrent();
      await h.settle();
      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.notices.single.isError, isTrue);
      expect(h.notices.single.message, contains('Song t1'));
      await h.dispose();
    });

    test('one failure reported twice is still one failure (B15)', () async {
      // The real player reports a load failure both as an error event and as
      // the exception of setAudioSource.
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.failCurrent();
      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't1', reason: 'the retry was not burnt by the echo');
      expect(h.backend.setSourcesCount, 2);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test(
        'B-178: a late error of a load that was replaced is no failure of the load that replaced it',
        () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.settle();

      final gate = h.backend.setSourcesGate = Completer<void>();
      h.backend
          .failCurrent(); // the song fails once: its quiet retry (load 2) is held
      await h.settle();
      final again = h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.settle(); // load 3 replaces load 2
      expect(h.backend.setSourcesCount, 3);

      h.backend.failReplacedLoad(); // load 2's late error, after load 3 began
      await h.settle();
      h.backend.setSourcesGate = null;
      gate.complete();
      await again;
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.notices, isEmpty,
          reason: 'the late error is not a failure of t1');
      expect(h.backend.setSourcesCount, 3,
          reason: 'the late error started no third load');
      await h.dispose();
    });

    test(
        'B-178: after the late error of a replaced load, a real error of the current load is still counted',
        () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.settle();

      final gate = h.backend.setSourcesGate = Completer<void>();
      h.backend.failCurrent(); // load 2, held
      await h.settle();
      final again = h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.settle(); // load 3
      h.backend.failReplacedLoad();
      await h.settle();
      h.backend.setSourcesGate = null;
      gate.complete();
      await again;
      await h.settle();

      final loads = h.backend.setSourcesCount;
      h.backend.failCurrent(); // the current load's own failure
      await h.settle();
      expect(h.backend.setSourcesCount, loads + 1, reason: 'the quiet retry');
      expect(h.currentId, 't1');
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test('a failing preload of the next song does not interrupt this one (B15)',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      expect(h.window.length, 2);

      h.backend.failSlot(1);
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, 1, reason: 'no reload');
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test('three tracks failing in a row stops instead of looping forever',
        () async {
      final h = await Harness.start(tracks: 10);
      await h.engine.playTracks(h.tracks);
      for (var i = 0; i < 8; i++) {
        h.backend.failCurrent();
        await h.settle();
      }
      expect(h.backend.state.playing, isFalse);
      expect(h.notices.any((n) => n.message.contains('stopped')), isTrue);
      expect(h.currentId, isNot('t10'), reason: 'did not run to the end');
      await h.dispose();
    });

    group(
        'a song the server will not play (owner, 7 Nov 2026: "Lofi For Focus")',
        () {
      const notFound =
          (message: 'Nothing matching that song was found.', permanent: true);

      test(
          'is not tried a second time, says why in the server\'s words, and the '
          'player stops spinning', () async {
        final h = await Harness.start(tracks: 1);
        h.refusal = notFound;
        await h.engine.playTracks(h.tracks);

        h.backend.failCurrentStaysLoading();
        await h.settle();

        expect(h.backend.setSourcesCount, 1,
            reason: 'a second try is a second look-up at YouTube');
        expect(h.notices.single.isError, isTrue);
        expect(h.notices.single.message,
            "Couldn't play Song t1: Nothing matching that song was found.");
        expect(h.engine.snapshot.isLoading, isFalse,
            reason: 'the Play button must not spin after the message');
        expect(h.engine.snapshot.isPlaying, isFalse);
        expect(h.backend.state.processing, BackendProcessing.idle);
        expect(h.backend.calls, contains('stop'));
        expect(h.refusalAsked.single.toString(), contains('t1'),
            reason: 'the server is asked about the address that failed');
        await h.dispose();
      });

      test('with songs behind it the next one plays, and the reason is said',
          () async {
        final h = await Harness.start(tracks: 3);
        h.refusal = notFound;
        await h.engine.playTracks(h.tracks);

        h.backend.failCurrentStaysLoading();
        await h.settle();
        h.refusal = null;

        expect(h.currentId, 't2');
        expect(h.backend.setSourcesCount, 2, reason: 't1 once, then t2');
        expect(h.notices.single.message, contains('Nothing matching'));
        await h.dispose();
      });

      test(
          'a refusal that may pass (the source is busy) gets the quiet retry as before',
          () async {
        final h = await Harness.start(tracks: 1);
        h.refusal = (message: 'YouTube is resting.', permanent: false);
        await h.engine.playTracks(h.tracks);

        h.backend.failCurrent();
        await h.settle();

        expect(h.backend.setSourcesCount, 2);
        expect(h.notices, isEmpty);
        await h.dispose();
      });

      test('a file on the phone is never asked about at the server', () async {
        final h = await Harness.start(tracks: 1);
        h.resolver.local.add('t1');
        h.refusal = notFound;
        await h.engine.playTracks(h.tracks);

        h.backend.failCurrent();
        await h.settle();

        expect(h.refusalAsked, isEmpty);
        expect(h.backend.setSourcesCount, 2, reason: 'the quiet retry');
        await h.dispose();
      });

      test(
          'Play after the engine gave up asks again, once, and a second '
          'refusal gives up again', () async {
        final h = await Harness.start(tracks: 1);
        h.refusal = notFound;
        await h.engine.playTracks(h.tracks);
        h.backend.failCurrentStaysLoading();
        await h.settle();

        await h.engine.play();
        await h.settle();

        expect(h.backend.setSourcesCount, 2, reason: 'one fresh try');
        expect(h.engine.snapshot.isLoading, isFalse);

        h.backend.failCurrentStaysLoading();
        await h.settle();

        expect(h.backend.setSourcesCount, 2, reason: 'not a third');
        expect(h.notices.length, 2);
        expect(h.engine.snapshot.isLoading, isFalse);
        await h.dispose();
      });

      test(
          'a song that failed twice with no reason to be had also leaves the '
          'player idle, not spinning', () async {
        final h = await Harness.start(tracks: 1);
        await h.engine.playTracks(h.tracks);

        h.backend.failCurrent(); // the quiet retry
        await h.settle();
        // the retry fails too, and the platform player stays "loading" (a source that never became ready)
        h.backend.failCurrentStaysLoading();
        await h.settle();

        expect(h.backend.setSourcesCount, 2, reason: 'the quiet retry');
        expect(h.notices.single.message, "Couldn't play Song t1");
        expect(h.engine.snapshot.isLoading, isFalse);
        expect(h.backend.state.processing, BackendProcessing.idle);
        await h.dispose();
      });
    });

    test('a track that plays resets the failure budget', () async {
      final h = await Harness.start(tracks: 10);
      await h.engine.playTracks(h.tracks);
      h.backend.failCurrent();
      await h.settle();
      h.backend.failCurrent();
      await h.settle(); // t1 skipped -> t2
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      await h.settle();
      h.backend.failCurrent();
      await h.settle(); // t2 gets its own retry again
      expect(h.currentId, 't2');
      await h.dispose();
    });
  });

  group('a song the queue moved to that has no address (B-180)', () {
    test(
        'the end of a song whose next song has no address gives the old song up',
        () async {
      final h = await Harness.start(tracks: 2);
      h.resolver.noAddress
          .add('t2'); // no next source: the window holds one song
      await h.engine.playTracks(h.tracks);
      await h.settle();
      expect(h.window, ['t1']);

      h.backend.finishCurrent();
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isFalse,
          reason: 'the old song must not sound under the new name');
      expect(h.backend.sources, isEmpty);

      h.resolver.noAddress.clear();
      final loads = h.backend.setSourcesCount;
      await h.engine.play();
      await h.settle();
      expect(h.backend.setSourcesCount, loads + 1,
          reason: 'Play loads the song shown');
      expect(h.backend.currentUid,
          h.engine.queue.items.firstWhere((i) => i.id == 't2').uid);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'a retry whose address cannot be made keeps the place it was to retry from',
        () async {
      final h = await Harness.start(tracks: 2);
      await h.engine.playTracks(h.tracks);
      await h.settle();
      h.backend.emitPosition(const Duration(seconds: 30));
      await h.settle();

      h.resolver.noAddress.add('t1');
      // The platform player also hops to the next source of the window by itself (seen on a phone, b04).
      h.backend.failCurrentAndHop();
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      h.resolver.noAddress.clear();
      await h.engine.play();
      await h.settle();
      expect(h.currentId, 't1');
      expect(h.backend.position, const Duration(seconds: 30));
      await h.dispose();
    });

    test('a next song that has no address is only a preload: this one plays on',
        () async {
      final h = await Harness.start();
      h.resolver.noAddress.add('t2');
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      await h.settle();
      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, 1, reason: 'no give-up, no reload');
      expect(h.backend.sources.length, 1,
          reason: 'the next song is not queued');
      expect(h.backend.state.playing, isTrue);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    for (final move in ['Next', 'a row of the queue', 'Previous']) {
      test(
          '$move to a song with no address gives the old song up; Play retries the new one',
          () async {
        final h = await Harness.start(tracks: 3);
        await h.engine
            .playTracks(h.tracks, startIndex: move == 'Previous' ? 1 : 0);
        // Repeat one keeps the window at one song, so Next must rebuild it.
        if (move == 'Next') h.engine.setRepeat(RepeatKind.one);
        await h.settle();
        final old = h.currentId;

        h.resolver.broken = true;
        switch (move) {
          case 'Next':
            await h.engine.skipNext();
          case 'a row of the queue':
            await h.engine.jumpToQueueIndex(2);
          default:
            await h.engine.skipPrevious();
        }
        await h.settle();

        final shown = h.currentId;
        expect(shown, isNot(old));
        expect(h.backend.state.playing, isFalse,
            reason: 'the old song must not sound under the new name');
        expect(h.backend.sources, isEmpty);
        expect(h.notices.last.isError, isTrue);

        h.resolver.broken = false;
        final loads = h.backend.setSourcesCount;
        await h.engine.play();
        await h.settle();
        expect(h.backend.setSourcesCount, loads + 1,
            reason: 'Play loads the song shown, not the old audio');
        expect(h.engine.snapshot.track?.id, shown);
        expect(h.backend.currentUid,
            h.engine.queue.items.firstWhere((i) => i.id == shown).uid);
        expect(h.backend.state.playing, isTrue);
        await h.dispose();
      });
    }
  });

  group('persistence', () {
    test('queue and position are saved and restored paused', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks,
          startIndex: 2, sourceName: 'Album', sourceId: 'album:1');
      h.backend.emitPosition(const Duration(seconds: 42));
      await h.engine.pause();
      await h.settle();
      expect(store.value, isNotNull);
      expect(store.value!.positionMs, 42000);

      final h2 = await Harness.start(store: store, library: {
        for (final t in h.tracks) t.id: t,
      });
      await h2.engine.restore();
      expect(h2.currentId, 't3');
      expect(h2.engine.snapshot.isPlaying, isFalse);
      expect(h2.engine.snapshot.sourceName, 'Album');
      expect(h2.engine.snapshot.position, const Duration(seconds: 42));
      expect(h2.backend.sources, isEmpty, reason: 'nothing loaded yet');

      await h2.engine.play();
      expect(h2.window, ['t3', 't4']);
      expect(h2.backend.position, const Duration(seconds: 42));
      expect(h2.backend.state.playing, isTrue);
      await h.dispose();
      await h2.dispose();
    });

    // P1-11 / J-08: the app can be killed at any moment (the system, a swipe
    // from the recent apps) and gives no warning. Where the person was must
    // come back, to within 2 s. Found 6 Nov 2026: a seek to 2:28, then a kill 2 s
    // later, brought the song back at 4:01 (a seek was never saved, and the
    // position only every 15 s).
    test('P1-11: a seek is saved at once, not at the next tick', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 0);
      h.backend.emitPosition(const Duration(minutes: 4, seconds: 1));
      await h.settle();
      final snapshotsBefore = store.saves;

      await h.engine.seek(const Duration(minutes: 2, seconds: 28));
      await h.settle(); // no time passes: no tick, no debounce

      expect(store.progress?.itemId, 't1');
      expect(store.progress?.positionMs, 148000);
      expect(store.saves, snapshotsBefore,
          reason: 'a seek writes the small progress record, not the queue');
      await h.dispose();
    });

    test(
        'P1-11: while a song plays its position is written every persistEvery, and only the position',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 0);
      await h.settle();
      final snapshots = store.saves;
      final progress = store.progressSaves;

      for (var second = 2; second <= 20; second += 2) {
        h.clock.advance(const Duration(seconds: 2));
        h.backend.emitPosition(Duration(seconds: second));
        await h.settle();
      }

      expect(store.progressSaves - progress, greaterThanOrEqualTo(9),
          reason: 'twenty seconds of play, one write every 2 s');
      expect(store.progress?.positionMs, 20000);
      expect(store.saves, snapshots,
          reason: 'the whole queue is not rewritten every 2 s');
      await h.dispose();
    });

    test('P1-11: a kill one second after the last write comes back within 2 s',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      for (var second = 60; second <= 64; second += 2) {
        h.clock.advance(const Duration(seconds: 2));
        h.backend.emitPosition(Duration(seconds: second));
        await h.settle();
      }
      // 1 s later the app is killed: nothing more is written.
      h.backend.emitPosition(const Duration(seconds: 65));

      final h2 = await Harness.start(store: store, library: {
        for (final t in h.tracks) t.id: t,
      });
      await h2.engine.restore();

      expect(h2.currentId, 't2');
      final restored = h2.engine.snapshot.position.inMilliseconds;
      expect((65000 - restored).abs(), lessThanOrEqualTo(2000));
      await h.dispose();
      await h2.dispose();
    });

    test('P1-11: the progress of the current song beats the snapshot position',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 2);
      await h.engine.pause();
      await h.settle();
      expect(store.value, isNotNull);
      store.progress = const PlaybackProgress(itemId: 't3', positionMs: 25000);

      final h2 = await Harness.start(store: store, library: {
        for (final t in h.tracks) t.id: t,
      });
      await h2.engine.restore();

      expect(h2.currentId, 't3');
      expect(h2.engine.snapshot.position, const Duration(seconds: 25));
      await h.dispose();
      await h2.dispose();
    });

    test('P1-11: a progress for another song is ignored (the queue changed)',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.backend.emitPosition(const Duration(seconds: 42));
      await h.engine.pause();
      await h.settle();
      store.progress = const PlaybackProgress(itemId: 't5', positionMs: 5000);

      final h2 = await Harness.start(store: store, library: {
        for (final t in h.tracks) t.id: t,
      });
      await h2.engine.restore();

      expect(h2.currentId, 't3');
      expect(h2.engine.snapshot.position, const Duration(seconds: 42),
          reason: 'the snapshot position, not another song\'s progress');
      await h.dispose();
      await h2.dispose();
    });

    test('restore drops tracks that left the library', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.engine.pause();
      await h.settle();

      final survivors = {
        for (final t in h.tracks)
          if (t.id != 't2') t.id: t,
      };
      final h2 = await Harness.start(store: store, library: survivors);
      await h2.engine.restore();
      expect(h2.currentId, 't3', reason: 'next survivor');
      expect(h2.engine.queue.items.length, 4);
      await h.dispose();
      await h2.dispose();
    });

    test(
        'a seek past the end of what is loaded stops at its end (a 29 s file '
        'is never "at 2:51")', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.setDuration(const Duration(seconds: 29));

      await h.engine.seek(const Duration(seconds: 171));

      expect(h.backend.position, const Duration(seconds: 29));
      expect(h.backend.calls.where((c) => c.startsWith('seek(171')), isEmpty,
          reason:
              'the player must never be asked for a position it does not have');
      await h.dispose();
    });

    test('a seek inside what is loaded is passed on untouched', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.setDuration(const Duration(seconds: 29));

      await h.engine.seek(const Duration(seconds: 12));

      expect(h.backend.position, const Duration(seconds: 12));
      await h.dispose();
    });

    test('seeking before anything is loaded is remembered', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks);
      await h.engine.pause();
      await h.settle();

      final h2 = await Harness.start(store: store);
      await h2.engine.restore();
      await h2.engine.seek(const Duration(seconds: 90));
      await h2.engine.play();
      expect(h2.backend.position, const Duration(seconds: 90));
      await h.dispose();
      await h2.dispose();
    });
  });

  group('P2-08: a paused queue from another device', () {
    test('shows the saved song without audio, then plays from its position',
        () async {
      final h = await Harness.start();
      final item = QueueItem.fromTrack(h.tracks.first, uid: 99);

      await h.engine.restorePausedQueue(
        [item],
        currentIndex: 0,
        position: const Duration(seconds: 74),
        shuffle: false,
        repeat: RepeatKind.off,
        context: 'playlist:evening',
      );

      expect(h.currentId, 't1');
      expect(h.engine.snapshot.position, const Duration(seconds: 74));
      expect(h.backend.setSourcesCount, 0,
          reason: 'showing a remote resume must not resolve or download audio');
      expect(h.resolver.resolveCount, 0);
      expect(h.backend.state.playing, isFalse);

      await h.engine.play();

      expect(h.backend.setSourcesCount, 1);
      expect(h.resolver.resolveCount, 1);
      expect(h.backend.position, const Duration(seconds: 74));
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });
  });

  group(
      'Play on a waiting song that is not downloaded, without a connection (B-164)',
      () {
    Future<Harness> waiting() async {
      final h = await Harness.start();
      // As the app comes back after a restart: the song is shown, nothing is loaded.
      await h.engine.restorePausedQueue(
        [QueueItem.fromTrack(h.tracks.first, uid: 99)],
        currentIndex: 0,
        position: const Duration(seconds: 10),
        shuffle: false,
        repeat: RepeatKind.off,
        context: 'playlist:rock',
      );
      h.reachable = false; // flight mode
      h.resolver.serverAway =
          true; // the real resolver: no address of the server can prove itself
      return h;
    }

    test('says that the song is not downloaded, every time Play is pressed',
        () async {
      final h = await waiting();

      await h.engine.togglePlayPause();
      await h.settle();
      await h.engine.togglePlayPause();
      await h.settle();

      expect(h.notices.map((n) => n.message), [
        'Not downloaded. Connect to play it.',
        'Not downloaded. Connect to play it.'
      ]);
      expect(h.resolver.resolveCount, 0,
          reason:
              'with no network nothing waits for an address that cannot be made');
      expect(h.backend.state.playing, isFalse);
      expect(h.currentId, 't1', reason: 'nothing hops to another song');
      await h.dispose();
    });

    test(
        'and the song plays from where it stopped, by itself, once the connection is back',
        () async {
      final h = await waiting();
      await h.engine.togglePlayPause();
      await h.settle();

      h.reachable = true;
      h.resolver.serverAway = false;
      await h.engine.networkChanged(online: true);
      await h.settle();

      expect(h.backend.state.playing, isTrue);
      expect(h.backend.position, const Duration(seconds: 10));
      await h.dispose();
    });

    test(
        'with a network and a silent server it names the server, and a server that answers after all is used',
        () async {
      final h = await waiting();
      h.network = true;
      h.serverUp = false;

      await h.engine.togglePlayPause();
      await h.settle();

      expect(h.notices.map((n) => n.message),
          ["Not downloaded. Can't reach your server."]);
      expect(h.resolver.resolveCount, 0);

      h.serverUp = true;
      h.resolver.serverAway = false;
      h.clock.advance(const Duration(
          seconds:
              30)); // the engine asks again: a look that found nobody is not repeated for a few seconds
      await h.engine.togglePlayPause();
      await h.settle();

      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });
  });

  group('listening record', () {
    test('half the track is a play; "now playing" is sent once', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 110)); // > 100 s of 200 s
      h.backend.finishCurrent();
      await h.settle();

      expect(h.recorder.nowPlayingIds, ['t1']);
      expect(h.recorder.plays.single.id, 't1');
      expect(h.recorder.plays.single.listened.inSeconds, 110);
      await h.dispose();
    });

    test('repeat one counts every repeat as its own play, never twice',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.engine.setRepeat(RepeatKind.one);
      await h.settle();
      expect(h.backend.loopOne, isTrue);

      // Half of the 200 s song, then the platform player loops it itself
      // (no index change, no completed state).
      h.clock.advance(const Duration(seconds: 110));
      h.backend.emitPosition(const Duration(seconds: 180));
      h.backend.finishCurrent();
      // A second hearing, also more than half.
      h.clock.advance(const Duration(seconds: 110));
      h.backend.emitPosition(const Duration(seconds: 180));
      h.backend.finishCurrent();
      // Ten seconds into the third, the person skips: that one is no play.
      h.clock.advance(const Duration(seconds: 10));
      await h.engine.skipNext();
      await h.settle();

      expect(h.recorder.plays.map((p) => p.id), ['t1', 't1'],
          reason: 'one play per hearing, not one with both added together');
      expect(h.recorder.plays.map((p) => p.listened.inSeconds), [110, 110]);
      await h.dispose();
    });

    test('a seek back to the start is not a repeat (unknown length)', () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.backend.setDuration(null);
      await h.engine.playTracks([trackRow('t1', durationSec: null)]);
      h.engine.setRepeat(RepeatKind.one);
      await h.settle();
      expect(h.backend.loopOne, isTrue);

      h.clock.advance(const Duration(seconds: 40));
      h.backend.emitPosition(const Duration(seconds: 40));
      await h.engine.seek(Duration.zero);

      expect(h.recorder.plays, isEmpty,
          reason: 'a seek is not the song repeating: no hearing ends here');
      await h.dispose();
    });

    test('a seek to the start from near the end is not a repeat (known length)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      h.engine.setRepeat(RepeatKind.one);
      await h.settle();

      h.clock.advance(const Duration(seconds: 110));
      h.backend.emitPosition(const Duration(seconds: 179));
      await h.engine.seek(Duration.zero);

      expect(h.recorder.plays, isEmpty,
          reason: 'the person chose the start: the song did not loop');
      await h.dispose();
    });

    test('a Previous restart from 40 s is not a repeat either', () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.backend.setDuration(null);
      await h.engine.playTracks([trackRow('t1', durationSec: null)]);
      h.engine.setRepeat(RepeatKind.one);
      await h.settle();

      h.clock.advance(const Duration(seconds: 40));
      h.backend.emitPosition(const Duration(seconds: 40));
      await h.engine.skipPrevious(); // over the threshold: restart

      expect(h.recorder.plays, isEmpty,
          reason: 'a restart is not the song repeating');
      await h.dispose();
    });

    test(
        'a whole song played from the service stream is a play too, '
        'filed by what it is (it used to count for nothing)', () async {
      final h = await Harness.start();
      await h.engine.playStreamed([
        StreamedTrack(
          id: 'cat-9',
          title: 'Creep',
          uri: Uri.parse('http://svc/api/play/abc/audio'),
          artist: 'Radiohead',
          duration: const Duration(minutes: 4),
        ),
      ]);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));
      h.backend.finishCurrent();
      await h.settle();

      expect(h.recorder.plays.single.id, 'cat-9');
      expect(h.recorder.nowPlayingIds, isEmpty,
          reason: 'its id means nothing to the music server');
      await h.dispose();
    });

    test('skipping after a few seconds is not a play', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.clock.advance(const Duration(seconds: 12));
      await h.engine.skipNext();
      expect(h.recorder.plays, isEmpty);
      await h.dispose();
    });

    // B-165: a song loaded again in the middle started its listening time over, and one that failed half-way was moved past without being counted.
    test(
        'a song that waited for the connection keeps what was heard before it broke; the wait and the loading do not count',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.clock.advance(const Duration(seconds: 60));
      h.reachable = false;
      h.backend.failCurrent();
      await h.settle();
      expect(h.backend.state.playing, isFalse, reason: 'it waits');
      // Underground, but within the ten minutes after which nothing starts by
      // itself any more (PB-F7; past it the cap is tested in its own group).
      h.clock.advance(const Duration(minutes: 5));

      h.reachable = true;
      h.backend.setSourcesGate = Completer<void>();
      final resumed = h.engine.networkChanged(online: true);
      await h.settle();
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.loading));
      h.clock.advance(const Duration(seconds: 9)); // a slow load
      h.backend.setSourcesGate!.complete();
      h.backend.setSourcesGate = null;
      await resumed;
      await h.settle();
      h.clock.advance(const Duration(seconds: 50));
      await h.engine.skipNext();

      expect(h.recorder.plays.map((p) => (p.id, p.listened.inSeconds)),
          [('t1', 110)],
          reason: '60 s before and 50 s after, of a 200 s song');
      await h.dispose();
    });

    test(
        'a song that fails half-way, is tried again and fails for good is counted for what was heard',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.clock.advance(const Duration(seconds: 120));
      h.backend.failCurrent(); // tried once more, quietly
      await h.settle();
      expect(h.currentId, 't1');
      h.backend.failCurrent(); // and given up
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.recorder.plays.map((p) => (p.id, p.listened.inSeconds)),
          [('t1', 120)]);
      await h.dispose();
    });

    test(
        'the same when it was the last song: the player gives up and the listen is not lost',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      h.clock.advance(const Duration(seconds: 120));
      h.backend.failCurrent();
      await h.settle();
      h.backend.failCurrent();
      await h.settle();

      expect(h.recorder.plays.map((p) => (p.id, p.listened.inSeconds)),
          [('t1', 120)]);
      await h.dispose();
    });

    test('time spent buffering in the middle of a song is not listening',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.clock.advance(const Duration(seconds: 60));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.buffering));
      h.clock.advance(const Duration(minutes: 5));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 20));
      await h.engine.skipNext();

      expect(h.recorder.plays, isEmpty,
          reason: '80 s of a 200 s song, however long the line was gone');
      await h.dispose();
    });

    test('paused time does not count', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      h.clock.advance(const Duration(seconds: 20));
      await h.engine.pause();
      h.clock.advance(const Duration(minutes: 30)); // phone in a pocket
      await h.engine.play();
      h.clock.advance(const Duration(seconds: 20));
      await h.engine.skipNext();
      expect(h.recorder.plays, isEmpty, reason: '40 s of a 200 s track');
      await h.dispose();
    });

    // B-163: without a connection Next looks for a downloaded song first, so the queue had already moved when the listen was closed: the play was
    // lost, or given to the song that was only starting. Found by the update rehearsal of 4 Dec 2026.
    test('offline, Next counts the play for the song that was heard', () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't3']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));

      await h.engine.skipNext();
      await h.settle();

      expect(h.currentId, 't3');
      expect(h.recorder.plays.map((p) => p.id), ['t1']);
      expect(h.recorder.plays.single.listened.inSeconds, 150);
      await h.dispose();
    });

    test('offline, what was heard before Next is not added to the next song',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't2']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));
      await h.engine.skipNext();
      await h.settle();
      h.clock.advance(const Duration(seconds: 5));

      h.backend.finishCurrent();
      await h.settle();

      expect(h.recorder.plays.map((p) => p.id), ['t1'],
          reason: '5 s of t2 is not a play');
      await h.dispose();
    });

    // The same fault by another door: the entry that plays is removed from the queue, so the cursor is already on its neighbour.
    test('removing the song that plays counts the play for that song',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));

      await h.engine.removeFromQueue(0);
      await h.settle();

      expect(h.currentId, 't2');
      expect(h.recorder.plays.map((p) => p.id), ['t1']);
      await h.dispose();
    });

    test('jumping to another queue entry counts the play for the song heard',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));

      await h.engine.jumpToQueueIndex(2);
      await h.settle();

      expect(h.currentId, 't3');
      expect(h.recorder.plays.map((p) => p.id), ['t1']);
      await h.dispose();
    });

    // Where the queue is dropped, the listen is closed there and then: left open it would be written later, after a sign-out has taken the
    // server away.
    test('stopping and clearing the queue counts the song heard, right then',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));

      await h.engine.stopAndClear();
      await h.settle();

      expect(h.recorder.plays.map((p) => p.id), ['t1']);
      await h.dispose();
      expect(h.recorder.plays.length, 1, reason: 'and only once');
    });

    test(
        'a queue from another device that replaces the playing one counts the song heard, right then',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.clock.advance(const Duration(seconds: 150));

      await h.engine.restorePausedQueue(
        [QueueItem.fromTrack(h.tracks[2], uid: 99)],
        currentIndex: 0,
        position: Duration.zero,
        shuffle: false,
        repeat: RepeatKind.off,
      );
      await h.settle();

      expect(h.recorder.plays.map((p) => p.id), ['t1']);
      await h.dispose();
      expect(h.recorder.plays.length, 1, reason: 'and only once');
    });
  });

  group(
      'Next while the next song of an instant-play run is still being fetched',
      () {
    StreamedTrack streamed(String id) => StreamedTrack(
          id: id,
          title: 'Song $id',
          uri: Uri.parse('http://svc/api/play/$id/audio'),
          artist: 'Pause',
          duration: const Duration(minutes: 3),
        );

    // Found on the phone (J-05, 2026-10-17): the person tapped song 3 of an
    // EP and pressed Next ten seconds later; the next song was still being
    // fetched, so the engine took it for the end of the queue, paused and
    // rewound the music.
    test('the music keeps playing, and the song that arrives is started',
        () async {
      final h = await Harness.start();
      h.moreComing = true;
      await h.engine.playStreamed([streamed('a')]);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.backend.calls.clear();

      await h.engine.skipNext();

      expect(h.backend.calls, isNot(contains('pause')),
          reason: 'nothing to pause: the next song is on its way');
      expect(h.currentId, 'a');

      await h.engine.addStreamToQueue(streamed('b'));
      await h.settle();

      expect(h.currentId, 'b', reason: 'the Next that was asked for happens');
      await h.dispose();
    });

    test('with nothing more coming it is the end of the queue, as before',
        () async {
      final h = await Harness.start();
      h.moreComing = false;
      await h.engine.playStreamed([streamed('a')]);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      h.backend.calls.clear();

      await h.engine.skipNext();

      expect(h.backend.calls, contains('pause'));
      await h.dispose();
    });

    test('a song added later by the person does not start by itself', () async {
      final h = await Harness.start();
      h.moreComing = true;
      await h.engine.playStreamed([streamed('a')]);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      await h.engine.skipNext(); // waiting for the next song of the run
      h.moreComing = false; // the run ended without it (the song failed)

      await h.engine.addStreamToQueue(streamed('x'));
      await h.settle();

      expect(h.currentId, 'a');
      await h.dispose();
    });

    test('pausing cancels the wait', () async {
      final h = await Harness.start();
      h.moreComing = true;
      await h.engine.playStreamed([streamed('a')]);
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.ready));
      await h.engine.skipNext();
      await h.engine.pause();

      await h.engine.addStreamToQueue(streamed('b'));
      await h.settle();

      expect(h.currentId, 'a');
      await h.dispose();
    });
  });

  group('catalogue previews', () {
    List<StreamedTrack> streamedRun(int n) => [
          for (var i = 1; i <= n; i++)
            StreamedTrack(
              id: 'p$i',
              title: 'Sample $i',
              uri: Uri.parse('https://cdn/p$i.mp3'),
              artist: 'Artist',
              album: 'Album',
              imageUrl: 'https://cdn/cover.jpg',
              duration: const Duration(seconds: 30),
            ),
        ];

    test('a run of streamed songs plays in order from the chosen one',
        () async {
      final h = await Harness.start();
      await h.engine.playStreamed(streamedRun(4),
          startIndex: 1, sourceName: 'Album', sourceId: 'catalogue-album:9');

      expect(h.currentId, 'p2');
      expect(h.engine.snapshot.sourceName, 'Album');
      expect(h.engine.snapshot.queueLength, 4);
      expect(h.window, ['p2', 'p3']);
      expect(h.backend.sources.first.uri, Uri.parse('https://cdn/p2.mp3'));

      h.backend.finishCurrent();
      await h.settle();
      expect(h.currentId, 'p3');
      expect(h.window, ['p3', 'p4']);
      await h.dispose();
    });

    test('an out-of-range start index is clamped, an empty run is ignored',
        () async {
      final h = await Harness.start();
      await h.engine.playStreamed(streamedRun(3), startIndex: 99);
      expect(h.currentId, 'p3');

      await h.engine.playStreamed(const []);
      expect(h.currentId, 'p3', reason: 'nothing replaced the queue');
      await h.dispose();
    });

    test('playing one streamed song replaces the queue with that song',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.playStreamed([
        StreamedTrack(
          id: 'solo',
          title: 'Solo',
          uri: Uri.parse('https://cdn/solo.mp3'),
        ),
      ]);
      expect(h.currentId, 'solo');
      expect(h.engine.snapshot.queueLength, 1);
      expect(h.engine.snapshot.sourceId, 'stream:solo');
      await h.dispose();
    });

    test('a restart does not bring a streamed queue back', () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playStreamed(streamedRun(3));
      await h.engine.pause();
      await h.settle();

      final h2 = await Harness.start(store: store);
      await h2.engine.restore();
      expect(h2.engine.snapshot.track, isNull,
          reason: 'ids that are not in the library are dropped');
      await h.dispose();
      await h2.dispose();
    });
  });

  group('loudness', () {
    test('ReplayGain attenuates through the player volume', () async {
      final h = await Harness.start();
      h.replayGain = const ReplayGainSettings(mode: ReplayGainMode.track);
      h.tracks = [
        trackRow('t1', rgTrackGain: -6.0),
        trackRow('t2', rgTrackGain: -12.0),
      ];
      await h.engine.playTracks(h.tracks);
      expect(h.backend.volume, closeTo(0.501, 0.01));

      h.backend.finishCurrent();
      await h.settle();
      expect(h.backend.volume, closeTo(0.251, 0.01));
      await h.dispose();
    });

    test('a quiet track is boosted through the effects layer', () async {
      final h = await Harness.start();
      h.replayGain = const ReplayGainSettings(
          mode: ReplayGainMode.track,
          preampDb: 0,
          untaggedDb: 0,
          allowBoost: true);
      await h.engine
          .playTracks([trackRow('q', rgTrackGain: 4.0, rgTrackPeak: 0.3)]);
      expect(h.backend.volume, 1);
      expect(h.effects.boosts.last, closeTo(4.0, 1e-9));
      await h.dispose();
    });

    test(
        'by default levelling only turns loud songs down: a quiet one is not boosted',
        () async {
      final h = await Harness.start();
      h.replayGain = const ReplayGainSettings(mode: ReplayGainMode.track);
      await h.engine
          .playTracks([trackRow('q', rgTrackGain: 4.0, rgTrackPeak: 0.3)]);
      expect(h.backend.volume, 1);
      expect(h.effects.boosts.last, 0,
          reason: 'the volume buttons are the only way to louder');
      await h.dispose();
    });

    test(
        'with levelling off the player volume is exactly 1 through play, next, previous, seek, pause and a failing song',
        () async {
      final h = await Harness.start();
      h.tracks = [
        trackRow('t1', rgTrackGain: -9),
        trackRow('t2', rgTrackGain: -14),
        trackRow('t3'),
      ];
      await h.engine.playTracks(h.tracks);
      expect(h.backend.volume, 1);
      await h.engine.skipNext();
      expect(h.backend.volume, 1);
      await h.engine.skipPrevious();
      expect(h.backend.volume, 1);
      await h.engine.seek(const Duration(seconds: 30));
      expect(h.backend.volume, 1);
      await h.engine.pause();
      expect(h.backend.volume, 1);
      await h.engine.play();
      h.backend.failCurrent();
      await h.settle();
      expect(h.backend.volume, 1);
      expect(h.effects.boosts.every((b) => b == 0), isTrue);
      await h.dispose();
    });

    test(
        'the volume a song was levelled to comes back after the sleep timer faded it',
        () async {
      final h = await Harness.start();
      h.replayGain = const ReplayGainSettings(mode: ReplayGainMode.track);
      await h.engine.playTracks([
        trackRow('t1', rgTrackGain: -6.0),
        trackRow('t2', rgTrackGain: -6.0)
      ]);
      final levelled = h.backend.volume;
      expect(levelled, closeTo(0.501, 0.01));
      await h.engine.setSleepTimer(const Duration(seconds: 12));
      final ticker = h.timers.last;
      for (var i = 0; i < 6; i++) {
        ticker.fire();
      }
      expect(h.backend.volume, lessThan(levelled), reason: 'fading');
      await h.engine.setSleepTimer(null);
      expect(h.backend.volume, closeTo(levelled, 1e-9),
          reason: 'back to the levelled volume, not 1 and not the faded one');
      await h.dispose();
    });

    test('off leaves volume at unity', () async {
      final h = await Harness.start();
      await h.engine
          .playTracks([trackRow('t1', rgTrackGain: -9)]); // ReplayGainMode.off
      expect(h.backend.volume, 1);
      await h.dispose();
    });
  });

  group('sleep timer', () {
    test('counts down, fades, then pauses', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.setSleepTimer(const Duration(seconds: 12));
      expect(h.engine.sleepTimer.mode, SleepTimerMode.countdown);
      final ticker = h.timers.last;

      for (var i = 0; i < 5; i++) {
        ticker.fire(); // 11 .. 7 s
      }
      expect(h.engine.sleepTimer.remaining, const Duration(seconds: 7));
      expect(h.backend.volume, lessThan(1), reason: 'fading in last 10 s');
      expect(h.backend.state.playing, isTrue);

      for (var i = 0; i < 7; i++) {
        ticker.fire();
      }
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.backend.volume, 1, reason: 'volume restored for next time');
      expect(h.engine.sleepTimer.mode, SleepTimerMode.off);
      await h.dispose();
    });

    test('cancelling restores volume and mode', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.setSleepTimer(const Duration(seconds: 8));
      h.timers.last.fire();
      await h.engine.setSleepTimer(null);
      expect(h.engine.sleepTimer.mode, SleepTimerMode.off);
      expect(h.backend.volume, 1);
      expect(h.timers.last.cancelled, isTrue);
      await h.dispose();
    });

    test('end of track: no next source, pauses on completion, cursor advances',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.setSleepAtEndOfTrack(true);
      expect(h.window, ['t1'], reason: 'never reaches the next track');

      h.backend.finishCurrent();
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.currentId, 't2', reason: 'ready to continue tomorrow');
      expect(h.engine.sleepTimer.mode, SleepTimerMode.off);
      await h.dispose();
    });
  });

  group('regressions', () {
    test('a "completed" event with nothing loaded never starts playback',
        () async {
      // Seen on device: warming up the platform player with an empty
      // playlist reports "completed", and the engine (with a restored
      // queue) advanced and began playing on its own.
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.engine.pause();
      await h.settle();

      final h2 = await Harness.start(store: store);
      await h2.engine.restore();
      h2.backend.emitState(const BackendState(
          playing: false, processing: BackendProcessing.completed));
      await h2.settle();

      expect(h2.currentId, 't2', reason: 'cursor did not move');
      expect(h2.backend.state.playing, isFalse);
      expect(h2.backend.sources, isEmpty);
      await h.dispose();
      await h2.dispose();
    });

    test(
        'the platform player announcing "item 0" after a restore does not skip a track',
        () async {
      // Seen on the device (J-11): after the app was killed, the queue came back one track further than it was, and the
      // old position was then applied to the wrong song. Nothing of ours is loaded at that moment, so an index event
      // can only be the player's own start-up - never a gapless advance.
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      h.backend.emitPosition(const Duration(seconds: 93));
      await h.engine.pause();
      await h.settle();

      final h2 = await Harness.start(store: store, library: {
        for (final t in h.tracks) t.id: t,
      });
      await h2.engine.restore();
      h2.backend.emitIndex(0);
      await h2.settle();

      expect(h2.currentId, 't2', reason: 'the cursor did not move');
      expect(h2.engine.snapshot.position, const Duration(seconds: 93));

      await h2.engine.play();
      expect(h2.currentId, 't2');
      expect(h2.window, ['t2', 't3']);
      expect(h2.backend.position, const Duration(seconds: 93),
          reason: 'the saved position belongs to this song');
      await h.dispose();
      await h2.dispose();
    });

    test('pausing a finished player does not advance twice', () async {
      final h = await Harness.start(tracks: 3);
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.backend.finishCurrent(); // last track ends: queue over
      await h.settle();
      await h.engine.pause();
      await h.engine.pause();
      await h.settle();
      expect(h.currentId, 't3');
      await h.dispose();
    });
  });

  group('misc', () {
    test('speed is clamped and forwarded', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.setSpeed(5);
      expect(h.engine.speed, 2.0);
      expect(h.backend.speed, 2.0);
      await h.dispose();
    });

    test('toggle play/pause maps to the backend', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.togglePlayPause();
      expect(h.backend.state.playing, isFalse);
      await h.engine.togglePlayPause();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('snapshots only fire on real changes, not on position ticks',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.settle();
      var count = 0;
      final sub = h.engine.snapshots.listen((_) => count++);
      for (var i = 0; i < 50; i++) {
        h.backend.emitPosition(Duration(seconds: i));
      }
      await h.settle();
      expect(count, 0);
      await sub.cancel();
      await h.dispose();
    });

    test('the queue stream publishes order and cursor', () async {
      final h = await Harness.start();
      final seen = <QueueSnapshot>[];
      h.engine.queueStream.listen(seen.add);
      await h.engine.playTracks(h.tracks, startIndex: 1);
      await h.settle();
      expect(seen.last.currentIndex, 1);
      expect(seen.last.items.length, 5);
      expect(seen.last.upNext.length, 3);
      await h.dispose();
    });
  });

  // docs/23, B8: every command used to wait in one queue, so on a slow link the
  // lock-screen pause did nothing until the load finished or timed out.
  group('a slow load', () {
    Future<void> untilLoading(Harness h) async {
      final deadline = DateTime.now().add(const Duration(seconds: 5));
      while (!h.backend.calls.any((c) => c.startsWith('setSources'))) {
        if (DateTime.now().isAfter(deadline)) fail('the load never started');
        await Future<void>.delayed(const Duration(milliseconds: 5));
      }
    }

    test('pause returns at once and the song never starts', () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await untilLoading(h);

      await h.engine.pause().timeout(const Duration(seconds: 1),
          onTimeout: () => fail('pause waited behind the load'));
      h.backend.setSourcesGate!.complete();
      await started;

      expect(h.backend.state.playing, isFalse,
          reason: 'the person paused while it was still loading');
      await h.dispose();
    });

    test('play after that pause plays', () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await untilLoading(h);
      await h.engine.pause();
      h.backend.setSourcesGate!.complete();
      await started;

      await h.engine.play();

      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('the play/pause button pauses a load, it does not queue another play',
        () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await untilLoading(h);

      await h.engine.togglePlayPause().timeout(const Duration(seconds: 1),
          onTimeout: () => fail('toggle waited behind the load'));
      h.backend.setSourcesGate!.complete();
      await started;

      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });

    test('a song tapped before the pause does not start either', () async {
      // Tap A (loading), tap B (waiting its turn), press pause: B must not play.
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final a = h.engine.playTracks(h.tracks.sublist(0, 2));
      await untilLoading(h);
      final b = h.engine.playTracks(h.tracks.sublist(2, 4));

      await h.engine.pause();
      h.backend.setSourcesGate!.complete();
      await Future.wait([a, b]);

      expect(h.backend.state.playing, isFalse);
      expect(h.currentId, 't3', reason: 'B is the current song, just paused');
      await h.dispose();
    });

    test('a song tapped after the pause plays', () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final a = h.engine.playTracks(h.tracks.sublist(0, 2));
      await untilLoading(h);
      await h.engine.pause();
      final b = h.engine.playTracks(h.tracks.sublist(2, 4));

      h.backend.setSourcesGate!.complete();
      await Future.wait([a, b]);

      expect(h.backend.state.playing, isTrue);
      expect(h.currentId, 't3');
      await h.dispose();
    });

    test('queue edits still wait their turn behind the load', () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await untilLoading(h);
      final skipped = h.engine.skipNext();

      h.backend.setSourcesGate!.complete();
      await Future.wait([started, skipped]);

      expect(h.currentId, 't2', reason: 'ordered commands keep their order');
      await h.dispose();
    });
  });

  // docs/23, B11: unchecked casts on the saved queue threw inside the command
  // queue, which failed the whole engine provider: no playback at every launch.
  group('a load that never ends, and no connection (E1, E2)', () {
    test('a load that never finishes gives up, says so, and the next tap works',
        () async {
      // The network went away in the middle of a load: it neither finishes nor fails.
      final h =
          await Harness.start(loadTimeout: const Duration(milliseconds: 80));
      h.backend.setSourcesGate = Completer<void>();

      await h.engine.playTracks(h.tracks.sublist(0, 2)).timeout(
          const Duration(seconds: 2),
          onTimeout: () => fail('the stuck load held the engine for good'));
      expect(h.notices.any((n) => n.isError), isTrue,
          reason: 'the person is told');
      expect(h.backend.state.playing, isFalse);

      h.backend.setSourcesGate = null; // the network is back
      await h.engine.playTracks(h.tracks.sublist(2, 4));

      expect(h.currentId, 't3');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('a newer tap does not wait for a load that is stuck: the latest wins',
        () async {
      // The limit is far away on purpose: only the newer tap can end the stuck load in time.
      final h = await Harness.start(loadTimeout: const Duration(seconds: 60));
      h.backend.setSourcesGate = Completer<void>();
      final first = h.engine.playTracks(h.tracks.sublist(0, 2));
      await h.settle();

      h.backend.setSourcesGate = null; // the network is back for the next load
      await h.engine.playTracks(h.tracks.sublist(2, 4)).timeout(
          const Duration(seconds: 2),
          onTimeout: () => fail('the new tap waited behind the stuck load'));
      await first;

      expect(h.currentId, 't3');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('after a load gave up, Play tries again', () async {
      final h =
          await Harness.start(loadTimeout: const Duration(milliseconds: 80));
      h.backend.setSourcesGate = Completer<void>();
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.backend.setSourcesGate = null;

      await h.engine.play();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.setSourcesCount, 2);
      await h.dispose();
    });

    test(
        'offline, a tap on a song that is not downloaded says so and changes nothing (Q30, D-42)',
        () async {
      final h = await Harness.start();
      h.reachable = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.backend.setSourcesCount, 0,
          reason: 'it cannot play: do not try');
      expect(h.currentId, isNull,
          reason: 'a song that cannot play does not take the queue over, and '
              'nothing hops to the next one');
      expect(h.backend.state.playing, isFalse);
      expect(h.notices, hasLength(1));
      expect(h.notices.single.message, 'Not downloaded. Connect to play it.');
      await h.dispose();
    });

    test(
        'the server was found out of reach and is back: a tap on a song that is not downloaded asks it once and plays (the refusal does not outlive the outage)',
        () async {
      final h = await Harness.start();
      h.reachable = false;
      h.network = true;
      h.serverUp = true;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.serverAsked, 1);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test(
        'the server is still out of reach: the tap is refused, and taps in the same few seconds do not each ask it again',
        () async {
      final h = await Harness.start();
      h.reachable = false;
      h.network = true;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      await h.engine.playTracks(h.tracks.sublist(1, 3));

      expect(h.backend.setSourcesCount, 0);
      expect(
          h.notices.first.message, "Not downloaded. Can't reach your server.",
          reason:
              'the phone has a network: "Connect" would send a connected person looking for a connection');
      expect(h.serverAsked, 1);
      await h.dispose();
    });

    test(
        "a network with no internet (4G, no data) says the same as the strip: Connect to play it, not 'Can't reach your server' (31 Oct, D-45 amended)",
        () async {
      final h = await Harness.start();
      h.reachable = false;
      h.network = true;
      h.internetFound = false;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.backend.setSourcesCount, 0);
      expect(h.notices.first.message, 'Not downloaded. Connect to play it.');
      await h.dispose();
    });

    test(
        'offline, Play on a list whose first song is not downloaded starts at the first one that is (field test 2026-10-31: one missing song and nothing played)',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t2', 't3']);
      h.reachable = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3), skipUnavailable: true);

      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isTrue);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test(
        'offline, Shuffle on a partly downloaded list only ever starts on a downloaded song',
        () async {
      for (var round = 0; round < 6; round++) {
        final h = await Harness.start();
        h.resolver.local.addAll(['t2', 't3']);
        h.reachable = false;

        await h.engine.playTracks(h.tracks.sublist(0, 3),
            shuffle: true, skipUnavailable: true);

        expect(['t2', 't3'], contains(h.currentId));
        await h.dispose();
      }
    });

    test(
        'offline, Play on a list with nothing downloaded says so and changes nothing',
        () async {
      final h = await Harness.start();
      h.reachable = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3), skipUnavailable: true);

      expect(h.currentId, isNull);
      expect(h.notices.map((n) => n.message),
          ['Not downloaded. Connect to play it.']);
      await h.dispose();
    });

    test(
        'offline, A ends and the song behind it is not downloaded: the next downloaded one plays and is the one that is shown',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't3']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      expect(h.currentId, 't1');

      h.backend.finishCurrent();
      await pumpEventQueue();

      expect(h.currentId, 't3', reason: 't2 is not on the phone');
      expect(h.backend.state.playing, isTrue);
      expect(h.engine.snapshot.track?.id, 't3',
          reason: 'what is shown is what plays');
      await h.dispose();
    });

    test(
        'offline, that tap leaves the downloaded song that is playing playing, and the queue as it was (Q30, D-42)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      final loads = h.backend.setSourcesCount;
      h.notices.clear();

      await h.engine
          .playTracks(h.tracks.sublist(1, 3)); // t2 is not on the phone

      expect(h.currentId, 't1', reason: 'what was playing is still current');
      expect(h.backend.state.playing, isTrue,
          reason: 'and the music did not stop for a song that cannot play');
      expect(h.backend.setSourcesCount, loads, reason: 'nothing was loaded');
      expect(h.notices.map((n) => n.message),
          ['Not downloaded. Connect to play it.']);
      await h.dispose();
    });

    test(
        'and nothing starts by itself when the network returns, whether or not something was playing (Q30, D-42)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.engine.playTracks(h.tracks.sublist(1, 3)); // refused
      final loads = h.backend.setSourcesCount;

      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, loads,
          reason: 'the refused song was never asked for again');

      final alone = await Harness.start();
      alone.reachable = false;
      await alone.engine.playTracks(alone.tracks.sublist(0, 3)); // refused
      alone.reachable = true;
      await alone.engine.networkChanged(online: true);
      await alone.settle();
      expect(alone.currentId, isNull);
      expect(alone.backend.setSourcesCount, 0);
      expect(alone.backend.state.playing, isFalse);
      await h.dispose();
      await alone.dispose();
    });

    test('offline, a downloaded song plays', () async {
      final h = await Harness.start();
      h.reachable = false;
      h.resolver.local.add('t1');

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test(
        'offline, a queue row that is not downloaded changes nothing, and nothing starts later (Q30, D-42, PB-F5)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      final loads = h.backend.setSourcesCount;
      h.notices.clear();

      await h.engine.jumpToQueueIndex(2); // t3 is not on the phone

      expect(h.currentId, 't1', reason: 'what was playing is still current');
      expect(h.engine.debugQueue.current?.id, 't1',
          reason: 'the queue did not move');
      expect(h.backend.state.playing, isTrue,
          reason: 'the music did not stop for a song that cannot play');
      expect(h.backend.setSourcesCount, loads, reason: 'nothing was loaded');
      expect(h.notices.map((n) => n.message),
          ['Not downloaded. Connect to play it.']);

      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, loads,
          reason: 'the row was never waited for, so nothing starts by itself');
      await h.dispose();
    });

    test(
        'offline, Previous to a song that is not downloaded changes nothing (Q30, D-42)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t2');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 2), startIndex: 1);
      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isTrue);
      final loads = h.backend.setSourcesCount;
      h.notices.clear();

      await h.engine
          .skipPrevious(); // under the restart threshold: t1 is not on the phone

      expect(h.currentId, 't2');
      expect(h.engine.debugQueue.current?.id, 't2');
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.setSourcesCount, loads);
      expect(h.notices.map((n) => n.message),
          ['The previous songs are not downloaded. Connect to play them.']);
      await h.dispose();
    });

    test('Previous never lands on the song already playing (repeat all wrap)',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      expect(h.currentId, 't1');
      h.backend.emitPosition(const Duration(seconds: 2));
      h.engine.setRepeat(RepeatKind.all);
      await h.settle();
      final loads = h.backend.setSourcesCount;
      h.notices.clear();

      await h.engine.skipPrevious();

      expect(h.currentId, 't1');
      expect(h.backend.setSourcesCount, loads,
          reason: 'nothing was loaded again');
      expect(h.notices.map((n) => n.message),
          ['The previous songs are not downloaded. Connect to play them.']);
      await h.dispose();
    });

    test(
        'Previous with repeat all does not credit the hearing of the song it reloads',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      h.engine.setRepeat(RepeatKind.all);
      await h.settle();
      h.clock.advance(const Duration(seconds: 150));
      await h.engine.seek(const Duration(seconds: 1)); // back near the start
      expect(h.recorder.plays, isEmpty);

      await h.engine.skipPrevious(); // wraps: t2 cannot play, so t1 again

      expect(h.recorder.plays, isEmpty,
          reason: 'the song that plays was not left: its hearing is not over');
      await h.dispose();
    });

    test(
        'offline, removing the playing song plays the next downloaded one, or waits for nothing (Q30, D-42)',
        () async {
      final h = await Harness.start(tracks: 4);
      h.resolver.local.addAll(['t1', 't3']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 4));
      expect(h.currentId, 't1');

      await h.engine.removeFromQueue(0); // t2 is not on the phone, t3 is

      expect(h.currentId, 't3',
          reason: 'the next downloaded song plays, as Next would');
      expect(h.backend.state.playing, isTrue);

      final loads = h.backend.setSourcesCount;
      h.notices.clear();
      await h.engine
          .removeFromQueue(1); // t3 plays; behind it t4 is not on the phone

      expect(h.currentId, 't4',
          reason: 'the removed song is gone and the queue names the next');
      expect(h.backend.state.playing, isFalse);
      expect(h.backend.setSourcesCount, loads, reason: 'nothing was loaded');
      expect(h.notices.map((n) => n.message),
          ['Not downloaded. Connect to play it.']);

      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.currentId, 't4');
      expect(h.backend.setSourcesCount, loads,
          reason: 'nothing starts by itself when the network returns');
      await h.dispose();
    });

    // N-19 (owner, 13 Nov 2026: "with no network, pausing a song that is already downloaded shows a no connection error"; 15 Nov: "it still shows the
    // bar in yellow when i pause"). NOT reproduced on build 156 on the A35 (Wi-Fi and data off, a downloaded song, pause: nothing at 1, 3 or 8 s; the
    // bar the owner saw was the cover's tint). These tests PIN it: they pass on the code that was there, and a pause that starts talking about the
    // connection turns them red. Nothing about a file on the phone needs the network, and a pause is the person's own act.
    group('N-19: pausing a downloaded song says nothing about the connection',
        () {
      test('with no network', () async {
        final h = await Harness.start();
        h.resolver.local.add('t1');
        await h.engine.playTracks(h.tracks.sublist(0, 3));
        h.reachable = false;
        h.notices.clear();

        await h.engine.pause();

        expect(h.backend.state.playing, isFalse);
        expect(h.currentId, 't1', reason: 'the same song, paused');
        expect(h.notices, isEmpty);

        await h.engine.play();

        expect(h.backend.state.playing, isTrue,
            reason: 'and it plays again, still offline');
        expect(h.notices, isEmpty);
        await h.dispose();
      });

      test('with a network and a server that does not answer', () async {
        final h = await Harness.start();
        h.resolver.local.add('t1');
        await h.engine.playTracks(h.tracks.sublist(0, 3));
        h.resolver.serverAway = true;
        h.notices.clear();

        await h.engine.pause();
        await h.engine.play();

        expect(h.backend.state.playing, isTrue);
        expect(h.notices, isEmpty);
        await h.dispose();
      });

      test('when the song behind it is not downloaded and the network goes',
          () async {
        final h = await Harness.start();
        h.resolver.local.add('t1');
        await h.engine.playTracks(h.tracks.sublist(0, 3));
        h.reachable = false;
        await h.engine.networkChanged(online: false);
        h.notices.clear();

        await h.engine.pause();

        expect(h.currentId, 't1');
        expect(h.notices, isEmpty);
        await h.dispose();
      });
    });

    test(
        'offline, the next song to play is not preloaded when it is not downloaded',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't3']);
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      expect(h.window, ['t1', 't2'], reason: 'online it is preloaded as usual');

      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.window, ['t1'],
          reason: 'offline t2 cannot play, so it is not queued behind t1');
      await h.dispose();
    });

    // N-20 (owner, 13 Nov 2026: a downloaded song "has a delay" offline). Measured on the A35 (Wi-Fi on, the server not answering, the song a
    // file on the phone): the tap took 2.0 to 2.4 s to start on 3 taps in 5 and ~110 ms on the others (a look that found nobody is
    // remembered for 5 s). The engine asked the server whether it could be reached BEFORE asking whether the song is a file on the phone,
    // and a file needs nobody. These tests make the look hang for ever: a downloaded song must start without it.
    test(
        'a tap on a downloaded song starts at once when the phone has a network and the server does not answer (N-20)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = false;
      h.serverGate = Completer<void>();
      h.resolver.local.add('t1');

      await h.engine
          .playTracks(h.tracks.sublist(0, 3))
          .timeout(const Duration(seconds: 2));

      expect(h.serverAsked, 0,
          reason: 'a file on the phone needs nobody: the server is not asked');
      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.notices, isEmpty);
      h.serverGate!.complete();
      await h.dispose();
    });

    test(
        'Next onto a downloaded song starts at once when the phone has a network and the server does not answer (N-20)',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't2']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.network = true;
      h.serverUp = false;
      h.serverGate = Completer<void>();

      await h.engine.skipNext().timeout(const Duration(seconds: 2));

      expect(h.serverAsked, 0);
      expect(h.currentId, 't2');
      expect(h.backend.state.playing, isTrue);
      h.serverGate!.complete();
      await h.dispose();
    });

    test(
        'a tap on a song that is not downloaded still asks the server once, and says so when it does not answer (N-20 keeps the look where it is needed)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.serverAsked, 1);
      expect(h.notices, hasLength(1));
      expect(h.backend.setSourcesCount, 0);
      expect(h.resolver.resolveCount, 0,
          reason:
              'no address is made for a song that will not play (the real resolver would wait for the session and ask the server)');
      await h.dispose();
    });

    // The same window, from the person's side (docs/23, B8): a pause pressed while the engine is still looking at the server must beat the
    // load that follows it, whatever the look finds.
    test(
        'a pause pressed while the look at the server is still running keeps the song from starting (B8, N-20)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = true;
      h.serverGate = Completer<void>();

      final play = h.engine.playTracks(h.tracks.sublist(0, 3));
      await Future<void>.delayed(const Duration(milliseconds: 50));
      expect(h.serverAsked, 1, reason: 'the look is running');
      await h.engine.pause();
      h.serverGate!.complete();
      await play.timeout(const Duration(seconds: 2));

      expect(h.backend.state.playing, isFalse,
          reason: 'the person paused after the tap: nothing may start');
      await h.dispose();
    });

    // N-19, the lost pause (A35, 13 Nov 2026, four tries in four): a pause pressed 0.3 to 1 s after tapping a song, while the engine was still
    // looking at the server, left the song PLAYING. The mini-player draws its button from the backend's state and shows a spinner only while
    // the backend loads; during the look the backend had not begun, so the button said Play, and the press (and a headset's or the lock
    // screen's play/pause toggle) asked for play. A tap on a song is "about to play" from the moment it is made.
    test(
        'from the tap on a song the player says it is loading, also while the look at the server is still running (N-19)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = true;
      h.serverGate = Completer<void>();

      final play = h.engine.playTracks(h.tracks.sublist(0, 3));
      await Future<void>.delayed(const Duration(milliseconds: 50));
      expect(h.serverAsked, 1, reason: 'the look is running');
      expect(h.engine.snapshot.isLoading, isTrue,
          reason:
              'the button must not offer Play for a song that was just tapped');
      h.serverGate!.complete();
      await play.timeout(const Duration(seconds: 2));

      expect(h.engine.snapshot.isLoading, isFalse);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'a play/pause toggle while the look at the server is still running pauses: nothing starts (N-19)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = true;
      h.serverGate = Completer<void>();

      final play = h.engine.playTracks(h.tracks.sublist(0, 3));
      await Future<void>.delayed(const Duration(milliseconds: 50));
      await h.engine.togglePlayPause();
      h.serverGate!.complete();
      await play.timeout(const Duration(seconds: 2));

      expect(h.backend.state.playing, isFalse,
          reason: 'the person pressed pause for the song they had just tapped');
      expect(h.engine.snapshot.isLoading, isFalse);
      await h.dispose();
    });

    test(
        'a tap that is refused (not downloaded, no server) is not left looking like a load (N-19)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.engine.snapshot.isLoading, isFalse);
      expect(h.notices, hasLength(1));
      await h.dispose();
    });

    test(
        'Play on a list whose first song is downloaded starts at once when the phone has a network and the server does not answer (N-20)',
        () async {
      final h = await Harness.start();
      h.network = true;
      h.reachable = false;
      h.serverUp = false;
      h.serverGate = Completer<void>();
      h.resolver.local.add('t1');

      await h.engine
          .playTracks(h.tracks.sublist(0, 3), skipUnavailable: true)
          .timeout(const Duration(seconds: 2));

      expect(h.serverAsked, 0);
      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      h.serverGate!.complete();
      await h.dispose();
    });

    test('offline, Next skips songs that are not downloaded', () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't3']);
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));

      await h.engine.skipNext();

      expect(h.currentId, 't3');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'offline, when no later song is downloaded Next says so and keeps playing nothing new',
        () async {
      final h = await Harness.start();
      h.resolver.local.add('t1');
      h.reachable = false;
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.notices.clear();

      await h.engine.skipNext();

      expect(h.currentId, isNot('t2'),
          reason: 'never moves onto a song that cannot play');
      expect(h.notices, hasLength(1));
      await h.dispose();
    });

    test('a song that failed while the network is down is not skipped',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.reachable = false; // the network goes away while the song streams

      h.backend.failCurrent();
      await h.settle();
      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't1',
          reason: 'it is waiting for the network, not broken');
      expect(h.notices.where((n) => n.isError).length, lessThanOrEqualTo(1));
      await h.dispose();
    });

    test(
        'when the network returns, a song that lost it in the middle of playing carries on by itself',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.reachable = false; // the network goes away while the song streams
      h.backend.failCurrent();
      await h.settle();
      final loads = h.backend.setSourcesCount;
      expect(h.backend.state.playing, isFalse);

      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.setSourcesCount, loads + 1);
      await h.dispose();
    });

    test(
        'the network returning does not restart what the person paused meanwhile',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.reachable = false; // the network goes away while the song streams
      h.backend.failCurrent();
      await h.settle();
      final loads = h.backend.setSourcesCount;
      await h.engine.pause(); // "stop the music": the person changed their mind

      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await h.settle();

      expect(h.backend.state.playing, isFalse);
      expect(h.backend.setSourcesCount, loads);
      await h.dispose();
    });

    // ------------------------------------------------ the server does not answer (docs/33 G-1)

    test(
        'PB-F7: a song that fails while the server does not answer is waited for and never hopped over',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.serverUp = false; // the phone has a network, the server has gone

      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't1', reason: 'the song is not broken');
      expect(h.backend.state.playing, isFalse);
      expect(h.notices.where((n) => n.isError), isEmpty,
          reason: 'no "Could not play" notice for a server that is away');
      expect(h.notices.last.message, 'Waiting for your server.');
      expect(h.serverAsked, greaterThan(0),
          reason: 'one fresh look at the server before judging the song');
      await h.dispose();
    });

    test(
        'PB-F8: when the server answers again the song carries on from where it stopped, by itself',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 42));
      h.serverUp = false;
      h.backend.failCurrent();
      await h.settle();
      final loadsWhileWaiting = h.backend.setSourcesCount;

      await Future<void>.delayed(const Duration(milliseconds: 60));
      expect(h.backend.setSourcesCount, loadsWhileWaiting,
          reason: 'nothing is loaded while the server is away');
      expect(h.serverAsked, greaterThan(2),
          reason: 'it keeps asking, by itself');

      h.serverUp = true; // a restart takes 2 to 5 seconds
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.setSourcesCount, loadsWhileWaiting + 1);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+42s'),
          reason: 'from the second it stopped at');
      await h.dispose();
    });

    test(
        'PB-F7: a tap while the server does not answer waits for it and plays by itself when it is back',
        () async {
      final h = await Harness.start();
      h.resolver.serverAway = true;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.backend.setSourcesCount, 0);
      expect(h.currentId, 't1', reason: 'and does not hop to the next one');
      expect(h.notices.last.message, 'Waiting for your server.');
      expect(h.notices.last.isError, isFalse);

      h.resolver.serverAway = false;
      h.serverUp = true;
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'the radio is on but there is no data: A ends, B (not downloaded) cannot load and the player hops to C - what is shown is never other than what plays (field test 2026-10-31)',
        () async {
      final h = await Harness.start();
      h.resolver.local.addAll(['t1', 't3']);
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      expect(h.currentId, 't1');
      h.serverUp =
          false; // the phone has a network, the server cannot be reached

      h.backend.finishCurrent(); // A ends, the player moves on to B
      await h.settle();
      h.backend
          .failCurrentAndHop(); // B cannot load, the platform player moves on to C by itself
      await h.settle();
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      final shown = h.currentId;
      final audible = h.backend.state.playing;
      final source = h.backend.currentUid;
      // Either nothing is audible, or the song that is audible is the song that is shown.
      if (audible) {
        final uri = h.backend.sources
            .firstWhere((src) => src.uid == source)
            .uri
            .toString();
        final audibleId = RegExp(r't\d+').firstMatch(uri)!.group(0);
        expect(shown, audibleId,
            reason: 'audio of $audibleId under the title of $shown');
      }
      await h.dispose();
    });

    test(
        'a failure while the look at the server hangs: the platform player hops on and plays the next song, so the music is held at once - nothing audible under another title (owner, "all covers")',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      expect(h.currentId, 't1');
      h.serverUp = false;
      h.serverGate =
          Completer<void>(); // the look at the server never comes back

      h.backend.failCurrentAndHop(); // the platform player plays t2 by itself
      await pumpEventQueue();

      expect(h.currentId, 't1',
          reason: 'the queue did not move: a failure is not the end of a song');
      expect(h.backend.state.playing, isFalse,
          reason:
              'so nothing may be audible: it would be t2 under the title of t1');
      h.serverGate!.complete();
      await h.settle();
      await h.dispose();
    });

    test(
        'PB-F8: the platform player hopping to the next source after the failure does not move the song',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 42));
      h.serverUp = false;

      h.backend.failCurrentAndHop();
      await h.settle();
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(h.currentId, 't1',
          reason: 'a failure is not the end of the song: the queue stays');
      expect(h.backend.state.playing, isFalse);

      h.serverUp = true;
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+42s'));
      await h.dispose();
    });

    test(
        'PB-F7: after ten minutes the engine stops asking by itself, and pressing play still tries',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.serverUp = false;
      h.backend.failCurrent();
      await h.settle();

      h.clock.advance(const Duration(minutes: 11));
      await Future<void>.delayed(const Duration(milliseconds: 60));
      final asked = h.serverAsked;
      await Future<void>.delayed(const Duration(milliseconds: 60));
      expect(h.serverAsked, asked,
          reason: 'no more questions after ten minutes');

      h.serverUp = true;
      await h.engine.play();
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      expect(h.currentId, 't1');
      await h.dispose();
    });

    test('PB-F7: a downloaded song plays while the server is away', () async {
      final h = await Harness.start();
      h.resolver
        ..local.add('t1')
        ..serverAway = true;
      h.serverUp = false;

      await h.engine.playTracks(h.tracks.sublist(0, 3));

      expect(h.currentId, 't1');
      expect(h.backend.state.playing, isTrue);
      expect(h.notices, isEmpty);
      await h.dispose();
    });

    test(
        'PB-F7: a song that fails while the server answers is still a bad song (one quiet retry, then the next)',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));

      h.backend.failCurrent();
      await h.settle();
      h.backend.failCurrent();
      await h.settle();

      expect(h.currentId, 't2',
          reason: 'the server answers, so it is the song');
      expect(h.notices.any((n) => n.isError && n.message.contains("Couldn't")),
          isTrue);
      await h.dispose();
    });

    test('PB-F7: pausing while a song waits for its server ends the waiting',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.serverUp = false;
      h.backend.failCurrent();
      await h.settle();
      await h.engine.pause(); // the person gives up on it
      final loads = h.backend.setSourcesCount;

      h.serverUp = true;
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      expect(h.backend.state.playing, isFalse);
      expect(h.backend.setSourcesCount, loads);
      await h.dispose();
    });
  });

  group('PB-F7: ten minutes for every wait, then nothing starts by itself', () {
    /// The song plays, then the cause goes - no network, or a network with a
    /// silent server - and the stream fails: it waits.
    Future<Harness> waitingFor({required bool network}) async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      if (network) {
        h.reachable = false;
      } else {
        h.serverUp = false;
      }
      h.backend.failCurrent();
      await h.settle();
      expect(h.backend.state.playing, isFalse, reason: 'it waits');
      return h;
    }

    /// The outage is over as far as the phone can see.
    void back(Harness h) {
      h.reachable = true;
      h.serverUp = true;
      h.resolver.serverAway = false;
    }

    /// Lets the retry timer that was left over run.
    Future<void> letTheTimerRun() async {
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await pumpEventQueue();
    }

    for (final network in [true, false]) {
      final cause = network ? 'no network' : 'a silent server';

      test('$cause: the way back at nine minutes plays the song', () async {
        final h = await waitingFor(network: network);
        h.clock.advance(const Duration(minutes: 9));
        back(h);
        await h.engine.networkChanged(online: true);
        await h.settle();
        expect(h.backend.state.playing, isTrue);
        await h.dispose();
      });

      test('$cause: the way back at eleven minutes starts nothing', () async {
        final h = await waitingFor(network: network);
        final loads = h.backend.setSourcesCount;
        h.clock.advance(const Duration(minutes: 11));
        back(h);
        await h.engine.networkChanged(online: true);
        await h.settle();
        expect(h.backend.state.playing, isFalse);
        expect(h.backend.setSourcesCount, loads);
        expect(h.engine.startOnItsWay, isFalse);
        await h.dispose();
      });
    }

    test(
        'the cause changes at minute eight (no network, then a silent server): back at eleven starts nothing',
        () async {
      final h = await waitingFor(network: true);
      h.clock.advance(const Duration(minutes: 8));
      h.reachable = true; // the radio is back, the server is not
      h.resolver.serverAway = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      h.clock.advance(const Duration(minutes: 3));
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse,
          reason: 'the ten minutes did not start again with the new cause');
      await h.dispose();
    });

    test('exactly ten minutes is still inside the wait', () async {
      final h = await waitingFor(network: false);
      h.clock.advance(const Duration(minutes: 10));
      h.serverUp = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'at the end of ten minutes with the server still away it says so once, stops, and a later return changes nothing',
        () async {
      final h = await waitingFor(network: false);
      final said = h.notices.length;
      h.clock.advance(const Duration(minutes: 11));
      await letTheTimerRun();

      expect(h.notices.skip(said).map((n) => n.message), [
        "Can't reach your server yet. Check your connection and try again."
      ]);
      expect(h.engine.startOnItsWay, isFalse);
      expect(h.backend.state.playing, isFalse);

      h.serverUp = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.notices.skip(said), hasLength(1), reason: 'said once');
      await h.dispose();
    });

    test('a pause during the wait ends it: nothing starts, nothing is said',
        () async {
      final h = await waitingFor(network: false);
      await h.engine.pause();
      final said = h.notices.length;
      h.clock.advance(const Duration(minutes: 11));
      h.serverUp = true;
      // The return comes before the late retry timer has run.
      await h.engine.networkChanged(online: true);
      await h.settle();
      await letTheTimerRun();
      expect(h.backend.state.playing, isFalse);
      expect(h.notices.length, said);
      await h.dispose();
    });

    test('a play during the wait tries at once', () async {
      final h = await waitingFor(network: true);
      h.reachable = true;
      h.serverUp = true;
      final resolves = h.resolver.resolveCount;
      await h.engine.play();
      await h.settle();
      expect(h.resolver.resolveCount, greaterThan(resolves));
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('a Jam that takes the music ends the wait: nothing starts later',
        () async {
      final h = await waitingFor(network: false);
      await h.engine
          .yieldPlayback(); // what a Jam does when another device has it
      final said = h.notices.length;
      h.clock.advance(const Duration(minutes: 11));
      await letTheTimerRun();
      h.serverUp = true;
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.notices.length, said);
      await h.dispose();
    });

    test('once it played again, a later wait has its own ten minutes',
        () async {
      final h = await waitingFor(network: true);
      h.clock.advance(const Duration(minutes: 5));
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);

      h.serverUp = false;
      h.resolver.serverAway = true;
      h.backend.failCurrent();
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      h.clock.advance(const Duration(
          minutes: 9)); // 14 from the first stop, 9 from this one
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('a wait that ends with no network says nothing of the server',
        () async {
      final h = await waitingFor(network: false);
      h.reachable = false; // the radio goes while it waits for the server
      await h.engine.play(); // the person tries: now it waits for a connection
      await h.settle();
      final said = h.notices.length;

      h.clock.advance(const Duration(minutes: 11));
      await letTheTimerRun();

      expect(h.notices.length, said,
          reason:
              'no "Can\'t reach your server" when the phone has no network');
      await h.dispose();
    });

    test('a Play during the wait starts a new ten minutes', () async {
      final h = await waitingFor(network: true);
      h.clock.advance(const Duration(minutes: 9, seconds: 50));
      await h.engine.play(); // "Not downloaded. Connect to play it."
      await h.settle();

      h.clock.advance(const Duration(
          seconds: 15)); // past ten from the stop, 15 s from the press
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('a Next at minute nine gives the song it lands on its own ten minutes',
        () async {
      final h = await waitingFor(network: false);
      h.clock.advance(const Duration(minutes: 9));
      h.resolver.serverAway = true; // the server is away for the next song too
      await h.engine.skipNext();
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      h.clock.advance(const Duration(
          minutes: 9)); // 18 from the first stop, 9 from the Next
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'the sleep timer running out ends the wait: the server back starts nothing',
        () async {
      final h = await waitingFor(network: false);
      await h.engine.setSleepTimer(const Duration(seconds: 2));
      h.timers.last.fire();
      h.timers.last.fire();
      await h.settle();

      h.clock.advance(const Duration(minutes: 2));
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });

    test(
        'a slow answer to the question before trying again cannot start past the limit',
        () async {
      final h = await waitingFor(network: false);
      h.serverUp = true;
      h.engine.askBeforeTryingAgain = (song, here) async {
        h.clock.advance(const Duration(minutes: 11)); // the answer comes late
        return const TryAgain.go();
      };
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isFalse);
      await h.dispose();
    });

    test('a media button after the limit waits again, with its own ten minutes',
        () async {
      final h = await waitingFor(network: false);
      h.clock.advance(const Duration(minutes: 11));
      h.resolver.serverAway = true;
      // The button while it waits reaches play(), through togglePlayPause.
      await h.engine.togglePlayPause();
      await h.settle();
      expect(h.backend.state.playing, isFalse);

      h.clock.advance(const Duration(minutes: 9));
      back(h);
      await h.engine.networkChanged(online: true);
      await h.settle();
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });
  });

  group(
      'a queue of songs that came from the catalogue survives a kill (E6, H39)',
      () {
    final stream = Uri.parse('http://srv:8701/api/play/job1/audio');

    test('a streamed song is found again in the library by what it is',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playStreamed([
        StreamedTrack(
            id: 'deezer:42',
            title: 'Weird Fishes',
            uri: stream,
            artist: 'Radiohead',
            album: 'In Rainbows'),
      ]);
      h.backend.emitPosition(const Duration(seconds: 151));
      await h.engine.pause();
      await h.settle();

      // The app is killed; the song has become a library song meanwhile (the server kept it).
      final kept = trackRow('t77');
      String? askedFor;
      final h2 = await Harness.start(
        store: store,
        library: {kept.id: kept},
        findByName: (artist, title, album) async {
          askedFor = '$artist|$title|$album';
          return kept;
        },
      );
      await h2.engine.restore();

      expect(askedFor, 'Radiohead|Weird Fishes|In Rainbows');
      expect(h2.currentId, 't77',
          reason: 'the queue comes back, it is not empty');
      expect(h2.engine.snapshot.position, const Duration(seconds: 151));
      expect(h2.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
      await h2.dispose();
    });

    test('a streamed song the library does not have is dropped, the rest stays',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      await h.engine.addToQueue(h.tracks[2]);
      await h.engine.pause();
      await h.settle();

      final h2 = await Harness.start(
        store: store,
        library: {for (final t in h.tracks) t.id: t},
        findByName: (artist, title, album) async => null,
      );
      await h2.engine.restore();

      expect(h2.currentId, 't1');
      expect(h2.engine.debugQueue.items, hasLength(3));
      await h.dispose();
      await h2.dispose();
    });

    test(
        'a tap does not wait for the saved queue to look its streamed songs up',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playStreamed([
        StreamedTrack(
            id: 'deezer:42',
            title: 'Weird Fishes',
            uri: stream,
            artist: 'Radiohead'),
      ]);
      await h.engine.pause();
      await h.settle();

      // The next launch: the look-up does not answer, and its time limit is far away.
      final h2 = await Harness.start(
        store: store,
        findByName: (artist, title, album) => Completer<TrackRow?>().future,
        lookupBudget: const Duration(minutes: 1),
      );
      final restoring = h2.engine.restore();
      final tap = h2.engine.playTracks(h2.tracks);
      await h2.settle();

      expect(h2.currentId, 't1');
      expect(h2.backend.state.playing, isTrue);
      await restoring;
      await tap;
      await h2.dispose();
      await h.dispose();
    });

    test(
        'a lookup that never answers does not hold the restore: the queue still comes back',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks.sublist(0, 2));
      await h.engine.playStreamed([
        StreamedTrack(id: 'deezer:9', title: 'T', uri: stream, artist: 'A'),
      ]);
      await h.engine.pause();
      await h.settle();

      // The saved queue is now only the streamed song; give the new phone a library song to restore as well.
      store.value = PersistedPlayback(
        queue: {
          ...store.value!.queue,
          'ids': ['t1', 'deezer:9'],
          'order': [0, 1],
          'cursor': 0,
        },
        positionMs: 0,
      );
      final h2 = await Harness.start(
        store: store,
        library: {for (final t in h.tracks) t.id: t},
        lookupBudget: const Duration(milliseconds: 100),
        findByName: (artist, title, album) =>
            Completer<TrackRow?>().future, // the network is gone: never answers
      );
      await h2.engine.restore().timeout(const Duration(seconds: 2),
          onTimeout: () => fail('the restore waited for the lookup'));

      expect(h2.currentId, 't1');
      expect(h2.engine.debugQueue.items, hasLength(1),
          reason: 'the song that could not be found is left out');
      await h.dispose();
      await h2.dispose();
    });

    test('a library song is saved by its id only, a streamed one also by name',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks.sublist(0, 1));
      await h.engine.pause();
      await h.settle();
      expect(store.value!.queue['named'], isEmpty);

      await h.engine.playStreamed([
        StreamedTrack(id: 'deezer:1', title: 'T', uri: stream, artist: 'A'),
      ]);
      await h.engine.pause();
      await h.settle();
      expect((store.value!.queue['named'] as Map).keys, ['deezer:1']);
      await h.dispose();
    });
  });

  group('a damaged saved queue', () {
    Future<Harness> startWith(Map<String, Object?> queue) async {
      final store = MemoryPlaybackStateStore()
        ..value = PersistedPlayback(queue: queue, positionMs: 1000);
      return Harness.start(store: store);
    }

    const damaged = <String, Map<String, Object?>>{
      'ids that are not text': {
        'ids': [1, 2, 3],
        'order': [0, 1, 2],
        'cursor': 0,
      },
      'an order that is not numbers': {
        'ids': ['t1', 't2'],
        'order': ['a', 'b'],
        'cursor': 0,
      },
      'a cursor that is not a number': {
        'ids': ['t1', 't2'],
        'order': [0, 1],
        'cursor': 'first',
      },
      'ids that are not a list': {
        'ids': 'oops',
      },
    };

    damaged.forEach((name, queue) {
      test('$name starts empty, clears the save, and playback still works',
          () async {
        final h = await startWith(queue);

        await h.engine.restore(); // must not throw

        expect(h.engine.snapshot.track, isNull);
        expect(h.store.value, isNull, reason: 'the damaged save is dropped');

        await h.engine.playTracks(h.tracks);
        expect(h.backend.state.playing, isTrue);
        await h.dispose();
      });
    });
  });

  group(
      'a start made after a wait is asked about first (B-176, P2-09 rule 10c)',
      () {
    Future<void> settle() => pumpEventQueue(times: 60);

    /// A song that lost the network in the middle: it waits, and the network is back.
    Future<Harness> waitingWithTheNetworkBack() async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.reachable = false;
      h.backend.failCurrent();
      await settle();
      h.reachable = true;
      return h;
    }

    test('told the start is over, nothing is loaded and nothing waits any more',
        () async {
      final h = await waitingWithTheNetworkBack();
      final asked = <String>[];
      h.engine.askBeforeTryingAgain = (song, here) async {
        asked.add(song);
        return const TryAgain.over();
      };
      final loads = h.backend.setSourcesCount;
      expect(h.engine.startOnItsWay, isTrue);

      await h.engine.networkChanged(online: true);
      await h.engine.networkChanged(online: true);
      await settle();

      expect(asked, ['t1'], reason: 'the second return finds nothing waiting');
      expect(h.backend.setSourcesCount, loads);
      expect(h.backend.state.playing, isFalse);
      expect(h.engine.startOnItsWay, isFalse);
      await h.dispose();
    });

    test('while nobody can say it keeps waiting and asks again', () async {
      final h = await waitingWithTheNetworkBack();
      var asked = 0;
      h.engine.askBeforeTryingAgain = (song, here) async =>
          ++asked < 3 ? const TryAgain.notYet() : const TryAgain.go();
      final loads = h.backend.setSourcesCount;

      await h.engine.networkChanged(online: true);
      expect(h.backend.setSourcesCount, loads);
      expect(h.engine.startOnItsWay, isTrue);
      await Future<void>.delayed(const Duration(milliseconds: 120));
      await settle();

      expect(asked, 3);
      expect(h.backend.setSourcesCount, loads + 1);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test('told to go on from a place found elsewhere, it starts there',
        () async {
      final h = await waitingWithTheNetworkBack();
      h.engine.askBeforeTryingAgain = (song, here) async =>
          const TryAgain.go(FoundListening(Duration(seconds: 77)));

      await h.engine.networkChanged(online: true);
      await settle();

      expect(h.backend.state.playing, isTrue);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+77s'));
      await h.dispose();
    });

    for (final meanwhile in ['pause', 'play', 'another return']) {
      test('what happens while the question is open stands: $meanwhile',
          () async {
        final h = await waitingWithTheNetworkBack();
        final answer = Completer<TryAgain>();
        h.engine.askBeforeTryingAgain = (song, here) => answer.future;
        final loads = h.backend.setSourcesCount;
        final first = h.engine.networkChanged(online: true);
        Future<void>? second;
        if (meanwhile == 'pause') await h.engine.pause();
        if (meanwhile == 'play') await h.engine.play();
        if (meanwhile == 'another return') {
          second = h.engine.networkChanged(online: true);
        }
        await settle();

        answer.complete(const TryAgain.go());
        await first;
        await second;
        await settle();

        expect(h.backend.setSourcesCount,
            meanwhile == 'pause' ? loads : loads + 1);
        expect(h.backend.state.playing, meanwhile != 'pause');
        await h.dispose();
      });
    }

    test('a Next whose song arrives after the music ran out is asked about too',
        () async {
      for (final (told, arrives) in [
        for (final told in [const TryAgain.over(), const TryAgain.go()])
          for (final arrives in [true, false]) (told, arrives)
      ]) {
        final h = await Harness.start();
        h.moreComing = true;
        await h.engine.playTracks(h.tracks.sublist(0, 1));
        await h.engine.skipNext();
        h.backend.emitState(const BackendState(
            playing: false, processing: BackendProcessing.ready));
        var asked = 0;
        h.engine.askBeforeTryingAgain = (song, here) async {
          asked++;
          return told;
        };

        arrives
            ? await h.engine.appendToSource(h.tracks[1])
            : await h.engine.addToQueue(h.tracks[1]);
        await settle();

        expect(asked, 1);
        expect(h.currentId, told.answer == TryAgainAnswer.go ? 't2' : 't1');
        await h.dispose();
      }
    });

    test('a player that only means to play has not sounded', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await settle();
      expect(h.engine.snapshot.isAudible, isTrue);
      for (final processing in [
        BackendProcessing.idle,
        BackendProcessing.loading,
        BackendProcessing.buffering
      ]) {
        h.backend
            .emitState(BackendState(playing: true, processing: processing));
        await settle();
        expect(h.engine.snapshot.isPlaying, isTrue);
        expect(h.engine.snapshot.isAudible, isFalse, reason: processing.name);
      }
      await h.dispose();
    });
  });

  group('a failure while nothing is meant to sound (B-152)', () {
    Future<void> settle() => pumpEventQueue(times: 60);

    Future<Harness> pausedAt40() async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.seek(const Duration(seconds: 40));
      await h.engine.pause();
      await settle();
      return h;
    }

    test(
        'a stream that fails while paused starts nothing; Play goes on from there',
        () async {
      final h = await pausedAt40();
      final loads = h.backend.setSourcesCount;

      h.backend.failCurrent();
      await settle();

      expect(h.backend.state.playing, isFalse);
      expect(h.backend.setSourcesCount, loads,
          reason: 'nothing is tried again by itself');
      expect(h.engine.snapshot.isPlaying, isFalse);
      expect(h.engine.snapshot.isLoading, isFalse);
      expect(h.engine.snapshot.track?.id, h.tracks.first.id);
      expect(h.engine.snapshot.position, const Duration(seconds: 40));
      expect(h.notices, isEmpty);

      await h.engine.play();
      await settle();
      expect(h.backend.state.playing, isTrue);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+40s'));
      await h.dispose();
    });

    test('the network goes while paused and comes back: it stays paused',
        () async {
      final h = await pausedAt40();
      h.reachable = false;
      h.backend.failCurrent();
      await settle();
      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
    });

    test(
        'a song paused while it was loading, whose load then fails, does not start',
        () async {
      final h = await Harness.start();
      final held = h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await settle();
      await h.engine.pause();
      h.backend.failCurrent();
      h.backend.setSourcesGate = null;
      held.complete();
      await started;
      await settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
    });

    test('a song that fails while it loads to play is still tried again',
        () async {
      final h = await Harness.start();
      final held = h.backend.setSourcesGate = Completer<void>();
      final started = h.engine.playTracks(h.tracks);
      await settle();
      final loads = h.backend.setSourcesCount;
      h.backend.failCurrent();
      h.backend.setSourcesGate = null;
      held.complete();
      await started;
      await settle();
      expect(h.backend.setSourcesCount, loads + 1);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'the sleep timer ends the music with no connection: nothing starts when it returns',
        () async {
      final h = await Harness.start();
      await h.engine.setSleepAtEndOfTrack(true);
      await h.engine.playTracks(h.tracks);
      await settle();
      h.reachable = false;
      h.backend.finishCurrent();
      await settle();
      expect(h.backend.state.playing, isFalse);
      h.reachable = true;
      await h.engine.networkChanged(online: true);
      await settle();
      expect(h.backend.state.playing, isFalse,
          reason: 'the person went to sleep');
      expect(h.engine.snapshot.isPlaying, isFalse);
      await h.dispose();
    });
  });

  group('a seek the platform player never answers (B-153)', () {
    Future<void> settle() => pumpEventQueue(times: 60);

    test(
        'a failure during it frees the player; Play goes on from the dragged place',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await h.engine.pause();
      await settle();
      h.backend.seekGate = Completer<void>(); // never answered
      final dragged = h.engine.seek(const Duration(seconds: 150));
      await settle();

      h.backend.failCurrent();
      await dragged.timeout(const Duration(seconds: 1));
      await settle();
      h.backend.seekGate = null;
      await h.engine.play().timeout(const Duration(seconds: 1));
      await settle();

      expect(h.backend.state.playing, isTrue);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+150s'));
      await h.dispose();
    });

    test('with no failure either, it is waited for only so long', () async {
      final h =
          await Harness.start(seekTimeout: const Duration(milliseconds: 50));
      await h.engine.playTracks(h.tracks);
      await settle();
      h.backend.seekGate = Completer<void>();

      await h.engine
          .seek(const Duration(seconds: 90))
          .timeout(const Duration(seconds: 1));
      h.backend.seekGate = null;
      await h.engine
          .seek(const Duration(seconds: 20))
          .timeout(const Duration(seconds: 1));

      expect(h.backend.position, const Duration(seconds: 20));
      await h.dispose();
    });

    test('a Next that moves inside the loaded songs is not held either',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await settle();
      h.backend.seekGate = Completer<void>();
      final next = h.engine.skipNext();
      await settle();

      h.backend.failCurrent();
      await next.timeout(const Duration(seconds: 1));
      await settle();
      h.backend.seekGate = null;
      await h.engine.skipNext().timeout(const Duration(seconds: 1));
      await settle();

      expect(h.engine.snapshot.track?.id, h.tracks[2].id);
      await h.dispose();
    });
  });

  group(
      'a song loaded to stand paused (B-150), and the wait for a server (B-154)',
      () {
    Future<void> settle() => pumpEventQueue(times: 60);

    test('loading it makes no sound, and the start after it is only a start',
        () async {
      final h = await Harness.start();
      await h.engine.restorePausedQueue(
          [QueueItem.fromTrack(h.tracks.first, uid: 1)],
          currentIndex: 0,
          position: const Duration(seconds: 30),
          shuffle: false,
          repeat: RepeatKind.off);
      await h.engine.loadPaused();
      await settle();
      expect(h.backend.state.playing, isFalse);
      expect(h.backend.calls.lastWhere((c) => c.startsWith('setSources')),
          contains('+30s'));
      final loads = h.backend.setSourcesCount;

      await h.engine.loadPaused();
      await h.engine.play();
      await settle();

      expect(h.backend.state.playing, isTrue);
      expect(h.backend.setSourcesCount, loads);
      await h.dispose();
    });

    test(
        'a server known to be away is waited for as the server, with a network',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks);
      await settle();
      h.network = true;
      h.reachable = false;
      h.serverUp = false;

      h.backend.failCurrent();
      await settle();
      expect(h.notices.map((n) => n.message),
          contains('Waiting for your server.'));
      expect(h.notices.map((n) => n.message),
          isNot(contains('Waiting for a connection.')));

      h.serverUp = true;
      await Future<void>.delayed(const Duration(milliseconds: 80));
      await settle();
      expect(h.backend.state.playing, isTrue, reason: 'asked again by itself');
      await h.dispose();
    });
  });

  group(
      'a person\'s press is said while it is on its way (B-177, P2-09 rule 10d)',
      () {
    Future<void> settle() => pumpEventQueue(times: 60);

    /// A player whose music another device has taken: it holds its list, nothing is loaded.
    Future<Harness> quiet(
        {Duration loadTimeout = const Duration(seconds: 12)}) async {
      final h = await Harness.start(loadTimeout: loadTimeout);
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      await h.engine.yieldPlayback();
      await settle();
      expect(h.engine.snapshot.isStartPressed, isFalse);
      return h;
    }

    List<bool> said(Harness h) {
      final seen = <bool>[];
      final heard =
          h.engine.snapshots.listen((s) => seen.add(s.isStartPressed));
      addTearDown(heard.cancel);
      return seen;
    }

    test('a chosen list: from the tap until the music is made', () async {
      final h = await Harness.start();
      h.backend.setSourcesGate = Completer<void>();
      final tapped = h.engine.playTracks(h.tracks);
      expect(h.engine.snapshot.isStartPressed, isTrue);
      await settle();
      expect(h.engine.snapshot.isStartPressed, isTrue);
      expect(h.engine.snapshot.isPlaying, isFalse,
          reason: 'the app itself reads the player');
      h.backend.setSourcesGate!.complete();
      await tapped;
      await settle();
      expect(h.engine.snapshot.isPlaying, isTrue);
      expect(h.engine.snapshot.isStartPressed, isFalse);
      await h.dispose();
    });

    test(
        'Play on a quiet player: said before the server is asked, and while it loads',
        () async {
      final h = await quiet();
      bool? whenAsked;
      final answer = Completer<FoundListening?>();
      h.engine.askBeforePlay = (song, here) {
        whenAsked = h.engine.snapshot.isStartPressed;
        return answer.future;
      };
      h.backend.setSourcesGate = Completer<void>();
      final pressed = h.engine.play();
      expect(whenAsked, isTrue);
      answer.complete(null);
      await settle();
      expect(h.engine.snapshot.isStartPressed, isTrue,
          reason: 'the song is still loading');
      h.backend.setSourcesGate!.complete();
      await pressed;
      await settle();
      expect(h.engine.snapshot.isStartPressed, isFalse);
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    for (final press in ['Play', 'Next', 'a row of the queue']) {
      test('$press on a quiet player with nobody to ask', () async {
        final h = await quiet();
        h.backend.setSourcesGate = Completer<void>();
        final pressed = switch (press) {
          'Play' => h.engine.play(),
          'Next' => h.engine.skipNext(),
          _ => h.engine.jumpToQueueIndex(2),
        };
        await settle();
        expect(h.engine.snapshot.isStartPressed, isTrue);
        h.backend.setSourcesGate!.complete();
        await pressed;
        await settle();
        expect(h.engine.snapshot.isStartPressed, isFalse);
        expect(h.backend.state.playing, isTrue);
        await h.dispose();
      });
    }

    for (final end in ['paused', 'the music taken over']) {
      test('a press that is $end is over at once', () async {
        final h = await quiet();
        h.backend.setSourcesGate = Completer<void>();
        final pressed = h.engine.play();
        await settle();
        expect(h.engine.snapshot.isStartPressed, isTrue);
        final ended =
            end == 'paused' ? h.engine.pause() : h.engine.yieldPlayback();
        expect(h.engine.snapshot.isStartPressed, isFalse);
        h.backend.setSourcesGate!.complete();
        await ended;
        await pressed;
        await settle();
        expect(h.engine.snapshot.isStartPressed, isFalse);
        expect(h.backend.state.playing, isFalse);
        await h.dispose();
      });
    }

    test(
        "an older press that waited its turn does not take a newer one's place",
        () async {
      final h = await quiet();
      final first = h.backend.setSourcesGate = Completer<void>();
      final loading = h.engine.jumpToQueueIndex(1);
      await settle();
      final older = h.engine.skipNext();
      await h.engine.pause();
      final newer = h.engine.play();
      expect(h.engine.snapshot.isStartPressed, isTrue);
      final seen = <PlaybackSnapshot>[];
      final heard = h.engine.snapshots.listen(seen.add);
      addTearDown(heard.cancel);
      first.complete();
      h.backend.setSourcesGate = null;
      await loading;
      await older;
      await newer;
      await settle();
      expect(seen.where((s) => !s.isPlaying).map((s) => s.isStartPressed),
          everyElement(isTrue));
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    for (final move in [
      'Next',
      'a row of the queue',
      'Previous',
      'Next after a take-over'
    ]) {
      test('$move: the new song is never said at the old song\u2019s place',
          () async {
        final h = await Harness.start();
        final back = move == 'Previous';
        await h.engine
            .playTracks(h.tracks.sublist(0, 3), startIndex: back ? 1 : 0);
        final place = Duration(seconds: back ? 2 : 90);
        h.backend.emitPosition(place);
        if (move == 'Next after a take-over') await h.engine.yieldPlayback();
        await settle();
        final old = h.currentId;
        final seen = <PlaybackSnapshot>[];
        final heard = h.engine.snapshots.listen(seen.add);
        addTearDown(heard.cancel);
        switch (move) {
          case 'a row of the queue':
            await h.engine.jumpToQueueIndex(2);
          case 'Previous':
            await h.engine.skipPrevious();
          default:
            await h.engine.skipNext();
        }
        await settle();
        expect(h.currentId, isNot(old));
        expect(seen.where((s) => s.track?.id != old && s.position == place),
            isEmpty);
        await h.dispose();
      });
    }

    test(
        'while the next song loads, the saved place is its own, not the old one’s',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 90));
      await settle();
      final load = h.backend.setSourcesGate = Completer<void>();
      final chosen = h.engine.jumpToQueueIndex(2);
      await settle();
      h.engine.toggleShuffle();
      await h.engine.pause();
      await settle();
      expect(h.engine.snapshot.position, Duration.zero);
      h.backend.setSourcesGate = null;
      load.complete();
      await chosen;
      await settle();
      expect(h.store.progress!.itemId, h.currentId);
      expect(h.store.progress!.positionMs, 0);
      await h.dispose();
    });

    test('while the next song loads, the old song’s ticking is nobody’s news',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 90));
      await settle();
      final handler = EncoreAudioHandler()..attach(h.engine);
      addTearDown(handler.detach);
      await settle();
      final ticks = <Duration>[];
      final said = <Duration>[];
      final heard = h.engine.positionStream.listen(ticks.add);
      final shown = handler.playbackState
          .skip(1)
          .listen((s) => said.add(s.updatePosition));
      addTearDown(heard.cancel);
      addTearDown(shown.cancel);
      final load = h.backend.setSourcesGate = Completer<void>();
      final chosen = h.engine.jumpToQueueIndex(2);
      await settle();
      // The old song sounds on until the new one is there.
      h.backend.emitPosition(const Duration(seconds: 91));
      await settle();
      expect(h.currentId, h.tracks[2].id);
      expect(ticks, isEmpty);
      expect(said.where((p) => p >= const Duration(seconds: 89)), isEmpty);
      h.backend.setSourcesGate = null;
      load.complete();
      await chosen;
      await settle();
      h.backend.emitPosition(const Duration(seconds: 1));
      await settle();
      expect(ticks, [const Duration(seconds: 1)]);
      await h.dispose();
    });

    test(
        'after a start of the app and the songs taking their new ids, Play goes on at the saved place',
        () async {
      final store = MemoryPlaybackStateStore();
      final h = await Harness.start(store: store);
      await h.engine.playTracks(h.tracks, startIndex: 2);
      h.backend.emitPosition(const Duration(seconds: 42));
      await h.engine.pause();
      await settle();
      final library = {for (final t in h.tracks) t.id: t};
      final again = await Harness.start(store: store, library: library);
      await again.engine.restore();
      library['t3'] = trackRow('ref3');
      await again.engine.relinkSongs();
      await settle();
      expect(again.currentId, 'ref3');
      expect(again.engine.snapshot.position, const Duration(seconds: 42));
      await again.engine.play();
      await settle();
      expect(again.backend.position, const Duration(seconds: 42));
      await h.dispose();
      await again.dispose();
    });

    test(
        'a next song that fails while loading is not tried again at the old place',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 90));
      await settle();
      final load = h.backend.setSourcesGate = Completer<void>();
      final chosen = h.engine.jumpToQueueIndex(2);
      await settle();
      h.backend.calls.clear();
      h.backend.failCurrent();
      await settle();
      h.backend.setSourcesGate = null;
      load.complete();
      await chosen;
      await settle();
      final loads = h.backend.calls.where((c) => c.startsWith('setSources'));
      expect(loads, isNotEmpty);
      expect(loads.where((c) => c.contains('+90s')), isEmpty);
      await h.dispose();
    });

    test(
        'after a take-over, a Next that could not be made does not start the new song at the old place',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.backend.emitPosition(const Duration(seconds: 90));
      await h.engine.yieldPlayback();
      await settle();
      final old = h.currentId;
      h.resolver.broken = true;
      await h.engine.skipNext();
      await settle();
      expect(h.currentId, isNot(old));
      expect(h.engine.snapshot.position, Duration.zero);
      h.resolver.broken = false;
      h.backend.calls.clear();
      await h.engine.play();
      await settle();
      final loads = h.backend.calls.where((c) => c.startsWith('setSources'));
      expect(loads, isNotEmpty);
      expect(loads.where((c) => c.contains('+90s')), isEmpty);
      await h.dispose();
    });

    for (final from in ['a quiet player', 'a paused player']) {
      test('from $from the press lasts until the player says it plays',
          () async {
        final h =
            from == 'a quiet player' ? await quiet() : await Harness.start();
        if (from == 'a paused player') {
          await h.engine.playTracks(h.tracks.sublist(0, 3));
          await h.engine.pause();
        }
        await settle();
        final handler = EncoreAudioHandler()..attach(h.engine);
        addTearDown(handler.detach);
        await settle();
        final session = <bool>[];
        final heard =
            handler.playbackState.skip(1).listen((s) => session.add(s.playing));
        addTearDown(heard.cancel);
        final answer = h.backend.playAnswer = Completer<void>();
        await h.engine.play();
        await settle();
        expect(session, isNotEmpty);
        expect(session, everyElement(isTrue));
        answer.complete();
        await settle();
        expect(h.engine.snapshot.isPlaying, isTrue);
        expect(h.engine.snapshot.isStartPressed, isFalse);
        expect(session, everyElement(isTrue));
        await h.dispose();
      });
    }

    test('a player that fails before it says it plays ends the press',
        () async {
      final h = await quiet();
      final answer = h.backend.playAnswer = Completer<void>();
      await h.engine.play();
      await settle();
      expect(h.engine.snapshot.isStartPressed, isTrue);
      h
        ..reachable = false
        ..serverUp = false
        ..network = true;
      h.backend.failCurrent();
      await settle();
      expect(h.engine.snapshot.isStartPressed, isFalse);
      expect(h.engine.snapshot.isPlaying, isFalse);
      expect(answer.isCompleted, isFalse);
      await h.dispose();
    });

    test(
        'a Play the phone refuses, because a call has the sound, ends the press',
        () async {
      final h = await quiet();
      final handler = EncoreAudioHandler()..attach(h.engine);
      addTearDown(handler.detach);
      h.backend.refusePlay = true;
      await h.engine.play();
      await settle();
      expect(h.engine.snapshot.isStartPressed, isFalse);
      expect(handler.playbackState.value.playing, isFalse);
      await h.dispose();
    });

    for (final how in ['paused', 'taken over', 'given another place']) {
      test('a start the player has not answered is over once it is $how',
          () async {
        final h = await quiet();
        h.backend.playAnswer = Completer<void>();
        await h.engine.play();
        await settle();
        expect(h.engine.snapshot.isStartPressed, isTrue);
        switch (how) {
          case 'paused':
            await h.engine.pause();
          case 'taken over':
            await h.engine.yieldPlayback();
          default:
            await h.engine.setPausedPosition(const Duration(seconds: 45));
        }
        await settle();
        expect(h.engine.snapshot.isStartPressed, isFalse);
        await h.dispose();
      });
    }

    for (final how in ['heard after the command', 'playing already']) {
      test('a pause the player makes by itself is not hidden, once it was $how',
          () async {
        final Harness h;
        if (how == 'playing already') {
          h = await Harness.start();
          await h.engine.playTracks(h.tracks.sublist(0, 3));
          await settle();
          h.backend.playAnswer = Completer<void>(); // no second word comes
          await h.engine.skipNext();
        } else {
          h = await quiet();
          final answer = h.backend.playAnswer = Completer<void>();
          await h.engine.play();
          await settle();
          answer.complete();
        }
        await settle();
        expect(h.engine.snapshot.isStartPressed, isFalse);
        h.backend.beginInterruption();
        await settle();
        expect(h.engine.snapshot.isPlaying, isFalse);
        expect(h.engine.snapshot.isStartPressed, isFalse);
        await h.dispose();
      });
    }

    test('a load that is given up ends the press, and the wait is none',
        () async {
      final h = await quiet(loadTimeout: const Duration(milliseconds: 20));
      h.backend.setSourcesGate = Completer<void>();
      final seen = said(h);
      await h.engine.play();
      await settle();
      expect(seen.first, isTrue);
      expect(seen.last, isFalse);
      expect(h.engine.startOnItsWay, isTrue, reason: 'it waits');
      await h.dispose();
    });

    test('a try the player makes by itself is no press', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.reachable = false;
      h.backend.failCurrent();
      await settle();
      h.reachable = true;
      final seen = said(h);
      h.backend.setSourcesGate = Completer<void>();
      final tried = h.engine.networkChanged(online: true);
      await settle();
      expect(h.engine.snapshot.isStartPressed, isFalse);
      h.backend.setSourcesGate!.complete();
      await tried;
      await settle();
      expect(seen, everyElement(isFalse));
      expect(h.backend.state.playing, isTrue);
      await h.dispose();
    });

    test(
        'a Next whose song is still to come, and one on the last song, are none',
        () async {
      for (final more in [true, false]) {
        final h = await Harness.start();
        h.moreComing = more;
        await h.engine.playTracks(h.tracks.sublist(0, 1));
        await h.engine.pause();
        await settle();
        final seen = said(h);
        await h.engine.skipNext();
        await settle();
        expect(seen, everyElement(isFalse), reason: 'more coming: $more');
        await h.dispose();
      }
    });

    test('a queue put back, to stand paused, is no press', () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      final items = [...h.engine.debugQueue.items];
      await h.engine.yieldPlayback();
      await settle();
      final seen = said(h);
      await h.engine.restorePausedQueue(items,
          currentIndex: 1,
          position: const Duration(seconds: 30),
          shuffle: false,
          repeat: RepeatKind.off);
      await settle();
      expect(seen, everyElement(isFalse));
      await h.dispose();
    });
  });

  group('a wait is not a load (walk of PR B, 23 Dec 2026)', () {
    /// A song that was playing fails while the server is silent: it waits for the server and asks it again by itself.
    Future<Harness> waitingForTheServer(
        {Duration lookTimeout = const Duration(seconds: 20)}) async {
      final h = await Harness.start(lookTimeout: lookTimeout);
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      h.serverUp = false;
      h.backend.failCurrent();
      await h.settle();
      expect(h.notices.last.message, 'Waiting for your server.');
      return h;
    }

    test(
        'the ten minutes end the wait although the look at the server never comes back',
        () async {
      final h = await waitingForTheServer();
      final saidSoFar = h.notices.length;
      // The question goes out and is swallowed: a network without data, a proxy that holds it open.
      h.serverGate = Completer<void>();
      await Future<void>.delayed(const Duration(milliseconds: 60));
      // The first retry is now hanging on that look; the clock goes past the limit.
      h.clock.advance(const Duration(minutes: 11));
      await Future<void>.delayed(const Duration(milliseconds: 60));
      await h.settle();

      expect(h.notices.skip(saidSoFar).map((n) => n.message),
          ["Can't reach your server yet. Check your connection and try again."],
          reason: 'the limit is kept even when the look never answers');
      expect(h.engine.startOnItsWay, isFalse);
      h.serverGate!.complete();
      await h.settle();
      await h.dispose();
    });

    test(
        'a look that never returns is left for lost: the next retry asks again and the song plays',
        () async {
      final h = await waitingForTheServer(
          lookTimeout: const Duration(milliseconds: 50));
      final before = h.serverAsked;
      h.serverGate = Completer<void>(); // the next look hangs for ever
      while (h.serverAsked <= before) {
        await Future<void>.delayed(const Duration(milliseconds: 5));
      }
      h.serverGate = null; // the looks after it are not held
      h.serverUp = true;
      await Future<void>.delayed(const Duration(milliseconds: 300));
      await h.settle();

      expect(h.backend.state.playing, isTrue,
          reason:
              'the look was left for lost and the next retry really asked again');
      await h.dispose();
    });

    test(
        'a question before trying again that never answers does not stop the clock',
        () async {
      final h = await waitingForTheServer(
          lookTimeout: const Duration(milliseconds: 50));
      final saidSoFar = h.notices.length;
      final loads = h.backend.setSourcesCount;
      final answer = Completer<TryAgain>();
      h.engine.askBeforeTryingAgain = (song, here) => answer.future;
      // The question goes out at once and hangs; the clock passes the limit while it hangs.
      unawaited(h.engine.networkChanged(online: true));
      await Future<void>.delayed(const Duration(milliseconds: 10));
      h.clock.advance(const Duration(minutes: 11));
      await Future<void>.delayed(const Duration(milliseconds: 100));
      await h.settle();

      expect(h.notices.skip(saidSoFar).map((n) => n.message),
          ["Can't reach your server yet. Check your connection and try again."],
          reason:
              'the ask was left for lost and the next check kept the ten minutes');
      answer.complete(const TryAgain.go()); // an answer after the give-up
      await h.settle();
      expect(h.backend.state.playing, isFalse,
          reason: 'a late answer starts nothing');
      expect(h.backend.setSourcesCount, loads);
      await h.dispose();
    });

    test(
        'a question that hangs once is left for lost and the next retry goes on',
        () async {
      final h = await waitingForTheServer(
          lookTimeout: const Duration(milliseconds: 50));
      var asks = 0;
      h.engine.askBeforeTryingAgain = (song, here) {
        asks++;
        // The first question hangs; the next one says the music may go on here.
        return asks == 1
            ? Completer<TryAgain>().future
            : Future.value(const TryAgain.go());
      };
      h.serverUp = true;
      h.clock.advance(const Duration(minutes: 1));
      unawaited(h.engine.networkChanged(online: true));
      await Future<void>.delayed(const Duration(milliseconds: 200));
      await h.settle();

      expect(h.backend.state.playing, isTrue,
          reason: 'the retry after the lost question asked again and loaded');
      await h.dispose();
    });

    test(
        'a wait is shown paused, not loading, while the platform player is stuck in buffering',
        () async {
      final h = await Harness.start();
      await h.engine.playTracks(h.tracks.sublist(0, 3));
      // The stream stalls: the platform player says it is buffering, and then the server goes away.
      h.backend.emitState(const BackendState(
          playing: true, processing: BackendProcessing.buffering));
      h.serverUp = false;
      h.backend.failCurrent();
      await h.settle();

      expect(h.backend.state.playing, isFalse, reason: 'it waits');
      expect(h.engine.snapshot.isLoading, isFalse,
          reason:
              'the wait has given the load up: the lock screen must not spin for ever');
      await h.dispose();
    });
  });
}
