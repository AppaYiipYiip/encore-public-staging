import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter/semantics.dart';
import 'package:flutter/services.dart';

import '../../data/db/app_database.dart';
import '../../data/encore/encore_models.dart' show EncoreUnavailable;
import '../../data/repos/downloads_repository.dart' show SongDownload;
import '../../design/tokens.dart';
import '../../domain/album_names.dart';
import '../ai/ai_label.dart';
import 'cover_art.dart';
import 'format.dart';
import 'playability.dart' show markWords, kNotDownloadedWords;
import 'song_download_mark.dart';

/// Bold section title with an optional "Show all" action.
class SectionHeader extends StatelessWidget {
  const SectionHeader({
    super.key,
    required this.title,
    this.onSeeAll,
    this.seeAllLabel = 'Show all',
  });

  final String title;
  final VoidCallback? onSeeAll;
  final String seeAllLabel;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(
        Space.gutter,
        Space.xl,
        Space.gutter,
        Space.md,
      ),
      child: Row(
        children: [
          Expanded(
            child: Semantics(
              header: true,
              child: Text(title, style: context.text.headlineSmall),
            ),
          ),
          if (onSeeAll != null)
            TextButton(
              onPressed: onSeeAll,
              child: Text(
                seeAllLabel,
                style: context.text.labelLarge?.copyWith(
                  color: context.colors.onBgMuted,
                ),
              ),
            ),
        ],
      ),
    );
  }
}

/// The hint of a text field as Flutter draws it, but kept out of the semantics
/// tree: [NamedForReader.namedForReader] says the same words once, as the
/// field's name, and keeps saying them after the hint fades.
Widget quietHint(BuildContext context, String words, {TextStyle? style}) {
  final theme = Theme.of(context);
  final hintStyle = theme.textTheme.bodyLarge!
      .merge(style)
      .merge(theme.inputDecorationTheme.hintStyle);
  return ExcludeSemantics(child: Text(words, style: hintStyle));
}

/// Names this widget for a screen reader. The name joins what is under it and
/// stays after a hint fades: a hint alone leaves a filled field nameless.
extension NamedForReader on Widget {
  Widget namedForReader(String name) => Semantics(label: name, child: this);
}

/// Square (or circular) artwork card with title and subtitle - the unit of
/// every horizontal shelf.
class MediaCard extends StatelessWidget {
  const MediaCard({
    super.key,
    required this.title,
    this.subtitle,
    this.coverArtId,
    this.mosaicIds = const [],
    this.circular = false,
    this.width = 148,
    this.onTap,
    this.onLongPress,
    this.artistName,
    this.imageUrl,
  });

  final String title;
  final String? subtitle;
  final String? coverArtId;

  /// A picture given by address (a catalogue's), where there is no cover id.
  final String? imageUrl;
  final List<String> mosaicIds;
  final bool circular;
  final double width;
  final VoidCallback? onTap;
  final VoidCallback? onLongPress;

  /// Artist of an album card: lets the catalogue supply a missing cover.
  final String? artistName;

  @override
  Widget build(BuildContext context) {
    final art = CoverArt(
      coverArtId: coverArtId,
      imageUrl: imageUrl,
      mosaicIds: mosaicIds,
      fallbackLabel: title,
      fallbackArtist: artistName,
      radius: Radii.card,
      circular: circular,
    );
    return Semantics(
      button: true,
      label: subtitle == null ? title : '$title, $subtitle',
      excludeSemantics: true,
      onTap: onTap,
      onLongPress: onLongPress,
      child: InkWell(
        onTap: onTap,
        onLongPress: onLongPress,
        borderRadius: BorderRadius.circular(Radii.card),
        child: SizedBox(
          // `double.infinity` = fill the grid cell (width from the parent,
          // artwork stays square via AspectRatio).
          width: width.isFinite ? width : null,
          child: Column(
            crossAxisAlignment:
                circular ? CrossAxisAlignment.center : CrossAxisAlignment.start,
            children: [
              if (width.isFinite)
                SizedBox.square(dimension: width, child: art)
              else
                AspectRatio(aspectRatio: 1, child: art),
              const SizedBox(height: Space.sm),
              Text(
                title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                textAlign: circular ? TextAlign.center : TextAlign.start,
                style: context.text.titleSmall,
              ),
              if (subtitle != null)
                Text(
                  subtitle!,
                  maxLines: 2,
                  overflow: TextOverflow.ellipsis,
                  textAlign: circular ? TextAlign.center : TextAlign.start,
                  style: context.text.bodySmall,
                ),
            ],
          ),
        ),
      ),
    );
  }
}

