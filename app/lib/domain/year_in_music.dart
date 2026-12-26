/// "Year in Music": what a person's play history says about them (ADR-064).
///
/// Pure Dart: the history and the songs' facts go in, numbers come out. Nothing
/// here knows where the history came from (the music server's own record of
/// every play, per person, or the app's own log) or how it is drawn.
library;

/// One counted play of a song (half of it, or four minutes, was heard).
class Listen {
  const Listen(this.trackId, this.at, {this.heard});

  /// How long it was really heard, pauses left out. Null where the history does
  /// not say (a music server's own list): the song's length stands in, and the
  /// page says "about".
  final Duration? heard;

  final String trackId;

  /// The history's stamp: when the play ended (the song was left), in the
  /// person's own time zone (days and hours are counted as the person lived
  /// them).
  final DateTime at;
}

/// What is known of a song when the year is counted. A song that has since
/// left the library has no facts and can only be counted as a play.
class SongFacts {
  const SongFacts({
    required this.id,
    required this.title,
    this.artist,
    this.album,
    this.genre,
    this.year,
    this.durationSec,
    this.coverArt,
    this.albumId,
    this.artistId,
  });

  final String id;
  final String title;
  final String? artist;
  final String? album;
  final String? genre;
  final int? year;
  final int? durationSec;
  final String? coverArt;
  final String? albumId;
  final String? artistId;
}

/// A stretch of time: [start] belongs to it, [end] does not.
class Period {
  const Period({required this.start, required this.end});

  /// The calendar month [moment] is in.
  factory Period.monthOf(DateTime moment) => Period(
        start: DateTime(moment.year, moment.month),
        end: DateTime(moment.year, moment.month + 1),
      );

  /// The calendar year [moment] is in.
  factory Period.yearOf(DateTime moment) =>
      Period(start: DateTime(moment.year), end: DateTime(moment.year + 1));

  /// Everything up to and including [now].
  factory Period.allTime(DateTime now) =>
      Period(start: DateTime(1970), end: now.add(const Duration(days: 1)));

  final DateTime start;
  final DateTime end;

  bool contains(DateTime moment) =>
      !moment.isBefore(start) && moment.isBefore(end);

  @override
  bool operator ==(Object other) =>
      other is Period && other.start == start && other.end == end;

  @override
  int get hashCode => Object.hash(start, end);
}

/// A song, how long it was heard and how often.
class RankedSong {
  const RankedSong(this.song, this.plays, this.time);

  final SongFacts song;
  final int plays;
  final Duration time;
}

/// An artist, an album or a genre and how much it was played.
class RankedName {
  const RankedName({
    required this.name,
    required this.plays,
    required this.time,
    this.artist,
    this.coverArt,
    this.id,
  });

  final String name;
  final int plays;

  /// How long it was heard; lists are ranked by this.
  final Duration time;

  /// The time heard in whole minutes.
  int get minutes => (time.inMilliseconds / 60000).round();

  /// The artist of an album (two artists can have an album of the same name).
  final String? artist;
  final String? coverArt;

  /// The library id of the artist or album, when the songs know it.
  final String? id;
}

/// A song at a moment (the first and the last of the period).
class PlayedSong {
  const PlayedSong(this.song, this.at);

  final SongFacts song;
  final DateTime at;
}

/// The few kinds of listener the rules below can tell apart. Each is chosen by
/// a rule the screen states in words (see [PersonalityResult.reason]); nothing
/// is invented.
enum Personality {
  nightOwl('Night Owl'),
  earlyBird('Early Bird'),
  timeTraveller('Time Traveller'),
  explorer('Explorer'),
  steady('Steady listener');

  const Personality(this.title);

  final String title;
}

class PersonalityResult {
  const PersonalityResult(this.kind, this.reason);

  final Personality kind;

  /// The rule, with the person's own numbers ("71% of your listening was
  /// between 10 pm and 4 am.").
  final String reason;
}

/// The year (or month, or all time) of one person.
class YearInMusic {
  const YearInMusic._({
    required this.period,
    required this.plays,
    required this.time,
    required this.since,
    required this.estimated,
    required this.distinctSongs,
    required this.distinctArtists,
    required this.topSongs,
    required this.topArtists,
    required this.topAlbums,
    required this.topGenres,
    required this.busiestDay,
    required this.longestStreak,
    required this.clock,
    required this.firstSong,
    required this.lastSong,
    required this.newArtists,
    required this.personality,
  });

  final Period period;
  final int plays;

  /// How long was really heard, over the counted plays (a skipped song is not
  /// a play and its seconds are not in here).
  final Duration time;

  /// The first play the history holds at all, in this period or before it: a
  /// history does not start before the server did, and the page says so.
  final DateTime? since;

  /// At least one play did not say how long it was heard, so its song's whole
  /// length stands in.
  final bool estimated;
  final int distinctSongs;
  final int distinctArtists;
  final List<RankedSong> topSongs;
  final List<RankedName> topArtists;
  final List<RankedName> topAlbums;
  final List<RankedName> topGenres;

