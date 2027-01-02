import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart' show kIsWeb;

import '../../core/logger.dart';
import '../../core/result.dart';
import '../api/opensubsonic/json_read.dart';
import 'encore_models.dart';
import 'signed_addresses.dart';
import 'stream_refusal.dart';

/// The Encore server's own API (docs/17): song refs, the person's library, playlists, plays.
///
/// Like the music server's client it is stateless, returns a [Result] from every call and takes its address from a callback (so the
/// endpoint resolver can move it between a home address and a public one). Requests carry the music server's token login (`u`, `t`, `s`),
/// which the Encore server checks with the music server: nothing new is stored on the phone.
class EncoreApi {
  EncoreApi({
    required Dio dio,
    required Uri Function() baseUrl,
    required Map<String, String> Function() auth,
    this.deviceId,
    DateTime Function() clock = DateTime.now,
  })  : _dio = dio,
        _baseUrl = baseUrl,
        _auth = auth,
        _clock = clock;

  final Dio _dio;
  final Uri Function() _baseUrl;
  final Map<String, String> Function() _auth;
  final DateTime Function() _clock;

  /// This device's id on the server (`dv_...`), once signed in: lets the server tell a change made here from one made elsewhere.
  String? deviceId;

  /// This device's own sign-in, for the calls that accept nothing else (the Jam's, docs/17): set once the session has an `EncoreDevice`.
  Future<String?> Function()? deviceToken;

  /// The server lists `device-auth` in its features (REQ-SRV-15): an ordinary call may be made as this device, with
  /// `Authorization: Bearer` and no music-server login in the address. The session sets this once it has read `GET info`;
  /// until then (and on a server that does not list it) every call is exactly the one the app made before.
  bool Function()? deviceAuth;

  /// The device key this phone already holds, read without signing in (`EncoreDevice.savedToken`): an ordinary call uses
  /// it only when there is one. It is never a reason to sign in - a call must not make a new device.
  Future<String?> Function()? savedDeviceToken;

  /// A browser (docs/36 section 2): the key is all it has, so ANY refusal of it (ended, expired, unknown) is signed out. It never signs in
  /// by itself.
  bool deviceOnly = false;

  /// The server ended this device's key (signed out elsewhere, or its person was locked): the session is over until the
  /// person signs in again. Nothing is forgotten here: a new device must never be made by the app itself.
  Future<void> Function()? deviceRevoked;

  /// The server no longer knows the token it was given here: it is forgotten, so that the next [deviceToken] signs in again.
  Future<void> Function(String refused)? deviceRefused;

  /// A key was already reported as ended: one prompt, not one per request.
  bool _revokedTold = false;

  static const String _prefix = '/encore/api/v1';

  Uri _uri(String path,
      [Map<String, Object?> query = const {}, bool withLogin = true]) {
    final base = _baseUrl();
    final pairs = <String>[
      for (final e in {
        if (withLogin) ..._auth(),
        for (final q in query.entries)
          if (q.value != null) q.key: '${q.value}'
      }.entries)
        '${Uri.encodeQueryComponent(e.key)}=${Uri.encodeQueryComponent(e.value)}',
    ];
    return base.replace(
        path: '${base.path.replaceAll(RegExp(r'/+$'), '')}$_prefix$path',
        query: pairs.join('&'));
  }

  Options get _options =>
      Options(headers: {if (deviceId != null) 'X-Encore-Device': deviceId});

  /// The key an ordinary call may use: only when the server said it understands one AND this phone has one in hand.
  Future<String?> _deviceInHand() async {
    if (deviceAuth?.call() != true) return null;
    final token = await savedDeviceToken?.call();
    return (token == null || token.isEmpty) ? null : token;
  }

  /// What the server said about a refused key (`details.reason`), or null for a server from before it said anything.
  static String? _refusalReason(DioException e) {
    final error = readMap(readMap(e.response?.data)?['error']);
    return readString(readMap(error?['details'])?['reason']);
  }

  Future<void> _tellRevoked() async {
    if (_revokedTold) return;
    _revokedTold = true;
    await deviceRevoked?.call();
  }

