import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:meta/meta.dart';

import '../../app/connection.dart' show serverReachabilityProvider;
import '../../app/providers.dart';
import '../../data/encore/encore_models.dart';
import '../../data/repos/downloads_repository.dart';
import '../../data/sync/sync_engine.dart' show SyncReason;
import '../../data/sync/sync_scheduler.dart' show SyncStatus;
import '../../domain/download_line.dart';
import '../../domain/storage_guard.dart' show StorageVerdict;
import '../instant/release_save.dart' show releasePinStateProvider;
import '../settings/settings_controller.dart';
import 'download_providers.dart';
import 'keep_providers.dart';

/// Why the phone cannot move now, or `null` when it can: one cause for the whole screen (docs/design S-16 "waiting"), the same test the strip uses.
/// There is no connection; or "Wi-Fi only" is on and the phone is on mobile data; or internet is found but the person's server does not answer.
///
/// The server's silence is read from [serverReachabilityProvider] and nowhere else: the one "can I reach my server" state (P1-17, B-17).
final phoneWaitProvider = Provider<PhoneWait?>((ref) {
  final network = ref.watch(networkKindProvider).value ?? NetworkKind.wifi;
  if (network == NetworkKind.none) return PhoneWait.connection;
  final wifiOnly =
      ref.watch(settingsProvider.select((s) => s.wifiOnlyDownloads));
  if (wifiOnly && network != NetworkKind.wifi) return PhoneWait.wifi;
  final reach = ref.watch(serverReachabilityProvider);
  // No internet found on the network (4G with no data, a sign-in page) is "a connection", the strip's own word; only with internet found is it the server.
  if (reach.isOffline) return PhoneWait.connection;
  if (reach.isAway) return PhoneWait.server;
  // The queue is held back by the storage guard (the same verdict the banner in Settings shows).
  return switch (ref.watch(downloadVerdictProvider).value) {
    StorageVerdict.limitReached => PhoneWait.limit,
    StorageVerdict.lowSpace => PhoneWait.space,
    _ => null,
  };
});

/// The downloads whose Stop was pressed and has not finished yet (the transfers in flight are being cancelled): their line says "Stopping…" (S-16). It is
/// only the moment between the press and the answer; the stop itself is stored in the phone's database, not here.
final stoppingProvider =
    NotifierProvider<StoppingDownloads, Set<String>>(StoppingDownloads.new);

class StoppingDownloads extends Notifier<Set<String>> {
  @override
  Set<String> build() => const {};

  void begin(String key) => state = {...state, key};

  void end(String key) => state = {...state}..remove(key);
}

/// What a download is, for the line under its title: something the person pinned (a playlist, the liked songs, an album, a song) or a catalogue
/// release (`cat:<id>`, whose songs the phone pinned one by one).
@immutable
class DownloadTarget {
  const DownloadTarget.pin(PinTargetType this.type, this.id)
      : releaseRefIds = const [];
  const DownloadTarget.release(this.id, this.releaseRefIds) : type = null;

  final PinTargetType? type;
  final String id;
  final List<String> releaseRefIds;

  bool get isRelease => type == null;

  /// The same download is the same key from one moment to the next (what "Stopping…" is remembered by).
  String get key => isRelease ? 'release:$id' : 'pin:${type!.name}:$id';

  /// The pins this download is: its own pin, or, for a catalogue release, the pins of its songs. What a person's Stop and Resume name (N-39).
  List<PinKey> get pins => isRelease
      ? [for (final song in releaseRefIds) (PinTargetType.track, song)]
      : [(type!, id)];

  /// The download as the server names it, or `null` for what the server does not keep on the person's behalf (an album or artist of the person's own
  /// music, a loose song).
  KeepGroupKey? get keepKey => switch (type) {
        null => KeepGroupKey('release', id, refs: releaseRefIds),
        PinTargetType.playlist => KeepGroupKey('playlist', id),
        PinTargetType.liked => const KeepGroupKey('liked', kLikedPinId),
        _ => null,
      };

  @override
  bool operator ==(Object other) =>
      other is DownloadTarget &&
      other.type == type &&
      other.id == id &&
      other.releaseRefIds.join(',') == releaseRefIds.join(',');

  @override
  int get hashCode => Object.hash(type, id, releaseRefIds.join(','));
}

/// The phone's own table for a download as it is NOW: a pin's live state, or a catalogue release's pins added up. What the line under a download starts
/// from, and what the question before Remove reads when it is ASKED and keeps reading while it is open (S-96, N-39): a number that was true when a sheet
/// opened is not true when the person answers.
final downloadPinStateProvider =
    Provider.autoDispose.family<PinState, DownloadTarget>((ref, target) {
  return target.isRelease
      ? ref.watch(releasePinStateProvider(target.releaseRefIds.join(',')))
      : ref.watch(pinStateProvider((target.type!, target.id))).value ??
          PinState.none;
});

/// How long songs may wait for a file the server has not named before the phone checks. A song just added to a downloaded playlist is such a
/// song until the server has heard of it and answered with new numbers.
const Duration kWaitingForFileGrace = Duration(seconds: 60);

