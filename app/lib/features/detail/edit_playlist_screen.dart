import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../app/server_kind.dart';
import '../../core/logger.dart';
import '../../data/db/app_database.dart';
import '../../design/tokens.dart';
import '../common/playlist_actions.dart';
import '../providers.dart';

/// The most a playlist's name and its description keep: the server's own limits
/// (`server/encore_server/encore_server/library.py`, docs/17). The page refuses what the server
/// would refuse and names each limit (playlist rule 166).
const int kPlaylistNameLimit = 200;
const int kPlaylistCommentLimit = 300;

/// Edit playlist: the playlist's name and, on an Encore server that keeps one, its one-line
/// description. It replaces the old rename dialog (the playlist menu's `Edit playlist` row).
///
/// The picture of the drawing (its badge and the `Change picture` sheet) belongs to a later
/// slice and stands nowhere here.
class EditPlaylistScreen extends ConsumerWidget {
  const EditPlaylistScreen({super.key, required this.playlistId});

  final String playlistId;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // A playlist made on this phone may have received its server id since:
    // the page follows it, as the playlist page does (playlist rule 142).
    final id =
        ref.watch(resolvedPlaylistIdProvider(playlistId)).value ?? playlistId;
    final playlistAsync = ref.watch(playlistProvider(id));
    final username = ref.watch(activeServerProvider).value?.username;
    // The description stands where a server keeps one: an Encore server that says
    // it does (an older one has no field, so nothing typed could ever be kept), and
    // never on a plain music server, whose sync writes the music server's comment.
    final canDescribe = ref.watch(serverKindProvider) == ServerKind.encore &&
        (ref
                .watch(sessionProvider)
                .value
                ?.serverFeatures
                .contains('playlist-edit') ??
            false);

    if (playlistAsync.isLoading && !playlistAsync.hasValue) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }
    final playlist = playlistAsync.value;
    // The name and the description of a shared playlist are its maker's alone (N-56).
    if (playlist == null ||
        !isEditablePlaylist(playlist, username) ||
        playlist.role == 'editor') {
      return const _NotAvailable();
    }
    return _EditPlaylistForm(
      key: ValueKey(playlist.id),
      playlist: playlist,
      canDescribe: canDescribe,
    );
  }
}

class _EditPlaylistForm extends ConsumerStatefulWidget {
  const _EditPlaylistForm({
    super.key,
    required this.playlist,
    required this.canDescribe,
  });

  final PlaylistRow playlist;
  final bool canDescribe;

  @override
  ConsumerState<_EditPlaylistForm> createState() => _EditPlaylistFormState();
}

class _EditPlaylistFormState extends ConsumerState<_EditPlaylistForm> {
  late final TextEditingController _name;
  late final TextEditingController _description;

  /// What the fields held when the page opened: a change that arrives from
  /// another device while the person types never overwrites them (the page
  /// keeps what was typed; Save is the last word).
  late final String _keptName;
  late final String _keptComment;

  bool _saving = false;
  String? _problem;

  @override
  void initState() {
    super.initState();
    // Read now, when the page opens, and never again: a `late` field would take
    // whatever the playlist was at its first use, which can be after a pull.
    _name = TextEditingController(text: widget.playlist.name);
    _description = TextEditingController(text: widget.playlist.comment ?? '');
    _keptName = widget.playlist.name;
    _keptComment = widget.playlist.comment ?? '';
  }

  @override
  void dispose() {
    _name.dispose();
    _description.dispose();
    super.dispose();
  }

  int get _nameLength => _name.text.runes.length;
  int get _commentLength => _description.text.runes.length;
  bool get _nameTooLong => _nameLength > kPlaylistNameLimit;

  /// The limit counts only where the description field stands: a plain music
  /// server's longer comment (or an old Encore server's) is not something the
  /// person can type into, and must never lock the name.
  bool get _commentTooLong =>
      widget.canDescribe && _commentLength > kPlaylistCommentLimit;

  bool get _nameChanged => _name.text.trim() != _keptName.trim();
  bool get _commentChanged =>
      widget.canDescribe && _description.text.trim() != _keptComment.trim();

