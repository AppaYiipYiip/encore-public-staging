import 'dart:async';
import 'dart:convert';

import 'fake_http.dart';

/// An in-memory Encore server (docs/17) behind [FakeHttpAdapter]: the same rules as the real one for the parts the app uses - refs found by
/// what describes them, likes as a set, playlists with fractional positions and client-made ids, state-based change feeds with cursors, the
/// feed of the server's files. Every write is idempotent, as on the real server.
///
/// The shapes are the ones the Python server's tests pin down (`server/encore_server/tests`), so a change on either side shows up here.
class FakeEncoreServer {
  FakeEncoreServer({this.user = 'tester'}) {
    adapter = FakeHttpAdapter()..fallback = _dispatch;
    _handlers['/encore/api/v1/info'] =
        (r) => failInfo ? _error(500, 'down') : _info();
    _handlers['/encore/api/v1/server'] = (r) => _ok({
          'serverId': serverId,
          'name': 'Fake Encore',
          'addresses': [
            for (final a in addresses) {'kind': a.$1, 'url': a.$2}
          ],
        });
    _handlers['/encore/api/v1/keep/watch'] = _keepWatch;
    _handlers['/encore/api/v1/keep/progress'] = _keepProgress;
    _handlers['/encore/api/v1/keep/ask'] = _keepAsk;
    _handlers['/encore/api/v1/keep/retry'] = _keepRetry;
    _handlers['/encore/api/v1/refs/resolve'] = _resolve;
    _handlers['/encore/api/v1/refs/lookup'] = _lookupRefs;
    _handlers['/encore/api/v1/refs/unavailable'] = _unavailable;
    _handlers['/encore/api/v1/refs/prepare'] = (r) {
      final ids = ((jsonDecode(r.body) as Map)['ids'] as List).cast<String>();
      prepareAsked.add(ids);
      return _ok({'accepted': ids.where(refs.containsKey).length});
    };
    _handlers['/encore/api/v1/library/changes'] = _changes;
    _handlers['/encore/api/v1/library/files'] = _files;
    _handlers['/encore/api/v1/plays'] = _plays;
    _handlers['/encore/api/v1/playback'] = (r) async {
      await playbackGate?.future;
      return _playback(r);
    };
    _handlers['/encore/api/v1/playback/claim'] = (r) async {
      await claimGate?.future;
      return _claim(r);
    };
    _handlers['/encore/api/v1/me/plays'] = _myPlays;
    _handlers['/encore/api/v1/migrate/navidrome'] = (r) {
      migrations++;
      return failMigration
          ? _error(500, 'internal')
          : _ok({'report': migrationReport});
    };
    _handlers['/encore/api/v1/playlists'] = _playlistsRoot;
    _handlers['/encore/api/v1/me'] = (r) {
      if (r.method == 'PATCH') {
        noAiMusic = (jsonDecode(r.body) as Map)['noAiMusic'] == true;
      }
      return _ok({
        'id': 'pn_me',
        'name': user,
        'username': user,
        'role': myRole,
        'explicitOk': true,
        'federationOk': true,
        'noAiMusic': noAiMusic,
      });
    };
    _handlers['/encore/api/v1/invites'] = _invitesRoot;
    _handlers['/encore/api/v1/imports'] = _importsRoot;
    _handlers['/encore/api/v1/people'] = (r) => _ok({'items': people});
    _handlers['/encore/api/v1/auth/logout'] = (r) {
      logouts.add(r.headers['x-encore-device']);
      return _ok(<String, Object?>{});
    };
    _handlers['/encore/api/v1/auth/login'] = (r) {
      logins++;
      if (failLogin) return _error(401, 'unauthorized');
      return _ok({
        'deviceToken': 'ed_fake$logins',
        'device': {'id': 'dv_$logins', 'name': 'Android phone'},
        'person': {'id': 'pn_me', 'name': user, 'role': myRole},
      });
    };
  }

  /// The device ids the phone asked to end (`POST /auth/logout`, named by `X-Encore-Device`).
  final List<String?> logouts = [];

  /// How many times a phone signed in as a device, and whether the server refuses that.
  int logins = 0;
  bool failLogin = false;

  /// What the server's reader finds behind any link it is given (title, artist), and the picture it gives the playlist.
  List<(String, String)> linkSongs = [
    ('Song A', 'Artist'),
    ('Song B', 'Artist'),
    ('Song C', 'Artist'),
  ];
  String? linkPicture;
  final List<Map<String, Object?>> importRows = [];

  /// This person's role on the server (`owner` or `member`).
  String myRole = 'owner';

  /// The bell: the person's news as the server would list it (ids ascending; a test adds with [addNews]).
  final List<Map<String, Object?>> news = [];
  int _newsSeq = 0;

  /// What a phone sent to `POST /notifications/read` (`null` is "all").
  final List<int?> newsRead = [];

  /// Adds a piece of news (as the server's own events do) and returns its id.
  int addNews(String kind, String title,
      {String? body, String? route, int? ago}) {
    final id = ++_newsSeq;
    news.add({
      'id': id,
      'kind': kind,
      'title': title,
      'body': body,
      'route': route,
      'createdAt': clockMs - (ago ?? 0),
      'read': false,
    });
    return id;
  }

  /// The people the owner sees, and the invitations (what a test arranges or reads back).
  final List<Map<String, Object?>> people = [];
  final List<Map<String, Object?>> inviteRows = [];
  int _inviteCount = 0;

  final String user;
  late final FakeHttpAdapter adapter;

  /// What `/info` says about YouTube: `ok`, `resting` or `off`.
  String youtubeState = 'ok';

  /// What a test can arrange or look at.
  final Map<String, Map<String, Object?>> refs = {};
  final Map<String, int> likes = {}; // ref -> at
  final Map<String, Map<String, Object?>> playlists = {};
  final Map<String, List<Map<String, Object?>>> entries =
      {}; // playlist -> entries (all, with deleted)
  final List<Map<String, Object?>> plays = [];
  final List<Map<String, Object?>> playbackWrites = [];
  int playbackReads = 0;

  /// Holds back the answer to a claim, or to a read or write of the shared state, until completed (a slow link).
  Completer<void>? claimGate;
  Completer<void>? playbackGate;
  final List<List<String>> lookupAsked = [];
  bool playbackHasServerTime = true;

  /// `POST refs/resolve` answers every song with an empty id (a server fault the phone must survive): nothing is mapped, and nothing is lost.
  bool answerEmptyId = false;

  /// The one-device rules (P2-09), as the Python server has them: only a claim moves the lease and the newest start wins.
  bool hasPlaybackClaim = true;

  /// The server answers every claim with a refusal (a device it does not know).
  bool refuseClaims = false;
  final Map<String, String> deviceNames = {
    'dv_phone': 'Phone',
    'dv_tablet': 'Tablet',
  };
  final List<({String device, int startedAgoMs, bool claimed})> claims = [];
  bool hasRefsLookup = true;
  Map<String, Object?> playbackState = {
    'ref': null,
    'positionMs': 0,
    'queue': <String>[],
    'index': 0,
    'context': null,
    'shuffle': false,
    'repeat': 'off',
    'playing': false,
    'activeDevice': null,
    'activeDeviceName': null,
    'activeSince': 0,
    'rev': 0,
    'updatedAt': 0,
  };
  final List<({int seq, String kind, String target})> _log = [];
  final List<({int seq, String ref})> _fileLog = [];
  int _seq = 0;
  int _fileSeq = 0;

