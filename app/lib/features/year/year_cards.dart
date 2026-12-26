import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/providers.dart';
import '../../design/theme.dart';
import '../../design/tokens.dart';
import '../../domain/artwork_color.dart';
import '../../domain/year_in_music.dart';
import '../catalogue/catalogue_providers.dart';
import '../common/artist_art.dart';
import '../common/artwork_color.dart';
import '../common/cover_art.dart';
import '../common/format.dart';
import '../instant/tap_play.dart';
import '../providers.dart';
import 'year_providers.dart';
import 'year_words.dart';

// The cards are dark in every theme: the app's near-black, white words and its green.
const _white = Colors.white;
const _muted = Color(0xB3FFFFFF);
const _faint = Color(0x59FFFFFF);

/// One card: what it says to a screen reader, the cover its colour comes from,
/// its picture and words, and what can be pressed on it.
class _Card {
  const _Card({
    required this.spoken,
    required this.body,
    this.tint,
    this.actions,
    this.top,
  });

  final String spoken;
  final List<Widget> Function(Size room) body;
  final ArtworkKey? tint;
  final Widget? top;
  final Widget? actions;
}

/// The month, year or all time, on the first card and on the plain pages.
class PeriodChips extends ConsumerWidget {
  const PeriodChips({
    super.key,
    required this.kind,
    required this.year,
  });

  final YearPeriodKind kind;
  final int year;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    Widget chip(YearPeriodKind k, String label) => ChoiceChip(
          label: Text(label),
          selected: kind == k,
          showCheckmark: false,
          onSelected: (_) =>
              ref.read(yearPeriodKindProvider.notifier).choose(k),
        );
    return Padding(
      padding: const EdgeInsets.symmetric(
          horizontal: Space.gutter, vertical: Space.sm),
      child: Wrap(
        spacing: Space.sm,
        alignment: WrapAlignment.center,
        children: [
          chip(YearPeriodKind.month, 'This month'),
          chip(YearPeriodKind.year, '$year'),
          chip(YearPeriodKind.allTime, 'All time'),
        ],
      ),
    );
  }
}

/// The cards of one period, one after another.
class YearStory extends ConsumerStatefulWidget {
  const YearStory({
    super.key,
    required this.stats,
    required this.kind,
    required this.now,
  });

  final YearInMusic stats;
  final YearPeriodKind kind;
  final DateTime now;

  @override
  ConsumerState<YearStory> createState() => _YearStoryState();
}

class _YearStoryState extends ConsumerState<YearStory> {
  final _pages = PageController();
  int _page = 0;

  @override
  void dispose() {
    _pages.dispose();
    super.dispose();
  }

  void _go(int to, int count) {
    if (to < 0 || to >= count) return;
    if (MediaQuery.disableAnimationsOf(context)) {
      _pages.jumpToPage(to);
    } else {
      _pages.animateToPage(to,
          duration: Motion.emphasized, curve: Motion.curve);
    }
  }

  void _close() => Navigator.of(context).maybePop();

  @override
  Widget build(BuildContext context) {
    // Also under the light theme: the story is drawn on the app's near-black, so its chips and buttons are the dark theme's.
    final theme = Theme.of(context);
    return Theme(
      data: theme.brightness == Brightness.dark
          ? theme
          : buildEncoreTheme(EncoreColors.dark(), brightness: Brightness.dark),
      child: Builder(builder: _story),
    );
  }