  Future<Map<String, dynamic>> _send(String method, String path,
      {Map<String, Object?> query = const {},
      Object? body,
      Duration? receiveTimeout,
      bool pageIsNotFound = false,
      Set<int> acceptedStatuses = const {},
      bool mayUseDevice = true}) async {
    final device = mayUseDevice ? await _deviceInHand() : null;
    try {
      final response = await _dio.requestUri<Object?>(
        // The login rides in the address only when the call is not made as a device.
        _uri(path, query, device == null),
        data: body,
        options: _options.copyWith(
            method: method,
            receiveTimeout: receiveTimeout,
            headers: {
              ...?_options.headers,
              if (device != null) 'Authorization': 'Bearer $device',
            },
            contentType: body == null ? null : Headers.jsonContentType,
            validateStatus: (status) =>
                status != null &&
                ((status >= 200 && status < 300) ||
                    acceptedStatuses.contains(status))),
      );
      final parsed = readMap(response.data);
      // A page (the sign-in page of a cafe's Wi-Fi) is not an answer: reading "nothing" from it made an owner a guest with an empty library.
      if (parsed == null &&
          response.data is String &&
          (response.data as String).trim().isNotEmpty) {
        // [pageIsNotFound]: the caller asks about an address that has already proved it is the person's server (a music server that serves its
        // own web page for every path), where a page is a definite "there is no such API here". Everywhere else a page is a network that is not
        // the server (a sign-in page): not an answer.
        if (pageIsNotFound) {
          throw const NotFoundFailure('This address has no Encore server');
        }
        throw const NetworkFailure(
            'This address did not answer like your server');
      }
      return parsed ?? const {};
    } on DioException catch (e) {
      if (device != null) {
        final reason = _refusalReason(e);
        if (reason == 'device-revoked' ||
            (deviceOnly && reason != null && reason.startsWith('device-'))) {
          // Ended from another device (or locked): ask the person to sign in again, and never try the password by ourselves.
          await _tellRevoked();
          throw _failure(e);
        }
        if (reason == 'device-unknown' && mayUseDevice) {
          // The server was restored and never heard of this key: one new device with the password, as the app always did.
          // This call is then made with today's login, so it makes no device itself.
          await deviceRefused?.call(device);
          return _send(method, path,
              query: query,
              body: body,
              receiveTimeout: receiveTimeout,
              pageIsNotFound: pageIsNotFound,
              acceptedStatuses: acceptedStatuses,
              mayUseDevice: false);
        }
      }
      throw _failure(e);
    }
  }

  /// The server's one error shape (`{"error": {code, message, retryable, retryAfterMs, details}}`) as the app's failure types, one to one.
  static AppFailure _failure(DioException e) {
    final status = e.response?.statusCode;
    final error = readMap(readMap(e.response?.data)?['error']);
    final code = readString(error?['code']);
    final message = readString(error?['message']);
    final reason = readString(readMap(error?['details'])?['reason']);
    // A lock says so by its reason, never by the English sentence: a server from before the reason
    // sends none, and its one sentence is believed instead (remove that fallback when the oldest
    // supported server sends the reason).
    final locked = code == 'forbidden' &&
        (reason == 'account_locked' ||
            (reason == null && message == lockedAccountSentence));
    if (error != null && code != null) {
      switch (code) {
        case 'unauthorized':
        case 'forbidden':
          return AuthFailure(
              message ?? (locked ? lockedAccountSentence : 'Sign in again.'),
              locked: locked,
              cause: e);
        case 'not_found':
          return NotFoundFailure(message ?? 'Not found.',
              unknownRef: readString(readMap(error['details'])?['ref']),
              cause: e);
        default:
          return ServerFailure(message ?? 'The server could not do that.',
              statusCode: status,
              code: code,
              retryAfterMs: readInt(error['retryAfterMs']),
              cause: e);
      }
    }
    if (e.type.name.toLowerCase().contains('timeout')) {
      return NetworkFailure('Connection timed out', cause: e);
    }
    switch (e.type) {
      case DioExceptionType.connectionError:
        return NetworkFailure('Cannot reach the server', cause: e);
      case DioExceptionType.badCertificate:
        return NetworkFailure('Certificate not trusted', cause: e);
      case DioExceptionType.cancel:
        return const CancelledFailure();
      case DioExceptionType.badResponse:
        // The server's own refusals carry its error shape (handled above). A bare 401 or 403 is somebody else's page, for instance a
        // Wi-Fi sign-in: not a reason to ask the person for the password again.
        if (status == 401 || status == 403) {
          return NetworkFailure('This address did not answer like your server',
              cause: e);
        }
        if (status == 404) return NotFoundFailure('Not found', cause: e);
        return ServerFailure('Server error ($status)',
            statusCode: status, cause: e);
      default:
        return NetworkFailure('Network error', cause: e);
    }
  }

  // ------------------------------------------------------------------ the server and the person

  /// What this server is. Answered without a login, so it also tells whether the address is an Encore server at all.
  Future<Result<EncoreInfo>> info() =>
      guard(() async => EncoreInfo.fromJson(await _send('GET', '/info')));

  /// The same question as [info], asked to find out which KIND of server is at an address that has already proved it is the person's server
  /// (AUDIT B-78): a [NotFoundFailure] is then a DEFINITE "this is a plain music server" (the server says "not found", or answers a web page
  /// of its own instead of the API). Any other failure (a gateway's 503 while the Encore server restarts, a 429, a refused login, no answer)
  /// says nothing about the kind: the caller must look again.
  Future<Result<EncoreInfo>> detect() => guard(() async =>
      EncoreInfo.fromJson(await _send('GET', '/info', pageIsNotFound: true)));

  /// The addresses this server says it has (signed in): the home one and the one over the internet.
  Future<Result<EncoreServerAddresses>> server() => guard(() async =>
      EncoreServerAddresses.fromJson(await _send('GET', '/server')));

