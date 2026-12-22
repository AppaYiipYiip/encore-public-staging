import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/repos/request_repository.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/test_app.dart';

/// A request list that cannot be read is not an empty one: Settings > Get new
/// music says the read failed and offers Try again, instead of "Nothing
/// requested yet".
class _BrokenRequests extends RequestRepository {
  // The super constructor's parameter is private (`_db`), so it cannot be a
  // super parameter from this library.
  // ignore: use_super_parameters
  _BrokenRequests(AppDatabase db, int serverId) : super(db, serverId);

  @override
  Stream<List<RequestRow>> watchAll() =>
      Stream.error(StateError('the database is closed'));
}

void main() {
  setUpAll(loadAppFonts);
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets(
      'a failed request list says so and offers Try again, never '
      '"Nothing requested yet"', (tester) async {
    var asked = 0;
    final app = await pumpApp(
      tester,
      size: const Size(390, 1600),
      overrides: [
        requestRepositoryProvider.overrideWith((ref) {
          asked++;
          return _BrokenRequests(ref.watch(databaseProvider),
              ref.watch(activeServerIdProvider).value ?? 1);
        }),
      ],
    );
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/requests'));
    await settle(tester);

    expect(find.text('Nothing requested yet'), findsNothing,
        reason: 'nothing was read, so nothing is known');
    expect(find.text('Your requests could not be read'), findsOneWidget);
    expect(find.text('Try again'), findsOneWidget);

    final before = asked;
    await tester.tap(find.text('Try again'));
    await settle(tester);
    expect(asked, greaterThan(before), reason: 'the list is asked for again');
    await closeApp(tester, app.db);
  });
}
