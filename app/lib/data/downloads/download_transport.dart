import 'dart:convert';

import 'package:flutter/foundation.dart';

import '../../domain/audio_quality.dart';

/// What a transfer was started for, kept with the task's metadata.
///
/// The downloader keeps ONE string with each task and hands it back with every update of it,
/// also after the process was killed (as it does the path, B21). The manager writes what the
/// transfer was asked for there, so a completion replayed after a restart is judged by it and
/// never by a track row a sync may have changed since.
@immutable
class TransferStart {
  const TransferStart({
    required this.original,
    required this.extension,
    this.bitRate,
    this.durationSec,
    this.expectedBytes,
  });

  /// The song's own file was fetched: it is served as it is, so only its size is judged.
  final bool original;

  /// The extension the file was written as, and what its bytes must look like.
  final String extension;

  /// The bit rate of the level the transfer was made at (the MP3 length floor).
  final int? bitRate;

  /// The song's duration when the transfer started (the MP3 length floor).
  final int? durationSec;

  /// The song's size when the transfer started (what an original is checked against).
  final int? expectedBytes;

  /// The target as the ONE decision made it at the start.
  AudioTarget get target =>
      AudioTarget(original: original, extension: extension);

  Map<String, Object?> _toJson() => {
        'o': original,
        'e': extension,
        if (bitRate != null) 'b': bitRate,
        if (durationSec != null) 'd': durationSec,
        if (expectedBytes != null) 's': expectedBytes,
      };

  static TransferStart? _fromJson(Object? json) {
    if (json is! Map) return null;
    final original = json['o'];
    final extension = json['e'];
    if (original is! bool || extension is! String || extension.isEmpty) {
      return null;
    }
    int? at(String key) => json[key] is int ? json[key] as int : null;
    return TransferStart(
      original: original,
      extension: extension,
      bitRate: at('b'),
      durationSec: at('d'),
      expectedBytes: at('s'),
    );
  }
}

/// The one metadata string a task carries: its quality id and what it was started for.
///
/// Without a start record it is the bare quality id older builds wrote, so a task one of them
/// left on the phone is still read as it was.
String encodeTransferMetadata({String? qualityId, TransferStart? start}) {
  if (start == null) return qualityId ?? '';
  return jsonEncode({'q': qualityId, 'start': start._toJson()});
}

/// Reads [encodeTransferMetadata]. A bare quality id gives that quality and no start record;
/// text that cannot be read gives neither, and its completion is handled as before the record.
({String? qualityId, TransferStart? start}) decodeTransferMetadata(
    String? metaData) {
  final text = metaData ?? '';
  if (!text.startsWith('{')) {
    return (qualityId: text.isEmpty ? null : text, start: null);
  }
  try {
    final json = jsonDecode(text);
    if (json is! Map) return (qualityId: null, start: null);
    final quality = json['q'];
    return (
      qualityId: quality is String && quality.isNotEmpty ? quality : null,
      start: TransferStart._fromJson(json['start']),
    );
  } on FormatException {
    return (qualityId: null, start: null);
  }
}

/// What the manager asks the platform to fetch.
@immutable
class TransferRequest {
  const TransferRequest({
    required this.taskId,
    required this.url,
    required this.relativePath,
    this.requiresWifi = true,
    this.qualityId,
    this.start,
  });

  /// Stable id (`enc:<server>:<track>`), also used to cancel.
  final String taskId;
  final Uri url;

  /// Path under the app's private storage (`downloads/1/abc.opus`).
  final String relativePath;
  final bool requiresWifi;

  /// What the file of this transfer is made at (`AudioQuality.id`). The downloader keeps it with the task and hands it back with every update of the
  /// task ([TransferUpdate.qualityId]), also after the process was killed, as it does the path (B21). A completion records what the file IS, not what the
  /// database says the song wants NOW: the person's Stop ends a refresh's intent (the row stops saying what it was asked at) while its transfer can still
  /// finish (N-39, review of PR 119, round 2).
  final String? qualityId;

