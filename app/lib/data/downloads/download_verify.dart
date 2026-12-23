/// Is a finished download really the audio we asked for? (B23)
///
/// The old check was "at least 1 KiB", which accepts a login page, an error
/// message or a half-finished file as a song. Returns the reason a file must
/// not be kept, or null when it looks right.
String? verifyDownload({
  required String path,
  required int size,
  required List<int> head,
  int? expectedBytes,
  bool original = false,
  String? expectedExtension,
  bool strict = false,
}) {
  if (size < 1024) return 'Downloaded file is empty';
  // Only an original is served byte for byte, so only there is a size to
  // compare. Bigger than expected is fine (the file may have been re-tagged
  // since the last sync); smaller means it was cut off.
  if (original &&
      expectedBytes != null &&
      expectedBytes > 0 &&
      size < expectedBytes) {
    return 'Downloaded file is incomplete ($size of $expectedBytes bytes)';
  }
  // The name of the file is normally its format; [expectedExtension] is for a task an older build handed over, whose name
  // was the quality's codec even when it fetched the song's own file (a small MP3 written as `.opus`).
  final extension = (expectedExtension ?? _extensionOf(path)).toLowerCase();
  // [strict] wants positive evidence of the format (its magic, or a frame sync
  // for MP3/ADTS), not just bytes that are not text: it is for a rename to a
  // name the file was not written as.
  final looksRight =
      strict ? _looksLikeFormat(extension, head) : _looksLike(extension, head);
  if (!looksRight) {
    return 'The server did not send audio ($extension expected)';
  }
  return null;
}

/// The least an MP3 of [durationSec] at [bitRateKbps] can be and still be whole: 90 % of what its duration says it holds
/// (a kbit/s is 1000 bits, a byte 8). Null when the duration or the rate is unknown, and then nothing is claimed: an MP3
/// has no end mark, so only a length can tell a cut one from a whole one.
int? leastWholeMp3Bytes({int? durationSec, int? bitRateKbps}) {
  if (durationSec == null || durationSec <= 0) return null;
  if (bitRateKbps == null || bitRateKbps <= 0) return null;
  return durationSec * bitRateKbps * 125 * 9 ~/ 10;
}

/// The offset of the last page of the Ogg stream whose last bytes are [tail],
/// or null when no whole page ends at the end of it.
///
/// [tail] must be the END of the file; the last 64 KiB hold the last page (an
/// Ogg page is at most 65,307 bytes). A page is only accepted when it ends
/// exactly at the end of the file: a payload can spell OggS too, and a
/// coincidence almost never has a whole page's length.
int? _lastOggPageAt(List<int> tail) {
  // Backwards from the end: the header of the file's last page.
  for (var at = tail.length - 27; at >= 0; at--) {
    if (tail[at] != 0x4F || // O
        tail[at + 1] != 0x67 || // g
        tail[at + 2] != 0x67 || // g
        tail[at + 3] != 0x53) {
      // S
      continue;
    }
    // Every Ogg page has version 0: bytes that spell OggS inside a payload are not a page header.
    if (tail[at + 4] != 0) continue;
    // The header is 27 bytes, then one lacing byte per segment and the bytes
    // they describe: the page ends at the end of the file or it is not the last one.
    final segments = tail[at + 26];
    var end = at + 27 + segments;
    if (end > tail.length) continue;
    for (var i = 0; i < segments; i++) {
      end += tail[at + 27 + i];
    }
    if (end != tail.length) continue;
    return at;
  }
  return null;
}

/// Whether the Ogg stream whose last bytes are [tail] ends with an end-of-stream page: the header of its last page says
/// it is the end (header type bit 0x04). A complete file has such a page last; a stream cut anywhere after a page has
/// none. [tail] must be the END of the file; the last 64 KiB hold the last page (an Ogg page is at most 65,307 bytes).
bool oggHasEnd(List<int> tail) {
  final at = _lastOggPageAt(tail);
  return at != null && (tail[at + 5] & 0x04) != 0;
}

