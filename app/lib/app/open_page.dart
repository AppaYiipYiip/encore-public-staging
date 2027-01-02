import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'open_page_channel.dart'
    if (dart.library.js_interop) 'open_page_web.dart';

/// Opens a web page outside the app: the phone's browser, or a new tab. `false` when nothing could open it. Tests replace it.
final pageOpenerProvider =
    Provider<Future<bool> Function(Uri url)>((ref) => openPage);
