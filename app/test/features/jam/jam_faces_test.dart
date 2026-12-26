import 'dart:async';

import 'package:encore/app/power_wiring.dart';
import 'package:encore/core/power.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/jam/jam_server.dart';
import 'package:encore/features/jam/jam_faces.dart';
import 'package:encore/features/jam/jam_faces_model.dart';
import 'package:encore/features/jam/jam_providers.dart';
import 'package:encore/features/player/playback_facade.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../support/fake_jam_server.dart';
import '../../support/test_app.dart';

/// Who is listening, on the Jam page (P4-26): one, two, many, coming and going, pushed off, animations off, and nothing moving when
/// nobody can see it. The controller is a stand-in that shows what the server would say.
class _Shows extends JamController {
  _Shows(this.shown);

  final JamSession shown;

  @override
  JamSession build() => shown;

  void show(JamSession next) => state = next;

  @override
  Future<bool> send(JamCommand command) async => true;
  @override
  Future<void> refresh() async {}
  @override
  void say(String message) {}
}

class _Power implements PowerProbe {
  bool saver = false;

  @override
  Future<PowerReading?> read() async =>
      PowerReading(level: 40, charging: false, powerSave: saver);
}

const _names = [
  'Mia', 'Sara', 'Jon', 'Alex', 'Nina', 'Theo', 'Riley', 'Kim', 'Omar', //
  'Lea', 'Ben', 'Zoe',
];

/// The person who is [n] in [_names]; 0 is this phone's.
String _id(int n) => n == 0 ? 'pn_me' : 'pn_$n';

JamSession _with(List<int> who,
    {bool playing = true, String jam = 'jm_1', Map<int, String>? called}) {
  final shot = snapshot(
    id: jam,
    playing: playing,
    devices: [
      for (final n in who) device(_id(n), n == 0 ? 'dv_me' : 'dv_$n'),
    ],
    names: {
      for (final n in who)
        _id(n): called?[n] ?? (n < _names.length ? _names[n] : 'Guest $n'),
    },
  );
  return inJam(shot);
}

