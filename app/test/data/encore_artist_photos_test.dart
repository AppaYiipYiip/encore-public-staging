import 'package:drift/native.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/artist_photos.dart';
import 'package:encore/data/sync/sync_state_store.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  late AppDatabase db;
  late int serverId;
  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'Home', username: 'test', endpointsJson: '[]', createdAtMs: 0));
  });
  tearDown(() => db.close());

  ArtistPhotoStore store() => ArtistPhotoStore(SyncStateStore(db, serverId));

  Result<Map<String, dynamic>> page(
          List<Map<String, Object?>> items, int cursor,
          {bool more = false, bool reset = false}) =>
      Ok<Map<String, dynamic>>(
          {'items': items, 'cursor': cursor, 'more': more, 'reset': reset});

  Map<String, Object?> item(String id, String state, [String? photo]) =>
      {'artistId': id, 'state': state, 'photo': photo};

  test('every page is taken, kept over a restart and then only asked for news',
      () async {
    final asked = <int>[];
    final first = store();
    await first.load();
    final changed = await first.refresh((since) async {
      asked.add(since);
      return since == 0
          ? page([item('a', 'photo', 'ap_1')], 1, more: true)
          : page([item('b', 'none')], 2);
    });
    expect(changed, isTrue);
    expect(asked, [0, 1]);

    final again = store();
    await again.load();
    expect(again.photos, {'a': 'ap_1', 'b': null});
    expect(
        await again.refresh((since) async {
          expect(since, 2);
          return page([], 2);
        }),
        isFalse);
  });

  test('a request that fails keeps what the phone had', () async {
    final s = store();
    await s.refresh((_) async => page([item('a', 'photo', 'ap_1')], 1));
    expect(
        await s.refresh(
            (_) async => const Err(NetworkFailure('the server is away'))),
        isFalse);
    expect(s.photos, {'a': 'ap_1'});
  });

  test('an artist that is unsettled again is forgotten', () async {
    final s = store();
    await s.refresh((_) async => page([item('a', 'photo', 'ap_1')], 1));
    expect(
        await s.refresh((_) async => page([item('a', 'waiting')], 2)), isTrue);
    expect(s.photos, isEmpty);
  });

  test('a restored server starts the phone over', () async {
    final s = store();
    await s.refresh((_) async => page([item('a', 'photo', 'ap_1')], 9));
    await s.refresh((since) async => since == 9
        ? page([], 0, more: true, reset: true)
        : page([item('b', 'none')], 1));
    expect(s.photos, {'b': null});
  });
}
