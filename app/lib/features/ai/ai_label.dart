import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../data/catalogue/catalogue_models.dart';
import '../../data/db/app_database.dart';
import '../../design/tokens.dart';
import 'ai_providers.dart';

/// The words of the label. It never says an artist "is" AI, and a missing label says nothing (docs/17).
const String kReportedAsAi = 'Reported as AI';

/// [parts] of a row's second line, with the label first where the thing is reported.
List<String> aiFirst(AiReport? ai, List<String> parts) =>
    [if (ai != null) kReportedAsAi, ...parts];

/// The report kept on a library row. A missing or unreadable mark says nothing.
AiReport? aiOfTrack(TrackRow track) {
  final raw = track.aiJson;
  if (raw == null || raw.isEmpty) return null;
  try {
    return AiReport.fromJson(jsonDecode(raw));
  } on FormatException {
    return null;
  }
}

/// The same, from the JSON kept on a queue entry.
AiReport? aiOfJson(String? raw) {
  if (raw == null || raw.isEmpty) return null;
  try {
    return AiReport.fromJson(jsonDecode(raw));
  } on FormatException {
    return null;
  }
}

String aiWho(AiReport ai) => switch (ai.source) {
      'you' => 'You said so.',
      'server' => 'The owner of your server said so.',
      _ => 'On the list that comes with your server: a song of theirs is '
          'marked "Made with AI" by YouTube.',
    };

/// The label on an artist's or album's page: a tap says who reports it.
class AiNotice extends ConsumerWidget {
  const AiNotice(this.ai, {super.key});

  final AiReport ai;

  @override
  Widget build(BuildContext context, WidgetRef ref) => InkWell(
        onTap: () => unawaited(_explain(context, ref)),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: Space.sm),
          child: Text('$kReportedAsAi · Who says so?',
              style: context.text.bodyMedium?.copyWith(
                  color: context.colors.warning, fontWeight: FontWeight.w700)),
        ),
      );

  Future<void> _explain(BuildContext context, WidgetRef ref) async {
    // The shipped list asks for its credit to be shown with it.
    final credit = ai.source == 'list'
        ? (await ref.read(aiApiProvider)?.aiCredit())?.valueOrNull
        : null;
    if (!context.mounted) return;
    await showDialog<void>(
      context: context,
      builder: (dialog) => AlertDialog(
        title: const Text(kReportedAsAi),
        content: SelectableText([
          aiWho(ai),
          if (ai.date != null) 'Checked ${ai.date}.',
          if (ai.evidence != null) ai.evidence!,
          if (credit != null && credit.isNotEmpty) credit,
        ].join('\n\n')),
        actions: [
          TextButton(
              onPressed: () => Navigator.of(dialog).pop(),
              child: const Text('Close')),
        ],
      ),
    );
  }
}

/// "No AI music" in Settings; not there on a server without the feature.
class NoAiMusicTile extends ConsumerWidget {
  const NoAiMusicTile({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final on = ref.watch(noAiMusicProvider).value;
    if (on == null) return const SizedBox.shrink();
    return SwitchListTile(
      title: const Text('No AI music'),
      subtitle: const Text(
          'Artists reported as AI are left out of radio and suggestions, and '
          'folded away in search. Music you added stays. Not every AI artist '
          'has been reported.'),
      value: on,
      onChanged: (v) async {
        final failure = await ref.read(noAiMusicProvider.notifier).choose(v);
        if (failure == null || !context.mounted) return;
        ScaffoldMessenger.of(context)
            .showSnackBar(SnackBar(content: Text(failure.message)));
      },
    );
  }
}