  /// The songs the server folded into another (N-11, docs/17 "Songs merged into another"), oldest first: what `mergesSince` pages over.
  final List<({int seq, String from, String into})> mergeLog = [];

  /// The server knows about merges (false = one from before them: it sends no `merges` at all).
  bool hasMerges = true;

  /// The refs the server retired (N-27 slice 2c, docs/17 "Songs that are gone"), oldest first: what `goneSince` pages over.
  final List<({int seq, String id})> goneLog = [];
  int _goneSeq = 0;

  /// The server knows about tombstones (false = one from before them: it sends no `gone`, `goneCursor` or `goneMore` at all).
  bool hasGone = true;

  /// The `goneSince` of each `GET library/files` (null = the app did not send one), in order.
  final List<String?> goneSinceSeen = [];

  /// The server retires [id]: the ref no longer exists and a tombstone is written (what `ref_janitor.py` does).
  void retire(String id) {
    refs.remove(id);
    goneLog.add((seq: ++_goneSeq, id: id));
  }

  /// When set, `GET library/files` answers exactly this (a real response saved as a fixture), whatever the phone asked.
  Map<String, Object?>? filesAnswer;

  /// A server that shares playlists between its people (N-56).
  bool hasSharedPlaylists = false;

  /// How many invitation links of a playlist were asked for.
  int invitesMade = 0;

  /// When set, `GET library/changes` answers exactly this (a real response saved as a fixture), whatever the phone asked.
  Map<String, Object?>? changesAnswer;

  /// The entries the server purged (N-31): their rows are gone, the change log still names them, and the feed says `{id, playlist, deleted: true}` for
  /// each (the playlist comes from `change_log.parent`). Entry id -> its playlist.
  final Map<String, String> _purgedEntries = {};

  /// The purge of tombstones (`tombstone_purge.py`, N-31): every removed entry and every entry of a deleted playlist loses its row. The playlist rows
  /// stay (never purged) and the log stays (never pruned), so a phone that was away is still told.
  void purgeTombstones() {
    for (final MapEntry(key: playlistId, value: list) in entries.entries) {
      final gone = playlists[playlistId]?['deleted'] == true;
      list.removeWhere((e) {
        if (e['deleted'] != true && !gone) return false;
        _purgedEntries['${e['id']}'] = playlistId;
        return true;
      });
    }
  }

  /// The `mergesSince` of each `GET library/files` (null = the app did not send one), in order.
  final List<String?> mergesSinceSeen = [];
  int clockMs = 1790000000000;
  bool online = true;

  /// The releases the phone saved with their songs (`PUT /saved-albums/{id}` with `refs`), by release id, and how the server says it goes
  /// about each song (`queued` unless a test says otherwise).
  final Map<String, List<String>> savedReleases = {};
  final Map<String, String> keepStates = {};

  /// Why a song whose keep is `failed` can never be had (`cannot`), by ref id.
  final Map<String, String> keepCannot = {};

  /// Each `POST` or `GET refs/{id}/keep` (one song), as `METHOD id`, in order.
  final List<String> keepSongCalls = [];

  /// How the server says each download goes (`keep/progress`'s groups, by `kind:id`: a test sets these). A download that is not here does not exist
  /// for the person: it is left out of every answer, like on the real server.
  final Map<String, Map<String, Object?>> keepGroups = {};

  /// YouTube's state in `keep/*` answers.
  Map<String, Object?> keepYoutube = {'state': 'off', 'resumesInSec': 0};

  /// The server does not list `keep` / `keep-ask` in `info` (an older server, or one that keeps no songs).
  bool hasKeep = true;
  bool hasKeepAsk = true;

  /// The server has `keep` but not `keep/progress` (an older server): the route answers 404.
  bool hasKeepProgress = true;

  /// `POST keep/progress` answers 500 (a server in trouble); a test turns it off again.
  bool failProgress = false;

  /// The server lists `device-auth` in `info` (REQ-SRV-15): an app may sign its ordinary calls with its device key. False is a server from
  /// before it, which knows nothing of such a call.
  bool hasDeviceAuth = true;

  /// The next call that carries a device token is refused with 401 `unauthorized`, once, with this as `details.reason` (or with none when
  /// null: what a server from before the reason says).
  bool refuseDeviceOnce = false;

  /// Every call that carries a device token is refused, until a test clears it (for a session's background calls racing the test's own).
  bool refuseDevices = false;
  String? refuseDeviceReason;

  /// The server pushes `import.progress` when it STORES a song of an import too, and says so in `info` (`import-kept`, N-43). Off by default: an older server
  /// moves `kept` silently, and the phone has to ask.
  bool hasImportKept = false;

  /// `GET info` fails (the phone could not read what the server can do).
  bool failInfo = false;

  /// What each `PUT keep/watch`, `POST keep/ask` and `POST keep/retry` carried: the groups as `kind:id`, and the device header of the call.
  final List<List<String>> keepWatches = [];
  final List<List<String>> keepAsks = [];
  final List<String> keepRetries = [];
  final List<String?> keepWatchDevices = [];

  /// What each `POST keep/progress` carried (the same groups as a watch, read without watching anything).
  final List<List<String>> keepProgresses = [];

  /// The songs each `POST /refs/prepare` named, in order (P1-04).
  final List<List<String>> prepareAsked = [];

  /// N-13: the songs this server "cannot get" (by lower-cased title) and why; what `POST /refs/unavailable` and a resolved ref say about them.
  /// [unavailableAsked] is each question's titles, in order. [unavailableStatus] set to 405 or 404 makes the server an older one that has no such
  /// question (FastAPI answers 405 where `GET refs/{id}` matches the path).
  final Map<String, ({String reason, Duration retryIn})> cannotGet = {};
  final List<List<String>> unavailableAsked = [];
  int? unavailableStatus;
  bool unavailableOnRefs = true;

  Map<String, Object?>? _unavailableOf(String title) {
    final entry = cannotGet[title.toLowerCase()];
    if (entry == null) return null;
    final now = DateTime.now().millisecondsSinceEpoch;
    return {
      'reason': entry.reason,
      'message': switch (entry.reason) {
        'removed' => 'YouTube has no copy of that song that can be played.',
        'age_restricted' =>
          'That song needs an age check, so it cannot be played here.',
        _ => 'Nothing matching that song was found.',
      },
      'since': now - 1000,
      'retryAfter': now + entry.retryIn.inMilliseconds,
    };
  }

  /// B-128: `POST /refs/unavailable` also takes `{"ids": [...]}` (ref ids), and the server says so in `features` (`unavailable-ids`). With
  /// [hasUnavailableIds] false it is the N-13 server before that: no such feature, and a question by ids is answered 400, as the real one does.
  /// [unavailableIdsAsked] is each question's ids, in order; [idsSentToAServerWithoutThem] counts the questions that should never have been sent.
  bool hasUnavailableIds = true;

  /// P3-34 slice 0: `GET me/plays` and the feature word `my-plays`. Off, the server is one from before it (the route is unknown there).
  bool hasMyPlays = true;

  /// How many pages of `GET me/plays` were asked for, and the cursors they carried.
  final List<String?> myPlaysCursors = [];

