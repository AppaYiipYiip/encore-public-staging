import 'dart:async';

import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:http/http.dart' as http;

import '../../core/logger.dart';

/// "The server has no picture for this", said on purpose (the `no-store` marker): unlike a 404 while the music server is away, a picture kept
/// from before is then known to be wrong.
class NoPictureException extends HttpExceptionWithStatus {
  NoPictureException({required Uri uri})
      : super(404, 'The server has no picture for this.', uri: uri);
}

/// Fetches pictures for the cover cache, and refuses the blank record the music server makes up for an album it has no art for.
///
/// That placeholder is a perfectly good picture to a file cache, so it was stored for a year under the album's id, and an album whose art was
/// added later (the id does not change) kept showing it. The music server marks it `Cache-Control: no-store`; here that makes the fetch fail,
/// so the screen shows its own fallback (the catalogue's cover, a collage, the monogram) and nothing is stored.
class CoverFileService extends FileService {
  CoverFileService({http.Client? client, this.onUnauthorized})
      : _client = client ?? http.Client();

  final http.Client _client;

  /// Told the address when the server refuses it as expired or not valid (401): whoever holds the ticket it was written with renews it.
  /// Every picture of the app comes through here, the background fetch and the ones on screen alike.
  void Function(Uri url)? onUnauthorized;

  /// Whether these response headers are the music server's "no picture" marker.
  static bool isPlaceholder(Map<String, String> headers) =>
      (headers['cache-control'] ?? '')
          .toLowerCase()
          .split(',')
          .any((part) => part.trim() == 'no-store');

  @override
  Future<FileServiceResponse> get(String url,
      {Map<String, String>? headers}) async {
    final request = http.Request('GET', Uri.parse(url));
    if (headers != null) request.headers.addAll(headers);
    final response = await _client.send(request);
    if (response.statusCode == 401) onUnauthorized?.call(request.url);
    if (isPlaceholder(response.headers)) {
      // Nobody reads this body: let it go.
      unawaited(response.stream.drain<void>().then<void>((_) {},
          onError: (Object error) => Log.debug(
              'covers', 'a refused picture was not read out: $error')));
      // Only the server's own answers mean "no picture": a proxy's error page or a sign-in page of a wifi says `no-store` too, and must not
      // make a kept picture be thrown away.
      final said = response.statusCode == 404 ||
          (response.statusCode == 200 &&
              (response.headers['content-type'] ?? '').startsWith('image/'));
      if (said) throw NoPictureException(uri: request.url);
      throw HttpExceptionWithStatus(
          response.statusCode, 'That was not a picture.',
          uri: request.url);
    }
    return HttpGetResponse(response);
  }
}
