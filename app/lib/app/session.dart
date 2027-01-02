import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:drift/drift.dart';
import 'package:flutter/foundation.dart' show ValueNotifier, kIsWeb;

import '../core/clock.dart';
import '../core/logger.dart';
import '../core/network_policy.dart';
import '../core/result.dart';
import '../core/server_name.dart';
import '../core/server_url.dart';
import '../data/api/opensubsonic/opensubsonic_client.dart';
import '../data/auth/credential_store.dart';
import '../data/db/app_database.dart';
import '../data/db/server_capabilities.dart';
import '../data/encore/encore_api.dart';
import '../data/encore/encore_device.dart';
import '../data/encore/encore_live.dart';
import '../data/encore/encore_models.dart';
import '../data/encore/encore_mutations.dart';
import '../data/encore/encore_sync.dart';
import '../data/encore/encore_upgrade.dart';
import '../data/encore/platform_live_socket.dart'
    if (dart.library.js_interop) '../data/encore/platform_live_socket_web.dart';
import '../data/encore/signed_addresses.dart';
import '../data/navidrome/play_history_client.dart';
import '../data/repos/library_repository.dart';
import '../data/sync/endpoint_resolver.dart';
import '../data/sync/outbox.dart';
import '../data/sync/playlist_mutations.dart';
import '../data/sync/server_identity.dart';
import '../data/sync/sync_engine.dart';
import '../data/sync/sync_scheduler.dart';
import '../data/sync/sync_state_store.dart';
import '../domain/server_reachability.dart' show ServerFinding;

export '../data/db/server_capabilities.dart' show serverCapabilities;

/// Where the move onto an Encore server stands (shown on Home while it runs, and when it could not finish).
class UpgradeStatus {
  const UpgradeStatus.idle()
      : running = false,
        step = null,
        failure = null;
  const UpgradeStatus.running(String this.step)
      : running = true,
        failure = null;
  const UpgradeStatus.failed(String this.failure)
      : running = false,
        step = null;

  final bool running;

  /// What is being done now ("Matching your songs").
  final String? step;

  /// Why it could not finish, in words for the person; it is tried again.
  final String? failure;
}

/// The addresses the server told this phone about (`GET /encore/api/v1/server`), kept with what the phone learned about the server.
List<ServerEndpoint> learnedAddresses(ServerRow server) {
  final list = serverCapabilities(server)['learnedAddresses'];
  if (list is! List) return const [];
  return [
    for (final e in list)
      if (e is Map && e['url'] is String)
        ServerEndpoint.fromJson(e.cast<String, dynamic>()),
  ];
}

/// Why the live channel is wanted while the app is not in front. Each reason holds it on its own: letting one go keeps the others'.
enum LineNeed {
  /// This phone is in a Jam: what the others press reaches it only over the channel (B-156).
  jam,

  /// This phone is sounding: it must hear at once that another device has taken the music (P2-09 rule 8a, B-175).
  sound,
}

/// Everything that talks to one server, assembled once and shared.
///
/// The UI never *waits* for a session: catalogue screens read the local
/// database through [LibraryRepository] (ADR-003). The session adds the
/// network side (sync, media URLs) in the background.
///
/// A session runs in one of two modes. On a plain music server the music server is everything (stars, playlists, a dump of its songs). On
/// an Encore server ([encoreApi] is not null) the person's library lives in the Encore server and songs are references, with the music server kept
/// for what it does well: the browse index of albums and artists, covers, and the audio of kept files. A phone that knew a server as a
/// plain one is moved over by [EncoreUpgrade] the first time that server turns out to be an Encore server.
class ServerSession {
  ServerSession._({
    required this.server,
    required this.endpoints,
    required this.client,
    required this.sync,
    required this.scheduler,
    required this.library,
    required this.outbox,
    required this.mutations,
    required this.playlists,
    required this.credentials,
    required this.playHistory,
    required this.encore,
    required bool encoreMode,
    required this.streams,
    required this.covers,
    required this.live,
    this.device,
    required EncoreUpgrade upgradeRunner,
    required AppDatabase db,
    required Dio Function() probeDio,
    required String? Function() knownKey,
    required Future<void> Function() refreshAddresses,
    required Set<String> features,
    required this.deviceEnded,
  })  : _encoreMode = encoreMode,
        _db = db,
        _upgradeRunner = upgradeRunner,
        _probeDio = probeDio,
        _knownKey = knownKey,
        _refreshAddresses = refreshAddresses,
        _features = features;

