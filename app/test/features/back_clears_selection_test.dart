import 'package:encore/features/common/widgets.dart' show TrackTile;
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

void main() {
  setUpAll(loadAppFonts);

  testWidgets('Back with songs selected clears the selection and stays',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1400));
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go('/home/playlist/pl1');
    await settle(tester);
    await tester.longPress(find.byType(TrackTile).first);
    await settle(tester);
    expect(find.text('1 selected'), findsOneWidget);

    await tester.binding.handlePopRoute();
    await settle(tester);
    expect(find.text('1 selected'), findsNothing);
    expect(find.byType(TrackTile), findsWidgets, reason: 'still on the list');

    // With nothing selected, Back leaves the page as it always did.
    await tester.binding.handlePopRoute();
    await settle(tester);
    expect(find.byType(TrackTile), findsNothing);
    await closeApp(tester, app.db);
  });
}
