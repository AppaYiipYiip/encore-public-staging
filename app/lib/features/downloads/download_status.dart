import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show ProviderListenable;

import '../../app/providers.dart' show sessionProvider;
import '../../core/logger.dart';
import '../../data/encore/encore_models.dart';
import '../../data/repos/downloads_repository.dart';
import '../../design/tokens.dart';
import '../../domain/download_line.dart' show DownloadLine, phoneFailureWords;
import '../../domain/download_stop_words.dart';
import '../common/encore_sheet.dart';
import '../common/format.dart';
import 'download_line_providers.dart';
import 'download_providers.dart';
import 'keep_providers.dart';
import 'remove_download_dialog.dart';

/// The songs the PHONE could not take. Their sentences are in plain words (`phoneFailureWords`); the raw text the downloader recorded is never shown.
final phoneFailuresProvider = StreamProvider.autoDispose
    .family<List<FailedSong>, DownloadTarget>((ref, target) {
  final repo = ref.watch(downloadsRepositoryProvider);
  if (repo == null) return Stream.value(const []);
  return target.isRelease
      ? repo.watchFailedSongsIn(target.releaseRefIds)
      : repo.watchFailedSongs(target.type!, target.id);
});

/// The songs of a download that did not come, with the sentence for each: the server's (the cause for the Host, the plain fact for a member) and the
/// phone's.
final keepFailuresProvider = Provider.autoDispose
    .family<List<KeepFailure>, DownloadTarget>((ref, target) {
  final key = target.keepKey;
  final server = key == null
      ? const <KeepFailure>[]
      : ref.watch(keepProvider.select((s) => s.of(key)?.failures)) ??
          const <KeepFailure>[];
  final phone = ref.watch(phoneFailuresProvider(target)).value ?? const [];
  return [
    ...server,
    for (final f in phone)
      KeepFailure(
        ref: f.ref,
        title: f.title,
        artist: f.artist,
        reason: phoneFailureWords(f.error),
        retry: true,
      ),
  ];
});

/// What Retry does: asks the server again for the songs it failed to get (`keep/retry`), and the phone again for the files it could not take.
/// Both, because a download can be stuck on either side and the person pressed one button.
final retryDownloadProvider =
    Provider<Future<void> Function(DownloadTarget target)>((ref) {
  return (target) async {
    final key = target.keepKey;
    if (key != null) await ref.read(keepProvider.notifier).retry(key);
    // A song can also be missing because this phone and the server disagree on what the download holds or where a song's file is (RS1-dl99): a
    // sync brings the phone's side up to date.
    ref.read(sessionProvider).value?.scheduler.requestSync();
    await ref.read(downloadActionsProvider).retry();
  };
});

/// "Try again" on one song's row: the failed transfers are tried now. No pin is made, so a song that came with a playlist stays the playlist's.
void retrySongDownload(WidgetRef ref, String trackId) {
  // A song the server gave up on inside a playlist or a release is asked for again through that download.
  for (final group in ref.read(keepProvider).groups.values) {
    if (group.failures.any((f) => f.ref == trackId)) {
      unawaited(ref.read(keepProvider.notifier).retry(group.key));
    }
  }
  unawaited(
    ref.read(retryDownloadProvider)(
      DownloadTarget.pin(PinTargetType.track, trackId),
    ),
  );
}

/// What Stop does: stores the person's Stop and waits until the transfers in flight are cancelled ("Stopping…" is what the line says meanwhile). When the
/// stop cannot be stored the line goes back to what it was and its Stop, with no sentence (S-16): nothing was lost.
final stopDownloadProvider =
    Provider<Future<void> Function(DownloadTarget target)>((ref) {
  return (target) async {
    final stopping = ref.read(stoppingProvider.notifier)..begin(target.key);
    try {
      await ref.read(downloadActionsProvider).stop(target.pins);
    } on Object catch (error) {
      Log.warn('downloads', 'the stop could not be stored', error);
    } finally {
      stopping.end(target.key);
    }
  };
});

/// What Resume does: takes the Stop off the download; the songs that were not on the phone are asked for again, and the server is asked again too
/// (`keep/ask`, see `KeepController`).
final resumeDownloadProvider =
    Provider<Future<void> Function(DownloadTarget target)>((ref) {
  return (target) => ref.read(downloadActionsProvider).resume(target.pins);
});

/// The bar under a download's line: filled = on the phone, lighter = ready on the server (docs/design S-16). A stopped download's bar is grey, not the
/// accent and not amber (amber is a wait); in the moment after Stop is pressed the bar stays where it was, dimmed.
class DownloadBar extends StatelessWidget {
  const DownloadBar({
    super.key,
    required this.phoneFraction,
    required this.serverFraction,
    this.stopped = false,
    this.dimmed = false,
  });

