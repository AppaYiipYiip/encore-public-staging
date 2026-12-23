import 'package:encore/domain/audio_quality.dart';
import 'package:flutter_test/flutter_test.dart';

/// The ONE decision a download reads for its address, its file's name and the check after it (AudioQuality.targetFor).
void main() {
  test('Original is always the song\'s own file, whatever it is', () {
    for (final suffix in [null, '', 'flac', 'mp3', 'wav']) {
      final target = AudioQuality.original
          .targetFor(sourceSuffix: suffix, sourceBitRate: 900);
      expect(target.original, isTrue, reason: '$suffix');
      expect(
          target.extension, suffix == null || suffix.isEmpty ? 'audio' : suffix,
          reason: '$suffix');
    }
  });

  test('a lossy source at or under the cap is kept as it is below Compatible',
      () {
    for (final suffix in ['mp3', 'opus', 'ogg', 'aac', 'm4a']) {
      for (final quality in [
        AudioQuality.high,
        AudioQuality.normal,
        AudioQuality.dataSaver,
      ]) {
        final target = quality.targetFor(
            sourceSuffix: suffix, sourceBitRate: quality.bitRate);
        expect(target.original, isTrue, reason: '$suffix at ${quality.id}');
        expect(target.extension, suffix, reason: '$suffix at ${quality.id}');
      }
    }
  });

  test('High keeps a 128 kbps MP3 and M4A as they are', () {
    for (final suffix in ['mp3', 'm4a']) {
      final target =
          AudioQuality.high.targetFor(sourceSuffix: suffix, sourceBitRate: 128);
      expect(target.original, isTrue, reason: suffix);
      expect(target.extension, suffix, reason: suffix);
    }
  });

  test('Compatible is MP3: a 128 kbps Opus or M4A is converted', () {
    for (final suffix in ['opus', 'm4a']) {
      final target = AudioQuality.compatible
          .targetFor(sourceSuffix: suffix, sourceBitRate: 128);
      expect(target.original, isFalse, reason: suffix);
      expect(target.extension, 'mp3', reason: suffix);
    }
  });

  test('Compatible keeps only a small MP3, and always writes MP3', () {
    final kept = AudioQuality.compatible
        .targetFor(sourceSuffix: 'mp3', sourceBitRate: 192);
    expect(kept.original, isTrue);
    expect(kept.extension, 'mp3');
    // An MP3 over the cap, or of unknown rate, is made again at 192.
    for (final rate in [null, 320]) {
      final target = AudioQuality.compatible
          .targetFor(sourceSuffix: 'mp3', sourceBitRate: rate);
      expect(target.original, isFalse, reason: '$rate');
      expect(target.extension, 'mp3', reason: '$rate');
    }
    for (final suffix in [
      null,
      '',
      'flac',
      'opus',
      'ogg',
      'aac',
      'm4a',
      'wav',
    ]) {
      for (final rate in [null, 48, 128, 192, 320]) {
        final target = AudioQuality.compatible
            .targetFor(sourceSuffix: suffix, sourceBitRate: rate);
        expect(target.original, isFalse, reason: '$suffix at $rate');
        expect(target.extension, 'mp3', reason: '$suffix at $rate');
      }
    }
  });

  test('a lossy source over the cap is transcoded to the level\'s codec', () {
    final target =
        AudioQuality.high.targetFor(sourceSuffix: 'mp3', sourceBitRate: 320);
    expect(target.original, isFalse);
    expect(target.extension, 'opus');
  });

  test('a lossless source is transcoded at every capped level', () {
    for (final quality in [
      AudioQuality.high,
      AudioQuality.normal,
      AudioQuality.dataSaver,
      AudioQuality.compatible,
    ]) {
      final target = quality.targetFor(sourceSuffix: 'flac', sourceBitRate: 64);
      expect(target.original, isFalse, reason: quality.id);
      expect(target.extension, quality.format, reason: quality.id);
    }
  });

  test('an unknown bit rate is never taken for a small source', () {
    final target = AudioQuality.high.targetFor(sourceSuffix: 'mp3');
    expect(target.original, isFalse);
    expect(target.extension, 'opus');
  });

  test('an unknown suffix is not taken for lossy', () {
    final target =
        AudioQuality.high.targetFor(sourceSuffix: null, sourceBitRate: 64);
    expect(target.original, isFalse);
  });
}
