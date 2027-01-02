import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/open_page.dart';
import '../../app/providers.dart';
import '../../app/share_out.dart';
import '../../core/logger.dart';
import '../../data/encore/encore_people.dart' show EncorePeopleApi;
import '../../data/people/people_client.dart';
import '../../design/tokens.dart';
import '../common/link_code.dart';
import 'people_providers.dart';

/// "Invite someone" on a server that has the people service (docs/35, docs/31).
/// One link: the friend opens it, chooses their own name and password on a
/// page, and their account is made. A link works once and does not last long;
/// open ones can be taken back. What to say to them, and how to get the app,
/// is the sender's own message: this only hands over the link.
///
/// An owner also chooses what the person becomes (ADR-092): a guest, or
/// someone who can bring their own friends in.
class ServiceInviteDialog extends ConsumerStatefulWidget {
  const ServiceInviteDialog({super.key});

  @override
  ConsumerState<ServiceInviteDialog> createState() => _ServiceInviteState();
}

class _ServiceInviteState extends ConsumerState<ServiceInviteDialog> {
  CreatedInvite? _made;
  String? _error;
  bool _busy = false;
  List<InviteRow>? _rows;
  PersonRole _role = PersonRole.guest;

  /// Why the admin pages did not open, said under the button.
  String? _pageNote;

  @override
  void initState() {
    super.initState();
    unawaited(_load());
  }

  Future<void> _load() async {
    final api = await ref.read(peopleApiProvider.future);
    final result = await api?.invites();
    if (!mounted) return;
    setState(() => _rows = result?.valueOrNull);
  }

