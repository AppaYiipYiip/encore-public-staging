import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/result.dart';
import '../../data/api/opensubsonic/json_read.dart';
import '../../data/catalogue/catalogue_models.dart';
import '../../data/catalogue/encore_catalogue_client.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_models.dart';
import '../../data/encore/encore_writer.dart';
import '../jam/jam_providers.dart' show jamControllerProvider;
import 'instant_controller.dart';

/// Song radio ("Start radio" in a song's menu): the song plays, then songs like it, for as long as the person lets it. The server picks them
/// (`GET recs/radio`, docs/17); the phone queues them a few ahead of the one playing, in the queue every other list uses.

/// The words of a radio that could not be had.
const String kNoRadioLine = "Your server couldn't make a radio from this song.";
const String kRadioUnreachableLine =
    "Can't reach your server. A radio needs it.";
const String kRadioBusyLine =
    "The music catalogue isn't answering just now. Try again in a little while.";
const String kRadioStoppedLine =
    "The radio stopped: your server couldn't get more songs.";

/// How many songs a radio keeps waiting behind the one playing.
const int kRadioLookahead = 5;

/// After this many songs in a row that could not be had, or pages in a row that brought nothing new, the radio gives up.
const int kRadioTries = 5;

String radioFailureLine(AppFailure failure) => switch (failure) {
      NetworkFailure() => kRadioUnreachableLine,
      ServerFailure(:final code)
          when code == 'source_busy' ||
              code == 'rate_limited' ||
              code == 'server_busy' =>
        kRadioBusyLine,
      _ => kNoRadioLine,
    };

/// One song of a radio: one the server already has ([ref]), or one it can get ([track]).
class RadioItem {
  const RadioItem.owned(EncoreRef this.ref) : track = null;
  const RadioItem.catalogue(CatalogueTrack this.track) : ref = null;

  final EncoreRef? ref;
  final CatalogueTrack? track;

  String get artist => ref?.artist ?? track!.artistName;
  String get title => ref?.title ?? track!.title;
}

class RadioPage {
  const RadioPage(this.items, {this.next});

  factory RadioPage.fromJson(Map<String, dynamic> json) {
    final items = <RadioItem>[];
    for (final row in readObjectList(json['items'])) {
      final owned = readMap(row['ref']);
      final other = readMap(row['track']);
      if (owned != null) {
        final ref = EncoreRef.fromJson(owned);
        if (ref.id.isNotEmpty) items.add(RadioItem.owned(ref));
      } else if (other != null) {
        final track = EncoreCatalogueClient.trackFrom(other);
        if (track != null) items.add(RadioItem.catalogue(track));
      }
    }
    return RadioPage(items, next: readInt(json['next']));
  }

  final List<RadioItem> items;

  /// The page after this one; null when the radios around this song's artist are all told.
  final int? next;
}

/// What a radio asks of the server and the phone's library.
abstract interface class RadioSource {
  Future<Result<RadioPage>> page(String seed, int page);

  /// The library row of a song the server has (made now if the phone has not heard of the song yet).
  Future<TrackRow?> row(EncoreRef ref);
}

final radioSourceProvider = FutureProvider<RadioSource?>((ref) async {
  final session = await ref.watch(sessionProvider.future);
  final api = session?.encoreApi;
  final repo = ref.watch(libraryRepositoryProvider);
  if (session == null || api == null || repo == null) return null;
  final writer = EncoreWriter(ref.watch(databaseProvider), session.server.id,
      ownerName: session.server.username);
  return ServerRadio(
    ask: (seed, page) => api.radio(seed, page: page),
    find: repo.trackOnce,
    add: (r) => writer.upsertRefs([r]),
  );
});

/// The radio through this server and this phone's library.
class ServerRadio implements RadioSource {
  ServerRadio({required this.ask, required this.find, required this.add});

  final Future<Result<Map<String, dynamic>>> Function(String seed, int page)
      ask;
  final Future<TrackRow?> Function(String id) find;
  final Future<void> Function(EncoreRef ref) add;

  @override
  Future<Result<RadioPage>> page(String seed, int page) async {
    final answer = await ask(seed, page);
    return switch (answer) {
      Ok(:final value) => Result.ok(RadioPage.fromJson(value)),
      Err(:final failure) => Result.err(failure),
    };
  }

  @override
  Future<TrackRow?> row(EncoreRef ref) async {
    final have = await find(ref.id);
    if (have != null) return have;
    await add(ref);
    return find(ref.id);
  }
}

/// Whether a song's menu offers "Start radio": only on an Encore server that lists the feature (an older server, or one that has it or the
/// catalogue switched off, does not), and not in a Jam (a Jam's queue is everybody's).
final radioOfferedProvider = Provider<bool>((ref) =>
    ref.watch(serverKindProvider) == ServerKind.encore &&
    (ref.watch(serverFeaturesProvider).value?.contains('radio') ?? false) &&
    !ref.watch(jamControllerProvider).inJam);

/// The tap on "Start radio". [messenger] is the screen's: the menu is gone by the time anything is to be said.
Future<void> startSongRadio(ProviderContainer container,
    ScaffoldMessengerState messenger, TrackRow seed) async {
  void say(String line) => messenger
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(line)));
  say('Starting radio…');
  final problem = await container
      .read(instantControllerProvider.notifier)
      .startRadio(seed, say: say);
  if (problem != null) {
    say(problem);
  } else {
    messenger.hideCurrentSnackBar();
  }
}
