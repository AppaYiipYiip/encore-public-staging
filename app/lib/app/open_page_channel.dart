import 'package:flutter/services.dart';

/// The native side (`MainActivity`) hands the address to the phone's browser. No extra package.
Future<bool> openPage(Uri url) async {
  try {
    return await const MethodChannel('app.encore/share')
            .invokeMethod<bool>('open', '$url') ??
        false;
  } on MissingPluginException {
    return false; // not on a phone
  } on PlatformException {
    return false;
  }
}
