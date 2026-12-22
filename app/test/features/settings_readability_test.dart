import 'package:encore/app/providers.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/sync_scheduler.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// AUDIT B-52: Settings showed a machine date ("2026-11-06 02:23:40") and a
/// text-size slider a screen reader read as two unrelated numbers ("25%,
/// 100%"): the slider's position in its range, then the text scale.
void main() {
  setUpAll(loadAppFonts);

  Future<AppDatabase> openSettings(WidgetTester tester, String path,
      {List<Override> overrides = const []}) async {
    final app = await pumpApp(tester,
        size: const Size(390, 1800), overrides: overrides);
    GoRouter.of(tester.element(find.byType(Scaffold).first)).go(path);
    await settle(tester);
    return app.db;
  }

  testWidgets('the last sync is a date people read, in their own style',
      (tester) async {
    final at = DateTime(2026, 11, 6, 2, 23, 40);
    final db = await openSettings(tester, '/settings/sync', overrides: [
      syncStatusProvider
          .overrideWith((ref) => Stream.value(SyncStatus(lastSuccessAt: at))),
    ]);

    expect(find.text('2026-11-06 02:23:40'), findsNothing,
        reason: 'a timestamp is not a date a person reads');
    expect(find.text('Nov 6, 2026, 2:23 AM'), findsOneWidget,
        reason: 'the same moment, written the way people write dates');
    await closeApp(tester, db);
  });

  testWidgets('the text-size slider reads as one value with its unit',
      (tester) async {
    final handle = tester.ensureSemantics();
    final db = await openSettings(tester, '/settings/lyrics');

    final slider = find.semantics
        .byPredicate((node) => node.getSemanticsData().flagsCollection.isSlider)
        .evaluate()
        .single
        .getSemanticsData();
    expect(slider.value, '100 percent',
        reason: 'one value in the unit the person set, not 25% of the range');
    expect(slider.label, isEmpty,
        reason: 'the drawn percentage is not read a second time');
    expect(tester.getSemantics(find.byType(Slider)).label, 'Text size',
        reason: 'the control is named');
    handle.dispose();
    await closeApp(tester, db);
  });
}
