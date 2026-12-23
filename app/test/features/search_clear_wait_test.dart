import 'package:encore/features/search/search_results.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// Fault C1 (STRANGE 15): type, press the X at once, and the results of the
/// deleted words come back. The field waits 90 ms before it searches
/// (`search_screen.dart:95-99`); the X empties the field and the query
/// (`:158-161`) but does not drop that wait, so the wait's own text is put
/// into the search after the clear.
///
/// Rule 105 (search-7, T 2): WHEN the X is pressed, THEN the wait for the next
/// letter is dropped with it, so the words just cleared never come back.
void main() {
  setUpAll(loadAppFonts);

  Future<void> openSearch(WidgetTester tester) async {
    await tester.tap(find.text('Search').last);
    await settle(tester);
  }

  testWidgets(
    'the X drops the 90 ms wait: the words it cleared never come back into the search',
    (tester) async {
      final app = await pumpApp(tester);
      await openSearch(tester);

      // A first search, so that the X stands.
      await tester.enterText(find.byType(TextField), 'kodama');
      await tester.pump(const Duration(milliseconds: 90));
      expect(
        find.byType(SearchResultsView),
        findsOneWidget,
        reason: 'precondition: the first words are searched',
      );

      // More words, and the X before their 90 ms wait has gone by.
      await tester.enterText(find.byType(TextField), 'kodama zzqqx');
      expect(
        find.byType(SearchResultsView),
        findsOneWidget,
        reason: 'precondition: the wait has not gone by, the last search shows',
      );
      await tester.tap(find.byIcon(Icons.close_rounded));
      await tester.pump();

      expect(
        find.byType(SearchResultsView),
        findsNothing,
        reason: 'the X emptied the field and the query',
      );
      expect(
        tester.widget<TextField>(find.byType(TextField)).controller!.text,
        isEmpty,
      );

      // The wait goes by: it must not put the cleared words back.
      await tester.pump(const Duration(milliseconds: 200));

      expect(
        find.byType(SearchResultsView),
        findsNothing,
        reason: 'the 90 ms wait of the cleared words must be dropped with them',
      );
      expect(find.textContaining('kodama zzqqx'), findsNothing);

      // The catalogue's own 350 ms wait of the first search still runs: let it
      // go by so that nothing is left pending at the end of the test.
      await tester.pump(const Duration(milliseconds: 400));

      await closeApp(tester, app.db);
    },
  );

  testWidgets('after the X, new words are still searched', (tester) async {
    final app = await pumpApp(tester);
    await openSearch(tester);

    await tester.enterText(find.byType(TextField), 'kodama');
    await tester.pump(const Duration(milliseconds: 90));
    await tester.tap(find.byIcon(Icons.close_rounded));
    await tester.pump();

    // Dropping the wait of the cleared words must not stop the next ones.
    await tester.enterText(find.byType(TextField), 'alcest');
    await tester.pump(const Duration(milliseconds: 90));
    await settle(tester);

    expect(find.byType(SearchResultsView), findsOneWidget);
    expect(find.text('Alcest'), findsWidgets);

    await closeApp(tester, app.db);
  });
}
