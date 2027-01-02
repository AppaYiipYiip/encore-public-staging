import '../../core/network_policy.dart' show cleartextProblem, isPrivateHost;
import '../../core/result.dart';
import '../../core/server_url.dart';
import '../../domain/invite_link.dart';
import '../people/people_client.dart';
import 'encore_api.dart';

/// People and invitations on an Encore server, in the shape the people screens already use ([PeopleApi]).
///
/// The server has two roles, an owner and a member; the screens' "guest" is a member (neither can make invitations). Friend activity is not
/// part of this server yet: nothing is shared and the list of friends is empty.
class EncorePeopleApi implements PeopleApi {
  EncorePeopleApi(
      {required EncoreApi api,
      required Uri Function() address,
      String? Function()? serverId})
      : _api = api,
        _address = address,
        _serverId = serverId;

  final EncoreApi _api;
  final Uri Function() _address;

  /// The key of this server, for the links it makes (`null` until the phone has learned it).
  final String? Function()? _serverId;

  /// The ids of the people seen last, by user name (the people screens speak of names, the server of ids).
  final Map<String, String> _ids = {};

  /// The address an invitation link is made with. A friend is usually not on the home network, so an address this server has on the
  /// internet wins (https first); with none, the one in use is all there is, and the link then works only at home.
  static Uri invitationAddress(Iterable<Uri> candidates, Uri current) {
    final away = [
      for (final u in candidates)
        if (worksAway(u)) u,
    ];
    for (final u in away) {
      if (u.scheme == 'https') return u;
    }
    return away.isNotEmpty ? away.first : current;
  }

  /// Whether somebody away from home can open a link made with [address]: https (a certificate means it was set up to be reached from
  /// outside, as the guided way in is) or a host that is not on a private network. Plain http to a home-network or Tailscale address
  /// is for the home network only.
  static bool worksAway(Uri address) =>
      address.host.isNotEmpty &&
      (address.scheme == 'https' || !isPrivateHost(address.host));

  /// The link an invitation is sent as: the address of the server, so it opens the app on the invited person's phone.
  ///
  /// With [serverId] (the key of this server) the link carries it, so the phone that opens it can tell the server from anything else that
  /// answers at that address before it sends a password there.
  static Uri joinLink(Uri server, String code, {String? serverId, Uri? home}) {
    final front = server.path.replaceAll(RegExp(r'/+$'), '');
    return Uri(
        scheme: server.scheme,
        host: server.host,
        port: server.hasPort ? server.port : null,
        path: '$front/encore/join/$code',
        // The home address too, when the link itself goes elsewhere (REQ-ONB-15). Only beside a key: without one the phone that
        // opens the link could not tell that the home address is this server.
        queryParameters: serverId == null
            ? null
            : {
                'id': serverId,
                if (home != null && home.origin != server.origin)
                  'home': '$home',
              });
  }

  static PersonRole _role(String wire) =>
      wire == 'owner' ? PersonRole.owner : PersonRole.guest;

  static String _wire(PersonRole role) =>
      role == PersonRole.owner ? 'owner' : 'member';

  /// The server has two roles: an owner and a member (the screens' guest).
  /// "Can invite" does not exist here, so it is never offered (F-B04).
  @override
  List<PersonRole> get roles => const [PersonRole.owner, PersonRole.guest];

  static DateTime _time(int ms) => DateTime.fromMillisecondsSinceEpoch(ms);

  @override
  Future<Result<PeopleMe>> me() async {
    final result = await _api.me();
    final me = result.valueOrNull;
    if (me == null) return Result.err(result.failureOrNull!);
    return Result.ok(PeopleMe(
      user: me.username,
      isAdmin: me.isOwner,
      sharing: false,
      role: _role(me.role),
      canInvite: me.isOwner,
      canManage: me.isOwner,
    ));
  }

  @override
  Future<Result<List<FriendActivity>>> friends() async =>
      const Result.ok(<FriendActivity>[]);

  /// Friend activity is not on an Encore server yet: there is nothing to share it with, so the switch is not offered (F57, D-37).
  @override
  bool get sharesListening => false;

  @override
  Future<Result<void>> setSharing(bool on) async => const Result.ok(null);

