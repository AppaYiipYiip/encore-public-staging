import 'dart:convert';

import '../../core/logger.dart';
import '../../core/result.dart';
import '../sync/sync_state_store.dart';

/// The photo the server settled for each artist, kept on the phone so that a list or a page knows it at once (docs/17 "Artist
/// photos"). A missing artist is one the server has not settled; a `null` photo is one it settled as having none.
class ArtistPhotoStore {
  ArtistPhotoStore(this._state);

  static const _key = 'artistPhotos';

  final SyncStateStore _state;
  int _cursor = 0;
  final Map<String, String?> _photos = {};

  Map<String, String?> get photos => Map.unmodifiable(_photos);

  Future<void> load() async {
    final raw = await _state.get(_key);
    if (raw == null) return;
    try {
      final stored = jsonDecode(raw) as Map<String, dynamic>;
      _cursor = stored['cursor'] as int;
      for (final e in (stored['photos'] as Map<String, dynamic>).entries) {
        _photos[e.key] = e.value as String?;
      }
    } on Object catch (error) {
      // A value this version cannot read: everything is asked again.
      Log.warn('covers', 'the kept artist photos could not be read: $error');
      _cursor = 0;
      _photos.clear();
    }
  }

  /// Takes what changed since the last time; `true` when the photos are not what they were. A request that fails changes
  /// nothing more (what came before it is kept).
  Future<bool> refresh(
      Future<Result<Map<String, dynamic>>> Function(int since) ask) async {
    var changed = false;
    var moved = false;
    var startedOver = false;
    for (;;) {
      final answer = await ask(_cursor);
      final body = answer.valueOrNull;
      if (body == null) break;
      if (body['reset'] == true) {
        if (startedOver) break;
        startedOver = true;
        changed = _photos.isNotEmpty || changed;
        moved = true;
        _photos.clear();
        _cursor = 0;
        continue;
      }
      final items = body['items'];
      final next = body['cursor'];
      if (items is! List || next is! int) break;
      for (final item in items.whereType<Map<String, dynamic>>()) {
        final id = item['artistId'];
        if (id is! String) continue;
        final photo = item['photo'];
        switch (item['state']) {
          case 'photo' when photo is String:
            changed =
                !_photos.containsKey(id) || _photos[id] != photo || changed;
            _photos[id] = photo;
          case 'none':
            changed =
                !_photos.containsKey(id) || _photos[id] != null || changed;
            _photos[id] = null;
          default:
            changed = _photos.containsKey(id) || changed;
            _photos.remove(id);
        }
      }
      moved = moved || next != _cursor;
      final more = body['more'] == true && next > _cursor;
      _cursor = next;
      if (!more) break;
    }
    if (moved) {
      await _state.set(
          _key, jsonEncode({'cursor': _cursor, 'photos': _photos}));
    }
    return changed;
  }
}
