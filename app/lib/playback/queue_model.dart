import 'dart:math';

import 'package:flutter/foundation.dart';

import '../data/db/app_database.dart';
import '../domain/album_names.dart';

/// One entry of the play queue. [uid] distinguishes two occurrences of the
/// same track (a queue may contain a song twice).
@immutable
class QueueItem {
  const QueueItem({
    required this.uid,
    required this.id,
    required this.title,
    this.artist,
    this.album,
    this.albumId,
    this.artistId,
    this.catalogueArtistId,
    this.coverArt,
    this.durationSec,
    this.suffix,
    this.bitRate,
    this.size,
    this.rgTrackGain,
    this.rgAlbumGain,
    this.rgTrackPeak,
    this.rgAlbumPeak,
    this.starred = false,
    this.directUri,
    this.imageUrl,
    this.videoId,
    this.remoteRef = false,
    this.queued = false,
    this.aiJson,
  });

  /// A whole song streamed from the catalogue that is not in the library yet (D-64: there is no 30-second clip).
  factory QueueItem.streamed({
    required int uid,
    required String id,
    required String title,
    required Uri uri,
    String? artist,
    String? catalogueArtistId,
    String? album,
    String? imageUrl,
    int? durationSec,
    String? videoId,
  }) =>
      QueueItem(
        uid: uid,
        id: id,
        title: title,
        artist: artist,
        catalogueArtistId: catalogueArtistId,
        album: album,
        durationSec: durationSec,
        directUri: uri,
        imageUrl: imageUrl,
        videoId: videoId,
      );

  factory QueueItem.fromTrack(TrackRow t,
          {required int uid, bool queued = false}) =>
      QueueItem(
        uid: uid,
        queued: queued,
        id: t.id,
        title: t.title,
        artist: t.artist,
        album: realAlbumName(t.album),
        albumId: t.albumId,
        artistId: t.artistId,
        coverArt: t.coverArt,
        durationSec: t.durationSec,
        suffix: t.suffix,
        bitRate: t.bitRate,
        size: t.size,
        rgTrackGain: t.rgTrackGain,
        rgAlbumGain: t.rgAlbumGain,
        rgTrackPeak: t.rgTrackPeak,
        rgAlbumPeak: t.rgAlbumPeak,
        starred: t.starredAtMs != null,
        aiJson: t.aiJson,
      );

  final int uid;
  final String id;
  final String title;
  final String? artist;
  final String? album;
  final String? albumId;
  final String? artistId;

  /// The catalogue's id of [artist] (a stream-only song).
  final String? catalogueArtistId;
  final String? coverArt;
  final int? durationSec;
  final String? suffix;
  final int? bitRate;
  final int? size;
  final double? rgTrackGain;
  final double? rgAlbumGain;
  final double? rgTrackPeak;
  final double? rgAlbumPeak;
  final bool starred;

  /// Play exactly this URL (a song streamed from the catalogue); library tracks leave it null
  /// and are resolved through the server / downloads.
  final Uri? directUri;

  /// Artwork URL for items that have no server cover id.
  final String? imageUrl;

  /// The YouTube video this streamed song is, when the app knows it (an imported playlist's songs): the public address a Share can carry.
  /// Never a server or signed stream address.
  final String? videoId;

  /// An entry learned from another Encore device before this phone has its own
  /// library row for it. It still plays by its song ref; retaining this marker
  /// lets a later offline restart keep the queue rather than dropping it.
  final bool remoteRef;

  /// The person put it here (Add to queue, Play next): it is not part of the list being played. Those waiting behind the current song
  /// stay together, ahead of the rest of the list.
  final bool queued;

  /// The server's "Reported as AI" object as JSON, when the library row has one.
  final String? aiJson;

  bool get isLibraryTrack => directUri == null;

  QueueItem _asQueued() => QueueItem(
        uid: uid,
        id: id,
        title: title,
        artist: artist,
        album: album,
        albumId: albumId,
        artistId: artistId,
        catalogueArtistId: catalogueArtistId,
        coverArt: coverArt,
        durationSec: durationSec,
        suffix: suffix,
        bitRate: bitRate,
        size: size,
        rgTrackGain: rgTrackGain,
        rgAlbumGain: rgAlbumGain,
        rgTrackPeak: rgTrackPeak,
        rgAlbumPeak: rgAlbumPeak,
        starred: starred,
        directUri: directUri,
        imageUrl: imageUrl,
        videoId: videoId,
        remoteRef: remoteRef,
        queued: true,
        aiJson: aiJson,
      );

