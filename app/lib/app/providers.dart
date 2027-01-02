import 'dart:async';
import 'dart:convert';

import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart'
    show TargetPlatform, defaultTargetPlatform, kIsWeb;
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/clock.dart';
import '../core/cover_sizes.dart';
import '../core/network_validation.dart';
import '../data/auth/credential_store.dart';
import '../data/auth/local_server_discovery.dart';
import '../data/auth/server_setup_service.dart';
import '../data/db/app_database.dart';
import '../data/db/profile_in_use.dart';
import '../data/encore/encore_device.dart';
import '../data/repos/library_repository.dart';
import '../data/sync/server_identity.dart';
import '../data/sync/sync_scheduler.dart';
import '../domain/audio_quality.dart';
import '../features/settings/settings_controller.dart';
import 'session.dart';

// ----------------------------------------------------------------- roots
// These three are overridden in `bootstrap()` / tests.

final databaseProvider = Provider<AppDatabase>(
  (ref) => throw UnimplementedError('databaseProvider must be overridden'),
);

final credentialStoreProvider = Provider<CredentialStore>(
  (ref) =>
      throw UnimplementedError('credentialStoreProvider must be overridden'),
);

final clockProvider = Provider<Clock>((ref) => const SystemClock());

// ------------------------------------------------------- server / session

/// The configured server (the profile in use). `null` => onboarding.
///
/// The rule itself lives in `data/db/profile_in_use.dart`, shared with the
/// background pass: of the people who signed in on this device, the one chosen
/// last (signing in or switching stamps it); the first when none was ever
/// chosen.

/// Everybody who signed in on this device, in the order they did (a shared tablet, a family phone).
final profilesProvider = StreamProvider<List<ServerRow>>((ref) {
  final db = ref.watch(databaseProvider);
  return (db.select(db.servers)..orderBy([(s) => OrderingTerm.asc(s.id)]))
      .watch();
});

/// Makes [serverId]'s profile the one in use: everything that depends on the active server (the session, the library, the downloads, the
/// queue) follows by itself, and nothing of the profile that was in use is touched.
final switchProfileProvider = Provider<Future<void> Function(int)>((ref) {
  final db = ref.watch(databaseProvider);
  final clock = ref.watch(clockProvider);
  return (id) async {
    await (db.update(db.servers)..where((s) => s.id.equals(id))).write(
      ServersCompanion(lastUsedAtMs: Value(clock.now().millisecondsSinceEpoch)),
    );
  };
});

/// Reads the **local database only**, so the app shell can render before any
/// network or secure-storage call completes (R-03).
final activeServerProvider = StreamProvider<ServerRow?>((ref) {
  final db = ref.watch(databaseProvider);
  return profileInUse(db).watchSingleOrNull();
});

/// Id of the configured server. Emits only when it *changes*, so things that
/// are expensive to rebuild (the playback engine) are not recreated when the
/// server row is merely updated.
final activeServerIdProvider = StreamProvider<int?>((ref) {
  final db = ref.watch(databaseProvider);
  return profileInUse(db).watchSingleOrNull().map((s) => s?.id).distinct();
});

/// Same stream but only re-emitting when something the *network session*
/// depends on changes (address list, user).
final _sessionServerProvider = StreamProvider<ServerRow?>((ref) {
  final db = ref.watch(databaseProvider);
  return profileInUse(db).watchSingleOrNull().distinct((a, b) =>
      a?.id == b?.id &&
      a?.endpointsJson == b?.endpointsJson &&
      stableCapabilities(a) == stableCapabilities(b) &&
      a?.username == b?.username);
});

/// What the phone learns about a running session's server (its key, the addresses it names) is written to the row while the session runs,
/// and must not rebuild it: those two are left out of the comparison.
String? stableCapabilities(ServerRow? server) {
  if (server == null) return null;
  final all = Map<String, dynamic>.of(serverCapabilities(server))
    ..remove('serverId')
    ..remove('learnedAddresses');
  return jsonEncode(all);
}

