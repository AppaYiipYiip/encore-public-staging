import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../app/navigation.dart';
import '../../app/providers.dart';
import '../../app/session.dart';
import '../../core/logger.dart';
import '../../core/result.dart';
import '../../data/encore/encore_api.dart';
import '../../data/encore/encore_live.dart';
import '../../data/jam/jam_clock.dart';
import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../common/format.dart';
import 'jam_songs.dart';

/// This phone's Encore server (the phone's row of it, and its API), when it is signed in there as a device (a Jam's calls take nothing else).
final jamApiProvider =
    FutureProvider<({int server, EncoreApi api})?>((ref) async {
  final session = await ref.watch(sessionProvider.future);
  final api = session?.encoreApi;
  if (session == null || api == null || session.device == null) return null;
  return (server: session.server.id, api: api);
});

/// How soon the server is asked again what it offers, when it could not be asked ([jamAskWait] makes it longer each time).
final jamAskAgainProvider =
    Provider<Duration>((ref) => const Duration(seconds: 15));

/// How long to wait after [unanswered] questions in a row got no answer: [first], then twice that, then four times and no longer.
Duration jamAskWait(Duration first, int unanswered) =>
    first * (1 << (unanswered - 1).clamp(0, 2));

/// What is known of the servers asked, kept across the rebuilds of [jamServerProvider].
class _JamAsked {
  /// The servers (the phone's rows of them: a session is rebuilt, with a new API, while the server stays the same) that said they keep Jams.
  /// A server does not lose Jam while the app runs, so it is not asked again: no answer (the network has just changed) must never turn into
  /// "no Jam" in the middle of one.
  final Set<int> keeps = {};

  /// The servers that also take invitations into a Jam.
  final Set<int> invites = {};

  /// Questions in a row that got no answer, by server.
  final Map<int, int> unanswered = {};
}

final _jamAskedProvider = Provider<_JamAsked>((ref) => _JamAsked());

/// The Jam's calls on the server this phone is on, when it lists the feature `jam` (docs/17). Asked again when the network changes, and
/// until the server has answered: no answer is not "no Jam" (right after a start, or away from home, the phone may still be trying an
/// address that does not answer).
final jamServerProvider = FutureProvider<JamServer?>((ref) async {
  ref.watch(networkKindProvider);
  final first = ref.watch(jamAskAgainProvider);
  final asked = ref.watch(_jamAskedProvider);
  final here = await ref.watch(jamApiProvider.future);
  if (here == null) return null;
  final (:server, :api) = here;
  if (asked.keeps.contains(server)) {
    return EncoreJamServer(api, canInvite: asked.invites.contains(server));
  }
  final result = await api.info();
  if (!ref.mounted) return null;
  final info = result.valueOrNull;
  if (info == null) {
    final unanswered = (asked.unanswered[server] ?? 0) + 1;
    asked.unanswered[server] = unanswered;
    final wait = jamAskWait(first, unanswered);
    Log.info('jam',
        'could not ask the server what it offers (${result.failureOrNull?.message}); asking again in ${wait.inSeconds} s');
    final timer = Timer(wait, ref.invalidateSelf);
    ref.onDispose(timer.cancel);
    return null;
  }
  asked.unanswered.remove(server);
  Log.info('jam', 'the server keeps Jams: ${info.hasJam}');
  if (!info.hasJam) return null;
  asked.keeps.add(server);
  if (info.hasJamInvite) asked.invites.add(server);
  return EncoreJamServer(api, canInvite: info.hasJamInvite);
});

/// The server this phone is on has not answered what it offers yet. That is not "it keeps no Jam", and the Jam page says which of the two it is.
final jamUnansweredProvider = Provider<bool>((ref) {
  // Looked at again whenever the question is.
  ref.watch(jamServerProvider);
  final here = ref.watch(jamApiProvider).value;
  return here != null &&
      ref.watch(_jamAskedProvider).unanswered.containsKey(here.server);
});

/// The live channel, as the Jam uses it (tests replace it).
abstract interface class JamChannel {
  /// The phone's row of the server this channel goes to: a new channel to the same server carries on the same Jam.
  int get server;
  Stream<LiveEvent> get events;
  Stream<bool> get connection;
  bool get isConnected;
  bool send(Map<String, Object?> message);

  /// While [needed] (this phone is in a Jam) the channel is held also when the app is not in front (B-156).
  void keep(bool needed);

  /// The server has just answered another way: a channel that is down is tried again now.
  void hurry();
}

class _LiveJamChannel implements JamChannel {
  _LiveJamChannel(this._session, this._live, this.server);
  final ServerSession _session;
  final EncoreLive _live;
  @override
  final int server;
  @override
  Stream<LiveEvent> get events => _live.events;
  @override
  Stream<bool> get connection => _live.connection;
  @override
  bool get isConnected => _live.isConnected;
  @override
  bool send(Map<String, Object?> message) => _live.send(message);
  @override
  void keep(bool needed) => _session.needLiveLine(LineNeed.jam, needed);
  @override
  void hurry() => _live.hurry();
}

