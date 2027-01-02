import 'package:meta/meta.dart';

import 'download_card_words.dart';

/// The one notification of a download (docs/design S-95, P2-29): what a job is, what the card says while it runs, what the card of the app closed
/// says, and what is said when a job is over. Pure Dart: the numbers go in, words and a bar come out; `DownloadCardPresenter` decides when to post.
///
/// **Outside the app a card must stay true.** While a download keep-alive holds the process (N-40) the live progress card stays, because the
/// copy is still going. When nothing holds the process, the card of the app closed ([datedCard]) says what WAS so and WHEN, so a freeze leaves
/// it true; a live reason ("resting until", "waiting for Wi-Fi") then exists only while the app is open.

/// Where a job stands. Only a [running] job is on the running card; a change from running to another phase makes one result card.
enum CardPhase {
  running,

  /// Everything is where it should be: every song on the phone (a download), every song found (an import).
  ready,

  /// Over, but some songs did not come.
  partly,

  /// An import somebody stopped (another device, or the server), or a Download the person stopped on this phone (N-39: its files stay, Resume
  /// continues). The two say different things, told by [CardJob.kind].
  stopped,
}

enum CardJobKind {
  /// Something the person downloaded: a playlist, an album, the liked songs, a catalogue release (two stages: the server, then the phone).
  download,

  /// An import with no Download of its playlist: one stage, the server's.
  import,
}

/// One download or import, as the card needs it.
@immutable
class CardJob {
  const CardJob({
    required this.key,
    required this.name,
    required this.text,
    required this.songs,
    this.kind = CardJobKind.download,
    this.onPhone = 0,
    this.ready = 0,
    this.inLibrary = 0,
    this.failed = 0,
    this.phase = CardPhase.running,
    this.starting = false,
    this.saving = false,
    this.importing = false,
    this.liked = false,
    this.progressDone = 0,
    this.progressOf = 0,
    this.importRoute,
    this.serverTotal,
    this.importId,
    this.importOver = false,
  });

  /// Which job: the same download or import is the same key from one moment to the next (an import and the Download of its playlist are ONE job).
  final String key;
  final String name;

  /// The line under the job: S-16's line for a download, the import page's words while an import finds its songs.
  final String text;

  /// Songs of the job, songs of it on the phone, songs the server holds (never less than [onPhone] in [progressDone]).
  final int songs;
  final int onPhone;
  final int ready;

  /// Imports: the songs found, which are in the playlist (and so in the library).
  final int inLibrary;

  /// Songs that did not come.
  final int failed;

  final CardJobKind kind;
  final CardPhase phase;

  /// The first second: the server has not answered yet.
  final bool starting;

  /// The server still has songs of the job on their way: what the card of the app closed is about.
  final bool saving;

  /// The title says "Importing" (an import that is still finding or saving its songs) instead of "Downloading".
  final bool importing;

  /// An import of the person's liked songs (it makes no playlist).
  final bool liked;

  /// The job's share of the bar, in units (see [downloadBar], [importBar]).
  final int progressDone;
  final int progressOf;

  /// Where the card of an import that is over opens (the playlist it made).
  final String? importRoute;

  /// How many songs the server is going to hold when the job is not all of [songs] (an import: the songs it found, not the songs it was given),
  /// for "150 of 214 were ready"; `null` is [songs].
  final int? serverTotal;

  /// The import this job is, or (a download) the import that made its playlist: what the phone remembers having followed, so that an end it did
  /// not see happen is still said (N-42). `null` is a job no import has to do with.
  final String? importId;

  /// A download whose import is over: the download's own card covers it.
  final bool importOver;

  bool get running => phase == CardPhase.running;
}

/// Where the cards open: the list of what is downloaded, where every download has its line (S-16).
const String kDownloadsRoute = '/library/downloaded';

/// What the notification manager needs to show one card.
@immutable
class CardSpec {
  const CardSpec({
    required this.title,
    required this.body,
    this.expanded,
    this.progress,
    this.dated = false,
    this.route = kDownloadsRoute,
    this.stableKey,
  });

  final String title;
  final String body;