/// Which page the Ogg stream whose last bytes are [tail] ends on: the serial
/// number and page sequence of its last page (little endian, as Ogg writes
/// them), or null when no whole page ends there. Two equal answers are the same
/// cut of the same stream; a different one is a different cut.
({int serial, int sequence})? oggLastPageId(List<int> tail) {
  final at = _lastOggPageAt(tail);
  if (at == null) return null;
  int uint32(int from) =>
      tail[from] |
      tail[from + 1] << 8 |
      tail[from + 2] << 16 |
      tail[from + 3] << 24;
  // The header: 4 magic, 1 version, 1 type, 8 granule, then serial at 14 and sequence at 18.
  return (serial: uint32(at + 14), sequence: uint32(at + 18));
}

String _extensionOf(String path) {
  var name = path.split(RegExp(r'[\\/]')).last;
  // A refresh is written beside the copy it replaces, as `<name>.<ext>.new` (the manager swaps it
  // afterwards): its format is the extension before `.new`, not `new`, which no check would judge.
  if (name.toLowerCase().endsWith('.new')) {
    name = name.substring(0, name.length - '.new'.length);
  }
  final dot = name.lastIndexOf('.');
  return dot < 0 ? '' : name.substring(dot + 1).toLowerCase();
}

bool _startsWith(List<int> head, String text, {int at = 0}) =>
    _startsWithBytes(head, text.codeUnits, at: at);

/// The size of the ID3v2 tag at the start of [head], its ten-byte header included, or null when there is
/// none. The size is a syncsafe number: four bytes of seven bits each.
int? id3v2TagBytes(List<int> head) {
  if (head.length < 10 ||
      head[0] != 0x49 ||
      head[1] != 0x44 ||
      head[2] != 0x33) {
    return null;
  }
  return 10 +
      ((head[6] & 0x7F) << 21 |
          (head[7] & 0x7F) << 14 |
          (head[8] & 0x7F) << 7 |
          (head[9] & 0x7F));
}

/// The bit rate of the first MPEG audio frame in [head], or null when there is none (not an MP3, or the
/// bytes stop before the frame - a tag of lyrics or a picture can be much longer than the 512 bytes the
/// text check reads, so a caller that needs this reads behind the tag: [id3v2TagBytes] says where).
///
/// A Xing/Info frame has no audio, but it counts the file's frames and bytes: the rate is then the
/// file's average, which is what a VBR file needs (its first audio frame is not its average). Without
/// one, an encoder does not always make what was asked: MPEG-2 (22,050 Hz and below) carries at most
/// 160 kbit/s, and a lossy source is never made bigger than it was. A file is judged by what its own
/// first frame says, so a whole one at the rate the encoder could reach is not refused for the rate
/// that was asked (a cut one is still refused: its first frame says the same, its size does not).
int? mp3FrameBitRateKbps(List<int> head) {
  // MPEG-1 Layer III (the index of [version] below is 3), MPEG-2 (2) and MPEG-2.5 (0).
  const bitRates = [
    [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320],
    [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160],
  ];
  const sampleRates = {
    3: [44100, 48000, 32000],
    2: [22050, 24000, 16000],
    0: [11025, 12000, 8000],
  };
  var at = id3v2TagBytes(head) ?? 0;
  while (at + 4 <= head.length) {
    if (head[at] != 0xFF || (head[at + 1] & 0xE0) != 0xE0) {
      at++;
      continue;
    }
    final version = (head[at + 1] >> 3) & 3;
    final layer = (head[at + 1] >> 1) & 3;
    final bitRateIndex = head[at + 2] >> 4;
    final rateIndex = (head[at + 2] >> 2) & 3;
    if (version == 1 || // reserved
        layer != 1 || // not Layer III (3 is Layer I, 2 Layer II)
        bitRateIndex == 0 || // free format: no rate in the header
        bitRateIndex == 15 || // bad
        rateIndex == 3) {
      // bad sample rate
      at++;
      continue;
    }
    final rate = sampleRates[version]![rateIndex];
    final bitRate = bitRates[version == 3 ? 0 : 1][bitRateIndex];
    final mono = (head[at + 3] >> 6) == 3;
    final frameLength = (version == 3 ? 144000 : 72000) * bitRate ~/ rate +
        ((head[at + 2] >> 1) & 1);
    final payload =
        at + 4 + (version == 3 ? (mono ? 17 : 32) : (mono ? 9 : 17));
    if (_startsWith(head, 'Xing', at: payload) ||
        _startsWith(head, 'Info', at: payload)) {
      // The encoder's own frame: its frame count and byte count give the whole file's average.
      final average = _xingAverageKbps(head, payload + 4, version, rate);
      if (average != null) return average;
      // It carries no counts: the frame after it is the first real one.
      at += frameLength;
      continue;
    }
    return bitRate;
  }
  return null;
}