  @override
  Future<Result<void>> report(NowPlayingReport report) async =>
      const Result.ok(null);

  @override
  Future<Result<void>> clear() async => const Result.ok(null);

  @override
  Future<Result<CreatedInvite>> createInvite(
      {PersonRole role = PersonRole.guest}) async {
    // What the server says of its addresses and key, asked before an invitation is made: without an address on the internet the link
    // cannot be shared without them.
    var key = _serverId?.call();
    var server = _address();
    Uri? home;
    final told = (await _api.server()).valueOrNull;
    if (told != null &&
        (key == null || told.serverId == null || told.serverId == key)) {
      key ??= told.serverId;
      for (final a in told.addresses) {
        final url = canonicalBaseUrl(a.url);
        if (cleartextProblem(url) != null) continue;
        if (a.kind == 'home') home = url;
        if (a.kind == 'away') server = invitationAddress([url], server);
      }
    }
    // Without https the invitation is for home only: the home address the server names, in an app link.
    if (server.scheme != 'https') server = home ?? server;
    final web = server.scheme == 'https';
    if (!web && !isPrivateHost(server.host)) {
      return const Result.err(ServerFailure(
          'An invitation needs an https address, or your phone on the server\'s home Wi-Fi.'));
    }
    if (!web && key == null) {
      return const Result.err(ServerFailure(
          'Your phone could not check your server just now. Try again in a moment.'));
    }
    final result = await _api.createInvite(role: _wire(role));
    final made = result.valueOrNull;
    final code = made?.code;
    if (made == null || code == null) {
      return Result.err(result.failureOrNull ??
          const ServerFailure('The server made no invitation.'));
    }
    String url;
    String? typed;
    if (web) {
      url = joinLink(server, code, serverId: key, home: home).toString();
    } else {
      url = appInviteLink(server, code, key!).toString();
      final info = (await _api.info()).valueOrNull;
      if (info?.hasJoinCode ?? false) {
        final front = server.path.replaceAll(RegExp(r'/+$'), '');
        typed = '${server.authority}$front/join';
      }
    }
    return Result.ok(CreatedInvite(
      id: made.id,
      url: url,
      expiresAt: _time(made.expiresAtMs),
      role: _role(made.role),
      home: web ? null : server,
      code: web ? null : code,
      typed: typed,
    ));
  }

  @override
  Future<Result<List<InviteRow>>> invites() async {
    final result = await _api.invites();
    final list = result.valueOrNull;
    if (list == null) return Result.err(result.failureOrNull!);
    return Result.ok([
      for (final i in list)
        InviteRow(
          id: i.id,
          state: i.state,
          createdAt: _time(i.createdAtMs),
          expiresAt: _time(i.expiresAtMs),
          role: _role(i.role),
          redeemedBy: i.usedBy,
          redeemedAt: i.usedAtMs == null ? null : _time(i.usedAtMs!),
        ),
    ]);
  }

  @override
  Future<Result<void>> revokeInvite(String id) => _api.revokeInvite(id);

  @override
  Future<Result<List<PersonOnServer>>> people() async {
    final result = await _api.people();
    final list = result.valueOrNull;
    if (list == null) return Result.err(result.failureOrNull!);
    _ids
      ..clear()
      ..addEntries([for (final p in list) MapEntry(p.username, p.id)]);
    return Result.ok([
      for (final p in list)
        PersonOnServer(
          user: p.username,
          role: _role(p.role),
          isFounding: false,
          invitedBy: p.invitedBy,
          joinedAt: _time(p.createdAtMs),
        ),
    ]);
  }

  Future<String?> _idOf(String user) async {
    if (!_ids.containsKey(user)) await people();
    return _ids[user];
  }

  @override
  Future<Result<void>> setRole(String user, PersonRole role) async {
    final id = await _idOf(user);
    if (id == null) {
      return const Result.err(
          NotFoundFailure('There is nobody with that name.'));
    }
    return _api.updatePerson(id, role: _wire(role));
  }

  @override
  Future<Result<void>> removePerson(String user) async {
    final id = await _idOf(user);
    if (id == null) {
      return const Result.err(
          NotFoundFailure('There is nobody with that name.'));
    }
    return _api.removePerson(id);
  }
}
