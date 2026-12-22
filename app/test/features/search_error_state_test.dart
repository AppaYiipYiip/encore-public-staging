import 'package:encore/data/catalogue/catalogue_models.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/common/playability.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:encore/features/search/search_results.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// A search of the phone's library that fails used to print the exception
/// itself and offer nothing to press. A person reads one plain sentence and
/// can ask the same search again.
void main() {
  setUpAll(loadAppFonts);

  testWidgets(
      'a failed library search says it in plain words, never the exception, '
      'and Try again asks the same query again', (tester) async {
    var asks = 0;
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          searchResultsProvider.overrideWith((ref, query) {
            asks++;
            return AsyncError(
                StateError('SqliteException(1): no such table: fts_search'),
                StackTrace.empty);
          }),
          catalogueSearchProvider
              .overrideWith((ref, query) async => CatalogueResults.empty),
          awayCauseProvider.overrideWithValue(null),
        ],
        child: MaterialApp(
          theme: buildEncoreTheme(EncoreColors.dark(),
              brightness: Brightness.dark),
          home: Scaffold(
            body: SearchResultsView(query: 'kodama', onOpen: (_) {}),
          ),
        ),
      ),
    );
    await tester.pump();

    expect(find.textContaining('SqliteException'), findsNothing,
        reason: 'an exception is never for a person to read');
    expect(find.textContaining('no such table'), findsNothing);
    expect(find.text('Search is not working right now'), findsOneWidget);

    await tester.tap(find.text('Try again'));
    await tester.pump();

    expect(asks, 2, reason: 'the same query is asked again, in full');
  });
}
