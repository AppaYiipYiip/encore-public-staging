import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../data/jam/jam_models.dart';
import '../../data/jam/jam_server.dart';
import '../../design/tokens.dart';
import 'add_songs_sheet.dart';
import 'jam_providers.dart';
import 'jam_wiring.dart';

/// Jam: listen together (P4-02, design S-50). Everybody who joins hears the same song at the same moment, adds songs and controls it. A
/// phone can be a remote instead; the host can make one phone the only one that plays.
class JamScreen extends ConsumerWidget {
  const JamScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final jam = ref.watch(jamControllerProvider);
    return Scaffold(
      appBar: AppBar(title: const Text('Jam')),
      body: switch (jam) {
        _ when jam.inJam => _InJam(session: jam),
        _ when jam.elsewhere => _Elsewhere(session: jam),
        _ when jam.phase == JamPhase.ended => _Ended(session: jam),
        _ => _Before(session: jam),
      },
    );
  }
}

const _padding =
    EdgeInsets.fromLTRB(Space.gutter, Space.sm, Space.gutter, Space.xxl);

// ----------------------------------------------------------------- before

class _Before extends ConsumerStatefulWidget {
  const _Before({required this.session});

  final JamSession session;

  @override
  ConsumerState<_Before> createState() => _BeforeState();
}

class _BeforeState extends ConsumerState<_Before> {
  final _code = TextEditingController();

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  void _join() =>
      unawaited(ref.read(jamControllerProvider.notifier).join(_code.text));

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final server = ref.watch(jamServerProvider);
    final busy = widget.session.phase == JamPhase.connecting;
    return ListView(
      padding: const EdgeInsets.all(Space.gutter),
      children: [
        const SizedBox(height: Space.lg),
        Icon(Icons.groups_2_rounded, size: 56, color: c.accent),
        const SizedBox(height: Space.lg),
        Text('Listen together', style: context.text.headlineSmall),
        const SizedBox(height: Space.sm),
        Text(
          'Start a Jam and share its code. Everybody in it hears the same song, adds songs and controls the music.',
          style: context.text.bodyMedium,
        ),
        const SizedBox(height: Space.xl),
        if (server.isLoading)
          const Center(child: CircularProgressIndicator())
        else if (server.value == null)
          const _Card(children: [
            Text('Your server does not have Jam yet.'),
            SizedBox(height: Space.sm),
            Text('It needs an update: whoever runs it can update Encore.'),
          ])
        else ...[
          FilledButton.icon(
            onPressed: busy
                ? null
                : () =>
                    unawaited(ref.read(jamControllerProvider.notifier).start()),
            icon: const Icon(Icons.play_circle_outline_rounded),
            label: const Text('Start a Jam'),
          ),
          const SizedBox(height: Space.xl),
          Text('Or join one', style: context.text.titleMedium),
          const SizedBox(height: Space.sm),
          Row(
            children: [
              Expanded(
                child: TextField(
                  controller: _code,
                  textCapitalization: TextCapitalization.characters,
                  autocorrect: false,
                  maxLength: 11,
                  decoration: const InputDecoration(
                    labelText: 'Jam code',
                    hintText: 'XXXXX-XXXXX',
                    counterText: '',
                  ),
                  onSubmitted: (_) => _join(),
                ),
              ),
              const SizedBox(width: Space.md),
              FilledButton(
                onPressed: busy ? null : _join,
                child: const Text('Join'),
              ),
            ],
          ),
        ],
      ],
    );
  }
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
    return ListView(
      padding: _padding,
      children: [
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
          OutlinedButton(
            onPressed: () => unawaited(controller.newCode()),
            child: const Text('Show a new code'),
          ),
        const SizedBox(height: Space.md),
        Text('Jam · ${jam.members.length} listening',
            style: context.text.titleMedium),
        Text(
          session.isHost ? 'You are hosting' : 'Hosted by ${host?.name ?? ''}',
          style: context.text.bodyMedium?.copyWith(color: c.onBgMuted),
        ),
        const SizedBox(height: Space.md),
        _PlayerCard(jam: jam),
        const SizedBox(height: Space.md),
        FilledButton.icon(
          onPressed: () => unawaited(showAddSongsSheet(context)),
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
              onPressed: () => unawaited(controller.leave()),
              child: const Text('Leave on this phone'),
            ),
        ] else
          OutlinedButton(
            onPressed: () => unawaited(controller.leave()),
            child: const Text('Leave Jam'),
          ),
      ],
    );
  }

  Future<void> _confirmEnd(
      BuildContext context, JamController controller) async {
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
    if (sure == true) await controller.end();
  }
}

/// Why this phone is quiet in a Jam, said under its switch: it is a remote, or the host chose one device and it is another.
String? _quietBecause(JamSnapshot jam, JamDevice mine, JamIdent? me) {
  if (!mine.plays) return 'This phone is a remote.';
  final one = jam.oneDevice;
  if (one == null || one == mine.device) return null;
  final owner = jam.memberWith(one.id);
  final name = jam.device(one.id)?.name;
  if (owner == null || name == null) return null;
  return owner.person == me
      ? 'Quiet for now: the Jam plays only on your $name.'
      : "Quiet for now: the Jam plays only on ${owner.name}'s $name.";
}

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
                  'Friends open Encore, tap Jam and type it.',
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
                      'Join my Jam on Encore: open the app, tap Jam on the Home screen and type $code'));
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
class _PlayerCard extends StatelessWidget {
  const _PlayerCard({required this.jam});

  final JamSnapshot jam;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final entry = jam.current;
    final addedBy = entry == null ? null : jam.addedByName(entry);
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
                          ? 'Add songs, or play any song: it plays in the Jam.'
                          : [
                              if (entry.song.artist != null) entry.song.artist!,
                              if (addedBy != null) 'Added by $addedBy',
                            ].join(' · '),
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
  });

  final JamMember member;
  final bool isMe;
  final bool mayRemove;
  final VoidCallback onRemove;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final devices = [
      for (final d in member.devices) d.plays ? d.name : '${d.name} (remote)'
    ].join(', ');
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: CircleAvatar(
        backgroundColor: c.accent,
        child: Text(member.name.characters.first.toUpperCase(),
            style: context.text.titleMedium?.copyWith(color: c.onAccent)),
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

// ------------------------------------------------------------------ ended

class _Ended extends ConsumerWidget {
  const _Ended({required this.session});

  final JamSession session;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final c = context.colors;
    final queue = session.jam?.queue ?? const <JamEntry>[];
    return ListView(
      padding: _padding,
      children: [
        const SizedBox(height: Space.lg),
        Text(jamOverSentence(session.why),
            style: context.text.titleMedium?.copyWith(color: c.accent)),
        const SizedBox(height: Space.lg),
        FilledButton(
          onPressed: () => ref.read(jamControllerProvider.notifier).close(),
          child: const Text('Done'),
        ),
        if (queue.isNotEmpty) ...[
          const SizedBox(height: Space.xl),
          Text('Songs from this Jam', style: context.text.titleSmall),
          for (final entry in queue)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(entry.song.title,
                  maxLines: 1, overflow: TextOverflow.ellipsis),
              subtitle:
                  entry.song.artist == null ? null : Text(entry.song.artist!),
            ),
        ],
      ],
    );
  }
}
