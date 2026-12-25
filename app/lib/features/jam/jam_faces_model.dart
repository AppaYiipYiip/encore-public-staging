/// Where the faces of a Jam are, and how they get there (P4-26). No widgets here: the page draws what this says.
library;

import 'dart:math' as math;

import 'package:characters/characters.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter/painting.dart';

import '../../data/jam/jam_models.dart';

/// The friends' colours. Bright on purpose: two of them laid over each other must still be a colour, not mud.
const List<Color> kJamColours = [
  Color(0xFFFF7A6B), // coral
  Color(0xFF45BFFF), // sky
  Color(0xFFFFCF4D), // sun
  Color(0xFFB78BFF), // violet
  Color(0xFF2FE39A), // mint
  Color(0xFFFF77C3), // pink
  Color(0xFFFF9A3D), // orange
  Color(0xFF7C91FF), // blue
];

/// The same number on every phone and after every restart, which `hashCode` does not promise (FNV-1a).
int _stableHash(String text) {
  var hash = 0x811c9dc5;
  for (final unit in text.codeUnits) {
    hash = ((hash ^ unit) * 0x01000193) & 0xffffffff;
  }
  return hash;
}

double _hueGap(Color a, Color b) {
  final gap = (HSLColor.fromColor(a).hue - HSLColor.fromColor(b).hue).abs();
  return gap > 180 ? 360 - gap : gap;
}

/// Who has which colour in a Jam. A person's colour comes from who they are, is moved along when somebody already there has one like it,
/// and then stays theirs for as long as the app runs, whoever comes and goes.
class JamColourBook {
  final Map<String, Map<JamIdent, Color>> _jams = {};

  Map<JamIdent, Color> of(JamSnapshot jam) {
    final book = _jams.putIfAbsent(jam.id, () => {});
    final here = {for (final m in jam.members) m.person};
    final taken = [
      for (final e in book.entries)
        if (here.contains(e.key)) e.value
    ];
    for (final m in jam.members) {
      if (book.containsKey(m.person)) continue;
      final start = _stableHash('${m.person.server}/${m.person.id}');
      // Three at a time goes through all eight and jumps to a different part of the wheel.
      final order = [
        for (var i = 0; i < kJamColours.length; i++)
          kJamColours[(start + i * 3) % kJamColours.length]
      ];
      final colour = order.firstWhere(
        (c) => taken.every((t) => _hueGap(c, t) >= 50),
        orElse: () => order.firstWhere((c) => !taken.contains(c),
            orElse: () => order.first),
      );
      book[m.person] = colour;
      taken.add(colour);
    }
    return Map.unmodifiable(book);
  }
}

/// The letters on each face: one, or two where one would name two people ("Sa" and "Sm").
Map<JamIdent, String> jamInitials(List<JamMember> members) {
  String first(String name, int n) {
    final letters = name.trim().characters.take(n).toString();
    if (letters.isEmpty) return '?';
    return letters.characters.first.toUpperCase() +
        letters.characters.skip(1).toString().toLowerCase();
  }

  final ones = <String, int>{};
  for (final m in members) {
    ones.update(first(m.name, 1), (n) => n + 1, ifAbsent: () => 1);
  }
  return {
    for (final m in members)
      m.person: first(m.name, ones[first(m.name, 1)]! > 1 ? 2 : 1),
  };
}

/// Above this, a Jam is a crowd: some faces and a number.
const int kJamAllFaces = 7;
const int kJamCrowdFaces = 6;

/// Whose faces are drawn: everybody; in a crowd the person themself, the host and the newest (who must be seen coming in).
List<JamMember> jamFacesShown(List<JamMember> members, JamIdent? me) {
  if (members.length <= kJamAllFaces) return members;
  final keep = <JamIdent>{
    for (final m in members)
      if (m.person == me || m.isHost) m.person
  };
  for (final m in members.reversed) {
    if (keep.length >= kJamCrowdFaces) break;
    keep.add(m.person);
  }
  return [
    for (final m in members)
      if (keep.contains(m.person)) m
  ];
}

/// The "+4" in a crowd has a place in the ring like a face.
const JamIdent kJamMore = JamIdent('', '+');

class FaceBody {
  FaceBody(this.person, this.pos);

  final JamIdent person;
  String name = '';
  String initials = '';
  Color colour = kJamColours.first;

  /// Its middle, in the stage.
  Offset pos;
  double scale = 0;
  bool leaving = false;
  double gone = 0;
}

/// A ring of bubbles where somebody has just arrived or left.
class Splash {
  Splash(this.at, this.colour, {required this.arriving});

  Offset at;
  final Color colour;
  final bool arriving;
  double age = 0;
  static const double life = 1.1;
}

/// Everything that moves on the stage.
class JamStageModel extends ChangeNotifier {
  Size _size = Size.zero;
  final Map<JamIdent, FaceBody> bodies = {};
  final List<Splash> splashes = [];

  /// The people in the order of the ring.
  List<JamIdent> _ring = const [];

