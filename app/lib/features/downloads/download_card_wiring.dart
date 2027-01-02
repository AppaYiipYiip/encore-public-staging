import 'dart:async';
import 'dart:convert';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../../app/app_in_front.dart';
import '../../app/notifications.dart';
import '../../app/providers.dart' show activeServerIdProvider, clockProvider;
import '../../core/logger.dart';
import '../../domain/download_card.dart';
import 'download_card_jobs.dart';
import 'download_card_presenter.dart';
import 'download_keep_alive_wiring.dart';
import 'download_providers.dart';

/// Where the card of the downloads goes: the phone's notifications. Tests replace it with a recorder.
final downloadCardSinkProvider = Provider<DownloadCardSink>(
  (ref) => ref.watch(localNotificationsProvider),
);

/// The least time between two posts of the card (the phone drops what comes faster).
final downloadCardPaceProvider =
    Provider<Duration>((ref) => const Duration(seconds: 1));

/// The one result card's contents, kept between runs (the card waits in the shade while the app is not running): a new result is
/// added to what the shown card names instead of replacing it.
class PreferencesResultCardStore implements ResultCardStore {
  static const _key = 'encore.downloadCard.results';
  static const _toldKey = 'encore.downloadCard.told';
  static const _followedKey = 'encore.downloadCard.followedImports';

  @override
  Future<List<String>> readFollowed() async {
    try {
      return (await _prefs).getStringList(_followedKey) ?? const [];
    } on Object catch (error) {
      Log.debug('notify', 'the imports followed were not remembered: $error');
      return const [];
    }
  }

  @override
  Future<void> writeFollowed(List<String> followed) async {
    try {
      await (await _prefs).setStringList(_followedKey, followed);
    } on Object catch (error) {
      Log.debug('notify', 'the imports followed were not remembered: $error');
    }
  }

  @override
  Future<Map<String, String>> readTold() async {
    try {
      final data = jsonDecode((await _prefs).getString(_toldKey) ?? '{}');
      return {
        if (data is Map)
          for (final e in data.entries)
            if (e.value is String) '${e.key}': e.value as String,
      };
    } on Object catch (error) {
      Log.debug('notify', 'what was told was not remembered: $error');
      return {};
    }
  }

  @override
  Future<void> writeTold(Map<String, String> told) async {
    try {
      await (await _prefs).setString(_toldKey, jsonEncode(told));
    } on Object catch (error) {
      Log.debug('notify', 'what was told was not remembered: $error');
    }
  }

  Future<SharedPreferences> get _prefs => SharedPreferences.getInstance();

  @override
  Future<Map<String, CardResult>> read() async {
    try {
      final raw = (await _prefs).getString(_key);
      if (raw == null || raw.isEmpty) return {};
      final data = jsonDecode(raw);
      if (data is! Map) return {};
      return {
        for (final entry in data.entries)
          if (entry.key is String && entry.value is Map)
            entry.key as String: cardResultFromJson(
                (entry.value as Map).cast<String, Object?>()),
      };
    } on Object catch (error) {
      Log.debug('notify', 'the download card was not remembered: $error');
      return {};
    }
  }

  @override
  Future<void> write(Map<String, CardResult> results) async {
    try {
      await (await _prefs).setString(
          _key,
          jsonEncode({
            for (final e in results.entries) e.key: cardResultToJson(e.value)
          }));
    } on Object catch (error) {
      Log.debug('notify', 'the download card was not remembered: $error');
    }
  }

  @override
  Future<void> clear() async {
    try {
      await (await _prefs).remove(_key);
    } on Object catch (error) {
      Log.debug('notify', 'the download card was not forgotten: $error');
    }
  }
}

final resultCardStoreProvider =
    Provider<ResultCardStore>((ref) => PreferencesResultCardStore());

/// Feeds the one card of the downloads (docs/design S-95, P2-29): every change of the jobs, and every time the person leaves the app or comes back,
/// is a new look for the presenter, which decides what to post. Watched once by the app widget, like the download manager it reports on.
final downloadCardProvider = Provider<void>((ref) {
  final presenter = DownloadCardPresenter(
    sink: ref.watch(downloadCardSinkProvider),
    now: () => ref.read(clockProvider).now(),
    memory: ref.watch(resultCardStoreProvider),
    minGap: ref.watch(downloadCardPaceProvider),
  );
  var disposed = false;
  ref.onDispose(() {
    disposed = true;
    presenter.dispose();
  });

  void lookNow() {
    final account = ref.read(activeServerIdProvider).value;
    final entries = ref.read(downloadGroupEntriesProvider);
    unawaited(presenter.update(
      jobs: ref.read(downloadCardJobsProvider),
      foreground: ref.read(appInFrontProvider),
      keepAlive: ref.read(downloadKeepAliveHeldProvider),
      // Only a list that is not being read again is the account's own (after a switch it holds the other one's for a moment).
      pinned: account != null && entries.hasValue && !entries.isLoading
          ? {for (final t in ref.read(cardTargetsProvider)) t.key}
          : null,
      account: account?.toString() ?? '',
    ));
  }

  // Never in the middle of an update of the providers (reading one there rebuilds it a second time in the same frame, which Riverpod
  // refuses): one look after it, whatever number of them changed.
  var waiting = false;
  void look() {
    if (waiting) return;
    waiting = true;
    scheduleMicrotask(() {
      waiting = false;
      if (!disposed) lookNow();
    });
  }

  ref.listen(activeServerIdProvider, (_, __) => look());
  ref.listen(downloadCardJobsProvider, (_, __) => look());
  ref.listen(appInFrontProvider, (_, __) => look());
  ref.listen(downloadKeepAliveHeldProvider, (_, __) => look());
  ref.listen(cardTargetsProvider, (_, __) => look());
  ref.listen(downloadGroupEntriesProvider, (_, __) => look());
  look();
});