  /// The route is listed and answers 500 (the server is in trouble): the phone must not show an error for it.
  bool failMyPlays = false;

  /// A server that never says it is done: every page names this as the next cursor (the reader must stop by itself).
  String? stuckCursor;
  final List<List<String>> unavailableIdsAsked = [];
  int idsSentToAServerWithoutThem = 0;

  FakeResponse _unavailable(RecordedRequest r) {
    final body = jsonDecode(r.body) as Map;
    final ids = (body['ids'] as List?)?.cast<String>();
    if (ids != null) {
      if (!hasUnavailableIds) {
        idsSentToAServerWithoutThem++;
        return _error(400, 'validation');
      }
      unavailableIdsAsked.add(ids);
    } else {
      unavailableAsked.add([
        for (final s in (body['songs'] as List).cast<Map<String, Object?>>())
          '${s['title']}'
      ]);
    }
    if (unavailableStatus == 405) {
      return FakeResponse.json({'detail': 'Method Not Allowed'}, status: 405);
    }
    if (unavailableStatus == 404) {
      return FakeResponse.json({'detail': 'Not Found'}, status: 404);
    }
    if (unavailableStatus == 400) return _error(400, 'validation');
    if ((unavailableStatus ?? 0) >= 500) {
      return _error(unavailableStatus!, 'internal');
    }
    if (ids != null) {
      return _ok({
        'items': [
          for (final id in ids)
            refs[id] == null ? null : _unavailableOf('${refs[id]!['title']}')
        ]
      });
    }
    return _ok({
      'items': [
        for (final s in (body['songs'] as List).cast<Map<String, Object?>>())
          _unavailableOf('${s['title']}')
      ]
    });
  }

  /// The shared playback row, with the same revision rule as the Python
  /// server. Tests use it as another device without any real network.
  FakeResponse _playback(RecordedRequest request) {
    if (request.method == 'GET') {
      playbackReads++;
      return _playbackOk({'state': playbackState});
    }
    final body = jsonDecode(request.body) as Map;
    final revision = body['rev'];
    if (revision is! int || revision != playbackState['rev']) {
      return _error(409, 'conflict', details: {
        'state': playbackState,
        if (playbackHasServerTime) 'serverTime': clockMs,
      });
    }
    final queue =
        body.containsKey('queue') ? body['queue'] : playbackState['queue'];
    if (queue is! List || queue.any((id) => id is! String)) {
      return _error(400, 'validation');
    }
    playbackWrites.add(body.cast<String, Object?>());
    final holder = playbackState['activeDevice'];
    final device = request.headers['x-encore-device'];
    playbackState = {
      'ref': body['ref'],
      'positionMs': body['positionMs'] ?? 0,
      'queue': queue,
      'index': body['index'] ?? 0,
      'context': body['context'],
      'shuffle': body['shuffle'] == true,
      'repeat': body['repeat'] ?? 'off',
      'playing': hasPlaybackClaim
          ? body['playing'] == true && device != null && device == holder
          : body['playing'] == true,
      'activeDevice': holder,
      'activeDeviceName': playbackState['activeDeviceName'],
      'activeSince': playbackState['activeSince'],
      'rev': (playbackState['rev'] as int) + 1,
      'updatedAt': ++clockMs,
    };
    return _playbackOk({'state': playbackState});
  }

  FakeResponse _claim(RecordedRequest request) {
    final device = request.headers['x-encore-device'];
    if (!hasPlaybackClaim) return _error(404, 'not_found');
    if (device == null || refuseClaims) return _error(400, 'validation');
    final ago = (jsonDecode(request.body) as Map)['startedAgoMs'] as int? ?? 0;
    final started = ++clockMs - ago;
    final holder = playbackState['activeDevice'];
    final since = playbackState['activeSince'] as int? ?? 0;
    final refused = holder != null && holder != device && since > started;
    final nothingNew = holder == device && started <= since;
    if (!refused && !nothingNew) {
      playbackState = {
        ...playbackState,
        'activeDevice': device,
        'activeDeviceName': deviceNames[device] ?? 'Device',
        'activeSince': started,
        'rev': (playbackState['rev'] as int) + 1,
      };
    }
    claims.add((device: device, startedAgoMs: ago, claimed: !refused));
    return _ok({
      'state': playbackState,
      'claimed': !refused,
      'serverTime': clockMs,
    });
  }

  FakeResponse _lookupRefs(RecordedRequest request) {
    if (!hasRefsLookup) return _error(404, 'not_found');
    final body = jsonDecode(request.body) as Map;
    final ids = body['ids'];
    if (ids is! List ||
        ids.isEmpty ||
        ids.length > 100 ||
        ids.any((id) => id is! String)) {
      return _error(400, 'validation');
    }
    final asked = ids.cast<String>();
    lookupAsked.add(asked);
    return _ok({
      'items': [
        for (final id in asked)
          if (refs[id] case final ref?) ref
      ],
    });
  }

  // ------------------------------------------------------------ made for you

  /// The person's "No AI music", as `PATCH me` last set it.
  bool noAiMusic = false;

  /// Lists the feature `recs`.
  bool hasRecs = false;

  /// While set, `POST refs/resolve` waits for it.
  Completer<void>? resolveGate;

  /// What `GET recs/home` answers, without the songs the person said no to (the fake drops a `{ref}` item whose id they named).
  List<Map<String, Object?>> recsShelves = [];
  final List<Map<String, Object?>> recsNo = [];
  int _recsIds = 0;

  FakeResponse _recs(RecordedRequest r) {
    final path = r.uri.path;
    if (!hasRecs) return _error(404, 'not_found');
    if (path.endsWith('/recs/home')) {
      final gone = {for (final n in recsNo) n['ref']};
      List<Object?> keep(List<Object?> items) => [
            for (final item in items)
              if (item is! Map || item['ref'] == null)
                item is Map && item['items'] != null
                    ? {
                        ...item,
                        'items': keep(item['items'] as List<Object?>),
                      }
                    : item
              else if (!gone.contains((item['ref'] as Map)['id']))
                item,
          ];
      return _ok({
        'state': 'ready',
        'message': '',
        'shelves': [
          for (final shelf in recsShelves)
            {...shelf, 'items': keep(shelf['items']! as List<Object?>)},
        ],
      });
    }
    if (r.method == 'DELETE') {
      recsNo.removeWhere((n) => n['id'] == path.split('/').last);
      return _ok({'changed': true});
    }
    if (r.method == 'POST') {
      final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
      final item = {'id': 'fb_${++_recsIds}', ...body};
      recsNo.insert(0, item);
      return _ok({'item': item});
    }
    return _ok({'items': recsNo});
  }

  /// How many requests of each route were made (`PUT /likes/...` is counted under `PUT likes`).
  final Map<String, int> calls = {};

  /// How many times the phone asked the server to bring the person's library over from the music server, and what the server says it did.
  int migrations = 0;

  /// The server answers the move with an error (a test of what the phone does then).
  bool failMigration = false;

  /// How many changes one page of `GET library/changes` carries (the real server: 500); null: all of them.
  int? changesPageSize;

  /// While set, `GET library/changes` fails: a pull that does not come through.
  bool failChanges = false;
  Map<String, Object?> migrationReport = {
    'likes': 0,
    'albums': 0,
    'artists': 0,
    'playlists': 0,
    'entries': 0,
    'unmatched': 0
  };

