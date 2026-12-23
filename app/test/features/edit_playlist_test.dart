import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart' show Value;
import 'package:encore/app/providers.dart';
import 'package:encore/app/server_kind.dart';
import 'package:encore/app/session.dart';
import 'package:encore/data/db/app_database.dart';
import 'package:encore/features/detail/edit_playlist_screen.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_riverpod/misc.dart' show Override;
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';

import '../support/fake_encore_server.dart';
import '../support/test_app.dart';

/// The Edit playlist page (the drawing `edit-playlist`): the name, and on an Encore
/// server that keeps it, the one-line description - in the playlist menu in place of
/// the old rename dialog, saved to the phone first and sent later.
void main() {
  setUpAll(loadAppFonts);

  const playlistId = 'pl_11111111111111111111111111';

  late FakeEncoreServer server;
  ServerSession? built;

  Future<void> pumpUntil(WidgetTester tester, bool Function() done) async {
    for (var i = 0; i < 100 && !done(); i++) {
      await tester.pump(const Duration(milliseconds: 20));
    }
  }

  /// The app over a real Encore session, with [playlistId] in the phone's library and on
  /// the server. [oldServer] is an Encore server from before the description.
  Future<({AppDatabase db, int serverId})> openEncore(
    WidgetTester tester, {
    bool oldServer = false,
    String name = 'Road trip',
    String? comment,
    List<Override> overrides = const [],
  }) async {
    server = FakeEncoreServer()..hasPlaylistEdit = !oldServer;
    server.addPlaylist(playlistId, name, [], comment: comment);
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      overrides: overrides,
      session: (ref) async {
        final db = ref.read(databaseProvider);
        final row = (await db.select(db.servers).get()).first;
        // This phone has been moved onto an Encore server.
        await (db.update(db.servers)..where((s) => s.id.equals(row.id))).write(
            const ServersCompanion(capabilitiesJson: Value('{"encore":true}')));
        final serverRow = await (db.select(db.servers)
              ..where((s) => s.id.equals(row.id)))
            .getSingle();
        final session = await ServerSession.create(
          verifyAddresses: false,
          db: db,
          server: serverRow,
          password: 'x',
          dio: Dio()..httpClientAdapter = server.adapter,
        );
        ref.onDispose(() => unawaited(session.dispose()));
        built = session;
        unawaited(session.start());
        return session;
      },
    );
    await settle(tester);
    // The server's feature words are learned in the first moments of a session.
    await pumpUntil(tester, () => built?.serverFeatures.isNotEmpty ?? false);
    // The page reads the phone's row: a pull may already have brought it.
    final there = await (app.db.select(app.db.playlists)
          ..where((p) => p.id.equals(playlistId)))
        .getSingleOrNull();
    if (there == null) {
      await app.db.into(app.db.playlists).insert(PlaylistsCompanion.insert(
            serverId: app.serverId,
            id: playlistId,
            name: name,
            comment: Value(comment),
            owner: const Value('marwa'),
            entriesFetchedAtMs: const Value(1),
          ));
    }
    return (db: app.db, serverId: app.serverId);
  }

  Future<void> openPlaylistPage(WidgetTester tester) async {
    GoRouter.of(tester.element(find.byType(Scaffold).first))
        .go('/home/playlist/$playlistId');
    await settle(tester);
  }

  Future<void> openEditPage(WidgetTester tester) async {
    await tester.tap(find.byTooltip('More options').first);
    await settle(tester);
    await tester.tap(find.text('Edit playlist'));
    await settle(tester);
  }

  Future<void> close(WidgetTester tester, AppDatabase db) async {
    built?.onBackground();
    await tester.pump(const Duration(milliseconds: 100));
    await closeApp(tester, db);
  }

  final nameField = find.byKey(const Key('edit-playlist-name'));
  final descriptionField = find.byKey(const Key('edit-playlist-description'));
  final saveButton = find.byKey(const Key('edit-playlist-save'));

  bool saveIsDimmed(WidgetTester tester) =>
      tester.widget<FilledButton>(saveButton).onPressed == null;

  Future<PlaylistRow> row(AppDatabase db) =>
      (db.select(db.playlists)..where((p) => p.id.equals(playlistId)))
          .getSingle();

  testWidgets(
      'the menu row Edit playlist opens the page, and Save keeps the name and shows it on the playlist page at once',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    expect(find.byType(EditPlaylistScreen), findsOneWidget);
    expect(find.text('Edit playlist'), findsOneWidget);
    await tester.enterText(nameField, 'Road trip home');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);

    expect(find.byType(EditPlaylistScreen), findsNothing,
        reason: 'Save closes the page');
    expect((await row(app.db)).name, 'Road trip home',
        reason: 'the phone\'s row changed at once');
    expect(find.text('Road trip home'), findsWidgets,
        reason: 'the playlist page shows the new name');

    // The outbox delivers it to the server by itself.
    await pumpUntil(tester,
        () => server.playlists[playlistId]!['name'] == 'Road trip home');
    expect(server.playlists[playlistId]!['name'], 'Road trip home');
    await close(tester, app.db);
  });

  testWidgets(
      'a description is saved with the name and stands under the playlist\'s name',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    expect(find.text('DESCRIPTION'), findsOneWidget,
        reason: 'an Encore server that keeps one shows the field');
    await tester.enterText(nameField, 'Road trip home');
    await tester.enterText(descriptionField, 'Songs for the long way home.');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);

    expect((await row(app.db)).comment, 'Songs for the long way home.');
    final shown = find.text('Songs for the long way home.');
    expect(shown, findsOneWidget);
    final line = tester.getTopLeft(shown);
    final counts = tester.getTopLeft(find.textContaining('0 songs'));
    expect(line.dy, lessThan(counts.dy),
        reason: 'the description comes first, then owner, songs and time');
    await close(tester, app.db);
  });

  testWidgets(
      'an empty or space-only name keeps Save dimmed and never closes the page',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    for (final words in ['', '   ']) {
      await tester.enterText(nameField, words);
      await tester.pump();
      expect(saveIsDimmed(tester), isTrue);
      await tester.tap(saveButton);
      await settle(tester);
      expect(find.byType(EditPlaylistScreen), findsOneWidget,
          reason: 'an empty name never closes it');
    }
    await close(tester, app.db);
  });

  testWidgets(
      'leaving with changed words asks Discard what you typed?: Keep editing stays, Discard leaves',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);
    await tester.enterText(nameField, 'Another name');
    await tester.pump();

    await tester.tap(find.byKey(const Key('edit-playlist-close')));
    await settle(tester);
    expect(find.text('Discard what you typed?'), findsOneWidget);
    await tester.tap(find.text('Keep editing'));
    await settle(tester);
    expect(find.byType(EditPlaylistScreen), findsOneWidget);

    // The phone's Back asks the same question.
    await tester.binding.handlePopRoute();
    await settle(tester);
    expect(find.text('Discard what you typed?'), findsOneWidget);
    await tester.tap(find.text('Discard'));
    await settle(tester);
    expect(find.byType(EditPlaylistScreen), findsNothing);
    await close(tester, app.db);
  });

  testWidgets(
      'a playlist that is gone, or is not mine, says This is not available. and opens no fields',
      (tester) async {
    final app = await openEncore(tester);
    const localOnly = 'pl_33333333333333333333333333';
    await app.db.into(app.db.playlists).insert(PlaylistsCompanion.insert(
          serverId: app.serverId,
          id: localOnly,
          name: 'Theirs',
          owner: const Value('someone-else'),
          entriesFetchedAtMs: const Value(1),
        ));
    final router = GoRouter.of(tester.element(find.byType(Scaffold).first));

    router.go('/edit-playlist/pl_22222222222222222222222222');
    await settle(tester);
    expect(find.text('This is not available.'), findsOneWidget);
    expect(nameField, findsNothing);

    router.go('/edit-playlist/$localOnly');
    await settle(tester);
    expect(find.text('This is not available.'), findsOneWidget);
    expect(nameField, findsNothing,
        reason: 'the route never opens the fields of a playlist I do not edit');
    await close(tester, app.db);
  });

  testWidgets('a server from before the description shows the name only',
      (tester) async {
    final app = await openEncore(tester, oldServer: true);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    expect(nameField, findsOneWidget);
    expect(find.text('DESCRIPTION'), findsNothing);
    expect(descriptionField, findsNothing,
        reason:
            'a text typed there could never be kept, and would be lost without a word');
    await close(tester, app.db);
  });

  testWidgets(
      'a long comment on a server that keeps no description never locks the name: the limit counts only where the field stands',
      (tester) async {
    // The music server's comment can be longer than a description (a plain
    // music server writes it, not this app), and this server has no field.
    final app = await openEncore(tester,
        oldServer: true, comment: 'c' * (kPlaylistCommentLimit + 1));
    await openPlaylistPage(tester);
    await openEditPage(tester);

    expect(descriptionField, findsNothing);
    await tester.enterText(nameField, 'Road trip home');
    await tester.pump();
    expect(saveIsDimmed(tester), isFalse,
        reason:
            'nothing here can be typed into a description, so its limit cannot lock the name');
    await tester.tap(saveButton);
    await settle(tester);

    expect(find.byType(EditPlaylistScreen), findsNothing,
        reason: 'the rename is saved');
    expect((await row(app.db)).name, 'Road trip home');
    await close(tester, app.db);
  });

  testWidgets(
      'at text 2.0 the page still lays out and every field is reachable',
      (tester) async {
    tester.platformDispatcher.textScaleFactorTestValue = 2;
    addTearDown(tester.platformDispatcher.clearAllTestValues);
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    expect(tester.takeException(), isNull, reason: 'nothing overflows');
    expect(nameField, findsOneWidget);
    expect(descriptionField, findsOneWidget);
    await close(tester, app.db);
  });

  test('a field follows its first strong letter (common 146)', () {
    expect(directionOfText('Songs', fallback: TextDirection.rtl),
        TextDirection.ltr);
    expect(directionOfText('أغاني', fallback: TextDirection.ltr),
        TextDirection.rtl);
    expect(directionOfText('עברית', fallback: TextDirection.ltr),
        TextDirection.rtl);
    expect(
        directionOfText('123 ', fallback: TextDirection.rtl), TextDirection.rtl,
        reason: 'digits and spaces are not strong: the page keeps its own');
  });

  testWidgets(
      'the name counter shows from twenty before the limit, and Save refuses a name or a description over it',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    await tester.enterText(nameField, 'a' * 179);
    await tester.pump();
    expect(find.text('179/200'), findsNothing,
        reason: 'no counter far from the limit');
    await tester.enterText(nameField, 'a' * 199);
    await tester.pump();
    expect(find.text('199/200'), findsOneWidget);
    expect(saveIsDimmed(tester), isFalse);

    await tester.enterText(nameField, 'a' * 201);
    await tester.pump();
    expect(find.text('201/200'), findsOneWidget);
    expect(find.text('A playlist name is at most 200 characters.'),
        findsOneWidget);
    expect(saveIsDimmed(tester), isTrue,
        reason: 'the server has no room for it');

    await tester.enterText(nameField, 'Road trip');
    await tester.enterText(descriptionField, 'b' * 301);
    await tester.pump();
    expect(find.text('301/300'), findsOneWidget);
    expect(
        find.text('A description is at most 300 characters.'), findsOneWidget);
    expect(saveIsDimmed(tester), isTrue);
    await close(tester, app.db);
  });

  testWidgets(
      'a long description is one line with an ellipsis under the name, and the screen reader reads it whole',
      (tester) async {
    final handle = tester.ensureSemantics();
    final long =
        'Songs for the long way home, ${List.filled(18, 'and then some ').join()}';
    final app = await openEncore(tester, comment: long);
    await openPlaylistPage(tester);

    final line = tester.widget<Text>(find.text(long));
    expect(line.maxLines, 1);
    expect(line.overflow, TextOverflow.ellipsis);
    expect(find.bySemanticsLabel(long), findsOneWidget,
        reason: 'the whole description is read, not the cut words');
    handle.dispose();
    await close(tester, app.db);
  });

  testWidgets(
      'another playlist with the same name is allowed, and nothing is said',
      (tester) async {
    final app = await openEncore(tester);
    await openPlaylistPage(tester);
    await openEditPage(tester);

    await tester.enterText(nameField, 'Late night'); // another playlist's name
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);

    expect((await row(app.db)).name, 'Late night');
    expect(find.textContaining('Another playlist'), findsNothing);
    expect(find.byType(SnackBar), findsNothing);
    await close(tester, app.db);
  });

  testWidgets('clearing the description removes it', (tester) async {
    final app = await openEncore(tester, comment: 'Old words.');
    await openPlaylistPage(tester);
    await openEditPage(tester);

    await tester.enterText(descriptionField, '');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);

    expect((await row(app.db)).comment, isNull);
    await close(tester, app.db);
  });

  /// The last PATCH the app sent for this playlist, as its body.
  Future<Map<String, Object?>> lastPatch() async {
    final request = server.adapter.requests.lastWhere((r) =>
        r.method == 'PATCH' && r.uri.path.endsWith('/playlists/$playlistId'));
    return (jsonDecode(request.body) as Map).cast<String, Object?>();
  }

  testWidgets('a rename alone sends no description', (tester) async {
    final app =
        await openEncore(tester, comment: 'Songs for the long way home.');
    await openPlaylistPage(tester);
    await openEditPage(tester);
    await tester.enterText(nameField, 'Road trip home');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);
    await pumpUntil(tester,
        () => server.playlists[playlistId]!['name'] == 'Road trip home');

    final body = await lastPatch();
    expect(body['name'], 'Road trip home');
    expect(body.containsKey('comment'), isFalse,
        reason:
            'the description was not edited here: it must not overwrite or clear another phone\'s');
    await close(tester, app.db);
  });

  testWidgets('a description edit alone sends no name', (tester) async {
    final app = await openEncore(tester, comment: 'Old words.');
    await openPlaylistPage(tester);
    await openEditPage(tester);
    await tester.enterText(descriptionField, 'New words.');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);
    await pumpUntil(
        tester, () => server.playlists[playlistId]!['comment'] == 'New words.');

    final body = await lastPatch();
    expect(body['comment'], 'New words.');
    expect(body.containsKey('name'), isFalse,
        reason:
            'the name was not edited here: it must not write an older one over another phone\'s');
    await close(tester, app.db);
  });

  testWidgets(
      'a session that cannot be read says so and leaves the page closable',
      (tester) async {
    final app = await pumpApp(
      tester,
      size: const Size(390, 1400),
      session: (ref) async => throw StateError('the session could not be read'),
    );
    final router = GoRouter.of(tester.element(find.byType(Scaffold).first));
    unawaited(router.push('/edit-playlist/pl1'));
    await settle(tester);
    await tester.enterText(nameField, 'Road trip home');
    await tester.pump();
    await tester.tap(saveButton);
    await settle(tester);

    expect(tester.takeException(), isNull,
        reason: 'the page handles a session that cannot be read');
    expect(find.text('Could not save it. Try again.'), findsOneWidget);

    await tester.tap(find.byKey(const Key('edit-playlist-close')));
    await settle(tester);
    expect(find.text('Discard what you typed?'), findsOneWidget,
        reason: 'Save no longer holds the page');
    await tester.tap(find.text('Discard'));
    await settle(tester);
    expect(find.byType(EditPlaylistScreen), findsNothing);
    await closeApp(tester, app.db);
  });

  testWidgets(
      'the baseline of a field is what the page opened with, not what a pull brought later',
      (tester) async {
    final app = await openEncore(tester,
        comment: 'Opened with this.',
        overrides: [
          serverKindProvider.overrideWith((ref) => ref.watch(_kind))
        ]);
    await openPlaylistPage(tester);
    await openEditPage(tester);
    expect(descriptionField, findsNothing,
        reason: 'the phone has not learned that the server keeps one yet');

    // A pull brings another phone's description while the page is open.
    await (app.db.update(app.db.playlists)
          ..where((p) => p.id.equals(playlistId)))
        .write(const PlaylistsCompanion(comment: Value('Changed elsewhere.')));
    await settle(tester);

    // The phone learns it is an Encore server: the description field appears.
    final container = ProviderScope.containerOf(
        tester.element(find.byType(EditPlaylistScreen)));
    container.read(_kind.notifier).set(ServerKind.encore);
    await settle(tester);
    expect(descriptionField, findsOneWidget);

    // Nothing was typed: leaving asks nothing, and the field is compared with
    // the text the page opened with, not with the pull's newer one.
    await tester.tap(find.byKey(const Key('edit-playlist-close')));
    await settle(tester);
    expect(find.text('Discard what you typed?'), findsNothing);
    expect(find.byType(EditPlaylistScreen), findsNothing);
    await close(tester, app.db);
  });
}

class _Kind extends Notifier<ServerKind> {
  @override
  ServerKind build() => ServerKind.plain;
  void set(ServerKind value) => state = value;
}

final _kind = NotifierProvider<_Kind, ServerKind>(_Kind.new);