  Widget _story(BuildContext context) {
    final cards = _cards(context);
    final page = math.min(_page, cards.length - 1);
    return Scaffold(
      backgroundColor: context.colors.bg,
      body: LayoutBuilder(builder: (context, constraints) {
        // On a wide window the cards stay a tall column in the middle.
        final width = math.min(constraints.maxWidth, 460.0);
        return Center(
          child: SizedBox(
            width: width,
            child: Stack(
              children: [
                PageView.builder(
                  controller: _pages,
                  itemCount: cards.length,
                  onPageChanged: (i) => setState(() => _page = i),
                  itemBuilder: (context, i) => GestureDetector(
                    behavior: HitTestBehavior.opaque,
                    onTapUp: (tap) => _go(
                        tap.localPosition.dx < width / 3 ? i - 1 : i + 1,
                        cards.length),
                    child: _CardView(card: cards[i]),
                  ),
                ),
                SafeArea(
                  bottom: false,
                  child: Column(
                    children: [
                      Padding(
                        padding: const EdgeInsets.fromLTRB(
                            Space.md, Space.sm, Space.md, 0),
                        child: Semantics(
                          label: 'Card ${page + 1} of ${cards.length}',
                          child: Row(
                            children: [
                              for (var i = 0; i < cards.length; i++)
                                Expanded(
                                  child: Container(
                                    height: 3,
                                    margin: const EdgeInsets.symmetric(
                                        horizontal: 2),
                                    decoration: BoxDecoration(
                                      color: i <= page
                                          ? _white
                                          : const Color(0x59FFFFFF),
                                      borderRadius: BorderRadius.circular(2),
                                    ),
                                  ),
                                ),
                            ],
                          ),
                        ),
                      ),
                      Padding(
                        padding: const EdgeInsets.only(left: Space.lg),
                        child: Row(
                          children: [
                            Expanded(
                              child: Text('Year in Music',
                                  maxLines: 1,
                                  overflow: TextOverflow.ellipsis,
                                  style: context.text.titleMedium?.copyWith(
                                      color: _white,
                                      fontWeight: FontWeight.w800)),
                            ),
                            IconButton(
                              tooltip: 'Close',
                              color: _white,
                              icon: const Icon(Icons.close_rounded),
                              onPressed: _close,
                            ),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        );
      }),
    );
  }

  // ------------------------------------------------------------- the cards

  List<_Card> _cards(BuildContext context) {
    final s = widget.stats;
    final words = YearWords(s, widget.kind, widget.now);
    final topSong = s.topSongs.isEmpty ? null : s.topSongs.first;
    final topArtist = s.topArtists.isEmpty ? null : s.topArtists.first;
    ArtworkKey? tintOf(SongFacts song) =>
        (albumId: song.albumId, coverArtId: song.coverArt);

    return [
      // 1. The year and the time.
      _Card(
        spoken: words.spokenHero,
        tint: s.topAlbums.isEmpty
            ? null
            : (albumId: s.topAlbums.first.id, coverArtId: null),
        top: PeriodChips(kind: widget.kind, year: widget.now.year),
        body: (room) => [
          _kicker(context, words.heroKicker),
          _Huge(number: thousands(s.minutes), size: 96),
          _title(context, s.minutes == 1 ? 'minute' : 'minutes'),
          if (words.longForm != null) _line(context, words.longForm!),
          if (words.since != null) _since(context, words.since!),
          const SizedBox(height: Space.sm),
          _line(context, words.counts),
          const SizedBox(height: Space.xl),
          if (s.topSongs.isNotEmpty)
            _Fan(
              songs: [for (final r in s.topSongs.take(3)) r.song],
              size: math.min(room.width * 0.42, room.height * 0.24),
            ),
        ],
      ),
      // 2. The top song.
      if (topSong != null)
        _Card(
          spoken: 'Your top song: ${topSong.song.title}, '
              '${topSong.song.artist ?? ''}, '
              '${words.timeAndPlays(topSong.time, topSong.plays)}.',
          tint: tintOf(topSong.song),
          body: (room) => [
            _kicker(context, 'Your top song'),
            const SizedBox(height: Space.lg),
            _Art.song(topSong.song,
                size: math.min(room.width * 0.74, room.height * 0.46)),
            const SizedBox(height: Space.xl),
            _title(context, topSong.song.title),
            if (topSong.song.artist != null)
              _line(context, topSong.song.artist!),
            _line(context, words.timeAndPlays(topSong.time, topSong.plays)),
          ],
          actions: _PlaySong(id: topSong.song.id),
        ),
      // 3. The songs after it.
      if (s.topSongs.length > 1)
        _Card(
          spoken: 'Your top songs: '
              '${[
            for (final r in s.topSongs)
              '${r.song.title}, ${words.timeAndPlays(r.time, r.plays)}'
          ].join('; ')}.',
          tint: tintOf(s.topSongs[1].song),
          body: (room) => [
            _kicker(context, 'Your top songs'),
            const SizedBox(height: Space.lg),
            for (var i = 0; i < s.topSongs.length; i++)
              _RankRow(
                rank: i + 1,
                art: _Art.song(s.topSongs[i].song, size: i == 0 ? 84 : 56),
                name: s.topSongs[i].song.title,
                detail: [
                  if (s.topSongs[i].song.artist != null)
                    s.topSongs[i].song.artist!,
                  words.timeAndPlays(s.topSongs[i].time, s.topSongs[i].plays),
                ],
                first: i == 0,
              ),
          ],
        ),
      // 4. The artists, the first one large.
      if (topArtist != null)
        _Card(
          spoken: 'Your top artists: '
              '${[
            for (final a in s.topArtists)
              '${a.name}, ${words.timeAndPlays(a.time, a.plays)}'
          ].join('; ')}.',
          tint: (albumId: null, coverArtId: topArtist.coverArt),
          body: (room) => [
            _kicker(context, 'Your top artist'),
            const SizedBox(height: Space.md),
            _Art.artist(topArtist,
                size: math.min(room.width * 0.56, room.height * 0.34)),
            const SizedBox(height: Space.md),
            _title(context, topArtist.name),
            _line(context, words.timeAndPlays(topArtist.time, topArtist.plays)),
            const SizedBox(height: Space.md),
            for (var i = 1; i < s.topArtists.length; i++)
              _RankRow(
                rank: i + 1,
                art: _Art.artist(s.topArtists[i], size: 48),
                name: s.topArtists[i].name,
                detail: [
                  words.timeAndPlays(
                      s.topArtists[i].time, s.topArtists[i].plays)
                ],
              ),
          ],
        ),
      // 5. The albums.
      if (s.topAlbums.isNotEmpty)
        _Card(
          spoken: 'Your top albums: '
              '${[
            for (final a in s.topAlbums)
              '${a.name}, ${words.timeAndPlays(a.time, a.plays)}'
          ].join('; ')}.',
          tint: (
            albumId: s.topAlbums.first.id,
            coverArtId: s.topAlbums.first.coverArt
          ),
          body: (room) => [
            _kicker(context, 'Your top albums'),
            const SizedBox(height: Space.lg),
            for (var i = 0; i < s.topAlbums.length; i++)
              _RankRow(
                rank: i + 1,
                art: _Art.named(s.topAlbums[i], size: i == 0 ? 112 : 60),
                name: s.topAlbums[i].name,
                detail: [
                  if (s.topAlbums[i].artist != null) s.topAlbums[i].artist!,
                  words.timeAndPlays(s.topAlbums[i].time, s.topAlbums[i].plays),
                ],
                first: i == 0,
              ),
          ],
        ),
      // 6. The genres.
      if (s.topGenres.isNotEmpty)
        _Card(
          spoken: 'Your top genre: ${s.topGenres.first.name}, '
              '${words.share(s.topGenres.first.time)} of your listening.',
          body: (room) => [
            _kicker(context, 'Your top genre'),
            const SizedBox(height: Space.sm),
            _Huge(number: s.topGenres.first.name, size: 64),
            _line(context,
                '${words.share(s.topGenres.first.time)} of your listening'),
            const SizedBox(height: Space.xl),
            for (final (i, g) in s.topGenres.indexed)
              _GenreBar(
                name: g.name,
                detail:
                    '${words.duration(g.time)} · ${plural(g.plays, 'play')}',
                fraction: g.time.inMilliseconds /
                    math.max(1, s.topGenres.first.time.inMilliseconds),
                colour: i == 0 ? context.colors.accent : _faint,
              ),
          ],
        ),
      // 7. The kind of listener, and the hours.
      _Card(
        spoken: 'Your listener type: ${s.personality.kind.title}. '
            '${s.personality.reason}',
        body: (room) => [
          _kicker(context, 'Your listener type'),
          const SizedBox(height: Space.sm),
          _Huge(number: s.personality.kind.title, size: 56),
          const SizedBox(height: Space.sm),
          _line(context, s.personality.reason),
          const SizedBox(height: Space.xl),
          _Hours(millis: s.clock, height: math.max(96, room.height * 0.28)),
          const SizedBox(height: Space.sm),
          _line(context, words.peakHour),
        ],
      ),
      // 8. The day and the run of days.
      _Card(
        spoken: words.spokenDays,
        body: (room) => [
          // One play on a day is not a busiest day.
          if (s.busiestDay != null && s.busiestDay!.plays >= 2) ...[
            _kicker(context, 'Your busiest day'),
            const SizedBox(height: Space.sm),
            _Huge(number: weekday(s.busiestDay!.day), size: 64),
            _title(context, dayAndMonth(s.busiestDay!.day)),
            _line(context,
                words.timeAndPlays(s.busiestDay!.time, s.busiestDay!.plays)),
            const SizedBox(height: Space.xxl),
          ],
          _kicker(context, 'Longest streak'),
          _Huge(number: '${s.longestStreak}', size: 120),
          _title(
              context, s.longestStreak == 1 ? 'day in a row' : 'days in a row'),
        ],
      ),
      // 9. New to you.
      if (s.newArtists.isNotEmpty)
        _Card(
          spoken: 'New to you: '
              '${s.newArtists.map((a) => a.name).take(6).join(', ')}.',
          tint: (albumId: null, coverArtId: s.newArtists.first.coverArt),
          body: (room) => [
            _kicker(context, 'New to you'),
            _Huge(number: '${s.newArtists.length}', size: 96),
            _title(context,
                s.newArtists.length == 1 ? 'new artist' : 'new artists'),
            const SizedBox(height: Space.xl),
            Wrap(
              alignment: WrapAlignment.center,
              spacing: Space.lg,
              runSpacing: Space.lg,
              children: [
                for (final a in s.newArtists.take(6))
                  SizedBox(
                    width: math.min(104, room.width * 0.27),
                    child: Column(
                      children: [
                        _Art.artist(a, size: math.min(88, room.width * 0.23)),
                        const SizedBox(height: Space.xs),
                        _Caption(a.name),
                      ],
                    ),
                  ),
              ],
            ),
          ],
        ),
      // 10. The first and the latest.
      if (s.firstSong != null && s.lastSong != null && s.plays > 1)
        _Card(
          spoken: 'First: ${s.firstSong!.song.title}, '
              '${dayAndMonth(s.firstSong!.at)}. Latest: '
              '${s.lastSong!.song.title}, ${dayAndMonth(s.lastSong!.at)}.',
          tint: tintOf(s.firstSong!.song),
          body: (room) => [
            _kicker(context, 'Where it began'),
            const SizedBox(height: Space.md),
            _Moment(
                label: 'First · ${dayAndMonth(s.firstSong!.at)}',
                song: s.firstSong!.song,
                size: math.min(room.width * 0.5, room.height * 0.26)),
            const SizedBox(height: Space.xl),
            _kicker(context, 'Where you are'),
            const SizedBox(height: Space.md),
            _Moment(
                label: 'Latest · ${dayAndMonth(s.lastSong!.at)}',
                song: s.lastSong!.song,
                size: math.min(room.width * 0.5, room.height * 0.26)),
          ],
        ),
      // 11. All of it on one card.
      _Card(
        spoken: words.spokenSummary,
        tint: topSong == null ? null : tintOf(topSong.song),
        body: (room) => [
          _title(context, words.summaryTitle),
          if (words.since != null) _since(context, words.since!),
          const SizedBox(height: Space.lg),
          _Summary(stats: s, words: words),
        ],
        actions: _PillButton(label: 'Done', onPressed: _close),
      ),
    ];
  }

  Widget _kicker(BuildContext context, String text) => Text(text,
      textAlign: TextAlign.center,
      style: context.text.titleMedium
          ?.copyWith(color: _muted, fontWeight: FontWeight.w800));

  Widget _title(BuildContext context, String text) => Text(text,
      textAlign: TextAlign.center,
      maxLines: 3,
      overflow: TextOverflow.ellipsis,
      style: context.text.headlineSmall
          ?.copyWith(color: _white, fontWeight: FontWeight.w800, height: 1.15));

  Widget _line(BuildContext context, String text) => Padding(
        padding: const EdgeInsets.only(top: Space.xs),
        child: Text(text,
            textAlign: TextAlign.center,
            style: context.text.bodyLarge?.copyWith(color: _muted)),
      );

  Widget _since(BuildContext context, String text) => Container(
        margin: const EdgeInsets.only(top: Space.sm),
        padding: const EdgeInsets.symmetric(
            horizontal: Space.md, vertical: Space.xs),
        decoration: BoxDecoration(
          color: context.colors.surface,
          borderRadius: BorderRadius.circular(Radii.pill),
        ),
        child: Text(text,
            textAlign: TextAlign.center,
            style: context.text.labelLarge
                ?.copyWith(color: context.colors.accent)),
      );
}

/// A card filling the page: the app's background with at most a quiet tint of
/// its cover, as on the player, and its content in the middle, scrolling when
/// large text or a small phone leaves no room.
class _CardView extends ConsumerWidget {
  const _CardView({required this.card});

  final _Card card;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final key = card.tint;
    final swatch =
        key == null ? null : ref.watch(artworkSwatchProvider(key)).value;
    final bg = context.colors.bg;
    final tint = swatch == null ? bg : backdropFor(swatch, maxLightness: 0.22);
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topCenter,
          end: Alignment.bottomCenter,
          colors: [tint, bg],
          stops: const [0, 0.85],
        ),
      ),
      child: SafeArea(
        child: Column(
          children: [
            // Room for the progress bar and the close button.
            const SizedBox(height: 64),
            if (card.top != null) card.top!,
            Expanded(
              child: LayoutBuilder(builder: (context, box) {
                final room = Size(box.maxWidth, box.maxHeight);
                return SingleChildScrollView(
                  child: ConstrainedBox(
                    constraints: BoxConstraints(minHeight: box.maxHeight),
                    child: Padding(
                      padding: const EdgeInsets.symmetric(
                          horizontal: Space.xl, vertical: Space.md),
                      child: Semantics(
                        container: true,
                        label: card.spoken,
                        child: ExcludeSemantics(
                          child: Column(
                            mainAxisAlignment: MainAxisAlignment.center,
                            children: card.body(room),
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              }),
            ),
            if (card.actions != null)
              Padding(
                padding: const EdgeInsets.all(Space.lg),
                child: card.actions,
              ),
          ],
        ),
      ),
    );
  }
}

/// A very large number or word, made smaller when it would not fit.
class _Huge extends StatelessWidget {
  const _Huge({required this.number, required this.size});

  final String number;
  final double size;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: double.infinity,
        child: FittedBox(
          fit: BoxFit.scaleDown,
          child: Text(number,
              maxLines: 1,
              style: context.text.displayLarge?.copyWith(
                  color: _white,
                  fontSize: size,
                  height: 1.05,
                  letterSpacing: -2,
                  fontWeight: FontWeight.w800)),
        ),
      );
}

/// A cover or an artist's picture, square, with its shadow.
class _Art extends StatelessWidget {
  const _Art({
    required this.size,
    required this.child,
    this.circular = false,
  });

  factory _Art.song(SongFacts song, {required double size}) => _Art(
        size: size,
        child: CoverArt(
            coverArtId: song.coverArt,
            fallbackLabel: song.album ?? song.title,
            fallbackArtist: song.artist,
            radius: Radii.card),
      );

  factory _Art.named(RankedName album, {required double size}) => _Art(
        size: size,
        child: CoverArt(
            coverArtId: album.coverArt,
            fallbackLabel: album.name,
            fallbackArtist: album.artist,
            radius: Radii.card),
      );

  factory _Art.artist(RankedName artist, {required double size}) => _Art(
        size: size,
        circular: true,
        child: _ArtistPicture(artist: artist),
      );

  final double size;
  final bool circular;
  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
        width: size,
        height: size,
        decoration: BoxDecoration(
          shape: circular ? BoxShape.circle : BoxShape.rectangle,
          borderRadius: circular ? null : BorderRadius.circular(Radii.card),
          boxShadow: const [
            BoxShadow(
                color: Color(0x66000000),
                blurRadius: 24,
                offset: Offset(0, 10)),
          ],
        ),
        child: child,
      );
}

/// The artist's photo, asked for only now that the card with it is shown.
class _ArtistPicture extends ConsumerWidget {
  const _ArtistPicture({required this.artist});

  final RankedName artist;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final id = artist.id;
    if (id == null) {
      return CoverArt(
          coverArtId: artist.coverArt,
          fallbackLabel: artist.name,
          circular: true);
    }
    // The catalogue is asked only about an artist the server has not settled a
    // photo (or none) for.
    final photos = ref.watch(artistPhotosProvider);
    final settled = photos.value?.containsKey(id) ?? false;
    final catalogue =
        settled ? null : ref.watch(libraryArtistCatalogueProvider(id));
    return LibraryArtistArt(
      artistId: id,
      name: artist.name,
      coverArtId: ref.watch(artistProvider(id)).value?.coverArt,
      photoUrl: catalogue?.value?.imageUrl,
      photoPending:
          catalogue != null && !catalogue.hasValue && !catalogue.hasError,
    );
  }
}

/// A name under a round picture, several to a row: large text grows it less, so
/// that a name is not cut in the middle of a word.
class _Caption extends StatelessWidget {
  const _Caption(this.name);

  final String name;

  @override
  Widget build(BuildContext context) => MediaQuery.withClampedTextScaling(
        maxScaleFactor: 1.3,
        child: Builder(
          builder: (context) => Text(name,
              maxLines: 2,
              textAlign: TextAlign.center,
              overflow: TextOverflow.ellipsis,
              style: context.text.labelMedium?.copyWith(color: _white)),
        ),
      );
}

/// Three covers fanned out.
class _Fan extends StatelessWidget {
  const _Fan({required this.songs, required this.size});

  final List<SongFacts> songs;
  final double size;

  @override
  Widget build(BuildContext context) {
    // The first song in the middle, on top.
    final order = [
      if (songs.length > 1) (songs[1], -1),
      if (songs.length > 2) (songs[2], 1),
      (songs[0], 0),
    ];
    return SizedBox(
      width: size * 2.1,
      height: size * 1.2,
      child: Stack(
        alignment: Alignment.center,
        children: [
          for (final (song, side) in order)
            Transform.translate(
              offset: Offset(side * size * 0.52, side == 0 ? 0 : size * 0.08),
              child: Transform.rotate(
                angle: side * 0.14,
                child: _Art.song(song, size: size),
              ),
            ),
        ],
      ),
    );
  }
}

class _RankRow extends StatelessWidget {
  const _RankRow({
    required this.rank,
    required this.art,
    required this.name,
    required this.detail,
    this.first = false,
  });

  final int rank;
  final Widget art;
  final String name;
  final List<String> detail;
  final bool first;

  @override
  Widget build(BuildContext context) {
    final bigText = MediaQuery.textScalerOf(context).scale(10) > 14;
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: Space.xs + Space.xxs),
      child: Row(
        children: [
          SizedBox(
            width: 24,
            child: FittedBox(
              fit: BoxFit.scaleDown,
              child: Text('$rank',
                  style: context.text.titleLarge?.copyWith(
                      color: first ? context.colors.accent : _muted,
                      fontWeight: FontWeight.w800)),
            ),
          ),
          const SizedBox(width: Space.md),
          if (bigText)
            SizedBox.square(dimension: 44, child: FittedBox(child: art))
          else
            art,
          const SizedBox(width: Space.md),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(name,
                    maxLines: 2,
                    overflow: TextOverflow.ellipsis,
                    style: (first
                            ? context.text.titleLarge
                            : context.text.titleMedium)
                        ?.copyWith(color: _white, fontWeight: FontWeight.w800)),
                for (final line in detail)
                  Text(line,
                      maxLines: 2,
                      overflow: TextOverflow.ellipsis,
                      style: context.text.bodyMedium?.copyWith(color: _muted)),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _GenreBar extends StatelessWidget {
  const _GenreBar({
    required this.name,
    required this.detail,
    required this.fraction,
    required this.colour,
  });

  final String name;
  final String detail;
  final double fraction;
  final Color colour;

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.symmetric(vertical: Space.sm),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Wrap(
              alignment: WrapAlignment.spaceBetween,
              spacing: Space.md,
              children: [
                Text(name,
                    style: context.text.titleMedium
                        ?.copyWith(color: _white, fontWeight: FontWeight.w800)),
                Text(detail,
                    style: context.text.bodyMedium?.copyWith(color: _muted)),
              ],
            ),
            const SizedBox(height: Space.xs),
            FractionallySizedBox(
              alignment: Alignment.centerLeft,
              widthFactor: fraction.clamp(0.03, 1.0),
              child: Container(
                height: 14,
                decoration: BoxDecoration(
                  color: colour,
                  borderRadius: BorderRadius.circular(Radii.pill),
                ),
              ),
            ),
          ],
        ),
      );
}

/// The time heard in each hour of the day, as 24 bars.
class _Hours extends StatelessWidget {
  const _Hours({required this.millis, required this.height});

  final List<int> millis;
  final double height;

  @override
  Widget build(BuildContext context) {
    final most = millis.fold<int>(1, math.max);
    return Column(
      children: [
        SizedBox(
          height: height,
          child: Row(
            textDirection: TextDirection.ltr,
            crossAxisAlignment: CrossAxisAlignment.end,
            children: [
              for (var h = 0; h < 24; h++)
                Expanded(
                  child: Container(
                    margin: const EdgeInsets.symmetric(horizontal: 1.5),
                    height: 4 + (height - 4) * millis[h] / most,
                    decoration: BoxDecoration(
                      color: millis[h] == most ? context.colors.accent : _faint,
                      borderRadius: BorderRadius.circular(3),
                    ),
                  ),
                ),
            ],
          ),
        ),
        const SizedBox(height: Space.xs),
        // Each label starts under the bar of its hour: a quarter of the width
        // is six hours.
        Row(
          textDirection: TextDirection.ltr,
          children: [
            for (final label in const ['12 am', '6 am', '12 pm', '6 pm'])
              Expanded(
                child: Text(label,
                    maxLines: 1,
                    style: context.text.labelSmall?.copyWith(color: _muted)),
              ),
          ],
        ),
      ],
    );
  }
}

class _Moment extends StatelessWidget {
  const _Moment({required this.label, required this.song, required this.size});

  final String label;
  final SongFacts song;
  final double size;

  @override
  Widget build(BuildContext context) => Column(
        children: [
          _Art.song(song, size: size),
          const SizedBox(height: Space.sm),
          Text(song.title,
              maxLines: 2,
              textAlign: TextAlign.center,
              overflow: TextOverflow.ellipsis,
              style: context.text.titleMedium
                  ?.copyWith(color: _white, fontWeight: FontWeight.w800)),
          Text(label,
              textAlign: TextAlign.center,
              style: context.text.bodyMedium?.copyWith(color: _muted)),
        ],
      );
}

/// The card a person would photograph.
class _Summary extends StatelessWidget {
  const _Summary({required this.stats, required this.words});

  final YearInMusic stats;
  final YearWords words;

  @override
  Widget build(BuildContext context) {
    final s = stats;
    Widget number(String caption, String value) => Expanded(
          child: Column(
            children: [
              _Huge(number: value, size: 32),
              Text(caption,
                  textAlign: TextAlign.center,
                  style: context.text.labelMedium?.copyWith(color: _muted)),
            ],
          ),
        );
    return Container(
      padding: const EdgeInsets.all(Space.lg),
      decoration: BoxDecoration(
        color: context.colors.surface,
        borderRadius: BorderRadius.circular(Radii.sheet),
      ),
      child: Column(
        children: [
          if (s.topSongs.isNotEmpty)
            Row(
              children: [
                _Art.song(s.topSongs.first.song, size: 72),
                const SizedBox(width: Space.md),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('Top song',
                          style: context.text.labelMedium
                              ?.copyWith(color: _muted)),
                      Text(s.topSongs.first.song.title,
                          maxLines: 2,
                          overflow: TextOverflow.ellipsis,
                          style: context.text.titleLarge?.copyWith(
                              color: _white, fontWeight: FontWeight.w800)),
                    ],
                  ),
                ),
              ],
            ),
          const SizedBox(height: Space.lg),
          Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              for (final a in s.topArtists.take(3))
                Expanded(
                  child: Column(
                    children: [
                      _Art.artist(a, size: 64),
                      const SizedBox(height: Space.xs),
                      _Caption(a.name),
                    ],
                  ),
                ),
            ],
          ),
          const SizedBox(height: Space.lg),
          Row(
            children: [
              number(words.estimated ? 'Minutes (about)' : 'Minutes',
                  thousands(s.minutes)),
              number('Plays', thousands(s.plays)),
              number('Artists', thousands(s.distinctArtists)),
            ],
          ),
          if (s.topGenres.isNotEmpty) ...[
            const SizedBox(height: Space.md),
            Text(s.topGenres.take(3).map((g) => g.name).join(' · '),
                textAlign: TextAlign.center,
                style: context.text.labelLarge
                    ?.copyWith(color: context.colors.accent)),
          ],
        ],
      ),
    );
  }
}