  /// Signs in once for a device token (the live channel authenticates with it). The password is turned into a token by the server's
  /// check and not kept there.
  Future<Result<EncoreDeviceLogin>> login({
    required String username,
    required String password,
    String deviceName = 'Phone',
    String? appVersion,
  }) =>
      guard(() async {
        // The token login does not apply here: this call carries the password itself, over the same address.
        try {
          final response = await _dio.postUri<Object?>(
            _baseUrl().replace(
                path:
                    '${_baseUrl().path.replaceAll(RegExp(r'/+$'), '')}$_prefix/auth/login',
                query: ''),
            data: {
              'username': username,
              'password': password,
              'deviceName': deviceName,
              // A browser is a signed-in device with an end (docs/36 section 2).
              'deviceKind': kIsWeb ? 'web' : 'phone',
              if (appVersion != null) 'appVersion': appVersion,
            },
            options: Options(contentType: Headers.jsonContentType),
          );
          return EncoreDeviceLogin.fromJson(readMap(response.data) ?? const {});
        } on DioException catch (e) {
          // A refused password is an AuthFailure like everywhere else (not an unexpected error): callers must tell it from a busy server.
          throw _failure(e);
        }
      });

  /// Ends this phone's device on the server (`X-Encore-Device` names it; the music server's login proves who is asking). Only the person's own
  /// device can be ended this way.
  Future<Result<void>> logout() =>
      guard(() async => _send('POST', '/auth/logout'));

  // ------------------------------------------------------------------ calls made as this device

  /// A call made as THIS DEVICE (`Authorization: Bearer`), without the music server's login. A token the server no longer knows is
  /// replaced and the call made once more. A refusal that is about the Jam ("only the host", "join first": `forbidden`) is a
  /// [ServerFailure] with that code, not a reason to ask for the password.
  Future<Result<Map<String, dynamic>>> asDevice(String method, String path,
          {Object? body, Map<String, String>? query}) =>
      guard(() async {
        for (var again = false;; again = true) {
          final token = await deviceToken?.call();
          if (token == null || token.isEmpty) {
            throw const NetworkFailure(
                'This phone could not sign in to the server just now. Try again.');
          }
          final base = _baseUrl();
          try {
            final response = await _dio.requestUri<Object?>(
              Uri(
                scheme: base.scheme,
                host: base.host,
                port: base.hasPort ? base.port : null,
                path:
                    '${base.path.replaceAll(RegExp(r'/+$'), '')}$_prefix$path',
                queryParameters: query,
              ),
              data: body,
              options: Options(
                method: method,
                headers: {'Authorization': 'Bearer $token'},
                contentType: body == null ? null : Headers.jsonContentType,
              ),
            );
            final parsed = readMap(response.data);
            if (parsed == null) {
              throw const ServerFailure(
                  'The server sent an answer the app cannot read');
            }
            return parsed;
          } on DioException catch (e) {
            final error = readMap(readMap(e.response?.data)?['error']);
            final code = readString(error?['code']);
            if (code == 'unauthorized') {
              final reason = readString(readMap(error?['details'])?['reason']);
              if (reason == 'device-revoked' || deviceOnly) {
                await _tellRevoked();
                throw _failure(e);
              }
              // A reason-less refusal is an older server, which the app has always retried; an unknown key is a restored
              // server, where signing in again once is what it did before. A new device must never follow a revocation.
              final maySignInAgain =
                  reason == null || reason == 'device-unknown';
              if (maySignInAgain && !again && deviceRefused != null) {
                await deviceRefused!(token);
                continue;
              }
            }
            if (code == 'forbidden') {
              throw ServerFailure(
                  readString(error?['message']) ?? 'That is not allowed.',
                  statusCode: 403,
                  code: code,
                  cause: e);
            }
            throw _failure(e);
          }
        }
      });

  // ------------------------------------------------------------------ song radio

  /// `GET recs/radio`: one page of songs like the song [seed] (a ref id). Asked only of a server that lists the feature `radio`. The server
  /// asks the catalogue for up to 2.5 s, so the wait is a little longer than a catalogue page's.
  Future<Result<Map<String, dynamic>>> radio(String seed, {int page = 0}) =>
      guard(() async => _send('GET', '/recs/radio',
          query: {'seed': seed, 'page': page},
          receiveTimeout: const Duration(seconds: 6)));

  // ------------------------------------------------------------------ reported as AI

  /// "No AI music" for this person (`PATCH me`, feature `ai-labels`).
  Future<Result<void>> setNoAiMusic(bool on) => guard(() async {
        await _send('PATCH', '/me', body: {'noAiMusic': on});
      });

  /// The credit line of the list the server ships (`GET ai/artists`).
  Future<Result<String>> aiCredit() => guard(() async =>
      readString((await _send('GET', '/ai/artists'))['credit']) ?? '');

  // ------------------------------------------------------------------ made for you

  /// `GET recs/home`: the person's shelves (docs/17 "Made for you"). Asked only of a server that lists the feature `recs`.
  Future<Result<Map<String, dynamic>>> recsHome() =>
      guard(() async => _send('GET', '/recs/home'));

  /// `GET recs/feedback`: what this person said no to, newest first.
  Future<Result<List<Map<String, dynamic>>>> recsFeedback() => guard(() async =>
      readObjectList((await _send('GET', '/recs/feedback'))['items']));

