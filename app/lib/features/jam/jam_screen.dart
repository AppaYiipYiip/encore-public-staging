import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../../design/tokens.dart';
import '../ai/ai_label.dart';
import '../ai/ai_providers.dart';
import '../people/people_providers.dart';
import 'jam_ended.dart';
import 'jam_faces.dart';
import 'jam_faces_model.dart';
import 'jam_providers.dart';
import 'jam_wiring.dart';

/// Jam: listen together (P4-02, design S-50). Opening the page shows the person's Jam with its code, an empty one if they had none, and
/// changes nothing that plays. Everybody who joins hears the same song at the same moment, adds songs and controls it. A phone can be a
/// remote instead; the host can make one phone the only one that plays.
class JamScreen extends ConsumerStatefulWidget {
  const JamScreen({super.key});

  @override
  ConsumerState<JamScreen> createState() => _JamScreenState();
}

class _JamScreenState extends ConsumerState<JamScreen> {
  /// The one look made for each opening of the page: never again because the Jam went away, or leaving would start another.
  bool _tried = false;
  bool _opening = false;

  /// A Jam was shown on this page: one that is gone now did not "fail to start".
  bool _hadJam = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _openIfKnown());
  }

  /// Once the server has said it has Jam.
  void _openIfKnown() {
    if (!mounted || _tried) return;
    if (ref.read(jamServerProvider).value == null) return;
    _tried = true;
    unawaited(_open());
  }

  Future<void> _open() async {
    setState(() => _opening = true);
    await ref.read(jamControllerProvider.notifier).open();
    if (mounted) setState(() => _opening = false);
  }

  @override
  Widget build(BuildContext context) {
    final jam = ref.watch(jamControllerProvider);
    ref.listen(jamServerProvider, (_, __) => _openIfKnown());
    if (jam.phase == JamPhase.active) _hadJam = true;
    return Scaffold(
      appBar: AppBar(title: const Text('Jam')),
      body: switch (jam) {
        _ when jam.inJam => _InJam(session: jam),
        _ when jam.elsewhere => _Elsewhere(session: jam),
        _ when jam.phase == JamPhase.ended => JamEndedPage(session: jam),
        _ => _NoJam(
            gone: _hadJam,
            busy: _opening || jam.phase == JamPhase.connecting,
            onRetry: () => unawaited(_open()),
          ),
      },
    );
  }
}

const _padding =
    EdgeInsets.fromLTRB(Space.gutter, Space.sm, Space.gutter, Space.xxl);

// ------------------------------------------------------- there is no Jam

/// Why there is no Jam to show, said plainly, with the way to a friend's all the same.
class _NoJam extends ConsumerWidget {
  const _NoJam({required this.gone, required this.busy, required this.onRetry});

  /// There was a Jam on this page, and it is no more.
  final bool gone;
  final bool busy;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final server = ref.watch(jamServerProvider);
    if (busy || (server.isLoading && !server.hasValue)) {
      return const Center(child: CircularProgressIndicator());
    }
    final (title, words) = server.value != null
        ? gone
            ? (
                'You are not in a Jam.',
                'It was ended, or you joined another one on another device.'
              )
            : (
                'Your Jam did not start.',
                'Check that this phone can reach your server.'
              )
        : ref.watch(jamUnansweredProvider)
            ? (
                'Your server has not answered yet.',
                'Encore keeps asking. Check that this phone can reach your server.'
              )
            : (
                'Your server does not have Jam yet.',
                'It needs an update: whoever runs it can update Encore.'
              );
    return ListView(
      padding: const EdgeInsets.all(Space.gutter),
      children: [
        _Card(children: [
          Text(title),
          const SizedBox(height: Space.sm),
          Text(words),
        ]),
        const SizedBox(height: Space.lg),
        if (server.value != null) ...[
          FilledButton(
              onPressed: onRetry,
              child: Text(gone ? 'Start a new one' : 'Try again')),
          const SizedBox(height: Space.sm),
        ],
        OutlinedButton(
          onPressed: () => unawaited(_askCode(context)),
          child: const Text('Join'),
        ),
      ],
    );
  }
}