class _PillButton extends StatelessWidget {
  const _PillButton({required this.label, required this.onPressed, this.icon});

  final String label;
  final IconData? icon;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => SizedBox(
        width: double.infinity,
        child: FilledButton.icon(
          style: FilledButton.styleFrom(
            minimumSize: const Size.fromHeight(52),
          ),
          onPressed: onPressed,
          icon: icon == null ? null : Icon(icon),
          label: Text(label),
        ),
      );
}

/// Plays the whole song (never a clip, D-64).
class _PlaySong extends ConsumerWidget {
  const _PlaySong({required this.id});

  final String id;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    // The player is under the cards: the button says when this song is on.
    final playing = ref.watch(playbackSnapshotProvider.select((p) {
      final snapshot = p.value;
      return snapshot?.track?.id == id && snapshot!.isPlaying;
    }));
    return _PillButton(
      label: playing ? 'Playing' : 'Play',
      icon: playing ? Icons.graphic_eq_rounded : Icons.play_arrow_rounded,
      onPressed: () async {
        if (playing) return;
        final row = await ref.read(libraryRepositoryProvider)?.trackOnce(id);
        if (row == null || !context.mounted) return;
        await playLibraryTracks(ref, [row], sourceName: 'Year in Music');
      },
    );
  }
}
