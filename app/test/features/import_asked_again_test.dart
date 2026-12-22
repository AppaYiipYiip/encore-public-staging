import 'dart:async';

import 'package:encore/app/server_kind.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/settings/import_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/test_app.dart';

void main() {
  setUpAll(loadAppFonts);

  // The look for a download service is made again by itself (no answer, another network). On a plain music server that replaced the whole
  // Import page with a spinner and built it again from nothing.
  testWidgets('looking for the service again keeps what is on the Import page',
      (tester) async {
    var answer = Completer<Uri?>()..complete(null);
    final app = await pumpApp(tester, size: const Size(390, 1800), overrides: [
      serverKindProvider.overrideWithValue(ServerKind.plain),
      fetchServiceProvider.overrideWith((ref) => answer.future),
    ]);
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>('/settings/import'));
    await settle(tester);
    final field = find.byType(TextField).first;
    await tester.showKeyboard(field);
    await tester.enterText(field, 'a list of songs');
    final state = tester.state(find.byType(PortalImportScreen));

    // The next look stays open.
    answer = Completer<Uri?>();
    ProviderScope.containerOf(element).invalidate(fetchServiceProvider);
    await tester.pump();
    await tester.pump();

    expect(find.byType(CircularProgressIndicator), findsNothing);
    expect(tester.state(find.byType(PortalImportScreen)), same(state));
    expect(find.text('a list of songs'), findsOneWidget);

    answer.complete(null);
    await settle(tester);
    await closeApp(tester, app.db);
  });
}