Future<void> _askCode(BuildContext context) =>
    showDialog<void>(context: context, builder: (_) => const _JoinDialog());

/// A friend's code. It stays open, with the reason, when the code does not work.
class _JoinDialog extends ConsumerStatefulWidget {
  const _JoinDialog();

  @override
  ConsumerState<_JoinDialog> createState() => _JoinDialogState();
}

class _JoinDialogState extends ConsumerState<_JoinDialog> {
  final _code = TextEditingController();
  String? _why;
  bool _busy = false;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _join() async {
    if (_busy) return;
    setState(() => _busy = true);
    final why = await ref.read(jamControllerProvider.notifier).join(_code.text);
    if (!mounted) return;
    if (why == null) {
      Navigator.of(context).pop();
    } else {
      setState(() {
        _busy = false;
        _why = why;
      });
    }
  }

  @override
  Widget build(BuildContext context) => AlertDialog(
        title: const Text('Join a Jam'),
        content: TextField(
          controller: _code,
          autofocus: true,
          textCapitalization: TextCapitalization.characters,
          autocorrect: false,
          maxLength: 11,
          decoration: InputDecoration(
            labelText: 'Jam code',
            hintText: 'XXXXX-XXXXX',
            counterText: '',
            errorText: _why,
            errorMaxLines: 3,
          ),
          onSubmitted: (_) => unawaited(_join()),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: _busy ? null : () => unawaited(_join()),
            child: const Text('Join'),
          ),
        ],
      );
}

class _Card extends StatelessWidget {
  const _Card({required this.children});

  final List<Widget> children;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(Space.lg),
        decoration: BoxDecoration(
          color: context.colors.surface,
          borderRadius: BorderRadius.circular(Radii.card),
        ),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: children,
        ),
      );
}

// ---------------------------------------------------- on another device

class _Elsewhere extends ConsumerWidget {
  const _Elsewhere({required this.session});

  final JamSession session;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final controller = ref.read(jamControllerProvider.notifier);
    final other = session.me?.devices.firstOrNull?.name ?? 'another device';
    return ListView(
      padding: _padding,
      children: [
        _Card(children: [
          Text('This phone is not in your Jam yet',
              style: context.text.titleMedium),
          const SizedBox(height: Space.sm),
          Text(
              'It is on $other. This phone can control it, or play it instead.'),
        ]),
        const SizedBox(height: Space.lg),
        FilledButton(
          onPressed: () => unawaited(controller.attachHere()),
          child: const Text('Control it from this phone'),
        ),
        const SizedBox(height: Space.sm),
        OutlinedButton(
          onPressed: () => unawaited(controller.attachHere(plays: true)),
          child: const Text('Play it on this phone'),
        ),
      ],
    );
  }
}

/// Who of this server to ask into the Jam (an owner's list). Each is asked once; they find it in What's new.
class _InviteSheet extends ConsumerStatefulWidget {
  const _InviteSheet();

  @override
  ConsumerState<_InviteSheet> createState() => _InviteSheetState();
}

class _InviteSheetState extends ConsumerState<_InviteSheet> {
  late final Future<List<JamGuest>?> _people =
      ref.read(jamControllerProvider.notifier).invitable();
  final Set<String> _asked = {};

  Future<void> _ask(String person) async {
    if (await ref.read(jamControllerProvider.notifier).invite(person) &&
        mounted) {
      setState(() => _asked.add(person));
    }
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<List<JamGuest>?>(
        future: _people,
        builder: (context, answer) {
          final people = answer.data;
          if (answer.connectionState != ConnectionState.done) {
            return const Padding(
              padding: EdgeInsets.all(Space.xl),
              child: Center(child: CircularProgressIndicator()),
            );
          }
          if (people == null || people.isEmpty) {
            return Padding(
              padding: const EdgeInsets.all(Space.xl),
              child: Text(people == null
                  ? 'Your server did not give its list of people.'
                  : 'There is nobody else on this server to invite.'),
            );
          }
          return ListView(
            shrinkWrap: true,
            children: [
              for (final p in people)
                ListTile(
                  title: Text(p.name),
                  trailing: _asked.contains(p.id)
                      ? const Text('Invited')
                      : TextButton(
                          onPressed: () => unawaited(_ask(p.id)),
                          child: const Text('Invite'),
                        ),
                ),
            ],
          );
        },
      );
}

// ------------------------------------------------------------------ in a Jam

class _InJam extends ConsumerWidget {
  const _InJam({required this.session});

