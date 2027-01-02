import 'package:meta/meta.dart';

/// The line under a download's title, in ONE vocabulary for every place a person looks (the Library rows, the playlist and album headers,
/// Settings > Downloads & storage), drawn 5 Nov 2026 in `docs/design` S-16 "the two stages" and S-17 (P2-22 part 2, `docs/33` PB-34, PB-35, PB-37).
///
/// A download has two stages that overlap: the **server** gets the songs (it can take tens of minutes, paced to what YouTube allows) and the
/// **phone** takes them from the server. So the line says both numbers, the phone's first (it is what plays): "12 of 217 on this phone · 40 ready on
/// your server". When the phone cannot move, its reason replaces the server's half (one cause for the whole screen, and the server's counts are stale
/// then): "12 of 40 on this phone · waiting for Wi-Fi".
///
/// Pure Dart: the screens give it numbers, it gives back words and two bar lengths.

/// Why the phone cannot move now (one cause for the whole screen, the strip's own test).
enum PhoneWait {
  /// "Wi-Fi only" is on and the phone is on mobile data.
  wifi('waiting for Wi-Fi', 'Waiting for Wi-Fi'),

  /// No network, or the network gives no internet.
  connection('waiting for a connection', 'Waiting for a connection'),

  /// Internet is found but the person's server does not answer. A plain music server never gave this reason ([legacyWords] is null).
  server('waiting for your server', null),

  /// The storage limit the person set is reached: the downloads wait (the same words as the banner, `DownloadsPausedBanner`).
  limit('paused: your storage limit is reached', null),

  /// The phone is nearly full: downloads never take the last of it.
  space('paused: your phone is almost full', null);

  const PhoneWait(this.words, this.legacyWords);

  /// In the new line: "12 of 40 on this phone · waiting for Wi-Fi".
  final String words;

  /// In the line a plain music server has always had: "Waiting for Wi-Fi • 12 of 40".
  final String? legacyWords;
}

/// What the Encore server says about the songs of one download.
@immutable
class ServerStage {
  const ServerStage({
    required this.total,
    required this.ready,
    required this.keeping,
    required this.queued,
    required this.failed,
    this.retryable = 0,
    this.restingUntil,
  });

  final int total;

  /// The server holds the file.
  final int ready;
  final int keeping;
  final int queued;

  /// Not coming.
  final int failed;

  /// Of the failed, how many asking again can help.
  final int retryable;

  /// When YouTube lets the server go on, while it holds the server back; else `null`.
  final DateTime? restingUntil;

  /// On its way: being fetched or waiting.
  int get waiting => keeping + queued;

  bool get hasAll => total > 0 && ready >= total;
}

/// Everything the line is made of.
@immutable
class DownloadFacts {
  const DownloadFacts({
    required this.phoneDone,
    required this.phoneTotal,
    this.phoneActive = 0,
    this.phoneFailed = 0,
    this.phoneMovable = 0,
    this.phoneWaitingForFile = 0,
    this.confirmedEmpty = false,
    this.serverKeeps = false,
    this.server,
    this.wait,
    this.stopped = false,
  });

  /// Songs of this download that are on the phone / that it holds (the phone's own table).
  final int phoneDone;
  final int phoneTotal;

  /// Songs the phone is fetching or has queued, and those it could not take.
  final int phoneActive;
  final int phoneFailed;

  /// The entries that can still arrive by the phone's own doing, or that wait for a file but not for long enough yet to say anything (a song
  /// just added looks like that until the server answers again). At 0, nothing on the phone moves.
  final int phoneMovable;

  /// The songs, each once, that have waited long enough for a file the server has not named.
  final int phoneWaitingForFile;

  /// The download was counted and holds no songs (as against songs that have not reached the phone yet).
  final bool confirmedEmpty;

  /// The phone is on an Encore server that keeps songs (`keep` in its features): the lines of S-16. Otherwise the lines the app has always had.
  final bool serverKeeps;

  /// What the server says, when it has said (a phone that has just started, or whose server does not know this download, has none yet).
  final ServerStage? server;

  /// Why the phone cannot move, if it cannot.
  final PhoneWait? wait;

