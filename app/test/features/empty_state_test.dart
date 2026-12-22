import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

/// The shared empty state is drawn by every empty page. Its explanation stays
/// under the title, before the one action, unless the page asks otherwise
/// (an empty playlist above the mini player is the one that does).
void main() {
  Future<void> show(WidgetTester tester, {bool actionFirst = false}) =>
      tester.pumpWidget(MaterialApp(
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        home: Scaffold(
          body: EmptyState(
            icon: Icons.cloud_off_rounded,
            title: 'Nothing to show right now',
            message: 'The music catalogue could not be reached.',
            actionLabel: 'Try again',
            onAction: () {},
            actionFirst: actionFirst,
          ),
        ),
      ));

  testWidgets('by default the explanation comes before the one action',
      (tester) async {
    await show(tester);
    final explanation =
        tester.getRect(find.text('The music catalogue could not be reached.'));
    final action =
        tester.getRect(find.widgetWithText(FilledButton, 'Try again'));

    expect(explanation.bottom, lessThanOrEqualTo(action.top),
        reason: 'the shared widget keeps the order every other page draws');
  });

  testWidgets('a page can ask for the action first', (tester) async {
    await show(tester, actionFirst: true);
    final explanation =
        tester.getRect(find.text('The music catalogue could not be reached.'));
    final action =
        tester.getRect(find.widgetWithText(FilledButton, 'Try again'));

    expect(action.bottom, lessThanOrEqualTo(explanation.top),
        reason: 'only the page that asked gets the action above the words');
  });
}