final jamChannelProvider = Provider<JamChannel?>((ref) {
  final session = ref.watch(sessionProvider.select((s) => s.value));
  final live = session?.live;
  return session == null || live == null
      ? null
      : _LiveJamChannel(session, live, session.server.id);
});

/// Keeps the phone's media service in the foreground while this phone is a speaker of a Jam (B-156); the app wires it to the media session.
final jamForegroundProvider =
    Provider<void Function(bool held)>((ref) => (_) {});

/// While this phone is in a Jam and its channel is down, how often the server is asked about the Jam instead (B-156, B-158): a frame only
/// makes things faster, and a phone that cannot hear any must still find out.
final jamDeafAskProvider =
    Provider<Duration>((ref) => const Duration(seconds: 5));

/// This phone's device id on its server, once it has signed in.
final jamDeviceIdProvider = Provider<String? Function()>(
    (ref) => () => ref.read(sessionProvider).value?.encoreApi?.deviceId);

/// The clock of a Jam over a channel (tests replace it).
final jamClockProvider =
    Provider<JamClockSync Function(bool Function(Map<String, Object?>))>(
        (ref) => (send) => JamClockSync(send: send));

/// How long to wait for the shared clock before starting or joining: after it, the Jam is entered and sound waits for the clock.
const Duration kJamClockWait = Duration(seconds: 3);

/// What this phone can do in a Jam.
const JamCan kJamCan = JamCan(nudge: true);

enum JamPhase { none, connecting, active, ended }

/// What the person's Jam is right now.
@immutable
class JamSession {
  const JamSession({
    this.phase = JamPhase.none,
    this.jam,
    this.deviceId,
    this.you,
    this.code,
    this.reconnecting = false,
    this.message,
    this.why,
    this.wasCurrent = const {},
    this.together,
  });

  final JamPhase phase;

  /// The Jam as the server last said it (kept after it ended, for the ended page).
  final JamSnapshot? jam;
  final String? deviceId;

  /// This person, as the Jam names them.
  final JamIdent? you;

  /// What others type to join: known to whoever started it or asked for a new one, and to whoever typed it.
  final String? code;

  /// The connection dropped and the app is listening again.
  final bool reconnecting;

  /// A sentence to show once (why something did not work, or that it is over).
  final String? message;
  final JamEndReason? why;

  /// On the ended page: the entries this phone saw as the Jam's current song.
  final Set<int> wasCurrent;

  /// On the ended page: how long this phone was in the Jam with somebody else, when that can be said.
  final Duration? together;

  /// The songs of a Jam that is over, in the list's order, each once: up to where the Jam stood, and any this phone saw as the current song
  /// after that (a Jam that repeats has been past its end). What was never reached is not listed: a Jam can start with 500 songs.
  List<JamEntry> get played {
    final snapshot = jam;
    if (snapshot == null) return const [];
    final listed = <String>{};
    return [
      for (final (at, entry) in snapshot.queue.indexed)
        if ((at <= snapshot.index || wasCurrent.contains(entry.entry)) &&
            listed.add(entry.ref))
          entry
    ];
  }

  bool get _attached => deviceId != null && jam?.device(deviceId!) != null;

  /// THIS device is in the Jam.
  bool get inJam => phase == JamPhase.active && _attached;

  /// The Jam has a song or a second person. One that has neither is only a code on the Jam page: opening the page makes such a Jam, and it
  /// must change nothing that plays.
  bool get inUse {
    final snapshot = jam;
    return snapshot != null &&
        (snapshot.queue.isNotEmpty || snapshot.members.length > 1);
  }

  /// The Jam has this phone's player: in it and in use. What plays, what the buttons press and what a menu says follow this.
  bool get live => inJam && inUse;

  /// Alone in an empty Jam of one's own: it can be given up for a friend's.
  bool get ownEmpty => inJam && isHost && !inUse;

  /// This device is in it as a speaker, sounding now or not.
  bool get speaks => live && (myDevice?.plays ?? false);

  /// The person is in a Jam on another device.
  bool get elsewhere => phase == JamPhase.active && !_attached;

  JamMember? get me {
    final snapshot = jam;
    if (snapshot == null) return null;
    for (final m in snapshot.members) {
      if (m.person == you) return m;
    }
    return deviceId == null ? null : snapshot.memberWith(deviceId!);
  }

  JamDevice? get myDevice => deviceId == null ? null : jam?.device(deviceId!);

  bool get isHost => me?.isHost ?? false;

  /// This phone makes sound in the Jam.
  bool get iSound => inJam && jam!.sounds(deviceId!);

  JamSession copyWith(
          {JamSnapshot? jam,
          bool? reconnecting,
          Object? message = _keep,
          Object? code = _keep}) =>
      JamSession(
        phase: phase,
        jam: jam ?? this.jam,
        deviceId: deviceId,
        you: you,
        // A code replaced elsewhere is not shown again.
        code: identical(code, _keep)
            ? (jam != null &&
                    this.jam != null &&
                    jam.codeRev != this.jam!.codeRev
                ? null
                : this.code)
            : code as String?,
        reconnecting: reconnecting ?? this.reconnecting,
        message: identical(message, _keep) ? this.message : message as String?,
        why: why,
        wasCurrent: wasCurrent,
        together: together,
      );
}