/// Repository over the local library; available as soon as the server row is.
final libraryRepositoryProvider = Provider<LibraryRepository?>((ref) {
  final server = ref.watch(activeServerProvider).value;
  if (server == null) return null;
  return LibraryRepository(ref.watch(databaseProvider), server.id);
});

/// The network side. Built in the background; `null` when there is no server
/// or the password is missing (user must re-enter it).
final sessionProvider = FutureProvider<ServerSession?>((ref) async {
  final server = await ref.watch(_sessionServerProvider.future);
  if (server == null) return null;
  final tokenOnly = ref.watch(tokenOnlyProvider);
  final store = ref.watch(credentialStoreProvider);
  final String? password;
  if (tokenOnly) {
    // No password is kept: there is a session when there is a device key.
    final key = await store.readSecret(EncoreDevice.secretKey(server.id));
    password = key == null ? null : '';
  } else {
    final kept = await store.readPassword(server.id);
    password = kept == null || kept.isEmpty ? null : kept;
  }
  if (password == null) return null;

  final session = await ServerSession.create(
    db: ref.watch(databaseProvider),
    server: server,
    password: password,
    tokenOnly: tokenOnly,
    clock: ref.watch(clockProvider),
    credentialStore: ref.watch(credentialStoreProvider),
  );
  ref.onDispose(() => unawaited(session.dispose()));
  // In a browser the address takes longer to prove itself (the signature is checked in JavaScript), and what is asked before that is
  // lost: the picture ticket, the device sign-in, the saved playback.
  if (kIsWeb) await session.whenAddressKnown();
  return session;
});

/// The server's feature words (`GET info`) as the session learns them
/// (`playlist-edit`, `lyrics`, `jam`, `device-auth`...): what the app may offer.
/// Empty until the server has answered (or the words are remembered from the
/// last start). A provider or screen that decides ONCE, at build, by a word
/// watches this; one that asks at call time reads `session.serverFeatures`
/// directly (most do).
final serverFeaturesProvider = StreamProvider<Set<String>>((ref) {
  final session = ref.watch(sessionProvider).value;
  if (session == null) return Stream.value(const <String>{});
  return (() async* {
    yield session.serverFeatures;
    yield* session.featureChanges;
  })();
});

/// How a phone asks an address who it is, before it sends anything secret there (docs/11 ADR-R40). Tests replace it.
final serverIdentityProbeProvider =
    Provider<ServerIdentityProbe>((ref) => ServerIdentityProbe());

/// mDNS is used only to suggest an address on the current local network.
final localServerDiscoveryProvider =
    Provider<LocalServerDiscovery>((ref) => const LocalServerDiscovery());

final serverSetupServiceProvider = Provider<ServerSetupService>((ref) {
  return ServerSetupService(
    db: ref.watch(databaseProvider),
    credentials: ref.watch(credentialStoreProvider),
    clock: ref.watch(clockProvider),
    tokenOnly: ref.watch(tokenOnlyProvider),
  );
});

/// Whether this platform keeps only its device key, never the password (a browser, docs/36 section 2).
final tokenOnlyProvider = Provider<bool>((ref) => kIsWeb);

/// The tab's sign-ins (set by the browser's start-up); null where a sign-in does not end with a tab.
final tabSignInProvider = Provider<TabSignIn?>((ref) => null);

/// Counts the times this tab's sign-in was taken away, so the router looks again.
final tabSignInEpochProvider =
    NotifierProvider<TabSignInEpoch, int>(TabSignInEpoch.new);

class TabSignInEpoch extends Notifier<int> {
  @override
  int build() => 0;

  void changed() => state++;
}

/// Sync state for Settings / Library header. Never drives a banner.
final syncStatusProvider = StreamProvider<SyncStatus>((ref) async* {
  final session = await ref.watch(sessionProvider.future);
  if (session == null) {
    yield const SyncStatus();
    return;
  }
  yield session.scheduler.status;
  yield* session.scheduler.statusStream;
});