  /// The text of the card pulled open (several downloads), else `null`.
  final String? expanded;

  /// 0..1; `null` is a bar with no end yet (the card has just started) or no bar (the card of the app closed).
  final double? progress;

  /// The card of the app closed: it says when its numbers were true.
  final bool dated;
  final String route;

  /// What makes a card the same card although a clock in its words moved (the dated card names the time its numbers were true: a new minute is not
  /// a new card); `null` when the words are all there is to compare.
  final String? stableKey;

  /// What makes two cards the same card (the bar to 1 %): the notification manager is not asked again for a card that did not change.
  String get signature =>
      '${dated ? 'dated' : 'live'}\n${stableKey ?? '$title\n$body'}\n'
      '${expanded ?? ''}\n${progress == null ? '-' : (progress! * 100).floor()}';
}

/// The ids of the cards. The running card has ONE id for as long as the app runs, live or dated, so that coming back to the app replaces the dated
/// card in place instead of stacking a second one. The result card has ONE id too: what ends in one look is one card (and a later result adds to it
/// while it is still on screen) instead of a card per job.
const int kRunningCardId = 7410;
const int kResultCardId = 7499;

enum CardKind { running, result }

/// One call to the notification manager.
@immutable
class CardPost {
  const CardPost({
    required this.id,
    required this.kind,
    required this.spec,
    this.timeoutAfter,
    this.ongoing = false,
  });

  final int id;
  final CardKind kind;
  final CardSpec spec;

  /// A live card is posted with a time to live: when the app is killed nothing refreshes it, and it goes away by itself instead of showing numbers
  /// that stopped being true. The dated card has none (it says when its numbers were true); a result card has none (the person swipes it away).
  final Duration? timeoutAfter;

  /// The keep-alive holds the process (N-40): the running card is the foreground service's notification, so it stays until the download ends.
  final bool ongoing;
}

/// The notification manager, as the card needs it. Implemented by `LocalNotifications`; tests replace it with a recorder.
abstract interface class DownloadCardSink {
  /// Whether anything may be shown (the phone's permission). Nothing is posted without it.
  Future<bool> canPost();

  Future<void> post(CardPost card);

  Future<void> cancel(int id);

  /// Whether the card with this id is still in the shade. A result card the
  /// person swiped away (or tapped) is gone: the next result starts a new card
  /// instead of bringing the old ones back with it.
  Future<bool> isShown(int id);
}

/// What a result card says happened. Several results of one look become one card: this is what it counts them by.
enum CardResultKind {
  /// Every song of a download is on the phone.
  downloadReady,

  /// A download is over, but some songs did not come.
  downloadPartly,

  /// A Download the person stopped: a pause that waits for Resume.
  downloadStopped,

  /// An import is over (the songs it found are in the library).
  importReady,

  /// An import something else stopped.
  importStopped,
}

/// A card for a job that is over: one per job, quiet, swiped away by the person.
@immutable
class CardResult {
  const CardResult({
    required this.key,
    required this.title,
    required this.body,
    required this.route,
    this.kind = CardResultKind.downloadReady,
    this.songs = 0,
    this.done = 0,
    this.failed = 0,
  });

  final String key;
  final String title;
  final String body;
  final String route;

  /// What happened, and the songs it happened to: added up when several jobs
  /// end in one look and become ONE card ([summarizeResults]).
  final CardResultKind kind;

  /// Songs the job was about.
  final int songs;

  /// Songs that ended where they should be: on the phone, in the library, or kept after a Stop.
  final int done;

  /// Songs that did not come.
  final int failed;

  /// What is remembered once this was told. Songs that did not come are remembered by their number alone: how many songs are on the phone, or
  /// the words, can change without one more song having failed. A stopped download is told of once.
  String get mark => switch (kind) {
        CardResultKind.downloadPartly => '$_partly$failed',
        CardResultKind.downloadStopped => 'stopped',
        _ => '$kind|$songs|$done|$failed|$title|$body|$route',
      };