  final JamSession session;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final jam = session.jam!;
    final c = context.colors;
    final controller = ref.read(jamControllerProvider.notifier);
    final mine = session.myDevice;
    final host = jam.members.where((m) => m.isHost).firstOrNull;
    final onlyThis =
        jam.oneDevice != null && jam.oneDevice?.id == session.deviceId;
    final colours = ref.watch(jamColourBookProvider).of(jam);
    final initials = jamInitials(jam.members);
    final rows = <Widget>[
      if (session.reconnecting) ...[
        const _Card(children: [Text('Reconnecting to the Jam…')]),
        const SizedBox(height: Space.md),
      ],
      if (ref.watch(jamPausedHereProvider)) ...[
        _Card(children: [
          const Text('Paused on this phone'),
          TextButton(
            onPressed: () =>
                unawaited(ref.read(jamSpeakerProvider).resumeHere()),
            child: const Text('Play here again'),
          ),
        ]),
        const SizedBox(height: Space.md),
      ],
      if (session.code != null)
        _CodeCard(code: session.code!)
      else if (session.isHost)
        _Card(children: [
          const Text(
              'This phone does not have your Jam\'s code. It is on the device that made it.'),
          const SizedBox(height: Space.md),
          OutlinedButton(
            onPressed: () => unawaited(controller.newCode()),
            child: const Text('Make a new code'),
          ),
          const SizedBox(height: Space.xs),
          Text('A new code stops the old one working.',
              style: context.text.bodySmall?.copyWith(color: c.onBgMuted)),
        ]),
      if ((ref.watch(jamServerProvider).value?.canInvite ?? false) &&
          (ref.watch(peopleProvider).value?.canManage ?? false)) ...[
        const SizedBox(height: Space.sm),
        OutlinedButton.icon(
          onPressed: () => unawaited(showModalBottomSheet<void>(
              context: context, builder: (_) => const _InviteSheet())),
          icon: const Icon(Icons.person_add_alt_outlined),
          label: const Text('Invite someone here'),
        ),
      ],
      if (session.ownEmpty) ...[
        const SizedBox(height: Space.sm),
        Row(
          children: [
            const Expanded(child: Text('Have a friend\'s code?')),
            const SizedBox(width: Space.md),
            OutlinedButton(
              onPressed: () => unawaited(_askCode(context)),
              child: const Text('Join'),
            ),
          ],
        ),
      ],
      const SizedBox(height: Space.md),
      Text('Jam · ${jam.members.length} listening',
          style: context.text.titleMedium),
      Text(
        session.isHost ? 'You are hosting' : 'Hosted by ${host?.name ?? ''}',
        style: context.text.bodyMedium?.copyWith(color: c.onBgMuted),
      ),
      const SizedBox(height: Space.md),
      _PlayerCard(jam: jam, alone: session.ownEmpty),
      const SizedBox(height: Space.md),
      FilledButton.icon(
        // The app's one Search, in adding mode (P4-02 R3): no search of the Jam's own.
        onPressed: () {
          ref.read(jamAddingProvider.notifier).setAdding(true);
          context.go('/search');
        },
        icon: const Icon(Icons.add_rounded),
        label: const Text('Add songs'),
      ),
      if (mine != null)
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Play on this phone'),
          subtitle: switch (_quietBecause(jam, mine, session.me?.person)) {
            final String why => Text(why),
            null => null,
          },
          value: mine.plays,
          onChanged: (plays) => unawaited(controller.setPlaysHere(plays)),
        ),
      if (session.isHost && mine != null)
        SwitchListTile(
          contentPadding: EdgeInsets.zero,
          title: const Text('Only this phone plays'),
          subtitle: const Text('For people listening in one room.'),
          value: onlyThis,
          onChanged: mine.plays || onlyThis
              ? (only) => unawaited(controller.send(only
                  ? JamCommand.onlySounds(mine.device)
                  : JamCommand.everyoneSounds()))
              : null,
        ),
      const SizedBox(height: Space.lg),
      Text('In this Jam', style: context.text.titleMedium),
      const SizedBox(height: Space.xs),
      for (final member in jam.members)
        _MemberRow(
          member: member,
          isMe: member.person == session.me?.person,
          colour: colours[member.person]!,
          initials: initials[member.person]!,
          mayRemove: session.isHost && !member.isHost,
          onRemove: () =>
              unawaited(controller.send(JamCommand.kick(member.person))),
        ),
      const SizedBox(height: Space.xl),
      if (session.isHost) ...[
        OutlinedButton(
          onPressed: () => unawaited(_confirmEnd(context, controller)),
          child: const Text('End Jam for everybody'),
        ),
        if ((session.me?.devices.length ?? 1) > 1)
          TextButton(
            onPressed: () => _leave(context, controller),
            child: const Text('Leave on this phone'),
          ),
      ] else ...[
        OutlinedButton(
          onPressed: () => _leave(context, controller, everywhere: true),
          child: const Text('Leave Jam'),
        ),
        if ((session.me?.devices.length ?? 1) > 1)
          TextButton(
            onPressed: () => _leave(context, controller),
            child: const Text('Leave on this phone'),
          ),
      ],
    ];
    // The stage runs from edge to edge; everything under it keeps the page's gutter.
    return LayoutBuilder(
      builder: (context, page) => ListView(
        padding: const EdgeInsets.only(bottom: Space.xxl),
        children: [
          JamStage(jam: jam, me: session.me?.person, room: page.maxHeight),
          for (final row in rows)
            Padding(
              padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
              child: row,
            ),
        ],
      ),
    );
  }

  /// Leaving is done with the page: it goes Home. (The way Home is taken first: the page has nothing to build from once the Jam is left.)
  void _leave(BuildContext context, JamController controller,
      {bool everywhere = false}) {
    final router = GoRouter.of(context);
    unawaited(controller.leave(everywhere: everywhere));
    router.go('/home');
  }

  Future<void> _confirmEnd(
      BuildContext context, JamController controller) async {
    final router = GoRouter.of(context);
    final app = ProviderScope.containerOf(context);
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('End the Jam?'),
        content: const Text(
            'It ends for everybody and the list is gone. The songs stay where they are.'),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Cancel'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('End Jam'),
          ),
        ],
      ),
    );
    if (sure != true) return;
    await controller.end();
    // A Jam that was never used has no ending to show.
    if (app.read(jamControllerProvider).phase == JamPhase.none) {
      router.go('/home');
    }
  }
}

