import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/services.dart';

import '../core/logger.dart';

const MethodChannel _channel = MethodChannel('app.encore/device');

/// What this phone is called: the name its owner gave it, else maker and model, so that "Playing on ..." can tell two of a person's phones
/// apart (B-143). "Android phone" where the platform cannot say (a background task, a test, another system).
Future<String> phoneName() async {
  if (kIsWeb) return 'Web browser';
  try {
    final name = (await _channel.invokeMethod<String>('name'))?.trim() ?? '';
    if (name.isNotEmpty) return name;
  } on Object catch (error) {
    // Nobody answers on this channel here (a background task, a test).
    Log.debug('device', 'the phone did not say its name: ${error.runtimeType}');
  }
  return 'Android phone';
}
