import 'dart:async';

import '../../core/logger.dart';
import '../../domain/download_card.dart';
import '../../domain/download_card_words.dart';

export '../../domain/download_card.dart'
    show CardKind, CardPost, DownloadCardSink, kRunningCardId, kResultCardId;

/// Decides WHEN the one card of the downloads is posted, refreshed, switched, ended (docs/design S-95, P2-29). No Flutter and no Riverpod: it is
/// handed the jobs and whether the app is in front, and talks to a [DownloadCardSink]; `download_card_wiring.dart` feeds it.
///
/// * **One card, one id.** While anything runs there is ONE running card on [kRunningCardId]: refreshed in place (never stacked), and only when it
///   changed. What is over is ONE result card on [kResultCardId]: the results of a look are added up, and a later result is added to the card
///   while it is still on screen (after it is dismissed, the next one starts fresh).
/// * **In front of the person (the app is open): the live card**, S-16's line word for word, posted with a time to live ([liveTimeout]) and re-posted
///   every [heartbeat] while nothing changes. A killed app refreshes nothing, so the card goes away by itself instead of showing numbers that stopped
///   being true.
/// * **Outside the app, with the keep-alive holding the process (N-40): the live progress card**, on the SAME id, kept up to date because the
///   copy is still going.
/// * **Outside the app, with nothing holding the process: the dated card**, on the SAME id, with no time to live: it says what the server had ready
///   and when, so that freezing when the process is killed leaves it true. No reason ("resting until", "waiting for Wi-Fi") is said then.
/// * Nothing is posted without the notification permission, and a card is never posted faster than [minGap] (the phone drops what comes faster).
class DownloadCardPresenter {
  DownloadCardPresenter({
    required DownloadCardSink sink,
    required DateTime Function() now,
    DownloadCardWords words = const DownloadCardWords(),
    ResultCardStore? memory,
    this.liveTimeout = const Duration(minutes: 3),
    this.heartbeat = const Duration(minutes: 1),
    this.minGap = const Duration(seconds: 1),
  })  : _sink = sink,
        _now = now,
        _words = words,
        _memory = memory;

  final DownloadCardSink _sink;
  final DateTime Function() _now;
  final DownloadCardWords _words;

  /// Where the result card's contents wait between runs; `null` is a run that keeps nothing (a test, a preview).
  final ResultCardStore? _memory;

  /// How long a live card lives when nothing refreshes it.
  final Duration liveTimeout;

  /// How often an unchanged live card is posted again (a third of [liveTimeout]: two refreshes can be lost before it would time out).
  final Duration heartbeat;
  final Duration minGap;

  final CardBar _bar = CardBar();
  List<CardJob> _jobs = const [];
  bool _foreground = true;
  bool _keepAlive = false;
  bool _disposed = false;

  /// What the running card says now (as last handed to the notification manager), or `null` when there is none.
  CardSpec? _shown;
  DateTime? _lastPostAt;
  Timer? _later;
  Timer? _beat;
  Future<void> _queue = Future<void>.value();

  /// The results the one result card names, by job: a second look adds to them (the same job never twice), and they start again once the
  /// card is gone.
  final Map<String, CardResult> _results = {};

  /// What was told of each job ([CardResult.mark]), kept in [_memory] between runs: the app started again, a download the back-off tried
  /// again, or a swiped card tells nothing twice (PB-43). A download's entry is dropped when the download is removed (downloading the same list
  /// again is a new story).
  Map<String, String>? _told;
  List<String>? _followed;

  /// Whose downloads the looks are about ([update]'s `account`), and whether that changed and the new account's list has not been read yet.
  String _account = '';
  bool _switching = false;

  /// What [_told] and [_results] are kept under: two accounts of one phone have the same key for Liked Songs.
  String _entry(String account, String key) =>
      account.isEmpty ? key : '$account\n$key';

  /// Whether the result card was really posted: only one that was can be "still on screen".
  bool _resultPosted = false;

