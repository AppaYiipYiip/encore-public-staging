import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../design/tokens.dart';
import '../common/widgets.dart';
import 'year_cards.dart';
import 'year_providers.dart';

/// Year in Music (S-52): what the person heard, from the history their own
/// server keeps for them, told as full-screen cards with one idea each and the
/// covers and artist pictures. A tap on the right or a swipe goes on, the left
/// goes back; a card never moves on by itself. A month, the year or all time.
class YearInMusicScreen extends ConsumerStatefulWidget {
  const YearInMusicScreen({super.key});

  @override
  ConsumerState<YearInMusicScreen> createState() => _YearInMusicScreenState();
}

class _YearInMusicScreenState extends ConsumerState<YearInMusicScreen> {
  /// The cards on screen, kept while another period is being counted so the
  /// page does not flash away and back.
  Widget? _story;

  @override
  Widget build(BuildContext context) {
    final kind = ref.watch(yearPeriodKindProvider);
    final now = ref.watch(clockProvider).now();
    final stats = ref.watch(yearInMusicProvider(periodFor(kind, now)));
    final chips = PeriodChips(kind: kind, year: now.year);
    return stats.when(
      loading: () =>
          _story ??
          _Page(
            chips: chips,
            child: const _Loading(),
          ),
      error: (_, __) => _Page(
        chips: chips,
        child: EmptyState(
          icon: Icons.cloud_off_rounded,
          title: 'Could not read your listening history.',
          message: 'Your server keeps it. Check that it can be reached.',
          actionLabel: 'Try again',
          onAction: () => ref.invalidate(playHistoryProvider),
        ),
      ),
      data: (s) => s.isEmpty
          ? _Page(
              chips: chips,
              child: const EmptyState(
                icon: Icons.insights_rounded,
                title: 'Nothing to count yet',
                message:
                    'Play some music and what you listen to will show up here.',
              ),
            )
          : _story = YearStory(
              key: ValueKey(kind),
              stats: s,
              kind: kind,
              now: now,
            ),
    );
  }
}

/// The plain page of the states that have no cards.
class _Page extends StatelessWidget {
  const _Page({required this.chips, required this.child});

  final Widget chips;
  final Widget child;

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Year in Music')),
        body: SafeArea(
          child: SingleChildScrollView(
            child: Column(children: [chips, child]),
          ),
        ),
      );
}

class _Loading extends StatelessWidget {
  const _Loading();

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.all(Space.xxl),
        child: Column(
          children: [
            const CircularProgressIndicator(),
            const SizedBox(height: Space.lg),
            Text('Reading your listening history…',
                textAlign: TextAlign.center,
                style: context.text.bodyMedium
                    ?.copyWith(color: context.colors.onBgMuted)),
          ],
        ),
      );
}