  Duration? get duration =>
      durationSec == null ? null : Duration(seconds: durationSec!);

  @override
  bool operator ==(Object other) => other is QueueItem && other.uid == uid;

  @override
  int get hashCode => uid.hashCode;

  @override
  String toString() => 'QueueItem($uid, $id, $title)';
}

enum QueueRepeat { off, all, one }

/// The play queue: what is in it, in which order, and where we are.
///
/// Pure data structure (no I/O, no timers) so every rule is unit-tested:
///
/// * [items] keeps the order the user built; [_order] is the play order.
///   With shuffle off the two are the same; with shuffle on, [_order] is a
///   permutation that starts at the current item.
/// * Skipping by hand and finishing a track differ for repeat-one: finishing
///   repeats the track, pressing "next" moves on.
class QueueModel {
  QueueModel({Random? random}) : _random = random ?? Random();

  final Random _random;
  final List<QueueItem> _items = [];
  final List<int> _order = [];
  int _cursor = -1;
  int _nextUid = 1;

  bool _shuffle = false;
  QueueRepeat _repeat = QueueRepeat.off;

  // -------------------------------------------------------------------- read

  bool get isEmpty => _items.isEmpty;
  int get length => _items.length;
  bool get shuffle => _shuffle;
  QueueRepeat get repeat => _repeat;

  /// Position in play order (`-1` when the queue is empty).
  int get cursor => _cursor;

  QueueItem? get current =>
      _cursor < 0 || _cursor >= _order.length ? null : _items[_order[_cursor]];

  /// Items in the order they will be played.
  List<QueueItem> get ordered => [for (final i in _order) _items[i]];

  /// Items as the user arranged them (shuffle ignored).
  List<QueueItem> get items => List.unmodifiable(_items);

  /// What plays after [current] (without wrapping).
  List<QueueItem> get upNext => [
        for (var i = _cursor + 1; i < _order.length; i++) _items[_order[i]],
      ];

  /// The next [count] entries after [current] (without wrapping), without building the list of the whole rest of a long queue.
  List<QueueItem> peekAhead(int count) => [
        for (var i = _cursor + 1;
            i < _order.length && i <= _cursor + count;
            i++)
          _items[_order[i]],
      ];

  QueueItem? get peekNext {
    if (_order.isEmpty) return null;
    if (_cursor + 1 < _order.length) return _items[_order[_cursor + 1]];
    if (_repeat == QueueRepeat.all) return _items[_order.first];
    return null;
  }

  bool get hasNext => peekNext != null;

  bool get hasPrevious =>
      _cursor > 0 || (_repeat == QueueRepeat.all && _order.length > 1);

  /// A fresh unique id for a new entry.
  int newUid() => _nextUid++;

  QueueItem itemFor(TrackRow track) =>
      QueueItem.fromTrack(track, uid: newUid());

  // ------------------------------------------------------------------ change

  /// Replaces the whole queue and positions it on [startIndex] (index into
  /// [items], i.e. the order the caller passed).
  void replace(
    List<QueueItem> items, {
    int startIndex = 0,
    bool? shuffle,
  }) {
    _items
      ..clear()
      ..addAll(items);
    if (shuffle != null) _shuffle = shuffle;
    if (_items.isEmpty) {
      _order.clear();
      _cursor = -1;
      return;
    }
    final start = startIndex.clamp(0, _items.length - 1);
    if (_shuffle) {
      _order
        ..clear()
        ..add(start)
        ..addAll(_shuffled([
          for (var i = 0; i < _items.length; i++)
            if (i != start) i,
        ]));
      _cursor = 0;
    } else {
      _order
        ..clear()
        ..addAll(List.generate(_items.length, (i) => i));
      _cursor = start;
    }
  }