  /// Looks at the jobs again. Completes when what this look asked for has been handed to the notification manager (a card held back to keep the
  /// pace completes later, by itself).
  ///
  /// [pinned] is every download the phone holds, by job key, or `null` while that list has not been read. Only it says that a download was
  /// removed: a job missing from one look proves nothing (a list that is loading again).
  ///
  /// [account] names whose downloads these are: what was told is remembered for each account by itself.
  Future<void> update({
    required List<CardJob> jobs,
    required bool foreground,
    Set<String>? pinned,
    String account = '',
    bool keepAlive = false,
  }) {
    if (_disposed) return _queue;
    if (account != _account) {
      _account = account;
      _switching = true;
      // Nothing of one account's jobs "ended" in the other's.
      _jobs = const [];
    }
    if (pinned != null) _switching = false;
    final results = resultsBetween(_jobs, jobs, _words);
    final left = foreground != _foreground || keepAlive != _keepAlive;
    // While the new account's list is being read, the jobs may still be the old one's.
    _jobs = _switching ? const [] : jobs;
    // The bar follows every look, the app in front or not: a job that ends while the app is left is still part of the card when it comes back.
    _bar.apply(jobs);
    _foreground = foreground;
    _keepAlive = keepAlive;
    if (pinned != null) {
      _enqueue(() => _forgetRemoved(account, pinned));
      _enqueue(() => _settle(account, jobs));
      _enqueue(() => _followImports(account, jobs));
    }
    if (results.isNotEmpty) {
      _enqueue(() => _postResults(account, results));
    }
    // Leaving the app (or coming back) is posted at once and not paced: the process can be killed any moment, and the card that stays then must be
    // the dated one.
    _decide(force: left);
    return _queue;
  }

  void dispose() {
    _disposed = true;
    _later?.cancel();
    _later = null;
    _beat?.cancel();
    _beat = null;
  }

  // ------------------------------------------------------------------------------------------------------------------ the running card

  void _decide({required bool force}) {
    if (_disposed) return;
    CardSpec? wanted;
    // While the keep-alive holds the process the copy is still going, so the live progress card stays true outside the app too (N-40).
    if (_foreground || _keepAlive) {
      final live = liveCard(_jobs, _words);
      if (live != null) {
        // A bar with no end yet only before it has shown anything: once it has a value it keeps one (a job starting next to one that ended).
        final progress =
            live.progress == null && _bar.value <= 0 ? null : _bar.value;
        wanted = CardSpec(
          title: live.title,
          body: live.body,
          expanded: live.expanded,
          progress: progress,
          route: live.route,
        );
      }
    } else {
      wanted = datedCard(_jobs, _now(), _words);
    }

    if (wanted == null) {
      _later?.cancel();
      _later = null;
      _beat?.cancel();
      _beat = null;
      if (_shown != null) {
        _shown = null;
        _enqueue(() => _sink.cancel(kRunningCardId));
      }
      return;
    }
    if (!force && _shown?.signature == wanted.signature) return;

    // Not faster than the phone allows: the newest look waits for its turn, and is the one that is shown.
    final last = _lastPostAt;
    if (!force && last != null && minGap > Duration.zero) {
      final wait = minGap - _now().difference(last);
      if (wait > Duration.zero) {
        _later ??= Timer(wait, () {
          _later = null;
          _decide(force: false);
        });
        return;
      }
    }
    _later?.cancel();
    _later = null;
    final spec = wanted;
    final foreground = _foreground;
    final keepAlive = _keepAlive;
    _lastPostAt = _now();
    // Counted as shown at once: a second look before the first card has gone out must not post it twice (undone below when nothing can be shown).
    _shown = spec;
    _enqueue(() => _postRunning(spec, foreground, keepAlive));
  }

  Future<void> _postRunning(
      CardSpec spec, bool foreground, bool keepAlive) async {
    if (_disposed) return;
    if (!await _sink.canPost()) {
      _shown = null;
      return;
    }
    if (_disposed) return;
    await _sink.post(CardPost(
      id: kRunningCardId,
      kind: CardKind.running,
      spec: spec,
      timeoutAfter: foreground && !keepAlive ? liveTimeout : null,
      ongoing: keepAlive,
    ));
    _armHeartbeat(foreground || keepAlive);
  }

  /// A live card nothing changes would time out while the person looks at the app: post it again now and then. Outside the app, with no
  /// keep-alive, there is no beat: the dated card does not expire. While the keep-alive holds, the beat keeps the progress card true.
  void _armHeartbeat(bool live) {
    _beat?.cancel();
    _beat = null;
    if (!live || _disposed) return;
    _beat = Timer.periodic(heartbeat, (_) {
      if (_disposed || _shown == null) return;
      if (!_foreground && !_keepAlive) return;
      _decide(force: true);
    });
  }

  // --------------------------------------------------------------------------------------------------------------------- result cards

  Future<Map<String, String>> _ledger() async =>
      _told ??= {...?await _memory?.readTold()};

  /// An import's entry stays: it is no download, and an import's id is never used again.
  Future<void> _forgetRemoved(String account, Set<String> pinned) async {
    final told = await _ledger();
    final kept = {for (final key in pinned) _entry(account, key)};
    bool mine(String entry) => account.isEmpty
        ? !entry.contains('\n')
        : entry.startsWith('$account\n');
    final gone = [
      for (final e in told.entries)
        if (mine(e.key) &&
            !kept.contains(e.key) &&
            CardResult.isDownloadMark(e.value))
          e.key
    ];
    if (gone.isEmpty) return;
    gone.forEach(told.remove);
    await _memory?.writeTold(told);
  }

