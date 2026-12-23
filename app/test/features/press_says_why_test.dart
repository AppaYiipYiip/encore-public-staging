import 'dart:async';
import 'dart:io';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:encore/app/connection.dart';
import 'package:encore/app/notifications.dart';
import 'package:encore/app/providers.dart';
import 'package:encore/data/auth/credential_store.dart';
import 'package:encore/data/auth/server_setup_service.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/data/repos/downloads_repository.dart';
import 'package:encore/domain/audio_quality.dart';
import 'package:encore/features/auth/login_problem.dart';
import 'package:encore/features/common/download_button.dart';
import 'package:encore/features/common/widgets.dart' show PlayButton;
import 'package:encore/features/downloads/download_providers.dart';
import 'package:encore/features/providers.dart';
import 'package:encore/features/settings/settings_controller.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/factories.dart';
import '../support/fake_http.dart';
import '../support/test_app.dart';

/// PR D's faults (D1 to D7 of `faults-next.md`), each walked the way a person
/// does, through the real screen: the red test that proved it, then the cases
/// that guard the repair. D5 is not here: its press is not silent (the form
/// says what is missing), so it was not repaired.
void main() {
  setUpAll(() async {
    // The certificate tests own a database besides the app's own.
    driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
    await loadAppFonts();
  });

  Future<void> open(WidgetTester tester, String location) async {
    final element = tester.element(find.byType(Scaffold).first);
    GoRouter.of(element).go(location);
    await settle(tester);
  }

  /// Puts the app in the "sign in again" state a refused login leaves, so the
  /// prompt opens the way it does for a person.
  Future<void> signInAgain(WidgetTester tester) async {
    final container =
        ProviderScope.containerOf(tester.element(find.byType(Scaffold).first));
    container.read(loginProblemProvider.notifier).rejected(fromAction: true);
    await settle(tester);
  }

  bool canPress(WidgetTester tester, Finder button) =>
      tester.widget<FilledButton>(button).onPressed != null;

  group('D1 [30]: an album whose songs cannot be loaded', () {
    testWidgets(
        'D1: says the songs could not be loaded and offers Try again, not an empty page',
        (tester) async {
      var asks = 0;
      final app = await pumpApp(tester, overrides: [
        albumTracksProvider.overrideWith((ref, id) {
          asks++;
          return Stream<List<TrackRow>>.error(
              StateError('the database closed'));
        }),
      ]);
      await open(tester, '/home/album/al1');

      expect(
          find.textContaining('This album could not be loaded'), findsOneWidget,
          reason: 'a failed song list is said, not drawn as an empty album');
      expect(find.text('Try again'), findsOneWidget);
      expect(find.textContaining('database'), findsNothing,
          reason: 'the exception is never shown to a person');

      await tester.tap(find.text('Try again'));
      await settle(tester);
      expect(asks, 2, reason: 'Try again asks the phone for the songs again');
      await closeApp(tester, app.db);
    });

    testWidgets('D1 attack: a healthy album still shows its rows, no failure',
        (tester) async {
      final app = await pumpApp(tester);
      await open(tester, '/home/album/al1');

      expect(find.text('Opening Kodama'), findsOneWidget);
      expect(
          find.textContaining('This album could not be loaded'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('D1: a later failure keeps the songs already loaded',
        (tester) async {
      final songs = StreamController<List<TrackRow>>();
      addTearDown(songs.close);
      final app = await pumpApp(tester, overrides: [
        albumTracksProvider.overrideWith((ref, id) => songs.stream),
      ]);
      await open(tester, '/home/album/al1');

      songs.add([trackRow('al1-t1', title: 'Opening Kodama')]);
      await settle(tester);
      expect(find.text('Opening Kodama'), findsOneWidget);

      songs.addError(StateError('the refresh failed'));
      await settle(tester);

      expect(find.text('Opening Kodama'), findsOneWidget,
          reason: 'a later failure does not hide songs already loaded');
      expect(
          find.textContaining('This album could not be loaded'), findsNothing);
      await closeApp(tester, app.db);
    });
  });

  group('D2 [45]: a row that is grey for no connection', () {
    testWidgets(
        'D2: a tap on a grey row is left to the player, which owns the words',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        networkKindProvider
            .overrideWith((ref) => Stream.value(NetworkKind.none)),
        downloadedIdsProvider.overrideWith((ref) => Stream.value(<String>{})),
      ]);
      await open(tester, '/home/album/al1');

      await tester.tap(find.text('Opening Kodama'));
      await settle(tester);

      expect(app.facade.calls.where((call) => call.startsWith('playTracks')),
          hasLength(1),
          reason: 'the player decides (PB-F5): it keeps the queue and says '
              'why when it refuses, after a fresh look at the server');
      expect(find.text('Not downloaded. Connect to play it.'), findsNothing,
          reason: 'the page does not copy the player\'s words');
      await closeApp(tester, app.db);
    });

    testWidgets('D2 attack: online, the same row still plays', (tester) async {
      final app = await pumpApp(tester);
      await open(tester, '/home/album/al1');

      await tester.tap(find.text('Opening Kodama'));
      await settle(tester);

      expect(app.facade.calls.where((call) => call.startsWith('playTracks')),
          hasLength(1));
      await closeApp(tester, app.db);
    });

    testWidgets('D2 attack: offline, a downloaded row still plays',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        networkKindProvider
            .overrideWith((ref) => Stream.value(NetworkKind.none)),
        downloadedIdsProvider
            .overrideWith((ref) => Stream.value(<String>{'al1-t1'})),
      ]);
      await open(tester, '/home/album/al1');

      await tester.tap(find.text('Opening Kodama'));
      await settle(tester);

      expect(find.text('Not downloaded. Connect to play it.'), findsNothing);
      expect(app.facade.calls.where((call) => call.startsWith('playTracks')),
          hasLength(1));
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D2 attack: Play on a partly downloaded album still plays offline',
        (tester) async {
      final app = await pumpApp(tester, overrides: [
        networkKindProvider
            .overrideWith((ref) => Stream.value(NetworkKind.none)),
        downloadedIdsProvider
            .overrideWith((ref) => Stream.value(<String>{'al1-t2'})),
      ]);
      await open(tester, '/home/album/al1');

      await tester.tap(find.byType(PlayButton));
      await settle(tester);

      expect(find.text('Not downloaded. Connect to play it.'), findsNothing,
          reason: 'Play is the whole list, which skips what it cannot play');
      expect(app.facade.calls.where((call) => call.startsWith('playTracks')),
          hasLength(1),
          reason: 'one song of five is on the phone: it must play');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D2 attack: a stale away state does not refuse a row tap - the engine '
        'takes the fresh look', (tester) async {
      final app = await pumpApp(tester, overrides: [
        serverReachabilityProvider.overrideWith(_AwayReachability.new),
        downloadedIdsProvider.overrideWith((ref) => Stream.value(<String>{})),
      ]);
      await open(tester, '/home/album/al1');

      await tester.tap(find.text('Opening Kodama'));
      await settle(tester);

      expect(app.facade.calls.where((call) => call.startsWith('playTracks')),
          hasLength(1),
          reason: 'the blink-filtered state may be stale: the engine decides, '
              'and says the words when it refuses');
      await closeApp(tester, app.db);
    });
  });

  group('D3 [53]: create or rename with an empty name', () {
    testWidgets(
        'D3: Create is dimmed while the name is empty and the dialog does not close',
        (tester) async {
      final app = await pumpApp(tester);
      await tester.tap(find.text('Your Library').last);
      await settle(tester);
      await tester.tap(find.byTooltip('Create'));
      await settle(tester);
      await tester.tap(find.text('New playlist'));
      await settle(tester);

      final create = find.widgetWithText(FilledButton, 'Create');
      expect(create, findsOneWidget);
      expect(canPress(tester, create), isFalse,
          reason: 'dimmed while the name is empty (playlist rule 13)');

      await tester.tap(create);
      await settle(tester);
      expect(find.text('Playlist name'), findsOneWidget,
          reason: 'an empty name keeps the dialog open');
      await closeApp(tester, app.db);
    });

    testWidgets('D3 attack: Enter is guarded too, and a name still creates',
        (tester) async {
      final app = await pumpApp(tester);
      await tester.tap(find.text('Your Library').last);
      await settle(tester);
      await tester.tap(find.byTooltip('Create'));
      await settle(tester);
      await tester.tap(find.text('New playlist'));
      await settle(tester);

      // The keyboard's Enter with an empty name: nothing happens either.
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await settle(tester);
      expect(find.text('Playlist name'), findsOneWidget);

      await tester.enterText(find.byType(TextField), 'Fresh start');
      await settle(tester);
      expect(canPress(tester, find.widgetWithText(FilledButton, 'Create')),
          isTrue);
      await tester.testTextInput.receiveAction(TextInputAction.done);
      await settle(tester);
      expect(find.text('Playlist name'), findsNothing);
      await closeApp(tester, app.db);
    });
  });

  group('D4 [67]: Sign in again with an empty password', () {
    testWidgets('D4: Sign in is dimmed while the password is empty',
        (tester) async {
      final app = await pumpApp(tester);
      await settle(tester);
      await signInAgain(tester);

      final signIn = find.widgetWithText(FilledButton, 'Sign in');
      expect(signIn, findsOneWidget);
      expect(canPress(tester, signIn), isFalse,
          reason: 'nothing can be sent with an empty password');
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D4 attack: Enter says nothing when empty, a password enables it',
        (tester) async {
      final app = await pumpApp(tester);
      await settle(tester);
      await signInAgain(tester);

      await tester.testTextInput.receiveAction(TextInputAction.done);
      await settle(tester);
      expect(find.textContaining('not accepted'), findsNothing);
      expect(find.byKey(const Key('sign-in-again-password')), findsOneWidget);

      await tester.enterText(
          find.byKey(const Key('sign-in-again-password')), 'a-password');
      await settle(tester);
      expect(canPress(tester, find.widgetWithText(FilledButton, 'Sign in')),
          isTrue);
      await closeApp(tester, app.db);
    });
  });

  group('D6 [63]: a certificate the phone does not trust', () {
    // Root's mapping of a certificate dates problem: the most common case is a server certificate that was not renewed.
    const datesSentence =
        "The server's certificate has expired, or this phone's date is wrong. "
        "Check the phone's date; if it is right, tell the Host.";

    Future<({AppDatabase db, FakePlaybackFacade facade, int serverId})>
        pumpConnect(
      WidgetTester tester,
      HttpClientAdapter adapter,
      AppDatabase serviceDb, {
      Size size = const Size(390, 844),
    }) {
      final setup = ServerSetupService(
        db: serviceDb,
        credentials: InMemoryCredentialStore(),
        dioFactory: () => Dio()..httpClientAdapter = adapter,
      );
      return pumpApp(tester, seeded: false, size: size, overrides: [
        serverSetupServiceProvider.overrideWith((ref) => setup),
      ]);
    }

    Future<void> fillAndConnect(WidgetTester tester) async {
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Server address'),
          'https://music.example:4533');
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Username'), 'ana');
      await tester.enterText(
          find.widgetWithText(TextFormField, 'Password'), 'a-test-password');
      // A narrow phone at large text scrolls: the button must be on screen to be pressed.
      await tester.ensureVisible(find.text('Connect'));
      await tester.pumpAndSettle();
      await tester.tap(find.text('Connect'));
      await settle(tester);
    }

    testWidgets(
        'D6: an untrusted certificate is not called a wrong address, and nothing is sent',
        (tester) async {
      final db = AppDatabase(NativeDatabase.memory());
      addTearDown(db.close);
      final adapter = _BadCertificateAdapter();
      final app = await pumpConnect(tester, adapter, db);
      await fillAndConnect(tester);

      expect(
          find.text("This server's certificate is not trusted. Ask the Host."),
          findsOneWidget,
          reason: 'the certificate is the problem, not the address');
      expect(find.textContaining('Check the address'), findsNothing);
      expect(find.text('Connect'), findsOneWidget,
          reason: 'the form is still the way out');
      expect(await db.select(db.servers).get(), isEmpty,
          reason: 'a bad certificate saves nothing');
      expect(adapter.requests, isNotEmpty);
      for (final request in adapter.requests) {
        expect(request.uri.path, '/encore/api/v1/info',
            reason: 'only the "who is there" question, never a login');
        for (final secret in ['u', 'p', 't', 's']) {
          expect(request.uri.queryParameters.containsKey(secret), isFalse,
              reason: 'no name, password or token is sent to it');
        }
      }
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D6: a certificate that failed because of its dates asks '
        'about the phone\'s clock', (tester) async {
      final db = AppDatabase(NativeDatabase.memory());
      addTearDown(db.close);
      final app = await pumpConnect(
          tester,
          _BadCertificateAdapter(
              cause: HandshakeException('Handshake error in client (OS Error: '
                  'CERTIFICATE_VERIFY_FAILED: certificate has expired'
                  '(handshake.cc:393))')),
          db);
      await fillAndConnect(tester);

      expect(find.text(datesSentence), findsOneWidget);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D6: the dates sentence is whole on a narrow phone at double text',
        (tester) async {
      tester.platformDispatcher.textScaleFactorTestValue = 2.0;
      addTearDown(tester.platformDispatcher.clearTextScaleFactorTestValue);
      final db = AppDatabase(NativeDatabase.memory());
      addTearDown(db.close);
      final app = await pumpConnect(
          tester,
          _BadCertificateAdapter(
              cause: HandshakeException('Handshake error in client (OS Error: '
                  'CERTIFICATE_VERIFY_FAILED: certificate has expired'
                  '(handshake.cc:393))')),
          db,
          size: const Size(320, 480));
      await fillAndConnect(tester);

      final found = find.text(datesSentence);
      expect(found, findsOneWidget,
          reason: 'the whole sentence, word for word');
      final text = tester.widget<Text>(found);
      expect(text.maxLines, isNull, reason: 'nothing cuts it');
      expect(text.overflow, isNot(TextOverflow.ellipsis));
      expect(tester.takeException(), isNull, reason: 'no overflow');
      await closeApp(tester, app.db);
    });

    testWidgets('D6 attack: a plain network failure still blames the address',
        (tester) async {
      final db = AppDatabase(NativeDatabase.memory());
      addTearDown(db.close);
      final adapter = FakeHttpAdapter()
        ..fallback = (_) => const FakeResponse.connectionError();
      final app = await pumpConnect(tester, adapter, db);
      await fillAndConnect(tester);

      expect(find.textContaining("Can't reach music.example"), findsOneWidget);
      expect(find.textContaining('certificate'), findsNothing);
      await closeApp(tester, app.db);
    });
  });

  group('D7 [66]: a removed account', () {
    testWidgets('D7: the page does not assert the password changed',
        (tester) async {
      final app = await pumpApp(tester);
      await settle(tester);
      await signInAgain(tester);

      final page = find.byType(SignInAgainScreen);
      expect(page, findsOneWidget);
      expect(
          find.descendant(
              of: page, matching: find.textContaining('probably changed')),
          findsNothing,
          reason: 'the account may be gone: the page must not assert the '
              'password was changed');
      expect(
          find.descendant(
              of: page,
              matching:
                  find.textContaining('did not accept the saved password')),
          findsWidgets,
          reason: 'it still says what the server refused');
      expect(
          find.descendant(
              of: page, matching: find.textContaining('Sign in with the new')),
          findsNothing,
          reason: 'no new password is known to exist: the account may be gone');
      expect(
          find.descendant(
              of: page, matching: find.textContaining('Your music, playlists')),
          findsOneWidget,
          reason: 'the rest of the line stays');
      await closeApp(tester, app.db);
    });
  });

  group('D8: Wi-Fi only while on mobile data', () {
    Future<({AppDatabase db, FakePlaybackFacade facade, int serverId})> pumpOn(
      WidgetTester tester, {
      required NetworkKind network,
      bool wifiOnly = true,
    }) =>
        pumpApp(tester, overrides: [
          initialSettingsProvider
              .overrideWithValue(AppSettings(wifiOnlyDownloads: wifiOnly)),
          networkKindProvider.overrideWith((ref) => Stream.value(network)),
          downloadActionsProvider.overrideWithValue(_QuietActions()),
          localNotificationsProvider.overrideWithValue(_AllowedNotifications()),
        ]);

    Future<void> pressAlbumDownload(WidgetTester tester) async {
      await open(tester, '/home/album/al1');
      await tester.tap(find.byType(DownloadButton));
      await settle(tester);
    }

    testWidgets('D8: the song menu says Waiting for Wi-Fi, not Downloading',
        (tester) async {
      final app = await pumpOn(tester, network: NetworkKind.mobile);
      await open(tester, '/home/album/al1');
      await tester.tap(find.byTooltip('More options').at(1));
      await settle(tester);
      await tester.tap(find.text('Download'));
      await settle(tester);

      expect(find.text('Waiting for Wi-Fi'), findsOneWidget);
      expect(find.textContaining('Downloading'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('D8: the album button says Waiting for Wi-Fi', (tester) async {
      final app = await pumpOn(tester, network: NetworkKind.mobile);
      await pressAlbumDownload(tester);

      expect(find.text('Waiting for Wi-Fi'), findsOneWidget);
      expect(find.textContaining('Downloading'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('D8: the playlist button says Waiting for Wi-Fi',
        (tester) async {
      final app = await pumpOn(tester, network: NetworkKind.mobile);
      await open(tester, '/home/playlist/pl1');
      await tester.tap(find.byType(DownloadButton));
      await settle(tester);

      expect(find.text('Waiting for Wi-Fi'), findsOneWidget);
      expect(find.textContaining('Downloading'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D8: with no connection the press says Waiting for a connection, '
        'not Wi-Fi', (tester) async {
      final app = await pumpOn(tester, network: NetworkKind.none);
      await pressAlbumDownload(tester);

      expect(find.text('Waiting for a connection'), findsOneWidget);
      expect(find.text('Waiting for Wi-Fi'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets(
        'D8: with no connection it still waits for one when mobile data is '
        'allowed (mayTransfer is true, yet nothing can start)', (tester) async {
      final app =
          await pumpOn(tester, network: NetworkKind.none, wifiOnly: false);
      await pressAlbumDownload(tester);

      expect(find.text('Waiting for a connection'), findsOneWidget);
      expect(find.textContaining('Downloading'), findsNothing);
      await closeApp(tester, app.db);
    });

    testWidgets('D8 attack: mobile data allowed still promises the download',
        (tester) async {
      final app =
          await pumpOn(tester, network: NetworkKind.mobile, wifiOnly: false);
      await pressAlbumDownload(tester);

      expect(find.textContaining('Downloading Kodama'), findsOneWidget);
      await closeApp(tester, app.db);
    });
  });
}

/// An adapter that fails like a TLS handshake the phone does not trust: the
/// real HTTP adapter raises a [DioException] of type `unknown` with the
/// [HandshakeException] inside (not `badCertificate` - the walk proved that),
/// for a certificate it cannot verify or one whose dates are wrong ([cause]
/// carrying the platform's own words). It records every request that was sent.
class _BadCertificateAdapter implements HttpClientAdapter {
  _BadCertificateAdapter({this.cause});

  final HandshakeException? cause;
  final List<RequestOptions> requests = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    throw DioException(
      requestOptions: options,
      type: DioExceptionType.unknown,
      error: cause ??
          HandshakeException('Handshake error in client (OS Error: '
              'CERTIFICATE_VERIFY_FAILED: self signed certificate '
              'in certificate chain(handshake.cc:354))'),
    );
  }

  @override
  void close({bool force = false}) {}
}

/// A download press that only records itself: the toast is what these tests read.
class _QuietActions implements DownloadActions {
  @override
  Future<void> pin(PinTargetType type, String targetId,
      {AudioQuality? quality, List<String> alongside = const []}) async {}

  @override
  Future<void> unpin(PinTargetType type, String targetId) async {}

  @override
  Future<void> retry(Iterable<String> trackIds) async {}

  @override
  Future<void> stop(List<PinKey> pins) async {}

  @override
  Future<void> resume(List<PinKey> pins) async {}

  @override
  Future<void> removeAll() async {}
}

/// Notifications already allowed: the download-progress question is not shown.
class _AllowedNotifications extends LocalNotifications {
  @override
  Future<bool> areAllowed() async => true;
}

/// The reachability state stuck on "server away": what a stale, blink-filtered
/// state looks like when the server has just answered again.
class _AwayReachability extends ServerReachabilityNotifier {
  @override
  ServerReachability build() => ServerReachability.serverAway;
}
