/// A Jam as an Encore server sends it (docs/tasks/P4-full-feature-set.md "P4-02 · The contract"; feature `jam`). The server's state is the
/// truth: the app reads it and applies no rules of its own (B-20). Parsed from the server's real answers (`test/fixtures/server/jam.json`).
library;

import 'package:meta/meta.dart';

import '../api/opensubsonic/json_read.dart';

/// A person or a device, named with its server (a guest from another server is somebody else, whatever its id).
@immutable
class JamIdent {
  const JamIdent(this.server, this.id);

  final String server;
  final String id;

  static JamIdent? fromJson(Object? json) {
    final map = readMap(json);
    final server = readString(map?['server']);
    final id = readString(map?['id']);
    return server == null || id == null ? null : JamIdent(server, id);
  }

  Map<String, Object?> toJson() => {'server': server, 'id': id};

  @override
  bool operator ==(Object other) =>
      other is JamIdent && other.server == server && other.id == id;

  @override
  int get hashCode => Object.hash(server, id);

  @override
  String toString() => 'JamIdent($id)';
}

/// What a device says it can do: no rule reads what kind of device it is.
@immutable
class JamCan {
  const JamCan({this.nudge = false, this.volume = false});

  /// It can change its speed a little to stay in step (without it, it only seeks).
  final bool nudge;
  final bool volume;

  Map<String, Object?> toJson() => {'nudge': nudge, 'volume': volume};
}

@immutable
class JamDevice {
  const JamDevice({
    required this.device,
    required this.name,
    required this.plays,
    required this.ready,
    this.can = const JamCan(),
  });

  final JamIdent device;
  final String name;

  /// It is meant to make sound.
  final bool plays;

  /// It can start sound without a tap.
  final bool ready;
  final JamCan can;

  static JamDevice? fromJson(Object? json) {
    final map = readMap(json);
    final device = JamIdent.fromJson(map?['device']);
    if (map == null || device == null) return null;
    final can = readMap(map['can']);
    return JamDevice(
      device: device,
      name: readString(map['name']) ?? 'A device',
      plays: readBool(map['plays']),
      ready: readBool(map['ready']),
      can: JamCan(
          nudge: readBool(can?['nudge']), volume: readBool(can?['volume'])),
    );
  }
}

@immutable
class JamMember {
  const JamMember({
    required this.person,
    required this.name,
    required this.isHost,
    required this.devices,
  });

  final JamIdent person;
  final String name;
  final bool isHost;
  final List<JamDevice> devices;

  static JamMember? fromJson(Object? json) {
    final map = readMap(json);
    final person = JamIdent.fromJson(map?['person']);
    if (map == null || person == null) return null;
    final devices = [
      for (final d in readObjectList(map['devices'])) JamDevice.fromJson(d)
    ];
    if (devices.contains(null)) return null;
    return JamMember(
      person: person,
      name: readString(map['name']) ?? 'Somebody',
      isHost: readString(map['role']) == 'host',
      devices: devices.cast(),
    );
  }
}

/// What a song in a Jam is, as the server that added it describes it.
@immutable
class JamSong {
  const JamSong({
    required this.title,
    required this.artists,
    this.album,
    this.durationMs,
    this.isrc,
    this.mbid,
    this.ytmVideoId,
    this.originServer,
    this.originRef,
  });

  final String title;
  final List<String> artists;
  final String? album;
  final int? durationMs;
  final String? isrc;
  final String? mbid;
  final String? ytmVideoId;

  /// Whose ref it was first: a server that relays the Jam gives the entry a ref of its own.
  final String? originServer;
  final String? originRef;

  String? get artist => artists.isEmpty ? null : artists.first;

  static JamSong fromJson(Object? json) {
    final map = readMap(json) ?? const <String, dynamic>{};
    final origin = readMap(map['origin']);
    return JamSong(
      title: readString(map['title']) ?? 'A song',
      artists: readStringList(map['artists']),
      album: readString(map['album']),
      durationMs: readInt(map['durationMs']),
      isrc: readString(map['isrc']),
      mbid: readString(map['mbid']),
      ytmVideoId: readString(map['ytmVideoId']),
      originServer: readString(origin?['server']),
      originRef: readString(origin?['ref']),
    );
  }
}

