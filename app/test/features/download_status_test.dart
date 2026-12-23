import 'package:drift/drift.dart' show Value;
import 'package:drift/native.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/encore/encore_models.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/domain/download_line.dart';
import 'package:encore/features/downloads/download_line_providers.dart';
import 'package:encore/features/downloads/download_providers.dart';
import 'package:encore/features/downloads/download_status.dart';
import 'package:encore/features/downloads/keep_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';

import '../support/test_app.dart';

/// The line under a download's title with its two-tone bar, the songs that did not come and Retry (docs/design S-16, S-17; P2-22 parts 2 and 4).
void main() {
  setUpAll(loadAppFonts);

  const target = DownloadTarget.pin(PinTargetType.playlist, 'pl_1');

  KeepFailure failure(String title, String reason, {bool retry = true}) =>
      KeepFailure(
          ref: 'sr_$title',
          title: title,
          artist: 'Artist',
          reason: reason,
          retry: retry);

  Future<List<DownloadTarget>> show(
    WidgetTester tester, {
    DownloadLine? line,
    List<KeepFailure> failures = const [],
    bool showNames = false,
    double textScale = 1,
    DownloadTarget download = target,
  }) async {
    final retried = <DownloadTarget>[];
    final overrides = <Override>[
      downloadLineProvider.overrideWith((ref, t) => line),
      keepFailuresProvider.overrideWith((ref, t) => failures),
      retryDownloadProvider.overrideWithValue((t) async => retried.add(t)),
    ];
    await tester.pumpWidget(ProviderScope(
      overrides: overrides,
      child: MaterialApp(
        theme:
            buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
        builder: (context, child) => MediaQuery(
            data: MediaQuery.of(context)
                .copyWith(textScaler: TextScaler.linear(textScale)),
            child: child!),
        home: Scaffold(
          body: Padding(
            padding: const EdgeInsets.all(16),
            child: DownloadStatus(
                target: download, showNames: showNames, name: 'Mix'),
          ),
        ),
      ),
    ));
    await tester.pump();
    return retried;
  }

  const twoStages = DownloadLine(
    '12 of 217 on this phone · 40 ready on your server',
    phoneFraction: 12 / 217,
    serverFraction: 40 / 217,
    twoStages: true,
  );

  testWidgets('the line and a bar of two tones', (tester) async {
    await show(tester, line: twoStages);

    expect(find.text('12 of 217 on this phone · 40 ready on your server'),
        findsOneWidget);
    final bar = tester.widget<DownloadBar>(find.byType(DownloadBar));
    expect(bar.phoneFraction, closeTo(12 / 217, 1e-9));
    expect(bar.serverFraction, closeTo(40 / 217, 1e-9));
  });

  testWidgets(
      'nothing for a download that is not made, finished, or a plain server\'s',
      (tester) async {
    await show(tester, line: null);
    expect(find.byType(DownloadBar), findsNothing);
    expect(find.byType(Text), findsNothing);

    await show(tester,
        line: const DownloadLine('Downloaded • 9 songs',
            phoneFraction: 1, complete: true, twoStages: true));
    expect(find.byType(DownloadBar), findsNothing);

    await show(tester, line: const DownloadLine('Downloading 4 of 10'));
    expect(find.byType(DownloadBar), findsNothing,
        reason:
            'the line a plain music server has always had keeps its place and its look');
  });

  testWidgets(
      'Retry is offered when asking again can help, and does what it says',
      (tester) async {
    final retried = await show(tester,
        line: const DownloadLine('3 songs did not come',
            failed: 3, canRetry: true, twoStages: true));

    await tester.tap(find.text('Retry'));
    await tester.pump();

    expect(retried, [target]);
  });

  testWidgets('no Retry for songs nobody can get', (tester) async {
    await show(tester,
        line: const DownloadLine('2 songs did not come',
            failed: 2, canRetry: false, twoStages: true));

    expect(find.text('Retry'), findsNothing);
    expect(find.text('2 songs did not come'), findsOneWidget);
  });

  testWidgets(
      'the songs that did not come are named with their reason, three under the row',
      (tester) async {
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('5 songs did not come',
          failed: 5, canRetry: true, twoStages: true),
      failures: [
        failure('Nude', 'YouTube is resting.'),
        failure('Reckoner', 'YouTube is resting.'),
        failure('Weird Fishes', 'Not found.', retry: false),
        failure('Airbag', 'Not found.', retry: false),
        failure('Lucky', 'Not found.', retry: false),
      ],
    );

    expect(find.text('Nude: YouTube is resting.'), findsOneWidget);
    expect(find.text('Weird Fishes: Not found.'), findsOneWidget);
    expect(find.text('Airbag: Not found.'), findsNothing);
    expect(find.text('and 2 more'), findsOneWidget);
    final press = find.ancestor(
        of: find.text('and 2 more'), matching: find.byType(TextButton));
    expect(tester.getSize(press).height, greaterThanOrEqualTo(48));
  });

  testWidgets(
      'and N more opens the download sheet with every failed song named',
      (tester) async {
    final failures = [
      for (var i = 0; i < 25; i++)
        failure('Song $i', 'Not found.', retry: false)
    ];
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('25 songs did not come',
          failed: 25, canRetry: false, twoStages: true),
      failures: failures,
    );

    // Three are named under the row, the rest counted.
    expect(find.text('Song 2: Not found.'), findsOneWidget);
    expect(find.text('Song 3: Not found.'), findsNothing);
    expect(find.text('and 22 more'), findsOneWidget);

    await tester.tap(find.text('and 22 more'));
    await tester.pumpAndSettle();

    // The download's own sheet, with every failed song named and its reason.
    expect(find.text('Song 24: Not found.'), findsOneWidget);
    expect(find.text('Song 0: Not found.'), findsWidgets);
  });

  testWidgets(
      'more failed than the server names: the sheet names all it got and counts the others',
      (tester) async {
    final failures = [
      for (var i = 0; i < 20; i++)
        failure('Song $i', 'Not found.', retry: false)
    ];
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('27 songs did not come',
          failed: 27, canRetry: false, twoStages: true),
      failures: failures,
    );

    await tester.tap(find.text('and 24 more'));
    await tester.pumpAndSettle();

    expect(find.text('Song 19: Not found.'), findsOneWidget);
    expect(find.text('and 7 more'), findsOneWidget);
    expect(
        find.ancestor(
            of: find.text('and 7 more'), matching: find.byType(TextButton)),
        findsNothing,
        reason: 'it counts, it is not a press');
  });

  testWidgets(
      'a failed song with no title is named by its reason alone, in the row and in the sheet',
      (tester) async {
    final failures = [
      for (var i = 0; i < 21; i++) failure('', 'Not found.', retry: false)
    ];
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('21 songs did not come',
          failed: 21, canRetry: false, twoStages: true),
      failures: failures,
    );

    expect(find.text(': Not found.'), findsNothing,
        reason: 'no bare colon is drawn for a song with no title');
    expect(find.text('Not found.'), findsNWidgets(3));

    await tester.tap(find.text('and 18 more'));
    await tester.pumpAndSettle();

    expect(find.text('Not found.'), findsNWidgets(24),
        reason:
            'the three named under the row and all twenty-one in the sheet');
  });

  testWidgets(
      'the sheet opened from the row offers Try again now and retries the download',
      (tester) async {
    final retried = await show(
      tester,
      showNames: true,
      line: const DownloadLine('21 songs did not come',
          failed: 21, canRetry: true, twoStages: true),
      failures: [
        for (var i = 0; i < 21; i++) failure('Song $i', 'YouTube is resting.')
      ],
    );

    await tester.tap(find.text('and 18 more'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Try again now'));
    await tester.pumpAndSettle();

    expect(retried, [target]);
  });

  testWidgets('Keep downloaded closes the sheet and changes nothing',
      (tester) async {
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('21 songs did not come',
          failed: 21, canRetry: false, twoStages: true),
      failures: [for (var i = 0; i < 21; i++) failure('Song $i', 'Not found.')],
    );

    await tester.tap(find.text('and 18 more'));
    await tester.pumpAndSettle();
    await tester.ensureVisible(find.text('Keep downloaded'));
    await tester.tap(find.text('Keep downloaded'));
    await tester.pumpAndSettle();

    expect(find.text('Keep downloaded'), findsNothing);
  });

  testWidgets('no press promises more when the sheet would name nothing',
      (tester) async {
    await show(
      tester,
      showNames: true,
      line: const DownloadLine('5 songs did not come',
          failed: 5, canRetry: true, twoStages: true),
      failures: const [],
    );

    expect(find.text('and 5 more'), findsNothing,
        reason: 'the sheet would name nothing: no press promises it');
  });

  testWidgets('a release row offers no Remove it could not do', (tester) async {
    await show(
      tester,
      download: DownloadTarget.release('cat:1', const ['sr_a', 'sr_b']),
      showNames: true,
      line: const DownloadLine('21 songs did not come',
          failed: 21, canRetry: false, twoStages: true),
      failures: [for (var i = 0; i < 21; i++) failure('Song $i', 'Not found.')],
    );

    await tester.tap(find.text('and 18 more'));
    await tester.pumpAndSettle();

    expect(find.text('Remove download'), findsNothing,
        reason: 'a row that can do nothing is not offered');
  });

  testWidgets('no names and no Retry while the phone waits for a connection',
      (tester) async {
    await show(
      tester,
      showNames: true,
      line: const DownloadLine(
          '3 of 6 on this phone · waiting for a connection',
          twoStages: true),
      failures: [failure('Nude', 'YouTube is resting.')],
    );

    expect(find.text('Nude: YouTube is resting.'), findsNothing);
    expect(find.text('Retry'), findsNothing);
  });

  testWidgets('without names a header stays to its line', (tester) async {
    await show(
      tester,
      line: const DownloadLine('1 song did not come',
          failed: 1, canRetry: true, twoStages: true),
      failures: [failure('Nude', 'YouTube is resting.')],
    );

    expect(find.text('Nude: YouTube is resting.'), findsNothing);
  });

  testWidgets(
      'Retry never stands alone: while songs are still coming, the failures are told on their own line (the owner could not tell why Retry was there)',
      (tester) async {
    await show(
      tester,
      line: const DownloadLine(
          '379 of 684 on this phone · 385 ready on your server',
          phoneFraction: 0.55,
          serverFraction: 0.56,
          failed: 12,
          canRetry: true,
          twoStages: true),
    );

    expect(find.text('12 songs did not come'), findsOneWidget);
    expect(find.text('Retry'), findsOneWidget);
  });

  testWidgets(
      'one failed song is told as "1 song", and the line is not said twice',
      (tester) async {
    await show(
      tester,
      line: const DownloadLine('4 of 10 on this phone · 5 ready on your server',
          failed: 1, canRetry: true, twoStages: true),
    );
    expect(find.text('1 song did not come'), findsOneWidget);

    await show(
      tester,
      line: const DownloadLine('1 song did not come',
          failed: 1, canRetry: true, twoStages: true),
    );
    expect(find.text('1 song did not come'), findsOneWidget,
        reason: 'a line that already says it is not repeated');
  });

  testWidgets('Retry has a name for a screen reader', (tester) async {
    await show(tester,
        line: const DownloadLine('3 songs did not come',
            failed: 3, canRetry: true, twoStages: true));

    expect(find.bySemanticsLabel('Retry the songs that did not come'),
        findsOneWidget);
  });

  testWidgets('at double text size nothing overflows', (tester) async {
    await show(
      tester,
      textScale: 2,
      showNames: true,
      line: const DownloadLine(
          '12 of 217 on this phone · your server is resting until 21:40',
          failed: 4,
          canRetry: true,
          twoStages: true),
      failures: [
        failure('A very long song title that goes on and on',
            'YouTube is resting.'),
        failure('Another one', 'Not found.', retry: false),
      ],
    );

    expect(tester.takeException(), isNull);
  });

  group('what did not come, from both sides', () {
    test(
        'songs from the server and from the phone are named together, the phone ones in plain words',
        () {
      final container = ProviderContainer(overrides: [
        keepProvider.overrideWith(() => _FixedKeep(KeepState(
              supported: true,
              answered: true,
              groups: {
                const KeepGroupKey('playlist', 'pl_1'): KeepGroup(
                  kind: 'playlist',
                  id: 'pl_1',
                  total: 4,
                  ready: 3,
                  keeping: 0,
                  queued: 0,
                  failed: 1,
                  retryable: 1,
                  failures: [failure('Nude', 'YouTube is resting.')],
                ),
              },
            ))),
        phoneFailuresProvider.overrideWith((ref, t) => Stream.value(const [
              FailedSong(
                  ref: 'sr_air',
                  title: 'Airbag',
                  artist: 'Radiohead',
                  error:
                      'FileSystemException: No space left on device, path = /data/user/0/x'),
            ])),
      ]);
      addTearDown(container.dispose);
      container.listen(phoneFailuresProvider(target), (_, __) {});

      return Future<void>.delayed(const Duration(milliseconds: 20), () {
        final names = container.read(keepFailuresProvider(target));

        expect(names.map((f) => '${f.title}: ${f.reason}'), [
          'Nude: YouTube is resting.',
          'Airbag: There is no room on this phone.',
        ]);
        expect(names.map((f) => f.reason).join(' '), isNot(contains('/data/')));
      });
    });
  });

  test(
      'Retry under one download asks the phone only for that download\'s songs',
      () async {
    final db = AppDatabase(NativeDatabase.memory());
    addTearDown(db.close);
    final serverId = await db.into(db.servers).insert(ServersCompanion.insert(
        name: 'T', username: 'u', endpointsJson: '[]', createdAtMs: 0));
    await db.into(db.playlists).insert(
        PlaylistsCompanion.insert(serverId: serverId, id: 'pl_1', name: 'Mix'));
    var position = 0;
    for (final id in ['a', 'b']) {
      await db.into(db.tracks).insert(TracksCompanion.insert(
          serverId: serverId, id: id, title: id, audioKey: const Value('k')));
      await db.into(db.playlistEntries).insert(PlaylistEntriesCompanion.insert(
          serverId: serverId,
          playlistId: 'pl_1',
          position: position++,
          trackId: id));
    }
    final actions = _RecordingActions();
    final container = ProviderContainer(overrides: [
      downloadsRepositoryProvider
          .overrideWithValue(DownloadsRepository(db, serverId)),
      downloadActionsProvider.overrideWithValue(actions),
      keepProvider.overrideWith(
          () => _FixedKeep(const KeepState(supported: true, answered: true))),
    ]);
    addTearDown(container.dispose);

    await container.read(retryDownloadProvider)(target);

    expect(
        actions.retried,
        [
          ['a', 'b']
        ],
        reason: 'the playlist\'s songs, not every failed song on the phone');

    // A catalogue release has no pin of its own: its songs are the ones the
    // phone wrote down.
    await container.read(retryDownloadProvider)(
        DownloadTarget.release('cat:1', const ['r1', 'r2']));
    expect(actions.retried.last, ['r1', 'r2']);
  });
}

class _FixedKeep extends KeepController {
  _FixedKeep(this.initial);

  final KeepState initial;

  @override
  KeepState build() => initial;
}

class _RecordingActions implements DownloadActions {
  final List<List<String>> retried = [];

  @override
  Future<void> retry(Iterable<String> trackIds) async =>
      retried.add(trackIds.toList());

  @override
  Future<void> pin(PinTargetType type, String targetId,
      {AudioQuality? quality, List<String> alongside = const []}) async {}

  @override
  Future<void> unpin(PinTargetType type, String targetId) async {}

  @override
  Future<void> stop(List<PinKey> pins) async {}

  @override
  Future<void> resume(List<PinKey> pins) async {}

  @override
  Future<void> removeAll() async {}
}
