import 'dart:io';
import 'dart:typed_data';

import 'package:encore/data/covers/cover_file_service.dart';
import 'package:encore/data/covers/pinning_cache.dart';
import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// P1-10 (owner, 13 Nov 2026): the pictures of a downloaded song are kept with it, once each, and offline nothing is a letter. The cover
/// cache is least-recently-used and lives where Android may clear it; a PINNED picture is a copy that neither of those can take.
class _MemoryRegistry implements PinRegistry {
  Map<String, Set<int>> saved = {};
  int loads = 0;

  @override
  Future<Map<String, Set<int>>> load() async {
    loads++;
    return {
      for (final e in saved.entries) e.key: {...e.value}
    };
  }

  @override
  Future<void> save(Map<String, Set<int>> owners) async => saved = {
        for (final e in owners.entries) e.key: {...e.value}
      };
}

/// A pinned store that cannot be read (a damaged index, a missing platform channel).
class _BrokenManager extends CacheManager {
  _BrokenManager()
      : super(Config(
          'broken',
          repo: NonStoringObjectProvider(),
          fileSystem: DirectoryFileSystem(() async => Directory.systemTemp),
        ));

  @override
  Future<FileInfo?> getFileFromCache(String key,
          {bool ignoreMemCache = false}) async =>
      throw StateError('the index is damaged');
}

