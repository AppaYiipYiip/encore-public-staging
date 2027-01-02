import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/services.dart';

/// Writes an exported playlist through the phone's document picker.
class PlaylistFileSaver {
  const PlaylistFileSaver();

  static const _channel = MethodChannel('app.encore/share');

  Future<bool> save({
    required String name,
    required String mime,
    required String content,
  }) async {
    if (kIsWeb) return false;
    // False: the person closed the picker. A file that could not be written throws.
    return await _channel.invokeMethod<bool>('saveFile', {
          'name': name,
          'mime': mime,
          'content': content,
        }) ??
        false;
  }
}