final waitingForFileGraceProvider =
    Provider<Duration>((ref) => kWaitingForFileGrace);

/// Asks for a sync, for the check that follows the grace. Not [SyncReason.manual]: that one may browse the whole library again.
final downloadSyncRequestProvider = Provider<void Function()>((ref) => () => ref
    .read(sessionProvider)
    .value
    ?.scheduler
    .requestSync(reason: SyncReason.scheduled));

/// How many songs of a download wait for a file, read from the database as it is now. [downloadPinStateProvider] is a throttled stream, so right
/// after a sync it can still show a song as waiting whose file has just arrived.
final waitingForFileNowProvider =
    Provider<Future<int> Function(DownloadTarget)>((ref) => (target) async {
          final repo = ref.read(downloadsRepositoryProvider);
          if (repo == null) return 0;
          var waiting = 0;
          for (final (type, id) in target.pins) {
            waiting +=
                (await repo.watchPinState(type, id).first).waitingForFile;
          }
          return waiting;
        });

/// How many songs of a download still had no file after the phone had looked: 0 until then. A slow sync is not a lost song, so three things
/// come first, in order: the songs have waited [kWaitingForFileGrace] while the server had nothing on the way; no sync is running (one that
/// was already under way may have read the server's files before this song was there); and a sync asked for after that has completed
/// successfully. A sync that fails leaves the count at 0 until a later one succeeds. A change in the number of songs waiting or ready starts
/// over.
final waitedForFileProvider = NotifierProvider.autoDispose
    .family<WaitedForFile, int, DownloadTarget>(WaitedForFile.new);

class WaitedForFile extends Notifier<int> {
  WaitedForFile(this.target);

  final DownloadTarget target;

  @override
  int build() {
    final waiting = ref.watch(downloadPinStateProvider(target)
        .select((phone) => phone.waitingForFile));
    final key = target.keepKey;
    final server = key == null
        ? null
        : ref.watch(keepProvider.select((keep) {
            final group = keep.of(key);
            return group == null
                ? null
                : (ready: group.ready, coming: group.keeping + group.queued);
          }));
    if (waiting == 0 || server == null || server.coming > 0) return 0;

    var over = false;
    var due = false;
    var asked = false;
    var checked = false;
    DateTime? successBefore;
    SyncStatus? status;

    Future<void> check() async {
      final still = await ref.read(waitingForFileNowProvider)(target);
      if (!over) state = still;
    }

    void step() {
      final now = status;
      if (!due || checked || now == null || now.isSyncing) return;
      if (!asked) {
        asked = true;
        successBefore = now.lastSuccessAt;
        ref.read(downloadSyncRequestProvider)();
      } else if (now.lastSuccessAt != successBefore) {
        checked = true;
        unawaited(check());
      }
    }

    // Listened to, not watched: every page of a sync changes the status, and a rebuild would start the grace over.
    ref.listen(syncStatusProvider, (_, next) {
      status = next.value;
      step();
    }, fireImmediately: true);
    final timer = Timer(ref.watch(waitingForFileGraceProvider), () {
      due = true;
      step();
    });
    ref.onDispose(() {
      over = true;
      timer.cancel();
    });
    return 0;
  }
}

/// The line under a download's title, the same on every screen: the phone's own table, what the server says about its stage, and why the phone waits.
/// On a plain music server it is exactly the line the app has always shown. `null` when the person has not downloaded this.
final downloadLineProvider =
    Provider.autoDispose.family<DownloadLine?, DownloadTarget>((ref, target) {
  final PinState phone = ref.watch(downloadPinStateProvider(target));
  if (!phone.pinned) return null;
  final keep = ref.watch(keepProvider);
  final key = target.keepKey;
  final group = key == null ? null : keep.of(key);
  final stopping =
      ref.watch(stoppingProvider.select((s) => s.contains(target.key)));
  // Only where the line can use it: an Encore server that has answered for this download.
  final waited = group != null &&
      phone.waitingForFile > 0 &&
      ref.watch(waitedForFileProvider(target)) == phone.waitingForFile;
  final line = describeDownload(DownloadFacts(
    phoneDone: phone.done,
    phoneTotal: phone.total,
    phoneActive: phone.active,
    phoneFailed: phone.failed,
    phoneMovable: waited ? phone.movable : phone.movable + phone.waitingForFile,
    phoneWaitingForFile: waited ? phone.waitingForFile : 0,
    confirmedEmpty: phone.confirmedEmpty,
    stopped: phone.stopped,
    serverKeeps: keep.supported && key != null,
    wait: ref.watch(phoneWaitProvider),
    server: group == null
        ? null
        : ServerStage(
            total: group.total,
            ready: group.ready,
            keeping: group.keeping,
            queued: group.queued,
            failed: group.failed,
            retryable: group.retryable,
            restingUntil: keep.restingUntil,
          ),
  ));
  // The moment after Stop is pressed: the bar where it was, no button, nothing red (S-16 "Stopping…"). A download that is finished has nothing to stop.
  return stopping && line.canStop ? line.asStopping() : line;
});
