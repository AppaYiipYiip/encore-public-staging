// A guard (B-166): `Semantics(button: ..., excludeSemantics: true)` replaces everything under it, the press included. Without an `onTap`
// of its own a screen reader announces a button it cannot press. Every such place in the app gives the press again.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// The named arguments given directly to the call whose `(` is at [open] in [source] (not those of anything nested), by name.
Set<String> argumentsOf(String source, int open) {
  final names = <String>{};
  var depth = 0;
  String? quote;
  for (var i = open; i < source.length; i++) {
    final c = source[i];
    if (quote != null) {
      if (c == r'\') {
        i++;
      } else if (c == quote) {
        quote = null;
      }
      continue;
    }
    if (c == '/' && i + 1 < source.length && source[i + 1] == '/') {
      i = source.indexOf('\n', i);
      if (i < 0) break;
      continue;
    }
    if (c == "'" || c == '"') {
      quote = c;
    } else if (c == '(' || c == '[' || c == '{') {
      depth++;
    } else if (c == ')' || c == ']' || c == '}') {
      depth--;
      if (depth == 0) break;
    } else if (depth == 1) {
      final name = RegExp(r'[A-Za-z]+(?=:)').matchAsPrefix(source, i);
      final before = source.substring(open, i).trimRight();
      if (name != null &&
          (before.endsWith('(') ||
              before.endsWith(',') ||
              before.split('\n').last.trim().startsWith('//'))) {
        names.add(name.group(0)!);
        i = name.end;
      }
    }
  }
  return names;
}

void main() {
  test('the reader of arguments sees the direct ones only', () {
    const source =
        "x = Semantics(\n  button: true,\n  // a note: not an argument\n  label: 'a (b), c: d',\n  child: InkWell(onTap: f),\n);";
    expect(
        argumentsOf(source, source.indexOf('(')), {'button', 'label', 'child'});
  });

  test('no button replaces its own press with a label', () {
    final broken = <String>[];
    var seen = 0;
    for (final file
        in Directory('lib').listSync(recursive: true).whereType<File>()) {
      if (!file.path.endsWith('.dart')) continue;
      final source = file.readAsStringSync().replaceAll('\r\n', '\n');
      for (final call
          in RegExp(r'(?<![A-Za-z_])Semantics\(').allMatches(source)) {
        final names = argumentsOf(source, call.end - 1);
        if (!names.contains('excludeSemantics') || !names.contains('button')) {
          continue;
        }
        seen++;
        if (!names.contains('onTap')) {
          broken.add(
              '${file.path.replaceAll(r'\', '/')}:${'\n'.allMatches(source.substring(0, call.start)).length + 1}');
        }
      }
    }
    expect(seen, greaterThan(10),
        reason: 'the guard still finds the places it guards');
    expect(broken, isEmpty,
        reason:
            'give the Semantics the same onTap (and onLongPress) as what is under it');
  });
}