/// What a screen whose library is still empty may say (H-top-19). An account
/// that cannot be read, or that has no session (its password is gone), will
/// never load, so it is not "under way".
final libraryLoadProvider = Provider<LibraryLoad>((ref) {
  final account = ref.watch(activeServerProvider);
  final sync = ref.watch(syncStatusProvider);
  if (account.hasError || sync.hasError) return LibraryLoad.failed;
  final load = sync.value?.libraryLoad ?? LibraryLoad.underWay;
  if (load != LibraryLoad.underWay) return load;
  // The session's own view of the account first: just after sign-in the answer
  // "no session" from before the account existed must not count.
  if (ref.watch(_sessionServerProvider).value == null) return load;
  final session = ref.watch(sessionProvider);
  final none = !session.isLoading && session.hasValue && session.value == null;
  return none ? LibraryLoad.failed : load;
});

// ---------------------------------------------------------- connectivity

/// What kind of link the phone is on; drives streaming quality and the
/// Wi-Fi-only download rule.
enum NetworkKind { none, wifi, mobile }

/// What the platform's list of active links means for the app. A link is [NetworkKind.mobile] only when mobile data is the transport and no
/// Wi-Fi or Ethernet is up with it (a VPN over mobile data is still mobile data). Wi-Fi, Ethernet, a VPN over Wi-Fi and anything the app does
/// not know are "not mobile data" (P4-24, the advisor's ruling: a metered Wi-Fi hotspot is not told apart yet; that is later).
NetworkKind networkKindOf(List<ConnectivityResult> r) {
  if (r.isEmpty || r.every((e) => e == ConnectivityResult.none)) {
    return NetworkKind.none;
  }
  // A VPN (Tailscale) reports alongside its underlying transport.
  if (r.contains(ConnectivityResult.wifi) ||
      r.contains(ConnectivityResult.ethernet)) {
    return NetworkKind.wifi;
  }
  if (r.contains(ConnectivityResult.mobile)) return NetworkKind.mobile;
  return NetworkKind.wifi;
}

final networkKindProvider = StreamProvider<NetworkKind>((ref) async* {
  final connectivity = Connectivity();
  yield networkKindOf(await connectivity.checkConnectivity());
  yield* connectivity.onConnectivityChanged.map(networkKindOf).distinct();
});

/// Data saver is in force (P4-24): the switch is on AND the phone is on mobile data. The ONE rule: every place that saves data reads
/// [dataSaverInForceProvider] and nothing asks the network itself, so the places cannot disagree. Wi-Fi, Ethernet, no connection and a VPN
/// over Wi-Fi never make it true, and with the switch off nothing changes anywhere.
bool dataSaverInForce({required bool switchOn, required NetworkKind network}) =>
    switchOn && network == NetworkKind.mobile;

final dataSaverInForceProvider = Provider<bool>((ref) {
  final switchOn = ref.watch(settingsProvider.select((s) => s.dataSaver));
  // Before the first answer about the link it is not known to be mobile data.
  final network = ref.watch(networkKindProvider).value ?? NetworkKind.wifi;
  return dataSaverInForce(switchOn: switchOn, network: network);
});

/// Whether this platform can tell that the phone is on mobile data at all. Where it cannot (a browser, a desktop) the Data saver line is not
/// shown: a switch that can never do anything is not offered (P4-24, the advisor's ruling).
bool mobileDataReportable(TargetPlatform platform, {required bool isWeb}) =>
    !isWeb &&
    (platform == TargetPlatform.android || platform == TargetPlatform.iOS);

final mobileDataReportableProvider = Provider<bool>(
    (ref) => mobileDataReportable(defaultTargetPlatform, isWeb: kIsWeb));

/// The quality the next song is streamed at: the choice for this link, held to Data saver quality while that is in force. The person's own
/// choices in Settings are never changed by it.
final streamQualityProvider = Provider<AudioQuality>((ref) {
  final settings = ref.watch(settingsProvider);
  final network = ref.watch(networkKindProvider).value ?? NetworkKind.wifi;
  final choice = network == NetworkKind.mobile
      ? settings.streamQualityMobile
      : settings.streamQualityWifi;
  return ref.watch(dataSaverInForceProvider)
      ? choice.cappedForDataSaver()
      : choice;
});