/// Horizontally scrolling row of cards. Lazy: only visible cards are built.
class MediaShelf extends StatelessWidget {
  const MediaShelf({
    super.key,
    required this.itemCount,
    required this.itemBuilder,
    this.cardWidth = 148,
    this.height,
  });

  final int itemCount;
  final Widget Function(BuildContext context, int index) itemBuilder;
  final double cardWidth;
  final double? height;

  @override
  Widget build(BuildContext context) {
    // Artwork + 2 lines of text; scales with the user's text size.
    final scale = MediaQuery.textScalerOf(context).scale(1);
    final h = height ?? cardWidth + 62 * scale;
    return SizedBox(
      height: h,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: Space.gutter),
        itemCount: itemCount,
        separatorBuilder: (_, __) => const SizedBox(width: Space.md),
        itemBuilder: itemBuilder,
      ),
    );
  }
}

/// The "..." button of a song: it opens the song's menu (`showTrackMenu`). One widget for every place a song is drawn (a row, the Top
/// result of a search), so no song has a different button.
class TrackMoreButton extends StatelessWidget {
  const TrackMoreButton({super.key, required this.onPressed, this.of});

  final VoidCallback onPressed;

  /// The song's title, where the button is read on its own by a screen reader.
  final String? of;

  @override
  Widget build(BuildContext context) {
    return IconButton(
      tooltip: 'More options',
      icon: Icon(Icons.more_vert_rounded,
          color: context.colors.onBgMuted,
          semanticLabel: of == null ? null : 'More options for $of'),
      onPressed: onPressed,
    );
  }
}

/// One track row (list of an album, playlist, search results, queue).
class TrackTile extends StatelessWidget {
  const TrackTile({
    super.key,
    required this.track,
    this.number,
    this.showArt = true,
    this.isCurrent = false,
    this.isPlaying = false,
    this.available = true,
    this.mark,
    this.downloaded = false,
    this.download,
    this.onRetryDownload,
    this.showAlbum = false,
    this.onTap,
    this.onMore,
    this.onLongPress,
    this.selected = false,
    this.addedBy,
  });

  final TrackRow track;

  /// Who added the song to this shared playlist (N-56); said after the artist.
  final String? addedBy;

  /// Shown instead of artwork when [showArt] is false (album track lists).
  final int? number;
  final bool showArt;
  final bool isCurrent;
  final bool isPlaying;

  /// `false` when the track cannot be played right now (offline and not
  /// downloaded): dimmed, with an explanation on tap (ADR-008).
  final bool available;

  /// The server already knows it cannot get this song (N-13, B-128; drawn in S-12, S-15, S-17): the row is grey and says [kNotAvailableWords] in place of
  /// the artist, as "Not downloaded" does, with no cloud (the song is not away, it is not there). **Offline wins:** a song that cannot be played now
  /// says [kNotDownloadedWords] and never both. A tap still calls [onTap]: the play helper says why and does not try.
  final EncoreUnavailable? mark;
  final bool downloaded;

  /// The song's download while it is not on the phone yet (H-phone-13): waiting, downloading or failed; a failed one offers [onRetryDownload].
  final SongDownload? download;
  final VoidCallback? onRetryDownload;
  final bool showAlbum;
  final VoidCallback? onTap;
  final VoidCallback? onMore;
  final VoidCallback? onLongPress;
  final bool selected;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final marked = available && mark != null;
    final titleColor = isCurrent
        ? c.accent
        : marked
            ? c.onBgMuted
            : c.onBg;
    final album = realAlbumName(track.album);
    // A song that cannot be played now says so in words, as drawn (S-17, S-18: "Not downloaded" where the artist stood); it is also greyed, and
    // a tap on it says what to do.
    final subtitle = !available
        ? kNotDownloadedWords
        : marked
            ? markWords(mark!)
            : aiFirst(aiOfTrack(track), [
                if (track.artist != null) track.artist!,
                if (showAlbum && album != null) album,
                if (addedBy != null) 'added by $addedBy',
              ]).join(' • ');
    final state = downloaded ? null : download;
    final failed = state == SongDownload.failed;
    final line = [
      if (failed) songDownloadWords(state!),
      if (subtitle.isNotEmpty) subtitle,
    ].join(' • ');