  /// The person pressed Stop on this download (N-39): the files on the phone stay, the rest waits for Resume. It wins over [wait] (nothing would
  /// move anyway), and a download that has every song is finished whatever it says.
  final bool stopped;
}

@immutable
class DownloadLine {
  const DownloadLine(
    this.text, {
    this.phoneFraction = 0,
    double? serverFraction,
    this.complete = false,
    this.failed = 0,
    this.canRetry = false,
    this.twoStages = false,
    this.stuck = false,
    this.starting = false,
    this.stopped = false,
    this.canStop = false,
    this.stopping = false,
  }) : serverFraction = serverFraction ?? phoneFraction;

  /// The line itself.
  final String text;

  /// How much of the bar is filled (on the phone), 0..1.
  final double phoneFraction;

  /// How far the lighter tone goes (ready on the server), never less than [phoneFraction].
  final double serverFraction;

  /// Every song is on the phone.
  final bool complete;

  /// Songs that did not come (the server's and the phone's), for the row to name with Retry.
  final int failed;

  /// Asking again can help at least one of them.
  final bool canRetry;

  /// This is a line of the two stages (the server keeps the songs), as against the line a plain music server has always had: a screen draws the bar
  /// and the failures only for these.
  final bool twoStages;

  /// Nothing more is coming: every song that can come has, and some did not. A control must not go on saying "downloading".
  final bool stuck;

  /// The first moment: nobody has said how many songs there are or how far they are ("Getting ready to download"). The notification says "Starting…"
  /// with a bar that has no end yet (docs/design S-95).
  final bool starting;

  /// The person's Stop holds this download (N-39, S-16 "stopped"): the line says "Stopped · ...", Resume stands where Stop stood, and there is no
  /// Retry (it would send asks, which a stopped download does not).
  final bool stopped;

  /// Songs are still coming, so Stop is offered (S-16): also while the phone waits for a reason, with nothing on the phone yet, and while the server
  /// rests; not on a finished download, not on one with only songs that did not come (it keeps its Retry), not on a stopped one (Resume stands there),
  /// and not on the line a plain music server has always had.
  final bool canStop;

  /// The moment after Stop is pressed, while the transfers in flight are being cancelled ("Stopping…", S-16): no button, the bar where it was.
  final bool stopping;

  /// This line as it reads in the moment after Stop is pressed.
  DownloadLine asStopping() => DownloadLine(
        'Stopping…',
        phoneFraction: phoneFraction,
        serverFraction: serverFraction,
        failed: failed,
        twoStages: twoStages,
        stopping: true,
      );
}

/// What a song's row says when its transfer was cancelled by something that is not the manager (N-39, PR 113): the Cancel button of the downloader's
/// own card of an older build, a reset of the downloader, an update the downloader kept while the app was closed. It is a recorded reason, never
/// shown as it is: [phoneFailureWords] gives the person the sentence. (The person's own Stop records nothing of the kind: a stopped song is not a
/// failure.)
const String kDownloadStoppedReason = 'The download was stopped';

/// What a song's row records when the server says it cannot get the song. A code always follows in brackets: why, when asking again cannot change it
/// (docs/17 "Keep progress": `cannot`), else [_kMayPass]. The sentence alone is what an older version wrote, for a refusal and for a passing failure
/// alike: the server is asked once more, and its answer gives the row a code (`LooseSongAsker`).
const String kServerCouldNotGet = 'The server could not get this song';

const String _kMayPass = 'may_pass';

String serverCouldNotGetError(String? cannot) =>
    '$kServerCouldNotGet [${cannot ?? _kMayPass}]';

/// The code of a song the server refused (`age_restricted`, `removed`, `not_found`, `other`), or `null` for a failure that may pass, for an older
/// version's row that does not say which it was, and for every other failure.
String? cannotCodeOf(String? recorded) {
  final code = RegExp('^$kServerCouldNotGet \\[([a-z_]+)\\]\$')
      .firstMatch(recorded ?? '')
      ?.group(1);
  return code == _kMayPass ? null : code;
}