const Object _keep = Object();

/// The sentence for why a Jam is over for this phone.
String jamOverSentence(JamEndReason? why) => switch (why) {
      JamEndReason.removed => 'You were removed from the Jam.',
      JamEndReason.idle =>
        'The Jam ended: nobody used it for six hours. Its code no longer works.',
      JamEndReason.left => 'You left the Jam.',
      _ => 'The Jam is over.',
    };

/// Said when a Jam is made for a person whose last one is gone and who was not told (it ended while the app was closed, or nobody had used
/// it). Why it is gone cannot be known: the server keeps nothing of an ended Jam.
const String kJamNewInstead =
    'You are not in your last Jam any more. This is a new one, with a new code.';

/// Why this phone is silent because the Jam plays only on another device; null when that is not why.
String? jamOnlyElsewhereSentence(
    JamSnapshot jam, JamDevice mine, JamIdent? me) {
  final one = jam.oneDevice;
  if (one == null || one == mine.device) return null;
  final owner = jam.memberWith(one.id);
  final name = jam.device(one.id)?.name;
  if (owner == null || name == null) return null;
  return owner.person == me
      ? 'Quiet for now: the Jam plays only on your $name.'
      : "Quiet for now: the Jam plays only on ${owner.name}'s $name.";
}

const String kJamRemoteSentence = 'This phone is a remote.';

/// How long a Jam was shared, as the ended page says it (a minute or more).
String jamTogetherSentence(Duration together) {
  final minutes = together.inMinutes;
  final parts = [
    if (minutes >= 60) plural(minutes ~/ 60, 'hour'),
    if (minutes % 60 != 0) plural(minutes % 60, 'minute'),
  ];
  return 'You listened together for ${parts.join(' ')}.';
}

/// A typed code the way the server writes it (five, a dash, five), to be shown and passed on; anything else as typed.
String jamCodeShown(String typed) {
  final upper = typed.toUpperCase();
  final bare = upper.replaceAll(RegExp(r'[\s-]'), '');
  return bare.length == 10
      ? '${bare.substring(0, 5)}-${bare.substring(5)}'
      : upper;
}

/// Whether Home offers Jam: where the server has it, or while the person is already in one (so a Jam is never lost from sight).
bool jamEntryShown({required bool serverHasIt, required bool inOne}) =>
    serverHasIt || inOne;

final jamEntryShownProvider = Provider<bool>((ref) => jamEntryShown(
      serverHasIt: ref.watch(jamServerProvider.select((s) => s.value != null)),
      inOne: ref.watch(
          jamControllerProvider.select((jam) => jam.phase == JamPhase.active)),
    ));

/// The person's Jam: start or join, show what the server says, send presses, listen again after a drop. It applies no rules of its own
/// (B-20): the server's state is the only truth.
class JamController extends Notifier<JamSession> {
  JamClockSync? _clock;
  JamChannel? _channel;
  StreamSubscription<LiveEvent>? _events;
  StreamSubscription<bool>? _connection;
  bool _entering = false;
  DateTime? _lastLook;

  /// Asks about the Jam while this phone is in one and the channel is down.
  Timer? _deaf;

  /// Whether the media service was last asked to stay.
  bool _held = false;

  /// One entry for every question about the person's Jam that is on its way: the Jams heard to be over since it was asked.
  final List<Set<String>> _asking = [];

  /// The entries that were the current song while this phone was in the Jam it follows.
  final Set<int> _wasCurrent = {};

  /// When the person started or joined that Jam on this phone; null for one found again after the app was started in the middle of it.
  DateTime? _since;

  /// Somebody else was in it at some time.
  bool _company = false;

  /// It has had a song or a second person while this phone was in it: only such a Jam has an ending worth a page.
  bool _used = false;

  bool _opening = false;

  /// While this phone is in the Jam and cannot hear it: since when. An end learned afterwards may have come at any time since.
  DateTime? _unheardSince;

  @override
  JamSession build() {
    _channel = null;
    _entering = false;
    // One clock for as long as this controller lives: it asks over whatever channel there is now.
    final clock = ref
        .read(jamClockProvider)((message) => _channel?.send(message) ?? false);
    _clock = clock;
    ref.onDispose(() {
      _unhear();
      _deaf?.cancel();
      _deaf = null;
      clock.stop();
    });
    listenSelf((before, next) {
      if ((before?.inJam ?? false) != next.inJam) _holdTheLine();
      // A Jam worth telling about when it is gone: it has songs or company, or this phone has its code.
      if (next.inJam && (next.inUse || next.code != null)) {
        unawaited(_rememberJam(next.jam!.id));
      }
      final code = next.code;
      final id = next.jam?.id;
      if (code != null && id != null && code != before?.code) {
        unawaited(_keepCode(id, code, next.jam!.codeRev));
      }
      if (next.speaks != _held) {
        _held = next.speaks;
        ref.read(jamForegroundProvider)(_held);
      }
    });
    // Listened to, not watched: another channel must not mean another, empty Jam.
    ref.listen(jamChannelProvider, (_, next) => _changeTo(next));
    final channel = ref.read(jamChannelProvider);
    if (channel != null) {
      _hear(channel);
      if (channel.isConnected) scheduleMicrotask(refresh);
    }
    return const JamSession();
  }

