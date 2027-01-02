import '../../core/result.dart';
import '../../domain/lyrics.dart';
import '../encore/encore_api.dart';

/// Where lyrics the person's own server does not have come from (REQ-PLR-15, ADR-R38).
///
/// Two paths, never mixed:
/// * an Encore server is asked through its own API ([ServerWebLyrics]), and only when it lists the
///   feature `lyrics`: it asks the outside lyrics service once for everybody;
/// * a plain music server has no Encore server to ask, so there - and only there - the phone asks
///   LRCLIB itself (`plain_server_lyrics.dart`, the one outside lyrics path the architecture test
///   allows).
abstract class WebLyrics {
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  });

  /// A synced copy to replace plain text with (the words in the song's own file are often plain,
  /// and a line of those cannot be followed or tapped), or `null` when there is none. A look that
  /// failed is an [Err], as in [find]: whoever asks song after song must hear of it.
  Future<Result<TrackLyrics?>> syncedUpgrade({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async =>
      const Ok(null);

  /// Whether "no lyrics" is a real answer, to be remembered on the phone. False when the question
  /// was not asked at all (the server has not said yet whether it has the feature), so an unknown
  /// server is asked again next time instead of a wrong "none" kept for a day.
  bool get answerIsFinal;

  /// Whether the phone keeps a "none" of this source for a day. False for an Encore server: the
  /// server keeps the miss itself, with its own growing pause (an hour first), and a day-long
  /// memory on the phone would hide every later look of the server for a day (AUDIT F22).
  bool get rememberMiss => true;
}

/// The lyrics of an Encore server, through its own API: the server asks the outside service once
/// for everybody and keeps the answer (ADR-R38, REQ-PLR-15). The phone sends the song's ref id and
/// nothing else.
class ServerWebLyrics extends WebLyrics {
  ServerWebLyrics(this._api, {required bool Function() listsLyrics})
      : _listsLyrics = listsLyrics;

  final EncoreApi _api;

  /// The feature `lyrics` of `GET info`, read at every call: it is learned once the session has
  /// started, and an app never tries a route the server did not list (docs/17 "Versions").
  final bool Function() _listsLyrics;

  @override
  Future<Result<TrackLyrics?>> find({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async {
    if (!_listsLyrics()) return const Ok(null);
    return (await _api.lyrics(trackId)).map((answer) => answer.words);
  }

  @override
  Future<Result<TrackLyrics?>> syncedUpgrade({
    required String trackId,
    required String title,
    String? artist,
    String? album,
    int? durationSec,
  }) async =>
      (await find(trackId: trackId, title: title)).map((found) =>
          found != null && found.synced && !found.isEmpty ? found : null);

  @override
  bool get answerIsFinal => _listsLyrics();

  @override
  bool get rememberMiss => false;
}
