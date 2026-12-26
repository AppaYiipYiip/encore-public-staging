import 'package:flutter_cache_manager/flutter_cache_manager.dart';

import 'cover_file_service.dart';
import 'pinning_cache.dart';

/// The browser's cover store: the browser keeps the pictures it has shown (its own HTTP cache), and there are no downloads, so nothing is
/// ever pinned. The cache manager here holds its files in memory and is only asked by the pictures the app draws itself.
PinningCacheManager platformCoverCacheManager(CoverFileService files) {
  // A browser opens six connections to a server: pictures take four of them at most, so the song and the app's requests are never
  // held up behind a screenful of covers.
  files.concurrentFetches = 4;
  return PinningCacheManager(
    Config('encoreCovers2', fileService: files),
    pinned: CacheManager(Config('encorePinnedCovers')),
    registry: _NoPins(),
  );
}

class _NoPins implements PinRegistry {
  @override
  Future<Map<String, Set<int>>> load() async => <String, Set<int>>{};

  @override
  Future<void> save(Map<String, Set<int>> owners) async {}
}