  /// `POST recs/feedback`: [kind] is `song`, `artist` or `block`; a song is named by [ref], or by [artist] and [title]. Answers the entry.
  Future<Result<Map<String, dynamic>>> addRecsFeedback(String kind,
          {String? ref, String? artist, String? title}) =>
      guard(() async {
        final body = await _send('POST', '/recs/feedback', body: {
          'kind': kind,
          if (ref != null) 'ref': ref,
          if (artist != null) 'artist': artist,
          if (title != null) 'title': title,
        });
        return readMap(body['item']) ?? const <String, dynamic>{};
      });

  /// `DELETE recs/feedback/{id}`: takes one back.
  Future<Result<void>> deleteRecsFeedback(String id) => guard(() async {
        await _send('DELETE', '/recs/feedback/${Uri.encodeComponent(id)}');
      });

  // ------------------------------------------------------------------ songs

  /// Gives songs a ref each (finds the one the server already has: same recording, same ref for everybody). In the order asked.
  Future<Result<List<EncoreRef>>> resolve(List<Map<String, Object?>> songs) =>
      guard(() async {
        final body =
            await _send('POST', '/refs/resolve', body: {'songs': songs});
        return [
          for (final r in readObjectList(body['items'])) EncoreRef.fromJson(r)
        ];
      });

  /// Which of these songs the server already knows it cannot get (`POST /refs/unavailable`, N-13), in the order asked: `null` for a song with no known
  /// problem. A read: it makes no ref and asks YouTube nothing, so a screen may ask about every song of a list it shows (at most 100 at a time).
  ///
  /// **The whole answer is `null` when the server has no such question** (404, or 405: an older server matches the path against `GET refs/{id}`): that is
  /// "no verdicts here", never an error state, so nothing is marked and nothing is shown.
  Future<Result<List<EncoreUnavailable?>?>> unavailable(
          List<Map<String, Object?>> songs) =>
      guard(() async {
        try {
          final body =
              await _send('POST', '/refs/unavailable', body: {'songs': songs});
          final items = body['items'];
          if (items is! List) return null;
          return [for (final item in items) EncoreUnavailable.fromJson(item)];
        } on NotFoundFailure {
          return null;
        } on ServerFailure catch (e) {
          if (e.statusCode == 405) return null;
          rethrow;
        }
      });

  /// The same question for songs the phone has as rows of its own library, by ref id (`{"ids": [...]}`, at most 100, B-128): `null` for a song with no
  /// known problem. Only for a server that lists `unavailable-ids`; **a 400, 404 or 405 is "no verdicts here" too** (a second layer behind the feature
  /// list: a server that does not know the question, whatever it calls the refusal), never an error state.
  Future<Result<List<EncoreUnavailable?>?>> unavailableByIds(
          List<String> refIds) =>
      guard(() async {
        try {
          final body =
              await _send('POST', '/refs/unavailable', body: {'ids': refIds});
          final items = body['items'];
          if (items is! List) return null;
          return [for (final item in items) EncoreUnavailable.fromJson(item)];
        } on NotFoundFailure {
          return null;
        } on ServerFailure catch (e) {
          if (e.statusCode == 405 || e.statusCode == 400) return null;
          rethrow;
        }
      });

  Future<Result<EncoreRef>> ref(String id) =>
      guard(() async => EncoreRef.fromJson(await _send('GET', '/refs/$id')));

  /// Looks up up to 100 queue entries at once. Older servers do not have this
  /// route; callers keep the single-current-song fallback for them.
  Future<Result<Map<String, EncoreRef>>> lookupRefs(List<String> ids) =>
      guard(() async {
        if (ids.isEmpty || ids.length > 100) {
          throw const ServerFailure('Send between 1 and 100 song ids.');
        }
        final body = await _send('POST', '/refs/lookup', body: {'ids': ids});
        return {
          for (final item in (body['items'] as List? ?? const []))
            if (readMap(item) case final ref?)
              ref['id'].toString(): EncoreRef.fromJson(ref),
        };
      });

  /// Tells the server which songs come next in the queue, one to three, so it can make them ready (the song's upload and its stream's address, no
  /// audio) before the person presses Next (`POST /refs/prepare`, P1-04). Best effort: the answer is how many songs the server took, and a song it
  /// did not prepare is simply looked up when it is played, as before.
  Future<Result<int>> prepare(List<String> refIds) => guard(() async {
        final body =
            await _send('POST', '/refs/prepare', body: {'ids': refIds});
        return readInt(body['accepted']) ?? 0;
      });

  /// The words of a song, asked of this server (REQ-PLR-15, docs/17): the server asks the outside lyrics service once for everybody and keeps
  /// the answer. The phone sends the song's ref id and nothing else - the server builds the outside question from its own record - and
  /// [refresh] ("Try again") is passed on at most once a minute per song. A server that does not list `lyrics` is never asked.
  Future<Result<EncoreLyrics>> lyrics(String refId, {bool refresh = false}) =>
      guard(() async => EncoreLyrics.fromJson(await _send(
          'GET', '/refs/$refId/lyrics',
          query: {if (refresh) 'refresh': 'true'})));