void main() {
  late Directory root;
  late _MemoryRegistry registry;

  PinningCacheManager make({CacheManager? brokenPinned, FileService? server}) {
    final normal = Directory('${root.path}/normal');
    final pinned = Directory('${root.path}/pinned');
    return PinningCacheManager(
      Config(
        'normal',
        repo: JsonCacheInfoRepository(path: '${root.path}/normal.json'),
        fileSystem: DirectoryFileSystem(() async => normal),
        fileService: server ?? HttpFileService(),
      ),
      pinned: brokenPinned ??
          CacheManager(
            Config(
              'pinned',
              stalePeriod: const Duration(days: 3650),
              maxNrOfCacheObjects: 100000,
              repo: JsonCacheInfoRepository(path: '${root.path}/pinned.json'),
              fileSystem: DirectoryFileSystem(() async => pinned),
            ),
          ),
      registry: registry,
    );
  }

  Uint8List bytes(int seed) => Uint8List.fromList([seed, seed + 1, seed + 2]);

  Future<List<int>?> read(PinningCacheManager cache, String key) async {
    final info = await cache.getFileFromCache(key);
    return info == null ? null : await info.file.readAsBytes();
  }

  setUp(() async {
    root = await Directory.systemTemp.createTemp('pinning_cache_test');
    registry = _MemoryRegistry();
  });

  tearDown(() async {
    try {
      if (root.existsSync()) await root.delete(recursive: true);
    } on FileSystemException {
      // Windows keeps a cache file open a moment longer: the system cleans the temporary directory.
    }
  });

  test('a pinned picture is still there after the normal cache was cleared',
      () async {
    final cache = make();
    await cache.putFile('https://srv/cover/a', bytes(1), key: 'c:1:a:256');
    expect(await cache.pin('c:1:a:256'), isTrue);

    await cache.emptyCache(); // what "Clear cache" does to the normal store

    expect(await read(cache, 'c:1:a:256'), bytes(1));
  });

  test(
      'a picture that was not pinned is gone after the normal cache was cleared (the control)',
      () async {
    final cache = make();
    await cache.putFile('https://srv/cover/a', bytes(1), key: 'c:1:a:256');
    await cache.putFile('https://srv/cover/b', bytes(2), key: 'c:1:b:256');
    await cache.pin('c:1:a:256');

    await cache.emptyCache();

    expect(await read(cache, 'c:1:b:256'), isNull);
    expect(await read(cache, 'c:1:a:256'), isNotNull);
  });

  test(
      'a picture is pinned once: pinning it again copies nothing and keeps the registry as it is',
      () async {
    final cache = make();
    await cache.putFile('https://srv/cover/a', bytes(1), key: 'k');

    expect(await cache.pin('k'), isTrue);
    expect(await cache.pin('k'), isTrue);

    expect(registry.saved.keys, {'k'});
    expect(await cache.pinnedKeys(), {'k'});
  });

  test(
      'a picture that is not in the cache cannot be pinned, and nothing is registered',
      () async {
    final cache = make();

    expect(await cache.pin('missing'), isFalse);

    expect(registry.saved, isEmpty);
    expect(await cache.isPinned('missing'), isFalse);
  });

  test('releasing a pin lets the picture go with the next clear', () async {
    final cache = make();
    await cache.putFile('https://srv/cover/a', bytes(1), key: 'k');
    await cache.pin('k');

    await cache.unpin('k');
    await cache.emptyCache();

    expect(await read(cache, 'k'), isNull);
    expect(registry.saved, isEmpty);
  });

  test('retainOnly releases what no downloaded song needs and keeps the rest',
      () async {
    final cache = make();
    for (final key in ['a', 'b', 'c']) {
      await cache.putFile('https://srv/$key', bytes(key.codeUnitAt(0)),
          key: key);
      await cache.pin(key);
    }

    final released = await cache.retainOnly({'a', 'c'});
    await cache.emptyCache();

    expect(released, 1);
    expect(await read(cache, 'a'), isNotNull);
    expect(await read(cache, 'b'), isNull);
    expect(await read(cache, 'c'), isNotNull);
    expect(registry.saved.keys, {'a', 'c'});
  });

  test('what is pinned is remembered by a new manager (a new run of the app)',
      () async {
    final first = make();
    await first.putFile('https://srv/cover/a', bytes(1), key: 'k');
    await first.pin('k');

    final second = make();

    expect(await second.pinnedKeys(), {'k'});
    expect(await read(second, 'k'), bytes(1));
  });

  test('the registry is read once per run, not once per question', () async {
    final cache = make();
    await cache.isPinned('a');
    await cache.isPinned('b');
    await cache.pinnedKeys();

    expect(registry.loads, 1);
  });

  test('the file registry survives a restart and ignores a damaged file',
      () async {
    final file = File('${root.path}/pins.json');
    final registry = FilePinRegistry(() async => file);

    expect(await registry.load(), isEmpty, reason: 'no file yet');
    await registry.save({
      'b': {1},
      'a': {2, 1},
    });
    expect(await FilePinRegistry(() async => file).load(), {
      'a': {1, 2},
      'b': {1},
    });

    await file.writeAsString('{not json');
    expect(await registry.load(), isEmpty);
  });

  test('two servers: a run for one never releases the pins of the other',
      () async {
    final cache = make();
    for (final key in ['a', 'b']) {
      await cache.putFile('https://srv/$key', bytes(key.codeUnitAt(0)),
          key: key);
    }
    await cache.pin('a', owner: 1);
    await cache.pin('b', owner: 2);
    await cache.pin('a', owner: 2); // both servers' downloads need picture a

    // Server 2 downloads nothing any more: its run wants no picture.
    final released = await cache.retainOnly(<String>{}, owner: 2);
    await cache.emptyCache();

    expect(released, 2);
    expect(await read(cache, 'a'), isNotNull,
        reason: 'server 1 still needs it');
    expect(await read(cache, 'b'), isNull, reason: 'nobody needs it now');
    expect(registry.saved, {
      'a': {1}
    });
  });

  test('a pinned store that cannot be read never makes a picture unreadable',
      () async {
    final cache = make(brokenPinned: _BrokenManager());
    await cache.putFile('https://srv/cover/a', bytes(7), key: 'k');

    expect(await read(cache, 'k'), bytes(7));
  });

  test(
      'signing out clears the pinned pictures too, and clearing the cache does not',
      () async {
    final cache = make();
    await cache.putFile('https://srv/cover/a', bytes(1), key: 'k');
    await cache.pin('k', owner: 1);

    await cache.emptyCache(); // Android's Clear cache
    expect(await read(cache, 'k'), isNotNull);

    await cache.clearEverything(); // signing out
    expect(await read(cache, 'k'), isNull);
    expect(await cache.pinnedKeys(), isEmpty);
    expect(registry.saved, isEmpty);
  });

  group('a pinned picture is asked for again', () {
    const url = 'http://home.test/cover';
    const key = 'cover:1:al-1:256';
    late int requests;

    /// The smallest thing that starts and ends as a JPEG does.
    Uint8List jpeg(int seed) =>
        Uint8List.fromList([0xFF, 0xD8, 0xFF, seed, 0xFF, 0xD9]);
    const image = {'content-type': 'image/jpeg'};
    const none = {'x-encore-picture': 'none', 'cache-control': 'no-store'};

    FileService answering(int status,
            {List<int> body = const [],
            Map<String, String> headers = const {},
            int? declared}) =>
        CoverFileService(client: MockClient.streaming((_, __) async {
          requests++;
          return http.StreamedResponse(Stream.value(body), status,
              headers: headers, contentLength: declared);
        }));

    /// A placeholder, pinned the way the app before this did it: good for ten years.
    Future<PinningCacheManager> held(FileService server) async {
      final cache = make(server: server);
      await cache.putFile(url, jpeg(1),
          key: key, maxAge: const Duration(days: 1));
      registry.saved = {
        key: {1}
      };
      await cache.pinnedStore
          .putFile(url, jpeg(1), key: key, maxAge: const Duration(days: 3650));
      return cache;
    }

    setUp(() => requests = 0);

    for (final (what, headers) in [
      ('the Encore server says there is none', none),
      (
        "the music server's own made-up picture",
        {...image, 'cache-control': 'no-store'}
      ),
    ]) {
      test('$what: the kept copy goes, in both stores', () async {
        final cache = await held(answering(headers == none ? 404 : 200,
            body: jpeg(9), headers: headers));

        await cache.checkPin(key, url);

        expect(await read(cache, key), isNull);
        expect(await cache.isPinned(key), isFalse);
      });
    }

    test('a whole picture replaces the kept one and is then trusted', () async {
      final cache = await held(answering(200, body: jpeg(7), headers: image));

      await cache.checkPin(key, url);
      await cache.checkPin(key, url);

      expect(await read(cache, key), jpeg(7));
      expect(requests, 1);
    });

    test('real art a proxy marks no-store is still real art', () async {
      final cache = await held(answering(200,
          body: jpeg(7),
          headers: {...image, 'cache-control': 'no-store', 'etag': '"a"'}));

      await cache.checkPin(key, url);

      expect(await read(cache, key), jpeg(7));
    });

    for (final (what, status, body, headers, declared) in [
      ('a server that is away', 404, <int>[], <String, String>{}, null),
      (
        'a 404 a proxy marks no-store',
        404,
        <int>[],
        {'cache-control': 'no-store'},
        null
      ),
      (
        'a proxy error page',
        502,
        [60, 62],
        {'cache-control': 'no-store'},
        null
      ),
      (
        'a sign-in page of a wifi',
        200,
        '<html>sign in</html>'.codeUnits,
        {'content-type': 'text/html'},
        null
      ),
      (
        'a sign-in page marked no-store',
        200,
        '<html>sign in</html>'.codeUnits,
        {'content-type': 'text/html', 'cache-control': 'no-store'},
        null
      ),
      ('an empty picture', 200, <int>[], image, null),
      ('a picture cut off', 200, [0xFF, 0xD8, 0xFF], image, null),
      (
        'a picture shorter than it said',
        200,
        [0xFF, 0xD8, 0xFF, 7, 0xFF, 0xD9],
        image,
        90
      ),
    ]) {
      test('$what leaves the kept copy as it is', () async {
        final cache = await held(answering(status,
            body: body, headers: headers, declared: declared));

        await expectLater(cache.checkPin(key, url), throwsA(anything));

        expect(await read(cache, key), jpeg(1));
        expect(await cache.isPinned(key), isTrue);
      });
    }

    test('a pin that is due is still served quietly while the server is away',
        () async {
      final cache = await held(answering(404));
      await cache.pinnedStore.putFile(url, jpeg(1),
          key: key,
          maxAge: PinningCacheManager.pinKept - const Duration(days: 8));

      final seen = await cache.getFileStream(url, key: key).toList();

      expect(seen, hasLength(1));
      expect(requests, 0);
      await expectLater(cache.checkPin(key, url), throwsA(anything));
    });

    test('a picture that was just pinned is not asked for', () async {
      final cache = make(server: answering(404));
      await cache.putFile(url, jpeg(1),
          key: key, maxAge: const Duration(days: 1));
      await cache.pin(key, owner: 1);

      await cache.checkPin(key, url);

      expect(requests, 0);
    });
  });
}