  Future<void> _create() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final api = await ref.read(peopleApiProvider.future);
      // Only an owner is shown the choice (so it stays a guest for everybody
      // else), and the service ignores it from anybody who is not one.
      final encore = ref.read(encorePeopleApiProvider).value != null;
      final result =
          await api?.createInvite(role: encore ? PersonRole.guest : _role);
      if (!mounted) return;
      setState(() {
        _made = result?.valueOrNull;
        _error = result == null
            ? 'This server has no invitations.'
            : result.failureOrNull?.message;
      });
      if (result?.isOk ?? false) unawaited(_load());
    } on Object catch (error) {
      Log.warn('people', 'could not make an invitation', error);
      if (mounted) {
        setState(() => _error = 'Could not make an invitation. Try again.');
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _revoke(String id) async {
    final api = await ref.read(peopleApiProvider.future);
    await api?.revokeInvite(id);
    if (mounted) await _load();
  }

  /// The server's Away from home page, where the address is set up (REQ-ACC-14). [server] is the server at home, where alone the admin
  /// pages answer: the address of an app link, or a home-only web link.
  Future<void> _openAwayPage(Uri server) async {
    String? note;
    if (ref.read(networkKindProvider).value == NetworkKind.mobile) {
      note = 'The admin pages open only on your home Wi-Fi.';
    } else {
      final front = server.path
          .replaceFirst(RegExp(r'/encore/join/.*$'), '')
          .replaceAll(RegExp(r'/+$'), '');
      final page = Uri(
        scheme: server.scheme,
        host: server.host,
        port: server.hasPort ? server.port : null,
        path: '$front/encore/admin',
        fragment: '/away',
      );
      if (!await ref.read(pageOpenerProvider)(page)) {
        note = 'Open $page in a browser on your home Wi-Fi.';
      }
    }
    if (mounted) setState(() => _pageNote = note);
  }

  static const _months = [
    'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', //
    'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
  ];

  static String _day(DateTime d) => '${d.day} ${_months[d.month - 1]}';

  /// "Open until 23 Oct", plus what the person becomes when that is more than
  /// a guest and, for an owner looking at everybody's, who made it.
  String _line(InviteRow row, {required bool showWho}) {
    final state = switch (row.state) {
      'open' => 'Open until ${_day(row.expiresAt)}',
      'used' => 'Used by ${row.redeemedBy ?? 'someone'}',
      'expired' => 'Expired',
      'revoked' => 'Revoked',
      final other => other,
    };
    return [
      state,
      if (row.role == PersonRole.inviter) 'can invite',
      if (showWho && row.inviter.isNotEmpty) 'by ${row.inviter}',
    ].join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final made = _made;
    final owner = ref.watch(peopleProvider).value?.canManage ?? false;
    // An Encore server has owners and members: the second choice is another owner, who can invite and manage.
    final encore = ref.watch(encorePeopleApiProvider).value != null;
    return AlertDialog(
      title: const Text('Invite someone'),
      content: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(
              'Send them this link. They choose their own name and password. '
              'Each link works once.',
              style: context.text.bodyMedium,
            ),
            if (owner && made == null && encore) ...[
              const SizedBox(height: Space.md),
              Text(
                'They join as a listener. Looking after this server is given afterwards, never by the invitation.',
                style: context.text.bodySmall?.copyWith(color: c.onBgMuted),
              ),
            ],
            if (owner && made == null && !encore) ...[
              const SizedBox(height: Space.md),
              Text('They will be', style: context.text.titleSmall),
              const SizedBox(height: Space.xs),
              SegmentedButton<PersonRole>(
                showSelectedIcon: false,
                segments: const [
                  ButtonSegment(
                      value: PersonRole.guest, label: Text('A guest')),
                  ButtonSegment(
                      value: PersonRole.inviter,
                      label: Text('Someone who can invite')),
                ],
                selected: {_role},
                onSelectionChanged: (s) => setState(() => _role = s.single),
              ),
              const SizedBox(height: Space.xs),
              Text(
                _role == PersonRole.inviter
                    ? 'They can bring their own friends in as guests.'
                    : 'They listen. They cannot invite anyone.',
                style: context.text.bodySmall?.copyWith(color: c.onBgMuted),
              ),
            ],
            const SizedBox(height: Space.md),
            if (made == null)
              FilledButton(
                onPressed: _busy ? null : _create,
                child: _busy
                    ? const SizedBox.square(
                        dimension: 18,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Create invitation link'),
              )
            else ...[
              Container(
                width: double.infinity,
                padding: const EdgeInsets.all(Space.md),
                decoration: BoxDecoration(
                  color: c.surface,
                  borderRadius: BorderRadius.circular(Radii.card),
                ),
                child: SelectableText(made.url, style: context.text.bodySmall),
              ),
              const SizedBox(height: Space.sm),
              Text('Valid until ${_day(made.expiresAt)}, for one person.',
                  style: context.text.bodySmall?.copyWith(color: c.onBgMuted)),
              // A link with a home-network address opens only for somebody on that network: say so before it is sent, in the order a
              // person needs it - what is the matter, what fixes it, how - and not as an error: nothing is wrong with the link (F39).
              if (made.home != null ||
                  !EncorePeopleApi.worksAway(
                      Uri.tryParse(made.url) ?? Uri())) ...[
                const SizedBox(height: Space.md),
                Column(
                  key: const Key('invite-home-only'),
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Row(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Icon(Icons.info_outline_rounded,
                            size: 18, color: c.onBgMuted),
                        const SizedBox(width: Space.sm),
                        Expanded(
                          child: Text(
                            'This link only works on your home Wi-Fi.',
                            style: context.text.titleSmall,
                          ),
                        ),
                      ],
                    ),
                    const SizedBox(height: Space.xs),
                    Text(
                      'A friend who is away from home cannot open it. To '
                      'invite them, your server needs an internet address.',
                      style:
                          context.text.bodySmall?.copyWith(color: c.onBgMuted),
                    ),
                    const SizedBox(height: Space.xs),
                    // On an Encore server the server hands its addresses to a signed-in phone, so nothing is typed here; a plain
                    // music server cannot, and has no `encore` command.
                    Text(
                      encore
                          ? 'Tailscale, which is free, can give it one. Set it up '
                              'on your server\'s Away from home page, then make a '
                              'new invitation.'
                          : 'Tailscale, which is free, can give it one. Install it '
                              'on the computer that runs your server, then add the '
                              'address it gives you under Your server > Add an '
                              'address.',
                      style:
                          context.text.bodySmall?.copyWith(color: c.onBgMuted),
                    ),
                    if (encore)
                      TextButton(
                        onPressed: () => unawaited(
                            _openAwayPage(made.home ?? Uri.parse(made.url))),
                        child: const Text('Open Away from home'),
                      ),
                    if (_pageNote != null)
                      SelectableText(_pageNote!, style: context.text.bodySmall),
                    if (made.typed != null) ...[
                      const SizedBox(height: Space.sm),
                      SelectableText(
                        'With only a browser: on this Wi-Fi, type ${made.typed} '
                        'into it and enter the code ${made.code}.',
                        style: context.text.bodyMedium,
                      ),
                    ],
                  ],
                ),
              ],
              const SizedBox(height: Space.lg),
              // For somebody sitting next to you: their own camera reads it
              // and offers to open the link in Encore. Light on dark, the way
              // a code is read.
              Center(child: LinkCode(data: made.url)),
              const SizedBox(height: Space.xs),
              Center(
                child: Text(
                  made.home == null
                      ? 'Or let them scan this with their camera.'
                      : 'Or let them scan this with their camera, if they have Encore.',
                  style: context.text.bodySmall?.copyWith(color: c.onBgMuted),
                ),
              ),
            ],
            if (_error != null) ...[
              const SizedBox(height: Space.sm),
              Text(_error!,
                  style: context.text.bodyMedium?.copyWith(color: c.danger)),
            ],
            if (_rows != null && _rows!.isNotEmpty) ...[
              const SizedBox(height: Space.lg),
              Text('Invitations', style: context.text.titleSmall),
              for (final row in _rows!.take(10))
                Padding(
                  padding: const EdgeInsets.only(top: Space.xs),
                  child: Row(
                    children: [
                      Expanded(
                        child: Text(_line(row, showWho: owner),
                            style: context.text.bodyMedium),
                      ),
                      if (row.isOpen)
                        TextButton(
                          onPressed: () => unawaited(_revoke(row.id)),
                          child: const Text('Revoke'),
                        ),
                    ],
                  ),
                ),
            ],
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Close'),
        ),
        if (made != null) ...[
          TextButton.icon(
            onPressed: () async {
              final messenger = ScaffoldMessenger.of(context);
              // An app link needs the words around it, for a phone that cannot tap it.
              await Clipboard.setData(ClipboardData(
                  text: made.home == null ? made.url : made.message));
              if (!context.mounted) return;
              Navigator.of(context).pop();
              messenger.showSnackBar(SnackBar(
                content: Text(
                    made.home == null ? 'Link copied.' : 'Message copied.'),
              ));
            },
            icon: const Icon(Icons.copy_rounded, size: 18),
            label: Text(made.home == null ? 'Copy link' : 'Copy message'),
          ),
          FilledButton.icon(
            onPressed: () async {
              final messenger = ScaffoldMessenger.of(context);
              final opened =
                  await ref.read(shareOutProvider).text(made.message);
              if (opened || !context.mounted) return;
              // No share sheet on this phone: the link can still be copied.
              messenger.showSnackBar(const SnackBar(
                content: Text('Could not open sharing. Copy the link instead.'),
              ));
            },
            icon: const Icon(Icons.ios_share_rounded, size: 18),
            label: const Text('Share'),
          ),
        ],
      ],
    );
  }
}
