import 'dart:async';

import 'package:encore/app/providers.dart';
import 'package:encore/core/result.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/people/people_client.dart';
import 'package:encore/data/requests/portal_client.dart';
import 'package:encore/data/requests/portal_discovery.dart';
import 'package:encore/design/theme.dart';
import 'package:encore/design/tokens.dart';
import 'package:encore/features/people/invite_dialog.dart';
import 'package:encore/features/people/people_providers.dart';
import 'package:encore/features/requests/download_service_sheet.dart';
import 'package:encore/features/requests/request_providers.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../support/fake_people_api.dart';
import '../support/test_app.dart';

/// A busy flag that is only cleared on the way that worked: one failed await
/// leaves a row disabled with a spinner that never ends. Every place that
/// waits for something must clear it in a `finally`, and say what failed.
void main() {
  setUpAll(loadAppFonts);
  setUp(() => SharedPreferences.setMockInitialValues({}));

  Widget page(Widget child, {List<Override> overrides = const []}) =>
      ProviderScope(
        overrides: overrides,
        child: MaterialApp(
          theme: buildEncoreTheme(EncoreColors.dark(),
              brightness: Brightness.dark),
          home: Scaffold(body: child),
        ),
      );

  Future<void> openRoute(WidgetTester tester, String location) async {
    final element = tester.element(find.byType(Scaffold).first);
    unawaited(GoRouter.of(element).push<void>(location));
    await settle(tester);
  }

  group('a connection test that throws', () {
    testWidgets('Get new music: the progress line ends and the row can be used',
        (tester) async {
      SharedPreferences.setMockInitialValues({
        'encore.requestPortal': 'http://192.168.1.113:8700',
        'encore.requestPortalUser': 'marwa',
      });
      var attempts = 0;
      final app = await pumpApp(
        tester,
        size: const Size(390, 1600),
        overrides: [
          requestBackendProvider.overrideWith((ref) async {
            attempts++;
            throw StateError('the session is gone');
          }),
        ],
      );
      await openRoute(tester, '/settings/requests');

      await tester.tap(find.text('Test connection'));
      await tester.pump();
      tester.takeException();

      expect(find.byType(LinearProgressIndicator), findsNothing,
          reason: 'a bar that never ends is the stuck flag');
      expect(find.text('Could not test the connection. Try again.'),
          findsOneWidget);

      await tester.tap(find.text('Test connection'));
      await tester.pump();
      expect(attempts, 2, reason: 'the row can be used again');
      await closeApp(tester, app.db);
    });

    testWidgets('Your server: the progress line ends and the row can be used',
        (tester) async {
      SharedPreferences.setMockInitialValues({
        'encore.requestPortal': 'http://192.168.1.113:8700',
        'encore.requestPortalUser': 'marwa',
      });
      var attempts = 0;
      final app = await pumpApp(
        tester,
        size: const Size(390, 2400),
        overrides: [
          requestBackendProvider.overrideWith((ref) async {
            attempts++;
            throw StateError('the session is gone');
          }),
        ],
      );
      await openRoute(tester, '/settings/server');

      await tester.scrollUntilVisible(find.text('Test connection'), 200,
          scrollable: find.byType(Scrollable).first);
      await tester.tap(find.text('Test connection'));
      await tester.pump();
      tester.takeException();

      expect(find.byType(LinearProgressIndicator), findsNothing);
      expect(find.text('Could not test the connection. Try again.'),
          findsOneWidget);

      await tester.tap(find.text('Test connection'));
      await tester.pump();
      expect(attempts, 2);
      await closeApp(tester, app.db);
    });
  });

  group('People', () {
    testWidgets(
        'a change whose list re-read fails lets the rows be used again and '
        'says so', (tester) async {
      final api = _ThrowingRoleApi()
        ..directory = [
          const PersonOnServer(
              user: 'sara', role: PersonRole.guest, isFounding: false),
        ];
      final app = await pumpApp(
        tester,
        size: const Size(390, 1800),
        overrides: [
          peopleApiProvider.overrideWith((ref) async => api),
          peopleProvider.overrideWith(() => _OwnerNotifier()),
          peopleDirectoryProvider
              .overrideWith((ref) async => Result.ok(api.directory)),
        ],
      );
      await openRoute(tester, '/settings/people');

      await tester.tap(find.byTooltip('Change sara'));
      await tester.pumpAndSettle();
      await tester
          .tap(find.widgetWithText(CheckedPopupMenuItem<Object>, 'Can invite'));
      await tester.pumpAndSettle();
      tester.takeException();

      expect(find.text('Could not finish that change. Try again.'),
          findsOneWidget);
      final menu = tester.widget<PopupMenuButton<Object>>(
          find.byType(PopupMenuButton<Object>));
      expect(menu.enabled, isTrue, reason: 'the row is not disabled for ever');
      // Let the snackbar's own time run out before the page is left.
      await tester.pump(const Duration(seconds: 5));
      await closeApp(tester, app.db);
    });

    testWidgets(
        'an invitation whose creation throws stops its spinner and says so',
        (tester) async {
      final api = _ThrowingInvite()..inviteList = const Result.ok([]);
      await tester.pumpWidget(page(
        const ServiceInviteDialog(),
        overrides: [
          peopleApiProvider.overrideWith((ref) async => api),
          peopleProvider.overrideWith(() => _OwnerNotifier()),
          encorePeopleApiProvider.overrideWith((ref) async => null),
        ],
      ));
      await tester.pumpAndSettle();

      await tester.tap(find.text('Create invitation link'));
      await tester.pump();
      tester.takeException();

      expect(
          find.descendant(
              of: find.byType(FilledButton),
              matching: find.byType(CircularProgressIndicator)),
          findsNothing,
          reason: 'the button is not busy for ever');
      expect(find.text('Could not make an invitation. Try again.'),
          findsOneWidget);
      expect(find.text('Create invitation link'), findsOneWidget);
    });
  });

  group('the download service sheet', () {
    const server = ServerRow(
        id: 1,
        name: 'Home',
        username: 'marwa',
        endpointsJson: '[{"label":"Home","url":"http://192.168.1.10:4533"}]',
        capabilitiesJson: '{}',
        createdAtMs: 0,
        lastUsedAtMs: 0);

    Future<void> show(
      WidgetTester tester, {
      required PortalDiscovery discovery,
      RequestBackend Function({
        required Uri baseUrl,
        required String username,
        required String password,
      })? factory,
    }) async {
      final store = InMemoryCredentialStore();
      await store.writePassword(1, 'server-secret');
      await tester.pumpWidget(page(
        const _Keeper(child: DownloadServiceSheet()),
        overrides: [
          activeServerProvider.overrideWith((ref) => Stream.value(server)),
          credentialStoreProvider.overrideWithValue(store),
          portalDiscoveryProvider.overrideWithValue(discovery),
          if (factory != null)
            portalClientFactoryProvider.overrideWithValue(factory),
        ],
      ));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 100));
    }

    testWidgets('a look that throws says so and offers the address field',
        (tester) async {
      await show(tester, discovery: _ThrowingDiscovery());

      expect(find.text('Looking for it next to your music server...'),
          findsNothing);
      expect(find.text('Could not look for it. Type its address.'),
          findsOneWidget);
      expect(find.widgetWithText(TextField, 'Address'), findsOneWidget);
    });

    testWidgets('a sign-in that throws stops "Signing in..." and says so',
        (tester) async {
      await show(
        tester,
        discovery: _FoundDiscovery(),
        factory: ({required baseUrl, required username, required password}) =>
            _ThrowingCheck(),
      );

      await tester.tap(find.widgetWithText(FilledButton, 'Connect'));
      await tester.pump();
      tester.takeException();

      expect(find.text('Signing in...'), findsNothing);
      expect(find.text('Could not sign in. Try again.'), findsOneWidget);
      expect(find.widgetWithText(FilledButton, 'Connect'), findsOneWidget,
          reason: 'the way to try again is back');
    });
  });
}