  /// What this transfer was started for, kept with the task like [qualityId] and handed back
  /// with its last word ([TransferUpdate.start]) - also after a restart.
  final TransferStart? start;
}

enum TransferStatus { enqueued, running, complete, failed, canceled, paused }

@immutable
class TransferUpdate {
  const TransferUpdate({
    required this.taskId,
    required this.status,
    this.progress,
    this.error,
    this.errorKind,
    this.httpStatus,
    this.relativePath,
    this.qualityId,
    this.start,
  });

  final String taskId;
  final TransferStatus status;

  /// 0..1 while running.
  final double? progress;

  /// What the platform said, kept for the database and the person's sentence. It is never logged as it
  /// is: it can name the server, the account or the person's folder (see [errorKind]).
  final String? error;

  /// The KIND of the failure, as the downloader names it (`TaskConnectionException`, `TaskHttpException`,
  /// ...): the one part of a platform failure the log may use. Null for a sentence this app wrote.
  final String? errorKind;

  /// The HTTP status of a failed transfer, when the downloader knows one (`TaskHttpException`), else null.
  final int? httpStatus;

  /// Where the task writes (the platform remembers it across process death),
  /// so a completion that arrives after a restart still knows its file (B21).
  final String? relativePath;

  /// What the file of the task is made at, as [TransferRequest.qualityId] asked (the platform keeps it with the task, like the path). `null` for a task
  /// that was handed over without one (a build before this field) and for updates that carry no task data (progress).
  final String? qualityId;

  /// What the task was started for, as [TransferRequest.start] wrote it (the platform keeps it
  /// with the task, like the path): `null` for a task an older build handed over, or metadata
  /// that cannot be read.
  final TransferStart? start;
}

/// Platform file transfer (ADR-038). The manager owns *what* to download;
/// this seam owns *how*: background execution, retries, notifications.
abstract interface class DownloadTransport {
  Stream<TransferUpdate> get updates;

  /// Task ids the platform still knows about (running / queued), used after
  /// an app restart to reconcile database state.
  Future<Set<String>> activeTaskIds();

  Future<void> start(TransferRequest request);

  /// Cancels the task. Answers `true` when the downloader had it and the attempt ends with a last word that is still to come (`canceled`, or the
  /// `complete` or `failed` of a transfer that ended in the very moment), and `false` when it knew no such task: then it sent nothing and no word will
  /// come for this cancel (the Stop's memory of late words counts on it, see `DownloadManager.stop`). Read in `BDPlugin.kt`: the downloader sends one
  /// `canceled` for EVERY unfinished work it still holds under the task id, so for an id that was cancelled before (the work is not enqueued as unique
  /// work) it can be more than one word. Since N-45 every attempt has a name of its own, so a cancel of one attempt cannot bring words about another.
  Future<bool> cancel(String taskId);

  /// Absolute path for [relativePath].
  Future<String> absolutePath(String relativePath);

  Future<int?> fileSize(String absolutePath);

  /// The first [count] bytes of the file (to recognise what it is, B23).
  Future<List<int>> readHead(String absolutePath, int count);

  /// The last [count] bytes of the file (to check that a converted copy really
  /// ends: an Ogg stream ends with its end-of-stream page).
  Future<List<int>> readTail(String absolutePath, int count);
  Future<void> deleteFile(String absolutePath);

  /// Replaces [to] with [from] in one step (used to swap in a refreshed
  /// copy); when it cannot, [to] must be left exactly as it was (B22).
  Future<void> rename(String from, String to);

  /// Called once at start-up: replay updates that arrived while the app was
  /// not running (a finished file, a cancel pressed on a notification of an
  /// older build). It completes only after every replayed update has been
  /// handed to [updates]: the manager handles them before it decides what a
  /// row whose task is gone means (N-39).
  Future<void> resume();
}