  final double phoneFraction;
  final double serverFraction;
  final bool stopped;
  final bool dimmed;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final tone = stopped ? c.onBgMuted : c.accent;
    return ExcludeSemantics(
      child: Opacity(
        opacity: dimmed ? 0.5 : 1,
        child: SizedBox(
          height: 3,
          child: ClipRRect(
            borderRadius: BorderRadius.circular(2),
            child: Stack(
              fit: StackFit.expand,
              children: [
                ColoredBox(color: c.outline.withValues(alpha: 0.6)),
                FractionallySizedBox(
                  alignment: AlignmentDirectional.centerStart,
                  widthFactor: serverFraction.clamp(0.0, 1.0),
                  child: ColoredBox(color: tone.withValues(alpha: 0.35)),
                ),
                FractionallySizedBox(
                  alignment: AlignmentDirectional.centerStart,
                  widthFactor: phoneFraction.clamp(0.0, 1.0),
                  child: ColoredBox(color: tone),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

/// The line of the two stages for one download, with its bar, and - when songs did not come - how many, "See why" (the download's sheet names each
/// one, with a few words of reason) and Retry when asking again can help. Never the names on the page itself. Shows
/// nothing for a download the person has not made, one that is finished, and the line a plain music server has always had (its screens keep their own).
class DownloadStatus extends ConsumerWidget {
  const DownloadStatus({
    super.key,
    required this.target,
    required this.name,
    this.showLine = true,
    this.padding = EdgeInsets.zero,
  });

  final DownloadTarget target;

  /// The download's own name: the title of its sheet, which "See why" opens.
  final String name;

  /// Draw the line's text too. A row that already says it in its own subtitle passes `false` and gets only the bar and what follows.
  final bool showLine;

  /// Space around the status. It is part of the status, not of the row around it: when nothing is shown (a plain music server, a finished download)
  /// it takes no room at all, so those rows look exactly as they did.
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final line = ref.watch(downloadLineProvider(target));
    if (line == null || !line.twoStages || line.complete) {
      return const SizedBox.shrink();
    }
    // Only while the line itself speaks of songs that did not come (not while the phone waits: the server's side is stale then).
    final failures = line.failed > 0
        ? ref.watch(keepFailuresProvider(target))
        : const <KeepFailure>[];
    final lost =
        '${line.failed == 1 ? '1 song' : '${line.failed} songs'} could not be downloaded';
    // Nothing more is coming: the one thing to say is what did not come, not the two numbers beside it.
    final onlyLost = line.failed > 0 && line.stuck && !line.stopped;
    final style = context.text.bodyMedium;
    return Padding(
        padding: padding,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          mainAxisSize: MainAxisSize.min,
          children: [
            if (showLine) Text(onlyLost ? lost : line.text, style: style),
            const SizedBox(height: Space.xs),
            DownloadBar(
                phoneFraction: line.phoneFraction,
                serverFraction: line.serverFraction,
                stopped: line.stopped,
                dimmed: line.stopping),
            // Retry never stands alone (owner, 7 Nov 2026: "a download that has no failed, or at least I can't tell it failed, why does it have a
            // Retry button"): while songs are still coming the line speaks of progress only, so the failures are told on their own line, whether or not
            // the names follow.
            if (line.failed > 0 &&
                !(showLine && onlyLost) &&
                !line.text.contains('did not come'))
              Text(lost, style: style),
            // Stop stands where Retry stands (S-16): under the line and the bar, in every place the status is drawn. Resume takes Stop's place on a
            // stopped download, which has no Retry (it would send asks, which a stopped download does not).
            if (line.canStop ||
                line.stopped ||
                failures.isNotEmpty ||
                (line.failed > 0 && line.canRetry))
              Align(
                alignment: AlignmentDirectional.centerStart,
                child: Wrap(
                  children: [
                    if (line.canStop)
                      TextButton(
                        onPressed: () =>
                            unawaited(ref.read(stopDownloadProvider)(target)),
                        child: Semantics(
                          label: 'Stop the download',
                          excludeSemantics: true,
                          child: const Text('Stop'),
                        ),
                      ),
                    if (line.stopped)
                      TextButton(
                        onPressed: () =>
                            unawaited(ref.read(resumeDownloadProvider)(target)),
                        child: Semantics(
                          label: 'Resume the download',
                          excludeSemantics: true,
                          child: const Text('Resume'),
                        ),
                      ),
                    if (line.failed > 0 && line.canRetry)
                      TextButton(
                        onPressed: () =>
                            ref.read(retryDownloadProvider)(target),
                        child: Semantics(
                          label: 'Retry the songs that did not come',
                          excludeSemantics: true,
                          child: const Text('Retry'),
                        ),
                      ),
                    // Only when the sheet has something to name: a press must not open an empty list.
                    if (failures.isNotEmpty)
                      TextButton(
                        style: TextButton.styleFrom(
                            minimumSize: const Size(48, 48),
                            tapTargetSize: MaterialTapTargetSize.padded),
                        onPressed: () => unawaited(openDownloadOptions(
                            context, ref,
                            download: target, name: name, failures: failures)),
                        child: const Text('See why'),
                      ),
                  ],
                ),
              ),
          ],
        ));
  }
}

const DownloadStopWords _words = DownloadStopWords();

/// What a row of the download's sheet asks for.
enum DownloadSheetChoice { retry, stop, resume, remove }

/// The download's own sheet (the one the ring opens), showing what it is and - when [failures] are given - every song that did not come, each with
/// its reason (Downloads 31). Answers what the person chose, or `null` for Keep downloaded and a tap outside.
Future<DownloadSheetChoice?> showDownloadSheet(
  BuildContext context, {
  required String name,
  required PinState state,
  String? waiting,
  DownloadLine? line,
  List<KeepFailure> failures = const [],
  bool canRemove = true,
}) =>
    showEncoreSheet<DownloadSheetChoice>(
      context: context,
      builder: (sheet) => _DownloadSheet(
          name: name,
          state: state,
          waiting: waiting,
          line: line,
          failures: failures,
          canRemove: canRemove),
    );

/// Opens the download's own sheet and does what the person chose: Stop, Resume, Retry, or Remove after its question.
///
/// [state] is what the sheet shows (the button's state as it was drawn); read from the pins when it is not given. [stateOverride] is the state of a
/// target the pins do not know as one thing (the moment a catalogue release is still being saved), and [onRemove] replaces the plain unpin.
/// [failures] names the songs that did not come, when the sheet was opened from a line that names them.
Future<void> openDownloadOptions(
  BuildContext context,
  WidgetRef ref, {
  required DownloadTarget download,
  required String name,
  PinState? state,
  PinState? stateOverride,
  Future<String?> Function()? onRemove,
  List<KeepFailure> failures = const [],
}) async {
  final PinState current =
      state ?? ref.read<PinState>(downloadPinStateProvider(download));
  final navigator = Navigator.of(context, rootNavigator: true);
  final messenger = ScaffoldMessenger.of(context);
  final stop = ref.read(stopDownloadProvider);
  final resume = ref.read(resumeDownloadProvider);
  final retry = ref.read(retryDownloadProvider);
  final actions = ref.read(downloadActionsProvider);
  // What the question reads while it is open: the download as it is then, not as it was when the sheet opened.
  final plain = download.isRelease
      ? null
      : DownloadTarget.pin(download.type!, download.id);
  final ProviderListenable<PinState> live =
      plain == download && stateOverride != null
          ? Provider.autoDispose<PinState>((_) => stateOverride)
          : downloadPinStateProvider(download);
  final choice = await showDownloadSheet(
    context,
    name: name,
    state: current,
    waiting: ref.read(downloadsWaitProvider),
    line: ref.read(downloadLineProvider(download)),
    // Opened from the button too, not only from "See why": the server's reasons are there either way.
    failures: failures.isNotEmpty
        ? failures
        : ref.read(keepFailuresProvider(download)),
    // A row that can do nothing is not offered: a release has no pin of its own here (its remove is
    // the album page's, passed as [onRemove]).
    canRemove: onRemove != null || download.type != null,
  );
  switch (choice) {
    case DownloadSheetChoice.remove:
      // Remove is the one thing that deletes, and it always asks first (S-96): Cancel changes nothing.
      if (!await confirmRemoveDownload(navigator, name: name, state: live)) {
        return;
      }
      String? note;
      if (onRemove != null) {
        note = await onRemove();
      } else if (download.type != null) {
        await actions.unpin(download.type!, download.id);
      }
      messenger
        ..hideCurrentSnackBar()
        ..showSnackBar(
            SnackBar(content: Text(note ?? 'Removed $name from this phone')));
    case DownloadSheetChoice.stop:
      // Keeps every file that is on the phone; no question (it deletes nothing and Resume undoes it).
      unawaited(stop(download));
    case DownloadSheetChoice.resume:
      unawaited(resume(download));
    case DownloadSheetChoice.retry:
      // The server again for the songs it failed to get, and the phone again for the files it could not take.
      await retry(download);
    case null:
      break;
  }
}

class _DownloadSheet extends StatelessWidget {
  const _DownloadSheet(
      {required this.name,
      required this.state,
      this.waiting,
      this.line,
      this.failures = const [],
      this.canRemove = true});

  final String name;
  final PinState state;

  /// The line of the two stages, when the server keeps songs: it replaces the phone-only wording.
  final DownloadLine? line;

  /// Why nothing is moving ("Waiting for Wi-Fi"), when that is the case.
  final String? waiting;

  /// The songs that did not come, each with its reason.
  final List<KeepFailure> failures;

  /// Whether Remove is offered: only when there is a real remove behind it.
  final bool canRemove;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final size = formatBytes(state.bytes);
    final stages = line != null && line!.twoStages && !line!.complete;
    final title = stages
        ? line!.text
        : switch (state.phase) {
            PinPhase.empty => 'Nothing to download yet',
            PinPhase.complete => 'Downloaded',
            PinPhase.attention => 'Some songs could not be downloaded',
            PinPhase.stopped => 'Stopped - ${state.done} of ${state.total}',
            _ => waiting == null
                ? 'Downloading ${state.done} of ${state.total}'
                : '$waiting - ${state.done} of ${state.total}',
          };
    // A stopped download sends no asks, so there is no "Try again now" until Resume (S-96 "stopped").
    final isStopped = state.phase == PinPhase.stopped;
    // Stop is offered while songs are coming (the line says so): not on a finished download, not on one with only songs that did not come, and not
    // on the line a plain music server has always had (no Stop is drawn for it).
    final canStop = !isStopped && line != null && line!.canStop;
    // Asking again is offered only when it can change something: where songs did not come, the line says whether it can (a download the phone
    // calls "needs attention" may hold nothing but songs nobody can get).
    final lost = line != null && line!.failed > 0;
    final canTryAgain = !isStopped &&
        (lost ? line!.canRetry : state.phase == PinPhase.attention);
    return SafeArea(
      // The rows can be taller than a small phone with large text (the sheet has a row more since N-39, and each row a line): it scrolls instead of
      // running off the bottom.
      child: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(
            Space.gutter, Space.lg, Space.gutter, Space.md),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(name,
                maxLines: 2,
                overflow: TextOverflow.ellipsis,
                style: context.text.titleLarge),
            const SizedBox(height: Space.xs),
            Text(
              state.phase == PinPhase.empty
                  ? 'Songs you add will download by themselves.'
                  : '$title - ${plural(state.total, 'song')}'
                      '${state.bytes > 0 ? ', $size on this phone' : ''}',
              style: context.text.bodyMedium,
            ),
            // Every failed song the server named, with a few words why; the server's owner also reads the whole sentence. A hundred of
            // them scroll in a box of their own, so that the buttons under it stay where they can be pressed.
            if (failures.isNotEmpty)
              ConstrainedBox(
                key: const Key('failed-songs'),
                constraints: BoxConstraints(
                    maxHeight: MediaQuery.sizeOf(context).height * 0.18),
                child: Scrollbar(
                  child: SingleChildScrollView(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        for (final f in failures) ...[
                          Padding(
                            padding: const EdgeInsets.only(top: Space.sm),
                            child: Text(
                                f.title.isEmpty
                                    ? f.words
                                    : '${f.title}: ${f.words}',
                                style: context.text.bodySmall),
                          ),
                          if (f.detail != null)
                            Text(f.detail!,
                                style: context.text.bodySmall
                                    ?.copyWith(color: c.onBgMuted)),
                        ],
                      ],
                    ),
                  ),
                ),
              ),
            // The server names only so many: the rest are counted, in words that are no press.
            if (failures.isNotEmpty && (line?.failed ?? 0) > failures.length)
              Padding(
                padding: const EdgeInsets.only(top: Space.xs),
                child: Text('and ${line!.failed - failures.length} more',
                    style: context.text.bodySmall),
              ),
            const SizedBox(height: Space.lg),
            if (canTryAgain)
              ListTile(
                leading: const Icon(Icons.refresh_rounded),
                title: const Text('Try again now'),
                onTap: () =>
                    Navigator.of(context).pop(DownloadSheetChoice.retry),
              ),
            if (canStop)
              ListTile(
                leading: const Icon(Icons.stop_circle_outlined),
                title: Text(_words.stop()),
                subtitle: Text(_words.stopKeeps(onPhone: state.done)),
                onTap: () =>
                    Navigator.of(context).pop(DownloadSheetChoice.stop),
              ),
            if (isStopped)
              ListTile(
                leading: const Icon(Icons.play_circle_outline_rounded),
                title: Text(_words.resume()),
                subtitle: Text(_words.resumeCopies()),
                onTap: () =>
                    Navigator.of(context).pop(DownloadSheetChoice.resume),
              ),
            if (canRemove)
              ListTile(
                leading: Icon(Icons.delete_outline_rounded, color: c.danger),
                title: Text(_words.removeDownload(),
                    style: TextStyle(color: c.danger)),
                subtitle: Text(_words.removeAsksFirst()),
                onTap: () =>
                    Navigator.of(context).pop(DownloadSheetChoice.remove),
              ),
            ListTile(
              leading: const Icon(Icons.close_rounded),
              title: Text(_words.keepDownloaded()),
              onTap: () => Navigator.of(context).pop(),
            ),
          ],
        ),
      ),
    );
  }
}
