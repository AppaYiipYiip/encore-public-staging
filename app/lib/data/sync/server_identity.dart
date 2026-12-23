import 'dart:convert';
import 'dart:math';
import 'dart:typed_data';

import 'package:crypto/crypto.dart' as crypto;
import 'package:cryptography/cryptography.dart';
import 'package:dio/dio.dart';

import '../../core/logger.dart';
import '../../core/server_name.dart';

/// Who answers at an address (docs/11 ADR-R40, docs/31 CN-9 to CN-11).
///
/// An Encore server is its **key**: its id is the hash of its public key, and it proves the key by signing a fresh challenge. The phone sends
/// no login and no token to an address until that address has proved it is the server the phone knows; a recycled address on somebody
/// else's network, or an advertisement that copied an id, cannot sign.
enum EndpointVerdict {
  /// The key hashes to the id and the signature over this phone's own challenge verifies (and the id is the one the phone has).
  verified,

  /// A server that has no key yet (an older Encore server, or a plain music server): it answered an unauthenticated question like one,
  /// and it is used as before. Never accepted for a server whose key the phone has pinned.
  legacy,

  /// It answered, but it is not the server the phone knows: another id, a signature that does not verify, or an Encore server's own answer with no
  /// key where one was pinned.
  wrongKey,

  /// No answer, or an answer that is no server at all: a gateway's 502 for a server that is stopped, a router's or a captive portal's page, a
  /// redirect (B-132). Nothing was learned about WHO is there, so nothing is said about another server.
  unreachable,
}

class EndpointProof {
  const EndpointProof(this.verdict,
      {this.serverId, this.serverName, this.certificate});

  final EndpointVerdict verdict;

  /// The id the server proved (only with [EndpointVerdict.verified]).
  final String? serverId;

  /// The name the server gave itself in its answer, when it had one (F-16).
  final String? serverName;

  /// The TLS failure behind [EndpointVerdict.unreachable] when the address answered with a
  /// certificate this phone does not trust (or one whose dates are wrong): the words for the
  /// person come from it, and it is never a reason to send anything.
  final DioException? certificate;

  bool get usable =>
      verdict == EndpointVerdict.verified || verdict == EndpointVerdict.legacy;

  @override
  String toString() =>
      'EndpointProof($verdict${serverId == null ? '' : ', $serverId'})';
}

/// Why a certificate was refused, in the two cases a person is told apart: the phone does not
/// trust it, or its dates are wrong (the phone's clock is then what to check).
enum CertificateProblem { notTrusted, dates }

/// Why [cause] is a refused certificate, or `null` when it was not one: the one place that reads
/// the TLS error, so that a screen never talks HTTP itself (docs/23 D3).
///
/// dart:io reports a handshake rejection as a [DioException] of type `unknown`, with the
/// [HandshakeException] inside ([DioException.error]), so the type says nothing and the words
/// do. Only the error is read (the message can hold the address: `tls.example.com` is no TLS
/// failure), and only the words that name a certificate check: a record error, a server asking
/// for a client certificate, or a plain network failure is not one. The dates are the clock's case.
CertificateProblem? certificateProblemOf(Object? cause) {
  if (cause is! DioException) return null;
  final words = '${cause.error ?? ''}'.toLowerCase();
  final aboutCertificate = words.contains('certificate_verify_failed') ||
      words.contains('self signed') ||
      words.contains('self-signed') ||
      words.contains('unknown ca') ||
      words.contains('hostname mismatch') ||
      words.contains('certificate is not valid for');
  if (!aboutCertificate) return null;
  return words.contains('expired') || words.contains('not yet valid')
      ? CertificateProblem.dates
      : CertificateProblem.notTrusted;
}

const _domain = 'encore.info.v1\n';
const _base32 = 'abcdefghijklmnopqrstuvwxyz234567';

/// 26 characters: the first 128 bits of the SHA-256 of [publicKey], as lower-case base32 without padding (the server's `server_id_for`).
String serverIdForKey(List<int> publicKey) {
  final digest = crypto.sha256.convert(publicKey).bytes.sublist(0, 16);
  final out = StringBuffer();
  var buffer = 0;
  var bits = 0;
  for (final byte in digest) {
    buffer = (buffer << 8) | byte;
    bits += 8;
    while (bits >= 5) {
      out.write(_base32[(buffer >> (bits - 5)) & 31]);
      bits -= 5;
    }
    buffer &= (1 << bits) - 1;
  }
  if (bits > 0) out.write(_base32[(buffer << (5 - bits)) & 31]);
  return out.toString();
}

List<int>? _fromBase64Url(String? text) {
  if (text == null || text.isEmpty) return null;
  try {
    return base64Url.decode(base64Url.normalize(text));
  } on FormatException {
    return null;
  }
}

/// What a phone does with an answer: the key must hash to [serverId] and the signature over **its own** nonce must verify. Anything
/// malformed is simply "no" (the server's `identity.verify`).
Future<bool> verifyServerAnswer({
  required String serverId,
  required String publicKey,
  required String nonce,
  required String signature,
}) async {
  final key = _fromBase64Url(publicKey);
  final sig = _fromBase64Url(signature);
  if (key == null || sig == null || key.length != 32 || sig.length != 64) {
    return false;
  }
  if (serverIdForKey(key) != serverId) return false;
  final message = utf8.encode('$_domain$serverId\n$nonce');
  return Ed25519().verify(
    message,
    signature: Signature(sig,
        publicKey: SimplePublicKey(key, type: KeyPairType.ed25519)),
  );
}

