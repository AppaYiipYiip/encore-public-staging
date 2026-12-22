import 'package:encore/playback/just_audio_backend.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:just_audio/just_audio.dart' as ja;

/// B-178: just_audio reports the abort of a replaced load on the player's event stream, where it looked like the newest
/// load's failure.
void main() {
  test('the abort of a replaced load is not an error of anything current', () {
    expect(
        JustAudioBackend.errorOfStream(
            PlatformException(code: 'abort', message: 'Connection aborted'),
            index: 0,
            loadAttempt: 7),
        isNull);
  });

  test('every other error of the stream is still the newest load\'s', () {
    final source = JustAudioBackend.errorOfStream(
        PlatformException(code: '0', message: 'Source error'),
        index: 1,
        loadAttempt: 7)!;
    expect((source.index, source.loadAttempt), (1, 7));
    expect(source.message, contains('Source error'));

    final player = JustAudioBackend.errorOfStream(
        ja.PlayerException(2004, 'Response code: 500'),
        loadAttempt: 8)!;
    expect((player.message, player.loadAttempt), ('Response code: 500', 8));
  });
}