  int _refCount = 0;

  String _newRef() => 'sr_${(++_refCount).toString().padLeft(26, '0')}';

  final Map<String, FakeHandler> _handlers = {};

  // -------------------------------------------------------------- what a test arranges

  /// A song the server knows, optionally with a kept file.
  String addRef(String title, String artist,
      {String? album,
      int durationMs = 200000,
      String? fileId,
      Map<String, Object?> meta = const {},
      String? videoId}) {
    final id = _newRef();
    refs[id] = {
      'id': id,
      'title': title,
      'artists': [artist],
      'album': album,
      'albumArtist': null,
      'trackNo': null,
      'discNo': null,
      'year': null,
      'durationMs': durationMs,
      'isrc': null,
      'mbid': null,
      'deezerId': null,
      'videoId': videoId,
      'coverUrl': null,
      'explicit': false,
      'file': null,
    };
    if (fileId != null) attachFile(id, fileId, meta: meta);
    return id;
  }

  /// The server folded [from] into [into] (the repair at its start): [from] no longer exists, and every merge gets the next `seq`.
  void mergeRefs(String from, String into) {
    refs.remove(from);
    mergeLog.add((seq: mergeLog.length + 1, from: from, into: into));
  }

  /// A playlist the server already holds for the person (what bringing it over from the music server leaves): its songs, in order.
  void addPlaylist(String id, String name, List<String> refIds,
      {String? sourceId, String? comment}) {
    playlists[id] = {
      'id': id,
      'name': name,
      'comment': comment,
      'cover': null,
      'collaborative': false,
      'createdAt': clockMs,
      'updatedAt': clockMs,
      'deleted': false,
      'sourceId': sourceId,
    };
    entries[id] = [
      for (var i = 0; i < refIds.length; i++)
        {
          'id': 'pe_${id.substring(3, 8)}${i.toString().padLeft(21, '0')}',
          'playlist': id,
          'ref': refIds[i],
          'position': i + 1.0,
          'addedAt': clockMs,
          'deleted': false,
        },
    ];
    _touch('playlist', id);
    for (final e in entries[id]!) {
      _touch('entry', e['id']! as String);
    }
  }

  void attachFile(String refId, String fileId,
      {Map<String, Object?> meta = const {}}) {
    refs[refId]!['file'] = {
      'id': 'sf_$fileId',
      'navidromeSongId': fileId,
      'codec': 'opus',
      'bitrateKbps': 128,
      'meta': meta,
    };
    _fileLog.add((seq: ++_fileSeq, ref: refId));
    for (final like in likes.keys.where((r) => r == refId)) {
      _touch('like', like);
    }
  }

  void removeFile(String refId) {
    refs[refId]!['file'] = null;
    _fileLog.add((seq: ++_fileSeq, ref: refId));
  }

  void _touch(String kind, String target) =>
      _log.add((seq: ++_seq, kind: kind, target: target));

  /// Another device likes a song, creates a playlist, ... (what the app should see arrive).
  void otherDeviceLikes(String refId) => _like(refId);

  /// What another device of the same person does, as a request to the server (for tests: `call('PUT', '/encore/api/v1/likes/sr_...')`).
  Future<FakeResponse> call(String method, String path, [Object? body]) =>
      _dispatch(RecordedRequest(
        method: method,
        uri: Uri.parse('http://fake.test$path'),
        body: body == null ? '' : jsonEncode(body),
        contentType: 'application/json',
      ));

  // -------------------------------------------------------------- the routes