/// Asks an address who it is, with nothing a stranger could use: a public `GET /encore/api/v1/info?challenge=<fresh nonce>`.
class ServerIdentityProbe {
  ServerIdentityProbe({Dio Function()? dioFactory, Random? random})
      : _dioFactory = dioFactory ?? _plainDio,
        _random = random ?? Random.secure();

  final Dio Function() _dioFactory;
  final Random _random;

  static Dio _plainDio() => Dio(BaseOptions(
        connectTimeout: const Duration(seconds: 3),
        receiveTimeout: const Duration(seconds: 4),
        sendTimeout: const Duration(seconds: 4),
        followRedirects: false,
        // Every status is an answer to read: a 404 is "not an Encore server", not an exception.
        validateStatus: (_) => true,
      ));

  /// A client with the rules of this question, whatever [_dioFactory] made: every status is an answer to read (a 404 is "not an Encore
  /// server", not an exception) and a redirect is never followed to somewhere else.
  Dio _newDio() {
    final dio = _dioFactory();
    dio.options.validateStatus = (_) => true;
    dio.options.followRedirects = false;
    return dio;
  }

  String _nonce() => base64Url
      .encode(
          Uint8List.fromList(List.generate(24, (_) => _random.nextInt(256))))
      .replaceAll('=', '');

  /// [expectedId]: the id this phone has pinned for the server, if any.
  Future<EndpointProof> check(Uri base, {String? expectedId}) async {
    final nonce = _nonce();
    final dio = _newDio();
    final front = base.path.replaceAll(RegExp(r'/+$'), '');
    Response<dynamic> response;
    try {
      response = await dio.getUri<dynamic>(base.replace(
        path: '$front/encore/api/v1/info',
        queryParameters: {'challenge': nonce},
      ));
    } on DioException catch (error) {
      Log.debug('identity', '$base did not answer: ${error.type.name}');
      return EndpointProof(EndpointVerdict.unreachable,
          certificate: certificateProblemOf(error) == null ? null : error);
    } finally {
      dio.close();
    }
    final body = response.data;
    final map = body is Map ? body.cast<String, dynamic>() : null;
    final claimed = map?['serverId'];
    final givenName = map?['name'];
    // A server is a stranger: its name is made safe before it is saved or shown anywhere (F-16).
    final serverName = cleanServerName(givenName is String ? givenName : null);
    if (response.statusCode == 200 && claimed is String) {
      final ok = await verifyServerAnswer(
        serverId: claimed,
        publicKey: '${map?['publicKey'] ?? ''}',
        nonce: nonce,
        signature: '${map?['signature'] ?? ''}',
      );
      if (!ok || (expectedId != null && expectedId != claimed)) {
        Log.info('identity',
            '$base answered with a key that is not the one we know');
        return const EndpointProof(EndpointVerdict.wrongKey);
      }
      return EndpointProof(EndpointVerdict.verified,
          serverId: claimed, serverName: serverName);
    }
    // It answered, but with no key. Judge WHAT answered (B-132): the downgrade rule is about a SERVER that stops signing, so it needs an answer that is
    // Encore's own. A reverse proxy or a tunnel in front of a stopped server (Tailscale Funnel answers 502 with nothing in it), a router's page, a
    // captive portal and Encore's own error answers are not a server saying who it is, and "Another server answers at <your address>" is false for
    // every one of them.
    final looksLikeEncore =
        response.statusCode == 200 && map != null && map['apiVersion'] != null;
    if (expectedId != null) {
      // A server whose key is pinned cannot "downgrade" to having none. The music server's question is NOT asked: the Encore server passes `/rest` on
      // to its music server, so an answer to it says nothing about who is at a pinned address.
      if (looksLikeEncore) return const EndpointProof(EndpointVerdict.wrongKey);
      Log.debug('identity',
          '$base answered ${response.statusCode} and is no server (a gateway, a router, a page): not the pinned server, and not another one either');
      return const EndpointProof(EndpointVerdict.unreachable);
    }
    if (looksLikeEncore) {
      return EndpointProof(EndpointVerdict.legacy,
          serverName:
              serverName); // an Encore server that is too old to have a key
    }
    return _legacyMusicServer(base);
  }

  /// A plain music server: an unauthenticated Subsonic `ping` is answered with a Subsonic envelope (an error that asks for a login),
  /// which says "a Subsonic server is here" without sending it anything.
  Future<EndpointProof> _legacyMusicServer(Uri base) async {
    final dio = _newDio();
    final front = base.path.replaceAll(RegExp(r'/+$'), '');
    try {
      final response = await dio.getUri<dynamic>(base.replace(
        path: '$front/rest/ping.view',
        queryParameters: {'v': '1.16.1', 'c': 'encore', 'f': 'json'},
      ));
      final data = response.data;
      final envelope = data is Map ? data['subsonic-response'] : null;
      if (envelope is Map && envelope['status'] is String) {
        return const EndpointProof(EndpointVerdict.legacy);
      }
    } on DioException catch (error) {
      Log.debug('identity', '$base is not a music server: ${error.type.name}');
    } finally {
      dio.close();
    }
    return const EndpointProof(EndpointVerdict.unreachable);
  }
}
