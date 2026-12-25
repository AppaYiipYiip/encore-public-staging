import 'dart:async';
import 'dart:convert';

import 'package:drift/drift.dart' hide isNull, isNotNull;
import 'package:encore/app/connection.dart'
    show ServerReachability, serverReachabilityProvider;
import 'package:encore/app/providers.dart';
import 'package:encore/app/server_kind.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/sync/endpoint_resolver.dart';
import 'package:encore/data/sync/sync_scheduler.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/auth/login_problem.dart';
import 'package:encore/features/instant/instant_controller.dart';
import 'package:encore/features/people/people_providers.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:encore/features/requests/request_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/reachability.dart';
import '../support/test_app.dart';

/// What the app tells a person about their server (ADR-052, ADR-056): the
/// empty server is not "unreachable", and "your server" says what is there.
/// Scrolls the page to its top, then pulls it down: the pull-to-refresh only starts from the top.
Future<void> pullDown(WidgetTester tester) async {
  final page = find.byType(Scrollable).first;
  await tester.fling(page, const Offset(0, 4000), 6000);
  await tester.pumpAndSettle();
  await tester.fling(page, const Offset(0, 400), 1200);
  await settle(tester);
}

void main() {
  setUpAll(loadAppFonts);
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Future<void> openRoute(WidgetTester tester, String location) async {
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>(location));
    await settle(tester);
  }

  group('empty server', () {
    Future<AppDatabase> openEmpty(WidgetTester tester,
        {required SyncStatus status}) async {
      final app = await pumpApp(
        tester,
        overrides: [
          syncStatusProvider.overrideWith((ref) => Stream.value(status)),
        ],
      );
      // A server that answered and has nothing in it.
      await app.db.delete(app.db.playlistEntries).go();
      await app.db.delete(app.db.playlists).go();
      await app.db.delete(app.db.tracks).go();
      await app.db.delete(app.db.albums).go();
      await app.db.delete(app.db.artists).go();
      await settle(tester);
      return app.db;
    }

    testWidgets('a reachable, empty server offers the two ways in',
        (tester) async {
      final db = await openEmpty(
        tester,
        status: SyncStatus(
          initialSyncDone: true,
          lastSuccessAt: DateTime(2026, 10, 15, 20),
        ),
      );

      expect(find.text('Add your first music'), findsOneWidget);
      expect(find.textContaining('connected but has no music yet'),
          findsOneWidget);
      expect(find.text('Import a playlist or artist'), findsOneWidget);
      expect(find.text('Search and request'), findsOneWidget);
      expect(find.textContaining('keep trying'), findsNothing);
      await closeApp(tester, db);
    });

    testWidgets(
        'a new friend on a server with "play any song" is told to search and '
        'tap, not to "request"', (tester) async {
      final app = await pumpApp(
        tester,
        overrides: [
          syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
                initialSyncDone: true,
                lastSuccessAt: DateTime(2026, 10, 15, 20),
              ))),
          fetchServiceProvider.overrideWith(
              (ref) async => Uri.parse('https://music.example.org/fetch')),
        ],
      );
      await app.db.delete(app.db.playlistEntries).go();
      await app.db.delete(app.db.playlists).go();
      await app.db.delete(app.db.tracks).go();
      await app.db.delete(app.db.albums).go();
      await app.db.delete(app.db.artists).go();
      await settle(tester);

      expect(find.text('Search for a song to start'), findsOneWidget);
      expect(find.textContaining('tap it'), findsOneWidget);
      expect(find.text('Search for a song'), findsOneWidget);
      expect(find.text('Search and request'), findsNothing);
      expect(find.text('Import a playlist or artist'), findsOneWidget,
          reason: 'still offered, second');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'on an Encore server the empty Home says playing does not save, and '
        'has no "what does my server need" button', (tester) async {
      final app = await pumpApp(
        tester,
        overrides: [
          serverKindProvider.overrideWithValue(ServerKind.encore),
          syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
                initialSyncDone: true,
                lastSuccessAt: DateTime(2026, 10, 15, 20),
              ))),
          fetchServiceProvider.overrideWith(
              (ref) async => Uri.parse('http://192.168.1.20:4533')),
        ],
      );
      await app.db.delete(app.db.playlistEntries).go();
      await app.db.delete(app.db.playlists).go();
      await app.db.delete(app.db.tracks).go();
      await app.db.delete(app.db.albums).go();
      await app.db.delete(app.db.artists).go();
      await settle(tester);

      expect(find.text('Search for a song to start'), findsOneWidget);
      expect(find.textContaining('it plays within seconds. Like a song'),
          findsOneWidget);
      expect(find.textContaining('is added to your library'), findsNothing,
          reason: 'playing a song does not save it on an Encore server');
      expect(find.text('What does my server need?'), findsNothing);
      expect(find.text('Search for a song'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('a server that was never reached keeps the honest message',
        (tester) async {
      final db = await openEmpty(tester,
          status: const SyncStatus(lastFailure: NetworkFailure('no line')));

      expect(find.text('Your library will show up here'), findsOneWidget);
      expect(find.textContaining('keep trying'), findsOneWidget);
      expect(find.text('Add your first music'), findsNothing);
      await closeApp(tester, db);
    });
  });

  group('server addresses', () {
    Future<void> showAddresses(WidgetTester tester) async {
      await openRoute(tester, '/settings/server');
      await tester.scrollUntilVisible(find.text('Add an address'), 200,
          scrollable: find.byType(Scrollable).first);
      await settle(tester);
    }

    Future<List<String>> saved(AppDatabase db) async {
      final row = await db.select(db.servers).getSingle();
      return [
        for (final e in jsonDecode(row.endpointsJson) as List)
          '${(e as Map)['label']} ${e['url']}',
      ];
    }

    testWidgets('lists the saved addresses', (tester) async {
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await showAddresses(tester);

      expect(find.text('ADDRESSES'), findsOneWidget);
      expect(find.text('Home'), findsOneWidget);
      expect(find.textContaining('192.168.1.10:4533'), findsWidgets);
      // One address cannot be removed: there would be nothing left.
      expect(find.byTooltip('Remove Home'), findsNothing);
      // The advice for the second address names no product: any VPN or tunnel
      // can give one, and a stranger may use none.
      expect(find.textContaining('Tailscale'), findsNothing);
      expect(find.textContaining('the name your VPN gives your server'),
          findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('an address for away from home can be added and removed',
        (tester) async {
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await showAddresses(tester);

      await tester.tap(find.text('Add an address'));
      await settle(tester);
      await tester.enterText(
          find.widgetWithText(TextField, 'Address'), '100.101.102.103:4533');
      await tester.enterText(
          find.widgetWithText(TextField, 'Name (optional)'), 'Tailscale');
      await tester.tap(find.text('Add'));
      await settle(tester);

      expect(await saved(app.db), [
        'Home http://192.168.1.10:4533',
        'Tailscale http://100.101.102.103:4533',
      ]);
      expect(find.text('Tailscale'), findsOneWidget);

      await tester.tap(find.byTooltip('Remove Tailscale'));
      await settle(tester);
      await tester.tap(find.text('Remove'));
      await settle(tester);
      expect(await saved(app.db), ['Home http://192.168.1.10:4533']);
      await closeApp(tester, app.db);
    });

    testWidgets('plain http over the internet is refused', (tester) async {
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await showAddresses(tester);

      await tester.tap(find.text('Add an address'));
      await settle(tester);
      await tester.enterText(find.widgetWithText(TextField, 'Address'),
          'http://music.example.org');
      await tester.tap(find.text('Add'));
      await settle(tester);

      expect(find.textContaining('must use https'), findsOneWidget);
      expect(await saved(app.db), ['Home http://192.168.1.10:4533']);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'opening the page checks each address by itself, and there is no button to press (F40)',
        (tester) async {
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          serverSetupServiceProvider.overrideWith((ref) => _FakeSetup(
                db: ref.watch(databaseProvider),
                credentials: ref.watch(credentialStoreProvider),
              )),
        ],
      );
      await app.db.update(app.db.servers).write(ServersCompanion(
            endpointsJson: Value(jsonEncode([
              {'label': 'Home', 'url': 'http://192.168.1.10:4533'},
              {'label': 'Tailscale', 'url': 'http://100.101.102.103:4533'},
            ])),
          ));
      final element = tester.element(find.byType(Scaffold).first);
      final server = await app.db.select(app.db.servers).getSingle();
      await ProviderScope.containerOf(element)
          .read(credentialStoreProvider)
          .writePassword(server.id, 'secret');
      await settle(tester);
      await showAddresses(tester);

      expect(find.text('Check addresses'), findsNothing,
          reason: 'it looked like a broken button; each address shows its own '
              'answer instead');
      expect(find.text('38 ms'), findsOneWidget);
      expect(find.text('No answer'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'pulling the page down asks every address again; offline nothing is asked (F40)',
        (tester) async {
      final asked = <String>[];
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          serverSetupServiceProvider.overrideWith((ref) => _FakeSetup(
                db: ref.watch(databaseProvider),
                credentials: ref.watch(credentialStoreProvider),
                asked: asked,
              )),
        ],
      );
      await app.db.update(app.db.servers).write(ServersCompanion(
            endpointsJson: Value(jsonEncode([
              {'label': 'Home', 'url': 'http://192.168.1.10:4533'},
              {'label': 'Tailscale', 'url': 'http://100.101.102.103:4533'},
            ])),
          ));
      final element = tester.element(find.byType(Scaffold).first);
      final server = await app.db.select(app.db.servers).getSingle();
      await ProviderScope.containerOf(element)
          .read(credentialStoreProvider)
          .writePassword(server.id, 'secret');
      await settle(tester);
      await showAddresses(tester);
      expect(asked.toSet(), {'192.168.1.10', '100.101.102.103'},
          reason: 'both were asked when the page opened');
      final first = asked.length;

      await pullDown(tester);

      expect(asked.length, greaterThan(first),
          reason: 'a pull asks them again');
      await closeApp(tester, app.db);
    });

    testWidgets('offline, the page asks nobody and shows no answers (F40)',
        (tester) async {
      final asked = <String>[];
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          networkKindProvider
              .overrideWith((ref) => Stream.value(NetworkKind.none)),
          serverSetupServiceProvider.overrideWith((ref) => _FakeSetup(
                db: ref.watch(databaseProvider),
                credentials: ref.watch(credentialStoreProvider),
                asked: asked,
              )),
        ],
      );
      final element = tester.element(find.byType(Scaffold).first);
      final server = await app.db.select(app.db.servers).getSingle();
      await ProviderScope.containerOf(element)
          .read(credentialStoreProvider)
          .writePassword(server.id, 'secret');
      await settle(tester);
      await showAddresses(tester);

      expect(asked, isEmpty);
      expect(find.text('No answer'), findsNothing,
          reason: 'an address does not "not answer" when the phone has no '
              'network at all');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'checking the addresses (a pull on the page) also looks again for '
        'friends and "play any song" (a name that did not resolve a minute ago may now)',
        (tester) async {
      var peopleLooks = 0;
      var fetchLooks = 0;
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          serverSetupServiceProvider.overrideWith((ref) => _FakeSetup(
                db: ref.watch(databaseProvider),
                credentials: ref.watch(credentialStoreProvider),
              )),
          peopleServiceProvider.overrideWith((ref) async {
            peopleLooks++;
            return null;
          }),
          fetchServiceProvider.overrideWith((ref) async {
            fetchLooks++;
            return null;
          }),
        ],
      );
      final element = tester.element(find.byType(Scaffold).first);
      final server = await app.db.select(app.db.servers).getSingle();
      await ProviderScope.containerOf(element)
          .read(credentialStoreProvider)
          .writePassword(server.id, 'secret');
      await settle(tester);
      await showAddresses(tester);
      final peopleBefore = peopleLooks;
      final fetchBefore = fetchLooks;

      await pullDown(tester);

      expect(peopleLooks, greaterThan(peopleBefore),
          reason: 'the Your server page showed no People tile because the '
              'first look failed, and nothing ever looked again');
      expect(fetchLooks, greaterThan(fetchBefore));
      await closeApp(tester, app.db);
    });

    testWidgets('the same address twice is refused', (tester) async {
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await showAddresses(tester);

      await tester.tap(find.text('Add an address'));
      await settle(tester);
      await tester.enterText(
          find.widgetWithText(TextField, 'Address'), '192.168.1.10:4533');
      await tester.tap(find.text('Add'));
      await settle(tester);

      expect(find.textContaining('already in the list'), findsOneWidget);
      await closeApp(tester, app.db);
    });
  });

  group('Your server page', () {
    testWidgets(
        'F-03: the Settings server card says Sign in again while the login is refused, not Connected',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        serverReachabilityProvider
            .overrideWith(() => FixedReachability(ServerReachability.ok)),
        syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
              initialSyncDone: true,
              lastSuccessAt: DateTime(2026, 10, 12),
              lastFailure:
                  const AuthFailure('The server did not accept your login'),
            ))),
      ]);
      await openRoute(tester, '/settings');

      expect(find.text('marwa • Sign in again'), findsOneWidget);
      expect(find.text('marwa • Connected'), findsNothing,
          reason: 'the address answers, but the login does not');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'F-03: the Settings card says Not connected when the server cannot be reached, never Sign in again',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        serverReachabilityProvider.overrideWith(
            () => FixedReachability(ServerReachability.serverAway)),
        syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
              initialSyncDone: true,
              lastSuccessAt: DateTime(2026, 10, 12),
              lastFailure:
                  const AuthFailure('The server did not accept your login'),
            ))),
      ]);
      await openRoute(tester, '/settings');

      expect(find.text('marwa • Not connected'), findsOneWidget);
      expect(find.text('marwa • Sign in again'), findsNothing,
          reason: 'the login was refused, but the server is not reachable');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'F-03: once the new password is accepted, the Settings card says Connected again',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        serverReachabilityProvider
            .overrideWith(() => FixedReachability(ServerReachability.ok)),
        syncStatusProvider.overrideWith((ref) => Stream.value(SyncStatus(
              initialSyncDone: true,
              lastSuccessAt: DateTime(2026, 10, 12),
              lastFailure:
                  const AuthFailure('The server did not accept your login'),
            ))),
      ]);
      await openRoute(tester, '/settings');
      expect(find.text('marwa • Sign in again'), findsOneWidget);

      ProviderScope.containerOf(tester.element(find.byType(Scaffold).first))
          .read(loginProblemProvider.notifier)
          .accepted();
      await settle(tester);

      expect(find.text('marwa • Connected'), findsOneWidget);
      expect(find.text('marwa • Sign in again'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('is opened from the profile card and names the three parts',
        (tester) async {
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        isMusicServerAdminProvider.overrideWith((ref) async => true),
      ]);
      await openRoute(tester, '/settings');
      await tester.tap(find.text('Home server'));
      await settle(tester);

      expect(find.text('Your server'), findsWidgets);
      expect(find.text('MUSIC SERVER'), findsOneWidget);
      expect(find.text('ADDING MUSIC'), findsOneWidget);
      expect(find.text('LYRICS'), findsOneWidget);
      // No download service connected: calm, with the way to find it.
      expect(find.text('Not set up'), findsOneWidget);
      expect(find.text('Find it'), findsOneWidget);
      expect(
          find.textContaining('A download service - optional'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('shows the connected service and its address', (tester) async {
      SharedPreferences.setMockInitialValues({
        'encore.requestPortal': 'http://192.168.50.113:8700',
        'encore.requestPortalUser': 'marwa',
      });
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await openRoute(tester, '/settings/server');

      expect(find.text('Connected - 192.168.50.113:8700'), findsOneWidget);
      expect(find.text('Test connection'), findsOneWidget);
      expect(find.text('Not set up'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'with "play any song" available the old download-service section is '
        'not shown (a friend was told "Not set up - Find it" for a service '
        'this server does not have)', (tester) async {
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          fetchServiceProvider.overrideWith(
              (ref) async => Uri.parse('https://music.example.org/fetch')),
        ],
      );
      await openRoute(tester, '/settings/server');

      expect(find.text('PLAY ANY SONG'), findsOneWidget);
      expect(find.text('ADDING MUSIC'), findsNothing);
      expect(find.text('Not set up'), findsNothing);
      expect(find.text('Find it'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('a download service that is connected keeps its section',
        (tester) async {
      SharedPreferences.setMockInitialValues({
        'encore.requestPortal': 'http://192.168.50.113:8700',
        'encore.requestPortalUser': 'marwa',
      });
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          fetchServiceProvider.overrideWith(
              (ref) async => Uri.parse('https://music.example.org/fetch')),
        ],
      );
      await openRoute(tester, '/settings/server');

      expect(find.text('ADDING MUSIC'), findsOneWidget);
      expect(find.text('Connected - 192.168.50.113:8700'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets('says so when Request and Import were switched off',
        (tester) async {
      SharedPreferences.setMockInitialValues({'encore.requestsEnabled': false});
      final app = await pumpApp(tester, size: const Size(390, 1800));
      await openRoute(tester, '/settings/server');

      expect(find.text('Switched off'), findsOneWidget);
      expect(find.text('Switch on'), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'a music list that could not be refreshed is said quietly, and goes when it works again (F-B27)',
        (tester) async {
      final statuses = StreamController<SyncStatus>.broadcast();
      addTearDown(statuses.close);
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        syncStatusProvider.overrideWith((ref) => statuses.stream),
      ]);
      await openRoute(tester, '/settings/server');

      statuses.add(const SyncStatus(
          browseFailure: AuthFailure('Wrong username or password')));
      await settle(tester);
      expect(
          find.text('Your music list could not be refreshed'), findsOneWidget);
      expect(find.text('Your music server did not accept the saved sign-in.'),
          findsOneWidget,
          reason: 'the reason in plain words, never a class name or a login');

      statuses.add(const SyncStatus());
      await settle(tester);
      expect(find.text('Your music list could not be refreshed'), findsNothing,
          reason: 'the next sync refreshed it');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'the reason is always our own sentence, never the music server\'s text '
        '(F-B27)', (tester) async {
      final statuses = StreamController<SyncStatus>.broadcast();
      addTearDown(statuses.close);
      final app =
          await pumpApp(tester, size: const Size(390, 1800), overrides: [
        syncStatusProvider.overrideWith((ref) => statuses.stream),
      ]);
      await openRoute(tester, '/settings/server');

      const cases = <(AppFailure, String)>[
        (
          AuthFailure('Wrong username or password'),
          'Your music server did not accept the saved sign-in.'
        ),
        (
          NetworkFailure('Cannot reach the server'),
          'Your music server could not be reached.'
        ),
        (
          NotFoundFailure('Library not found or empty'),
          'Your music server could not find the music list.'
        ),
        (
          ServerFailure('Bad gateway at http://music.example:4533'),
          'Your music server answered with an error.'
        ),
        (
          StorageFailure('Could not store album'),
          'The music list could not be saved on this phone.'
        ),
        (CancelledFailure(), 'The refresh was stopped before it finished.'),
        (
          UnexpectedFailure('Unexpected error: TypeError'),
          'Something unexpected went wrong while reading the music list.'
        ),
      ];
      for (final (failure, sentence) in cases) {
        statuses.add(SyncStatus(browseFailure: failure));
        await settle(tester);

        expect(find.text('Your music list could not be refreshed'),
            findsOneWidget);
        expect(find.text(sentence), findsOneWidget, reason: failure.message);
        expect(find.text(failure.message), findsNothing,
            reason: 'the failure\'s own message is not for a listener: '
                '${failure.message}');
        expect(find.textContaining('Failure'), findsNothing,
            reason: 'no exception class name on screen');
      }
      await closeApp(tester, app.db);
    });
  });

  group('what my server needs', () {
    Future<AppDatabase> openServerPage(WidgetTester tester,
        {required bool administrator}) async {
      final app =
          await pumpApp(tester, size: const Size(390, 6000), overrides: [
        isMusicServerAdminProvider.overrideWith((ref) async => administrator),
      ]);
      final element = tester.element(find.byType(Scaffold).first);
      unawaited(GoRouter.of(element).push<void>('/settings/server'));
      await settle(tester);
      return app.db;
    }

    testWidgets(
        'an administrator sees the setup advice, in words that name no product',
        (tester) async {
      final db = await openServerPage(tester, administrator: true);

      expect(find.text('WHAT DOES MY SERVER NEED?'), findsOneWidget);
      for (final product in [
        'Navidrome',
        'Subsonic',
        'Lidarr',
        'Soulseek',
        'Spotify',
        'YouTube',
      ]) {
        expect(find.textContaining(product), findsNothing, reason: product);
      }
      expect(find.textContaining('Add your Tailscale address'), findsNothing);
      expect(
          find.textContaining(
              'A second address that works away from home can be added'),
          findsOneWidget);
      await closeApp(tester, db);
    });

    testWidgets('somebody who is not an administrator does not see it',
        (tester) async {
      final db = await openServerPage(tester, administrator: false);

      expect(find.text('WHAT DOES MY SERVER NEED?'), findsNothing,
          reason: 'it is advice for whoever runs the server, not for every '
              'listener');
      expect(find.textContaining('A music server - required'), findsNothing);
      await closeApp(tester, db);
    });
  });

  group('Request chip', () {
    testWidgets('is hidden once the person said there is no download service',
        (tester) async {
      SharedPreferences.setMockInitialValues({'encore.requestsEnabled': false});
      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            requestStateProvider
                .overrideWith((ref, key) => Stream<RequestRow?>.value(null)),
          ],
          child: MaterialApp(
            theme: buildEncoreTheme(EncoreColors.dark(),
                brightness: Brightness.dark),
            home: const Scaffold(
              body: RequestChip(artist: 'Alcest', album: 'Kodama'),
            ),
          ),
        ),
      );
      // The preference is read asynchronously.
      await tester.pump(const Duration(milliseconds: 50));
      await tester.pump(const Duration(milliseconds: 50));

      expect(find.text('Request'), findsNothing);
    });
  });
}

/// Answers for the home address only (as when Tailscale is off).
class _FakeSetup extends ServerSetupService {
  _FakeSetup({required super.db, required super.credentials, this.asked});

  /// Every address it was asked about, in order.
  final List<String>? asked;

  @override
  Future<Duration?> probe(
    ServerEndpoint endpoint, {
    required String username,
    required String password,
    String? expectedId,
  }) async {
    asked?.add(endpoint.url.host);
    return endpoint.url.host == '192.168.1.10'
        ? const Duration(milliseconds: 38)
        : null;
  }
}
