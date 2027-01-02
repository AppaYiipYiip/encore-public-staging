import 'dart:async';

import 'package:encore/domain/download_card.dart';
import 'package:encore/features/downloads/download_card_presenter.dart';
import 'package:encore/features/downloads/download_card_wiring.dart'
    show PreferencesResultCardStore;
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// docs/design S-95 (P2-29): WHEN the one card is posted, refreshed, switched to its dated form, ended. A recorder stands in for the notification
/// manager: nothing here touches a phone.
class _Sink implements DownloadCardSink {
  bool allowed = true;

  /// When set, the question "may anything be shown?" is not answered until the test completes it (a phone that is slow to say).
  Completer<void>? gate;
  final List<CardPost> posts = [];
  final List<int> cancels = [];

  /// The cards Android would report as still in the shade.
  final Set<int> shownIds = {};

  /// The person swiped a card away (or tapped it): it is gone.
  void dismiss(int id) => shownIds.remove(id);

  @override
  Future<bool> canPost() async {
    await gate?.future;
    return allowed;
  }

  @override
  Future<void> post(CardPost card) async {
    posts.add(card);
    shownIds.add(card.id);
  }

  @override
  Future<void> cancel(int id) async {
    cancels.add(id);
    shownIds.remove(id);
  }

  @override
  Future<bool> isShown(int id) async => shownIds.contains(id);

  List<CardPost> get running => [
        for (final p in posts)
          if (p.kind == CardKind.running) p
      ];
  List<CardPost> get results => [
        for (final p in posts)
          if (p.kind == CardKind.result) p
      ];
}

CardJob _job(
  String key,
  String name, {
  String text = '12 of 217 on this phone · 40 ready on your server',
  int songs = 217,
  int onPhone = 12,
  int ready = 40,
  int inLibrary = 0,
  int failed = 0,
  bool saving = true,
  CardPhase phase = CardPhase.running,
  CardJobKind kind = CardJobKind.download,
  String? importRoute,
  bool starting = false,
  String? importId,
}) {
  final bar = downloadBar(songs: songs, onPhone: onPhone, ready: ready);
  return CardJob(
    key: key,
    name: name,
    text: text,
    songs: songs,
    onPhone: onPhone,
    ready: ready,
    inLibrary: inLibrary,
    failed: failed,
    saving: saving,
    phase: phase,
    kind: kind,
    importRoute: importRoute,
    starting: starting,
    importId: importId,
    progressDone: bar.done,
    progressOf: bar.of,
  );
}

