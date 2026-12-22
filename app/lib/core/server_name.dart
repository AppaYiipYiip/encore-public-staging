import 'package:characters/characters.dart';

/// The name every profile was saved under before the app kept the server's own (F-16). It is made up, so it is
/// the one name a server's answer may replace: a name the person chose is never overwritten.
const defaultServerName = 'My music server';

/// The longest server name kept: a server is a stranger, and its name is shown in rows, titles and dialogs.
const maxServerNameLength = 60;

/// A hard ceiling on what is kept even when every character is a long cluster (a hostile name of thousands of
/// combining marks is one character): no name in the UI needs more.
const _maxServerNameUnits = 240;

/// A name a server gave itself, made safe to save and show (F-16): one line, no control or direction-changing
/// characters (a name must not be able to reorder or hide the words around it), single spaces, trimmed, and at
/// most [maxServerNameLength] characters, cut between whole characters so an emoji is never torn in half.
/// `null` when nothing is left.
String? cleanServerName(String? raw) {
  if (raw == null) return null;
  final oneLine = raw
      .replaceAll(_unsafe, ' ')
      .split(RegExp(r'\s+', unicode: true))
      .where((part) => part.isNotEmpty)
      .join(' ');
  if (oneLine.isEmpty) return null;
  final kept = StringBuffer();
  var count = 0;
  var units = 0;
  var cut = false;
  for (final character in oneLine.characters) {
    if (count == maxServerNameLength ||
        units + character.length > _maxServerNameUnits) {
      cut = true;
      break;
    }
    kept.write(character);
    count++;
    units += character.length;
  }
  final text = kept.toString().trimRight();
  if (text.isEmpty) return null;
  return cut ? '$text…' : text;
}

/// C0 and C1 controls, and the invisible characters that change what is displayed: soft hyphen, the Arabic
/// letter mark, the Mongolian vowel separator, the zero-width space, the left-to-right and right-to-left marks,
/// the line and paragraph separators, the bidi embeddings, overrides and isolates, the invisible operators,
/// and the byte-order mark. A zero-width joiner (U+200D) stays: emoji and many scripts are built with it.
final _unsafe = RegExp(
    r'[\u0000-\u001F\u007F-\u009F\u00AD\u061C\u180E\u200B\u200E\u200F\u2028-\u202E\u2060-\u2064\u2066-\u2069\uFEFF]');