  /// Whether the person already knows this, [told] being what was remembered for the job: the same news, or no song failed beyond those told
  /// of (the user: the app never nags).
  bool knownBy(String? told) {
    if (told == null) return false;
    if (kind == CardResultKind.downloadPartly && told.startsWith(_partly)) {
      return failed <= (int.tryParse(told.substring(_partly.length)) ?? 0);
    }
    return told == mark;
  }

  /// What is left of a remembered [mark] once [job] stands as it does: nothing when everything came (a later failure or stop is new), the
  /// lower number when fewer songs are missing than were told of.
  static String? settledMark(String mark, CardJob job) {
    final failure = mark.startsWith(_partly);
    if (job.phase == CardPhase.ready) {
      return failure || mark == 'stopped' ? null : mark;
    }
    if (job.phase == CardPhase.partly && failure) {
      final told = int.tryParse(mark.substring(_partly.length)) ?? 0;
      if (job.failed < told) return '$_partly${job.failed}';
    }
    return mark;
  }

  static const _partly = 'partly:';

  /// Whether a remembered [mark] is of a download (and not of an import).
  static bool isDownloadMark(String mark) =>
      mark.startsWith(_partly) ||
      mark == 'stopped' ||
      mark.startsWith('${CardResultKind.downloadReady}|');
}

/// A result as plain data, for a card that outlives the app (the one result card waits in the shade while the app is not running):
/// the next run takes back what the card names instead of replacing it.
Map<String, Object?> cardResultToJson(CardResult result) => {
      'key': result.key,
      'title': result.title,
      'body': result.body,
      'route': result.route,
      'kind': result.kind.name,
      'songs': result.songs,
      'done': result.done,
      'failed': result.failed,
    };

CardResult cardResultFromJson(Map<String, Object?> json) => CardResult(
      key: json['key']! as String,
      title: json['title']! as String,
      body: json['body']! as String,
      route: json['route']! as String,
      kind: CardResultKind.values.asNameMap()[json['kind']] ??
          CardResultKind.downloadReady,
      songs: json['songs'] as int? ?? 0,
      done: json['done'] as int? ?? 0,
      failed: json['failed'] as int? ?? 0,
    );

/// Where the one result card's contents wait between runs of the app. The card is the phone's, the app can be killed and started
/// again, and the next result must add to what it names, not replace it.
///
/// It also keeps what the person has already been TOLD, job by job ([CardResult.mark]): a swiped card is gone from the screen, not forgotten.
/// [clear] forgets the card's contents only.
abstract interface class ResultCardStore {
  Future<Map<String, CardResult>> read();
  Future<void> write(Map<String, CardResult> results);
  Future<void> clear();
  Future<Map<String, String>> readTold();
  Future<void> writeTold(Map<String, String> told);

  /// The imports that were seen running and whose end has not been said yet (N-42), oldest first.
  Future<List<String>> readFollowed();
  Future<void> writeFollowed(List<String> followed);
}

/// For tests and previews (and a run with nowhere to keep it).
class InMemoryResultCardStore implements ResultCardStore {
  Map<String, CardResult> kept = {};
  Map<String, String> told = {};
  List<String> followed = [];

  @override
  Future<List<String>> readFollowed() async => List.of(followed);

  @override
  Future<void> writeFollowed(List<String> followed) async =>
      this.followed = List.of(followed);

  @override
  Future<Map<String, String>> readTold() async => Map.of(told);

  @override
  Future<void> writeTold(Map<String, String> told) async =>
      this.told = Map.of(told);

  @override
  Future<Map<String, CardResult>> read() async => Map.of(kept);

  @override
  Future<void> write(Map<String, CardResult> results) async =>
      kept = Map.of(results);

  @override
  Future<void> clear() async => kept = {};
}

// ------------------------------------------------------------------------------------------------------------------------------ the bar

/// A download's share of its bar: each song is worth two units, one when the server holds it and one more when it is on the phone, so "a song on the
/// phone and a song ready on the server count the same", the bar moves from the first song on the server, does not jump when the first song reaches
/// the phone, and is full only when every song is on the phone (never "finished" early, docs/33 PB-38).
({int done, int of}) downloadBar({
  required int songs,
  required int onPhone,
  required int ready,
}) {
  final held = ready < onPhone ? onPhone : ready;
  return (done: onPhone + (held > songs ? songs : held), of: 2 * songs);
}