  /// The colours that flow behind: one per person, in the Jam's order.
  List<Color> colours = const [];

  /// How far the slow turning has got, in seconds of movement.
  double flow = 0;
  double speed = 0;
  bool playing = false;

  /// Animations are off: everything is where it belongs, at once.
  bool still = false;

  bool hidden = false;
  Offset drag = Offset.zero;
  bool dragging = false;
  Offset _away = const Offset(0, 1);

  Size get size => _size;
  List<JamIdent> get ring => _ring;

  /// Kept free at the top for "Nina joined", so it covers nobody.
  static const double saidBand = 36;

  double get coverSide => math.min(148, _size.height * 0.48);
  Offset get centre =>
      Offset(_size.width / 2, saidBand + (_size.height - saidBand) / 2 - 4);

  /// Below this height (a phone on its side) the faces shrink with the stage.
  static const double _low = 280;

  double get faceSide {
    final side = switch (_ring.length) {
      <= 2 => 72.0,
      <= 5 => 56.0,
      _ => 48.0,
    };
    if (_size.height >= _low) return side;
    return math.min(side, _size.height * (_ring.length <= 2 ? 0.24 : 0.17));
  }

  /// Where the [i]th face of the ring belongs now.
  Offset slot(int i) {
    final n = _ring.length;
    final c = centre;
    final cover = coverSide / 2;
    double bob(double phase) => math.sin(flow * 1.5 + phase) * 4;
    // On the cover's lower edge, and never so low that the name under a face leaves the stage (20 for the name, 4 of bobbing,
    // 6 of leaning).
    final low = math.min(c.dy + cover + 20, _size.height - faceSide / 2 - 30);
    if (n == 1) return Offset(c.dx, low + bob(0));
    if (n == 2) {
      // Two together, leaning on each other: they sway as a pair.
      final side = i == 0 ? -1.0 : 1.0;
      final lean = math.sin(flow * 0.9) * 0.16;
      final apart = faceSide / 2;
      return Offset(
        c.dx + side * apart * math.cos(lean) + math.sin(flow * 0.45) * 14,
        low + side * apart * math.sin(lean) + bob(i * math.pi),
      );
    }
    final turn = flow * 2 * math.pi / 56;
    final a = -math.pi / 2 + 2 * math.pi * i / n + turn;
    return Offset(
      c.dx + _reach.width * math.cos(a),
      c.dy + _reach.height * math.sin(a) + bob(i * 2.1),
    );
  }

  /// How far from the middle the ring goes, with room for the name under the lowest face.
  Size get _reach {
    final side = faceSide;
    return Size(
      math.min(_size.width / 2 - side / 2 - 18, coverSide / 2 + 68),
      // The name takes 20 under the lowest face, and the bobbing 4.
      math.min(_size.height - centre.dy - side / 2 - 26,
          centre.dy - saidBand - side / 2),
    );
  }

  /// A step from [from] towards [to] round the cover, never across it.
  Offset _round(Offset from, Offset to, double t) {
    final c = centre;
    final reach = _reach;
    Offset polar(Offset p) {
      final x = (p.dx - c.dx) / reach.width;
      final y = (p.dy - c.dy) / reach.height;
      return Offset(math.atan2(y, x), math.sqrt(x * x + y * y));
    }

    final a = polar(from);
    final b = polar(to);
    var turn = b.dx - a.dx;
    if (turn > math.pi) turn -= 2 * math.pi;
    if (turn < -math.pi) turn += 2 * math.pi;
    final angle = a.dx + turn * t;
    final far = a.dy + (b.dy - a.dy) * t;
    return c +
        Offset(math.cos(angle) * reach.width * far,
            math.sin(angle) * reach.height * far);
  }

  /// The nearest way out of the stage from [p].
  Offset _outside(Offset p) {
    final left = p.dx < _size.width / 2;
    return Offset(left ? -60 : _size.width + 60, p.dy + 30);
  }

  set stageSize(Size next) {
    if (next == _size) return;
    final first = _size == Size.zero;
    _size = next;
    if (first) {
      for (var i = 0; i < _ring.length; i++) {
        final body = bodies[_ring[i]]!;
        // Opening the page: the faces pop up where they are, a little towards the middle.
        body.pos = still ? slot(i) : Offset.lerp(slot(i), centre, 0.35)!;
      }
    }
    if (still) snap();
  }