/// One place in the Jam's list. [entry] is never used again in that Jam; [ref] is this server's id of the song.
@immutable
class JamEntry {
  const JamEntry({
    required this.entry,
    required this.ref,
    required this.addedBy,
    required this.song,
  });

  final int entry;
  final String ref;
  final JamIdent addedBy;
  final JamSong song;

  static JamEntry? fromJson(Object? json) {
    final map = readMap(json);
    final entry = readInt(map?['entry']);
    final ref = readString(map?['ref']);
    final addedBy = JamIdent.fromJson(map?['addedBy']);
    if (map == null || entry == null || ref == null || addedBy == null) {
      return null;
    }
    return JamEntry(
        entry: entry,
        ref: ref,
        addedBy: addedBy,
        song: JamSong.fromJson(map['song']));
  }
}

enum JamRepeat { off, all, one }

/// The whole Jam, always whole.
@immutable
class JamSnapshot {
  const JamSnapshot({
    required this.id,
    required this.rev,
    required this.transportRev,
    required this.ended,
    required this.closed,
    required this.members,
    required this.queue,
    required this.index,
    required this.playing,
    required this.anchorServerMs,
    required this.anchorPosMs,
    required this.repeat,
    required this.oneDevice,
    required this.volume,
    this.codeRev = 0,
  });

  final String id;

  /// Orders the snapshots of THIS Jam only.
  final int rev;
  final int transportRev;
  final bool ended;

  /// Closed to newcomers.
  final bool closed;
  final List<JamMember> members;
  final List<JamEntry> queue;
  final int index;
  final bool playing;

  /// At the server's time [anchorServerMs] the current song was at [anchorPosMs].
  final int anchorServerMs;
  final int anchorPosMs;
  final JamRepeat repeat;

  /// The one device that sounds ("one room"); `null` when everyone who plays does.
  final JamIdent? oneDevice;
  final int volume;

  /// How many times the Jam's code has been replaced: a code made before the last time no longer lets anybody in.
  final int codeRev;

  /// `null` for anything that is not a whole snapshot: half a Jam shown is worse than none.
  static JamSnapshot? fromJson(Object? json) {
    final map = readMap(json);
    if (map == null) return null;
    final id = readString(map['id']);
    final rev = readInt(map['rev']);
    final transportRev = readInt(map['transportRev']);
    final index = readInt(map['index']);
    final anchor = readMap(map['anchor']);
    final at = readInt(anchor?['serverMs']);
    final pos = readInt(anchor?['posMs']);
    final output = readMap(map['output']);
    final mode = readString(output?['mode']);
    final chosen = mode == 'one' ? JamIdent.fromJson(output?['device']) : null;
    if (id == null ||
        rev == null ||
        transportRev == null ||
        index == null ||
        at == null ||
        pos == null ||
        map['members'] is! List ||
        map['queue'] is! List ||
        (mode != 'everyone' && chosen == null)) {
      return null;
    }
    final members = [
      for (final m in readObjectList(map['members'])) JamMember.fromJson(m)
    ];
    final queue = [
      for (final e in readObjectList(map['queue'])) JamEntry.fromJson(e)
    ];
    if (members.contains(null) || queue.contains(null)) return null;
    return JamSnapshot(
      id: id,
      rev: rev,
      transportRev: transportRev,
      ended: readBool(map['ended']),
      closed: readBool(map['closed']),
      members: members.cast(),
      queue: queue.cast(),
      index: index,
      playing: readBool(map['playing']),
      anchorServerMs: at,
      anchorPosMs: pos,
      repeat: switch (readString(map['repeat'])) {
        'all' => JamRepeat.all,
        'one' => JamRepeat.one,
        _ => JamRepeat.off,
      },
      oneDevice: chosen,
      volume: readInt(map['volume']) ?? 100,
      codeRev: readInt(map['codeRev']) ?? 0,
    );
  }