  /// Builds the network side for [server]. Cheap and non-blocking apart from
  /// one database read; no request is made until [start].
  static Future<ServerSession> create({
    required AppDatabase db,
    required ServerRow server,
    required String password,
    Dio? dio,
    Clock clock = const SystemClock(),

    /// Where the device sign-in is kept; without it (the background job, tests) there is no live channel.
    CredentialStore? credentialStore,
    String? appVersion,

    /// A browser (docs/36 section 2): the session is made of the device key alone ([password] is empty and never sent).
    bool tokenOnly = false,

    /// Whether an address must prove it is this server before anything is sent to it (docs/11 ADR-R40). On in the app; the tests that
    /// are not about it switch it off.
    bool verifyAddresses = true,

    /// How an address is asked who it is (tests replace it).
    ServerIdentityProbe? identityProbe,

    /// How the live channel is opened (tests replace it).
    LiveSocketOpener? liveOpener,
  }) async {
    final candidates = [
      for (final e in jsonDecode(server.endpointsJson) as List)
        ServerEndpoint.fromJson((e as Map).cast<String, dynamic>()),
    ];
    // Addresses the server told this phone about earlier (docs/11 ADR-R40): kept beside the person's own, never in their list. Like any
    // other, they are only used once they have proved who they are.
    for (final e in learnedAddresses(server)) {
      if (!candidates.any((c) => c.url == e.url)) candidates.add(e);
    }
    // In a browser there is one address, the page's own: its policy lets nothing else be asked (ADR-R38).
    if (kIsWeb) {
      final origin = canonicalBaseUrl(Uri.parse(Uri.base.origin));
      candidates
        ..clear()
        ..add(ServerEndpoint(label: 'Server', url: origin));
    }
    final credentials =
        SubsonicCredentials(username: server.username, password: password);
    final http = dio ?? _buildDio();

    late final EndpointResolver endpoints;
    http.interceptors.add(InterceptorsWrapper(
      onResponse: (response, handler) {
        endpoints.reportSuccess();
        handler.next(response);
      },
      onError: (error, handler) {
        if (error.type == DioExceptionType.connectionError ||
            error.type.name.toLowerCase().contains('timeout')) {
          endpoints.reportFailure();
        }
        handler.next(error);
      },
    ));

    // The key this phone has pinned for the server, if it has learned one. A row from before keys has none: the first time its server
    // proves a key it is pinned (trust on first use), and from then on only that server is accepted.
    var pinned = serverCapabilities(server)['serverId'] as String?;
    final identity = identityProbe ??
        ServerIdentityProbe(dioFactory: () {
          // A client of its own (no interceptors: asking who it is must not count as a request that worked), with the same adapter in tests.
          final probe = _buildDio(connect: const Duration(seconds: 3));
          if (dio != null) probe.httpClientAdapter = dio.httpClientAdapter;
          return probe;
        });

    // The addresses whose last answer was the key of another server (docs/31 CN-11, O-6): the strip names one when none proves itself.
    final answeredWrong = <Uri>{};
    // The addresses whose last answer was a refused certificate, and why (D6): the strip says the certificate, not a wrong address.
    final certificates = <Uri, CertificateProblem>{};
    endpoints = EndpointResolver(
      candidates: candidates,
      requireVerified: verifyAddresses,
      anotherServers: () => answeredWrong,
      certificateServers: () => certificates,
      probe: (base) async {
        if (verifyAddresses) {
          // Nothing secret is sent: a public question with a fresh challenge. Only an address that proves it is the server is ever used.
          final proof = await identity.check(base, expectedId: pinned);
          final certificate = certificateProblemOf(proof.certificate);
          if (certificate == null) {
            certificates.remove(base);
          } else {
            certificates[base] = certificate;
          }
          if (proof.verdict == EndpointVerdict.wrongKey) {
            answeredWrong.add(base);
          } else {
            answeredWrong.remove(base);
          }
          final learned = proof.serverId;
          if (proof.verdict == EndpointVerdict.verified &&
              learned != null &&
              pinned == null) {
            pinned = learned;
            unawaited(_pinServerId(db, server.id, learned));
          }
          return proof.usable;
        }
        final probeClient = OpenSubsonicClient(
          dio: _buildDio(connect: const Duration(seconds: 3)),
          baseUrl: () => base,
          credentials: credentials,
        );
        final result = await probeClient.ping();
        // Reachable but rejecting credentials still means "this is the
        // server": the endpoint is right, the user needs to re-enter them.
        return result.isOk || result.failureOrNull is AuthFailure;
      },
    );

    // Filled in below, once there is a device sign-in to read and someone to tell.
    EncoreDevice? device;
    void Function() keyRefused = () {};
    final client = tokenOnly
        ? OpenSubsonicClient.asDevice(
            dio: http,
            baseUrl: () => endpoints.currentUrl,
            deviceKey: () async => device?.savedToken(),
            onRefused: () => keyRefused(),
          )
        : OpenSubsonicClient(
            dio: http,
            baseUrl: () => endpoints.currentUrl,
            credentials: credentials,
          );
    final playHistory = PlayHistoryClient(
      dio: http,
      baseUrl: () => endpoints.currentUrl,
      credentials: credentials,
    );
    // The Encore server's own API, on the same address as the music server's (one door).
    final encore = EncoreApi(
      dio: http,
      baseUrl: () => endpoints.currentUrl,
      auth: client.authQuery,
    );
    final encoreMode = serverCapabilities(server)['encore'] == true;

    // Asks the server for the addresses it has and keeps the new ones (a signed-in phone is told, so nobody types them).
    Future<void> refreshAddresses() async {
      if (!encoreMode) return;
      final told = (await encore.server()).valueOrNull;
      if (told == null) return;
      if (pinned != null && told.serverId != null && told.serverId != pinned) {
        Log.warn('identity',
            'the server named a key other than the one this phone knows: its address list is ignored');
        return;
      }
      final found = <ServerEndpoint>[];
      // (A browser keeps to the page's own address; the server's name below is still remembered.)
      for (final a in told.addresses.where((_) => !kIsWeb)) {
        final url = canonicalBaseUrl(a.url);
        if (cleartextProblem(url) != null) continue;
        found.add(ServerEndpoint(
          label: switch (a.kind) {
            'home' => 'Home',
            'away' => 'Away',
            _ => 'Server',
          },
          url: url,
        ));
      }
      if (found.isNotEmpty) endpoints.addCandidates(found);
      // The name too (F-16): a server renamed on its admin pages is named right here next time.
      await _rememberAddresses(db, server.id, found, name: told.name);
    }

    // The server's feature words (`GET info`), read by start(): `device-auth` is what lets an ordinary call go as this device.
    // The words the last session learned are kept first: a start with no line must not hide what the server can do (the
    // playlist description, lyrics, Jam) - a server does not lose an ability while the phone cannot reach it. A word
    // the server no longer lists is dropped by the first answer that arrives.
    final features = <String>{};
    try {
      final remembered = await SyncStateStore(db, server.id)
          .get(SyncStateStore.serverFeatures);
      if (remembered != null) {
        features.addAll((jsonDecode(remembered) as List).whereType<String>());
      }
    } on Object catch (error) {
      Log.warn(
          'session', 'could not read the feature words of the server', error);
    }

    // The live channel: the server tells this phone when something changed, so another phone's edit shows within a second or two.
    EncoreLive? live;
    // A device the server ended (revoked, or its person locked) is never replaced by the app itself: one prompt to sign in again.
    final ended = ValueNotifier<int>(0);
    var endedTold = false;
    void noteEnded() {
      if (endedTold) return;
      endedTold = true;
      ended.value++;
      unawaited(live?.stop());
    }

    keyRefused = noteEnded;
    if (encoreMode && credentialStore != null) {
      final phone = EncoreDevice(
        api: encore,
        store: credentialStore,
        serverId: server.id,
        username: server.username,
        password: password,
        appVersion: appVersion,
        tokenOnly: tokenOnly,
      );
      device = phone;
      encore
        ..deviceOnly = tokenOnly
        // A browser makes no call with a login, also before the server's words are read.
        ..deviceAuth = (() => tokenOnly || features.contains('device-auth'))
        ..deviceToken = phone.token
        ..savedDeviceToken = phone.savedToken
        ..deviceRefused = ((token) => phone.forget(refused: token))
        ..deviceRevoked = (() async => noteEnded());
      live = EncoreLive(
        open: liveOpener ?? openLiveSocket,
        baseUrl: () => endpoints.currentUrl,
        deviceToken: phone.token,
        tokenRefused: (reason, token) async {
          if (reason == 'device-revoked' || tokenOnly) {
            noteEnded();
            return;
          }
          // Unknown (a restored server), expired, or no reason (an older server): as the app always did, drop it and sign in again.
          await phone.forget(refused: token);
        },
      );
      await phone.restore();
    }
    final outbox = OutboxProcessor(
      db: db,
      client: client,
      serverId: server.id,
      clock: clock,
      encore: encoreMode ? encore : null,
    );
    final engine = SyncEngine(
      db: db,
      client: client,
      serverId: server.id,
      clock: clock,
      outbox: outbox,
      encore: encoreMode
          ? EncoreSync(
              db: db,
              api: encore,
              serverId: server.id,
              ownerName: server.username,
              clock: clock,
            )
          : null,
    );
    final mutations = MutationService(
      db: db,
      serverId: server.id,
      clock: clock,
      onQueued: () => unawaited(outbox.flush()),
    );
    final PlaylistEditor playlists = encoreMode
        ? EncorePlaylistEditor(
            db: db,
            serverId: server.id,
            clock: clock,
            ownerName: server.username,
            onQueued: () => unawaited(outbox.flush()),
          )
        : PlaylistMutations(
            db: db,
            serverId: server.id,
            clock: clock,
            ownerName: server.username,
            onQueued: () => unawaited(outbox.flush()),
          );
    final lastFull = await SyncStateStore(db, server.id)
        .getInt(SyncStateStore.lastFullSyncAtMs);
    final scheduler = SyncScheduler(
      engine: engine,
      endpoints: endpoints,
      clock: clock,
      initialSyncDone: lastFull != null,
      // The open app checks for edits made on other devices every few seconds.
      liveProbe: true,
    );
    final upgrade = EncoreUpgrade(
      db: db,
      api: encore,
      serverId: server.id,
      ownerName: server.username,
      clock: clock,
      pendingEdits: () async {
        await outbox.flush();
        // Edits that are parked as failed would never be sent: only the waiting ones hold the move back.
        final count = db.outbox.id.count();
        final query = db.selectOnly(db.outbox)
          ..addColumns([count])
          ..where(db.outbox.serverId.equals(server.id) &
              db.outbox.status.equals('pending'));
        return (await query.getSingle()).read(count) ?? 0;
      },
    );

    // A browser's profile is made an Encore one as it signs in; one that is not (made by an older build) signs in again.
    if (tokenOnly && !encoreMode) noteEnded();

    return ServerSession._(
      server: server,
      endpoints: endpoints,
      client: client,
      sync: engine,
      scheduler: scheduler,
      library: LibraryRepository(db, server.id),
      outbox: outbox,
      mutations: mutations,
      playlists: playlists,
      credentials: credentials,
      playHistory: playHistory,
      encore: encore,
      encoreMode: encoreMode,
      streams: StreamAddresses(fetch: encore.streamAddress),
      covers: CoverPassHolder(
        fetch: encore.coverPass,
        baseUrl: () => endpoints.currentUrl,
      ),
      live: live,
      device: device,
      upgradeRunner: upgrade,
      db: db,
      // A short look: a server that is not there must not hold the start of syncing back.
      probeDio: () => dio ?? _buildDio(connect: const Duration(seconds: 3)),
      knownKey: () => pinned,
      refreshAddresses: refreshAddresses,
      features: features,
      deviceEnded: ended,
    );
  }