  /// Replaces the queue in the order the person will hear it. Playback sync
  /// receives this shape from the server: it does not carry the private,
  /// pre-shuffle arrangement, only the current play order and cursor.
  void replacePlayOrder(
    List<QueueItem> items, {
    required int currentIndex,
    required bool shuffle,
  }) {
    _items
      ..clear()
      ..addAll(items);
    // These entries were numbered elsewhere (another device's queue): a song added here must not get a number one of them has.
    for (final item in items) {
      if (item.uid >= _nextUid) _nextUid = item.uid + 1;
    }
    _order
      ..clear()
      ..addAll(List.generate(_items.length, (i) => i));
    _cursor =
        _items.isEmpty ? -1 : currentIndex.clamp(0, _items.length - 1).toInt();
    _shuffle = shuffle;
  }

  /// Finished current track: returns `true` when there is something to play
  /// (possibly the same track again).
  bool advanceAuto() {
    if (_order.isEmpty) return false;
    if (_repeat == QueueRepeat.one) return true;
    return _step();
  }

  /// The user pressed "next".
  bool skipNext() => _order.isEmpty ? false : _step();

  bool _step() {
    if (_cursor + 1 < _order.length) {
      _cursor++;
      return true;
    }
    if (_repeat == QueueRepeat.all) {
      _cursor = 0;
      return true;
    }
    return false;
  }

  /// The user pressed "previous" (callers restart the track instead when it
  /// has been playing for a few seconds).
  bool skipPrevious() {
    if (_order.isEmpty) return false;
    if (_cursor > 0) {
      _cursor--;
      return true;
    }
    if (_repeat == QueueRepeat.all && _order.length > 1) {
      _cursor = _order.length - 1;
      return true;
    }
    return false;
  }

  /// Jumps to position [orderIndex] in play order.
  bool jumpTo(int orderIndex) {
    if (orderIndex < 0 || orderIndex >= _order.length) return false;
    _cursor = orderIndex;
    return true;
  }

  /// Whether the queue holds exactly [items], in this order: the same list is
  /// being played again, so a tap on one of its songs needs no new order
  /// (REC-13). A list with one song more, fewer or another is a new list.
  bool holdsExactly(List<QueueItem> items) {
    if (items.length != _items.length) return false;
    for (var i = 0; i < items.length; i++) {
      final asked = items[i];
      final held = _items[i];
      if (asked.id != held.id || asked.directUri != held.directUri) {
        return false;
      }
    }
    return true;
  }

  /// A tap on a song of the shuffled list already playing: that song plays
  /// now, as the next one, and what was going to follow still follows
  /// (REC-13). The entry at [itemIndex] of [items] is moved up to the place
  /// after the current one - not jumped to, which would drop every song in
  /// between. The current song is simply started again. Returns `false` when
  /// the entry is not in the queue.
  bool bringForward(int itemIndex) {
    final at = _order.indexOf(itemIndex);
    if (at < 0) return false;
    if (at == _cursor) return true;
    _order.removeAt(at);
    // The current song moved down one place when an earlier one was taken out.
    if (at < _cursor) _cursor--;
    _cursor++;
    _order.insert(_cursor, itemIndex);
    return true;
  }

  /// Appends to the list being played (the rest of an album that arrives song by song). Not for a song the person adds: [addToQueue].
  void addToEnd(QueueItem item) {
    if (_items.isEmpty) {
      replace([item], shuffle: _shuffle);
      return;
    }
    _items.add(item);
    _order.add(_items.length - 1);
  }

  /// "Add to queue": after the current song and after what the person queued before, ahead of the rest of the list.
  void addToQueue(QueueItem item) => _insert(item._asQueued(), _queuedEnd());

  /// "Play next": right after the current song, ahead of everything queued before.
  void playNext(QueueItem item) => _insert(item._asQueued(), _cursor + 1);

  /// The play-order position behind the queued songs that wait directly after the current one.
  int _queuedEnd() {
    var end = _cursor + 1;
    while (end < _order.length && _items[_order[end]].queued) {
      end++;
    }
    return end;
  }

  /// Puts [item] at play-order position [position], which is after the current one.
  void _insert(QueueItem item, int position) {
    if (_items.isEmpty) {
      replace([item], shuffle: _shuffle);
      return;
    }
    // Keep the user-visible order sensible when shuffle is off: the new item
    // sits right after the one it follows in [items] too.
    final at = _shuffle ? _items.length : _order[position - 1] + 1;
    for (var i = 0; i < _order.length; i++) {
      if (_order[i] >= at) _order[i]++;
    }
    _items.insert(at, item);
    _order.insert(position, at);
  }