  /// Whether anything the page shows was changed (the description only where it stands).
  bool get _changed => _nameChanged || _commentChanged;

  bool get _canSave =>
      !_saving &&
      _name.text.trim().isNotEmpty &&
      !_nameTooLong &&
      !_commentTooLong;

  /// Closes the page, asking first when words were typed and changed
  /// (`Discard what you typed?`, common 210).
  Future<void> _close() async {
    if (_saving) return;
    if (!_changed) {
      Navigator.of(context).pop();
      return;
    }
    final discard = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Discard what you typed?'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(ctx).pop(false),
            child: const Text('Keep editing'),
          ),
          TextButton(
            style: TextButton.styleFrom(
                foregroundColor:
                    Theme.of(ctx).extension<EncoreColors>()?.danger),
            onPressed: () => Navigator.of(ctx).pop(true),
            child: const Text('Discard'),
          ),
        ],
      ),
    );
    if (discard != true || !mounted) return;
    Navigator.of(context).pop();
  }

  /// Keeps both fields on the phone first (the playlist page updates at once) and
  /// sends them later; the page closes only when the edit was taken.
  Future<void> _save() async {
    if (!_canSave) return;
    if (!_changed) {
      Navigator.of(context).pop();
      return;
    }
    setState(() {
      _saving = true;
      _problem = null;
    });
    var saved = false;
    try {
      final session = await ref.read(sessionProvider.future);
      if (session != null) {
        saved = await session.playlists.setDetails(
          widget.playlist.id,
          // Only what this page changed: a field left alone is `null`, so a
          // name-only edit never writes (or clears) another phone's description,
          // and a description-only edit never writes its older name.
          name: _nameChanged ? _name.text.trim() : null,
          comment: _commentChanged ? _description.text.trim() : null,
        );
      }
    } on Object catch (error) {
      // The session or the save threw: the page is not held any more, and the
      // sentence below says what happened.
      Log.warn('playlist', 'the edit could not be saved', error);
      saved = false;
    }
    if (!mounted) return;
    if (!saved) {
      setState(() {
        _saving = false;
        _problem = 'Could not save it. Try again.';
      });
      return;
    }
    Navigator.of(context).pop();
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return PopScope(
      canPop: !_saving && !_changed,
      onPopInvokedWithResult: (didPop, _) {
        if (!didPop) unawaited(_close());
      },
      child: Scaffold(
        body: SafeArea(
          bottom: false,
          child: Column(
            children: [
              Padding(
                padding: const EdgeInsets.fromLTRB(
                    Space.sm, Space.sm, Space.gutter, Space.sm),
                child: Row(
                  children: [
                    IconButton(
                      key: const Key('edit-playlist-close'),
                      tooltip: 'Close',
                      icon: const Icon(Icons.close_rounded),
                      onPressed: () => unawaited(_close()),
                    ),
                    const SizedBox(width: Space.xs),
                    Expanded(
                      child: Text('Edit playlist',
                          maxLines: 1,
                          overflow: TextOverflow.ellipsis,
                          style: context.text.titleLarge
                              ?.copyWith(fontWeight: FontWeight.w700)),
                    ),
                    const SizedBox(width: Space.sm),
                    FilledButton(
                      key: const Key('edit-playlist-save'),
                      onPressed: _canSave ? () => unawaited(_save()) : null,
                      child: const Text('Save'),
                    ),
                  ],
                ),
              ),
              Expanded(
                child: SingleChildScrollView(
                  padding: const EdgeInsets.fromLTRB(
                      Space.gutter, Space.lg, Space.gutter, Space.xxl),
                  child: Center(
                    child: ConstrainedBox(
                      constraints: const BoxConstraints(maxWidth: 560),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          _field(
                            key: const Key('edit-playlist-name'),
                            controller: _name,
                            label: 'NAME',
                            counter: _counter(_nameLength, kPlaylistNameLimit),
                            limit: _nameTooLong
                                ? 'A playlist name is at most '
                                    '$kPlaylistNameLimit characters.'
                                : null,
                          ),
                          if (widget.canDescribe) ...[
                            const SizedBox(height: Space.xl),
                            _field(
                              key: const Key('edit-playlist-description'),
                              controller: _description,
                              label: 'DESCRIPTION',
                              helper:
                                  "One line, shown under the playlist's name.",
                              counter: _counter(
                                  _commentLength, kPlaylistCommentLimit),
                              limit: _commentTooLong
                                  ? 'A description is at most '
                                      '$kPlaylistCommentLimit characters.'
                                  : null,
                              done: true,
                            ),
                          ],
                          if (_problem != null) ...[
                            const SizedBox(height: Space.lg),
                            Text(_problem!, style: TextStyle(color: c.danger)),
                          ],
                        ],
                      ),
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _field({
    required Key key,
    required TextEditingController controller,
    required String label,
    String? helper,
    String? counter,
    String? limit,
    bool done = false,
  }) {
    return TextField(
      key: key,
      controller: controller,
      textCapitalization: TextCapitalization.sentences,
      textInputAction: done ? TextInputAction.done : TextInputAction.next,
      // A field holding Arabic or Hebrew starts on the right; one holding
      // Latin starts on the left (common 146).
      textDirection: directionOfText(controller.text,
          fallback: Directionality.of(context)),
      onChanged: (_) => setState(() {}),
      onSubmitted: done ? (_) => unawaited(_save()) : null,
      decoration: InputDecoration(
        labelText: label,
        helperText: helper,
        helperMaxLines: 2,
        counterText: counter,
        errorText: limit,
        errorMaxLines: 2,
        isDense: true,
        contentPadding: const EdgeInsets.symmetric(vertical: Space.md),
        border: const UnderlineInputBorder(),
      ),
    );
  }

  /// The count of a field, shown from twenty characters before its limit.
  static String? _counter(int length, int limit) =>
      length >= limit - 20 ? '$length/$limit' : null;
}

/// The page when the playlist is gone, or is not this person's to edit: the same
/// words for both (playlist rules 8 and 11, common 183), and the back arrow.
class _NotAvailable extends StatelessWidget {
  const _NotAvailable();

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        leading: const BackButton(),
      ),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(Space.xl),
          child: Text(
            'This is not available.',
            textAlign: TextAlign.center,
            style: context.text.headlineSmall,
          ),
        ),
      ),
    );
  }
}

/// The direction of the first strong letter of [text] (common 146): a field holding
/// Arabic or Hebrew starts on the right even in an English app; one holding Latin
/// starts on the left even in an Arabic one. Marks, digits and spaces are passed
/// over, and [fallback] stands when there is no strong letter yet.
TextDirection directionOfText(String text, {required TextDirection fallback}) {
  for (final rune in text.runes) {
    if (_isRtlLetter(rune)) return TextDirection.rtl;
    if (_isLtrLetter(rune)) return TextDirection.ltr;
  }
  return fallback;
}

/// The scripts written right to left, by their Unicode blocks.
bool _isRtlLetter(int rune) =>
    (rune >= 0x0590 &&
        rune <=
            0x08FF) || // Hebrew, Arabic, Syriac, Thaana, NKo, Samaritan, Mandaic
    (rune >= 0xFB1D &&
        rune <= 0xFDFF) || // Hebrew and Arabic presentation forms
    (rune >= 0xFE70 && rune <= 0xFEFF) || // Arabic presentation forms B
    (rune >= 0x10800 && rune <= 0x10FFF) ||
    (rune >= 0x1E800 && rune <= 0x1EFFF);

/// Letters of the scripts written left to right, by a few wide blocks (enough to
/// tell "starts with a letter" from a digit, a space or punctuation).
bool _isLtrLetter(int rune) =>
    (rune >= 0x41 && rune <= 0x5A) || // A-Z
    (rune >= 0x61 && rune <= 0x7A) || // a-z
    (rune >= 0xC0 &&
        rune <=
            0x2FFF) || // Latin-1 and extended, Greek, Cyrillic, Armenian, ...
    (rune >= 0x3040 &&
        rune <= 0xA4CF) || // Japanese, Chinese, Korean, Indic, ...
    (rune >= 0xAC00 && rune <= 0xD7AF); // Hangul