  JamEntry? get current =>
      index >= 0 && index < queue.length ? queue[index] : null;

  /// Where the current song is at the server's time [serverNowMs].
  int positionAt(int serverNowMs) {
    if (!playing) return anchorPosMs;
    final at = anchorPosMs + serverNowMs - anchorServerMs;
    return at < 0 ? 0 : at;
  }

  /// The devices that make sound, as the server works it out: in "everyone", each attached device that plays and is ready; in "one room",
  /// that device only.
  List<JamIdent> get sounding {
    if (ended) return const [];
    return [
      for (final m in members)
        for (final d in m.devices)
          if (d.plays &&
              d.ready &&
              (oneDevice == null || d.device == oneDevice))
            d.device,
    ];
  }

  /// The member who has this device attached.
  JamMember? memberWith(String deviceId) {
    for (final m in members) {
      for (final d in m.devices) {
        if (d.device.id == deviceId) return m;
      }
    }
    return null;
  }

  JamDevice? device(String deviceId) {
    for (final m in members) {
      for (final d in m.devices) {
        if (d.device.id == deviceId) return d;
      }
    }
    return null;
  }

  bool sounds(String deviceId) => sounding.any((d) => d.id == deviceId);

  /// The name of whoever added [entry], while they are still in the Jam.
  String? addedByName(JamEntry entry) {
    for (final m in members) {
      if (m.person == entry.addedBy) return m.name;
    }
    return null;
  }
}

/// What the server answers to a Jam call: the Jam (or none), whether this device is attached to it, and the code when it was made.
@immutable
class JamAnswer {
  const JamAnswer(
      {required this.jam,
      required this.attached,
      this.you,
      this.code,
      this.serverTime});

  final JamSnapshot? jam;
  final bool attached;

  /// The person who asked.
  final JamIdent? you;
  final String? code;
  final int? serverTime;

  static JamAnswer? fromJson(Object? json) {
    final map = readMap(json);
    if (map == null || !map.containsKey('jam')) return null;
    final jam = JamSnapshot.fromJson(map['jam']);
    if (jam == null && map['jam'] != null) return null;
    return JamAnswer(
      jam: jam,
      attached: readBool(map['attached']),
      you: JamIdent.fromJson(map['you']),
      code: readString(map['code']),
      serverTime: readInt(map['serverTime']),
    );
  }
}

enum JamEndReason { hostLeft, removed, idle, left }

/// A live-channel message of a Jam.
sealed class JamFrame {
  const JamFrame();

  /// `null` for a message that is not a Jam's, or one that cannot be read.
  static JamFrame? of(String type, Map<String, dynamic> data) {
    switch (type) {
      case 'jam.state':
        final jam = JamSnapshot.fromJson(data['state']);
        return jam == null ? null : JamStateFrame(jam);
      case 'jam.ended':
        final id = readString(data['id']);
        if (id == null) return null;
        return JamEndedFrame(
            id,
            switch (readString(data['why'])) {
              'removed' => JamEndReason.removed,
              'idle' => JamEndReason.idle,
              'left' => JamEndReason.left,
              _ => JamEndReason.hostLeft,
            });
      case 'jam.clock':
        final t0 = data['t0'];
        final server = readInt(data['serverMs']);
        return t0 is! num || server == null
            ? null
            : JamClockFrame(t0.toInt(), server);
      default:
        return null;
    }
  }
}

class JamStateFrame extends JamFrame {
  const JamStateFrame(this.jam);
  final JamSnapshot jam;
}

class JamEndedFrame extends JamFrame {
  const JamEndedFrame(this.id, this.why);
  final String id;
  final JamEndReason why;
}

class JamClockFrame extends JamFrame {
  const JamClockFrame(this.t0, this.serverMs);
  final int t0;
  final int serverMs;
}