  /// Remembers the key a server proved, with what else the phone has learned about it (`capabilitiesJson`).
  /// Keeps the addresses the server named (new ones only), beside what else the phone has learned about it, and its name when the
  /// server reports a different one (F-16).
  static Future<void> _rememberAddresses(
      AppDatabase db, int serverId, List<ServerEndpoint> found,
      {String? name}) async {
    try {
      final row = await (db.select(db.servers)
            ..where((s) => s.id.equals(serverId)))
          .getSingleOrNull();
      if (row == null) return;
      final have = learnedAddresses(row);
      final fresh = [
        for (final e in found)
          if (!have.any((h) => h.url == e.url)) e,
      ];
      // The server's own name, made safe (F-16): a Host who renames it is followed. The phone has no way to
      // name a server; if one is added, it must mark the name as the person's and this must then leave it alone.
      final toldName = cleanServerName(name);
      final rename = toldName != null && toldName != row.name;
      if (fresh.isEmpty && !rename) return;
      await (db.update(db.servers)..where((s) => s.id.equals(serverId))).write(
        ServersCompanion(
          name: rename ? Value(toldName) : const Value.absent(),
          capabilitiesJson: fresh.isEmpty
              ? const Value.absent()
              : Value(jsonEncode({
                  ...serverCapabilities(row),
                  'learnedAddresses': [
                    for (final e in [...have, ...fresh]) e.toJson()
                  ],
                })),
        ),
      );
    } on Object catch (error) {
      Log.warn(
          'identity', 'could not remember the addresses of the server', error);
    }
  }

