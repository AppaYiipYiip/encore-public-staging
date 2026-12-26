import 'encore_live.dart';

/// How this platform opens the live channel: `dart:io` on a phone. The browser's answer is in `platform_live_socket_web.dart`.
Future<LiveSocket> openLiveSocket(Uri uri) => IoLiveSocket.open(uri);