  void _hear(JamChannel channel) {
    _channel = channel;
    _events = channel.events.listen(_onEvent);
    _connection = channel.connection.listen(_onConnection);
  }

  void _unhear() {
    unawaited(_events?.cancel());
    unawaited(_connection?.cancel());
    _events = null;
    _connection = null;
  }

  /// There is another channel, or none. To the SAME server (its session was built again: a server update, an address, signing in again) the
  /// Jam goes on and the phone keeps sounding while the channel comes up. Another server, or signed out: the Jam is not this one's.
  void _changeTo(JamChannel? next) {
    final before = _channel;
    final same = before != null && next != null && before.server == next.server;
    _unhear();
    if (!same) {
      _channel = null;
      _entering = false;
      _clock?.stop();
      state = const JamSession();
    }
    if (next == null) {
      _holdTheLine();
      return;
    }
    _hear(next);
    _holdTheLine();
    if (next.isConnected) {
      scheduleMicrotask(() => _onConnection(true));
    } else if (state.phase == JamPhase.active) {
      state = state.copyWith(reconnecting: true);
    }
  }

  // ------------------------------------------------------------ what arrives

  void _onEvent(LiveEvent event) {
    switch (JamFrame.of(event.type, event.data)) {
      case final JamClockFrame frame:
        _clock?.onFrame(frame);
      case JamStateFrame(:final jam):
        if (state.phase == JamPhase.active) _apply(jam);
      case JamEndedFrame(:final id, :final why):
        for (final over in _asking) {
          over.add(id);
        }
        if (state.phase == JamPhase.active && state.jam?.id == id) {
          _unheardSince = null; // heard as it happened
          _over(why);
        }
      case null:
        if (event.type == 'jam.declined') {
          // Said to whoever invited, once: never a piece of news of its own.
          if (state.jam?.id == event.data['id']) {
            say('${event.data['name']} declined your invitation.');
          }
        } else if (event.type == 'resync') {
          unawaited(refresh());
        } else if ((event.type == 'device.takeover' ||
                event.type == 'playback.changed') &&
            !state.inJam) {
          // The person may have started or joined a Jam on another device (that device is not sent anything of it here).
          final last = _lastLook;
          if (last == null ||
              DateTime.now().difference(last) > const Duration(seconds: 10)) {
            unawaited(refresh());
          }
        }
    }
  }

  /// In a Jam the channel is held also with the app out of sight, and while it is down the server is asked instead.
  void _holdTheLine() {
    final channel = _channel;
    final inJam = state.inJam;
    channel?.keep(inJam);
    if (inJam && !(channel?.isConnected ?? false)) {
      _unheardSince ??= _now();
      _deaf ??= Timer.periodic(
          ref.read(jamDeafAskProvider), (_) => unawaited(refresh()));
    } else {
      _deaf?.cancel();
      _deaf = null;
    }
  }

  void _onConnection(bool up) {
    _holdTheLine();
    if (up) {
      // The server answers now: whatever could not be asked of it before is asked again.
      if (ref.read(jamServerProvider).value == null) {
        ref.invalidate(jamServerProvider);
      }
      if (state.inJam) _clock?.start();
      unawaited(refresh());
    } else if (state.phase == JamPhase.active) {
      state = state.copyWith(reconnecting: true);
    }
  }

  /// A snapshot of the Jam this phone is in: shown when it is newer.
  void _apply(JamSnapshot jam) {
    final current = state.jam;
    if (current == null || current.id != jam.id || jam.rev <= current.rev) {
      if (state.reconnecting && current?.id == jam.id) {
        state = state.copyWith(reconnecting: false);
      }
      return;
    }
    state = state.copyWith(jam: jam, reconnecting: false);
    _unheardSince = null;
    _note();
    _follow();
  }

  DateTime _now() => ref.read(clockProvider).now();

  /// What the ended page will need of the Jam, noted while this phone is in it.
  void _note() {
    final jam = state.jam;
    if (!state.inJam || jam == null) return;
    final current = jam.current;
    if (current != null) _wasCurrent.add(current.entry);
    if (jam.members.length > 1) _company = true;
    if (state.inUse) _used = true;
  }

  /// Another Jam, or this one entered anew: nothing noted before is about it.
  void _forget() {
    _wasCurrent.clear();
    _since = null;
    _company = false;
    _used = false;
    _unheardSince = null;
  }