  static Future<void> _pinServerId(
      AppDatabase db, int serverId, String id) async {
    try {
      final row = await (db.select(db.servers)
            ..where((s) => s.id.equals(serverId)))
          .getSingleOrNull();
      if (row == null) return;
      final known = serverCapabilities(row);
      if (known['serverId'] == id) return;
      await (db.update(db.servers)..where((s) => s.id.equals(serverId))).write(
        ServersCompanion(
            capabilitiesJson: Value(jsonEncode({...known, 'serverId': id}))),
      );
    } on Object catch (error) {
      Log.warn('identity', 'could not remember the key of the server', error);
    }
  }

  static Dio _buildDio({Duration connect = const Duration(seconds: 6)}) => Dio(
        BaseOptions(
          connectTimeout: connect,
          receiveTimeout: const Duration(seconds: 30),
          sendTimeout: const Duration(seconds: 30),
          headers: const {'User-Agent': 'Encore/0.1'},
        ),
      );

  final ServerRow server;
  final EndpointResolver endpoints;
  final OpenSubsonicClient client;
  final SyncEngine sync;
  final SyncScheduler scheduler;
  final LibraryRepository library;
  final OutboxProcessor outbox;
  final SubsonicCredentials credentials;

  /// This person's own play history on the server (Year in Music).
  final PlayHistoryClient playHistory;

