import 'dart:convert';
import 'dart:math';

import 'package:encore/data/downloads/download_verify.dart';
import 'package:flutter_test/flutter_test.dart';

List<int> _ascii(String s) => s.codeUnits;

void main() {
  test('a real file of each kind passes', () {
    final cases = {
      'a/t.flac': _ascii('fLaC....'),
      'a/t.opus': _ascii('OggS....'),
      'a/t.ogg': _ascii('OggS....'),
      'a/t.mp3': _ascii('ID3.....'),
      'a/t2.mp3': [0xFF, 0xFB, 0x90, 0x00],
      'a/padded.mp3': [0, 0, 0, 0, 0xFF, 0xFB],
      'a/t.m4a': [0, 0, 0, 0x20, ..._ascii('ftypM4A ')],
      'a/t.wav': _ascii('RIFF....'),
    };
    cases.forEach((path, head) {
      expect(verifyDownload(path: path, size: 5000, head: head), isNull,
          reason: path);
    });
  });

  test('an empty or tiny file is refused', () {
    expect(verifyDownload(path: 'a/t.flac', size: 10, head: _ascii('fLaC')),
        'Downloaded file is empty');
  });

  test('a web page saved as a song is refused', () {
    final html = _ascii('<!DOCTYPE html><html>sign in');
    for (final ext in ['flac', 'opus', 'mp3', 'm4a', 'wav']) {
      expect(verifyDownload(path: 'a/t.$ext', size: 5000, head: html),
          contains('did not send audio'),
          reason: ext);
    }
  });

  test('an original that is shorter than the server said is incomplete', () {
    final reason = verifyDownload(
      path: 'a/t.flac',
      size: 4000,
      head: _ascii('fLaC'),
      expectedBytes: 9000,
      original: true,
    );
    expect(reason, contains('incomplete'));
  });

  test('size is only compared for originals, and bigger is accepted', () {
    // A transcode has no predictable size.
    expect(
        verifyDownload(
            path: 'a/t.opus',
            size: 4000,
            head: _ascii('OggS'),
            expectedBytes: 9000),
        isNull);
    // The file was re-tagged on the server since the last sync.
    expect(
        verifyDownload(
            path: 'a/t.flac',
            size: 9500,
            head: _ascii('fLaC'),
            expectedBytes: 9000,
            original: true),
        isNull);
  });

  test('an unknown extension is not judged by format, but text is not audio',
      () {
    // Nothing can be said of the format: bytes that are not text are kept.
    expect(
        verifyDownload(
            path: 'a/t.audio', size: 5000, head: [0x00, 0x01, 0xFE, 0x80]),
        isNull);
    // A page or a message is never audio, whatever the name says.
    for (final head in [
      _ascii('<!DOCTYPE html>'),
      _ascii('503 Service Unavailable'),
      _ascii('{"error": "expired"}'),
    ]) {
      expect(verifyDownload(path: 'a/t.audio', size: 5000, head: head),
          contains('did not send audio'),
          reason: head.toString());
    }
  });

  test('strict wants positive evidence, not just bytes that are not text', () {
    // A PNG under a name that says mp3: not text, but not audio either.
    const png = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];
    expect(verifyDownload(path: 'a/t.mp3', size: 5000, head: png), isNull,
        reason: 'the permissive check only turns text away');
    expect(verifyDownload(path: 'a/t.mp3', size: 5000, head: png, strict: true),
        contains('did not send audio'));

    // Real MP3 and ADTS evidence passes.
    for (final head in [
      _ascii('ID3.....'),
      [0xFF, 0xFB, 0x90, 0x00],
      [0, 0, 0, 0, 0xFF, 0xFB],
      [0xFF, 0xF1, 0x50, 0x80],
    ]) {
      expect(
          verifyDownload(path: 'a/t.mp3', size: 5000, head: head, strict: true),
          isNull,
          reason: head.toString());
    }
  });

  test('a text page named mp3 or aac is refused, whatever it starts with', () {
    final pages = {
      'plain text': _ascii('503 Service Unavailable'),
      'a byte-order mark': [0xEF, 0xBB, 0xBF, ..._ascii('<!DOCTYPE html>')],
      'a leading newline': _ascii('\n<!DOCTYPE html>'),
      'json': _ascii('{"error": "no such song"}'),
      'an umlaut': utf8.encode('<html>Über uns</html>'),
      'a byte-order mark and an umlaut': [
        0xEF,
        0xBB,
        0xBF,
        ...utf8.encode('<html>Über uns')
      ],
      'japanese text': utf8.encode('エラーが発生しました'),
      'a byte-order mark and japanese text': [
        0xEF,
        0xBB,
        0xBF,
        ...utf8.encode('エラーが発生しました')
      ],
    };
    for (final ext in ['mp3', 'aac']) {
      pages.forEach((kind, head) {
        expect(verifyDownload(path: 'a/t.$ext', size: 5000, head: head),
            contains('did not send audio'),
            reason: '$kind under .$ext');
      });
    }
  });

  test('real mp3 and adts heads are still accepted', () {
    for (final head in [
      _ascii('ID3.....'),
      [0xFF, 0xFB, 0x90, 0x00],
      [0, 0, 0, 0, 0xFF, 0xFB],
      [0xFF, 0xF1, 0x50, 0x80],
    ]) {
      expect(verifyDownload(path: 'a/t.mp3', size: 5000, head: head), isNull,
          reason: '$head');
      expect(verifyDownload(path: 'a/t.aac', size: 5000, head: head), isNull,
          reason: '$head');
    }
    // Audio of another container under a wrong name is still kept: it plays.
    expect(
        verifyDownload(path: 'a/t.mp3', size: 5000, head: _ascii('OggS....')),
        isNull);
  });

  test('a refresh is checked by the extension before .new', () {
    // A refresh is written beside the copy it replaces: `t.opus.new` is an Opus file, and an
    // error page under that name is refused like one named `t.opus`.
    expect(
        verifyDownload(path: 'a/t.opus.new', size: 5000, head: _ascii('OggS')),
        isNull);
    expect(
        verifyDownload(
            path: 'a/t.opus.new', size: 5000, head: _ascii('<!DOCTYPE html>')),
        contains('did not send audio'));
    expect(
        verifyDownload(
            path: 'a/t.m4a.new',
            size: 5000,
            head: [0, 0, 0, 0x20, ..._ascii('ftypM4A ')]),
        isNull);
  });

  test('a UTF-16 page is text, not a frame (0xFF 0xFE)', () {
    // 0xFF 0xFE is the UTF-16LE byte-order mark, and its first two bytes read as a
    // frame sync; the page that follows has a zero byte beside every character.
    final le = [
      0xFF,
      0xFE,
      ...'\u003c!DOCTYPE html\u003e'.codeUnits.expand((c) => [c, 0x00]),
    ];
    // The same page the other way round (0xFE 0xFF: big endian), and in Japanese.
    final be = [
      0xFE,
      0xFF,
      ...'\u003c!DOCTYPE html\u003e'.codeUnits.expand((c) => [0x00, c]),
    ];
    final japanese = [
      0xFF,
      0xFE,
      ...'エラー'.codeUnits.expand((c) => [c & 0xFF, c >> 8]),
    ];
    for (final page in [le, be, japanese]) {
      for (final ext in ['mp3', 'aac', 'audio']) {
        expect(verifyDownload(path: 'a/t.$ext', size: 5000, head: page),
            contains('did not send audio'),
            reason: ext);
      }
      // And a name is never corrected into a song on it.
      expect(
          verifyDownload(
              path: 'a/t.opus',
              size: 5000,
              head: page,
              expectedExtension: 'mp3',
              strict: true),
          contains('did not send audio'));
    }
  });

  test('a text page with a NUL byte in it is refused', () {
    final page = [...'503 Service'.codeUnits, 0x00, ...'Unavailable'.codeUnits];
    for (final ext in ['mp3', 'aac', 'audio']) {
      expect(verifyDownload(path: 'a/t.$ext', size: 5000, head: page),
          contains('did not send audio'),
          reason: ext);
    }
  });

  test('real audio with zero bytes is still accepted', () {
    final cases = {
      // Many zero bytes, then a frame sync: padding, not text.
      'a/padded-many.mp3': [...List.filled(16, 0), 0xFF, 0xFB, 0x90, 0x00],
      'a/padded-many.aac': [...List.filled(16, 0), 0xFF, 0xF1, 0x50, 0x80],
      // A printable tag in front of the frame (see 'real music is never refused').
      'a/tagged.mp3': [
        ...'TAG'.codeUnits,
        ...List.filled(125, 0x41),
        0xFF,
        0xFB,
        0x90,
        0x00,
      ],
      'a/t.mp3': _ascii('ID3.....'),
      'a/t.aac': [0xFF, 0xF1, 0x50, 0x80],
      'a/t.ogg': _ascii('OggS....'),
      'a/t.flac': _ascii('fLaC....'),
      'a/t.m4a': [0, 0, 0, 0x20, ..._ascii('ftypM4A ')],
      'a/t.wav': [..._ascii('RIFF'), 0x24, 0x08, 0, 0, ..._ascii('WAVEfmt ')],
    };
    cases.forEach((path, head) {
      expect(verifyDownload(path: path, size: 5000, head: head), isNull,
          reason: path);
    });
  });

  test('real music is never refused', () {
    final cases = {
      // An MP3 behind a tag whose first bytes are all printable text.
      'a/tagged.mp3': [
        ...'TAG'.codeUnits,
        ...List.filled(125, 0x41),
        0xFF,
        0xFB,
        0x90,
        0x00,
      ],
      // An APE tag in front of the audio.
      'a/ape.mp3': [..._ascii('APETAGEX'), 0xE8, 0x03, 0x00, 0x00],
      // ADTS with zero padding before its first frame.
      'a/padded.aac': [0, 0, 0, 0, 0xFF, 0xF1, 0x50, 0x80],
      // What the server's own transcoder writes for Compatible (LAME MP3).
      'a/transcoded.mp3': [0xFF, 0xFB, 0x90, 0x64, 0x00, 0x00],
      // Every real container under its own name.
      'a/t.ogg': _ascii('OggS....'),
      'a/t.opus': _ascii('OggS....'),
      'a/t.flac': _ascii('fLaC....'),
      'a/t.m4a': [0, 0, 0, 0x20, ..._ascii('ftypM4A ')],
      'a/t.wav': [..._ascii('RIFF'), 0x24, 0x08, 0, 0, ..._ascii('WAVEfmt ')],
    };
    cases.forEach((path, head) {
      expect(verifyDownload(path: path, size: 5000, head: head), isNull,
          reason: path);
    });
  });

  test('a known audio signature is accepted before any text test', () {
    // Every signature the app may meet, followed by printable text: only the
    // signature can keep the head from being read as a page or a message.
    final signatures = {
      'MP3 tag': _ascii('ID3'),
      'ADTS': [0xFF, 0xF1, 0x50, 0x80],
      'ADIF': _ascii('ADIF'),
      'APE tag': _ascii('APETAGEX'),
      "Monkey's Audio": _ascii('MAC '),
      'OGG': _ascii('OggS'),
      'FLAC': _ascii('fLaC'),
      'WAV': _ascii('RIFF'),
      'AIFF': _ascii('FORM'),
      'M4A/MP4': [0, 0, 0, 0x20, ..._ascii('ftypM4A ')],
      'WebM': [0x1A, 0x45, 0xDF, 0xA3],
      'WavPack': _ascii('wvpk'),
      'AU': _ascii('.snd'),
      'ASF/WMA': [
        0x30, 0x26, 0xB2, 0x75, 0x8E, 0x66, 0xCF, 0x11, //
        0xA6, 0xD9, 0x00, 0xAA, 0x00, 0x62, 0xCE, 0x6C,
      ],
      'DSF': _ascii('DSD '),
      'DFF': _ascii('FRM8'),
    };
    signatures.forEach((kind, signature) {
      final head = [...signature, ..._ascii('and all of this is printable')];
      for (final ext in ['mp3', 'aac', 'audio']) {
        expect(verifyDownload(path: 'a/t.$ext', size: 5000, head: head), isNull,
            reason: '$kind under .$ext');
      }
    });
  });

  test('random binary is kept, not read as text', () {
    // The measurement behind the fault: at 1774623e 106 of 200 random
    // 512-byte heads were refused as text, 10 or fewer at its parent. The seed
    // is fixed so every run judges the same heads.
    final random = Random(20261222);
    for (var n = 0; n < 200; n++) {
      final head = List<int>.generate(512, (_) => random.nextInt(256));
      expect(verifyDownload(path: 'a/t.audio', size: 5000, head: head), isNull,
          reason: 'random head $n starts ${head.take(4).toList()}');
    }
  });

  group('the end of a converted copy', () {
    // A real Ogg page: capture pattern, version, header type, granule position,
    // serial, sequence, CRC, the segment table and the payload it describes.
    List<int> page({
      required int type,
      int version = 0,
      List<int> payload = const [],
      int serial = 0,
      int sequence = 0,
    }) {
      List<int> uint32(int v) =>
          [v & 0xFF, (v >> 8) & 0xFF, (v >> 16) & 0xFF, (v >> 24) & 0xFF];
      final lacing = [
        ...List.filled(payload.length ~/ 255, 255),
        payload.length % 255,
      ];
      return [
        0x4F, 0x67, 0x67, 0x53, version, type, //
        ...List.filled(8, 0), // granule position
        ...uint32(serial), // serial number
        ...uint32(sequence), // page sequence number
        ...List.filled(4, 0), // CRC
        lacing.length, ...lacing, ...payload,
      ];
    }

    test('an Ogg stream is whole only when its last page says it is the end',
        () {
      expect(oggHasEnd(page(type: 0x04)), isTrue);
      expect(oggHasEnd([...page(type: 0x00), ...page(type: 0x04)]), isTrue);
      expect(oggHasEnd([...page(type: 0x04), ...page(type: 0x00)]), isFalse,
          reason: 'the last page is what says the stream ended');
      expect(oggHasEnd(page(type: 0x00)), isFalse,
          reason: 'the stream a server capped stops with no end page');
      expect(oggHasEnd(const []), isFalse);
      expect(oggHasEnd(_ascii('no page at all')), isFalse);
      // A page is accepted only when it ends exactly at the end of the file:
      // bytes that spell OggS inside a payload are not a page header.
      expect(
          oggHasEnd(page(type: 0x04, payload: [
            0x4F, 0x67, 0x67, 0x53, 0x00, 0, 0, 0, 0, 0, //
          ])),
          isTrue,
          reason: 'the real end page, with OggS in its payload');
      expect(
          oggHasEnd(page(type: 0x00, payload: [
            0x4F, 0x67, 0x67, 0x53, 0x04, 0, 0, 0, 0, 0, //
          ])),
          isFalse,
          reason: 'a payload that says OggS with the end flag is not a page');
      final end = page(type: 0x04);
      expect(oggHasEnd(end.sublist(0, end.length - 1)), isFalse,
          reason: 'a page cut in the middle is not a whole page');
      expect(oggHasEnd([...end, 0x00]), isFalse,
          reason: 'the page is not at the end of the file');
      expect(
          oggHasEnd([...page(type: 0x04), 0x4F, 0x67, 0x67, 0x53, 0x07, 0x04]),
          isFalse,
          reason: 'the bytes after it are not a page (version 7), and the '
              'last page no longer ends at the end of the file');
    });

    test(
        'the last page names the stream and the cut, so two cuts are told apart',
        () {
      expect(oggLastPageId(page(type: 0x00, serial: 7, sequence: 42)),
          (serial: 7, sequence: 42));
      expect(
          oggLastPageId([
            ...page(type: 0x00, serial: 7, sequence: 41),
            ...page(type: 0x00, serial: 7, sequence: 42),
          ]),
          (serial: 7, sequence: 42),
          reason: 'the last page is the answer');
      expect(oggLastPageId(page(type: 0x04)), (serial: 0, sequence: 0));
      expect(oggLastPageId(const []), isNull);
      expect(oggLastPageId(_ascii('no page at all')), isNull);
    });

    test('the least whole MP3 is 90 % of duration x bit rate', () {
      // 600 s x 192 kbit/s x 1000 / 8 = 14,400,000 bytes; 90 % is 12,960,000.
      expect(leastWholeMp3Bytes(durationSec: 600, bitRateKbps: 192), 12960000);
      expect(leastWholeMp3Bytes(durationSec: null, bitRateKbps: 192), isNull);
      expect(leastWholeMp3Bytes(durationSec: 600, bitRateKbps: null), isNull);
      expect(leastWholeMp3Bytes(durationSec: 0, bitRateKbps: 192), isNull);
      expect(leastWholeMp3Bytes(durationSec: 600, bitRateKbps: 0), isNull);
    });

    test('a frame says what the encoder really made', () {
      // MPEG-1 Layer III, no CRC, no padding, mono.
      List<int> frame({required int bitRate}) {
        const table = [
          0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, //
        ];
        return [0xFF, 0xFB, table.indexOf(bitRate) << 4, 0xC0];
      }

      expect(mp3FrameBitRateKbps(frame(bitRate: 192)), 192);
      expect(mp3FrameBitRateKbps(frame(bitRate: 96)), 96,
          reason: 'a lossy source is never made bigger than it was');
      // An ID3v2 tag in front is skipped by its own size (ten bytes and a
      // syncsafe number).
      expect(
          mp3FrameBitRateKbps([
            ..._ascii('ID3'), 4, 0, 0, 0, 0, 0, 0, //
            ...frame(bitRate: 96),
          ]),
          96);
      // The encoder's own Xing frame is not audio: the frame after it is.
      final xing = List<int>.filled(626, 0); // 192 kbit/s at 44,100 Hz
      xing.setRange(0, 4, frame(bitRate: 192));
      xing.setRange(21, 25, _ascii('Xing')); // 4 header + 17 side info, mono
      expect(mp3FrameBitRateKbps([...xing, ...frame(bitRate: 96)]), 96);
      // A Xing frame that counts its frames and bytes says the file's
      // average, which is what a VBR file needs.
      final counted = List<int>.filled(626, 0);
      counted.setRange(0, 4, frame(bitRate: 192));
      counted.setRange(21, 25, _ascii('Xing'));
      counted.setRange(25, 29, [0, 0, 0, 3]); // frames and bytes follow
      counted.setRange(29, 33, [0, 0, 0, 100]); // 100 frames
      counted.setRange(33, 37, [0, 1, 0x28, 0xC0]); // 76,000 bytes
      // 100 x 1,152 samples at 44,100 Hz = 2.612 s; 76,000 bytes there = 233 kbit/s.
      expect(mp3FrameBitRateKbps(counted), 233);
      expect(mp3FrameBitRateKbps(const []), isNull);
      expect(mp3FrameBitRateKbps(_ascii('no frame at all')), isNull);
      expect(mp3FrameBitRateKbps(_ascii('ID3')), isNull,
          reason: 'a tag with no frame behind it');
      // A tag longer than the frame needs is skipped by its own size: the
      // frame behind 1 KiB of padding is still read.
      final longTag = [
        ..._ascii('ID3'), 4, 0, 0, 0, 0, 8,
        0, // syncsafe 1,024: 1,034 bytes with the header
        ...List.filled(1024, 0),
        ...frame(bitRate: 160),
      ];
      expect(mp3FrameBitRateKbps(longTag), 160);
      expect(id3v2TagBytes(longTag), 1034);
      expect(id3v2TagBytes(_ascii('OggS')), isNull);
    });
  });
}