  /// The address to play a song from (signed, valid for hours), and when it stops working. The server picks where the audio comes from: its own
  /// kept file when it has one, YouTube otherwise.
  Future<Result<SignedAddress>> streamAddress(String refId) => guard(() async {
        final body = await _send('GET', '/refs/$refId/stream-url');
        final url = readString(body['url']);
        if (url == null) {
          throw const ServerFailure('The server gave no stream address.');
        }
        final base = _baseUrl();
        final address =
            Uri.parse(url).isAbsolute ? Uri.parse(url) : base.resolve(url);
        return SignedAddress(address, _expiry(body));
      });

  // ------------------------------------------------------------------ the catalogue

  /// One call of the server's catalogue (docs/17 "The catalogue"): [path] under `catalogue/` with its query, answered as the server's own
  /// JSON. The phone's limit for these calls is 4 s (docs/17 section 7); the server answers inside 2.5 s and names the part it could not ask.
  Future<Result<Map<String, dynamic>>> catalogue(String path,
          {Map<String, Object?> query = const {}}) =>
      guard(() async => await _send('GET', '/catalogue/$path',
          query: query, receiveTimeout: const Duration(seconds: 4)));

  /// The artists' photos the server settled, as they changed after [since] (feature `artist-photos`).
  Future<Result<Map<String, dynamic>>> artistPhotos(int since) =>
      guard(() async =>
          await _send('GET', '/artist-photos', query: {'since': since}));

  // ------------------------------------------------------------------ how the server keeps the songs of a download

  /// Asks the server to have this one song (first in line; a keep that failed starts again) and answers how it goes (docs/17 "downloads").
  Future<Result<EncoreKeep>> keepSong(String refId) => guard(() async =>
      EncoreKeep.fromJson(await _send('POST', '/refs/$refId/keep')));

  /// How the server goes with one song it was asked for, without asking again.
  Future<Result<EncoreKeep>> keepOfSong(String refId) => guard(
      () async => EncoreKeep.fromJson(await _send('GET', '/refs/$refId/keep')));

  /// Says which downloads this device watches (an empty list stops) and reads how they go now; from then on the server pushes `keep.progress` to
  /// THIS device when the answer changes (it finds the device in the `X-Encore-Device` header, the same id the live channel signs in with). Say it
  /// again on every reconnect: the reply is the current answer. Asking changes nothing on the server (docs/17 "Keep progress").
  Future<Result<KeepProgress>> watchKeep(List<KeepGroupKey> groups) =>
      guard(() async =>
          KeepProgress.fromJson(await _send('PUT', '/keep/watch', body: {
            'groups': [for (final g in groups) g.toJson()]
          })));

  /// How the server goes with these downloads, without watching anything (docs/17 "Keep progress"): at most 50 groups, so a phone with more
  /// asks in parts. A device's watch is one list ([watchKeep]); this reads the rest of them.
  Future<Result<KeepProgress>> progressKeep(List<KeepGroupKey> groups) =>
      guard(() async =>
          KeepProgress.fromJson(await _send('POST', '/keep/progress', body: {
            'groups': [for (final g in groups) g.toJson()]
          })));

  /// Pressing Download on playlists, releases or the liked songs: the server is asked for the songs it does not have yet, first in line behind a
  /// single tap. Safe to repeat. A song whose keep failed is not tried again by this, only by [retryKeep].
  Future<Result<KeepAsked>> askKeep(List<KeepGroupKey> groups) => guard(
      () async => KeepAsked.fromJson(await _send('POST', '/keep/ask', body: {
            'groups': [for (final g in groups) g.toJson()]
          })));

  /// The Retry button: asks the server again for the songs of ONE download that failed and that asking again can help.
  Future<Result<KeepRetried>> retryKeep(KeepGroupKey group) =>
      guard(() async => KeepRetried.fromJson(
          await _send('POST', '/keep/retry', body: group.toJson())));

  // ------------------------------------------------------------------ the bell

  /// The person's news, newest first (`GET /notifications`); with [since] only what is newer than the cursor the last answer gave.
  Future<Result<EncoreNewsList>> notifications(
          {String? since, int limit = 50}) =>
      guard(() async => EncoreNewsList.fromJson(await _send(
          'GET', '/notifications',
          query: {if (since != null) 'since': since, 'limit': limit})));

  /// Marks the news read, all of it or up to [upTo]; answers how many are still unread.
  Future<Result<int>> markNewsRead({int? upTo}) => guard(() async {
        final body = await _send('POST', '/notifications/read',
            body: {if (upTo != null) 'upTo': upTo});
        return readInt(body['unread']) ?? 0;
      });

  Future<Result<Uri>> streamUrl(String refId) =>
      streamAddress(refId).then((r) => r.map((a) => a.url));

  // --------------------------------------------------------------- playback

  /// The person's latest playback snapshot. It is intentionally separate from
  /// the library change feed: a position changes often and is not a library
  /// edit (docs/17 section 5).
  Future<Result<EncorePlaybackState>> playback() => guard(() async {
        final body = await _send('GET', '/playback',
            receiveTimeout: const Duration(seconds: 8));
        return _playbackState(body, readMap(body['state']) ?? const {});
      });

