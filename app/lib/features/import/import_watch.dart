import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:meta/meta.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../app/app_in_front.dart';
import '../../app/providers.dart';
import '../../core/logger.dart';
import '../../data/encore/encore_api.dart';
import '../../data/encore/encore_models.dart';
import '../downloads/keep_providers.dart';

/// How often the server is asked while an import is still saving its songs, **on a server that does not say it pushes what it stores** (`import-kept`, N-43);
/// a server that does is never asked in between.
final importPollProvider =
    Provider<Duration>((ref) => const Duration(seconds: 10));

/// How long an import that has stopped changing is waited for: songs the server could not get never come, and a card that waited for them for ever
/// would be a lie told every time the app is opened. The same patience applies to an import the server still calls `running` (it is stuck: see
/// [ImportWatchState.stalled]): asking every few seconds for ever, in the background, would cost every phone its battery for nothing.
const Duration kImportPatience = Duration(minutes: 30);

/// An import older than this is history, not something that is being saved.
const Duration kImportRecent = Duration(hours: 24);

@immutable
class ImportWatchState {
  const ImportWatchState({
    this.imports = const [],
    this.saving = const {},
    this.stalled = const {},
    this.stoppedHere = const {},
  });

  final List<EncoreImport> imports;

  /// Imports whose songs are all found but not all kept by the server yet, and are still moving: the server stage of an import, which is the long
  /// part (tens of minutes for a long list) and the one nobody could see.
  final Set<String> saving;

  /// Imports the server calls running whose numbers have not changed for [kImportPatience]: a stuck import. It is not followed (no asking every few
  /// seconds, no card) until something about it changes.
  final Set<String> stalled;

  /// Imports the person stopped on THIS phone: ending one of these leaves no card (the person knows). Kept between runs (N-42).
  final Set<String> stoppedHere;
}

/// The person's imports, kept in step for the card of the downloads (docs/design S-95, P2-29); one instance for the whole app.
///
/// The server **pushes** `import.progress` (flat: `importId, state, total, matched, unmatched, pending, kept`) when a song of an import has been
/// matched and when an import is stopped, **and, from N-43, when its keeper stores a song** (it lists `import-kept` in `info.features` then). The watch
/// reads `GET imports` at the start, at every (re)connection and every return to the app (events only make it faster, never correct, as
/// `keep.progress` does) and takes the pushes as they come. **Only on a server that does not list `import-kept`** (every older image: `kept` moves silently
/// after the matching) does it also ask again every [importPollProvider], and then **only while an import is still running or saving and has moved in
/// the last [kImportPatience]**. Idle, or stuck, it asks nothing; a push or a look that finds a change makes it follow the import again.
final importWatchProvider =
    NotifierProvider<ImportWatch, ImportWatchState>(ImportWatch.new);

class ImportWatch extends Notifier<ImportWatchState> {
  EncoreApi? _api;
  int _generation = 0;
  Timer? _timer;

  /// What the server's `info` said about `import-kept`, once it was read (`null` until then, and when it could not be read: the phone asks, the safe way).
  bool? _pushesKept;
  final Map<String, String> _seen = {};
  final Map<String, DateTime> _changedAt = {};

  static const _stoppedKey = 'encore.import.stoppedHere';
  bool _stoppedRead = false;

  @override
  ImportWatchState build() {
    final generation = ++_generation;
    _timer?.cancel();
    _pushesKept = null;
    _stoppedRead = false;
    _seen.clear();
    _changedAt.clear();
    final api = _api = ref.watch(keepApiProvider);
    ref.onDispose(() {
      _generation++;
      _timer?.cancel();
    });
    if (api == null) return const ImportWatchState();

    final subs = <StreamSubscription<Object?>>[
      ref.watch(keepEventsProvider).listen((event) {
        if (event.type == 'import.progress') {
          _onProgress(event.data, generation);
        }
      }),
      ref.watch(keepConnectionProvider).listen((up) {
        if (up) unawaited(resync());
      }),
    ];
    ref.onDispose(() {
      for (final s in subs) {
        unawaited(s.cancel());
      }
    });
    // Coming back to the app: what happened meanwhile (an import ended, one was stopped elsewhere) is read now.
    ref.listen(appInFrontProvider, (_, front) {
      if (front) unawaited(resync());
    });
    unawaited(resync());
    return const ImportWatchState();
  }

  /// Reads the list of imports now (the person has just started one, the line came back, the app came back).
  Future<void> resync() async {
    final api = _api;
    final generation = _generation;
    if (api == null) return;
    if (_pushesKept == null) {
      final info = (await api.info()).valueOrNull;
      if (generation != _generation) return;
      _pushesKept = info?.hasImportKept;
    }
    if (!_stoppedRead) {
      final kept = await _readStopped();
      if (generation != _generation) return;
      _stoppedRead = true;
      // Nothing kept, nothing to say: no new state for whoever watches.
      if (kept.isNotEmpty) _setStoppedHere({...kept, ...state.stoppedHere});
    }
    final result = await api.imports();
    if (generation != _generation) return;
    final list = result.valueOrNull;
    if (list == null) {
      Log.debug('import', 'imports not read: ${result.failureOrNull?.message}');
      _schedule();
      return;
    }
    _apply(list);
  }

