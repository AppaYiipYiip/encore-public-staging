import 'package:encore/app/orientation_policy.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';

/// QA round 1, R1-4 and R1-5: a phone turned on its side showed a mini player under the system buttons and a cover as wide as the screen.
void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  Future<List<String>> orientationsFor(WidgetTester tester, Size size) async {
    List<String>? chosen;
    tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'SystemChrome.setPreferredOrientations') {
        chosen = (call.arguments as List).cast<String>();
      }
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null));
    await tester.pumpWidget(MediaQuery(
      data: MediaQueryData(size: size),
      child: const OrientationPolicy(child: SizedBox.shrink()),
    ));
    return chosen ?? const [];
  }

  testWidgets('a phone stays upright', (tester) async {
    final chosen = await orientationsFor(tester, const Size(390, 844));

    expect(chosen,
        ['DeviceOrientation.portraitUp', 'DeviceOrientation.portraitDown']);
  });

  testWidgets('a phone already on its side is just as much a phone',
      (tester) async {
    final chosen = await orientationsFor(tester, const Size(844, 390));

    expect(chosen,
        ['DeviceOrientation.portraitUp', 'DeviceOrientation.portraitDown']);
  });

  testWidgets('a tablet or a window on the PC turns freely', (tester) async {
    final chosen = await orientationsFor(tester, const Size(1280, 800));

    expect(chosen, hasLength(4));
  });

  testWidgets('the player allows landscape and restores portrait when closed',
      (tester) async {
    final choices = <List<String>>[];
    tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'SystemChrome.setPreferredOrientations') {
        choices.add((call.arguments as List).cast<String>());
      }
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null));

    await tester.pumpWidget(const MediaQuery(
      data: MediaQueryData(size: Size(390, 844)),
      child: PlayerOrientation(child: SizedBox.shrink()),
    ));
    expect(choices.last, hasLength(4));

    await tester.pumpWidget(const MediaQuery(
      data: MediaQueryData(size: Size(390, 844)),
      child: SizedBox.shrink(),
    ));
    expect(choices.last, [
      'DeviceOrientation.portraitUp',
      'DeviceOrientation.portraitDown',
    ]);
  });

  testWidgets('lyrics restores the player rotation allowance when closed',
      (tester) async {
    final choices = <List<String>>[];
    tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'SystemChrome.setPreferredOrientations') {
        choices.add((call.arguments as List).cast<String>());
      }
      return null;
    });
    addTearDown(() => tester.binding.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, null));

    var lyricsOnTop = false;
    Widget screen() => MediaQuery(
          data: const MediaQueryData(size: Size(390, 844)),
          child: PlayerOrientation(
            child: lyricsOnTop
                ? const PortraitRouteOrientation(child: SizedBox.shrink())
                : const SizedBox.shrink(),
          ),
        );

    await tester.pumpWidget(screen());
    expect(choices.last, hasLength(4));
    lyricsOnTop = true;
    await tester.pumpWidget(screen());
    expect(choices.last, hasLength(2));
    lyricsOnTop = false;
    await tester.pumpWidget(screen());
    expect(choices.last, hasLength(4));
  });
}
