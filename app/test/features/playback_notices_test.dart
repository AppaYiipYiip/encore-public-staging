// What the player says reaches the person every time it is said (B-164): the second "Can't reach your server" showed nothing, because
// a provider tells its listeners only of a value that differs from the last one, and the same constant message is the same value.
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

void main() {
  testWidgets('the same message said twice is shown twice', (tester) async {
    final app = await pumpApp(tester);
    const words =
        "Can't reach your server yet. Check your connection and try again.";

    app.facade.emitNotice(const PlaybackNotice(words, isError: true));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text(words), findsOneWidget);

    // Long enough for it to leave the screen.
    await tester.pump(const Duration(seconds: 6));
    await tester.pump(const Duration(seconds: 1));
    await tester.pump(const Duration(seconds: 1));
    expect(find.text(words), findsNothing);

    app.facade.emitNotice(const PlaybackNotice(words, isError: true));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 500));
    expect(find.text(words), findsOneWidget,
        reason: 'a second press deserves the same answer, not silence');

    await tester.pump(const Duration(seconds: 6));
    await tester.pump(const Duration(seconds: 1));
    await closeApp(tester, app.db);
  });
}