/// Why this phone is quiet in a Jam, said under its switch: it is a remote, or the host chose one device and it is another.
String? _quietBecause(JamSnapshot jam, JamDevice mine, JamIdent? me) =>
    mine.plays ? jamOnlyElsewhereSentence(jam, mine, me) : kJamRemoteSentence;

class _CodeCard extends StatelessWidget {
  const _CodeCard({required this.code});

  final String code;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Container(
      padding:
          const EdgeInsets.fromLTRB(Space.lg, Space.md, Space.sm, Space.md),
      decoration: BoxDecoration(
        color: c.surface,
        borderRadius: BorderRadius.circular(Radii.card),
      ),
      child: Row(
        children: [
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Jam code',
                    style:
                        context.text.labelMedium?.copyWith(color: c.onBgMuted)),
                Text(code,
                    style: context.text.headlineSmall?.copyWith(
                        letterSpacing: 2, fontWeight: FontWeight.w800)),
                const SizedBox(height: Space.xs),
                Text(
                  'Friends open Encore, tap Jam, then Join, and type it.',
                  style: context.text.bodySmall?.copyWith(color: c.onBgMuted),
                ),
                Text(
                  'A Jam nobody uses for six hours ends, and its code with it.',
                  style: context.text.bodySmall?.copyWith(color: c.onBgMuted),
                ),
              ],
            ),
          ),
          IconButton(
            tooltip: 'Copy the code',
            icon: const Icon(Icons.copy_rounded),
            onPressed: () async {
              final messenger = ScaffoldMessenger.of(context);
              await Clipboard.setData(ClipboardData(
                  text:
                      'Join my Jam on Encore: open the app, tap Jam on the Home screen, then Join, and type $code'));
              messenger
                  .showSnackBar(const SnackBar(content: Text('Code copied.')));
            },
          ),
        ],
      ),
    );
  }
}