  /// Local-first writes (like, rating, scrobble) - UI calls these.
  final MutationService mutations;

  /// Local-first playlist editing (create, add, remove, rename, delete).
  final PlaylistEditor playlists;

  /// The Encore server's API (always built, so that the first look can ask whether this server has one). **Code that talks to the Encore server
  /// as a server of this phone reads [encoreApi], not this.**
  final EncoreApi encore;

  /// This server is an Encore server and this phone has been moved over to it.
  final bool _encoreMode;

  /// The Encore server's API when this phone has been moved onto an Encore server, else `null` (P1-17, AUDIT B-17): the ONE way for code outside the
  /// session to ask "is this an Encore server" and to talk to it. The mode itself is private: what the screens say and offer by kind reads
  /// `serverKindProvider`, which is made of this.
  EncoreApi? get encoreApi => _encoreMode ? encore : null;

  /// The signed address of every song, kept until it nearly ends (used on an Encore server: no login of the music server on a song's address).
  final StreamAddresses streams;

  /// The one ticket that opens every picture (used on an Encore server).
  final CoverPassHolder covers;

  /// Signing out of this phone (docs/32 DV-2): the server ends this phone's device, so its token stops working and the person's device list is
  /// right; best effort (offline is fine, the person can end it from another device). Then the saved sign-in is deleted.
  Future<void> endDevice() async {
    await live?.stop();
    await device?.signOut();
  }

  /// The server's live channel (Encore mode, foreground session only); `null` otherwise.
  final EncoreLive? live;

  /// This phone's sign-in on an Encore server as a device (Encore mode with a credential store); `null` otherwise.
  final EncoreDevice? device;

  /// The feature words the server listed when it was last asked (`GET info`), e.g. `device-auth`: what the app may use.
  /// Shared by reference with the API's own "may this call go as the device" question, so an answer reaches both.
  final Set<String> _features;

  /// The feature words as they change. A screen or provider that decides ONCE, at build, by a word listens here; one that
  /// asks at call time reads [serverFeatures] directly.
  Stream<Set<String>> get featureChanges => _featureChanges.stream;
  final StreamController<Set<String>> _featureChanges =
      StreamController.broadcast();

  /// The ask that is running, so that a start, a won address and a server answering again share one request.
  Future<void>? _learningFeatures;

  /// The feature words the server listed when it was last asked (`GET info`), e.g. `device-auth`: what the app may use.
  /// Empty only when the server has never answered on this phone.
  Set<String> get serverFeatures => Set.unmodifiable(_features);

