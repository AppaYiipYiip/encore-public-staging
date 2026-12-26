import 'dart:convert';

import 'text_fold.dart';

/// The key an artist is known by in "Don't play this artist": case, accents and a leading "the" aside (docs/17 "Made for you").
String artistKey(String name) {
  final folded = textFold(name).trim();
  return folded.startsWith('the ') ? folded.substring(4) : folded;
}

/// Whether a song is by one of the [blocked] artists (their keys): the whole credit, or any name of the song's list of artists
/// ([artistsJson]). A combined credit held as one name ("A & B") is not taken apart.
bool byBlockedArtist(Set<String> blocked,
    {String? artist, String? artistsJson}) {
  if (blocked.isEmpty) return false;
  if (artist != null && blocked.contains(artistKey(artist))) return true;
  if (artistsJson == null) return false;
  try {
    final names = jsonDecode(artistsJson);
    return names is List &&
        names.any((n) => n is String && blocked.contains(artistKey(n)));
  } on FormatException {
    return false;
  }
}
