/// The offline search's one text rule (SRC-06): what the index stores and what
/// a typed query asks for, both read from the shared fold ([textFold]).
///
/// The index side is [searchIndexText]: the folded words of a title, artist or
/// album, joined by spaces, which is exactly what the FTS5 tokenizer of
/// `app_database.dart` cuts again. The query side is [searchMatch]: the same
/// folded words of what a person typed, quoted for FTS5 as prefix terms (and
/// as phrases inside a script written without spaces). Because both sides call
/// the same two functions, the index and the query cannot disagree.
library;

import 'text_fold.dart';
import 'text_fold_table.g.dart';

/// What the index was built with: the fold's own revision and Unicode pin.
/// A stored index whose revision differs is rebuilt at the next open
/// (`AppDatabase._refreshSearchIndex`), so a change of the fold can never
/// leave tokens in the index that the current fold would not write.
String get searchFoldRevision => '$kTextFoldRevision|$kTextFoldUnidataVersion';

/// The scripts written without spaces between words, as code point ranges:
/// in these, a run of letters is not a word a person can point at.
///
/// * **Han** (Chinese, Japanese kanji): UAX #29 has no word boundary inside a
///   run of ideographs, and the phone carries no word dictionary.
/// * **Hiragana and Katakana** (Japanese): written without spaces.
/// * **Thai, Lao, Khmer, Myanmar**: UAX #29 needs dictionary-based
///   segmentation for these, which the phone does not carry.
///
/// Every other script (Hangul included: Korean writes words with spaces) keeps
/// whole words, and a person finds them from the start of a word, as Latin is
/// found today. This list is scripts, not languages: it is the part Unicode
/// cannot express as a property, and each entry is a writing system that puts
/// no separator between words.
const List<int> _denseRanges = [
  0x0E01, 0x0E5B, // Thai
  0x0E81, 0x0EDF, // Lao
  0x1000, 0x109F, // Myanmar
  0x1780, 0x17DD, // Khmer
  0x17E0, 0x17E9, // Khmer digits
  0x2E80, 0x2EFF, // CJK radicals supplement
  0x2F00, 0x2FDF, // Kangxi radicals
  0x3005, 0x3007, // 々 〇
  0x3021, 0x3029, // Hangzhou numerals
  0x3038, 0x303B, // 〸 ... 〻
  0x3041, 0x309F, // Hiragana
  0x30A1, 0x30FF, // Katakana (and the prolonged sound mark)
  0x31F0, 0x31FF, // Katakana phonetic extensions
  0x3400, 0x4DBF, // Han, extension A
  0x4E00, 0x9FFF, // Han
  0xA9E0, 0xA9FE, // Myanmar, extended
  0xAA60, 0xAA7F, // Myanmar, extended
  0xF900, 0xFAFF, // Han compatibility ideographs (NFKC mostly folds these)
  0x1B000, 0x1B16F, // Kana supplement and extensions
  0x20000, 0x2FA1F, // Han extensions B to F, compatibility supplement
  0x30000, 0x323AF, // Han extensions G, H, I
];

bool _isDense(int cp) {
  var lo = 0;
  var hi = _denseRanges.length ~/ 2 - 1;
  while (lo <= hi) {
    final mid = (lo + hi) >> 1;
    if (cp < _denseRanges[2 * mid]) {
      hi = mid - 1;
    } else if (cp > _denseRanges[2 * mid + 1]) {
      lo = mid + 1;
    } else {
      return true;
    }
  }
  return false;
}

/// One piece of a folded word: a whole run of letters, or one character of a
/// script written without spaces (a base keeps the marks that follow it).
class SearchUnit {
  const SearchUnit(this.text, {required this.dense});

  final String text;

  /// From a script of [_denseRanges]: the index writes it as its own token.
  final bool dense;

  @override
  String toString() => dense ? '[$text]' : text;
}

/// The pieces of one folded word, in order: a dense script is cut to one unit
/// per character (marks stay with their base), every other letter stays in a
/// run. [searchIndexText] and [searchMatch] both read this split, so a part of
/// a word written without spaces is found exactly where the index put it.
List<SearchUnit> searchUnits(String word) {
  final out = <SearchUnit>[];
  final run = StringBuffer();
  var runDense = false;
  void flush() {
    if (run.isEmpty) return;
    out.add(SearchUnit(run.toString(), dense: runDense));
    run.clear();
  }

  for (final cp in word.runes) {
    if (textIsMark(cp) && run.isNotEmpty) {
      run.writeCharCode(cp);
      continue;
    }
    final dense = _isDense(cp);
    if (dense) {
      flush();
      runDense = true;
      run.writeCharCode(cp);
    } else {
      if (runDense) flush();
      runDense = false;
      run.writeCharCode(cp);
    }
  }
  flush();
  return out;
}

/// The text the offline index stores for [text]: the units of its folded
/// words, joined by one space (the FTS5 tokenizer cuts them again). Empty for
/// null or for a text with nothing to read.
String searchIndexText(String? text) {
  if (text == null) return '';
  final out = <String>[];
  for (final word in textWords(textFold(text))) {
    for (final unit in searchUnits(word)) {
      out.add(unit.text);
    }
  }
  return out.join(' ');
}

/// The FTS5 expression for what a person typed, or null when there is nothing
/// searchable. Outside a dense script every word is a prefix term (search as
/// you type); inside one, a run of characters is a phrase, so that "中国"
/// finds 我的中国心 and not any title with the two characters apart.
String? searchMatch(String input) {
  final terms = <String>[];
  for (final word in textWords(textFold(input))) {
    final units = searchUnits(word);
    var i = 0;
    while (i < units.length) {
      if (!units[i].dense) {
        terms.add(_prefix(units[i].text));
        i++;
        continue;
      }
      final phrase = <String>[];
      while (i < units.length && units[i].dense) {
        phrase.add(units[i].text);
        i++;
      }
      terms.add(_phrase(phrase));
    }
  }
  if (terms.isEmpty) return null;
  return terms.join(' AND ');
}

String _prefix(String token) => '"$token"*';

String _phrase(List<String> units) =>
    units.length == 1 ? _prefix(units.single) : '"${units.join(' ')}"*';
