// A guard and its proof: every text field in the app has a name a screen reader
// says, and keeps it after the person types. A hint alone names an empty field,
// but leaves the semantics tree with the first letter, so a filled field was
// nameless; a name given to the field itself (namedForReader) stays, and the
// hint is drawn quietly so the name is not said twice.
import 'dart:io';

import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// The index just after the call whose opening `(` is at [open].
int callEnd(String source, int open) {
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
      final end = source.indexOf('\n', i);
      if (end < 0) return source.length;
      i = end;
      continue;
    }
    if (c == "'" || c == '"') {
      quote = c;
    } else if (c == '(' || c == '[' || c == '{') {
      depth++;
    } else if (c == ')' || c == ']' || c == '}') {
      depth--;
      if (depth == 0) return i + 1;
    }
  }
  return source.length;
}

/// The named arguments given directly to the call whose `(` is at [open] in
/// [source] (not those of anything nested), by name. The same reader as
/// `press_with_label_test.dart`.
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

/// Whether [position] sits inside a `Semantics(` call that gives a `label`.
bool insideSemanticsLabel(String source, int position) {
  for (final call in RegExp(r'(?<![A-Za-z_])Semantics\(').allMatches(source)) {
    if (call.start > position) break;
    final open = call.end - 1;
    if (callEnd(source, open) <= position) continue;
    if (argumentsOf(source, open).contains('label')) return true;
  }
  return false;
}

/// The semantics of the one text field on the screen.
SemanticsData fieldSemantics(WidgetTester tester) {
  final root =
      tester.binding.renderViews.first.owner?.semanticsOwner?.rootSemanticsNode;
  expect(root, isNotNull, reason: 'call tester.ensureSemantics() first');
  SemanticsNode? found;
  void walk(SemanticsNode node) {
    if (found != null) return;
    if (node.getSemanticsData().flagsCollection.isTextField) {
      found = node;
      return;
    }
    node.visitChildren((child) {
      walk(child);
      return true;
    });
  }

  walk(root!);
  expect(found, isNotNull, reason: 'a text field is on the screen');
  return found!.getSemanticsData();
}

/// A screen reader says [name] before the person types and still says it after,
/// with what they typed as the value.
Future<void> expectNamed(WidgetTester tester, String name) async {
  expect(fieldSemantics(tester).label, contains(name),
      reason: 'the field is named while empty');
  await tester.enterText(find.byType(TextField), 'Tides');
  // The hint fades out after the first letter: one frame starts the fade,
  // the next finishes it, so the name is judged once the hint is gone.
  await tester.pump();
  await tester.pump(const Duration(milliseconds: 400));
  final typed = fieldSemantics(tester);
  expect(typed.label, contains(name),
      reason: 'the name stays after the person types');
  expect(typed.value, 'Tides');
}

void main() {
  setUpAll(loadAppFonts);

  test('every text field in lib is named for a screen reader', () {
    final unnamed = <String>[];
    var seen = 0;
    for (final file
        in Directory('lib').listSync(recursive: true).whereType<File>()) {
      if (!file.path.endsWith('.dart')) continue;
      final source = file.readAsStringSync().replaceAll('\r\n', '\n');
      for (final call
          in RegExp(r'(?<![A-Za-z_])(TextField|TextFormField|SearchBar)\(')
              .allMatches(source)) {
        seen++;
        final open = call.end - 1;
        final end = callEnd(source, open);
        var named = false;
        final decoration = RegExp(r'(?<![A-Za-z_])InputDecoration\(')
            .allMatches(source.substring(open, end));
        if (decoration.isNotEmpty) {
          final names = argumentsOf(source, open + decoration.first.end - 1);
          named = names.contains('labelText') || names.contains('label');
        }
        if (!named) {
          named =
              source.substring(end).trimLeft().startsWith('.namedForReader(');
        }
        if (!named) named = insideSemanticsLabel(source, call.start);
        if (!named) {
          final line =
              '\n'.allMatches(source.substring(0, call.start)).length + 1;
          unnamed.add('${file.path.replaceAll(r'\', '/')}:$line');
        }
      }
    }
    expect(seen, greaterThanOrEqualTo(20),
        reason: 'the guard still finds the fields it guards');
    expect(unnamed, isEmpty,
        reason: 'give each field a labelText, or name it with '
            '.namedForReader(...) so it is named after the person types');
  });

  Future<AppDatabase> open(WidgetTester tester, String location,
      {List<Override> overrides = const []}) async {
    final app = await pumpApp(tester,
        overrides: overrides, size: const Size(390, 1400));
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(location);
    await settle(tester);
    return app.db;
  }

  testWidgets('Find in Liked Songs keeps its name after typing',
      (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, '/home/liked');
    await tester.tap(find.text('Find in Liked Songs'));
    await settle(tester);

    await expectNamed(tester, 'Find in Liked Songs');
    await closeApp(tester, db);
    handle.dispose();
  });

  testWidgets('Search keeps its name after typing', (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, '/search');

    await expectNamed(tester, 'What do you want to listen to?');
    // The search waits for the typing to stop before it asks: let that go.
    await settle(tester);
    await closeApp(tester, db);
    handle.dispose();
  });

  testWidgets('Search settings keeps its name after typing', (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, '/settings');

    await expectNamed(tester, 'Search settings');
    await closeApp(tester, db);
    handle.dispose();
  });

  testWidgets('the playlist name keeps its name after typing', (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, '/library');
    await tester.tap(find.byTooltip('Create'));
    await settle(tester);
    await tester.tap(find.text('New playlist'));
    await settle(tester);

    await expectNamed(tester, 'Playlist name');
    await closeApp(tester, db);
    handle.dispose();
  });

  testWidgets('the instant-play address keeps its name after typing',
      (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, '/settings/server', overrides: [
      fetchServiceProvider.overrideWith((ref) async => null),
    ]);
    await tester.scrollUntilVisible(find.text('Type'), 200,
        scrollable: find.byType(Scrollable).first);
    await tester.tap(find.text('Type'));
    await settle(tester);

    await expectNamed(tester, 'Instant-play address');
    await closeApp(tester, db);
    handle.dispose();
  });
}
