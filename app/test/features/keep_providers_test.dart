import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:encore/core/logger.dart';
import 'package:encore/data/db/app_database.dart' show PinRow;
import 'package:encore/data/encore/encore_api.dart';
import 'package:encore/data/encore/encore_live.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/repos/release_store.dart';
import 'package:encore/features/downloads/download_providers.dart'
    show phoneReleasesProvider, pinsProvider;
import 'package:encore/features/downloads/keep_providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';

import '../support/fake_encore_server.dart';

/// What a phone does about the server's side of its downloads (P2-22 parts 2 and 4): it says which downloads it watches, asks the server for the
/// songs it does not have yet, listens for the push, and says it all again after a reconnect.
class _Groups extends Notifier<List<KeepGroupKey>> {
  @override
  List<KeepGroupKey> build() => const [];

  void set(List<KeepGroupKey> groups) => state = groups;
}

final _groupsProvider =
    NotifierProvider<_Groups, List<KeepGroupKey>>(_Groups.new);

/// The downloads the person has stopped (N-39), changeable: Stop and Resume.
class _Stopped extends Notifier<Set<KeepGroupKey>> {
  @override
  Set<KeepGroupKey> build() => const {};

  void set(Set<KeepGroupKey> groups) => state = groups;
}

final _stoppedProvider =
    NotifierProvider<_Stopped, Set<KeepGroupKey>>(_Stopped.new);

/// The server this phone is on, changeable: the session of another server or a new sign-in.
class _Api extends Notifier<EncoreApi?> {
  @override
  EncoreApi? build() => null;

  void use(EncoreApi? api) => state = api;
}

final _apiProvider = NotifierProvider<_Api, EncoreApi?>(_Api.new);

/// Holds the answer of `PUT keep/watch` until the test lets it go: a slow server.
class _Gated implements HttpClientAdapter {
  _Gated(this.inner);

  final HttpClientAdapter inner;
  Completer<void>? hold;

  @override
  Future<ResponseBody> fetch(RequestOptions options,
      Stream<Uint8List>? requestStream, Future<void>? cancelFuture) async {
    if (hold != null && options.uri.path.endsWith('/keep/watch')) {
      await hold!.future;
    }
    return inner.fetch(options, requestStream, cancelFuture);
  }

  @override
  void close({bool force = false}) => inner.close(force: force);
}