  /// Asks the server what it offers (`GET info`) and keeps the answer: in [serverFeatures], and in the phone's own store
  /// for a start with no line.
  ///
  /// The first ask can be lost to a line that is not up yet (the same race as F-B03, where the extension list was gone for
  /// the whole session): the address must have proved itself first, and an ask that failed is made again when an address wins
  /// or the server answers again - never in a tight loop, because those are changes, not every request. One ask runs at a time.
  Future<void> _learnFeatures() {
    final running = _learningFeatures;
    if (running != null) return running;
    final work = () async {
      if (!endpoints.isVerified) {
        await endpoints.resolve();
        if (!endpoints.isVerified) return;
      }
      if (_disposed) return;
      final info = (await encore.info()).valueOrNull;
      // A 200 that is not Encore's own answer (an empty body, `{}`, a list, a gateway's page)
      // reads as an empty apiVersion: it says nothing about the server, so it must not wipe
      // the words learned before it - the same line _detectAndUpgrade draws.
      if (info == null || info.apiVersion.isEmpty || _disposed) return;
      final words = info.features.toSet();
      // Saved before they are used: the next start shows the same words even with no line.
      try {
        await SyncStateStore(_db, server.id).set(
            SyncStateStore.serverFeatures, jsonEncode(words.toList()..sort()));
      } on Object catch (error) {
        Log.warn('session',
            'could not remember the feature words of the server', error);
      }
      if (_disposed) return;
      _features
        ..clear()
        ..addAll(words);
      if (!_featureChanges.isClosed) {
        _featureChanges.add(Set.unmodifiable(_features));
      }
    }();
    return _learningFeatures =
        work.whenComplete(() => _learningFeatures = null);
  }

  /// Counts the times the server ended this phone's device (its key was revoked, or its person locked): the app answers with the
  /// "Sign in again" screen, and nothing of the phone's (profile, library, downloads) is deleted.
  final ValueNotifier<int> deviceEnded;

  StreamSubscription<LiveEvent>? _liveEvents;
  StreamSubscription<bool>? _liveConnection;

  final AppDatabase _db;
  final EncoreUpgrade _upgradeRunner;
  final Dio Function() _probeDio;
  final String? Function() _knownKey;
  final Future<void> Function() _refreshAddresses;
  StreamSubscription<ServerEndpoint>? _addressChanges;
  StreamSubscription<ServerFinding>? _findings;
  bool _disposed = false;

  /// Asks the server which addresses it has and keeps the new ones (also done by itself once an address has proved itself).
  Future<void> refreshAddresses() => _refreshAddresses();

  /// The key of this server as this phone knows it (pinned the first time the server proved one), or `null` for a server that has none.
  String? get knownKey => _knownKey();

  /// Where moving this phone onto an Encore server stands.
  /// `true` from the moment a plain session is built until the phone KNOWS what the server is: a definite "not an Encore server" answer, or
  /// a move onto Encore that failed. It stays on while the server cannot be reached, and on the way to Encore mode (the session is replaced
  /// then). A tap on a catalogue song waits for it instead of giving up (D-24, AUDIT F33; D-64: there is no preview).
  late final ValueNotifier<bool> detecting = ValueNotifier<bool>(!_encoreMode);

  void _detected() {
    if (!_disposed) detecting.value = false;
  }

  final ValueNotifier<UpgradeStatus> upgrade =
      ValueNotifier(const UpgradeStatus.idle());

  /// Starts background synchronisation (after the first frame).
  ///
  /// On a plain server the first thing is to ask whether it is an Encore server: if so the phone is moved over before the first sync, so
  /// the two ways of syncing never run against one database at once.
  Future<void> start() async {
    // The server answers again after being away: what waited out a network failure is delivered now (AUDIT B-58), on every kind of server. This
    // reads the RAW finding (`EndpointResolver.finding`), not the app's graced state of reachability: the session lives below Riverpod (the
    // background job has none), and a blink shorter than the grace never turns the state away, so a retry that waited for it would not fire.
    _findings ??= endpoints.findings.listen((finding) {
      if (finding == ServerFinding.answering) {
        unawaited(outbox.retryNow());
        live?.hurry();
        // The server answers again: what it offers may not have been read yet (the first ask can be lost to a line
        // that is not up). An Encore server only; on a plain one there is nothing to read.
        if (_encoreMode) unawaited(_learnFeatures());
      }
    });
    unawaited(_learnExtensions());
    if (_encoreMode) {
      unawaited(_learnFeatures());
      scheduler.start();
      _startLive();
      unawaited(_learnAddresses());
      unawaited(covers.ensure());
      return;
    }
    unawaited(_detectAndUpgrade());
  }

