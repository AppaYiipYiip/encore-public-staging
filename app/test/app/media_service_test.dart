import 'package:encore/app/media_service.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test(
      'the settings sent to the running media service are the ones it is started with, but for the one a Jam changes (B-156)',
      () {
    for (final leave in [true, false]) {
      final config = mediaServiceConfig(leaveForegroundOnPause: leave);
      final sent = mediaServiceMessage(config);

      // The library prints a config as the message it would send: a field it adds in an upgrade shows here.
      expect(sent.toMap().toString(), config.toString());
      expect(sent.androidStopForegroundOnPause, leave);
    }
    expect(mediaServiceConfig().androidStopForegroundOnPause, isTrue,
        reason: 'outside a Jam paused music holds no service');
  });
}
