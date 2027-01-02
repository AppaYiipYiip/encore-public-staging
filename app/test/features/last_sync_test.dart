import 'dart:async';

import 'package:encore/data/sync/sync_state_store.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

/// N-17: "Last sync" is what the phone did, also right after the app was started again.
void main() {
  setUpAll(loadAppFonts);

  testWidgets('a sync from before this start is still said after a restart',
      (tester) async {
    final app = await pumpApp(tester, size: const Size(390, 1600));
    await SyncStateStore(app.db, app.serverId).setInt(
        SyncStateStore.lastRunAtMs,
        DateTime(2026, 10, 15, 20, 55).millisecondsSinceEpoch);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/sync'));
    await settle(tester);

    expect(find.text('Last sync'), findsOneWidget);
    expect(find.text('Not yet'), findsNothing);
    expect(find.textContaining('Oct 15'), findsOneWidget);
    await closeApp(tester, app.db);
  });
}