/// An import's share: finding the songs, then the server keeping them. A song not found needs no keeping.
({int done, int of}) importBar({
  required int total,
  required int matched,
  required int unmatched,
  required int kept,
}) {
  final looked = matched + unmatched;
  final saved = (kept > matched ? matched : kept) + unmatched;
  return (done: looked + saved, of: 2 * total);
}

/// The bar of the running card: the share of EVERYTHING the card has followed since it started, and **it only moves forward for as long as the card
/// lives**, with no qualifier (the owner's rule for S-95).
///
/// * A job that **ends** keeps its share in the total (its last numbers), so the card that goes on with the others does not restart from their own
///   share: job A finished at 100 % and job B at 10 % are 55 %, and when A ends the bar still says 55 %, not 10 %.
/// * A job that **joins** makes the whole bigger and the raw share smaller: the bar holds where it was and moves again once the bigger whole passes it
///   (the cost, said in docs/33 PB-43: with one job left the bar can sit above that job's own line).
/// * Only jobs that **ran while the card was live** are part of it: a download that finished long ago is on the list with a full share and must not
///   lift a bar it was never part of. A job that was running and is no longer on the list (the person removed it) keeps its last share too.
/// * A look at which **nothing that is left has a size yet** (every running job is `starting`, the server has not answered) does not advance the
///   bar: the jobs that ended would read as 100 % and the floor would keep that for the rest of the card.
/// * The card **ends** when no job runs: the next card starts from zero.
///
/// Fed with every look at the jobs, the app in front or not (a job that ends while the app is left must still be counted).
class CardBar {
  final Map<String, ({int done, int of})> _shares = {};
  double _floor = 0;

  /// What the bar says now: 0 before anything has run.
  double get value => _floor;

  /// Looks at the jobs once and returns [value].
  double apply(Iterable<CardJob> jobs) {
    final list = jobs.toList();
    if (!list.any((j) => j.running)) {
      _shares.clear();
      _floor = 0;
      return 0;
    }
    for (final j in list) {
      if (j.running || _shares.containsKey(j.key)) {
        _shares[j.key] = (done: j.progressDone, of: j.progressOf);
      }
    }
    if (!list.where((j) => j.running).every((j) => j.starting)) {
      var done = 0;
      var of = 0;
      for (final share in _shares.values) {
        done += share.done;
        of += share.of;
      }
      final raw = of <= 0 ? 0.0 : (done / of).clamp(0.0, 1.0);
      if (raw > _floor) _floor = raw;
    }
    return _floor;
  }
}

double _share(Iterable<CardJob> jobs) {
  var done = 0;
  var of = 0;
  for (final j in jobs) {
    done += j.progressDone;
    of += j.progressOf;
  }
  return of <= 0 ? 0 : (done / of).clamp(0.0, 1.0);
}

// ------------------------------------------------------------------------------------------------------------------------ the live card

/// How many downloads the expanded card names before "and N more".
const int kNamedOnCard = 3;

/// The card while the app is open: S-16's line for one job; for several, how many and what is on the phone, and pulled open a line each.
/// `null` when nothing runs. Its `progress` is the raw share of the jobs that run, `null` while all of them are starting; the bar that is SHOWN is
/// [CardBar]'s (it keeps what finished jobs were worth and never goes back), which `DownloadCardPresenter` puts in its place.
CardSpec? liveCard(List<CardJob> jobs, DownloadCardWords words) {
  final running = [
    for (final j in jobs)
      if (j.running) j
  ];
  if (running.isEmpty) return null;
  final starting = running.every((j) => j.starting);
  final progress = starting ? null : _share(running);
  if (running.length == 1) {
    final job = running.single;
    return CardSpec(
      title: job.importing
          ? words.importingTitle(name: job.name)
          : words.downloadingTitle(name: job.name),
      body: job.starting ? words.starting() : job.text,
      progress: progress,
      route: kDownloadsRoute,
    );
  }
  var onPhone = 0;
  var songs = 0;
  for (final j in running) {
    onPhone += j.onPhone;
    songs += j.songs;
  }
  final lines = <String>[
    for (final j in running.take(kNamedOnCard)) ...[
      j.name,
      j.starting ? words.starting() : j.text,
    ],
    if (running.length > kNamedOnCard)
      words.andMore(count: running.length - kNamedOnCard),
  ];
  return CardSpec(
    title: words.severalTitle(count: running.length),
    body: words.severalBody(onPhone: onPhone, total: songs),
    expanded: lines.join('\n'),
    progress: progress,
  );
}