/// The average bit rate a Xing/Info frame promises: at [at] are its flags (a bit for each optional
/// field, in order: the frame count, then the byte count); frames x samples a frame / sample rate is
/// the file's length, and bytes / length its rate. Null when both numbers are not there.
int? _xingAverageKbps(List<int> head, int at, int version, int rate) {
  if (at + 4 > head.length) return null;
  final flags =
      head[at] << 24 | head[at + 1] << 16 | head[at + 2] << 8 | head[at + 3];
  var field = at + 4;
  int? frames;
  int? bytes;
  for (final flag in [0x1, 0x2]) {
    if (flags & flag == 0) continue;
    if (field + 4 > head.length) return null;
    final value = head[field] << 24 |
        head[field + 1] << 16 |
        head[field + 2] << 8 |
        head[field + 3];
    if (flag == 0x1) {
      frames = value;
    } else {
      bytes = value;
    }
    field += 4;
  }
  if (frames == null || frames <= 0 || bytes == null) return null;
  final seconds = frames * (version == 3 ? 1152 : 576) / rate;
  return (bytes * 8 / seconds / 1000).round();
}

bool _startsWithBytes(List<int> head, List<int> magic, {int at = 0}) {
  if (head.length < at + magic.length) return false;
  for (var i = 0; i < magic.length; i++) {
    if (head[at + i] != magic[i]) return false;
  }
  return true;
}

/// The head of a real audio file of any container: the magic of the ones this app knows, or an
/// MPEG/ADTS frame. A signature is proof whatever follows it, so it is asked before any text test.
bool _looksLikeAudio(List<int> head) {
  if (_startsWith(head, 'ID3') || // MP3 with a tag
      _startsWith(head, 'ADIF') || // AAC in the ADIF container
      _startsWith(head, 'APETAGEX') || // an APE tag in front of anything
      _startsWith(head, 'MAC ') || // Monkey's Audio
      _startsWith(head, 'OggS') ||
      _startsWith(head, 'fLaC') ||
      _startsWith(head, 'RIFF') || // WAV
      _startsWith(head, 'FORM') || // AIFF/AIFC
      _startsWith(head, 'ftyp', at: 4) || // M4A/MP4
      _startsWithBytes(head, [0x1A, 0x45, 0xDF, 0xA3]) || // WebM/Matroska
      _startsWith(head, 'wvpk') || // WavPack
      _startsWith(head, '.snd') || // AU
      _startsWithBytes(head, [
        // ASF/WMA
        0x30, 0x26, 0xB2, 0x75, 0x8E, 0x66, 0xCF, 0x11,
        0xA6, 0xD9, 0x00, 0xAA, 0x00, 0x62, 0xCE, 0x6C,
      ]) ||
      _startsWith(head, 'DSD ') || // DSF
      _startsWith(head, 'FRM8')) {
    // DFF
    return true;
  }
  return _hasFrameSync(head);
}

/// The sync of an MPEG audio or ADTS frame (eleven set bits), after any zero padding.
bool _hasFrameSync(List<int> head) {
  // 0xFF 0xFE is the UTF-16 byte-order mark, not a Layer I frame: this app
  // plays no Layer I, and the page that follows is text (see [_looksLikeText]).
  if (_isUtf16Bom(head)) return false;
  for (var i = 0; i < head.length; i++) {
    if (head[i] == 0) continue; // padding before the first frame
    return head[i] == 0xFF &&
        i + 1 < head.length &&
        (head[i + 1] & 0xE0) == 0xE0;
  }
  return false;
}

/// The byte-order mark of UTF-16 text (a page or a message written for Windows
/// or by a server): 0xFF 0xFE (little endian) or 0xFE 0xFF (big endian).
bool _isUtf16Bom(List<int> head) =>
    head.length >= 2 &&
    ((head[0] == 0xFF && head[1] == 0xFE) ||
        (head[0] == 0xFE && head[1] == 0xFF));