/// The Jam's song is the person's song: the player at the bottom of every screen and the full player with its queue are the Jam's
/// (docs/39 F4). This card is the way in to them.
class _PlayerCard extends ConsumerWidget {
  const _PlayerCard({required this.jam, required this.alone});

  final JamSnapshot jam;

  /// Alone in an empty Jam: a song played elsewhere is still the person's own (see [JamSession.live]).
  final bool alone;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final entry = jam.current;
    final addedBy = entry == null ? null : jam.addedByName(entry);
    // A Jam's frames are the same for everybody and carry no label: each song is asked for.
    final ai =
        entry == null ? null : ref.watch(songAiProvider(entry.ref)).value;
    return Material(
      color: c.surfaceHigh,
      borderRadius: BorderRadius.circular(Radii.card),
      child: InkWell(
        borderRadius: BorderRadius.circular(Radii.card),
        onTap: entry == null ? null : () => context.push('/player'),
        child: Padding(
          padding: const EdgeInsets.all(Space.lg),
          child: Row(
            children: [
              Icon(
                entry == null
                    ? Icons.library_music_outlined
                    : Icons.graphic_eq_rounded,
                color: entry == null ? c.onBgMuted : c.accent,
              ),
              const SizedBox(width: Space.md),
              Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      entry == null ? 'Nothing playing yet' : entry.song.title,
                      style: context.text.titleMedium,
                      maxLines: 1,
                      overflow: TextOverflow.ellipsis,
                    ),
                    Text(
                      entry == null
                          ? (alone
                              ? 'Add songs: the first one starts at once.'
                              : 'Add songs, or play any song: it plays in the Jam.')
                          : aiFirst(ai, [
                              if (entry.song.artist != null) entry.song.artist!,
                              if (addedBy != null) 'Added by $addedBy',
                            ]).join(' · '),
                      style:
                          context.text.bodySmall?.copyWith(color: c.onBgMuted),
                    ),
                  ],
                ),
              ),
              if (entry != null)
                Icon(Icons.chevron_right_rounded, color: c.onBgMuted),
            ],
          ),
        ),
      ),
    );
  }
}

class _MemberRow extends StatelessWidget {
  const _MemberRow({
    required this.member,
    required this.isMe,
    required this.mayRemove,
    required this.onRemove,
    required this.colour,
    required this.initials,
  });

  final JamMember member;
  final Color colour;
  final String initials;
  final bool isMe;
  final bool mayRemove;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final devices = [
      for (final d in member.devices) d.plays ? d.name : '${d.name} (remote)'
    ].join(', ');
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: CircleAvatar(
        backgroundColor: colour,
        child: Text(initials,
            style: context.text.titleMedium
                ?.copyWith(color: const Color(0xFF14100F))),
      ),
      title: Text(isMe ? '${member.name} (you)' : member.name),
      subtitle: Text(devices),
      trailing: member.isHost
          ? const Text('Host')
          : (mayRemove
              ? PopupMenuButton<String>(
                  tooltip: 'More for ${member.name}',
                  onSelected: (_) => onRemove(),
                  itemBuilder: (_) => const [
                    PopupMenuItem(
                        value: 'remove', child: Text('Remove from the Jam')),
                  ],
                )
              : null),
    );
  }
}
