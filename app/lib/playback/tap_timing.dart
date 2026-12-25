/// Where the time between a tap on a song and its first sound went, as one log line: numbers only, no song, list, id or address.
class TapTiming {
  /// [before] is what passed between the person's tap and the player being asked.
  TapTiming(this.before) : _watch = Stopwatch()..start();

  final Duration before;
  final Stopwatch _watch;
  final Map<String, int> _parts = {};
  int _last = 0;

  /// Whether the next song's address was still being made when the first song was handed to the player.
  bool nextLate = false;

  /// Gives everything since the last call to [part].
  void done(String part) {
    final now = _watch.elapsedMilliseconds;
    _parts[part] = (_parts[part] ?? 0) + now - _last;
    _last = now;
  }

  /// `queued`: behind an earlier command. `prepare`: queue built, is the server in reach. `address`: the song's address. `load`: the player
  /// opening the song (the server's first bytes are in here). `start`: until the position moves.
  String line(String source) => [
        'first-sound total=${before.inMilliseconds + _watch.elapsedMilliseconds}ms',
        'before=${before.inMilliseconds}ms',
        for (final e in _parts.entries) '${e.key}=${e.value}ms',
        'source=$source',
        'next=${nextLate ? 'later' : 'ready'}',
      ].join(' ');
}