  /// Asks to be the device that plays, for a listening the person started [startedAgo] ago (P2-09). Refused when another device's start is newer.
  Future<Result<EncorePlaybackClaim>> claimPlayback(Duration startedAgo) =>
      guard(() async {
        final body = await _send('POST', '/playback/claim',
            body: {'startedAgoMs': startedAgo.inMilliseconds},
            receiveTimeout: const Duration(seconds: 8));
        final state = readMap(body['state']);
        if (state == null) {
          throw const ServerFailure('The server gave no playback state.');
        }
        return EncorePlaybackClaim(_playbackState(body, state),
            claimed: readBool(body['claimed']));
      });

  /// Writes [state] only if its revision is still current. A conflict is an
  /// expected result, not a generic failure: it includes the newer state for
  /// the caller to keep instead of retrying an older snapshot.
  Future<Result<EncorePlaybackWrite>> putPlayback(EncorePlaybackState state,
          {bool includeQueue = true}) =>
      guard(() async {
        final body = await _send('PUT', '/playback',
            body: state.toWriteJson(includeQueue: includeQueue),
            receiveTimeout: const Duration(seconds: 15),
            acceptedStatuses: const {409});
        final error = readMap(body['error']);
        if (error?['code'] == 'conflict') {
          final details = readMap(error?['details']);
          final current = readMap(details?['state']);
          if (current == null) {
            throw const ServerFailure(
                'The server did not include its current playback state.');
          }
          return EncorePlaybackWrite.conflict(
              _playbackState(details ?? const {}, current));
        }
        final written = readMap(body['state']);
        if (written == null) {
          throw const ServerFailure('The server gave no playback state.');
        }
        return EncorePlaybackWrite.written(_playbackState(body, written));
      });

  EncorePlaybackState _playbackState(
    Map<String, dynamic> envelope,
    Map<String, dynamic> state,
  ) =>
      EncorePlaybackState.fromJson({
        ...state,
        if (readInt(envelope['serverTime']) case final serverTime?)
          'serverTime': serverTime,
      });

  /// Why the server will not play a song: the first byte of its stream is asked for and the server's own answer read. `null` when the stream
  /// answers, when the answer is not the server's error shape, or when the server cannot be reached at all (that is the connection's business,
  /// not the song's). The player asks this once a stream has failed, instead of trying the same address again blindly: a song the server cannot
  /// find would otherwise be looked for at YouTube twice more.
  Future<StreamRefusal?> streamRefusal(Uri address) async {
    try {
      final response = await _dio.getUri<List<int>>(
        address,
        options: Options(
          headers: const {'Range': 'bytes=0-0'},
          responseType: ResponseType.bytes,
          validateStatus: (_) => true,
          receiveTimeout: const Duration(seconds: 10),
        ),
      );
      if ((response.statusCode ?? 0) < 400) return null;
      final decoded = jsonDecode(
          utf8.decode(response.data ?? const <int>[], allowMalformed: true));
      final error = readMap(readMap(decoded)?['error']);
      final code = readString(error?['code']);
      final message = readString(error?['message']);
      if (error == null || code == null || message == null) return null;
      return StreamRefusal(
        code: code,
        message: message,
        retryable: error['retryable'] != false,
        reason: readString(readMap(error['details'])?['reason']),
      );
    } on Object catch (error) {
      Log.debug('encore', 'could not read why a stream failed: $error');
      return null;
    }
  }

  /// One ticket for every picture of the server, valid for days (`GET /covers/pass`).
  Future<Result<CoverPass>> coverPass() => guard(() async {
        final body = await _send('GET', '/covers/pass');
        final ticket = readMap(body['pass']);
        final person = readString(ticket?['p']);
        final signature = readString(ticket?['sig']);
        // The end of the ticket exactly as the server signed it (its own clock, whole seconds): the address must carry this number, not one
        // worked out on this phone (audit B-115). The server's `expiresAt` (milliseconds) is the same moment, for a server that omits it.
        final expires = readInt(ticket?['e']) ??
            ((readInt(body['expiresAt']) ?? 0) ~/ 1000);
        if (person == null || signature == null || expires <= 0) {
          throw const ServerFailure('The server gave no ticket for pictures.');
        }
        return CoverPass(
            person: person,
            expires: expires,
            signature: signature,
            expiresAt: _expiry(body));
      });

  /// When an address stops working, counted by this phone's own clock: the server says when (`expiresAt`) and what time it is (`serverTime`),
  /// and what is left is the difference, so a phone whose clock is hours out does not keep an address that has run out (or drop one that
  /// has not). Without the server's time the date is taken as given; without any date the address is taken as run out, so it is asked again.
  DateTime _expiry(Map<String, dynamic> body) {
    final expires = readInt(body['expiresAt']);
    if (expires == null) {
      return DateTime.fromMillisecondsSinceEpoch(0, isUtc: true);
    }
    final serverNow = readInt(body['serverTime']);
    if (serverNow == null) {
      return DateTime.fromMillisecondsSinceEpoch(expires, isUtc: true);
    }
    return _clock().add(Duration(milliseconds: expires - serverNow));
  }

