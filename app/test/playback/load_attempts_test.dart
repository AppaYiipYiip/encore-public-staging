import 'package:encore/playback/just_audio_backend.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// B-178: just_audio sends "Connection aborted" (code `abort`) on the player's
/// event stream when a pending load is replaced, so the stream alone cannot
/// say which load failed. [LoadAttempts] gives it the replaced one.
void main() {
  final abort = PlatformException(code: 'abort', message: 'Connection aborted');
  final source = PlatformException(code: '1', message: 'Source error');

  test('an error of the newest load is its own', () {
    final loads = LoadAttempts()..begin(7);

    expect(loads.ofError(source), 7);
    expect(loads.current, 7);
  });

  test('the abort of a replaced load names the replaced one, not its successor',
      () {
    final loads = LoadAttempts()
      ..begin(1)
      ..begin(2);

    expect(loads.ofError(abort), 1,
        reason:
            'just_audio aborts the load that was pending before the new one');
    expect(loads.ofError(source), 2,
        reason: 'a real failure after it is still the newest load\'s');
  });

  test('two replacements in a row are answered oldest first', () {
    final loads = LoadAttempts()
      ..begin(1)
      ..begin(2)
      ..begin(3);

    expect(loads.ofError(abort), 1);
    expect(loads.ofError(abort), 2);
    expect(loads.ofError(source), 3);
  });

  test('the abort still names the replaced load after the new one ended', () {
    final loads = LoadAttempts()
      ..begin(1)
      ..begin(2)
      ..end();

    expect(loads.ofError(abort), 1);
  });

  test('an abort of a load never named (the warm-up) belongs to no load', () {
    final loads = LoadAttempts()..begin(5);

    expect(loads.ofError(abort), LoadAttempts.noLoad,
        reason: 'never the current load: that is what B-178 was');
  });
}
