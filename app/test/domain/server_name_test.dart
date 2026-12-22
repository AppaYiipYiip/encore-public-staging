import 'package:characters/characters.dart';
import 'package:encore/core/server_name.dart';
import 'package:flutter_test/flutter_test.dart';

/// F-16: a server's name is a stranger's text. It is shown in the drawer, on cards and in titles, and saved in
/// this phone's database, so it is made safe once, where it enters.
void main() {
  group('a server name, made safe', () {
    test('nothing to name is null', () {
      for (final raw in [null, '', '   ', '\n\t', '\u0000\u202E']) {
        expect(cleanServerName(raw), isNull, reason: '${raw?.codeUnits}');
      }
    });

    test('a plain name is left exactly as it is', () {
      expect(cleanServerName('Home music'), 'Home music');
      expect(cleanServerName('  Home music  '), 'Home music');
    });

    test('a name in another script and an emoji stay whole', () {
      for (final name in ['بيت الموسيقى', 'בית', '音楽サーバー', 'Home 🎵']) {
        expect(cleanServerName(name), name, reason: name);
      }
    });

    test('control characters and direction changes become spaces, never text',
        () {
      expect(cleanServerName('Home\nmusic'), 'Home music');
      expect(cleanServerName('Home\u0000music\u202Eevil'), 'Home music evil');
      expect(cleanServerName('Home\u200Fmusic'), 'Home music');
      expect(cleanServerName('Home\uFEFFmusic'), 'Home music');
      expect(cleanServerName('Home\u00A0music'), 'Home music',
          reason: 'a no-break space is still a space');
    });

    test('one line, however much whitespace it brings', () {
      expect(
          cleanServerName('  Home \n\n music \t server '), 'Home music server');
    });

    test('a huge name is cut at 60 characters with an ellipsis', () {
      expect(cleanServerName('A' * 5000), '${'A' * 60}…');
      expect(cleanServerName('A' * 60), 'A' * 60,
          reason: 'a name that fits is not marked as cut');
      expect(cleanServerName('A' * 61), '${'A' * 60}…');
    });

    test('the cut never tears a character in half', () {
      // A family of four is one character (seven code points, eleven code units): a cut by code point would tear it.
      final family = '👨‍👩‍👧‍👦';
      final name = cleanServerName(family * 70)!;

      expect(name, '${family * 21}…',
          reason: 'whole families only, up to the code-unit ceiling');
      expect(name.characters.length, 22);
    });

    test('one monstrous character is not kept whole either', () {
      // Thousands of combining marks are one character: a count of characters alone would keep all of it.
      expect(cleanServerName('a${'\u0301' * 5000}'), isNull);
    });
  });
}
