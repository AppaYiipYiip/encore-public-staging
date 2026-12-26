import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../core/logger.dart';

/// The Jam whose faces the person pushed off the screen (P4-26), kept so that they stay out for that Jam, also after the app was closed.
/// Another Jam is not this one, so its faces show.
class JamFacesHidden extends Notifier<String?> {
  static const _key = 'jam.faces_hidden';
  bool _said = false;

  @override
  String? build() {
    unawaited(_load());
    return null;
  }

  Future<void> _load() async {
    try {
      final kept = (await SharedPreferences.getInstance()).getString(_key);
      if (ref.mounted && !_said) state = kept;
    } on Object catch (error) {
      Log.debug('jam', 'the hidden faces could not be read: $error');
    }
  }

  Future<void> set(String? jamId) async {
    _said = true;
    state = jamId;
    try {
      final prefs = await SharedPreferences.getInstance();
      jamId == null
          ? await prefs.remove(_key)
          : await prefs.setString(_key, jamId);
    } on Object catch (error) {
      Log.debug('jam', 'the hidden faces could not be kept: $error');
    }
  }
}

final jamFacesHiddenProvider =
    NotifierProvider<JamFacesHidden, String?>(JamFacesHidden.new);