  Future<FakeResponse> _dispatch(RecordedRequest r) async {
    if (!online) return const FakeResponse.connectionError();
    if ((refuseDeviceOnce || refuseDevices) &&
        r.headers['authorization'] != null) {
      refuseDeviceOnce = false;
      final reason = refuseDeviceReason;
      return FakeResponse.json({
        'error': {
          'code': 'unauthorized',
          'message': 'This device is not signed in any more. Sign in again.',
          'retryable': false,
          'retryAfterMs': null,
          'details': {if (reason != null) 'reason': reason},
        },
      }, status: 401);
    }
    final path = r.uri.path;
    final key = '${r.method} ${_shape(path)}';
    calls[key] = (calls[key] ?? 0) + 1;
    if (path.endsWith('/refs/resolve')) await resolveGate?.future;
    final exact = _handlers[path];
    if (exact != null) return exact(r);
    final likeMatch =
        RegExp(r'^/encore/api/v1/likes/(sr_\w+)$').firstMatch(path);
    if (likeMatch != null) {
      final ref = likeMatch.group(1)!;
      if (!refs.containsKey(ref)) return _error(404, 'not_found');
      if (r.method == 'PUT') {
        _like(ref, atMs: _atOf(r));
      } else if (r.method == 'DELETE' && likes.remove(ref) != null) {
        _touch('like', ref);
      }
      return _ok({'changed': true, 'cursor': '$_seq'});
    }
    final savedMatch =
        RegExp(r'^/encore/api/v1/saved-albums/([^/]+)$').firstMatch(path);
    if (savedMatch != null && r.method == 'PUT') {
      final Map<String, Object?> body = r.body.isEmpty
          ? const <String, Object?>{}
          : (jsonDecode(r.body) as Map).cast<String, Object?>();
      final asked = [
        for (final id in (body['refs'] as List? ?? const [])) '$id'
      ];
      if (asked.any((id) => !refs.containsKey(id))) {
        return _error(404, 'not_found');
      }
      final id = Uri.decodeComponent(savedMatch.group(1)!);
      final changed = !savedReleases.containsKey(id);
      savedReleases[id] = asked;
      return _ok({
        'changed': changed,
        'cursor': '$_seq',
        'keep': {
          for (final id in asked) id: {'state': keepStates[id] ?? 'queued'}
        },
      });
    }
    final inviteMatch =
        RegExp(r'^/encore/api/v1/invites/(iv_\w+)$').firstMatch(path);
    if (inviteMatch != null && r.method == 'DELETE') {
      final row =
          inviteRows.where((i) => i['id'] == inviteMatch.group(1)).firstOrNull;
      if (row == null) return _error(404, 'not_found');
      row['state'] = 'revoked';
      return _ok({'changed': true});
    }
    final personMatch =
        RegExp(r'^/encore/api/v1/people/(pn_\w+)$').firstMatch(path);
    if (personMatch != null) {
      final row =
          people.where((p) => p['id'] == personMatch.group(1)).firstOrNull;
      if (row == null) return _error(404, 'not_found');
      if (r.method == 'DELETE') {
        people.remove(row);
        return _ok({'removed': true});
      }
      final body = jsonDecode(r.body) as Map;
      if (body['role'] != null) row['role'] = body['role'];
      if (body['locked'] != null) row['locked'] = body['locked'];
      return _ok(row);
    }
    if (path.startsWith('/encore/api/v1/recs/')) return _recs(r);
    if (path == '/encore/api/v1/covers/pass') {
      return _ok({
        'pass': {'p': 'pn_x', 'e': 9999999999, 'sig': 'coversig'},
        'expiresAt': 9999999999000,
      });
    }
    final keepSongMatch =
        RegExp(r'^/encore/api/v1/refs/(sr_\w+)/keep$').firstMatch(path);
    if (keepSongMatch != null) {
      final id = keepSongMatch.group(1)!;
      keepSongCalls.add('${r.method} $id');
      // Asking again about a song whose keep failed starts it again, as the real server does.
      if (r.method == 'POST' && keepStates[id] == 'failed') {
        keepStates[id] = 'queued';
      }
      final state = keepStates[id] ?? (r.method == 'POST' ? 'queued' : 'none');
      if (r.method == 'POST') keepStates[id] = state;
      final cannot = state == 'failed' ? keepCannot[id] : null;
      return _ok({'state': state, if (cannot != null) 'cannot': cannot});
    }
    final streamMatch =
        RegExp(r'^/encore/api/v1/refs/(sr_\w+)/stream-url$').firstMatch(path);
    if (streamMatch != null) {
      return _ok({
        'url':
            '/encore/stream/${streamMatch.group(1)}?p=pn_x&e=9999999999&sig=abc',
        'expiresAt': 9999999999000
      });
    }
    if (path == '/encore/api/v1/notifications') {
      final since = int.tryParse(r.uri.queryParameters['since'] ?? '0') ?? 0;
      final limit = int.tryParse(r.uri.queryParameters['limit'] ?? '50') ?? 50;
      final newer = [
        for (final n in news.reversed)
          if ((n['id']! as int) > since) n
      ].take(limit).toList();
      return _ok({
        'items': newer,
        'unread': news.where((n) => n['read'] == false).length,
        'cursor': newer.isEmpty ? '$since' : '${newer.first['id']}',
      });
    }
    if (path == '/encore/api/v1/notifications/read') {
      final raw = r.body.isEmpty
          ? const <String, Object?>{}
          : jsonDecode(r.body) as Map;
      final upTo = raw['upTo'] as int?;
      newsRead.add(upTo);
      for (final n in news) {
        if (upTo == null || (n['id']! as int) <= upTo) n['read'] = true;
      }
      return _ok({'unread': news.where((n) => n['read'] == false).length});
    }
    final refMatch = RegExp(r'^/encore/api/v1/refs/(sr_\w+)$').firstMatch(path);
    if (refMatch != null) {
      final ref = refs[refMatch.group(1)];
      return ref == null ? _error(404, 'not_found') : _ok(ref);
    }
    final entriesMatch =
        RegExp(r'^/encore/api/v1/playlists/(pl_\w+)/entries$').firstMatch(path);
    if (entriesMatch != null) return _entriesRoute(entriesMatch.group(1)!, r);
    final linkMatch =
        RegExp(r'^/encore/api/v1/playlists/(pl_\w+)/invite$').firstMatch(path);
    if (linkMatch != null && r.method == 'POST') {
      invitesMade++;
      return _ok({'code': 'AAAA-BBBB-CCCC', 'expiresAt': clockMs + 604800000},
          status: 201);
    }
    final orderMatch =
        RegExp(r'^/encore/api/v1/playlists/(pl_\w+)/order$').firstMatch(path);
    if (orderMatch != null) return _orderRoute(orderMatch.group(1)!, r);
    final playlistMatch =
        RegExp(r'^/encore/api/v1/playlists/(pl_\w+)$').firstMatch(path);
    if (playlistMatch != null) {
      return _playlistRoute(playlistMatch.group(1)!, r);
    }
    if (path.startsWith('/encore/api/v1/catalogue/')) return _catalogue(r);
    if (path == '/encore/api/v1/artist-photos') {
      final since = int.tryParse(r.uri.queryParameters['since'] ?? '0') ?? 0;
      artistPhotoCalls.add(since);
      final entries = artistPhotos.entries.toList();
      return _ok({
        'items': [
          for (final e in entries.skip(since))
            {
              'artistId': e.key,
              'state': e.value == null ? 'none' : 'photo',
              'photo': e.value,
            }
        ],
        'cursor': entries.length,
        'more': false,
        'reset': false,
      });
    }
    return _error(404, 'not_found');
  }

  // -------------------------------------------------------------- the catalogue (P2-12)

  /// The Host switched the catalogue off: every catalogue route answers 404 `catalogue_off`.
  bool catalogueOff = false;

  /// The server lists `playlist-edit` in `info` (it keeps a playlist's comment): false is an
  /// Encore server from before the description, whose PATCH ignores it.
  bool hasPlaylistEdit = true;

  /// The catalogue is resting: every route answers 503 `source_busy` with this `retryAfterMs`.
  int? catalogueRetryAfterMs;

  /// The catalogue route cannot be reached at all (a socket-level failure), while the rest of the server answers.
  bool catalogueUnreachable = false;

  /// What the catalogue knows (the server's shapes, docs/17): by id.
  final Map<String, Map<String, Object?>> catalogueArtists = {};
  final Map<String, Map<String, Object?>> catalogueAlbums = {};
  final Map<String, Map<String, Object?>> catalogueTracks = {};

  /// Genre id -> the chart the server answers (`tracks`, `artists`, `albums`).
  final Map<int, Map<String, Object?>> catalogueGenres = {};

  /// Every catalogue call the phone made, as `search`, `artists/1`, `albums/2`, `genres/152`, in order.
  final List<String> catalogueCalls = [];

  /// The photo this server settled for each artist (`null`: none); `info` lists `artist-photos` once there is any.
  final Map<String, String?> artistPhotos = {};

  /// The `since` of every `GET artist-photos`, in order.
  final List<int> artistPhotoCalls = [];

  /// `GET catalogue/artist`: library artist id to the catalogue artist it is, with how it was decided.
  final Map<String, (String, String)> libraryArtists = {};

  /// `info` lists the `catalogue` feature (false: an older server, or one whose Host switched it off).
  bool hasCatalogue = true;

  /// The rows whose text (any field, so an artist named in a song's credit
  /// counts too) holds [q]: what the catalogue's text search would find.
  List<Map<String, Object?>> _catalogueRows(
      Map<String, Map<String, Object?>> rows, String q) {
    final wanted = q.toLowerCase();
    return [
      for (final row in rows.values)
        if (row.values.any((v) => '$v'.toLowerCase().contains(wanted))) row
    ];
  }

