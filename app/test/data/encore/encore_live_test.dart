import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_device.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

import '../../support/fake_encore_server.dart';

/// A secure store whose write can be held after it has happened.
class _SlowStore extends InMemoryCredentialStore {
  Completer<void>? _written;
  Completer<void>? _release;

  /// The next write is stored and then not reported done until [release].
  Future<void> holdNextWrite() {
    _release = Completer<void>();
    return (_written = Completer<void>()).future;
  }

  void release() => _release?.complete();

  @override
  Future<void> writeSecret(String key, String value) async {
    await super.writeSecret(key, value);
    final written = _written;
    _written = null;
    if (written == null) return;
    written.complete();
    await _release!.future;
  }
}

/// A server's end of the live channel, driven by the test.
class _Socket implements LiveSocket {
  final StreamController<String> _in = StreamController();
  final List<Map<String, dynamic>> sent = [];
  int? code;
  String? reason;
  bool closed = false;

  @override
  Stream<String> get messages => _in.stream;

  @override
  void send(String text) => sent.add(jsonDecode(text) as Map<String, dynamic>);

  @override
  int? get closeCode => code;

  @override
  String? get closeReason => reason;

  @override
  Future<void> close() async {
    closed = true;
    if (!_in.isClosed) await _in.close();
  }

  void push(Map<String, Object?> event) => _in.add(jsonEncode(event));

  /// The server ends the connection (with the code and reason it chose, if any).
  void serverCloses([int? withCode, String? withReason]) {
    code = withCode;
    reason = withReason;
    unawaited(_in.close());
  }
}

class _Manual implements Timer {
  _Manual(this.delay, this.cb);
  final Duration delay;
  final void Function() cb;
  bool cancelled = false;

  void fire() {
    if (!cancelled) cb();
  }

  @override
  void cancel() => cancelled = true;
  @override
  bool get isActive => !cancelled;
  @override
  int get tick => 0;
}

Future<void> until(bool Function() ok, {String? what}) async {
  final end = DateTime.now().add(const Duration(seconds: 5));
  while (!ok()) {
    if (DateTime.now().isAfter(end)) {
      fail('timed out waiting for ${what ?? 'it'}');
    }
    await Future<void>.delayed(const Duration(milliseconds: 2));
  }
}

