import 'package:audio_service/audio_service.dart';
import 'package:encore/app/download_keep_alive.dart';
import 'package:encore/app/playback_providers.dart';
import 'package:encore/domain/download_card.dart';
import 'package:encore/features/downloads/download_card_jobs.dart';
import 'package:encore/features/downloads/download_keep_alive_wiring.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:encore/playback/download_engine_hold.dart';
import 'package:encore/playback/encore_audio_handler.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

class _Jobs extends Notifier<List<CardJob>> {
  @override
  List<CardJob> build() => const [];

  void set(List<CardJob> jobs) => state = jobs;
}

final _jobsSource = NotifierProvider<_Jobs, List<CardJob>>(_Jobs.new);

CardJob _playlist({CardPhase phase = CardPhase.running}) => CardJob(
      key: 'pin:playlist:pl_1',
      name: 'Night ride',
      text: '12 of 40 on this phone',
      songs: 40,
      onPhone: 12,
      phase: phase,
    );

void main() {
  // Whether the app is in front is read from the widgets binding.
  TestWidgetsFlutterBinding.ensureInitialized();
  late RecordingDownloadKeepAlive keep;
  late ProviderContainer c;
  late EncoreAudioHandler handler;

  setUp(() {
    DownloadEngineHold.held = false;
    keep = RecordingDownloadKeepAlive();
    handler = EncoreAudioHandler();
    c = ProviderContainer(overrides: [
      downloadKeepAliveProvider.overrideWithValue(keep),
      audioHandlerProvider.overrideWithValue(Future.value(handler)),
      downloadCardJobsProvider.overrideWith((ref) => ref.watch(_jobsSource)),
      downloadManagerProvider.overrideWith((ref) async => null),
    ]);
    addTearDown(c.dispose);
    c.listen(downloadKeepAliveApplyProvider, (_, __) {});
  });

  Future<void> turn() => Future<void>.delayed(const Duration(milliseconds: 20));

  test('a running playlist download starts the keep-alive; finishing stops it',
      () async {
    await turn();
    expect(keep.calls, ['stop', 'releaseMedia']);

    c.read(_jobsSource.notifier).set([_playlist()]);
    await turn();
    expect(keep.held, isTrue);
    expect(c.read(downloadKeepAliveHeldProvider), isTrue);
    expect(DownloadEngineHold.held, isTrue,
        reason:
            'a swipe must keep the Flutter engine while the playlist copy runs');

    c.read(_jobsSource.notifier).set([_playlist(phase: CardPhase.ready)]);
    await turn();
    expect(keep.held, isFalse);
    expect(c.read(downloadKeepAliveHeldProvider), isFalse);
    expect(DownloadEngineHold.held, isFalse);
    expect(keep.calls.where((c) => c == 'start'), isNotEmpty);
    expect(keep.calls.sublist(keep.calls.length - 2), ['stop', 'releaseMedia'],
        reason: 'no song is loaded, so the start of the media service is '
            'taken back');
  });

  test('a loaded song keeps the media service when the copy ends', () async {
    c.read(_jobsSource.notifier).set([_playlist()]);
    await turn();
    handler.playbackState.add(
      PlaybackState(processingState: AudioProcessingState.ready),
    );
    keep.calls.clear();

    c.read(_jobsSource.notifier).set([_playlist(phase: CardPhase.ready)]);
    await turn();
    expect(keep.calls, ['stop']);
  });

  test(
      'Wi-Fi only and the storage limit are not this layer: a waiting download still holds',
      () async {
    c.read(_jobsSource.notifier).set([
      const CardJob(
        key: 'pin:playlist:pl_1',
        name: 'Night ride',
        text: 'Waiting for Wi-Fi',
        songs: 40,
        onPhone: 0,
      ),
    ]);
    await turn();
    expect(keep.held, isTrue,
        reason:
            'the manager still refuses to transfer; the process must stay so it can start when Wi-Fi returns');
  });
}
