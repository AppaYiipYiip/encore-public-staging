// The platform interface comes with just_audio; it is only named by tests.
// ignore_for_file: depend_on_referenced_packages
import 'dart:async';

import 'package:flutter/services.dart' show PlatformException;

import 'package:just_audio_platform_interface/just_audio_platform_interface.dart';

/// The platform side of `just_audio`, so the app's real backend (both of its
/// players) can run in a test. Each activation of a player is one
/// [FakePlatformPlayer], with a log of what it was told, in order.
class FakeJustAudioPlatform extends JustAudioPlatform {
  final List<FakePlatformPlayer> players = [];

  /// A load of an address holding this word waits for the completer.
  final Map<String, Completer<void>> holds = {};

  /// A load of an address holding one of these words fails.
  final Set<String> broken = {};

  /// The newest player that was asked to load an address holding [word].
  FakePlatformPlayer of(String word) =>
      players.lastWhere((p) => p.uri.contains(word));

  @override
  Future<AudioPlayerPlatform> init(InitRequest request) async {
    final player = FakePlatformPlayer(this, request);
    players.add(player);
    return player;
  }

  @override
  Future<DisposePlayerResponse> disposePlayer(
      DisposePlayerRequest request) async {
    for (final p in players.where((p) => p.id == request.id)) {
      p.disposed = true;
    }
    return DisposePlayerResponse();
  }

  @override
  Future<DisposeAllPlayersResponse> disposeAllPlayers(
          DisposeAllPlayersRequest request) async =>
      DisposeAllPlayersResponse();
}

class FakePlatformPlayer extends AudioPlayerPlatform {
  FakePlatformPlayer(this.platform, this.request) : super(request.id);

  final FakeJustAudioPlatform platform;
  final InitRequest request;
  final List<String> log = [];
  String uri = '';
  bool disposed = false;

  /// When set, a volume change is answered only when it completes.
  Completer<void>? volumeGate;

  final _events = StreamController<PlaybackEventMessage>.broadcast();
  final _data = StreamController<PlayerDataMessage>.broadcast();

  /// The effects this player was built with, by type.
  Map<String, Map<dynamic, dynamic>> get effects => {
        for (final e in request.androidAudioEffects)
          e.toMap()['type'] as String: e.toMap(),
      };

  /// What the player's own event stream says when its stream fails.
  void fail(Object error) => _events.addError(error);

  /// The platform player says it no longer plays (a pause it made itself).
  void sayPaused() => _data.add(PlayerDataMessage(playing: false));

  @override
  Stream<PlaybackEventMessage> get playbackEventMessageStream => _events.stream;
  @override
  Stream<PlayerDataMessage> get playerDataMessageStream => _data.stream;

  void _ready() => _events.add(PlaybackEventMessage(
        processingState: ProcessingStateMessage.ready,
        updateTime: DateTime.now(),
        updatePosition: Duration.zero,
        bufferedPosition: Duration.zero,
        duration: const Duration(minutes: 3),
        icyMetadata: null,
        currentIndex: 0,
        androidAudioSessionId: 7,
      ));

  @override
  Future<LoadResponse> load(LoadRequest request) async {
    final source =
        request.audioSourceMessage as ConcatenatingAudioSourceMessage;
    uri = [
      for (final c in source.children) (c as UriAudioSourceMessage).uri,
    ].join(' ');
    log.add('load');
    for (final hold in platform.holds.entries) {
      if (uri.contains(hold.key)) await hold.value.future;
    }
    if (platform.broken.any(uri.contains)) {
      throw PlatformException(code: '0', message: 'Source error');
    }
    scheduleMicrotask(_ready);
    return LoadResponse(duration: const Duration(minutes: 3));
  }

  @override
  Future<PlayResponse> play(PlayRequest request) async {
    log.add('play');
    return PlayResponse();
  }

  @override
  Future<PauseResponse> pause(PauseRequest request) async {
    log.add('pause');
    return PauseResponse();
  }

  @override
  Future<SetVolumeResponse> setVolume(SetVolumeRequest request) async {
    log.add('volume ${request.volume.toStringAsFixed(2)}');
    await volumeGate?.future;
    return SetVolumeResponse();
  }

  @override
  Future<SetSpeedResponse> setSpeed(SetSpeedRequest request) async =>
      SetSpeedResponse();
  @override
  Future<SetPitchResponse> setPitch(SetPitchRequest request) async =>
      SetPitchResponse();
  @override
  Future<SetSkipSilenceResponse> setSkipSilence(
          SetSkipSilenceRequest request) async =>
      SetSkipSilenceResponse();
  @override
  Future<SetLoopModeResponse> setLoopMode(SetLoopModeRequest request) async =>
      SetLoopModeResponse();
  @override
  Future<SetShuffleModeResponse> setShuffleMode(
          SetShuffleModeRequest request) async =>
      SetShuffleModeResponse();
  @override
  Future<SetAndroidAudioAttributesResponse> setAndroidAudioAttributes(
          SetAndroidAudioAttributesRequest request) async =>
      SetAndroidAudioAttributesResponse();
  @override
  Future<SeekResponse> seek(SeekRequest request) async => SeekResponse();
  @override
  Future<DisposeResponse> dispose(DisposeRequest request) async {
    disposed = true;
    return DisposeResponse();
  }

  @override
  Future<ConcatenatingInsertAllResponse> concatenatingInsertAll(
          ConcatenatingInsertAllRequest request) async =>
      ConcatenatingInsertAllResponse();
  @override
  Future<ConcatenatingRemoveRangeResponse> concatenatingRemoveRange(
          ConcatenatingRemoveRangeRequest request) async =>
      ConcatenatingRemoveRangeResponse();

  @override
  Future<AudioEffectSetEnabledResponse> audioEffectSetEnabled(
      AudioEffectSetEnabledRequest request) async {
    log.add('${request.type} ${request.enabled ? 'on' : 'off'}');
    return AudioEffectSetEnabledResponse();
  }

  @override
  Future<AndroidLoudnessEnhancerSetTargetGainResponse>
      androidLoudnessEnhancerSetTargetGain(
          AndroidLoudnessEnhancerSetTargetGainRequest request) async {
    log.add('boost ${request.targetGain.toStringAsFixed(2)}');
    return AndroidLoudnessEnhancerSetTargetGainResponse();
  }

  @override
  Future<AndroidEqualizerGetParametersResponse> androidEqualizerGetParameters(
          AndroidEqualizerGetParametersRequest request) async =>
      AndroidEqualizerGetParametersResponse(
        parameters: AndroidEqualizerParametersMessage(
          minDecibels: -1.5,
          maxDecibels: 1.5,
          bands: [
            for (var i = 0; i < 5; i++)
              AndroidEqualizerBandMessage(
                index: i,
                lowerFrequency: 50.0 * (i + 1),
                upperFrequency: 100.0 * (i + 1),
                centerFrequency: 75.0 * (i + 1),
                gain: 0,
              ),
          ],
        ),
      );

  @override
  Future<AndroidEqualizerBandSetGainResponse> androidEqualizerBandSetGain(
      AndroidEqualizerBandSetGainRequest request) async {
    log.add('band ${request.bandIndex} ${request.gain.toStringAsFixed(2)}');
    return AndroidEqualizerBandSetGainResponse();
  }
}