  FakeResponse _catalogue(RecordedRequest r) {
    final path = r.uri.path.substring('/encore/api/v1/catalogue/'.length);
    catalogueCalls.add(path);
    if (catalogueUnreachable) return const FakeResponse.connectionError();
    if (catalogueOff) {
      return _error(404, 'not_found', details: {'reason': 'catalogue_off'});
    }
    final retry = catalogueRetryAfterMs;
    if (retry != null) {
      return FakeResponse.json({
        'error': {
          'code': 'source_busy',
          'message':
              'The catalogue is not answering just now. Try again in a little while.',
          'retryable': true,
          'retryAfterMs': retry,
          'details': <String, Object?>{},
        },
      }, status: 503);
    }
    if (path == 'search') {
      final q = r.uri.queryParameters['q'] ?? '';
      final types = (r.uri.queryParameters['types'] ?? 'artists,albums,tracks')
          .split(',');
      final limit = int.tryParse(r.uri.queryParameters['limit'] ?? '') ?? 8;
      return _ok({
        'query': q,
        if (types.contains('artists'))
          'artists': _catalogueRows(catalogueArtists, q).take(8).toList(),
        if (types.contains('albums'))
          'albums': _catalogueRows(catalogueAlbums, q).take(limit).toList(),
        if (types.contains('tracks'))
          'tracks': _catalogueRows(catalogueTracks, q).take(limit).toList(),
      });
    }
    if (path == 'artist') {
      final known =
          libraryArtists[r.uri.queryParameters['libraryArtistId'] ?? ''];
      final artist = known == null ? null : catalogueArtists[known.$1];
      if (known == null || artist == null) return _error(404, 'not_found');
      return _ok({
        'artist': artist,
        'identity': {'basis': known.$2, 'catalogueId': known.$1},
      });
    }
    if (path.startsWith('artists/')) {
      final id = path.substring('artists/'.length);
      final artist = catalogueArtists[id];
      if (artist == null) return _error(404, 'not_found');
      final parts =
          (r.uri.queryParameters['parts'] ?? 'popular,releases').split(',');
      return _ok({
        'artist': artist,
        if (parts.contains('popular'))
          'popular': [
            for (final t in catalogueTracks.values)
              if ((t['artists'] as List).any((a) => (a as Map)['id'] == id)) t
          ].take(10).toList(),
        if (parts.contains('releases'))
          'releases': [
            for (final a in catalogueAlbums.values)
              if ((a['artists'] as List).any((x) => (x as Map)['id'] == id)) a
          ],
      });
    }
    if (path.startsWith('albums/')) {
      final id = path.substring('albums/'.length);
      final album = catalogueAlbums[id];
      if (album == null) return _error(404, 'not_found');
      return _ok({
        'album': album,
        'tracks': [
          for (final t in catalogueTracks.values)
            if ((t['album'] as Map?)?['id'] == id) t
        ],
      });
    }
    if (path == 'genres') {
      return _ok({
        'genres': [
          {'id': '152', 'name': 'Rock'},
          {'id': '132', 'name': 'Pop'},
        ]
      });
    }
    if (path.startsWith('genres/')) {
      final id = int.tryParse(path.substring('genres/'.length));
      return _ok(catalogueGenres[id] ??
          const <String, Object?>{
            'tracks': <Object?>[],
            'artists': <Object?>[],
            'albums': <Object?>[],
          });
    }
    return _error(404, 'not_found');
  }

  static String _shape(String path) => path
      .replaceAll(RegExp(r'(sr|pl|pe)_\w+'), '{id}')
      .replaceFirst('/encore/api/v1/', '');

  int? _atOf(RecordedRequest r) {
    if (r.body.isEmpty) return null;
    final body = jsonDecode(r.body);
    return body is Map ? body['at'] as int? : null;
  }

  void _like(String ref, {int? atMs}) {
    if (likes.containsKey(ref)) return;
    likes[ref] = atMs ?? clockMs++;
    _touch('like', ref);
  }

  FakeResponse _importsRoot(RecordedRequest r) {
    if (r.method != 'POST') return _ok({'imports': importRows});
    final body = jsonDecode(r.body) as Map;
    final id = '${body['id']}';
    final again = importRows.where((i) => i['id'] == id).firstOrNull;
    if (again != null) {
      return _ok({'import': again, 'playlistId': again['playlistId']},
          status: 201);
    }
    final songs = body['songs'] is List
        ? [
            for (final s
                in (body['songs'] as List).cast<Map<String, Object?>>())
              ('${s['title']}', '${(s['artists'] as List).first}')
          ]
        : linkSongs;
    final made = [
      for (final (title, artist) in songs) refs[_resolveOne(title, artist)]!
    ];
    final liked = body['liked'] == true;
    String? playlistId;
    if (liked) {
      for (final ref in made) {
        _like(ref['id']! as String);
      }
    } else {
      playlistId = 'pl_${(++_importPlaylists).toString().padLeft(26, '0')}';
      addPlaylist(playlistId, '${body['name'] ?? 'Imported playlist'}',
          [for (final ref in made) ref['id']! as String]);
      playlists[playlistId]!['cover'] = linkPicture;
    }
    final row = <String, Object?>{
      'id': id,
      'source': body['source'] ?? 'youtube',
      'name': '${body['name'] ?? 'Imported playlist'}',
      'state': 'running',
      'playlistId': playlistId,
      'total': made.length,
      'matched': 0,
      'unmatched': 0,
      'pending': made.length,
      'kept': 0,
      'truncated': false,
      'createdAt': clockMs,
    };
    importRows.add(row);
    return _ok({'import': row, 'playlistId': playlistId}, status: 201);
  }

  int _importPlaylists = 0;

  String _resolveOne(String title, String artist) {
    final found = refs.values
        .where((r) =>
            '${r['title']}' == title &&
            ((r['artists'] as List).first as String) == artist)
        .firstOrNull;
    return found == null ? addRef(title, artist) : found['id']! as String;
  }

  FakeResponse _invitesRoot(RecordedRequest r) {
    if (r.method == 'POST') {
      final body = r.body.isEmpty
          ? const <String, Object?>{}
          : jsonDecode(r.body) as Map;
      final id = 'iv_${(++_inviteCount).toString().padLeft(26, '0')}';
      final row = <String, Object?>{
        'id': id,
        'role': body['role'] ?? 'member',
        'note': body['note'],
        'createdAt': clockMs,
        'expiresAt': clockMs + 7 * 24 * 3600 * 1000,
        'state': 'open',
        'usedBy': null,
        'usedAt': null,
      };
      inviteRows.add(row);
      return _ok({
        'invite': {...row, 'code': 'ABCD-EFGH-JK$_inviteCount'}
      }, status: 201);
    }
    return _ok({'items': inviteRows});
  }

  /// What `GET /server` says about this server: its key and the addresses it has (`('home', 'http://...')`).
  String? serverId;
  final List<(String, String)> addresses = [];

  List<(String, String, Map<String, dynamic>)> _asked(RecordedRequest r) {
    final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
    return [
      for (final g in (body['groups'] as List? ?? const []))
        ('${(g as Map)['kind']}', '${g['id']}', g.cast<String, dynamic>()),
    ];
  }

  List<Map<String, Object?>> _answerFor(
          List<(String, String, Object?)> asked) =>
      [
        for (final (kind, id, _) in asked)
          if (keepGroups['$kind:$id'] != null) keepGroups['$kind:$id']!,
      ];

  FakeResponse _keepWatch(RecordedRequest r) {
    if (!hasKeep) return _error(404, 'not_found');
    final asked = _asked(r);
    keepWatches.add([for (final (k, i, _) in asked) '$k:$i']);
    keepWatchDevices.add(r.headers['x-encore-device']);
    return _ok({'groups': _answerFor(asked), 'youtube': keepYoutube});
  }

  FakeResponse _keepProgress(RecordedRequest r) {
    if (!hasKeep || !hasKeepProgress) return _error(404, 'not_found');
    if (failProgress) return _error(500, 'internal');
    final asked = _asked(r);
    keepProgresses.add([for (final (k, i, _) in asked) '$k:$i']);
    return _ok({'groups': _answerFor(asked), 'youtube': keepYoutube});
  }

  FakeResponse _keepAsk(RecordedRequest r) {
    if (!hasKeep || !hasKeepAsk) return _error(404, 'not_found');
    final asked = _asked(r);
    keepAsks.add([for (final (k, i, _) in asked) '$k:$i']);
    final groups = _answerFor(asked);
    return _ok({
      'asked': groups.fold<int>(0, (n, g) => n + ((g['queued'] as int? ?? 0))),
      'groups': groups,
      'youtube': keepYoutube,
    });
  }

