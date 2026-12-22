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

bool _startsWith(List<int> head, String text, {int at = 0}) {
  if (head.length < at + text.length) return false;
  for (var i = 0; i < text.length; i++) {
    if (head[at + i] != text.codeUnitAt(i)) return false;
  }
  return true;
}

/// The head of a real audio file of any container: the magic of the ones this app knows, or an
/// MPEG/ADTS frame.
bool _looksLikeAudio(List<int> head) {
  if (_startsWith(head, 'ID3') ||
      _startsWith(head, 'OggS') ||
      _startsWith(head, 'fLaC') ||
      _startsWith(head, 'RIFF') ||
      _startsWith(head, 'ftyp', at: 4)) {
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
/// a tab, a newline, a carriage return or a printable byte. A control byte that text never has (a
/// NUL, a bare 0x7F) means it is not text.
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
  for (final byte in bytes) {
    final text = byte == 0x09 ||
        byte == 0x0A ||
        byte == 0x0D ||
        (byte >= 0x20 && byte != 0x7F);
    if (!text) return false;
  }
  return true;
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
      // The rule from before, kept.
      if (head[0] == 0x3C || head[0] == 0x7B) return false;
      if (_looksLikeAudio(head)) return true;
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