  /// The Jam now has these [people] in the ring. [arrived] and [left] are who came and went since the last time; the rest of a change
  /// (a face making room for another in a crowd) happens without a splash.
  void show(
    List<({JamIdent person, String name, String initials, Color colour})>
        people,
    List<Color> flowing, {
    Set<JamIdent> arrived = const {},
    Set<JamIdent> left = const {},
  }) {
    colours = flowing;
    _ring = [for (final p in people) p.person];
    final wanted = {..._ring};
    for (final body in bodies.values) {
      if (wanted.contains(body.person) || body.leaving) continue;
      body.leaving = true;
      body.gone = 0;
      if (left.contains(body.person) && !hidden && !still) {
        splashes.add(Splash(body.pos, body.colour, arriving: false));
      }
    }
    for (var i = 0; i < people.length; i++) {
      final p = people[i];
      var body = bodies[p.person];
      if (body == null) {
        body = bodies[p.person] = FaceBody(p.person, Offset.zero);
        if (_size != Size.zero) {
          body.pos = arrived.contains(p.person) && !still
              ? _outside(slot(i))
              : slot(i);
        }
      }
      body
        ..name = p.name
        ..initials = p.initials
        ..colour = p.colour
        ..leaving = false
        ..gone = 0;
      if (arrived.contains(p.person) &&
          !hidden &&
          !still &&
          _size != Size.zero) {
        splashes.add(Splash(slot(i), p.colour, arriving: true));
      }
    }
    if (still) snap();
    notifyListeners();
  }

  /// Another Jam: nothing of the one before stays.
  void clear() {
    bodies.clear();
    splashes.clear();
    _ring = const [];
    drag = Offset.zero;
    dragging = false;
  }

  void setHidden(bool value) {
    if (value == hidden) return;
    hidden = value;
    if (!value) drag = Offset.zero;
    if (value) splashes.clear();
    if (still) snap();
    notifyListeners();
  }

  void dragBy(Offset delta) {
    dragging = true;
    drag += delta;
    if (still) snap();
    notifyListeners();
  }

  /// The finger let go. True when the faces were pushed off.
  bool dragEnd(Offset velocity) {
    dragging = false;
    final flung = velocity.distance > 650 && drag.distance > 24;
    final out = drag.distance > 96 || flung;
    if (out) {
      final way = drag.distance > 0 ? drag : velocity;
      _away = way / way.distance;
      setHidden(true);
    } else {
      if (still) {
        drag = Offset.zero;
        snap();
      }
      notifyListeners();
    }
    return out;
  }

  /// Where the faces drawn at [body]'s place are while they are out: past the edge, the way they were pushed.
  Offset _awayFrom(Offset at) =>
      at + _away * (math.max(_size.width, _size.height) + 80);

  /// Everything where it belongs, now.
  void snap() {
    if (!dragging) drag = hidden ? drag : Offset.zero;
    bodies.removeWhere((_, b) => b.leaving);
    splashes.clear();
    for (var i = 0; i < _ring.length; i++) {
      final body = bodies[_ring[i]]!;
      body.pos = hidden ? _awayFrom(slot(i)) : slot(i) + drag;
      body.scale = hidden ? 0 : 1;
    }
    speed = 0;
  }

  /// [dt] seconds pass. False when nothing moves any more.
  bool step(double dt) {
    speed += ((playing ? 1.0 : 0.0) - speed) * math.min(1, dt * 2.2);
    if (!playing && speed < 0.03) speed = 0;
    flow += dt * speed;
    // Playing counts before it has picked up speed: the first tick of a restart has no time in it yet.
    var moving = playing || speed > 0 || dragging;
    double ease(double k) => 1 - math.exp(-dt * k);
    if (!dragging && !hidden && drag != Offset.zero) {
      drag *= 1 - ease(12);
      if (drag.distance < 0.5) drag = Offset.zero;
      moving = true;
    }
    for (var i = 0; i < _ring.length; i++) {
      final body = bodies[_ring[i]]!;
      final target = hidden ? _awayFrom(slot(i)) : slot(i) + drag;
      final wantScale = hidden ? 0.0 : 1.0;
      body.pos = dragging
          ? target
          : hidden
              ? Offset.lerp(body.pos, target, ease(7))!
              : _round(body.pos, target, ease(6));
      body.scale += (wantScale - body.scale) * ease(hidden ? 4 : 9);
      if ((body.pos - target).distance > 0.6 ||
          (body.scale - wantScale).abs() > 0.02) {
        moving = true;
      }
    }
    for (final body in bodies.values) {
      if (!body.leaving) continue;
      moving = true;
      body.gone += dt;
      body.pos = Offset.lerp(body.pos, _outside(body.pos), ease(3.2))!;
      body.scale += (0 - body.scale) * ease(5);
    }
    bodies.removeWhere((_, b) => b.leaving && b.gone > 0.75);
    for (final s in splashes) {
      s.age += dt;
    }
    splashes.removeWhere((s) => s.age > Splash.life);
    if (splashes.isNotEmpty) moving = true;
    notifyListeners();
    return moving;
  }
}

/// Smoothness by itself, without a setting: when most frames of a while are late, less is drawn, and after that only what a change needs.
/// It only ever goes down.
class JamSmoothness {
  static const int window = 90;
  static const Duration late = Duration(milliseconds: 17);

  int level = 0;
  int _frames = 0;
  int _late = 0;

  /// True when the level just changed.
  bool frame(Duration build, Duration raster) {
    if (level >= 2) return false;
    _frames++;
    if (build > late || raster > late) _late++;
    if (_frames < window) return false;
    final slow = _late * 2 > _frames;
    _frames = 0;
    _late = 0;
    if (slow) level++;
    return slow;
  }
}