void main() {
  late FakeEncoreServer server;
  late EncoreApi api;
  late StreamController<LiveEvent> events;
  late StreamController<bool> connection;

  const playlist = KeepGroupKey('playlist', 'pl_1');
  const liked = KeepGroupKey('liked', 'liked');

  Map<String, Object?> groupJson(String kind, String id,
          {int total = 10,
          int ready = 0,
          int keeping = 0,
          int queued = 0,
          int failed = 0,
          int retryable = 0}) =>
      {
        'kind': kind,
        'id': id,
        'total': total,
        'ready': ready,
        'keeping': keeping,
        'queued': queued,
        'failed': failed,
        'retryable': retryable,
        'failures': <Object?>[],
      };

  setUp(() {
    server = FakeEncoreServer();
    api = EncoreApi(
      dio: Dio()..httpClientAdapter = server.adapter,
      baseUrl: () => Uri.parse('http://home.test:4540'),
      auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
      deviceId: 'dv_phone',
    );
    events = StreamController<LiveEvent>.broadcast();
    connection = StreamController<bool>.broadcast();
    Log.clear();
  });

  tearDown(() async {
    await events.close();
    await connection.close();
  });

  List<Override> overrides({EncoreApi? withApi, bool noApi = false}) => [
        keepApiProvider.overrideWithValue(noApi ? null : (withApi ?? api)),
        keepEventsProvider.overrideWithValue(events.stream),
        keepConnectionProvider.overrideWithValue(connection.stream),
        keepGroupsProvider.overrideWith((ref) => ref.watch(_groupsProvider)),
        stoppedKeepGroupsProvider
            .overrideWith((ref) => ref.watch(_stoppedProvider)),
        keepDebounceProvider.overrideWithValue(Duration.zero),
      ];

  ProviderContainer start(List<KeepGroupKey> groups, {bool noApi = false}) {
    final c = ProviderContainer(overrides: overrides(noApi: noApi));
    addTearDown(c.dispose);
    c.read(_groupsProvider.notifier).set(groups);
    c.listen(keepProvider, (_, __) {}); // the screens keep it alive
    return c;
  }

  Future<void> until(bool Function() done) async {
    for (var i = 0; i < 300 && !done(); i++) {
      await Future<void>.delayed(const Duration(milliseconds: 5));
    }
  }

  group('watching', () {
    test('it says which downloads it watches and keeps the answer', () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      server.keepGroups['liked:liked'] = groupJson('liked', 'liked', ready: 10);

      final c = start([playlist, liked]);
      await until(() => c.read(keepProvider).answered);

      final state = c.read(keepProvider);
      expect(server.keepWatches, [
        ['playlist:pl_1', 'liked:liked']
      ]);
      expect(state.supported, isTrue);
      expect(state.of(playlist)?.queued, 6);
      expect(state.of(liked)?.serverHasAll, isTrue);
      expect(server.keepWatchDevices.single, 'dv_phone');
    });

    test('a server that keeps no songs is not asked about them', () async {
      server.hasKeep = false;

      final c = start([playlist]);
      await until(() => c.read(keepProvider).supported == false);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(c.read(keepProvider).supported, isFalse);
      expect(server.keepWatches, isEmpty);
      expect(server.keepAsks, isEmpty);
    });

    test('a phone that is not on an Encore server has nothing to watch',
        () async {
      final c = start([playlist], noApi: true);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(c.read(keepProvider).supported, isFalse);
      expect(server.keepWatches, isEmpty);
    });

    test('with nothing pinned it asks nothing', () async {
      final c = start(const []);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(server.keepWatches, isEmpty);
      expect(c.read(keepProvider).supported, isTrue);
    });

    test('what the server pushes is shown at once, without a request',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', queued: 10);
      final c = start([playlist]);
      await until(() => c.read(keepProvider).answered);
      // the one ask of this connection comes after the first answer: let it finish, so that the count below is of what follows the push
      await until(() => server.keepAsks.isNotEmpty);
      await Future<void>.delayed(const Duration(milliseconds: 40));
      final before = server.calls.values.fold<int>(0, (a, b) => a + b);

      events.add(LiveEvent('keep.progress', {
        'groups': [groupJson('playlist', 'pl_1', ready: 7, queued: 3)],
        'youtube': {'state': 'resting', 'resumesInSec': 600},
        'serverTime': 1,
      }));
      await until(() => c.read(keepProvider).of(playlist)?.ready == 7);

      expect(c.read(keepProvider).of(playlist)?.ready, 7);
      expect(c.read(keepProvider).youtube.resting, isTrue);
      expect(server.calls.values.fold<int>(0, (a, b) => a + b), before);
    });

    test('a new pin is watched, and a removed one is dropped', () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 10);
      server.keepGroups['liked:liked'] =
          groupJson('liked', 'liked', ready: 3, queued: 2);
      final c = start([playlist]);
      await until(() => c.read(keepProvider).answered);

      c.read(_groupsProvider.notifier).set([playlist, liked]);
      await until(() => c.read(keepProvider).of(liked) != null);
      expect(server.keepWatches.last, ['playlist:pl_1', 'liked:liked']);

      c.read(_groupsProvider.notifier).set([liked]);
      await until(() => c.read(keepProvider).of(playlist) == null);
      expect(c.read(keepProvider).of(liked), isNotNull);
    });

    test(
        'a download the server does not answer for is noted once, never silent',
        () async {
      server.keepGroups['liked:liked'] = groupJson('liked', 'liked', ready: 3);

      final c = start([playlist, liked]);
      await until(() => c.read(keepProvider).answered);

      expect(c.read(keepProvider).missing, {playlist});
      final warnings =
          Log.recent.where((r) => r.message.contains('pl_1')).length;
      expect(warnings, 1);

      c.read(_groupsProvider.notifier).set([liked, playlist]);
      await until(() => server.keepWatches.length >= 2);
      await Future<void>.delayed(const Duration(milliseconds: 20));
      expect(Log.recent.where((r) => r.message.contains('pl_1')).length, 1,
          reason: 'the same download is not reported again and again');
    });

    test('a watch that fails keeps what the phone knew and says it is old',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      final c = start([playlist]);
      await until(() => c.read(keepProvider).answered);

      server.online = false;
      connection.add(true);
      await until(() => c.read(keepProvider).stale);

      expect(c.read(keepProvider).stale, isTrue);
      expect(c.read(keepProvider).of(playlist)?.ready, 4,
          reason:
              'the numbers stay for the screens to decide (the phone\'s reason wins when it is away)');
    });
  });

  group('asking', () {
    test('what has songs still to come is asked for, once per connection',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      server.keepGroups['liked:liked'] = groupJson('liked', 'liked', ready: 10);

      final c = start([playlist, liked]);
      await until(() => server.keepAsks.isNotEmpty);

      expect(
          server.keepAsks,
          [
            ['playlist:pl_1']
          ],
          reason: 'a download the server has all of is not asked for');

      // the same connection: nothing more, however often it is looked at
      c.read(keepProvider.notifier).refresh();
      await until(() => server.keepWatches.length >= 2);
      await Future<void>.delayed(const Duration(milliseconds: 30));
      expect(server.keepWatches, hasLength(2));
      expect(server.keepAsks, hasLength(1));

      // a new connection says it all again, and asks again
      connection.add(false);
      connection.add(true);
      await until(() => server.keepAsks.length >= 2);
      expect(server.keepAsks.last, ['playlist:pl_1']);
      expect(server.keepWatches.length, greaterThanOrEqualTo(3),
          reason: 'and the watch is said again on every reconnect');
    });

    test(
        'a newly pinned download is asked at once, the rest are not asked again',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      server.keepGroups['liked:liked'] =
          groupJson('liked', 'liked', ready: 1, queued: 9);
      final c = start([playlist]);
      await until(() => server.keepAsks.isNotEmpty);

      c.read(_groupsProvider.notifier).set([playlist, liked]);
      await until(() => server.keepAsks.length >= 2);

      expect(server.keepAsks.last, ['liked:liked']);
    });

    test('a server that cannot be asked is still watched', () async {
      server.hasKeepAsk = false;
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);

      final c = start([playlist]);
      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 30));

      expect(server.keepAsks, isEmpty);
      expect(c.read(keepProvider).of(playlist)?.queued, 6);
    });

    test('a download whose rest can never come is not asked for', () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 7, failed: 3, retryable: 0);

      final c = start([playlist]);
      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 30));

      expect(server.keepAsks, isEmpty,
          reason:
              'YouTube does not have those songs: there is nothing to ask for');
    });

    test(
        'songs that failed but could be helped are left to the server to judge, once per connection',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 7, failed: 3, retryable: 3);

      start([playlist]);
      await until(() => server.keepAsks.isNotEmpty);
      await Future<void>.delayed(const Duration(milliseconds: 30));

      expect(server.keepAsks, hasLength(1),
          reason:
              'a song nobody fetched is asked for; one whose keep failed is not tried by the server, only by Retry');
    });
  });

  group('more than fifty downloads (Downloads 47, Player 99)', () {
    test(
        'every one is followed: each request names at most 50, and none is left out',
        () async {
      final many = [
        for (var i = 1; i <= 51; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in many) {
        server.keepGroups['${g.kind}:${g.id}'] =
            groupJson(g.kind, g.id, queued: 1);
      }

      final c = start(many);
      await until(
          () => server.keepAsks.expand((a) => a).toSet().length == many.length);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      final named = {for (final g in many) '$g'};
      expect(
          [
            ...server.keepWatches,
            ...server.keepProgresses,
          ].expand((w) => w).toSet(),
          named,
          reason: 'every download is read, in parts of 50');
      expect(server.keepAsks.expand((a) => a).toSet(), named,
          reason: 'every download is asked for, in parts of 50');
      for (final call in [
        ...server.keepWatches,
        ...server.keepProgresses,
        ...server.keepAsks,
      ]) {
        expect(call.length, lessThanOrEqualTo(50),
            reason: 'the server takes at most 50 downloads in one request');
      }
      expect({for (final k in c.read(keepProvider).groups.keys) '$k'}, named,
          reason: 'every download has its server line');
    });

    test('exactly fifty is one request; a hundred and twenty are three parts',
        () async {
      final fifty = [
        for (var i = 1; i <= 50; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in fifty) {
        server.keepGroups['${g.kind}:${g.id}'] = groupJson(g.kind, g.id);
      }
      final c = start(fifty);
      await until(() => c.read(keepProvider).answered);
      expect(server.keepWatches, hasLength(1));
      expect(server.keepProgresses, isEmpty,
          reason: 'the watch holds all fifty: nothing is read again');
      expect(server.keepWatches.single, hasLength(50));

      final many = [
        for (var i = 1; i <= 120; i++) KeepGroupKey('liked', 'many_$i')
      ];
      for (final g in many) {
        server.keepGroups['${g.kind}:${g.id}'] =
            groupJson(g.kind, g.id, queued: 1);
      }
      final c2 = start(many);
      await until(
          () => server.keepAsks.expand((a) => a).toSet().length == many.length);
      final parts = [...server.keepWatches.skip(1), ...server.keepProgresses]
          .map((p) => p.length)
          .toList();
      expect(parts, [50, 50, 20],
          reason:
              'the watch takes the first fifty, the rest are read: 50 + 50 + 20 in all');
      expect(c2.read(keepProvider).answered, isTrue);
    });

    test('a stopped download past the fiftieth is watched but not asked',
        () async {
      final many = [
        for (var i = 1; i <= 51; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in many) {
        server.keepGroups['${g.kind}:${g.id}'] =
            groupJson(g.kind, g.id, queued: 1);
      }
      final c = start(many);
      // The LAST one (the one past the first part) is stopped.
      c.read(_stoppedProvider.notifier).set({many.last});
      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      final asked = server.keepAsks.expand((a) => a).toSet();
      expect(asked, isNot(contains('${many.last}')),
          reason: 'a stopped download asks nothing, also past the fiftieth');
      expect(asked.length, many.length - 1);
    });

    test(
        'a download past the fiftieth that the server does not answer for is noted once',
        () async {
      final many = [
        for (var i = 1; i <= 51; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in many.take(50)) {
        server.keepGroups['${g.kind}:${g.id}'] = groupJson(g.kind, g.id);
      }

      final c = start(many);
      await until(() => c.read(keepProvider).answered);

      expect(c.read(keepProvider).missing, {many.last});
      expect(Log.recent.where((r) => r.message.contains('pl_51')).length, 1);
    });

    test('a part that fails keeps what answered, and the next sync reads all',
        () async {
      final many = [
        for (var i = 1; i <= 51; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in many) {
        server.keepGroups['${g.kind}:${g.id}'] = groupJson(g.kind, g.id);
      }
      server.failProgress = true;

      final c = start(many);
      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(c.read(keepProvider).stale, isTrue,
          reason: 'the part past the watch could not be read');
      expect(c.read(keepProvider).groups, hasLength(50),
          reason: 'the first part answered, and is not thrown away');

      server.failProgress = false;
      c.read(keepProvider.notifier).refresh();
      await until(() => c.read(keepProvider).groups.length == 51);
      expect(c.read(keepProvider).stale, isFalse);
    });

    test(
        'a server without keep/progress is no more parts, not an error for ever',
        () async {
      server.hasKeepProgress = false;
      final many = [
        for (var i = 1; i <= 51; i++) KeepGroupKey('playlist', 'pl_$i')
      ];
      for (final g in many) {
        server.keepGroups['${g.kind}:${g.id}'] = groupJson(g.kind, g.id);
      }

      final c = start(many);
      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(c.read(keepProvider).stale, isFalse,
          reason: 'an older server is not an error');
      expect(c.read(keepProvider).groups, hasLength(50),
          reason: 'what the watch answered stands');
      expect(server.calls['POST keep/progress'], 1);

      c.read(keepProvider.notifier).refresh();
      await Future<void>.delayed(const Duration(milliseconds: 60));
      expect(server.calls['POST keep/progress'], 1,
          reason: 'asked once, then the phone knows there are no more parts');
    });
  });

  group('a download the person stopped (N-39)', () {
    test(
        "N-39: a stopped download is watched but not asked for, on this connection or the next; songs the server still has to get stay the server's",
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      final c = start([playlist]);
      c.read(_stoppedProvider.notifier).set({playlist});

      await until(() => c.read(keepProvider).answered);
      await Future<void>.delayed(const Duration(milliseconds: 40));
      expect(server.keepWatches, isNotEmpty,
          reason: "the line goes on telling the server half");
      expect(c.read(keepProvider).of(playlist)?.queued, 6);
      expect(server.keepAsks, isEmpty,
          reason: 'a stopped download asks nothing');

      connection.add(false);
      connection.add(true);
      await until(() => server.keepWatches.length >= 2);
      await Future<void>.delayed(const Duration(milliseconds: 40));
      expect(server.keepAsks, isEmpty, reason: 'not at a reconnection either');
    });

    test(
        "N-39: a download that was asked for before the Stop is not asked again while stopped, and Resume asks for it again at once",
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      final c = start([playlist]);
      await until(() => server.keepAsks.isNotEmpty);
      expect(server.keepAsks, hasLength(1));

      c.read(_stoppedProvider.notifier).set({playlist});
      c.read(keepProvider.notifier).refresh();
      await Future<void>.delayed(const Duration(milliseconds: 40));
      expect(server.keepAsks, hasLength(1),
          reason: 'stopped: no ask, however it is looked at');

      c.read(_stoppedProvider.notifier).set(const {});
      await until(() => server.keepAsks.length >= 2);
      expect(server.keepAsks, hasLength(2),
          reason: 'Resume sends keep/ask again, on the same connection');
      expect(server.keepAsks.last, ['playlist:pl_1']);
    });

    test(
        "N-39: only the stopped download is held back: the others are asked as before",
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      server.keepGroups['liked:liked'] =
          groupJson('liked', 'liked', ready: 1, queued: 9);
      final c = start([playlist, liked]);
      c.read(_stoppedProvider.notifier).set({playlist});

      await until(() => server.keepAsks.isNotEmpty);
      await Future<void>.delayed(const Duration(milliseconds: 30));

      expect(server.keepAsks, [
        ['liked:liked']
      ]);
    });
  });

  group('which downloads are stopped (N-39)', () {
    PinRow pin(String type, String id, {int? stoppedAt}) => PinRow(
        serverId: 1,
        targetType: type,
        targetId: id,
        quality: 'original',
        createdAtMs: 0,
        stoppedAtMs: stoppedAt);

    Future<Set<KeepGroupKey>> stoppedOf(List<PinRow> pins,
        {Map<String, PhoneRelease> releases = const {}}) async {
      final c = ProviderContainer(overrides: [
        pinsProvider.overrideWith((ref) => Stream.value(pins)),
        phoneReleasesProvider.overrideWith((ref) => Stream.value(releases)),
      ]);
      addTearDown(c.dispose);
      c.listen(pinsProvider, (_, __) {});
      c.listen(phoneReleasesProvider, (_, __) {});
      await Future<void>.delayed(const Duration(milliseconds: 5));
      return c.read(stoppedKeepGroupsProvider);
    }

    test(
        "N-39: a playlist or the liked songs is stopped when its pin is; one that is not, is not",
        () async {
      expect(
          await stoppedOf([
            pin('playlist', 'pl_1', stoppedAt: 5),
            pin('playlist', 'pl_2'),
            pin('liked', 'liked', stoppedAt: 7),
            pin('album', 'al_1', stoppedAt: 9),
          ]),
          {playlist, liked},
          reason:
              "an album is not kept by the server for the person: it is no group");
      expect(await stoppedOf([pin('playlist', 'pl_1')]), isEmpty);
    });

    test(
        "N-39: a release is stopped when ANY pinned song of it is held (the line offers Resume, so the phone sends no ask for it), and not when none is",
        () async {
      const release = PhoneRelease(
          refIds: ['sr_1', 'sr_2', 'sr_3'],
          download: true,
          title: 'In Rainbows');
      const group = KeepGroupKey('release', 'cat:1');
      expect(
          await stoppedOf([
            pin('track', 'sr_1', stoppedAt: 5),
            pin('track', 'sr_2', stoppedAt: 5),
          ], releases: {
            'cat:1': release
          }),
          {group},
          reason: 'sr_3 is not pinned yet: it waits with the rest');
      expect(
          await stoppedOf([
            pin('track', 'sr_1', stoppedAt: 5),
            pin('track', 'sr_2', stoppedAt: 5),
            pin('track', 'sr_3'),
          ], releases: {
            'cat:1': release
          }),
          {group},
          reason:
              'sr_3 was asked for on its own from the track menu and goes on; the other two still wait for Resume, and the line says Stopped');
      expect(
          await stoppedOf([
            pin('track', 'sr_1'),
            pin('track', 'sr_2'),
          ], releases: {
            'cat:1': release
          }),
          isEmpty);
      expect(await stoppedOf(const [], releases: {'cat:1': release}), isEmpty,
          reason: 'nothing pinned is nothing stopped');
    });
  });

  group('Retry', () {
    test('asks the server again for ONE download and shows its answer',
        () async {
      server.keepGroups['liked:liked'] = groupJson('liked', 'liked',
          total: 3, ready: 1, failed: 2, retryable: 2);
      final c = start([liked]);
      await until(() => c.read(keepProvider).answered);

      final retried = await c.read(keepProvider.notifier).retry(liked);

      expect(retried, 2);
      expect(server.keepRetries, ['liked:liked']);
    });

    test('a download that is gone says so and changes nothing', () async {
      final c = start([liked]);
      await until(() => c.read(keepProvider).answered);

      final retried = await c.read(keepProvider.notifier).retry(playlist);

      expect(retried, isNull);
    });
  });

  group('another server, a new sign-in', () {
    EncoreApi apiOn(FakeEncoreServer on, {HttpClientAdapter? adapter}) =>
        EncoreApi(
          dio: Dio()..httpClientAdapter = adapter ?? on.adapter,
          baseUrl: () => Uri.parse('http://other.test:4540'),
          auth: () => {'u': 'tester', 't': 'tok', 's': 'salt'},
          deviceId: 'dv_other',
        );

    ProviderContainer startOn(EncoreApi first) {
      final c = ProviderContainer(overrides: [
        keepApiProvider.overrideWith((ref) => ref.watch(_apiProvider)),
        keepEventsProvider.overrideWithValue(events.stream),
        keepConnectionProvider.overrideWithValue(connection.stream),
        keepGroupsProvider.overrideWith((ref) => ref.watch(_groupsProvider)),
        keepDebounceProvider.overrideWithValue(Duration.zero),
      ]);
      addTearDown(c.dispose);
      c.read(_apiProvider.notifier).use(first);
      c.read(_groupsProvider.notifier).set([playlist]);
      c.listen(keepProvider, (_, __) {});
      return c;
    }

    test(
        'everything is said again to the new server, nothing of the old one stays',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 1, queued: 9);
      final second = FakeEncoreServer();
      second.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      final c = startOn(api);
      await until(() => server.keepAsks.isNotEmpty);

      c.read(_apiProvider.notifier).use(apiOn(second));
      await until(() => second.keepAsks.isNotEmpty);

      expect(
          second.keepWatches,
          [
            ['playlist:pl_1']
          ],
          reason: 'the new server is told what is watched');
      expect(
          second.keepAsks,
          [
            ['playlist:pl_1']
          ],
          reason:
              'and asked, although the old server was asked for it on this connection');
      expect(c.read(keepProvider).of(playlist)?.ready, 4);
    });

    test(
        'a new server that keeps no songs is left alone and shows nothing of the old one',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 1, queued: 9);
      final plain = FakeEncoreServer()..hasKeep = false;
      final c = startOn(api);
      await until(() => c.read(keepProvider).answered);
      expect(c.read(keepProvider).supported, isTrue);

      c.read(_apiProvider.notifier).use(apiOn(plain));
      await until(() => !c.read(keepProvider).supported);
      await Future<void>.delayed(const Duration(milliseconds: 40));

      expect(c.read(keepProvider).supported, isFalse);
      expect(c.read(keepProvider).groups, isEmpty);
      expect(c.read(keepProvider).answered, isFalse);
      expect(plain.keepWatches, isEmpty);
      expect(plain.keepAsks, isEmpty);
    });

    test(
        'a slow answer of the old server that arrives after the switch is not written',
        () async {
      server.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 99, queued: 1);
      final gate = _Gated(server.adapter)..hold = Completer<void>();
      final second = FakeEncoreServer();
      second.keepGroups['playlist:pl_1'] =
          groupJson('playlist', 'pl_1', ready: 4, queued: 6);
      final c = startOn(apiOn(server, adapter: gate));
      await until(() => server.calls.containsKey('GET info'));
      await Future<void>.delayed(const Duration(
          milliseconds: 30)); // the old server's watch is now held

      c.read(_apiProvider.notifier).use(apiOn(second));
      await until(() => c.read(keepProvider).answered);
      expect(c.read(keepProvider).of(playlist)?.ready, 4);

      gate.hold!.complete(); // the old server answers at last
      await Future<void>.delayed(const Duration(milliseconds: 60));

      expect(c.read(keepProvider).of(playlist)?.ready, 4,
          reason: 'the late answer belongs to a session that is over');
      expect(server.keepAsks, isEmpty,
          reason: 'and the old session did not go on to ask its server either');
    });
  });
}