/// The reader of Android's own "this network has internet" check (see [NetworkValidation]), a RAW fact: only the one state of reachability asks it,
/// at the moment it decides (`serverReachabilityProvider`). Replaced by a fake in tests.
final networkValidationProvider =
    Provider<NetworkValidation>((ref) => MethodChannelNetworkValidation());

// ------------------------------------------------------------- artwork

/// Resolves artwork requests to `(url, cacheKey)`.
///
/// The cache key never contains credentials (ADR-017). Before the session is
/// ready a placeholder URL is returned: a disk-cache hit (by key) still
/// renders instantly offline; a miss simply shows the fallback.
class CoverArtResolver {
  const CoverArtResolver({
    required this.serverId,
    this.session,
    this.budget = CoverBudget.full,
  });

  final int serverId;
  final ServerSession? session;

  /// How much of a cover this phone fetches right now: the small size only while Data saver is in force (P4-24).
  final CoverBudget budget;

  /// The size a widget of [px] device pixels fetches (two sizes only: [CoverSize]).
  static int bucket(int px) => CoverSize.forPixels(px);

  /// `ready` is false while the address is a placeholder (no session yet, or the cover ticket has not arrived): a picture already in the disk
  /// cache still shows, and the widget asks again when `ready` turns true, because the cache key does not change.
  ({Uri url, String cacheKey, bool ready}) resolve(String coverArtId, int px) {
    final size = budget.fetchSize(px);
    final real = coverArtId.startsWith('https://')
        ? outside(coverArtId, size: size)
        : session?.coverArtUrl(coverArtId, size: size);
    // Not an address anybody is asked: it only has to be well formed, and the cache is looked in by key.
    final url = real ??
        Uri(
          scheme: 'https',
          host: 'cover-cache.invalid',
          pathSegments: ['$serverId', coverArtId, '$size'],
        );
    return (
      url: url,
      cacheKey: CoverSize.key(serverId, coverArtId, size),
      ready: real != null,
    );
  }

  /// Where a picture that lives outside is loaded from: through the Encore server, which loads nothing from anywhere else (ADR-R38)
  /// and, for a big ask, fetches a video's sharp thumbnail. A plain music server has no such door, so the address is used as it is.
  /// `null` until an Encore ticket can write the address.
  Uri? outside(String url, {int? size}) {
    final current = session;
    if (current != null && current.encoreApi != null) {
      return current.covers.urlForOutside(url, size: size);
    }
    if (kIsWeb) return null;
    return Uri.parse(url);
  }

  /// The cache key of the *other* size of the cover [resolve] would fetch: what stands in for it when it is not cached.
  String alternateKey(String coverArtId, int px) => CoverSize.key(
      serverId, coverArtId, CoverSize.otherThan(budget.fetchSize(px)));
}

/// How many cover tickets this session has had: pictures asked for before the first one were placeholders, so everything that shows a picture
/// is rebuilt when one arrives (and when a new one replaces an old one).
final coverPassGenerationProvider = StreamProvider<int>((ref) async* {
  final covers = ref.watch(sessionProvider).value?.covers;
  if (covers == null) return;
  yield covers.generation;
  yield* covers.changes;
});

final coverArtResolverProvider = Provider<CoverArtResolver?>((ref) {
  final server = ref.watch(activeServerProvider).value;
  if (server == null) return null;
  final session = ref.watch(sessionProvider).value;
  ref.watch(coverPassGenerationProvider);
  // Data saver in force: every widget asks for the small picture, so a Home page of covers costs a fraction of the bytes (P4-24).
  final budget = ref.watch(dataSaverInForceProvider)
      ? CoverBudget.mobile
      : CoverBudget.full;
  return CoverArtResolver(
      serverId: server.id, session: session, budget: budget);
});
