import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

import '../core/logger.dart';
import '../domain/download_card.dart';

/// Holds the Android process while a playlist (or album, or liked songs) is
/// still being copied to the phone (N-40). The copy is driven by
/// [DownloadManager] in this isolate; a swipe kills the process unless a
/// foreground service of type dataSync is running. The service uses the one
/// download card ([kRunningCardId]), never a second notification.
///
/// [start] also starts AudioService. audio_service 0.18.19 only starts it when
/// playing becomes true; a swipe unbinds the activity, and a media service
/// that was never started is destroyed, which disposes the cached Flutter
/// engine. [releaseMedia] takes that start back once the copy has ended.
///
/// Wi-Fi only and the storage limit stay in the manager: this only keeps the
/// process, it never starts a transfer.
abstract interface class DownloadKeepAlive {
  /// Starts the service. `false` when Android refused (the app was not in
  /// front, or this is not Android).
  Future<bool> start();

  Future<void> stop();

  /// Takes back the start of AudioService. Only call it while no song is
  /// loaded: with the activity gone it ends the media service.
  Future<void> releaseMedia();
}

/// Whether the phone still has a download the person is waiting for. An
/// import alone is the server's work: the phone is not copying files, so it
/// does not hold a data-sync service. A stopped or finished download does not
/// either.
bool downloadNeedsKeepAlive(List<CardJob> jobs) => jobs.any(
      (job) => job.kind == CardJobKind.download && job.running,
    );

/// Talks to [DownloadKeepAliveService] on Android. Other platforms do nothing.
class MethodChannelDownloadKeepAlive implements DownloadKeepAlive {
  MethodChannelDownloadKeepAlive({MethodChannel? channel})
      : _channel = channel ?? const MethodChannel('app.encore/download_keep');

  final MethodChannel _channel;

  bool get _android =>
      !kIsWeb && defaultTargetPlatform == TargetPlatform.android;

  @override
  Future<bool> start() async {
    if (!_android) return false;
    try {
      return await _channel.invokeMethod<bool>('start') ?? false;
    } on Object catch (error) {
      Log.warn('downloads', 'could not keep the download running', error);
      return false;
    }
  }

  @override
  Future<void> stop() async {
    if (!_android) return;
    try {
      await _channel.invokeMethod<void>('stop');
    } on Object catch (error) {
      Log.warn('downloads', 'could not release the download keep-alive', error);
    }
  }

  @override
  Future<void> releaseMedia() async {
    if (!_android) return;
    try {
      await _channel.invokeMethod<void>('releaseMedia');
    } on Object catch (error) {
      Log.warn('downloads', 'could not release the media service', error);
    }
  }
}

/// A keep-alive that records what it was asked, for tests.
class RecordingDownloadKeepAlive implements DownloadKeepAlive {
  final List<String> calls = [];
  bool startSucceeds = true;
  bool held = false;

  @override
  Future<bool> start() async {
    calls.add('start');
    held = startSucceeds;
    return startSucceeds;
  }

  @override
  Future<void> stop() async {
    calls.add('stop');
    held = false;
  }

  @override
  Future<void> releaseMedia() async => calls.add('releaseMedia');
}
