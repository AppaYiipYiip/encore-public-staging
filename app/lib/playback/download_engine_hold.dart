/// Whether a playlist copy is holding the Flutter engine (N-40).
///
/// A swipe calls [EncoreAudioHandler.onTaskRemoved]. With nothing playing that
/// stops the media service, and audio_service 0.18.19 then destroys the cached
/// engine (`disposeFlutterEngine`). The download manager lives in that isolate,
/// so the copy would die even if the native keep-alive service stayed. While
/// this is true, the swipe must leave the media service alone.
class DownloadEngineHold {
  DownloadEngineHold._();

  static bool held = false;
}