  /// The day with the most listening.
  final ({DateTime day, int plays, Duration time})? busiestDay;

  /// The most days in a row with at least one play.
  final int longestStreak;

  /// Milliseconds heard in each hour of the day (24 numbers).
  final List<int> clock;
  final PlayedSong? firstSong;
  final PlayedSong? lastSong;

  /// Artists first heard in this period, the longest heard first.
  final List<RankedName> newArtists;
  final PersonalityResult personality;

  bool get isEmpty => plays == 0;

  /// The time heard in whole minutes.
  int get minutes => (time.inMilliseconds / 60000).round();

  /// How many of each list are kept.
  static const top = 5;

  /// Counts [listens] that fall in [period]. Earlier plays in [listens] are
  /// not counted, but tell which artists are new in the period.
  static YearInMusic compute({
    required Iterable<Listen> listens,
    required Map<String, SongFacts> songs,
    required Period period,
  }) {
    // A play is stamped when it ends: from here on it stands at when it began,
    // and what was heard runs forward from there.
    final all = [
      for (final l in listens)
        Listen(
            l.trackId,
            l.at.subtract(
                Duration(milliseconds: _heardMs(l, songs[l.trackId]))),
            heard: l.heard)
    ]..sort((a, b) => a.at.compareTo(b.at));
    final inPeriod = [
      for (final l in all)
        if (period.contains(l.at)) l
    ];

    final firstHeard = <String, DateTime>{}; // artist -> first play ever
    for (final l in all) {
      final artist = songs[l.trackId]?.artist;
      if (artist != null) firstHeard.putIfAbsent(artist, () => l.at);
    }

    final songPlays = _Tally<String>();
    final artistPlays = _Tally<String>();
    final albumPlays = _Tally<String>();
    final genrePlays = _Tally<String>();
    final albumFacts = <String, SongFacts>{};
    final artistFacts = <String, SongFacts>{};
    final dayTally = _Tally<DateTime>();
    final clock = List<int>.filled(24, 0);
    final distinctTracks = <String>{};
    var total = 0;
    var estimated = false;
    PlayedSong? first;
    PlayedSong? last;

    for (final l in inPeriod) {
      distinctTracks.add(l.trackId);
      final song = songs[l.trackId];
      final ms = _heardMs(l, song);
      if (l.heard == null) estimated = true;
      total += ms;
      _spread(l.at, ms, period, clock, dayTally);
      if (song == null) continue;
      songPlays.add(l.trackId, l.at, ms);
      final artist = song.artist;
      if (artist != null) {
        artistPlays.add(artist, l.at, ms);
        artistFacts.putIfAbsent(artist, () => song);
      }
      final album = song.album;
      if (album != null) {
        final key = '${artist ?? ''}|$album';
        albumPlays.add(key, l.at, ms);
        albumFacts.putIfAbsent(key, () => song);
      }
      final genre = song.genre;
      if (genre != null) genrePlays.add(genre, l.at, ms);
      first ??= PlayedSong(song, l.at);
      last = PlayedSong(song, l.at);
    }

    RankedName named(String key, _Count c,
            {SongFacts? facts, bool album = false}) =>
        RankedName(
          name: album ? (facts?.album ?? key) : key,
          plays: c.plays,
          time: Duration(milliseconds: c.ms),
          artist: album ? facts?.artist : null,
          coverArt: facts?.coverArt,
          id: facts == null ? null : (album ? facts.albumId : facts.artistId),
        );

    // "New to you" needs something to be new against: someone whose history
    // starts in the period has only just begun, and everything is new.
    final hadEarlier = all.any((l) => l.at.isBefore(period.start));
    final newArtists = [
      if (hadEarlier)
        for (final e in artistPlays.ranked())
          if (!firstHeard[e.key]!.isBefore(period.start))
            named(e.key, e.value, facts: artistFacts[e.key]),
    ];

    final dayList = dayTally.ranked();

    final topArtists = [
      for (final e in artistPlays.ranked().take(top))
        named(e.key, e.value, facts: artistFacts[e.key]),
    ];

    return YearInMusic._(
      period: period,
      plays: inPeriod.length,
      time: Duration(milliseconds: total),
      since: all.isEmpty ? null : all.first.at,
      estimated: estimated,
      distinctSongs: distinctTracks.length,
      distinctArtists: artistPlays.length,
      topSongs: [
        for (final e in songPlays.ranked().take(top))
          RankedSong(
              songs[e.key]!, e.value.plays, Duration(milliseconds: e.value.ms)),
      ],
      topArtists: topArtists,
      topAlbums: [
        for (final e in albumPlays.ranked().take(top))
          named(e.key, e.value, facts: albumFacts[e.key], album: true),
      ],
      topGenres: [
        for (final e in genrePlays.ranked().take(top)) named(e.key, e.value),
      ],
      busiestDay: dayList.isEmpty
          ? null
          : (
              day: dayList.first.key,
              plays: dayList.first.value.plays,
              time: Duration(milliseconds: dayList.first.value.ms),
            ),
      longestStreak: _longestStreak(dayList.map((e) => e.key)),
      clock: clock,
      firstSong: first,
      lastSong: last,
      newArtists: newArtists,
      personality: _personality(
        inPeriod: inPeriod,
        songs: songs,
        period: period,
        clock: clock,
        distinctArtists: artistPlays.length,
        newArtists: newArtists.length,
      ),
    );
  }

