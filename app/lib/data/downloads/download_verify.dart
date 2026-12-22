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

/// Whether the Ogg stream whose last bytes are [tail] ends with an end-of-stream page: the header of its last page says
/// it is the end (header type bit 0x04). A complete file has such a page last; a stream cut anywhere after a page has
/// none. [tail] must be the END of the file; the last 64 KiB hold the last page (an Ogg page is at most 65,307 bytes).
bool oggHasEnd(List<int> tail) {
  // Backwards from the end: the header of the file's last page. A page is only
  // accepted when it ends exactly at the end of the file: a payload can spell
  // OggS too, and a coincidence almost never has a whole page's length.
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
    return (tail[at + 5] & 0x04) != 0;
  }
  return false;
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
/// a tab, a newline, a carriage return or a printable byte. A NUL is judged too: UTF-16 text
/// without its mark has one beside most characters, and a NUL inside a message is still text,
/// while a NUL after the last readable byte (a tag's end, padding) is what audio has.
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
  // UTF-16 without its mark: judge its characters, not its bytes.
  if (_hasNul(bytes) && _looksLikeUtf16WithoutMark(bytes)) return true;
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

bool _hasNul(List<int> bytes) {
  for (final byte in bytes) {
    if (byte == 0) return true;
  }
  return false;
}

bool _isTextByte(int byte) =>
    byte == 0x09 ||
    byte == 0x0A ||
    byte == 0x0D ||
    (byte >= 0x20 && byte != 0x7F);

/// UTF-16 text written without its byte-order mark: the NULs must sit on one side of the 16-bit
/// units, as a written message's do, and most units must then be printable characters, read in
/// the byte order its NULs point at (the NUL beside an ASCII character is at an odd index in
/// little endian text, at an even one in big endian text). A head with a NUL here and there is
/// binary: its pairs mean nothing.
bool _looksLikeUtf16WithoutMark(List<int> bytes) {
  var evenNuls = 0;
  var oddNuls = 0;
  for (var i = 0; i < bytes.length; i++) {
    if (bytes[i] != 0) continue;
    if (i.isEven) {
      evenNuls++;
    } else {
      oddNuls++;
    }
  }
  // Latin text puts a NUL beside nearly every character: a quarter of the units
  // is far more than binary has, and far less than text does.
  final least = ((bytes.length + 1) ~/ 2) ~/ 4;
  if (oddNuls >= evenNuls && oddNuls > least) {
    return _utf16UnitsAreText(bytes, littleEndian: true);
  }
  if (evenNuls > oddNuls && evenNuls > least) {
    return _utf16UnitsAreText(bytes, littleEndian: false);
  }
  return false;
}

bool _utf16UnitsAreText(List<int> bytes, {required bool littleEndian}) {
  var units = 0;
  var printable = 0;
  for (var i = 0; i + 1 < bytes.length; i += 2) {
    final unit = littleEndian
        ? bytes[i] | (bytes[i + 1] << 8)
        : (bytes[i] << 8) | bytes[i + 1];
    units++;
    if (_isTextUnit(unit)) printable++;
  }
  if (units == 0) return false;
  // A head cut off in the middle of a character: its last byte must still be text (or the first
  // byte of a NUL terminator).
  if (!bytes.length.isEven && bytes.last != 0 && !_isTextByte(bytes.last)) {
    return false;
  }
  // MOST units must be printable: almost every 16-bit number is not a control character, so
  // "no bad unit" alone would call random binary text.
  return printable * 2 > units;
}

/// Whether a 16-bit character is text: printable, or a tab, newline or carriage return. A C0 or
/// C1 control (a NUL pair, the tail of a binary file) is not, nor U+FFFE or U+FFFF.
bool _isTextUnit(int unit) {
  if (unit == 0x09 || unit == 0x0A || unit == 0x0D) return true;
  if (unit < 0x20 || (unit >= 0x7F && unit <= 0x9F)) return false;
  return unit != 0xFFFE && unit != 0xFFFF;
}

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