void main() {
  late List<_Socket> offered; // sockets the next connections will get, in order
  late List<Uri> opened;
  late List<Duration> waits;
  late List<_Manual> timers;
  late int tokenAsked;
  late int refused;
  String? refusedReason;
  String? token;
  late EncoreLive live;

  setUp(() {
    offered = [];
    opened = [];
    waits = [];
    timers = [];
    tokenAsked = 0;
    refused = 0;
    refusedReason = null;
    token = 'ed_abc';
    live = EncoreLive(
      baseUrl: () => Uri.parse('http://home.test:4540'),
      deviceToken: () async {
        tokenAsked++;
        return token;
      },
      tokenRefused: (reason, sent) async {
        refused++;
        refusedReason = reason;
      },
      open: (uri) async {
        opened.add(uri);
        if (offered.isEmpty) throw const SocketException('no server');
        return offered.removeAt(0);
      },
      sleep: (d) {
        waits.add(d);
        return Future<void>.delayed(const Duration(milliseconds: 1));
      },
      timerFactory: (d, cb) {
        final t = _Manual(d, cb);
        timers.add(t);
        return t;
      },
    );
  });

  tearDown(() => live.dispose());

  test('the socket address is the server address with ws or wss and the path',
      () {
    expect(
        EncoreLive.socketUri(Uri.parse('http://192.168.1.20:4540')).toString(),
        'ws://192.168.1.20:4540/encore/live');
    expect(
        EncoreLive.socketUri(Uri.parse('https://music.example.ts.net'))
            .toString(),
        'wss://music.example.ts.net/encore/live');
    expect(
        EncoreLive.socketUri(Uri.parse('https://example.org/tunnel/'))
            .toString(),
        'wss://example.org/tunnel/encore/live',
        reason: 'a path in front of the server is kept');
  });

  test('it signs in with the device token and is connected after hello',
      () async {
    final socket = _Socket();
    offered.add(socket);
    final events = <String>[];
    final states = <bool>[];
    live.events.listen((e) => events.add(e.type));
    live.connection.listen(states.add);

    live.start();
    await until(() => socket.sent.isNotEmpty, what: 'the auth message');

    expect(socket.sent.single, {'type': 'auth', 'token': 'ed_abc'});
    expect(opened.single.toString(), 'ws://home.test:4540/encore/live');
    expect(live.isConnected, isFalse,
        reason: 'not before the server says hello');

    socket.push({'type': 'hello', 'cursor': '12'});
    await until(() => live.isConnected, what: 'hello');
    socket.push({'type': 'ping'});
    socket.push({'type': 'library.changed', 'cursor': '13'});
    await until(() => events.contains('library.changed'));

    expect(events, ['hello', 'library.changed'],
        reason: 'pings only keep the connection alive');
    expect(states, [true]);
  });

  test(
      'a dropped connection is reopened with a growing pause that starts over '
      'after a connection that worked', () async {
    final first = _Socket();
    final second = _Socket();
    final third = _Socket();
    final fourth = _Socket();
    offered.addAll([first, second, third, fourth]);
    live.start();

    // 1 and 2 close without ever saying hello: the pause grows.
    await until(() => opened.length == 1);
    first.serverCloses();
    await until(() => opened.length == 2);
    second.serverCloses();
    await until(() => opened.length == 3);
    expect(waits, hasLength(2));
    expect(waits[0].inMilliseconds, inInclusiveRange(600, 1000));
    expect(waits[1].inMilliseconds, inInclusiveRange(1200, 2000));

    // 3 works, then closes: the next pause is the short one again.
    third.push({'type': 'hello'});
    await until(() => live.isConnected);
    third.serverCloses();
    await until(() => opened.length == 4);
    expect(waits, hasLength(3));
    expect(waits[2].inMilliseconds, inInclusiveRange(600, 1000));
    expect(live.isConnected, isFalse);
  });

  test('the pause never grows past 30 seconds', () async {
    live.start();
    await until(() => waits.length >= 8, what: 'eight failed attempts');
    expect(waits.map((w) => w.inMilliseconds).reduce((a, b) => a > b ? a : b),
        lessThanOrEqualTo(30000));
    expect(waits.last.inMilliseconds, inInclusiveRange(18000, 30000));
  });

  test(
      'a refused device token is reported with its reason, and asked for again',
      () async {
    final socket = _Socket();
    offered.add(socket);
    live.start();
    await until(() => opened.length == 1);

    socket.serverCloses(4401, 'device-revoked');
    await until(() => refused == 1, what: 'the refusal to be reported');
    expect(refusedReason, 'device-revoked');
    await until(() => tokenAsked >= 2, what: 'the token to be asked for again');
    expect(token, 'ed_abc',
        reason: 'the channel itself forgets nothing: the owner decides');
  });

  test('a message is sent only while the channel is open', () async {
    final socket = _Socket();
    offered.add(socket);
    expect(live.send({'type': 'jam.clock', 't0': 1}), isFalse);
    live.start();
    await until(() => socket.sent.isNotEmpty);
    expect(live.send({'type': 'jam.clock', 't0': 2}), isFalse,
        reason: 'not before the server says hello');
    socket.push({'type': 'hello'});
    await until(() => live.isConnected);
    expect(live.send({'type': 'jam.clock', 't0': 3}), isTrue);
    expect(socket.sent.last, {'type': 'jam.clock', 't0': 3});
    socket.serverCloses();
    await until(() => !live.isConnected);
    expect(live.send({'type': 'jam.clock', 't0': 4}), isFalse);
  });

  test('closed for sending too much, it waits long before coming back',
      () async {
    final socket = _Socket();
    offered.add(socket);
    live.start();
    await until(() => opened.length == 1);
    socket.push({'type': 'hello'});
    await until(() => live.isConnected);
    socket.serverCloses(4429);
    await until(() => waits.isNotEmpty);
    expect(waits.first.inSeconds, greaterThanOrEqualTo(72));
    expect(refused, 0, reason: 'the sign-in is good');
  });

  test('with no device sign-in no connection is opened', () async {
    token = null;
    live.start();
    await until(() => tokenAsked >= 2, what: 'a retry');

    expect(opened, isEmpty);
  });

  test('a connection that goes silent is dropped and opened again', () async {
    final first = _Socket();
    final second = _Socket();
    offered.addAll([first, second]);
    live.start();
    await until(() => opened.length == 1);
    first.push({'type': 'hello'});
    await until(() => live.isConnected);

    // The silence timer that was set after the last message.
    final silence =
        timers.lastWhere((t) => !t.cancelled && t.delay == live.silenceLimit);
    silence.fire();

    await until(() => first.closed, what: 'the silent socket to be closed');
    await until(() => opened.length == 2, what: 'a new connection');
    expect(live.isConnected, isFalse);
  });

  test('stop closes the connection and nothing is opened afterwards', () async {
    final socket = _Socket();
    offered.add(socket);
    live.start();
    await until(() => opened.length == 1);
    socket.push({'type': 'hello'});
    await until(() => live.isConnected);

    await live.stop();
    expect(socket.closed, isTrue);
    expect(live.isConnected, isFalse);

    await Future<void>.delayed(const Duration(milliseconds: 30));
    expect(opened, hasLength(1));
  });

  group('trying again at once (B-158)', () {
    /// A channel whose waits end only when the test ends them.
    late List<Completer<void>> sleeps;
    late EncoreLive stuck;

    setUp(() {
      sleeps = [];
      stuck = EncoreLive(
        baseUrl: () => Uri.parse('http://home.test:4540'),
        deviceToken: () async => 'ed_abc',
        tokenRefused: (reason, sent) async {},
        open: (uri) async {
          opened.add(uri);
          if (offered.isEmpty) throw const SocketException('no server');
          return offered.removeAt(0);
        },
        sleep: (d) {
          waits.add(d);
          final wait = Completer<void>();
          sleeps.add(wait);
          return wait.future;
        },
        timerFactory: (d, cb) => _Manual(d, cb),
      );
    });

    tearDown(() => stuck.dispose());

    test(
        'a hurried channel does not sit out its wait, and the waits begin again at the shortest',
        () async {
      stuck.start();
      await until(() => waits.length == 1);
      sleeps[0].complete();
      await until(() => waits.length == 2);
      expect(waits[1].inMilliseconds, inInclusiveRange(1200, 2000));

      stuck.hurry();
      await until(() => waits.length == 3, what: 'an attempt without waiting');
      expect(opened, hasLength(3));
      expect(waits[2].inMilliseconds, inInclusiveRange(600, 1000));

      final socket = _Socket();
      offered.add(socket);
      stuck.hurry();
      await until(() => opened.length == 4);
      socket.push({'type': 'hello'});
      await until(() => stuck.isConnected);
      stuck.hurry();
      await Future<void>.delayed(const Duration(milliseconds: 30));
      expect(opened, hasLength(4), reason: 'nothing to hurry while it is open');
      expect(socket.closed, isFalse);
    });

    test('a change of network makes a channel that seems open again at once',
        () async {
      final first = _Socket();
      final second = _Socket();
      offered.add(first);
      stuck.start();
      await until(() => opened.length == 1);
      first.push({'type': 'hello'});
      await until(() => stuck.isConnected);

      offered.add(second);
      stuck.networkChanged();

      await until(() => opened.length == 2,
          what: 'a new connection, with no wait');
      expect(first.closed, isTrue);
    });

    test('the wait after being closed for sending too much is not cut short',
        () async {
      final socket = _Socket();
      offered.add(socket);
      stuck.start();
      await until(() => opened.length == 1);
      socket.push({'type': 'hello'});
      await until(() => stuck.isConnected);
      socket.serverCloses(4429);
      await until(() => waits.length == 1);

      stuck.hurry();
      stuck.networkChanged();
      await Future<void>.delayed(const Duration(milliseconds: 30));
      expect(opened, hasLength(1));

      sleeps[0].complete();
      await until(() => opened.length == 2);
    });
  });

  group('the device sign-in', () {
    late FakeEncoreServer server;
    late InMemoryCredentialStore store;
    late EncoreApi api;
    late EncoreDevice device;

    setUp(() {
      server = FakeEncoreServer();
      store = InMemoryCredentialStore();
      api = EncoreApi(
        dio: Dio()..httpClientAdapter = server.adapter,
        baseUrl: () => Uri.parse('http://home.test:4540'),
        auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      );
      device = EncoreDevice(
          api: api,
          store: store,
          serverId: 7,
          username: 'tester',
          password: 'pw');
    });

    test('signs in once, keeps the token, and tells the api which device it is',
        () async {
      expect(await device.token(), 'ed_fake1');
      expect(api.deviceId, 'dv_1');

      // A second start of the app: the saved token is used, no new device is made.
      api.deviceId = null;
      expect(await device.token(), 'ed_fake1');
      expect(server.logins, 1);
      expect(api.deviceId, 'dv_1');
    });

    test('two asks at once make one device, not two', () async {
      final answers = await Future.wait([device.token(), device.token()]);

      expect(answers, ['ed_fake1', 'ed_fake1']);
      expect(server.logins, 1,
          reason: 'the live channel and a Jam may ask together; a second '
              'device would stay in the person\'s list for ever');
    });

    test(
        'restoring reads the saved device id and asks the server nothing (B-144)',
        () async {
      await device.restore();
      expect(api.deviceId, isNull, reason: 'never signed in');
      await device.token();
      api.deviceId = null;

      await device.restore();

      expect(api.deviceId, 'dv_1');
      expect(server.logins, 1);
    });

    test('signs in under the name this phone is called (B-143)', () async {
      TestWidgetsFlutterBinding.ensureInitialized();
      const channel = MethodChannel('app.encore/device');
      final messenger =
          TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger;
      messenger.setMockMethodCallHandler(
          channel, (call) async => "  Nina's tablet ");
      addTearDown(() => messenger.setMockMethodCallHandler(channel, null));

      await device.token();

      final login = server.adapter.requests
          .lastWhere((r) => r.uri.path.endsWith('/auth/login'));
      expect((jsonDecode(login.body) as Map)['deviceName'], "Nina's tablet");
    });

    test(
        "where nothing can say the phone's name it signs in as an Android phone",
        () async {
      await device.token();

      final login = server.adapter.requests
          .lastWhere((r) => r.uri.path.endsWith('/auth/login'));
      expect((jsonDecode(login.body) as Map)['deviceName'], 'Android phone');
    });

    test('forgetting the token makes the next one a new sign-in', () async {
      await device.token();
      await device.forget();

      expect(api.deviceId, isNull);
      expect(await device.token(), 'ed_fake2');
      expect(server.logins, 2);
    });

    test(
        'a late refusal of an earlier key leaves the key that replaced it, so no further device is made',
        () async {
      final first = await device.token();
      await device.forget(refused: first);
      final second = await device.token();

      await device.forget(refused: first);

      expect(await device.token(), second);
      expect(server.logins, 2);
      expect(await store.readSecret('encore.device.7'), contains(second));
    });

    test('a refusal that arrives while a new key is being saved leaves it',
        () async {
      final slow = _SlowStore();
      final phone = EncoreDevice(
          api: api,
          store: slow,
          serverId: 7,
          username: 'tester',
          password: 'pw');
      final written = slow.holdNextWrite();
      final making = phone.token();
      await written; // the key is in the store, the sign-in has not finished

      await phone.forget(refused: 'ed_earlier');
      slow.release();

      expect(await making, 'ed_fake1');
      expect(await slow.readSecret('encore.device.7'), contains('ed_fake1'),
          reason: 'or the next app start would make one more device');
    });

    test('a server that refuses the sign-in gives no token and keeps nothing',
        () async {
      server.failLogin = true;

      expect(await device.token(), isNull);
      expect(await store.readSecret('encore.device.7'), isNull);
    });

    test(
        'DV-2: signing out ends the device of this phone on the server and deletes the saved sign-in',
        () async {
      await device.token();

      expect(await device.signOut(), isTrue);

      expect(server.logouts, ['dv_1'],
          reason: 'the server is told which device, by its header');
      expect(await store.readSecret('encore.device.7'), isNull);
      expect(api.deviceId, isNull);
    });

    test(
        'DV-2: signing out with no connection still forgets the sign-in, and says the server was not told',
        () async {
      await device.token();
      server.online = false;

      expect(await device.signOut(), isFalse);

      expect(await store.readSecret('encore.device.7'), isNull);
      expect(server.logouts, isEmpty);
    });

    test('DV-2: a phone that never signed in as a device has nothing to end',
        () async {
      expect(await device.signOut(), isFalse);

      expect(server.logouts, isEmpty);
      expect(await store.readSecret('encore.device.7'), isNull);
    });

    test(
        'CN-24: a password the server refused is not tried again for a while (twenty wrong tries lock the account)',
        () async {
      var now = DateTime.utc(2026, 10, 24, 6);
      device = EncoreDevice(
          api: api,
          store: store,
          serverId: 7,
          username: 'tester',
          password: 'old',
          now: () => now);
      server.failLogin = true;

      expect(await device.token(), isNull);
      for (var i = 0; i < 5; i++) {
        now = now.add(const Duration(minutes: 1));
        expect(await device.token(), isNull);
      }
      expect(server.logins, 1,
          reason: 'the live channel asks again and again; the server is not');

      now = now.add(EncoreDevice.retryRefusedAfter);
      server.failLogin = false;
      expect(await device.token(), 'ed_fake2',
          reason:
              'after a while it is tried again, in case the server was only busy');
    });

    test('the token lives in the secure store, not anywhere else', () async {
      await device.token();

      final saved = jsonDecode((await store.readSecret('encore.device.7'))!)
          as Map<String, dynamic>;
      expect(saved['token'], 'ed_fake1');
      expect(saved['id'], 'dv_1');
    });
  });
}
