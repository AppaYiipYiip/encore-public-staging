import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../design/tokens.dart';
import '../../domain/invite_link.dart';

/// Takes a playlist link (N-56): one that was tapped or shared to the app, or one the person pastes here.
///
/// The code is only ever sent to the server the phone is signed in to: a link that names another server is refused in words.
class JoinPlaylistScreen extends ConsumerStatefulWidget {
  const JoinPlaylistScreen({super.key, this.text});

  /// The text that held the link, when the app was opened with one.
  final String? text;

  @override
  ConsumerState<JoinPlaylistScreen> createState() => _JoinPlaylistScreenState();
}

class _JoinPlaylistScreenState extends ConsumerState<JoinPlaylistScreen> {
  late final TextEditingController _field =
      TextEditingController(text: widget.text ?? '');
  String? _problem;
  bool _working = false;

  @override
  void dispose() {
    _field.dispose();
    super.dispose();
  }

  Future<String?> _join() async {
    final link = findPlaylistLink(_field.text);
    if (link == null) return 'That is not a playlist link.';
    final session = await ref.read(sessionProvider.future);
    final api = session?.encoreApi;
    if (session == null || api == null) {
      return 'Shared playlists need an Encore server.';
    }
    await session.whenAddressKnown();
    if (!link.isFor(
        knownKey: session.knownKey,
        addresses: [for (final e in session.endpoints.candidates) e.url])) {
      return 'That link is for another server than the one you are signed in to.';
    }
    final joined = await api.joinPlaylist(link.code);
    if (joined.isErr) return joined.failureOrNull!.message;
    final id = joined.valueOrNull!.id;
    await session.sync.refreshPlaylist(id);
    if (!mounted) return null;
    // The playlist's own page, in the library, in place of this one.
    context.go('/library/playlist/${Uri.encodeComponent(id)}');
    return null;
  }

  Future<void> _press() async {
    setState(() {
      _working = true;
      _problem = null;
    });
    final problem = await _join();
    if (!mounted) return;
    setState(() {
      _working = false;
      _problem = problem;
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Join a playlist')),
      body: ListView(
        padding: const EdgeInsets.all(Space.gutter),
        children: [
          const Text('Paste the link you were sent. The playlist appears in '
              'your library, and you can add, remove and move its songs.'),
          const SizedBox(height: Space.lg),
          TextField(
            controller: _field,
            minLines: 1,
            maxLines: 3,
            autocorrect: false,
            decoration: const InputDecoration(labelText: 'Playlist link'),
            onSubmitted: (_) => unawaited(_press()),
          ),
          if (_problem != null) ...[
            const SizedBox(height: Space.md),
            Text(_problem!,
                style: context.text.bodyMedium
                    ?.copyWith(color: context.colors.danger)),
          ],
          const SizedBox(height: Space.lg),
          FilledButton(
            onPressed: _working ? null : () => unawaited(_press()),
            child: const Text('Join'),
          ),
        ],
      ),
    );
  }
}