  /// How long this phone was in the Jam with somebody else; null when that cannot be said truthfully: the app was started in the middle of
  /// it, nobody else came, it ended because nobody used it (the six hours were not listened), or it was under a minute.
  Duration? _together(JamEndReason? why) {
    final since = _since;
    if (since == null || !_company || why == JamEndReason.idle) return null;
    final long = (_unheardSince ?? _now()).difference(since);
    return long.inMinutes < 1 ? null : long;
  }

  /// What a call, or asking, answered: the one way to move to another Jam.
  void _take(JamAnswer answer, {String? code}) {
    final jam = answer.jam;
    if (jam == null) {
      if (state.phase == JamPhase.active) _over(null);
      return;
    }
    if (jam.ended) {
      _over(JamEndReason.hostLeft, last: jam);
      return;
    }
    final same = state.phase == JamPhase.active && state.jam?.id == jam.id;
    final newest = same && state.jam!.rev > jam.rev ? state.jam! : jam;
    if (!same) _forget();
    state = JamSession(
      phase: JamPhase.active,
      jam: newest,
      deviceId: ref.read(jamDeviceIdProvider)(),
      you: answer.you ?? (same ? state.you : null),
      code: code ??
          answer.code ??
          (same && state.jam!.codeRev == newest.codeRev ? state.code : null),
      message: state.message,
    );
    // The server has just said the Jam goes on.
    _unheardSince =
        state.inJam && !(_channel?.isConnected ?? false) ? _now() : null;
    _note();
    _follow();
  }

  /// The clock runs while this device is in the Jam.
  void _follow() {
    final clock = _clock;
    if (clock == null) return;
    if (!state.inJam) {
      clock.stop();
      return;
    }
    clock.playing = state.jam!.playing;
    if (!clock.isRunning) clock.start();
  }

  /// The Jam is over for this person. A phone that was in it shows the ended page; one that only offered it ("Your Jam is on ...") just
  /// stops offering it.
  void _over(JamEndReason? why, {JamSnapshot? last}) {
    _clock?.stop();
    final id = last?.id ?? state.jam?.id;
    // The person knows, when the end page is shown or they did it. Else (nobody used it: nothing is shown) the next Jam made says so.
    final shown =
        !state.elsewhere && (_used || (last?.queue.isNotEmpty ?? false));
    if (id != null && (shown || why != null && why != JamEndReason.idle)) {
      unawaited(_forgetJam(id));
    }
    if (state.elsewhere) {
      state = JamSession(message: state.message);
      return;
    }
    // A Jam nobody ever used (the page made it) just stops being there.
    if (!_used && !(last?.queue.isNotEmpty ?? false)) {
      state = const JamSession();
      return;
    }
    state = JamSession(
      phase: JamPhase.ended,
      jam: last ?? state.jam,
      deviceId: state.deviceId,
      you: state.you,
      why: why,
      message: jamOverSentence(why),
      wasCurrent: Set.unmodifiable(_wasCurrent),
      together: _together(why),
    );
  }

  /// Asks the server which Jam the person is in (after every reconnect, and when told to).
  Future<void> refresh() async {
    _lastLook = DateTime.now();
    final server = await ref.read(jamServerProvider.future);
    if (server == null || !ref.mounted) return;
    final over = <String>{};
    _asking.add(over);
    final Result<JamAnswer> result;
    try {
      result = await server.current();
    } finally {
      _asking.remove(over);
    }
    if (!ref.mounted || _entering) return;
    final answer = result.valueOrNull;
    if (answer == null) {
      Log.debug('jam', 'could not ask for the Jam: ${result.failureOrNull}');
      return;
    }
    // The answer may have been read before the end that was heard meanwhile: asked again.
    if (over.contains(answer.jam?.id)) return refresh();
    // The server answers: a channel that is down need not sit out its wait.
    final channel = _channel;
    if (channel != null && !channel.isConnected) channel.hurry();
    if (state.reconnecting) state = state.copyWith(reconnecting: false);
    _take(answer);
  }

  // ------------------------------------------------------------ what a person does

  /// Starts an empty Jam this phone hosts: nothing of this phone's own queue, playlist or current song goes into it (P4-02 R1).
  Future<void> start() => _enter(_startOne);

  Future<Result<JamAnswer>> _startOne(JamServer server) =>
      server.start(plays: true, ready: true, can: kJamCan);

  /// The Jam page was opened: the person sees their Jam with its code, an empty one if they have none. Nothing that plays is touched until
  /// the Jam is in use (see [JamSession.live]). An empty Jam has nothing to follow, so the shared clock is not waited for.
  Future<void> open() async {
    if (_opening) return;
    _opening = true;
    try {
      if (await ref.read(jamServerProvider.future) == null) return;
      if (state.phase == JamPhase.none) {
        // The person may be in one already, on this device or another.
        await refresh();
        if (!ref.mounted) return;
        if (state.phase == JamPhase.none) {
          // Read first: the new Jam takes its place.
          final last = await _lastJam();
          await _enter(_startOne, awaitClock: false);
          if (ref.mounted &&
              last != null &&
              state.inJam &&
              state.jam!.id != last) {
            say(kJamNewInstead);
          }
          return;
        }
      }
      // A Jam nobody uses, made on the person's other device: this one steps into it instead of asking about it.
      // Empty, so there is no music to keep step with: the shared clock is not waited for.
      if (state.elsewhere && !state.inUse) {
        final id = state.jam!.id;
        await _enter(
            (server) =>
                server.attach(id, plays: true, ready: true, can: kJamCan),
            fromElsewhere: true,
            awaitClock: false);
      }
      if (ref.mounted) await _findCode();
    } finally {
      _opening = false;
    }
  }