    final cover = CoverArt(
      coverArtId: track.coverArt,
      fallbackLabel: album ?? track.title,
      fallbackArtist: album == null ? null : track.artist,
    );
    final song = Row(
      children: [
        if (selected)
          SizedBox.square(
            dimension: 48,
            child: Icon(Icons.check_circle_rounded, color: c.accent),
          )
        else if (showArt)
          SizedBox.square(
            dimension: 48,
            child: marked ? Opacity(opacity: .6, child: cover) : cover,
          )
        else
          SizedBox(
            width: 32,
            child: isCurrent
                ? Icon(
                    isPlaying
                        ? Icons.graphic_eq_rounded
                        : Icons.volume_mute_rounded,
                    color: c.accent,
                    size: 20,
                  )
                : Text(
                    number?.toString() ?? '',
                    style: context.text.bodyMedium,
                    textAlign: TextAlign.center,
                  ),
          ),
        const SizedBox(width: Space.md),
        Expanded(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                track.title,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: context.text.bodyLarge?.copyWith(
                  color: titleColor,
                  fontWeight: isCurrent ? FontWeight.w700 : FontWeight.w500,
                ),
              ),
              if (line.isNotEmpty || state != null)
                Row(
                  children: [
                    if (downloaded) ...[
                      Icon(
                        Icons.arrow_circle_down_rounded,
                        size: 14,
                        color: c.accent,
                      ),
                      const SizedBox(width: 4),
                    ],
                    if (state != null) ...[
                      SongDownloadMark(state),
                      const SizedBox(width: 4),
                    ],
                    Flexible(
                      child: Text(
                        line,
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: context.text.bodyMedium,
                      ),
                    ),
                  ],
                ),
            ],
          ),
        ),
        if (!available)
          Padding(
            padding: const EdgeInsets.only(right: Space.xs),
            child: Icon(Icons.cloud_off_rounded, size: 18, color: c.onBgFaint),
          ),
        if (failed && onRetryDownload != null)
          IconButton(
            tooltip: 'Try the download again',
            icon: Icon(Icons.refresh_rounded, color: c.onBg),
            onPressed: onRetryDownload,
          ),
      ],
    );
    // The row is one thing to a screen reader, and its three dots another: a long press may select songs, so they are the way to the menu.
    final row = Row(
      children: [
        Expanded(child: ExcludeSemantics(child: song)),
        if (onMore != null)
          TrackMoreButton(onPressed: onMore!, of: track.title),
      ],
    );

    return Semantics(
      container: true,
      explicitChildNodes: true,
      button: true,
      label: '${track.title}, ${track.artist ?? ''}'
          '${selected ? ', selected' : ''}'
          '${available ? '' : ', not downloaded'}'
          '${aiOfTrack(track) == null ? '' : ', $kReportedAsAi'}'
          '${marked ? ', ${markWords(mark!)}' : ''}'
          '${state == null ? '' : ', ${songDownloadWords(state)}'}',
      // The row's own semantics replace the song's, so the retry button is offered as an action of the row.
      customSemanticsActions: failed && onRetryDownload != null
          ? {
              const CustomSemanticsAction(label: 'Try the download again'):
                  onRetryDownload!,
            }
          : null,
      onTap: onTap,
      onLongPress: onLongPress ?? onMore,
      child: Opacity(
        opacity: available ? 1 : 0.45,
        child: InkWell(
          excludeFromSemantics: true,
          onTap: onTap,
          // Lists may use a long press to enter multi-select; other rows keep
          // the familiar long-press menu.
          onLongPress: onLongPress ?? onMore,
          child: ConstrainedBox(
            constraints: const BoxConstraints(minHeight: 56),
            child: Padding(
              padding: const EdgeInsets.symmetric(
                horizontal: Space.gutter,
                vertical: Space.xs,
              ),
              child: row,
            ),
          ),
        ),
      ),
    );
  }
}

/// Big circular play/pause button used on detail headers and the player.
class PlayButton extends StatelessWidget {
  const PlayButton({
    super.key,
    required this.isPlaying,
    required this.onPressed,
    this.size = 56,
    this.filled = true,
  });

  final bool isPlaying;
  final VoidCallback? onPressed;
  final double size;
  final bool filled;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    final press = onPressed == null
        ? null
        : () {
            HapticFeedback.selectionClick();
            onPressed!();
          };
    final button = Material(
      color: filled ? c.accent : Colors.transparent,
      shape: const CircleBorder(),
      child: InkWell(
        customBorder: const CircleBorder(),
        onTap: press,
        child: SizedBox.square(
          dimension: size,
          child: Icon(
            isPlaying ? Icons.pause_rounded : Icons.play_arrow_rounded,
            size: size * 0.6,
            color: filled ? c.onAccent : c.onBg,
          ),
        ),
      ),
    );
    return Semantics(
      button: true,
      enabled: onPressed != null,
      label: isPlaying ? 'Pause' : 'Play',
      excludeSemantics: true,
      // The label replaces everything under it, the press included: it is given here again, or a screen reader cannot press (B-166).
      onTap: press,
      // A Play that cannot play (an empty playlist) must not look like the one that can (Q2).
      child: onPressed == null ? Opacity(opacity: 0.38, child: button) : button,
    );
  }
}

