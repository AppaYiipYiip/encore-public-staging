/// Playlists two people of one server add to (N-56): what the screens ask about them, and the members' list.
library;

import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../app/share_out.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../data/encore/encore_models.dart';
import '../../data/encore/encore_people.dart';
import '../../design/tokens.dart';
import '../../domain/invite_link.dart';
import '../common/encore_sheet.dart';
import '../common/format.dart';
import '../providers.dart';

/// Whether this server shares playlists (an Encore server that says so). Everything below is hidden without it.
final sharedPlaylistsOnProvider = Provider.autoDispose<bool>((ref) =>
    ref.watch(serverKindProvider) == ServerKind.encore &&
    (ref.watch(serverFeaturesProvider).value?.contains('shared-playlists') ??
        false));

/// Who added each song of a playlist, by entry id.
final playlistAddedByProvider = StreamProvider.autoDispose
    .family<Map<String, String>, String>((ref, id) =>
        ref.watch(libraryRepositoryProvider)?.watchAddedBy(id) ??
        const Stream.empty());

/// Who can edit a shared playlist, the maker first; empty when it is not shared.
List<EncorePlaylistPerson> peopleOf(PlaylistRow playlist) {
  final stored = playlist.peopleJson;
  if (stored == null) return const [];
  try {
    return [
      for (final one in (jsonDecode(stored) as List))
        EncorePlaylistPerson.fromJson((one as Map).cast<String, dynamic>()),
    ];
  } on FormatException catch (error) {
    Log.warn('playlist', 'could not read who can edit a playlist', error);
    return const [];
  }
}

/// Whether this person made [playlist]: only then may they rename it, delete it and say who is in it.
bool isMadeByMe(PlaylistRow playlist) => playlist.role != 'editor';

/// The words under a shared playlist's name: who made it and how many can edit it; `null` when it is not shared.
String? sharedLine(PlaylistRow playlist) {
  final people = peopleOf(playlist);
  if (people.isEmpty) return null;
  final maker = playlist.makerName;
  return [
    if (maker != null && maker.isNotEmpty) '$maker made it',
    '${people.length} people can edit',
  ].join(' • ');
}

Future<bool> _ask(BuildContext context,
    {required String title,
    required String words,
    required String action}) async {
  final yes = await showDialog<bool>(
    context: context,
    builder: (dialog) => AlertDialog(
      title: Text(title),
      content: Text(words),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(dialog).pop(false),
          child: const Text('Cancel'),
        ),
        FilledButton(
          onPressed: () => Navigator.of(dialog).pop(true),
          child: Text(action),
        ),
      ],
    ),
  );
  return yes == true;
}

/// The list of who can edit [playlistId]. The maker takes people out and hands out the link there; anybody else may leave.
/// With [makeLink] the maker's link is made as the list opens. [onLeft] runs after this person left.
Future<void> showPlaylistPeople(
  BuildContext context, {
  required String playlistId,
  bool makeLink = false,
  VoidCallback? onLeft,
}) {
  return showEncoreSheet<void>(
    context: context,
    useRootNavigator: true,
    builder: (_) => _PeopleSheet(
        playlistId: playlistId, makeLink: makeLink, onLeft: onLeft),
  );
}

class _PeopleSheet extends ConsumerStatefulWidget {
  const _PeopleSheet(
      {required this.playlistId, required this.makeLink, this.onLeft});

  final String playlistId;
  final bool makeLink;
  final VoidCallback? onLeft;

  @override
  ConsumerState<_PeopleSheet> createState() => _PeopleSheetState();
}

class _PeopleSheetState extends ConsumerState<_PeopleSheet> {
  /// This person's id on the server, asked once: which row says "you".
  String? _me;

  /// The link made while this list is open: "Invite someone" hands out the same one. Forgotten when the server ends it.
  String? _link;
  bool _linkWorksAway = true;
  String? _problem;
  bool _working = false;

  @override
  void initState() {
    super.initState();
    unawaited(_learn());
    if (widget.makeLink) unawaited(Future.microtask(_makeLink));
  }

  Future<void> _learn() async {
    final session = await ref.read(sessionProvider.future);
    final me = (await session?.encoreApi?.me())?.valueOrNull;
    if (!mounted) return;
    setState(() => _me = me?.id);
  }

  /// One thing asked of the server while the person waits; what it says when it does not work is shown here.
  Future<void> _run(Future<String?> Function() work) async {
    setState(() {
      _working = true;
      _problem = null;
    });
    final problem = await work();
    if (!mounted) return;
    setState(() {
      _working = false;
      _problem = problem;
    });
  }

  Future<void> _remove(EncorePlaylistPerson person) async {
    final yes = await _ask(
      context,
      title: 'Remove ${person.name}?',
      words: 'The playlist leaves their library. The songs they added stay. '
          'Links you sent before stop working.',
      action: 'Remove',
    );
    if (!yes || !mounted) return;
    await _run(() async {
      final session = await ref.read(sessionProvider.future);
      final api = session?.encoreApi;
      if (session == null || api == null) return 'Not connected.';
      final done = await api.removeFromPlaylist(widget.playlistId, person.id);
      if (done.isErr) return done.failureOrNull!.message;
      // Taking somebody out ends every link on the server.
      if (mounted) setState(() => _link = null);
      await session.sync.refreshPlaylist(widget.playlistId);
      return null;
    });
  }

  Future<void> _leave(PlaylistRow playlist) async {
    final yes = await _ask(
      context,
      title: 'Leave this playlist?',
      words: '"${playlist.name}" leaves your library. The songs stay with it.',
      action: 'Leave',
    );
    if (!yes || !mounted) return;
    final session = await ref.read(sessionProvider.future);
    if (session == null || !mounted) return;
    // Queued like any edit: it works without a connection too.
    await session.playlists.delete(playlist.id);
    if (!mounted) return;
    Navigator.of(context).pop();
    widget.onLeft?.call();
  }