/// Why the phone could not take a song, in plain words. [recorded] is what the downloader wrote down (an exception class, a path, an HTTP status): it
/// is read to pick the sentence and is never shown.
String phoneFailureWords(String? recorded) {
  // A transfer that something else cut (docs/design S-16 "a song interrupted from outside"): it says it was cut, not that anything is wrong with the
  // song. Matched on the constant, not on a copy of its words.
  if (recorded == kDownloadStoppedReason) {
    return 'Interrupted before it finished.';
  }
  final raw = (recorded ?? '').toLowerCase();
  if (raw.contains('server could not get')) {
    return 'Your server could not get this song.';
  }
  if (raw.contains('no longer on the server')) {
    return 'The server no longer has this song.';
  }
  if (raw.contains('space') || raw.contains('enospc')) {
    return 'There is no room on this phone.';
  }
  return 'Could not be saved on this phone.';
}

DownloadLine describeDownload(DownloadFacts f) =>
    f.serverKeeps ? _twoStages(f) : _legacy(f);

String _songs(int n) => n == 1 ? '1 song' : '$n songs';

String _clock(DateTime t) =>
    '${t.hour.toString().padLeft(2, '0')}:${t.minute.toString().padLeft(2, '0')}';

double _fraction(int part, int whole) =>
    whole <= 0 ? 0 : (part / whole).clamp(0.0, 1.0);

// ------------------------------------------------------------------------------------------------------------------ the lines of S-16

DownloadLine _twoStages(DownloadFacts f) {
  final s = f.server;
  final done = f.phoneDone;
  // The phone may not have the songs yet (their rows have not synced) while the server already counts them.
  final total = f.phoneTotal > 0 ? f.phoneTotal : (s?.total ?? 0);
  final phone = _fraction(done, total);
  final failed = (s?.failed ?? 0) + f.phoneFailed;
  final canRetry = (s?.retryable ?? 0) > 0 || f.phoneFailed > 0;
  final tone = s == null ? phone : _max(phone, _fraction(s.ready, s.total));

  DownloadLine say(String text,
          {double? server,
          bool complete = false,
          bool stuck = false,
          bool starting = false}) =>
      DownloadLine(text,
          phoneFraction: phone,
          serverFraction: server ?? tone,
          complete: complete,
          failed: failed,
          canRetry: canRetry,
          twoStages: true,
          stuck: stuck,
          starting: starting,
          // Songs are still coming unless only the ones that did not come are left (the row keeps its Retry).
          canStop: !stuck);

  if (total > 0 && done >= total) {
    return DownloadLine('Downloaded • ${_songs(total)}',
        phoneFraction: 1, complete: true, twoStages: true);
  }
  if (f.phoneTotal == 0 && f.confirmedEmpty && (s == null || s.total == 0)) {
    // Not a stage of anything: the same words as ever, no bar.
    return const DownloadLine('Nothing to download yet');
  }

  // A stopped download (N-39, S-16 "stopped, files kept"): the phone's number first, what is kept; the server's half only while there are live
  // numbers (no wait, the server said) and it does not have every song yet (it never reads "Stopped · Downloading to this phone"). Stopped wins over
  // the phone's reason, and what did not come is still counted and named, with no Retry.
  if (f.stopped) {
    final live = s != null && f.wait == null;
    final lost = (live ? s.failed : 0) + f.phoneFailed;
    final settled = live && s.waiting == 0 && s.ready <= done + f.phoneFailed;
    final kept =
        total > 0 ? 'Stopped · $done of $total on this phone' : 'Stopped';
    final String text;
    if (live && lost > 0 && settled) {
      text = '$kept · ${_songs(lost)} did not come';
    } else if (live && !s.hasAll) {
      text = '$kept · ${s.ready} ready on your server';
    } else {
      text = kept;
    }
    return DownloadLine(text,
        phoneFraction: phone,
        serverFraction: live ? tone : phone,
        failed: lost,
        twoStages: true,
        stopped: true);
  }

  // The phone's reason wins: the server's counts are stale while the phone cannot reach it, and one cause is told for the whole screen.
  final wait = f.wait;
  if (wait != null) {
    // What the server said about songs that did not come is as old as its counts: not told now, and no Retry that could not be sent.
    return DownloadLine('$done of $total on this phone · ${wait.words}',
        phoneFraction: phone, twoStages: true, canStop: true);
  }

  // Everything that can come has come, and some did not: say so (the row offers Retry when asking again can help). "Settled" is told by the
  // server's numbers: it has nothing on the way, and nothing it holds is waiting for the phone. The phone's own count of queued rows cannot tell:
  // it keeps a queued row for every song the server has not got (PB-35), for ever, so it would never be settled (found on a real server).
  // (a song the phone failed to take is not waiting for the phone: it waits for Retry)
  final settled = s == null
      ? f.phoneActive == 0
      : s.waiting == 0 && s.ready <= done + f.phoneFailed;
  if (failed > 0 && settled) {
    return say(_didNotCome(done, total, failed), stuck: true);
  }

  // The same end with nothing counted as failed (RS1-dl99): the server has nothing on the way, nothing on the phone moves, and songs are
  // missing. Either they have waited long for a file the server never named (whatever the server says it holds: it may count them ready), or the
  // server holds nothing more for this phone while rows still sit queued. Without this the line said "Downloading to this phone" for ever.
  // Retry asks the server and the phone again.
  if (s != null &&
      s.total > 0 &&
      s.waiting == 0 &&
      f.phoneMovable == 0 &&
      done < total &&
      (f.phoneWaitingForFile > 0 || (settled && f.phoneActive > 0))) {
    // Songs that wait are counted once each, and the server's failed ones are among them.
    final lost = f.phoneWaitingForFile > 0
        ? (f.phoneWaitingForFile > s.failed
                ? f.phoneWaitingForFile
                : s.failed) +
            f.phoneFailed
        : total - done;
    return DownloadLine(_didNotCome(done, total, lost),
        phoneFraction: phone,
        serverFraction: tone,
        failed: lost,
        canRetry: true,
        twoStages: true,
        stuck: true);
  }

  if (s == null) {
    return say(
        done > 0
            ? '$done of $total on this phone'
            : 'Getting ready to download',
        starting: done == 0);
  }

  final until = s.restingUntil;
  if (!s.hasAll && s.waiting > 0 && until != null) {
    return say(done > 0
        ? '$done of $total on this phone · your server is resting until ${_clock(until)}'
        : 'Your server is resting until ${_clock(until)} · ${s.ready} of ${s.total} ready');
  }

  if (s.hasAll) {
    return say('Downloading to this phone · $done of $total');
  }

  if (done == 0) {
    return say(s.ready == 0 && s.keeping == 0 && s.queued > 0
        ? 'Waiting its turn on your server'
        : 'Getting it on your server · ${s.ready} of ${s.total} ready');
  }
  return say('$done of $total on this phone · ${s.ready} ready on your server');
}