/// Shuffle and the big Play button side by side, the way a page that plays a list draws them (S-19 and the album and playlist pages). The
/// page decides what each does: a library list plays through `playTracks`, a catalogue list through a run of fetched songs. A null
/// callback switches that button off (there is nothing to play): Shuffle greys out and Play dims.
class ShufflePlayButtons extends StatelessWidget {
  const ShufflePlayButtons({
    super.key,
    required this.isPlaying,
    required this.shuffleOn,
    required this.onShuffle,
    required this.onPlay,
  });

  /// This list is what plays and it is running: Play shows pause.
  final bool isPlaying;

  /// The player's own shuffle mode is on for this list (never drawn lit because Shuffle was pressed: only what the player reports).
  final bool shuffleOn;
  final VoidCallback? onShuffle;
  final VoidCallback? onPlay;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        IconButton(
          tooltip: shuffleOn ? 'Shuffle on' : 'Shuffle',
          icon: const Icon(Icons.shuffle_rounded),
          color: shuffleOn ? c.accent : c.onBgMuted,
          iconSize: 28,
          onPressed: onShuffle,
        ),
        const SizedBox(width: Space.sm),
        PlayButton(isPlaying: isPlaying, size: 56, onPressed: onPlay),
      ],
    );
  }
}

/// The body of a page of one thing (an album, a playlist, an artist) while the phone has no row for it: a spinner, with a way back, and
/// once [missing] has been true for [patience] (a row can be a moment behind a sync) words instead, with the way back still there. Never a
/// bare spinner for ever (owner, 7 Nov 2026: the artist of "Sunflower" spun until the app was left).
class DetailPlaceholder extends StatefulWidget {
  const DetailPlaceholder({
    super.key,
    required this.what,
    this.missing = false,
    this.error = false,
    this.onRetry,
    this.patience = const Duration(seconds: 4),
  });

  /// What the page is of, in words: `artist`, `album`, `playlist`.
  final String what;

  /// The phone has looked and the row is not there.
  final bool missing;

  /// Reading the row failed (a database error): after the same patience it says
  /// so, with [onRetry] when there is a way to ask again.
  final bool error;
  final VoidCallback? onRetry;
  final Duration patience;

  @override
  State<DetailPlaceholder> createState() => _DetailPlaceholderState();
}

class _DetailPlaceholderState extends State<DetailPlaceholder> {
  Timer? _timer;
  bool _patient = false;

  @override
  void initState() {
    super.initState();
    _watch();
  }

  @override
  void didUpdateWidget(DetailPlaceholder old) {
    super.didUpdateWidget(old);
    if (old.missing != widget.missing || old.error != widget.error) _watch();
  }

  void _watch() {
    _timer?.cancel();
    if (!widget.missing && !widget.error) {
      _patient = false;
      return;
    }
    if (widget.patience <= Duration.zero) {
      _patient = true;
      return;
    }
    _timer = Timer(widget.patience, () {
      if (mounted) setState(() => _patient = true);
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final words = (widget.missing || widget.error) && _patient;
    return Scaffold(
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        leading: const BackButton(),
      ),
      body: words
          ? widget.error
              ? EmptyState(
                  icon: Icons.cloud_off_rounded,
                  title: 'This ${widget.what} could not be loaded',
                  message: 'Your phone could not read it just now.',
                  actionLabel: widget.onRetry == null ? null : 'Try again',
                  onAction: widget.onRetry,
                )
              : EmptyState(
                  icon: Icons.search_off_rounded,
                  title: 'This ${widget.what} is not on this phone',
                  message:
                      'It may have been removed from your server, or the phone has not received it yet. '
                      'Settings > Library & sync can look again.',
                )
          : const Center(child: CircularProgressIndicator()),
    );
  }
}

/// Friendly empty state: one sentence and (optionally) the one next action.
class EmptyState extends StatelessWidget {
  const EmptyState({
    super.key,
    required this.icon,
    required this.title,
    this.message,
    this.actionLabel,
    this.onAction,
    this.actionFirst = false,
  });

  /// The large decorative icon above the title; null where the room is short
  /// and the state's one action matters more (an empty playlist).
  final IconData? icon;
  final String title;
  final String? message;
  final String? actionLabel;
  final VoidCallback? onAction;

  /// Draws the one action before the explanation instead of after it. Off by
  /// default, because the explanation belongs under the title; on only where
  /// the action is the whole point and a short phone with the mini player
  /// would push it behind (an empty playlist).
  final bool actionFirst;

