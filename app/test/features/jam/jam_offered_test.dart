import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// `/info`, answering after a first failure (an address that does not answer yet).
class _Flaky implements HttpClientAdapter {
  int asked = 0;
  bool jam = true;
  bool down = false;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    asked++;
    if (asked == 1 || down) {
      throw DioException.connectionError(
          requestOptions: options, reason: 'unreachable');
    }
    return ResponseBody.fromString(
        '{"apiVersion":"1.0","features":[${jam ? '"jam"' : '"keep"'}]}', 200,
        headers: {
          Headers.contentTypeHeader: ['application/json'],
        });
  }

  @override
  void close({bool force = false}) {}
}

/// How often the session was built again (a new API for the same server).
class _Rebuilds extends Notifier<int> {
  @override
  int build() => 0;
  void again() => state++;
}

final _rebuilds = NotifierProvider<_Rebuilds, int>(_Rebuilds.new);

void main() {
  late _Flaky server;
  late ProviderContainer container;
  late StreamController<NetworkKind> network;

  setUp(() async {
    server = _Flaky();
    network = StreamController<NetworkKind>()..add(NetworkKind.wifi);
    addTearDown(network.close);
    container = ProviderContainer(overrides: [
      jamApiProvider.overrideWith((ref) async {
        ref.watch(_rebuilds);
        return (
          server: 1,
          api: EncoreApi(
              dio: Dio()..httpClientAdapter = server,
              baseUrl: () => Uri.parse('http://home.test:4540'),
              auth: () => const {}),
        );
      }),
      jamAskAgainProvider.overrideWithValue(const Duration(milliseconds: 20)),
      networkKindProvider.overrideWith((ref) => network.stream),
    ]);
    addTearDown(container.dispose);
    // The kind of network is known first, so that only a CHANGE of it asks again in these tests.
    container.listen(networkKindProvider, (_, __) {});
    await container.read(networkKindProvider.future);
    container.listen(jamServerProvider, (_, __) {});
  });

  Future<void> wait() =>
      Future<void>.delayed(const Duration(milliseconds: 150));

  test('a server that could not be asked is asked again until it answers',
      () async {
    await wait();
    expect(container.read(jamServerProvider).value, isNotNull);
    expect(server.asked, 2);
    await wait();
    expect(server.asked, 2, reason: 'once answered, it is not asked again');
  });

  test(
      'a server that said it keeps Jams is not forgotten when the network changes and it cannot be asked',
      () async {
    await wait();
    server.down = true;
    network.add(NetworkKind.mobile);
    await wait();
    expect(await container.read(jamServerProvider.future), isNotNull);
    expect(server.asked, 2);
  });

  test(
      'a session built again, with a new API, does not forget what its server said',
      () async {
    await wait();
    server.down = true;
    container.read(_rebuilds.notifier).again();
    await wait();
    expect(await container.read(jamServerProvider.future), isNotNull);
    expect(server.asked, 2);
  });

  test('no answer is not "no Jam": the page is told which of the two it is',
      () async {
    server.jam = false;
    container.listen(jamUnansweredProvider, (_, __) {});
    expect(await container.read(jamServerProvider.future), isNull);
    expect(container.read(jamUnansweredProvider), isTrue);
    await wait();
    expect(container.read(jamServerProvider).value, isNull);
    expect(container.read(jamUnansweredProvider), isFalse,
        reason: 'it answered: it keeps no Jam');
  });

  test('a server that cannot be asked is asked less and less often', () {
    const first = Duration(seconds: 15);
    expect([for (var n = 1; n <= 5; n++) jamAskWait(first, n).inSeconds],
        [15, 30, 60, 60, 60]);
  });

  test('a server that answers without Jam is not asked again and again',
      () async {
    server.jam = false;
    await wait();
    expect(container.read(jamServerProvider).value, isNull);
    await wait();
    expect(server.asked, 2);
  });
}