  /// The extension list is asked in the first moments of a session, like "who
  /// am I": it waits for an address to prove itself, or the ask goes to the
  /// dead address and is lost for good - and Your server then says the server
  /// has no lyrics although it has (F-B03; the same race as QA round 1, R1-1).
  Future<void> _learnExtensions() async {
    await whenAddressKnown();
    if (_disposed) return;
    await client.loadExtensions();
  }

  /// Once an address has proved itself, and again whenever another one wins the race, ask the server which addresses it has
  /// (and what it offers: the words are asked again at a new address).
  Future<void> _learnAddresses() async {
    _addressChanges ??= endpoints.changes.listen((_) {
      unawaited(_refreshAddresses().catchError((Object e) {
        Log.warn('identity', 'asking for the address list failed', e);
      }));
      unawaited(_learnFeatures());
    });
    await endpoints.resolve();
    if (!_disposed && endpoints.isVerified) await _refreshAddresses();
  }

  void _startLive() {
    final live = this.live;
    if (live == null || _disposed) return;
    _liveEvents ??= live.events.listen((event) {
      // The server said something changed (or this phone has just connected): ask what, now.
      switch (event.type) {
        case 'hello' || 'library.changed' || 'resync':
          scheduler.liveEvent();
          if (event.type != 'library.changed') scheduler.filesChanged();
        case 'files.changed':
          scheduler.filesChanged();
      }
    });
    _liveConnection ??= live.connection.listen(scheduler.setLive);
    live.start();
  }

  /// Whether the app is in front, and who wants the live channel even when it is not.
  bool _inFront = true;
  final Set<LineNeed> _lineNeeds = {};

  /// The app came to the front: check at once and listen to the server again.
  void onForeground() {
    _inFront = true;
    scheduler.onForeground();
    if (_encoreMode) {
      _startLive();
      live?.hurry();
      unawaited(covers.ensure());
    }
  }

  /// The app went to the background: nothing is checked and no connection is held (the battery, and Android would cut it anyway), unless
  /// somebody [wants][needLiveLine] the live channel.
  void onBackground() {
    _inFront = false;
    scheduler.onBackground();
    if (_lineNeeds.isEmpty) unawaited(live?.stop());
  }

  /// The server's word is needed also while the app is not in front: in a Jam, what the others press reaches this phone only over the live
  /// channel (B-156), and a phone that sounds must hear at once that another device has taken the music (B-175). A phone in a pocket was
  /// deaf to both. Each reason holds the channel on its own.
  void needLiveLine(LineNeed why, bool needed) {
    if (needed) {
      _lineNeeds.add(why);
    } else {
      _lineNeeds.remove(why);
    }
    if (!_encoreMode || _inFront || _disposed) return;
    if (_lineNeeds.isNotEmpty) {
      _startLive();
    } else {
      unawaited(live?.stop());
    }
  }

  /// The phone changed networks (and has one): the live channel is made again at once (B-158).
  void networkChanged() => live?.networkChanged();

  Future<void> _detectAndUpgrade() async {
    var syncing = false;
    void syncTheOldWay() {
      if (!syncing && !_disposed) {
        syncing = true;
        scheduler.start();
      }
    }

    var pause = const Duration(minutes: 2);
    while (!_disposed) {
      final look = await _look();
      if (_disposed) return;
      final info = look.info;
      if (info == null) {
        // Not reachable now, or not an Encore server: sync the old way meanwhile, and look again later in case it was only the line (at
        // once when the network comes back). Only a definite answer from the server ("not found") ends the finding out.
        if (look.knownPlain) _detected();
        syncTheOldWay();
        await _pauseOrUntilReachable(pause);
        pause = pause * 2 > const Duration(hours: 1)
            ? const Duration(hours: 1)
            : pause * 2;
        continue;
      }
      if (info.apiVersion.isEmpty || !info.hasRefs) {
        _detected();
        syncTheOldWay();
        return;
      }
      // An Encore server: move this phone onto it. The profile becomes an Encore one in the same step as the rows become refs.
      _status(const UpgradeStatus.running('Getting ready'));
      final result = await _upgradeRunner.move(
        becomeEncore: () => _markEncore(info),
        onStep: (step) => _status(UpgradeStatus.running(step)),
      );
      if (_disposed) return;
      switch (result) {
        case Ok():
          _status(const UpgradeStatus.idle());
          // `detecting` stays on: the session is rebuilt in Encore mode by the change of the server's profile, and a tap that is waiting must
          // not see "not an Encore server" in between.
          return;
        case Err(:final failure):
          _detected();
          Log.warn('session',
              'the move onto the Encore server did not finish: ${failure.message}');
          _status(UpgradeStatus.failed(failure.message));
          syncTheOldWay();
          await Future<void>.delayed(const Duration(minutes: 2));
      }
    }
  }