String _didNotCome(int done, int total, int lost) => done > 0
    ? '$done of $total on this phone · ${_songs(lost)} did not come'
    : '${_songs(lost)} did not come';

double _max(double a, double b) => a > b ? a : b;

// ------------------------------------------------------------------------------------------------------------------ the lines a plain music server has always had

DownloadLine _legacy(DownloadFacts f) {
  final done = f.phoneDone;
  final total = f.phoneTotal;
  final phone = _fraction(done, total);
  if (total == 0) {
    return DownloadLine(
        f.confirmedEmpty
            ? 'Nothing to download yet'
            : 'Getting ready to download',
        starting: !f.confirmedEmpty);
  }
  if (done >= total) {
    return DownloadLine('Downloaded • ${_songs(total)}',
        phoneFraction: 1, complete: true);
  }
  if (f.phoneActive == 0 && f.phoneFailed > 0) {
    // Nothing is queued or in flight (active counts both) and some songs did not come: the download is over.
    // Without this a plain music server's line never stops looking like a download that runs, so its card
    // never ends and no result is ever posted (REQ-DLD-01/02).
    // Unless the phone is paused for a reason: then the songs behind it can still come when it moves again.
    return DownloadLine('$done of $total downloaded • some did not come',
        phoneFraction: phone,
        failed: f.phoneFailed,
        canRetry: true,
        stuck: f.wait == null);
  }
  if (done == 0 && f.phoneActive == 0) {
    return const DownloadLine('Getting ready to download', starting: true);
  }
  final words = f.wait?.legacyWords;
  return DownloadLine(
      words == null
          ? 'Downloading $done of $total'
          : '$words • $done of $total',
      phoneFraction: phone);
}