  /// How the downloads stand now lowers what was told of them, result card or not: songs that came while the app was closed are not
  /// "told of as failed" for ever, or their next failure would be silent.
  Future<void> _settle(String account, List<CardJob> jobs) async {
    final told = await _ledger();
    var changed = false;
    for (final job in jobs) {
      final entry = _entry(account, job.key);
      final mark = told[entry];
      if (mark == null || job.kind != CardJobKind.download) continue;
      final lowered = CardResult.settledMark(mark, job);
      if (lowered == mark) continue;
      lowered == null ? told.remove(entry) : told[entry] = lowered;
      changed = true;
    }
    if (changed) await _memory?.writeTold(told);
  }

  /// How many imports are remembered at once; the oldest is forgotten first.
  static const _kFollowed = 50;

  /// An import can stop or end while this phone does not watch it: on another device while its Download keeps the card busy, or after a stall, or
  /// while the app was not running (N-42, docs/33 PB-43). What was seen running is remembered between runs; the first look that finds it over says
  /// so, once (the told ledger covers an end the look before saw too). An import the server's list no longer calls recent has no job and says nothing.
  Future<void> _followImports(String account, List<CardJob> jobs) async {
    final memory = _memory;
    if (memory == null || jobs.every((j) => j.importId == null)) return;
    final followed = _followed ??= [...await memory.readFollowed()];
    final before = followed.join('\n');
    final ended = <CardResult>[];
    for (final job in jobs) {
      final id = job.importId;
      if (id == null) continue;
      final entry = '$account/$id';
      final isImport = job.kind == CardJobKind.import;
      if (isImport ? job.running : !job.importOver) {
        if (!followed.contains(entry)) followed.add(entry);
      } else if (followed.remove(entry) && isImport) {
        final result = resultOf(job, _words);
        if (result != null) ended.add(result);
      }
    }
    if (followed.length > _kFollowed) {
      followed.removeRange(0, followed.length - _kFollowed);
    }
    // Forgotten before it is posted: a card may be lost to a kill, never said twice.
    if (followed.join('\n') != before) await memory.writeFollowed(followed);
    if (ended.isNotEmpty) await _postResults(account, ended);
  }

  /// One card for the results of this look (and any the card on screen already names). A card that was dismissed is not brought back:
  /// its results are gone with it, and the new one starts from the new results. A card still on screen after the app was killed and
  /// started again is added to as well: what it names is kept in [_memory], so the new result never replaces it silently.
  Future<void> _postResults(String account, List<CardResult> results) async {
    if (_disposed) return;
    final told = await _ledger();
    final shown = await _sink.isShown(kResultCardId);
    if (!shown) {
      // Swiped away, whether this run posted it or only took it back after a restart: its results go with it.
      _results.clear();
      _resultPosted = false;
      await _memory?.clear();
    } else if (!_resultPosted) {
      // The card is there but this run did not post it (the app was restarted): take back what it names.
      _results.addAll(await _memory?.read() ?? const {});
      // A card from before the app remembered what it told.
      for (final kept in _results.entries) {
        told.putIfAbsent(kept.key, () => kept.value.mark);
      }
    }
    final news = [
      for (final result in results)
        if (!result.knownBy(told[_entry(account, result.key)])) result
    ];
    // Fewer songs missing than were told of: the lower number is what a later failure is counted from.
    var fewer = false;
    for (final result in results) {
      if (result.kind == CardResultKind.downloadPartly &&
          result.knownBy(told[_entry(account, result.key)]) &&
          told[_entry(account, result.key)] != result.mark) {
        told[_entry(account, result.key)] = result.mark;
        fewer = true;
      }
    }
    if (fewer) await _memory?.writeTold(told);
    if (news.isEmpty) return;
    for (final result in news) {
      // The same job is the same entry: it is never counted twice.
      _results[_entry(account, result.key)] = result;
    }
    if (!await _sink.canPost()) return;
    final named = _results.values.toList();
    final card = summarizeResults(named, _words);
    await _sink.post(CardPost(
      id: kResultCardId,
      kind: CardKind.result,
      spec: CardSpec(
        title: card.title,
        body: card.body,
        // Pulled open, one line for each job: the one card names every reason.
        expanded:
            named.length > 1 ? named.map((r) => r.title).join('\n') : null,
        route: card.route,
      ),
    ));
    _resultPosted = true;
    for (final result in news) {
      told[_entry(account, result.key)] = result.mark;
    }
    await _memory?.write(_results);
    await _memory?.writeTold(told);
  }

  void _enqueue(Future<void> Function() step) {
    _queue = _queue.then((_) async {
      try {
        await step();
      } on Object catch (error) {
        // A notification is a convenience: it never breaks what it reports on.
        Log.warn('notify', 'the download card could not be shown', error);
      }
    });
  }
}
