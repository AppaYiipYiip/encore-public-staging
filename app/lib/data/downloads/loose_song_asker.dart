import '../../core/result.dart';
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

  /// Asked and not refused: later passes only look. A refused song leaves, so that the next try (Retry, or the back-off) asks again.
  final Set<String> _asked = {};

  /// Called for a song with no file on the server. Throws [ServerCouldNotGetSong] when the server says it cannot get it; returns when it is on
  /// its way, when it is not this class's to ask for, or when the server did not answer (the next pass tries again).
  Future<void> ask(EncoreApi api, String refId) async {
    if (!await _isLoose(refId)) return;
    final answer = _asked.contains(refId)
        ? await api.keepOfSong(refId)
        : await api.keepSong(refId);
    final keep = answer.valueOrNull;
    if (keep == null) {
      if (answer.failureOrNull is NotFoundFailure) {
        throw const ServerCouldNotGetSong();
      }
      return;
    }
    if (keep.isFailed) {
      _asked.remove(refId);
      throw const ServerCouldNotGetSong();
    }
    // `none`: the server dropped what it was asked (a restart, a cancel): ask again.
    keep.state == 'none' ? _asked.remove(refId) : _asked.add(refId);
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
