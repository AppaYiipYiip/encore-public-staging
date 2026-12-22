/// What a song at a quality is really fetched as, decided ONCE for every reader.
///
/// The address (which asks for the untouched file or for a transcode), the
/// file's name and the check of the finished file all read the same decision,
/// so they can never disagree: they did, and a small MP3 was fetched as it is,
/// written as `.opus`, and thrown away as "not audio".
class AudioTarget {
  const AudioTarget({required this.original, required this.extension});

  /// The song's own file is fetched (the server sends it untouched), not a transcode.
  final bool original;

  /// The extension of the file that is written, and what its first bytes must look like.
  final String extension;

  @override
  bool operator ==(Object other) =>
      other is AudioTarget &&
      other.original == original &&
      other.extension == extension;

  @override
  int get hashCode => Object.hash(original, extension);

  @override
  String toString() =>
      'AudioTarget(${original ? 'original' : 'transcode'}, .$extension)';
}

/// Audio quality policies for streaming and downloads (ADR-036).
///
/// A policy is just `(container format, max bit rate)` handed to the server's
/// transcoder (`stream?format=&maxBitRate=`), or "original" which asks for the
/// untouched file. The same ids are stored in `Pins.quality` /
/// `Downloads.quality` and in settings, so they must stay stable.
enum AudioQuality {
  original(
    id: 'original',
    label: 'Original',
    detail: 'Untouched file from your server (FLAC stays FLAC)',
    format: null,
    bitRate: null,
    rank: 100,
  ),
  high(
    id: 'opus160',
    label: 'High',
    detail: 'Up to Opus 160 kbps - a smaller file is kept as it is',
    format: 'opus',
    bitRate: 160,
    rank: 80,
  ),
  normal(
    id: 'opus96',
    label: 'Normal',
    detail: 'Up to Opus 96 kbps - a smaller file is kept as it is',
    format: 'opus',
    bitRate: 96,
    rank: 60,
  ),
  dataSaver(
    id: 'opus48',
    label: 'Data saver',
    detail: 'Up to Opus 48 kbps - a smaller file is kept as it is',
    format: 'opus',
    bitRate: 48,
    rank: 40,
  ),
  compatible(
    id: 'mp3_192',
    label: 'Compatible',
    detail: 'MP3, up to 192 kbps - plays everywhere',
    format: 'mp3',
    bitRate: 192,
    rank: 70,
  );

  const AudioQuality({
    required this.id,
    required this.label,
    required this.detail,
    required this.format,
    required this.bitRate,
    required this.rank,
  });

  /// Stable identifier persisted in the database and settings.
  final String id;
  final String label;
  final String detail;

  /// Target container/codec for the server transcoder; `null` = original.
  final String? format;

  /// Target bit rate in kbps; `null` = original.
  final int? bitRate;

  /// Higher = better. Used when several pins want the same track.
  final int rank;

  bool get isOriginal => format == null;

  /// What Data saver holds this choice to while it is in force (P4-24): the person's own choice is not changed, only held below
  /// [dataSaver] for as long as the phone is on mobile data with the switch on.
  ///
  /// The cap never changes the codec. Original is the untouched file and has no codec of its own, so Data saver is its cap. Any other level
  /// goes down to the lowest level of its own codec that exists in this list (Opus 160 and 96 go to Opus 48). A codec with nothing below
  /// the level chosen (Compatible: the only MP3 level is 192 kbps) is not capped at all: a car or an old phone that needs MP3 is never
  /// handed Opus, and no level is invented here (the Settings line says it).
  AudioQuality cappedForDataSaver() {
    if (isOriginal) return dataSaver;
    var lowest = this;
    for (final q in values) {
      if (q.format == format && q.bitRate! < lowest.bitRate!) lowest = q;
    }
    return lowest;
  }

  /// Whether [cappedForDataSaver] changes anything, which is when Settings may say that Data saver is limiting this choice.
  bool get isLoweredByDataSaver => cappedForDataSaver() != this;

  static AudioQuality byId(String? id, {AudioQuality fallback = original}) {
    for (final q in values) {
      if (q.id == id) return q;
    }
    return fallback;
  }

  /// The higher quality of [a] and [b] (a track pinned twice keeps the best).
  static AudioQuality best(AudioQuality a, AudioQuality b) =>
      a.rank >= b.rank ? a : b;

  /// The containers that are already lossy: re-encoding one of them to an equal or higher rate only adds generation loss (and work).
  static const _lossy = {'mp3', 'opus', 'ogg', 'aac', 'm4a'};

  /// What a song whose own file is [sourceSuffix] at [sourceBitRate] is fetched as at this quality: the song's own file, or a transcode of it.
  ///
  /// Original always fetches the song's own file. Any other level fetches it too when the source is already lossy and no bigger than the level's
  /// cap: re-encoding it at an equal or higher rate is pointless. The file then keeps the source's extension instead of the level's codec, and
  /// what checks it after the download must expect that (see [AudioTarget]).
  ///
  /// Compatible is the exception (DLD-16): it promises MP3 (a car, an old phone), so only a source that is already MP3, at or under its cap, is
  /// kept as it is; a small Opus, M4A, AAC or OGG is converted to MP3.
  AudioTarget targetFor({String? sourceSuffix, int? sourceBitRate}) {
    final suffix = sourceSuffix ?? '';
    final cap = bitRate;
    // Every level keeps a small lossy source, except Compatible, whose
    // promise is the MP3 format itself.
    final keepsCodec = this != compatible || suffix.toLowerCase() == 'mp3';
    final original = cap == null ||
        (sourceBitRate != null &&
            sourceBitRate <= cap &&
            _lossy.contains(suffix.toLowerCase()) &&
            keepsCodec);
    if (!original) return AudioTarget(original: false, extension: format!);
    return AudioTarget(
      original: true,
      extension: suffix.isEmpty ? 'audio' : suffix,
    );
  }

  /// Rough size of a downloaded track, for storage estimates before the
  /// download starts. Exact bytes are recorded once the file exists.
  int estimateBytes({required int? durationSec, required int? sourceBytes}) {
    final rate = bitRate;
    if (rate == null) return sourceBytes ?? ((durationSec ?? 240) * 40 * 1000);
    final seconds = durationSec ?? 240;
    final estimate = seconds * rate * 1000 ~/ 8;
    // A transcode never grows beyond the original it came from.
    if (sourceBytes != null && sourceBytes > 0 && estimate > sourceBytes) {
      return sourceBytes;
    }
    return estimate;
  }
}
