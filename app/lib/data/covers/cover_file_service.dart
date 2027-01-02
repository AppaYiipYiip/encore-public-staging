import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_cache_manager/flutter_cache_manager.dart';
import 'package:http/http.dart' as http;

import '../../core/logger.dart';

/// "The server has no picture for this", said on purpose ([CoverFileService.isNoPicture]): unlike any error, a picture kept from before is
/// then known to be wrong.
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

  /// Whether this answer clearly says there is no picture: an Encore server's own mark on its `404`, or (asking the music server directly) its
  /// made-up picture, which is marked `no-store` and has nothing to version it by. Real art has an `ETag`, whatever a proxy adds to it.
  static bool isNoPicture(int status, Map<String, String> headers) {
    if (status == 404) return headers['x-encore-picture'] == 'none';
    return status == 200 &&
        isPlaceholder(headers) &&
        _isImage(headers) &&
        headers['etag'] == null &&
        headers['last-modified'] == null;
  }

  static bool _isImage(Map<String, String> headers) =>
      (headers['content-type'] ?? '').startsWith('image/');

  /// Whether [bytes] are one whole picture: a kind the app draws, with the end that kind has.
  static bool isWholePicture(Uint8List bytes) {
    bool at(int offset, List<int> part) {
      if (offset < 0 || offset + part.length > bytes.length) return false;
      for (var i = 0; i < part.length; i++) {
        if (bytes[offset + i] != part[i]) return false;
      }
      return true;
    }

    var end = bytes.length;
    while (end > 0 && bytes[end - 1] == 0) {
      end--;
    }
    if (at(0, const [0xFF, 0xD8, 0xFF])) return at(end - 2, const [0xFF, 0xD9]);
    if (at(0, const [0x89, 0x50, 0x4E, 0x47])) {
      return at(bytes.length - 8, 'IEND'.codeUnits);
    }
    if (at(0, 'GIF8'.codeUnits)) return at(end - 1, const [0x3B]);
    if (at(0, 'RIFF'.codeUnits) && at(8, 'WEBP'.codeUnits)) {
      final size =
          ByteData.sublistView(bytes, 4, 8).getUint32(0, Endian.little);
      return size + 8 <= bytes.length;
    }
    return false;
  }

  /// The address without what opens it (the cover ticket, or a music server's login): an error or a log line may say which picture was
  /// asked for, never how (ADR-017). Every error thrown from here names only this.
  static Uri bare(Uri url) => Uri(
        scheme: url.scheme,
        host: url.host,
        port: url.hasPort ? url.port : null,
        path: url.path,
      );

  /// A network error names the address it was asking: the same error, naming only [bare].
  static Object _cleaned(Object error, Uri url) => error is http.ClientException
      ? http.ClientException(scrubSecrets(error.message), bare(url))
      : error;

  @override
  Future<FileServiceResponse> get(String url,
      {Map<String, String>? headers}) async {
    final request = http.Request('GET', Uri.parse(url));
    if (headers != null) request.headers.addAll(headers);
    final http.StreamedResponse response;
    try {
      response = await _client.send(request);
    } on http.ClientException catch (error, stack) {
      Error.throwWithStackTrace(_cleaned(error, request.url), stack);
    }
    if (response.statusCode == 401) onUnauthorized?.call(request.url);
    final none = isNoPicture(response.statusCode, response.headers);
    // A sign-in page of a wifi says `no-store` too: not a picture, so it is not stored either.
    final page = response.statusCode == 200 &&
        isPlaceholder(response.headers) &&
        !_isImage(response.headers);
    // What the cache manager would refuse is refused here: its own error would name the whole address.
    final refused = !const [200, 202, 304].contains(response.statusCode);
    if (none || page || refused) {
      // Nobody reads this body: let it go.
      unawaited(response.stream.drain<void>().then<void>((_) {},
          onError: (Object error) => Log.debug('covers',
              'a refused picture was not read out: ${_cleaned(error, request.url)}')));
      if (none) throw NoPictureException(uri: bare(request.url));
      throw HttpExceptionWithStatus(
          response.statusCode,
          page
              ? 'That was not a picture.'
              : 'Invalid statusCode: ${response.statusCode}',
          uri: bare(request.url));
    }
    return _Picture(response, request.url);
  }
}

/// A picture on its way: an error while it is read names no more than any other.
class _Picture extends HttpGetResponse {
  _Picture(super.response, this._url);

  final Uri _url;

  @override
  Stream<List<int>> get content => super.content.handleError((Object error,
          StackTrace stack) =>
      Error.throwWithStackTrace(CoverFileService._cleaned(error, _url), stack));
}
