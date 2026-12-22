import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/api/lrclib_client.dart';
import '../data/encore/encore_api.dart';
import '../data/repos/plain_server_lyrics.dart';
import '../data/repos/web_lyrics.dart';
import 'server_kind.dart';

/// The outside lyrics path of a plain music server (no Encore server to ask); a test replaces it.
final plainServerWebLyricsProvider =
    Provider<WebLyrics>((ref) => LrcLibWebLyrics(LrcLibClient()));

/// Which web lyrics a session has (REQ-PLR-15, ADR-R38), decided in ONE place:
/// * an Encore server ([encoreApi] not null) is asked through its own API - never the outside service;
/// * with no Encore server, only a server the phone KNOWS is plain gets the phone's own
///   outside client ([plain]), because there is no server to ask;
/// * while the kind is not known (`detecting`), nothing outside is asked.
///
/// This is the one place that makes an LRCLIB client; `architecture_test.dart` pins the
/// outside lyrics host to this file and `lrclib_client.dart`.
WebLyrics? webLyricsFor({
  required ServerKind kind,
  EncoreApi? encoreApi,
  bool Function()? listsLyrics,
  WebLyrics Function()? plain,
}) {
  if (encoreApi != null) {
    return ServerWebLyrics(encoreApi, listsLyrics: listsLyrics ?? () => false);
  }
  if (kind != ServerKind.plain || plain == null) return null;
  return plain();
}