/// Whether the head is text a person can read (a page, a message), also behind a UTF-8 byte-order
/// mark and with characters outside ASCII (a page in any language is still a page): every byte is
/// a tab, a newline, a carriage return or a printable byte. A NUL is judged too: a NUL inside a
/// message is still text, while a NUL after the last readable byte (a tag's end, padding) is what
/// audio has.
bool _looksLikeText(List<int> head) {
  var bytes = head;
  // UTF-16 text has a NUL beside most characters: the mark says it is text, whatever follows.
  if (_isUtf16Bom(bytes)) return true;
  if (bytes.length >= 3 &&
      bytes[0] == 0xEF &&
      bytes[1] == 0xBB &&
      bytes[2] == 0xBF) {
    bytes = bytes.sublist(3);
  }
  if (bytes.isEmpty) return true;
  // A page starts with '<' and a JSON body with '{', whatever follows them.
  if (bytes[0] == 0x3C || bytes[0] == 0x7B) return true;
  // The readable part: a NUL before or after it is padding or a terminator, not text; a NUL in
  // the middle ("503 Service\0Unavailable") is part of the message.
  var first = 0;
  while (first < bytes.length && bytes[first] == 0) {
    first++;
  }
  var last = bytes.length - 1;
  while (last >= 0 && bytes[last] == 0) {
    last--;
  }
  for (var i = 0; i < bytes.length; i++) {
    final byte = bytes[i];
    if (byte == 0) {
      if (i < first || i > last) return false;
      continue;
    }
    if (!_isTextByte(byte)) return false;
  }
  return true;
}

bool _isTextByte(int byte) =>
    byte == 0x09 ||
    byte == 0x0A ||
    byte == 0x0D ||
    (byte >= 0x20 && byte != 0x7F);

/// The permissive check of a file's first bytes against its extension: it turns away what is
/// clearly not audio (an error page, a login page), it is not a format validator. An unknown
/// extension accepts anything that is not clearly text.
bool _looksLike(String extension, List<int> head) {
  switch (extension) {
    case 'flac':
      return _startsWith(head, 'fLaC') || _startsWith(head, 'ID3');
    case 'opus':
    case 'ogg':
    case 'oga':
      return _startsWith(head, 'OggS');
    case 'mp3':
    case 'aac':
      // MP3 and ADTS streams have no real header; some files start with padding. Only turn away what
      // is clearly text: a page (HTML, JSON) or any plain text, also behind a byte-order mark, blank
      // lines ("503 Service Unavailable") or characters outside ASCII, which the first byte alone
      // did not catch.
      if (head.isEmpty) return true;
      // A signature is proof of audio, before any text test.
      if (_looksLikeAudio(head)) return true;
      // The rule from before, kept.
      if (head[0] == 0x3C || head[0] == 0x7B) return false;
      return !_looksLikeText(head);
    case 'm4a':
    case 'mp4':
    case 'alac':
      return _startsWith(head, 'ftyp', at: 4);
    case 'wav':
      return _startsWith(head, 'RIFF');
    default:
      // The format is unknown, so nothing can be judged about it; a page or a
      // message is still never audio, while the magic of a known audio file is.
      return _looksLikeAudio(head) || !_looksLikeText(head);
  }
}

/// Positive evidence that [head] is a file of [extension]: its magic, or a frame
/// sync for MP3 and ADTS. An unknown extension has none ([_looksLike] is the
/// permissive check; this one is for a name that was not written from the bytes).
bool _looksLikeFormat(String extension, List<int> head) {
  switch (extension) {
    case 'mp3':
    case 'aac':
      return _startsWith(head, 'ID3') || _hasFrameSync(head);
    case 'flac':
      return _startsWith(head, 'fLaC');
    case 'opus':
    case 'ogg':
    case 'oga':
      return _startsWith(head, 'OggS');
    case 'm4a':
    case 'mp4':
    case 'alac':
      return _startsWith(head, 'ftyp', at: 4);
    case 'wav':
      return _startsWith(head, 'RIFF');
    case 'audio':
      // The generic name says only that it is audio.
      return _looksLikeAudio(head);
    default:
      return false;
  }
}
