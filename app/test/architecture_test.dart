import 'dart:io';

import 'package:flutter_test/flutter_test.dart';

/// Layering and error-handling rules, enforced on the source text of `lib/`
/// (docs/23-engineering-review.md, C10; docs/02-architecture.md principles).
///
/// How the rules stay honest without turning the gate red on day one: each
/// rule has a **baseline** of known violations. A *new* violation fails the
/// test. A baseline entry that has been *fixed* also fails, with the message to
/// lower the number, so cleanup is always recorded and can never silently
/// regress. The goal of every baseline is an empty map.
void main() {
  final files = _libFiles();

  test('the scan sees the code (guards against a silent no-op)', () {
    expect(files.length, greaterThan(100));
    expect(files.keys, contains('lib/main.dart'));
  });

  group('layering', () {
    test('core, data, domain and playback do not import features/', () {
      _ratchet(
        rule: 'lower layers must not depend on the UI layer (docs/23 D1)',
        actual: _countByFile(
          files,
          dirs: const [
            'lib/core/',
            'lib/data/',
            'lib/domain/',
            'lib/playback/'
          ],
          pattern: RegExp(
              r'''^import\s+['"](?:\.\./)+features/|^import\s+['"]package:encore/features/'''),
        ),
        // The playback layer imports the facade types from features/player/.
        // Fix: move playback_facade.dart to lib/playback/ (docs/23 D1).
        baseline: const {
          'lib/playback/encore_audio_handler.dart': 1,
          'lib/playback/playback_engine.dart': 1,
        },
      );
    });

    test('domain is pure Dart (no package:flutter)', () {
      _ratchet(
        rule:
            'domain must be testable on the plain Dart VM (docs/02 principle 6)',
        actual: _countByFile(
          files,
          dirs: const ['lib/domain/'],
          pattern: RegExp(r'''^import\s+['"]package:flutter/'''),
        ),
        // HSLColor only; port the few lines of colour maths to plain Dart.
        baseline: const {'lib/domain/artwork_color.dart': 1},
      );
    });

    test('only data/ and the app composition root use dio', () {
      _ratchet(
        rule: 'screens and engines must not talk HTTP directly (docs/23 D3)',
        actual: _countByFile(
          files,
          dirs: const [
            'lib/core/',
            'lib/domain/',
            'lib/playback/',
            'lib/features/',
            'lib/design/',
          ],
          pattern: RegExp(r'''^import\s+['"]package:dio/'''),
        ),
        baseline: const {},
      );
    });
  });

  group('thin client (docs/11 ADR-R38)', () {
    // The app talks only to its own Encore server; the server talks to YouTube,
    // Deezer, lyrics and every other outside service, so a web or desktop
    // client can exist later. This scan sees only addresses written into the
    // source: a literal base address, `Uri.http(s)(...)`, `Uri.parse('https://..')`
    // and a request to a literal address. It cannot see an address that arrives
    // in data (a cover URL inside a record); that debt is tracked in ADR-R38
    // and goes with the covers served by the server.
    final outside = RegExp(
      r'''baseUrl:\s*['"]https?://|Uri\.https?\(|Uri\.parse\(\s*['"]https?://|\.(?:get|post|put|patch|delete|head|getUri|download)\(\s*['"]https?://''',
    );

    test('the pattern recognises an outside address and ignores the rest', () {
      for (final line in const [
        "baseUrl: 'https://api.example.test/v1',",
        'baseUrl: "http://example.test",',
        "final u = Uri.https('example.test', '/x');",
        "final u = Uri.http('example.test', '/x');",
        "final u = Uri.parse('https://example.test/x');",
        "await dio.get('https://example.test/x');",
      ]) {
        expect(outside.hasMatch(line), isTrue, reason: line);
      }
      for (final line in const [
        'baseUrl: () => endpoints.currentUrl,',
        'baseUrl: uri,',
        'final u = Uri.parse(serverBase);',
        "await dio.get('/encore/api/v1/library');",
        "final text = 'see https://example.test';",
      ]) {
        expect(outside.hasMatch(line), isFalse, reason: line);
      }
    });

    test('no client code calls an outside service itself', () {
      _ratchet(
        rule: 'clients talk only to their own Encore server (ADR-R38); '
            'the server talks to the outside. Today the phone itself calls '
            'Deezer (P2-12 removes it) and LRCLIB (only on a plain music '
            'server, which has no Encore server to ask: REQ-PLR-15)',
        actual: _countByFile(files, dirs: const ['lib/'], pattern: outside),
        baseline: const {
          'lib/data/api/lrclib_client.dart': 1,
          'lib/data/catalogue/deezer_client.dart': 1,
        },
      );
    });

    test('the outside catalogue client is made only in the plain-server path',
        () {
      // On an Encore server the phone asks its own server's catalogue routes and never
      // Deezer, not even as a fallback; a plain music server keeps the outside client.
      // So exactly one file may import it, and that file is the plain path.
      final clientImport =
          RegExp(r'''import\s+['"][^'"]*deezer_client\.dart['"]''');
      final importers = [
        for (final e in files.entries)
          if (e.key != 'lib/data/catalogue/deezer_client.dart' &&
              clientImport.hasMatch(e.value))
            e.key,
      ]..sort();
      expect(
        importers,
        ['lib/data/catalogue/plain_catalogue.dart'],
        reason: 'the outside catalogue is the plain music server\'s path '
            'only (docs/11 ADR-R38): the Encore path asks the server',
      );
      expect(
        RegExp(r'DeezerClient\(')
            .allMatches(files['lib/data/catalogue/plain_catalogue.dart']!)
            .length,
        1,
        reason: 'the plain path makes the outside client in one place',
      );
    });

    test('the outside lyrics host is reached from the plain-server path only',
        () {
      // REQ-PLR-15: an Encore server asks the lyrics service for every client
      // (ADR-R38). The phone may ask LRCLIB itself only when it is on a plain
      // music server, which has no Encore server to ask: one wiring file
      // decides that (webLyricsFor), and no other file may make the client.
      final host = <String>{
        for (final entry in files.entries)
          if (entry.value.contains('lrclib.net')) entry.key,
      };
      expect(host, {'lib/data/api/lrclib_client.dart'},
          reason: 'the outside lyrics address lives in one file');
      final makers = <String>{
        for (final entry in files.entries)
          if (RegExp(r'LrcLibClient\s*\(').hasMatch(entry.value)) entry.key,
      };
      expect(
        makers,
        {
          'lib/data/api/lrclib_client.dart',
          'lib/app/web_lyrics_wiring.dart',
        },
        reason: 'the outside lyrics client is made in the plain-server path '
            'of web_lyrics_wiring.dart only',
      );
    });
  });

  group('error handling', () {
    // A catch that ignores the error object cannot log it, which breaks the
    // project rule "no silent failure" (docs/README.md working agreement 5).
    // Catch a typed exception, or bind the error and log it with `Log.warn`.
    final ignoring = RegExp(
      r'on Object\s*\{|catch\s*\(_\)|catchError\(\(Object _\)\s*\{\}\)|onError:\s*\(_\)',
    );

    test('no new catch-all that ignores the error', () {
      _ratchet(
        rule: 'errors are typed and logged, never swallowed (docs/23 B27)',
        actual: _countByFile(files, dirs: const ['lib/'], pattern: ignoring),
        baseline: const {
          'lib/app/background_sync.dart': 1,
          'lib/app/navigation.dart': 1,
          'lib/core/perf_overlay.dart': 2,
          'lib/data/diagnostics/listening_log.dart': 2,
          'lib/data/fetch/fetch_client.dart': 2,
          'lib/data/requests/portal_discovery.dart': 2,
          'lib/data/sync/playlist_mutations.dart': 1,
          'lib/features/downloads/download_providers.dart': 1,
          'lib/features/instant/instant_controller.dart': 1,
          'lib/features/player/lyrics_screen.dart': 1,
          'lib/features/requests/download_service_sheet.dart': 1,
          'lib/features/search/search_screen.dart': 3,
          'lib/features/settings/import_screen.dart': 1,
          'lib/features/settings/server_addresses.dart': 1,
          'lib/features/settings/settings_controller.dart': 3,
          'lib/playback/playback_engine.dart': 2,
        },
      );
    });
  });
}

