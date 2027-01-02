import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/import/encore_import_screen.dart';
import 'package:encore/features/import/import_watch.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

/// REQ-IMP-07: an import with no change for 30 minutes says so under its counts, and its Stop stays.
const _job = EncoreImport(
  id: 'im_1',
  name: 'Prog snob',
  source: 'youtube',
  state: 'running',
  total: 217,
  matched: 117,
  unmatched: 3,
  pending: 97,
  kept: 0,
  playlistId: 'pl_1',
  createdAtMs: 0,
);

class _Watch extends ImportWatch {
  @override
  ImportWatchState build() =>
      const ImportWatchState(imports: [_job], stalled: {'im_1'});
}

void main() {
  testWidgets('a stalled import says so once, beside its Stop', (tester) async {
    await tester.pumpWidget(ProviderScope(
      overrides: [
        encoreImportsProvider.overrideWith((ref) => Stream.value([_job])),
        importWatchProvider.overrideWith(_Watch.new),
      ],
      child: MaterialApp(
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        home: const EncoreImportScreen(),
      ),
    ));
    await tester.pump();
    await tester.scrollUntilVisible(find.text('Stop'), 200,
        scrollable: find.byType(Scrollable).first);

    expect(
        find.text(
            'No change for 30 minutes. Your server may still be working.'),
        findsOneWidget);
    expect(find.text('Stop'), findsOneWidget);
  });
}
