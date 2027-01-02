import 'dart:io';

import 'package:cached_network_image/cached_network_image.dart';
import 'package:encore/core/logger.dart';
import 'package:encore/data/covers/cover_file_service.dart';
import 'package:encore/data/covers/pinning_cache.dart';
import 'package:encore/playback/media_art.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

/// A picture's address carries the cover ticket. Whatever goes wrong while a picture is fetched, neither the error nor anything logged
/// about it may carry that ticket (ADR-017).
const _ticket = 'TICKETSIGNATURE';
const _address =
    'http://music.test/encore/cover/al-1?size=768&p=someone&e=9&sig=$_ticket';

typedef _Answer = Future<http.StreamedResponse> Function(http.BaseRequest);

http.StreamedResponse _status(int status,
        [Map<String, String> headers = const {}]) =>
    http.StreamedResponse(Stream.value(const [1]), status, headers: headers);

final Map<String, _Answer> _failures = {
  'no picture': (r) async => _status(404, {'x-encore-picture': 'none'}),
  'a refused ticket': (r) async => _status(401),
  'a server error': (r) async => _status(500),
  'a sign-in page of a wifi': (r) async =>
      _status(200, {'cache-control': 'no-store', 'content-type': 'text/html'}),
  'no network': (r) async =>
      throw http.ClientException('Connection refused', r.url),
  'an answer cut half way': (r) async => http.StreamedResponse(
      Stream.error(http.ClientException('Connection closed', r.url)), 200,
      headers: {'content-type': 'image/jpeg'}),
};

void main() {
  late Directory root;
  late List<String> logged;

  setUp(() async {
    root = await Directory.systemTemp.createTemp('cover_logs');
    logged = [];
    Log.sink = (record) => logged.add(record.message);
  });

  tearDown(() async {
    Log.sink = null;
    await root.delete(recursive: true).catchError((Object _) => root);
  });

  CacheManager manager(_Answer answer) => CacheManager(Config(
        'logs',
        repo: NonStoringObjectProvider(),
        fileSystem: DirectoryFileSystem(() async => root),
        fileService: CoverFileService(
            client: MockClient.streaming((request, _) => answer(request))),
      ));

  for (final failure in _failures.entries) {
    test('${failure.key}: neither the error nor the log carries the ticket',
        () async {
      final cache = manager(failure.value);
      Object? thrown;
      try {
        await cache.downloadFile(_address, key: 'direct');
      } on Object catch (error) {
        thrown = error;
      }
      expect(thrown, isNotNull);
      expect('$thrown', isNot(contains(_ticket)));

      // The road the lock screen takes, which logs what went wrong.
      final art = MediaArtResolver(
        serverId: 1,
        cachedFile: (key) async => null,
        download: (url, key) async =>
            (await cache.downloadFile(url, key: key)).file,
        urlFor: (id, size) => _address,
      );
      expect(await art.resolve('al-1'), isNull);
      expect(logged, isNotEmpty);
      expect(logged.join('\n'), isNot(contains(_ticket)));
    });
  }

  test('what Flutter prints about a failed picture carries no ticket', () {
    final printed = <String>[];
    final before = debugPrint;
    addTearDown(() => debugPrint = before);
    debugPrint = (message, {wrapWidth}) => printed.add(message ?? '');
    scrubConsole();

    // What the image library hands to Flutter when a picture fails with nobody on screen to show something else.
    FlutterError.dumpErrorToConsole(
      FlutterErrorDetails(
        exception: Exception('a picture failed'),
        informationCollector: () => [
          DiagnosticsProperty<Object>(
              'Image provider', const CachedNetworkImageProvider(_address)),
        ],
      ),
      forceReport: true,
    );

    expect(printed.join('\n'), contains('CachedNetworkImageProvider'));
    expect(printed.join('\n'), isNot(contains(_ticket)));
  });

  test('an address with a ticket that reaches the log anyway is scrubbed', () {
    Log.warn('covers', 'a picture failed',
        http.ClientException('Connection refused', Uri.parse(_address)));

    expect(logged.single, isNot(contains(_ticket)));
  });
}
