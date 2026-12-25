import 'package:flutter/material.dart';

import '../../data/repos/downloads_repository.dart' show SongDownload;
import '../../design/tokens.dart';

/// The words for a song's download, for a screen reader and for the places with room for a line.
String songDownloadWords(SongDownload state) => switch (state) {
      SongDownload.waiting => 'Waiting to download',
      SongDownload.downloading => 'Downloading',
      SongDownload.failed => 'Download failed',
    };

/// The small sign in front of a song's artist while its download is not finished (the green arrow takes its place when it is). Only a running
/// download moves: a long playlist can have hundreds of songs waiting.
class SongDownloadMark extends StatelessWidget {
  const SongDownloadMark(this.state, {super.key});

  final SongDownload state;

  @override
  Widget build(BuildContext context) {
    final c = context.colors;
    return switch (state) {
      SongDownload.waiting =>
        Icon(Icons.schedule_rounded, size: 14, color: c.onBgMuted),
      SongDownload.downloading => SizedBox.square(
          dimension: 12,
          child: CircularProgressIndicator(strokeWidth: 2, color: c.accent),
        ),
      SongDownload.failed =>
        Icon(Icons.error_outline_rounded, size: 14, color: c.warning),
    };
  }
}