// ----------------------------------------------------------------------------------------------------------------------- the dated card

/// The card once the person has left the app: what the server had ready, and when. No bar, no reason, no count of what is on the phone: all of that
/// is what a later moment makes false. A job the server has finished with has nothing to say here (the phone's copy of it runs only while the app
/// lives, and its end, when it comes, is a result card). `null` when no job is still being saved on the server.
CardSpec? datedCard(List<CardJob> jobs, DateTime now, DownloadCardWords words) {
  final saving = [
    for (final j in jobs)
      if (j.running && j.saving) j
  ];
  if (saving.isEmpty) return null;
  var ready = 0;
  var songs = 0;
  for (final j in saving) {
    ready += j.ready < j.onPhone ? j.onPhone : j.ready;
    songs += j.serverTotal ?? j.songs;
  }
  return CardSpec(
    title: saving.length == 1
        ? words.stillSavingTitle(name: saving.single.name)
        : words.severalTitle(count: saving.length),
    body: words.readyAt(ready: ready, total: songs, time: now),
    dated: true,
    stableKey: '${saving.map((j) => j.key).join(',')}|$ready|$songs',
  );
}

// ---------------------------------------------------------------------------------------------------------------------------- results

/// The cards for what ended between two looks at the jobs: a job that was running and is now over. A job that was already over, one that is no
/// longer there (the person removed it) and a single song make none.
List<CardResult> resultsBetween(
  List<CardJob> before,
  List<CardJob> after,
  DownloadCardWords words,
) {
  final was = {
    for (final j in before)
      if (j.running) j.key: j
  };
  final results = <CardResult>[];
  for (final job in after) {
    if (job.running || !was.containsKey(job.key)) continue;
    final result = _resultOf(job, words);
    if (result != null) results.add(result);
  }
  return results;
}

/// The card for a job that is over, `null` while it runs.
CardResult? resultOf(CardJob job, DownloadCardWords words) =>
    _resultOf(job, words);

CardResult? _resultOf(CardJob job, DownloadCardWords words) {
  final isImport = job.kind == CardJobKind.import;
  switch (job.phase) {
    case CardPhase.running:
      return null;
    case CardPhase.ready:
      if (isImport) {
        return CardResult(
          key: job.key,
          title: job.liked
              ? words.likedImportedTitle()
              : words.importReadyTitle(name: job.name),
          body: words.songsInLibrary(added: job.inLibrary, total: job.songs),
          route: job.importRoute ?? '/settings/import',
          kind: CardResultKind.importReady,
          songs: job.songs,
          done: job.inLibrary,
          // What the server could not find or keep did not come: the mixed card counts it as such.
          failed: job.songs - job.inLibrary,
        );
      }
      return CardResult(
        key: job.key,
        title: words.readyOfflineTitle(name: job.name),
        body: words.songsOnThisPhone(count: job.onPhone),
        route: kDownloadsRoute,
        kind: CardResultKind.downloadReady,
        songs: job.songs,
        done: job.onPhone,
      );
    case CardPhase.partly:
      return CardResult(
        key: job.key,
        title: words.didNotComeTitle(name: job.name, count: job.failed),
        body: words.didNotComeBody(onPhone: job.onPhone, total: job.songs),
        route: kDownloadsRoute,
        kind: CardResultKind.downloadPartly,
        songs: job.songs,
        done: job.onPhone,
        failed: job.failed,
      );
    case CardPhase.stopped:
      // A Download the person stopped (N-39): a pause that waits for Resume, in S-16's words (what is kept), tapping to Downloaded where Resume
      // stands. An import that something else stopped is final: "the rest were not fetched".
      if (!isImport) {
        return CardResult(
          key: job.key,
          title: words.downloadStoppedTitle(name: job.name),
          body:
              words.downloadStoppedBody(onPhone: job.onPhone, total: job.songs),
          route: kDownloadsRoute,
          kind: CardResultKind.downloadStopped,
          songs: job.songs,
          done: job.onPhone,
        );
      }
      return CardResult(
        key: job.key,
        title: words.importStoppedTitle(),
        body: words.importStoppedBody(name: job.name, kept: job.inLibrary),
        route: job.importRoute ?? '/settings/import',
        kind: CardResultKind.importStopped,
        songs: job.songs,
        done: job.inLibrary,
        // The rest were not fetched: in a mixed card they are songs that did not come.
        failed: job.songs - job.inLibrary,
      );
  }
}