/// `relative/path.dart` (forward slashes) -> contents, for every hand-written
/// Dart file under `lib/`.
Map<String, String> _libFiles() {
  final root = Directory('lib');
  if (!root.existsSync()) {
    fail(
        'run from the project root (lib/ not found in ${Directory.current.path})');
  }
  final result = <String, String>{};
  for (final entity in root.listSync(recursive: true)) {
    if (entity is! File || !entity.path.endsWith('.dart')) continue;
    final path = entity.path.replaceAll('\\', '/');
    if (path.endsWith('.g.dart') || path.endsWith('.freezed.dart')) continue;
    result[path] = entity.readAsStringSync();
  }
  return result;
}

/// How many non-comment lines per file match [pattern], for files under any of
/// [dirs]. Files with no match are omitted.
Map<String, int> _countByFile(
  Map<String, String> files, {
  required List<String> dirs,
  required RegExp pattern,
}) {
  final counts = <String, int>{};
  files.forEach((path, text) {
    if (!dirs.any(path.startsWith)) return;
    var n = 0;
    for (final line in text.split('\n')) {
      final code = line.trimLeft();
      if (code.startsWith('//')) continue;
      n += pattern.allMatches(code).length;
    }
    if (n > 0) counts[path] = n;
  });
  return counts;
}

/// Fails on a violation that is not in [baseline] (new debt) and on a baseline
/// entry that is no longer true (paid-off debt that must be recorded).
void _ratchet({
  required String rule,
  required Map<String, int> actual,
  required Map<String, int> baseline,
}) {
  final worse = <String>[];
  final better = <String>[];
  for (final path in {...actual.keys, ...baseline.keys}) {
    final a = actual[path] ?? 0;
    final b = baseline[path] ?? 0;
    if (a > b) worse.add('$path: $a found, $b allowed');
    if (a < b) better.add('$path: $a found, baseline says $b');
  }
  expect(
    worse,
    isEmpty,
    reason: 'NEW violation of "$rule". Fix it instead of adding to the '
        'baseline:\n${worse.join('\n')}',
  );
  expect(
    better,
    isEmpty,
    reason: 'Good news: debt was paid off for "$rule". Lower the baseline in '
        'test/architecture_test.dart so it cannot regress:\n${better.join('\n')}',
  );
}
