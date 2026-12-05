// The big Play button (playlist and album pages, the mini player, the lyrics) can be pressed by a screen reader (B-166): it was
// announced as a button and could not be pressed, because its own label replaced everything under it, the press included.
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  Future<void> pump(WidgetTester tester, VoidCallback? onPressed) =>
      tester.pumpWidget(
        MaterialApp(
          theme: buildEncoreTheme(EncoreColors.dark(),
              brightness: Brightness.dark),
          home: Scaffold(
              body: Center(
                  child: PlayButton(isPlaying: false, onPressed: onPressed))),
        ),
      );

  testWidgets('a screen reader can press it', (tester) async {
    final handle = tester.ensureSemantics();
    var pressed = 0;
    await pump(tester, () => pressed++);

    final node = tester.getSemantics(find.bySemanticsLabel('Play'));
    expect(node.getSemanticsData().hasAction(SemanticsAction.tap), isTrue);
    tester.semantics.tap(find.semantics.byLabel('Play'));
    await tester.pump();
    expect(pressed, 1);
    handle.dispose();
  });

  testWidgets('and one that cannot play offers no press', (tester) async {
    final handle = tester.ensureSemantics();
    await pump(tester, null);

    final node = tester.getSemantics(find.bySemanticsLabel('Play'));
    expect(node.getSemanticsData().hasAction(SemanticsAction.tap), isFalse);
    handle.dispose();
  });
}