  static const _codeKey = 'jam.code';

  /// The server keeps only a code's fingerprint, so the phone that made or typed a code keeps it: it is still shown after the app was
  /// closed, and a code already given to a friend goes on working.
  Future<void> _keepCode(String jam, String code, int codeRev) async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setStringList(_codeKey, [jam, code, '$codeRev']);
    } on Object catch (error) {
      Log.debug('jam', 'the code could not be kept: $error');
    }
  }

  Future<String?> _keptCode(String jam, int codeRev) async {
    try {
      final kept =
          (await SharedPreferences.getInstance()).getStringList(_codeKey);
      return kept != null &&
              kept.length == 3 &&
              kept[0] == jam &&
              kept[2] == '$codeRev'
          ? kept[1]
          : null;
    } on Object catch (error) {
      Log.debug('jam', 'the code could not be read: $error');
      return null;
    }
  }

  /// The Jam this phone was last in, on the server it is on: kept so that one that went while the app was closed, or that nobody used, is
  /// not silently replaced by another with another code.
  String? get _lastKey =>
      _channel == null ? null : 'jam.last.${_channel!.server}';

  Future<void> _rememberJam(String jam) async {
    final key = _lastKey;
    if (key == null) return;
    try {
      await (await SharedPreferences.getInstance()).setString(key, jam);
    } on Object catch (error) {
      Log.debug('jam', 'the Jam could not be kept: $error');
    }
  }

  Future<String?> _lastJam() async {
    final key = _lastKey;
    if (key == null) return null;
    try {
      return (await SharedPreferences.getInstance()).getString(key);
    } on Object catch (error) {
      Log.debug('jam', 'the last Jam could not be read: $error');
      return null;
    }
  }

  Future<void> _forgetJam(String jam) async {
    final key = _lastKey;
    if (key == null) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      if (prefs.getString(key) == jam) await prefs.remove(key);
    } on Object catch (error) {
      Log.debug('jam', 'the Jam could not be forgotten: $error');
    }
  }

  /// Shows the code this phone kept. One it does not have (the Jam was made on another device) is never replaced by itself: the one
  /// given out must keep working, so the page says where it is and offers a new one.
  Future<void> _findCode() async {
    final jam = state.jam;
    if (!state.inJam || jam == null || state.code != null) return;
    final kept = await _keptCode(jam.id, jam.codeRev);
    if (!ref.mounted || state.jam?.id != jam.id || state.code != null) return;
    if (kept != null) state = state.copyWith(code: kept);
  }

  /// Why there is no server to ask about a Jam: one that has not answered is not one without Jam.
  String _noServer() => ref.read(jamUnansweredProvider)
      ? 'Your server has not answered yet.'
      : 'Your server does not have Jam yet. It needs an update.';

  /// Joins the Jam [code], however it is typed. `null` when that worked, else why not.
  Future<String?> join(String code) {
    final typed = code.trim();
    if (typed.isEmpty) {
      const why = 'Type the Jam\'s code.';
      state = state.copyWith(message: why);
      return Future.value(why);
    }
    if (state.ownEmpty) return _joinFromOwnEmpty(typed);
    return _enter(
        (server) => server.join(typed, plays: true, ready: true, can: kJamCan),
        code: jamCodeShown(typed));
  }

  /// From one's own empty Jam into a friend's. The server is asked first: it says "you are already in a Jam" only of a code that would let
  /// the person in, so a wrong code costs nothing. Only then is the own one given up.
  Future<String?> _joinFromOwnEmpty(String typed) async {
    final own = state.jam!.id;
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return _noServer();
    if (_entering) return 'Still joining.';
    _entering = true;
    try {
      Future<Result<JamAnswer>> ask() =>
          server.join(typed, plays: true, ready: true, can: kJamCan);
      var result = await ask();
      final refused = result.failureOrNull;
      if (refused is ServerFailure && refused.code == 'conflict') {
        final left = await server.leave(own);
        if (left.failureOrNull == null) {
          result = await ask();
          // Their Jam went away in between: the own one is gone too, and the page offers a new one.
          if (result.valueOrNull == null && ref.mounted) {
            state = const JamSession();
          }
        }
      }
      if (!ref.mounted) return null;
      final answer = result.valueOrNull;
      if (answer == null) return result.failureOrNull!.message;
      _forget();
      state = const JamSession();
      _take(answer, code: jamCodeShown(typed));
      if (state.inJam) _since = _now();
      return null;
    } finally {
      _entering = false;
    }
  }

  /// This device joins the Jam the person is in on another one: as a remote unless asked to play.
  Future<void> attachHere({bool plays = false}) async {
    final id = state.jam?.id;
    if (!state.elsewhere || id == null) return;
    await _enter(
        (server) => server.attach(id, plays: plays, ready: true, can: kJamCan),
        fromElsewhere: true);
  }

  Future<String?> _enter(
    Future<Result<JamAnswer>> Function(JamServer server) call, {
    String? code,
    bool fromElsewhere = false,
    bool awaitClock = true,
  }) async {
    // Said, never silent: the join dialog reads "nothing to say" as "joined".
    if (_entering) return 'Still joining.';
    if (state.inJam) return 'You are already in a Jam. Leave it first.';
    _entering = true;
    final before = state;
    try {
      if (!fromElsewhere) {
        state = const JamSession(phase: JamPhase.connecting);
      }
      final server = await ref.read(jamServerProvider.future);
      if (server == null) {
        final why = _noServer();
        state = JamSession(message: why);
        return why;
      }
      // The clock first, so that a Jam joined while it plays can be followed at once.
      final clock = _clock;
      if (clock != null) {
        clock.start();
        if (awaitClock) await clock.whenReady(kJamClockWait);
      }
      final result = await call(server);
      if (!ref.mounted) return null;
      final answer = result.valueOrNull;
      if (answer == null) {
        clock?.stop();
        final failure = result.failureOrNull!;
        state = fromElsewhere
            ? before.copyWith(message: failure.message)
            : JamSession(message: failure.message);
        // An offer that is refused is out of date: the server is asked what is true.
        if (fromElsewhere &&
            (failure is NotFoundFailure ||
                failure is ServerFailure && failure.code == 'forbidden')) {
          unawaited(refresh());
        }
        return failure.message;
      }
      _forget();
      state = const JamSession();
      _take(answer, code: code);
      if (state.inJam) _since = _now();
      return null;
    } finally {
      _entering = false;
    }
  }

  /// Comes into the Jam of an invitation, without a code. `null` when that worked, else why not (which has been said).
  Future<String?> accept(String id) async {
    if (state.phase != JamPhase.active) await refresh();
    if (!ref.mounted) return null;
    if (state.inJam && state.jam?.id == id) return null;
    // A Jam of one's own that nobody uses is given up for a friend's, as with a code (the server does the giving up).
    if (state.phase == JamPhase.active && !state.inUse) {
      state = const JamSession();
    }
    final why = await _enter(
        (server) => server.accept(id, plays: true, ready: true, can: kJamCan));
    if (!ref.mounted) return why;
    if (why != null) {
      if (state.message != why) say(why);
      unawaited(refresh());
    }
    return why;
  }

  Future<void> decline(String id) async {
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return;
    final result = await server.decline(id);
    if (ref.mounted && result.failureOrNull != null) {
      say(result.failureOrNull!.message);
    }
  }

  /// The people of the server who are not in this Jam; `null` when they could not be asked for (said).
  Future<List<JamGuest>?> invitable() async {
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return null;
    final result = await server.people();
    if (!ref.mounted) return null;
    final all = result.valueOrNull;
    if (all == null) {
      say(result.failureOrNull!.message);
      return null;
    }
    final inside = {
      for (final m in state.jam?.members ?? const <JamMember>[]) m.person.id
    };
    return [
      for (final p in all)
        if (!inside.contains(p.id)) p
    ];
  }

  /// Asks [person] into this Jam; `true` when the server took it.
  Future<bool> invite(String person) async {
    final id = state.jam?.id;
    if (!state.inJam || id == null) return false;
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return false;
    final result = await server.invite(id, person);
    if (ref.mounted && result.failureOrNull != null) {
      say(result.failureOrNull!.message);
    }
    return result.failureOrNull == null;
  }

  /// Sends a press; `true` when the server took it. A press that arrived late changes nothing and is not an error. A network failure is tried
  /// once more with the same id, so that it can only do one thing.
  Future<bool> send(JamCommand command) async {
    final jam = state.jam;
    if (!state.inJam || jam == null) return false;
    // The moment of the press: what the other phones' player logs are measured from (US-66).
    Log.debug('jam', 'press ${command.op} rev ${jam.rev}');
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return false;
    // A person's song into an empty Jam starts it (a list still arriving, `queued: false`, does not).
    final starts = command.op == 'add' &&
        command.json['queued'] != false &&
        jam.queue.isEmpty;
    final press = server.press(command, baseRev: jam.rev);
    var result = await server.send(jam.id, press);
    if (result.failureOrNull is NetworkFailure) {
      result = await server.send(jam.id, press);
    }
    if (!ref.mounted) return false;
    final answer = result.valueOrNull;
    if (answer == null) {
      final failure = result.failureOrNull!;
      say(failure.message);
      if (failure is NotFoundFailure) unawaited(refresh());
      return false;
    }
    if (state.jam?.id == jam.id) {
      _take(answer);
      // A server from before it starts such a song itself leaves it paused: Play is pressed for the person.
      // Removal: when the oldest server the app supports has the rule (board note on P4-02).
      final now = state.jam;
      if (starts && now != null && now.queue.isNotEmpty && !now.playing) {
        await send(JamCommand.play());
      }
    }
    return true;
  }

  Future<bool> _change(
      Future<Result<JamAnswer>> Function(JamServer server, String jam)
          call) async {
    final id = state.jam?.id;
    if (!state.inJam || id == null) return false;
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return false;
    final result = await call(server, id);
    if (!ref.mounted) return false;
    final answer = result.valueOrNull;
    if (answer == null) {
      say(result.failureOrNull!.message);
      return false;
    }
    if (state.jam?.id == id) _take(answer);
    return true;
  }

  /// Whether this phone plays the Jam's music (turning it on turns it off on the person's other device).
  Future<bool> setPlaysHere(bool plays) =>
      _change((server, jam) => server.change(jam, plays: plays));

  /// A new code (the host): the old one stops working.
  Future<void> newCode() async {
    final jam = state.jam;
    if (jam == null) return;
    await send(JamCommand.newCode());
  }

  /// This device leaves (with the person's last device the person leaves; with the host the Jam ends). [everywhere]: the person leaves,
  /// with every device of theirs.
  Future<void> leave({bool everywhere = false}) async {
    final id = state.jam?.id;
    final inJam = state.inJam;
    _clock?.stop();
    state = const JamSession();
    if (!inJam || id == null) return;
    unawaited(_forgetJam(id));
    final server = await ref.read(jamServerProvider.future);
    if (server == null) return;
    final result = await server.leave(id, everywhere: everywhere);
    if (!ref.mounted) return;
    final answer = result.valueOrNull;
    if (answer == null) {
      state = JamSession(message: result.failureOrNull!.message);
      unawaited(refresh());
    } else if (answer.jam != null && !answer.jam!.ended) {
      _take(answer); // the person is still in it, on another device
    }
  }

  /// The host ends the Jam for everybody.
  Future<void> end() => send(JamCommand.end());

  /// Puts a song a person picked into the Jam (Search's adding mode), as "Add to queue" does: with `end`, behind the current song and
  /// what was added before. Its ref is asked of the server when this phone has none. `true` when the server took it; a refusal is said.
  Future<bool> addSong(JamWanted wanted, {String at = 'end'}) async {
    if (!state.inJam || state.jam == null) return false;
    final api = (await ref.read(sessionProvider.future))?.encoreApi;
    final refs = api == null ? null : await jamRefs(api, [wanted]);
    if (refs == null || refs.isEmpty) {
      say('Could not add that song just now. Try again.');
      return false;
    }
    return send(JamCommand.add(refs.first, at, queued: true));
  }

  /// The ended page was read.
  void close() {
    if (state.phase == JamPhase.ended) state = const JamSession();
  }

  void say(String message) => state = state.copyWith(message: message);

  void dismissMessage() {
    if (state.message != null) state = state.copyWith(message: null);
  }

  // ------------------------------------------------------------ the clock

  bool get clockReady => _clock?.isReady ?? false;

  int serverNowMs() =>
      _clock?.serverNow() ?? DateTime.now().millisecondsSinceEpoch;

  /// Where the Jam's clock stands in the current song, however long the song is listed: what a player follows.
  int clockPositionMs() => state.jam?.positionAt(serverNowMs()) ?? 0;

  /// The same, never past the song's listed length: what is shown.
  int positionNowMs() {
    final at = clockPositionMs();
    final length = state.jam?.current?.song.durationMs;
    return length != null && at > length ? length : at;
  }

  bool get connected => _channel?.isConnected ?? false;
}