void main() {
  setUpAll(loadAppFonts);
  late _Power power;
  setUp(() {
    SharedPreferences.setMockInitialValues({});
    power = _Power();
  });

  late _Shows jam;

  Future<AppDatabase> open(WidgetTester tester, JamSession session,
      {bool still = false,
      Size size = const Size(390, 844),
      PlaybackSnapshot? playing}) async {
    if (still) {
      tester.platformDispatcher.accessibilityFeaturesTestValue =
          const FakeAccessibilityFeatures(disableAnimations: true);
      addTearDown(
          tester.platformDispatcher.clearAccessibilityFeaturesTestValue);
    }
    final app = await pumpApp(tester, size: size, playing: playing, overrides: [
      jamServerProvider.overrideWith((ref) async => FakeJamServer()),
      jamControllerProvider.overrideWith(() => jam = _Shows(session)),
      powerProbeProvider.overrideWithValue(power),
    ]);
    unawaited(GoRouter.of(tester.element(find.byType(Scaffold).first))
        .push<void>('/home/jam'));
    await settle(tester);
    return app.db;
  }

  JamStageState stage(WidgetTester tester) =>
      tester.state<JamStageState>(find.byType(JamStage, skipOffstage: false));

  Future<void> run(WidgetTester tester, int ms) async {
    for (var t = 0; t < ms; t += 50) {
      await tester.pump(const Duration(milliseconds: 50));
    }
  }

  /// The middle of [n]'s face, in the stage.
  Offset at(WidgetTester tester, int n) => stage(tester)
      .model
      .bodies
      .entries
      .firstWhere((e) => e.key.id == _id(n))
      .value
      .pos;

  Finder name(String text) =>
      find.descendant(of: find.byType(Flow), matching: find.text(text));

  testWidgets('one person: one face, under the song\'s cover', (tester) async {
    final db = await open(tester, _with([0]));
    expect(name('You'), findsOneWidget);
    expect(stage(tester).model.bodies, hasLength(1));
    expect(at(tester, 0).dy, greaterThan(stage(tester).model.centre.dy));
    await closeApp(tester, db);
  });

  testWidgets('two people: two faces together', (tester) async {
    final db = await open(tester, _with([0, 1]));
    await run(tester, 3000);
    expect(name('Sara'), findsOneWidget);
    for (var i = 0; i < 20; i++) {
      await run(tester, 500);
      final apart = (at(tester, 0) - at(tester, 1)).distance;
      expect(apart, inInclusiveRange(64, 80), reason: 'joined, not stacked');
    }
    await closeApp(tester, db);
  });

  for (final many in [4, 7, 9, 32]) {
    testWidgets('$many people: a ring inside the stage, nobody on anybody',
        (tester) async {
      final db = await open(tester, _with([for (var i = 0; i < many; i++) i]));
      await run(tester, 2000);
      final model = stage(tester).model;
      final faces = many <= kJamAllFaces ? many : kJamCrowdFaces + 1;
      expect(model.bodies, hasLength(faces));
      if (many > kJamAllFaces) {
        expect(name('+${many - kJamCrowdFaces}'), findsOneWidget);
      }
      // Once round the ring.
      for (var second = 0; second < 56; second += 2) {
        await run(tester, 2000);
        final places = [for (final b in model.bodies.values) b.pos];
        for (final (i, p) in places.indexed) {
          final half = model.faceSide / 2;
          expect(p.dx, inInclusiveRange(half, model.size.width - half));
          expect(p.dy, inInclusiveRange(half, model.size.height - half - 20));
          for (final q in places.skip(i + 1)) {
            expect((p - q).distance, greaterThan(model.faceSide));
          }
        }
      }
      await closeApp(tester, db);
    });
  }

  testWidgets('somebody joins: they fly in, a splash, and their name is said',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    await run(tester, 1000);
    jam.show(_with([0, 1, 2]));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));
    final model = stage(tester).model;
    expect(find.text('Jon joined'), findsOneWidget);
    expect(model.splashes, hasLength(1));
    expect((at(tester, 2) - model.slot(2)).distance, greaterThan(40),
        reason: 'on the way in');
    await run(tester, 1500);
    expect((at(tester, 2) - model.slot(2)).distance, lessThan(20));
    expect(model.splashes, isEmpty);
    await run(tester, 3000);
    expect(find.text('Jon joined'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('a face going round to its new place does not cross the cover',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    await run(tester, 1000);
    jam.show(_with([0, 1, 2]));
    final model = stage(tester).model;
    final cover = Rect.fromCircle(
        center: model.centre, radius: model.coverSide / 2 * 0.7);
    for (var i = 0; i < 40; i++) {
      await run(tester, 50);
      for (final b in model.bodies.values) {
        expect(cover.contains(b.pos), isFalse, reason: '${b.name} $i');
      }
    }
    await closeApp(tester, db);
  });

  testWidgets('somebody leaves: their face goes out, and it is said',
      (tester) async {
    final db = await open(tester, _with([0, 1, 2]));
    jam.show(_with([0, 2]));
    await tester.pump();
    await tester.pump(const Duration(milliseconds: 50));
    expect(find.text('Sara left'), findsOneWidget);
    expect(stage(tester).model.bodies, hasLength(3), reason: 'still going');
    await run(tester, 1200);
    expect(stage(tester).model.bodies, hasLength(2));
    expect(name('Sara'), findsNothing);
    await closeApp(tester, db);
  });

  testWidgets('somebody who comes back before they are gone has one face',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    jam.show(_with([0]));
    await run(tester, 200);
    jam.show(_with([0, 1]));
    await run(tester, 2000);
    expect(stage(tester).model.bodies, hasLength(2));
    expect(name('Sara'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a newcomer to a crowd is seen', (tester) async {
    final db = await open(tester, _with([for (var i = 0; i < 9; i++) i]));
    jam.show(_with([for (var i = 0; i < 10; i++) i]));
    await run(tester, 1500);
    expect(name('Lea'), findsOneWidget);
    expect(name('+4'), findsOneWidget);
    expect(name('You'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a person keeps their colour, and like names get two letters',
      (tester) async {
    final db = await open(
        tester, _with([0, 1, 2], called: {1: 'Sara', 2: 'Sam', 0: 'Mia'}));
    Color colour(int n) => stage(tester)
        .model
        .bodies
        .values
        .firstWhere((b) => b.person.id == _id(n))
        .colour;
    expect(name('Sa'), findsNWidgets(2));
    expect(name('M'), findsOneWidget);
    final before = [colour(0), colour(2)];
    expect({colour(0), colour(1), colour(2)}, hasLength(3));
    jam.show(_with([0, 2, 3, 4], called: {2: 'Sam', 0: 'Mia'}));
    await run(tester, 1500);
    expect([colour(0), colour(2)], before);
    await closeApp(tester, db);
  });

  testWidgets('animations off: nothing moves and nothing is missing',
      (tester) async {
    final db = await open(tester, _with([0, 1]), still: true);
    final model = stage(tester).model;
    expect(stage(tester).ticking, isFalse);
    expect(tester.binding.transientCallbackCount, 0);
    expect(name('You'), findsOneWidget);
    expect(at(tester, 1), model.slot(1));
    jam.show(_with([0, 1, 2]));
    await tester.pump();
    expect(at(tester, 2), model.slot(2), reason: 'there at once');
    expect(model.splashes, isEmpty);
    expect(find.text('Jon joined'), findsOneWidget);
    jam.show(_with([0, 2]));
    await tester.pump();
    expect(model.bodies, hasLength(2));
    await run(tester, 5000);
    expect(tester.binding.transientCallbackCount, 0);
    await closeApp(tester, db);
  });

  testWidgets('animations on: it moves; turned off while shown, it stops',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    expect(stage(tester).ticking, isTrue);
    final was = at(tester, 0);
    await run(tester, 2000);
    expect(at(tester, 0), isNot(was));
    tester.platformDispatcher.accessibilityFeaturesTestValue =
        const FakeAccessibilityFeatures(disableAnimations: true);
    addTearDown(tester.platformDispatcher.clearAccessibilityFeaturesTestValue);
    await settle(tester);
    expect(stage(tester).ticking, isFalse);
    expect(tester.binding.transientCallbackCount, 0);
    await closeApp(tester, db);
  });

  for (final size in const [Size(360, 640), Size(390, 844), Size(844, 390)]) {
    for (final many in [1, 2, 4, 7]) {
      testWidgets(
          '$many on a ${size.width.round()}x${size.height.round()} screen: every name is whole and in sight',
          (tester) async {
        // With a song on, as in a Jam that plays: the small player takes its place at the bottom.
        final db = await open(tester, _with([for (var i = 0; i < many; i++) i]),
            size: size, playing: samplePlaying());
        await run(tester, 2000);
        final page = tester.getRect(find.ancestor(
            of: find.byType(JamStage), matching: find.byType(ListView)));
        for (var second = 0; second < 20; second++) {
          await run(tester, 1000);
          final area = tester.getRect(find.byType(JamStage));
          for (final word in ['You', ..._names.sublist(1, many)]) {
            final box = tester.getRect(name(word));
            expect(box.bottom, lessThanOrEqualTo(area.bottom), reason: word);
            expect(box.top, greaterThanOrEqualTo(area.top), reason: word);
            expect(box.bottom, lessThanOrEqualTo(page.bottom),
                reason: '$word is under the fold');
          }
          final places = [
            for (final b in stage(tester).model.bodies.values) b.pos
          ];
          for (final (i, p) in places.indexed) {
            for (final q in places.skip(i + 1)) {
              expect((p - q).distance,
                  greaterThan(stage(tester).model.faceSide * 0.9));
            }
          }
        }
        await closeApp(tester, db);
      });
    }
  }

  testWidgets('battery saver: nothing moves and nothing is missing',
      (tester) async {
    power.saver = true;
    final db = await open(tester, _with([0, 1]));
    final model = stage(tester).model;
    expect(stage(tester).ticking, isFalse);
    expect(tester.binding.transientCallbackCount, 0);
    expect(at(tester, 1), model.slot(1));
    jam.show(_with([0, 1, 2]));
    await tester.pump();
    expect(at(tester, 2), model.slot(2), reason: 'there at once');
    await closeApp(tester, db);
  });

  testWidgets('battery saver turned on while shown stops it, and off again',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    expect(stage(tester).ticking, isTrue);
    power.saver = true;
    await tester.pump(const Duration(seconds: 31));
    await settle(tester);
    expect(stage(tester).ticking, isFalse);
    power.saver = false;
    // Coming back to the app is when the person has just changed it.
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.inactive);
    tester.binding.handleAppLifecycleStateChanged(AppLifecycleState.resumed);
    await settle(tester);
    expect(stage(tester).ticking, isTrue);
    await closeApp(tester, db);
  });

  testWidgets('paused music comes to rest, and playing starts it again',
      (tester) async {
    final db = await open(tester, _with([0, 1], playing: false));
    await run(tester, 4000);
    expect(stage(tester).ticking, isFalse);
    expect(tester.binding.transientCallbackCount, 0);
    jam.show(_with([0, 1]));
    await run(tester, 500);
    expect(stage(tester).ticking, isTrue);
    final was = at(tester, 0);
    await run(tester, 2000);
    expect(at(tester, 0), isNot(was));
    jam.show(_with([0, 1], playing: false));
    await run(tester, 4000);
    expect(stage(tester).ticking, isFalse);
    await closeApp(tester, db);
  });

  testWidgets('turned sideways while paused, the faces follow the cover',
      (tester) async {
    final db = await open(tester, _with([0, 1, 2], playing: false));
    await run(tester, 4000);
    expect(stage(tester).ticking, isFalse);
    tester.view.physicalSize = const Size(844, 390) * 3;
    await run(tester, 1000);
    final model = stage(tester).model;
    expect(model.size.width, greaterThan(600));
    for (var n = 0; n < 3; n++) {
      expect((at(tester, n) - model.slot(n)).distance, lessThan(2));
    }
    await closeApp(tester, db);
  });

  testWidgets('nothing ticks under the player, or behind another tab',
      (tester) async {
    final db = await open(tester, _with([0, 1]));
    final router = GoRouter.of(tester.element(find.byType(JamStage)));
    unawaited(router.push<void>('/player'));
    await run(tester, 1000);
    expect(stage(tester).ticking, isFalse);
    router.pop();
    await run(tester, 1000);
    expect(stage(tester).ticking, isTrue);
    router.go('/search');
    await run(tester, 1000);
    expect(stage(tester).ticking, isFalse);
    await closeApp(tester, db);
  });

  testWidgets('scrolled out of sight it stops, and starts again in sight',
      (tester) async {
    final db =
        await open(tester, _with([0, 1, 2, 3, 4]), size: const Size(390, 640));
    final page = Scrollable.of(tester.element(find.byType(JamStage))).position;
    page.jumpTo(stage(tester).model.size.height + 10);
    await run(tester, 200);
    expect(stage(tester).ticking, isFalse);
    page.jumpTo(0);
    await run(tester, 200);
    expect(stage(tester).ticking, isTrue);
    await closeApp(tester, db);
  });

  testWidgets('a push downwards takes all the faces off, not the page along',
      (tester) async {
    final db = await open(tester, _with([0, 1, 2]), size: const Size(390, 640));
    final page = Scrollable.of(tester.element(find.byType(JamStage))).position;
    await tester.drag(name('J'), const Offset(0, 140));
    await run(tester, 1500);
    expect(page.pixels, 0);
    final model = stage(tester).model;
    expect(model.hidden, isTrue);
    expect(model.bodies.values.every((b) => b.scale < 0.05), isTrue);
    expect(find.byTooltip('Show faces'), findsOneWidget);
    // Upwards too: the page would scroll that way.
    await tester.tap(find.byTooltip('Show faces'));
    await run(tester, 2500);
    expect(model.hidden, isFalse);
    await tester.drag(name('J'), const Offset(0, -140));
    await run(tester, 500);
    expect(page.pixels, 0);
    expect(model.hidden, isTrue);
    await closeApp(tester, db);
  });

  testWidgets('a small push springs back', (tester) async {
    final db = await open(tester, _with([0, 1, 2], playing: false));
    await run(tester, 3000);
    final was = at(tester, 1);
    final finger = await tester.startGesture(tester.getCenter(name('S')));
    for (var i = 0; i < 5; i++) {
      await finger.moveBy(const Offset(10, 0));
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(at(tester, 1).dx - was.dx, closeTo(50, 1));
    await finger.up();
    await run(tester, 1500);
    expect((at(tester, 1) - was).distance, lessThan(2));
    expect(stage(tester).model.hidden, isFalse);
    await closeApp(tester, db);
  });

  testWidgets('a swipe beside the faces scrolls the page as ever',
      (tester) async {
    final db = await open(tester, _with([0, 1]), size: const Size(390, 640));
    final page = Scrollable.of(tester.element(find.byType(JamStage))).position;
    await tester.dragFrom(const Offset(30, 200), const Offset(0, -150));
    await run(tester, 500);
    expect(page.pixels, greaterThan(50));
    await closeApp(tester, db);
  });

  testWidgets(
      'faces pushed off stay off for that Jam, also in a new app, and not for the next',
      (tester) async {
    var db = await open(tester, _with([0, 1]));
    await tester.tap(find.byTooltip('Hide faces'));
    await run(tester, 1500);
    jam.show(_with([0, 1, 2]));
    await run(tester, 1000);
    expect(stage(tester).model.hidden, isTrue);
    expect(find.text('Jon joined'), findsNothing);
    expect(find.text('Jam · 3 listening'), findsOneWidget);
    await closeApp(tester, db);

    db = await open(tester, _with([0, 1, 2]));
    await run(tester, 1500);
    expect(stage(tester).model.hidden, isTrue);
    jam.show(_with([0, 1], jam: 'jm_2'));
    await run(tester, 1500);
    expect(stage(tester).model.hidden, isFalse);
    expect(find.byTooltip('Hide faces'), findsOneWidget);
    await closeApp(tester, db);
  });

  testWidgets('a screen reader hears who is there', (tester) async {
    final handle = tester.ensureSemantics();
    final db = await open(tester, _with([0, 1]));
    expect(find.bySemanticsLabel('Sara, listening'), findsOneWidget);
    expect(find.bySemanticsLabel('You, listening'), findsOneWidget);
    await closeApp(tester, db);
    handle.dispose();
  });

  test('late frames for a while draw less, then nothing by itself', () {
    final smooth = JamSmoothness();
    const fine = Duration(milliseconds: 8);
    const slow = Duration(milliseconds: 30);
    for (var i = 0; i < 500; i++) {
      // A late one now and then is not a slow phone.
      smooth.frame(fine, i % 3 == 0 ? slow : fine);
    }
    expect(smooth.level, 0);
    for (var i = 0; i < JamSmoothness.window * 2; i++) {
      smooth.frame(fine, slow);
    }
    expect(smooth.level, 2);
    for (var i = 0; i < 500; i++) {
      smooth.frame(fine, fine);
    }
    expect(smooth.level, 2, reason: 'it does not go back and forth');
  });
}
