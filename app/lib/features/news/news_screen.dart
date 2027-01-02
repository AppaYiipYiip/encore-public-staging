import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../app/providers.dart';
import '../../data/encore/encore_models.dart';
import '../../design/tokens.dart';
import '../common/widgets.dart';
import '../jam/jam_providers.dart';
import 'news_providers.dart';
import 'news_time.dart';

/// What's new (docs/design S-24, ADR-R44): the one place news lives. Four kinds and no others; the items that were unread when the person came
/// are shown under "New" with a green dot and a bold title, and are read as soon as they have been shown. Nothing is sent to the phone from
/// here.
class NewsScreen extends ConsumerStatefulWidget {
  const NewsScreen({super.key});

  @override
  ConsumerState<NewsScreen> createState() => _NewsScreenState();
}

class _NewsScreenState extends ConsumerState<NewsScreen> {
  /// Ids that were unread when this page first saw them: they stay under "New" for as long as the page is open, though they are read at once.
  final Set<int> _fresh = {};

  @override
  void initState() {
    super.initState();
    // Where an open invitation stands may have changed since the bell was last asked.
    Future.microtask(() {
      if (mounted &&
          ref.read(newsProvider).items.any((n) => n.jamState == 'open')) {
        ref.read(newsProvider.notifier).refresh();
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    final news = ref.watch(newsProvider);
    for (final item in news.items) {
      if (!item.read) _fresh.add(item.id);
    }
    if (news.unread > 0) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(newsProvider.notifier).markAllRead();
      });
    }
    final now = ref.watch(clockProvider).now();
    final fresh = [
      for (final n in news.items)
        if (_fresh.contains(n.id)) n
    ];
    final earlier = [
      for (final n in news.items)
        if (!_fresh.contains(n.id)) n
    ];

    return Scaffold(
      appBar: AppBar(title: const Text("What's new")),
      body: RefreshIndicator(
        onRefresh: ref.read(newsProvider.notifier).refresh,
        child: news.items.isEmpty
            ? ListView(children: [
                SizedBox(
                  height: MediaQuery.sizeOf(context).height * 0.6,
                  child: news.failed
                      ? EmptyState(
                          icon: Icons.cloud_off_rounded,
                          title: "Couldn't load the news",
                          message: 'Check your connection and try again.',
                          actionLabel: 'Try again',
                          onAction: () =>
                              ref.read(newsProvider.notifier).refresh(),
                        )
                      : news.loaded
                          ? EmptyState(
                              icon: Icons.notifications_none_rounded,
                              title: 'Nothing new yet',
                              message:
                                  'New releases from artists you play, and '
                                  'news from your server, show up here. Nothing '
                                  'is sent to your phone unless you ask.',
                            )
                          : const EmptyState(
                              icon: Icons.notifications_none_rounded,
                              title: 'Looking for news',
                            ),
                ),
              ])
            : ListView(
                children: [
                  if (fresh.isNotEmpty) ...[
                    const _Heading('New'),
                    for (final item in fresh) ...[
                      _NewsRow(item: item, fresh: true, now: now),
                      if (item.jamId != null) _Invitation(item: item),
                    ],
                  ],
                  if (earlier.isNotEmpty) ...[
                    const _Heading('Earlier'),
                    for (final item in earlier) ...[
                      _NewsRow(item: item, fresh: false, now: now),
                      if (item.jamId != null) _Invitation(item: item),
                    ],
                  ],
                  const SizedBox(height: Space.xxl),
                ],
              ),
      ),
    );
  }
}

/// What a Jam invitation's card offers under its words: Accept and Decline while it is open, else what became of it.
class _Invitation extends ConsumerWidget {
  const _Invitation({required this.item});