  /// What a play adds to the time: what was heard, else the song's length.
  static int _heardMs(Listen l, SongFacts? song) =>
      l.heard?.inMilliseconds ?? (song?.durationSec ?? 0) * 1000;

  /// Puts [ms] of listening that began at [from] into the hours and days it
  /// ran through. A day counts the play when any of it was heard on it.
  static void _spread(DateTime from, int ms, Period period, List<int> clock,
      _Tally<DateTime> days) {
    final end = from.add(Duration(milliseconds: ms));
    var at = from;
    DateTime? counted;
    do {
      var next = DateTime(at.year, at.month, at.day, at.hour + 1);
      // The hour a clock change repeats.
      if (!next.isAfter(at)) next = at.add(const Duration(hours: 1));
      if (next.isAfter(end)) next = end;
      final part = next.difference(at).inMilliseconds;
      clock[at.hour] += part;
      final day = DateTime(at.year, at.month, at.day);
      if (period.contains(day)) {
        days.add(day, from, part, play: day != counted);
        counted = day;
      }
      at = next;
    } while (at.isBefore(end));
  }

  static int _longestStreak(Iterable<DateTime> days) {
    final sorted = days.toList()..sort();
    var best = 0;
    var run = 0;
    DateTime? previous;
    for (final day in sorted) {
      // Calendar arithmetic, not 24-hour arithmetic: a day with a clock change
      // is 23 or 25 hours long.
      final next = previous == null
          ? null
          : DateTime(previous.year, previous.month, previous.day + 1);
      run = (next != null && next == day) ? run + 1 : 1;
      if (run > best) best = run;
      previous = day;
    }
    return best;
  }

  /// A person with fewer plays than this has no habits yet.
  static const _minPlays = 5;

  static PersonalityResult _personality({
    required List<Listen> inPeriod,
    required Map<String, SongFacts> songs,
    required Period period,
    required List<int> clock,
    required int distinctArtists,
    required int newArtists,
  }) {
    const steady = PersonalityResult(
        Personality.steady, 'No habit stands out in your listening yet.');
    final total = clock.fold<int>(0, (a, b) => a + b);
    if (inPeriod.length < _minPlays || total == 0) return steady;
    int percent(int part, int whole) => (100 * part / whole).round();

    final night = [22, 23, 0, 1, 2, 3].fold<int>(0, (a, h) => a + clock[h]);
    if (night / total >= 0.35) {
      return PersonalityResult(Personality.nightOwl,
          '${percent(night, total)}% of your listening was between 10 pm and 4 am.');
    }
    final morning = [5, 6, 7, 8].fold<int>(0, (a, h) => a + clock[h]);
    if (morning / total >= 0.35) {
      return PersonalityResult(Personality.earlyBird,
          '${percent(morning, total)}% of your listening was between 5 and 9 in the morning.');
    }

    final lastDay = period.end.subtract(const Duration(days: 1));
    var old = 0;
    int? oldest;
    for (final l in inPeriod) {
      final song = songs[l.trackId];
      final year = song?.year;
      if (year == null) continue;
      if (lastDay.year - year > 20) {
        old += _heardMs(l, song);
        if (oldest == null || year < oldest) oldest = year;
      }
    }
    if (old / total > 0.5) {
      return PersonalityResult(Personality.timeTraveller,
          '${percent(old, total)}% of your listening was music more than 20 years old; the oldest is from $oldest.');
    }

    if (distinctArtists >= 3 && newArtists / distinctArtists >= 0.5) {
      return PersonalityResult(Personality.explorer,
          '$newArtists of the $distinctArtists artists you played were new to you.');
    }
    return steady;
  }
}

class _Count {
  _Count(this.firstAt);

  final DateTime firstAt;
  int plays = 0;
  int ms = 0;
}

/// Counts time and plays per key and ranks them: longest heard first, then most
/// plays, then the one heard first (a fair, explainable rule).
class _Tally<K> {
  final Map<K, _Count> _counts = {};

  int get length => _counts.length;

  void add(K key, DateTime at, int ms, {bool play = true}) {
    final c = _counts.putIfAbsent(key, () => _Count(at));
    if (play) c.plays++;
    c.ms += ms;
  }

  List<MapEntry<K, _Count>> ranked() => _counts.entries.toList()
    ..sort((a, b) {
      final byTime = b.value.ms.compareTo(a.value.ms);
      if (byTime != 0) return byTime;
      final byPlays = b.value.plays.compareTo(a.value.plays);
      return byPlays != 0
          ? byPlays
          : a.value.firstAt.compareTo(b.value.firstAt);
    });
}
