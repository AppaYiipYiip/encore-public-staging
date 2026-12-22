import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/widgets.dart';
import 'package:encore/features/detail/hero_header.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

/// The shared empty state is drawn by every empty page. Its explanation stays
/// under the title, before the one action, unless the page asks otherwise
/// (an empty playlist above the mini player is the one that does).
void main() {
  Future<void> show(
    WidgetTester tester, {
    bool actionFirst = false,
    TextDirection direction = TextDirection.ltr,
    String title = 'Nothing to show right now',
  }) =>
      tester.pumpWidget(MaterialApp(
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        home: Directionality(
          textDirection: direction,
          child: Scaffold(
            body: EmptyState(
              icon: Icons.cloud_off_rounded,
              title: title,
              message: 'The music catalogue could not be reached.',
              actionLabel: 'Try again',
              onAction: () {},
              actionFirst: actionFirst,
            ),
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

  testWidgets('right to left, the action still follows the words it belongs to',
      (tester) async {
    await show(
      tester,
      actionFirst: true,
      direction: TextDirection.rtl,
      title: 'لا شيء لنعرضه الآن',
    );
    final explanation =
        tester.getRect(find.text('The music catalogue could not be reached.'));
    final action =
        tester.getRect(find.widgetWithText(FilledButton, 'Try again'));

    expect(tester.takeException(), isNull,
        reason: 'an Arabic reading direction lays the state out without error');
    expect(action.bottom, lessThanOrEqualTo(explanation.top),
        reason: 'the action keeps its place above the explanation');
  });

  testWidgets(
      'the empty playlist page keeps its action and words inside one another right to left',
      (tester) async {
    // The compact playlist header: a small cover and the state's action, laid
    // out in an Arabic reading direction.
    await tester.pumpWidget(MaterialApp(
      theme: buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
      home: Directionality(
        textDirection: TextDirection.rtl,
        child: CollectionScaffold(
          title: 'قائمتي',
          art: const SizedBox.shrink(),
          subtitleLines: const [],
          actions: const SizedBox.shrink(),
          slivers: const [
            SliverToBoxAdapter(
              child: EmptyState(
                icon: Icons.queue_music_rounded,
                title: 'أضف أغاني إلى "قائمتي"',
                message: 'استخدم قائمة الثلاث نقاط على أغنية أو ألبوم ثم '
                    '"أضف إلى قائمة التشغيل".',
                actionLabel: 'ابحث عن أغان',
                onAction: _nothing,
                actionFirst: true,
              ),
            ),
          ],
        ),
      ),
    ));

    final state = tester.getRect(find.byType(EmptyState));
    final title = tester.getRect(find.text('أضف أغاني إلى "قائمتي"'));
    final explanation = tester.getRect(find.textContaining('استخدم قائمة'));
    final action =
        tester.getRect(find.widgetWithText(FilledButton, 'ابحث عن أغان'));

    expect(tester.takeException(), isNull,
        reason: 'Arabic words wrap without overflowing');
    for (final part in [title, explanation, action]) {
      expect(part.top, greaterThanOrEqualTo(state.top - 0.5),
          reason: 'no part of the state is cut off above it');
      expect(part.bottom, lessThanOrEqualTo(state.bottom + 0.5),
          reason: 'no part of the state is cut off below it');
    }
    expect(action.bottom, lessThanOrEqualTo(explanation.top),
        reason: 'the action stays above the explanation');
  });
}

void _nothing() {}