  FakeResponse _keepRetry(RecordedRequest r) {
    if (!hasKeep) return _error(404, 'not_found');
    final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
    final key = '${body['kind']}:${body['id']}';
    final group = keepGroups[key];
    if (group == null) return _error(404, 'not_found');
    keepRetries.add(key);
    return _ok({
      'retried': group['retryable'] ?? 0,
      'group': group,
      'youtube': keepYoutube,
    });
  }

  FakeResponse _info() => _ok({
        'apiVersion': '1.0',
        'minAppVersion': '0.1.0',
        'serverVersion': '0.1.0',
        'name': 'Fake Encore',
        'features': [
          'library',
          'playback',
          if (hasPlaybackClaim) 'playback-claim',
          'live',
          'refs',
          if (hasDeviceAuth) 'device-auth',
          if (hasUnavailableIds) 'unavailable-ids',
          if (hasMyPlays) 'my-plays',
          if (hasKeep) 'keep',
          if (hasKeep && hasKeepAsk) 'keep-ask',
          if (hasKeep && hasImportKept) 'import-kept',
          if (hasCatalogue) 'catalogue',
          if (artistPhotos.isNotEmpty) 'artist-photos',
          if (hasPlaylistEdit) 'playlist-edit',
          if (hasSharedPlaylists) 'shared-playlists',
          if (hasRecs) 'recs',
        ],
        'youtube': {'state': youtubeState, 'resumesInSec': 0},
        'catalogue': {
          'state': catalogueRetryAfterMs != null
              ? 'resting'
              : (catalogueOff ? 'off' : 'ok'),
          'resumesInSec': (catalogueRetryAfterMs ?? 0) ~/ 1000,
        },
      });

  FakeResponse _resolve(RecordedRequest r) {
    final songs = (jsonDecode(r.body) as Map)['songs'] as List;
    // Like the real server (`parse_item`): one song with no title or no artist refuses the WHOLE request.
    for (final s in songs.cast<Map<String, Object?>>()) {
      final title = '${s['title'] ?? ''}';
      final artists = [
        for (final a in (s['artists'] as List? ?? const []))
          if ('$a'.trim().isNotEmpty) '$a'
      ];
      if (title.trim().isEmpty || artists.isEmpty) {
        return _error(400, 'validation');
      }
    }
    final items = <Map<String, Object?>>[];
    for (final s in songs.cast<Map<String, Object?>>()) {
      final title = '${s['title']}';
      final artists = [
        for (final a in (s['artists'] as List? ?? const [])) '$a'
      ];
      final artist = artists.isEmpty ? '' : artists.first;
      final duration = s['durationMs'] as int?;
      final found = refs.values.where((ref) {
        final same = ('${ref['title']}'.toLowerCase() == title.toLowerCase()) &&
            (((ref['artists'] as List).first as String).toLowerCase() ==
                artist.toLowerCase());
        final d = ref['durationMs'] as int?;
        return same &&
            (duration == null || d == null || (duration - d).abs() <= 3000);
      }).firstOrNull;
      if (found != null) {
        final mark = unavailableOnRefs ? _unavailableOf(title) : null;
        items.add(mark == null ? found : {...found, 'unavailable': mark});
      } else {
        final id = addRef(title, artist,
            album: s['album'] as String?,
            durationMs: duration ?? 200000,
            videoId: s['videoId'] as String?);
        refs[id]!['coverUrl'] = s['coverUrl'];
        refs[id]!['isrc'] = s['isrc'];
        items.add(refs[id]!);
      }
    }
    return _ok({
      'items': answerEmptyId
          ? [
              for (final i in items) {...i, 'id': ''}
            ]
          : items
    });
  }

  FakeResponse _changes(RecordedRequest r) {
    if (failChanges) return _error(500, 'internal');
    final fixed = changesAnswer;
    if (fixed != null) return _ok(fixed);
    final since = int.parse(r.param('since') ?? '0');
    final after = _log.where((e) => e.seq > since).toList();
    final touched = after.take(changesPageSize ?? after.length).toList();
    final cursor = touched.isEmpty ? since : touched.last.seq;
    final targets = <String, Set<String>>{};
    for (final e in touched) {
      targets.putIfAbsent(e.kind, () => {}).add(e.target);
    }
    final likeItems = [
      for (final ref in (targets['like'] ?? const <String>{}).toList()..sort())
        {'ref': ref, 'at': likes[ref], 'removed': !likes.containsKey(ref)},
    ];
    final playlistItems = [
      for (final id
          in (targets['playlist'] ?? const <String>{}).toList()..sort())
        if (playlists.containsKey(id)) _playlistJson(id),
    ];
    final entryItems = <Map<String, Object?>>[];
    for (final id in (targets['entry'] ?? const <String>{}).toList()..sort()) {
      for (final list in entries.values) {
        for (final e in list) {
          if (e['id'] == id) entryItems.add(e);
        }
      }
      // A purged entry: no row, but the log names it, and the feed says which playlist it was in (never its song).
      final purgedFrom = _purgedEntries[id];
      if (purgedFrom != null) {
        entryItems.add({'id': id, 'playlist': purgedFrom, 'deleted': true});
      }
    }
    final wanted = <String>{
      for (final l in likeItems)
        if (l['removed'] == false) l['ref']! as String,
      for (final e in entryItems)
        if (e['deleted'] == false) e['ref']! as String,
    };
    return _ok({
      'refs': [for (final id in wanted.toList()..sort()) refs[id]!],
      'likes': likeItems,
      // The releases saved with `PUT /saved-albums/{id}`: the feed names them (their songs are not in it, as on the real server).
      'savedAlbums': [
        for (final id in savedReleases.keys)
          {'id': id, 'at': 1, 'removed': false},
      ],
      'follows': const <Object?>[],
      'playlists': playlistItems,
      'entries': entryItems,
      'cursor': '$cursor',
      'more': after.length > touched.length,
    });
  }

  FakeResponse _files(RecordedRequest r) {
    final fixed = filesAnswer;
    if (fixed != null) {
      mergesSinceSeen.add(r.param('mergesSince'));
      goneSinceSeen.add(r.param('goneSince'));
      return _ok(fixed);
    }
    final since = int.parse(r.param('since') ?? '0');
    final limit = int.parse(r.param('limit') ?? '500');
    final latest = <String, int>{};
    for (final e in _fileLog.where((e) => e.seq > since)) {
      latest[e.ref] = e.seq;
    }
    final ordered = latest.entries.toList()
      ..sort((a, b) => a.value.compareTo(b.value));
    final page = ordered.take(limit).toList();
    final cursor = page.isEmpty ? since : page.last.value;
    final mergesSince = r.param('mergesSince');
    mergesSinceSeen.add(mergesSince);
    final after = mergesSince == null
        ? const <({int seq, String from, String into})>[]
        : mergeLog.where((m) => m.seq > int.parse(mergesSince)).toList();
    final mergePage = after.take(limit).toList();
    final goneSince = r.param('goneSince');
    goneSinceSeen.add(goneSince);
    final goneAfter = goneSince == null
        ? const <({int seq, String id})>[]
        : goneLog.where((g) => g.seq > int.parse(goneSince)).toList();
    final gonePage = goneAfter.take(limit).toList();
    return _ok({
      'refs': [
        for (final e in page)
          if (refs.containsKey(e.key)) refs[e.key]!
      ],
      'cursor': '$cursor',
      'more': ordered.length > page.length,
      if (hasMerges) ...{
        'merges': [
          for (final m in mergePage)
            {'from': m.from, 'into': m.into, 'seq': m.seq}
        ],
        'mergesCursor':
            '${mergePage.isEmpty ? int.parse(mergesSince ?? '0') : mergePage.last.seq}',
        'mergesMore': after.length > mergePage.length,
      },
      if (hasGone) ...{
        'gone': [
          for (final g in gonePage) {'id': g.id, 'seq': g.seq}
        ],
        'goneCursor':
            '${gonePage.isEmpty ? int.parse(goneSince ?? '0') : gonePage.last.seq}',
        'goneMore': goneAfter.length > gonePage.length,
      },
    });
  }