  @override
  Widget build(BuildContext context) {
    final symbol = icon;
    final action = actionLabel == null
        ? null
        : Padding(
            padding: const EdgeInsets.only(top: Space.xl),
            child: FilledButton(onPressed: onAction, child: Text(actionLabel!)),
          );
    final explanation = message == null
        ? null
        : Padding(
            padding: const EdgeInsets.only(top: Space.sm),
            child: Text(
              message!,
              style: context.text.bodyMedium,
              textAlign: TextAlign.center,
            ),
          );
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(Space.xxl),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            if (symbol != null) ...[
              Icon(symbol, size: 48, color: context.colors.onBgFaint),
              const SizedBox(height: Space.lg),
            ],
            Text(
              title,
              style: context.text.titleLarge,
              textAlign: TextAlign.center,
            ),
            if (actionFirst && action != null) action,
            if (explanation != null) explanation,
            if (!actionFirst && action != null) action,
          ],
        ),
      ),
    );
  }
}

/// Pill-shaped filter chip row (Home / Library / Search).
class ChipRow extends StatelessWidget {
  const ChipRow({
    super.key,
    required this.labels,
    required this.selected,
    required this.onSelected,
    this.padding = const EdgeInsets.symmetric(horizontal: Space.gutter),
  });

  final List<String> labels;
  final int? selected;
  final ValueChanged<int?> onSelected;
  final EdgeInsetsGeometry padding;

  @override
  Widget build(BuildContext context) {
    return SizedBox(
      height: 40,
      child: ListView.separated(
        scrollDirection: Axis.horizontal,
        padding: padding,
        itemCount: labels.length,
        separatorBuilder: (_, __) => const SizedBox(width: Space.sm),
        itemBuilder: (context, i) => ChoiceChip(
          label: Text(labels[i]),
          selected: selected == i,
          onSelected: (on) => onSelected(on ? i : null),
          labelStyle: context.text.labelLarge?.copyWith(
            color:
                selected == i ? context.colors.onAccent : context.colors.onBg,
          ),
        ),
      ),
    );
  }
}

String albumSubtitle(AlbumRow a) {
  final parts = [
    if (a.year != null) '${a.year}',
    if (a.artist != null) a.artist!,
  ];
  return parts.join(' • ');
}

String trackCountLabel(int count) => plural(count, 'song');

/// Swipe gestures on a row (docs/06-ux-spec.md 4.4): right = add to queue,
/// left = like. The row never actually dismisses; the gesture just triggers
/// the action with haptic feedback.
class SwipeActions extends StatelessWidget {
  const SwipeActions({
    super.key,
    required this.id,
    required this.child,
    this.onSwipeRight,
    this.onSwipeLeft,
    this.rightLabel = 'Add to queue',
    this.leftLabel = 'Like',
    this.rightIcon = Icons.queue_music_rounded,
    this.leftIcon = Icons.favorite_rounded,
  });

  final String id;
  final Widget child;

  /// Triggered by a left-to-right swipe.
  final VoidCallback? onSwipeRight;

  /// Triggered by a right-to-left swipe.
  final VoidCallback? onSwipeLeft;
  final String rightLabel;
  final String leftLabel;
  final IconData rightIcon;
  final IconData leftIcon;

  @override
  Widget build(BuildContext context) {
    if (onSwipeRight == null && onSwipeLeft == null) return child;
    final c = context.colors;

    Widget background(Alignment alignment, IconData icon, String label) {
      return Container(
        color: c.accent,
        alignment: alignment,
        padding: const EdgeInsets.symmetric(horizontal: Space.xl),
        child: Icon(icon, color: c.onAccent, semanticLabel: label),
      );
    }

    return Dismissible(
      key: ValueKey('swipe-$id'),
      direction: onSwipeRight != null && onSwipeLeft != null
          ? DismissDirection.horizontal
          : onSwipeRight != null
              ? DismissDirection.startToEnd
              : DismissDirection.endToStart,
      dismissThresholds: const {
        DismissDirection.startToEnd: 0.25,
        DismissDirection.endToStart: 0.25,
      },
      background: background(Alignment.centerLeft, rightIcon, rightLabel),
      secondaryBackground: background(
        Alignment.centerRight,
        leftIcon,
        leftLabel,
      ),
      confirmDismiss: (direction) async {
        unawaited(HapticFeedback.mediumImpact());
        if (direction == DismissDirection.startToEnd) {
          onSwipeRight?.call();
        } else {
          onSwipeLeft?.call();
        }
        return false;
      },
      child: child,
    );
  }
}
