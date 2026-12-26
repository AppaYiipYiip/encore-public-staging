import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../design/tokens.dart';
import '../providers.dart';
import 'cover_art.dart';

/// The round picture of an artist the library has, the same on its page, in search and in the Library list.
///
/// The photo the server settled for the artist is shown like a cover (same cache, same sizes). An artist it settled as having
/// none shows the library's own picture, else the cover of one of their songs, else the initial. For one it has not settled (or
/// an older server) the catalogue's photo comes first, as the page finds it ([photoUrl]), with the same fallbacks.
///
/// While it is not known which of these it is, the library's own picture stands there, and with none the circle stays blank:
/// an initial that a photo then replaces says something that is not so.
class LibraryArtistArt extends ConsumerWidget {
  const LibraryArtistArt({
    super.key,
    required this.artistId,
    required this.name,
    this.coverArtId,
    this.photoUrl,
    this.photoPending = false,
  });

  final String? artistId;
  final String name;

  /// The library's own picture.
  final String? coverArtId;

  /// The catalogue's photo, when it has settled which artist this is.
  final String? photoUrl;

  /// The catalogue is being asked for [photoUrl] right now.
  final bool photoPending;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final photos = ref.watch(artistPhotosProvider);
    final covers = ref.watch(artistCoverFallbacksProvider);
    final own = coverArtId;
    final waiting = own != null
        ? CoverArt(coverArtId: own, circular: true, fallbackLabel: name)
        : ClipOval(
            child: SizedBox.expand(
              child: ColoredBox(color: context.colors.surfaceHigh),
            ),
          );
    if (!photos.hasValue && !photos.hasError) return waiting;
    final settled = photos.value?.containsKey(artistId) ?? false;
    final photo = photos.value?[artistId];
    final songCover = covers.value?[artistId];
    if (photo != null) {
      return CoverArt(
        coverArtId: photo,
        fallbackCoverId: own ?? songCover,
        circular: true,
        fallbackLabel: name,
      );
    }
    if (!settled && photoPending) return waiting;
    final live = settled ? null : photoUrl;
    if (own == null && live == null && !covers.hasValue && !covers.hasError) {
      return waiting;
    }
    return CoverArt(
      coverArtId: own,
      imageUrl: live,
      preferImageUrl: true,
      fallbackCoverId: songCover,
      circular: true,
      fallbackLabel: name,
    );
  }
}
