import 'dart:convert';

import 'package:drift/drift.dart';

import '../db/app_database.dart';
import 'encore_mutations.dart' show EncoreOutboxKind;

/// The playlist edits of an Encore server that are still waiting in the outbox (P2-28, AUDIT B-61): what a pull must not write the server's older
/// value over (docs/34, section 1, rule 5). Parked (failed) edits are not included, as for likes: once an edit was turned down, the server's
/// truth should show.
class PendingPlaylistEdits {
  const PendingPlaylistEdits({
    this.renamed = const {},
    this.described = const {},
    this.deleted = const {},
    this.removedEntries = const {},
    this.reordered = const {},
  });

  /// Playlists with a rename waiting (the person's name is on the screen and not sent yet). Only the edits whose payload carries a name:
  /// an edit that changed only the description changes nothing about the name, so another device's newer name still arrives.
  final Set<String> renamed;

  /// Playlists with a description edit waiting (the person's text is on the screen and not sent yet). Only the edits whose payload carries
  /// a comment: an older waiting rename changes nothing about the description, so another device's description still arrives.
  final Set<String> described;

  /// Playlists with a delete waiting (the playlist is gone from the screen, the server still has it).
  final Set<String> deleted;

  /// Entry ids (`pe_...`) with a removal waiting. Exact, by the entry's own id: never matched by song.
  final Set<String> removedEntries;

  /// Entry ids named by a new order that is still waiting.
  final Set<String> reordered;

  bool get isEmpty =>
      renamed.isEmpty &&
      described.isEmpty &&
      deleted.isEmpty &&
      removedEntries.isEmpty &&
      reordered.isEmpty;
}

Future<PendingPlaylistEdits> pendingPlaylistEdits(
    AppDatabase db, int serverId) async {
  final rows = await (db.select(db.outbox)
        ..where((o) =>
            o.serverId.equals(serverId) &
            o.status.equals('pending') &
            o.kind.isIn(const [
              EncoreOutboxKind.playlistRename,
              EncoreOutboxKind.playlistDelete,
              EncoreOutboxKind.playlistRemove,
              EncoreOutboxKind.playlistOrder,
            ])))
      .get();
  final renamed = <String>{};
  final described = <String>{};
  final deleted = <String>{};
  final removed = <String>{};
  final reordered = <String>{};
  for (final row in rows) {
    final Object? payload;
    try {
      payload = jsonDecode(row.payloadJson);
    } on FormatException {
      continue; // damaged: parked when its turn comes (B3), protects nothing
    }
    if (payload is! Map) continue;
    switch (row.kind) {
      case EncoreOutboxKind.playlistRename:
        final id = payload['playlistId'];
        if (id is String) {
          // Each field is protected on its own: the keys the edit carries.
          if (payload.containsKey('name')) renamed.add(id);
          if (payload.containsKey('comment')) described.add(id);
        }
      case EncoreOutboxKind.playlistDelete:
        final id = payload['id'];
        if (id is String) deleted.add(id);
      case EncoreOutboxKind.playlistRemove:
        final ids = payload['entryIds'];
        if (ids is List) removed.addAll(ids.map((e) => e.toString()));
      case EncoreOutboxKind.playlistOrder:
        final ids = payload['entryIds'];
        if (ids is List) reordered.addAll(ids.map((e) => e.toString()));
    }
  }
  return PendingPlaylistEdits(
      renamed: renamed,
      described: described,
      deleted: deleted,
      removedEntries: removed,
      reordered: reordered);
}
