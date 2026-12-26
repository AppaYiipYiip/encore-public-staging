import 'dart:io';

import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:path_provider/path_provider.dart';

import 'cover_file_service.dart';
import 'pinning_cache.dart';

/// The phone's cover store: a big cache for browsing, and the pinned pictures of downloaded songs in the app's own directory. The browser's
/// answer is in `platform_cover_cache_web.dart`.
PinningCacheManager platformCoverCacheManager(CoverFileService files) =>
    PinningCacheManager(
      Config(
        'encoreCovers2',
        stalePeriod: const Duration(days: 365),
        maxNrOfCacheObjects: 8000,
        fileService: files,
      ),
      pinned: CacheManager(
        Config(
          'encorePinnedCovers',
          stalePeriod: const Duration(days: 3650),
          maxNrOfCacheObjects: 100000,
          repo: JsonCacheInfoRepository(databaseName: 'encorePinnedCovers'),
          fileSystem: DirectoryFileSystem(_pinnedDirectory),
        ),
      ),
      registry: FilePinRegistry(
        () async => File('${(await _pinnedDirectory()).path}/pins.json'),
      ),
    );

/// The app's own directory for pinned pictures (not the cache directory: the system may clear that one).
Future<Directory> _pinnedDirectory() async {
  final base = await getApplicationSupportDirectory();
  return Directory('${base.path}/pinnedCovers');
}