  /// Asks the server for a link, unless this list already holds one.
  Future<void> _makeLink() async {
    if (_link != null || _working) return;
    await _run(() async {
      final session = await ref.read(sessionProvider.future);
      final api = session?.encoreApi;
      if (session == null || api == null) return 'Not connected.';
      // A playlist made a moment ago may not have reached the server yet.
      await session.outbox.flush();
      final code = await api.playlistInvite(widget.playlistId);
      if (code.isErr) return code.failureOrNull!.message;
      final address = EncorePeopleApi.invitationAddress(
          [for (final e in session.endpoints.candidates) e.url],
          session.endpoints.current.url);
      if (!mounted) return null;
      setState(() {
        _link = PlaylistLink.build(address, code.valueOrNull!,
                serverId: session.knownKey)
            .toString();
        _linkWorksAway = EncorePeopleApi.worksAway(address);
      });
      return null;
    });
  }

  Future<void> _share() async {
    await _makeLink();
    final link = _link;
    if (link == null || !mounted) return;
    final opened = await ref.read(shareOutProvider).text(link);
    if (!opened && mounted) {
      setState(() => _problem = 'Could not open sharing. Copy the link.');
    }
  }

  Future<void> _copy(String link) async {
    final messenger = ScaffoldMessenger.of(context);
    await Clipboard.setData(ClipboardData(text: link));
    messenger.showSnackBar(const SnackBar(content: Text('Link copied.')));
  }

  Future<void> _withdraw() => _run(() async {
        final session = await ref.read(sessionProvider.future);
        final api = session?.encoreApi;
        if (api == null) return 'Not connected.';
        final done = await api.withdrawPlaylistInvites(widget.playlistId);
        if (done.isErr) return done.failureOrNull!.message;
        if (mounted) {
          setState(() => _link = null);
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
              content: Text('Links sent before no longer work.')));
        }
        return null;
      });

  @override
  Widget build(BuildContext context) {
    final playlist = ref.watch(playlistProvider(widget.playlistId)).value;
    if (playlist == null || playlist.deletedAtMs != null) {
      return const Padding(
        padding: EdgeInsets.all(Space.xl),
        child: Text('This playlist is not in your library any more.'),
      );
    }
    final mine = isMadeByMe(playlist);
    final people = peopleOf(playlist);
    final maker = playlist.makerName ?? playlist.owner ?? '';
    final rows = people.isNotEmpty
        ? people
        : [EncorePlaylistPerson(id: _me ?? '', name: maker, role: 'owner')];
    return ListView(
      shrinkWrap: true,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(
              Space.gutter, Space.sm, Space.gutter, Space.sm),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(playlist.name, style: context.text.titleLarge),
              Text(
                [
                  if (maker.isNotEmpty) '$maker made it',
                  plural(playlist.songCount, 'song'),
                ].join(' • '),
                style: context.text.bodyMedium,
              ),
              const SizedBox(height: Space.md),
              Text('People who can edit', style: context.text.titleSmall),
            ],
          ),
        ),
        for (final person in rows)
          ListTile(
            title: Text(person.name),
            subtitle: Text([
              if (person.isMaker) 'made it' else 'can edit',
              if (person.id == _me) 'you',
            ].join(' • ')),
            trailing: person.isMaker
                ? null
                : mine
                    ? TextButton(
                        onPressed: _working ? null : () => _remove(person),
                        child: const Text('Remove'),
                      )
                    : person.id == _me
                        ? TextButton(
                            onPressed: _working ? null : () => _leave(playlist),
                            child: const Text('Leave'),
                          )
                        : null,
          ),
        // Without the server's answer no row is known to be "you": leaving is still offered.
        if (!mine && _me == null)
          ListTile(
            leading: const Icon(Icons.logout_rounded),
            title: const Text('Leave playlist'),
            onTap: () => _leave(playlist),
          ),
        if (mine) ...[
          ListTile(
            key: const Key('playlist-invite'),
            enabled: !_working,
            leading: const Icon(Icons.person_add_alt_outlined),
            title: const Text('Invite someone'),
            subtitle: const Text('A link that works for 7 days.'),
            onTap: _share,
          ),
          if (_link case final link?)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  SelectableText(link),
                  const Text('For somebody who has an account on your server.'),
                  if (!_linkWorksAway)
                    const Text('It works on your home network only.'),
                  Row(
                    children: [
                      TextButton(
                        onPressed: () => unawaited(_copy(link)),
                        child: const Text('Copy link'),
                      ),
                      TextButton(
                        onPressed: () => unawaited(_share()),
                        child: const Text('Share'),
                      ),
                    ],
                  ),
                ],
              ),
            ),
          ListTile(
            enabled: !_working,
            leading: const Icon(Icons.link_off_rounded),
            title: const Text('Turn off the links you sent'),
            onTap: _withdraw,
          ),
        ],
        if (_problem != null)
          Padding(
            padding: const EdgeInsets.symmetric(
                horizontal: Space.gutter, vertical: Space.sm),
            child: Text(_problem!,
                style: context.text.bodyMedium
                    ?.copyWith(color: context.colors.danger)),
          ),
        Padding(
          padding: const EdgeInsets.fromLTRB(
              Space.gutter, Space.sm, Space.gutter, Space.lg),
          child: Text(
            'Only this playlist is shared. Your library and likes stay private.',
            style: context.text.bodySmall,
          ),
        ),
      ],
    );
  }
}
