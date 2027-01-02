import '../../core/result.dart';
import '../../domain/download_line.dart' show serverCouldNotGetError;
import '../encore/encore_api.dart';
import '../repos/downloads_repository.dart';
import '../repos/release_store.dart';
import 'download_manager.dart' show ServerCouldNotGetSong;

/// Asks the server for a song downloaded on its own that it has no file of (H-phone-13). Playlists, releases and the liked songs are asked for as
/// downloads (`keep/ask`); nothing else asks for a single song, which would wait for ever.
class LooseSongAsker {
  LooseSongAsker(this._repo, this._releases);

  final DownloadsRepository _repo;
  final ReleaseStore _releases;

  /// The songs the person pressed Retry on: asked for again even though the server says it failed. Nothing else asks again: a song that can
  /// never be found would start a new search on every back-off.
  final Set<String> _again = {};

  void askAgain(String refId) => _again.add(refId);

  /// Called for a song with no file on the server. It looks first, and asks only when nobody has (`none`), the person pressed Retry, or the row is an
  /// older version's ([DownloadsRepository.awaitsAsk]). Throws
  /// [ServerCouldNotGetSong] when the server says it cannot get it; returns when it is on its way, when it is not this class's to ask for, or when
  /// the server did not answer (the next pass tries again).
  Future<void> ask(EncoreApi api, String refId) async {
    if (!await _isLoose(refId)) return;
    // An older version's row does not say whether asking again can help: asked once more, as a press of Try again would. Its sentence stays on the
    // row until the server has heard the ask, so a server that does not answer now is asked by a later pass.
    final once = await _repo.awaitsAsk(refId);
    var answer = await api.keepOfSong(refId);
    final seen = answer.valueOrNull;
    if (seen != null &&
        (seen.state == 'none' ||
            seen.isFailed && (once || _again.contains(refId)))) {
      answer = await api.keepSong(refId);
    }
    final keep = answer.valueOrNull;
    if (keep == null) {
      if (answer.failureOrNull is NotFoundFailure) {
        throw const ServerCouldNotGetSong();
      }
      return;
    }
    _again.remove(refId);
    if (keep.isFailed) throw ServerCouldNotGetSong(keep.cannot);
    if (once) await _repo.recordAsked(refId, serverCouldNotGetError(null));
  }

  /// Pinned as a song, and not as a part of a release the phone downloads.
  Future<bool> _isLoose(String refId) async {
    final own = (await _repo.pins()).any(
        (p) => p.targetType == PinTargetType.track.name && p.targetId == refId);
    if (!own) return false;
    return !(await _releases.phone())
        .values
        .any((r) => r.download && r.refIds.contains(refId));
  }
}