  void _status(UpgradeStatus status) {
    if (!_disposed) upgrade.value = status;
  }

  /// Asks the address of this server whether it is an Encore server; `null` when it is not, or cannot be reached.
  Future<({EncoreInfo? info, bool knownPlain})> _look() async {
    // On a fresh sign-in no address has proved itself yet, and the address to use is then a reserved name that can never be reached: the look
    // failed without a request and the next one came two minutes later, so a new person's first minutes ran the old music-server code
    // (AUDIT F30, `b10`). Race the addresses first; when none answers the look fails honestly and the retry pause applies.
    if (!endpoints.isVerified) await endpoints.resolve();
    final probe = EncoreApi(
        dio: _probeDio(),
        baseUrl: () => endpoints.currentUrl,
        auth: client.authQuery);
    final result = await probe.detect();
    // Only a DEFINITE answer says "a plain music server": the server says "not found", or answers a web page instead of the API (AUDIT B-78).
    // A gateway's 503 while the Encore server restarts, a 429, a refused login or a line that does not answer say nothing about the kind: the
    // look is repeated and the phone does not yet act as if it knew.
    return (
      info: result.valueOrNull,
      knownPlain: result.failureOrNull is NotFoundFailure,
    );
  }

  /// Waits [pause], or until the network comes back, whichever is first.
  Future<void> _pauseOrUntilReachable(Duration pause) {
    final done = Completer<void>();
    final sub = endpoints.findings.listen((finding) {
      if (finding == ServerFinding.answering && !done.isCompleted) {
        done.complete();
      }
    });
    final timer = Timer(pause, () {
      if (!done.isCompleted) done.complete();
    });
    return done.future.whenComplete(() {
      timer.cancel();
      unawaited(sub.cancel());
    });
  }

  Future<void> _markEncore(EncoreInfo info) async {
    final merged = {
      ...serverCapabilities(server),
      'encore': true,
      'encoreApi': info.apiVersion
    };
    await (_db.update(_db.servers)..where((s) => s.id.equals(server.id))).write(
      ServersCompanion(capabilitiesJson: Value(jsonEncode(merged))),
    );
  }

  /// The address of a picture. On an Encore server it is written with the cover ticket (no login of the music server in it), and is `null`
  /// until the ticket has arrived (a second after the app starts): the image cache is keyed by picture and size, so a cached cover shows
  /// either way. A plain music server is asked with its own login, as before.
  Uri? coverArtUrl(String id, {int size = 300}) {
    // An Encore client loads nothing from anywhere but its server: an outside picture is asked through it (ADR-R38). A big ask of a
    // video thumbnail then gets YouTube's sharp picture, not the 180 px square the phone used to stretch.
    if (id.startsWith('https://')) {
      if (_encoreMode) return covers.urlForOutside(id, size: size);
      return client.coverArtUrl(id, size: size);
    }
    if (!_encoreMode) {
      return client.coverArtUrl(id, size: size);
    }
    return covers.urlFor(id, size);
  }

  /// Resolves once an address has proved itself (or none did). A request made before that goes to a dead address on purpose and fails, and
  /// the first moments of a session are when the one-shot asks are made (who am I, what does this server do): they wait here, so they are
  /// not lost for good by a race (QA round 1, R1-1: an owner without Invite and People until the app was restarted, which then did the same).
  Future<void> whenAddressKnown() async {
    if (!endpoints.isVerified) await endpoints.resolve();
  }

  Future<void> dispose() async {
    _disposed = true;
    // First, and before any `await`: no new delivery starts and the outbox's wake timer is cancelled at once (the rest of the teardown takes
    // several turns of the event loop, and a timer that outlives the session is a leak, in a test a failure).
    final outboxEnded = outbox.dispose();
    // Not awaited: one more turn of the event loop here delays the scheduler's own teardown, and its retry timer must be gone when the screen is.
    unawaited(_findings?.cancel());
    unawaited(covers.dispose());
    upgrade.dispose();
    detecting.dispose();
    await _featureChanges.close();
    await _addressChanges?.cancel();
    await _liveEvents?.cancel();
    await _liveConnection?.cancel();
    await live?.dispose();
    await scheduler.dispose();
    await outboxEnded;
    await sync.dispose();
    await endpoints.dispose();
  }
}
