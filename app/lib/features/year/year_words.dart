/// The sentences of Year in Music: times, dates and what is said about them.
library;

import '../../domain/year_in_music.dart';
import '../common/format.dart';
import 'year_providers.dart';

const _months = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];
const _weekdays = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
];

String weekday(DateTime d) => _weekdays[d.weekday - 1];

String dayAndMonth(DateTime d) => '${d.day} ${_months[d.month - 1]}';

String thousands(int n) {
  final s = '$n';
  final out = StringBuffer();
  for (var i = 0; i < s.length; i++) {
    if (i > 0 && (s.length - i) % 3 == 0) out.write(',');
    out.write(s[i]);
  }
  return out.toString();
}

String _hour(int h) => '${h % 12 == 0 ? 12 : h % 12} ${h < 12 ? 'am' : 'pm'}';

class YearWords {
  YearWords(this.stats, this.kind, this.now);

  final YearInMusic stats;
  final YearPeriodKind kind;
  final DateTime now;

  bool get estimated => stats.estimated;

  String get _about => estimated ? 'about ' : '';

  /// "5 March"; over all time the year is part of it.
  String date(DateTime d) => kind == YearPeriodKind.allTime
      ? '${dayAndMonth(d)} ${d.year}'
      : dayAndMonth(d);

  /// "Since 6 November", when the history does not reach back to the start of
  /// the period: the numbers are only from there on.
  String? get since {
    final first = stats.since;
    if (first == null) return null;
    final starts = kind == YearPeriodKind.allTime
        ? true
        : first.isAfter(stats.period.start);
    if (!starts) return null;
    final year = first.year == now.year || kind == YearPeriodKind.allTime
        ? ''
        : ' ${first.year}';
    return 'Since ${date(first)}$year';
  }

  String get heroKicker {
    final when = switch (kind) {
      YearPeriodKind.month => 'In ${_months[now.month - 1]}',
      YearPeriodKind.year => 'In ${now.year}',
      YearPeriodKind.allTime => 'So far',
    };
    return '$when you listened for${estimated ? ' about' : ''}';
  }

  /// "That is 1 day and 16 hours.", once there is more than an hour.
  String? get longForm {
    final minutes = stats.minutes;
    if (minutes < 60) return null;
    final days = minutes ~/ 1440;
    final hours = (minutes % 1440) ~/ 60;
    final parts = [
      if (days > 0) plural(days, 'day'),
      if (hours > 0) plural(hours, 'hour'),
      if (days == 0 && minutes % 60 > 0) plural(minutes % 60, 'minute'),
    ];
    return 'That is ${parts.join(' and ')}.';
  }

  String get counts => '${plural(stats.plays, 'play')} · '
      '${plural(stats.distinctSongs, 'song')} · '
      '${plural(stats.distinctArtists, 'artist')}';

  /// "1 h 5 min", "22 min", "under a minute".
  String duration(Duration time) {
    final minutes = (time.inMilliseconds / 60000).round();
    if (minutes < 1) return 'under a minute';
    if (minutes < 60) return '$_about$minutes min';
    final rest = minutes % 60;
    return '$_about${minutes ~/ 60} h${rest == 0 ? '' : ' $rest min'}';
  }

  String timeAndPlays(Duration time, int plays) =>
      '${duration(time)} · ${plural(plays, 'play')}';

  String share(Duration part) =>
      '${(100 * part.inMilliseconds / (stats.time.inMilliseconds == 0 ? 1 : stats.time.inMilliseconds)).round()}%';

  String get peakHour {
    var peak = 0;
    for (var h = 1; h < 24; h++) {
      if (stats.clock[h] > stats.clock[peak]) peak = h;
    }
    return 'You listen most around ${_hour(peak)}.';
  }

  String get summaryTitle => switch (kind) {
        YearPeriodKind.month => 'Your ${_months[now.month - 1]} in music',
        YearPeriodKind.year => 'Your ${now.year} in music',
        YearPeriodKind.allTime => 'Your music so far',
      };

  String get spokenHero => '$heroKicker ${thousands(stats.minutes)} minutes. '
      '$counts.${since == null ? '' : ' $since.'}';

  String get spokenDays {
    final day = stats.busiestDay;
    return [
      if (day != null)
        'Your busiest day: ${weekday(day.day)} ${date(day.day)}, ${timeAndPlays(day.time, day.plays)}.',
      'Longest streak: ${plural(stats.longestStreak, 'day')} in a row.',
    ].join(' ');
  }

  String get spokenSummary => [
        '$summaryTitle.',
        if (stats.topSongs.isNotEmpty)
          'Top song ${stats.topSongs.first.song.title}.',
        if (stats.topArtists.isNotEmpty)
          'Top artists ${stats.topArtists.take(3).map((a) => a.name).join(', ')}.',
        '${thousands(stats.minutes)} minutes, ${plural(stats.plays, 'play')}.',
      ].join(' ');
}
