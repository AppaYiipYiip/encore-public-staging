// The app's real backend, both of its players, over a fake platform.
// ignore_for_file: depend_on_referenced_packages
import 'dart:async';

import 'package:encore/core/perf.dart';
import 'package:encore/playback/audio_backend.dart';
import 'package:encore/playback/just_audio_backend.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:just_audio/just_audio.dart' as ja;
import 'package:just_audio_platform_interface/just_audio_platform_interface.dart';

import '../support/fake_just_audio_platform.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  late FakeJustAudioPlatform platform;
  late JustAudioBackend backend;
  late List<BackendError> errors;
  late List<bool> interruptions;

  setUpAll(() => PerfMonitor.instance.logToConsole = false);

  setUp(() {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('com.ryanheise.audio_session'),
            (call) async => null);
    platform = FakeJustAudioPlatform();
    JustAudioPlatform.instance = platform;
    interruptions = [];
    backend = JustAudioBackend(
      androidEffects: true,
      newPlayer: ({required pipeline, required handleInterruptions}) {
        interruptions.add(handleInterruptions);
        return ja.AudioPlayer(
          audioPipeline: pipeline,
          handleInterruptions: handleInterruptions,
        );
      },
    );
    errors = [];
    backend.errors.listen(errors.add);
  });

  tearDown(() => backend.dispose());

  Future<void> settle() =>
      Future<void>.delayed(const Duration(milliseconds: 30));

  AudioSourceSpec spec(int uid, String word) =>
      AudioSourceSpec(uid: uid, uri: Uri.parse('https://srv/$word.opus'));

  /// The song "first" is loaded and sounding.
  Future<void> playFirst() async {
    await backend.setSources([spec(1, 'first')], loadAttempt: 1);
    await backend.play();
    await settle();
  }

  Future<bool> fadeToSecond(
      {Duration duration = const Duration(seconds: 6)}) async {
    final started = await backend.crossfadeTo(spec(2, 'second'),
        duration: duration, fromVolume: 1, toVolume: 0.5, toBoostDb: 4);
    await settle();
    return started;
  }

  test('a next song that cannot load says nothing about the one playing',
      () async {
    await playFirst();
    platform.broken.add('second');

    expect(await fadeToSecond(), isFalse);

    expect(errors, isEmpty,
        reason: 'the engine takes one for a failure of the current song');
    expect(backend.isCrossfading, isFalse);
  });

  test('a next song that hangs is given up when this one would end', () async {
    await playFirst();
    platform.holds['second'] = Completer<void>();

    expect(await fadeToSecond(duration: const Duration(milliseconds: 200)),
        isFalse);
    expect(errors, isEmpty);
    expect(platform.of('second').log, isNot(contains('play')));
  });

  test('a next song that fails during the overlap is not the current one',
      () async {
    await playFirst();
    await fadeToSecond();

    platform
        .of('second')
        .fail(PlatformException(code: '0', message: 'Source error'));
    await settle();

    expect(errors.where((e) => e.loadAttempt == 1), isEmpty,
        reason: 'the engine takes that for a failure of the current song');
    expect(errors.single.incomingUid, 2);
    expect(backend.isCrossfading, isFalse, reason: 'the fade is over');
    expect(platform.of('first').log.last, 'volume 1.00');
  });

  test('both players take calls and unplugged headphones', () async {
    await playFirst();

    await fadeToSecond();

    expect(interruptions, [true, true]);
  });

  test(
      'the second player has the equalizer and the boost, before and after it '
      'takes over', () async {
    await playFirst();
    final bands = (await backend.equalizer!.parameters).bands;
    await backend.equalizer!.setEnabled(true);
    await bands[0].setGain(0.6);

    await fadeToSecond();

    final second = platform.of('second');
    expect(
        second.effects.keys, {'AndroidEqualizer', 'AndroidLoudnessEnhancer'});
    expect(second.effects['AndroidEqualizer']!['enabled'], isTrue);
    expect(second.effects['AndroidLoudnessEnhancer']!['enabled'], isTrue,
        reason: "the incoming song's own boost");
    expect(second.log, contains('band 0 0.60'));
    expect(
        second.log.indexOf('band 0 0.60'), lessThan(second.log.indexOf('play')),
        reason: 'the curve is in place before it is heard');

    // The person moves a slider during the fade.
    await bands[1].setGain(0.3);
    await settle();
    expect(second.log, contains('band 1 0.30'));

    // And after the second player has taken over.
    await backend.finishCrossfade();
    await bands[2].setGain(0.9);
    await backend.setLoudnessBoost(2);
    await settle();
    expect(second.log, contains('band 2 0.90'));
    expect(second.log.where((l) => l.startsWith('boost')), isNotEmpty);
    expect(
        platform.of('first').log.where((l) => l.startsWith('boost')), isEmpty);
  });

  test('a stream that fails as the next song takes over is not lost', () async {
    await playFirst();
    await fadeToSecond();
    final second = platform.of('second');
    final gate = second.volumeGate = Completer<void>();

    final handover = backend.finishCrossfade();
    await settle();
    second.fail(PlatformException(code: '0', message: 'Source error'));
    await settle();
    gate.complete();
    await handover;

    expect(errors.single.incomingUid, isNull,
        reason: 'it is the song that plays by now');
    expect(errors.single.loadAttempt, 1);
  });

  test('a pause while the next song loads: it never starts', () async {
    await playFirst();
    final hold = platform.holds['second'] = Completer<void>();
    final fade = fadeToSecond();
    await settle();

    // A call, or the headphones pulled out: the player pauses itself.
    platform.of('first').sayPaused();
    await settle();
    hold.complete();
    expect(await fade, isFalse);

    expect(platform.of('second').log, isNot(contains('play')));
    expect(backend.isCrossfading, isFalse);
  });
}