  void _onProgress(Map<String, dynamic> data, int generation) {
    if (generation != _generation) return;
    final id = data['importId'];
    final known = [
      for (final i in state.imports)
        if (i.id == id) i
    ];
    if (id is! String || known.isEmpty) {
      // An import this phone has not heard of (started on another device): the list says what it is.
      unawaited(resync());
      return;
    }
    int count(String key, int fallback) {
      final v = data[key];
      return v is num ? v.toInt() : fallback;
    }

    final old = known.single;
    final next = old.withProgress(
      state: data['state'] is String ? data['state'] as String : old.state,
      total: count('total', old.total),
      matched: count('matched', old.matched),
      unmatched: count('unmatched', old.unmatched),
      pending: count('pending', old.pending),
      kept: count('kept', old.kept),
    );
    _apply([for (final i in state.imports) i.id == id ? next : i]);
  }

  void _apply(List<EncoreImport> list) {
    final now = ref.read(clockProvider).now();
    final saving = <String>{};
    final stalled = <String>{};
    for (final i in list) {
      final signature =
          '${i.state}|${i.matched}|${i.unmatched}|${i.pending}|${i.kept}';
      if (_seen[i.id] != signature) {
        _seen[i.id] = signature;
        _changedAt[i.id] = now;
      }
      final recent = i.createdAtMs <= 0 ||
          now.difference(DateTime.fromMillisecondsSinceEpoch(i.createdAtMs)) <
              kImportRecent;
      final moving = now.difference(_changedAt[i.id]!) < kImportPatience;
      if (i.state == 'done' && i.matched > i.kept && recent && moving) {
        saving.add(i.id);
      } else if (i.isRunning && !moving) {
        stalled.add(i.id);
      }
    }
    state = ImportWatchState(
      imports: list,
      saving: saving,
      stalled: stalled,
      stoppedHere: state.stoppedHere,
    );
    _schedule();
  }

  /// Asks again in a while, if anything is still going on; otherwise nothing is scheduled.
  void _schedule() {
    _timer?.cancel();
    _timer = null;
    final active = state.saving.isNotEmpty ||
        state.imports.any((i) => i.isRunning && !state.stalled.contains(i.id));
    if (!active || _api == null) return;
    // A server that tells what it stores is not asked in between, but the half hour of patience ([kImportPatience]) is judged only when the numbers are
    // applied, and with nobody asking nothing would apply them: an import whose last songs never come would be "saving" for as long as the app is in
    // front. So the phone looks at its OWN clock every [importPollProvider] and applies what it already has: no request, and it stops by itself as soon as
    // nothing is saving or running any more (N-43, found by the advisor's read of #137).
    if (_pushesKept ?? false) {
      _timer = Timer(ref.read(importPollProvider), () => _apply(state.imports));
      return;
    }
    _timer = Timer(ref.read(importPollProvider), () => unawaited(resync()));
  }

  /// Stops an import for the person. It is remembered as stopped HERE, so that its end leaves no card (a stop somewhere else does).
  Future<void> stop(String id) async {
    final api = _api;
    if (api == null) return;
    // What was kept before this run is read first, or writing would lose it.
    _setStoppedHere({...await _readStopped(), ...state.stoppedHere, id});
    // Written before the server is asked: a kill in between must not announce the person's own stop at the next start.
    await _writeStopped();
    final stopped = await api.stopImport(id);
    // The mark stays even when the answer was lost or refused: it silences only an import that the server says is stopped.
    if (stopped.isErr) {
      Log.debug('import', 'could not stop $id: ${stopped.failureOrNull}');
    }
    await resync();
  }

  void _setStoppedHere(Set<String> stoppedHere) {
    state = ImportWatchState(
      imports: state.imports,
      saving: state.saving,
      stalled: state.stalled,
      stoppedHere: stoppedHere,
    );
  }

  Future<List<String>> _readStopped() async {
    try {
      return (await SharedPreferences.getInstance())
              .getStringList(_stoppedKey) ??
          const [];
    } on Object catch (error) {
      Log.debug('import', 'stops made here were not remembered: $error');
      return const [];
    }
  }

  Future<void> _writeStopped() async {
    try {
      final all = state.stoppedHere.toList();
      // The newest 50: an import is over long before 50 more were stopped.
      await (await SharedPreferences.getInstance()).setStringList(
          _stoppedKey, all.sublist(all.length > 50 ? all.length - 50 : 0));
    } on Object catch (error) {
      Log.debug('import', 'stops made here were not remembered: $error');
    }
  }
}
