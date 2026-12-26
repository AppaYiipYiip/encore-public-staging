import '../api/opensubsonic/json_read.dart';
import '../catalogue/catalogue_models.dart';
import '../catalogue/encore_catalogue_client.dart';
import 'encore_models.dart';

/// One song of a shelf or a mix: one the server already has ([ref]), or one it can get ([track]).
class RecSong {
  const RecSong.owned(EncoreRef this.ref) : track = null;
  const RecSong.catalogue(CatalogueTrack this.track) : ref = null;

  final EncoreRef? ref;
  final CatalogueTrack? track;

  String get title => ref?.title ?? track!.title;

  /// The main artist, or empty when the server does not know one.
  String get artist => ref?.artist ?? track!.artistName;

  AiReport? get ai => ref == null ? track!.ai : ref!.ai;

  /// The cover's address or id, whichever the server gave.
  String? get cover =>
      ref == null ? track!.coverUrl : ref!.coverUrl ?? ref!.file?.coverArt;

  static RecSong? fromJson(Map<String, dynamic> json) {
    final owned = readMap(json['ref']);
    if (owned != null) {
      final ref = EncoreRef.fromJson(owned);
      return ref.id.isEmpty ? null : RecSong.owned(ref);
    }
    final other = readMap(json['track']);
    final track = other == null ? null : EncoreCatalogueClient.trackFrom(other);
    return track == null ? null : RecSong.catalogue(track);
  }

  static List<RecSong> listFrom(Object? raw) => [
        for (final row in readObjectList(raw))
          if (fromJson(row) case final song?) song,
      ];
}

class RecMix {
  const RecMix(this.id, this.title, this.subtitle, this.songs);

  final String id;
  final String title;
  final String subtitle;
  final List<RecSong> songs;
}

/// One shelf of Home, in the order the server gave them.
class RecShelf {
  const RecShelf({
    required this.id,
    required this.title,
    this.mixes = const [],
    this.songs = const [],
    this.releases = const [],
  });

  final String id;
  final String title;
  final List<RecMix> mixes;
  final List<RecSong> songs;
  final List<CatalogueAlbum> releases;

  bool get isEmpty => mixes.isEmpty && songs.isEmpty && releases.isEmpty;

  /// `null` for a kind a newer server knows and this app does not.
  static RecShelf? fromJson(Map<String, dynamic> json) {
    final id = readString(json['id']) ?? '';
    final title = readString(json['title']) ?? '';
    final shelf = switch (readString(json['kind'])) {
      'mixes' => RecShelf(id: id, title: title, mixes: [
          for (final m in readObjectList(json['items']))
            RecMix(readString(m['id']) ?? '', readString(m['title']) ?? '',
                readString(m['subtitle']) ?? '', RecSong.listFrom(m['items'])),
        ]),
      'songs' =>
        RecShelf(id: id, title: title, songs: RecSong.listFrom(json['items'])),
      'releases' => RecShelf(id: id, title: title, releases: [
          for (final r in readObjectList(json['items']))
            if (readMap(r['album']) case final album?)
              if (EncoreCatalogueClient.albumFrom(album) case final release?)
                release,
        ]),
      _ => null,
    };
    return shelf == null || shelf.isEmpty ? null : shelf;
  }
}

/// The answer of `GET recs/home`.
class RecsHome {
  const RecsHome({
    this.state = 'ready',
    this.message = '',
    this.shelves = const [],
  });

  factory RecsHome.fromJson(Map<String, dynamic> json) => RecsHome(
        state: readString(json['state']) ?? 'ready',
        message: readString(json['message']) ?? '',
        shelves: [
          for (final s in readObjectList(json['shelves']))
            if (RecShelf.fromJson(s) case final shelf?) shelf,
        ],
      );

  /// `waiting` (not made yet), `new` (too little to go on) or `ready`.
  final String state;

  /// One plain sentence to show above the shelves, or empty.
  final String message;
  final List<RecShelf> shelves;

  RecMix? mix(String id) {
    for (final shelf in shelves) {
      for (final m in shelf.mixes) {
        if (m.id == id) return m;
      }
    }
    return null;
  }
}