  // ------------------------------------------------------------------ the library

  Future<Result<EncoreChanges>> changes({required String since}) =>
      guard(() async => EncoreChanges.fromJson(
          await _send('GET', '/library/changes', query: {'since': since})));

  /// The songs whose file changed after [since]; with [mergesSince], also the songs the server merged into another after that cursor of their
  /// own (without it a server sends none: docs/17 "Songs merged into another").
  Future<Result<EncoreFiles>> files(
          {required String since,
          int limit = 500,
          String? mergesSince,
          String? goneSince}) =>
      guard(() async =>
          EncoreFiles.fromJson(await _send('GET', '/library/files', query: {
            'since': since,
            'limit': limit,
            if (mergesSince != null) 'mergesSince': mergesSince,
            if (goneSince != null) 'goneSince': goneSince,
          })));

  Future<Result<void>> like(String refId, {int? atMs}) => guard(() async =>
      _send('PUT', '/likes/$refId', body: {if (atMs != null) 'at': atMs}));

  Future<Result<void>> unlike(String refId) =>
      guard(() async => _send('DELETE', '/likes/$refId'));

  /// Saves a release the server may not hold yet and names the songs the phone resolved for it: the server records the save and keeps those
  /// songs in the background, first in line, whether or not the phone stays (D-21, docs/17 "Saving a release"). All or nothing: a song the
  /// server does not know refuses the whole call. Safe to repeat.
  Future<Result<EncoreReleaseSave>> saveRelease(
          String releaseId, List<String> refIds) =>
      guard(() async => EncoreReleaseSave.fromJson(await _send(
          'PUT', '/saved-albums/${Uri.encodeComponent(releaseId)}',
          body: {'refs': refIds})));

  Future<Result<void>> saveAlbum(String albumId) =>
      guard(() async => _send('PUT', '/saved-albums/$albumId', body: const {}));

  Future<Result<void>> unsaveAlbum(String albumId) =>
      guard(() async => _send('DELETE', '/saved-albums/$albumId'));

  Future<Result<void>> follow(String artistId) =>
      guard(() async => _send('PUT', '/follows/$artistId', body: const {}));

  Future<Result<void>> unfollow(String artistId) =>
      guard(() async => _send('DELETE', '/follows/$artistId'));

  // ------------------------------------------------------------------ playlists (every write carries ids the phone made: a retry is harmless)

  Future<Result<void>> createPlaylist(String id, String name) => guard(
      () async => _send('POST', '/playlists', body: {'id': id, 'name': name}));

  /// Renames a playlist when [name] is given, and changes its description too when [withComment]
  /// is set ([comment] `null` or empty clears it): the server changes only the fields it is sent,
  /// so a call that names one field leaves the other and the picture as they were.
  Future<Result<void>> renamePlaylist(String id, String? name,
          {bool withComment = false, String? comment}) =>
      guard(() async => _send('PATCH', '/playlists/$id', body: {
            if (name != null) 'name': name,
            if (withComment) 'comment': comment,
          }));

  Future<Result<void>> deletePlaylist(String id) =>
      guard(() async => _send('DELETE', '/playlists/$id'));

  /// Adds songs at the end, or after the entry [after]. Each is `(ref, entryId)`.
  Future<Result<void>> addEntries(
          String playlistId, List<({String ref, String entryId})> songs,
          {String? after}) =>
      guard(
        () async => _send('POST', '/playlists/$playlistId/entries', body: {
          'songs': [
            for (final s in songs) {'ref': s.ref, 'id': s.entryId},
          ],
          if (after != null) 'after': after,
        }),
      );

  Future<Result<void>> removeEntries(
          String playlistId, List<String> entryIds) =>
      guard(() async => _send('DELETE', '/playlists/$playlistId/entries',
          body: {'entryIds': entryIds}));

  Future<Result<void>> reorder(String playlistId, List<String> entryIds) =>
      guard(() async => _send('PUT', '/playlists/$playlistId/order',
          body: {'entryIds': entryIds}));

  // A playlist two people add to (N-56). These are asked while the person waits: none of them is queued.

  /// A new invitation link's code for the person's own playlist, good for 7 days.
  Future<Result<String>> playlistInvite(String playlistId) => guard(() async {
        final body = await _send('POST', '/playlists/$playlistId/invite',
            body: const {});
        return readString(body['code']) ?? '';
      });

  /// Ends every invitation link of the playlist.
  Future<Result<void>> withdrawPlaylistInvites(String playlistId) =>
      guard(() async => _send('DELETE', '/playlists/$playlistId/invite'));

  /// Takes an invitation: the playlist is in this person's library from now on.
  Future<Result<EncorePlaylist>> joinPlaylist(String code) =>
      guard(() async => EncorePlaylist.fromJson(
          await _send('POST', '/playlists/join', body: {'code': code})));

  /// The maker takes a person out of the playlist.
  Future<Result<void>> removeFromPlaylist(String playlistId, String personId) =>
      guard(() async => _send('DELETE',
          '/playlists/$playlistId/people/${Uri.encodeComponent(personId)}'));

