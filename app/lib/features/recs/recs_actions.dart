import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_instant.dart';
import '../../data/encore/encore_models.dart';
import '../../data/encore/encore_writer.dart';
import '../../data/encore/recs_models.dart';
import '../../domain/blocked_artists.dart';
import '../common/track_menu.dart';
import '../instant/instant_play.dart';
import '../instant/tap_play.dart';
import '../providers.dart';
import 'recs_providers.dart';

const String kRecsNoServerLine = "Can't reach your server. Try again.";
const String kRecsNotSavedLine = "Your server didn't take that. Try again.";

/// The artist a song can be blocked by: none for a song the server has no artist for.
bool recsArtistKnown(String? artist) =>
    artist != null &&
    artist.isNotEmpty &&
    artist.toLowerCase() != 'unknown artist';

/// The two "say no" lines of a song's menu, each with Undo. [messenger] and [container] are taken before the menu closes.
List<MenuAction> recsMenuActions(
  ProviderContainer container,
  ScaffoldMessengerState messenger, {
  String? ref,
  required String title,
  required List<String> artists,
}) {
  final feedback = RecsFeedback(container);
  final known = [
    for (final a in artists)
      if (recsArtistKnown(a)) a,
  ];
  void say(String line, [String? undoId]) => messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(
      content: Text(line),
      persist: false,
      action: undoId == null
          ? null
          : SnackBarAction(
              label: 'Undo',
              onPressed: () async {
                if (!await feedback.undo(undoId)) say(kRecsNotSavedLine);
              }),
    ));
  final blocked = container.read(blockedArtistsProvider);
  return [
    if (ref != null || known.isNotEmpty)
      MenuAction(Icons.thumb_down_off_alt_rounded, 'Not interested', () async {
        final id = await feedback.notForMe(
            ref: ref, artist: known.firstOrNull, title: title);
        id == null
            ? say(kRecsNotSavedLine)
            : say("We won't suggest that song again", id);
      }),
    for (final artist in known)
      if (blocked[artistKey(artist)] case final held?)
        MenuAction(Icons.check_circle_outline_rounded, 'Unblock ${held.name}',
            () async {
          if (!await feedback.undo(held.id)) {
            say(kRecsNotSavedLine);
          } else {
            say('${held.name} is no longer blocked');
          }
        })
      else
        MenuAction(Icons.block_rounded,
            known.length > 1 ? 'Block $artist' : 'Block artist', () async {
          final id = await feedback.block(artist);
          id == null ? say(kRecsNotSavedLine) : say('$artist is blocked', id);
        }),
  ];
}

/// The library rows of [songs], in order: a song the server does not have yet gets its ref now, when it is about to be queued
/// (docs/17 "Made for you"), all in one question. `null` when the server could not be asked.
Future<List<TrackRow>?> recsRows(
    ProviderContainer container, List<RecSong> songs) async {
  final session = await container.read(sessionProvider.future);
  final api = session?.encoreApi;
  final repo = container.read(libraryRepositoryProvider);
  if (session == null || api == null || repo == null) return null;
  final wanted = [
    for (final s in songs)
      if (s.track case final t?)
        EncoreInstantBackend.describe(InstantPlayService.requestFor(t)),
  ];
  var made = const <EncoreRef>[];
  if (wanted.isNotEmpty) {
    final answer = await api.resolve(wanted);
    final refs = answer.valueOrNull;
    if (refs == null || refs.length != wanted.length) return null;
    made = refs;
  }
  var next = 0;
  final refs = [for (final s in songs) s.ref ?? made[next++]];
  final missing = <EncoreRef>[];
  for (final r in refs) {
    if (await repo.trackOnce(r.id) == null) missing.add(r);
  }
  await EncoreWriter(container.read(databaseProvider), session.server.id,
          ownerName: session.server.username)
      .upsertRefs(missing);
  return [
    for (final r in refs)
      if (await repo.trackOnce(r.id) case final row?) row,
  ];
}

/// A tap on a song of a shelf or a mix (or its Play and Shuffle): the list plays from there. The playback context is `recs:<id>`
/// (docs/17), so that the server can tell a song skipped out of its suggestions.
Future<void> playRecs(
  WidgetRef ref,
  List<RecSong> songs, {
  int startIndex = 0,
  required String sourceName,
  required String id,
  bool shuffle = false,
}) async {
  final container = ProviderScope.containerOf(ref.context);
  final messenger = ScaffoldMessenger.maybeOf(ref.context);
  final facade = container.read(playbackFacadeProvider);
  (String?, int?) playing() => (
        facade.snapshot.sourceId,
        facade.queue.items.isEmpty ? null : facade.queue.items.first.uid,
      );
  final before = playing();
  final rows = await recsRows(container, songs);
  if (!ref.context.mounted) return;
  // The person started something else while the server was asked: theirs stays.
  if (playing() != before && facade.snapshot.isPlaying) return;
  if (rows == null || rows.length != songs.length) {
    messenger
      ?..hideCurrentSnackBar()
      ..showSnackBar(const SnackBar(content: Text(kRecsNoServerLine)));
    return;
  }
  await playLibraryTracks(ref, rows,
      startIndex: startIndex,
      sourceName: sourceName,
      sourceId: 'recs:$id',
      shuffle: shuffle);
}

/// The menu of a suggested song: a song the server has gets the whole song menu; one it would have to get has the two "say no" lines.
Future<void> showRecMenu(WidgetRef ref, RecSong song) async {
  final context = ref.context;
  final container = ProviderScope.containerOf(context);
  final messenger = ScaffoldMessenger.of(context);
  if (song.ref != null) {
    final rows = await recsRows(container, [song]);
    final row = rows?.firstOrNull;
    if (row != null && context.mounted) {
      await showTrackMenu(context, row);
      return;
    }
  }
  if (!context.mounted) return;
  await showActionsMenu(
    context,
    recsMenuActions(container, messenger,
        ref: song.ref?.id, title: song.title, artists: [song.artist]),
    note: '${song.title} · ${song.artist}',
  );
}
