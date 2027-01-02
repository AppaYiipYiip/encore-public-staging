import '../../core/result.dart';
import '../../domain/lyrics.dart';
import '../api/lrclib_client.dart';
import 'web_lyrics.dart';

/// The outside lyrics service, asked by the phone itself: the path of a PLAIN music server only.
///
/// A plain music server has no Encore server to ask, so the phone keeps the LRCLIB client it
/// always had - exactly as before (ADR-R38 keeps this debt for that one case, REQ-PLR-15). On an
/// Encore server this class is never made: `app/plain_server_lyrics.dart` is the only place that
/// makes it, and only for a server the phone knows is plain. `architecture_test.dart` fails if an
/// outside lyrics host appears anywhere else.
class LrcLibWebLyrics extends WebLyrics {
  LrcLibWebLyrics(this._client);

  final LrcLibClient _client;

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) =>
      _client.find(
        title: title,
        artist: artist,
        album: album,
        durationSec: durationSec,
      );

  @override
  Future<Result<TrackLyrics?>> syncedUpgrade({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    final result = await _client.find(
      title: title,
      artist: artist,
      album: album,
      durationSec: durationSec,
      syncedOnly: true,
    );
    return result.map((found) =>
        found != null && found.synced && !found.isEmpty ? found : null);
  }

  @override
  bool get answerIsFinal => true;
}
