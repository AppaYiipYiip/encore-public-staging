import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// REL-05: a release build uses the release signing key or refuses to build;
/// only an explicit test build gets the committed test-only key and its own
/// app id and visible name, and it must never be handed out.
void main() {
  final buildScript = File('android/app/build.gradle.kts').readAsStringSync();
  final manifest =
      File('android/app/src/main/AndroidManifest.xml').readAsStringSync();

  test('a release build without the key refuses instead of using debug', () {
    final pattern = RegExp(r'release \{([\s\S]*?)\}\s*debug \{');
    final releaseBlock = pattern.firstMatch(buildScript)?.group(1);
    expect(releaseBlock, isNotNull);
    expect(releaseBlock, isNot(contains('getByName("debug")')));
    expect(releaseBlock, contains('getByName("release")'));
    expect(
      buildScript,
      contains('throw GradleException(missingReleaseKeyMessage)'),
    );
    expect(buildScript, contains('app/android/key.properties'));
  });

  test('test builds have their own id, name, opt-in and committed key', () {
    expect(
      buildScript,
      contains('providers.gradleProperty("encoreTestBuild")'),
    );
    expect(
      buildScript,
      contains('System.getenv("ENCORE_TEST_BUILD") == "1"'),
    );
    expect(buildScript, contains('applicationIdSuffix = ".test"'));
    expect(
      buildScript,
      contains(
        'manifestPlaceholders["appLabel"] = '
        'if (testBuild) "Encore test" else "Encore"',
      ),
    );
    expect(manifest, contains('android:label="\${appLabel}"'));
    expect(
      File('android/test-signing/encore-test-only.p12').existsSync(),
      isTrue,
    );
    expect(
      File('android/test-signing/encore-test-only-password.txt').existsSync(),
      isTrue,
    );
  });

  test('a test build uses the test-only key and says not to hand it out', () {
    expect(buildScript, contains('create("testOnly")'));
    expect(buildScript, contains('storeFile = testKeystoreFile'));
    expect(buildScript, contains('do not hand out this file'));
  });
}
