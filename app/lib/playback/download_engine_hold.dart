/// Whether a playlist copy is holding the Flutter engine (N-40).
///
/// A swipe calls [EncoreAudioHandler.onTaskRemoved]. With nothing playing that
/// stops the media service, and audio_service 0.18.19 then destroys the cached
/// engine (`disposeFlutterEngine`). Skipping that Dart `stop()` is not enough:
/// if nothing ever played, AudioService was never started, and the activity
/// unbind on swipe destroys it anyway. While a copy is held, AudioService is
/// started so that unbind cannot take the engine. The download manager lives
/// in that isolate. While this is true, the swipe must leave the media
/// service alone.
class DownloadEngineHold {
  DownloadEngineHold._();

  static bool held = false;
}
