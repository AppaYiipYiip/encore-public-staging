import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/navigation.dart';
import '../../data/encore/recs_models.dart';
import '../../design/tokens.dart';
import '../ai/ai_label.dart';
import '../common/cover_art.dart';
import '../common/widgets.dart';
import 'recs_actions.dart';

/// The cover of a suggestion: the server names its own by id, a catalogue's is an address.
Widget recsCover(String? cover, String label, {double radius = Radii.card}) {
  final address = cover != null && cover.startsWith('http');
  return CoverArt(
    coverArtId: address ? null : cover,
    imageUrl: address ? cover : null,
    fallbackLabel: label,
    radius: radius,
  );
}

/// The shelves of "Made for you" on Home, in the server's order.
List<Widget> recsShelves(BuildContext context, RecsHome home) => [
      if (home.message.isNotEmpty)
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(
                Space.gutter, Space.lg, Space.gutter, 0),
            child: Text(home.message, style: context.text.bodyMedium),
          ),
        ),
      for (final shelf in home.shelves) ...[
        SliverToBoxAdapter(child: SectionHeader(title: shelf.title)),
        SliverToBoxAdapter(child: _Shelf(shelf)),
      ],
    ];

class _Shelf extends ConsumerWidget {
  const _Shelf(this.shelf);

  final RecShelf shelf;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final count =
        shelf.mixes.length + shelf.releases.length + shelf.songs.length;
    return MediaShelf(
      itemCount: count,
      itemBuilder: (context, i) {
        if (shelf.mixes.isNotEmpty) {
          final mix = shelf.mixes[i];
          return _Card(
            cover: mix.songs.firstOrNull?.cover,
            title: mix.title,
            subtitle: mix.subtitle,
            onTap: () => Nav.recsMix(context, mix.id),
          );
        }
        if (shelf.releases.isNotEmpty) {
          final album = shelf.releases[i];
          return _Card(
            cover: album.coverUrl,
            title: album.title,
            subtitle: aiFirst(album.ai, [album.artistName]).join(' • '),
            onTap: () => Nav.catalogueAlbum(context, album),
          );
        }
        final song = shelf.songs[i];
        return _Card(
          cover: song.cover,
          title: song.title,
          subtitle: aiFirst(song.ai, [song.artist]).join(' • '),
          onTap: () => unawaited(playRecs(ref, shelf.songs,
              startIndex: i, sourceName: shelf.title, id: shelf.id)),
          onLongPress: () => unawaited(showRecMenu(ref, song)),
        );
      },
    );
  }
}

/// A [MediaCard] for a picture that may be an address.
class _Card extends StatelessWidget {
  const _Card({
    required this.cover,
    required this.title,
    required this.subtitle,
    required this.onTap,
    this.onLongPress,
  });

  final String? cover;
  final String title;
  final String subtitle;
  final VoidCallback onTap;
  final VoidCallback? onLongPress;

  @override
  Widget build(BuildContext context) {
    final address = cover != null && cover!.startsWith('http');
    return MediaCard(
      title: title,
      subtitle: subtitle,
      coverArtId: address ? null : cover,
      imageUrl: address ? cover : null,
      onTap: onTap,
      onLongPress: onLongPress,
    );
  }
}