  final EncoreNews item;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // Read before the wait: the page may be gone when the answer comes.
    final news = ref.read(newsProvider.notifier);
    final jam = ref.read(jamControllerProvider.notifier);
    final id = item.jamId!;
    final said = switch (item.jamState) {
      'joined' => 'You joined this Jam.',
      'declined' => 'You declined.',
      'ended' => 'This Jam has ended.',
      _ => null,
    };
    return Padding(
      // under the words, past the icon
      padding: const EdgeInsets.fromLTRB(
          Space.gutter + 40, 0, Space.gutter, Space.sm),
      child: said != null
          ? Text(said,
              style: context.text.bodySmall
                  ?.copyWith(color: context.colors.onBgMuted))
          : item.jamState != 'open'
              ? const SizedBox.shrink() // a state this app does not know
              : Row(
                  children: [
                    FilledButton(
                      onPressed: () async {
                        final router = GoRouter.of(context);
                        final why = await jam.accept(id);
                        await news.refresh();
                        if (why == null) unawaited(router.push('/home/jam'));
                      },
                      child: const Text('Accept'),
                    ),
                    const SizedBox(width: Space.sm),
                    TextButton(
                      onPressed: () async {
                        await jam.decline(id);
                        await news.refresh();
                      },
                      child: const Text('Decline'),
                    ),
                  ],
                ),
    );
  }
}

class _Heading extends StatelessWidget {
  const _Heading(this.text);

  final String text;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.fromLTRB(
            Space.gutter, Space.lg, Space.gutter, Space.sm),
        child: Semantics(
            header: true, child: Text(text, style: context.text.titleMedium)),
      );
}

class _NewsRow extends StatelessWidget {
  const _NewsRow({required this.item, required this.fresh, required this.now});

  final EncoreNews item;
  final bool fresh;
  final DateTime now;

  static IconData _icon(EncoreNewsKind kind) => switch (kind) {
        EncoreNewsKind.release => Icons.album_outlined,
        EncoreNewsKind.jam => Icons.groups_outlined,
        EncoreNewsKind.inviteUsed => Icons.person_add_alt_outlined,
        EncoreNewsKind.importDone => Icons.playlist_add_check_rounded,
      };

  /// Where a tap goes: a place inside this app, as the server wrote it; anything else (an address of the internet) is not followed.
  static String? _place(String? route) {
    if (route == null || !route.startsWith('/') || route.startsWith('//')) {
      return null;
    }
    return Uri.tryParse(route)?.hasScheme == false ? route : null;
  }

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final place = _place(item.route);
    final when = newsTimeLabel(
        now, DateTime.fromMillisecondsSinceEpoch(item.createdAtMs));
    return Semantics(
      label: '${fresh ? 'New. ' : ''}${item.title}. '
          '${item.body ?? ''} $when',
      button: place != null,
      excludeSemantics: true,
      onTap: place == null ? null : () => context.push(place),
      child: InkWell(
        onTap: place == null ? null : () => context.push(place),
        child: ConstrainedBox(
          constraints: const BoxConstraints(minHeight: 72),
          child: Padding(
            padding: const EdgeInsets.symmetric(
                horizontal: Space.gutter, vertical: Space.md),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(_icon(item.kind), color: c.onBgMuted),
                const SizedBox(width: Space.lg),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(children: [
                        if (fresh) ...[
                          Container(
                            width: 8,
                            height: 8,
                            decoration: BoxDecoration(
                                color: c.accent, shape: BoxShape.circle),
                          ),
                          const SizedBox(width: Space.sm),
                        ],
                        Expanded(
                          child: Text(
                            item.title,
                            style: context.text.titleSmall?.copyWith(
                                fontWeight:
                                    fresh ? FontWeight.w800 : FontWeight.w500),
                          ),
                        ),
                      ]),
                      if (item.body != null)
                        Text(item.body!,
                            style: context.text.bodyMedium
                                ?.copyWith(color: c.onBgMuted)),
                    ],
                  ),
                ),
                const SizedBox(width: Space.md),
                Text(when,
                    style:
                        context.text.labelSmall?.copyWith(color: c.onBgFaint)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