void main() {
  late _Sink sink;
  late DateTime now;
  late DownloadCardPresenter presenter;

  setUp(() {
    sink = _Sink();
    now = DateTime(2026, 11, 24, 9, 3);
    presenter = DownloadCardPresenter(
      sink: sink,
      now: () => now,
      // The tests that look at time say so; the rest do not wait for it.
      minGap: Duration.zero,
    );
  });
  tearDown(() => presenter.dispose());

  group('an import that ends while nobody watches it (N-42)', () {
    late InMemoryResultCardStore memory;
    DownloadCardPresenter run() => DownloadCardPresenter(
        sink: sink, now: () => now, memory: memory, minGap: Duration.zero);
    Future<void> look(DownloadCardPresenter p, List<CardJob> jobs) =>
        p.update(jobs: jobs, foreground: true, pinned: const {}, account: '1');
    CardJob import(CardPhase phase) => _job('import:im_1', 'Prog snob',
        kind: CardJobKind.import,
        phase: phase,
        inLibrary: 214,
        songs: 214,
        importId: 'im_1');

    setUp(() => memory = InMemoryResultCardStore());

    test('ended while the app was not running: one card, then never again',
        () async {
      final first = run();
      await look(first, [import(CardPhase.running)]);
      first.dispose();

      // The app is started again: the first thing it sees is an import that is over.
      final second = run();
      await look(second, [import(CardPhase.ready)]);
      expect(sink.results.map((p) => p.spec.title), ['“Prog snob” is ready']);
      second.dispose();

      final third = run();
      addTearDown(third.dispose);
      await look(third, [import(CardPhase.ready)]);
      expect(sink.results, hasLength(1));
    });

    test('an import that was never seen running is history: no card', () async {
      final p = run();
      addTearDown(p.dispose);
      await look(p, [import(CardPhase.ready)]);
      expect(sink.results, isEmpty);
    });

    test('stopped elsewhere while the Download of its playlist goes on',
        () async {
      final p = run();
      addTearDown(p.dispose);
      final download = _job('pin:playlist:pl_1', 'Prog snob', importId: 'im_1');
      await look(p, [download]);
      await look(p,
          [_job('pin:playlist:pl_1', 'Prog snob'), import(CardPhase.stopped)]);

      expect(sink.results.map((p) => p.spec.title), ['Import stopped']);
    });

    test('an import the Download covered to its end gets no card of its own',
        () async {
      final p = run();
      addTearDown(p.dispose);
      await look(p, [_job('pin:playlist:pl_1', 'Prog snob', importId: 'im_1')]);
      await look(p, [
        const CardJob(
            key: 'pin:playlist:pl_1',
            name: 'Prog snob',
            text: '',
            songs: 214,
            importId: 'im_1',
            importOver: true)
      ]);
      // The Download is removed afterwards and the import's own job comes back, over.
      await look(p, [import(CardPhase.ready)]);

      expect(sink.results, isEmpty);
    });
  });

  group('the permission', () {
    test('with the notification permission refused nothing is posted',
        () async {
      sink.allowed = false;

      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: false);
      await presenter.update(jobs: const [], foreground: true);

      expect(sink.posts, isEmpty);
      expect(sink.cancels, isEmpty,
          reason: 'nothing was shown, so there is nothing to take away');
    });
  });

  group('the live card, while the app is open', () {
    test('it is one card, refreshed in place with the same id, never stacked',
        () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 12)],
          foreground: true);
      await presenter.update(jobs: [
        _job('playlist:p1', 'Prog snob',
            onPhone: 13,
            text: '13 of 217 on this phone · 41 ready on your server')
      ], foreground: true);

      expect(sink.running, hasLength(2));
      expect({for (final p in sink.running) p.id}, {kRunningCardId});
      expect(sink.running.last.spec.body,
          '13 of 217 on this phone · 41 ready on your server');
    });

    test('a look that changes nothing posts nothing', () async {
      final job = _job('playlist:p1', 'Prog snob');
      await presenter.update(jobs: [job], foreground: true);
      await presenter.update(jobs: [job], foreground: true);

      expect(sink.running, hasLength(1));
    });

    test(
        'it is posted with a time to live, so that a killed app leaves no frozen card',
        () async {
      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);

      expect(sink.running.single.timeoutAfter, isNotNull);
      expect(sink.running.single.timeoutAfter, greaterThan(Duration.zero));
      expect(sink.running.single.spec.dated, isFalse);
    });

    test('several downloads are one card on the one id', () async {
      await presenter.update(jobs: [
        _job('playlist:p1', 'Prog snob'),
        _job('playlist:f', 'Fairouz mornings',
            songs: 9, onPhone: 3, ready: 4, text: 'x'),
      ], foreground: true);

      expect(sink.running, hasLength(1));
      expect(sink.running.single.spec.title, '2 downloads');
    });

    test(
        "the bar never goes back when a download's own numbers fall (a retry, older numbers)",
        () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 100, ready: 100)],
          foreground: true);
      await presenter.update(jobs: [
        _job('playlist:p1', 'Prog snob',
            onPhone: 50,
            ready: 50,
            text: '50 of 217 on this phone · waiting for a connection'),
      ], foreground: true);

      expect(sink.running.last.spec.progress, sink.running.first.spec.progress);
    });

    testWidgets(
        'a card nothing changes is refreshed now and then, so that it does not time out while the app is open',
        (tester) async {
      final timed = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: Duration.zero,
        heartbeat: const Duration(seconds: 60),
      );
      await timed
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      expect(sink.running, hasLength(1));

      await tester.pump(const Duration(seconds: 61));
      expect(sink.running, hasLength(2),
          reason: 'the same card posted again with a new time to live');
      expect(
          sink.running.last.spec.signature, sink.running.first.spec.signature);
      await tester.pump(const Duration(seconds: 61));
      expect(sink.running, hasLength(3));
      // Timers still pending when the test body ends fail it: the card ends before then.
      timed.dispose();
    });

    testWidgets(
        'but leaving the app is posted at once, not held back by that pace',
        (tester) async {
      final slow = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: const Duration(seconds: 30),
      );
      final job = _job('playlist:p1', 'Prog snob', songs: 214, ready: 150);
      await slow.update(jobs: [job], foreground: true);
      await slow.update(jobs: [job], foreground: false);

      expect(sink.running, hasLength(2));
      expect(sink.running.last.spec.dated, isTrue);
      slow.dispose();
    });

    testWidgets('cards are not posted faster than the phone allows',
        (tester) async {
      final slow = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: const Duration(seconds: 1),
      );
      await slow.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 1)],
          foreground: true);
      await slow.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 2, text: 'two')],
          foreground: true);
      await slow.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 3, text: 'three')],
          foreground: true);

      expect(sink.running, hasLength(1), reason: 'the others wait their turn');

      now = now.add(const Duration(seconds: 2));
      await tester.pump(const Duration(seconds: 2));
      expect(sink.running, hasLength(2));
      expect(sink.running.last.spec.body, 'three',
          reason: 'the last look is the one that is shown');
      slow.dispose();
    });
  });

  group('the bar of the card does not drop while the card lives', () {
    CardJob a(CardPhase phase, {int onPhone = 10}) =>
        _job('playlist:a', 'Alpha',
            songs: 10,
            onPhone: onPhone,
            ready: onPhone,
            phase: phase,
            saving: phase == CardPhase.running);
    CardJob b({int onPhone = 1, bool starting = false, int songs = 10}) =>
        _job('playlist:b', 'Beta',
            songs: songs, onPhone: onPhone, ready: onPhone, starting: starting);

    test(
        'one of two downloads ends: the card goes on with the other and the bar stays where it was',
        () async {
      // Alpha is all on the phone, Beta at 10 %: the bar of the card is about 55 %.
      await presenter
          .update(jobs: [a(CardPhase.running), b()], foreground: true);
      final before = sink.running.last.spec.progress!;
      expect(before, closeTo(0.55, 0.01));

      // Alpha ends: the card is Beta's alone now, and Beta's own share is 10 %.
      await presenter.update(jobs: [a(CardPhase.ready), b()], foreground: true);

      expect(sink.running.last.spec.title, 'Downloading Beta');
      expect(sink.running.last.spec.progress, greaterThanOrEqualTo(before),
          reason: 'the bar never drops while the card is live');
    });

    test('the same when the first one ends while the app is left', () async {
      await presenter
          .update(jobs: [a(CardPhase.running), b()], foreground: true);
      final before = sink.running.last.spec.progress!;

      await presenter
          .update(jobs: [a(CardPhase.ready), b()], foreground: false);
      await presenter
          .update(jobs: [a(CardPhase.ready), b(onPhone: 2)], foreground: true);

      expect(sink.running.last.spec.dated, isFalse);
      expect(sink.running.last.spec.progress, greaterThanOrEqualTo(before));
    });

    test(
        'the bar stays a bar (not an unfinished one) when the next job is starting',
        () async {
      await presenter.update(jobs: [
        a(CardPhase.running, onPhone: 5),
        b(starting: true, songs: 0, onPhone: 0)
      ], foreground: true);
      final before = sink.running.last.spec.progress;
      expect(before, closeTo(0.50, 0.01));

      await presenter.update(
          jobs: [a(CardPhase.ready), b(starting: true, songs: 0, onPhone: 0)],
          foreground: true);

      expect(sink.running.last.spec.progress, isNotNull,
          reason:
              'a bar that has shown a value does not go back to having no end');
      expect(sink.running.last.spec.progress, lessThanOrEqualTo(0.51),
          reason: 'and it is not full because Alpha ended');
    });

    test(
        'a card that ended while the app was left does not lend its bar to the next one',
        () async {
      await presenter.update(
          jobs: [a(CardPhase.running, onPhone: 9), b(onPhone: 9)],
          foreground: true);
      expect(sink.running.last.spec.progress, closeTo(0.90, 0.01));

      // Both end while the person is away (nobody in front of the app sees it).
      await presenter.update(jobs: [
        a(CardPhase.ready),
        _job('playlist:b', 'Beta',
            songs: 10, onPhone: 10, ready: 10, phase: CardPhase.ready),
      ], foreground: false);

      await presenter.update(jobs: [
        _job('playlist:c', 'Gamma', songs: 10, onPhone: 1, ready: 1),
      ], foreground: true);

      expect(sink.running.last.spec.progress, closeTo(0.10, 0.01));
    });

    test('a new card, once the last job has ended, starts from zero', () async {
      await presenter.update(
          jobs: [a(CardPhase.running, onPhone: 9), b(onPhone: 9)],
          foreground: true);
      expect(sink.running.last.spec.progress, closeTo(0.90, 0.01));
      await presenter.update(jobs: [
        a(CardPhase.ready),
        _job('playlist:b', 'Beta',
            songs: 10, onPhone: 10, ready: 10, phase: CardPhase.ready),
      ], foreground: true);
      expect(sink.cancels, [kRunningCardId],
          reason: 'both ended: the card is over');

      await presenter.update(jobs: [
        _job('playlist:c', 'Gamma', songs: 10, onPhone: 1, ready: 1),
      ], foreground: true);

      expect(sink.running.last.spec.progress, closeTo(0.10, 0.01),
          reason: 'not the floor of the card before');
    });
  });

  group(
      'the same job keeps its bar when it changes from an import to a download',
      () {
    test(
        'pressing Download on a playlist that is still importing does not start the bar again',
        () async {
      CardJob job(String name, {required int done, required int of}) => CardJob(
            key: 'pin:playlist:pl_1',
            name: 'Prog snob',
            text: name,
            songs: 217,
            progressDone: done,
            progressOf: of,
          );
      // The import was a long way on: 69 % of its own bar; the Download's bar is 23 % of the same job.
      await presenter.update(
          jobs: [job('Finding songs: 150 of 217', done: 300, of: 434)],
          foreground: true);
      await presenter.update(
          jobs: [job('12 of 217 on this phone', done: 100, of: 434)],
          foreground: true);

      expect(sink.running, hasLength(2));
      expect(sink.running.last.spec.progress,
          greaterThanOrEqualTo(sink.running.first.spec.progress!));
    });
  });

  group('the app is left', () {
    test(
        'the card becomes the dated card, with no time to live, on the SAME id',
        () async {
      final job =
          _job('playlist:p1', 'Prog snob', songs: 214, onPhone: 12, ready: 150);
      await presenter.update(jobs: [job], foreground: true);
      await presenter.update(jobs: [job], foreground: false);

      final dated = sink.running.last;
      expect(dated.id, sink.running.first.id);
      expect(dated.timeoutAfter, isNull,
          reason:
              'it says when its numbers were true, so freezing leaves it true');
      expect(dated.spec.dated, isTrue);
      expect(dated.spec.title, 'Prog snob is still saving on your server');
      expect(dated.spec.body,
          '150 of 214 were ready at 9:03. Open Encore to see how far it is now.');
    });

    test(
        'while the keep-alive holds, leaving the app keeps the live progress card',
        () async {
      final job = _job('playlist:p1', 'Prog snob');
      await presenter.update(jobs: [job], foreground: true, keepAlive: true);
      await presenter.update(jobs: [job], foreground: false, keepAlive: true);

      final live = sink.running.last;
      expect(live.id, kRunningCardId);
      expect(live.spec.dated, isFalse);
      expect(live.ongoing, isTrue);
      expect(live.timeoutAfter, isNull);
    });

    test('coming back brings the live card back on the same id', () async {
      final job = _job('playlist:p1', 'Prog snob');
      await presenter.update(jobs: [job], foreground: true);
      await presenter.update(jobs: [job], foreground: false);
      await presenter.update(jobs: [job], foreground: true);

      final ids = [for (final p in sink.running) p.id];
      expect(ids, [kRunningCardId, kRunningCardId, kRunningCardId]);
      expect(sink.running.last.spec.dated, isFalse);
      expect(sink.running.last.timeoutAfter, isNotNull);
      expect(sink.cancels, isEmpty,
          reason: 'replaced in place, never taken away and put back');
    });

    test(
        'the dated card is refreshed while the phone lets the app run, and says its time',
        () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', songs: 214, ready: 150)],
          foreground: false);
      now = DateTime(2026, 11, 24, 9, 30);
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', songs: 214, ready: 180)],
          foreground: false);

      expect(sink.running.last.spec.body,
          '180 of 214 were ready at 9:30. Open Encore to see how far it is now.');
    });

    test('the same numbers a minute later are not a new card', () async {
      final job = _job('playlist:p1', 'Prog snob', songs: 214, ready: 150);
      await presenter.update(jobs: [job], foreground: false);
      now = DateTime(2026, 11, 24, 9, 4);
      await presenter.update(jobs: [job], foreground: false);

      expect(sink.running, hasLength(1),
          reason: '"150 of 214 were ready at 9:03" is still true');
    });

    test('no live reason and no timer outside the app', () async {
      await presenter.update(jobs: [
        _job('playlist:p1', 'Prog snob',
            text:
                '12 of 217 on this phone · your server is resting until 21:40'),
      ], foreground: false);

      final said =
          '${sink.running.single.spec.title} ${sink.running.single.spec.body}';
      expect(said, isNot(contains('resting')));
      expect(said, isNot(contains('waiting')));
    });

    test('a download the server is done with has no card outside the app',
        () async {
      final job = _job('playlist:p1', 'Prog snob', saving: false, ready: 217);
      await presenter.update(jobs: [job], foreground: true);
      await presenter.update(jobs: [job], foreground: false);

      expect(sink.cancels, [kRunningCardId]);
    });

    testWidgets(
        'leaving the app takes the refreshing timer itself away, not only what it would post',
        (tester) async {
      final timed = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: Duration.zero,
        heartbeat: const Duration(seconds: 60),
      );
      final job = _job('playlist:p1', 'Prog snob');
      await timed.update(jobs: [job], foreground: true);
      await timed.update(jobs: [job], foreground: false);
      await tester.pump();
      expect(sink.running.last.spec.dated, isTrue);

      // The presenter is NOT disposed here on purpose: a periodic timer still alive when the test ends fails it ("A Timer is still pending").
    });

    testWidgets(
        'a card that was live and is then left is not refreshed again outside the app',
        (tester) async {
      final timed = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: Duration.zero,
        heartbeat: const Duration(seconds: 60),
      );
      final job = _job('playlist:p1', 'Prog snob');
      await timed.update(jobs: [job], foreground: true);
      await timed.update(jobs: [job], foreground: false);
      final before = sink.running.length;
      expect(before, 2, reason: 'the live card, then the dated one');

      await tester.pump(const Duration(minutes: 5));

      expect(sink.running, hasLength(before),
          reason:
              'no beat outside the app: the dated card is not posted again');
    });

    testWidgets(
        'a beat that falls due while the phone is still answering about the dated card posts nothing',
        (tester) async {
      final timed = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: Duration.zero,
        heartbeat: const Duration(seconds: 60),
      );
      final job = _job('playlist:p1', 'Prog snob');
      await timed.update(jobs: [job], foreground: true);
      sink.gate = Completer<void>();
      final leaving = timed.update(jobs: [job], foreground: false);

      // The live card's timer is still armed (the dated card has not gone out yet) and falls due.
      await tester.pump(const Duration(seconds: 61));
      sink.gate!.complete();
      await leaving;
      await tester.pump();

      expect(sink.running, hasLength(2),
          reason: 'the live card and the dated card, and no beat in between');
    });

    testWidgets('there is no refreshing timer outside the app', (tester) async {
      final timed = DownloadCardPresenter(
        sink: sink,
        now: () => now,
        minGap: Duration.zero,
        heartbeat: const Duration(seconds: 60),
      );
      await timed
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: false);
      final before = sink.running.length;

      await tester.pump(const Duration(minutes: 5));
      expect(sink.running, hasLength(before));
      timed.dispose();
    });
  });

  group('a job is over', () {
    test('the running card goes and one result card takes its place, once',
        () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 214, ready: 214)],
          foreground: true);
      final done = [
        _job('playlist:p1', 'Prog snob',
            onPhone: 217, ready: 217, phase: CardPhase.ready, saving: false),
      ];
      await presenter.update(jobs: done, foreground: true);
      await presenter.update(jobs: done, foreground: true);

      expect(sink.cancels, [kRunningCardId]);
      expect(sink.results, hasLength(1));
      expect(sink.results.single.spec.title, 'Prog snob is ready offline');
      expect(sink.results.single.id, isNot(kRunningCardId));
      expect(sink.results.single.id, kResultCardId);
    });

    test('a result card is posted in the background too, and is not timed out',
        () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 214, ready: 214)],
          foreground: false);
      await presenter.update(jobs: [
        _job('playlist:p1', 'Prog snob',
            onPhone: 217, ready: 217, phase: CardPhase.ready, saving: false),
      ], foreground: false);

      expect(sink.results, hasLength(1));
      expect(sink.results.single.timeoutAfter, isNull);
    });

    test(
        'a download the person removed leaves no card and takes the running card away',
        () async {
      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      await presenter.update(jobs: const [], foreground: true);

      expect(sink.results, isEmpty);
      expect(sink.cancels, [kRunningCardId]);
    });

    test(
        "N-39: a Download the person stopped: the running card goes and ONE quiet card takes its place, once, with no button",
        () async {
      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      final stopped = [
        _job('playlist:p1', 'Prog snob',
            text: 'Stopped · 12 of 217 on this phone',
            phase: CardPhase.stopped),
      ];
      await presenter.update(jobs: stopped, foreground: true);
      await presenter.update(jobs: stopped, foreground: true);
      await presenter.update(jobs: stopped, foreground: false);

      expect(sink.cancels, [kRunningCardId],
          reason:
              'the running card is taken away once; a stopped job runs nothing, in front or not');
      expect(sink.results, hasLength(1));
      final card = sink.results.single;
      expect(card.spec.title, 'Prog snob is stopped');
      expect(card.spec.body,
          '12 of 217 stay on this phone. Resume continues from there.');
      expect(card.id, kResultCardId);
      expect(card.timeoutAfter, isNull);
      expect(card.spec.progress, isNull,
          reason: 'a result card has no bar and no Stop to press');
      expect(card.spec.dated, isFalse);
      expect(sink.running.length, 1, reason: 'only the first running card');
    });

    test(
        "N-39: a stopped download that is still stopped when the app comes back posts nothing, and Resume posts nothing",
        () async {
      final stopped = _job('playlist:p1', 'Prog snob',
          text: 'Stopped · 12 of 217 on this phone', phase: CardPhase.stopped);
      // The app starts with the download already stopped.
      await presenter.update(jobs: [stopped], foreground: true);
      expect(sink.posts, isEmpty);

      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      expect(sink.results, isEmpty,
          reason: 'Resume ends nothing: the live card is back');
      expect(sink.running, hasLength(1));
    });
  });

  group('a download that the back-off tries again', () {
    test('the "some did not come" card is posted once, not per back-off round',
        () async {
      // One download of a plain music server and one of an Encore server (its
      // line has the server stage too): both go partly, then queued again by
      // the back-off, then partly again with the same songs.
      final running = [
        _job('playlist:p1', 'Prog snob'),
        _job('playlist:p2', 'Rainy day', songs: 10, onPhone: 4, ready: 6),
      ];
      final partly = [
        _job('playlist:p1', 'Prog snob',
            text: '12 of 217 downloaded • some did not come',
            phase: CardPhase.partly,
            failed: 2),
        _job('playlist:p2', 'Rainy day',
            text: '4 of 10 on this phone · 2 did not come',
            songs: 10,
            onPhone: 4,
            ready: 6,
            phase: CardPhase.partly,
            failed: 2),
      ];

      await presenter.update(jobs: running, foreground: true);
      await presenter.update(jobs: partly, foreground: true);
      expect(sink.results, hasLength(1));

      await presenter.update(jobs: running, foreground: true);
      await presenter.update(jobs: partly, foreground: true);

      expect(sink.results, hasLength(1),
          reason: 'the same downloads, the same failures: one result, not '
              'one per back-off round');

      // Dismissed, the same failure still is no news.
      sink.dismiss(kResultCardId);
      await presenter.update(jobs: running, foreground: true);
      await presenter.update(jobs: partly, foreground: true);
      expect(sink.results, hasLength(1));
    });

    test('a download that completes later still says ready', () async {
      final running = _job('playlist:p1', 'Prog snob');
      final partly =
          _job('playlist:p1', 'Prog snob', phase: CardPhase.partly, failed: 2);
      final ready = _job('playlist:p1', 'Prog snob',
          onPhone: 217, ready: 217, phase: CardPhase.ready, saving: false);

      await presenter.update(jobs: [running], foreground: true);
      await presenter.update(jobs: [partly], foreground: true);
      await presenter.update(jobs: [running], foreground: true);
      await presenter.update(jobs: [ready], foreground: true);

      expect(sink.results, hasLength(2),
          reason: 'a completion is news, even after "some did not come"');
      expect(sink.results.last.spec.title, 'Prog snob is ready offline');
    });

    test('the same list downloaded again is a new story', () async {
      final running = [_job('playlist:p1', 'Prog snob')];
      final failed = [
        _job('playlist:p1', 'Prog snob',
            phase: CardPhase.partly, failed: 2, onPhone: 12),
      ];
      await presenter.update(jobs: running, foreground: true);
      await presenter.update(jobs: failed, foreground: true);
      expect(sink.results, hasLength(1));

      // The person removes the download...
      await presenter.update(
          jobs: const [], foreground: true, pinned: const {});
      // ...and downloads the same list again, which fails the same way.
      await presenter.update(jobs: running, foreground: true);
      await presenter.update(jobs: failed, foreground: true);

      expect(sink.results, hasLength(2),
          reason: 'a new download of the same list is its own story, even '
              'when it ends the same way');
    });
  });

  group(
      'the app started again tells nothing twice (the user: it must never nag)',
      () {
    late InMemoryResultCardStore memory;
    setUp(() => memory = InMemoryResultCardStore());

    /// One run of the app: the first look sees the downloads as still running (the server has not answered), a later one how they stand.
    Future<void> openApp(List<CardJob> ended) async {
      final run = DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);
      await run.update(jobs: [
        for (final job in ended) _job(job.key, job.name, songs: job.songs),
      ], foreground: true);
      await run.update(jobs: ended, foreground: true);
      run.dispose();
    }

    CardJob partly(String key, {int failed = 2, int onPhone = 8}) =>
        _job(key, 'List $key',
            songs: 10,
            onPhone: onPhone,
            ready: onPhone,
            failed: failed,
            phase: CardPhase.partly,
            saving: false);

    CardJob readyJob(String key) => _job(key, 'List $key',
        songs: 10,
        onPhone: 10,
        ready: 10,
        phase: CardPhase.ready,
        saving: false);

    CardJob stopped(String key) => _job(key, 'List $key',
        songs: 10, onPhone: 4, ready: 4, phase: CardPhase.stopped);

    test('a swiped card stays away, for failures and for a stopped download',
        () async {
      final ended = [
        partly('playlist:a'),
        partly('playlist:b'),
        partly('playlist:c'),
        stopped('playlist:d'),
      ];
      await openApp(ended);
      expect(sink.results, hasLength(1),
          reason: 'several playlists make one notification');
      sink.dismiss(kResultCardId);

      await openApp(ended);
      await openApp([partly('playlist:a', onPhone: 9), ...ended.skip(1)]);

      expect(sink.results, hasLength(1));
    });

    test('a song that failed since is told, once', () async {
      await openApp([partly('playlist:a', failed: 2)]);
      sink.dismiss(kResultCardId);

      await openApp([partly('playlist:a', failed: 3)]);
      sink.dismiss(kResultCardId);
      await openApp([partly('playlist:a', failed: 3)]);
      await openApp([partly('playlist:a', failed: 1)]);

      expect(sink.results, hasLength(2));
      expect(sink.results.last.spec.title, contains('3'));
    });

    test('a later failure is told after songs that had failed did come',
        () async {
      await openApp([partly('playlist:a', failed: 3)]);
      await openApp([partly('playlist:a', failed: 1)]);
      sink.dismiss(kResultCardId);
      await openApp([partly('playlist:a', failed: 2)]);

      expect(sink.results, hasLength(2));
    });

    test(
        'a download missing from a look is not forgotten: only a removed one is',
        () async {
      final run = DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);
      const key = 'pin:playlist:a';
      final running = _job(key, 'Alpha', songs: 10);
      final ended = partly(key);
      Future<void> look(List<CardJob> jobs, {Set<String>? pinned}) =>
          run.update(jobs: jobs, foreground: true, pinned: pinned);

      await look([running], pinned: {key});
      await look([ended], pinned: {key});
      sink.dismiss(kResultCardId);
      // A list that is loading again: the job is away for a look.
      await look(const []);
      await look(const [], pinned: {key});
      await look([running], pinned: {key});
      await look([ended], pinned: {key});
      expect(sink.results, hasLength(1));

      await look(const [], pinned: const {});
      await look([running], pinned: {key});
      await look([ended], pinned: {key});
      run.dispose();
      expect(sink.results, hasLength(2));
    });

    test('what was told is kept on the phone, also when the card is forgotten',
        () async {
      SharedPreferences.setMockInitialValues({});
      final store = PreferencesResultCardStore();

      await store.writeTold({'pin:playlist:a': 'partly:2'});
      await store.clear();

      expect(await PreferencesResultCardStore().readTold(),
          {'pin:playlist:a': 'partly:2'});
    });

    test('a new failure is told after everything came without a result card',
        () async {
      await openApp([partly('playlist:a', failed: 2)]);
      sink.dismiss(kResultCardId);

      // The songs came while the app was closed: the first look already sees
      // the download complete, so no "it ran and ended" is ever seen.
      final run = DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);
      await run.update(
          jobs: [readyJob('playlist:a')],
          foreground: true,
          pinned: const {'playlist:a'});
      run.dispose();
      await openApp([partly('playlist:a', failed: 2)]);

      expect(sink.results, hasLength(2));
    });

    test('a swiped card does not come back inside the next one after a restart',
        () async {
      await openApp([partly('playlist:a')]);
      // Started again with the card still in the shade, and nothing new to say.
      final run = DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);
      final running = _job('playlist:b', 'List playlist:b', songs: 10);
      await run.update(
          jobs: [_job('playlist:a', 'List playlist:a', songs: 10), running],
          foreground: true);
      await run.update(jobs: [partly('playlist:a'), running], foreground: true);
      sink.dismiss(kResultCardId);

      await run.update(
          jobs: [partly('playlist:a'), partly('playlist:b')], foreground: true);
      run.dispose();

      expect(sink.results, hasLength(2));
      expect(sink.results.last.spec.expanded, isNull,
          reason: 'one result, not the swiped one again beside it');
      expect(sink.results.last.spec.title, contains('List playlist:b'));
    });

    test('each account on the phone keeps its own memory of what was told',
        () async {
      // Both accounts have the same Liked Songs key.
      const liked = 'pin:liked:liked';
      final run = DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);
      Future<void> fails(String account, int failed) async {
        await run.update(
            jobs: [_job(liked, 'Liked Songs', songs: 10)],
            foreground: true,
            pinned: const {liked},
            account: account);
        await run.update(
            jobs: [partly(liked, failed: failed)],
            foreground: true,
            pinned: const {liked},
            account: account);
        sink.dismiss(kResultCardId);
      }

      // The other account has other downloads, and none of this one's.
      Future<void> look(String account, Set<String> pinned) => run.update(
          jobs: const [], foreground: true, pinned: pinned, account: account);

      await fails('1', 2);
      await look('2', const {});
      await fails('2', 1);
      expect(sink.results, hasLength(2),
          reason: "the second account is not silenced by the first one's");
      await look('1', const {liked});
      await fails('1', 2);
      expect(sink.results, hasLength(2),
          reason: 'and switching back says nothing twice');
      run.dispose();
    });

    test('a finished download is told once', () async {
      final done = _job('playlist:a', 'Alpha',
          songs: 10,
          onPhone: 10,
          ready: 10,
          phase: CardPhase.ready,
          saving: false);
      await openApp([done]);
      sink.dismiss(kResultCardId);
      await openApp([done]);

      expect(sink.results, hasLength(1));
    });
  });

  group('what ended is ONE card', () {
    CardJob ready(String key, String name,
            {int songs = 10, int onPhone = 10}) =>
        _job(key, name,
            songs: songs,
            onPhone: onPhone,
            ready: onPhone,
            phase: CardPhase.ready,
            saving: false);

    test('five playlists that finish together make one card, not five',
        () async {
      await presenter.update(jobs: [
        for (var i = 0; i < 5; i++) _job('playlist:p$i', 'List $i', songs: 217)
      ], foreground: true);

      await presenter.update(jobs: [
        for (var i = 0; i < 5; i++)
          ready('playlist:p$i', 'List $i', songs: 217, onPhone: 217)
      ], foreground: true);

      expect(sink.results, hasLength(1),
          reason: 'one card for the one look, not one per playlist');
      final card = sink.results.single;
      expect(card.id, kResultCardId, reason: 'one fixed id');
      expect(card.spec.title, '5 downloads are ready offline');
      expect(card.spec.body, '1085 songs are on this phone.');
      expect(card.spec.expanded!.split('\n'), hasLength(5),
          reason: 'pulled open it still names every job');
    });

    test(
        'a second look adds to the card on screen: nothing of the first is lost or counted twice',
        () async {
      await presenter.update(
          jobs: [_job('playlist:a', 'Alpha', songs: 10)], foreground: true);
      await presenter
          .update(jobs: [ready('playlist:a', 'Alpha')], foreground: true);
      expect(sink.results.single.spec.title, 'Alpha is ready offline');

      await presenter.update(jobs: [
        ready('playlist:a', 'Alpha'),
        _job('playlist:b', 'Beta', songs: 20),
      ], foreground: true);
      await presenter.update(jobs: [
        ready('playlist:a', 'Alpha'),
        ready('playlist:b', 'Beta', songs: 20, onPhone: 20),
      ], foreground: true);

      expect(sink.results, hasLength(2),
          reason: 'the second look replaces the one card, it does not stack');
      final card = sink.results.last;
      expect(card.id, kResultCardId);
      expect(card.spec.title, '2 downloads are ready offline');
      expect(card.spec.body, '30 songs are on this phone.',
          reason: 'both jobs: 10 + 20, not 20 and not 40');
    });

    test('one job keeps its own words', () async {
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', songs: 217)],
          foreground: true);
      await presenter.update(
          jobs: [ready('playlist:p1', 'Prog snob', songs: 217, onPhone: 217)],
          foreground: true);

      final card = sink.results.single;
      expect(card.id, kResultCardId);
      expect(card.spec.title, 'Prog snob is ready offline');
      expect(card.spec.body, '217 songs are on this phone.');
      expect(card.spec.expanded, isNull,
          reason: 'one job: nothing to pull open');
    });

    test('an import that could not bring every song counts them as not come',
        () async {
      await presenter.update(jobs: [
        _job('import:i1', 'Road trip', kind: CardJobKind.import, songs: 10),
        _job('playlist:p1', 'Prog snob', songs: 5),
      ], foreground: true);
      await presenter.update(jobs: [
        _job('import:i1', 'Road trip',
            kind: CardJobKind.import,
            songs: 10,
            inLibrary: 4,
            phase: CardPhase.ready,
            saving: false),
        ready('playlist:p1', 'Prog snob', songs: 5, onPhone: 5),
      ], foreground: true);

      final card = sink.results.single;
      expect(card.spec.title, '2 downloads and imports finished');
      expect(card.spec.body,
          '9 of 15 are in. 6 did not come. Tap to see each one.');
    });

    test(
        'a card still in the shade after the app restarts is added to, not replaced',
        () async {
      final memory = InMemoryResultCardStore();
      DownloadCardPresenter run() => DownloadCardPresenter(
          sink: sink, now: () => now, minGap: Duration.zero, memory: memory);

      final first = run();
      await first.update(jobs: [
        _job('playlist:a', 'Alpha', songs: 10),
        _job('playlist:b', 'Beta', songs: 20),
      ], foreground: true);
      await first.update(jobs: [
        ready('playlist:a', 'Alpha', songs: 10),
        ready('playlist:b', 'Beta', songs: 20, onPhone: 20),
      ], foreground: true);
      first.dispose();
      expect(sink.results.last.spec.title, '2 downloads are ready offline');

      // The app is killed and started again; its card is still in the shade.
      final second = run();
      await second.update(jobs: [
        ready('playlist:a', 'Alpha', songs: 10),
        ready('playlist:b', 'Beta', songs: 20, onPhone: 20),
        _job('playlist:c', 'Gamma', songs: 5),
      ], foreground: true);
      await second.update(jobs: [
        ready('playlist:a', 'Alpha', songs: 10),
        ready('playlist:b', 'Beta', songs: 20, onPhone: 20),
        ready('playlist:c', 'Gamma', songs: 5, onPhone: 5),
      ], foreground: true);
      second.dispose();

      expect(sink.results.last.spec.title, '3 downloads are ready offline',
          reason: 'the two the card already named are not lost');
      expect(sink.results.last.spec.body, '35 songs are on this phone.');
    });

    test(
        'tapping it opens one sensible place when the jobs open different pages',
        () async {
      CardJob import(String key, String name, String route,
              {CardPhase phase = CardPhase.running, int songs = 10}) =>
          _job(key, name,
              kind: CardJobKind.import,
              importRoute: route,
              songs: songs,
              inLibrary: phase == CardPhase.ready ? songs : 0,
              onPhone: 0,
              ready: 0,
              phase: phase,
              saving: false);

      await presenter.update(jobs: [
        import('import:i1', 'Road trip', '/library/playlist/pl_a'),
        import('import:i2', 'Mix', '/library/playlist/pl_b'),
      ], foreground: true);
      await presenter.update(jobs: [
        import('import:i1', 'Road trip', '/library/playlist/pl_a',
            phase: CardPhase.ready),
        import('import:i2', 'Mix', '/library/playlist/pl_b',
            phase: CardPhase.ready),
      ], foreground: true);

      expect(sink.results.single.spec.route, '/settings/import',
          reason: 'two different playlist pages: the import page is the one '
              'place that shows both');
    });

    test('a dismissed card is not brought back by the next result', () async {
      await presenter.update(
          jobs: [_job('playlist:a', 'Alpha', songs: 10)], foreground: true);
      await presenter
          .update(jobs: [ready('playlist:a', 'Alpha')], foreground: true);
      sink.dismiss(kResultCardId);

      await presenter.update(jobs: [
        ready('playlist:a', 'Alpha'),
        _job('playlist:b', 'Beta', songs: 20),
      ], foreground: true);
      await presenter.update(jobs: [
        ready('playlist:a', 'Alpha'),
        ready('playlist:b', 'Beta', songs: 20, onPhone: 20),
      ], foreground: true);

      final card = sink.results.last;
      expect(card.spec.title, 'Beta is ready offline',
          reason: 'the dismissed card is gone: only the new result is named');
      expect(card.spec.body, '20 songs are on this phone.');
    });
  });

  group('the card ends', () {
    test('dispose cancels what waits and posts nothing more', () async {
      await presenter
          .update(jobs: [_job('playlist:p1', 'Prog snob')], foreground: true);
      presenter.dispose();
      final before = sink.posts.length;
      await presenter.update(
          jobs: [_job('playlist:p1', 'Prog snob', onPhone: 50)],
          foreground: true);

      expect(sink.posts, hasLength(before));
    });
  });
}
