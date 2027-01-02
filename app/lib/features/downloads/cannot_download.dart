import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/repos/downloads_repository.dart';
import '../../design/tokens.dart';
import '../../domain/download_line.dart' show cannotCodeOf;
import 'download_providers.dart';
import 'keep_providers.dart';

/// The songs the server cannot get, listed in Downloaded by why (REQ-DLD-03, 04). Showing the list asks the server for nothing: it is made of
/// what the downloads' own conversation already answered (the playlists, Liked Songs and releases) and of the phone's rows (a song downloaded on
/// its own). There is no Retry here: asking again changes nothing for any of them.

enum CannotReason { ageCheck, removed, notFound, other }

CannotReason _reasonOf(String code) => switch (code) {
      'age_restricted' => CannotReason.ageCheck,
      'removed' => CannotReason.removed,
      'not_found' => CannotReason.notFound,
      _ => CannotReason.other,
    };

/// The heading and the sentence of each group: why, and what the person can do. [host]: the person runs the server.
({String title, String sentence}) cannotWords(CannotReason reason,
    {required bool host}) {
  final add = host
      ? 'You can add the file to your server\'s music folder.'
      : 'Ask the Host to add the file.';
  return switch (reason) {
    CannotReason.ageCheck => (
        title: 'Needs an age check',
        sentence:
            'YouTube asks for an age check, and this server has no YouTube sign-in. $add',
      ),
    CannotReason.removed => (
        title: 'Removed from YouTube',
        sentence:
            'The upload is gone, and no other copy was found. There is nothing to do.',
      ),
    CannotReason.notFound => (
        title: 'Not found',
        sentence: 'Nothing on YouTube matched well enough. $add',
      ),
    CannotReason.other => (
        title: 'Other reasons',
        sentence: 'Your server cannot keep these songs.',
      ),
  };
}

@immutable
class CannotSong {
  const CannotSong({
    required this.ref,
    required this.title,
    required this.artist,
    required this.reason,
    this.detail,
    this.places = const [],
  });

  final String ref;
  final String title;
  final String artist;
  final CannotReason reason;

  /// The server's own sentence, shown for [CannotReason.other] alone.
  final String? detail;

  /// The playlists, Liked Songs and releases that hold it.
  final List<String> places;
}

typedef CannotList = ({List<CannotSong> songs, bool host, bool more});

final _looseCannotProvider =
    StreamProvider.autoDispose<List<FailedSong>>((ref) {
  final repo = ref.watch(downloadsRepositoryProvider);
  if (repo == null) return Stream.value(const []);
  return repo.watchCannotSongs();
});

/// Keyed by the song ids joined with new lines (a family key is compared by value).
final _placesProvider = StreamProvider.autoDispose
    .family<Map<String, List<String>>, String>((ref, ids) {
  final repo = ref.watch(downloadsRepositoryProvider);
  if (repo == null || ids.isEmpty) return Stream.value(const {});
  return repo.watchSongPlaces(ids.split('\n'));
});

/// Every song the server cannot get, once, however many downloads hold it.
final cannotDownloadProvider = Provider.autoDispose<CannotList>((ref) {
  final wanted = ref.watch(keepGroupsProvider).toSet();
  final groups = ref.watch(keepProvider.select((s) => s.groups));
  final releases = ref.watch(phoneReleasesProvider).value ?? const {};
  final loose = ref.watch(_looseCannotProvider).value ?? const [];

  final songs = <String, CannotSong>{};
  final releaseTitles = <String, List<String>>{};
  var host = false;
  // A download that names only part of what failed: the list says it is not the whole of it.
  var more = false;
  for (final group in groups.values) {
    if (!wanted.contains(group.key)) continue;
    if (group.failed > group.failures.length) more = true;
    for (final f in group.failures) {
      if (f.detail != null) host = true;
      // A server from before `cannot` says only that asking again will not help.
      final code = f.cannot ?? (f.retry ? null : 'other');
      if (code == null) continue;
      songs[f.ref] = CannotSong(
        ref: f.ref,
        title: f.title,
        artist: f.artist,
        reason: _reasonOf(code),
        detail: f.detail ?? f.reason,
      );
      if (group.kind == 'release') {
        (releaseTitles[f.ref] ??= []).add(releases[group.id]?.title ?? 'Album');
      }
    }
  }
  for (final s in loose) {
    final code = cannotCodeOf(s.error);
    if (code == null) continue;
    songs.putIfAbsent(
      s.ref,
      () => CannotSong(
        ref: s.ref,
        title: s.title,
        artist: s.artist,
        reason: _reasonOf(code),
      ),
    );
  }

  final ids = (songs.keys.toList()..sort()).join('\n');
  final places = ref.watch(_placesProvider(ids)).value ?? const {};
  return (
    songs: [
      for (final s in songs.values)
        CannotSong(
          ref: s.ref,
          title: s.title,
          artist: s.artist,
          reason: s.reason,
          detail: s.detail,
          places: [...?places[s.ref], ...?releaseTitles[s.ref]],
        )
    ],
    host: host,
    more: more,
  );
});

/// The group in Downloaded: closed it is one line with the count, open it has a part for each reason. Nothing when there is no such song.
class CannotDownloadSection extends ConsumerWidget {
  const CannotDownloadSection({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final list = ref.watch(cannotDownloadProvider);
    if (list.songs.isEmpty) return const SizedBox.shrink();
    final c = context.colors;
    final small =
        Theme.of(context).textTheme.bodySmall?.copyWith(color: c.onBgMuted);
    return ExpansionTile(
      leading: const Icon(Icons.info_outline_rounded),
      title: Text('Cannot be downloaded • ${list.songs.length}'),
      expandedCrossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        for (final reason in CannotReason.values)
          if (list.songs.any((s) => s.reason == reason)) ...[
            Padding(
              padding: const EdgeInsets.fromLTRB(
                  Space.gutter, Space.md, Space.gutter, 0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(cannotWords(reason, host: list.host).title,
                      style: Theme.of(context).textTheme.titleSmall),
                  Text(cannotWords(reason, host: list.host).sentence,
                      style: small),
                ],
              ),
            ),
            for (final s in list.songs.where((s) => s.reason == reason))
              ListTile(
                title:
                    Text(s.title, maxLines: 1, overflow: TextOverflow.ellipsis),
                subtitle: Text([
                  s.artist,
                  if (s.places.isNotEmpty) 'in ${s.places.join(', ')}',
                  if (reason == CannotReason.other && s.detail != null)
                    s.detail!,
                ].where((t) => t.isNotEmpty).join(' • ')),
              ),
          ],
        if (list.more)
          Padding(
            padding: const EdgeInsets.all(Space.gutter),
            child: Text('Some downloads have more songs than are named here.',
                style: small),
          ),
      ],
    );
  }
}
