import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// Compiled to JavaScript (the browser app, P6-02), a shift works on 32 bits: `1 << 53` is **0**, not a very large number. As the
/// upper bound of a `clamp` it turned every revision and position of the playback state into 0, so the browser's writes were all
/// refused (409) and nothing handed over. No shift of 32 places or more may be written in the app; `core/safe_int.dart` has the
/// large bound.
void main() {
  test('no shift of 32 places or more: a browser would turn it into 0', () {
    final shift = RegExp(r'<<\s*(3[2-9]|[4-9][0-9])\b');
    final found = [
      for (final file in Directory('lib').listSync(recursive: true))
        if (file is File && file.path.endsWith('.dart'))
          for (final (number, line) in file.readAsLinesSync().indexed)
            if (!line.trimLeft().startsWith('//') && shift.hasMatch(line))
              '${file.path}:${number + 1}',
    ];
    expect(found, isEmpty);
  });
}
