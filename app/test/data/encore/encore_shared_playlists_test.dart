import 'dart:convert';

import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:drift/native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/encore/encore_mutations.dart';
import 'package:encore/data/encore/encore_writer.dart';
import 'package:encore/domain/invite_link.dart';
import 'package:flutter_test/flutter_test.dart';

/// Playlists two people add to (N-56), on the phone: what a member may change, that a new order made here is not undone by what the server
/// knew before it arrived, and that a link's code only ever goes to the person's own server.
void main() {
  late AppDatabase db;
  late EncoreWriter writer;
  late EncorePlaylistEditor editor;
  late int serverId;
  const list = 'pl_1';

  setUp(() async {
    db = AppDatabase(NativeDatabase.memory());
    serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'tester', endpointsJson: '[]', createdAtMs: 0));
    writer = EncoreWriter(db, serverId, ownerName: 'tester');
    editor =
        EncorePlaylistEditor(db: db, serverId: serverId, ownerName: 'tester');
  });

  tearDown(() => db.close());

  const shared = EncorePlaylist(
    id: list,
    name: 'Road trip',
    role: 'editor',
    ownerName: 'Nina',
    people: [
      EncorePlaylistPerson(id: 'pn_1', name: 'Nina', role: 'owner'),
      EncorePlaylistPerson(id: 'pn_2', name: 'Karim', role: 'editor'),
    ],
  );

  EncoreEntry entry(String id, double position, [String by = 'Nina']) =>
      EncoreEntry(
          id: id,
          playlist: list,
          ref: 'sr_$id',
          position: position,
          addedByName: by);

  Future<List<String?>> order() async => [
        for (final e in await (db.select(db.playlistEntries)
              ..orderBy([(e) => OrderingTerm.asc(e.position)]))
            .get())
          e.entryId,
      ];

  test(
      'a member keeps who made it and who added each song, changes the songs, and cannot rename it',
      () async {
    await writer.applyPlaylists(
        const [shared], [entry('a', 1), entry('b', 2, 'Karim')],
        nowMs: 1);

    final row = (await db.select(db.playlists).get()).single;
    expect((row.role, row.makerName), ('editor', 'Nina'));
    expect((jsonDecode(row.peopleJson!) as List), hasLength(2));
    expect([
      for (final e in await db.select(db.playlistEntries).get()) e.addedByName
    ], [
      'Nina',
      'Karim'
    ]);

    expect(await editor.rename(list, 'Mine now'), isFalse);
    expect(await editor.setDetails(list, comment: 'x'), isFalse);
    expect(await editor.removeAt(list, 0), isTrue);
  });

  test(
      'a new order stays while it waits, whatever an older answer of the server says, and is sent as the ids in order',
      () async {
    final entries = [entry('a', 1), entry('b', 2), entry('c', 3)];
    await writer.applyPlaylists(const [shared], entries, nowMs: 1);

    expect(await editor.reorder(list, ['c', 'a', 'b']), isTrue);
    expect(await order(), ['c', 'a', 'b']);
    final queued = (await db.select(db.outbox).get()).single;
    expect(queued.kind, EncoreOutboxKind.playlistOrder);
    expect(
        (jsonDecode(queued.payloadJson) as Map)['entryIds'], ['c', 'a', 'b']);

    // The server has not heard of it yet; somebody else's song arrives with the old places.
    await writer.applyPlaylists(
        const [shared], [...entries, entry('d', 4, 'Karim')],
        nowMs: 2);
    expect(await order(), ['c', 'a', 'b', 'd']);

    // Delivered: the server's places are the truth again.
    await db.delete(db.outbox).go();
    await writer.applyPlaylists(
        const [shared], [entry('b', 1), entry('c', 2), entry('a', 3)],
        nowMs: 3);
    expect(await order(), ['b', 'c', 'a', 'd']);
  });

  test('being taken out removes the playlist from the phone', () async {
    await writer.applyPlaylists(const [shared], [entry('a', 1)], nowMs: 1);

    await writer.applyPlaylists(
        const [EncorePlaylist(id: list, name: '', deleted: true)], const [],
        nowMs: 2);

    expect((await db.select(db.playlists).get()).single.deletedAtMs, isNotNull);
    expect(await db.select(db.playlistEntries).get(), isEmpty);
  });

  test('a link is taken only for the server the phone is signed in to', () {
    const key = 'abcdefghijklmnopqrstuvwxyz';
    final link = findPlaylistLink(
        'Join me: https://music.example.net/encore/playlist/AAAA-BBBB-CCCC?id=$key')!;
    expect(link.code, 'AAAA-BBBB-CCCC');
    final here = [Uri.parse('https://music.example.net')];
    expect(link.isFor(knownKey: key, addresses: const []), isTrue);
    expect(link.isFor(knownKey: 'b' * 26, addresses: here), isFalse);
    expect(link.isFor(knownKey: null, addresses: here), isTrue);
    expect(
        link.isFor(
            knownKey: null,
            addresses: [Uri.parse('https://other.example.net')]),
        isFalse);
    expect(
        findInviteLink(
            'https://music.example.net/encore/playlist/AAAA-BBBB-CCCC?id=$key'),
        isNull);
  });
}
