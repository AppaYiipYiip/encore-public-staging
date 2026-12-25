import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers.dart';
import 'cover_art.dart';

/// The round picture of an artist the library has, the same on its page and in search. The catalogue's photo comes first: the music
/// server's own can be a made-up one, or a namesake's. Offline, or when the photo cannot be loaded, the library's picture shows; with
/// none, the cover of one of the artist's songs; then the initial.
class LibraryArtistArt extends ConsumerWidget {
  const LibraryArtistArt({
    super.key,
    required this.artistId,
    required this.name,
    this.coverArtId,
    this.photoUrl,
  });

  final String? artistId;
  final String name;

  /// The library's own picture.
  final String? coverArtId;

  /// The catalogue's photo, when it has settled which artist this is.
  final String? photoUrl;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final songCover = ref.watch(artistCoverFallbacksProvider).value?[artistId];
    return CoverArt(
      coverArtId: coverArtId,
      imageUrl: photoUrl,
      preferImageUrl: true,
      fallbackCoverId: songCover,
      circular: true,
      fallbackLabel: name,
    );
  }
}
