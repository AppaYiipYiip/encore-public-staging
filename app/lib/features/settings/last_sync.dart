import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../app/app_in_front.dart';
import '../../app/providers.dart';
import '../../data/sync/sync_state_store.dart';

/// When a sync of the library last got through, as the database remembers it (N-17): `SyncStatus.lastSuccessAt` is only what this run of the app
/// did, so a phone that was started again said "Not yet". The background job writes the same row, over its own connection, which no watch here
/// hears of: it is read again when this run's sync moves and when the app comes back to the front.
final lastSyncAtProvider = FutureProvider.autoDispose<DateTime?>((ref) async {
  ref.watch(appInFrontProvider);
  ref.watch(syncStatusProvider.select((s) => s.value?.isSyncing));
  ref.watch(syncStatusProvider.select((s) => s.value?.lastSuccessAt));
  final server = ref.watch(activeServerProvider).value;
  if (server == null) return null;
  final ms = await SyncStateStore(ref.watch(databaseProvider), server.id)
      .getInt(SyncStateStore.lastRunAtMs);
  return ms == null ? null : DateTime.fromMillisecondsSinceEpoch(ms);
});