/// Keeps the server feed listened to, as the app around a sheet does: a
/// stream's first value is only worked out while somebody listens.
class _Keeper extends ConsumerWidget {
  const _Keeper({required this.child});

  final Widget child;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.watch(activeServerProvider);
    return child;
  }
}

/// The owner the test's people page is seen as.
class _OwnerNotifier extends PeopleNotifier {
  @override
  Future<PeopleMe?> build() async => const PeopleMe(
        user: 'me',
        isAdmin: true,
        sharing: false,
        role: PersonRole.owner,
        canManage: true,
      );
}

/// An invitation whose creation throws once, as a service that went away does.
class _ThrowingInvite extends FakePeopleApi {
  @override
  Future<Result<CreatedInvite>> createInvite(
      {PersonRole role = PersonRole.guest}) async {
    throw StateError('the people service is gone');
  }
}

/// A people service that goes away in the middle of a role change.
class _ThrowingRoleApi extends FakePeopleApi {
  @override
  Future<Result<void>> setRole(String user, PersonRole role) async {
    throw StateError('the people service is gone');
  }
}

class _FoundDiscovery extends PortalDiscovery {
  _FoundDiscovery() : super(probe: PortalProbe());

  @override
  Future<List<Uri>> findNearby(Iterable<Uri> candidates) async =>
      [Uri.parse('http://192.168.1.10:8700')];
}

class _ThrowingDiscovery extends PortalDiscovery {
  _ThrowingDiscovery() : super(probe: PortalProbe());

  @override
  Future<List<Uri>> findNearby(Iterable<Uri> candidates) async =>
      throw StateError('the network is gone');
}

class _ThrowingCheck implements RequestBackend {
  @override
  Future<Result<String>> check() async {
    throw StateError('the download service closed the door');
  }

  @override
  Future<Result<PortalOverview>> overview() async =>
      const Result.ok(PortalOverview());

  @override
  Future<Result<RequestReceipt>> request(
          {required String artist, String? album}) async =>
      const Result.ok(RequestReceipt(kind: 'album', name: 'x'));
}