  /// A playlist as a CSV file, written by the server.
  Future<Result<String>> exportPlaylist(String playlistId) => guard(() async {
        // Same sign-in as the other playlist calls: a device key rides in the
        // Authorization header, and the login stays out of the address.
        final device = await _deviceInHand();
        final response = await _dio.getUri<String>(
          _uri('/playlists/${Uri.encodeComponent(playlistId)}/export', const {},
              device == null),
          options: _options.copyWith(
            responseType: ResponseType.plain,
            headers: {
              ...?_options.headers,
              if (device != null) 'Authorization': 'Bearer $device',
            },
          ),
        );
        return response.data ?? '';
      });

  // ------------------------------------------------------------------ moving over

  /// Asks the server to bring this person's stars and playlists over from the music server, as them (the sign-in rides in the body).
  /// Safe to repeat.
  Future<Result<EncoreMigrationReport>> migrateFromNavidrome() =>
      guard(() async {
        final body =
            await _send('POST', '/migrate/navidrome', body: {..._auth()});
        return EncoreMigrationReport.fromJson(
            readMap(body['report']) ?? const {});
      });

  // ------------------------------------------------------------------ people and invitations

  /// Who the server says this person is.
  Future<Result<EncoreMe>> me() =>
      guard(() async => EncoreMe.fromJson(await _send('GET', '/me')));

  /// Makes a one-person invitation (an owner's call). The code is in the answer once and nowhere else.
  Future<Result<EncoreInvite>> createInvite(
          {String role = 'member', String? note}) =>
      guard(() async {
        final body = await _send('POST', '/invites',
            body: {'role': role, if (note != null) 'note': note});
        return EncoreInvite.fromJson(readMap(body['invite']) ?? const {});
      });

  Future<Result<List<EncoreInvite>>> invites() => guard(() async {
        final body = await _send('GET', '/invites');
        return [
          for (final i in readObjectList(body['items']))
            EncoreInvite.fromJson(i)
        ];
      });

  Future<Result<void>> revokeInvite(String id) =>
      guard(() async => _send('DELETE', '/invites/$id'));

  Future<Result<List<EncorePerson>>> people() => guard(() async {
        final body = await _send('GET', '/people');
        return [
          for (final p in readObjectList(body['items']))
            EncorePerson.fromJson(p)
        ];
      });

  Future<Result<void>> updatePerson(String id, {String? role, bool? locked}) =>
      guard(() async => _send('PATCH', '/people/$id', body: {
            if (role != null) 'role': role,
            if (locked != null) 'locked': locked,
          }));

  Future<Result<void>> removePerson(String id) =>
      guard(() async => _send('DELETE', '/people/$id'));

  // ------------------------------------------------------------------ imports

  /// Brings a playlist over: [url] is read by the server, or [songs] (a file the phone parsed) are given with a [name]. The playlist exists
  /// when this answers, every song with its ref; finding and keeping the songs carries on in the background. [id] is made by the phone, so
  /// a retried request is one import. With [liked] every song is liked and no playlist is made.
  Future<Result<EncoreImportMade>> createImport({
    required String id,
    String? url,
    String? name,
    String? source,
    List<Map<String, Object?>>? songs,
    bool liked = false,
  }) =>
      guard(() async => EncoreImportMade.fromJson(await _send(
            'POST',
            '/imports',
            // The server reads the whole list before it answers (a playlist of 2,500 songs is 25 requests to YouTube Music, about 40 s): the usual 30 s
            // would give up on exactly the long playlists.
            receiveTimeout: const Duration(minutes: 4),
            body: {
              'id': id,
              if (url != null) 'url': url,
              if (name != null) 'name': name,
              if (source != null) 'source': source,
              if (songs != null) 'songs': songs,
              if (liked) 'liked': true,
            },
          )));

  Future<Result<List<EncoreImport>>> imports() => guard(() async {
        final body = await _send('GET', '/imports');
        return [
          for (final i in readObjectList(body['imports']))
            EncoreImport.fromJson(i)
        ];
      });

  Future<Result<EncoreImport>> stopImport(String id) =>
      guard(() async => EncoreImport.fromJson(
          readMap((await _send('POST', '/imports/$id/stop'))['import']) ??
              const {}));

  // ------------------------------------------------------------------ plays

  /// A page of the person's own plays, newest first (`GET me/plays`, feature `my-plays`); [cursor] is the last page's `nextCursor`, unchanged.
  Future<Result<EncorePlaysPage>> myPlays({String? cursor, int limit = 500}) =>
      guard(() async => EncorePlaysPage.fromJson(await _send('GET', '/me/plays',
          query: {'limit': limit, if (cursor != null) 'cursor': cursor})));

  /// One listening, for history, "recently played", Year in Music and recommendations. [id] is made by the phone: a retried report is one play.
  Future<Result<void>> play({
    required String id,
    required String refId,
    required int atMs,
    required int msPlayed,
    String? context,
  }) =>
      guard(() async => _send('POST', '/plays', body: {
            'id': id,
            'ref': refId,
            'at': atMs,
            'msPlayed': msPlayed,
            if (context != null) 'context': context,
          }));
}