  /// `GET me/plays?limit=&cursor=`: what `POST plays` stored, newest first, cut at `(at, id)` like the real server (docs/17).
  FakeResponse _myPlays(RecordedRequest r) {
    if (!hasMyPlays) return _error(404, 'not_found');
    if (failMyPlays) return _error(500, 'internal');
    final query = r.uri.queryParameters;
    final limit = (int.tryParse(query['limit'] ?? '') ?? 500).clamp(1, 500);
    final cursor = query['cursor'];
    myPlaysCursors.add(cursor);
    final sorted = [...plays]..sort((a, b) {
        final byAt = (b['at'] as int).compareTo(a['at'] as int);
        return byAt != 0
            ? byAt
            : (b['id'] as String).compareTo(a['id'] as String);
      });
    var rest = sorted;
    if (cursor != null) {
      final split = cursor.indexOf(':');
      final at = int.parse(cursor.substring(0, split));
      final id = cursor.substring(split + 1);
      rest = [
        for (final p in sorted)
          if ((p['at'] as int) < at ||
              ((p['at'] as int) == at && (p['id'] as String).compareTo(id) < 0))
            p
      ];
    }
    final page = rest.take(limit).toList();
    return _ok({
      'items': [
        for (final p in page)
          {
            'id': p['id'],
            'ref': p['ref'],
            'at': p['at'],
            'msPlayed': p['msPlayed'],
            'context': p['context'],
          }
      ],
      'nextCursor': stuckCursor ??
          (rest.length > limit
              ? '${page.last['at']}:${page.last['id']}'
              : null),
    });
  }

  FakeResponse _plays(RecordedRequest r) {
    final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
    if (!plays.any((p) => p['id'] == body['id'])) plays.add(body);
    return _ok({'stored': true});
  }

  Map<String, Object?> _playlistJson(String id) => {
        ...playlists[id]!,
        'entries': <Object?>[],
      };

  FakeResponse _playlistsRoot(RecordedRequest r) {
    if (r.method == 'GET') {
      return _ok({
        'items': [for (final id in playlists.keys) _playlistJson(id)]
      });
    }
    final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
    final id = body['id'] as String;
    if (!playlists.containsKey(id)) {
      playlists[id] = {
        'id': id,
        'name': body['name'],
        'comment': body['comment'],
        'cover': null,
        'collaborative': false,
        'createdAt': clockMs,
        'updatedAt': clockMs,
        'deleted': false,
      };
      entries[id] = [];
      _touch('playlist', id);
    }
    return _ok({'changed': true, 'cursor': '$_seq'}, status: 201);
  }

  FakeResponse _playlistRoute(String id, RecordedRequest r) {
    final playlist = playlists[id];
    if (playlist == null) return _error(404, 'not_found');
    if (r.method == 'PATCH') {
      final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
      if (body.containsKey('name')) playlist['name'] = body['name'];
      // A server from before the description ignores it, as the real old one does with a field it does not know.
      if (hasPlaylistEdit && body.containsKey('comment')) {
        playlist['comment'] = body['comment'];
      }
      _touch('playlist', id);
    } else if (r.method == 'DELETE') {
      playlist['deleted'] = true;
      _touch('playlist', id);
    }
    return _ok({'changed': true, 'cursor': '$_seq'});
  }

  FakeResponse _entriesRoute(String playlistId, RecordedRequest r) {
    final list = entries[playlistId];
    if (list == null || playlists[playlistId]!['deleted'] == true) {
      return _error(404, 'not_found');
    }
    final body = (jsonDecode(r.body) as Map).cast<String, Object?>();
    if (r.method == 'POST') {
      final songs = (body['songs'] as List).cast<Map<String, Object?>>();
      // Like the real server: after the playlist, a song it does not know is refused, and the answer names it.
      for (final s in songs) {
        if (!refs.containsKey(s['ref'])) {
          return FakeResponse.json(
            {
              'error': {
                'code': 'not_found',
                'message': 'A song in that list is not known to this server.',
                'retryable': false,
                'retryAfterMs': null,
                'details': {'ref': s['ref']},
              },
            },
            status: 404,
          );
        }
      }
      final live = list.where((e) => e['deleted'] == false).toList();
      var low = live.isEmpty ? 0.0 : live.last['position']! as double;
      for (final s in songs) {
        if (list.any((e) => e['id'] == s['id'])) continue;
        low += 1;
        final entry = {
          'id': s['id'],
          'playlist': playlistId,
          'ref': s['ref'],
          'position': low,
          'addedAt': clockMs++,
          'deleted': false,
        };
        list.add(entry);
        _touch('entry', '${s['id']}');
      }
      _touch('playlist', playlistId);
      return _ok({'added': const <Object?>[], 'cursor': '$_seq'}, status: 201);
    }
    final ids = (body['entryIds'] as List).cast<String>();
    for (final e in list) {
      if (ids.contains(e['id']) && e['deleted'] == false) {
        e['deleted'] = true;
        _touch('entry', e['id']! as String);
      }
    }
    _touch('playlist', playlistId);
    return _ok({'removed': ids, 'cursor': '$_seq'});
  }

  FakeResponse _orderRoute(String playlistId, RecordedRequest r) {
    final list = entries[playlistId];
    if (list == null) return _error(404, 'not_found');
    final ids =
        ((jsonDecode(r.body) as Map)['entryIds'] as List).cast<String>();
    var position = 0.0;
    for (final id in ids) {
      final entry =
          list.firstWhere((e) => e['id'] == id, orElse: () => const {});
      if (entry.isEmpty) continue;
      entry['position'] = ++position;
      _touch('entry', id);
    }
    _touch('playlist', playlistId);
    return _ok({'cursor': '$_seq'});
  }

  // -------------------------------------------------------------- answers

  FakeResponse _ok(Object body, {int status = 200}) {
    final map = {...(body as Map<String, Object?>), 'serverTime': clockMs};
    return FakeResponse.json(map, status: status);
  }

  FakeResponse _playbackOk(Map<String, Object?> body) =>
      playbackHasServerTime ? _ok(body) : FakeResponse.json(body);

  FakeResponse _error(int status, String code,
          {Map<String, Object?> details = const {}}) =>
      FakeResponse.json({
        'error': {
          'code': code,
          'message': 'A sentence.',
          'retryable': false,
          'retryAfterMs': null,
          'details': details
        },
      }, status: status);
}