  /// Removes the entry at play-order position [orderIndex]. Returns `true`
  /// when it was the current one (the caller must start the next entry).
  bool removeAt(int orderIndex) {
    if (orderIndex < 0 || orderIndex >= _order.length) return false;
    final itemIndex = _order.removeAt(orderIndex);
    _items.removeAt(itemIndex);
    for (var i = 0; i < _order.length; i++) {
      if (_order[i] > itemIndex) _order[i]--;
    }
    if (_items.isEmpty) {
      _cursor = -1;
      return true;
    }
    if (orderIndex < _cursor) {
      _cursor--;
      return false;
    }
    if (orderIndex == _cursor) {
      // The entry that followed slid into this slot.
      if (_cursor >= _order.length) _cursor = _order.length - 1;
      return true;
    }
    return false;
  }

  /// Moves an entry in play order (drag & drop in the queue sheet).
  void move(int from, int to) {
    if (from == to ||
        from < 0 ||
        to < 0 ||
        from >= _order.length ||
        to >= _order.length) {
      return;
    }
    final currentItem = _order[_cursor];
    final queuedEnd = _queuedEnd();
    // Dragged from further down in among the queued songs: it is one of them now, or the next one added would go ahead of the rest.
    final joins = from >= queuedEnd && to > _cursor && to < queuedEnd;
    final moved = _order.removeAt(from);
    _order.insert(to, moved);
    if (joins) _items[moved] = _items[moved]._asQueued();
    _cursor = _order.indexOf(currentItem);
    if (!_shuffle) _normaliseToIdentity(currentItem);
  }

  /// With shuffle off, [items] must equal play order (so un-shuffling later
  /// keeps the arrangement the user made).
  void _normaliseToIdentity(int currentItem) {
    final arranged = [for (final i in _order) _items[i]];
    final current = _items[currentItem];
    _items
      ..clear()
      ..addAll(arranged);
    _order
      ..clear()
      ..addAll(List.generate(_items.length, (i) => i));
    _cursor = _items.indexOf(current);
  }

  /// Drops everything after the current entry.
  void clearUpNext() {
    if (_order.isEmpty) return;
    final keep = _cursor + 1;
    final removed = _order.sublist(keep)..sort((a, b) => b.compareTo(a));
    _order.removeRange(keep, _order.length);
    for (final index in removed) {
      _items.removeAt(index);
      for (var i = 0; i < _order.length; i++) {
        if (_order[i] > index) _order[i]--;
      }
    }
  }

  void setShuffle(bool value) {
    if (value == _shuffle) return;
    _shuffle = value;
    if (_items.isEmpty) return;
    // Queued songs are not part of the list, so neither way of ordering it moves them away from the current song.
    final currentItem = _order[_cursor];
    final waiting = _order.sublist(_cursor + 1, _queuedEnd());
    if (value) {
      _order
        ..clear()
        ..add(currentItem)
        ..addAll(waiting)
        ..addAll(_shuffled([
          for (var i = 0; i < _items.length; i++)
            if (i != currentItem && !waiting.contains(i)) i,
        ]));
      _cursor = 0;
    } else {
      _unshuffle(currentItem, waiting);
    }
  }

  /// The list in its own order again, with the queued songs around the current one: those waiting, and, when the current song is itself
  /// a queued one, it and the queued ones heard just before it, behind the list's last song heard.
  void _unshuffle(int currentItem, List<int> waiting) {
    final current = _items[currentItem];
    var from = _cursor;
    while (from >= 0 && _items[_order[from]].queued) {
      from--;
    }
    final anchor = from < 0 ? null : _items[_order[from]];
    final moved = [
      for (var i = from + 1; i <= _cursor; i++) _items[_order[i]],
      for (final i in waiting) _items[i],
    ];
    _items.removeWhere(moved.contains);
    _items.insertAll(anchor == null ? 0 : _items.indexOf(anchor) + 1, moved);
    _order
      ..clear()
      ..addAll(List.generate(_items.length, (i) => i));
    _cursor = _items.indexOf(current);
  }

  void setRepeat(QueueRepeat value) => _repeat = value;

  List<int> _shuffled(List<int> input) {
    final list = [...input];
    for (var i = list.length - 1; i > 0; i--) {
      final j = _random.nextInt(i + 1);
      final t = list[i];
      list[i] = list[j];
      list[j] = t;
    }
    return list;
  }