/// The results of one look (and any still on the screen from before) as ONE card: how many songs they are about, and why.
///
/// * One result keeps its own words, word for word.
/// * Several with one outcome say that outcome once, with the songs added up ("5 downloads are ready offline" / "1085 songs are on this phone.").
/// * Several with different outcomes name the songs in all and count those that are in; the pulled-open card (the caller adds it) names each job.
///
/// Its [CardResult.key] is the card's, not a job's: the id is [kResultCardId].
CardResult summarizeResults(
  List<CardResult> results,
  DownloadCardWords words,
) {
  if (results.length == 1) return results.single;
  final kinds = {for (final r in results) r.kind};
  final songs = results.fold<int>(0, (sum, r) => sum + r.songs);
  final done = results.fold<int>(0, (sum, r) => sum + r.done);
  final failed = results.fold<int>(0, (sum, r) => sum + r.failed);
  final count = results.length;
  final route = _summaryRoute(results);

  if (kinds.length == 1) {
    final kind = kinds.single;
    return CardResult(
      key: 'results',
      route: route,
      kind: kind,
      songs: songs,
      done: done,
      failed: failed,
      title: switch (kind) {
        CardResultKind.downloadReady => words.downloadsReadyTitle(count: count),
        CardResultKind.downloadPartly =>
          words.downloadsPartlyTitle(count: count),
        CardResultKind.downloadStopped =>
          words.downloadsStoppedTitle(count: count),
        CardResultKind.importReady => words.importsReadyTitle(count: count),
        CardResultKind.importStopped => words.importsStoppedTitle(count: count),
      },
      body: switch (kind) {
        CardResultKind.downloadReady => words.songsOnThisPhone(count: done),
        CardResultKind.downloadPartly =>
          words.didNotComeBody(onPhone: done, total: songs),
        CardResultKind.downloadStopped =>
          words.downloadStoppedBody(onPhone: done, total: songs),
        CardResultKind.importReady =>
          words.songsInLibrary(added: done, total: songs),
        CardResultKind.importStopped =>
          words.importsStoppedBody(kept: done, total: songs),
      },
    );
  }

  final onlyDownloads = kinds.every((k) =>
      k != CardResultKind.importReady && k != CardResultKind.importStopped);
  return CardResult(
    key: 'results',
    route: route,
    kind: kinds.first,
    songs: songs,
    done: done,
    failed: failed,
    title: onlyDownloads
        ? words.downloadsFinishedTitle(count: count)
        : words.downloadsAndImportsFinishedTitle(count: count),
    body: words.resultsInAll(songs: songs, inAll: done, failed: failed),
  );
}

/// Where the one card opens: the common place when every result has the same one (a playlist page, the import page); otherwise Downloaded,
/// where every download has its line, or the import page when all of them are imports.
String _summaryRoute(List<CardResult> results) {
  final first = results.first.route;
  if (results.every((r) => r.route == first)) return first;
  final imports = results.every((r) =>
      r.kind == CardResultKind.importReady ||
      r.kind == CardResultKind.importStopped);
  return imports ? '/settings/import' : kDownloadsRoute;
}