/// Whether the phone that plays is still getting the Jam's song.
class JamFlag extends Notifier<bool> {
  @override
  bool build() => false;

  // ignore: use_setters_to_change_properties
  void set(bool value) => state = value;
}

final jamLoadingProvider = NotifierProvider<JamFlag, bool>(JamFlag.new);

/// This phone stays silent although the Jam plays (headphones were unplugged); the player offers the way back.
final jamPausedHereProvider = NotifierProvider<JamFlag, bool>(JamFlag.new);

/// Whether Search is adding songs to the Jam (opened from the Jam page): there a tap adds the song to the Jam's queue and
/// plays nothing. It ends with the Jam, on Done, when a result opens an artist or album page, and when another tab is chosen, so Search
/// is an ordinary search the next time (P4-02 R3).
class JamAdding extends Notifier<bool> {
  @override
  bool build() {
    ref.listen(jamControllerProvider.select((jam) => jam.inJam), (_, inJam) {
      if (!inJam && state) state = false;
    });
    ref.listen(routeLocationProvider, (_, path) {
      if (path != '/search' && state) state = false;
    });
    return false;
  }

  void setAdding(bool adding) => state = adding;
}

final jamAddingProvider = NotifierProvider<JamAdding, bool>(JamAdding.new);

final jamControllerProvider =
    NotifierProvider<JamController, JamSession>(JamController.new);
