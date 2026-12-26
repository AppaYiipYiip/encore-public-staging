import 'dart:io';

import 'package:encore/app/download_keep_alive.dart';
import 'package:encore/domain/download_card.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// N-40: a playlist download must keep going after the person leaves, closes or
/// swipes the app away. Today the copy lives in the app process and a swipe
/// kills it (measured on a phone, 26 Nov 2026). The keep-alive is the
/// foreground service that holds that process, with the one download card.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('the manifest keeps a download after a swipe with a dataSync service',
      () {
    final manifest =
        File('android/app/src/main/AndroidManifest.xml').readAsStringSync();
    expect(manifest.contains('DownloadKeepAliveService'), isTrue,
        reason:
            'without a dataSync service the swipe kills the process and the copy stops');
    expect(manifest.contains('foregroundServiceType="dataSync"'), isTrue);
    expect(manifest.contains('android:stopWithTask="false"'), isTrue,
        reason: 'a swipe removes the task; the service must stay');
    expect(manifest.contains('android.permission.FOREGROUND_SERVICE_DATA_SYNC'),
        isTrue);
    expect(manifest.contains('FOREGROUND_SERVICE_MEDIA_PLAYBACK'), isTrue,
        reason: 'playback keeps its own service; this adds the download one');
  });

  test('the background sync job still never feeds the download manager', () {
    final sync = File('lib/app/background_sync.dart').readAsStringSync();
    expect(sync.contains('DownloadManager'), isFalse,
        reason:
            'the manager is kept alive with the process; the periodic job is not the download');
  });

  test(
      'a running playlist download asks to be kept; a finished, stopped or import-only job does not',
      () {
    const playlist = CardJob(
      key: 'pin:playlist:p1',
      name: 'Night ride',
      text: '12 of 40 on this phone',
      songs: 40,
      onPhone: 12,
    );
    const done = CardJob(
      key: 'pin:playlist:p1',
      name: 'Night ride',
      text: '40 of 40 on this phone',
      songs: 40,
      onPhone: 40,
      phase: CardPhase.ready,
    );
    const stopped = CardJob(
      key: 'pin:playlist:p1',
      name: 'Night ride',
      text: 'Stopped',
      songs: 40,
      onPhone: 12,
      phase: CardPhase.stopped,
    );
    const importing = CardJob(
      key: 'import:i1',
      name: 'Night ride',
      text: 'Importing',
      songs: 40,
      kind: CardJobKind.import,
    );

    expect(downloadNeedsKeepAlive(const [playlist]), isTrue);
    expect(downloadNeedsKeepAlive(const [done]), isFalse);
    expect(downloadNeedsKeepAlive(const [stopped]), isFalse);
    expect(downloadNeedsKeepAlive(const [importing]), isFalse);
    expect(downloadNeedsKeepAlive(const []), isFalse);
  });

  test(
      'the keep-alive talks to Android on its own channel and uses the one download card id',
      () async {
    const channel = MethodChannel('app.encore/download_keep');
    final calls = <MethodCall>[];
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(channel, (call) async {
      calls.add(call);
      return true;
    });
    addTearDown(() {
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
          .setMockMethodCallHandler(channel, null);
    });

    final keep = MethodChannelDownloadKeepAlive();
    await keep.start();
    await keep.stop();

    expect(calls.map((c) => c.method), ['start', 'stop']);
    expect(kRunningCardId, 7410);
  });
}
