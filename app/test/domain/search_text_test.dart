import 'package:encore/domain/search_text.dart';
import 'package:flutter_test/flutter_test.dart';

/// SRC-06: the one rule the index and the query both read (`search_text.dart`).
void main() {
  group('the index text', () {
    test('is the folded words, written without spaces cut apart', () {
      expect(searchIndexText('夜に駆ける'), '夜 に 駆 け る');
      expect(searchIndexText('我的中国心'), '我 的 中 国 心');
      expect(searchIndexText('Sigur Rós'), 'sigur ros');
    });

    test('keeps a mark with its base', () {
      // Thai: one token per character, a vowel sign stays with its consonant.
      expect(searchIndexText('เพลงรัก'), 'เ พ ล ง รั ก');
      // Hindi is not a dense script: the whole word stays one token.
      expect(searchIndexText('संगीत'), 'संगीत');
    });

    test('nothing to read is an empty string, never an error', () {
      expect(searchIndexText(null), '');
      expect(searchIndexText(''), '');
      expect(searchIndexText('!!!'), '');
    });
  });

  group('the query', () {
    test('quotes every term and makes it a prefix', () {
      expect(searchMatch('Ace of Spades'), '"ace"* AND "of"* AND "spades"*');
    });

    test('a run of a dense script is one phrase', () {
      expect(searchMatch('中国'), '"中 国"*');
      expect(searchMatch('中国 rock'), '"中 国"* AND "rock"*');
    });

    test('FTS operators typed by a person are only ever words', () {
      expect(searchMatch('NEAR(x) OR * -y'),
          '"near"* AND "x"* AND "or"* AND "y"*');
      expect(searchMatch('"'), isNull);
      expect(searchMatch('*'), isNull);
    });

    test('the same text gives the same pieces on both sides', () {
      for (final text in [
        'Beyoncé',
        'Мой ёжик',
        '夜に駆ける',
        'P!nk',
        'シュガー・ソング',
      ]) {
        final indexed =
            searchIndexText(text).split(' ').where((s) => s.isNotEmpty);
        final query = searchMatch(text)!;
        for (final unit in indexed) {
          expect(query, contains(unit),
              reason: 'the index wrote "$unit" but the query does not look '
                  'for it: $query');
        }
      }
    });
  });
}
