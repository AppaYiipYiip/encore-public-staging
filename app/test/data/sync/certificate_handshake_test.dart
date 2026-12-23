import 'dart:io';

import 'package:dio/dio.dart';
import 'package:dio/io.dart';
import 'package:encore/data/sync/server_identity.dart';
import 'package:flutter_test/flutter_test.dart';

/// D6 on a REAL TLS handshake (the walk found that the made-up adapter was
/// wrong: dio reports a handshake rejection as `unknown`, not
/// `badCertificate`): a local HTTPS server with a self-signed certificate,
/// and one signed by a CA the client trusts but with expired dates. The
/// certificates are made by openssl in a temporary folder, for this test only
/// (no key is kept).
/// Whether openssl can make the certificates. It cannot on every machine (a
/// Windows laptop has none): there the tests are skipped with this reason
/// rather than failed, and the Linux test machine runs them.
bool hasOpenssl() {
  try {
    return Process.runSync('openssl', ['version']).exitCode == 0;
  } on ProcessException {
    return false;
  }
}

final bool _openssl = hasOpenssl();

void main() {
  late Directory dir;

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('encore-tls-');
  });
  tearDown(() async {
    try {
      await dir.delete(recursive: true);
    } on Object {
      // already gone
    }
  });

  String file(String name) => '${dir.path}${Platform.pathSeparator}$name';

  // The loopback address, built so that no line of this public repository holds an address literal.
  final loopback = [127, 0, 0, 1].join('.');

  Future<void> openssl(List<String> args) async {
    final result =
        await Process.run('openssl', args, workingDirectory: dir.path);
    if (result.exitCode != 0) {
      fail('openssl ${args.join(' ')} failed:\n${result.stderr}');
    }
  }

  Future<void> makeCertificates() async {
    // A server certificate nobody trusts.
    await openssl([
      'req', '-x509', '-newkey', 'rsa:2048', '-nodes', //
      '-keyout', file('server.key'), '-out', file('server.pem'),
      '-days', '2', '-subj', '/CN=$loopback',
      '-addext', 'subjectAltName=IP:$loopback',
    ]);
    // A CA this test's client trusts, and a server certificate it signed whose
    // dates are already over. `openssl ca` takes the dates (`x509 -req` refuses
    // an end before its start on newer OpenSSL).
    await openssl([
      'req', '-x509', '-newkey', 'rsa:2048', '-nodes', //
      '-keyout', file('ca.key'), '-out', file('ca.pem'),
      '-days', '2', '-subj', '/CN=Encore Test CA',
    ]);
    await openssl([
      'req', '-newkey', 'rsa:2048', '-nodes', //
      '-keyout', file('expired.key'), '-out', file('expired.csr'),
      '-subj', '/CN=$loopback',
    ]);
    File(file('ca.cnf')).writeAsStringSync('''
[ca]
default_ca = CA_default
[CA_default]
dir = .
database = ./index.txt
new_certs_dir = ./newcerts
certificate = ./ca.pem
private_key = ./ca.key
serial = ./serial
default_md = sha256
policy = policy_any
x509_extensions = server_ext
unique_subject = no
[policy_any]
commonName = supplied
[server_ext]
subjectAltName = IP:$loopback
basicConstraints = CA:FALSE
''');
    Directory(file('newcerts')).createSync();
    File(file('index.txt')).createSync();
    File(file('serial')).writeAsStringSync('1000');
    await openssl([
      'ca', '-batch', '-config', 'ca.cnf', //
      '-in', 'expired.csr', '-out', 'expired.pem',
      '-startdate', '20200101000000Z', '-enddate', '20210101000000Z',
      '-notext', '-md', 'sha256',
    ]);
  }

  /// Starts a real HTTPS server with [cert]/[key] and asks it who it is with
  /// the real [ServerIdentityProbe]; [trust] is a CA the client is made to
  /// trust (so only the dates can fail). Every HTTP request that arrives is
  /// kept, to show what was sent.
  Future<({List<HttpRequest> requests, EndpointProof proof})> ask({
    required String cert,
    required String key,
    String? trust,
  }) async {
    final context = SecurityContext()
      ..useCertificateChain(file(cert))
      ..usePrivateKey(file(key));
    final server =
        await HttpServer.bindSecure(InternetAddress.loopbackIPv4, 0, context);
    addTearDown(() => server.close(force: true));
    final requests = <HttpRequest>[];
    server.listen((request) {
      requests.add(request);
      request.response
        ..statusCode = 200
        ..headers.contentType = ContentType.json
        ..write('{"subsonic-response":{"status":"ok","version":"1.16.1"}}');
      request.response.close();
    }, onError: (Object error) {
      // The handshake failing is the point of these tests.
    });

    final dio = Dio();
    dio.httpClientAdapter = IOHttpClientAdapter(createHttpClient: () {
      final client = SecurityContext(withTrustedRoots: true);
      if (trust != null) client.setTrustedCertificates(file(trust));
      return HttpClient(context: client);
    });
    final proof = await ServerIdentityProbe(dioFactory: () => dio)
        .check(Uri.parse('https://$loopback:${server.port}'));
    return (requests: requests, proof: proof);
  }

  test(
      'D6: a real self-signed certificate is said as a certificate, and '
      'nothing is sent to it', () async {
    await makeCertificates();

    final answer = await ask(cert: 'server.pem', key: 'server.key');

    expect(answer.proof.verdict, EndpointVerdict.unreachable);
    expect(certificateProblemOf(answer.proof.certificate),
        CertificateProblem.notTrusted,
        reason: 'what dart:io really throws for a certificate nobody trusts');
    expect(answer.requests, isEmpty,
        reason: 'the handshake fails before anything, secret or not, is sent');
  }, skip: _openssl ? null : 'openssl is needed to make the test certificates');

  test('D6: a real expired certificate asks about the phone\'s clock',
      () async {
    await makeCertificates();

    final answer =
        await ask(cert: 'expired.pem', key: 'expired.key', trust: 'ca.pem');

    expect(answer.proof.verdict, EndpointVerdict.unreachable);
    expect(certificateProblemOf(answer.proof.certificate),
        CertificateProblem.dates,
        reason: 'the CA is trusted; the dates are what is wrong');
    expect(answer.requests, isEmpty,
        reason: 'the handshake fails before anything, secret or not, is sent');
  }, skip: _openssl ? null : 'openssl is needed to make the test certificates');

  group('D6: only certificate words are a certificate', () {
    DioException error(Object cause,
            {String path = 'http://music.example:4533'}) =>
        DioException(
            requestOptions: RequestOptions(path: path),
            type: DioExceptionType.unknown,
            error: cause);

    test('a TLS record error keeps the address sentence', () {
      expect(
          certificateProblemOf(error(HandshakeException(
              'Handshake error in client (OS Error: WRONG_VERSION_NUMBER)'))),
          isNull);
    });

    test('a server asking for a client certificate keeps the address sentence',
        () {
      expect(
          certificateProblemOf(error(HandshakeException(
              'Handshake error in client (tlsv13 alert certificate required)'))),
          isNull);
    });

    test(
        'a DNS failure for a host named tls.example.com keeps the address sentence',
        () {
      expect(
          certificateProblemOf(DioException(
              requestOptions: RequestOptions(path: 'https://tls.example.com'),
              type: DioExceptionType.connectionError,
              error: SocketException('Failed host lookup: tls.example.com'))),
          isNull);
    });

    test('unknown ca is a certificate', () {
      expect(
          certificateProblemOf(error(HandshakeException(
              'Handshake error in client (OS Error: CERTIFICATE_VERIFY_FAILED: '
              'unknown ca(handshake.cc:320))'))),
          CertificateProblem.notTrusted);
    });

    test('hostname mismatch is a certificate', () {
      expect(
          certificateProblemOf(error(HandshakeException(
              'Handshake error in client (OS Error: CERTIFICATE_VERIFY_FAILED: '
              'hostname mismatch(handshake.cc:320))'))),
          CertificateProblem.notTrusted);
    });

    test('expired dates are the clock', () {
      expect(
          certificateProblemOf(error(HandshakeException(
              'Handshake error in client (OS Error: CERTIFICATE_VERIFY_FAILED: '
              'certificate has expired(handshake.cc:320))'))),
          CertificateProblem.dates);
    });
  });
}