  /// A song the library now knows under another id ([found] answers by the id asked) takes that id, in its place: same entry, same order.
  /// Whether anything changed. A streamed song with its own address is left alone.
  bool relink(Map<String, TrackRow> found) {
    var changed = false;
    for (var i = 0; i < _items.length; i++) {
      final item = _items[i];
      final row = found[item.id];
      if (item.directUri != null || row == null || row.id == item.id) continue;
      _items[i] = QueueItem.fromTrack(row, uid: item.uid, queued: item.queued);
      changed = true;
    }
    return changed;
  }

  // ------------------------------------------------------------ persistence

  Map<String, Object?> toJson() => {
        'ids': [for (final i in _items) i.id],
        'order': List<int>.of(_order),
        'cursor': _cursor,
        'shuffle': _shuffle,
        'repeat': _repeat.name,
        // By place, not by id: the same song may be in the list and queued as well.
        'queued': [
          for (var i = 0; i < _items.length; i++)
            if (_items[i].queued) i,
        ],
        'named': {
          for (final i in _items)
            if (i.directUri != null && i.artist != null)
              i.id: {'artist': i.artist, 'title': i.title, 'album': i.album}
            else if (i.remoteRef)
              i.id: {
                'remote': true,
                'title': i.title,
                'artist': i.artist,
                'album': i.album,
                'durationSec': i.durationSec,
                if (i.aiJson != null) 'ai': i.aiJson,
              },
        },
      };

  /// Rebuilds the queue from [json] and the resolved [tracksById]. Entries
  /// whose track no longer exists are dropped (the cursor is repaired).
  void restore(Map<String, Object?> json, Map<String, TrackRow> tracksById) {
    final ids = ((json['ids'] as List?) ?? const []).cast<String>();
    final order = ((json['order'] as List?) ?? const []).cast<int>();
    final cursor = (json['cursor'] as int?) ?? 0;
    final named = json['named'];
    // Absent in a queue saved by an earlier version: nothing in it is known as queued.
    final saidQueued = json['queued'];
    final queued =
        saidQueued is List ? saidQueued.whereType<int>().toSet() : <int>{};
    _shuffle = (json['shuffle'] as bool?) ?? false;
    _repeat = QueueRepeat.values.asNameMap()[json['repeat']] ?? QueueRepeat.off;

    // Map saved item indexes to surviving ones.
    final survivors = <int, int>{};
    final items = <QueueItem>[];
    for (var i = 0; i < ids.length; i++) {
      final track = tracksById[ids[i]];
      if (track == null) {
        final saved = named is Map ? named[ids[i]] : null;
        if (saved is! Map || saved['remote'] != true) continue;
        final title = saved['title'];
        if (title is! String || title.isEmpty) continue;
        survivors[i] = items.length;
        final artist = saved['artist'];
        final album = saved['album'];
        final durationSec = saved['durationSec'];
        final ai = saved['ai'];
        items.add(QueueItem(
          uid: newUid(),
          id: ids[i],
          title: title,
          artist: artist is String ? artist : null,
          album: album is String ? album : null,
          durationSec: durationSec is int ? durationSec : null,
          remoteRef: true,
          queued: queued.contains(i),
          aiJson: ai is String ? ai : null,
        ));
        continue;
      }
      survivors[i] = items.length;
      items.add(QueueItem.fromTrack(track,
          uid: newUid(), queued: queued.contains(i)));
    }
    _items
      ..clear()
      ..addAll(items);
    _order.clear();
    var newCursor = -1;
    for (var pos = 0; pos < order.length; pos++) {
      final mapped = survivors[order[pos]];
      if (mapped == null) continue;
      // The first surviving entry at or after the saved cursor.
      if (newCursor == -1 && pos >= cursor) newCursor = _order.length;
      _order.add(mapped);
    }
    if (newCursor == -1 && _order.isNotEmpty) newCursor = _order.length - 1;
    if (_order.length != _items.length) {
      // Inconsistent snapshot: fall back to the arranged order.
      _order
        ..clear()
        ..addAll(List.generate(_items.length, (i) => i));
      newCursor = _items.isEmpty ? -1 : 0;
    }
    _cursor = _items.isEmpty ? -1 : newCursor.clamp(0, _items.length - 1);
  }
}
