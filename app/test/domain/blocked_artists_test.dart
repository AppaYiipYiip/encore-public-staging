import 'package:encore/domain/blocked_artists.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  final blocked = {artistKey('The Lanterns'), artistKey('Zoë Marr')};

  test('case, accents and a leading "the" are aside', () {
    expect(byBlockedArtist(blocked, artist: 'lanterns'), isTrue);
    expect(byBlockedArtist(blocked, artist: 'ZOE MARR'), isTrue);
  });

  test('any name of the list of artists counts', () {
    expect(
        byBlockedArtist(blocked,
            artist: 'Ben Oru', artistsJson: '["Ben Oru","Zoë Marr"]'),
        isTrue);
  });

  test('a credit held as one name is not taken apart', () {
    expect(byBlockedArtist(blocked, artist: 'Zoë Marr & Ben Oru'), isFalse);
    expect(byBlockedArtist(blocked, artist: 'Lantern'), isFalse);
    expect(byBlockedArtist(const {}, artist: 'Zoë Marr'), isFalse);
  });
}
